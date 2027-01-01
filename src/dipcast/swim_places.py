"""A page for each free swimming place at the sea that has no official water test, water/swim-<name>/: tidal pools,
marine lakes and undesignated beaches. data/raw/swim_places.json holds what a council, landowner, operator or the RNLI says, with the day
it was read. No level, no forecast, no water result. The tiles are the paid venues' (venue_pages.py)."""

from __future__ import annotations

import json
from datetime import date
from html import escape
from pathlib import Path

from dipcast import config, venue_pages, water_pages
from dipcast.profile import share_tags

PLACES = config.RAW / "swim_places.json"
KIND = "place"   # water/index.json's sixth field
THIS = {"Tidal pool": "this pool", "Marine lake": "this lake", "Beach": "this beach"}
# Each tile's mark, from the venues' set.
MARKS = {"When": "When", "Lifeguards": "Kit", "Size": "Swimming", "Shared with": "Swimming", "Cost": "Booking"}


def read(path: Path = PLACES) -> list[dict]:
    try:
        return json.loads(Path(path).read_text())["places"]
    except (OSError, ValueError, KeyError):
        return []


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
    if p.get("care"):
        care.append(tile("Before you swim", escape(p["care"][0]), escape(p["care"][1]), key="Swimming", wide=True))
    care = "".join(care)
    facts = "".join(tile(n, escape(f), escape(s), key=MARKS.get(n, "Near")) for n, f, s in p["tiles"])
    rest = [tile("Water quality", "Not checked", "SwimSignal has no test or forecast for this place.", key="Water", wide=True)]
    for w in (near or {}).get("waters", [])[:1]:
        rest.append(tile("Nearest official bathing water", f'<a href="{water_pages.FOLDER}/{escape(w["id"], quote=True)}/">{escape(w["name"])}</a>',
                         f'{escape(w["said"][:1].upper() + w["said"][1:])}. Its results are not for {THIS.get(p["kind"], "this beach")}.', key="Near", wide=True))
    where = f' Postcode {escape(p["postcode"])}.' if p.get("postcode") else ""
    credit = (' Map position © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>.'
              if p["position"].startswith("osm:") else "")
    return "\n".join([
        f'<h1>{escape(p["name"])}</h1>',
        f'<p class="vt-sub">{escape(p["kind"])} · {escape(p["town"])}</p>',
        f'<p class="vt-acts"><a class="go" href="?view=map#at={p["lat"]:.4f},{p["lon"]:.4f}">See on map</a><a href="{url}">Source page</a></p>',
        venue_pages.figure(p),
        f'<div class="vt-grid">{care}</div>' if care else "",
        f'<div class="vt-grid">{facts}</div>',
        f'<div class="vt-grid">{"".join(rest)}</div>',
        f'<p class="vt-foot">From <a href="{url}">{escape(host)}</a>, read {_day(p["checked"])}. Not advice on whether to swim: '
        f'check the sea, the tide and the signs on the day.{where}{credit}</p>',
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
    """The hub's section (water/index.html), so that every one of these pages has a link."""
    if not places:
        return ""
    items = "".join(f'<li><a href="{water_pages.FOLDER}/{escape(p["id"])}/">{escape(p["name"])}</a> '
                    f'<span class="n">{escape(p["town"])}</span></li>' for p in sorted(places, key=lambda p: p["name"].casefold()))
    return f'<h2 id="places">Tidal pools and beaches SwimSignal does not check</h2><ul class="hub">{items}</ul>'
