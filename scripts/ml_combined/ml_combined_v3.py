"""ml-combined-v3: a river model for telling one day from another at a place (docs/ML-COMBINED-V3-2026-12.md).

What differs from ml-combined-v2-live (whose frozen file and code it reuses for the own record, the wet weeks, the
tree settings and the tree walk):

1. Target. The day's log10 E. coli minus the place's usual level (v2's `own_meanlog`: the mean log10 of the place's
   results at least 7 local days old, shrunk toward the fit's pooled mean with m = 10), predicted as a number by
   gradient-boosted regression trees. The chance over 900 is derived from that prediction and the spread of
   out-of-fold residuals, by the place's number of earlier results: P = Phi((usual + prediction - log10 900) / sigma).
2. River level at the gauge the build picks for the place (flows.station_pick), as the build's index
   ((level - typical low) / (typical high - typical low)): the latest reading at least an hour before issue
   (`lv_now`), its change over 24 and 48 hours (`lv_d24`, `lv_d48`), and the highest reading in the 48 hours
   (`lv_max48`). Level, not flow: see the record, "Live-ability".
3. Sunshine and air temperature at the place's 0.1 degree cell from Open-Meteo (best_match): shortwave radiation
   summed over the 24 and 48 hours before issue (`sw24`, `sw48`, MJ/m2) and the mean air temperature over the 24
   hours (`t24`).

A missing input is a missing value, which the trees route as they learned. Nothing reads a row's own outcome or a
later one: the own record takes results at least 7 local days old.
"""
from __future__ import annotations

import hashlib
import importlib.util
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LIVE = HERE / "ml_combined_v2_live.py"
LIVE_SHA = "455f86a3588c32ae00c12e0751e8f6fed5930b991a69ac2c851aa7cdc2cd5821"   # docs/ml-combined/v2-live/freeze.json
VERSION = "ml-combined-v3"
LOG900 = float(np.log10(900.0))

FEATURES_BY_GROUP = {
    "P": ["lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos"],
    "O": ["own_meanlog", "own_recent", "own_rate900", "own_n"],
    "U": ["lupstream"],
    "W": ["wet7", "wet24"],
    "L": ["lv_now", "lv_d24", "lv_d48", "lv_max48"],
    "S": ["sw24", "sw48"],
    "T": ["t24"],
}
ALL_GROUPS = ("P", "O", "U", "W", "L", "S", "T")
MONOTONE_UP = {"lrain48", "lrain24", "logit_risk", "wet7", "wet24"}
SIGMA_BANDS = (0, 1, 10, 30)          # earlier results: none, 1 to 9, 10 to 29, 30 or more
SIGMA_FOLDS = 5

# Level: the reading used as "now" is the latest at or before issue minus LEVEL_DELAY_H and at most LEVEL_MAX_AGE_H
# older than that; the readings 24 and 48 hours before it are the latest at or before those times and at most
# LEVEL_GAP_H older.
LEVEL_DELAY_H = 1.0
LEVEL_MAX_AGE_H = 6.0
LEVEL_GAP_H = 2.0
WEATHER_MIN_HOURS = 22               # of 24 (and 44 of 48) hourly values, or the window is missing


@lru_cache(maxsize=1)
def live():
    """ml-combined-v2-live's candidate file (which itself refuses any v2 file but the frozen one)."""
    spec = importlib.util.spec_from_file_location("ml_combined_v2_live_for_v3", LIVE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if hashlib.sha256(LIVE.read_bytes()).hexdigest() != LIVE_SHA:
        raise RuntimeError("scripts/ml_combined/ml_combined_v2_live.py is not the frozen v2-live candidate")
    return mod


def v2():
    return live().v2()


def features(groups=ALL_GROUPS) -> list[str]:
    return [f for g in ALL_GROUPS if g in groups for f in FEATURES_BY_GROUP[g]]


# ------------------------------------------------------------------ level
def to_ns(x) -> np.ndarray:
    """Times as int64 nanoseconds since the epoch, UTC, whatever resolution pandas parsed them at (pandas 3 parses
    to microseconds)."""
    t = pd.to_datetime(x, utc=True)
    if isinstance(t, pd.Series):
        return t.dt.as_unit("ns").astype("int64").to_numpy()
    return pd.DatetimeIndex(t).as_unit("ns").asi8


def index_of(level_m, low: float, high: float) -> np.ndarray:
    return (np.asarray(level_m, dtype=float) - low) / (high - low)


def level_at(times_ns: np.ndarray, idx: np.ndarray, t_ns: np.ndarray, max_age_h: float) -> tuple[np.ndarray, np.ndarray]:
    """The latest reading at or before each t, if at most max_age_h older: (value, its time); nan and -1 if none.
    `times_ns` sorted ascending."""
    k = np.searchsorted(times_ns, t_ns, side="right") - 1
    ok = k >= 0
    kk = np.where(ok, k, 0)
    ok &= (t_ns - times_ns[kk]) <= max_age_h * 3600e9
    return np.where(ok, idx[kk], np.nan), np.where(ok, times_ns[kk], -1)


def level_features(times_ns: np.ndarray, idx: np.ndarray, issue_ns: np.ndarray) -> pd.DataFrame:
    """lv_now, lv_d24, lv_d48, lv_max48 for each issue time, from one gauge's readings as index values. Used for the
    archive rows and, with a live gauge's recent readings, by a live logger."""
    o = np.argsort(times_ns, kind="stable")
    times_ns, idx = np.asarray(times_ns, dtype=np.int64)[o], np.asarray(idx, dtype=float)[o]
    keep = np.isfinite(idx)
    times_ns, idx = times_ns[keep], idx[keep]
    issue_ns = np.asarray(issue_ns, dtype=np.int64)
    out = pd.DataFrame({c: np.full(len(issue_ns), np.nan) for c in FEATURES_BY_GROUP["L"]})
    if not len(times_ns) or not len(issue_ns):
        return out
    now, t0 = level_at(times_ns, idx, issue_ns - int(LEVEL_DELAY_H * 3600e9), LEVEL_MAX_AGE_H)
    has = t0 >= 0
    t0 = np.where(has, t0, 0)
    v24, _ = level_at(times_ns, idx, t0 - int(24 * 3600e9), LEVEL_GAP_H)
    v48, _ = level_at(times_ns, idx, t0 - int(48 * 3600e9), LEVEL_GAP_H)
    out["lv_now"] = now
    out["lv_d24"] = np.where(has, now - v24, np.nan)
    out["lv_d48"] = np.where(has, now - v48, np.nan)
    # highest reading in (t0 - 48 h, t0]
    cmax = np.full(len(issue_ns), np.nan)
    lo = np.searchsorted(times_ns, t0 - int(48 * 3600e9), side="right")
    hi = np.searchsorted(times_ns, t0, side="right")
    for i in np.flatnonzero(has & (hi > lo)):
        cmax[i] = idx[lo[i]:hi[i]].max()
    out["lv_max48"] = cmax
    return out


def archive_level(rows: pd.DataFrame, gauges: pd.DataFrame, root: Path) -> pd.DataFrame:
    """Level features for rows (bw_id, sample_time) from the EA Hydrology 15-minute files under `root`
    (`<measure>_<year>.parquet`: time, level_m, quality). `gauges` has place, hy_measure, typical_low, typical_high.
    Readings marked Suspect are left out."""
    out = pd.DataFrame(np.nan, index=rows.index, columns=FEATURES_BY_GROUP["L"])
    g = gauges.set_index("place")
    st = pd.to_datetime(rows["sample_time"], utc=True)
    for place, ix in rows.groupby("bw_id").groups.items():
        if place not in g.index:
            continue
        r = g.loc[place]
        if not isinstance(r["hy_measure"], str) or not (r["typical_high"] > r["typical_low"]):
            continue
        years = sorted(set(st.loc[ix].dt.year))
        parts = [pd.read_parquet(p) for y in years if (p := root / f"{r['hy_measure']}_{y}.parquet").exists()]
        if not parts:
            continue
        s = pd.concat(parts, ignore_index=True)
        s = s[(s["quality"].astype(str) != "Suspect") & np.isfinite(s["level_m"])]
        if not len(s):
            continue
        f = level_features(to_ns(s["time"]), index_of(s["level_m"], float(r["typical_low"]), float(r["typical_high"])),
                           to_ns(st.loc[ix]))
        out.loc[ix, :] = f.to_numpy()
    return out


# ------------------------------------------------------------------ weather
def weather_features(times_ns: np.ndarray, sw: np.ndarray, t2m: np.ndarray, issue_ns: np.ndarray) -> pd.DataFrame:
    """sw24, sw48 (MJ/m2: hourly mean W/m2 x 3600 / 1e6, summed) and t24 (degrees C, mean) over the hours labelled in
    (issue - n h, issue], from one cell's hourly series (labels at the end of each hour, as Open-Meteo's)."""
    o = np.argsort(times_ns, kind="stable")
    times_ns, sw, t2m = np.asarray(times_ns, dtype=np.int64)[o], np.asarray(sw, float)[o], np.asarray(t2m, float)[o]
    issue_ns = np.asarray(issue_ns, dtype=np.int64)
    out = {}
    for name, vals, hours, how in (("sw24", sw, 24, "sum"), ("sw48", sw, 48, "sum"), ("t24", t2m, 24, "mean")):
        ok = np.isfinite(vals)
        c = np.concatenate([[0.0], np.cumsum(np.where(ok, vals, 0.0))])
        n = np.concatenate([[0], np.cumsum(ok)])
        hi = np.searchsorted(times_ns, issue_ns, side="right")
        lo = np.searchsorted(times_ns, issue_ns - int(hours * 3600e9), side="right")
        tot, cnt = c[hi] - c[lo], n[hi] - n[lo]
        need = WEATHER_MIN_HOURS * hours / 24
        v = tot * 3600 / 1e6 if how == "sum" else tot / np.maximum(cnt, 1)
        out[name] = np.where(cnt >= need, v, np.nan)
    return pd.DataFrame(out)


def archive_weather(rows: pd.DataFrame, root: Path) -> pd.DataFrame:
    """Weather features for rows (lat, lon, sample_time) from `weather_<cell>_<year>.parquet` files under `root`."""
    from dipcast.ingest.rainfall import cell_key, grid_cell
    out = pd.DataFrame(np.nan, index=rows.index, columns=FEATURES_BY_GROUP["S"] + FEATURES_BY_GROUP["T"])
    st = pd.to_datetime(rows["sample_time"], utc=True)
    la, lo = grid_cell(rows["lat"].to_numpy(float), rows["lon"].to_numpy(float))
    key = pd.Series([cell_key(float(a), float(b)) for a, b in zip(la, lo, strict=True)], index=rows.index)
    for cell, ix in key.groupby(key).groups.items():
        years = sorted(set(st.loc[ix].dt.year))
        parts = [pd.read_parquet(p) for y in years if (p := root / f"weather_{cell}_{y}.parquet").exists()]
        if not parts:
            continue
        s = pd.concat(parts, ignore_index=True)
        f = weather_features(to_ns(s["time"]), s["sw_wm2"].to_numpy(), s["t2m_c"].to_numpy(), to_ns(st.loc[ix]))
        out.loc[ix, :] = f[out.columns].to_numpy()
    return out


# ------------------------------------------------------------------ design, fit
def design(rows: pd.DataFrame, own: pd.DataFrame, roots: dict, groups=ALL_GROUPS, gauges: pd.DataFrame | None = None,
           extra: pd.DataFrame | None = None) -> pd.DataFrame:
    """Every feature of `groups`. `roots`: {"rain": best_match cell files, "level": level files, "weather": weather
    files}. `extra` may carry L, S or T columns already built (a live logger's), used in place of the archive."""
    lv = live()
    X = pd.DataFrame(index=rows.index)
    for c in FEATURES_BY_GROUP["P"]:
        X[c] = pd.to_numeric(rows[c], errors="coerce").astype(float)
    for c in FEATURES_BY_GROUP["O"]:
        X[c] = own[c].to_numpy(dtype=float)
    X["lupstream"] = np.log1p(pd.to_numeric(rows["upstream"], errors="coerce").astype(float))
    if "W" in groups:
        X = X.join(lv.wet_weeks(rows, Path(roots["rain"])))
    if extra is not None:
        X = X.join(extra[[c for c in extra.columns if c not in X.columns]])
    if "L" in groups and "lv_now" not in X:
        X = X.join(archive_level(rows, gauges, Path(roots["level"])))
    if ("S" in groups or "T" in groups) and "sw24" not in X:
        X = X.join(archive_weather(rows, Path(roots["weather"])))
    return X[features(groups)]


def make_model(cols: list[str], settings: dict | None = None):
    from sklearn.ensemble import HistGradientBoostingRegressor
    m = v2().v1()
    cfg = {**m.CONFIG, **(settings or {})}
    return HistGradientBoostingRegressor(
        loss="squared_error", learning_rate=cfg.get("learning_rate", m.LEARNING_RATE), max_iter=cfg["max_iter"],
        max_depth=cfg["max_depth"], min_samples_leaf=cfg["min_samples_leaf"], l2_regularization=m.L2,
        max_bins=m.MAX_BINS, early_stopping=False, monotonic_cst=[1 if c in MONOTONE_UP else 0 for c in cols],
        random_state=m.SEED)


def band_of(n_raw: np.ndarray) -> np.ndarray:
    return np.searchsorted(np.asarray(SIGMA_BANDS[1:]), np.asarray(n_raw, dtype=float), side="right")


def own_and_target(rows: pd.DataFrame, history: pd.DataFrame, pooled) -> tuple[pd.DataFrame, np.ndarray]:
    v = v2()
    own = v.own_record(rows, history, pooled, v.LAG_DAYS)
    y = np.log10(np.clip(rows["ecoli"].to_numpy(dtype=float), 1, None)) - own["own_meanlog"].to_numpy()
    return own, y


def fit(rows: pd.DataFrame, roots: dict, gauges: pd.DataFrame | None, groups=ALL_GROUPS, settings: dict | None = None,
        folds: pd.Series | None = None, X: pd.DataFrame | None = None) -> dict:
    """Fit on rows with outcomes (each row's own record from the same rows, 7 days earlier or more). Sigma by band
    from out-of-fold residuals over `folds` (a group label per row; river system), SIGMA_FOLDS groups."""
    v = v2()
    rows = rows.reset_index(drop=True)
    pooled = v.pooled_of(rows)
    own, y = own_and_target(rows, rows, pooled)
    if X is None:
        X = design(rows, own, roots, groups, gauges)
    else:   # built beforehand: the own record is this fit's (its pooled figures)
        X = X.reset_index(drop=True).copy()
        for c in FEATURES_BY_GROUP["O"]:
            X[c] = own[c].to_numpy(dtype=float)
    X = X[features(groups)]
    clf = make_model(list(X.columns), settings).fit(X, y)
    sig = {}
    if folds is not None:
        res = np.full(len(rows), np.nan)
        for tr, te in group_folds(folds.reset_index(drop=True), SIGMA_FOLDS):
            m = make_model(list(X.columns), settings).fit(X.iloc[tr], y[tr])
            res[te] = y[te] - m.predict(X.iloc[te])
        b = band_of(np.expm1(own["own_n"].to_numpy()))
        sig = {int(k): float(np.sqrt(np.nanmean(res[b == k] ** 2))) for k in range(len(SIGMA_BANDS))}
    return {"clf": clf, "pooled": pooled, "groups": tuple(groups), "columns": list(X.columns), "sigma": sig,
            "settings": settings or {}, "lag_days": v.LAG_DAYS}


def group_folds(groups: pd.Series, k: int) -> list[tuple[np.ndarray, np.ndarray]]:
    """k folds of whole groups, groups in the order of SHA-256 of their label, dealt to the fold with fewest rows."""
    sizes = groups.value_counts()
    order = sorted(sizes.index, key=lambda g: hashlib.sha256(str(g).encode()).hexdigest())
    fold_rows, fold_of = [0] * k, {}
    for g in order:
        f = int(np.argmin(fold_rows))
        fold_of[g] = f
        fold_rows[f] += int(sizes[g])
    lab = groups.map(fold_of).to_numpy()
    return [(np.flatnonzero(lab != f), np.flatnonzero(lab == f)) for f in range(k)]


def chance_from(mu: np.ndarray, n_raw: np.ndarray, sigma: dict) -> np.ndarray:
    from scipy.stats import norm
    s = np.array([sigma[int(b)] if not isinstance(next(iter(sigma)), str) else sigma[str(int(b))]
                  for b in band_of(n_raw)])
    return norm.cdf((np.asarray(mu, float) - LOG900) / s)


def predict(model: dict, rows: pd.DataFrame, history: pd.DataFrame, roots: dict, gauges: pd.DataFrame | None,
            X: pd.DataFrame | None = None) -> pd.DataFrame:
    """Predicted log10 count, usual level and chance over 900 for target rows (no outcomes read), own record from
    `history`."""
    v = v2()
    target = rows.drop(columns=sorted(v.OUTCOMES & set(rows.columns))).reset_index(drop=True)
    own = v.own_record(target, history, model["pooled"], model["lag_days"])
    if X is None:
        X = design(target, own, roots, model["groups"], gauges)
    else:
        X = X.reset_index(drop=True).copy()
        for c in FEATURES_BY_GROUP["O"]:
            X[c] = own[c].to_numpy(dtype=float)
    dev = model["clf"].predict(X[model["columns"]])
    mu = own["own_meanlog"].to_numpy() + dev
    n_raw = np.expm1(own["own_n"].to_numpy())
    return pd.DataFrame({"usual": own["own_meanlog"].to_numpy(), "deviation": dev, "mu": mu, "own_n": n_raw,
                         "chance": chance_from(mu, n_raw, model["sigma"])})


# ------------------------------------------------------------------ export and the numpy evaluator
def export(model: dict) -> dict:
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
    v = v2()
    return {"version": VERSION, "candidate_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "v2_live_candidate_sha256": hashlib.sha256(LIVE.read_bytes()).hexdigest(), "sklearn": sklearn.__version__,
            "target": "log10 E. coli minus own_meanlog (squared error)", "groups": list(model["groups"]),
            "columns": model["columns"], "pooled": list(model["pooled"]), "lag_days": model["lag_days"],
            "shrink_m": v.SHRINK_M, "recent": v.RECENT, "sigma_bands": list(SIGMA_BANDS),
            "sigma": {str(k): s for k, s in model["sigma"].items()}, "settings": model["settings"],
            "level": {"delay_h": LEVEL_DELAY_H, "max_age_h": LEVEL_MAX_AGE_H, "gap_h": LEVEL_GAP_H},
            "weather_min_hours": WEATHER_MIN_HOURS, "log900": LOG900,
            "baseline": float(np.ravel(clf._baseline_prediction)[0]), "trees": trees}


def deviation_X(m: dict, X: np.ndarray) -> np.ndarray:
    return v2().raw(m, X)
