"""Build the Galileo Explorer's layer file for the River Wharfe from the twin snapshot plus new inputs.

Research prototype, not published. It adds four things to prototypes/river-twin/data/wharfe-<date>.json:

1. River flow. Measured: Tadcaster (EA flood-monitoring 15-minute flow). Gauged by rating: Addingham, whose live
   feed carries level only; its flow is the level passed through a rating curve fitted here to EA's own published
   level and flow pairs (EA Hydrology API). Estimated: every other mapped river link, by scaling a measured
   station's flow per square kilometre to the link's estimated catchment area (the "area-ratio" method). Forecast:
   the twin's level forecast (HY0) at Addingham and Tadcaster passed through the same ratings, then scaled the
   same way.
2. Catchment areas. OS Open Rivers gives river length, not area. Area is estimated from the river length upstream
   of each link with a power law fitted to EA stations with a published catchment area in and around the Wharfe.
3. Bacterial risk: SwimSignal's published daily risk words at the 7 Wharfe places, from the forecasts it issued
   (state release, issued-YYYY-MM.parquet), as known at each hour.
4. What happened after "now": EA levels (and Tadcaster flow) recorded after the snapshot, kept apart so the page
   can compare the twin's forecast with the record. These hours were not known at "now".

Run with the repository's environment (needs dipcast for the river network):

    PYTHONPATH=src .venv/bin/python -I prototypes/galileo-explorer/build_explorer.py \
      --snapshot prototypes/river-twin/data/wharfe-2026-12-15.json --network river_network.pkl \
      --issued issued-2026-12.parquet --fm DIR_OF_FLOOD_MONITORING_CSVS --hydrology DIR_OF_HYDROLOGY_CSVS \
      --stations stations_meta.json --out prototypes/galileo-explorer/data/explorer-wharfe-2026-12-15.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "river-twin"))
from dipcast.network.rivers import RiverNetwork, bng_to_lonlat, lonlat_to_bng  # noqa: E402
from prepare_snapshot import OUTLET, line_lonlat  # noqa: E402

# Flow stations inside the catchment that report in real time. Netherside Hall's live flow measure exists but was
# empty when read (16 Dec 2026); Hebden Beck and Grimwith (below a reservoir) report level only in real time.
FLOW_GAUGES = {
    "F2002": {"label": "Tadcaster", "area": 818.0, "kind": "measured", "lat": 53.891069, "lon": -1.275556,
              "hydrology": "b9933a62-f326-4d77-9206-ebb335161831"},
    "F1903": {"label": "Addingham", "area": 427.0, "kind": "rated", "lat": 53.939703, "lon": -1.862157,
              "hydrology": "f5b37267-c78d-4e3e-9fca-0a380d46ffc8"},
}
RATING_FIT_END = "2026-07-01"     # rating fitted before this date, checked on the months after it
REGULATED = ("River Washburn", "River Dibb")   # reservoirs upstream: an area ratio says nothing useful there
BOX = (53.6, 54.45, -2.5, -0.9)   # lat0, lat1, lon0, lon1 for the area calibration stations


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hourly(series: pd.Series) -> pd.Series:
    """Mean of 15-minute readings in each clock hour, labelled by the hour's start (as the twin does)."""
    return series.groupby(series.index.floor("h")).mean()


def read_fm(path: Path) -> pd.Series:
    d = pd.read_csv(path)
    d = d[pd.to_numeric(d["value"], errors="coerce").notna()]
    s = pd.Series(d["value"].astype(float).values, index=pd.to_datetime(d["dateTime"], utc=True)).sort_index()
    return s[~s.index.duplicated()]


def read_hy(path: Path) -> pd.Series:
    d = pd.read_csv(path)
    d = d[pd.to_numeric(d["value"], errors="coerce").notna()]
    d = d[d["quality"].isin(["Good", "Estimated", "Unchecked"])]
    s = pd.Series(d["value"].astype(float).values, index=pd.to_datetime(d["dateTime"]).dt.tz_localize("UTC"))
    return s.sort_index()[lambda x: ~x.index.duplicated()]


# ---------------------------------------------------------------- rating curves
def fit_rating(level: pd.Series, flow: pd.Series) -> dict:
    """Q = a * (h - h0) ** b, fitted on log Q by least squares for each h0 on a grid. Returns the parameters and,
    for the hours after RATING_FIT_END, the median absolute percentage error against EA's published flow."""
    j = pd.concat([level.rename("h"), flow.rename("q")], axis=1, join="inner").dropna()
    j = j[j.q > 0]
    fit, chk = j[j.index < RATING_FIT_END], j[j.index >= RATING_FIT_END]
    best = None
    hmin = fit.h.min()
    for h0 in np.arange(hmin - 1.0, hmin - 0.005, 0.005):
        x, y = np.log(fit.h - h0), np.log(fit.q)
        b, loga = np.polyfit(x, y, 1)
        sse = float(np.sum((y - (loga + b * x)) ** 2))
        if best is None or sse < best[0]:
            best = (sse, float(h0), float(math.exp(loga)), float(b))
    _, h0, a, b = best
    pred = a * np.clip(chk.h - h0, 1e-6, None) ** b
    ape = (np.abs(pred - chk.q) / chk.q).median() if len(chk) else float("nan")
    return {"a": round(a, 5), "h0": round(h0, 4), "b": round(b, 4), "n_fit": int(len(fit)),
            "fit_span": [str(fit.index.min())[:10], str(fit.index.max())[:10]],
            "check_span": [str(chk.index.min())[:10], str(chk.index.max())[:10]] if len(chk) else None,
            "check_median_abs_pct_err": round(float(ape) * 100, 1),
            "level_range_fit": [round(float(fit.h.min()), 3), round(float(fit.h.max()), 3)]}


def rate(r: dict, h):
    if h is None or (isinstance(h, float) and math.isnan(h)):
        return None
    return r["a"] * max(h - r["h0"], 1e-6) ** r["b"]


# ---------------------------------------------------------------- catchment areas from river length
def own_upstream_m(net: RiverNetwork, link_id: str, frac: float = 1.0) -> float:
    """River length draining through a point `frac` along a link (m)."""
    return net.link_upstream_m(link_id) + frac * float(net.links.loc[link_id, "length"])


def area_calibration(net: RiverNetwork, stations: list[dict]) -> dict:
    rows = []
    for s in stations:
        a, lat, lon = s.get("catchmentArea"), s.get("lat"), s.get("long")
        if not a or not lat or not lon or s.get("dateClosed"):
            continue
        if not (BOX[0] < lat < BOX[1] and BOX[2] < lon < BOX[3]):
            continue
        sn = net.snap_lonlat(lon, lat, forms=("inlandRiver",))
        if sn is None or sn.dist_m > 150:
            continue
        up = own_upstream_m(net, sn.link_id, sn.frac)
        if up < 2000:
            continue
        rows.append({"label": s["label"], "river": s.get("riverName") if isinstance(s.get("riverName"), str) else None,
                     "area_km2": float(a), "up_km": up / 1000, "snap_m": round(sn.dist_m)})
    d = pd.DataFrame(rows)
    b, loga = np.polyfit(np.log(d.up_km), np.log(d.area_km2), 1)
    resid = np.log(d.area_km2) - (loga + b * np.log(d.up_km))
    d["area_est"] = np.exp(loga + b * np.log(d.up_km))
    return {"k": float(math.exp(loga)), "b": float(b), "n": len(d), "resid_sd_log": float(resid.std(ddof=2)),
            "median_abs_pct_err": float((np.abs(d.area_est - d.area_km2) / d.area_km2).median() * 100),
            "stations": d.round(3).astype(object).where(d.notna(), None).to_dict(orient="records")}


# ---------------------------------------------------------------- bacterial risk as known at each hour
def risk_track(issued: pd.DataFrame, spot: str, hours: pd.DatetimeIndex, now: pd.Timestamp) -> list:
    d = issued[issued.spot == spot].sort_values("issued_at")
    out = []
    times = d.issued_at.values
    for t in hours:
        # the latest forecast issued before the end of this hour; after "now", the one known at now (no hindsight)
        k = np.searchsorted(times, np.datetime64((min(t, now) + pd.Timedelta(hours=1)).tz_convert(None)), side="left") - 1
        if k < 0:
            out.append(None)
            continue
        out.append(int(k))
    used = sorted({k for k in out if k is not None})
    recs = {}
    for k in used:
        r = json.loads(d.iloc[k].record)
        recs[k] = {"issued_at": d.iloc[k].issued_at.isoformat()[:16] + "Z", "now_level": r.get("nowLevel"),
                   "now_score": r.get("nowScore"), "upstream": r.get("upstream"), "recent": r.get("recent"),
                   "reporting": r.get("reporting"), "discharging": r.get("discharging"), "model": r.get("model"),
                   "days": [{"date": x["date"], "level": x["level"], "score": x.get("score"), "by": x.get("by"),
                             "rain": x.get("rain")} for x in r.get("days", [])]}
    keys = {k: i for i, k in enumerate(used)}
    return [keys[k] if k is not None else None for k in out], [recs[k] for k in used]


# ---------------------------------------------------------------- the spatial workstream's daily estimates
def water_day(t: pd.Timestamp) -> str:
    """EA water day (09:00 to 09:00 UTC), labelled by its start date."""
    return (t - pd.Timedelta(hours=9)).strftime("%Y-%m-%d")


def spatial_block(folder: Path, S: dict, now: pd.Timestamp, link_ids: list, ratings: dict, lv_live: dict,
                  tad_q: pd.Series) -> dict:
    """Daily flow estimates from Galileo's spatial estimator (ProjectGalileo PR 18) for every link, kept only for
    water days that had closed by "now" (a water day closes at 09:00 the next day), the daily mean flow at the two
    flow stations for the same days, and a check at Addingham. Addingham has no live flow feed, so the estimator
    does not see its flow in December; but its 2012 to Sept 2022 archive was among the gauges the model learned
    from, so the check is a later-period check at a known gauge, not a never-gauged test."""
    est = pd.read_csv(folder / "wharfe_estimates.csv")
    meta = json.loads((folder / "wharfe_estimates.meta.json").read_text())
    closes = pd.to_datetime(est["date"]).dt.tz_localize("UTC") + pd.Timedelta(hours=33)
    est = est[closes <= now + pd.Timedelta(hours=1)]
    dates = sorted(est["date"].unique())
    code = {"measured": "m", "estimated": "e", "outside_training_range": "x", "no_estimate": "n"}
    by = {d: g.set_index("id") for d, g in est.groupby("date")}
    links = []
    for i in range(len(link_ids)):
        lid = f"link{i}"
        row = []
        for d in dates:
            g = by[d]
            if lid not in g.index:
                row.append(None)
                continue
            r = g.loc[lid]
            st = code.get(r["status"], "n")
            row.append([None if pd.isna(r["flow_m3s"]) else round(float(r["flow_m3s"]), 3),
                        None if pd.isna(r["lo80_m3s"]) else round(float(r["lo80_m3s"]), 3),
                        None if pd.isna(r["hi80_m3s"]) else round(float(r["hi80_m3s"]), 3), st])
        links.append(row)
    # Daily means at the flow stations (Tadcaster measured, Addingham rated), for water days with 20+ hours of record.
    rated = lv_live["F1903"].map(lambda h: rate(ratings["F1903"], h)).dropna()

    def day_mean(series, d):
        t0 = pd.Timestamp(d, tz="UTC") + pd.Timedelta(hours=9)
        r = series[(series.index >= t0) & (series.index < t0 + pd.Timedelta(hours=24))]
        return round(float(r.mean()), 3) if len(r) >= 20 else None
    station_daily = {"F2002": [day_mean(tad_q, d) for d in dates], "F1903": [day_mean(rated, d) for d in dates]}
    # Check at Addingham: its rated daily mean against the estimator and against area ratio from Tadcaster.
    all_est = pd.read_csv(folder / "wharfe_estimates.csv").set_index(["date", "id"])
    k = f"link{ADD_LINK[0]}"
    rows = []
    for d in sorted({i[0] for i in all_est.index}):
        t0 = pd.Timestamp(d, tz="UTC") + pd.Timedelta(hours=9)
        t1 = t0 + pd.Timedelta(hours=24)
        if t1 > now + pd.Timedelta(hours=1):
            continue
        r_add = rated[(rated.index >= t0) & (rated.index < t1)]
        r_tad = tad_q[(tad_q.index >= t0) & (tad_q.index < t1)]
        if len(r_add) < 20 or len(r_tad) < 20 or (d, k) not in all_est.index:
            continue
        e = all_est.loc[(d, k)]
        rows.append({"date": d, "rated": round(float(r_add.mean()), 2),
                     "spatial": round(float(e["flow_m3s"]), 2), "spatial_lo80": round(float(e["lo80_m3s"]), 2),
                     "spatial_hi80": round(float(e["hi80_m3s"]), 2),
                     "area_ratio": round(float(r_tad.mean()) * FLOW_GAUGES["F1903"]["area"] / FLOW_GAUGES["F2002"]["area"], 2)})
    return {"dates": dates, "links": links, "meta": meta, "station_daily": station_daily,
            "check_addingham": rows,
            "source_sha256": sha(folder / "wharfe_estimates.csv")}


ADD_LINK = [None]   # Addingham's link index, set in main()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--network", required=True)
    ap.add_argument("--issued", required=True, help="state release issued-YYYY-MM.parquet")
    ap.add_argument("--fm", required=True, help="folder of flood-monitoring readings CSVs named <measure>.csv")
    ap.add_argument("--hydrology", required=True, help="folder with <tad|add>_{flow-i-900-m3s,level-i-900-m}.csv")
    ap.add_argument("--stations", required=True, help="EA Hydrology stations_meta.json (catchment areas)")
    ap.add_argument("--spatial", help="folder with the spatial workstream's wharfe_estimates.csv and .meta.json")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    snap_path = Path(a.snapshot)
    S = json.loads(snap_path.read_text())
    start, now = pd.Timestamp(S["time"]["start"]), pd.Timestamp(S["time"]["now"])
    n_back, n_ahead = S["time"]["hours_back"], S["time"]["hours_ahead"]
    hours = pd.date_range(start, periods=n_back + n_ahead, freq="h")
    now_i = n_back - 1
    assert hours[now_i] == now

    # ---- network: match the snapshot's links to network links by their drawn geometry
    net = RiverNetwork.load(Path(a.network))
    sn = net.snap_lonlat(OUTLET[2], OUTLET[1])
    _, outlet_node = net.link_nodes(sn.link_id)
    up = [k for k in net.upstream_edges(outlet_node) if not k.startswith("repair:")]
    key = {}
    for lid in up:
        c = line_lonlat(net.links.loc[lid, "geometry"])
        key[(tuple(c[0]), tuple(c[-1]), round(float(net.links.loc[lid, "length"])))] = lid
    link_ids = []
    for l in S["links"]:
        k = (tuple(l["c"][0]), tuple(l["c"][-1]), l["len"])
        if k not in key:
            raise SystemExit(f"snapshot link not found in network: {k}")
        link_ids.append(key[k])

    cal = area_calibration(net, json.loads(Path(a.stations).read_text()))
    area_of = lambda up_m: cal["k"] * (up_m / 1000) ** cal["b"]  # noqa: E731

    # ---- the measured flow stations on the network
    fg = {}
    for gid, g in FLOW_GAUGES.items():
        s = net.snap_lonlat(g["lon"], g["lat"], forms=("inlandRiver",))
        fg[gid] = {**g, "link_id": s.link_id, "frac": s.frac, "up_km": own_upstream_m(net, s.link_id, s.frac) / 1000}
        fg[gid]["area_from_length"] = round(area_of(fg[gid]["up_km"] * 1000), 1)
    idx_of = {lid: i for i, lid in enumerate(link_ids)}
    ADD_LINK[0] = idx_of.get(fg["F1903"]["link_id"])
    # links upstream of Addingham get Addingham as their main donor
    add_node = net.link_nodes(fg["F1903"]["link_id"])[1]
    above_add = set(net.upstream_edges(add_node)) | {fg["F1903"]["link_id"]}

    # ---- ratings, checked on Tadcaster where the live feed has both level and flow
    hy = Path(a.hydrology)
    ratings = {}
    for gid, pre in (("F1903", "add"), ("F2002", "tad")):
        ratings[gid] = fit_rating(read_hy(hy / f"{pre}_level-i-900-m.csv"), read_hy(hy / f"{pre}_flow-i-900-m3s.csv"))
    fm = Path(a.fm)
    lv_live = {g["id"]: hourly(read_fm(fm / f"{g['id']}-level-stage-i-15_min-m.csv")) for g in S["gauges"]
               if (fm / f"{g['id']}-level-stage-i-15_min-m.csv").exists()}
    tad_q = hourly(read_fm(fm / "F2002-flow-logged-i-15_min-m3_s.csv"))
    j = pd.concat([lv_live["F2002"].rename("h"), tad_q.rename("q")], axis=1, join="inner").dropna()
    live_check = float((np.abs([rate(ratings["F2002"], h) for h in j.h] - j.q) / j.q).median() * 100)
    ratings["F2002"]["live_check_median_abs_pct_err"] = round(live_check, 1)
    ratings["F2002"]["live_check_hours"] = int(len(j))

    # ---- hourly flow at the two stations: record before now, kept apart after now; forecast from the twin
    def at(s: pd.Series, t):
        v = s.get(t)
        return None if v is None or pd.isna(v) else float(v)

    model_by = {m["id"]: m for m in S["model"]}
    station, anchors = {}, {}
    for gid in FLOW_GAUGES:
        if gid == "F2002":
            rec = [at(tad_q, t) for t in hours]
        else:
            rec = [rate(ratings[gid], at(lv_live[gid], t)) for t in hours]
        m = model_by[gid]
        # Forecast flow = rating(forecast level) x (flow at now / rating(level at now)). At a measured station the
        # factor removes the rating's offset from EA's live flow at the forecast's start, so the forecast does not
        # jump at now; at a rated station it is close to 1 (the twin rounds its levels to the centimetre).
        r_now = rate(ratings[gid], m["obs"][now_i])
        anchor = (rec[now_i] / r_now) if (rec[now_i] and r_now) else 1.0
        anchors[gid] = round(anchor, 4)
        station[gid] = {
            "obs": [None if v is None else round(v, 3) for v in rec[: n_back]],
            "after": [None if v is None else round(v, 3) for v in rec[n_back:]],   # recorded after "now": hindsight
            "p10": [round(anchor * rate(ratings[gid], v), 3) for v in m["p10"]],
            "p50": [round(anchor * rate(ratings[gid], v), 3) for v in m["p50"]],
            "p90": [round(anchor * rate(ratings[gid], v), 3) for v in m["p90"]],
            "anchor": round(anchor, 4),
        }

    # ---- estimated flow on every link
    q_spec = {gid: np.array([np.nan if v is None else v for v in station[gid]["obs"]]) / FLOW_GAUGES[gid]["area"]
              for gid in FLOW_GAUGES}
    f_spec = {gid: {k: np.array(station[gid][k]) / FLOW_GAUGES[gid]["area"] for k in ("p10", "p50", "p90")}
              for gid in FLOW_GAUGES}
    gauge_link = {fg[g]["link_id"]: g for g in fg}
    links = []
    for i, (l, lid) in enumerate(zip(S["links"], link_ids, strict=True)):
        up_m = own_upstream_m(net, lid)
        area = area_of(up_m)
        regulated = (l["name"] in REGULATED) or False
        donor = "F1903" if lid in above_add else "F2002"
        mx, my = lonlat_to_bng(*l["c"][len(l["c"]) // 2])
        gx, gy = lonlat_to_bng(fg[donor]["lon"], fg[donor]["lat"])
        dist_km = math.hypot(mx - gx, my - gy) / 1000
        ratio = area / FLOW_GAUGES[donor]["area"]
        links.append({"i": i, "up_km": round(up_m / 1000, 2), "area": round(area, 1), "donor": donor,
                      "dist_km": round(dist_km, 1), "ratio": round(ratio, 3), "regulated": regulated,
                      "gauge": gauge_link.get(lid)})
    # tributaries of a regulated river are regulated too only if they join below the dam; keep the flag on the
    # named river itself (the dams sit on it), which is the conservative reading for a first prototype

    out = {
        "schema": "swimsignal.galileo-explorer", "version": 1, "river": S["river"],
        "status": "research prototype, not published",
        "made_from": {"snapshot": snap_path.name, "snapshot_sha256": sha(snap_path), "issued": Path(a.issued).name,
                      "issued_sha256": sha(Path(a.issued))},
        "time": {"start": S["time"]["start"], "now": S["time"]["now"], "hours_back": n_back, "hours_ahead": n_ahead,
                 "after_read_to": str(max(tad_q.index.max(), *(s.index.max() for s in lv_live.values())))[:16] + "Z"},
        "flow": {
            "stations": {gid: {"label": g["label"], "area_km2": g["area"], "kind": g["kind"], "lat": g["lat"],
                               "lon": g["lon"], "link": idx_of.get(fg[gid]["link_id"]), "up_km": round(fg[gid]["up_km"], 1),
                               "area_from_length": fg[gid]["area_from_length"], "rating": ratings[gid], **station[gid]}
                         for gid, g in FLOW_GAUGES.items()},
            "area_fit": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in cal.items()},
            "links": links,
            "q_spec": {gid: [None if np.isnan(v) else round(float(v), 6) for v in q_spec[gid]] for gid in q_spec},
            "f_spec": {gid: {k: [round(float(v), 6) for v in f_spec[gid][k]] for k in f_spec[gid]} for gid in f_spec},
        },
        "levels_after": {gid: [None if (v := at(s, t)) is None else round(v, 3) for t in hours[n_back:]]
                         for gid, s in lv_live.items()},
    }

    issued = pd.read_parquet(a.issued)
    issued["issued_at"] = pd.to_datetime(issued["issued_at"], utc=True)
    risk = {}
    for p in S["places"]:
        track, recs = risk_track(issued, p["id"], hours, now)
        risk[p["id"]] = {"track": track, "issues": recs}
    out["risk"] = risk

    if a.spatial:
        out["spatial"] = spatial_block(Path(a.spatial), S, now, link_ids, ratings, lv_live, tad_q)

    Path(a.out).write_text(json.dumps(out, separators=(",", ":"), allow_nan=False))
    print(f"wrote {a.out}: {len(links)} links, area fit n={cal['n']} b={cal['b']:.3f} "
          f"median area error {cal['median_abs_pct_err']:.0f}%; ratings "
          + ", ".join(f"{g} check {ratings[g]['check_median_abs_pct_err']}%" for g in ratings)
          + f"; Tadcaster live rating check {live_check:.1f}% on {len(j)} h")
    for gid in FLOW_GAUGES:
        print(gid, "area published", FLOW_GAUGES[gid]["area"], "from length", fg[gid]["area_from_length"])
    _ = bng_to_lonlat


if __name__ == "__main__":
    main()
