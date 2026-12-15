"""ml-combined-v2's freeze, row build and one read (docs/ML-COMBINED-V2-2026-12.md, "Procedure").

    python scripts/ml_combined/v2_read.py fingerprint > out.json   # shared inputs, before and after
    python scripts/ml_combined/v2_read.py freeze      # fit on the 7,245 read rows; write the two model files
    python scripts/ml_combined/v2_read.py selftest    # the scoring path on the fit's 2012-22 rows; prints no figure
    python scripts/ml_combined/v2_read.py build       # build_rows.py points ... development, in a scratch root
    python scripts/ml_combined/v2_read.py read        # THE read: once, on the 2023-26 rows

Each step refuses unless the steps before it are committed and unchanged. `read` writes docs/ml-combined/v2/result.json
and appends a line to docs/ml-combined/reads.jsonl, whatever the result, and refuses if that line exists.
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
sys.path.insert(0, str(REPO / "scripts" / "river_unseen"))
import ml_combined_v2 as v2  # noqa: E402
import river_read as rr  # noqa: E402  ML-COMBINED read 2: v1e and RIVER-UNSEEN's references, unchanged

STATEMENT = REPO / "docs" / "ML-COMBINED-V2-2026-12.md"
CANDIDATE = HERE / "ml_combined_v2.py"
OUT = REPO / "docs" / "ml-combined" / "v2"
MODEL, NOOWN_MODEL, FREEZE = OUT / "ml_combined_v2.model.json", OUT / "ml_combined_v2_noown.model.json", OUT / "freeze.json"
READS = REPO / "docs" / "ml-combined" / "reads.jsonl"
FIT_FILES = {"heldout_rows_era5land.parquet": "382a335e0d6b010e8611bedf7d7fa409cab0c8ba56bb8a8bc9d9ad3ae20b3678",
             "seen_river_rows_era5land.parquet": "7fac233ddea292fae7a0e036ebb2c05f1b3d66af9e1df5b079118959fe927629"}
SAMPLES = ("samples.parquet", None)   # the sealed table; its hash is recorded, not fixed here
ECOLI_MODEL = ("ecoli_model.json", "7daf7c8e407a82ba1344ab1b925092953791c138d690d5dc18093221d49ca09c")
SCORED = "dev_rows_2023_26_era5land.parquet"
READ_NAME = "ML-COMBINED v2 read, river points 2023-26"
KEEP = ["bw_id", "lat", "lon", "sample_time", "ecoli", "lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos",
        "upstream"]
LAG_REPORTED = 30


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def committed(paths: list[Path]) -> str:
    return rr.check_committed(paths)


def utc(rows: pd.DataFrame) -> pd.DataFrame:
    return rows.assign(sample_time=pd.to_datetime(rows["sample_time"], utc=True))


def fit_rows() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(the 923 seen bathing-water rows, the 6,322 RIVER-UNSEEN 2012-22 rows, the two together as fitted)."""
    st = rr.store()
    for name, h in FIT_FILES.items():
        if sha(st / name) != h:
            raise SystemExit(f"{name} is not the file the statement names")
    seen = utc(pd.read_parquet(st / "seen_river_rows_era5land.parquet"))
    held = utc(pd.read_parquet(st / "heldout_rows_era5land.parquet"))
    both = pd.concat([seen[KEEP], held[KEEP]], ignore_index=True)
    return seen, held, both


# ------------------------------------------------------------------ freeze
def freeze() -> None:
    commit = committed([STATEMENT, CANDIDATE, Path(__file__).resolve()])
    if MODEL.exists() or NOOWN_MODEL.exists():
        raise SystemExit("already frozen")
    _, _, rows = fit_rows()
    OUT.mkdir(parents=True, exist_ok=True)
    rec = {"at": datetime.now(UTC).isoformat(), "commit": commit, "fit_rows": int(len(rows)),
           "fit_places": int(rows["bw_id"].nunique()), "fit_files": FIT_FILES, "candidate_sha256": sha(CANDIDATE)}
    for name, groups, path in (("v2", v2.GROUPS, MODEL), ("v2_noown", v2.NOOWN, NOOWN_MODEL)):
        m = v2.fit(rows, groups)
        exp = v2.export(m)
        p_sk = m["clf"].predict_proba(v2.design(rows, v2.own_record(rows, rows, m["pooled"]), m["groups"])
                                      [m["columns"]])[:, 1]
        p_np = v2.chance(exp, rows, rows)
        exp["check"] = {"rows": int(len(rows)), "max_abs_difference_from_sklearn": float(np.max(np.abs(p_sk - p_np)))}
        path.write_text(json.dumps(exp) + "\n")
        rec[name] = {"file": str(path.relative_to(REPO)), "sha256": sha(path), "check": exp["check"],
                     "pooled": exp["pooled"]}
    FREEZE.write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))


def frozen() -> tuple[dict, dict, dict]:
    rec = json.loads(FREEZE.read_text())
    for name, path in (("v2", MODEL), ("v2_noown", NOOWN_MODEL)):
        if sha(path) != rec[name]["sha256"]:
            raise SystemExit(f"{path.name} is not the frozen file")
    if rec["candidate_sha256"] != sha(CANDIDATE):
        raise SystemExit("ml_combined_v2.py changed after the freeze")
    return rec, json.loads(MODEL.read_text()), json.loads(NOOWN_MODEL.read_text())


# ------------------------------------------------------------------ scoring
def relevel(p: np.ndarray, target: float) -> np.ndarray:
    from scipy.optimize import brentq
    from scipy.special import expit, logit
    z = logit(np.clip(p, 1e-6, 1 - 1e-6))
    c = brentq(lambda c: expit(z + c).mean() - target, -20, 20)
    return expit(z + c)


def rho_interval(d: pd.DataFrame, a: str, b: str) -> list[float]:
    """Mean within-point Spearman of `a` minus that of `b`, over resamples of river-system seasons with replacement;
    each resample recomputes every point's correlation on the rows drawn (a season drawn twice repeats its rows)."""
    key = (d["system"].astype(str) + "|" + d["season"].astype(str)).to_numpy()
    blocks, inv = np.unique(key, return_inverse=True)
    members = [np.flatnonzero(inv == i) for i in range(len(blocks))]
    rng = np.random.default_rng(rr.SEED)
    v = []
    for _ in range(rr.DRAWS):
        idx = np.concatenate([members[i] for i in rng.integers(0, len(blocks), len(blocks))])
        x = d.iloc[idx]
        v.append(rr.rho_points(x, a) - rr.rho_points(x, b))
    return [round(float(q), 4) for q in np.nanpercentile(v, [2.5, 97.5])]


MODELS = ["v2", "production_deployed", "v1e", "v2_noown", "v2_lag30", "production_refit", "rain_rule", "month_rate"]


def score_frame(seen: pd.DataFrame, history: pd.DataFrame, scored: pd.DataFrame, m2: dict, m0: dict) -> pd.DataFrame:
    """Every model's chance on the scored rows. v1e and the references come from ML-COMBINED read 2's code."""
    d = rr.figures(seen, scored).rename(columns={"candidate": "v1e"})
    target = utc(scored.reset_index(drop=True))
    d["v2"] = v2.chance(m2, target, history)
    d["v2_noown"] = v2.chance(m0, target, history)
    d["v2_lag30"] = v2.chance(m2, target, history, lag_days=LAG_REPORTED)
    return d


def summarise(d: pd.DataFrame, rho_ci: bool) -> dict:
    share = float(d["y"].mean())
    for c in MODELS:
        d[c + "_lev"] = relevel(d[c].to_numpy(), share)
    out = {"rows": int(len(d)), "points": int(d["bw_id"].nunique()), "over_900": int(d["y"].sum()),
           "share_over": round(share, 4),
           "system_seasons": int((d["system"].astype(str) + "|" + d["season"].astype(str)).nunique()),
           "points_15_or_more": int((d.groupby("bw_id").size() >= 15).sum()),
           "brier900": {c: round(float(((d[c] - d["y"]) ** 2).mean()), 5) for c in MODELS},
           "brier900_level_matched": {c: round(float(((d[c + "_lev"] - d["y"]) ** 2).mean()), 5) for c in MODELS},
           "mean_chance": {c: round(float(d[c].mean()), 4) for c in MODELS},
           "rho_points": {c: round(rr.rho_points(d, c), 4) for c in MODELS}}
    diffs = {}
    for a, b in [("v2", r) for r in MODELS[1:]] + [("v1e", "production_deployed"),
                                                     ("v2_noown", "production_deployed")]:
        diffs[f"{a}-{b}"] = {
            "brier": {"mean": round(out["brier900"][a] - out["brier900"][b], 5), "ci95": rr.block_draws(d, a, b)},
            "level_matched": {"mean": round(out["brier900_level_matched"][a] - out["brier900_level_matched"][b], 5),
                              "ci95": rr.block_draws(d, a + "_lev", b + "_lev")},
            "rho": {"mean": round(out["rho_points"][a] - out["rho_points"][b], 4)}}
    if rho_ci:
        for k in ("v2-production_deployed", "v2-v2_noown"):
            a, b = k.split("-", 1)
            diffs[k]["rho"]["ci95"] = rho_interval(d, a, b)
    out["differences"] = diffs
    return out


def conditions(s: dict) -> dict:
    k = s["differences"]["v2-production_deployed"]
    c = {"C1_brier": bool(k["brier"]["ci95"][1] < 0), "C2_level_matched": bool(k["level_matched"]["ci95"][1] < 0),
         "C3_within_point_order": bool(k["rho"]["ci95"][0] > 0)}
    c["outcome"] = ("C1 and C2 pass: better beyond the average level" if c["C1_brier"] and c["C2_level_matched"]
                    else "C1 passes, C2 fails: the gain is the average level" if c["C1_brier"]
                    else "C1 fails")
    return c


# ------------------------------------------------------------------ build, selftest, read
def build() -> None:
    rec, *_ = frozen()
    committed([STATEMENT, CANDIDATE, Path(__file__).resolve(), MODEL, NOOWN_MODEL, FREEZE])
    import fingerprint as fp
    main = str(fp.main_checkout().resolve())
    for k in ("DIPCAST_ROOT", "DIPCAST_STATE", "DIPCAST_CACHE"):
        v = os.environ.get(k, "")
        if not v or str(Path(v).resolve()).startswith(main):
            raise SystemExit(f"set {k} to a scratch folder outside the main checkout")
    st = rr.store()
    out = st / SCORED
    if out.exists():
        raise SystemExit(f"{out} exists: the rows are built once")
    cmd = [sys.executable, str(REPO / "scripts" / "river_unseen" / "build_rows.py"), "points", str(st / "samples.parquet"),
           str(REPO / "docs" / "river-unseen" / "points.csv"), str(REPO / "docs" / "river-unseen" / "systems.csv"),
           str(out), "development", "kept"]
    t0 = time.time()
    subprocess.run(cmd, check=True, env={**os.environ, "PYTHONPATH": str(REPO / "src")})
    print(json.dumps({"built": str(out), "sha256": sha(out), "seconds": round(time.time() - t0, 1)}))


def selftest() -> None:
    """The read's path end to end on the fit's 2012-22 rows (scored on themselves, in sample): checks that it runs
    and how long it takes. Prints shapes and timing, never a figure."""
    _, m2, m0 = frozen()
    seen, held, both = fit_rows()
    t0 = time.time()
    d = score_frame(seen, both, held.sample(1500, random_state=1).reset_index(drop=True), m2, m0)
    s = summarise(d, rho_ci=True)
    conditions(s)
    print(json.dumps({"rows": s["rows"], "points": s["points"], "models": MODELS, "nan_chances":
                      {c: int(d[c].isna().sum()) for c in MODELS}, "seconds": round(time.time() - t0, 1)}))


def read() -> None:
    rec, m2, m0 = frozen()
    commit = committed([STATEMENT, CANDIDATE, Path(__file__).resolve(), MODEL, NOOWN_MODEL, FREEZE])
    if READS.exists() and any(json.loads(x).get("read") == READ_NAME for x in READS.read_text().splitlines() if x):
        raise SystemExit("the v2 read is already logged: it runs once")
    if sha(REPO / "data" / "processed" / ECOLI_MODEL[0]) != ECOLI_MODEL[1]:
        raise SystemExit("ecoli_model.json is not the deployed model the statement names")
    seen, held, both = fit_rows()
    st = rr.store()
    scored = pd.read_parquet(st / SCORED)
    history = pd.concat([both[["bw_id", "sample_time", "ecoli"]], utc(scored)[["bw_id", "sample_time", "ecoli"]]],
                        ignore_index=True)
    d = score_frame(seen, history, scored, m2, m0)
    res = {"read": READ_NAME, "at": datetime.now(UTC).isoformat(), "commit": commit,
           "frozen": {"v2": rec["v2"]["sha256"], "v2_noown": rec["v2_noown"]["sha256"],
                      "candidate": rec["candidate_sha256"], **FIT_FILES, SCORED: sha(st / SCORED),
                      "samples.parquet": sha(st / "samples.parquet"), ECOLI_MODEL[0]: ECOLI_MODEL[1]},
           "all": summarise(d, rho_ci=True)}
    res["conditions"] = conditions(res["all"])
    res["by_band"] = {str(k): summarise(g.copy(), rho_ci=False) for k, g in d.groupby("band")}
    res["by_year"] = {str(k): summarise(g.copy(), rho_ci=False) for k, g in d.groupby("season")}
    (OUT / "result.json").write_text(json.dumps(res, indent=1) + "\n")
    k = res["all"]["differences"]["v2-production_deployed"]
    with READS.open("a") as f:
        f.write(json.dumps({"at": res["at"], "read": READ_NAME, "commit": commit, "candidate": rec["v2"]["sha256"],
                            "rows": res["all"]["rows"], "brier900": res["all"]["brier900"],
                            "v2_minus_deployed": k, "conditions": res["conditions"]}) + "\n")
    print(json.dumps({"conditions": res["conditions"], "v2_minus_deployed": k}, indent=1))


def fingerprint() -> None:
    import fingerprint as fp
    st = rr.store()
    files = {n: sha(st / n) for n in ("samples.parquet", *FIT_FILES)}
    root = v2.v1().era5land_root()
    cells = pd.read_csv(REPO / "docs" / "river-unseen" / "rain_cells.csv")
    era = hashlib.sha256()
    n = 0
    for la, lo in zip(cells["cell_lat"], cells["cell_lon"], strict=True):
        for y in range(2012, 2027):
            p = root / f"archive_{float(la):.3f}_{float(lo):.3f}_{y}.parquet"
            if p.exists():
                era.update(f"{p.name}:{sha(p)}".encode())
                n += 1
    main = fp.main_checkout()
    out = {"river_unseen": files, "era5land_cells": {"files": n, "sha256": era.hexdigest()},
           "ecoli_model.json": sha(main / "data" / "processed" / "ecoli_model.json"),
           "main_data_tree": {k: fp.tree_hash(main / "data" / k) for k in ("raw", "processed", "cache")}}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    {"freeze": freeze, "build": build, "selftest": selftest, "read": read, "fingerprint": fingerprint}[sys.argv[1]]()
