"""River basin district and management catchment shapes for Water Today (run by hand, once).

Reads the Environment Agency's Catchment Data Explorer files, already downloaded into one folder:

    B=https://environment.data.gov.uk/catchment-planning
    for i in 2 3 4 5 6 7 8 9 11 12; do curl --compressed -o "$DIR/rbd$i.geojson" $B/RiverBasinDistrict/$i.geojson; done
    curl --compressed -o "$DIR/classifications.csv" $B/England/classifications.csv
    uv run python -m scripts.water_today.boundaries "$DIR"

About 120 MB in all, so it is not part of any build. It joins each river water body's catchment to its management
catchment, merges them, and simplifies the merged shapes together so that neighbours still share an edge. Writes
prototypes/water-today-2026-12/data/catchments.json (Open Government Licence v3.0).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import shapely
from shapely.geometry import shape

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "prototypes" / "water-today-2026-12" / "data" / "catchments.json"
SIMPLIFY_M = 700.0        # drawn at up to about 1:1,000,000; points near an edge can fall one catchment over
MIN_RING_M2 = 4e6         # smaller islands and holes are left out of the drawing
CREDIT = ("Contains Environment Agency information © Environment Agency and database right: Catchment Data Explorer, "
          "Open Government Licence v3.0.")


def load(folder: Path) -> gpd.GeoDataFrame:
    names = pd.read_csv(folder / "classifications.csv",
                        usecols=["River Basin District", "Management Catchment", "Water Body ID"]).drop_duplicates("Water Body ID")
    rows = []
    for f in sorted(folder.glob("rbd*.geojson")):
        for x in json.loads(f.read_text())["features"]:
            p, g = x["properties"], x["geometry"]
            if g and "Polygon" in g["type"] and p["water-body-type"]["string"] == "River" and p["geometry-type"].endswith("/Catchment"):
                rows.append({"id": p["id"], "geometry": shape(g)})
    wb = gpd.GeoDataFrame(rows, crs=4326).to_crs(27700).drop_duplicates("id")
    wb["geometry"] = shapely.make_valid(wb.geometry.values)
    return wb.merge(names, left_on="id", right_on="Water Body ID", how="inner")


def rings(geom) -> list[list[list[float]]]:
    """Outer rings only, WGS84, 3 decimals (about 100 m)."""
    polys = [p for p in shapely.get_parts(geom) if p.geom_type == "Polygon" and p.area >= MIN_RING_M2]
    ll = gpd.GeoSeries(polys, crs=27700).to_crs(4326)
    return [[[round(x, 3), round(y, 3)] for x, y in p.exterior.coords] for p in ll]


def main(folder: str) -> None:
    wb = load(Path(folder))
    # A small grid closes the hairline gaps between neighbouring water bodies before they are merged.
    wb["geometry"] = shapely.set_precision(wb.geometry.values, 1.0)
    mc = wb.dissolve("Management Catchment", aggfunc={"River Basin District": "first"}).reset_index()
    mc["geometry"] = shapely.coverage_simplify(mc.geometry.values, SIMPLIFY_M)
    out = [{"name": m, "district": d, "rings": r}
           for m, d, r in ((r["Management Catchment"], r["River Basin District"], rings(r.geometry)) for _, r in mc.iterrows()) if r]
    OUT.write_text(json.dumps({"credit": CREDIT, "made": "2026-12-21", "simplified_m": SIMPLIFY_M, "catchments": out},
                              separators=(",", ":"), ensure_ascii=False) + "\n")
    print(len(wb), "water bodies,", len(out), "catchments,", sorted({c["district"] for c in out}), OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main(sys.argv[1])
