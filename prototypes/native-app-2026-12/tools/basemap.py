"""The land under the app prototype's Explore map: Great Britain shaded from OS Terrain 50, with rivers and lakes as lines
the app draws itself. No tile provider is asked for anything, so the map works with no signal.

    python basemap.py <terr50.zip> <folder with WatercourseLink.shp> <lakes.parquet> <out folder> <Natural Earth lakes geojson>...

Source for all of it: OS OpenData and Environment Agency lake outlines, Open Government Licence v3.0,
and Natural Earth for Scottish lochs (public domain). Made once."""

import io
import json
import math
import sys
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapefile
import shapely
from PIL import Image
from pyproj import Transformer
from scipy import ndimage

BNG = Transformer.from_crs(4326, 27700, always_xy=True)
LL = Transformer.from_crs(27700, 4326, always_xy=True)
W, S, E, N = -8.0, 49.85, 1.95, 59.0
ZOOM, TILE, CELL = (
    9,
    1024,
    200,
)  # one raster pixel is about 180 m; heights are averaged to 200 m squares
PX = 256 * 2**ZOOM / 360
LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"
# Height to colour, for the bank (light) and for the night map (dark). The sea is left clear for the app to colour.
RAMPS = {
    "light": [
        (0, (232, 239, 234)),
        (60, (226, 235, 226)),
        (200, (214, 224, 208)),
        (450, (203, 209, 189)),
        (800, (200, 198, 184)),
        (1200, (226, 224, 219)),
    ],
    "dark": [
        (0, (18, 52, 58)),
        (60, (21, 58, 63)),
        (200, (29, 69, 71)),
        (450, (41, 82, 80)),
        (800, (60, 98, 94)),
        (1200, (96, 126, 122)),
    ],
}


def merc(lat):
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def unmerc(y):
    return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - math.pi / 2)


def corner(name):
    a, b = LETTERS.index(name[0].upper()), LETTERS.index(name[1].upper())
    e, n = (a - 2) % 5 * 5 + b % 5, 19 - a // 5 * 5 - b // 5
    return e * 100_000 + int(name[2]) * 10_000, n * 100_000 + int(name[3]) * 10_000


def read(job):
    path, names = job
    out = []
    with zipfile.ZipFile(path) as z:
        for n in names:
            inner = zipfile.ZipFile(io.BytesIO(z.read(n)))
            lines = (
                inner.read(next(i for i in inner.namelist() if i.lower().endswith(".asc")))
                .decode()
                .splitlines()
            )
            k = next(i for i, line in enumerate(lines) if not line[:1].isalpha())
            a = np.array(" ".join(lines[k:]).split(), dtype=np.float32).reshape(200, 200)[::-1]
            out.append((Path(n).name[:4], a.reshape(50, 4, 50, 4).mean((1, 3))))
    return out


def heights(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if n.startswith("data/") and n.endswith(".zip")]
    g = np.full((1_250_000 // CELL, 700_000 // CELL), np.nan, dtype=np.float32)
    with ProcessPoolExecutor(4) as ex:
        for part in ex.map(read, [(path, names[i::8]) for i in range(8)]):
            for name, a in part:
                x, y = corner(name)
                g[y // CELL : y // CELL + 50, x // CELL : x // CELL + 50] = a
    return g


def raster(g, out):
    w, h = round((E - W) * PX), round((merc(N) - merc(S)) * PX)
    lon, lat = np.meshgrid(
        W + (np.arange(w) + 0.5) / PX, unmerc(merc(N) - (np.arange(h) + 0.5) / PX)
    )
    x, y = BNG.transform(lon, lat)
    rc = [y / CELL - 0.5, x / CELL - 0.5]
    solid = np.nan_to_num(g, nan=0)
    land = ndimage.map_coordinates(((~np.isnan(g)) & (g > 0.4)).astype(np.float32), rc, order=1)
    z = ndimage.map_coordinates(solid, rc, order=1)
    dy, dx = np.gradient(ndimage.gaussian_filter(solid, 0.6), CELL)
    slope, aspect = np.arctan(5 * np.hypot(dx, dy)), np.arctan2(dy, dx)
    alt, az = math.radians(48), math.radians(135)
    sh = (
        np.sin(alt) * np.cos(slope) - np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    ) / math.sin(alt)
    sh = ndimage.map_coordinates(sh.astype(np.float32), rc, order=1)
    tiles = []
    for look, ramp in RAMPS.items():
        hs, cs = [r[0] for r in ramp], np.array([r[1] for r in ramp], float)
        k = (
            np.clip(0.42 + 0.58 * sh, 0.5, 1.12)
            if look == "light"
            else np.clip(0.2 + 0.8 * sh, 0.3, 1.7)
        )
        rgba = np.dstack(
            [np.clip(np.interp(z, hs, cs[:, i]) * k, 0, 255) for i in range(3)]
            + [np.clip((land - 0.35) / 0.3, 0, 1) * 255]
        ).astype(np.uint8)
        for r in range(0, h, TILE):
            for c in range(0, w, TILE):
                part = rgba[r : r + TILE, c : c + TILE]
                if part[..., 3].max() < 8:
                    continue
                name = f"{r // TILE}-{c // TILE}"
                Image.fromarray(part).save(out / f"{look}-{name}.webp", quality=66, method=4)
                if look == "light":
                    tiles.append([r // TILE, c // TILE, part.shape[1], part.shape[0]])
    return {"west": W, "north": N, "zoom": ZOOM, "tile": TILE, "w": w, "h": h, "tiles": tiles}


def pack(coords):
    """Metres on the National Grid to a flat list of whole 1e-4 degrees: the first point, then steps."""
    lon, lat = LL.transform(*np.asarray(coords).T[:2])
    a = np.round(np.c_[lat, lon] * 1e4).astype(int)
    keep = np.r_[True, np.any(np.diff(a, axis=0) != 0, axis=1)]
    a = a[keep]
    return np.r_[a[:1], np.diff(a, axis=0)].ravel().tolist()


def water(shp, lakes, lochs, out):
    rd = shapefile.Reader(str(shp), encoding="cp1252", encodingErrors="replace")
    f = [x[0] for x in rd.fields[1:]]
    i_name, i_form = (
        next(i for i, x in enumerate(f) if x.lower().startswith("name1") or x.lower() == "name1"),
        f.index("form"),
    )
    by = defaultdict(list)
    for sr in rd.iterShapeRecords():
        name = (sr.record[i_name] or "").strip()
        if name and sr.record[i_form] in ("inlandRiver", "tidalRiver", "lake"):
            by[name].append(shapely.LineString([p[:2] for p in sr.shape.points]))
    big, cells = [], defaultdict(lambda: {"r": [], "l": []})
    for name, ls in by.items():
        # One name can be several rivers: links that touch are one.
        m = shapely.line_merge(shapely.union_all(ls))
        parts = list(getattr(m, "geoms", [m]))
        lab = shapely.STRtree(parts)
        seen, groups = set(), []
        for i in range(len(parts)):
            if i in seen:
                continue
            todo, grp = [i], []
            seen.add(i)
            while todo:
                j = todo.pop()
                grp.append(j)
                for q in lab.query(parts[j].buffer(60)):
                    if q not in seen:
                        seen.add(q)
                        todo.append(q)
            groups.append(grp)
        for grp in groups:
            km = sum(parts[j].length for j in grp) / 1000
            for j in grp:
                p = parts[j]
                if km >= 45 and p.length > 900:
                    big.append([name, round(km), pack(p.simplify(220).coords)])
                if km >= 5 and p.length > 250:
                    q = p.simplify(28)
                    lon, lat = LL.transform(*q.interpolate(0.5, normalized=True).coords[0])
                    cells[math.floor(lat), math.floor(lon)]["r"].append(
                        [name, round(km), pack(q.coords)]
                    )
    lk = gpd.read_parquet(lakes)[["lake_name", "area_km2", "geometry"]]
    # Scotland's larger lochs, whose outlines the Environment Agency does not hold: Natural Earth, public domain, coarse.
    ne = gpd.GeoDataFrame(pd.concat([gpd.read_file(p) for p in lochs]), crs=4326).to_crs(27700)
    ne = ne[
        (ne.geometry.centroid.y > 560_000)
        & (ne.geometry.centroid.y < 1_000_000)
        & (ne.geometry.centroid.x > 60_000)
        & (ne.geometry.centroid.x < 460_000)
    ]
    lk = pd.concat(
        [
            lk,
            gpd.GeoDataFrame(
                {
                    "lake_name": ne["name"].fillna(""),
                    "area_km2": ne.area / 1e6,
                    "geometry": ne.geometry,
                },
                crs=27700,
            ),
        ]
    )
    biglakes = []
    for r in lk.itertuples():
        if r.area_km2 < 0.12:
            continue
        for tol, into, least in ((90, biglakes, 1.2), (14, None, 0.12)):
            if r.area_km2 < least:
                continue
            g = shapely.make_valid(r.geometry).simplify(tol)
            polys = [
                p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 5000
            ]
            row = [
                r.lake_name,
                round(float(r.area_km2), 2),
                [pack(p.exterior.coords) for p in polys],
            ]
            c = r.geometry.representative_point()
            lon, lat = LL.transform(c.x, c.y)
            if into is not None:
                into.append([*row, round(lat, 3), round(lon, 3)])
            else:
                cells[math.floor(lat), math.floor(lon)]["l"].append(
                    [*row, round(lat, 3), round(lon, 3)]
                )
    dump = lambda o: json.dumps(o, separators=(",", ":"), ensure_ascii=False)  # noqa: E731
    (out / "water.json").write_text(dump({"r": big, "l": biglakes}))
    for (a, b), v in cells.items():
        (out / f"w{a}_{b}.json").write_text(dump(v))
    return sorted(f"{a}_{b}" for a, b in cells)


if __name__ == "__main__":
    args = [Path(a) for a in sys.argv[1:] if a != "--water"]
    terr, shp, lakes, out, *lochs = args
    out.mkdir(parents=True, exist_ok=True)
    meta = {}
    if "--water" not in sys.argv:
        meta = raster(heights(terr), out)
    meta["cells"] = water(shp, lakes, lochs, out)
    old = json.loads((out / "map.json").read_text()) if (out / "map.json").exists() else {}
    (out / "map.json").write_text(json.dumps({**old, **meta}))
    print(
        sum(p.stat().st_size for p in out.iterdir()) / 1e6, "MB", len(list(out.iterdir())), "files"
    )
