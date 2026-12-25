"""The ground under "Around here" on a place's page: data/raw/around_maps.json.

One small drawn map a place: its river or lake, woods, parks, buildings, roads, paths and railway, with the river's and the
main streets' names, framed to hold the place and the nearest of each thing its page lists (pub, bus stop, car park and so
on). preview/app.js puts the signs on top. Nothing is fetched from a map service when a page is read.

The shapes are from Overture Maps' monthly open release (transportation, base and buildings), which for these layers is
OpenStreetMap's data with some buildings from other open sources. The file is a database derived from OpenStreetMap, under
the Open Database Licence 1.0 (LICENSE-DATA.md), and says so in its header.

Run it when places are added, or once a year. It needs pyarrow and shapely, which are not project dependencies:

    python scripts/make_around_maps.py --places near.json --shapes folder --out data/raw/around_maps.json

--places holds {id: {lat, lon, near: [{k, lat, lon, m}]}}; --shapes holds one parquet file a layer (segment, water,
land_use, land, building), cut from the release to the ground around the places.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, box
from shapely.ops import linemerge, nearest_points, substring, unary_union

W, H = 440, 336          # the drawing, in its own units (app.js, aroundHtml)
PAD = 46                 # room for a sign and its ring inside the edge
MIN_WIDTH_M = 640        # never closer than this: a frame of a few houses says nothing
BUSY = 3550              # units of street and yard on one drawing
OFF_M = 40               # a mark further than this from its water is not drawn as the swim spot itself
GRID = 2                 # positions are kept to half a unit

WOOD = {"wood", "forest"}
OPEN = {"park", "village_green", "recreation_ground", "nature_reserve", "golf_course", "grass", "grassland", "heath", "scrub", "allotments", "cemetery", "grave_yard", "pitch", "beach", "sand", "shingle"}
BIG = {"motorway", "trunk", "primary", "secondary"}
MID = {"tertiary", "unclassified", "residential", "living_street", "pedestrian"}
SMALL = {"service", "track"}
WALK = {"footway", "path", "bridleway", "cycleway", "steps"}
NOT_WATER = {"swimming_pool", "wastewater", "fish_pass", "reflecting_pool", "spring", "waterfall", "bay", "cape", "sea", "strait", "shoal", "dock"}
MINOR = {"parking_aisle", "driveway", "alley", "drive_through", "sidewalk", "crosswalk", "crossing", "traffic_island"}


class Layer:
    """One parquet file, with its boxes in memory so a place's part is found quickly."""

    def __init__(self, path: Path):
        self.t = pq.read_table(path)
        b = self.t["bbox"].combine_chunks()
        self.b = [np.asarray(b.field(k)) for k in ("xmin", "ymin", "xmax", "ymax")]

    def near(self, x0, y0, x1, y1):
        b = self.b
        rows = self.t.take(np.flatnonzero((b[0] < x1) & (b[2] > x0) & (b[1] < y1) & (b[3] > y0)))
        geoms = shapely.from_wkb(rows["geometry"].to_pylist())
        col = lambda k: rows[k].to_pylist() if k in rows.column_names else [None] * len(geoms)
        names = pc.struct_field(rows["names"], "primary").to_pylist() if "names" in rows.column_names else [None] * len(geoms)
        return list(zip(geoms, col("class"), col("subclass"), names, col("road_flags"), col("rail_flags")))


def joined(gs):
    """Line parts joined end to end where they meet, as a plain list."""
    flat = [x for g in gs for x in getattr(g, "geoms", [g]) if x.geom_type == "LineString" and x.length]
    if not flat:
        return []
    m = linemerge(flat)
    return list(getattr(m, "geoms", [m]))


def above_ground(line, flags):
    """The line without the stretches a flag puts in a tunnel (a flag may cover part of it only)."""
    under = [f.get("between") or [0, 1] for f in flags or [] if "is_tunnel" in (f.get("values") or [])]
    at, kept = 0.0, []
    for a, b in sorted(under):
        if a > at:
            kept.append(substring(line, at, a, normalized=True))
        at = max(at, b)
    return line if not under else shapely.MultiLineString([*kept, *([substring(line, at, 1, normalized=True)] if at < 1 else [])])


def own_water(place, layers):
    """How far the marked point is from the water it is for, in metres, and the nearest point of it, east and north.

    For a lake, a lake or pond; for a river, a river or canal, or a stream the place is named after. A field's ditch or a
    lake's inflow beside the mark is not it."""
    k, r = 111_320 * math.cos(math.radians(place["lat"])), 1500
    here, best = Point(0, 0), None
    for g, c, _, name, *_ in layers["water"].near(place["lon"] - r / k, place["lat"] - r / 111_320, place["lon"] + r / k, place["lat"] + r / 111_320):
        if c in NOT_WATER:
            continue
        g = affinity.affine_transform(shapely.make_valid(g), [k, 0, 0, 111_320, -place["lon"] * k, -place["lat"] * 111_320])
        still = place.get("kind") == "lake"
        area = g.geom_type.endswith("Polygon")
        if (still and area and c not in ("river", "canal") and g.area > 1500) or (not still and c in ("river", "canal")) or (name and name in place.get("name", "")):
            d = g.distance(here)
            if best is None or d < best[0]:
                best = (d, nearest_points(g, here)[0].coords[0])
    return best


def frame(place, shore=None):
    """The middle of the drawing (metres from the place, east and north) and metres to a unit."""
    k = 111_320 * math.cos(math.radians(place["lat"]))
    pts = [(0.0, 0.0)] + [((n["lon"] - place["lon"]) * k, (n["lat"] - place["lat"]) * 111_320) for n in place["near"]]
    seen = pts + ([shore] if shore else [])
    xs, ys = [p[0] for p in seen], [p[1] for p in seen]
    s = max((max(xs) - min(xs)) / (W - 2 * PAD), (max(ys) - min(ys)) / (H - 2 * PAD), MIN_WIDTH_M / W)
    return (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, s, pts


def path(geom, close):
    """An SVG path in relative whole steps of 1/GRID unit: the shortest way to write one."""
    out = []
    for g in getattr(geom, "geoms", [geom]):
        if g.is_empty:
            continue
        for ring in ([g.exterior, *g.interiors] if g.geom_type == "Polygon" else [g] if g.geom_type == "LineString" else []):
            pts = [(round(x * GRID), round(y * GRID)) for x, y in ring.coords]
            pts = [p for i, p in enumerate(pts) if not i or p != pts[i - 1]]
            if close and len(pts) > 1 and pts[0] == pts[-1]:
                pts.pop()
            if len(pts) < (3 if close else 2):
                continue
            s, (px, py) = f"M{pts[0][0]} {pts[0][1]}l", pts[0]
            s += " ".join(f"{x - a} {y - b}" for (a, b), (x, y) in zip(pts, pts[1:]))
            out.append(s.replace(" -", "-") + ("z" if close else ""))
    return "".join(out)


def label(lines, text, taken, size, spread, above=0.0):
    """Where a name goes along a line: a straight enough part, clear of the signs and of the other names. None if no room."""
    need = len(text) * size * .56 + 8
    best = None
    for g in joined(lines):
        if g.length < need:
            continue
        g = LineString(g.simplify(1.2))
        for at in np.arange(0, g.length - need + .1, 6):
            part = substring(g, at, at + need)
            a, b = part.coords[0], part.coords[-1]
            chord = math.dist(a, b)
            if chord < need * .94:
                continue
            ground = LineString([a, b]).buffer(size * .7)
            if not box(6, 6, W - 6, H - 22).contains(ground) or any(ground.intersects(t) for t in taken):
                continue
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            score = chord / need - math.dist(mid, (W / 2, H / 2)) / 900
            if best is None or score > best[0]:
                turn = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
                turn = turn - 180 if turn > 90 else turn + 180 if turn <= -90 else turn
                c = part.interpolate(.5, normalized=True)
                best = (score, [round((mid[0] + c.x) / 2, 1), round((mid[1] + c.y) / 2, 1), round(turn), text], ground.buffer(spread))
    if best:
        taken.append(best[2])
        return best[1]
    return None


def draw(place, layers):
    water_at = own_water(place, layers)
    off = water_at and water_at[0] > OFF_M      # the mark is on land: hold the water in the frame, and let the page say so
    cx, cy, s, pts = frame(place, water_at[1] if off and water_at[0] <= 700 else None)
    k = 111_320 * math.cos(math.radians(place["lat"]))
    half_w, half_h = W / 2 * s + 30, H / 2 * s + 30
    lon, lat = place["lon"] + cx / k, place["lat"] + cy / 111_320
    ask = (lon - half_w / k, lat - half_h / 111_320, lon + half_w / k, lat + half_h / 111_320)
    # degrees to drawing units: x = (lon - lon0) * k / s + W/2, y down the page
    m = [k / s, 0, 0, -111_320 / s, W / 2 - lon * k / s, H / 2 + lat * 111_320 / s]
    page = box(-4, -4, W + 4, H + 4)
    cut = lambda g: shapely.intersection(affinity.affine_transform(shapely.make_valid(g), m), page)
    area = lambda gs, tol, least: [p for g in [unary_union(gs).simplify(tol)] for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area >= least] if gs else []
    lines = lambda gs, tol: [x.simplify(tol) for x in joined(gs)]

    wood, green, water, wide, rivers, streams = [], [], [], [], [], []
    names = {"water": {}, "road": {}}
    for g, c, *_ in layers["land"].near(*ask):
        if g.geom_type.endswith("Polygon") and (c in WOOD or c in OPEN):
            (wood if c in WOOD else green).append(cut(g))
    for g, c, *_ in layers["land_use"].near(*ask):
        if g.geom_type.endswith("Polygon") and c in OPEN:
            green.append(cut(g))
    for g, c, _, name, *_ in layers["water"].near(*ask):
        if c in NOT_WATER:
            continue
        p = cut(g)
        if p.is_empty:
            continue
        if g.geom_type.endswith("Polygon"):
            water.append(p)
            if name:
                names["water"].setdefault(name, {"lines": [], "areas": []})["areas"].append(p)
        elif g.geom_type.endswith("LineString"):
            (rivers if c in ("river", "canal") else streams).append(p)
            if name and (c in ("river", "canal") or name in place.get("name", "")):
                names["water"].setdefault(name, {"lines": [], "areas": []})["lines"] += [x for x in getattr(p, "geoms", [p]) if x.geom_type == "LineString"]
    sea = area(water, .5, 3)
    wet = unary_union(sea) if sea else None

    roads = {"big": [], "mid": [], "small": [], "walk": [], "rail": []}
    town = 0.0      # street length on the drawing: what makes a wide frame a tangle
    for g, c, sub, name, rf, lf in layers["segment"].near(*ask):
        if c == "subway" or sub in MINOR or g.geom_type != "LineString":
            continue
        kind = "big" if c in BIG else "mid" if c in MID else "small" if c in SMALL else "walk" if c in WALK else "rail" if c in ("standard_gauge", "narrow_gauge") else None
        p = cut(above_ground(g, (rf or []) + (lf or []))) if kind else None
        if not kind or p.is_empty:
            continue
        roads[kind].append(p)
        if kind in ("mid", "small"):
            town += p.length
        if name and kind in ("big", "mid"):
            names["road"].setdefault(name, []).extend(x for x in getattr(p, "geoms", [p]) if x.geom_type == "LineString")
    # A wide frame of a town keeps its streets and drops its yards, footways and houses, so the signs stay the clearest thing.
    busy = s > 1.9 and town > BUSY
    if busy:
        roads["small"], roads["walk"] = [], []
    least = 6 if s < 2.2 else 14 if s < 3.4 else 24
    # A station's many tracks are drawn as one or two: a track beside one already kept adds nothing.
    tracks = []
    for x in sorted(joined(roads["rail"]), key=lambda x: -x.length):
        rest = x.difference(unary_union(tracks).buffer(5)) if tracks else x
        tracks += [y for y in getattr(rest, "geoms", [rest]) if y.geom_type == "LineString" and y.length > 12]
    roads["rail"] = tracks
    ways = {k: [x for x in lines(v, .6) if k in ("big", "mid", "rail") or x.length >= least] for k, v in roads.items()}

    homes = []
    for g, *_ in [] if busy else layers["building"].near(*ask):
        if g.geom_type.endswith("Polygon"):
            homes.append(cut(g))
    # Houses that touch, or nearly, are drawn as one block.
    if homes:
        gap = .7 if s < 2.4 else 1.1
        blocks = unary_union([h.buffer(gap, join_style="mitre", quad_segs=1) for h in homes]).buffer(-gap, join_style="mitre")
        homes = [p for p in getattr(blocks.simplify(.6), "geoms", [blocks.simplify(.6)]) if p.geom_type == "Polygon" and p.area > (1.5 if s < 2.4 else 4)]

    spots = [(W / 2 + (x - cx) / s, H / 2 - (y - cy) / s) for x, y in pts]
    hx, hy = spots[0]
    taken = [Point(p).buffer(24) for p in spots] + [box(hx - 40, hy - 14, hx + 40, hy + 34), box(0, H - 26, 120, H)]
    said = {"w": [], "r": []}
    # The water's own name first: along the line where it has one, else in the middle of the lake.
    big = sorted(names["water"].items(), key=lambda x: -(sum(a.area for a in x[1]["areas"]) + sum(y.length for y in x[1]["lines"]) * 6))
    for name, got in big:
        if len(said["w"]) == 2:
            break
        put = None
        if got["areas"] and max(a.area for a in got["areas"]) > 2500:
            a = max(got["areas"], key=lambda g: g.area)
            a = a.intersection(box(0, 0, W, H)).difference(unary_union(taken))
            if not a.is_empty:
                a = max(getattr(a, "geoms", [a]), key=lambda g: g.area)
                c, wide_ = shapely.maximum_inscribed_circle(a, tolerance=1).coords[0], len(name) * 13 * .54
                ground = box(c[0] - wide_ / 2, c[1] - 9, c[0] + wide_ / 2, c[1] + 9)
                if box(4, 4, W - 4, H - 4).contains(ground) and a.contains(ground.buffer(-3)):
                    put = [round(c[0], 1), round(c[1], 1), 0, name]
                    taken.append(ground)
        if not put and got["lines"]:
            put = label(got["lines"], name, taken, 13, 4)
        if put:
            said["w"].append(put)
    for name, got in sorted(names["road"].items(), key=lambda x: -sum(y.length for y in x[1])):
        if len(said["r"]) == 4:
            break
        put = label(got, name, taken, 10.5, 14) if len(name) < 26 else None
        if put:
            said["r"].append(put)

    out = {"at": [round(lon, 6), round(lat, 6)], "s": round(s, 4), "here": {"lat": place["lat"], "lon": place["lon"]}}
    parts = {"g": path(MultiLike(area(green, .7, 14)), True), "f": path(MultiLike(area(wood, .7, 8)), True), "w": path(MultiLike(sea), True),
             "v": path(MultiLike([x for x in lines(rivers, .5) if wet is None or x.difference(wet).length > 3]), False),
             "u": path(MultiLike([x for x in lines(streams, .6) if x.length > least]), False), "h": path(MultiLike(homes), True),
             **{j: path(MultiLike(ways[k]), False) for j, k in (("t", "rail"), ("p", "walk"), ("c", "small"), ("b", "mid"), ("a", "big"))}}
    out.update({k_: v for k_, v in parts.items() if v})
    if off:
        out["off"] = round(water_at[0], -1)
    out["n"] = said
    return out


class MultiLike:
    is_empty = False

    def __init__(self, geoms):
        self.geoms = geoms


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--places", type=Path, required=True)
    ap.add_argument("--shapes", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", nargs="*", help="these places, for a trial")
    args = ap.parse_args()
    layers = {k: Layer(args.shapes / f"{k}.parquet") for k in ("segment", "water", "land_use", "land", "building")}
    places = json.loads(args.places.read_text())
    maps = {i: draw(p, layers) for i, p in places.items() if len(p["near"]) >= 2 and (not args.only or i in args.only)}
    args.out.write_text(json.dumps({"licence": "Open Database Licence 1.0 (https://opendatacommons.org/licenses/odbl/1-0/)", "credit": "© OpenStreetMap contributors, Overture Maps Foundation", "release": "2026-12-16.0", "maps": maps}, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
