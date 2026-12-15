"""ml-combined-v3: development, freeze, the held-back build and the one read (docs/ML-COMBINED-V3-2026-12.md).

    export V3_SCRATCH=<scratch>  DIPCAST_ROOT=$V3_SCRATCH/root  DIPCAST_STATE=$V3_SCRATCH/state
    export DIPCAST_CACHE=$V3_SCRATCH/cache_build  ML_COMBINED_BEST_MATCH=$V3_SCRATCH/rain_all
    python scripts/ml_combined/v3.py check-build   # rebuild the v2-live half (seen) in this scratch root: same bytes?
    python scripts/ml_combined/v3.py dev           # development on seen rows only; writes docs/ml-combined/v3/dev.json
    python scripts/ml_combined/v3.py inputs        # development: each input's within-place correlation with the count
    python scripts/ml_combined/v3.py choose        # the variant, by the rule stated before dev ran
    python scripts/ml_combined/v3.py freeze        # fit on every development row, export, hash
    python scripts/ml_combined/v3.py build         # the held-back half's rows; refuses until the statement is pushed
    python scripts/ml_combined/v3.py read          # once

Development rows, all seen before v3 (none is a test): RIVER-UNSEEN's 59 points 2012-22 and 2023-26, the v2-live half
of the unseen set, and the bench's 20 river bathing waters. The held-back half is never built or read before `build`
and `read`, which refuse until the statement and the frozen model are committed and on origin.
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
import ml_combined_v3 as v3  # noqa: E402

OUT = REPO / "docs" / "ml-combined" / "v3"
UNSEEN = REPO / "docs" / "ml-combined" / "v2-live-unseen"
STATEMENT = REPO / "docs" / "ML-COMBINED-V3-2026-12.md"
MODEL = REPO / "data" / "processed" / "ml_combined_v3.model.json"
V2_LIVE_MODEL = REPO / "data" / "processed" / "ml_combined_v2_live.model.json"
V2_LIVE_SHA = "9e343339a88e26e8ca3939a9a6a785e463f0cbded78a862d7458eb49addfd86f"
ECOLI_MODEL = ("ecoli_model.json", "7daf7c8e407a82ba1344ab1b925092953791c138d690d5dc18093221d49ca09c")
SEEN_FILES = {"fit points 2012-22": "heldout_rows_best_match.parquet",
              "fit points 2023-26": "dev_rows_2023_26_best_match.parquet",
              "v2-live half 2012-22": "unseen_set_heldout_best_match.parquet",
              "v2-live half 2023-26": "unseen_set_dev_best_match.parquet"}
SEEN_SHA = {"heldout_rows_best_match.parquet": "9c532d1c209c21278315b967015e3e7266b2fcfabcef2b4d8e1c7e1bc20f2b04",
            "dev_rows_2023_26_best_match.parquet": "3fc62c451e6e345ed4eaadc63a5eeb446a2caa0176cac26b2b2d23382a13c03b",
            "unseen_set_heldout_best_match.parquet": "dc4de67671e0b76d225349464f949224451f65a26b8f74a46aab3317ef7d6088",
            "unseen_set_dev_best_match.parquet": "4205dde14e670da44ecf63c05f9b3ce88e6ba2e10f3237f9c905fe8e90da70d3"}
HELD = {"held_out": "unseen_set_heldback_2012_22_best_match.parquet",
        "development": "unseen_set_heldback_2023_26_best_match.parquet"}
KEEP = ["bw_id", "lat", "lon", "sample_time", "ecoli", "lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos",
        "upstream", "system", "season", "month"]
READ_NAME = "ml-combined-v3, held-back half of the unseen river points"
MIN_ROWS, MIN_POINTS, MIN_C3_POINTS = 300, 10, 10
MODELS = ["v3", "production_deployed", "v2_live"]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def private() -> Path:
    import fingerprint as fp
    return fp.main_checkout().parent / "swimsignal-private" / "river-unseen"


def scratch() -> Path:
    import fingerprint as fp
    main = str(fp.main_checkout().resolve())
    for k in ("V3_SCRATCH", "DIPCAST_ROOT", "DIPCAST_STATE", "DIPCAST_CACHE", "ML_COMBINED_BEST_MATCH"):
        v = os.environ.get(k, "")
        if not v or str(Path(v).resolve()).startswith(main):
            raise SystemExit(f"set {k} to a scratch folder outside the main checkout")
    return Path(os.environ["V3_SCRATCH"])


def roots() -> dict:
    s = scratch()
    return {"rain": Path(os.environ["ML_COMBINED_BEST_MATCH"]), "level": s / "level", "weather": s / "weather"}


def gauges() -> pd.DataFrame:
    return pd.read_csv(OUT / "gauges.csv")


def utc(d: pd.DataFrame) -> pd.DataFrame:
    return d.assign(sample_time=pd.to_datetime(d["sample_time"], utc=True))


# ------------------------------------------------------------------ the development rows (all seen)
def bench_rivers() -> pd.DataFrame:
    import bench
    r = pd.concat([bench.load("seen"), bench.load("heldout")], ignore_index=True)
    r = r[r["lake"] == 0].reset_index(drop=True)
    r["system"] = "bw:" + r["cluster"].astype(str)
    return utc(r)


def dev_rows() -> pd.DataFrame:
    st = private()
    parts = []
    for name, f in SEEN_FILES.items():
        if sha(st / f) != SEEN_SHA[f]:
            raise SystemExit(f"{f} is not the file read before")
        d = utc(pd.read_parquet(st / f))
        d["set"] = name
        d["system"] = ("ru:" if name.startswith("fit") else "u:") + d["system"].astype(str)
        parts.append(d)
    b = bench_rivers()
    b["set"] = "bathing waters"
    parts.append(b)
    rows = pd.concat([p[KEEP + ["set"]] for p in parts], ignore_index=True)
    held = set(pd.read_csv(UNSEEN / "split.csv").query("half == 'held back'")["outlet"].astype(str))
    cand = pd.read_csv(UNSEEN / "candidates.csv").set_index("point")
    assert not rows["bw_id"].map(cand["outlet"].astype(str)).isin(held).any(), "a held-back row is in development"
    return rows.sort_values(["bw_id", "sample_time"], kind="stable").reset_index(drop=True)


def production(rows: pd.DataFrame) -> np.ndarray:
    import read as ru
    return ru.production_deployed(json.loads((REPO / "data" / "processed" / ECOLI_MODEL[0]).read_text()), rows)


# ------------------------------------------------------------------ scores, as the v2-live unseen read's
def relevel(p: np.ndarray, target: float) -> np.ndarray:
    from scipy.optimize import brentq
    from scipy.special import expit, logit
    z = logit(np.clip(p, 1e-6, 1 - 1e-6))
    k = brentq(lambda k: expit(z + k).mean() - target, -20, 20)
    return expit(z + k)


def rho_points(d: pd.DataFrame, col: str) -> float:
    import river_read as rr
    return rr.rho_points(d, col)


def rho_interval(d: pd.DataFrame, a: str, b: str, draws: int | None = None) -> list[float]:
    """As the v2-live unseen read's: mean within-point Spearman of `a` minus `b` over resamples of river-system
    seasons (seed 20261115, 2,000 draws; development runs fewer, and say so)."""
    import river_read as rr
    key = (d["system"].astype(str) + "|" + d["season"].astype(str)).to_numpy()
    blocks, inv = np.unique(key, return_inverse=True)
    members = [np.flatnonzero(inv == i) for i in range(len(blocks))]
    rng = np.random.default_rng(rr.SEED)
    v = []
    for _ in range(draws or rr.DRAWS):
        idx = np.concatenate([members[i] for i in rng.integers(0, len(blocks), len(blocks))])
        x = d.iloc[idx]
        v.append(rr.rho_points(x, a) - rr.rho_points(x, b))
    return [round(float(q), 4) for q in np.nanpercentile(v, [2.5, 97.5])]


def summarise(d: pd.DataFrame, models: list[str], intervals: bool, against=("production_deployed", "v2_live"),
              rho_draws: int | None = None) -> dict:
    import river_read as rr
    share = float(d["y"].mean())
    for m in models:
        d[m + "_lev"] = relevel(d[m].to_numpy(), share)
    per = d.groupby("bw_id").size()
    out = {"rows": int(len(d)), "points": int(d["bw_id"].nunique()), "points_15_or_more": int((per >= 15).sum()),
           "systems": int(d["system"].nunique()),
           "system_seasons": int((d["system"].astype(str) + "|" + d["season"].astype(str)).nunique()),
           "over_900": int(d["y"].sum()), "share_over": round(share, 4),
           "mean_chance": {m: round(float(d[m].mean()), 4) for m in models},
           "brier900": {m: round(float(((d[m] - d["y"]) ** 2).mean()), 5) for m in models},
           "brier900_level_matched": {m: round(float(((d[m + "_lev"] - d["y"]) ** 2).mean()), 5) for m in models},
           "rho_points": {m: rho_points(d, m) for m in models}}
    for ref in against:
        if ref not in models:
            continue
        k = {"brier": {"mean": round(out["brier900"]["v3"] - out["brier900"][ref], 5)},
             "level_matched": {"mean": round(out["brier900_level_matched"]["v3"] - out["brier900_level_matched"][ref], 5)},
             "rho": {"mean": round(out["rho_points"]["v3"] - out["rho_points"][ref], 4)}}
        if intervals:
            k["brier"]["ci95"] = rr.block_draws(d, "v3", ref)
            k["level_matched"]["ci95"] = rr.block_draws(d, "v3_lev", ref + "_lev")
            k["rho"]["ci95"] = rho_interval(d, "v3", ref, rho_draws)
        out[f"v3_minus_{ref}"] = k
    return out


# ------------------------------------------------------------------ check-build: the scratch root rebuilds seen rows
def build_half(half: str, dest: Path, names: dict) -> dict:
    c = pd.read_csv(UNSEEN / "candidates.csv")
    c = c[c["eligible"]].copy()
    t = pd.read_csv(UNSEEN / "split.csv")
    keep = set(t.loc[t["half"] == half, "outlet"].astype(str))
    c = c[c["outlet"].astype(str).isin(keep)].copy()
    work = scratch() / f"build_inputs_{half.replace(' ', '_')}"
    work.mkdir(exist_ok=True)
    c["kept_point"] = True
    c.to_csv(work / "points.csv", index=False)
    order = {o: i + 1 for i, o in enumerate(sorted(c["outlet"].astype(str).unique()))}
    pd.DataFrame({"point": c["point"], "system": c["outlet"].astype(str).map(lambda o: f"U{order[o]:02d}"),
                  "band": np.where(c["system_has_seen_place"].astype(bool), "shares a system with a seen place",
                                   "own system")}).to_csv(work / "systems.csv", index=False)
    out = {"points": int(len(c))}
    for span, name in names.items():
        p = dest / name
        if p.exists():
            raise SystemExit(f"{p} exists: built once")
        cmd = [sys.executable, str(REPO / "scripts" / "river_unseen" / "build_rows.py"), "points",
               str(private() / "samples.parquet"), str(work / "points.csv"), str(work / "systems.csv"), str(p), span,
               "kept"]
        t0 = time.time()
        subprocess.run(cmd, check=True, env={**os.environ, "PYTHONPATH": str(REPO / "src")},
                       stdout=subprocess.DEVNULL)
        out[name] = {"sha256": sha(p), "seconds": round(time.time() - t0, 1)}
    return out


def largest_difference(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    """Per column: 0 when equal, the largest absolute difference for numbers, "differs" otherwise."""
    if list(a.columns) != list(b.columns) or len(a) != len(b):
        return {"shape": "differs"}
    out = {}
    for c in a.columns:
        if a[c].equals(b[c]):
            continue
        try:
            out[c] = float(np.nanmax(np.abs(a[c].astype(float).to_numpy() - b[c].astype(float).to_numpy())))
        except (TypeError, ValueError):
            out[c] = "differs"
    return out


def check_build() -> None:
    """Rebuild the v2-live half (seen, read on 15 Dec 2026) in this scratch root and cache; the bytes must match."""
    dest = scratch() / "check"
    dest.mkdir(exist_ok=True)
    for p in dest.glob("*.parquet"):
        p.unlink()
    res = build_half("v2-live", dest, {"held_out": "unseen_set_heldout_best_match.parquet",
                                       "development": "unseen_set_dev_best_match.parquet"})
    res["same_bytes"] = {n: res[n]["sha256"] == SEEN_SHA[n] for n in res if n.endswith(".parquet")}
    res["largest_difference"] = {n: largest_difference(pd.read_parquet(dest / n), pd.read_parquet(private() / n))
                                 for n in res if n.endswith(".parquet")}
    (OUT / "check_build.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


# ------------------------------------------------------------------ development
VARIANTS = {   # stated in the record before dev ran; development only
    "R0 target only (v2-live's inputs)": ("P", "O", "U", "W"),
    "R1 + level": ("P", "O", "U", "W", "L"),
    "R2 + sunshine": ("P", "O", "U", "W", "S"),
    "R3 + level + sunshine": ("P", "O", "U", "W", "L", "S"),
    "R4 + level + sunshine + air temperature": ("P", "O", "U", "W", "L", "S", "T"),
    "R5 as R3, the own record only as the usual level": ("P", "U", "W", "L", "S"),
}
DEV_FOLDS = 5
DEV_RHO_DRAWS = 300   # development only: the read uses 2,000


def dev_frame() -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = dev_rows()
    v = v3.v2()
    pooled = v.pooled_of(rows)
    own, _ = v3.own_and_target(rows, rows, pooled)
    X = v3.design(rows, own, roots(), v3.ALL_GROUPS, gauges())
    return rows, X


def dev() -> None:
    """Out-of-fold predictions over 5 folds of whole river systems, each fold's model fitted on the other four, the
    own record of a held-out place from its own earlier results (as a read gives it). v2-live's code refitted in the
    same folds is the fair v2-live reference here: the frozen v2-live was fitted on most of these rows."""
    t0 = time.time()
    rows, X = dev_frame()
    lv = v3.live()
    y = (rows["ecoli"].to_numpy(float) > 900).astype(float)
    folds = v3.group_folds(rows["system"], DEV_FOLDS)
    d = pd.DataFrame({"bw_id": rows["bw_id"], "system": rows["system"], "season": rows["season"], "set": rows["set"],
                      "y": y, "log_ecoli": np.log10(rows["ecoli"].astype(float).clip(lower=1))})
    d["production_deployed"] = production(rows)
    d["v2_live"] = np.nan
    cover = {g: round(float(X[v3.FEATURES_BY_GROUP[g]].notna().all(axis=1).mean()), 4) for g in ("L", "S", "T")}
    for name, groups in VARIANTS.items():
        d[name] = np.nan
    for k, (tr, te) in enumerate(folds):
        fit_rows, test_rows = rows.iloc[tr].reset_index(drop=True), rows.iloc[te].reset_index(drop=True)
        # v2-live's code, refitted here (its own design reads the rain root and the wet weeks)
        m2 = lv.fit(fit_rows, roots()["rain"])
        d.loc[d.index[te], "v2_live"] = lv.predict(m2, test_rows, test_rows)
        for name, groups in VARIANTS.items():
            m = v3.fit(fit_rows, roots(), gauges(), groups, folds=fit_rows["system"],
                       X=X.iloc[tr].reset_index(drop=True))
            p = v3.predict(m, test_rows, test_rows, roots(), gauges(), X=X.iloc[te])
            d.loc[d.index[te], name] = p["chance"].to_numpy()
        print(json.dumps({"fold": k, "test_rows": int(len(te)), "seconds": round(time.time() - t0)}), flush=True)
    res = {"note": "development on rows seen before v3; not a test", "rows": int(len(d)),
           "points": int(d["bw_id"].nunique()), "systems": int(d["system"].nunique()),
           "rows_by_set": {k: int(v) for k, v in d.groupby("set").size().items()},
           "input_cover_all_present": cover, "variants": {}}
    for name in VARIANTS:
        e = d.rename(columns={name: "v3"})
        res["variants"][name] = summarise(e[["bw_id", "system", "season", "y", "log_ecoli", "v3", "production_deployed",
                                             "v2_live"]].copy(), MODELS, intervals=True, rho_draws=DEV_RHO_DRAWS)
        res["variants"][name]["by_set_rho"] = {
            s: {m: rho_points(g, m) for m in ("v3", "production_deployed", "v2_live")}
            for s, g in e.groupby("set")}
    res["seconds"] = round(time.time() - t0)
    (OUT / "dev.json").write_text(json.dumps(res, indent=1) + "\n")
    d.to_parquet(scratch() / "dev_oof.parquet", index=False)
    brief = {n: {"rho": v["rho_points"], "brier": v["brier900"],
                 "v3_minus_production_rho": v["v3_minus_production_deployed"]["rho"],
                 "v3_minus_v2_live_rho": v["v3_minus_v2_live"]["rho"]} for n, v in res["variants"].items()}
    print(json.dumps({"cover": cover, "variants": brief}, indent=1))


def inputs() -> None:
    """Development, deciding nothing: for each input, the mean over places with 15 or more rows of its within-place
    Spearman correlation with the log10 count, and how many rows have it. Says which inputs carry a day's signal."""
    from scipy.stats import spearmanr
    rows, X = dev_frame()
    yl = np.log10(rows["ecoli"].astype(float).clip(lower=1)).to_numpy()
    out = {}
    for c in X.columns:
        r = []
        for _, ix in rows.groupby("bw_id").groups.items():
            x, y = X.loc[ix, c].to_numpy(float), yl[rows.index.get_indexer(ix)]
            ok = np.isfinite(x)
            if ok.sum() >= 15 and np.unique(x[ok]).size > 1 and np.unique(y[ok]).size > 1:
                r.append(spearmanr(x[ok], y[ok])[0])
        out[c] = {"rows_with_value": int(X[c].notna().sum()), "places": len(r),
                  "mean_within_place_spearman": round(float(np.mean(r)), 4) if r else None}
    (OUT / "dev_inputs.json").write_text(json.dumps({"note": "development on seen rows; deciding nothing",
                                                    "rows": int(len(rows)), "inputs": out}, indent=1) + "\n")
    print(json.dumps(out, indent=1))


# ------------------------------------------------------------------ freeze
CHOICE_TIE = 0.005


def choose() -> None:
    """The rule stated before dev ran: the largest development C3 difference against production; among variants within
    CHOICE_TIE of it, the one with the fewest input groups (then the earlier listed)."""
    dv = json.loads((OUT / "dev.json").read_text())["variants"]
    c3 = {n: dv[n]["v3_minus_production_deployed"]["rho"]["mean"] for n in VARIANTS}
    best = max(c3.values())
    near = [n for n in VARIANTS if c3[n] >= best - CHOICE_TIE]
    pick = min(near, key=lambda n: (len(VARIANTS[n]), list(VARIANTS).index(n)))
    rec = {"rule": " ".join(choose.__doc__.split(": ", 1)[1].split()), "dev_c3_minus_production": c3, "within_tie": near,
           "variant": pick, "groups": list(VARIANTS[pick])}
    (OUT / "choice.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))


def chosen() -> tuple[str, tuple]:
    rec = json.loads((OUT / "choice.json").read_text())
    return rec["variant"], tuple(rec["groups"])


def freeze() -> None:
    if MODEL.exists():
        raise SystemExit("already frozen")
    name, groups = chosen()
    rows, X = dev_frame()
    t0 = time.time()
    model = v3.fit(rows, roots(), gauges(), groups, folds=rows["system"], X=X)
    out = v3.export(model)
    v = v3.v2()
    bw = rows[rows["set"] == "bathing waters"]
    hist = rows[rows["bw_id"].isin(set(bw["bw_id"]))]
    out["variant"] = name
    out["own_state"] = v3.live().own_state(hist, v.RECENT)
    out["own_state_cutoff"] = str(hist["sample_time"].max())
    out["upstream_fit"] = {str(k): float(g["upstream"].median()) for k, g in hist.groupby("bw_id")}
    g = gauges().set_index("place")
    out["sites"] = {str(k): {"lat": float(r["lat"]), "lon": float(r["lon"]), "gauge": r["gauge"] if isinstance(r["gauge"], str) else None,
                             "typical_low": None if pd.isna(r["typical_low"]) else float(r["typical_low"]),
                             "typical_high": None if pd.isna(r["typical_high"]) else float(r["typical_high"])}
                    for k, r in g[g["role"] == "bathing water"].iterrows()}
    # the export reproduces scikit-learn on every fit row
    Xf = X[out["columns"]].to_numpy(dtype=float)
    diff = float(np.max(np.abs(v3.deviation_X(out, Xf) - model["clf"].predict(X[out["columns"]]))))
    MODEL.write_text(json.dumps(out, separators=(",", ":")))
    rec = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "variant": name, "groups": list(groups),
           "path": str(MODEL.relative_to(REPO)), "sha256": sha(MODEL), "candidate_sha256": out["candidate_sha256"],
           "fit_rows": int(len(rows)), "fit_places": int(rows["bw_id"].nunique()),
           "rows_by_set": {k: int(n) for k, n in rows.groupby("set").size().items()},
           "pooled": [round(x, 4) for x in model["pooled"]], "sigma": out["sigma"],
           "input_missing_share": {c: round(float(X[c].isna().mean()), 4) for c in out["columns"]},
           "export_max_abs_difference": diff, "seconds": round(time.time() - t0, 1)}
    (OUT / "freeze.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))


# ------------------------------------------------------------------ the held-back half
def check_pushed(paths: list[Path]) -> str:
    """Committed, unchanged, and the commit on origin: the statement is public before any held-back row exists."""
    for p in paths:
        rel = str(p.relative_to(REPO))
        if subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO, capture_output=True).returncode:
            raise SystemExit(f"{rel} is not committed")
        if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=REPO).returncode:
            raise SystemExit(f"{rel} differs from HEAD")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "fetch", "-q", "origin"], cwd=REPO, check=True)
    on = subprocess.run(["git", "branch", "-r", "--contains", head], cwd=REPO, capture_output=True, text=True).stdout
    if not on.strip():
        raise SystemExit("HEAD is not on origin: push the statement first")
    return head


def frozen_ok() -> dict:
    rec = json.loads((OUT / "freeze.json").read_text())
    if sha(MODEL) != rec["sha256"]:
        raise SystemExit("the model file is not the frozen one")
    if sha(V2_LIVE_MODEL) != V2_LIVE_SHA:
        raise SystemExit("ml_combined_v2_live.model.json is not the frozen v2-live")
    if sha(REPO / "data" / "processed" / ECOLI_MODEL[0]) != ECOLI_MODEL[1]:
        raise SystemExit("ecoli_model.json is not the deployed model")
    return rec


def build() -> None:
    scratch()
    frozen_ok()
    commit = check_pushed([STATEMENT, MODEL, OUT / "freeze.json", Path(__file__).resolve(), HERE / "ml_combined_v3.py",
                           OUT / "gauges.csv"])
    res = build_half("held back", private(), HELD)
    res["commit"] = commit
    (OUT / "build.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))


def scored_frame() -> tuple[pd.DataFrame, dict]:
    m = json.loads(MODEL.read_text())
    st = private()
    rows = utc(pd.concat([pd.read_parquet(st / n) for n in HELD.values()], ignore_index=True))
    held = set(pd.read_csv(UNSEEN / "split.csv").query("half == 'held back'")["outlet"].astype(str))
    c = pd.read_csv(UNSEEN / "candidates.csv").set_index("point")
    assert rows["bw_id"].map(c["outlet"].astype(str)).isin(held).all(), "a row outside the held-back half"
    rows = rows.sort_values(["bw_id", "sample_time"], kind="stable").reset_index(drop=True)
    v = v3.v2()
    target = rows.drop(columns=sorted(v.OUTCOMES & set(rows.columns))).reset_index(drop=True)
    history = rows[["bw_id", "sample_time", "ecoli"]]
    own = v.own_record(target, history, tuple(m["pooled"]), m["lag_days"])
    X = v3.design(target, own, roots(), tuple(m["groups"]), gauges())[m["columns"]].to_numpy(dtype=float)
    mu = own["own_meanlog"].to_numpy() + v3.deviation_X(m, X)
    n_raw = np.expm1(own["own_n"].to_numpy())
    p3 = v3.chance_from(mu, n_raw, m["sigma"])
    lv = v3.live()
    m2 = json.loads(V2_LIVE_MODEL.read_text())
    own2 = v.own_record(target, history, tuple(m2["pooled"]), m2["lag_days"])
    X2 = lv.design(target, own2, roots()["rain"])[m2["columns"]].to_numpy(dtype=float)
    p2 = lv.chance_X(m2, X2)
    q = production(rows)
    d = pd.DataFrame({"bw_id": rows["bw_id"], "system": rows["system"], "season": rows["season"],
                      "y": (rows["ecoli"].to_numpy(dtype=float) > 900).astype(float),
                      "log_ecoli": np.log10(rows["ecoli"].astype(float).clip(lower=1)),
                      "v3": p3, "production_deployed": q, "v2_live": p2, "own_n": n_raw})
    for g in ("L", "S", "T"):
        cols = [i for i, col in enumerate(m["columns"]) if col in v3.FEATURES_BY_GROUP[g]]
        if cols:
            d[f"has_{g}"] = np.isfinite(X[:, cols]).all(axis=1)
    d["seen_system"] = rows["bw_id"].map(c["system_has_seen_place"]).astype(bool).to_numpy()
    d["swimming_place"] = rows["bw_id"].map(c["swimming_place"]).astype(bool).to_numpy()
    d["region"] = rows["bw_id"].map(c["region"]).to_numpy()
    drops = {"built_rows": int(len(d)), "no_v3_chance": int((~np.isfinite(p3)).sum()),
             "no_v2_live_chance": int((~np.isfinite(p2)).sum()), "no_production_chance": int((~np.isfinite(q)).sum())}
    d = d[np.isfinite(d["v3"]) & np.isfinite(d["v2_live"]) & np.isfinite(d["production_deployed"])].reset_index(drop=True)
    return d, drops


def conditions(s: dict) -> dict:
    k, j = s["v3_minus_production_deployed"], s["v3_minus_v2_live"]
    c = {"C1_brier": bool(k["brier"]["ci95"][1] < 0), "C2_level_matched": bool(k["level_matched"]["ci95"][1] < 0),
         "C3_within_point_order": bool(k["rho"]["ci95"][0] > 0),
         "C3v_within_point_order_vs_v2_live": bool(j["rho"]["ci95"][0] > 0)}
    return c


def read() -> None:
    scratch()
    reads = OUT / "reads.jsonl"
    if reads.exists() and reads.read_text().strip():
        raise SystemExit("already read: it runs once")
    rec = frozen_ok()
    commit = check_pushed([STATEMENT, MODEL, OUT / "freeze.json", Path(__file__).resolve(), HERE / "ml_combined_v3.py",
                           OUT / "gauges.csv", OUT / "build.json"])
    d, drops = scored_frame()
    per = d.groupby("bw_id").size()
    res = {"read": READ_NAME, "at": datetime.now(UTC).isoformat(timespec="seconds"), "commit": commit,
           "frozen": {"model": rec["sha256"], "v2_live": V2_LIVE_SHA, ECOLI_MODEL[0]: ECOLI_MODEL[1],
                      **{n: sha(private() / n) for n in HELD.values()}}, "drops": drops,
           "gate": {"rows": int(len(d)), "points": int(d["bw_id"].nunique()), "points_15_or_more": int((per >= 15).sum())}}
    res["gate"]["met"] = bool(len(d) >= MIN_ROWS and d["bw_id"].nunique() >= MIN_POINTS
                              and (per >= 15).sum() >= MIN_C3_POINTS)
    if res["gate"]["met"]:
        res["all"] = summarise(d.copy(), MODELS, intervals=True)
        res["conditions"] = conditions(res["all"])
        bands = pd.cut(d["own_n"], [-1, 0, 9, 29, 10 ** 6], labels=["none", "1 to 9", "10 to 29", "30 or more"])
        res["reported"] = {
            "by_span": {k: summarise(g.copy(), MODELS, False)
                        for k, g in d.groupby(np.where(d["season"] <= 2022, "2012-22", "2023-26"))},
            "by_system": {("shares a system with a seen place" if k else "own system"): summarise(g.copy(), MODELS, False)
                          for k, g in d.groupby("seen_system")},
            "by_earlier_results": {str(k): summarise(g.copy(), MODELS, False) for k, g in d.groupby(bands, observed=True)},
            "by_level_present": {str(k): summarise(g.copy(), MODELS, False) for k, g in d.groupby("has_L")}
            if "has_L" in d else None,
            "swimming_places": summarise(d[d["swimming_place"]].copy(), MODELS, False) if d["swimming_place"].any() else None,
            "by_region": {k: summarise(g.copy(), MODELS, False) for k, g in d.groupby("region")}}
    (OUT / "result.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    with reads.open("a") as f:
        f.write(json.dumps({"at": res["at"], "read": READ_NAME, "commit": commit, "gate": res["gate"],
                            "v3_minus_production": res.get("all", {}).get("v3_minus_production_deployed"),
                            "v3_minus_v2_live": res.get("all", {}).get("v3_minus_v2_live"),
                            "conditions": res.get("conditions")}) + "\n")
    print(json.dumps({k: res.get(k) for k in ("drops", "gate", "conditions")}, indent=1))
    if "all" in res:
        print(json.dumps(res["all"], indent=1))


if __name__ == "__main__":
    steps = {"check-build": check_build, "dev": dev, "inputs": inputs, "choose": choose, "freeze": freeze,
             "build": build, "read": read}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        raise SystemExit(__doc__)
    steps[sys.argv[1]]()
