"""Assemble the Wharfe twin's snapshot: river geometry, overflow records and the model part.

Inputs (none of them is written to):
  --network   the build's OS Open Rivers network, the `data-v1` release asset river_network.pkl
  --latest    the build's state asset live_latest.parquet (overflow positions and status now)
  --history   the build's state asset live_history.parquet (every distinct status the build has polled)
  --model     the model part made by build_snapshot.js (buildModelPart, packed as in README.md)
  --out       the snapshot JSON the page reads

Run from the repository root with the project environment, for example:
  PYTHONPATH=src .venv/bin/python prototypes/river-twin/prepare_snapshot.py --network ... --out prototypes/river-twin/data/wharfe-2026-12-15.json

What it decides, and why:
- The catchment is every link upstream of the Tadcaster gauge (F2002), traced on the network as the build traces
  overflows to swim spots. Below Tadcaster the Wharfe is tidal-influenced near the Ouse and has no gauge the
  model can fit, so the twin stops there.
- An overflow is in the twin if its published outlet position snaps (within the build's SNAP_MAX_M) to a link in
  that set. The build's hand-checked joins (data/raw/overflow_joins.csv) are not applied: this is a prototype, and
  the page marks positions more than 100 m from the river as approximate.
- Overflow events are rebuilt from the build's poll history: each (start, end) pair the feed reported, and each
  start seen while the monitor read "discharging". A start whose end the build never saw ends at the next start at that
  site or the first later poll that read "not discharging" (end_kind "next poll"); with neither, it is "running" if
  the monitor reads "discharging" now and "unknown" otherwise (see events_for).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from dipcast import config  # noqa: E402
from dipcast.network.rivers import RiverNetwork, bng_to_lonlat  # noqa: E402

OUTLET = ("F2002", 53.890881, -1.275696)
# EA flood-monitoring stations on the Wharfe with a level series in metres, upstream of the outlet (read 15 Dec 2026).
GAUGES = [
    # id, label, lat, lon, typical low, typical high, max on record
    ("L1907", "Kettlewell", 54.143807, -2.050474, 0.172, 1.8, 2.838),
    ("F1906", "Netherside Hall", 54.080705, -2.024779, 0.3, 2.2, 4.223),
    ("F1903", "Addingham", 53.939721, -1.862096, 0.189, 1.87, 2.631),
    ("F1902", "Ilkley", 53.929346, -1.83091, 0.09, 1.8, 3.487),
    ("L2009", "Otley", 53.907954, -1.694001, 0.36, 1.2, 2.462),
    ("L2008", "Pool Bridge", 53.905078, -1.630095, 0.09, 3.1, 3.996),
    ("L2007", "Arthington", 53.903016, -1.552492, 0.319, 3.5, 4.329),
    ("L2005", "Collingham", 53.912329, -1.418426, 0.345, 3.0, 5.246),
    ("F2004", "Flint Mill", 53.920115, -1.358935, 0.403, 2.6, 3.743),
    ("F2002", "Tadcaster", 53.890881, -1.275696, 0.177, 2.5, 4.508),
]
# EA rain gauges inside the catchment whose readings the model part carries.
RAIN_GAUGES = {"063518": (53.876, -1.532), "062046": (54.071, -1.914), "060947": (54.219, -2.195),
               "073422": (54.1, -2.164), "063028": (54.012, -1.767)}
PLACES = [  # the site's own places on the Wharfe (spots.csv, spots-osm.csv)
    ("bw-uke4100-08901", "Wharfe at Cromwheel, Ilkley (bathing water)", 53.93189, -1.81618, "bathing water"),
    ("bw-uke4200-08904", "Wharfe at Wilderness Carpark, Wetherby (bathing water)", 53.92655, -1.38542, "bathing water"),
    ("wharfe-bolton-abbey", "Bolton Abbey", 53.987, -1.889, "swim spot"),
    ("wharfe-burnsall", "Burnsall", 54.047, -1.953, "swim spot"),
    ("wharfe-appletreewick", "Appletreewick", 54.0331, -1.9207, "swim spot"),
    ("wharfe-linton-falls", "Linton Falls", 54.068, -2.0, "swim spot"),
    ("osm-wharfe-greenholme", "Greenholme, Burley-in-Wharfedale", 53.92277, -1.74892, "swim spot"),
]
TOWNS = [("Grassington", 54.07, -1.998), ("Ilkley", 53.925, -1.822), ("Otley", 53.905, -1.692),
         ("Wetherby", 53.928, -1.386), ("Tadcaster", 53.884, -1.262), ("Kettlewell", 54.147, -2.047)]
MIN_UPSTREAM_M = 4000   # draw links with at least this much river upstream, plus every link an overflow drains along
SIMPLIFY_M = 40


def r5(x: float) -> float:
    return round(float(x), 5)


def line_lonlat(geom) -> list[list[float]]:
    g = geom.simplify(SIMPLIFY_M)
    out = []
    for x, y in g.coords:
        lon, lat = bng_to_lonlat(x, y)
        out.append([r5(lon), r5(lat)])
    return out


def events_for(sites: set[str], history: pd.DataFrame, latest: pd.DataFrame) -> pd.DataFrame:
    """Discharge events for the sites, from the poll history. The history keeps one row per distinct (site,
    status, status start); `first_fetched_at` is when the build first saw that row (NaT for rows kept from before
    the column existed). A start whose end the feed never reported ends at the earliest of: the next start at
    the same site, and the first poll seen reading "not discharging" after it ("next poll"). With neither, it is
    running if the monitor reads "discharging" now, and otherwise its end is unknown."""
    h = history[history.site_id.isin(sites)]
    rows: dict = {}
    for r in h.itertuples():
        if pd.notna(r.latest_event_start):
            end = r.latest_event_end if pd.notna(r.latest_event_end) and r.latest_event_end >= r.latest_event_start else pd.NaT
            key = (r.site_id, r.latest_event_start)
            if key not in rows or (pd.isna(rows[key]) and pd.notna(end)):
                rows[key] = end
        if r.status == 1 and pd.notna(r.status_start):
            rows.setdefault((r.site_id, r.status_start), pd.NaT)
    ev = pd.DataFrame([(s, a, b) for (s, a), b in rows.items()], columns=["site_id", "start", "end"])
    ev = ev.sort_values(["site_id", "start"]).reset_index(drop=True)
    ev["end_kind"] = np.where(ev.end.notna(), "reported", "")
    now_on = set(latest.loc[latest.status == 1, "site_id"])
    stops = h[(h.status == 0) & h.first_fetched_at.notna()]
    for i, r in ev[ev.end.isna()].iterrows():
        cands = []
        nxt = ev[(ev.site_id == r.site_id) & (ev.start > r.start)]
        if len(nxt):
            cands.append(nxt.start.iloc[0])
        st = stops[(stops.site_id == r.site_id) & (stops.first_fetched_at > r.start)]
        if len(st):
            cands.append(st.first_fetched_at.min())
        if cands:
            ev.loc[i, ["end", "end_kind"]] = [min(cands), "next poll"]
        elif r.site_id in now_on and not len(nxt):
            ev.loc[i, "end_kind"] = "running"
        else:
            ev.loc[i, "end_kind"] = "unknown"
    # merge overlaps at a site (a start seen while "discharging" inside a reported event)
    out = []
    for site, g in ev.groupby("site_id", sort=False):
        cur = None
        for r in g.itertuples(index=False):
            if cur is not None and pd.notna(cur[2]) and r.start <= cur[2]:
                kind = "next poll" if "next poll" in (cur[3], r.end_kind) else cur[3]
                cur = (cur[0], cur[1], max(cur[2], r.end) if pd.notna(r.end) else cur[2], kind)
                continue
            if cur is not None:
                out.append(cur)
            cur = (site, r.start, r.end, r.end_kind)
        if cur is not None:
            out.append(cur)
    return pd.DataFrame(out, columns=["site_id", "start", "end", "end_kind"])


def decode_delta(s: str) -> list[float | None]:
    out, prev = [], None
    for tok in s.split(","):
        if tok == "":
            out.append(None)
            continue
        v = int(tok) if prev is None else prev + int(tok)
        out.append(v / 100)
        prev = v
    return out


def decode_rle(s: str, scale: float = 10.0) -> list[float | None]:
    out = []
    for tok in s.split(","):
        if tok.startswith("z"):
            out += [0.0] * int(tok[1:])
        else:
            v = int(tok)
            out.append(None if v < 0 else v / scale)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--network", required=True)
    ap.add_argument("--latest", required=True)
    ap.add_argument("--history", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--grid", required=True, help="JSON list of [lat, lon, [gauge ids]] used by the model part")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    net = RiverNetwork.load(Path(a.network))
    snap = net.snap_lonlat(OUTLET[2], OUTLET[1])
    _, outlet_node = net.link_nodes(snap.link_id)
    up = {k: v for k, v in net.upstream_edges(outlet_node).items() if not k.startswith("repair:")}
    L = net.links.loc[list(up)].copy()
    L["dist_out"] = [up[i] for i in L.index]   # metres from the link's downstream end to the outlet
    L["up_m"] = [net.upstream_m.get(n, 0.0) for n in L["end_node"]]
    ids = list(L.index)
    pos = {lid: i for i, lid in enumerate(ids)}
    # next link downstream, within the set
    nxt = {}
    for lid in ids:
        e = L.at[lid, "end_node"]
        cands = [net.graph.edges[e, s]["link"] for s in net.graph.successors(e)]
        cands = [c for c in cands if c in pos]
        nxt[lid] = min(cands, key=lambda c: L.at[c, "dist_out"]) if cands else None

    latest = pd.read_parquet(a.latest)
    box = latest[latest.lat.between(53.8, 54.35) & latest.lon.between(-2.4, -1.2)].reset_index(drop=True)
    sn = net.snap_many(box.lon.values, box.lat.values)
    box = pd.concat([box, sn], axis=1)
    ov = box[box.link_id.isin(pos)].copy()
    ov["dist_out"] = [L.at[l, "dist_out"] + (1 - f) * L.at[l, "length"] for l, f in zip(ov.link_id, ov.frac, strict=True)]

    keep = set(L.index[L.up_m >= MIN_UPSTREAM_M])
    for lid in ov.link_id:
        while lid is not None and lid not in keep:
            keep.add(lid)
            lid = nxt[lid]
    # keep the chain down to the outlet for everything kept
    for lid in list(keep):
        n = nxt[lid]
        while n is not None and n not in keep:
            keep.add(n)
            n = nxt[n]
    kept = [lid for lid in ids if lid in keep]
    kidx = {lid: i for i, lid in enumerate(kept)}

    def gauge_link(lat, lon):
        s = net.snap_lonlat(lon, lat, forms=("inlandRiver",))
        return s.link_id, s.frac, s.dist_m

    gauges = []
    for gid, label, lat, lon, lo, hi, mx in GAUGES:
        lid, frac, dm = gauge_link(lat, lon)
        gauges.append({"id": gid, "label": label, "lat": lat, "lon": lon, "typical_low": lo, "typical_high": hi,
                       "max_on_record": mx, "link": kidx.get(lid),
                       "dist_out_m": round(L.at[lid, "dist_out"] + (1 - frac) * L.at[lid, "length"])})
    gauge_by_link = {g["link"]: g["id"] for g in gauges if g["link"] is not None}
    # the gauge that reads for each link: the first gauge at or below it
    reads = {}
    for lid in kept:
        n = lid
        while n is not None and kidx.get(n) not in gauge_by_link:
            n = nxt[n]
        reads[lid] = gauge_by_link.get(kidx.get(n)) if n is not None else "F2002"

    links = []
    for lid in kept:
        r = L.loc[lid]
        links.append({"c": line_lonlat(r.geometry), "len": round(float(r.length)), "d": round(float(r.dist_out)),
                      "up": round(float(r.up_m)), "next": kidx.get(nxt[lid]) if nxt[lid] else None,
                      "name": r.watercourse_name if isinstance(r.watercourse_name, str) else None,
                      "gauge": reads[lid]})

    hist = pd.read_parquet(a.history)
    ev = events_for(set(ov.site_id), hist, latest)
    model = json.loads(Path(a.model).read_text())
    now = pd.Timestamp(model["now"])
    start = pd.Timestamp(model["start"])
    lookback = start - pd.Timedelta(hours=48)   # events up to two days before the window, for pulses still travelling
    ev = ev[(ev.end.isna() & (ev.start >= lookback - pd.Timedelta(days=5))) | (ev.end >= lookback)]
    ev = ev[ev.start <= now]

    def iso(t):
        return None if pd.isna(t) else pd.Timestamp(t).strftime("%Y-%m-%dT%H:%MZ")

    overflows = []
    for r in ov.sort_values("dist_out", ascending=False).itertuples():
        e = ev[ev.site_id == r.site_id]
        overflows.append({
            "id": r.site_id, "lat": r5(r.lat), "lon": r5(r.lon), "watercourse": r.receiving_watercourse,
            "link": kidx[r.link_id], "frac": round(float(r.frac), 3), "snap_m": round(float(r.dist_m)),
            "dist_out_m": round(float(r.dist_out)), "status_now": int(r.status),
            "events": [[iso(x.start), iso(x.end), x.end_kind] for x in e.itertuples()],
        })

    grid = json.loads(Path(a.grid).read_text())
    catch = unary_union([geom.buffer(2500) for geom in L.geometry]).simplify(400)
    outline = [[r5(lon), r5(lat)] for lon, lat in (bng_to_lonlat(x, y) for x, y in catch.exterior.coords)]

    # decode the packed model part
    gm = []
    for g in model["gauges"]:
        gm.append({
            "id": g["id"], "obs": decode_delta(g["obs"]), "model_past": decode_delta(g["model_past"]),
            "p10": decode_delta(g["p10"]), "p50": decode_delta(g["p50"]), "p90": decode_delta(g["p90"]),
            "rain_past": decode_rle(g["rain50"])[:72],
            "rain_p50": decode_rle(g["rain50"])[72:], "rain_p10": decode_rle(g["rain10"]), "rain_p90": decode_rle(g["rain90"]),
            "fit": g["fit"], "beta": g["beta"], "scores_test": g["test"], "scores_train": g["train"],
            "n_test_issues": g["n_test"], "n_train_issues": g["n_train"],
        })
    snapshot = {
        "schema": "swimsignal.river-twin", "version": 1, "river": "River Wharfe",
        "made": "2026-12-15", "status": "research prototype, not published",
        "time": {"now": model["now"], "start": model["start"], "hours_back": 72, "hours_ahead": 120,
                 "record_start": model["record_start"], "test_start": model["test_start"], "inputs_read": model["fetched"]},
        "ensemble_members": model["members"],
        "outline": outline, "links": links, "gauges": gauges, "model": gm,
        "overflows": overflows, "places": [dict(zip(["id", "name", "lat", "lon", "kind"], p, strict=True)) for p in PLACES],
        "towns": [dict(zip(["name", "lat", "lon"], t, strict=True)) for t in TOWNS],
        "rain_grid": [[p[0], p[1]] for p in grid],
        "rain_field_3h": [decode_rle(f) for f in model["field"]],
        "rain_gauges": [{"id": k, "lat": v[0], "lon": v[1], "hourly": decode_rle(model["rg"][k])} for k, v in RAIN_GAUGES.items() if k in model["rg"]],
        "sources": {
            "levels": "Environment Agency flood-monitoring API, 15-minute levels averaged by hour (Open Government Licence v3.0)",
            "rain_gauges": "Environment Agency flood-monitoring API, 15-minute rainfall summed by hour (Open Government Licence v3.0)",
            "rain_model": "Open-Meteo forecast API, best-match hourly precipitation, past 30 days and 6 days ahead (CC BY 4.0)",
            "rain_ensemble": "Open-Meteo ensemble API, ECMWF IFS 0.25 degree, 51 members (CC BY 4.0)",
            "overflows": "National Storm Overflow Hub live layers as polled by the SwimSignal build (Yorkshire Water, CC BY 4.0)",
            "rivers": "OS Open Rivers (Open Government Licence v3.0), contains OS data (c) Crown copyright and database right 2026",
        },
        "counts": {"links_in_catchment": len(ids), "links_drawn": len(kept), "km_of_river": round(float(L.length.sum()) / 1000, 1),
                   "overflows": len(overflows), "overflow_events_in_window": int(sum(len(o["events"]) for o in overflows))},
        "snap_max_m": config.SNAP_MAX_M,
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(snapshot, separators=(",", ":")))
    print(json.dumps(snapshot["counts"]), Path(a.out).stat().st_size, "bytes")


if __name__ == "__main__":
    main()
