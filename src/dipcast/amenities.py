"""Public toilets and car parks within 1 km of a place or a bathing water, from OpenStreetMap.

Read from data/raw/amenities.json (scripts/make_amenities.py, © OpenStreetMap contributors, Open Database Licence 1.0):
no request in the build. A forecast place gets `amenities` in its own file (build_site.DETAIL_FIELDS), drawn by
preview/app.js; a water's page gets the "Toilets and parking" tile (water_tiles.py).

A mapped toilet may be closed in winter or gone, and a straight line is not a route: the sheet says both, with the
credit. DESIGN.md, "Toilets and car parks from OpenStreetMap".
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from html import escape
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "amenities.json"
CREDIT = "© OpenStreetMap contributors"
ODBL = "https://opendatacommons.org/licenses/odbl/1-0/"
COPYRIGHT = "https://www.openstreetmap.org/copyright"
CAVEAT = ("A mapped toilet may be closed in winter, or gone, and a car park may charge or close: check before you rely "
          "on one. Distances are in a straight line, not a route.")
log = logging.getLogger(__name__)


def read(path: Path = FILE) -> dict | None:
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get("items"), dict) else None


@lru_cache(maxsize=1)
def _held() -> dict | None:
    return read()


def near(group: str, key: str, doc: dict | None = None) -> dict | None:
    """{"toilets": [...], "parking": [...]} for a place ("spots") or a water ("waters"), each item {name, lat, lon, m,
    fee, wheelchair, seasonal} nearest first; None when the file or the id is missing, or nothing is mapped."""
    doc = _held() if doc is None else doc
    got = ((doc or {}).get(group) or {}).get(key)
    if not got:
        return None
    items = doc["items"]
    out = {kind: [{**{k: v for k, v in items[i].items() if k != "kind"}, "m": m} for i, m in got.get(kind) or []
                  if i in items] for kind in ("toilets", "parking")}
    return out if out["toilets"] or out["parking"] else None


def attach(results: list[dict], path: Path = FILE) -> dict:
    """Give each place with a toilet or car park mapped within reach its `amenities`. Returns {"placed": n, "missing":
    [ids not in the file]}."""
    doc = read(path)
    if doc is None:
        log.warning("%s is missing or unreadable: no Toilets and parking", path)
        return {"placed": 0, "missing": [r["id"] for r in results]}
    placed, missing = 0, []
    for r in results:
        if r["id"] not in (doc.get("spots") or {}):
            missing.append(r["id"])
            continue
        got = near("spots", r["id"], doc)
        if got:
            r["amenities"] = {**got, "reach_m": doc.get("reach_m"), "credit": CREDIT, "licence": "ODbL 1.0"}
            placed += 1
    return {"placed": placed, "missing": missing}


def distance(m: int) -> str:
    """Under a mile in metres to the nearest 10, as the Bus and train tile says it."""
    return f"{round(m / 10) * 10:,} m" if m < 1609 else f"{m / 1609.344:.1f} miles"


def _what(kind: str, x: dict) -> str:
    bits = [("free" if x.get("fee") == "no" else "pay" if kind == "parking" else "a charge")
            if x.get("fee") in ("yes", "no") else ""]
    if kind == "toilets" and x.get("wheelchair") == "yes":
        bits.append("wheelchair accessible")
    if x.get("seasonal") and x["seasonal"] != "no":
        bits.append("seasonal")
    return ", ".join(b for b in bits if b)


def face(got: dict) -> tuple[str, str, str]:
    """(label, figure, line) for a tile's face: the nearest toilets lead, then the nearest car park."""
    t, p = (got.get("toilets") or [None])[0], (got.get("parking") or [None])[0]
    park = (f"Car park {distance(p['m'])}" + (f": {p['name']}" if p.get("name") else "") + ".") if p else \
        "No car park mapped within 1 km."
    if t:
        return "Toilets", distance(t["m"]), f"{park} As mapped, not checked."
    return "Car park", distance(p["m"]), (f"{p['name']}. " if p.get("name") else "") + \
        "No toilets mapped within 1 km. As mapped, not checked."


def map_link(x: dict) -> str:
    return (f'<a href="https://www.openstreetmap.org/?mlat={x["lat"]}&amp;mlon={x["lon"]}#map=18/{x["lat"]}/{x["lon"]}">'
            "On a map</a>")


def rows(got: dict) -> list[str]:
    """The sheet's list, as <li> lines: each toilet and car park with its distance, what is mapped of it, and a map."""
    out = []
    for kind, word in (("toilets", "Toilets"), ("parking", "Car park")):
        for x in got.get(kind) or []:
            name = escape(x["name"]) if x.get("name") else word
            what = _what(kind, x)
            out.append(f'{name}, {distance(x["m"])}{", " + escape(what) if what else ""}. {map_link(x)}')
    return out


def sheet(got: dict) -> list[str]:
    """A water page's sheet: the list, the caveat and the credit."""
    return ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in rows(got)) + "</ul>",
            f"<p>Public toilets and car parks within 1 km, nearest first. {escape(CAVEAT)}</p>",
            f'<p class="small">Mapped by OpenStreetMap: <a href="{COPYRIGHT}">{escape(CREDIT)}</a>, '
            f'<a href="{ODBL}">ODbL</a>.</p>']
