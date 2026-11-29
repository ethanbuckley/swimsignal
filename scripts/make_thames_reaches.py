"""Make the two files that place the Thames's lock reaches (thames_stream.py): data/raw/thames_line.json, the main line
of the Thames from Cricklade to Richmond, and data/raw/thames_locks.csv, the 45 locks the Agency's page names, in its
order, with their positions. No request: it reads three files.

    uv run python scripts/make_thames_reaches.py --feed feed.json --osm locks.json [--gpkg oprvrs_gb.gpkg]

--feed  the page as the content API gave it (thames_stream.FEED_URL), for the lock names and their order.
--osm   OpenStreetMap's locks in the Thames's box, from one Overpass request:
        [out:json][timeout:90];(nwr["lock"="yes"](51.38,-1.75,51.82,-0.28);nwr["waterway"="lock"](51.38,-1.75,51.82,-0.28););
        out center tags;
--gpkg  OS Open Rivers (config.RIVERS_GPKG), read only.

The line: OS Open Rivers' links in the box, joined where two ends are under 300 m apart (the network has gaps), and the
shortest path from Cricklade to Richmond with links named "River Thames" counted at a twentieth of their length, then
simplified to 10 m. A lock is the mean of its OpenStreetMap elements' centres (a lock and its gates); Teddington's
barge and launch locks are one. Fails if a lock is missing or the locks are out of order along the line.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

import networkx as nx
import numpy as np
import pyogrio
from pyproj import Transformer
from shapely.geometry import LineString

from dipcast import config, thames_stream

BOX = (409000, 160000, 530000, 217000)   # British National Grid, Cricklade to Richmond
START, END = (51.6440, -1.8550), (51.4600, -0.3070)   # Cricklade; Richmond, below Teddington
GAP_M = 300.0
OTHER_NAME_COST = 20.0
KENNET = {"blakeslock"}
SAME = {"teddingtonbargelock": "teddingtonlock", "teddingtonlaunchlock": "teddingtonlock"}


def lock_names(feed: dict) -> list[str]:
    names = []
    for x in thames_stream.parse(feed)["reaches"]:
        for n in thames_stream.reach_locks(x["reach"]):
            if n and n not in names:
                names.append(n)
    return names


def lock_positions(osm: dict, names: list[str]) -> list[dict]:
    found: dict[str, list] = {}
    for x in osm["elements"]:
        t = x.get("tags", {})
        n = t.get("lock_name") or t.get("name") or ""
        if "boat roller" in n.lower():
            continue
        k = SAME.get(thames_stream.key(n), thames_stream.key(n))
        c = x.get("center") or {"lat": x.get("lat"), "lon": x.get("lon")}
        if c.get("lat") is not None:
            found.setdefault(k, []).append((c["lat"], c["lon"], f"{x['type']}/{x['id']}"))
    out = []
    for n in names:
        got = found.get(thames_stream.key(n))
        if not got:
            sys.exit(f"no OpenStreetMap lock named {n}")
        out.append({"name": n, "river": "River Kennet" if thames_stream.key(n) in KENNET else "River Thames",
                    "lat": round(sum(g[0] for g in got) / len(got), 5), "lon": round(sum(g[1] for g in got) / len(got), 5),
                    "osm": ";".join(g[2] for g in got)})
    return out


def main_line(gpkg: Path) -> LineString:
    links = pyogrio.read_dataframe(gpkg, layer="watercourse_link", bbox=BOX)
    links = links[links["form"].isin(["inlandRiver", "tidalRiver", "canal", "lake"])]
    g, ends = nx.Graph(), {}
    for r in links.itertuples():
        cs = list(r.geometry.coords)
        ends[r.start_node], ends[r.end_node] = cs[0], cs[-1]
        cost = 1.0 if r.watercourse_name == "River Thames" else OTHER_NAME_COST
        g.add_edge(r.start_node, r.end_node, w=r.length * cost, coords=cs)
    ids = list(ends)
    xy = np.array([ends[k] for k in ids])
    for i, k in enumerate(ids):
        d = np.hypot(xy[:, 0] - xy[i, 0], xy[:, 1] - xy[i, 1])
        for j in np.where((d > 0) & (d < GAP_M))[0]:
            if j > i and not g.has_edge(k, ids[j]):
                g.add_edge(k, ids[j], w=float(d[j]) * 3, coords=[ends[k], ends[ids[j]]])
    to_bng = Transformer.from_crs(4326, 27700, always_xy=True)

    def nearest(lat, lon):
        x, y = to_bng.transform(lon, lat)
        return ids[int(np.argmin(np.hypot(xy[:, 0] - x, xy[:, 1] - y)))]
    path = nx.shortest_path(g, nearest(*START), nearest(*END), weight="w")
    coords: list = []
    for a, b in zip(path, path[1:]):
        cs = g.edges[a, b]["coords"]
        if np.hypot(cs[0][0] - ends[a][0], cs[0][1] - ends[a][1]) > np.hypot(cs[-1][0] - ends[a][0], cs[-1][1] - ends[a][1]):
            cs = cs[::-1]
        coords.extend(cs if not coords else cs[1:])
    return LineString(coords).simplify(10)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--feed", type=Path, required=True)
    ap.add_argument("--osm", type=Path, required=True)
    ap.add_argument("--gpkg", type=Path, default=config.RIVERS_GPKG)
    a = ap.parse_args(argv)
    locks = lock_positions(json.loads(a.osm.read_text()), lock_names(json.loads(a.feed.read_text())))
    line = main_line(a.gpkg)
    placed = thames_stream.thames_locks(locks, line)   # raises if out of order
    thames_stream.LINE.write_text(json.dumps({
        "source": "OS Open Rivers (watercourse_link), main line of the River Thames from Cricklade to Richmond, "
                  "simplified to 10 m by scripts/make_thames_reaches.py",
        "licence": "Contains OS data © Crown copyright and database right 2026, Open Government Licence v3.0",
        "crs": "EPSG:27700", "length_km": round(line.length / 1000, 1),
        "coords": [[round(x), round(y)] for x, y in line.coords]}, separators=(",", ":")) + "\n")
    with open(thames_stream.LOCKS, "w", newline="", encoding="utf-8") as f:
        f.write("# The locks the Environment Agency's River Thames conditions page names, in its order. Positions from "
                "OpenStreetMap, © OpenStreetMap contributors, ODbL 1.0 (scripts/make_thames_reaches.py)\n")
        w = csv.DictWriter(f, fieldnames=["name", "river", "lat", "lon", "osm"])
        w.writeheader()
        w.writerows(locks)
    for lk in placed:
        print(f"{lk.name:22s} {lk.km:7.2f} km  {lk.off_m:4.0f} m off the line")
    print(f"line {line.length / 1000:.1f} km, {len(line.coords)} points; {len(locks)} locks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
