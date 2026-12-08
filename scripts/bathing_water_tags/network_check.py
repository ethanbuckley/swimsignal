"""Where each tagged overflow the model does not count (tags.py's a_cases.csv) sits on the river network, relative to
its spot (docs/BATHING-WATER-TAGS-AUDIT-2026-12.md). Places each spot's pin as the build does (transport.locate_pin with
spots.json's kind and river), checks that the model's own list from this overflow table matches the live file, then for
each case: is its snapped link on the spot's upstream trace; if it shares the pin's link, how many metres below or above
the pin; where its water and the spot's meet downstream; whether its link reaches the sea at all (the build's own
sea-end rule, network.fixes); and the nearest link that is on the trace. Also counts, as a first look, the other
overflows within 10 km of a listed spot whose link cannot reach the sea.

Reads only. Set DIPCAST_ROOT and DIPCAST_STATE to scratch folders first; --processed may be the main checkout's
data/processed, which is opened for reading only (the network pickle, overflows.parquet).

    DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch> python scripts/bathing_water_tags/network_check.py \
        --live <fetched dir> --cases <out>/a_cases.csv --processed <data/processed> --out <dir>
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", type=Path, required=True)
    ap.add_argument("--cases", type=Path, required=True)
    ap.add_argument("--processed", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    for k in ("DIPCAST_ROOT", "DIPCAST_STATE"):
        if not os.environ.get(k) or Path(os.environ[k]).resolve() == a.processed.resolve():
            raise SystemExit(f"set {k} to a scratch folder first")

    from shapely.geometry import Point

    from dipcast import config
    from dipcast.model import transport
    from dipcast.network import fixes as nf
    from dipcast.network.rivers import RiverNetwork, bng_to_lonlat, lonlat_to_bng

    net = RiverNetwork.load(a.processed / "river_network.pkl")
    ov = pd.read_parquet(a.processed / "overflows.parquet")
    byid = ov.set_index("site_id")
    spots = {s["id"]: s for s in json.loads((a.live / "spots.json").read_text())["spots"]}
    cases = pd.read_csv(a.cases)
    L, g = net.links, net.graph
    cap = config.MAX_UPSTREAM_KM * 1000
    sea = nf.sea_ends(net, net.node_points())
    to_sea = nf.draining(g, sea)

    def name(lid):
        if str(lid).startswith("repair:"):
            return "(gap repair)"
        v = L.at[lid, "watercourse_name"] if lid in L.index else None
        return v if isinstance(v, str) and v else f"(unnamed {L.at[lid, 'form']})"

    def latlon(xy):
        return [round(v, 5) for v in bng_to_lonlat(*xy)[::-1]]

    sanity, rows = {}, []
    for sid in cases["spot"].unique():
        s = spots[sid]
        kind, river = transport.spot_hints(s.get("kind"), s.get("river"))
        pin = transport.locate_pin(net, s["lon"], s["lat"], kind_hint=kind, river_hint=river, name=s.get("name"))
        trace, _ = transport.upstream_lengths(net, pin.trace_node, cap)
        mine = set(transport.upstream_overflows(net, pin, ov, velocity_ms=config.RIVER_VELOCITY_MS)["site_id"])
        live = {o["site_id"] for o in json.loads((a.live / "upstream" / f"{sid}.json").read_text())["overflows"]}
        sanity[sid] = {"pin": pin.mode, "water": pin.watercourse, "live": len(live), "this_table": len(mine),
                       "same": len(live & mine), "live_only": sorted(live - mine), "table_only": sorted(mine - live)}
        pin_down = net.downstream_nodes(pin.trace_node, 150_000)
        pin_m = pin.snap.frac * float(L.at[pin.snap.link_id, "length"]) if pin.mode == "river" and pin.snap else 0.0
        for c in cases[cases["spot"] == sid].itertuples():
            rec = {"spot": sid, "site_id": c.site_id, "pin": pin.mode, "pin_water": pin.watercourse}
            if c.site_id not in byid.index:
                rows.append({**rec, "note": "not in the overflow table"})
                continue
            o = byid.loc[c.site_id]
            lid = o["link_id"]
            s_node, e_node = net.link_nodes(lid)
            rec.update(snapped_to=name(lid), snap_m=round(float(o["snap_dist_m"]), 1), position=o["position_source"],
                       confidence=o["snap_confidence"], on_trace=lid in trace, reaches_sea=e_node in to_sea)
            length = float(L.at[lid, "length"])
            if pin.mode == "river" and pin.snap is not None and lid == pin.snap.link_id:
                rec["m_below_pin_same_link"] = round((float(o["frac"]) - pin.snap.frac) * length, 1)
            elif s_node in pin_down:
                rec["km_below_pin"] = round((pin_down[s_node] - pin_m + float(o["frac"]) * length) / 1000, 2)
            down = net.downstream_nodes(e_node, 150_000)
            common = set(down) & set(pin_down)
            if common and "m_below_pin_same_link" not in rec and "km_below_pin" not in rec:
                m = min(common, key=lambda n: down[n] + pin_down[n])
                rec["meets_spot_water_m_below_pin"] = round(pin_down[m] - pin_m, 1)
                rec["meets_after_m_from_overflow_link_end"] = round(down[m], 1)
            geom = L.at[lid, "geometry"]
            if not rec["reaches_sea"]:
                ex, ey = geom.coords[-1]
                rec["dead_end_at"] = latlon((ex, ey))
                for nl, cc in net.candidates_xy(ex, ey, 2500).iterrows():
                    if nl in trace:
                        rec["nearest_trace_link_to_dead_end"] = {"name": name(nl), "m": round(float(cc["dist_m"]), 1)}
                        break
            x, y = lonlat_to_bng(float(o["lon"]), float(o["lat"]))
            for nl, cc in net.candidates_xy(x, y, 2500).iterrows():
                if nl in trace:
                    rec["nearest_trace_link_to_overflow"] = {"name": name(nl), "m": round(float(cc["dist_m"]), 1)}
                    break
            rec["projected_frac_on_snapped_link"] = round(geom.project(Point(x, y)) / geom.length, 3)
            rows.append(rec)

    # A first look, not checked case by case: overflows on links that cannot reach the sea, within 10 km of a spot.
    ov2 = ov[ov["link_id"].isin(L.index)].copy()
    ov2["reaches_sea"] = ov2["link_id"].map(L["end_node"]).isin(to_sea)
    dead = ov2[~ov2["reaches_sea"] & (ov2["form"] != "canal")].copy()
    P = np.array([[s["lat"], s["lon"]] for s in spots.values()])
    ids = list(spots)
    p = np.pi / 180
    near = []
    for r in dead.itertuples():
        h = (np.sin((P[:, 0] - r.lat) * p / 2) ** 2
             + np.cos(r.lat * p) * np.cos(P[:, 0] * p) * np.sin((P[:, 1] - r.lon) * p / 2) ** 2)
        d = 12742 * np.arcsin(np.sqrt(h))
        near.append((round(float(d.min()), 2), ids[int(d.argmin())]))
    dead["nearest_spot_km"], dead["nearest_spot"] = [n[0] for n in near], [n[1] for n in near]
    close = dead[dead["nearest_spot_km"] <= 10].sort_values(["nearest_spot", "nearest_spot_km"])
    close[["site_id", "company", "receiving_watercourse", "snap_dist_m", "form", "position_source", "nearest_spot",
           "nearest_spot_km"]].round({"snap_dist_m": 1}).to_csv(a.out / "dead_end_overflows_near_spots.csv", index=False)
    summary = {"overflows_in_table": int(len(ov2)), "not_reaching_sea": int((~ov2["reaches_sea"]).sum()),
               "inland_not_reaching_sea": int(len(dead)), "within_10km_of_a_spot": int(len(close)),
               "spots": int(close["nearest_spot"].nunique()), "snap_over_300m": int((close["snap_dist_m"] > 300).sum())}
    (a.out / "network_check.json").write_text(json.dumps({"sanity": sanity, "cases": rows, "dead_ends": summary},
                                                         indent=1, default=str))
    print(json.dumps({"sanity": {k: {x: v[x] for x in ("live", "this_table", "same")} for k, v in sanity.items()},
                      "dead_ends": summary}, indent=1))


if __name__ == "__main__":
    main()
