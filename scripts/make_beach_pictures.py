"""One clear Sentinel-2 picture for each sea bathing water with hourly waves, for the arrows on its page
(src/dipcast/coast_hours.py; docs/COAST-HOURS-2026-12.md, "The picture").

    make_beach_pictures.py <index.json> <out-dir> [--only id,id] [--redo]
    make_beach_pictures.py --pack <name.tar> <out-dir>

<index.json> is the site's water/index.json (id, name and point of each water). Writes <out-dir>/<id>.webp and
<out-dir>/beach_pictures.json. --pack puts the pictures in one file for the release beach_pictures.py names, and
writes that file's checksum and the figures the pages use to data/raw/beach_pictures.json. Run by hand, about once a year: a picture shows the place, not today's sea.

Each picture is 9 km by 6.4 km at 10 m a pixel, up being the satellite grid's north (`tilt` is how far that is from true
north). For each water the scenes are the least cloudy of the lighter months; the one kept has the least cloud, shadow and
missing ground in this frame, by the scene's own classification (SCL), then the darkest and most even sea, which leaves
out haze and sun glint. The marker is the water's edge nearest the official sampling point. `spots` are three places in
open water, away from land, the marker and each other, for the arrows. A water with no clear scene gets no picture.

Needs rasterio, pyproj, scipy and Pillow, which the site's build does not. No key and no cost: the search is Element 84's
Earth Search and the scenes are in the open sentinel-cogs bucket. Contains modified Copernicus Sentinel data.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.windows import Window
from scipy import ndimage

SEARCH = "https://earth-search.aws.element84.com/v1/search"
YEARS, MONTHS = (2026, 2025, 2024), ("04-10", "09-20")
W, H = 900, 640            # pixels of 10 m
OUT = 130                  # the frame moves this far towards the sea, so that more of it is water
READ, FINAL = 9, 3         # scenes whose classification is read, and whose picture is read
MAX_BAD = 0.02             # more cloud, shadow or missing ground than this in the frame: not used
SAND = 45                  # brighter than the frame's usual sea by this much, of 255: sand or surf
MAX_EDGE_M = 600           # no water's edge this near the point: the marker stays on the point
BAD = (0, 1, 3, 8, 9, 10, 11)
WATER = 6
LIGHT = (255 * (np.arange(256) / 255) ** 0.8).round().astype(np.uint8)   # the same small lift for every picture: open sea is near black
TABLE = Path(__file__).resolve().parents[1] / "data" / "raw" / "beach_pictures.json"
ENV = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR", "GDAL_HTTP_MAX_RETRY": "4", "GDAL_HTTP_RETRY_DELAY": "1",
       "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif", "VSI_CACHE": "TRUE", "GDAL_HTTP_MULTIPLEX": "YES"}


def scenes(lat: float, lon: float, http: httpx.Client) -> list[dict]:
    """The least cloudy scenes over the point, best first."""
    out = []
    for y in YEARS:
        body = {"collections": ["sentinel-2-l2a"], "intersects": {"type": "Point", "coordinates": [lon, lat]}, "limit": 12,
                "datetime": f"{y}-{MONTHS[0]}T00:00:00Z/{y}-{MONTHS[1]}T23:59:59Z", "query": {"eo:cloud_cover": {"lt": 35}},
                "sortby": [{"field": "properties.eo:cloud_cover", "direction": "asc"}]}
        for k in range(4):
            try:
                r = http.post(SEARCH, json=body)
                r.raise_for_status()
                break
            except httpx.HTTPError:
                if k == 3:
                    raise
                time.sleep(2 * k + 2)
        out += r.json()["features"]
    return sorted(out, key=lambda f: f["properties"]["eo:cloud_cover"])[:READ]


def true_north(crs, lat: float, lon: float) -> float:
    """Degrees to take from a true bearing to get its angle on the picture, clockwise from up."""
    t = Transformer.from_crs(4326, crs, always_xy=True)
    (x0, y0), (x1, y1) = t.transform(lon, lat), t.transform(lon, lat + 0.01)
    return -math.degrees(math.atan2(x1 - x0, y1 - y0))


def classes(f: dict, lat: float, lon: float) -> dict | None:
    """The scene classification round the point, 20 m a pixel, big enough for the frame wherever it moves."""
    with rasterio.open(f["assets"]["scl"]["href"]) as d:
        x, y = Transformer.from_crs(4326, d.crs, always_xy=True).transform(lon, lat)
        row, col = d.index(x, y)
        n = (H // 2 + OUT) // 2 + 1, (W // 2 + OUT) // 2 + 1
        a = d.read(1, window=Window(col - n[1], row - n[0], 2 * n[1], 2 * n[0]), boundless=True, fill_value=0)
    return {"scl": a, "mid": n}


def frame(c: dict) -> dict:
    """Which way the sea is, and the part of the classification the picture will show."""
    a, (my, mx) = c["scl"], c["mid"]
    yy, xx = np.mgrid[-my:my, -mx:mx]
    near = (a == WATER) & (yy**2 + xx**2 < 75**2)
    if near.sum() < 40:
        return {"bad": 1.0}
    out = math.atan2(xx[near].mean(), -yy[near].mean())
    dx, dy = round(OUT / 2 * math.sin(out)), round(-OUT / 2 * math.cos(out))
    part = a[my + dy - H // 4:my + dy + H // 4, mx + dx - W // 4:mx + dx + W // 4]
    return {"bad": float(np.isin(part, BAD).mean()), "dx": 2 * dx, "dy": 2 * dy, "part": part}


def picture(f: dict, lat: float, lon: float, fr: dict) -> np.ndarray:
    with rasterio.open(f["assets"]["visual"]["href"]) as d:
        x, y = Transformer.from_crs(4326, d.crs, always_xy=True).transform(lon, lat)
        row, col = d.index(x, y)
        a = d.read(window=Window(col + fr["dx"] - W // 2, row + fr["dy"] - H // 2, W, H), boundless=True, fill_value=0)
        fr["tilt"] = round(true_north(d.crs, lat, lon), 1)
    return LIGHT[np.moveaxis(a, 0, 2)]


def sea_of(fr: dict) -> np.ndarray:
    """The frame's open water, without ponds: pieces of 0.2 sq km or more, 20 m a pixel."""
    lab, n = ndimage.label(ndimage.binary_closing(fr["part"] == WATER, iterations=1))
    size = np.bincount(lab.ravel())
    size[0] = 0
    return (size >= 500)[lab]


def marker(sea: np.ndarray, fr: dict, a: np.ndarray) -> tuple[float, float, float]:
    """The water's edge nearest the point: its place in the picture in pixels, and how far it is from the point in metres.
    The classification takes wet sand for water, so what is much brighter in the picture than its sea is left out."""
    px, py = W / 2 - fr["dx"], H / 2 - fr["dy"]
    v = a.reshape(H // 2, 2, W // 2, 2, 3).mean(axis=(1, 3, 4))
    usual = float(np.median(v[sea])) if sea.any() else 0.0
    solid = ndimage.binary_opening(sea & (v < usual + SAND), iterations=2)
    edge = solid & ~ndimage.binary_erosion(solid, border_value=1)
    yy, xx = np.nonzero(edge)
    if not len(xx):
        return px, py, 0.0
    d = np.hypot(xx * 2 + 1 - px, yy * 2 + 1 - py)
    k = int(d.argmin())
    return (px, py, 0.0) if d[k] * 10 > MAX_EDGE_M else (float(xx[k] * 2 + 1), float(yy[k] * 2 + 1), float(d[k] * 10))


def spots(sea: np.ndarray, mx: float, my: float) -> list[list[int]]:
    """Up to three centres for an arrow and its label, in open water: the furthest from land first, none near another or
    the marker. An arrow with its label takes about 200 by 190 pixels."""
    room = np.minimum(ndimage.distance_transform_edt(np.pad(sea, 1, constant_values=True))[1:-1, 1:-1] * 2, 150.0)
    yy, xx = np.mgrid[0:sea.shape[0], 0:sea.shape[1]] * 2 + 1
    ok = (xx > 120) & (xx < W - 120) & (yy > 85) & (yy < H - 165) & sea
    ok &= (np.abs(xx - mx) > 130) | (yy - my > 85) | (my - yy > 150)
    best: list[list[int]] = []
    # Two starts are enough to see if three fit: the roomiest, then the roomiest nearer the beach.
    for start in range(6):
        free, got = ok.copy(), []
        score = room - 0.12 * np.hypot(xx - mx, yy - my)
        while len(got) < 3 and free.any():
            s = np.where(free, score, -1e9)
            if not got and start:
                s = np.where(free & (np.abs(xx - (150 + 120 * start)) < 60), score, -1e9)
                if s.max() < -1e8:
                    break
            k = int(s.argmax())
            y, x = np.unravel_index(k, s.shape)
            if room[y, x] < 45:
                free[y, x] = False
                if s.max() < 45 - 0.12 * 1100:
                    break
                free &= room >= 45
                continue
            got.append([int(xx[y, x]), int(yy[y, x])])
            free &= (np.abs(xx - xx[y, x]) >= 230) | (np.abs(yy - yy[y, x]) >= 200)
        if len(got) > len(best):
            best = got
        if len(best) == 3:
            break
    return sorted(best)


def one(water: list, out: Path, http: httpx.Client) -> dict | None:
    wid, lat, lon = water[1], water[3], water[4]
    found = []
    for f in scenes(lat, lon, http):
        try:
            fr = frame(classes(f, lat, lon))
        except rasterio.errors.RasterioError:
            continue
        found.append((fr["bad"], f, fr))
        if sum(b < 0.002 for b, *_ in found) >= FINAL:
            break
    found = sorted((x for x in found if x[0] <= MAX_BAD), key=lambda x: x[0])[:FINAL]
    best = None
    for bad, f, fr in found:
        a, sea = picture(f, lat, lon, fr), sea_of(fr)
        big = np.repeat(np.repeat(sea, 2, 0), 2, 1)
        v = a[big].mean(axis=1) if big.any() else np.array([255.0])
        dull = float(np.median(v) + 1.5 * v.std() + 2000 * bad)
        if best is None or dull < best[0]:
            best = dull, f, fr, a, sea, bad
    if best is None:
        return None
    dull, f, fr, a, sea, bad = best
    mx, my, moved = marker(sea, fr, a)
    Image.fromarray(a).save(out / f"{wid}.webp", quality=74, method=6)
    return {"date": f["properties"]["datetime"][:10], "scene": f["id"], "tilt": fr["tilt"], "at": [round(mx), round(my)],
            "moved_m": round(moved), "spots": spots(sea, mx, my), "sea": round(float(sea.mean()), 2), "bad": round(bad, 4), "dull": round(dull)}


def pack(name: Path, out: Path) -> None:
    """The pictures as one tar, the same bytes each time, and the table the site reads."""
    book = json.loads((out / "beach_pictures.json").read_text())
    have = {k: v for k, v in sorted(book.items()) if v and v["spots"] and (out / f"{k}.webp").is_file()}
    with tarfile.open(name, "w", format=tarfile.USTAR_FORMAT) as tar:
        for k in have:
            raw = (out / f"{k}.webp").read_bytes()
            info = tarfile.TarInfo(f"{k}.webp")
            info.size, info.mode = len(raw), 0o644
            tar.addfile(info, io.BytesIO(raw))
    table = {"release": "beach-pictures", "file": name.name, "sha256": hashlib.sha256(name.read_bytes()).hexdigest(),
             "source": "Sentinel-2 L2A true colour, contains modified Copernicus Sentinel data",
             "waters": {k: {f: v[f] for f in ("date", "scene", "tilt", "at", "spots")} for k, v in have.items()}}
    TABLE.write_text(json.dumps(table, separators=(",", ":")).replace('},"', '},\n"') + "\n")
    print(len(have), "pictures,", round(name.stat().st_size / 1e6, 1), "MB;", len(book) - len(have), "waters without one")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("index", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--only", default="")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--pack", action="store_true")
    args = ap.parse_args()
    if args.pack:
        return pack(args.index, args.out)
    args.out.mkdir(parents=True, exist_ok=True)
    doc = json.loads(args.index.read_text())
    want = set(args.only.split(",")) if args.only else set(doc["waves"]["waters"])
    book = args.out / "beach_pictures.json"
    kept = json.loads(book.read_text()) if book.is_file() else {}
    todo = [w for w in doc["waters"] if w[1] in want and w[3] is not None and (args.redo or w[1] not in kept)]
    begun = time.time()
    with rasterio.Env(**ENV), httpx.Client(timeout=60) as http, ThreadPoolExecutor(10) as pool:
        def run(w):
            try:
                with rasterio.Env(**ENV):
                    return w[1], one(w, args.out, http)
            except Exception as e:  # noqa: BLE001 - one beach must not stop the rest; it is tried again next run
                return w[1], f"{type(e).__name__}: {e}"
        for n, (wid, got) in enumerate(pool.map(run, todo), 1):
            if isinstance(got, str):
                print(wid, got, flush=True)
            else:
                kept[wid] = got
            if n % 25 == 0 or n == len(todo):
                book.write_text(json.dumps(dict(sorted(kept.items())), separators=(",", ":")) + "\n")
                print(n, len(todo), round(time.time() - begun), "s", flush=True)


if __name__ == "__main__":
    main()
