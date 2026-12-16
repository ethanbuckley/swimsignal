"""Rivers, land and lakes for the prototypes' map (shared/geo.js), from OS Open Rivers (river_network.pkl in the
data-v1 release, Open Government Licence) and Natural Earth (public domain). Prototype only.

    python3 make_geo.py OUT_JS IN_DIR   # e.g. ../shared/geo.js; IN_DIR holds river_network.pkl and the Natural Earth geojson files
"""
import csv
import pickle
import json
import sys
from pathlib import Path
import networkx as nx
import numpy as np
import geopandas as gpd
from shapely.geometry import Point, box
from shapely.ops import linemerge, unary_union

IN = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geo")
REPO = Path(__file__).resolve().parents[3]

d = pickle.load(open(IN / "river_network.pkl", "rb"))
links, g = d["links"], d["graph"]
print(len(links), g.number_of_nodes())
# upstream length at each node (Kahn order, cycles condensed as rivers.py does)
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
# the river length that flows through a link: upstream of its start, plus itself (the end node would credit a
# ditch joining a main river with the whole river above the junction)
links["up_km"] = [
    (up.get(s_, 0) + ln) / 1000 for s_, ln in zip(links["start_node"], links["length"])
]

pts = []
for f in ("spots.csv", "spots-scotland.csv", "spots-osm.csv"):
    for r in csv.DictReader(open(REPO / f)):
        pts.append((float(r["lon"]), float(r["lat"])))

near = (
    gpd.GeoSeries([Point(x, y) for x, y in pts], crs=4326).to_crs(27700).buffer(30000).union_all()
)
out = {}
for name, lo, hi, tol, local in [
    ("r1", 150, 1e9, 500, False),
    ("r2", 40, 150, 250, False),
    ("r3", 10, 40, 120, True),
]:
    sel = links[(links["up_km"] >= lo) & (links["up_km"] < hi)]
    if local:
        sel = sel[sel.intersects(near)]
    merged = linemerge(unary_union(list(sel.geometry)))
    gs = gpd.GeoSeries(list(merged.geoms) if hasattr(merged, "geoms") else [merged], crs=27700)
    gs = gs.simplify(tol).to_crs(4326)
    lines = []
    for gg in gs:
        if gg.is_empty or gg.geom_type != "LineString":
            continue
        cs = np.round(np.asarray(gg.coords)[:, :2], 3)
        keep = [0] + [i for i in range(1, len(cs)) if (cs[i] != cs[i - 1]).any()]
        cs = cs[keep]
        if len(cs) >= 2:
            lines.append(cs.flatten().tolist())
    out[name] = lines
    print(name, len(lines), len(json.dumps(lines)))
# land and lakes clipped to the UK and Ireland
bb = box(-11.2, 49.5, 2.2, 61.2)
land = gpd.read_file(IN / "ne_10m_land.geojson")
land = gpd.clip(land, bb)
polys = []
for geom in land.geometry:
    gs = geom.geoms if geom.geom_type.startswith("Multi") else [geom]
    for p in gs:
        p = p.simplify(0.004)
        if p.area < 0.0004:
            continue
        polys.append(np.round(np.asarray(p.exterior.coords), 3).flatten().tolist())
out["land"] = polys
print("land", len(polys), len(json.dumps(polys)))
lakes = gpd.read_file(IN / "ne_10m_lakes.geojson")
le = gpd.read_file(IN / "ne_10m_lakes_europe.geojson")
lk = gpd.clip(gpd.GeoDataFrame(geometry=list(lakes.geometry) + list(le.geometry), crs=4326), bb)
lp = []
for geom in lk.geometry:
    gs = geom.geoms if geom.geom_type.startswith("Multi") else [geom]
    for p in gs:
        if p.geom_type != "Polygon":
            continue
        p = p.simplify(0.002)
        lp.append(np.round(np.asarray(p.exterior.coords), 3).flatten().tolist())
out["lakes"] = lp
print("lakes", len(lp))
# Ireland's rivers from Natural Earth (OS Open Rivers covers Great Britain only)
ie = box(-10.8, 51.3, -5.3, 55.5)
rv = list(gpd.read_file(IN / "ne_10m_rivers_europe.geojson").geometry) + list(
    gpd.read_file(IN / "ne_10m_rivers_lake_centerlines.geojson").geometry
)
rv = gpd.clip(gpd.GeoDataFrame(geometry=rv, crs=4326), ie)
il = []
for geom in rv.geometry:
    gs = geom.geoms if geom.geom_type.startswith("Multi") else [geom]
    for gg in gs:
        if gg.geom_type != "LineString":
            continue
        cs = np.round(np.asarray(gg.simplify(0.002).coords)[:, :2], 3)
        if len(cs) >= 2:
            il.append(cs.flatten().tolist())
out["r1"] += il
print("ie rivers", len(il))
open(sys.argv[1], "w").write(
    "/* Basemap for the redesign prototypes. Rivers of Great Britain: OS Open Rivers (Ordnance Survey, Open Government Licence v3.0, contains OS data (c) Crown copyright and database right), simplified, by length of river upstream. Land, lakes and the rivers of Ireland: Natural Earth (public domain). Generated by tools/make_geo.py. */\nwindow.SS_GEO = "
    + json.dumps(out, separators=(",", ":"))
    + ";\n"
)
