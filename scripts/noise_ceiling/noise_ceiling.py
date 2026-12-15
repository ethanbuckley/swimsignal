"""NOISE-CEILING: how much of a river place's day-to-day spread in E. coli is sampling and lab noise, and what that
allows a perfect forecast to reach (docs/NOISE-CEILING-2026-12.md). Development only: every row used here was read by
an earlier test, or is a published observation file in this repository.

    python scripts/noise_ceiling/noise_ceiling.py run <out.json> [<ea row parquet> ...]

With no parquet files, only the Wessex Water file in data/research is used. The EA row files are the already-read
RIVER-UNSEEN / unseen-set rows in swimsignal-private/river-unseen (checked against their recorded hashes). The sealed
sample table (samples.parquet) is never opened.

Everything is in log10 counts per 100 ml. A result reported below the lab's lower limit ("<10") or above its upper
limit (">20000") is censored: it says only that the true count is below or above that number.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, stats

REPO = Path(__file__).resolve().parents[2]
WESSEX = REPO / "data" / "research" / "wessex_river_samples.v1.json"
SEED, DRAWS, SIMS = 20261215, 2000, 400
MIN_ROWS = 15                     # a place counts in the mean within-place correlation with 15 or more rows (C3's rule)
GAPS = [("same minute", 0, 0), ("1 to 60 minutes", 1, 60), ("1 to 6 hours", 61, 360), ("over 6 hours", 361, 10**6)]
SEEN_SHA = {   # the files as earlier reads used them (docs/ml-combined/v3/build.json; scripts/ml_combined/v3.py)
    "heldout_rows_best_match.parquet": "9c532d1c209c21278315b967015e3e7266b2fcfabcef2b4d8e1c7e1bc20f2b04",
    "dev_rows_2023_26_best_match.parquet": "3fc62c451e6e345ed4eaadc63a5eeb446a2caa0176cac26b2b2d23382a13c03b",
    "unseen_set_heldout_best_match.parquet": "dc4de67671e0b76d225349464f949224451f65a26b8f74a46aab3317ef7d6088",
    "unseen_set_dev_best_match.parquet": "4205dde14e670da44ecf63c05f9b3ce88e6ba2e10f3237f9c905fe8e90da70d3",
    "unseen_set_heldback_2012_22_best_match.parquet": "6906dce8aa4308fc452d49e236261329b4ee6511ba0ef48fe27a55027aef1791",
    "unseen_set_heldback_2023_26_best_match.parquet": "48212932dc0ab9e5cd843294d8a641f23903207d4f6612cb37502d9efaf7a698",
}


# ------------------------------------------------------------------ loading
def wessex() -> pd.DataFrame:
    """Wessex Water's river samples at three points (CC BY 4.0), as the repository holds them."""
    d = json.loads(WESSEX.read_text())
    rows = []
    for s in d["sites"]:
        for r in s["samples"]:
            rows.append({"source": "Wessex Water", "point": "wx:" + s["spot_id"], "system": "wx:avon",
                         "time": pd.Timestamp(r["t"]), "value": float(r["ecoli"]), "qual": r.get("q") or "="})
    return pd.DataFrame(rows)


def ea(paths: list[Path]) -> pd.DataFrame:
    """The already-read EA river rows. Same-time duplicates were dropped when these were built (the highest kept), so
    they hold no same-minute repeats. Times are converted to UK local time to find the day."""
    parts = []
    for p in paths:
        want = SEEN_SHA.get(p.name)
        if want is None or hashlib.sha256(p.read_bytes()).hexdigest() != want:
            raise SystemExit(f"{p} is not one of the already-read files")
        d = pd.read_parquet(p)
        t = pd.to_datetime(d["sample_time"], utc=True).dt.tz_convert("Europe/London").dt.tz_localize(None)
        parts.append(pd.DataFrame({"source": "EA", "file": p.name, "point": "ea:" + d["bw_id"].astype(str),
                                   "system": "ea:" + d["system"].astype(str), "time": t,
                                   "value": d["ecoli"].astype(float), "qual": d["ecoli_qual"].fillna("=").astype(str)}))
    d = pd.concat(parts, ignore_index=True)
    # a row present in two files (none expected) is kept once
    return d.drop_duplicates(["point", "time", "value"]).reset_index(drop=True)


def prepare(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["qual"] = d["qual"].replace({"": "=", "None": "=", "nan": "="})
    # a count of 0 (no colonies) is below the lowest countable value: read as "<1"
    zero = (d["value"] <= 0) & (d["qual"] == "=")
    d.loc[zero, ["value", "qual"]] = [1.0, "<"]
    d["y"] = np.log10(d["value"].clip(lower=1.0))
    d["day"] = d["time"].dt.normalize()
    return d.sort_values(["point", "time"], kind="stable").reset_index(drop=True)


# ------------------------------------------------------------------ repeats
def pairs(d: pd.DataFrame) -> pd.DataFrame:
    """Consecutive samples on the same local day at the same point. Under independent noise around a common
    latent value, the expected squared difference of a pair is twice the noise variance."""
    out = []
    for (pt, _day), g in d.groupby(["point", "day"], sort=False):
        if len(g) < 2:
            continue
        g = g.sort_values("time", kind="stable")
        for a, b in zip(g.iloc[:-1].itertuples(), g.iloc[1:].itertuples(), strict=True):
            gap = (b.time - a.time).total_seconds() / 60
            out.append({"source": a.source, "point": pt, "system": a.system, "day": a.day, "gap_min": gap,
                        "y1": a.y, "q1": a.qual, "y2": b.y, "q2": b.qual, "group_size": len(g)})
    p = pd.DataFrame(out)
    if len(p):
        p["type"] = pd.cut(p["gap_min"], [-1] + [hi for _, _, hi in GAPS], labels=[n for n, _, _ in GAPS]).astype(str)
        p["censored"] = (p["q1"] != "=") | (p["q2"] != "=")
    return p


def diff_interval(p: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """The difference y1 - y2 as an interval [lo, hi]: exact when both are counted, one-sided when one is censored,
    and (-inf, inf) when both are censored on the same side (no information about the difference)."""
    lo1 = np.where(p["q1"] == "<", -np.inf, p["y1"]); hi1 = np.where(p["q1"] == ">", np.inf, p["y1"])
    lo2 = np.where(p["q2"] == "<", -np.inf, p["y2"]); hi2 = np.where(p["q2"] == ">", np.inf, p["y2"])
    return lo1 - hi2, hi1 - lo2


def sigma2_censored(p: pd.DataFrame, w: np.ndarray | None = None) -> float:
    """Noise variance by maximum likelihood, d ~ Normal(0, 2 sigma^2), each difference exact or interval-censored."""
    lo, hi = diff_interval(p)
    w = np.ones(len(p)) if w is None else np.asarray(w, float)
    exact = np.isfinite(lo) & (lo == hi)
    info = exact | np.isfinite(lo) | np.isfinite(hi)
    if not exact.any():
        return float("nan")

    def nll(log_s):
        s = np.exp(log_s) * np.sqrt(2)
        ll = np.where(exact, stats.norm.logpdf(np.where(exact, lo, 0), 0, s), 0.0)
        cen = info & ~exact
        if cen.any():
            pr = stats.norm.cdf(hi[cen] / s) - stats.norm.cdf(lo[cen] / s)
            ll[cen] = np.log(np.clip(pr, 1e-300, None))
        return -float(np.sum(w * ll))
    r = optimize.minimize_scalar(nll, bounds=(np.log(1e-4), np.log(3.0)), method="bounded")
    return float(np.exp(r.x) ** 2)


def sigma2_rules(p: pd.DataFrame, w: np.ndarray | None = None) -> dict:
    """Three ways to treat reporting limits: the limit taken as the value, censored pairs dropped, and censored
    maximum likelihood (the main figure)."""
    w = np.ones(len(p)) if w is None else np.asarray(w, float)
    d = (p["y1"] - p["y2"]).to_numpy()
    k = ~p["censored"].to_numpy()
    return {"limit_as_value": float(np.sum(w * d ** 2) / (2 * w.sum())) if len(p) else float("nan"),
            "censored_dropped": float(np.sum(w[k] * d[k] ** 2) / (2 * w[k].sum())) if k.any() else float("nan"),
            "censored_ml": sigma2_censored(p, w)}


def weights(p: pd.DataFrame, how: str) -> np.ndarray:
    if how == "all":
        return np.ones(len(p))
    n = p.groupby("point")["point"].transform("size").to_numpy(float)
    return 1.0 / n            # each point carries the same total weight


def noise_table(p: pd.DataFrame, seed: int = SEED) -> dict:
    """For each repeat type and source: pairs, points, and the noise variance under the three weightings, with a
    bootstrap over points (and over same-day groups, as a second, narrower view)."""
    rng = np.random.default_rng(seed)
    out = {}
    for src in sorted(p["source"].unique()):
        for typ in ["any"] + [n for n, _, _ in GAPS]:
            q = p[p["source"] == src] if typ == "any" else p[(p["source"] == src) & (p["type"] == typ)]
            if len(q) < 3:
                continue
            top = q["point"].value_counts()
            res = {"pairs": int(len(q)), "points": int(q["point"].nunique()), "days": int(q[["point", "day"]].drop_duplicates().shape[0]),
                   "censored_pairs": int(q["censored"].sum()), "largest_point": top.index[0], "largest_point_pairs": int(top.iloc[0])}
            for how, sub in (("all", q), ("equal_by_point", q), ("without_largest_point", q[q["point"] != top.index[0]])):
                if len(sub) < 3:
                    continue
                w = weights(sub, "all" if how == "without_largest_point" else how)
                est = sigma2_rules(sub, w)
                ci_pts = boot(sub, how, rng, by="point") if sub["point"].nunique() >= 3 else None
                ci_days = boot(sub, how, rng, by="day")
                res[how] = {**{k: round(v, 4) for k, v in est.items()}, "pairs": int(len(sub)),
                            "points": int(sub["point"].nunique()),
                            "ci95_points": ci_pts, "ci95_days": ci_days}
            out[f"{src} | {typ}"] = res
    return out


def boot(q: pd.DataFrame, how: str, rng, by: str, draws: int = 500) -> list[float] | None:
    key = q["point"] if by == "point" else q["point"] + "|" + q["day"].astype(str)
    blocks, inv = np.unique(key.to_numpy(), return_inverse=True)
    members = [np.flatnonzero(inv == i) for i in range(len(blocks))]
    v = []
    for _ in range(draws):
        idx = np.concatenate([members[i] for i in rng.integers(0, len(blocks), len(blocks))])
        sub = q.iloc[idx].reset_index(drop=True)
        w = weights(sub, "all" if how == "without_largest_point" else how)
        v.append(sigma2_censored(sub, w))
    v = np.asarray(v)
    v = v[np.isfinite(v)]
    return [round(float(x), 4) for x in np.percentile(v, [2.5, 97.5])] if len(v) > 50 else None


def groups(d: pd.DataFrame) -> pd.DataFrame:
    """Every result in a same-day group (two or more results at a point on one local day), with its deviation from
    the group's mean. For a forecast of the day, everything that moves a result about its day's mean (sampling, lab
    and changes within the day) is noise it cannot remove; this is that variance."""
    k = d.groupby(["point", "day"])["y"].transform("size")
    x = d[k > 1].copy()
    x["k"] = k[k > 1]
    x["dev"] = x["y"] - x.groupby(["point", "day"])["y"].transform("mean")
    x["censored"] = x.groupby(["point", "day"])["qual"].transform(lambda q: (q != "=").any())
    return x


def anova_var(x: pd.DataFrame, how: str) -> float:
    """Pooled within-day variance, sum of squared deviations over (results - groups). equal_by_point: the mean of each
    point's pooled variance."""
    if not len(x):
        return float("nan")
    if how == "equal_by_point":
        v = [(g["dev"] ** 2).sum() / (len(g) - g.groupby("day").ngroups) for _, g in x.groupby("point")]
        return float(np.mean(v))
    return float((x["dev"] ** 2).sum() / (len(x) - x.groupby(["point", "day"]).ngroups))


def anova_table(d: pd.DataFrame, seed: int = SEED, draws: int = 1000) -> dict:
    rng = np.random.default_rng(seed)
    x = groups(d)
    out = {}
    for src in sorted(x["source"].unique()):
        q = x[x["source"] == src]
        top = q.groupby("point").size().sort_values(ascending=False)
        res = {"results": int(len(q)), "groups": int(q.groupby(["point", "day"]).ngroups),
               "points": int(q["point"].nunique()), "groups_with_a_censored_result": int(q.groupby(["point", "day"])["censored"].first().sum()),
               "largest_point": top.index[0], "largest_point_results": int(top.iloc[0])}
        for how, sub in (("all", q), ("equal_by_point", q), ("without_largest_point", q[q["point"] != top.index[0]])):
            h = "all" if how == "without_largest_point" else how
            est = anova_var(sub, h)
            cis = {}
            for by in ("point", "day"):
                key = sub["point"] if by == "point" else sub["point"] + "|" + sub["day"].astype(str)
                blocks, inv = np.unique(key.to_numpy(), return_inverse=True)
                if len(blocks) < 3:
                    continue
                members = [np.flatnonzero(inv == i) for i in range(len(blocks))]
                v = []
                for _ in range(draws):
                    pick = rng.integers(0, len(blocks), len(blocks))
                    parts = []
                    for j, i in enumerate(pick):     # a resampled group keeps its own label, so copies stay separate
                        g = sub.iloc[members[i]].copy()
                        g["day"] = g["day"].astype(str) + f"#{j}"
                        if by == "point":
                            g["point"] = g["point"] + f"#{j}"
                        parts.append(g)
                    v.append(anova_var(pd.concat(parts), h))
                cis[f"ci95_{by}s"] = [round(float(a), 4) for a in np.percentile(v, [2.5, 97.5])]
            res[how] = {"var": round(est, 4), "results": int(len(sub)), "points": int(sub["point"].nunique()), **cis}
        out[src] = res
    return out


# ------------------------------------------------------------------ spread within a place
def within_place(d: pd.DataFrame) -> pd.DataFrame:
    """Per point with MIN_ROWS or more rows: rows, the variance of log10 counts about the point's mean (limit as
    value), the censored-normal ML variance, and the shares below and above the limits."""
    out = []
    for pt, g in d.groupby("point"):
        if len(g) < MIN_ROWS:
            continue
        y, q = g["y"].to_numpy(), g["qual"].to_numpy()
        out.append({"point": pt, "source": g["source"].iloc[0], "system": g["system"].iloc[0], "rows": len(g),
                    "var_limit_as_value": float(np.var(y, ddof=1)), "var_censored_ml": censored_normal_var(y, q),
                    "share_below": float(np.mean(q == "<")), "share_above": float(np.mean(q == ">")),
                    "low_limit": float(np.max(y[q == "<"])) if (q == "<").any() else None,
                    "high_limit": float(np.min(y[q == ">"])) if (q == ">").any() else None})
    return pd.DataFrame(out)


def censored_normal_var(y: np.ndarray, q: np.ndarray) -> float:
    ex, lo, hi = q == "=", q == "<", q == ">"

    def nll(t):
        m, s = t[0], np.exp(t[1])
        return -(stats.norm.logpdf(y[ex], m, s).sum() + stats.norm.logcdf((y[lo] - m) / s).sum()
                 + stats.norm.logsf((y[hi] - m) / s).sum())
    r = optimize.minimize(nll, [float(np.mean(y)), np.log(max(np.std(y), 0.05))], method="Nelder-Mead")
    return float(np.exp(r.x[1]) ** 2)


# ------------------------------------------------------------------ the Spearman ceiling, by simulation
def _rank_rows(a: np.ndarray) -> np.ndarray:
    return stats.rankdata(a, axis=1)


def _spearman_rows(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Spearman correlation of each row of x with the same row of y (average ranks for ties)."""
    rx, ry = _rank_rows(x), _rank_rows(y)
    rx -= rx.mean(axis=1, keepdims=True)
    ry -= ry.mean(axis=1, keepdims=True)
    den = np.sqrt((rx ** 2).sum(axis=1) * (ry ** 2).sum(axis=1))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, (rx * ry).sum(axis=1) / den, np.nan)


def simulate_ceiling(places: pd.DataFrame, noise_var: float, rng, sims: int = SIMS, rows_by_point: dict | None = None,
                     predictor_r: float = 1.0) -> dict:
    """For each place: latent log counts Z with variance (place variance - noise), measured Y = Z + noise, Y censored
    at the place's own shares below and above the limits, then Spearman(prediction, Y), where the prediction is Z
    itself (predictor_r = 1) or a predictor correlated r with Z. Mean over places, as C3. Two latent shapes: Normal, and
    the place's own standardised values resampled and scaled to the latent variance (keeps skew and outliers)."""
    res = {}
    for shape in ("normal", "own_shape"):
        per_place = []
        for pl in places.itertuples():
            n, vy = int(pl.rows), float(pl.var_censored_ml)
            vz = max(vy - noise_var, 1e-6)
            if shape == "normal" or rows_by_point is None:
                z = rng.normal(0, 1, (sims, n))
            else:
                own = rows_by_point[pl.point]
                own = (own - own.mean()) / max(own.std(), 1e-9)
                z = rng.choice(own, (sims, n), replace=True)
            z = z * np.sqrt(vz)
            yy = z + rng.normal(0, np.sqrt(noise_var), (sims, n))
            if pl.share_below > 0:
                yy = np.maximum(yy, np.quantile(yy, pl.share_below, axis=1, keepdims=True))
            if pl.share_above > 0:
                yy = np.minimum(yy, np.quantile(yy, 1 - pl.share_above, axis=1, keepdims=True))
            pred = z if predictor_r >= 1 else (predictor_r * z / np.sqrt(vz)
                                               + np.sqrt(1 - predictor_r ** 2) * rng.normal(0, 1, (sims, n)))
            per_place.append(_spearman_rows(pred, yy))
        means = np.nanmean(np.vstack(per_place), axis=0)
        res[shape] = {"mean": round(float(np.mean(means)), 4),
                      "sim_range_95": [round(float(x), 4) for x in np.percentile(means, [2.5, 97.5])]}
    return res


def ceiling_grid(places: pd.DataFrame, rows_by_point: dict, noise_vars: dict, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    pooled = float(np.average(places["var_censored_ml"], weights=places["rows"]))
    out = {"places": int(len(places)), "rows": int(places["rows"].sum()),
           "within_place_variance_rows_weighted": round(pooled, 4),
           "within_place_variance_median": round(float(places["var_censored_ml"].median()), 4), "by_noise": {}}
    for name, v in noise_vars.items():
        out["by_noise"][name] = {"noise_var": round(v, 4), "noise_share_pooled": round(v / pooled, 3),
                                 "pearson_ceiling_formula": round(float(np.sqrt(max(1 - v / pooled, 0))), 4),
                                 **simulate_ceiling(places, v, rng, rows_by_point=rows_by_point)}
    return out


def run(out: Path, ea_paths: list[Path]) -> dict:
    frames = [wessex()] + ([ea(ea_paths)] if ea_paths else [])
    d = prepare(pd.concat(frames, ignore_index=True))
    p = pairs(d)
    res = {"seed": SEED, "rows": {s: int((d["source"] == s).sum()) for s in d["source"].unique()},
           "inputs": {"wessex": hashlib.sha256(WESSEX.read_bytes()).hexdigest(),
                      **{q.name: SEEN_SHA[q.name] for q in ea_paths}},
           "pairs_by_source_type": p.groupby(["source", "type"]).size().rename("pairs").reset_index().to_dict("records"),
           "noise": noise_table(p), "noise_within_day": anova_table(d)}
    first = [q for q in ea_paths if q.name == "heldout_rows_best_match.parquet"]
    if first:   # the 288 results of the first look in docs/ML-COMBINED-V3-2026-12.md
        d1 = d[(d["source"] == "EA") & (d["file"] == first[0].name)]
        res["first_look_reproduced"] = {"within_day": anova_table(d1)["EA"],
                                        "within_place_rows_weighted": round(float(np.average(
                                            within_place(d1)["var_censored_ml"], weights=within_place(d1)["rows"])), 4)}
    wp = within_place(d)
    res["within_place"] = wp.round(4).to_dict("records")
    rows_by_point = {pt: g["y"].to_numpy() for pt, g in d.groupby("point")}
    res["ceiling"] = {}
    for src in wp["source"].unique():
        places = wp[wp["source"] == src]
        nv = {}
        for s_, val in res["noise_within_day"].items():
            for how in ("all", "equal_by_point", "without_largest_point"):
                if how in val:
                    nv[f"within-day | {s_} | {how}"] = val[how]["var"]
                    for b in ("ci95_points", "ci95_days"):
                        if val[how].get(b):
                            nv[f"within-day | {s_} | {how} | {b} low"] = val[how][b][0]
                            nv[f"within-day | {s_} | {how} | {b} high"] = val[how][b][1]
        for key, val in res["noise"].items():
            s, typ = key.split(" | ")
            for how in ("all", "equal_by_point", "without_largest_point"):
                if how in val and np.isfinite(val[how]["censored_ml"]):
                    nv[f"{s} | {typ} | {how}"] = val[how]["censored_ml"]
                    for b in ("ci95_points", "ci95_days"):
                        if val[how].get(b):
                            nv[f"{s} | {typ} | {how} | {b} low"] = val[how][b][0]
                            nv[f"{s} | {typ} | {how} | {b} high"] = val[how][b][1]
        res["ceiling"][src] = ceiling_grid(places, rows_by_point, nv)
    # the plan's sensitivity table, on this population's spread
    res["ceiling_by_share"] = {}
    for src in wp["source"].unique():
        places = wp[wp["source"] == src]
        pooled = float(np.average(places["var_censored_ml"], weights=places["rows"]))
        rng = np.random.default_rng(SEED)
        res["ceiling_by_share"][src] = {f"{s:.1f}": simulate_ceiling(places, s * pooled, rng, sims=200,
                                                                     rows_by_point=rows_by_point)
                                        for s in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)}
    out.write_text(json.dumps(res, indent=1, default=str) + "\n")
    return res


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "run":
        raise SystemExit(__doc__)
    run(Path(sys.argv[2]), [Path(a) for a in sys.argv[3:]])
