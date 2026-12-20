"""Wildlife recorded near a place or a bathing water: the "Wildlife recorded nearby" tile and its sheet.

Read from data/raw/wildlife.json (scripts/make_wildlife.py): no request in the build. The file holds, for each place
and English or Welsh bathing water, a summary of NBN Atlas records under CC0, CC BY or the Open Government Licence
within about 2 km, made since 2000, and, in England, the Environment Agency's fish surveys within 1 km. Curated notes
with their own sources are in data/raw/wildlife_notes.json.

The words are made here once, for both kinds of page: a forecast place gets `wildlife` ({"face", "html"}) in its own
file (build_site.DETAIL_FIELDS), which preview/app.js puts on the page; a water's page gets the same as a tile
(water_tiles.py). preview/wildlife.js shades the sheet's small map for a group and a period picked; without it the map
shows every record.

What the tile may and may not say (docs/DESIGN.md, "Wildlife recorded nearby", and docs/WILDLIFE-SOURCES-2026-12.md):
- a record says someone saw a species near here on a day. It is not a count of what lives here, a live position or a
  forecast of what you will see, and a species missing from the list may still be here;
- each name carries the month and year of its latest record; the list says how far back it goes;
- places are squares about 2 km across, never a point; records the NBN Atlas marks sensitive are left out, and
  species whose places are kept quiet are counted, not named;
- nothing here bears on whether the water is clean or safe, and nothing changes the forecast.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from functools import lru_cache
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

REPO = Path(__file__).resolve().parents[2]
FILE = REPO / "data" / "raw" / "wildlife.json"
NOTES = REPO / "data" / "raw" / "wildlife_notes.json"
UK = ZoneInfo("Europe/London")
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
LICENCES = {
    "CC0": ("CC0", "https://creativecommons.org/publicdomain/zero/1.0/"),
    "CC-BY": ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    "OGL": ("Open Government Licence v3.0", "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"),
}
OGL = LICENCES["OGL"][1]
NBN_HOME = "https://nbnatlas.org/"
NBN_EXPLORE = "https://records.nbnatlas.org/occurrences/search"
EA_FISH = "https://environment.data.gov.uk/ecology/explorer/"
IRECORD = "https://irecord.org.uk/"
SHOW_MONTH = 8          # species named under "In <month> in past years"
SHOW_GROUP = 6          # species named in a group's line
WATER_GROUPS = (("fish", "Fish"), ("herps", "Amphibians"), ("insects", "Insects whose young live in the water"),
                ("inverts", "Shellfish, crabs and other water animals"))
ANIMALS = {"birds", "mammals", "fish", "herps", "insects", "inverts"}   # named first in the month's list
log = logging.getLogger(__name__)


def read(path: Path = FILE) -> dict | None:
    """The file in its working form: each place's rows with their taxon's fields, as make_wildlife.expand gives them:
    [sci, name, group, records, years, first year, last, months, verified, habitat, water]."""
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(doc, dict) or not isinstance(doc.get("taxa"), list):
        return None
    taxa = doc["taxa"]
    for group in ("spots", "waters"):
        for p in (doc.get(group) or {}).values():
            rows = []
            for r in p.get("species") or []:
                if not (isinstance(r, list) and len(r) == 7 and isinstance(r[0], int) and 0 <= r[0] < len(taxa)):
                    continue
                t = taxa[r[0]]
                rows.append([t[0], t[1], t[2], r[1], r[2], r[3], r[4], r[5], r[6], t[3], t[4]])
            p["species"] = rows
    return doc


@lru_cache(maxsize=1)
def _held() -> dict | None:
    return read()


@lru_cache(maxsize=1)
def _notes() -> dict:
    try:
        doc = json.loads(NOTES.read_text())
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def note_for(key: str, notes: dict | None = None) -> dict | None:
    """A curated note for a place or water id, with its own source: {"title", "text", "source", "link", "read"}."""
    notes = _notes() if notes is None else notes
    for n in notes.get("notes") or []:
        if key in (n.get("ids") or []):
            return n
    return None


def near(group: str, key: str, doc: dict | None = None) -> dict | None:
    """The summary for a place ("spots") or a water ("waters"), with its datasets named, or None when the file has
    nothing for it. A place read but with no record kept is returned (n 0): the sheet then says so plainly."""
    doc = _held() if doc is None else doc
    got = ((doc or {}).get(group) or {}).get(key)
    if not got:
        return None
    sets = doc.get("datasets") or {}
    return {**got, "datasets_named": [[*(sets.get(u) or [u, "", ""]), n] for u, n in got.get("datasets") or []],
            "groups_named": dict(doc.get("groups") or []), "params": doc.get("nbn") or {}, "fish_params": doc.get("ea_fish") or {},
            "band_years": doc.get("band_years") or 5}


# ------------------------------------------------------------------------------------------------- words


def name_html(row: list) -> str:
    """The common name as the NBN Atlas gives it, else the scientific name in italics."""
    return escape(row[1]) if row[1] else f"<i>{escape(row[0])}</i>"


def name_text(row: list) -> str:
    return row[1] or row[0]


def when(last: str) -> str:
    """"Aug 2026" from "2026-08"; a year alone as it is."""
    if len(last) == 7 and last[4] == "-" and last[5:].isdigit() and 1 <= int(last[5:]) <= 12:
        return f"{MON[int(last[5:]) - 1]} {last[:4]}"
    return last[:4]


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def this_month(got: dict, month: int) -> list[list]:
    """The kept species recorded near here in this calendar month in at least one year, most years first."""
    rows = [r for r in got.get("species") or [] if len(r[7]) == 12 and r[7][month - 1] != "0"]
    return sorted(rows, key=lambda r: (r[2] not in ANIMALS, -int(r[7][month - 1]), -r[3], r[0]))


def month_count(got: dict, month: int) -> int:
    """How many species, of all those kept, were recorded here in this calendar month in at least one year. Older files
    without `by_month` count only the species named."""
    by = got.get("by_month")
    if isinstance(by, list) and len(by) == 12:
        return int(by[month - 1] or 0)
    return len(this_month(got, month))


def face(got: dict, month: int) -> tuple[str, str, str]:
    """(label, value, line) for the tile's face."""
    n = int(got.get("n_species") or 0)
    if not n:
        return ("Wildlife records", "None kept",
                "No open record near here met the rules for this list. That is not a sign that nothing lives here.")
    top = [name_text(r) for r in (got.get("species") or [])[:3]]
    line = (f"{_join(top)} are among the most recorded." if len(top) > 1 else f"{top[0]} is the most recorded.") if top else ""
    in_month = month_count(got, month)
    if in_month:
        line += f" {_plural(in_month, 'species', 'species')} recorded here in {MONTHS[month - 1]} in past years."
    line += f" Records from {got.get('first')} to {when(got.get('last') or '')}, not a live count."
    return "Species recorded nearby", f"{n:,}", line.strip()


def _species_line(rows: list[list], more: int = 0) -> str:
    named = [f"{name_html(r)} ({when(r[6])})" for r in rows]
    if more > 0:
        named.append(f"{more:,} more")
    return _join(named) + "." if named else ""


# The EA's names, as published, but for two that read badly in a sentence.
FISH_SAID = {"Brown / sea trout": "Brown or sea trout", "Lamprey sp. ammocoetes": "Young lampreys (ammocoetes)",
             "Salmon / trout hybrid": "Salmon and trout hybrid"}


def fish_said(name: str) -> str:
    return FISH_SAID.get(name, name)


def _fish_html(fish: list[dict]) -> list[str]:
    out = []
    for site in fish:
        recent = site.get("recent") or []
        if not recent:
            continue
        top = recent[0]
        caught = _join([f"{escape(fish_said(f[0]))} ({f[1]:,})" for f in top["fish"]])
        seen = {f[0] for f in top["fish"]}
        earlier = sorted({f[0] for s in recent[1:] for f in s["fish"]} - seen)
        m = int(site.get("m") or 0)
        away = "where this place is marked" if m < 50 else f"{m:,} m from where this place is marked"
        out.append(f"<p>The Environment Agency's fish survey at {escape(site.get('site') or 'a survey site')}, {away}, "
                   f"on {_day(top['date'])}, counted {caught}."
                   + (f" Earlier surveys there, back to {_day(recent[-1]['date'])}, also caught "
                      f"{_join([escape(fish_said(x)) for x in earlier])}." if earlier else "")
                   + (f" {_plural(int(site.get('surveys') or 0), 'survey')} there since {_day(site.get('first') or '')[-4:]}."
                      if int(site.get("surveys") or 0) > len(recent) else "") + "</p>")
    if out:
        out.append("<p class=\"small\">A survey counts the fish caught on one day, usually by electric fishing a short stretch "
                   "near the bank. A fish not caught may still be there, and the counts are not all the fish in the water.</p>")
    return out


def _day(iso: str) -> str:
    try:
        d = datetime.strptime(iso[:10], "%Y-%m-%d")
    except ValueError:
        return escape(iso)
    return f"{d.day} {MON[d.month - 1]} {d.year}"


def _map(got: dict, groups: list[list]) -> list[str]:
    """The squares, about 2 km across, with records, round the place's own square, and the controls preview/wildlife.js
    reads. Without the script every record is shaded and the controls stay hidden."""
    cells = got.get("cells") or []
    if not cells:
        return []
    xs = [c[0] for c in cells] + [0]
    ys = [c[1] for c in cells] + [0]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    size = 44
    w, h = (x1 - x0 + 1) * size, (y1 - y0 + 1) * size
    top = max(sum(n for _, _, n in c[2]) for c in cells) or 1
    rects = []
    for cx, cy, counts in cells:
        n = sum(k for _, _, k in counts)
        x, y = (cx - x0) * size, (y1 - cy) * size
        rects.append(f'<rect class="c" x="{x + 1}" y="{y + 1}" width="{size - 2}" height="{size - 2}" '
                     f'fill-opacity="{0.12 + 0.78 * n / top:.2f}" data-c="{escape(json.dumps(counts, separators=(",", ":")), quote=True)}">'
                     f"<title>{_plural(n, 'record')}</title></rect>")
    px, py = (0 - x0) * size + size / 2, (y1 - 0) * size + size / 2
    keys = [g for g, _ in groups]
    period = sorted({b for c in cells for _, b, _ in c[2]})
    band = int((got.get("band_years") or 5))
    labels = got.get("groups_named") or {}
    sel_g = "".join(f'<option value="{i}">{escape(labels.get(k, k))}</option>' for i, k in enumerate(keys)
                    if any(gi == i for c in cells for gi, _, _ in c[2]))
    latest = int(str(got.get("last") or "0")[:4] or 0)
    sel_p = "".join(f'<option value="{b}">{b} to {b + band - 1 if b + band - 1 < latest else latest}</option>'
                    for b in period)
    busiest = max(cells, key=lambda c: sum(n for _, _, n in c[2]))
    return [
        '<h3>Where in the area</h3>',
        f'<p>Each square is about 2&nbsp;km across, and the ring marks where this place is. A record sits in the square its '
        f'recorder gave, not where the animal or plant was. The darker the square, the more records. The busiest square '
        f'holds {_plural(sum(n for _, _, n in busiest[2]), "record")}.</p>',
        f'<div class="wl-pick" hidden><label>Group <select data-wl="g"><option value="">All</option>{sel_g}</select></label> '
        f'<label>Years <select data-wl="p"><option value="">All years</option>{sel_p}</select></label></div>',
        f'<svg class="wl-map" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
        f'aria-label="Squares about 2 km across round this place, shaded by how many records each holds.">'
        + "".join(rects)
        + f'<circle class="here" cx="{px:.0f}" cy="{py:.0f}" r="7"/></svg>',
        '<p class="small wl-read" role="status"></p>',
    ]


def sheet(got: dict, month: int, *, at: tuple[float, float] | None, inland: bool | None, key: str) -> list[str]:
    """The sheet's blocks, in order: what the list is, this month, beneath the surface, the groups, the map, what is
    left out, and the sources."""
    p = got.get("params") or {}
    radius = p.get("radius_km", 2)
    first, last = got.get("first"), when(got.get("last") or "")
    rows = got.get("species") or []
    n = int(got.get("n_species") or 0)
    out = [f"<p>Plants and animals that people have recorded within about {radius:g}&nbsp;km of where this place is marked, "
           f"from {first or p.get('first_year', 2000)} to {last or 'now'}, from records shared on the NBN Atlas under open "
           "licences. A record says someone saw a species there, on a day. It is not a count of what lives here or a "
           "forecast of what you will see, and a species missing from the list may well be here: many records are "
           "under licences SwimSignal cannot reuse, and many places are recorded by few people.</p>"]
    if not n:
        out.append("<p>No open record near here met the rules for this list.</p>")
    month_rows = this_month(got, month)
    if month_rows:
        shown = month_rows[:SHOW_MONTH]
        total = max(month_count(got, month), len(month_rows))
        out += [f"<h3>In {MONTHS[month - 1]} in past years</h3>",
                f"<p>{_plural(total, 'species', 'species')} {'has' if total == 1 else 'have'} been recorded near here in "
                f"{MONTHS[month - 1]} in at least one year. Among the most recorded, animals first: "
                + _join([f"{name_html(r)} (in {_plural(int(r[7][month - 1]), 'year')})" for r in shown])
                + ". In brackets, how many different years had a record in this month (9 means 9 or more). Not a "
                  "forecast: it shows when people have looked and recorded.</p>"]
    # Beneath the surface: the curated note, fish surveys, and the life in the water the records name.
    below = []
    note = note_for(key)
    if note:
        below.append(f"<p>{escape(note['text'])} <span class=\"small\">Source: <a href=\"{escape(note['link'], quote=True)}\">"
                     f"{escape(note['source'])}</a>, read {escape(note['read'])}.</span></p>")
    if inland is not False:
        below += _fish_html(got.get("fish") or [])
    # On the coast, what the NBN Atlas's taxon habitats call marine; inland, the rest (a pond's dragonflies are not in
    # the sea, and a sea fish is not in a lake).
    water = [r for r in rows if r[10] and (("m" in r[9]) if inland is False else (r[9] != "m"))]
    for g, label in WATER_GROUPS:
        xs = [r for r in water if r[2] == g]
        if xs:
            below.append(f"<p><b>{escape(label)}:</b> {_species_line(xs[:12], len(xs) - 12)}</p>")
    if below:
        out += ["<h3>Beneath the surface</h3>", *below]
    # Every group, most recorded first.
    groups = [[k, v] for k, v in (got.get("groups_named") or {}).items()]
    counts = got.get("groups") or {}
    lines = []
    for k, label in groups:
        total = int(counts.get(k) or 0)
        if not total:
            continue
        xs = [r for r in rows if r[2] == k][:SHOW_GROUP]
        lines.append(f"<li><b>{escape(label)}</b>, {_plural(total, 'species', 'species')}: {_species_line(xs, total - len(xs))}</li>")
    if lines:
        verified = sum(1 for r in rows if r[8])
        out += ["<h3>By group</h3>",
                "<p>Most recorded first, each with the month of its latest record.</p>",
                '<ul class="lines">' + "".join(lines) + "</ul>",
                f"<p class=\"small\">{verified:,} of the {len(rows):,} species named on this sheet have at least one record "
                "accepted by a verifier; the others are as their recorders sent them. Names are as the NBN Atlas gives them.</p>"]
    out += _map(got, groups)
    # What is left out, and how to help.
    hidden = int(got.get("withheld") or 0)
    out += ["<h3>Left out on purpose</h3>",
            "<p>" + (f"{_plural(hidden, 'species', 'species')} recorded near here {'is' if hidden == 1 else 'are'} not named. " if hidden else "")
            + "SwimSignal leaves out birds protected at the nest under Schedule 1 of the Wildlife and Countryside Act 1981, "
              "freshwater pearl mussel and white-clawed crayfish, and every record the NBN Atlas marks as sensitive. Watch "
              "wildlife from a distance, keep away from nests, seal pups and resting birds, and dry your kit before you "
              "swim somewhere else, so you do not carry plants or disease between waters.</p>",
            '<p>Find other places by what has been recorded near them: <a href="wildlife/">Wildlife near swim spots</a>.</p>',
            f"<p>Seen something? Send it to <a href=\"{IRECORD}\">iRecord</a> or your local environmental records centre, so "
            "it reaches the records that lists like this one use. A wildlife note left on SwimSignal is one swimmer's word: "
            "read before it appears, but not checked by a recorder or passed on to one.</p>"]
    # Sources.
    fetched = got.get("fetched") or ""
    explore = ""
    if at:
        explore = (f' <a href="{NBN_EXPLORE}?{escape(urlencode({"q": "*:*", "lat": f"{at[0]:.4f}", "lon": f"{at[1]:.4f}", "radius": radius}), quote=True)}">'
                   "Every record near here on the NBN Atlas</a>, including those SwimSignal cannot reuse.")
    sets = got.get("datasets_named") or []
    named = "; ".join(f"{escape(name)}{f' ({escape(prov)})' if prov and prov not in name else ''}, "
                      f'<a href="{LICENCES.get(lic, ("", OGL))[1]}">{escape(LICENCES.get(lic, (lic, ""))[0])}</a>'
                      for name, prov, lic, _ in sets)
    if got.get("capped"):
        out.append("<p class=\"small\">In at least one year this place has more records than the NBN Atlas search serves at once (5,000), so some of that year's records are not counted.</p>")
    out.append(f'<p class="small">Records from the <a href="{NBN_HOME}">NBN Atlas</a>, read {_day(fetched)}, under CC0, CC BY 4.0 '
               f"or the Open Government Licence; records under CC BY-NC are not used. They reach the Atlas months or years "
               f"after they are made.{explore}</p>")
    if named:
        out.append(f'<p class="small">Data partners and datasets: {named}.</p>')
    if inland is not False and got.get("fish"):
        out.append(f'<p class="small">Fish surveys: <a href="{EA_FISH}">Environment Agency Ecology and Fish Data</a>, '
                   f'© Environment Agency copyright and/or database right. <a href="{OGL}">Open Government Licence v3.0</a>.</p>')
    return out


def section(got: dict, month: int, *, at: tuple[float, float] | None, inland: bool | None, key: str) -> str:
    """The whole section for a forecast place's page, which preview/app.js folds into a tile with the face."""
    return ('<section class="theplace wildlife" id="wildlife" aria-labelledby="wildlife-h"><h2 id="wildlife-h">Wildlife '
            'recorded nearby</h2>\n' + "\n".join(sheet(got, month, at=at, inland=inland, key=key)) + "\n</section>")


def face_html(got: dict, month: int) -> str:
    """The face in the spans a place's tile uses (fig-k, fig, say)."""
    label, value, line = face(got, month)
    fig = f'<span class="fig">{escape(value)}</span>' if value[:1].isdigit() else f'<span class="fig words">{escape(value)}</span>'
    return f'<span class="fig-k">{escape(label)}</span>{fig}<span class="say">{escape(line)}</span>'


def month_now(now: datetime) -> int:
    return now.astimezone(UK).month


def attach(results: list[dict], now: datetime, path: Path = FILE) -> dict:
    """Give each forecast place the file has its `wildlife`: {"face", "html", "month"}. Returns {"placed": n}."""
    doc = read(path)
    if doc is None:
        log.warning("%s is missing or unreadable: no Wildlife recorded nearby", path)
        return {"placed": 0}
    month, placed = month_now(now), 0
    for r in results:
        got = near("spots", r["id"], doc)
        if not got:
            continue
        at = (r["lat"], r["lon"]) if isinstance(r.get("lat"), (int, float)) and isinstance(r.get("lon"), (int, float)) else None
        r["wildlife"] = {"face": face_html(got, month), "html": section(got, month, at=at, inland=True, key=r["id"]),
                         "month": month}
        placed += 1
    return {"placed": placed}
