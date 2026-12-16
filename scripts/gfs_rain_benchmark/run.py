"""GFS rain as the spill model's live input: the plan in docs/GFS-RAIN-BENCHMARK-2026-12.md, run once.

Inputs (all read-only): the state release files in --state (dipcast.duckdb, live_history, live_coverage,
poll_log, live_latest), the GFS boxes written by fetch_gfs_uk.py (--chain, --fc), and the frozen spill model and
lead calibration from the repo. Set DIPCAST_ROOT and DIPCAST_STATE to a scratch folder before running; the
script refuses to run otherwise. Output: rows.parquet and result.json in --out.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
if Path(os.environ.get("DIPCAST_ROOT", REPO)).resolve() == REPO or "DIPCAST_STATE" not in os.environ:
    sys.exit("Set DIPCAST_ROOT and DIPCAST_STATE to a scratch folder first (AGENTS.md).")
sys.path.insert(0, str(REPO / "src"))

import duckdb  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402
from sklearn.isotonic import IsotonicRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from dipcast import forecast_log as fl  # noqa: E402
from dipcast.ingest.rainfall import grid_cell  # noqa: E402
from dipcast.model import forecast as fc_mod  # noqa: E402
from dipcast.model.features import ALL_FEATURES, build_site_days, daily_rain_features, fill_covariates, model_covariates  # noqa: E402
from dipcast.model.spill_model import SpillModel  # noqa: E402
from dipcast.overflows import latest_annual_returns, one_row_per_overflow  # noqa: E402

LOCAL = "Europe/London"
CUTOFF = date(2026, 12, 14)
LATENCY_H = 5
PAST_DAYS = 31          # config.FORECAST_PAST_DAYS
SEED = 20261216
MARGIN = 0.05


# ---------------------------------------------------------------- overflow table
def overflow_table(state: Path) -> pd.DataFrame:
    live = one_row_per_overflow(pd.read_parquet(state / "live_latest.parquet"))
    ar = latest_annual_returns(pd.read_parquet(REPO / "data/processed/annual_returns.parquet"))
    df = live.merge(ar, on="site_id", how="outer")
    df["company"] = df["company"].fillna(df["ar_company"])
    df["lat"] = df["lat"].fillna(df["ar_lat"])
    df["lon"] = df["lon"].fillna(df["ar_lon"])
    df = df.dropna(subset=["lat", "lon"])
    df = df[df.lat.between(49, 61) & df.lon.between(-9, 3)].reset_index(drop=True)
    return fill_covariates(df)


# ---------------------------------------------------------------- GFS hourly
class Box:
    def __init__(self, lat, lon, cells):
        self.lat, self.lon = lat, lon
        cl = np.array([c[0] for c in cells]); cn = np.array([c[1] for c in cells])
        fy = (lat[0] - cl) / 0.25; fx = (cn - lon[0]) / 0.25
        self.y0 = np.floor(fy).astype(int); self.x0 = np.floor(fx).astype(int)
        self.wy = fy - self.y0; self.wx = fx - self.x0

    def at(self, g):   # g [..., lat, lon] -> [..., cells]
        y0, x0, wy, wx = self.y0, self.x0, self.wy, self.wx
        return ((1 - wy) * (1 - wx) * g[..., y0, x0] + (1 - wy) * wx * g[..., y0, x0 + 1]
                + wy * (1 - wx) * g[..., y0 + 1, x0] + wy * wx * g[..., y0 + 1, x0 + 1])


def load_cycle(path: Path, box: Box | None):
    d = np.load(path)
    if box is None:
        return d
    return d["hours"], box.at(d["acc"].astype("float64")), d["missing"]


def hourly_from_acc(hours, acc):
    """Run-total accumulations at forecast hours -> {hour_end_offset: total over that hour}. After a 3-hour step
    the total is spread evenly over the three hours (GFS is 3-hourly beyond f120)."""
    out, prev_f, prev = {}, 0, np.zeros(acc.shape[1])
    for f, a in zip(hours, acc):
        step = f - prev_f
        tot = np.clip(a - prev, 0, None)
        for k in range(step):
            out[prev_f + k + 1] = tot / step
        prev_f, prev = f, a
    return out


def chain_series(chain_dir: Path, box: Box) -> pd.DataFrame:
    """Hourly 'past' rain from the f001-f006 chain: index = hour end (UTC), columns = cells."""
    rows = {}
    for p in sorted(chain_dir.glob("*.npz")):
        t0 = pd.Timestamp(p.stem[:8] + " " + p.stem[8:] + ":00", tz="UTC")
        hours, acc, missing = load_cycle(p, box)
        h = hourly_from_acc(hours, acc)
        for f, v in h.items():
            if f in set(missing.tolist()) or (f - 1) in set(missing.tolist()):
                v = np.full_like(v, np.nan)
            rows[t0 + pd.Timedelta(hours=f)] = v
    return pd.DataFrame.from_dict(rows, orient="index").sort_index()


def fc_series(path: Path, box: Box) -> pd.Series:
    t0 = pd.Timestamp(path.stem[:8] + " " + path.stem[8:] + ":00", tz="UTC")
    hours, acc, missing = load_cycle(path, box)
    bad = set(missing.tolist())
    h = hourly_from_acc(hours, np.where(np.isnan(acc), np.nan, acc))
    idx = [t0 + pd.Timedelta(hours=f) for f in h]
    vals = np.array(list(h.values()))
    # a missing record spoils its own step and the next one's difference
    for i, f in enumerate(h):
        if any(x in bad for x in (f, f - 1)) and f <= max(hours):
            vals[i] = np.nan
    return pd.DataFrame(vals, index=idx), t0


def choose_cycle(issued_utc: pd.Timestamp) -> str:
    c = (issued_utc - pd.Timedelta(hours=LATENCY_H)).floor("6h")
    return c.strftime("%Y%m%d%H")


# ---------------------------------------------------------------- scoring helpers
def brier(y, p):
    return float(np.mean((p - y) ** 2))


def boot_diff(df, a, b, n=2000, seed=SEED):
    """95% interval of Brier(a) - Brier(b) by resampling target days."""
    rng = np.random.default_rng(seed)
    days = df["target_day"].to_numpy()
    u, inv = np.unique(days, return_inverse=True)
    da = (df[a].to_numpy() - df["y"].to_numpy()) ** 2
    db = (df[b].to_numpy() - df["y"].to_numpy()) ** 2
    sa = np.bincount(inv, da, len(u)); sb = np.bincount(inv, db, len(u)); cnt = np.bincount(inv, None, len(u))
    out = []
    for _ in range(n):
        k = rng.integers(0, len(u), len(u))
        w = np.bincount(k, minlength=len(u))
        out.append((w @ sa - w @ sb) / (w @ cnt))
    return [float(np.quantile(out, 0.025)), float(np.quantile(out, 0.975))]


def cross_iso(df, col):
    """Isotonic per lead, fitted on alternate ISO weeks and applied to the others (both ways)."""
    wk = pd.to_datetime(df["target_day"]).dt.isocalendar().week.to_numpy() % 2
    out = np.full(len(df), np.nan)
    for lead in sorted(df["lead"].unique()):
        for fold in (0, 1):
            tr = (df["lead"].to_numpy() == lead) & (wk != fold)
            te = (df["lead"].to_numpy() == lead) & (wk == fold)
            iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(df.loc[tr, col], df.loc[tr, "y"])
            out[te] = iso.predict(df.loc[te, col])
    return out


def block(df, a, b):
    y = df["y"].to_numpy()
    ba, bb = brier(y, df[a].to_numpy()), brier(y, df[b].to_numpy())
    lo, hi = boot_diff(df, a, b)
    return {"n": len(df), "days": int(df["target_day"].nunique()), "base_rate": float(y.mean()),
            f"brier_{a}": ba, f"brier_{b}": bb, "diff": ba - bb, "ci95": [lo, hi],
            "margin": MARGIN * bb, "no_worse": bool(hi <= MARGIN * bb)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", type=Path, required=True)
    ap.add_argument("--chain", type=Path, required=True)
    ap.add_argument("--fc", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dry", type=int, default=0, help="build features for this many issues and stop before scoring")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(str(a.state / "dipcast.duckdb"), read_only=True)
    rows = fl.select_decision_forecasts(con, CUTOFF)
    extra = con.execute("""SELECT site_id, issue_day, target_day, issued_at, p_cal_single FROM forecast_overflows
                           WHERE issue_day >= '2026-09-28' AND has_live""").df()
    con.close()
    rows = rows[rows["before_cutoff"] & rows["version"].notna()].copy()
    extra["issued_ms"] = pd.to_datetime(extra["issued_at"], utc=True).astype("int64") // 10**6
    for c in ("issue_day", "target_day"):
        extra[c] = pd.to_datetime(extra[c]).dt.date
    rows["issued_ms"] = rows["issued_at"].dt.tz_convert("UTC").astype("int64") // 10**6
    rows = rows.merge(extra.drop(columns="issued_at").drop_duplicates(["site_id", "issue_day", "target_day", "issued_ms"]),
                      on=["site_id", "issue_day", "target_day", "issued_ms"], how="left")

    # observations and coverage, as verify_live
    hist = pd.read_parquet(a.state / "live_history.parquet")
    cov_all = fl.load_coverage(a.state / "live_coverage.parquet")
    poll_log = fl.load_poll_log(a.state / "poll_log.parquet")
    obs_from = fl.observations_from(cov_all)
    not_current = fl.not_current_days(hist, poll_log)
    keys = rows[["site_id", "target_day"]].rename(columns={"target_day": "day"})
    rows["reason"] = fl.uncovered_reasons(keys, fl.coverage_checks(cov_all), not_current, obs_from).to_numpy()
    rows = rows[rows["reason"].isna()].drop(columns="reason")
    obs = fl.observed_spill_days(hist).assign(y=1)
    rows = rows.merge(obs, left_on=["site_id", "target_day"], right_on=["site_id", "day"], how="left").drop(columns="day")
    rows["y"] = rows["y"].fillna(0).astype(int)

    # overflow table and cells
    ov = overflow_table(a.state)
    ov = ov[ov["site_id"].isin(rows["site_id"].unique())].drop_duplicates("site_id").reset_index(drop=True)
    ov.to_parquet(a.out / "overflow_table.parquet")
    rows = rows[rows["site_id"].isin(ov["site_id"])]
    cl, cn = grid_cell(ov["lat"].to_numpy(), ov["lon"].to_numpy())
    ov["cell_lat"], ov["cell_lon"] = cl, cn
    cells = sorted(set(zip(cl, cn)))
    d0 = np.load(next(a.chain.glob("*.npz")))
    box = Box(d0["lat"], d0["lon"], cells)
    chain = chain_series(a.chain, box)
    chain.columns = range(len(cells))

    model = SpillModel.load(REPO / "data/processed/spill_model.pkl")
    sites = pd.concat([ov[["site_id", "lat", "lon", "company"]], model_covariates(ov)], axis=1)

    rows["cycle"] = rows["issued_at"].dt.tz_convert("UTC").map(choose_cycle)
    results = []
    for (issue_day, cyc), g in rows.groupby(["issue_day", "cycle"]):
        p = a.fc / f"{cyc}.npz"
        if not p.exists():
            continue
        fcs, t0 = fc_series(p, box)
        fcs.columns = range(len(cells))
        start = pd.Timestamp(issue_day, tz=LOCAL) - pd.DateOffset(days=PAST_DAYS)
        end = pd.Timestamp(issue_day, tz=LOCAL) + pd.DateOffset(days=5)
        idx = pd.date_range(start.tz_convert("UTC") + pd.Timedelta(hours=1), end.tz_convert("UTC"), freq="h")
        past = chain.reindex(idx[idx <= t0])
        fut = fcs.reindex(idx[idx > t0])
        hr = pd.concat([past, fut])
        long = hr.stack(future_stack=True).rename("precip_mm").reset_index()
        long.columns = ["time", "cell", "precip_mm"]
        long["cell_lat"] = [cells[i][0] for i in long["cell"]]
        long["cell_lon"] = [cells[i][1] for i in long["cell"]]
        long["time"] = long["time"].dt.tz_convert(LOCAL)
        daily = daily_rain_features(long[["cell_lat", "cell_lon", "time", "precip_mm"]])
        days = pd.date_range(pd.Timestamp(issue_day, tz=LOCAL), periods=5, freq="D")
        s = sites[sites["site_id"].isin(g["site_id"].unique())]
        sd = build_site_days(s, daily, days)
        # a GFS day must have every input the model reads
        need = ["rain_d", "rain_d1", "rain_d2", "rain_7d", "rain_30d"]
        ok = sd[need].notna().all(axis=1) & (daily.set_index(["cell_lat", "cell_lon", "day"]).reindex(
            pd.MultiIndex.from_frame(sd[["cell_lat", "cell_lon", "day"]]))["n_hours"].to_numpy() >= 20)
        for f in ALL_FEATURES:
            sd[f] = sd[f].astype(np.float32)
        sd["g_raw"] = model.predict(sd.fillna({f: 0.0 for f in ALL_FEATURES}))
        sd.loc[~ok.to_numpy(), "g_raw"] = np.nan
        sd["target_day"] = sd["day"].dt.date
        sd = sd[["site_id", "target_day", "g_raw", "rain_d"]].rename(columns={"rain_d": "g_rain"})
        m = g.merge(sd, on=["site_id", "target_day"], how="left")
        m["g_cal"] = np.nan
        for lead in m["lead"].unique():
            k = m["lead"] == lead
            m.loc[k, "g_cal"] = fc_mod.calibrate_at_lead(m.loc[k, "g_raw"].to_numpy(), int(lead))
        results.append(m)
        print(issue_day, cyc, len(m), int(m["g_raw"].isna().sum()), flush=True)
        if a.dry and len(results) >= a.dry:
            d = pd.concat(results)
            print(d[["rain_mm", "g_rain", "p_raw", "g_raw"]].describe().round(3).to_string())
            return
    r = pd.concat(results, ignore_index=True)
    n_before = len(r)
    r = r.dropna(subset=["g_raw", "p_cal"]).copy()
    r["p_single"] = r["p_cal_single"].fillna(r["p_cal"])
    r["p_clim"] = fl._site_climatology(r["site_id"], a.out / "overflow_table.parquet")
    r["g_iso"] = cross_iso(r, "g_raw")
    r["p_iso"] = cross_iso(r, "p_raw")
    r.to_parquet(a.out / "rows.parquet")

    adv = r[r["lead"] >= 1]
    res = {"plan": "docs/GFS-RAIN-BENCHMARK-2026-12.md", "label": "development (seen period)",
           "rows_before_gfs_filter": n_before, "rows": len(r), "overflows": int(r["site_id"].nunique()),
           "issue_days": [str(r["issue_day"].min()), str(r["issue_day"].max())],
           "cycles": r["cycle"].str[-2:].value_counts().to_dict(),
           "primary": {"G0_vs_P": block(adv, "g_cal", "p_cal"), "G1_vs_P2": block(adv, "g_iso", "p_iso")},
           "secondary": {}}
    sec = res["secondary"]
    sec["lead0"] = {"G0_vs_P": block(r[r["lead"] == 0], "g_cal", "p_cal"),
                    "G1_vs_P2": block(r[r["lead"] == 0], "g_iso", "p_iso")}
    sec["by_lead"] = {int(k): {"G0_vs_P": block(g, "g_cal", "p_cal"), "G1_vs_P2": block(g, "g_iso", "p_iso")}
                      for k, g in r.groupby("lead")}
    sec["single_G0_vs_P1_advance"] = block(adv, "g_cal", "p_single")
    yv = adv["y"].to_numpy()
    sec["auc_advance"] = {c: float(roc_auc_score(yv, adv[c])) for c in ("p_cal", "p_single", "g_cal", "g_iso", "p_iso")}
    cb = brier(yv, adv["p_clim"].to_numpy())
    sec["skill_vs_climatology_advance"] = {c: 1 - brier(yv, adv[c].to_numpy()) / cb
                                           for c in ("p_cal", "g_cal", "g_iso", "p_iso")}
    sec["climatology_brier_advance"] = cb
    ov = pd.read_parquet(a.out / "overflow_table.parquet").set_index("site_id")["company"]
    adv = adv.assign(company=adv["site_id"].map(ov))
    sec["by_company_advance"] = {c: {"n": len(g), "spill_days": int(g["y"].sum()),
                                     "brier_p_cal": brier(g["y"].to_numpy(), g["p_cal"].to_numpy()),
                                     "brier_g_cal": brier(g["y"].to_numpy(), g["g_cal"].to_numpy()),
                                     "brier_p_iso": brier(g["y"].to_numpy(), g["p_iso"].to_numpy()),
                                     "brier_g_iso": brier(g["y"].to_numpy(), g["g_iso"].to_numpy())}
                                 for c, g in adv.groupby("company")}
    split = pd.to_datetime(adv["issue_day"]) >= "2026-12-07"
    sec["before_7dec_advance"] = block(adv[~split], "g_cal", "p_cal")
    sec["from_7dec_advance"] = block(adv[split], "g_cal", "p_cal") if split.sum() else None
    rr = r.dropna(subset=["rain_mm", "g_rain"]).drop_duplicates(["site_id", "issue_day", "target_day"])
    sec["rain_agreement"] = {}
    for lead in (0, 1, 2, 3, 4):
        q = rr[rr["lead"] == lead]
        q = q.drop_duplicates(["site_id", "target_day"])
        sec["rain_agreement"][lead] = {
            "n": len(q), "spearman": float(spearmanr(q["rain_mm"], q["g_rain"]).statistic),
            "mean_open_meteo_mm": float(q["rain_mm"].mean()), "mean_gfs_mm": float(q["g_rain"].mean()),
            "both_dry_or_both_wet_1mm": float(((q["rain_mm"] < 1) == (q["g_rain"] < 1)).mean())}
    (a.out / "result.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps(res["primary"], indent=2))


if __name__ == "__main__":
    main()
