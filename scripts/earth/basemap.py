"""The land under SwimSignal Earth: shaded hills from OS Terrain 50, and lakes and rivers as lines the page draws itself.

    python scripts/earth/basemap.py <terr50 zip> <OS Open Rivers folder with WatercourseLink.shp> <out folder>

Made once: the shapes do not change with the weather. Everything is Open Government Licence v3.0, so the map asks no tile
provider for anything. One picture a region, in Web Mercator, and one <region>-water.json."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapefile
import shapely
from PIL import Image
from pyproj import Transformer
from regions import REGIONS
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from wind_exposure.sources import terrain  # noqa: E402

ZOOM = 12
BNG = Transformer.from_crs(4326, 27700, always_xy=True)
LL = Transformer.from_crs(27700, 4326, always_xy=True)
# Height in metres to a colour: the site's bank (--bg #edf4f3) in the valleys, warmer and darker up the fells.
RAMP = [(0, (229, 238, 232)), (60, (223, 234, 224)), (200, (213, 224, 208)), (400, (205, 211, 192)), (650, (198, 197, 181)), (1000, (214, 210, 202))]
SEA = (140, 183, 190)


def merc(lat: float) -> float:
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def unmerc(y):
    return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - math.pi / 2)


def picture(zip_path: Path, box) -> Image.Image:
    s, w, n, e = box
    px = 256 * 2**ZOOM / 360
    W, H = round((e - w) * px), round((merc(n) - merc(s)) * px)
    lon, lat = np.meshgrid(w + (np.arange(W) + 0.5) / px, unmerc(merc(n) - (np.arange(H) + 0.5) / px))
    x, y = BNG.transform(lon, lat)
    g = terrain(zip_path, (x.min(), y.min(), x.max(), y.max()), margin=1000)
    a = np.nan_to_num(g.a, nan=-5.0)
    r, c = (y - g.y0) / g.cell - 0.5, (x - g.x0) / g.cell - 0.5
    z = ndimage.map_coordinates(a, [r, c], order=1, mode="nearest")
    # Light from the north-west, softened, on heights drawn 2.2 times too tall so the Avon's low hills read too.
    soft = ndimage.gaussian_filter(a, 0.7)
    dy, dx = np.gradient(soft, g.cell)
    tall = 2.2 if soft.max() > 700 else 4.0
    slope, aspect = np.arctan(tall * np.hypot(dx, dy)), np.arctan2(dy, dx)
    az, alt = math.radians(135), math.radians(48)   # the maths' angle for north-west
    shade = np.sin(alt) * np.cos(slope) - np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    shade = ndimage.map_coordinates(shade, [r, c], order=1, mode="nearest") / math.sin(alt)
    hs, cols = np.array([h for h, _ in RAMP]), np.array([c for _, c in RAMP], float)
    rgb = np.stack([np.interp(z, hs, cols[:, i]) for i in range(3)], -1)
    rgb *= np.clip(0.36 + 0.64 * shade, 0.45, 1.13)[..., None]
    sea = ndimage.binary_opening(z <= 0.2, iterations=3)
    lab, k = ndimage.label(sea)
    big = np.isin(lab, 1 + np.flatnonzero(ndimage.sum(sea, lab, range(1, k + 1)) > 20000)) if k else sea
    rgb[big] = SEA
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


def flat(line) -> list:
    lon, lat = LL.transform(*np.asarray(line.coords).T[:2])
    return [round(float(v), 5) for p in zip(lat, lon, strict=True) for v in p]


def water(rivers: Path, box) -> dict:
    s, w, n, e = box
    x, y = BNG.transform([w, e, w, e], [s, s, n, n])
    frame = shapely.box(min(x), min(y), max(x), max(y))
    lakes = gpd.read_parquet(ROOT / "data" / "processed" / "lakes.parquet")
    lakes = lakes[lakes.intersects(frame)]
    out = {"lakes": [], "rivers": [], "names": []}
    for r in lakes.itertuples():
        polys = [p for p in getattr(shapely.make_valid(r.geometry).simplify(12), "geoms", [shapely.make_valid(r.geometry).simplify(12)]) if p.geom_type == "Polygon"]
        c = r.geometry.representative_point()
        lon, lat = LL.transform(c.x, c.y)
        out["lakes"].append({"id": r.wb_id, "name": r.lake_name, "km2": round(float(r.area_km2), 2), "at": [round(lat, 4), round(lon, 4)],
                             "p": [[flat(ring) for ring in (p.exterior, *p.interiors)] for p in polys]})
    rd = shapefile.Reader(str(rivers))
    links = []
    for i, shp in enumerate(rd.iterShapes(bbox=list(frame.bounds))):
        rec = rd.record(shp.oid)
        links.append((rec["startNode"], rec["endNode"], rec["name1"].split(" / ")[0], rec["form"], shapely.LineString([q[:2] for q in shp.points]).simplify(18)))
    # A line's width goes by the length of river that drains into it, summed down the network inside the box and a little out.
    into, feeds = {}, {}
    for k, (a, b, *_rest) in enumerate(links):
        into.setdefault(b, []).append(k)
        feeds.setdefault(a, []).append(k)
    total = [None] * len(links)
    for k0 in range(len(links)):
        stack = [k0]
        while stack:
            k = stack[-1]
            if total[k] is not None:
                stack.pop()
                continue
            up = [u for u in into.get(links[k][0], []) if total[u] is None and u not in stack]
            if up:
                stack.extend(up)
                continue
            split = max(1, len(feeds.get(links[k][0], [1])))
            total[k] = links[k][4].length / 1000 + sum(total[u] or 0 for u in into.get(links[k][0], [])) / split
            stack.pop()
    groups = {}
    for (_, _, name, form, line), t in zip(links, total, strict=True):
        if form == "lake":
            continue
        order = 0 if t < 6 else 1 if t < 30 else 2 if t < 150 else 3
        groups.setdefault((name if order else "", order), []).append(line)
    for (name, order), lines in groups.items():
        m = shapely.line_merge(shapely.MultiLineString(lines)) if len(lines) > 1 else lines[0]
        for part in getattr(m, "geoms", [m]):
            out["rivers"].append([order, name, flat(part)])
    out["rivers"].sort(key=lambda r: r[0])
    places = json.loads((ROOT / "data" / "raw" / "places.json").read_text())["places"]
    out["names"] = [p for p in places if s < p[1] < n and w < p[2] < e]
    return out


if __name__ == "__main__":
    zip_path, rivers, folder = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    folder.mkdir(parents=True, exist_ok=True)
    for key, reg in REGIONS.items():
        if len(sys.argv) > 4 and key not in sys.argv[4:]:
            continue
        im = picture(zip_path, reg["box"])
        im.save(folder / f"{key}.webp", quality=62, method=5)
        doc = water(rivers, reg["box"])
        (folder / f"{key}-water.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
        print(key, im.size, (folder / f"{key}.webp").stat().st_size // 1000, "kB,", len(doc["lakes"]), "lakes,", len(doc["rivers"]), "river lines,", len(doc["names"]), "names",
              (folder / f"{key}-water.json").stat().st_size // 1000, "kB")
