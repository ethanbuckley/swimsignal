"""A page for each swimming place that has no official water test, water/swim-<name>/: tidal pools, marine lakes and
undesignated beaches in data/raw/swim_places.json, and rivers, lakes and waterfall pools in data/raw/inland_places.json.
Each file holds what a council, landowner, operator or the RNLI says, with the day
it was read. No level, no forecast, no water result. The tiles are the paid venues' (venue_pages.py)."""

from __future__ import annotations

import json
from datetime import date
from html import escape
from pathlib import Path

from dipcast import config, venue_pages, water_pages
from dipcast.profile import share_tags

PLACES = config.RAW / "swim_places.json"
INLAND = config.RAW / "inland_places.json"
UPSTREAM = config.RAW / "place_upstream.json"   # overflows upstream and the nearest relevant official test, by place id
KIND = "place"   # water/index.json's sixth field
THIS = {"Tidal pool": "this pool", "Marine lake": "this lake", "Beach": "this beach",
        "River": "this stretch", "Lake": "this lake", "Loch": "this loch", "Tarn": "this tarn", "Reservoir": "this reservoir",
        "Waterfall pool": "this pool", "Quarry pool": "this pool"}
SEA = {"Tidal pool", "Marine lake", "Beach"}
# Each tile's mark, from the venues' set.
MARKS = {"When": "When", "Lifeguards": "Kit", "Size": "Swimming", "Shared with": "Swimming", "Cost": "Booking"}


def read(*paths: Path) -> list[dict]:
    """The sea places, then the inland ones. A file that is missing or broken adds nothing."""
    places = []
    for path in paths or (PLACES, INLAND):
        try:
            places += json.loads(Path(path).read_text())["places"]
        except (OSError, ValueError, KeyError):
            pass
    return places


def rows(places: list[dict]) -> list[list]:
    """water/index.json's rows: [name, id, country, lat, lon, "place", 0]."""
    return [[p["name"], p["id"], p["country"], p["lat"], p["lon"], KIND, 0] for p in places]


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def _n(count: int, word: str) -> str:
    return f'{count:,} {word}{"" if count == 1 else "s"}'


def upstream(path: Path | None = None) -> dict:
    try:
        return json.loads(Path(path or UPSTREAM).read_text())
    except (OSError, ValueError):
        return {}


def pollution_tiles(p: dict, r: dict | None) -> list[str]:
    """What the records support about sewage upstream of a place with no forecast, and the official test that
    bears on it. Never says or implies that the water is clean: an unknown is said as unknown."""
    if not r:
        return []
    tile, out, beach = venue_pages._tile, [], p["kind"] in SEA
    where = ("upstream, within 60 km along the river" if r["method"] == "river"
             else f'on the land that drains to {THIS.get(p["kind"], "this water")}')
    welsh_map = ('<a href="https://corporate.dwrcymru.com/en/community/environment/storm-overflow-map">'
                 "Welsh Water's own storm overflow map</a>")
    state = r["state"]
    if state in ("listed", "partial"):
        figure = ("At least " if state == "partial" else "") + _n(r["count"], "overflow") + (" upstream" if r["method"] == "river" else "")
        lead = "Along the river, within 60 km." if r["method"] == "river" else f"{where[0].upper()}{where[1:]}."
        they = "Together they" if r["count"] > 1 else "It"
        text = f'{lead} {they} spilled {_n(r["spills"], "time")} in 2025, for {_n(r["hours"], "hour")}.'
        text += "<br><br>" + ("" if r["count"] == 1 else "<b>Nearest</b><br>" if r["method"] == "river" else "<b>Most spills</b><br>")
        text += "<br>".join(
            f'{escape(o["name"])}' + (f', {o["km"]:g} km' if o["km"] is not None else "")
            + (f': {_n(o["spills"], "spill")}' if o["spills"] is not None else ": no 2025 figure") for o in r["nearest"])
        notes = []
        missing = r["count"] - r["with_record"]
        if missing:
            notes.append(f'{_n(missing, "overflow")} {"has" if missing == 1 else "have"} no 2025 figure.')
        if r["low_monitor"]:
            notes.append(f'{_n(r["low_monitor"], "monitor")} worked less than 90% of the year, so the true count may be higher.')
        if state == "partial":
            notes.append("This is not the full count. The water also drains land in Wales, and we do not show Welsh "
                         f"Water's records there. See {welsh_map}.")
        if r["nation"] == "Scotland":
            notes.append("Scottish Water monitors only some of its overflows, so there may be others.")
        notes.append("A spill upstream does not show what is in the water here today.")
        text += "<br><br>" + " ".join(notes)
    elif state == "none":
        figure = "None found"
        text = (f"We found no monitored storm overflow {where}. That does not mean the water is clean. Overflows "
                "without monitors, farm animals, wildlife, septic tanks and road water can still pollute it.")
        if r["nation"] == "Scotland":
            text += " Scottish Water monitors only some of its overflows, so there may be others."
    elif state == "welsh":
        figure = "Not shown"
        text = (f"We do not have permission to show Welsh Water's overflow records, so we cannot say what is "
                f"{'near this beach' if beach else 'upstream'}. {welsh_map} shows live spills.")
    else:
        figure = "Not worked out"
        text = "We could not reliably work out which land drains to this water, so we cannot say which overflows are upstream."
    out.append(tile("Sewage overflows", figure, text, key="Water", wide=True))
    t = r.get("test")
    if t:
        link = f'<a href="{water_pages.FOLDER}/{escape(t["id"], quote=True)}/">{escape(t["name"])}</a>'
        def val(k):
            v = t.get(k) or {}
            return None if v.get("value") is None else ("under " if v.get("qualifier") == "<" else "") + f'{v["value"]:g}'
        found = [f"{label} {val(k)}" for k, label in (("ecoli", "E. coli"), ("enterococci", "intestinal enterococci")) if val(k)]
        say = (f'Tested at a {"beach" if t["how"] == "beach" else "river bathing water"} {t["km"]:g} km away, not here.'
               if t["how"] == "beach" else
               "Tested on the River Frome, which joins the Avon upstream of here. Not a test of this water.")
        if t.get("rating"):
            say += f' Rated {escape(t["rating"].capitalize())} for {t["year"]}.'
        if t.get("taken") and found:
            say += f' Last sample {_day(t["taken"][:10])}: {" and ".join(found)} per 100 ml.'
        out.append(tile("Nearest official water test", link, say, key="Near", wide=True))
    return out


def body(p: dict, near: dict | None, record: dict | None = None) -> str:
    tile = venue_pages._tile
    host = p["url"].split("/")[2].removeprefix("www.")
    url = escape(p["url"], quote=True)
    care = []
    if p.get("notice"):
        n = p["notice"]
        care.append(tile("Notice", escape(n["figure"]), f'{escape(n["say"])} <a href="{escape(n["url"], quote=True)}">{escape(n["from"])}</a>.',
                         key="Water", wide=True))
    for w in (p.get("care"), p.get("advice")):
        if w:  # title, words, and on the inland places the official page that says them and its publisher
            link = f' <a href="{escape(w[2], quote=True)}">{escape(w[3])}</a>.' if len(w) > 2 else ""
            care.append(tile("Before you swim", escape(w[0]), escape(w[1]) + link, key="Swimming", wide=True))
    care = "".join(care)
    facts = "".join(tile(n, escape(f), escape(s), key=MARKS.get(n, "Near")) for n, f, s in p["tiles"])
    rest = pollution_tiles(p, record)
    rest.append(tile("Water quality today", "Not checked", "SwimSignal has no test or forecast for this place.", key="Water",
                     wide=True))
    for w in [] if (record or {}).get("test") else (near or {}).get("waters", [])[:1]:
        rest.append(tile("Nearest official bathing water", f'<a href="{water_pages.FOLDER}/{escape(w["id"], quote=True)}/">{escape(w["name"])}</a>',
                         f'{escape(w["said"][:1].upper() + w["said"][1:])}. Its results are not for {THIS.get(p["kind"], "this beach")}.', key="Near", wide=True))
    where = f' Postcode {escape(p["postcode"])}.' if p.get("postcode") else ""
    credit = (' Map position © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>.'
              if p["position"].startswith("osm:") else "")
    also = ", ".join(f'<a href="{escape(a, quote=True)}">{escape(a.split("/")[2].removeprefix("www."))}</a>' for a in p.get("also", []))
    also = f" Also read: {also}." if also else ""
    sources = ""
    if record:
        from_ = ("spills counted from Scottish Water's event records" if p["country"] == "Scotland"
                 else "Environment Agency 2025 annual returns")
        sources = (f" Overflow records: {from_} (Open Government Licence)." if p["country"] != "Wales" or record.get("count") else "")
        sources += " Drainage worked out from Copernicus and OS data." if p["kind"] not in SEA else ""
    if p["kind"] in SEA:
        check = "check the sea, the tide and the signs on the day."
    else:
        check = "check the water level, the weather and the signs on the day. The map pin marks the water, not a way in."
    return "\n".join([
        f'<h1>{escape(p["name"])}</h1>',
        f'<p class="vt-sub">{escape(p["kind"])} · {escape(p["town"])}</p>',
        f'<p class="vt-acts"><a class="go" href="?view=map#at={p["lat"]:.4f},{p["lon"]:.4f}">See on map</a><a href="{url}">Source page</a></p>',
        venue_pages.figure(p),
        f'<div class="vt-grid">{care}</div>' if care else "",
        *[f'<div class="vt-grid">{g}</div>' for g in (("".join(rest), facts) if record else (facts, "".join(rest)))],
        f'<p class="vt-foot">From <a href="{url}">{escape(host)}</a>, read {_day(p["checked"])}.{also}{sources} Not advice on whether to swim: '
        f'{check}{where}{credit}</p>',
    ])


def moved_page(p: dict, root: str = "") -> str:
    """For a place that has since become a forecast spot ("spot" in its record): its old address opens the spot's page."""
    to = f'../../spot/{escape(p["spot"], quote=True)}/'
    canonical = f'<link rel="canonical" href="{escape(root)}spot/{escape(p["spot"], quote=True)}/">\n' if root else ""
    return ('<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n<meta name="robots" content="noindex">\n'
            f'{canonical}<meta http-equiv="refresh" content="0; url={to}">\n<title>{escape(p["name"])} · SwimSignal</title>\n'
            f'<script>location.replace("{to}" + location.hash);</script>\n</head>\n'
            f'<body><p><a href="{to}">{escape(p["name"])}</a> now has a forecast.</p></body>\n</html>\n')


def page(p: dict, mark: str, root: str = "", template: str | None = None, near: dict | None = None,
         records: dict | None = None) -> str:
    path = f'{water_pages.FOLDER}/{p["id"]}/'
    url = f"{root}{path}"
    title = f'{p["name"]}, {p["town"]}'
    desc = f'{p["name"]}: a {p["kind"].lower()} where people swim, and what to know before you go. No SwimSignal forecast or water test.'
    slots = {"title": escape(title), "mark": mark, "description": escape(desc), "head": venue_pages.STYLE, "script": "",
             "body": body(p, near, (upstream() if records is None else records).get(p["id"])),
             "canonical": f'<link rel="canonical" href="{escape(url)}">' if root else "",
             "share": share_tags(f"{title} · SwimSignal", desc, url, root) if root else ""}
    html = template if template is not None else water_pages.TEMPLATE.read_text()
    return water_pages.SLOT.sub(lambda m: slots[m.group(1)], html)


def index_html(places: list[dict]) -> str:
    """The hub's sections (water/index.html), so that every one of these pages has a link."""
    out = []
    for anchor, heading, sea in (("places", "Tidal pools and beaches SwimSignal does not check", True),
                                 ("inland-places", "Rivers, lakes and waterfalls SwimSignal does not check", False)):
        group = sorted((p for p in places if (p["kind"] in SEA) == sea), key=lambda p: p["name"].casefold())
        if group:
            items = "".join(f'<li><a href="{water_pages.FOLDER}/{escape(p["id"])}/">{escape(p["name"])}</a> '
                            f'<span class="n">{escape(p["town"])}</span></li>' for p in group)
            out.append(f'<h2 id="{anchor}">{heading}</h2><ul class="hub">{items}</ul>')
    return "".join(out)
