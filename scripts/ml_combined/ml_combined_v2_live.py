"""ml-combined-v2-live: ml-combined-v2 fitted on the rain production uses, so it can run in a live build
(docs/ML-COMBINED-V2-LIVE-2026-12.md).

Everything but two things comes from the frozen v2 file (refused at any other hash): the own record, the pooled
figures, the tree settings, the export and the tree walk.

1. Rain: every rain input is Open-Meteo's archive with no `models` parameter (`best_match`), read from cache-shaped
   cell files (`archive_<lat>_<lon>_<year>.parquet`, hour-ending labels in UTC) under `root`.
2. Wet weeks: wet7 (local days D-13 to D-7) and wet24 (D-30 to D-7), because a live build's forecast request holds
   31 past days. Missing under 90% hourly cover.

`own_state` summarises a place's record up to a cut-off as counts, sums and the last RECENT results, so a build can
carry it without the rows; `own_from_state` turns that state plus newer results into the own-record features, equal
to v2's `own_record` on the same history (tests/test_ml_combined_v2_live.py).
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
V2 = HERE / "ml_combined_v2.py"
V2_SHA = "3271a2c647c7dd1e8a749a221c9098e51ae8b550f8641d9ae73d9564134a791a"
VERSION = "ml-combined-v2-live"
WET_DAYS = (7, 24)
WET_LAG_DAYS = 7
MIN_COVER = 0.9
FEATURES_BY_GROUP = {
    "P": ["lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos"],
    "O": ["own_meanlog", "own_recent", "own_rate900", "own_n"],
    "U": ["lupstream"],
    "W": ["wet7", "wet24"],
}
GROUPS = ("P", "O", "U", "W")
MONOTONE_UP = {"lrain48", "lrain24", "logit_risk", "own_meanlog", "own_recent", "own_rate900", "wet7", "wet24"}


@lru_cache(maxsize=1)
def v2():
    """The frozen v2 file. Refuses any other."""
    if hashlib.sha256(V2.read_bytes()).hexdigest() != V2_SHA:
        raise RuntimeError("scripts/ml_combined/ml_combined_v2.py is not the frozen v2")
    spec = importlib.util.spec_from_file_location("ml_combined_v2_frozen", V2)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def features() -> list[str]:
    return [f for g in GROUPS for f in FEATURES_BY_GROUP[g]]


def best_match_root() -> Path:
    v = os.environ.get("ML_COMBINED_BEST_MATCH")
    if not v:
        raise SystemExit("set ML_COMBINED_BEST_MATCH to the folder of best_match cell files")
    return Path(v)


# ------------------------------------------------------------------ wet weeks (best_match)
def wet_weeks(rows: pd.DataFrame, root: Path) -> pd.DataFrame:
    """wet7 and wet24 (log1p mm) for rows with sample_time, lat and lon, from cell files under `root`."""
    v1 = v2().v1()
    out = pd.DataFrame(index=rows.index, columns=[f"wet{n}" for n in WET_DAYS], dtype=float)
    if not len(rows):
        return out
    st = pd.to_datetime(rows["sample_time"], utc=True)
    cells = [v1.cell_of(float(a), float(b)) for a, b in zip(rows["lat"], rows["lon"], strict=True)]
    bounds = {n: v1.window_bounds(st, n, WET_LAG_DAYS) for n in WET_DAYS}
    frame = pd.DataFrame({"cell": cells}, index=rows.index)
    for cell, idx in frame.groupby("cell").groups.items():
        years = set()
        for n in WET_DAYS:
            years |= set(bounds[n][0].loc[idx].dt.year) | set(bounds[n][1].loc[idx].dt.year)
        parts = [x for y in sorted(years) if (x := v1._cell_year(str(root), cell, int(y))) is not None]
        if not parts:
            continue
        series = pd.concat(parts)
        series.index = series.index.tz_localize(None)
        for n in WET_DAYS:
            a = bounds[n][0].loc[idx].dt.tz_localize(None).to_numpy()
            b = bounds[n][1].loc[idx].dt.tz_localize(None).to_numpy()
            tot, cover = v1.window_sums(series, a, b)
            out.loc[idx, f"wet{n}"] = np.where(cover >= MIN_COVER, np.log1p(tot), np.nan)
    return out


# ------------------------------------------------------------------ design, fit, export
def design(rows: pd.DataFrame, own: pd.DataFrame, root: Path) -> pd.DataFrame:
    X = pd.DataFrame(index=rows.index)
    for c in FEATURES_BY_GROUP["P"]:
        X[c] = pd.to_numeric(rows[c], errors="coerce").astype(float)
    for c in FEATURES_BY_GROUP["O"]:
        X[c] = own[c].to_numpy(dtype=float)
    X["lupstream"] = np.log1p(pd.to_numeric(rows["upstream"], errors="coerce").astype(float))
    X = X.join(wet_weeks(rows, root))
    return X[features()]


def make_model(cols: list[str]):
    from sklearn.ensemble import HistGradientBoostingClassifier
    m = v2().v1()
    cfg = m.CONFIG
    return HistGradientBoostingClassifier(
        loss="log_loss", learning_rate=m.LEARNING_RATE, max_iter=cfg["max_iter"], max_depth=cfg["max_depth"],
        min_samples_leaf=cfg["min_samples_leaf"], l2_regularization=m.L2, max_bins=m.MAX_BINS, early_stopping=False,
        monotonic_cst=[1 if c in MONOTONE_UP else 0 for c in cols], random_state=m.SEED)


def fit(rows: pd.DataFrame, root: Path) -> dict:
    v = v2()
    rows = rows.reset_index(drop=True)
    pooled = v.pooled_of(rows)
    X = design(rows, v.own_record(rows, rows, pooled, v.LAG_DAYS), root)
    y = (rows["ecoli"].to_numpy(dtype=float) > 900).astype(int)
    clf = make_model(list(X.columns)).fit(X, y)
    return {"clf": clf, "pooled": pooled, "columns": list(X.columns), "root": root, "lag_days": v.LAG_DAYS}


def predict(model: dict, rows: pd.DataFrame, history: pd.DataFrame) -> np.ndarray:
    v = v2()
    rows = rows.drop(columns=sorted(v.OUTCOMES & set(rows.columns))).reset_index(drop=True)
    own = v.own_record(rows, history, model["pooled"], model["lag_days"])
    return model["clf"].predict_proba(design(rows, own, model["root"])[model["columns"]])[:, 1]


def export(model: dict) -> dict:
    v = v2()
    out = v.export({**model, "groups": GROUPS})
    out.update({"version": VERSION, "candidate_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "v2_sha256": V2_SHA, "rain": "Open-Meteo archive, no models parameter (best_match)",
                "wet": {"days": list(WET_DAYS), "lag_days": WET_LAG_DAYS, "min_cover": MIN_COVER}})
    return out


def chance_X(m: dict, X: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-v2().raw(m, X)))


# ------------------------------------------------------------------ the own record as carried state
def own_state(history: pd.DataFrame, recent: int) -> dict[str, dict]:
    """Per place: the number of results, the sum of log10 counts, the number over 900, the last `recent` results as
    [local day, log10, over] in v2's order (by day, stable), and the last day."""
    v = v2()
    h = pd.DataFrame({"bw_id": history["bw_id"].to_numpy(), "day": v.local_day(history["sample_time"]),
                      "yl": np.log10(np.clip(history["ecoli"].to_numpy(dtype=float), 1, None)),
                      "y9": (history["ecoli"].to_numpy(dtype=float) > 900).astype(float)})
    out = {}
    for place, g in h.groupby("bw_id"):
        g = g.sort_values("day", kind="stable")
        tail = g.tail(recent)
        out[str(place)] = {"n": int(len(g)), "sum_log": float(g["yl"].sum()), "n_over": int(g["y9"].sum()),
                           "last": [[int(d), float(a), int(b)] for d, a, b in zip(tail["day"], tail["yl"], tail["y9"],
                                                                                  strict=True)],
                           "last_day": int(g["day"].max())}
    return out


def own_from_state(state: dict | None, newer: list[tuple[int, float]], day: int, pooled: tuple[float, float],
                   lag_days: int, shrink_m: float, recent: int) -> dict[str, float]:
    """Own-record features for a place on local day `day`, from its carried state (every result up to its cut-off;
    all of them older than `day - lag_days` by the time it is used) and `newer` results as (local day, E. coli),
    of which those on or before `day - lag_days` and after the state's last day count."""
    p0, mu0 = pooled
    n, s, k = (state["n"], state["sum_log"], state["n_over"]) if state else (0, 0.0, 0)
    last = [(d, a) for d, a, _ in state["last"]] if state else []
    if state and state["last_day"] > day - lag_days:
        raise ValueError("the carried state holds results inside the lag")
    for d, e in sorted(newer, key=lambda x: x[0]):
        if d > day - lag_days or (state and d <= state["last_day"]):
            continue   # inside the lag, or already in the carried state
        a = float(np.log10(max(float(e), 1.0)))
        n, s, k = n + 1, s + a, k + (float(e) > 900)
        last.append((d, a))
    tail = [a for _, a in last[-recent:]]
    return {"own_meanlog": (s + shrink_m * mu0) / (n + shrink_m),
            "own_recent": (sum(tail) + shrink_m * mu0) / (len(tail) + shrink_m),
            "own_rate900": (k + shrink_m * p0) / (n + shrink_m),
            "own_n": float(np.log1p(n))}
