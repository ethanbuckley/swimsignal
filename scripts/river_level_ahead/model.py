"""RIVER-LEVEL-AHEAD: a river level forecast for days 1 to 4 at the spot gauges, as a frozen-model backtest.

    python scripts/river_level_ahead/model.py build  --ea <dir> --rain <dir> --out <dir>
    python scripts/river_level_ahead/model.py tune   --out <dir>          (dev rows only)
    python scripts/river_level_ahead/model.py freeze --out <dir>          (fits on dev rows, writes docs/river-level-ahead/)
    python scripts/river_level_ahead/model.py score  --out <dir>          (the one read; refuses a second)

The statement is docs/RIVER-LEVEL-AHEAD-2026-12.md. Nothing here imports dipcast or writes outside --out and
docs/river-level-ahead/. `build` writes every row but prints figures for dev rows only; `tune` and `freeze` read dev
rows only; `score` is the only step that reads a held-out target.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import pickle
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
DOCS = REPO / "docs/river-level-ahead"
SHARED_RAIN = Path("/Users/ethanbuckley/Documents/GitHub/dipcast/data/cache/rain")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch  # noqa: E402

LEADS = (1, 2, 3, 4)
ISSUE_HOUR = 6          # issue at 06:00 UTC on day D0
READING_LAG_H = 1       # the latest reading used is at or before 05:00 UTC (publication median 0.5 h, #627 scope)
NOW_MAX_AGE_H = 24      # no reading in the 24 h before 05:00: no forecast for that issue
MIN_READINGS_DAY = 80   # of 96, for a day's mean level
MIN_RAIN_HOURS = 20     # of 24, for a day's rain
CLIM_START, CLIM_END = "2021-01-01", "2025-01-31"   # climatology years: nothing after the dev period
CLIM_HALF_WINDOW = 15
CLIM_MIN_VALUES = 60
DEV = ("2024-02-05", "2025-01-27")       # issue days; D4 of the last is 31 Jan 2025
HELD = ("2025-02-01", "2026-11-26")      # issue days; D4 of the last is 30 Nov 2026
BANDS = (0.15, 0.6, 1.0)                 # flows.RiverState.label: low < 0.15 <= normal < 0.6 <= high < 1.0 <= very high
GRID = [dict(learning_rate=lr, max_leaf_nodes=ml, max_iter=it, min_samples_leaf=40)
        for lr in (0.05, 0.1) for ml in (15, 31) for it in (200, 400)]
SEED = 20261215
BOOT = 2000


def feats(lead: int) -> list[str]:
    return (["now_idx", "d24_idx", "d72_idx", "yday_idx", "anom_idx", "clim_gap_idx", "r_past1", "r_past3", "r_past7",
             "doy_sin", "doy_cos", "range_m", "f_d0"] + [f"f_d{j}" for j in range(1, lead + 1)])


def band(idx: np.ndarray) -> np.ndarray:
    return np.digitize(idx, BANDS)


# ------------------------------------------------------------------ build
def load_levels(ea: Path, gauge: str) -> pd.Series:
    fs = sorted(glob.glob(str(ea / f"{gauge}_*.parquet")))
    if not fs:
        return pd.Series(dtype=float)
    d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True)
    d = d[d["value"].notna() & ~d["quality"].fillna("").isin(["Missing", "Rejected"])]
    return d.drop_duplicates("time").set_index("time")["value"].sort_index().astype(float)


def load_rain(rain: Path, cell: str) -> pd.DataFrame:
    """Hourly precip by lead (columns 0..4) for one cell, 2024 to 14 Dec 2026: the shared cache (read-only) and this
    run's files, this run's winning where both hold an hour."""
    parts = []
    for y in (2024, 2025, 2026):
        p = SHARED_RAIN / f"leads_{cell}_{y}.parquet"
        if p.exists():
            parts.append((0, pd.read_parquet(p, columns=["time", "lead", "precip_mm"])))
    for f in sorted(glob.glob(str(rain / f"leads_{cell}_*.parquet"))):
        parts.append((1, pd.read_parquet(f)))
    if not parts:
        return pd.DataFrame()
    d = pd.concat([x.assign(src=s) for s, x in parts], ignore_index=True)
    d = d.sort_values("src").drop_duplicates(["time", "lead"], keep="last")
    return d.pivot(index="time", columns="lead", values="precip_mm").sort_index()


def day_sum(hourly: pd.Series) -> pd.Series:
    g = hourly.groupby(hourly.index.floor("D"))
    s, n = g.sum(min_count=1), g.count()
    return s.where(n >= MIN_RAIN_HOURS)


def climatology(daily: pd.Series) -> pd.Series:
    """Median daily mean for each day of year (1..366) over CLIM years, +-15 days, circular."""
    d = daily[(daily.index >= CLIM_START) & (daily.index <= CLIM_END)]
    doy = d.index.day_of_year.values
    out = {}
    for k in range(1, 367):
        dist = np.abs(doy - k)
        dist = np.minimum(dist, 366 - dist)
        v = d.values[dist <= CLIM_HALF_WINDOW]
        out[k] = float(np.median(v)) if len(v) >= CLIM_MIN_VALUES else np.nan
    return pd.Series(out)


def at_or_before(levels: pd.Series, when: pd.DatetimeIndex, max_age_h: float) -> np.ndarray:
    lv = levels.reset_index()
    lv.columns = ["t", "v"]
    q = pd.DataFrame({"t": when}).sort_values("t")
    m = pd.merge_asof(q, lv, on="t", direction="backward", tolerance=pd.Timedelta(hours=max_age_h))
    return m.set_index("t").reindex(when)["v"].values


def build(ea: Path, rain: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    gs = fetch.gauges()
    rows, gauge_info = [], []
    for g in gs.itertuples():
        lv = load_levels(ea, g.gauge)
        rng = g.high - g.low
        if lv.empty or not rng > 0:
            gauge_info.append({"gauge": g.gauge, "why_out": "no readings" if lv.empty else "no usual range"})
            continue
        dcount = lv.groupby(lv.index.floor("D")).count()
        daily = lv.groupby(lv.index.floor("D")).mean().where(dcount >= MIN_READINGS_DAY)
        daily.index = daily.index.tz_localize(None)
        clim = climatology(daily)
        if clim.isna().all():
            gauge_info.append({"gauge": g.gauge, "why_out": "too few climatology years"})
            continue
        cells = sorted({fetch.cell_of(g.lat, g.lon), *g.radar_cells})
        rframes = [load_rain(rain, c) for c in cells]
        rframes = [r for r in rframes if not r.empty]
        if not rframes:
            gauge_info.append({"gauge": g.gauge, "why_out": "no rain"})
            continue
        rr = pd.concat(rframes).groupby(level=0).mean()   # catchment mean, per lead
        past = rr[0]
        dsum = {k: day_sum(rr[k]) for k in range(5)}
        for k in dsum:
            dsum[k].index = dsum[k].index.tz_localize(None)
        days = pd.date_range("2024-02-05", HELD[1], freq="D")
        issue = days + pd.Timedelta(hours=ISSUE_HOUR)
        t_now = (issue - pd.Timedelta(hours=READING_LAG_H)).tz_localize("UTC")
        now = at_or_before(lv, t_now, NOW_MAX_AGE_H)
        now24 = at_or_before(lv, t_now - pd.Timedelta(hours=24), 3)
        now72 = at_or_before(lv, t_now - pd.Timedelta(hours=72), 3)
        p = past.copy()
        p.index = p.index.tz_localize(None)
        cum = p.fillna(0).cumsum()
        cnt = p.notna().cumsum()

        def window(h: int) -> np.ndarray:
            end = days - pd.Timedelta(hours=1)          # last hour of D-1
            start = days - pd.Timedelta(hours=h + 1)
            c1, c0 = cum.reindex(end).values, cum.reindex(start).values
            n1, n0 = cnt.reindex(end).values, cnt.reindex(start).values
            return np.where((n1 - n0) >= 0.8 * h, c1 - c0, np.nan)

        r1, r3, r7 = window(24), window(72), window(168)
        doy = days.day_of_year.values
        clim_now = clim.reindex(doy).values
        base = pd.DataFrame({
            "gauge": g.gauge, "system": g.system, "river": g.river, "label": g.label, "low": g.low, "high": g.high,
            "range_m": rng, "issue_day": days, "now_m": now,
            "now_idx": (now - g.low) / rng, "d24_idx": (now - now24) / rng, "d72_idx": (now - now72) / rng,
            "yday_idx": (daily.reindex(days - pd.Timedelta(days=1)).values - g.low) / rng,
            "anom_idx": (now - clim_now) / rng, "r_past1": r1, "r_past3": r3, "r_past7": r7,
            "doy_sin": np.sin(2 * np.pi * doy / 365.25), "doy_cos": np.cos(2 * np.pi * doy / 365.25),
            "f_d0": dsum[1].reindex(days).values})
        for j in LEADS:
            base[f"f_d{j}"] = dsum[j].reindex(days + pd.Timedelta(days=j)).values
        for k in LEADS:
            tday = days + pd.Timedelta(days=k)
            r = base.copy()
            r["lead"] = k
            r["target_day"] = tday
            r["target_m"] = daily.reindex(tday).values
            r["clim_m"] = clim.reindex(tday.day_of_year.values).values
            r["clim_gap_idx"] = (r["clim_m"] - r["now_m"]) / rng
            r["delta_idx"] = (r["target_m"] - r["now_m"]) / rng
            for j in LEADS:
                if j > k:
                    r[f"f_d{j}"] = np.nan
            rows.append(r)
        gauge_info.append({"gauge": g.gauge, "why_out": None, "cells": len(cells), "readings": int(len(lv)),
                           "first": str(lv.index.min()), "last": str(lv.index.max())})
    df = pd.concat(rows, ignore_index=True)
    df["period"] = np.where((df.issue_day >= DEV[0]) & (df.issue_day <= DEV[1]), "dev",
                            np.where((df.issue_day >= HELD[0]) & (df.issue_day <= HELD[1]), "held", "gap"))
    df.to_parquet(out / "rows.parquet", index=False)
    (out / "gauges.json").write_text(json.dumps(gauge_info, indent=1))
    dev = df[df.period == "dev"]
    ok = dev.dropna(subset=["now_m", "target_m", "clim_m"])
    print(f"rows written: {len(df)}; dev rows {len(dev)}, dev scorable {len(ok)}, gauges in {df.gauge.nunique()}"
          f" of {len(gs)}; held rows {int((df.period == 'held').sum())} (not read)")
    print(dev.isna().mean().round(3).to_string())


# ------------------------------------------------------------------ fit
def scorable(df: pd.DataFrame) -> pd.DataFrame:
    return df.dropna(subset=["now_m", "target_m", "clim_m"])


def fit(df: pd.DataFrame, lead: int, params: dict):
    from sklearn.ensemble import HistGradientBoostingRegressor
    m = HistGradientBoostingRegressor(loss="absolute_error", random_state=SEED, **params)
    d = df[df.lead == lead]
    m.fit(d[feats(lead)].values, d["delta_idx"].values)
    return m


def predict_m(model, d: pd.DataFrame, lead: int) -> np.ndarray:
    return d["now_m"].values + model.predict(d[feats(lead)].values) * d["range_m"].values


def dev_rows(out: Path) -> pd.DataFrame:
    df = pd.read_parquet(out / "rows.parquet")
    return scorable(df[df.period == "dev"])


def tune(out: Path) -> None:
    dev = dev_rows(out)
    days = np.sort(dev.issue_day.unique())
    blocks = np.array_split(days, 4)
    res = []
    for pi, params in enumerate(GRID):
        for lead in LEADS:
            err_c, err_p, err_k, n = 0.0, 0.0, 0.0, 0
            for b in blocks:
                lo, hi = b.min() - np.timedelta64(5, "D"), b.max() + np.timedelta64(5, "D")
                train = dev[(dev.issue_day < lo) | (dev.issue_day > hi)]
                test = dev[dev.issue_day.isin(b) & (dev.lead == lead)]
                m = fit(train, lead, params)
                err_c += np.abs(predict_m(m, test, lead) - test.target_m).sum()
                err_p += np.abs(test.now_m - test.target_m).sum()
                err_k += np.abs(test.clim_m - test.target_m).sum()
                n += len(test)
            res.append({"grid": pi, **params, "lead": lead, "n": n, "mae_c": err_c / n, "mae_p": err_p / n,
                        "mae_clim": err_k / n})
    r = pd.DataFrame(res)
    r["ratio_p"] = r.mae_c / r.mae_p
    print(r.round(4).to_string())
    best = r.groupby("grid").ratio_p.mean().idxmin()
    print("chosen grid", best, GRID[best])
    (out / "tune.json").write_text(json.dumps({"rows": res, "chosen": int(best), "params": GRID[best]}, indent=1,
                                              default=float))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def freeze(out: Path) -> None:
    t = json.loads((out / "tune.json").read_text())
    dev = dev_rows(out)
    DOCS.mkdir(parents=True, exist_ok=True)
    models = {k: fit(dev, k, t["params"]) for k in LEADS}
    mp = DOCS / "frozen_models.pkl"
    mp.write_bytes(pickle.dumps(models))
    import sklearn
    frozen = {"project": "RIVER-LEVEL-AHEAD", "frozen_at": datetime.now(UTC).isoformat(timespec="seconds"),
              "params": t["params"], "loss": "absolute_error", "seed": SEED, "features": {k: feats(k) for k in LEADS},
              "dev_issue_days": DEV, "held_issue_days": HELD, "dev_rows_per_lead": int(len(dev) / len(LEADS)),
              "sklearn": sklearn.__version__, "numpy": np.__version__, "pandas": pd.__version__,
              "models_sha256": sha(mp), "model_script_sha256": sha(Path(__file__)),
              "fetch_script_sha256": sha(Path(fetch.__file__)), "constants": {
                  "ISSUE_HOUR": ISSUE_HOUR, "READING_LAG_H": READING_LAG_H, "NOW_MAX_AGE_H": NOW_MAX_AGE_H,
                  "MIN_READINGS_DAY": MIN_READINGS_DAY, "MIN_RAIN_HOURS": MIN_RAIN_HOURS,
                  "CLIM": [CLIM_START, CLIM_END, CLIM_HALF_WINDOW, CLIM_MIN_VALUES], "BANDS": BANDS,
                  "BOOT": BOOT}}
    (DOCS / "frozen.json").write_text(json.dumps(frozen, indent=1))
    print(json.dumps(frozen, indent=1))


# ------------------------------------------------------------------ score (the one read)
def _stats(d: pd.DataFrame) -> dict:
    t = d.target_m.values
    ti = (t - d.low.values) / d.range_m.values
    out = {"n": int(len(d))}
    for name, col in (("cand", "pred_c"), ("pers", "now_m"), ("clim", "clim_m")):
        e = np.abs(d[col].values - t)
        out[f"mae_{name}"] = float(e.mean())
        out[f"mae_idx_{name}"] = float((e / d.range_m.values).mean())
        out[f"band_{name}"] = float((band((d[col].values - d.low.values) / d.range_m.values) == band(ti)).mean())
    return out


def score(out: Path) -> None:
    res_p = DOCS / "result.json"
    if res_p.exists():
        sys.exit("already read: docs/river-level-ahead/result.json exists. The read is made once.")
    frozen = json.loads((DOCS / "frozen.json").read_text())
    mp = DOCS / "frozen_models.pkl"
    if sha(mp) != frozen["models_sha256"]:
        sys.exit("model file does not match the frozen hash")
    if sha(Path(__file__)) != frozen["model_script_sha256"]:
        sys.exit("this script changed after the freeze")
    models = pickle.loads(mp.read_bytes())
    df = pd.read_parquet(out / "rows.parquet")
    held = df[df.period == "held"]
    n_in = held.groupby("lead").size().to_dict()
    held = scorable(held).copy()
    held["pred_c"] = np.nan
    for k in LEADS:
        sel = held.lead == k
        held.loc[sel, "pred_c"] = predict_m(models[k], held[sel], k)
    rng = np.random.default_rng(SEED)
    systems = np.array(sorted(held.system.unique()))
    per_lead = {}
    for k in LEADS:
        d = held[held.lead == k]
        s = _stats(d)
        # cluster bootstrap over river systems: per-system sums, resampled
        g = d.assign(ec=np.abs(d.pred_c - d.target_m), ep=np.abs(d.now_m - d.target_m),
                     ek=np.abs(d.clim_m - d.target_m),
                     bc=band((d.pred_c - d.low) / d.range_m) == band((d.target_m - d.low) / d.range_m),
                     bp=band((d.now_m - d.low) / d.range_m) == band((d.target_m - d.low) / d.range_m)
                     ).groupby("system")[["ec", "ep", "ek", "bc", "bp"]].agg(["sum", "count"])
        sums = {c: g[(c, "sum")].reindex(systems).fillna(0).values for c in ("ec", "ep", "ek", "bc", "bp")}
        cnt = g[("ec", "count")].reindex(systems).fillna(0).values
        rp, rk, db = [], [], []
        for _ in range(BOOT):
            i = rng.integers(0, len(systems), len(systems))
            n = cnt[i].sum()
            rp.append(sums["ec"][i].sum() / sums["ep"][i].sum())
            rk.append(sums["ec"][i].sum() / sums["ek"][i].sum())
            db.append((sums["bc"][i].sum() - sums["bp"][i].sum()) / n)
        q = lambda a: [float(np.quantile(a, 0.025)), float(np.quantile(a, 0.975))]  # noqa: E731
        s.update({"ratio_pers": s["mae_cand"] / s["mae_pers"], "ratio_pers_ci": q(rp),
                  "ratio_clim": s["mae_cand"] / s["mae_clim"], "ratio_clim_ci": q(rk),
                  "band_diff": s["band_cand"] - s["band_pers"], "band_diff_ci": q(db),
                  "gauges": int(d.gauge.nunique()), "systems": int(d.system.nunique()), "rows_in": int(n_in.get(k, 0))})
        too_few = s["n"] < 5000 or s["gauges"] < 30 or s["systems"] < 10
        s["verdict"] = ("too few to judge" if too_few else
                        "pass" if (s["ratio_pers_ci"][1] <= 0.95 and s["ratio_clim_ci"][1] <= 0.95
                                   and s["band_diff_ci"][0] >= -0.01) else "fail")
        # reported, deciding nothing
        rise = d[(d.target_m - d.now_m) / d.range_m > 0.2]
        s["rises"] = _stats(rise) if len(rise) else {"n": 0}
        lowish = d[(d.now_m - d.low) / d.range_m < 0.6]
        moved = lowish[np.abs(d.target_m - d.now_m).reindex(lowish.index) / lowish.range_m > 0.1]
        s["direction_hit"] = float((np.sign(moved.pred_c - moved.now_m) == np.sign(moved.target_m - moved.now_m)).mean()) \
            if len(moved) else None
        s["direction_n"] = int(len(moved))
        mo = d.target_day.dt.month
        s["summer_may_sep"] = _stats(d[mo.between(5, 9)])
        s["winter_oct_apr"] = _stats(d[~mo.between(5, 9)])
        s["by_gauge"] = {gg: {kk: round(v, 4) for kk, v in _stats(x).items()} for gg, x in d.groupby("gauge")}
        per_lead[k] = s
    result = {"project": "RIVER-LEVEL-AHEAD", "read_at": datetime.now(UTC).isoformat(timespec="seconds"),
              "frozen_models_sha256": frozen["models_sha256"], "leads": per_lead}
    res_p.write_text(json.dumps(result, indent=1, default=float))
    for k, s in per_lead.items():
        print(k, s["verdict"], {x: s[x] for x in ("n", "gauges", "systems", "mae_cand", "mae_pers", "mae_clim",
                                                   "ratio_pers_ci", "ratio_clim_ci", "band_cand", "band_pers",
                                                   "band_diff_ci")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["build", "tune", "freeze", "score"])
    ap.add_argument("--ea", type=Path)
    ap.add_argument("--rain", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    {"build": lambda: build(a.ea, a.rain, a.out), "tune": lambda: tune(a.out), "freeze": lambda: freeze(a.out),
     "score": lambda: score(a.out)}[a.step]()
