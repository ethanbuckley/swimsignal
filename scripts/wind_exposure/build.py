"""The shapes the lake wind map draws (docs/LAKE-WIND-MAP-2026-12.md; the site's copy is src/dipcast/site/preview/lakes).

    build.py <terrain.zip> <out folder>

For each lake: <id>.json (outline, points on the water, and at each point the water upwind and the land upwind for 24 wind
directions) and <id>.webp (the land around it, shaded from its heights). Files and geometry only: no weather.
"""

from __future__ import annotations

import base64
import csv
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from wind_exposure import geometry as G
from wind_exposure import sources as S

LAKES = {
    "windermere": ("Windermere", ("GB31247007", "GB31247008"), 110),
    "coniston": ("Coniston Water", ("GB31229321",), 70),
    "ullswater": ("Ullswater", ("GB30228955",), 90),
    "derwent-water": ("Derwent Water", ("GB31228965",), 70),
    "wast-water": ("Wast Water", ("GB31229183",), 55),
    "rutland-water": ("Rutland Water", ("GB30536479",), 110),
    "semer-water": ("Semerwater", ("GB30429479",), 18),
    "frensham-great-pond": ("Frensham Great Pond", ("GB30644031",), 18),
    "bassenthwaite": ("Bassenthwaite Lake", ("GB31228847",), 75),
    "crummock-water": ("Crummock Water", ("GB31229000",), 55),
    "buttermere": ("Buttermere", ("GB31229052",), 34),
    "loweswater": ("Loweswater", ("GB31228986",), 28),
    "grasmere": ("Grasmere", ("GB31229184",), 28),
    "rydal-water": ("Rydal Water", ("GB31229197",), 20),
    "brothers-water": ("Brothers Water", ("GB30229116",), 16),
    "elter-water": ("Elter Water", ("GB31229222",), 14),
}
# A place's point in those files can stand in the village. These two are further from their lake than SPOT_WITHIN_M.
SPOT_WITHIN_M, FAR_SPOTS, FAR_M = 300, {"buttermere": "buttermere", "ullswater-pooley-bridge": "ullswater"}, 700
EVERY_DEG = 15
FETCH_UNIT_M, HILL_UNIT_DEG = 50, 0.2      # one byte a figure: to 12.75 km and to 51 degrees
_TO_BNG = Transformer.from_crs(4326, 27700, always_xy=True)
_TO_LL = Transformer.from_crs(27700, 4326, always_xy=True)
CREDIT = ("Lake outlines © Environment Agency copyright and/or database right. Heights: contains OS data © Crown copyright and "
          "database right 2026. Both Open Government Licence v3.0.")


def middle_latlon(lake: str) -> tuple[float, float]:
    x, y = G.middle(S.outline(*LAKES[lake][1]))
    lon, lat = _TO_LL.transform(x, y)
    return lat, lon


def spots_on(key: str, water) -> list[dict]:
    """The site's own lake places on this water (spots.csv, spots-osm.csv), at the nearest water 15 m in from the shore."""
    out = []
    for name in ("spots.csv", "spots-osm.csv"):
        with (S.ROOT / name).open(newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["kind"] == "lake"]
        for r in rows:
            p = shapely.Point(*_TO_BNG.transform(float(r["lon"]), float(r["lat"])))
            if water.distance(p) <= (FAR_M if FAR_SPOTS.get(r["id"]) == key else SPOT_WITHIN_M):
                q = shapely.shortest_line(water.buffer(-15), p).coords[0]
                out.append({"id": r["id"], "name": r["name"], "xy": [round(q[0]), round(q[1])]})
    return out


def every(rays: np.ndarray, unit: float) -> str:
    k = EVERY_DEG // G.STEP_DEG
    return base64.b64encode(np.clip(np.round(rays[:, ::k] / unit), 0, 255).astype(np.uint8).tobytes()).decode()


def relief(land: G.Grid, box, width: int) -> Image.Image:
    """The land in `box`, lit from the north west and tinted by height."""
    x0, y0, x1, y1 = box
    height = round(width * (y1 - y0) / (x1 - x0))
    gy, gx = np.gradient(land.a, land.cell)
    slope, aspect = np.arctan(1.6 * np.hypot(gx, gy)), np.arctan2(-gx, -gy)
    sun, alt = np.radians(315), np.radians(42)
    shade = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(sun - aspect), 0, 1)
    c0, c1 = int((x0 - land.x0) / land.cell), int((x1 - land.x0) / land.cell)
    r0, r1 = int((y0 - land.y0) / land.cell), int((y1 - land.y0) / land.cell)
    z, s = land.a[r0:r1, c0:c1][::-1], shade[r0:r1, c0:c1][::-1]
    stops = np.array([[222, 232, 222], [205, 220, 206], [196, 205, 190], [214, 211, 200], [238, 236, 230]], float)
    t = np.clip((z - np.nanmin(z)) / max(np.nanmax(z) - np.nanmin(z), 120.0), 0, 1) * (len(stops) - 1)
    rgb = np.stack([np.interp(t, np.arange(len(stops)), stops[:, i]) for i in range(3)], -1)
    flat = np.sin(alt)
    rgb = np.clip(rgb * (0.62 + 0.38 * (s / flat))[..., None], 0, 255)
    return Image.fromarray(np.nan_to_num(rgb, nan=235).astype(np.uint8)).resize((width, height), Image.BICUBIC)


def lake(key: str, terrain_zip, out: Path) -> dict:
    name, ids, spacing = LAKES[key]
    water = S.outline(*ids)
    land = S.terrain(terrain_zip, water.bounds)
    z0 = S.surface(land, water)
    grid = G.water_grid(water, 5.0 if water.area < 1e6 else 10.0)
    pts = G.points(water, spacing, inset=min(15.0, spacing / 3))
    spots = spots_on(key, water)
    p = np.vstack([pts, *[[s["xy"]] for s in spots]]) if spots else pts
    fetch, hill = G.water_upwind(G.ray_fetch(grid, p[:, 0], p[:, 1])), G.hill_angle(land, p[:, 0], p[:, 1], z0)
    x0, y0, x1, y1 = water.bounds
    pad = 0.16 * max(x1 - x0, y1 - y0) + 150
    box = [round(v / 50) * 50 for v in (x0 - pad, y0 - pad, x1 + pad, y1 + pad)]
    shown = water.simplify(6 if water.area > 1e6 else 2)
    rings = [r for g in getattr(shown, "geoms", [shown]) for r in (g.exterior, *g.interiors)]
    doc = {"id": key, "name": name, "area_km2": round(water.area / 1e6, 2), "surface_m": round(z0), "box": box, "spacing": spacing,
           "outline": [[[round(x) - box[0], round(y) - box[1]] for x, y in r.coords] for r in rings if len(r.coords) > 3],
           "points": [[round(x) - box[0], round(y) - box[1]] for x, y in pts],
           "spots": [{**s, "xy": [s["xy"][0] - box[0], s["xy"][1] - box[1]]} for s in spots],
           "every_deg": EVERY_DEG, "fetch_unit_m": FETCH_UNIT_M, "hill_unit_deg": HILL_UNIT_DEG,
           "fetch": every(fetch, FETCH_UNIT_M), "hill": every(hill, HILL_UNIT_DEG), "credit": CREDIT}
    (out / f"{key}.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
    relief(land, box, 720).save(out / f"{key}.webp", quality=72, method=6)
    return {"id": key, "name": name, "points": len(pts), "surface_m": round(z0), "longest_fetch_m": round(float(fetch.max())),
            "highest_hill_deg": round(float(hill.max()), 1), "spots": len(spots)}


def main(terrain_zip: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    rows = [lake(k, terrain_zip, out) for k in LAKES]
    for r in rows:
        print(r)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
