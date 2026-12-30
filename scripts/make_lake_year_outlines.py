"""data/research/lake_year_outlines.v1.json: the waters "From space" pictures that the WFD lake file does not give.

lake_year.py pictures the lakes #964 maps a place to (Water Framework Directive outlines, England, pin in or within
300 m). This file adds the rest: a lake place whose pin is further out than that is joined to its WFD lake, and a place
on a water the WFD file does not hold (ponds, small tarns, Scottish lochs) gets OpenStreetMap's shape of it, by way of
Overture Maps. A long loch is cut to the ground round the places on it, so the picture shows their shore and not fifty
kilometres of hills. A water under 3 hectares is left out: at this scale it is a few pixels and cannot be picked out.

Run it when lake places are added. It needs pyarrow and shapely:

    python scripts/make_lake_year_outlines.py --water water.parquet

--water is Overture's base/water, cut to the ground within 4 km of the places. The output is derived from
OpenStreetMap and is under the Open Database Licence 1.0 (LICENSE-DATA.md).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import pandas as pd
import shapely
from shapely import affinity
from shapely.geometry import Point, box, mapping

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "data" / "research" / "lake_year_outlines.v1.json"
SPOT_FILES = ("spots.csv", "spots-osm.csv", "spots-scotland.csv")
REACH_M = 350.0                    # a pin this far off a water's edge is still its place
MIN_HA = 3.0
NEAR_M = 2500.0                    # places on one water this close share a picture
PAD_X_M, PAD_Y_M = 2500.0, 1700.0  # how much of a big water is kept round its places
# a lake place whose pin is just over 300 m from its WFD outline, checked by name
WFD = {"ullswater-pooley-bridge": "GB30228955", "buttermere": "GB31229052"}
NOT_STILL = {"river", "canal", "swimming_pool"}


def local(g, lon: float, lat: float):
    """A lon/lat shape in metres east and north of a point."""
    k = 111_320 * math.cos(math.radians(lat))
    return affinity.affine_transform(g, [k, 0, 0, 111_320, -lon * k, -lat * 111_320])


def water_of(place, shapes, names) -> int | None:
    """The row of the still water this place is on: the one its pin is in, else the largest of the nearest."""
    d = 4000 / 111_320
    found = []
    for i in shapely.STRtree(shapes).query(box(place.lon - 2 * d, place.lat - d, place.lon + 2 * d, place.lat + d)):
        m = local(shapes[i], place.lon, place.lat)
        dist = m.distance(Point(0, 0))
        if dist <= REACH_M:
            found.append((round(dist), -m.area, int(i)))
    return min(found)[2] if found else None


def groups(places: list) -> list[list]:
    """Places joined where one is within NEAR_M of another of its group."""
    out: list[list] = []
    for p in places:
        near = [g for g in out if any(local(Point(q.lon, q.lat), p.lon, p.lat).distance(Point(0, 0)) <= NEAR_M for q in g)]
        for g in near:
            out.remove(g)
        out.append([p] + [q for g in near for q in g])
    return out


def cut(shape, here: list):
    """The water within PAD of the places on it."""
    lat = sum(p.lat for p in here) / len(here)
    dx, dy = PAD_X_M / (111_320 * math.cos(math.radians(lat))), PAD_Y_M / 111_320
    return shape.intersection(box(min(p.lon for p in here) - dx, min(p.lat for p in here) - dy,
                                  max(p.lon for p in here) + dx, max(p.lat for p in here) + dy))


def build(spots: pd.DataFrame, mapped: set, shapes, names, classes) -> dict:
    still = [i for i, c in enumerate(classes) if c not in NOT_STILL and shapes[i].geom_type.endswith("Polygon")]
    shapes = [shapely.make_valid(shapes[i]) for i in still]
    names = [names[i] for i in still]
    on: dict[int, list] = {}
    left = {}
    for p in spots[spots.kind == "lake"].itertuples():
        if p.id in mapped or p.id in WFD:
            continue
        i = water_of(p, shapes, names)
        if i is None:
            left[p.id] = "no water shape within reach"
            continue
        on.setdefault(i, []).append(p)
    waters = {}
    for i, places in sorted(on.items()):
        for here in groups(places):
            here.sort(key=lambda p: p.id)
            g = cut(shapes[i], here)
            ha = local(g, here[0].lon, here[0].lat).area / 1e4
            if ha < MIN_HA:
                left.update({p.id: f"water under {MIN_HA:g} ha ({ha:.1f})" for p in here})
                continue
            waters[f"osm-{here[0].id}"] = {"name": names[i] or here[0].name, "places": [p.id for p in here],
                                          "geometry": mapping(shapely.set_precision(g.simplify(0.00008), 1e-6))}
    return {"schema": "swimsignal.lake-year-outlines", "version": "1.0.0",
            "licence": "ODbL 1.0, © OpenStreetMap contributors, by way of Overture Maps",
            "wfd": dict(sorted(WFD.items())), "waters": dict(sorted(waters.items())),
            "left_out": dict(sorted(left.items()))}


def main() -> None:
    import pyarrow.parquet as pq
    sys.path[:0] = [str(HERE), str(ROOT / "src")]
    import lake_satview as sv
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--water", required=True, type=Path)
    a = ap.parse_args()
    t = pq.read_table(a.water)
    spots = pd.concat([pd.read_csv(ROOT / f) for f in SPOT_FILES], ignore_index=True).drop_duplicates("id")
    doc = build(spots, set(sv.picture_lakes()[1]), list(shapely.from_wkb(t["geometry"].to_pylist())),
                [(n or {}).get("primary") for n in t["names"].to_pylist()], t["class"].to_pylist())
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
    for k, w in doc["waters"].items():
        print(k, w["name"], w["places"])
    print("left out", doc["left_out"])


if __name__ == "__main__":
    main()
