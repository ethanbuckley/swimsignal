"""SPILL-CHANGE scoring core (docs/SPILL-CHANGE-2026-12.md). Hashed into the frozen file: change it and the held-out
step refuses to run. Pure functions over the EA annual returns; reads and writes nothing itself.

An overflow's expected spill count in a past year T, from its own two base years (T-2, T-1) and how other overflows'
counts changed between those years and T:
  R0  no weather:      E = (b + 0.5) / 2
  R1  company-wide:    E = (b + 0.5) * S_T / S_B over every other scored overflow of the same company
  C   nearby overflows: the same ratio over scored overflows within r km (or the m nearest if fewer), excluding itself
A hindcast of a past year: it uses other overflows' year-T counts, so it says nothing about a future year.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats
from scipy.spatial import cKDTree

PSEUDO = 0.5
USABLE_PCT = 90.0
GRID = ((10, 10), (10, 30), (20, 10), (20, 30), (40, 10), (40, 30))   # (r km, m peers)
DEV_TARGETS = (2023, 2024)
HELDOUT = 2025
SEED = 20261220
CLUSTER_KM = 50.0
N_BOOT = 2000
N_DRAWS = 20000
MIN_PLACE = 3
MODELS = ("R0", "R1", "C")
K_BINS = (0.0, 2.0, 10.0, 40.0)   # amendment A1: one k per band of the expectation, lower edges


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """The statement's cleaning rules 1 to 3. Returns one row per (site_id, year) and counts of what was dropped."""
    df = raw[raw["site_id"].notna()].copy()
    n_no_id = len(raw) - len(df)
    df = df[(df["has_data"] == 1) & df["spills"].notna()]
    dup = df.duplicated(["site_id", "year"], keep=False)
    ambiguous = df.loc[dup, ["site_id", "year"]].drop_duplicates()
    df = df[~dup].copy()
    df["year"] = df["year"].astype(int)
    keep = ["site_id", "company", "year", "site_name", "spills", "spill_hours", "edm_operational_pct",
            "ngr_easting", "ngr_northing"]
    return df[keep].reset_index(drop=True), {"rows_in": int(len(raw)), "no_site_id": int(n_no_id),
                                             "ambiguous_overflow_years": int(len(ambiguous)),
                                             "rows_out": int(len(df))}


def ambiguous_pairs(raw: pd.DataFrame) -> set[tuple[str, int]]:
    df = raw[raw["site_id"].notna() & (raw["has_data"] == 1) & raw["spills"].notna()]
    d = df[df.duplicated(["site_id", "year"], keep=False)]
    return {(s, int(y)) for s, y in zip(d["site_id"], d["year"])}


def panel(c: pd.DataFrame, target: int) -> pd.DataFrame:
    """Overflows usable in T-2, T-1 and T (monitor 90%+ each year) with a position in T. Index site_id; columns
    company, x_km, y_km, o (count in T), b (summed count in the base years), o_h and b_h (spill hours)."""
    years = (target - 2, target - 1, target)
    sub = c[c["year"].isin(years) & (c["edm_operational_pct"] >= USABLE_PCT)]
    n = sub.groupby("site_id")["year"].nunique()
    ok = n[n == 3].index
    sub = sub[sub["site_id"].isin(ok)]
    t = sub[sub["year"] == target].set_index("site_id")
    t = t[t["ngr_easting"].notna() & t["ngr_northing"].notna()]
    base = sub[sub["year"] < target].groupby("site_id")[["spills", "spill_hours"]].sum()
    out = pd.DataFrame({"company": t["company"], "x_km": t["ngr_easting"] / 1000.0, "y_km": t["ngr_northing"] / 1000.0,
                        "o": t["spills"].astype(float), "o_h": t["spill_hours"].astype(float)})
    out["b"] = base["spills"].reindex(out.index).astype(float)
    out["b_h"] = base["spill_hours"].reindex(out.index).astype(float)
    return out.sort_index()


def _ratio_expect(b: np.ndarray, s_t: np.ndarray, s_b: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        e = (b + PSEUDO) * s_t / s_b
    return np.where(s_b > 0, e, (b + PSEUDO) / 2.0)


def peers(p: pd.DataFrame, r_km: float, m: int, rows: np.ndarray | None = None,
          exclude: np.ndarray | None = None) -> list[np.ndarray]:
    """For each row in `rows` (positions in p; default all), the positions of its peers: scored overflows within
    r_km, or the m nearest if fewer, never itself and never one marked in the boolean `exclude`."""
    xy = p[["x_km", "y_km"]].to_numpy()
    tree = cKDTree(xy)
    rows = np.arange(len(p)) if rows is None else rows
    bad = np.zeros(len(p), bool) if exclude is None else exclude
    out = []
    for i in rows:
        near = np.asarray(tree.query_ball_point(xy[i], r_km), dtype=int)
        near = near[(near != i) & ~bad[near]]
        if len(near) < m:
            k = min(len(p), m + 1 + int(bad.sum()))
            _, idx = tree.query(xy[i], k=k)
            idx = np.atleast_1d(idx)
            idx = idx[(idx != i) & (idx < len(p))]
            idx = idx[~bad[idx]]
            near = idx[:m]
        out.append(near)
    return out


def expect(p: pd.DataFrame, model: str, r_km: float | None = None, m: int | None = None, col: str = "o",
           bcol: str = "b", rows: np.ndarray | None = None, exclude: np.ndarray | None = None) -> np.ndarray:
    """Expected year-T value for `rows` (default all) under R0, R1 or C. `exclude` (boolean over p) removes those
    overflows from every peer set and company sum: the place-level rule."""
    rows = np.arange(len(p)) if rows is None else np.asarray(rows)
    o = p[col].to_numpy(float)
    b = p[bcol].to_numpy(float)
    bad = np.zeros(len(p), bool) if exclude is None else exclude
    if model == "R0":
        return (b[rows] + PSEUDO) / 2.0
    if model == "R1":
        comp = p["company"].to_numpy()
        keep = ~bad
        ot = pd.Series(o[keep]).groupby(comp[keep]).sum()
        bt = pd.Series(b[keep]).groupby(comp[keep]).sum()
        s_t = ot.reindex(comp[rows]).fillna(0).to_numpy() - np.where(keep[rows], o[rows], 0.0)
        s_b = bt.reindex(comp[rows]).fillna(0).to_numpy() - np.where(keep[rows], b[rows], 0.0)
        return _ratio_expect(b[rows], s_t, s_b)
    if model == "C":
        nb = peers(p, r_km, m, rows, bad)
        s_t = np.array([o[j].sum() for j in nb])
        s_b = np.array([b[j].sum() for j in nb])
        return _ratio_expect(b[rows], s_t, s_b)
    raise ValueError(model)


def deviance(o: np.ndarray, e: np.ndarray) -> np.ndarray:
    """Poisson deviance per row, 2 (o log(o/e) - (o - e)), with 0 log 0 = 0."""
    o = np.asarray(o, float)
    e = np.asarray(e, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(o > 0, o * np.log(o / e), 0.0)
    return 2.0 * (t - (o - e))


def fit_k(o: np.ndarray, e: np.ndarray) -> float:
    """Negative-binomial size k (variance e + e^2/k) by maximum likelihood, the mean held at e."""
    o = np.asarray(o, float)
    e = np.asarray(e, float)

    def nll(logk: float) -> float:
        k = np.exp(logk)
        return -stats.nbinom.logpmf(o, k, k / (k + e)).sum()
    res = optimize.minimize_scalar(nll, bounds=(-6.0, 9.0), method="bounded")
    return float(np.exp(res.x))


def interval(e: np.ndarray, k: float, lo: float = 0.1, hi: float = 0.9) -> tuple[np.ndarray, np.ndarray]:
    """Central interval of the negative binomial: the lo and hi quantiles (inclusive: probability at least hi - lo)."""
    e = np.asarray(e, float)
    p = k / (k + e)
    return stats.nbinom.ppf(lo, k, p), stats.nbinom.ppf(hi, k, p)


def clusters(p: pd.DataFrame) -> np.ndarray:
    return (np.floor(p["x_km"].to_numpy() / CLUSTER_KM).astype(int) * 1000
            + np.floor(p["y_km"].to_numpy() / CLUSTER_KM).astype(int))


def boot_rel_diff(d_a: np.ndarray, d_b: np.ndarray, cl: np.ndarray, n: int = N_BOOT, seed: int = SEED) -> dict:
    """(sum d_a - sum d_b) / sum d_b, with a 95% interval from resampling clusters with replacement."""
    ids, inv = np.unique(cl, return_inverse=True)
    sa = np.bincount(inv, weights=d_a, minlength=len(ids))
    sb = np.bincount(inv, weights=d_b, minlength=len(ids))
    rng = np.random.default_rng(seed)
    draw = rng.integers(0, len(ids), size=(n, len(ids)))
    A = sa[draw].sum(axis=1)
    B = sb[draw].sum(axis=1)
    rel = (A - B) / B
    return {"estimate": float((sa.sum() - sb.sum()) / sb.sum()), "low": float(np.percentile(rel, 2.5)),
            "high": float(np.percentile(rel, 97.5)), "clusters": int(len(ids)), "resamples": n, "seed": seed}


def place_sum(e: np.ndarray, k: float, n: int = N_DRAWS, seed: int = SEED) -> tuple[float, float]:
    """10th and 90th percentiles of the sum of independent negative binomials with means e."""
    rng = np.random.default_rng(seed)
    e = np.asarray(e, float)
    draws = rng.negative_binomial(k, k / (k + e), size=(n, len(e))).sum(axis=1)
    return float(np.percentile(draws, 10)), float(np.percentile(draws, 90))


def place_rows(p: pd.DataFrame, upstream_ids: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Positions in p of a place's scored upstream overflows, and the exclusion mask (all of them)."""
    mask = p.index.isin(upstream_ids)
    return np.flatnonzero(mask), mask


# ---- amendment A1 (stated before the held-out read): one k per band of the expectation ----

def k_band(e: np.ndarray) -> np.ndarray:
    return np.digitize(np.asarray(e, float), K_BINS[1:])


def fit_k_bands(o: np.ndarray, e: np.ndarray) -> list[float]:
    band = k_band(e)
    return [fit_k(np.asarray(o)[band == b], np.asarray(e)[band == b]) for b in range(len(K_BINS))]


def k_for(e: np.ndarray, ks: list[float]) -> np.ndarray:
    return np.asarray(ks, float)[k_band(e)]


def interval_bands(e: np.ndarray, ks: list[float], lo: float = 0.1, hi: float = 0.9):
    e = np.asarray(e, float)
    k = k_for(e, ks)
    p = k / (k + e)
    return stats.nbinom.ppf(lo, k, p), stats.nbinom.ppf(hi, k, p)


def place_sum_bands(e: np.ndarray, ks: list[float], n: int = N_DRAWS, seed: int = SEED) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    e = np.asarray(e, float)
    k = k_for(e, ks)
    draws = rng.negative_binomial(k, k / (k + e), size=(n, len(e))).sum(axis=1)
    return float(np.percentile(draws, 10)), float(np.percentile(draws, 90))
