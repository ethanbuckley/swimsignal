"""The nearest bus stops and railway stations to a forecast place, for its "Bus and train" tile (preview/app.js).

Read from data/raw/getting_there.json (scripts/make_getting_there.py, from NaPTAN, Open Government Licence v3.0): no
request in the build. Each place gets `getting_there`: {"bus": [...], "rail": [...], "bus_km", "rail_km"}, each stop
{name, indicator, locality, lat, lon, m}, the nearest first, m the straight-line distance in metres. It rides in the
place's own file (build_site.DETAIL_FIELDS), not in the list every view loads.

A stop in NaPTAN is an active stop, not a timetable: the page says so, and says a straight line is not a route.
DESIGN.md, "Bus and train: the nearest bus stop and station".
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "getting_there.json"
KEEP = ("name", "indicator", "locality", "lat", "lon", "m")
log = logging.getLogger(__name__)


def read(path: Path = FILE) -> dict | None:
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get("spots"), dict) else None


def attach(results: list[dict], path: Path = FILE) -> dict:
    """Give each place in the file its `getting_there`. Returns {"placed": n, "missing": [ids not in the file]}."""
    doc = read(path)
    if doc is None:
        log.warning("%s is missing or unreadable: no Bus and train tile", path)
        return {"placed": 0, "missing": [r["id"] for r in results]}
    placed, missing = 0, []
    for r in results:
        got = doc["spots"].get(r["id"])
        if got is None:
            missing.append(r["id"])
            continue
        r["getting_there"] = {"bus": [{k: s.get(k) for k in KEEP} for s in got.get("bus") or []],
                              "rail": [{k: s.get(k) for k in KEEP} for s in got.get("rail") or []],
                              "bus_km": doc.get("bus_km"), "rail_km": doc.get("rail_km")}
        placed += 1
    return {"placed": placed, "missing": missing}
