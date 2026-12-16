"""v4-observed-spills: observed history, predicted history and spill surprise on identical rows
(docs/V4-OBSERVED-SPILLS-2026-12.md). Development only: every row was read before.

    export V4_PRIVATE=<scratch copy of swimsignal-private>
    python scripts/v4_observed/compare.py <features.parquet> [draws]

Refuses unless this file and the record are committed and unchanged (the plan was stated before outcomes were
joined). Writes docs/v4-observed/compare.json.

Rows: features.py's rows whose observed record covers at least 95% of the upstream transport weight. Target: log10
E. coli minus the place's usual level (ml-combined-v2's own record: results at least 7 local days old, shrunk to the
training folds' pooled mean with m = 10). Folds: five of whole river systems (SHA-256 order, each to the fold with
fewest rows), as ml-combined-v3's development. Trees: v3's settings, squared error, monotone up in rain and in the
predicted exposure. Score: the usual level plus the out-of-fold prediction.

Arms, all on the same rows and folds:
    B   rain 48 h and 24 h, the date terms, the upstream count
    P   B + predicted history (logit of the production hindcast exposure, `logit_risk`)
    O   B + observed history (the obs_* columns but obs_cover and obs_exposure)
    S   P + spill surprise (observed exposure minus predicted exposure)
    PO  P + observed history

Deciding (stated before the run): D_O = rho(O) - rho(P) and D_S = rho(S) - rho(P), where rho is the mean over places
with 15 or more rows of the within-place Spearman correlation of the score with log10 E. coli. 95% interval from
2,000 resamples of river-system seasons, seed 20261115.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts" / "ml_combined"))
OUT = REPO / "docs" / "v4-observed"
RECORD = REPO / "docs" / "V4-OBSERVED-SPILLS-2026-12.md"
SEED_TREES, SEED_DRAWS, DRAWS = 20261214, 20261115, 2000
MIN_ROWS = 15
COVER_MIN = 0.95
LAG_DAYS, SHRINK_M = 7, 10
BASE = ["lrain48", "lrain24", "doy_sin", "doy_cos", "lupstream"]
OBS = ["obs_active_w", "obs_n_active", "obs_h6", "obs_h6_24", "obs_h24_48", "obs_lsince", "obs_nsrc48"]
ARMS = {"B": BASE, "P": BASE + ["logit_risk"], "O": BASE + OBS, "S": BASE + ["logit_risk", "surprise"],
        "PO": BASE + ["logit_risk"] + OBS}
MONOTONE_UP = {"lrain48", "lrain24", "logit_risk"}
CONTRASTS = [("O", "P"), ("S", "P"), ("PO", "P"), ("P", "B"), ("O", "B")]
OUTCOME_FILES = {"fit points 2023-26": "river-unseen/dev_rows_2023_26_best_match.parquet",
                 "v2-live half 2023-26": "river-unseen/unseen_set_dev_best_match.parquet",
                 "fit points 2012-22": "river-unseen/heldout_rows_best_match.parquet",
                 "v2-live half 2012-22": "river-unseen/unseen_set_heldout_best_match.parquet"}
INPUT_COLS = ["lrain48", "lrain24", "doy_sin", "doy_cos", "logit_risk"]


def committed() -> str:
    for p in (Path(__file__), RECORD, HERE / "features.py"):
        rel = str(p.relative_to(REPO))
        if subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=REPO, capture_output=True).returncode:
            raise SystemExit(f"{rel} is not committed: state the plan first")
        if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=REPO).returncode:
            raise SystemExit(f"{rel} differs from HEAD")
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()


def history() -> pd.DataFrame:
    """Every development result (2012-26) with inputs and outcome, for the own record and the join."""
    st = Path(os.environ["V4_PRIVATE"])
    parts = []
    for name, f in OUTCOME_FILES.items():
        d = pd.read_parquet(st / f, columns=["bw_id", "sample_time", "ecoli"] + INPUT_COLS)
        d["set"] = name
        parts.append(d)
    os.environ.setdefault("BENCH_STORE", str(st / "bench" / "ecoli-v1"))
    sys.path.insert(0, str(REPO / "scripts" / "backtest_bench"))
    import bench
    b = pd.concat([bench.load("seen"), bench.load("heldout")], ignore_index=True)
    b = b[b["lake"] == 0][["bw_id", "sample_time", "ecoli"] + INPUT_COLS].copy()
    b["set"] = "bathing waters"
    parts.append(b)
    h = pd.concat(parts, ignore_index=True)
    h["sample_time"] = pd.to_datetime(h["sample_time"], utc=True)
    return h


def folds(d: pd.DataFrame, k: int = 5) -> np.ndarray:
    sizes = d.groupby("system").size()
    order = sorted(sizes.index, key=lambda s: hashlib.sha256(str(s).encode()).hexdigest())
    load, of = [0] * k, {}
    for s in order:
        i = int(np.argmin(load))
        of[s], load[i] = i, load[i] + int(sizes[s])
    return d["system"].map(of).to_numpy()


def make_model(cols: list[str]):
    from sklearn.ensemble import HistGradientBoostingRegressor
    return HistGradientBoostingRegressor(
        loss="squared_error", learning_rate=0.05, max_iter=100, max_depth=3, min_samples_leaf=30,
        l2_regularization=1.0, max_bins=64, random_state=SEED_TREES,
        monotonic_cst=[1 if c in MONOTONE_UP else 0 for c in cols])


def out_of_fold(d: pd.DataFrame, hist: pd.DataFrame, fold: np.ndarray) -> pd.DataFrame:
    import ml_combined_v2 as v2
    scores = pd.DataFrame(index=d.index)
    usual = pd.Series(np.nan, index=d.index)
    for f in np.unique(fold):
        tr, te = d[fold != f], d[fold == f]
        pooled = v2.pooled_of(tr)
        own_tr = v2.own_record(tr, hist, pooled)["own_meanlog"]
        own_te = v2.own_record(te, hist, pooled)["own_meanlog"]
        usual.loc[te.index] = own_te
        y = tr["log_ecoli"] - own_tr
        for arm, cols in ARMS.items():
            m = make_model(cols).fit(tr[cols].to_numpy(float), y.to_numpy(float))
            scores.loc[te.index, arm] = own_te.to_numpy() + m.predict(te[cols].to_numpy(float))
    scores["usual"] = usual
    return scores


def rho(d: pd.DataFrame, col: str) -> float:
    from scipy.stats import spearmanr
    r = [spearmanr(g[col], g["log_ecoli"])[0] for _, g in d.groupby("bw_id")
         if len(g) >= MIN_ROWS and g[col].nunique() > 1 and g["log_ecoli"].nunique() > 1]
    return float(np.mean(r)) if r else float("nan")


def interval(d: pd.DataFrame, pairs, draws: int) -> dict:
    key = (d["system"].astype(str) + "|" + d["season"].astype(str)).to_numpy()
    blocks, inv = np.unique(key, return_inverse=True)
    members = [np.flatnonzero(inv == i) for i in range(len(blocks))]
    rng = np.random.default_rng(SEED_DRAWS)
    v = {f"{a}-{b}": [] for a, b in pairs}
    for _ in range(draws):
        x = d.iloc[np.concatenate([members[i] for i in rng.integers(0, len(blocks), len(blocks))])]
        for a, b in pairs:
            v[f"{a}-{b}"].append(rho(x, a) - rho(x, b))
    return {k: [round(float(q), 4) for q in np.nanpercentile(s, [2.5, 97.5])] for k, s in v.items()}


def summary(d: pd.DataFrame, draws: int | None) -> dict:
    per = d.groupby("bw_id").size()
    out = {"rows": int(len(d)), "places": int(d["bw_id"].nunique()), "places_15_or_more": int((per >= MIN_ROWS).sum()),
           "systems": int(d["system"].nunique()),
           "system_seasons": int((d["system"].astype(str) + "|" + d["season"].astype(str)).nunique()),
           "share_over_900": round(float((d["ecoli"] > 900).mean()), 4),
           "rho": {a: round(rho(d, a), 4) for a in [*ARMS, "usual"]},
           "mse_log": {a: round(float(((d[a] - d["log_ecoli"]) ** 2).mean()), 4) for a in ARMS},
           "difference": {f"{a}-{b}": round(rho(d, a) - rho(d, b), 4) for a, b in CONTRASTS}}
    if draws:
        out["ci95"] = interval(d, CONTRASTS, draws)
    return out


def feature_order(d: pd.DataFrame) -> dict:
    """Each input's own within-place correlation with the count, and with what B leaves (deciding nothing)."""
    d = d.assign(resid_B=d["log_ecoli"] - d["B"])
    out = {}
    for c in ["logit_risk", "obs_exposure", "surprise", *OBS]:
        r1 = d.assign(_x=d[c]).pipe(lambda x: rho(x, "_x"))
        r2 = d.assign(_x=d[c], log_ecoli=d["resid_B"]).pipe(lambda x: rho(x, "_x"))
        out[c] = {"with_count": round(r1, 4), "with_count_after_B": round(r2, 4)}
    return out


def main(argv: list[str]) -> None:
    head = committed()
    draws = int(argv[1]) if len(argv) > 1 else DRAWS
    f = pd.read_parquet(argv[0])
    f = f[f["obs_cover"] >= COVER_MIN].copy()
    hist = history()
    key = ["set", "bw_id", "sample_time"]
    f["sample_time"] = pd.to_datetime(f["sample_time"], utc=True)
    out_cols = hist.drop_duplicates(key)[key + ["ecoli"] + INPUT_COLS]
    d = f.merge(out_cols, on=key, how="left", validate="many_to_one", suffixes=("_f", ""))
    assert d["ecoli"].notna().all(), "a feature row has no result"
    d["log_ecoli"] = np.log10(d["ecoli"].clip(lower=1))
    d["lupstream"] = np.log1p(d["upstream"])
    d = d.sort_values(["bw_id", "sample_time"], kind="stable").reset_index(drop=True)
    fold = folds(d)
    d = pd.concat([d, out_of_fold(d, hist, fold)], axis=1)
    wet = d["obs_nsrc48"] > 0
    res = {"head": head, "rows_before_cover_rule": int(len(pd.read_parquet(argv[0]))), "cover_min": COVER_MIN,
           "folds_rows": {int(k): int(v) for k, v in pd.Series(fold).value_counts().sort_index().items()},
           "draws": draws, "all": summary(d, draws),
           "reported": {"monitoring points": summary(d[d["set"] != "bathing waters"], None),
                        "bathing waters": summary(d[d["set"] == "bathing waters"], None),
                        "observed discharge arriving in 48 h": summary(d[wet], None),
                        "none arriving in 48 h": summary(d[~wet], None),
                        "by season": {str(s): summary(g, None) for s, g in d.groupby("season")}},
           "inputs": feature_order(d)}
    OUT.mkdir(exist_ok=True)
    (OUT / "compare.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res["all"], indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
