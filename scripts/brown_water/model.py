"""Brown water after rain, steps 3 to 5 (docs/BROWN-WATER-2026-12.md): rows, development, freeze and the one read.

    python scripts/brown_water/model.py develop --data ~/dipcast-scratch/brown-water
    python scripts/brown_water/model.py freeze  --data ~/dipcast-scratch/brown-water   # then commit + push frozen.json
    python scripts/brown_water/model.py read    --data ~/dipcast-scratch/brown-water   # once
    python scripts/brown_water/model.py order   --data ~/dipcast-scratch/brown-water   # follow-up 1, once
    python scripts/brown_water/model.py leads   --data ~/dipcast-scratch/brown-water   # follow-up 2, once

`develop` and `freeze` build development rows only (development blocks, days to 31 Dec 2022). `read` builds test rows
(test blocks, 1 Jan 2023 to 30 Sep 2026), scores the frozen coefficients without refitting, and refuses to run if
docs/brown-water/read.json exists or frozen.json is not committed and pushed. Nothing imports dipcast.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import subprocess
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
RECORD = REPO / "docs" / "brown-water"
WINDOWS = {"dev": (date(2013, 1, 1), date(2022, 12, 31)), "test": (date(2023, 1, 1), date(2026, 9, 30))}
GRID = 0.1
MIN_READINGS, BROWN, BROWN_HIGH = 8, 15.0, 40.0
WET_MM = 10.0
SEED, DRAWS = 20261205, 2000
FEATURES = {
    "brown-v1": ["l1", "l2", "l3", "s", "c"],
    "R0": ["s", "c"],
    "R1": ["l1", "s", "c"],
}


# ------------------------------------------------------------------ rows
def cell_of(lat: float, lon: float) -> tuple[float, float]:
    """The same snap as dipcast.ingest.rainfall.grid_cell (0.1 degree), without importing it."""
    return (round(round(lat / GRID) * GRID, 3) + 0.0, round(round(lon / GRID) * GRID, 3) + 0.0)


def rain_daily(rain_dir: Path, cell: tuple[float, float]) -> pd.DataFrame:
    """r1, r2, r3 and the day's wet flag for every UTC day, windows ending 19:00 UTC; NaN unless all hours exist."""
    lat, lon = cell
    files = sorted(rain_dir.glob(f"archive_{lat:.3f}_{lon:.3f}_*.parquet"))
    if not files:
        raise SystemExit(f"no rain cell {cell} in {rain_dir}")
    h = pd.concat([pd.read_parquet(f, columns=["time", "precip_mm"]) for f in files])
    h = h.drop_duplicates("time").set_index("time")["precip_mm"].sort_index()
    full = pd.date_range(h.index.min(), h.index.max(), freq="h", tz="UTC")
    h = h.reindex(full)
    s24 = h.rolling(24, min_periods=24).sum()
    s72 = h.rolling(72, min_periods=72).sum()
    at19 = s24.index[s24.index.hour == 19]
    out = pd.DataFrame({
        "r1": s24.reindex(at19).to_numpy(),
        "r2": s24.reindex(at19 - pd.Timedelta(hours=24)).to_numpy(),
        "r3": s72.reindex(at19 - pd.Timedelta(hours=48)).to_numpy(),
    }, index=pd.Index(at19.date, name="date"))
    return out


TEDDINGTON_LON = -0.33   # the Thames's tidal limit, Teddington Lock (about 51.43 N, 0.326 W)


def tidal_thames(r: dict) -> bool:
    """Amendment 1 (docs/BROWN-WATER-2026-12.md): Thames sondes below Teddington are tidal, though their labels do not
    say so. Decided from labels and positions only, before any development or test outcome was read."""
    return r["label"].startswith("THAMES_") and float(r["lon"]) > TEDDINGTON_LON


def build_rows(data: Path, split: str, window: tuple[date, date] | None = None) -> pd.DataFrame:
    stations = [r for r in csv.DictReader(open(RECORD / "stations.csv"))
                if r["split"] == split and not tidal_thames(r)]
    lo, hi = window or WINDOWS[split]
    rain_dir = data / "rain"
    rain_cache: dict[tuple, pd.DataFrame] = {}
    parts = []
    for r in stations:
        files = sorted((data / "daily").glob(f"{r['notation']}_*.csv"))
        if not files:
            continue
        d = pd.concat([pd.read_csv(f) for f in files])
        d["date"] = pd.to_datetime(d["date"]).dt.date
        d = d[(d["date"] >= lo) & (d["date"] <= hi)]
        d = d[(d["n_day"] >= MIN_READINGS) & (d["unique_day"] > 1)].dropna(subset=["median_day"])
        if d.empty:
            continue
        cell = cell_of(float(r["lat"]), float(r["lon"]))
        if cell not in rain_cache:
            rain_cache[cell] = rain_daily(rain_dir, cell)
        rd = rain_cache[cell]
        d = d.join(rd, on="date", how="inner").dropna(subset=["r1", "r2", "r3"])
        wet = (rd["r1"] >= WET_MM)
        since = pd.Series(np.nan, index=rd.index)
        last = None
        for i, (day, w) in enumerate(wet.items()):
            if w:
                last = i
            since.iloc[i] = (i - last) if last is not None else np.nan
        d["days_since_wet"] = d["date"].map(since)
        d["notation"], d["block"], d["label"] = r["notation"], r["block"], r["label"]
        parts.append(d)
    rows = pd.concat(parts, ignore_index=True)
    rows["brown"] = (rows["median_day"] >= BROWN).astype(int)
    rows["brown_high"] = (rows["median_day"] >= BROWN_HIGH).astype(int)
    doy = pd.to_datetime(rows["date"]).dt.day_of_year.to_numpy()
    rows["s"], rows["c"] = np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)
    for k, src in (("l1", "r1"), ("l2", "r2"), ("l3", "r3")):
        rows[k] = np.log1p(rows[src])
    return rows.sort_values(["notation", "date"]).reset_index(drop=True)


def rows_sha(rows: pd.DataFrame) -> str:
    cols = ["notation", "date", "median_day", "r1", "r2", "r3"]
    return hashlib.sha256(rows[cols].to_csv(index=False).encode()).hexdigest()


# ------------------------------------------------------------------ fitting and scoring
def fit(rows: pd.DataFrame, cols: list[str], target: str) -> LogisticRegression:
    m = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
    m.fit(rows[cols].to_numpy(), rows[target].to_numpy())
    return m


def predict(coef: dict, rows: pd.DataFrame) -> np.ndarray:
    z = coef["intercept"] + rows[coef["features"]].to_numpy() @ np.asarray(coef["coef"])
    return 1 / (1 + np.exp(-z))


def as_coef(m: LogisticRegression, cols: list[str]) -> dict:
    return {"features": cols, "intercept": float(m.intercept_[0]), "coef": [float(x) for x in m.coef_[0]]}


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def auc(p: np.ndarray, y: np.ndarray) -> float | None:
    return float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else None


def within_station_auc(rows: pd.DataFrame, p: np.ndarray, target: str, min_events: int = 5) -> dict:
    vals = []
    for _, g in rows.assign(_p=p).groupby("notation"):
        y = g[target].to_numpy()
        if y.sum() >= min_events and (len(y) - y.sum()) >= min_events:
            vals.append(roc_auc_score(y, g["_p"].to_numpy()))
    return {"stations": len(vals), "mean": float(np.mean(vals)) if vals else None,
            "min": float(np.min(vals)) if vals else None, "max": float(np.max(vals)) if vals else None}


# ------------------------------------------------------------------ commands
def develop(data: Path) -> None:
    rows = build_rows(data, "dev")
    print(f"development rows {len(rows):,}, stations {rows['notation'].nunique()}, blocks {rows['block'].nunique()}, "
          f"brown {int(rows['brown'].sum()):,} ({rows['brown'].mean():.3%}), 40 NTU {int(rows['brown_high'].sum()):,}")
    preds = {k: np.full(len(rows), np.nan) for k in FEATURES}
    for b in sorted(rows["block"].unique()):
        held = rows["block"] == b
        train = rows[~held]
        for k, cols in FEATURES.items():
            m = fit(train, cols, "brown")
            preds[k][held.to_numpy()] = m.predict_proba(rows.loc[held, cols].to_numpy())[:, 1]
    y = rows["brown"].to_numpy()
    b = {k: brier(v, y) for k, v in preds.items()}
    out = {
        "rows": len(rows), "brown": int(y.sum()),
        "brier": b, "bss_vs_R0": 1 - b["brown-v1"] / b["R0"], "diff_vs_R1": b["brown-v1"] - b["R1"],
        "ratio": float(preds["brown-v1"].mean() / y.mean()),
        "auc": {k: auc(v, y) for k, v in preds.items()},
        "within_station_auc": within_station_auc(rows, preds["brown-v1"], "brown"),
    }
    print("leave-one-block-out on development rows (development evidence, not the read):")
    print(json.dumps(out, indent=2))


def freeze(data: Path) -> None:
    rows = build_rows(data, "dev")
    frozen = {
        "project": "BROWN-WATER", "model": "brown-v1", "written_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "statement": "docs/BROWN-WATER-2026-12.md",
        "code_sha256": hashlib.sha256((HERE / "model.py").read_bytes()).hexdigest(),
        "dev_rows": len(rows), "dev_rows_sha256": rows_sha(rows), "dev_brown": int(rows["brown"].sum()),
        "dev_brown_high": int(rows["brown_high"].sum()),
        "fits": {}, "fits_40ntu": {},
    }
    for k, cols in FEATURES.items():
        frozen["fits"][k] = as_coef(fit(rows, cols, "brown"), cols)
        frozen["fits_40ntu"][k] = as_coef(fit(rows, cols, "brown_high"), cols)
    path = RECORD / "frozen.json"
    path.write_text(json.dumps(frozen, indent=2) + "\n")
    print(json.dumps(frozen, indent=2))
    print(f"\nfrozen.json SHA-256 {hashlib.sha256(path.read_bytes()).hexdigest()}: commit and push it before `read`.")


def committed_and_pushed(path: Path) -> bool:
    rel = str(path.relative_to(REPO))
    git = ["git", "-C", str(REPO)]
    if subprocess.run(git + ["status", "--porcelain", rel], capture_output=True, text=True).stdout.strip():
        return False
    last = subprocess.run(git + ["log", "-1", "--format=%H", "--", rel], capture_output=True, text=True).stdout.strip()
    if not last:
        return False
    remote = subprocess.run(git + ["branch", "-r", "--contains", last], capture_output=True, text=True).stdout
    return bool(remote.strip())


def boot(blocks: np.ndarray, parts: dict[str, np.ndarray], rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Per-block sums, resampled DRAWS times over whole blocks."""
    uniq = np.unique(blocks)
    idx = {b: np.flatnonzero(blocks == b) for b in uniq}
    sums = {k: np.array([v[idx[b]].sum() for b in uniq]) for k, v in parts.items()}
    n = np.array([len(idx[b]) for b in uniq])
    draws = rng.integers(0, len(uniq), size=(DRAWS, len(uniq)))
    out = {k: s[draws].sum(axis=1) for k, s in sums.items()}
    out["n"] = n[draws].sum(axis=1)
    return out


def ci(x: np.ndarray) -> list[float]:
    return [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]


def read(data: Path) -> None:
    out_path = RECORD / "read.json"
    frozen_path = RECORD / "frozen.json"
    if out_path.exists():
        raise SystemExit("read.json exists: the read has been run. It runs once.")
    if not frozen_path.exists() or not committed_and_pushed(frozen_path):
        raise SystemExit("frozen.json must be committed, unchanged and pushed before the read.")
    frozen = json.loads(frozen_path.read_text())
    rows = build_rows(data, "test")
    y = rows["brown"].to_numpy()
    p = {k: predict(c, rows) for k, c in frozen["fits"].items()}
    blocks = rows["block"].to_numpy()
    rng = np.random.default_rng(SEED)
    parts = {"sse_m": (p["brown-v1"] - y) ** 2, "sse_r0": (p["R0"] - y) ** 2, "sse_r1": (p["R1"] - y) ** 2,
             "p": p["brown-v1"], "y": y.astype(float)}
    bt = boot(blocks, parts, rng)
    with np.errstate(divide="ignore", invalid="ignore"):
        bss_d = 1 - bt["sse_m"] / bt["sse_r0"]
        diff_d = (bt["sse_m"] - bt["sse_r1"]) / bt["n"]
        ratio_d = bt["p"] / bt["y"]
    b = {k: brier(v, y) for k, v in p.items()}
    bss, diff, ratio = 1 - b["brown-v1"] / b["R0"], b["brown-v1"] - b["R1"], float(p["brown-v1"].mean() / y.mean())
    bss_ci, diff_ci = ci(bss_d), ci(diff_d)
    ratio_ci = ci(ratio_d[np.isfinite(ratio_d)])
    too_few = len(rows) < 3000 or int(y.sum()) < 150
    c1, c2, c3 = bss_ci[0] >= 0.05, diff_ci[1] < 0, 0.75 <= ratio <= 1.33

    # Reported, not deciding.
    y40 = rows["brown_high"].to_numpy()
    p40 = {k: predict(c, rows) for k, c in frozen["fits_40ntu"].items()}
    b40 = {k: brier(v, y40) for k, v in p40.items()}
    by_block = []
    for blk, g in rows.assign(_m=p["brown-v1"], _r0=p["R0"]).groupby("block"):
        yy = g["brown"].to_numpy()
        bm, br = brier(g["_m"].to_numpy(), yy), brier(g["_r0"].to_numpy(), yy)
        by_block.append({"block": blk, "rows": len(g), "brown": int(yy.sum()), "stations": int(g["notation"].nunique()),
                         "bss_vs_R0": (1 - bm / br) if br > 0 else None})
    dec = pd.qcut(p["brown-v1"], 10, labels=False, duplicates="drop")
    reliability = [{"tenth": int(k), "rows": int((dec == k).sum()), "mean_chance": float(p["brown-v1"][dec == k].mean()),
                    "observed": float(y[dec == k].mean())} for k in np.unique(dec)]
    after_wet = []
    for k in range(6):
        sel = rows["days_since_wet"].to_numpy() == k
        if sel.any():
            after_wet.append({"days_after_10mm_day": k, "rows": int(sel.sum()),
                              "mean_chance": float(p["brown-v1"][sel].mean()), "observed": float(y[sel].mean())})
    result = {
        "project": "BROWN-WATER", "read_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "frozen_sha256": hashlib.sha256(frozen_path.read_bytes()).hexdigest(),
        "code_sha256": hashlib.sha256((HERE / "model.py").read_bytes()).hexdigest(),
        "test_rows": len(rows), "test_rows_sha256": rows_sha(rows), "stations": int(rows["notation"].nunique()),
        "blocks": int(rows["block"].nunique()), "brown_days": int(y.sum()), "brown_share": float(y.mean()),
        "brier": b,
        "C1": {"bss_vs_R0": bss, "interval": bss_ci, "bar": "lower end >= 0.05", "pass": c1},
        "C2": {"brier_minus_R1": diff, "interval": diff_ci, "bar": "upper end < 0", "pass": c2},
        "C3": {"mean_chance_over_observed": ratio, "interval": ratio_ci, "bar": "0.75 to 1.33", "pass": c3},
        "too_few": too_few,
        "verdict": "too few" if too_few else ("pass" if c1 and c2 and c3 else "fail"),
        "reported": {
            "auc": {k: auc(v, y) for k, v in p.items()},
            "within_station_auc": within_station_auc(rows, p["brown-v1"], "brown"),
            "ntu40": {"days": int(y40.sum()), "brier": b40,
                      "bss_vs_R0": (1 - b40["brown-v1"] / b40["R0"]) if b40["R0"] > 0 else None,
                      "auc": auc(p40["brown-v1"], y40)},
            "by_block": by_block, "reliability": reliability, "after_wet_day": after_wet,
        },
        "draws": DRAWS, "seed": SEED,
    }
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


FORWARD = (date(2023, 1, 1), date(2026, 9, 30))
ORDER_SEED, ORDER_BAR, ORDER_MIN = 20261206, 0.65, 5


def order(data: Path) -> None:
    """Follow-up 1, BROWN-ORDER: does frozen brown-v1 order each river's days, at development-block sondes in
    2023-26 (years no fit or read used)? Runs once; needs frozen.json committed and pushed."""
    out_path = RECORD / "order.json"
    frozen_path = RECORD / "frozen.json"
    if out_path.exists():
        raise SystemExit("order.json exists: the follow-up read has been run. It runs once.")
    if not committed_and_pushed(frozen_path):
        raise SystemExit("frozen.json must be committed, unchanged and pushed.")
    frozen = json.loads(frozen_path.read_text())
    rows = build_rows(data, "dev", FORWARD)
    rows["p"], rows["p_r1"] = predict(frozen["fits"]["brown-v1"], rows), predict(frozen["fits"]["R1"], rows)
    per = []
    for (n, blk), g in rows.groupby(["notation", "block"]):
        y = g["brown"].to_numpy()
        if y.sum() >= ORDER_MIN and (len(y) - y.sum()) >= ORDER_MIN:
            per.append({"notation": n, "label": g["label"].iloc[0], "block": blk, "rows": len(g),
                        "brown": int(y.sum()), "auc": float(roc_auc_score(y, g["p"])),
                        "auc_r1": float(roc_auc_score(y, g["p_r1"]))})
    per_df = pd.DataFrame(per)
    blocks = per_df["block"].unique()
    rng = np.random.default_rng(ORDER_SEED)
    by_block = {b: per_df.loc[per_df["block"] == b, "auc"].to_numpy() for b in blocks}
    draws = []
    for _ in range(DRAWS):
        pick = rng.choice(blocks, size=len(blocks), replace=True)
        draws.append(np.concatenate([by_block[b] for b in pick]).mean())
    mean_auc = float(per_df["auc"].mean())
    interval = ci(np.asarray(draws))
    after_wet = []
    for k in range(6):
        sel = rows["days_since_wet"].to_numpy() == k
        if sel.any():
            after_wet.append({"days_after_10mm_day": k, "rows": int(sel.sum()),
                              "observed": float(rows.loc[sel, "brown"].mean())})
    result = {
        "project": "BROWN-ORDER", "read_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "frozen_sha256": hashlib.sha256(frozen_path.read_bytes()).hexdigest(),
        "code_sha256": hashlib.sha256((HERE / "model.py").read_bytes()).hexdigest(),
        "rows": len(rows), "rows_sha256": rows_sha(rows), "stations_with_rows": int(rows["notation"].nunique()),
        "rivers_scored": len(per_df), "blocks": len(blocks), "brown_share": float(rows["brown"].mean()),
        "O1": {"mean_within_river_auc": mean_auc, "interval": interval, "bar": f"lower end >= {ORDER_BAR}",
               "pass": interval[0] >= ORDER_BAR},
        "reported": {
            "r1_mean_within_river_auc": float(per_df["auc_r1"].mean()),
            "share_of_rivers_over_0_5": float((per_df["auc"] > 0.5).mean()),
            "auc_quartiles": [float(x) for x in np.percentile(per_df["auc"], [25, 50, 75])],
            "after_wet_day_observed": after_wet, "rivers": per,
        },
        "draws": DRAWS, "seed": ORDER_SEED,
    }
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "reported"}, indent=2))
    print(json.dumps({k: v for k, v in result["reported"].items() if k != "rivers"}, indent=2))


# ------------------------------------------------------------------ follow-up 2, BROWN-LEADS
LEADS_WINDOW = (date(2024, 2, 8), date(2026, 9, 30))
LEAD_KS = (0, 1, 2, 3, 4)
LEADS_SEED, LEADS_MIN_RIVERS = 20261207, 40
ISSUE_HOUR_LONDON = 6
LEAD_COLS = [f"lead{n}" for n in range(6)]


def issue_time_rain(hours: pd.DataFrame, days: list[date], k: int) -> pd.DataFrame:
    """r1, r2, r3 for each target day D as a build at 06:00 Europe/London on D - k would have held them. The windows
    are the frozen ones (r1 the 24 hours ending 19:00 UTC on D, r2 the 24 before, r3 the 72 before that). An hour
    ending at or before the issue time T takes lead0 (the archive's latest run); an hour ending after T takes leadN,
    N = ceil((hour - T) / 24 h), 1 to 5. A window with any hour missing is NaN. `hours` holds time (UTC, hour
    ending) and lead0 to lead5 for one cell."""
    h = hours.drop_duplicates("time").set_index("time").sort_index()
    full = pd.date_range(h.index.min(), h.index.max(), freq="h", tz="UTC")
    m = h.reindex(full)[LEAD_COLS].to_numpy()
    t0 = full[0]
    out = []
    for d in days:
        end = pd.Timestamp(datetime(d.year, d.month, d.day, 19), tz="UTC")
        labels = end - pd.to_timedelta(np.arange(119, -1, -1), unit="h")
        issue = (pd.Timestamp(datetime(d.year, d.month, d.day, ISSUE_HOUR_LONDON), tz="Europe/London")
                 - pd.Timedelta(days=k)).tz_convert("UTC")
        ahead_h = (labels - issue) / pd.Timedelta(hours=1)
        n = np.where(ahead_h <= 0, 0, np.ceil(ahead_h / 24)).astype(int)
        pos = ((labels - t0) / pd.Timedelta(hours=1)).astype(int).to_numpy()
        ok = (pos >= 0) & (pos < len(m)) & (n <= 5)
        v = np.full(120, np.nan)
        v[ok] = m[pos[ok], n[ok]]
        if np.isnan(v).any():
            out.append((d, np.nan, np.nan, np.nan))
        else:
            out.append((d, v[96:].sum(), v[72:96].sum(), v[:72].sum()))
    return pd.DataFrame(out, columns=["date", "r1", "r2", "r3"]).set_index("date")


def leads(data: Path) -> None:
    """Follow-up 2, BROWN-LEADS: does frozen brown-v1 still order a sonde river's days, and beat the season alone,
    when its rain is the forecast a build would have held k = 0 to 4 days before? Runs once; needs the statement
    pushed and the forecast fetch complete."""
    out_path = RECORD / "leads.json"
    frozen_path = RECORD / "frozen.json"
    statement = REPO / "docs" / "BROWN-WATER-2026-12.md"
    fetched = data / "leads"
    if out_path.exists():
        raise SystemExit("leads.json exists: follow-up 2 has been read. It runs once.")
    if not committed_and_pushed(frozen_path) or not committed_and_pushed(statement):
        raise SystemExit("frozen.json and the statement must be committed, unchanged and pushed.")
    if "## Follow-up 2: BROWN-LEADS" not in statement.read_text():
        raise SystemExit("The statement has no follow-up 2.")
    complete = fetched / "complete.json"
    if not complete.exists():
        raise SystemExit(f"The forecast fetch is not complete ({complete} missing).")
    frozen = json.loads(frozen_path.read_text())
    rows = build_rows(data, "dev", LEADS_WINDOW)
    stations = {r["notation"]: r for r in csv.DictReader(open(RECORD / "stations.csv"))}
    rows["cell"] = [cell_of(float(stations[n]["lat"]), float(stations[n]["lon"])) for n in rows["notation"]]
    archive_rows = len(rows)
    coverage = {}
    for k in LEAD_KS:
        parts = []
        for cell, g in rows.groupby("cell"):
            lat, lon = cell
            files = sorted((fetched / "rain").glob(f"*/{lat:.3f}_{lon:.3f}.parquet"))
            if not files:
                raise SystemExit(f"no forecast rain for cell {cell}")
            hours = pd.concat([pd.read_parquet(f, columns=["time", *LEAD_COLS]) for f in files])
            r = issue_time_rain(hours, sorted(g["date"].unique()), k)
            r["cell"] = [cell] * len(r)
            parts.append(r.reset_index())
        fr = pd.concat(parts, ignore_index=True).rename(columns={"r1": f"f{k}_r1", "r2": f"f{k}_r2", "r3": f"f{k}_r3"})
        rows = rows.merge(fr, on=["cell", "date"], how="left")
        coverage[k] = float(rows[f"f{k}_r1"].notna().mean())
    fcols = [f"f{k}_{w}" for k in LEAD_KS for w in ("r1", "r2", "r3")]
    rows = rows.dropna(subset=fcols).reset_index(drop=True)
    rows["p_arch"] = predict(frozen["fits"]["brown-v1"], rows)
    rows["p_r0"] = predict(frozen["fits"]["R0"], rows)
    for k in LEAD_KS:
        f = rows[["s", "c"]].copy()
        f["l1"], f["l2"], f["l3"] = (np.log1p(rows[f"f{k}_{w}"]) for w in ("r1", "r2", "r3"))
        rows[f"p{k}"] = predict(frozen["fits"]["brown-v1"], f)
        rows[f"p{k}_r1"] = predict(frozen["fits"]["R1"], f)
    per = []
    for (n, blk), g in rows.groupby(["notation", "block"]):
        y = g["brown"].to_numpy()
        if y.sum() >= ORDER_MIN and (len(y) - y.sum()) >= ORDER_MIN:
            rec = {"notation": n, "label": g["label"].iloc[0], "block": blk, "rows": len(g), "brown": int(y.sum()),
                   "auc_arch": float(roc_auc_score(y, g["p_arch"])), "auc_r0": float(roc_auc_score(y, g["p_r0"]))}
            for k in LEAD_KS:
                rec[f"auc{k}"] = float(roc_auc_score(y, g[f"p{k}"]))
                rec[f"auc{k}_r1"] = float(roc_auc_score(y, g[f"p{k}_r1"]))
            per.append(rec)
    per_df = pd.DataFrame(per)
    blocks = per_df["block"].unique()
    stats = {f"auc{k}": per_df[f"auc{k}"] for k in LEAD_KS}
    stats |= {f"vs_season{k}": per_df[f"auc{k}"] - per_df["auc_r0"] for k in LEAD_KS}
    stats |= {f"vs_archive{k}": per_df[f"auc{k}"] - per_df["auc_arch"] for k in LEAD_KS}
    stats |= {"auc_arch": per_df["auc_arch"], "auc_r0": per_df["auc_r0"]}
    idx = {b: np.flatnonzero(per_df["block"].to_numpy() == b) for b in blocks}
    rng = np.random.default_rng(LEADS_SEED)
    draws = {s: [] for s in stats}
    for _ in range(DRAWS):
        take = np.concatenate([idx[b] for b in rng.choice(blocks, size=len(blocks), replace=True)])
        for s, v in stats.items():
            draws[s].append(float(v.to_numpy()[take].mean()))
    judged = len(per_df) >= LEADS_MIN_RIVERS
    by_lead = {}
    for k in LEAD_KS:
        l1 = ci(np.asarray(draws[f"auc{k}"]))
        l2 = ci(np.asarray(draws[f"vs_season{k}"]))
        by_lead[str(k)] = {
            "mean_within_river_auc": float(stats[f"auc{k}"].mean()), "interval": l1,
            "L1_pass": bool(judged and l1[0] >= ORDER_BAR),
            "minus_season_only": float(stats[f"vs_season{k}"].mean()), "minus_season_interval": l2,
            "L2_pass": bool(judged and l2[0] > 0),
            "pass": bool(judged and l1[0] >= ORDER_BAR and l2[0] > 0),
            "minus_archive_rain": float(stats[f"vs_archive{k}"].mean()),
            "minus_archive_interval": ci(np.asarray(draws[f"vs_archive{k}"])),
            "r1_only_mean_within_river_auc": float(per_df[f"auc{k}_r1"].mean()),
            "rows_covered_share_of_archive_rows": coverage[k],
            "forecast_r1_mean_over_archive_r1_mean": float(rows[f"f{k}_r1"].mean() / rows["r1"].mean()),
            "forecast_r1_rank_corr_with_archive_r1": float(rows[f"f{k}_r1"].rank().corr(rows["r1"].rank())),
        }
    result = {
        "project": "BROWN-LEADS", "read_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "frozen_sha256": hashlib.sha256(frozen_path.read_bytes()).hexdigest(),
        "code_sha256": hashlib.sha256((HERE / "model.py").read_bytes()).hexdigest(),
        "fetch_files_sha256": json.loads(complete.read_text()).get("files_sha256"),
        "archive_rows": archive_rows, "rows": len(rows), "rows_sha256": rows_sha(rows),
        "stations_with_rows": int(rows["notation"].nunique()), "rivers_scored": len(per_df), "blocks": len(blocks),
        "judged": judged, "brown_share": float(rows["brown"].mean()),
        "archive_rain_mean_within_river_auc": float(stats["auc_arch"].mean()),
        "archive_rain_interval": ci(np.asarray(draws["auc_arch"])),
        "season_only_mean_within_river_auc": float(stats["auc_r0"].mean()),
        "season_only_interval": ci(np.asarray(draws["auc_r0"])),
        "by_lead": by_lead, "bar": f"L1 lower end >= {ORDER_BAR}; L2 lower end > 0", "draws": DRAWS,
        "seed": LEADS_SEED, "rivers": per,
    }
    out_path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rivers"}, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["develop", "freeze", "read", "order", "leads"])
    ap.add_argument("--data", type=Path, required=True)
    a = ap.parse_args()
    data = a.data.expanduser()
    {"develop": develop, "freeze": freeze, "read": read, "order": order, "leads": leads}[a.command](data)


if __name__ == "__main__":
    sys.exit(main())
