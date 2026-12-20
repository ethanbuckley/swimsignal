"""How many whole-water pixels each sensor can put inside a lake outline (SAT-OBSERVATORY, docs/SAT-OBSERVATORY-2026-12.md).

Offline. Reads only data/processed/lakes.parquet (WFD outlines, EPSG:27700). A pixel is a square of the sensor's
nominal ground size laid on a regular grid. It counts as

* "pure" when the whole square lies inside the outline, and
* "pure + margin" when the square, grown by one more pixel on every side, still lies inside: a crude allowance for
  the sensor's blur and adjacency (light or heat from the shore spilling into a water pixel).

Grid alignment is luck, so each count is the mean over OFFSETS sub-pixel shifts of the grid. Real swaths are skewed
and resampled (OLCI and SLSTR at nadir are about 300 m and 1 km, wider at the swath edge), so these counts are an
upper bound for an image taken at nadir, not what any one image holds.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]

# Nominal ground pixel, metres. Sources: ESA Sentinel-2 MSI and Sentinel-3 OLCI/SLSTR user guides; USGS Landsat 8-9
# (TIRS 100 m, delivered on a 30 m grid); NASA MODIS (MOD11A1 at about 926 m on the sinusoidal grid, nominal 1 km);
# NOAA VIIRS I5 thermal band 375 m.
SENSORS = {
    "S2 MSI 20 m (scene classes, red edge)": 20,
    "Landsat OLI 30 m (colour)": 30,
    "Landsat TIRS 100 m (temperature)": 100,
    "S3 OLCI 300 m (colour)": 300,
    "VIIRS I5 375 m (temperature)": 375,
    "MODIS / S3 SLSTR 1 km (temperature)": 1000,
}
OFFSETS = 4  # 4 x 4 shifts of the grid within one pixel


def pure_counts(poly, size: float, margin_px: int = 0, offsets: int = OFFSETS) -> float:
    """Mean count of grid squares of side `size` wholly inside `poly` after growing each by `margin_px` pixels."""
    import shapely
    shrunk = poly.buffer(-(size / 2 + margin_px * size), join_style="mitre")
    if shrunk.is_empty:
        return 0.0
    # A square of side s centred at c lies inside poly iff c lies inside poly eroded by the square: with a mitre
    # buffer of s/2 this is exact for the square's axis-aligned extent up to the buffer's corner handling, close
    # enough for counts. Count grid centres inside the eroded outline.
    minx, miny, maxx, maxy = shrunk.bounds
    total = 0
    shifts = (np.arange(offsets) + 0.5) / offsets * size
    for dx in shifts:
        for dy in shifts:
            xs = np.arange(np.floor((minx - dx) / size) * size + dx, maxx + size, size)
            ys = np.arange(np.floor((miny - dy) / size) * size + dy, maxy + size, size)
            if len(xs) * len(ys) > 4_000_000:
                raise ValueError("grid too large")
            gx, gy = np.meshgrid(xs, ys)
            total += int(shapely.contains_xy(shrunk, gx.ravel(), gy.ravel()).sum())
    return total / offsets**2


def widest_inscribed_m(poly) -> float:
    """Diameter of the largest circle inside the outline (shapely's pole of inaccessibility), metres."""
    import shapely
    return 2.0 * float(shapely.maximum_inscribed_circle(poly).length)


def table(wb_ids: list[str] | None = None, min_area_km2: float = 0.0):
    import geopandas as gpd
    import shapely
    g = gpd.read_parquet(REPO / "data" / "processed" / "lakes.parquet")
    g["geometry"] = shapely.make_valid(g.geometry.values)
    if wb_ids:
        g = g[g.wb_id.isin(wb_ids)]
    g = g[g.area_km2 >= min_area_km2]
    rows = []
    for r in g.itertuples():
        row = {"wb_id": r.wb_id, "lake": r.lake_name, "area_km2": round(float(r.area_km2), 3),
               "widest_inscribed_m": round(widest_inscribed_m(r.geometry))}
        for name, size in SENSORS.items():
            row[f"{name} | pure"] = round(pure_counts(r.geometry, size), 1)
            row[f"{name} | pure+margin"] = round(pure_counts(r.geometry, size, 1), 1)
        rows.append(row)
    return sorted(rows, key=lambda x: -x["area_km2"])


def main(argv: list[str]) -> None:
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument("--out", type=Path, required=True)
    a.add_argument("--min-area", type=float, default=1.0)
    a.add_argument("--wb", nargs="*")
    ns = a.parse_args(argv)
    rows = table(ns.wb, ns.min_area)
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    ns.out.write_text(json.dumps({"method": __doc__.strip().splitlines()[0], "offsets": OFFSETS,
                                  "sensors_m": SENSORS, "lakes": rows}, indent=1) + "\n")
    print(f"{len(rows)} lakes -> {ns.out}")


if __name__ == "__main__":
    main(sys.argv[1:])
