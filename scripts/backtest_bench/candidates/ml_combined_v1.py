"""ml-combined-v1: one gradient-boosted tree model for P(E. coli > 900) on every signal cached at issue time
(docs/ML-COMBINED-2026-12.md).

Self-contained, so its SHA-256 freezes everything it does. `fit(rows)` and `predict(model, rows)` follow the bench's
contract (scripts/backtest_bench/bench.py). Feature groups:

- P, production's inputs, from the bench row: lrain48, lrain24, logit_risk, lake, doy_sin, doy_cos, sm (rivers).
- S, the site: its share over 900 and its mean log10 count, shrunk toward the pooled figures with m = 10, from the
  training rows only (inside `fit`, each training row's figures leave out its own season); log1p of the number of
  monitored overflows upstream.
- L, last sample: the bench's prev_over_3d.
- W, wet weeks: ERA5-Land rain over the 7 and the 30 whole local days ending WET_LAG_DAYS days before the sample day,
  log1p mm, missing below 90% of hours. Read from the bulk ERA5-Land cell files (#702), never fetched.

Nothing here reads an outcome at prediction: `predict` gets rows without outcome columns and uses only the columns
in FEATURES plus position and time. ERA5-Land hours are labelled at the end of the hour they sum (Open-Meteo's
convention, which #702's conversion follows), so a window (start, end] holds only rain that fell before `end`.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

# ------------------------------------------------------------------ settings (chosen on dev; frozen in the record)
CONFIG = {"max_depth": 3, "max_iter": 100, "min_samples_leaf": 30, "monotonic": True}   # dev.json, 14 Dec 2026
GROUPS = ("P", "S", "W")   # L dropped on dev: with S and W in, it did not lower the dev Brier
LEARNING_RATE, L2, MAX_BINS, SEED = 0.05, 1.0, 64, 20261214
SHRINK_M = 10
WET_LAG_DAYS = 7            # a window ends at the local midnight that starts day D-(WET_LAG_DAYS-1)
WET_DAYS = (7, 30)
MIN_COVER = 0.9
GRID = 0.1
TZ = "Europe/London"

FEATURES_BY_GROUP = {
    "P": ["lrain48", "lrain24", "logit_risk", "lake", "doy_sin", "doy_cos", "sm"],
    "S": ["site_rate900", "site_meanlog", "lupstream"],
    "L": ["prev_over_3d"],
    "W": ["wet7", "wet30"],
}
MONOTONE_UP = {"lrain48", "lrain24", "logit_risk", "sm", "site_rate900", "site_meanlog", "prev_over_3d", "wet7",
               "wet30"}
# Outcomes, and columns set after the season or at the sample: never a feature.
FORBIDDEN = {"ecoli", "log_ecoli", "over", "ecoli_qual", "ie", "ie_qual", "prev_over_3d_raw", "classification",
             "discountable", "abnormal_weather", "prior_reads", "part"}


def features_for(groups=GROUPS) -> list[str]:
    return [f for g in ("P", "S", "L", "W") if g in groups for f in FEATURES_BY_GROUP[g]]


# ------------------------------------------------------------------ wet weeks (ERA5-Land)
def era5land_root() -> Path:
    return Path(os.environ.get("ML_COMBINED_ERA5LAND", Path.home() / "dipcast-scratch" / "era5land" / "cache" / "rain"))


def cell_of(lat: float, lon: float) -> str:
    a = round(round(lat / GRID) * GRID, 3) + 0.0
    b = round(round(lon / GRID) * GRID, 3) + 0.0
    return f"{a:.3f}_{b:.3f}"


@lru_cache(maxsize=256)
def _cell_year(root: str, cell: str, year: int) -> pd.Series | None:
    p = Path(root) / f"archive_{cell}_{year}.parquet"
    if not p.exists():
        return None
    d = pd.read_parquet(p, columns=["time", "precip_mm"])
    return pd.Series(d["precip_mm"].to_numpy(dtype=float), index=pd.DatetimeIndex(d["time"]).tz_convert("UTC"))


def window_bounds(sample_time: pd.Series, days: int, lag: int = WET_LAG_DAYS) -> tuple[pd.Series, pd.Series]:
    """(start, end] in UTC of the `days` whole local days ending `lag` days before the sample's local day: for lag 7
    and 7 days, days D-13 to D-7 inclusive, i.e. from local midnight starting D-13 to local midnight starting D-6."""
    day = sample_time.dt.tz_convert(TZ).dt.tz_localize(None).dt.normalize()
    end = (day - pd.Timedelta(days=lag - 1)).dt.tz_localize(TZ).dt.tz_convert("UTC")
    start = (day - pd.Timedelta(days=lag - 1 + days)).dt.tz_localize(TZ).dt.tz_convert("UTC")
    return start, end


def window_sums(series: pd.Series, start: np.ndarray, end: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Sum and share of hours with a value over (start, end] for each pair, from an hourly series labelled at the end
    of each hour."""
    s = series.sort_index()
    s = s[~s.index.duplicated(keep="first")]
    t = s.index.as_unit("ns").asi8
    v = s.to_numpy(dtype=float)
    cs = np.concatenate([[0.0], np.cumsum(np.nan_to_num(v, nan=0.0))])
    cn = np.concatenate([[0], np.cumsum(~np.isnan(v))])
    i1 = np.searchsorted(t, end.astype("datetime64[ns]").astype(np.int64), side="right")
    i0 = np.searchsorted(t, start.astype("datetime64[ns]").astype(np.int64), side="right")
    hours = (end - start) / np.timedelta64(1, "h")
    return cs[i1] - cs[i0], (cn[i1] - cn[i0]) / hours


def wet_weeks(rows: pd.DataFrame, root: Path | None = None) -> pd.DataFrame:
    root = str(root or era5land_root())
    out = pd.DataFrame(index=rows.index, columns=[f"wet{n}" for n in WET_DAYS], dtype=float)
    if not len(rows):
        return out
    st = pd.to_datetime(rows["sample_time"])
    cells = [cell_of(float(a), float(b)) for a, b in zip(rows["lat"], rows["lon"], strict=True)]
    bounds = {n: window_bounds(st, n) for n in WET_DAYS}
    frame = pd.DataFrame({"cell": cells}, index=rows.index)
    for cell, idx in frame.groupby("cell").groups.items():
        years = set()
        for n in WET_DAYS:
            years |= set(bounds[n][0].loc[idx].dt.year) | set(bounds[n][1].loc[idx].dt.year)
        parts = [x for y in sorted(years) if (x := _cell_year(root, cell, int(y))) is not None]
        if not parts:
            continue
        series = pd.concat(parts)
        series.index = series.index.tz_localize(None)   # UTC throughout
        for n in WET_DAYS:
            a = bounds[n][0].loc[idx].dt.tz_localize(None).to_numpy()
            b = bounds[n][1].loc[idx].dt.tz_localize(None).to_numpy()
            tot, cover = window_sums(series, a, b)
            out.loc[idx, f"wet{n}"] = np.where(cover >= MIN_COVER, np.log1p(tot), np.nan)
    return out


# ------------------------------------------------------------------ the site
def site_table(rows: pd.DataFrame, pooled: tuple[float, float] | None = None) -> tuple[pd.DataFrame, tuple]:
    y9 = (rows["ecoli"].to_numpy(dtype=float) > 900).astype(float)
    yl = rows["log_ecoli"].to_numpy(dtype=float)
    p0, mu0 = pooled if pooled is not None else (float(y9.mean()), float(yl.mean()))
    g = pd.DataFrame({"bw_id": rows["bw_id"].to_numpy(), "y9": y9, "yl": yl}).groupby("bw_id").agg(
        k=("y9", "sum"), s=("yl", "sum"), n=("y9", "size"))
    tab = pd.DataFrame({"site_rate900": (g["k"] + SHRINK_M * p0) / (g["n"] + SHRINK_M),
                        "site_meanlog": (g["s"] + SHRINK_M * mu0) / (g["n"] + SHRINK_M)})
    return tab, (p0, mu0)


def attach_site(rows: pd.DataFrame, tab: pd.DataFrame, pooled: tuple[float, float]) -> pd.DataFrame:
    out = pd.DataFrame(index=rows.index)
    out["site_rate900"] = rows["bw_id"].map(tab["site_rate900"]).fillna(pooled[0]).to_numpy(dtype=float)
    out["site_meanlog"] = rows["bw_id"].map(tab["site_meanlog"]).fillna(pooled[1]).to_numpy(dtype=float)
    return out


def site_out_of_season(rows: pd.DataFrame) -> pd.DataFrame:
    """For training rows: each row's site figures, and the pooled figures, from the other seasons' rows only. With a
    single season there are no other rows, and every row gets that season's pooled figures."""
    parts = []
    for season, g in rows.groupby("season"):
        rest = rows[rows["season"] != season]
        tab, pooled = site_table(rest if len(rest) else g)
        parts.append(attach_site(g, tab if len(rest) else tab.iloc[:0], pooled))
    return pd.concat(parts).loc[rows.index]


# ------------------------------------------------------------------ design matrix
def design(rows: pd.DataFrame, site: pd.DataFrame, groups=GROUPS, root: Path | None = None) -> pd.DataFrame:
    cols = features_for(groups)
    assert not (set(cols) & FORBIDDEN)
    X = pd.DataFrame(index=rows.index)
    for c in FEATURES_BY_GROUP["P"]:
        X[c] = pd.to_numeric(rows[c], errors="coerce").astype(float) if c in rows else np.nan
    X["site_rate900"], X["site_meanlog"] = site["site_rate900"], site["site_meanlog"]
    X["lupstream"] = np.log1p(pd.to_numeric(rows["upstream"], errors="coerce").astype(float))
    X["prev_over_3d"] = pd.to_numeric(rows["prev_over_3d"], errors="coerce").astype(float)
    if "W" in groups:
        X = X.join(wet_weeks(rows, root))
    return X[cols]


def make_model(cols: list[str], config: dict) -> HistGradientBoostingClassifier:
    mono = [1 if (config["monotonic"] and c in MONOTONE_UP) else 0 for c in cols]
    return HistGradientBoostingClassifier(
        loss="log_loss", learning_rate=LEARNING_RATE, max_iter=config["max_iter"], max_depth=config["max_depth"],
        min_samples_leaf=config["min_samples_leaf"], l2_regularization=L2, max_bins=MAX_BINS, early_stopping=False,
        monotonic_cst=mono, random_state=SEED)


def fit(rows: pd.DataFrame, config: dict | None = None, groups=None, root: Path | None = None) -> dict:
    config, groups = config or CONFIG, tuple(groups or GROUPS)
    rows = rows.reset_index(drop=True)
    X = design(rows, site_out_of_season(rows), groups, root)
    y = (rows["ecoli"].to_numpy(dtype=float) > 900).astype(int)
    clf = make_model(list(X.columns), config).fit(X, y)
    tab, pooled = site_table(rows)
    return {"clf": clf, "site": tab, "pooled": pooled, "groups": groups, "config": config, "columns": list(X.columns),
            "root": root}


def predict(model: dict, rows: pd.DataFrame) -> dict[str, np.ndarray]:
    rows = rows.drop(columns=sorted(FORBIDDEN & set(rows.columns))).reset_index(drop=True)
    X = design(rows, attach_site(rows, model["site"], model["pooled"]), model["groups"], model["root"])
    return {"p900": model["clf"].predict_proba(X[model["columns"]])[:, 1]}
