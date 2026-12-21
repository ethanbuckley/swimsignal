"""What the exposure estimate is made from: lake outlines already in the repository (Environment Agency, OGL v3) and OS
Terrain 50 heights (Ordnance Survey, OGL v3), read from the one zip OS OpenData gives for Great Britain."""

from __future__ import annotations

import io
import math
import zipfile
from functools import lru_cache
from pathlib import Path

import geopandas as gpd
import numpy as np
import shapely

from wind_exposure.geometry import Grid

ROOT = Path(__file__).resolve().parents[2]
LAKES = ROOT / "data" / "processed" / "lakes.parquet"
TERRAIN_URL = "https://api.os.uk/downloads/v1/products/Terrain50/downloads?area=GB&format=ASCII+Grid+and+GML+%28Grid%29&redirect"
_LETTERS = "ABCDEFGHJKLMNOPQRSTUVWXYZ"


@lru_cache(maxsize=1)
def _lakes():
    return gpd.read_parquet(LAKES)


def outline(*wb_ids: str):
    """The water made of these WFD lake polygons, holes narrower than a few metres between two basins closed."""
    g = _lakes()
    rows = g[g.wb_id.isin(wb_ids)]
    if len(rows) != len(wb_ids):
        raise ValueError(f"not all of {wb_ids} are in {LAKES.name}")
    w = shapely.unary_union([shapely.make_valid(p) for p in rows.geometry])
    return w.buffer(5).buffer(-5) if len(wb_ids) > 1 else w


def tile_name(x: float, y: float) -> str:
    """The 10 km National Grid square holding a point: "ny31"."""
    e, n = int(x // 100_000), int(y // 100_000)
    a = (19 - n) - (19 - n) % 5 + (e + 10) // 5
    b = (19 - n) * 5 % 25 + e % 5
    return f"{_LETTERS[a]}{_LETTERS[b]}{int(x % 100_000 // 10_000)}{int(y % 100_000 // 10_000)}".lower()


def _tile(z: zipfile.ZipFile, name: str):
    hit = [n for n in z.namelist() if n.startswith(f"data/{name[:2]}/{name}_")]
    if not hit:
        return None   # sea
    inner = zipfile.ZipFile(io.BytesIO(z.read(hit[0])))
    text = inner.read(next(n for n in inner.namelist() if n.lower().endswith(".asc"))).decode()
    lines = text.splitlines()
    k = next(i for i, line in enumerate(lines) if not line[:1].isalpha())
    head = {a.lower(): float(b) for a, b in (line.split()[:2] for line in lines[:k])}
    return head, np.loadtxt(lines[k:], dtype=np.float32)[::-1]


def terrain(zip_path, bounds, margin: float = 3500.0) -> Grid:
    """OS Terrain 50 heights over `bounds` plus `margin` metres, as one grid."""
    x0, y0, x1, y1 = bounds
    x0, y0 = math.floor((x0 - margin) / 10_000) * 10_000, math.floor((y0 - margin) / 10_000) * 10_000
    nx, ny = math.ceil((x1 + margin - x0) / 10_000), math.ceil((y1 + margin - y0) / 10_000)
    a = np.full((ny * 200, nx * 200), np.nan, dtype=np.float32)
    with zipfile.ZipFile(zip_path) as z:
        for i in range(nx):
            for j in range(ny):
                t = _tile(z, tile_name(x0 + i * 10_000 + 1, y0 + j * 10_000 + 1))
                if t:
                    a[j * 200:(j + 1) * 200, i * 200:(i + 1) * 200] = t[1]
    return Grid(a, x0, y0, 50.0)


def surface(land: Grid, water) -> float:
    """The lake's own height: the middle of the heights OS gives over the water."""
    c = land.cell
    r, k = np.indices(land.a.shape)
    x, y = land.x0 + (k + 0.5) * c, land.y0 + (r + 0.5) * c
    inside = shapely.contains_xy(water, x, y)
    return float(np.nanmedian(land.a[inside]))
