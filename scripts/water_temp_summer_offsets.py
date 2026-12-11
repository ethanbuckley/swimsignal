"""WATER-TEMP-SUMMER: why the river estimate missed in summer 2026, and a frozen point-offset candidate.
Record: docs/WATER-TEMP-SUMMER-2026-12.md. Offline: no request is sent. Reads #902's estimates and readings, the
model test's private feature tables and the cached ERA5-Land air, all read only and hashed before and after.

    python scripts/water_temp_summer_offsets.py diagnose --work <scratch>   # summer 2026 rows (seen: exploratory)
    python scripts/water_temp_summer_offsets.py freeze   --work <scratch>   # offsets from 2000-22 only, written to data/
    python scripts/water_temp_summer_offsets.py score    --work <scratch>   # once: held-out 2023-25, then 2026 (development)

Set scratch DIPCAST_ROOT and DIPCAST_STATE before running.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for p in (REPO / "src", HERE, HERE / "water_temperature_model_eval", HERE / "coastal_c1"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import water_temp_days as wd  # noqa: E402

PRIVATE = wd.PRIVATE
FEATURES = PRIVATE / "work" / "features.parquet"            # 2000-22 training rows, HadUK air (the model's own)
HELD_OUT = PRIVATE / "work" / "predictions_primary.parquet"  # 2023-25 test rows, bridged ERA5-Land air
ERA5_2026 = PRIVATE / "open-meteo-2026"                      # ERA5-Land daily air, April-September 2026, lake-test cells
DAYS_OUT = Path.home() / "dipcast-scratch" / "water-temp-days"
ESTIMATES_SHA = "d530f4ab1265cbb049c10a2894407007b213c8a7b2a17dc50ec686c245d2e38b"   # #902's build record
OFFSETS = REPO / "data" / "research" / "water_temp_point_offsets.v1.json"

MIN_N_FOR_K = 10          # points used to estimate the shrinkage constant
HOT_A7 = 18.0             # bridged 7-day air above which 2026 missed
BAR_GAIN = -0.05          # condition 1: upper end of RMSE(candidate) - RMSE(live)
BAR_G90 = 3.0             # condition 2: upper end of the 9-in-10 error, all rows and hot rows
GATE_GROUPS, GATE_ROWS = 30, 300
SEED, DRAWS = 20261211, 2000


def sha256(path: Path) -> str:
    return wd.sha256(path)


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def shrink_k(point: pd.Series, res: pd.Series, min_n: int = MIN_N_FOR_K) -> dict:
    """The empirical-Bayes shrinkage constant k = within-point variance / between-point variance, from points with at
    least `min_n` residuals: within is the pooled variance about each point's mean; between is the variance of the
    point means less the mean sampling variance of a mean."""
    g = pd.DataFrame({"p": point.to_numpy(), "r": res.to_numpy(float)}).groupby("p")["r"]
    n, m, v = g.size(), g.mean(), g.var()
    ok = n >= min_n
    within = float((v[ok] * (n[ok] - 1)).sum() / (n[ok] - 1).sum())
    between = float(m[ok].var() - (within / n[ok]).mean())
    return {"within": within, "between": between, "k": within / between, "points": int(ok.sum())}


def point_offsets(point: pd.Series, res: pd.Series, k: float) -> dict[str, float]:
    """Each point's offset: the sum of its residuals (estimate minus reading) over (n + k)."""
    g = pd.DataFrame({"p": point.to_numpy(), "r": res.to_numpy(float)}).groupby("p")["r"]
    return {str(p): float(s / (n + k)) for p, s, n in zip(g.sum().index, g.sum().to_numpy(), g.size().to_numpy())}


def apply_offsets(point: pd.Series, raw: np.ndarray, offsets: dict[str, float]) -> np.ndarray:
    """The candidate: the live estimate less the point's offset; unchanged at a point with no offset."""
    return np.asarray(raw, float) - point.map(offsets).fillna(0.0).to_numpy(float)


def split_half(point: pd.Series, date: pd.Series, err: pd.Series) -> dict:
    """How much of the error is a lasting offset at each point: each point's rows in date order, alternately in two
    halves; the covariance of the halves' point means estimates the offset variance (noise cancels)."""
    d = pd.DataFrame({"p": point.to_numpy(), "t": date.to_numpy(), "e": err.to_numpy(float)}).sort_values(["p", "t"])
    d["k"] = d.groupby("p").cumcount() % 2
    h = d.groupby(["p", "k"])["e"].mean().unstack().dropna()
    if len(h) < 3:
        return {"points": int(len(h)), "offset_var": float("nan"), "corr": float("nan")}
    return {"points": int(len(h)), "offset_var": float(np.cov(h[0], h[1])[0, 1]),
            "corr": float(np.corrcoef(h[0], h[1])[0, 1])}


def stats(e) -> dict:
    e = np.asarray(e, float)
    return {"n": int(len(e)), "bias": float(e.mean()), "rmse": float(math.sqrt((e * e).mean())),
            "g90": float(np.quantile(np.abs(e), 0.9)), "within_3": float(np.mean(np.abs(e) <= 3))}


def verdict(s: dict, hot: dict | None) -> dict:
    """Both conditions, from the two-way results on all rows (`s`) and on hot rows (`hot`, None below the gate)."""
    c1 = bool(s["cand-live"]["hi"] <= BAR_GAIN)
    c2_all = bool(s["cand"]["g90_hi"] <= BAR_G90)
    c2_hot = None if hot is None else bool(hot["cand"]["g90_hi"] <= BAR_G90)
    c2 = c2_all and (c2_hot is not False)
    return {"condition_1": c1, "condition_2_all": c2_all, "condition_2_hot": c2_hot, "passes": c1 and c2}


def blocks_of(date: pd.Series) -> pd.Series:
    w = pd.to_datetime(date).dt.isocalendar()
    return w["year"].astype(str) + "-" + w["week"].astype(str)


# ------------------------------------------------------------------ inputs
def model():
    from dipcast.model import water_temp as wt
    wd.check_frozen()
    return wt, wt.load(wd.MODEL_FILE, wd.WINTER_FILE)


def input_hashes() -> dict:
    return {"features": sha256(FEATURES), "held_out": sha256(HELD_OUT), "ea-2026": wd._folder_hash(wd.SUMMER_EA),
            "era5-2026": hashlib.sha256("".join(sha256(Path(f)) for f in sorted(glob.glob(str(ERA5_2026 / "*.json"))))
                                        .encode()).hexdigest(),
            "points": sha256(wd.POINT_TABLES[0]), "air": wd._folder_hash(DAYS_OUT / "air")}


def summer_2026(work: Path) -> pd.DataFrame:
    """#902's summer river rows with readings, and the live model's unrounded estimate on the latest-run air."""
    cache = work / "summer_2026.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    wt, m = model()
    est_file = work / "estimates.parquet"
    assert sha256(est_file) == ESTIMATES_SHA, "not #902's estimates"
    est = pd.read_parquet(est_file)
    rows, _ = wd.ea_rows(wd.SUMMER_EA, wd.SUMMER_MONTHS, True)
    rows = rows[rows["date"].dt.year.eq(2026)]
    d = est[(est.season == "summer") & (est.type == "river")].merge(rows[["point", "date", "temp"]], on=["point", "date"])
    d = d.dropna(subset=["est0", "temp"])
    pts = pd.read_parquet(wd.POINT_TABLES[0])[["point", "upstream_km", "lat", "lon"]]
    d = d.merge(pts, on="point", how="left")
    recs = []
    for cell, g in d.groupby("cell"):
        air = wd.load_air(DAYS_OUT, cell).sort_values("time").reset_index(drop=True)
        elev = float(air["elevation_m"].iloc[0])
        latest = air[["time"]].assign(air_c=air["lead0"].to_numpy(float))
        frames: dict = {}
        for r in g.itertuples(index=False):
            T = pd.Timestamp(r.date)
            base = {"point": r.point, "date": r.date, "elevation": elev,
                    "log_upstream_km": np.log10(r.upstream_km) if r.upstream_km and r.upstream_km > 0 else np.nan}
            for k in wd.LEADS:
                D = T - pd.Timedelta(days=k)
                if D not in frames:
                    i = wd.issue_time(D)
                    frames[D] = wd.issued(air[(air["time"] >= i - pd.Timedelta(days=32)) & (air["time"] < i + pd.Timedelta(days=6))], i)
                f = wt.air_features(m, frames[D], T)
                recs.append({**base, "lead": k, **(f or {"a1": np.nan, "a7": np.nan, "a30": np.nan})})
            f = wt.air_features(m, latest, T)
            recs.append({**base, "lead": -1, **f})
    F = pd.DataFrame(recs)
    ang = 2 * np.pi * pd.to_datetime(F["date"]).dt.dayofyear / 365.25
    F = F.assign(doy_sin=np.sin(ang), doy_cos=np.cos(ang), type_code=0, log_lake_area=np.nan, type="river")
    F["raw"] = m.predict_rows(F)
    wide = F.pivot_table(index=["point", "date"], columns="lead", values="raw")
    wide.columns = ["raw_latest" if c == -1 else f"raw{c}" for c in wide.columns]
    latest = F[F["lead"] == -1][["point", "date", "a1", "a7", "a30", "elevation"]]
    d = d.merge(wide.reset_index(), on=["point", "date"]).merge(latest, on=["point", "date"])
    # the rounded unrounded estimate must be the shown one
    d["month"] = d["date"].dt.month
    d.to_parquet(cache, index=False)
    return d


def training_residuals(work: Path) -> pd.DataFrame:
    cache = work / "train_residuals.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    _, m = model()
    tr = pd.read_parquet(FEATURES)
    tr = tr[(tr["type"] == "river") & (tr["season"] == "train")].reset_index(drop=True)
    tr["pred"] = m.predict_rows(tr)
    out = tr[["point", "group", "date", "year", "a7", "temp", "pred"]].assign(res=tr["pred"] - tr["temp"])
    out.to_parquet(cache, index=False)
    return out


def era5_air(m) -> dict[str, pd.Series]:
    day = {}
    for f in sorted(glob.glob(str(ERA5_2026 / "*.json"))):
        j = json.loads(Path(f).read_text())
        for c, a in zip(j["cells"], j["answer"], strict=True):
            day[c] = pd.Series(a["daily"]["temperature_2m_mean"], index=pd.to_datetime(a["daily"]["time"]), dtype=float)
    return day


# ------------------------------------------------------------------ stages
def cmd_diagnose(work: Path) -> dict:
    before = input_hashes()
    wt, m = model()
    d = summer_2026(work)
    d["e_shown"] = d["est0"] - d["temp"]
    d["e"] = d["raw0"] - d["temp"]
    out: dict = {"rows": int(len(d)), "groups": int(d["group"].nunique()), "points": int(d["point"].nunique()),
                 "shown_equals_rounded_raw0": float((np.round(np.maximum(d["raw0"], 0)) == d["est0"]).mean()),
                 "routes": d["route0"].value_counts().to_dict(), "all": stats(d["e_shown"])}
    out["by_month"] = {int(k): stats(g["e_shown"]) for k, g in d.groupby("month")}
    bands = [-10, 12, 14, 16, 18, 20, 22, 40]
    lab = pd.cut(d["a7"], bands)
    out["by_a7"] = {str(k): stats(g["e_shown"]) for k, g in d.groupby(lab, observed=True)}
    out["by_month_hot"] = {f"{mo}/{'hot' if h else 'cool'}": stats(g["e_shown"])
                           for (mo, h), g in d.groupby([d["month"], d["a7"] > HOT_A7])}
    tr = training_residuals(work)
    out["training_air"] = {"a7_quantiles": {str(q): float(tr["a7"].quantile(q)) for q in (0.5, 0.9, 0.99, 0.999, 1.0)},
                           "share_above_hot": float((tr["a7"] > HOT_A7).mean()),
                           "share_above_20": float((tr["a7"] > 20).mean()),
                           "rows_above_22": int((tr["a7"] > 22).sum()),
                           "july_mean_a7_by_year": {int(y): float(g["a7"].mean())
                                                    for y, g in tr[tr["date"].dt.month == 7].groupby("year")},
                           "by_a7_in_sample": {str(k): stats(g["res"]) for k, g in tr.groupby(pd.cut(tr["a7"], bands), observed=True)}}
    ho = pd.read_parquet(HELD_OUT, columns=["type", "a7", "date"])    # air only: no outcome read
    ho = ho[ho["type"] == "river"]
    out["air_2026"] = {"a7_quantiles": {str(q): float(d["a7"].quantile(q)) for q in (0.5, 0.9, 0.99, 1.0)},
                       "share_above_hot": float((d["a7"] > HOT_A7).mean()), "share_above_20": float((d["a7"] > 20).mean()),
                       "july_mean_a7": float(d.loc[d["month"] == 7, "a7"].mean()),
                       "share_above_training_99th": float((d["a7"] > tr["a7"].quantile(0.99)).mean())}
    out["air_2023_25_air_only"] = {"share_above_hot": float((ho["a7"] > HOT_A7).mean()),
                                   "share_above_20": float((ho["a7"] > 20).mean()),
                                   "july_mean_a7": float(ho.loc[ho["date"].dt.month == 7, "a7"].mean())}
    # where the error sits
    up = pd.cut(d["upstream_km"], [0, 20, 100, 1000, 1e7], labels=["under 20 km", "20-100 km", "100-1000 km", "over 1000 km"])
    out["by_upstream"] = {str(k): stats(g["e_shown"]) for k, g in d.groupby(up, observed=True)}
    el = pd.cut(d["elevation"], [-10, 50, 100, 200, 2000], labels=["under 50 m", "50-100 m", "100-200 m", "over 200 m"])
    out["by_elevation"] = {str(k): stats(g["e_shown"]) for k, g in d.groupby(el, observed=True)}
    gs = d.groupby("group")["e_shown"].agg(n="size", mean="mean", sse=lambda x: float((x * x).sum())).sort_values("sse", ascending=False)
    out["groups_top10_share_of_squared_error"] = float(gs["sse"].head(10).sum() / gs["sse"].sum())
    out["groups_top10"] = [{"group": g.split(":")[1] if ":" in g else g, "rows": int(r.n), "mean_error": float(r["mean"])}
                           for g, r in gs.head(10).iterrows()]
    out["split_half"] = {"all": split_half(d["point"], d["date"], d["e"]) | {"error_var": float(d["e"].var())}}
    for name, mask in (("hot", d["a7"] > HOT_A7), ("cool", d["a7"] <= HOT_A7)):
        out["split_half"][name] = split_half(d.loc[mask, "point"], d.loc[mask, "date"], d.loc[mask, "e"]) | \
            {"error_var": float(d.loc[mask, "e"].var()), "bias": float(d.loc[mask, "e"].mean())}
    # the same points in 2000-22: does the 2026 offset sit there already?
    hist = tr.groupby("point")["res"].agg(["mean", "size"])
    pm = d.groupby("point")["e"].mean()
    j = pd.concat([pm, hist], axis=1, join="inner")
    j = j[j["size"] >= 10]
    out["offset_2000_22_vs_2026"] = {"points": int(len(j)), "corr": float(np.corrcoef(j["e"], j["mean"])[0, 1]),
                                     "share_2026_rows_with_history": float(d["point"].isin(hist.index).mean())}
    h = tr.assign(hot=tr["a7"] > HOT_A7).groupby(["point", "hot"])["res"].agg(["mean", "size"]).unstack()
    h = h[(h[("size", True)] >= 5) & (h[("size", False)] >= 5)]
    out["training_offsets_cool_vs_hot"] = {"points": int(len(h)),
                                           "corr": float(np.corrcoef(h[("mean", False)], h[("mean", True)])[0, 1]),
                                           "sd_cool": float(h[("mean", False)].std()), "sd_hot": float(h[("mean", True)].std()),
                                           "slope_hot_on_cool": float(np.polyfit(h[("mean", False)], h[("mean", True)], 1)[0])}
    # the air source: ERA5-Land (as the model was tested) against the forecast model's latest run
    day = era5_air(m)
    c, dd = m.bridge
    recs = []
    for r in d[d["cell"].isin(day)].itertuples(index=False):
        s = day[r.cell].reindex(pd.date_range(r.date - pd.Timedelta(days=29), r.date))
        if s.isna().any():
            continue
        s = c + dd * s
        recs.append({"point": r.point, "date": r.date, "a1": s.iloc[-1], "a7": s.iloc[-7:].mean(), "a30": s.mean()})
    E = pd.DataFrame(recs).merge(d[["point", "date", "elevation", "upstream_km", "temp", "raw_latest", "a7", "month"]]
                                 .rename(columns={"a7": "a7_fc"}), on=["point", "date"])
    ang = 2 * np.pi * pd.to_datetime(E["date"]).dt.dayofyear / 365.25
    E = E.assign(doy_sin=np.sin(ang), doy_cos=np.cos(ang), type_code=0, log_lake_area=np.nan, type="river",
                 log_upstream_km=np.log10(E["upstream_km"].where(E["upstream_km"] > 0)))
    E["raw_era5"] = m.predict_rows(E)
    out["air_source"] = {"rows": int(len(E)), "forecast_latest_run": stats(E["raw_latest"] - E["temp"]),
                         "era5_land": stats(E["raw_era5"] - E["temp"]),
                         "a7_forecast_minus_era5": {int(k): {"mean": float(g.mean()), "sd": float(g.std())}
                                                    for k, g in (E["a7_fc"] - E["a7"]).groupby(E["month"])}}
    # carrying the last measured value at the same point forward
    d = d.sort_values(["point", "date"])
    d["prev"] = d.groupby("point")["temp"].shift()
    d["gap"] = (d["date"] - d.groupby("point")["date"].shift()).dt.days
    out["carry_measured"] = {f"{lo}-{hi} days": {"carry": stats((d["prev"] - d["temp"])[d["gap"].between(lo, hi)]),
                                                  "live_estimate": stats(d.loc[d["gap"].between(lo, hi), "e_shown"])}
                             for lo, hi in ((1, 7), (8, 14), (15, 35))}
    out["spots"] = spots_near_points(tr)
    out["inputs"] = before
    assert input_hashes() == before, "an input changed"
    (work / "diagnose.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    return out


def spots_near_points(tr: pd.DataFrame) -> dict:
    """River spots with an EA point that has 2000-22 summer rows within 250 m, 500 m and 1 km (straight line)."""
    spots = pd.concat([pd.read_csv(REPO / f) for f in ("spots.csv", "spots-osm.csv")], ignore_index=True)
    spots = spots[spots["kind"] == "river"].drop_duplicates("id")
    pts = pd.read_parquet(wd.POINT_TABLES[0])
    pts = pts[pts["point"].isin(tr["point"].unique()) & pts["type"].eq("river")]
    lat0 = np.radians(spots["lat"].to_numpy())[:, None]
    dy = (spots["lat"].to_numpy()[:, None] - pts["lat"].to_numpy()[None, :]) * 111.2
    dx = (spots["lon"].to_numpy()[:, None] - pts["lon"].to_numpy()[None, :]) * 111.2 * np.cos(lat0)
    km = np.hypot(dx, dy).min(axis=1)
    return {"river_spots": int(len(spots)), **{f"within_{int(r * 1000)}_m": int((km <= r).sum()) for r in (0.25, 0.5, 1.0)}}


def cmd_freeze(work: Path) -> dict:
    tr = training_residuals(work)
    assert tr["year"].max() <= 2022, "offsets come from 2000-22 only"
    k = shrink_k(tr["point"], tr["res"])
    offs = point_offsets(tr["point"], tr["res"], k["k"])
    doc = {"what": "WATER-TEMP-SUMMER candidate C1: river estimate minus the EA point's shrunken mean residual, "
                   "docs/WATER-TEMP-SUMMER-2026-12.md",
           "rule": "offset = sum(estimate - reading) / (n + k) over the point's May-September 2000-22 rows, live model "
                   "water_temp_model.json, HadUK air; k = within / between point variance (points with 10 or more rows)",
           "trained_on": {"features_sha256": sha256(FEATURES), "rows": int(len(tr)), "years": "2000-2022"},
           "model_sha256": sha256(wd.MODEL_FILE), "shrinkage": k,
           "offsets": {p: round(v, 4) for p, v in sorted(offs.items())}}
    OFFSETS.write_text(json.dumps(doc, indent=0, sort_keys=False) + "\n")
    print(json.dumps({"points": len(offs), "k": k, "sha256": sha256(OFFSETS)}))
    return doc


def load_offsets() -> dict[str, float]:
    return json.loads(OFFSETS.read_text())["offsets"]


def two_way_set(d: pd.DataFrame, cand: np.ndarray, live: np.ndarray, draws: int = DRAWS) -> dict:
    errs = {"cand": cand - d["temp"].to_numpy(float), "live": live - d["temp"].to_numpy(float)}
    return wd.two_way(d["group"], blocks_of(d["date"]), errs, {"cand": "live"}, draws=draws, seed=SEED)


def score_block(d: pd.DataFrame, cand: np.ndarray, live: np.ndarray, draws: int = DRAWS) -> dict:
    out = {"rows": int(len(d)), "groups": int(d["group"].nunique())}
    if out["groups"] < GATE_GROUPS or out["rows"] < GATE_ROWS:
        out["verdict"] = "too few to judge"
        return out
    out["stats"] = two_way_set(d, cand, live, draws)
    return out


def cmd_score(work: Path) -> dict:
    before = input_hashes() | {"offsets": sha256(OFFSETS)}
    wt, m = model()
    offs = load_offsets()
    ho = pd.read_parquet(HELD_OUT)
    ho = ho[(ho["type"] == "river") & ho["year"].between(2023, 2025)].reset_index(drop=True)
    live = m.predict_rows(ho)        # the live model on bridged ERA5-Land air, as the model test's primary input
    cand = apply_offsets(ho["point"], live, offs)
    has = ho["point"].isin(list(offs)).to_numpy()
    hot = (ho["a7"] > HOT_A7).to_numpy()
    res = {"held_out": {}, "offsets_sha256": sha256(OFFSETS)}
    allr = score_block(ho, cand, live)
    hotr = score_block(ho[hot], cand[hot], live[hot])
    res["held_out"]["all"], res["held_out"]["hot"] = allr, hotr
    res["held_out"]["with_offset"] = score_block(ho[has], cand[has], live[has])
    res["held_out"]["share_with_offset"] = float(has.mean())
    res["held_out"]["verdict"] = verdict(allr["stats"], hotr.get("stats"))
    res["held_out"]["by_year"] = {int(y): {"live": stats(live[g.index] - g["temp"]), "cand": stats(cand[g.index] - g["temp"])}
                                  for y, g in ho.groupby("year")}
    res["held_out"]["by_month"] = {int(mo): {"live": stats(live[g.index] - g["temp"]), "cand": stats(cand[g.index] - g["temp"])}
                                   for mo, g in ho.groupby(ho["date"].dt.month)}
    # development: #902's summer 2026 rows (seen), the same frozen offsets, at each lead
    d = summer_2026(work)
    dev = {}
    for k in wd.LEADS:
        live_k = d[f"raw{k}"].to_numpy(float)
        cand_k = apply_offsets(d["point"], live_k, offs)
        shown_live = np.round(np.maximum(live_k, 0))
        shown_cand = np.round(np.maximum(cand_k, 0))
        dev[f"lead{k}"] = score_block(d, shown_cand, shown_live)
    dhot = (d["a7"] > HOT_A7).to_numpy()
    dev["lead0_hot"] = score_block(d[dhot], np.round(np.maximum(apply_offsets(d.loc[dhot, "point"], d.loc[dhot, "raw0"].to_numpy(float), offs), 0)),
                                   np.round(np.maximum(d.loc[dhot, "raw0"].to_numpy(float), 0)))
    dev["share_with_offset"] = float(d["point"].isin(list(offs)).mean())
    dev["by_month_lead0"] = {int(mo): {"live": stats(np.round(np.maximum(g["raw0"], 0)) - g["temp"]),
                                       "cand": stats(np.round(np.maximum(apply_offsets(g["point"], g["raw0"].to_numpy(float), offs), 0)) - g["temp"])}
                             for mo, g in d.groupby("month")}
    res["development_2026"] = dev
    assert input_hashes() | {"offsets": sha256(OFFSETS)} == before, "an input changed"
    res["inputs"] = before
    (work / "score.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("stage", choices=("diagnose", "freeze", "score"))
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    a.work.mkdir(parents=True, exist_ok=True)
    if a.stage == "diagnose":
        r = cmd_diagnose(a.work)
        print(json.dumps({k: r[k] for k in ("rows", "all", "split_half", "air_source", "offset_2000_22_vs_2026", "spots")}, indent=1, default=float))
    elif a.stage == "freeze":
        cmd_freeze(a.work)
    else:
        r = cmd_score(a.work)
        print(json.dumps(r["held_out"]["verdict"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
