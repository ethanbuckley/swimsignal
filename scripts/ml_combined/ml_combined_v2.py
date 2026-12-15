"""ml-combined-v2: v1's gradient-boosted trees for P(E. coli > 900) at river places, with each place's own record up to
the forecast date (docs/ML-COMBINED-V2-2026-12.md).

Feature groups:

- P, production's inputs: lrain48, lrain24, logit_risk, doy_sin, doy_cos (rivers only, so no `lake`; no `sm`).
- O, the place's own record: from every earlier row at the place whose local sample day is at least LAG_DAYS before
  the row's, the shrunk mean log10 count (all of them, and the last RECENT), the shrunk share over 900, and log1p of
  their number. Shrunk toward the fit rows' pooled figures with m = SHRINK_M.
- U, upstream: log1p of the monitored overflows upstream.
- W, wet weeks: v1's ERA5-Land rain over days D-13 to D-7 and D-36 to D-7, read through the frozen v1 file.

`fit(rows)` learns from rows with outcomes; each row's own record comes from the same rows, earlier by LAG_DAYS or
more. `predict(model, rows, history)` gets target rows without outcomes and a separate history table (rows with
outcomes); a target's own record comes from history rows at its place that are LAG_DAYS or more older. Nothing reads
a target's own outcome or any later one.
"""
from __future__ import annotations

import hashlib
import importlib.util
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
V1 = REPO / "scripts" / "backtest_bench" / "candidates" / "ml_combined_v1.py"
V1_SHA = "94d25fc41824bfdc8e5ac6481df1c1a5251b20cd8c99de0bbc7d1cd915f0bcf1"

VERSION = "ml-combined-v2"
LAG_DAYS = 7
SHRINK_M = 10
RECENT = 10
TZ = "Europe/London"

FEATURES_BY_GROUP = {
    "P": ["lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos"],
    "O": ["own_meanlog", "own_recent", "own_rate900", "own_n"],
    "U": ["lupstream"],
    "W": ["wet7", "wet30"],
}
GROUPS = ("P", "O", "U", "W")
NOOWN = ("P", "U", "W")
MONOTONE_UP = {"lrain48", "lrain24", "logit_risk", "own_meanlog", "own_recent", "own_rate900", "wet7", "wet30"}
OUTCOMES = {"ecoli", "log_ecoli", "over", "ecoli_qual", "y"}


@lru_cache(maxsize=1)
def v1():
    """The frozen v1 file, for the wet weeks and the model settings. Refuses any other file."""
    if hashlib.sha256(V1.read_bytes()).hexdigest() != V1_SHA:
        raise RuntimeError("scripts/backtest_bench/candidates/ml_combined_v1.py is not the frozen v1")
    spec = importlib.util.spec_from_file_location("ml_combined_v1_frozen", V1)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def features_for(groups=GROUPS) -> list[str]:
    return [f for g in ("P", "O", "U", "W") if g in groups for f in FEATURES_BY_GROUP[g]]


# ------------------------------------------------------------------ the own record
def local_day(t) -> np.ndarray:
    """Local calendar day of each time, as days since 1970-01-01."""
    d = pd.to_datetime(pd.Series(t), utc=True).dt.tz_convert(TZ).dt.tz_localize(None).dt.normalize()
    return (d.to_numpy(dtype="datetime64[D]")).astype(np.int64)


def pooled_of(rows: pd.DataFrame) -> tuple[float, float]:
    """(share over 900, mean log10 count) of rows with outcomes."""
    e = rows["ecoli"].to_numpy(dtype=float)
    return float((e > 900).mean()), float(np.log10(np.clip(e, 1, None)).mean())


def own_record(target: pd.DataFrame, history: pd.DataFrame, pooled: tuple[float, float],
               lag_days: int = LAG_DAYS) -> pd.DataFrame:
    """Own-record features for each target row, from history rows at the same place (`bw_id`) whose local day is at
    least `lag_days` before the target's. History needs bw_id, sample_time and ecoli; targets need no outcome."""
    p0, mu0 = pooled
    out = pd.DataFrame({"own_meanlog": mu0, "own_recent": mu0, "own_rate900": p0, "own_n": 0.0},
                       index=target.index, dtype=float)
    if not len(target) or not len(history):
        return out
    tday = pd.Series(local_day(target["sample_time"]), index=target.index)
    h = pd.DataFrame({"bw_id": history["bw_id"].to_numpy(), "day": local_day(history["sample_time"]),
                      "yl": np.log10(np.clip(history["ecoli"].to_numpy(dtype=float), 1, None)),
                      "y9": (history["ecoli"].to_numpy(dtype=float) > 900).astype(float)})
    by_place = {k: g.sort_values("day", kind="stable") for k, g in h.groupby("bw_id")}
    for place, idx in target.groupby("bw_id").groups.items():
        g = by_place.get(place)
        if g is None:
            continue
        days, yl, y9 = g["day"].to_numpy(), g["yl"].to_numpy(), g["y9"].to_numpy()
        cl = np.concatenate([[0.0], np.cumsum(yl)])
        c9 = np.concatenate([[0.0], np.cumsum(y9)])
        n = np.searchsorted(days, tday.loc[idx].to_numpy() - lag_days, side="right")
        r0 = np.maximum(n - RECENT, 0)
        out.loc[idx, "own_meanlog"] = (cl[n] + SHRINK_M * mu0) / (n + SHRINK_M)
        out.loc[idx, "own_recent"] = (cl[n] - cl[r0] + SHRINK_M * mu0) / (n - r0 + SHRINK_M)
        out.loc[idx, "own_rate900"] = (c9[n] + SHRINK_M * p0) / (n + SHRINK_M)
        out.loc[idx, "own_n"] = np.log1p(n)
    return out


# ------------------------------------------------------------------ design and model
def design(rows: pd.DataFrame, own: pd.DataFrame, groups=GROUPS, root: Path | None = None) -> pd.DataFrame:
    cols = features_for(groups)
    X = pd.DataFrame(index=rows.index)
    for c in FEATURES_BY_GROUP["P"]:
        X[c] = pd.to_numeric(rows[c], errors="coerce").astype(float)
    for c in FEATURES_BY_GROUP["O"]:
        X[c] = own[c].to_numpy(dtype=float)
    X["lupstream"] = np.log1p(pd.to_numeric(rows["upstream"], errors="coerce").astype(float))
    if "W" in groups:
        X = X.join(v1().wet_weeks(rows, root))
    return X[cols]


def make_model(cols: list[str]) -> HistGradientBoostingClassifier:
    m, cfg = v1(), v1().CONFIG
    return HistGradientBoostingClassifier(
        loss="log_loss", learning_rate=m.LEARNING_RATE, max_iter=cfg["max_iter"], max_depth=cfg["max_depth"],
        min_samples_leaf=cfg["min_samples_leaf"], l2_regularization=m.L2, max_bins=m.MAX_BINS, early_stopping=False,
        monotonic_cst=[1 if c in MONOTONE_UP else 0 for c in cols], random_state=m.SEED)


def fit(rows: pd.DataFrame, groups=GROUPS, root: Path | None = None, lag_days: int = LAG_DAYS) -> dict:
    rows = rows.reset_index(drop=True)
    pooled = pooled_of(rows)
    X = design(rows, own_record(rows, rows, pooled, lag_days), tuple(groups), root)
    y = (rows["ecoli"].to_numpy(dtype=float) > 900).astype(int)
    clf = make_model(list(X.columns)).fit(X, y)
    return {"clf": clf, "pooled": pooled, "groups": tuple(groups), "columns": list(X.columns), "root": root,
            "lag_days": lag_days}


def predict(model: dict, rows: pd.DataFrame, history: pd.DataFrame, lag_days: int | None = None) -> np.ndarray:
    rows = rows.drop(columns=sorted(OUTCOMES & set(rows.columns))).reset_index(drop=True)
    own = own_record(rows, history, model["pooled"], model["lag_days"] if lag_days is None else lag_days)
    X = design(rows, own, model["groups"], model["root"])
    return model["clf"].predict_proba(X[model["columns"]])[:, 1]


# ------------------------------------------------------------------ export and a numpy evaluator
def export(model: dict) -> dict:
    """Trees, baseline, pooled figures and settings as plain JSON."""
    import sklearn
    clf = model["clf"]
    trees = []
    for (t,) in clf._predictors:
        nd = t.nodes
        if nd["is_categorical"].any():
            raise ValueError("categorical splits are not exported")
        trees.append({k: nd[f].tolist() for k, f in (("feature", "feature_idx"), ("threshold", "num_threshold"),
                                                      ("missing_left", "missing_go_to_left"), ("left", "left"),
                                                      ("right", "right"), ("leaf", "is_leaf"), ("value", "value"))})
    return {"version": VERSION, "v2_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "v1_sha256": V1_SHA, "sklearn": sklearn.__version__, "groups": list(model["groups"]),
            "columns": model["columns"], "pooled": list(model["pooled"]), "lag_days": model["lag_days"],
            "shrink_m": SHRINK_M, "recent": RECENT, "baseline": float(np.ravel(clf._baseline_prediction)[0]),
            "trees": trees}


def raw(m: dict, X: np.ndarray) -> np.ndarray:
    """Baseline plus the leaf value of every tree: left when x <= threshold, a missing value as the tree learned."""
    out = np.full(len(X), m["baseline"], dtype=float)
    for t in m["trees"]:
        node = np.zeros(len(X), dtype=int)
        feat, thr = np.asarray(t["feature"]), np.asarray(t["threshold"], dtype=float)
        miss, left, right = np.asarray(t["missing_left"], bool), np.asarray(t["left"]), np.asarray(t["right"])
        leaf, value = np.asarray(t["leaf"], bool), np.asarray(t["value"], dtype=float)
        for _ in range(64):
            live = ~leaf[node]
            if not live.any():
                break
            i = np.flatnonzero(live)
            x = X[i, feat[node[i]]]
            go_left = np.where(np.isnan(x), miss[node[i]], x <= thr[node[i]])
            node[i] = np.where(go_left, left[node[i]], right[node[i]])
        out += value[node]
    return out


def chance(m: dict, rows: pd.DataFrame, history: pd.DataFrame, lag_days: int | None = None,
           root: Path | None = None) -> np.ndarray:
    """An exported model's chance over 900 for target rows, the own record from `history`."""
    rows = rows.drop(columns=sorted(OUTCOMES & set(rows.columns))).reset_index(drop=True)
    own = own_record(rows, history, tuple(m["pooled"]), m["lag_days"] if lag_days is None else lag_days)
    X = design(rows, own, tuple(m["groups"]), root)[m["columns"]].to_numpy(dtype=float)
    return 1.0 / (1.0 + np.exp(-raw(m, X)))
