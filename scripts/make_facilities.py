"""Cafés, changing rooms, showers, drinking water and swimming clubs within 1 km: data/raw/facilities.json.

The same OpenStreetMap extracts and the same three passes as make_amenities.py, for the kinds that file does not keep.
It is a database derived from OpenStreetMap, © OpenStreetMap contributors, under the Open Database Licence 1.0
(LICENSE-DATA.md). Nothing in the build reads it: scripts/location_coverage.py does.

    python -I scripts/make_facilities.py --site path/to/built/site --pbf great-britain-latest.osm.pbf \\
        ireland-and-northern-ireland-latest.osm.pbf

pyosmium and numpy in a scratch venv, as for make_amenities.py. Without --site the places come from the spot files and
the waters' positions from the live site.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_amenities as ma  # noqa: E402

OUT = ma.REPO / "data" / "raw" / "facilities.json"
TAGS = ("name", "fee", "wheelchair", "seasonal", "opening_hours", "website", "access")
KINDS = {("amenity", "cafe"): "cafe", ("amenity", "changing_room"): "changing_room",
         ("amenity", "dressing_room"): "changing_room", ("amenity", "shower"): "shower",
         ("amenity", "drinking_water"): "drinking_water", ("club", "swimming"): "swimming_club"}
# A café is for its customers; a shower or changing room kept for customers is not one a swimmer can count on.
NAMED = {"cafe", "swimming_club"}


def tagged(t: dict) -> dict | None:
    """What one of these carries, as {kind, ...TAGS}, or None if it is not one this file keeps. A sports club tagged
    club=sport with sport=swimming counts as a swimming club: it may train in a pool, and the page must say so."""
    kind = next((v for (k, val), v in KINDS.items() if t.get(k) == val), None)
    if kind is None and t.get("club") == "sport" and "swimming" in (t.get("sport") or "").split(";"):
        kind = "swimming_club"
    if kind is None:
        return None
    closed = ma.CLOSED if kind in NAMED else ma.CLOSED | {"customers", "permit", "residents"}
    if (t.get("access") or "").strip().lower() in closed or (kind in NAMED and not (t.get("name") or "").strip()):
        return None
    return {"kind": kind, **{k: " ".join(str(t[k]).split()) for k in TAGS if t.get(k)}}


def document(where: dict[str, dict], items: dict, source: str) -> dict:
    cells = ma.grid(items)
    near = {group: {k: {kind: got for kind in sorted(set(KINDS.values()))
                        if (got := ma.nearest(at, ma.around(at, cells), kind))}
                    for k, at in sorted(pts.items())} for group, pts in where.items()}
    used = {i for g in near.values() for v in g.values() for got in v.values() for i, _ in got}
    return {"made_at": datetime.now(UTC).isoformat(timespec="seconds"), "source": source,
            "licence": "Open Database Licence 1.0 (https://opendatacommons.org/licenses/odbl/1-0/)",
            "credit": "© OpenStreetMap contributors",
            "note": "A database derived from OpenStreetMap, © OpenStreetMap contributors, made available under the Open "
                    "Database Licence 1.0. See LICENSE-DATA.md.",
            "reach_m": ma.REACH_M, "items": {k: items[k] for k in sorted(used)}, **near}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", help="a built copy of the site, for the places' and waters' positions")
    ap.add_argument("--pbf", type=Path, nargs="+", required=True, metavar="FILE")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    spots, waters = ma.points(args.site)
    ma.tagged, ma.WANTED = tagged, (*KINDS, ("club", "sport"))   # read_extract looks both up in its module
    items, source = ma.from_extracts(args.pbf, [*spots.values(), *waters.values()])
    args.out.write_text(json.dumps(document({"spots": spots, "waters": waters}, items, source),
                                   ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"-> {args.out} ({args.out.stat().st_size / 1e3:.0f} kB, {len(items):,} items in reach)")


if __name__ == "__main__":
    main()
