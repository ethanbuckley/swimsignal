"""v4-observed-spills: the replication read (docs/V4-OBSERVED-SPILLS-2026-12.md, "Replication, stated before any
outcome was joined"). Development rows, but rows that played no part in finding the discharge-arrival result.

    (the environment of features.py)
    python scripts/v4_observed/replicate.py <first-run features> <held-back features> <extension features> [draws]

The arms B, P, O and PO are fitted once on every first-run row (compare.py's rows, target and settings) and score the
replication rows unchanged: the held-back half from 2024 (EA records) and the development rows of 2020-23 (company
histories), each with obs_cover >= 0.95. Refuses unless this file, compare.py, features.py and the record are
committed unchanged. Writes docs/v4-observed/replicate.json.

Deciding, each alone:
  R1  D_O = rho(O) - rho(P) over all replication rows (compare.py's metric and rule).
  R2  On discharge-arrival rows (obs_nsrc48 > 0): the mean gain G = (yc - Pc)^2 - (yc - Oc)^2, where yc, Pc and Oc
      are the log10 count and the two scores centred on the place's mean over its replication rows (places with 5 or
      more rows). Replicates when the 95% interval is wholly above 0.
  R3  Interaction: mean G on arrival rows minus mean G on the others. Shown when the 95% interval is wholly above 0.
Intervals: 2,000 resamples of river-system seasons, seed 20261115. Beside R3, deciding nothing: a least-squares fit
yc ~ Pc + (Oc - Pc) + A + A x (Oc - Pc) with standard errors clustered by river system; the same R2 and R3 figures
on the first run's out-of-fold rows (exploratory: where the +0.073 was found).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import compare as cp  # noqa: E402
import features as fx  # noqa: E402

ARMS = ["B", "P", "O", "PO"]
MIN_CENTRE_ROWS = 5
PRACTICAL = 0.05


def committed() -> str:
    for p in (Path(__file__), HERE / "compare.py", HERE / "features.py", cp.RECORD):
        rel = str(p.relative_to(REPO))
        if subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO, capture_output=True).returncode:
            raise SystemExit(f"{rel} is not committed: state the plan first")
        if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=REPO).returncode:
            raise SystemExit(f"{rel} differs from HEAD")
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()


def history() -> pd.DataFrame:
    h = cp.history()
    st = Path(os.environ["V4_PRIVATE"])
    for name, f in fx.HELDBACK.items():
        d = pd.read_parquet(st / f, columns=["bw_id", "sample_time", "ecoli"] + cp.INPUT_COLS)
        d["set"] = name
        d["sample_time"] = pd.to_datetime(d["sample_time"], utc=True)
        h = pd.concat([h, d], ignore_index=True)
    return h


def join(f: pd.DataFrame, hist: pd.DataFrame) -> pd.DataFrame:
    f = f[f["obs_cover"] >= cp.COVER_MIN].copy()
    f["sample_time"] = pd.to_datetime(f["sample_time"], utc=True)
    key = ["set", "bw_id", "sample_time"]
    d = f.merge(hist.drop_duplicates(key)[key + ["ecoli"] + cp.INPUT_COLS], on=key, how="left",
                validate="many_to_one")
    assert d["ecoli"].notna().all(), "a feature row has no result"
    d["log_ecoli"] = np.log10(d["ecoli"].clip(lower=1))
    d["lupstream"] = np.log1p(d["upstream"])
    return d.sort_values(["bw_id", "sample_time"], kind="stable").reset_index(drop=True)


def fit_all(dev: pd.DataFrame, hist: pd.DataFrame) -> dict:
    import ml_combined_v2 as v2
    pooled = v2.pooled_of(dev)
    y = dev["log_ecoli"] - v2.own_record(dev, hist, pooled)["own_meanlog"]
    return {"pooled": pooled,
            "models": {a: cp.make_model(cp.ARMS[a]).fit(dev[cp.ARMS[a]].to_numpy(float), y.to_numpy(float))
                       for a in ARMS}}


def score(m: dict, d: pd.DataFrame, hist: pd.DataFrame) -> pd.DataFrame:
    import ml_combined_v2 as v2
    usual = v2.own_record(d, hist, m["pooled"])["own_meanlog"].to_numpy()
    return d.assign(**{a: usual + m["models"][a].predict(d[cp.ARMS[a]].to_numpy(float)) for a in ARMS})


def gains(d: pd.DataFrame) -> pd.DataFrame:
    """Centre the count and the P and O scores on each place's mean over these rows; G per row."""
    n = d.groupby("bw_id")["log_ecoli"].transform("size")
    d = d[n >= MIN_CENTRE_ROWS].copy()
    for c in ("log_ecoli", "P", "O"):
        d[c + "_c"] = d[c] - d.groupby("bw_id")[c].transform("mean")
    d["G"] = (d["log_ecoli_c"] - d["P_c"]) ** 2 - (d["log_ecoli_c"] - d["O_c"]) ** 2
    d["A"] = (d["obs_nsrc48"] > 0).astype(float)
    return d


def r23(d: pd.DataFrame) -> tuple[float, float]:
    a = d["A"] == 1
    return float(d.loc[a, "G"].mean()), float(d.loc[a, "G"].mean() - d.loc[~a, "G"].mean())


def boot(d: pd.DataFrame, draws: int) -> dict:
    key = (d["system"].astype(str) + "|" + d["season"].astype(str)).to_numpy()
    blocks, inv = np.unique(key, return_inverse=True)
    members = [np.flatnonzero(inv == i) for i in range(len(blocks))]
    rng = np.random.default_rng(cp.SEED_DRAWS)
    g = gains(d)
    gkey = set(g.index)
    v = {"D_O": [], "R2": [], "R3": []}
    for _ in range(draws):
        idx = np.concatenate([members[i] for i in rng.integers(0, len(blocks), len(blocks))])
        x = d.iloc[idx]
        v["D_O"].append(cp.rho(x, "O") - cp.rho(x, "P"))
        xg = g.loc[[i for i in d.index[idx] if i in gkey]]
        r2, r3 = r23(xg)
        v["R2"].append(r2)
        v["R3"].append(r3)
    return {k: [round(float(q), 4) for q in np.nanpercentile(s, [2.5, 97.5])] for k, s in v.items()}


def ols_clustered(g: pd.DataFrame) -> dict:
    """yc ~ 1 + Pc + (Oc - Pc) + A + A x (Oc - Pc), CR1 standard errors clustered by river system."""
    diff = g["O_c"] - g["P_c"]
    X = np.column_stack([np.ones(len(g)), g["P_c"], diff, g["A"], g["A"] * diff])
    y = g["log_ecoli_c"].to_numpy()
    xtx_inv = np.linalg.inv(X.T @ X)
    b = xtx_inv @ X.T @ y
    e = y - X @ b
    cl = g["system"].astype(str).to_numpy()
    meat = np.zeros((5, 5))
    for c in np.unique(cl):
        s = X[cl == c].T @ e[cl == c]
        meat += np.outer(s, s)
    G, n, k = len(np.unique(cl)), len(y), X.shape[1]
    V = (G / (G - 1)) * ((n - 1) / (n - k)) * xtx_inv @ meat @ xtx_inv
    se = np.sqrt(np.diag(V))
    names = ["intercept", "Pc", "Oc_minus_Pc", "A", "A_x_Oc_minus_Pc"]
    return {nm: {"coef": round(float(bi), 4), "se": round(float(si), 4),
                 "ci95": [round(float(bi - 1.96 * si), 4), round(float(bi + 1.96 * si), 4)]}
            for nm, bi, si in zip(names, b, se, strict=True)} | {"clusters": int(G), "rows": int(n)}


def counts(d: pd.DataFrame) -> dict:
    per = d.groupby("bw_id").size()
    arr = d[d["obs_nsrc48"] > 0].groupby("bw_id").size()
    return {"rows": int(len(d)), "places": int(d["bw_id"].nunique()), "places_15_or_more": int((per >= 15).sum()),
            "systems": int(d["system"].nunique()),
            "system_seasons": int((d["system"].astype(str) + "|" + d["season"].astype(str)).nunique()),
            "arrival_rows": int((d["obs_nsrc48"] > 0).sum()),
            "arrival_places_15_or_more": int((arr >= 15).sum()), "arrival_places_8_or_more": int((arr >= 8).sum()),
            "share_over_900": round(float((d["ecoli"] > 900).mean()), 4)}


def figures(d: pd.DataFrame, draws: int | None) -> dict:
    g = gains(d)
    r2, r3 = r23(g)
    a = d[d["obs_nsrc48"] > 0]
    per_a = a.groupby("bw_id").size()
    a8 = a[a["bw_id"].isin(per_a[per_a >= 8].index)]
    out = {"counts": counts(d), "rho": {k: round(cp.rho(d, k), 4) for k in ARMS},
           "D_O": round(cp.rho(d, "O") - cp.rho(d, "P"), 4), "PO_minus_P": round(cp.rho(d, "PO") - cp.rho(d, "P"), 4),
           "R2_mean_gain_arrival": round(r2, 5), "R3_interaction": round(r3, 5),
           "gain_rows": int(len(g)), "gain_arrival_rows": int(g["A"].sum()),
           "arrival_rho_8_or_more": {"places": int(a8["bw_id"].nunique()), "O_minus_P": None},
           "ols_clustered": ols_clustered(g)}
    if len(a8):   # compare.py's rho with the row threshold lowered to 8, on arrival rows only
        old = cp.MIN_ROWS
        cp.MIN_ROWS = 8
        out["arrival_rho_8_or_more"]["O_minus_P"] = round(cp.rho(a8, "O") - cp.rho(a8, "P"), 4)
        cp.MIN_ROWS = old
    if draws:
        out["ci95"] = boot(d, draws)
    return out


def main(argv: list[str]) -> None:
    head = committed()
    draws = int(argv[3]) if len(argv) > 3 else cp.DRAWS
    hist = history()
    dev = join(pd.read_parquet(argv[0]), hist)
    hb = join(pd.read_parquet(argv[1]), hist)
    ext = join(pd.read_parquet(argv[2]), hist)
    hb["part"], ext["part"] = "held-back half 2024-26", "development rows 2020-23"
    rep = pd.concat([hb, ext], ignore_index=True)
    m = fit_all(dev, hist)
    rep = score(m, rep, hist)
    oof = pd.concat([dev, cp.out_of_fold(dev, hist, cp.folds(dev))], axis=1)
    res = {"head": head, "draws": draws, "practical_margin": PRACTICAL,
           "replication": figures(rep, draws),
           "reported": {p: figures(g, None) for p, g in rep.groupby("part")},
           "first_run_exploratory": figures(oof, draws)}
    (cp.OUT / "replicate.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({k: res[k] for k in ("replication", "first_run_exploratory")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
