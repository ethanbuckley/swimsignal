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
# Places to go after a swim, as scripts/make_amenities.py keeps them: key, the tile's word for one, for several.
AFTER = {"pub": ("Pub", "Pubs"), "icecream": ("Ice cream", "Ice cream"), "bath": ("Bath or sauna", "Baths and saunas")}
AFTER_CAVEAT = ("As mapped by volunteers, not checked: a place may have closed, or open only in summer or at weekends. "
                "Check before you go. Distances are in a straight line, not a route.")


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
    # After a swim (DESIGN.md, "Pubs, ice cream, baths, parks and nature near a place"): only where mapped, and only
    # in a file made since 17 Dec 2026 (an older one has no such keys).
    for kind in AFTER:
        got_k = [{**{k: v for k, v in items[i].items() if k != "kind"}, "m": m} for i, m in got.get(kind) or [] if i in items]
        if got_k:
            out[kind] = got_k
    # Getting in (DESIGN.md, "Accessible toilets and disabled parking from OpenStreetMap"): only where mapped.
    for kind in ("wc", "badge", "edge"):
        got_k = [{**{k: v for k, v in items[i].items() if k != "kind"}, "m": m, **({"bay": True} if items[i]["kind"]
                  == "bay" else {})} for i, m in got.get(kind) or [] if i in items]
        if got_k:
            out[kind] = got_k
    return out if any(out.get(k) for k in ("toilets", "parking", "wc", "badge", "edge", *AFTER)) else None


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


# Getting in (DESIGN.md, "Accessible toilets and disabled parking from OpenStreetMap", 11 December 2026). What is
# mapped is said as mapped; a gap is never said as "not accessible", since most toilets and car parks carry no tag.
ACCESS_CAVEAT = ("As mapped by volunteers, not checked. Most toilets and car parks have no access mapped at all, so one "
                 "missing here may still be there. Nothing here says whether the way from the road to the water's edge "
                 "is step-free.")
EDGE_SAID = {"yes": "mapped as wheelchair accessible", "designated": "mapped as wheelchair accessible",
             "limited": "mapped as partly wheelchair accessible", "no": "mapped as not wheelchair accessible"}


def spaces_said(x: dict) -> str:
    """"4 disabled spaces" from a car park's capacity:disabled, "disabled spaces" for "yes", "a disabled bay" for a
    bay mapped on its own."""
    if x.get("bay"):
        return "a disabled bay"
    v = str(x.get("capacity:disabled") or "").strip()
    return ("1 disabled space" if v == "1" else f"{int(v)} disabled spaces") if v.isdigit() else "disabled spaces"


def access_face(got: dict) -> tuple[str, str, str] | None:
    """(label, figure, line) for the getting-in tile's face: the nearest accessible toilet leads, then the nearest
    disabled parking; None when neither is mapped (no tile)."""
    w, b = (got.get("wc") or [None])[0], (got.get("badge") or [None])[0]
    if not w and not b:
        return None
    park = (f"Disabled parking {distance(b['m'])}: {spaces_said(b)}." if b else
            "No disabled parking mapped within 1 km.")
    if w:
        return "Accessible toilet", distance(w["m"]), f"{park} As mapped, not checked."
    return "Disabled parking", distance(b["m"]), (f"{_cap(spaces_said(b))}. No accessible toilet mapped within 1 km. "
                                                  "As mapped, not checked.")


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def access_rows(got: dict) -> list[str]:
    """The getting-in sheet's lines: the accessible toilet, the disabled parking, then any beach or slipway's tag."""
    out = []
    for x in got.get("wc") or []:
        out.append(f'Accessible toilet: {escape(x["name"]) + ", " if x.get("name") else ""}{distance(x["m"])}, '
                   f'mapped wheelchair {"designated" if x.get("wheelchair") == "designated" else "accessible"}. '
                   f'{map_link(x)}')
    for x in got.get("badge") or []:
        out.append(f'Disabled parking: {escape(x["name"]) + ", " if x.get("name") else ""}{distance(x["m"])}, '
                   f'{spaces_said(x)}. {map_link(x)}')
    for x in got.get("edge") or []:
        said = EDGE_SAID.get(x.get("wheelchair"), f'wheelchair: {escape(x.get("wheelchair", ""))}')
        what = f'{escape(x["name"])} ({escape(x["what"])})' if x.get("name") else escape(_cap(x["what"]))
        out.append(f'{what}, {distance(x["m"])}, {said}. {map_link(x)}')
    return out


def access_sheet(got: dict) -> list[str]:
    """A water page's getting-in sheet: the lines, what the map does not say, and the credit."""
    return ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in access_rows(got)) + "</ul>",
            f"<p>The nearest public toilet mapped as wheelchair accessible and the nearest disabled parking within "
            f"1 km, in a straight line. {escape(ACCESS_CAVEAT)}</p>",
            f'<p class="small">Mapped by OpenStreetMap: <a href="{COPYRIGHT}">{escape(CREDIT)}</a>, '
            f'<a href="{ODBL}">ODbL</a>.</p>']


def after_face(got: dict) -> tuple[str, str, str] | None:
    """(label, figure, line) for the "After a swim" tile's face: the nearest of the three leads, and the line counts
    the others; None when none is mapped (no tile)."""
    have = [(x["m"], k, x) for k in AFTER for x in (got.get(k) or [])[:1]]
    if not have:
        return None
    m, k, x = min(have, key=lambda h: h[0])
    others = [AFTER[o][0].lower() + f" {distance(got[o][0]['m'])}" for o in AFTER if o != k and got.get(o)]
    line = (f"{escape(x['name'])}. " if x.get("name") else "") + \
        (f"Also {', '.join(others)}. " if others else "") + "As mapped, not checked."
    return AFTER[k][0], distance(m), line


def after_rows(got: dict) -> list[str]:
    out = []
    for k, (one, _) in AFTER.items():
        for x in got.get(k) or []:
            seasonal = ", seasonal" if x.get("seasonal") and x["seasonal"] != "no" else ""
            out.append(f'{escape(one)}: {escape(x.get("name") or one)}, {distance(x["m"])}{seasonal}. {map_link(x)}')
    return out


def after_sheet(got: dict) -> list[str]:
    return ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in after_rows(got)) + "</ul>",
            f"<p>Pubs, ice cream and baths or saunas within 1 km, nearest first, up to three of each. {escape(AFTER_CAVEAT)}</p>",
            f'<p class="small">Mapped by OpenStreetMap: <a href="{COPYRIGHT}">{escape(CREDIT)}</a>, '
            f'<a href="{ODBL}">ODbL</a>.</p>']


def sheet(got: dict) -> list[str]:
    """A water page's sheet: the list, the caveat and the credit."""
    return ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in rows(got)) + "</ul>",
            f"<p>Public toilets and car parks within 1 km, nearest first. {escape(CAVEAT)}</p>",
            f'<p class="small">Mapped by OpenStreetMap: <a href="{COPYRIGHT}">{escape(CREDIT)}</a>, '
            f'<a href="{ODBL}">ODbL</a>.</p>']
