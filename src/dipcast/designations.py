"""National parks, National Landscapes, open access land and protected nature sites near a place or a bathing water.

Read from data/raw/designations.json (scripts/make_designations.py, from Natural England's open datasets, Open
Government Licence v3.0): no request in the build. A forecast place gets `outdoors` in its own file
(build_site.DETAIL_FIELDS), drawn by preview/app.js ("Parks, access and nature"); a water's page gets the same tile
(water_tiles.py). England only, and only what is found: a missing entry is never "not in a national park".

DESIGN.md, "Pubs, ice cream, baths, parks and nature near a place" (17 December 2026).
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from html import escape
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "designations.json"
CREDIT = "© Natural England copyright. Contains Ordnance Survey data © Crown copyright and database right."
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
KINDS = {"sssi": "Site of Special Scientific Interest", "nnr": "National Nature Reserve", "lnr": "Local Nature Reserve"}
SSSI_PAGE = "https://designatedsites.naturalengland.org.uk/SiteDetail.aspx?SiteCode=S{ref}"
CAVEAT = ("Protected sites can have their own rules on access, dogs, fires and boats: follow the signs there. Open access "
          "land is land you may walk on; it does not give a right to swim, launch a boat or park, and parts can close "
          "for a time. From Natural England's maps of England, not checked on the ground.")
log = logging.getLogger(__name__)


def read(path: Path = FILE) -> dict | None:
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get("spots"), dict) else None


@lru_cache(maxsize=1)
def _held() -> dict | None:
    return read()


def near(group: str, key: str, doc: dict | None = None) -> dict | None:
    """{park?, landscape?, access_m?, nature?: [{name, kind, m, link?}]} for a place ("spots") or a water ("waters"),
    or None when nothing is found or the file is missing."""
    doc = _held() if doc is None else doc
    got = ((doc or {}).get(group) or {}).get(key)
    if not got:
        return None
    out = {k: got[k] for k in ("park", "landscape", "access_m") if k in got}
    nature = [{"name": n, "kind": k, "m": m, **({"link": SSSI_PAGE.format(ref=ref)} if k == "sssi" and ref.isdigit() else {})}
              for n, k, m, ref in got.get("nature") or [] if k in KINDS]
    if nature:
        out["nature"] = nature
    return out or None


def attach(results: list[dict], path: Path = FILE) -> dict:
    """Give each place with anything found its `outdoors`. Returns {"placed": n}."""
    doc = read(path)
    if doc is None:
        log.warning("%s is missing or unreadable: no Parks, access and nature", path)
        return {"placed": 0}
    placed = 0
    for r in results:
        got = near("spots", r["id"], doc)
        if got:
            r["outdoors"] = {**got, "credit": CREDIT, "licence": "OGL v3.0"}
            placed += 1
    return {"placed": placed}


def park_said(name: str) -> str:
    """"the Lake District National Park", or "The Broads" as it is called (it has a national park's status, not the name)."""
    return name if name.startswith("The ") else f"the {name} National Park"


def distance(m: int) -> str:
    return "inside it" if m < 10 else f"{round(m / 10) * 10:,} m"


def face(got: dict) -> tuple[str, str, str]:
    """(label, words, line) for the tile's face: a national park leads, then a National Landscape, then the nearest
    protected nature site, then open access land. The line is never empty (the tile's face has one line)."""
    nature = (got.get("nature") or [None])[0]
    acc = got.get("access_m")
    acc_line = "" if acc is None else "Open access land " + ("here." if acc < 10 else f"{distance(acc)} away.")
    near = "" if not nature else f"{nature['name']} {'here' if nature['m'] < 10 else distance(nature['m']) + ' away'}."
    if got.get("park") or got.get("landscape"):
        label, words = ("National park", got["park"]) if got.get("park") else ("National Landscape", got["landscape"])
        line = " ".join(x for x in (near, acc_line) if x)
    elif nature:
        label, words = KINDS[nature["kind"]], nature["name"]
        line = " ".join(x for x in ("This place is inside it." if nature["m"] < 10 else f"{distance(nature['m'])} away.",
                                     acc_line) if x)
    else:
        return "Open access land", "Here" if acc < 10 else distance(acc), "Land you may walk on, as Natural England maps it."
    return label, words, line or "As Natural England maps it."


def rows(got: dict) -> list[str]:
    out = []
    if got.get("park"):
        out.append(f"In {escape(park_said(got['park']))}.")
    if got.get("landscape"):
        out.append(f"In the {escape(got['landscape'])} National Landscape (an Area of Outstanding Natural Beauty).")
    if got.get("access_m") is not None:
        out.append("Open access land: " + ("here." if got["access_m"] < 10 else f"{distance(got['access_m'])} away, in a straight line."))
    for x in got.get("nature") or []:
        name = f'<a href="{escape(x["link"], quote=True)}">{escape(x["name"])}</a>' if x.get("link") else escape(x["name"])
        out.append(f"{name}, {KINDS[x['kind']]}: {'here' if x['m'] < 10 else distance(x['m']) + ' away'}.")
    return out


def sheet(got: dict) -> list[str]:
    return ['<ul class="lines">' + "".join(f"<li>{x}</li>" for x in rows(got)) + "</ul>",
            f"<p>{escape(CAVEAT)}</p>",
            f'<p class="small">{escape(CREDIT)} <a href="{OGL}">Open Government Licence v3.0</a>.</p>']
