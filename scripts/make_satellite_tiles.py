"""The satellite background of the site's maps, made by hand and kept in a release, never in git (docs/DESIGN.md, "A satellite
map").

    uv run --with rasterio --with pillow python scripts/make_satellite_tiles.py wide OUT      # zooms 3 to 7, western Europe
    uv run --with rasterio --with pillow python scripts/make_satellite_tiles.py land OUT      # zoom 11, the UK and Ireland
    uv run --with rasterio --with pillow python scripts/make_satellite_tiles.py near OUT WATERS SPOTS   # zoom 12, round each place
    uv run --with rasterio --with pillow python scripts/make_satellite_tiles.py finish OUT ARCHIVE      # zooms 8 to 10, index, archive

Source: ESA WorldCover's cloud-free Sentinel-2 composite of 2021 at 10 m, and its land cover map for where the water is
(registry.opendata.aws/esa-worldcover-vito-composites, CC BY 4.0). Every step can be run again: a tile already made is kept.
Tiles are 512 pixels to a 256-pixel square, so zoom 12 is about 11 m a pixel here, which is all the source has.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import tarfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image, ImageFilter
from rasterio.enums import Resampling
from rasterio.transform import from_bounds
from rasterio.warp import reproject
from rasterio.windows import from_bounds as window_of

os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2",
                  CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif")
S2 = ("/vsicurl/https://esa-worldcover-s2.s3.eu-central-1.amazonaws.com/rgbnir/2021/{row}/"
      "ESA_WorldCover_10m_2021_v200_{cell}_S2RGBNIR.tif")
COVER = "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{cell}_Map.tif"
R = 20037508.342789244     # half the Web Mercator square, metres
T = 512
QUALITY = 62
SEA = np.array([9, 40, 58], "float32")[:, None, None] / 255
FULL = np.array([1560, 1480, 1370], "float32")[:, None, None]      # the reflectance (times 10,000) drawn as white
LAND = (-10.8, 49.8, 1.95, 60.95)                                   # west, south, east, north
WIDE = (-14.0, 43.0, 14.0, 63.0)


def lon(x):
    return x / R * 180


def lat(y):
    return math.degrees(2 * math.atan(math.exp(y / R * math.pi)) - math.pi / 2)


def column(lo, z):
    return int((lo + 180) / 360 * 2**z)


def row(la, z):
    s = math.sin(math.radians(la))
    return int((0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * 2**z)


def cell(la, lo):
    return f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}"


def warp(urls, bands, bounds, w, h, res, how):
    """The sources over these Mercator bounds, read at about the resolution wanted. NaN where none has a figure."""
    out = np.full((len(bands), h, w), np.nan, "float32")
    west, south, east, north = lon(bounds[0]), lat(bounds[1]), lon(bounds[2]), lat(bounds[3])
    for url in urls:
        try:
            src = rasterio.open(url)
        except rasterio.errors.RasterioIOError as e:
            if "404" in str(e) or "not exist" in str(e) or "not recognized" in str(e):
                continue      # open sea has no file
            raise
        with src:
            b = src.bounds
            box = (max(b.left, west - .02), max(b.bottom, south - .02), min(b.right, east + .02), min(b.top, north + .02))
            if box[0] >= box[2] or box[1] >= box[3]:
                continue
            win = window_of(*box, src.transform).round_offsets().round_lengths()
            f = max(1, 360 * res / (2 * R) * .8 / abs(src.transform.a))
            shape = (max(2, int(win.height / f)), max(2, int(win.width / f)))
            a = src.read(bands, window=win, out_shape=(len(bands), *shape), resampling=how).astype("float32")
            at = src.window_transform(win) * rasterio.Affine.scale(win.width / shape[1], win.height / shape[0])
        if len(bands) == 1:
            a = np.where(a == 0, np.nan, (a == 80).astype("float32"))    # 1 is water; 0 in the file is open sea
        else:
            a[:, a.sum(0) == 0] = np.nan
        got = np.full_like(out, np.nan)
        for i in range(len(bands)):
            reproject(a[i], got[i], src_transform=at, src_crs="EPSG:4326", dst_transform=from_bounds(*bounds, w, h),
                      dst_crs="EPSG:3857", src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling.bilinear)
        ok = ~np.isnan(got[0])
        out[:, ok] = got[:, ok]
    for _ in range(4):       # the hairline between two of the source's squares
        for axis, step in ((1, 1), (1, -1), (2, 1), (2, -1)):
            gap = np.isnan(out[0])
            if gap.any():
                out[:, gap] = np.roll(out, step, axis)[:, gap]
    return out


def picture(z, x0, y0, nx, ny):
    """nx by ny tiles as one image, with the share of each pixel that is land. Drawn with a margin, so blocks meet."""
    s = 2 * R / 2**z
    res = s / T
    pad = min(256, max(16, int(6000 / res)))
    bounds = (-R + x0 * s - pad * res, R - (y0 + ny) * s - pad * res, -R + (x0 + nx) * s + pad * res, R - y0 * s + pad * res)
    w, h = nx * T + 2 * pad, ny * T + 2 * pad
    lats = range(math.floor(lat(bounds[1])), math.floor(lat(bounds[3])) + 1)
    lons = range(math.floor(lon(bounds[0])), math.floor(lon(bounds[2])) + 1)
    threes = sorted({(la // 3 * 3, lo // 3 * 3) for la in lats for lo in lons})
    water = warp([COVER.format(cell=cell(*c)) for c in threes], [1], bounds, w, h, res, Resampling.nearest)[0]
    water = np.clip(np.nan_to_num(water, nan=1), 0, 1)
    if water.min() > .999:
        return None
    im = warp([S2.format(row=cell(la, lo)[:3], cell=cell(la, lo)) for la in lats for lo in lons], [1, 2, 3], bounds, w, h, res,
              Resampling.average)
    im = np.where(np.isnan(im), np.array([150, 190, 170], "float32")[:, None, None], im)
    v = np.clip(im / FULL, 0, 1) ** .72
    grey = v.mean(0)
    v = np.clip(grey + (v - grey) * 1.12, 0, 1)
    # Out from the shore the sea fades to one colour, so the edge of the source's pictures never shows.
    f = 8
    small = Image.fromarray(((1 - water) * 255).astype("uint8")).resize((w // f, h // f), Image.BOX)
    near = small.filter(ImageFilter.GaussianBlur(max(.5, 1500 / res / f))).resize((w, h), Image.BILINEAR)
    near = np.clip(np.asarray(near, "float32") / 255 * 5, 0, 1) * .3
    v = v * (1 - water) + (SEA * (1 - near) + np.minimum(v, .5) * near) * water
    cut = np.s_[pad:pad + ny * T, pad:pad + nx * T]
    return np.moveaxis((np.clip(v, 0, 1) * 255).astype("uint8"), 0, -1)[cut], (1 - water)[cut]


def save(out, z, x, y, im):
    p = out / str(z) / str(x)
    p.mkdir(parents=True, exist_ok=True)
    part = p / f"{y}.part"
    im.save(part, "WEBP", quality=QUALITY, method=5)
    part.rename(p / f"{y}.webp")


def block(job):
    out, z, x0, y0, nx, ny = job
    done = out / "done" / f"{z}-{x0}-{y0}"
    if done.exists():
        return 0
    n = 0
    if got := picture(z, x0, y0, nx, ny):
        im, land = got
        for i in range(nx):
            for j in range(ny):
                box = np.s_[j * T:(j + 1) * T, i * T:(i + 1) * T]
                if z == 7 or land[box].max() > .5:         # a square with no land is drawn from the zoom above it
                    save(out, z, x0 + i, y0 + j, Image.fromarray(im[box]))
                    n += 1
    done.parent.mkdir(parents=True, exist_ok=True)
    done.touch()
    return n


def run(jobs):
    with ProcessPoolExecutor(8) as pool:
        for i, n in enumerate(pool.map(block, jobs), 1):
            if i % 20 == 0 or i == len(jobs):
                print(i, "of", len(jobs), n, flush=True)


def blocks(out, z, box, size):
    x0, x1, y0, y1 = column(box[0], z), column(box[2], z), row(box[3], z), row(box[1], z)
    return [(out, z, x, y, min(size, x1 - x + 1), min(size, y1 - y + 1)) for x in range(x0, x1 + 1, size) for y in range(y0, y1 + 1, size)]


def halve(out, z, keep_all=False):
    """Zoom z from the four squares under each of its own. A square not made is taken from further out by the page."""
    for p in {(int(f.parent.name) // 2, int(f.stem) // 2) for f in (out / str(z + 1)).glob("*/*.webp")}:
        kids = [out / str(z + 1) / str(p[0] * 2 + i) / f"{p[1] * 2 + j}.webp" for j in (0, 1) for i in (0, 1)]
        big = Image.new("RGB", (2 * T, 2 * T), tuple(int(c * 255) for c in SEA.ravel()))
        for k, f in enumerate(kids):
            if f.exists():
                big.paste(Image.open(f), (k % 2 * T, k // 2 * T))
        save(out, z, *p, big.resize((T, T), Image.LANCZOS))


def main(step, out, *rest):
    out = Path(out)
    if step == "wide":
        run(blocks(out, 7, WIDE, 2))
        for z in (6, 5, 4, 3):
            halve(out, z)
    elif step == "land":
        run(blocks(out, 11, LAND, 4))
    elif step == "near":
        places = [(w[3], w[4]) for w in json.loads(Path(rest[0]).read_text())["waters"] if isinstance(w[3], (int, float))]
        places += [(s["lat"], s["lon"]) for s in json.loads(Path(rest[1]).read_text())]
        d = .025       # degrees of latitude, about 2.8 km each way
        want = {(x, y) for la, lo in places for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                for x, y in [(column(lo + dx * d / math.cos(math.radians(la)), 12), row(la + dy * d, 12))]}
        pairs = sorted({(x // 2 * 2, y // 2 * 2) for x, y in want})
        print(len(want), "squares wanted in", len(pairs), "blocks")
        run([(out, 12, x, y, 2, 2) for x, y in pairs])
    elif step == "finish":
        for z in (10, 9, 8):
            halve(out, z)
        index, files = {}, sorted(p for z in range(3, 13) for p in (out / str(z)).glob("*/*.webp"))
        for f in files:
            index.setdefault(f.parts[-3], {}).setdefault(f.parts[-2], []).append(int(f.stem))
        for cols in index.values():      # each column's rows as runs: first, how many, first, how many
            for x, ys in cols.items():
                runs = []
                for y in sorted(ys):
                    if runs and y == runs[-2] + runs[-1]:
                        runs[-1] += 1
                    else:
                        runs += [y, 1]
                cols[x] = runs
        (out / "index.json").write_text(json.dumps(index, separators=(",", ":")))
        with tarfile.open(rest[0], "w") as tar:
            for f in [out / "index.json", *files]:
                tar.add(f, f.relative_to(out).as_posix())
        size = Path(rest[0]).stat().st_size
        print(len(files), "tiles", round(size / 1e6, 1), "MB", hashlib.sha256(Path(rest[0]).read_bytes()).hexdigest())


if __name__ == "__main__":
    main(*sys.argv[1:])
