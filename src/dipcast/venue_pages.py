"""A page for each paid open-water swimming venue, water/venue-<name>/ (Ethan, 23 December 2026: "Yes, lakes and
quarries"). data/raw/venues.json holds what each venue's own site said, with the day it was read. No level, no
forecast, no water result: SwimSignal does not test or forecast these lakes. Prices are left out: they change."""

from __future__ import annotations

import json
from datetime import date
from html import escape
from pathlib import Path

from dipcast import config, water_pages
from dipcast.profile import share_tags

VENUES = config.RAW / "venues.json"
KIND = "venue"   # water/index.json's sixth field


def read(path: Path = VENUES) -> list[dict]:
    try:
        return json.loads(Path(path).read_text())["venues"]
    except (OSError, ValueError, KeyError):
        return []


def rows(venues: list[dict]) -> list[list]:
    """water/index.json's rows: [name, id, country, lat, lon, "venue", 0]."""
    return [[v["name"], v["id"], v["country"], v["lat"], v["lon"], KIND, 0] for v in venues]


# The tiles' marks, drawn as the app's are: 24 px boxes, stroked in the text's colour. The key is the tile's name.
ICONS = {
    "When": '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M8 3v4m8-4v4"/>',
    "Booking": '<path d="M4 8a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-4z"/>',
    "Swimming": '<circle cx="16" cy="7" r="2"/><path d="m5 12 5-3 4 4M3 17c2-2 4-2 6 0s4 2 6 0 4-2 6 0"/>',
    "Age": '<circle cx="12" cy="8" r="3.5"/><path d="M5 20c1-4 4-6 7-6s6 2 7 6"/>',
    "Children": '<circle cx="12" cy="8" r="3.5"/><path d="M5 20c1-4 4-6 7-6s6 2 7 6"/>',
    "Kit": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.5"/>',
    "Near": '<path d="M12 21s-6-5.5-6-11a6 6 0 0 1 12 0c0 5.5-6 11-6 11z"/><circle cx="12" cy="10" r="2"/>',
    "Water": '<path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z"/>',
}
# The swimmer pages' tile (water.html's section.wt) without a sheet: a name, a figure, one line.
STYLE = """<style>
  .vt-sub { margin:0 0 16px; color:var(--muted); }
  .vt-acts { display:flex; flex-wrap:wrap; gap:8px; margin:0 0 20px; }
  .vt-acts a { display:inline-flex; align-items:center; justify-content:center; min-height:48px; padding:0 22px; border-radius:999px;
    border:1.5px solid var(--brand); font-weight:600; text-decoration:none; color:var(--link); }
  .vt-acts a { flex:1 1 130px; max-width:240px; padding:0 14px; white-space:nowrap; }
  .vt-acts a.go { flex-grow:1.6; background:var(--brand); color:var(--on-fill); }
  .vt-grid { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:12px; margin:0 0 16px; max-width:720px; }
  .vt { display:flex; flex-direction:column; gap:4px; min-width:0; padding:14px 16px 16px; background:var(--card);
    border:1px solid var(--line); border-radius:18px; }
  .vt.wide, .vt:nth-child(odd):last-child { grid-column:1 / -1; }
  .vt-name { display:flex; align-items:center; gap:6px; margin:0 0 2px; font-size:var(--fs-note); color:var(--muted); }
  .vt-name svg { width:18px; height:18px; flex:none; color:var(--brand); }
  .vt-fig { margin:0; font-size:1.375rem; font-weight:700; letter-spacing:-.015em; line-height:1.2; }
  .vt-say { margin:0; font-size:var(--fs-note); line-height:1.4; color:var(--muted); }
  .vt-fig a { color:var(--link); }
  .vt-foot { font-size:var(--fs-meta); color:var(--muted); max-width:720px; }
  .vt-photo { margin:0 0 16px; max-width:720px; }
  .vt-photo img { display:block; width:100%; height:auto; max-height:360px; object-fit:cover; border-radius:18px; }
  .vt-photo figcaption { margin-top:6px; font-size:var(--fs-meta); color:var(--muted); }
  .vt-photo a { color:inherit; }
</style>"""

PHOTOS = Path(__file__).resolve().parents[2] / "guides" / "place-photos"   # one picture a venue or free place may carry, with its credit


def _tile(name: str, figure: str, say: str, key: str = "", wide: bool = False) -> str:
    """figure and say are HTML already escaped."""
    icon = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{ICONS[key or name]}</svg>')
    return (f'<div class="vt{" wide" if wide else ""}"><p class="vt-name">{icon}{escape(name)}</p>'
            f'<p class="vt-fig">{figure}</p>' + (f'<p class="vt-say">{say}</p>' if say else "") + '</div>')


def figure(v: dict) -> str:
    """The place's photo with the credit its licence asks for, or nothing. The build copies the file beside the page."""
    p = v.get("photo")
    if not p:
        return ""
    taken = f', {p["taken"][:4]}' if p.get("taken", "")[:4].isdigit() else ""
    return (f'<figure class="vt-photo"><img src="{water_pages.FOLDER}/{escape(v["id"], quote=True)}/photo.jpg" '
            f'width="{int(p["w"])}" height="{int(p["h"])}" alt="{escape(v["name"], quote=True)}">'
            f'<figcaption>Photo: <a href="{escape(p["source"], quote=True)}">{escape(p["credit"])}</a>{taken}, '
            f'<a href="{escape(p["licence_url"], quote=True)}">{escape(p["licence"])}</a>. Resized.</figcaption></figure>')


def body(v: dict, near: dict | None) -> str:
    d = date.fromisoformat(v["checked"])
    day = f"{d.day} {d:%B %Y}"
    host = v["url"].split("/")[2].removeprefix("www.")
    url = escape(v["url"], quote=True)
    on_map = f'<a href="?view=map#at={v["lat"]:.4f},{v["lon"]:.4f}">See on map</a>'
    # Facts first, in pairs; then what SwimSignal does not know, and the nearest water it does forecast.
    facts = "".join(_tile(n, escape(f), escape(s)) for n, f, s in v["tiles"])
    rest = [_tile("Water quality", "Not checked", "SwimSignal has no forecast or test here. Ask the venue, and follow its signs.",
                  key="Water", wide=True)]
    for p in (near or {}).get("spots", [])[:1]:
        rest.append(_tile("Nearest forecast", f'<a href="spot/{escape(p["id"], quote=True)}/">{escape(p["name"])}</a>',
                          escape(p["said"]), key="Near", wide=True))
    where = f' Postcode {escape(v["postcode"])}.' if v.get("postcode") else ""
    return "\n".join([
        f'<h1>{escape(v["name"])}</h1>',
        f'<p class="vt-sub">Paid swimming venue · {escape(v["town"])}</p>',
        f'<p class="vt-acts"><a class="go" href="{url}">Book or check times</a>{on_map}</p>',
        figure(v),
        f'<div class="vt-grid">{facts}</div>',
        f'<div class="vt-grid">{"".join(rest)}</div>',
        f'<p class="vt-foot">From <a href="{url}">{escape(host)}</a>, read {day}. Check there before you travel.{where}</p>',
    ])


def page(v: dict, mark: str, root: str = "", template: str | None = None, near: dict | None = None) -> str:
    path = f'{water_pages.FOLDER}/{v["id"]}/'
    url = f"{root}{path}"
    title = f'{v["name"]}: swimming venue in {v["town"]}'
    desc = f'{v["name"]}, a paid open-water swimming venue: what to know before you go. No SwimSignal forecast or water test.'
    slots = {"title": escape(title), "mark": mark, "description": escape(desc), "head": STYLE, "script": "",
             "body": body(v, near),
             "canonical": f'<link rel="canonical" href="{escape(url)}">' if root else "",
             "share": share_tags(f"{title} · SwimSignal", desc, url, root) if root else ""}
    html = template if template is not None else water_pages.TEMPLATE.read_text()
    return water_pages.SLOT.sub(lambda m: slots[m.group(1)], html)


def index_html(venues: list[dict]) -> str:
    """The hub's section (water/index.html), so that every venue page has a link."""
    if not venues:
        return ""
    items = "".join(f'<li><a href="{water_pages.FOLDER}/{escape(v["id"])}/">{escape(v["name"])}</a> '
                    f'<span class="n">{escape(v["town"])}</span></li>' for v in sorted(venues, key=lambda v: v["name"].casefold()))
    return f'<h2 id="venues">Paid swimming venues</h2><ul class="hub">{items}</ul>'
