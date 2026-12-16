"""Every river in Great Britain as vector tiles (stage 2 prototype), from OS Open Rivers (river_network.pkl in the
data-v1 release, Open Government Licence v3.0), with the length of river upstream of each link, so the map can
draw a river's width by its size. Ireland's main rivers, the land and the lakes come from Natural Earth 10 m
(public domain: ne_10m_rivers_europe, ne_10m_land, ne_10m_lakes, ne_10m_lakes_europe as GeoJSON in IN_DIR).

    python3 make_rivers.py IN_DIR OUT_DIR        then the tippecanoe commands in stage2/NOTES.md

Writes four files to OUT_DIR:
  rivers_hi.geojsonl  every link: i (the link's number, for a future per-link layer such as flow or spill water),
                      u (km of river upstream, one decimal), n (the watercourse name, where it has one),
                      lk (1 for a line through a lake)
  rivers_lo.geojsonl  links of 3 km upstream or more, merged into lines by name and size band (u = 3, 10, 40 or
                      150), for zooms 0 to 9
  land.geojsonl, lakes.geojsonl   Natural Earth, clipped to the box
"""
import json
import pickle
import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
from shapely.geometry import box, mapping
from shapely.ops import linemerge

IN, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
BOX = box(-11.5, 49.5, 2.5, 61.2)
d = pickle.load(open(IN / "river_network.pkl", "rb"))
links, g = d["links"], d["graph"]
indeg = dict(g.in_degree())
ready = [n for n, k in indeg.items() if k == 0]
order = []
while ready:
    n = ready.pop()
    order.append(n)
    for s in g.successors(n):
        indeg[s] -= 1
        if indeg[s] == 0:
            ready.append(s)
if len(order) < len(indeg):
    rest = [n for n, k in indeg.items() if k > 0]
    cyc = nx.condensation(g.subgraph(rest))
    for comp in nx.topological_sort(cyc):
        order.extend(sorted(cyc.nodes[comp]["members"]))
up = {}
for n in order:
    up[n] = sum(up.get(p, 0.0) + g.edges[p, n]["length"] for p in g.predecessors(n) if p in up)
links = links.assign(up_km=[(up.get(s, 0) + ln) / 1000 for s, ln in zip(links["start_node"], links["length"])])
links = links.to_crs(4326)


def band(u):
    return 150 if u >= 150 else 40 if u >= 40 else 10 if u >= 10 else 3 if u >= 3 else 0


def line(props, geom):
    return json.dumps({"type": "Feature", "properties": props, "geometry": mapping(geom)}, separators=(",", ":")) + "\n"


groups = {}
with open(OUT / "rivers_hi.geojsonl", "w") as f:
    for i, (geom, u, name, form) in enumerate(zip(links.geometry, links["up_km"], links["watercourse_name"], links["form"])):
        if geom is None or geom.is_empty:
            continue
        props = {"i": i, "u": round(float(u), 1)}
        if isinstance(name, str) and name:
            props["n"] = name
        if form == "lake":
            props["lk"] = 1      # a line through a lake: the map hides it where it draws the lake itself
        f.write(line(props, geom))
        b = band(u)
        if b:
            groups.setdefault((props.get("n", ""), b, props.get("lk", 0)), []).append(geom)
    # Ireland: Natural Earth's rivers inside the island's box, drawn as large rivers (no link number)
    ie = gpd.read_file(IN / "ne_10m_rivers_europe.geojson").cx[-10.7:-5.4, 51.3:55.5]
    for geom, name in zip(ie.geometry, ie.get("name", [None] * len(ie))):
        props = {"i": -1, "u": 200}
        if isinstance(name, str) and name:
            props["n"] = name
        f.write(line(props, geom))
        groups.setdefault((props.get("n", ""), 150, 0), []).append(geom)

with open(OUT / "rivers_lo.geojsonl", "w") as f:
    for (name, b, lk), geoms in groups.items():
        merged = linemerge([g for g in geoms if g.geom_type == "LineString"] +
                           [p for g in geoms if g.geom_type == "MultiLineString" for p in g.geoms])
        parts = merged.geoms if merged.geom_type == "MultiLineString" else [merged]
        for part in parts:
            f.write(line({"u": b, **({"n": name} if name else {}), **({"lk": 1} if lk else {})}, part))

for out, names in (("land.geojsonl", ["ne_10m_land.geojson"]), ("lakes.geojsonl", ["ne_10m_lakes.geojson", "ne_10m_lakes_europe.geojson"])):
    with open(OUT / out, "w") as f:
        for n in names:
            for geom in gpd.read_file(IN / n).geometry:
                if geom is not None and geom.intersects(BOX):
                    f.write(line({}, geom.intersection(BOX)))
print("links", len(links), "merged groups", len(groups))
