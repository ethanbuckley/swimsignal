"""ml-combined-v2-live: fetch, build, freeze, the September 2026 rows (docs/ML-COMBINED-V2-LIVE-2026-12.md).

    export DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache
    export ML_COMBINED_BEST_MATCH=$DIPCAST_CACHE/rain
    python scripts/ml_combined/v2_live.py fingerprint > docs/ml-combined/v2-live/fingerprint_before.json
    python scripts/ml_combined/v2_live.py fetch        # the sized best_match fetch, scratch cache only
    python scripts/ml_combined/v2_live.py build        # build_rows.py points, held_out and development, kept
    python scripts/ml_combined/v2_live.py freeze       # fit on every fit row, export, hash
    python scripts/ml_combined/v2_live.py september    # the 60 September 2026 rows, once, deciding nothing

Each step refuses to run twice and refuses a cache inside the main checkout.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))
sys.path.insert(0, str(REPO / "scripts" / "river_unseen"))
import ml_combined_v2_live as live  # noqa: E402
import river_read as rr  # noqa: E402

STATEMENT = REPO / "docs" / "ML-COMBINED-V2-LIVE-2026-12.md"
OUT = REPO / "docs" / "ml-combined" / "v2-live"
MODEL = REPO / "data" / "processed" / "ml_combined_v2_live.model.json"   # where the build reads it
FREEZE = OUT / "freeze.json"
POINT_FILES = {"held_out": "heldout_rows_best_match.parquet", "development": "dev_rows_2023_26_best_match.parquet"}
KEEP = ["bw_id", "lat", "lon", "sample_time", "ecoli", "lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos",
        "upstream"]
FIT_END = pd.Timestamp("2026-09-01", tz="UTC")   # September 2026 point rows are kept out of the fit
PACE_S = 3.0
ECOLI_MODEL = ("ecoli_model.json", "7daf7c8e407a82ba1344ab1b925092953791c138d690d5dc18093221d49ca09c")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def scratch_env() -> None:
    import fingerprint as fp
    main = str(fp.main_checkout().resolve())
    for k in ("DIPCAST_ROOT", "DIPCAST_STATE", "DIPCAST_CACHE", "ML_COMBINED_BEST_MATCH"):
        v = os.environ.get(k, "")
        if not v or str(Path(v).resolve()).startswith(main):
            raise SystemExit(f"set {k} to a scratch folder outside the main checkout")


def point_cells() -> list[tuple[float, float]]:
    c = pd.read_csv(REPO / "docs" / "river-unseen" / "rain_cells.csv")
    return [(round(float(a), 3), round(float(b), 3)) for a, b in zip(c["cell_lat"], c["cell_lon"], strict=True)]


def wanted() -> list[tuple[tuple[float, float], int]]:
    """The river points' cells for 2012-26, and each river bathing water's cell for its seasons (for wet weeks)."""
    from dipcast.ingest.rainfall import grid_cell
    out = [(c, y) for c in point_cells() for y in range(2012, 2027)]
    bw = bench_river_rows()
    for (la, lo), seasons in bw.groupby(["lat", "lon"])["season"]:
        c = tuple(round(float(x), 3) for x in grid_cell(la, lo))
        out += [(c, int(y)) for y in sorted(set(seasons)) if (c, int(y)) not in out]
    return out


def bench_river_rows() -> pd.DataFrame:
    import bench
    rows = pd.concat([bench.load("seen"), bench.load("heldout")], ignore_index=True)
    return rows[rows["lake"] == 0].reset_index(drop=True)


# ------------------------------------------------------------------ fetch
def fetch() -> None:
    scratch_env()
    from dipcast.ingest import rainfall
    import fingerprint as fp
    rain = Path(os.environ["DIPCAST_CACHE"]) / "rain"
    rain.mkdir(parents=True, exist_ok=True)
    main_rain = fp.main_checkout() / "data" / "cache" / "rain"
    cloned, todo = 0, {}
    for (la, lo), y in wanted():
        name = f"archive_{rainfall.cell_key(la, lo)}_{y}.parquet"
        if (rain / name).exists():
            continue
        if (main_rain / name).exists():
            subprocess.run(["cp", "-c", str(main_rain / name), str(rain / name)], check=True)
            cloned += 1
        else:
            todo.setdefault(y, []).append((la, lo))
    n_cells = sum(len(v) for v in todo.values())
    weight = rainfall.call_weight(1, 365) * n_cells
    print(json.dumps({"cloned_from_main_cache": cloned, "cell_years_to_fetch": n_cells,
                      "requests": sum(-(-len(v) // rainfall.BATCH) for v in todo.values()),
                      "weighted_calls_about": round(weight)}), flush=True)
    if n_cells > 1200 or weight > 3200:
        raise SystemExit("more than the statement sized")
    done, t0 = 0, time.time()
    for y in sorted(todo):
        cells = todo[y]
        for i in range(0, len(cells), rainfall.BATCH):
            chunk = cells[i:i + rainfall.BATCH]
            rainfall.fetch_archive(chunk, y, strict=True)
            done += len(chunk)
            time.sleep(PACE_S)
        print(json.dumps({"year": y, "cell_years_done": done, "seconds": round(time.time() - t0)}), flush=True)
    missing = [(c, y) for c, y in wanted()
               if not (rain / f"archive_{rainfall.cell_key(*c)}_{y}.parquet").exists()]
    print(json.dumps({"fetched": done, "missing_after": len(missing), "requests_made": rainfall.requests_made()},
                     default=str))


# ------------------------------------------------------------------ build
def build() -> None:
    scratch_env()
    rr.check_committed([STATEMENT, HERE / "ml_combined_v2_live.py", Path(__file__).resolve()])
    st = rr.store()
    for span, name in POINT_FILES.items():
        out = st / name
        if out.exists():
            raise SystemExit(f"{out} exists: built once")
        cmd = [sys.executable, str(REPO / "scripts" / "river_unseen" / "build_rows.py"), "points",
               str(st / "samples.parquet"), str(REPO / "docs" / "river-unseen" / "points.csv"),
               str(REPO / "docs" / "river-unseen" / "systems.csv"), str(out), span, "kept"]
        t0 = time.time()
        subprocess.run(cmd, check=True, env={**os.environ, "PYTHONPATH": str(REPO / "src")})
        print(json.dumps({"built": name, "sha256": sha(out), "seconds": round(time.time() - t0, 1)}), flush=True)


def utc(rows: pd.DataFrame) -> pd.DataFrame:
    return rows.assign(sample_time=pd.to_datetime(rows["sample_time"], utc=True))


def fit_rows() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(fit rows, the September 2026 point rows, the bench's river rows)."""
    st = rr.store()
    pts = pd.concat([utc(pd.read_parquet(st / n)) for n in POINT_FILES.values()], ignore_index=True)
    sept = pts[pts["sample_time"] >= FIT_END].reset_index(drop=True)
    pts = pts[pts["sample_time"] < FIT_END]
    bw = utc(bench_river_rows())
    rows = pd.concat([pts[KEEP], bw[KEEP]], ignore_index=True)
    return rows, sept, bw


# ------------------------------------------------------------------ freeze
def freeze() -> None:
    commit = rr.check_committed([STATEMENT, HERE / "ml_combined_v2_live.py", Path(__file__).resolve()])
    if MODEL.exists():
        raise SystemExit("already frozen")
    root = live.best_match_root()
    rows, sept, bw = fit_rows()
    t0 = time.time()
    model = live.fit(rows, root)
    out = live.export(model)
    v = live.v2()
    # Each river bathing water's record at the end of 2026, and its upstream count in the fit rows.
    hist = rows[rows["bw_id"].isin(set(bw["bw_id"]))]
    out["own_state"] = live.own_state(hist, v.RECENT)
    out["upstream_fit"] = {str(k): float(g["upstream"].median()) for k, g in hist.groupby("bw_id")}
    out["sites"] = {str(k): {"lat": float(g["lat"].iloc[0]), "lon": float(g["lon"].iloc[0])}
                    for k, g in bw.groupby("bw_id")}
    out["own_state_cutoff"] = str(hist["sample_time"].max())
    # The export reproduces scikit-learn on every fit row.
    X = live.design(rows.reset_index(drop=True), v.own_record(rows.reset_index(drop=True), rows, model["pooled"],
                                                             v.LAG_DAYS), root)[out["columns"]]
    diff = float(np.max(np.abs(live.chance_X(out, X.to_numpy(dtype=float)) - model["clf"].predict_proba(X)[:, 1])))
    OUT.mkdir(parents=True, exist_ok=True)
    MODEL.write_text(json.dumps(out, separators=(",", ":")))
    rec = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit, "model": MODEL.name,
           "path": str(MODEL.relative_to(REPO)), "sha256": sha(MODEL), "candidate_sha256": sha(HERE / "ml_combined_v2_live.py"), "v2_sha256": live.V2_SHA,
           "fit_rows": int(len(rows)), "fit_places": int(rows["bw_id"].nunique()),
           "fit_over_share": round(float((rows["ecoli"] > 900).mean()), 4),
           "bathing_waters": int(bw["bw_id"].nunique()), "bathing_water_rows": int(len(bw)),
           "point_files": {n: sha(rr.store() / n) for n in POINT_FILES.values()},
           "pooled": [round(x, 4) for x in model["pooled"]], "wet_missing_share":
           {c: round(float(X[c].isna().mean()), 4) for c in ("wet7", "wet24")},
           "export_max_abs_difference": diff, "september_rows_kept_out": int(len(sept)),
           "seconds": round(time.time() - t0, 1)}
    FREEZE.write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))


# ------------------------------------------------------------------ the September 2026 rows
def september() -> None:
    rec = json.loads(FREEZE.read_text())
    rr.check_committed([STATEMENT, MODEL, FREEZE])
    if sha(MODEL) != rec["sha256"]:
        raise SystemExit("the model file is not the frozen one")
    path = OUT / "september_2026.json"
    if path.exists():
        raise SystemExit("scored once already")
    if sha(REPO / "data" / "processed" / ECOLI_MODEL[0]) != ECOLI_MODEL[1]:
        raise SystemExit("ecoli_model.json is not the deployed model")
    m = json.loads(MODEL.read_text())
    rows, sept, _ = fit_rows()
    v = live.v2()
    target = sept.drop(columns=sorted(v.OUTCOMES & set(sept.columns))).reset_index(drop=True)
    own = v.own_record(target, rows, tuple(m["pooled"]), m["lag_days"])
    X = live.design(target, own, live.best_match_root())[m["columns"]].to_numpy(dtype=float)
    p = live.chance_X(m, X)
    import read as ru   # scripts/river_unseen/read.py: production as deployed, unchanged
    q = ru.production_deployed(json.loads((REPO / "data" / "processed" / ECOLI_MODEL[0]).read_text()), sept)
    y = (sept["ecoli"].to_numpy(dtype=float) > 900).astype(float)
    res = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "model_sha256": rec["sha256"],
           "note": "60-odd rows in one month: reported, deciding nothing (statement)",
           "rows": int(len(sept)), "points": int(sept["bw_id"].nunique()), "share_over": round(float(y.mean()), 4),
           "missing_chance": int(np.isnan(p).sum()),
           "brier": {"v2_live": round(float(np.nanmean((p - y) ** 2)), 5)},
           "mean_chance": {"v2_live": round(float(np.nanmean(p)), 4)}}
    res["brier"]["production_deployed"] = round(float(np.nanmean((q - y) ** 2)), 5)
    res["mean_chance"]["production_deployed"] = round(float(np.nanmean(q)), 4)
    path.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


def fingerprint() -> None:
    import bench
    import fingerprint as fp
    st = rr.store()
    main = fp.main_checkout()
    out = {"river_unseen": {"samples.parquet": sha(st / "samples.parquet")},
           "bench": {p: sha(Path(bench.STORE) / f) for p, f in (("seen", "seen.parquet"), ("heldout", "heldout.parquet"))
                     if (Path(bench.STORE) / f).exists()},
           "ecoli_model": sha(main / "data" / "processed" / ECOLI_MODEL[0])}
    for d in ("raw", "processed", "cache"):
        h, n = fp.tree_hash(main / "data" / d)
        out[f"main_data_{d}"] = {"sha256": h, "files": n}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    steps = {"fetch": fetch, "build": build, "freeze": freeze, "september": september, "fingerprint": fingerprint}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        raise SystemExit(__doc__)
    steps[sys.argv[1]]()
