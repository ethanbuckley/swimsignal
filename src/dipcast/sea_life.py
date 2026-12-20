"""Sea life recorded off a coastal bathing water: the "Sea life recorded offshore" tile on English and Welsh coast and
estuary pages (docs/DESIGN.md, "Sea life and jellyfish on a beach's page", 20 December 2026).

Read from data/raw/sea_life.json (scripts/make_sea_life.py): whales, dolphins and porpoises, seals, basking shark,
sunfish, turtles and jellyfish recorded within about 25 km in the last ten years, from NBN Atlas records under open
licences. No request in the build.

What the tile may and may not say:
- a record says someone saw the animal somewhere within about 25 km on a day. It is not a live position, animals move,
  and no list says a species is not there;
- seals, whales and dolphins are blurred by the Atlas to 10 km squares; they are never placed more precisely;
- no record of jellyfish is not a sign that there are none: most jellyfish reports are under a licence SwimSignal
  cannot reuse. The sheet always links to identification and sting guidance on a coastal page;
- nothing here bears on water quality or on whether the sea is safe.
"""

from __future__ import annotations

import json
from functools import lru_cache
from html import escape
from pathlib import Path

from dipcast import wildlife

FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "sea_life.json"
MCS_JELLYFISH = "https://www.mcsuk.org/what-you-can-do/citizen-science/sightings/jellyfish-sightings/"
NHS_STINGS = "https://www.nhs.uk/conditions/jellyfish-and-other-sea-creature-stings/"
KIND_ORDER = ("cetaceans", "seals", "big_fish", "jellyfish")


@lru_cache(maxsize=1)
def _held() -> dict | None:
    return read()


def read(path: Path = FILE) -> dict | None:
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get("waters"), dict) else None


def near(key: str, doc: dict | None = None) -> dict | None:
    doc = _held() if doc is None else doc
    got = ((doc or {}).get("waters") or {}).get(key)
    if got is None:
        return None
    sets = doc.get("datasets") or {}
    rows = [r for r in got.get("species") or [] if isinstance(r, list) and len(r) == 7 and r[2] in KIND_ORDER]
    return {**got, "species": rows, "params": doc.get("nbn") or {}, "kinds": dict(doc.get("kinds") or []),
            "datasets_named": [[*(sets.get(u) or [u, "", ""]), n] for u, n in got.get("datasets") or []]}


def _months(row: list) -> str:
    """The calendar months with records in the most different years, at most three, in calendar order."""
    m = row[6]
    top = max((int(c) for c in m), default=0)
    if top < 2:         # one year a month is no pattern
        return ""
    best = [i for i, c in enumerate(m) if int(c) == top][:3]
    return wildlife._join([wildlife.MONTHS[i] for i in best])


def _line(row: list) -> str:
    months = _months(row)
    return (f"<li><b>{wildlife.name_html(row)}</b>: {wildlife._plural(int(row[3]), 'record')} in "
            f"{wildlife._plural(int(row[4]), 'year')}, the latest {wildlife.when(row[5])}"
            + (f"; most often in {months}" if months and int(row[4]) > 1 else "") + ".</li>")


def face(got: dict) -> tuple[str, str, str]:
    rows = got.get("species") or []
    p = got.get("params") or {}
    span = f"{p.get('first_year', '')} to {p.get('last_year', '')}"
    if not rows:
        return ("Sea life recorded offshore", "None kept",
                f"No open record within about 25 km from {span}. That is not a sign that none are there.")
    big = [r for r in rows if r[2] != "jellyfish"][:3] or rows[:3]
    named = wildlife._join([f"{wildlife.name_text(r)} ({wildlife.when(r[5])})" for r in big])
    return ("Sea life recorded offshore", f"{len(rows):,}",
            f"{named}. Within about 25 km, {span}; a record is not a live sighting.")


def sheet(got: dict) -> list[str]:
    p = got.get("params") or {}
    first, last = p.get("first_year", ""), p.get("last_year", "")
    rows = got.get("species") or []
    kinds = got.get("kinds") or {}
    out = [f"<p>Whales, dolphins, porpoises, seals, basking sharks, sunfish, turtles and jellyfish that people have "
           f"recorded within about 25&nbsp;km of this bathing water from {first} to {last}, from records shared on the "
           "NBN Atlas under open licences. A record says someone saw the animal on a day, somewhere in that area. It is "
           "not where it is now: these animals move, often far. A species missing from the list may well be here.</p>",
           "<p class=\"small\">The NBN Atlas blurs seal, whale and dolphin records to squares 10&nbsp;km across, to "
           "protect the animals. SwimSignal uses them only as \"within about 25 km\" and never places them more "
           "closely.</p>"]
    for k in KIND_ORDER:
        xs = [r for r in rows if r[2] == k]
        if k == "jellyfish":
            continue
        if xs:
            out += [f"<h3>{escape(kinds.get(k, k))}</h3>", '<ul class="lines">' + "".join(_line(r) for r in xs) + "</ul>"]
    jelly = [r for r in rows if r[2] == "jellyfish"]
    out.append(f"<h3>{escape(kinds.get('jellyfish', 'Jellyfish'))}</h3>")
    if jelly:
        out.append('<ul class="lines">' + "".join(_line(r) for r in jelly) + "</ul>")
        out.append("<p>Jellyfish drift with the wind and the tide, so a record says little about any one day.</p>")
    else:
        out.append(f"<p>No open jellyfish record within about 25&nbsp;km from {first} to {last}. That does not mean "
                   "there are none: most jellyfish reports are kept under a licence SwimSignal cannot reuse, and "
                   "jellyfish drift with the wind and the tide.</p>")
    out.append(f'<p>To tell jellyfish apart, and to report one, see the <a href="{MCS_JELLYFISH}">Marine Conservation '
               "Society's jellyfish sightings</a>. Do not touch a jellyfish, even one washed up on the beach. If you are "
               f'stung, ask a lifeguard for help and follow the <a href="{NHS_STINGS}">NHS guidance on jellyfish and other '
               "sea creature stings</a>.</p>")
    out.append('<p>Find other beaches by what has been recorded offshore: <a href="wildlife/">Wildlife near swim spots</a>.</p>')
    out.append("<h3>Watching</h3>")
    out.append("<p>Watch from a distance. Do not swim towards or follow seals, dolphins or whales, and leave seals and "
               f'their pups on the beach alone. Seen something? Send it to <a href="{wildlife.IRECORD}">iRecord</a>, or a '
               "jellyfish to the Marine Conservation Society. A wildlife note left on SwimSignal is one swimmer's word: read "
               "before it appears, but not checked by a recorder or passed on to one.</p>")
    sets = got.get("datasets_named") or []
    named = "; ".join(f"{escape(name)}{f' ({escape(prov)})' if prov and prov not in name else ''}, "
                      f'<a href="{wildlife.LICENCES.get(lic, ("", wildlife.OGL))[1]}">'
                      f'{escape(wildlife.LICENCES.get(lic, (lic, ""))[0])}</a>' for name, prov, lic, _ in sets)
    if got.get("capped"):
        out.append("<p class=\"small\">This water has more records than the NBN Atlas search serves at once (5,000), "
                   "so not all are counted.</p>")
    out.append(f'<p class="small">Records from the <a href="{wildlife.NBN_HOME}">NBN Atlas</a>, read '
               f'{wildlife._day(got.get("fetched") or "")}, under CC0, CC BY 4.0 or the Open Government Licence; records '
               "under CC BY-NC are not used. Records reach the Atlas months or years after they are made.</p>")
    if named:
        out.append(f'<p class="small">Data partners and datasets: {named}.</p>')
    return out
