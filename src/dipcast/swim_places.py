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


def body(p: dict, near: dict | None) -> str:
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
    rest = [tile("Water quality", "Not checked", "SwimSignal has no test or forecast for this place.", key="Water", wide=True)]
    for w in (near or {}).get("waters", [])[:1]:
        rest.append(tile("Nearest official bathing water", f'<a href="{water_pages.FOLDER}/{escape(w["id"], quote=True)}/">{escape(w["name"])}</a>',
                         f'{escape(w["said"][:1].upper() + w["said"][1:])}. Its results are not for {THIS.get(p["kind"], "this beach")}.', key="Near", wide=True))
    where = f' Postcode {escape(p["postcode"])}.' if p.get("postcode") else ""
    credit = (' Map position © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>.'
              if p["position"].startswith("osm:") else "")
    also = ", ".join(f'<a href="{escape(a, quote=True)}">{escape(a.split("/")[2].removeprefix("www."))}</a>' for a in p.get("also", []))
    also = f" Also read: {also}." if also else ""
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
        f'<div class="vt-grid">{facts}</div>',
        f'<div class="vt-grid">{"".join(rest)}</div>',
        f'<p class="vt-foot">From <a href="{url}">{escape(host)}</a>, read {_day(p["checked"])}.{also} Not advice on whether to swim: '
        f'{check}{where}{credit}</p>',
    ])


def page(p: dict, mark: str, root: str = "", template: str | None = None, near: dict | None = None) -> str:
    path = f'{water_pages.FOLDER}/{p["id"]}/'
    url = f"{root}{path}"
    title = f'{p["name"]}, {p["town"]}'
    desc = f'{p["name"]}: a {p["kind"].lower()} where people swim, and what to know before you go. No SwimSignal forecast or water test.'
    slots = {"title": escape(title), "mark": mark, "description": escape(desc), "head": venue_pages.STYLE, "script": "",
             "body": body(p, near),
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
