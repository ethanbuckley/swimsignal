"""Lake wind exposure from shapes alone: how much open water lies upwind of a point, and how high the land upwind of it
stands (docs/LAKE-WIND-EXPOSURE-2026-12.md). No weather, no measurement, no request.

Two numbers for each point on the water and each direction the wind can come from:

* `fetch_m`, the effective fetch: the open water upwind, averaged over a fan of rays 45 degrees either side of the wind
  with the cosine weights of the Shore Protection Manual (US Army Corps of Engineers, 1984). Land and islands end a ray.
* `hill_deg`, the shelter angle: how far above the horizontal the highest land upwind stands, seen from 2 m above the
  water, the largest angle within HILL_REACH_M, averaged over a fan 15 degrees either side. This is the "maximum upwind
  slope", Sx, of Winstral, Elder and Davis (2002, J. Hydrometeorology 3, 524-538), with angles below 0 taken as 0.

Coordinates are British National Grid metres. Directions are degrees clockwise from grid north, the way the wind comes
FROM. Grid north and true north differ by under 1 degree at the lakes here, which is ignored.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import shapely

STEP_DEG = 5                      # rays every 5 degrees
DIRS = np.arange(0, 360, STEP_DEG)
FETCH_FAN_DEG = 45
HILL_FAN_DEG = 15
HILL_REACH_M = 3000.0
HILL_FROM_M = 50.0                # nearer than one height cell, the ground cannot be told from the lake
EYE_M = 2.0


@dataclass(frozen=True)
class Grid:
    """A raster with square cells: `a[row, col]`, row 0 at the south, (x0, y0) the south-west corner."""
    a: np.ndarray
    x0: float
    y0: float
    cell: float

    def nearest(self, x, y, outside):
        c = np.floor((np.asarray(x) - self.x0) / self.cell).astype(int)
        r = np.floor((np.asarray(y) - self.y0) / self.cell).astype(int)
        ok = (r >= 0) & (c >= 0) & (r < self.a.shape[0]) & (c < self.a.shape[1])
        out = np.full(ok.shape, outside, dtype=self.a.dtype)
        out[ok] = self.a[r[ok], c[ok]]
        return out


def water_grid(outline, cell: float = 10.0) -> Grid:
    """True where a cell's centre is water."""
    x0, y0, x1, y1 = outline.bounds
    x0, y0 = math.floor(x0 / cell) * cell, math.floor(y0 / cell) * cell
    nx, ny = int(math.ceil((x1 - x0) / cell)) + 1, int(math.ceil((y1 - y0) / cell)) + 1
    xs, ys = np.meshgrid(x0 + (np.arange(nx) + 0.5) * cell, y0 + (np.arange(ny) + 0.5) * cell)
    return Grid(shapely.contains_xy(outline, xs, ys), x0, y0, cell)


def _unit(deg):
    a = np.deg2rad(deg)
    return np.sin(a), np.cos(a)   # east, north: towards where the wind comes from


def ray_fetch(water: Grid, x, y) -> np.ndarray:
    """(points, directions): metres of water upwind before the first land, along each single ray."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    reach = int(math.hypot(*water.a.shape)) + 1
    out = np.zeros((len(x), len(DIRS)), dtype=np.float32)
    for j, d in enumerate(DIRS):
        dx, dy = _unit(d)
        wet = np.ones(len(x), dtype=bool)
        for k in range(1, reach):
            i = np.flatnonzero(wet)
            if not len(i):
                break
            hit = water.nearest(x[i] + dx * k * water.cell, y[i] + dy * k * water.cell, False)
            wet[i[~hit]] = False
            out[i[hit], j] = k * water.cell
    return out


def _fan(rays: np.ndarray, half_deg: int, weight) -> np.ndarray:
    k = half_deg // STEP_DEG
    out, total = np.zeros_like(rays, dtype=float), 0.0
    for s in range(-k, k + 1):
        w_num, w_den = weight(math.radians(s * STEP_DEG))
        out += np.roll(rays, -s, axis=1) * w_num
        total += w_den
    return out / total


def effective_fetch(rays: np.ndarray) -> np.ndarray:
    return _fan(rays, FETCH_FAN_DEG, lambda a: (math.cos(a) ** 2, math.cos(a)))


def water_upwind(rays: np.ndarray) -> np.ndarray:
    """What the page shows: the plain distance to the upwind shore, the mean of the rays within 10 degrees of the wind."""
    return _fan(rays, 10, lambda a: (1.0, 1.0))


def hill_angle(land: Grid, x, y, z0: float) -> np.ndarray:
    """(points, directions): the shelter angle, degrees, 0 where no land upwind stands above the eye."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = np.arange(HILL_FROM_M, HILL_REACH_M + 1, land.cell / 2)
    rays = np.zeros((len(x), len(DIRS)))
    for j, deg in enumerate(DIRS):
        dx, dy = _unit(deg)
        z = land.nearest(x[:, None] + dx * d, y[:, None] + dy * d, np.float32(np.nan))
        up = np.where(np.isfinite(z), (z - z0 - EYE_M) / d, 0.0)
        rays[:, j] = np.degrees(np.arctan(np.maximum(up.max(axis=1), 0.0)))
    return _fan(rays, HILL_FAN_DEG, lambda a: (1.0, 1.0))


def middle(outline) -> tuple[float, float]:
    """The point on the water furthest from any shore."""
    c = shapely.maximum_inscribed_circle(outline, tolerance=5.0)
    p = shapely.get_point(c, 0)
    return p.x, p.y


def points(outline, spacing: float, inset: float = 15.0) -> np.ndarray:
    """A square grid of points on the water, at least `inset` metres from the shore."""
    inner = outline.buffer(-inset)
    x0, y0, x1, y1 = outline.bounds
    xs, ys = np.meshgrid(np.arange(math.ceil(x0 / spacing) * spacing, x1, spacing),
                         np.arange(math.ceil(y0 / spacing) * spacing, y1, spacing))
    keep = shapely.contains_xy(inner, xs.ravel(), ys.ravel())
    return np.column_stack([xs.ravel()[keep], ys.ravel()[keep]])
