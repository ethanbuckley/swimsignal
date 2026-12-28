"""The drawn map under "Around here" on a place's page (DESIGN.md, "A drawn map under Around here").

Read from data/raw/around_maps.json (scripts/make_around_maps.py): no request in the build. A forecast place gets
`around_map` in its own file (build_site.DETAIL_FIELDS), drawn by preview/app.js. The file is a database derived from
OpenStreetMap (© OpenStreetMap contributors, Open Database Licence 1.0), by way of Overture Maps.
"""

from __future__ import annotations

import json
import logging
import math
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "around_maps.json"
MOVED_M = 25   # a place whose mark has moved further than this since its map was drawn gets no map
log = logging.getLogger(__name__)


def read(path: Path = FILE) -> dict:
    try:
        maps = json.loads(path.read_text())["maps"]
    except (OSError, ValueError, KeyError, TypeError):
        log.warning("%s is missing or unreadable: Around here keeps its rings", path)
        return {}
    return maps if isinstance(maps, dict) else {}


def attach(results: list[dict], path: Path = FILE) -> dict:
    """Give each place its `around_map`. Returns {"placed": n, "moved": [ids whose map is out of date]}."""
    maps = read(path)
    placed, moved = 0, []
    for r in results:
        got = maps.get(r["id"])
        if not got:
            continue
        here = got["here"]
        apart = 111_320 * math.hypot(r["lat"] - here["lat"], (r["lon"] - here["lon"]) * math.cos(math.radians(r["lat"])))
        if apart > MOVED_M:
            moved.append(r["id"])
            continue
        r["around_map"] = got
        placed += 1
    return {"placed": placed, "moved": moved}
