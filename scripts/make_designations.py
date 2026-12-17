"""National parks, National Landscapes, open access land and protected nature sites near each place and bathing water:
data/raw/designations.json.

From Natural England's open datasets on Defra's Data Services Platform (environment.data.gov.uk/spatialdata, WFS), each
under the Open Government Licence v3.0: "© Natural England copyright. Contains Ordnance Survey data © Crown copyright
and database right". England only: a place in Wales, Scotland or Ireland gets nothing, and nothing is said of it (a
missing entry is never "not in a national park"). The build reads the file; it never asks for anything
(src/dipcast/designations.py).

    python -I scripts/make_designations.py            # every place in spots*.csv and every English or Welsh bathing water
    python -I scripts/make_designations.py --out /tmp/designations.json

What is kept for each point, where any is found:
- `park`: the national park it is inside, by name (National Parks England).
- `landscape`: the National Landscape (formerly Area of Outstanding Natural Beauty) it is inside.
- `access_m`: metres in a straight line to the nearest open access land within ACCESS_M (0 inside it): the CRoW Act
  2000 access layer, open country, registered common land and dedicated land, as Natural England combines them. The
  England Coast Path's spreading room is not in that layer, so a beach's coastal margin is not counted.
- `nature`: up to KEEP each of Sites of Special Scientific Interest, National Nature Reserves and Local Nature Reserves
  within NATURE_M, nearest first, as [name, kind, metres, ref], kind "sssi", "nnr" or "lnr".

The points are put in cells of CELL degrees and each layer is asked once a cell, for the cell and a margin round it,
WORKERS at a time, so the service gets a few hundred requests in all, not one per point per layer.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "raw" / "designations.json"
POINTS = REPO / "data" / "raw" / "bathing_water_points.json"
SPOT_FILES = ("spots.csv", "spots-osm.csv", "spots-scotland.csv")
BASE = "https://environment.data.gov.uk/spatialdata/{slug}/wfs"
LAYERS = {   # key: (slug, type name)
    "park": ("national-parks-england", "dataset-e819098e-e248-4a8f-b684-5a21ca521b9b:National_Parks_England"),
    "landscape": ("areas-of-outstanding-natural-beauty-england",
                  "dataset-0c1ea47f-3c79-47f0-b0ed-094e0a136971:Areas_of_Outstanding_Natural_Beauty_England"),
    "access": ("crow-act-2000-access-layer",
               "dataset-0896250c-3aaa-43e2-b783-a133522cb5e3:Countryside_and_Rights_of_Way_Act_2000_Access_Layer_England"),
    "sssi": ("sites-of-special-scientific-interest-england",
             "dataset-ba8dc201-66ef-4983-9d46-7378af21027e:Sites_of_Special_Scientific_Interest_England"),
    "nnr": ("national-nature-reserves-england", "dataset-ff213e4c-423a-4d7e-9e6f-b220600a8db3:National_Nature_Reserves_England"),
    "lnr": ("local-nature-reserves-england", "dataset-9364d6af-927e-4349-b4c3-dbaf7acb842d:Local_Nature_Reserves_England"),
}
ACCESS_M, NATURE_M, KEEP = 500, 1000, 3
CELL, MARGIN, WORKERS, PAGE = 0.2, 0.02, 4, 1000
HEAD = {"User-Agent": "designations-extract/1.0"}
LICENCE = "Open Government Licence v3.0 (https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/)"
CREDIT = "© Natural England copyright. Contains Ordnance Survey data © Crown copyright and database right."
# Natural England's names: national parks in capitals ("LAKE DISTRICT"), SSSIs with " SSSI" on the end.
SMALL = {"and", "of", "the", "on", "in", "upon", "at", "by", "to"}


def tidy(name: str, kind: str) -> str:
    """A site's name as a page shows it: capitals made title case (small words kept small), and the designation's
    own letters taken off the end, since the page says what kind of site it is."""
    n = " ".join(str(name or "").split())
    if n.isupper():
        n = " ".join(w.lower() if i and w.lower() in SMALL else w.capitalize() for i, w in enumerate(n.lower().split()))
        n = "-".join(p[:1].upper() + p[1:] for p in n.split("-"))
        n = "/".join(p[:1].upper() + p[1:] for p in n.split("/"))
    # Some layers spell small words with a capital ("Forest Of Bowland"); a page shows "Forest of Bowland".
    n = " ".join(w.lower() if i and w.lower() in SMALL and w[1:].islower() else w for i, w in enumerate(n.split()))
    for tail in (" SSSI", " (NNR)", " NNR", " LNR", " (LNR)", " AONB"):
        if n.upper().endswith(tail):
            n = n[: -len(tail)]
    return n.strip()


def points() -> tuple[dict, dict]:
    """({place id: (lat, lon)}, {water id: (lat, lon)}): the listed places and the English and Welsh sampling points."""
    spots = {}
    for f in SPOT_FILES:
        p = REPO / f
        if p.exists():
            for r in csv.DictReader(p.open()):
                if r.get("lat") and r.get("lon"):
                    spots[r["id"]] = (float(r["lat"]), float(r["lon"]))
    doc = json.loads(POINTS.read_text())
    waters = {k: (float(v[0]), float(v[1])) for nation in ("england", "wales") for k, v in (doc.get(nation) or {}).items()}
    return spots, waters


def ask(key: str, cell: tuple[int, int]) -> list[dict]:
    """Every feature of a layer in a cell and its margin, as GeoJSON features in WGS84, page by page."""
    slug, name = LAYERS[key]
    la, lo = cell[0] * CELL - MARGIN, cell[1] * CELL - MARGIN
    box = f"{lo:.4f},{la:.4f},{lo + CELL + 2 * MARGIN:.4f},{la + CELL + 2 * MARGIN:.4f},EPSG:4326"
    out, start = [], 0
    while True:
        q = urllib.parse.urlencode({"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": name,
                                    "outputFormat": "application/json", "srsName": "EPSG:4326", "bbox": box,
                                    "count": PAGE, "startIndex": start})
        for wait in (10, 30, 90, None):
            try:
                with urllib.request.urlopen(urllib.request.Request(BASE.format(slug=slug) + "?" + q, headers=HEAD),
                                            timeout=180) as r:
                    doc = json.load(r)
                break
            except (OSError, ValueError):
                if wait is None:
                    raise
                time.sleep(wait)
        got = doc.get("features") or []
        out += got
        if len(got) < PAGE:
            return out
        start += PAGE


def nearest(at: tuple[float, float], shapes: list, reach: float) -> list[tuple[float, dict]]:
    """[(metres, properties)] of the shapes within reach of a point, nearest first (0 inside one). Distances are taken
    in British National Grid metres (EPSG:27700), which is England's own grid."""
    from shapely.geometry import Point
    p = Point(*TO_BNG.transform(at[1], at[0]))
    out = []
    for geom, props in shapes:
        d = geom.distance(p)
        if d <= reach:
            out.append((d, props))
    return sorted(out, key=lambda x: x[0])


TO_BNG = None


def main() -> None:
    global TO_BNG
    from pyproj import Transformer
    from shapely.geometry import shape
    from shapely.ops import transform
    TO_BNG = Transformer.from_crs(4326, 27700, always_xy=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    spots, waters = points()
    where = {("spots", k): at for k, at in spots.items()} | {("waters", k): at for k, at in waters.items()}
    by_cell: dict = {}
    for key, at in where.items():
        by_cell.setdefault((math.floor(at[0] / CELL), math.floor(at[1] / CELL)), []).append(key)
    print(f"{len(spots)} places, {len(waters)} waters, {len(by_cell)} cells: {len(by_cell) * len(LAYERS)} requests, "
          f"{WORKERS} at a time", flush=True)

    def entry(at: tuple[float, float], shapes: dict) -> dict:
        out: dict = {}
        for k in ("park", "landscape"):
            inside = [tidy(p.get("name"), k) for d, p in nearest(at, shapes[k], 0)]
            if inside:
                out[k] = inside[0]
        acc = nearest(at, shapes["access"], ACCESS_M)
        if acc:
            out["access_m"] = int(round(acc[0][0]))
        nature = []
        for k in ("sssi", "nnr", "lnr"):
            seen = set()
            for d, p in nearest(at, shapes[k], NATURE_M):
                n = tidy(p.get("name"), k)
                if n and n not in seen and len(seen) < KEEP:
                    seen.add(n)
                    nature.append([n, k, int(round(d)), str(p.get("ref_code") or "")])
        if nature:
            out["nature"] = sorted(nature, key=lambda x: (x[2], x[0]))
        return out

    def one_cell(cell: tuple[int, int]) -> dict:
        """Each layer asked once for the cell and its margin (wider than the reach), the cell's points measured, and
        the shapes let go: holding every cell's shapes at once took over 6 GB."""
        shapes = {}
        for k in LAYERS:
            shapes[k] = [(transform(TO_BNG.transform, shape(f["geometry"])).buffer(0), f.get("properties") or {})
                         for f in ask(k, cell) if f.get("geometry")]
        return {key: e for key in by_cell[cell] if (e := entry(where[key], shapes))}

    started, found, done = time.time(), {}, 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for got in pool.map(one_cell, sorted(by_cell)):
            found.update(got)
            done += 1
            if done % 20 == 0:
                print(f"  {done}/{len(by_cell)} cells ({time.time() - started:.0f} s)", flush=True)
    near = {group: {k: found[(group, k)] for k in sorted(pts) if (group, k) in found}
            for group, pts in (("spots", spots), ("waters", waters))}
    args.out.write_text(json.dumps({
        "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": "Natural England: National Parks (England), Areas of Outstanding Natural Beauty (England), CRoW Act "
                  "2000 Access Layer, Sites of Special Scientific Interest, National Nature Reserves and Local Nature "
                  "Reserves (England), from https://environment.data.gov.uk/spatialdata/",
        "licence": LICENCE, "credit": CREDIT, "access_m": ACCESS_M, "nature_m": NATURE_M, **near,
    }, ensure_ascii=False, separators=(",", ":")) + "\n")
    for group, got in near.items():
        print(f"{group}: {len(got)} with anything; {sum('park' in v for v in got.values())} in a national park, "
              f"{sum('landscape' in v for v in got.values())} in a National Landscape, "
              f"{sum('access_m' in v for v in got.values())} with open access land within {ACCESS_M} m, "
              f"{sum('nature' in v for v in got.values())} with a protected nature site within {NATURE_M} m")
    print(f"-> {args.out} ({args.out.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
