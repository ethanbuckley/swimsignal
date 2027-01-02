"""discover/: one page for finding water and learning about it: a finder for places near the reader or near a town,
the guides, the Water Field Guide, and the maps and data pages. No level is written, so a copy kept for days says
nothing out of date. The finder reads discover/places.json, made at build time from files already in the build; the
reader's location stays in the browser. docs/DESIGN.md.

A link is written only if its page is in the build, so a switch that is off leaves no dead link. Written only with
DIPCAST_DISCOVER=1 (switches.toml); the header, the phone's bar and Home then link to it.
"""

from __future__ import annotations

import json
import shutil
from html import escape
from pathlib import Path

from dipcast import discover_collections, region_guide, swim_places, venue_pages, water_pages
from dipcast.local_advice import LOCAL_ADVICE

FOLDER = "discover"
# The three Field Guide drawings: (folder, cover, heading, one line).
FIELD = (("why-rivers-rise-after-rain", "rivers", "Why do rivers rise after rain?", "Change the rain and the ground."),
         ("what-is-a-storm-overflow", "overflows", "What is a storm overflow?", "Fill a town's sewer until it spills."),
         ("why-lakes-are-cold-below", "lakes", "Why is a lake cold below?", "Lower a thermometer through the year."))
# (address, heading, one line)
MORE = (("choose/", "Map with your own limits", "Set how much wind, wave and rain you want."),
        ("spots.html", "Every river and lake spot", "All of them by area, each with its own page."),
        ("beaches/", "Beaches", "Sea waters round the UK and Ireland. No pollution forecast."),
        ("river/", "Rivers", "Storm overflows along each river, and which spilled lately."),
        ("warm-up/", "When will my water warm up?", "The usual year at river and lake spots."),
        ("lake-temperatures.html", "Measured lake temperatures", "Past Environment Agency readings, May to September."),
        ("lakes.html", "Lakes from space", "How green the water looked from a satellite. Not a toxin test."),
        ("verification.html", "How accurate is the forecast?", "Checked against what happened."),
        ("research.html", "Research and data", "What we are testing, with the results."))

# The finder's kinds, in the order of its buttons: (key, button, one place's word).
TYPES = (("river", "Rivers", "River"), ("lake", "Lakes and lochs", "Lake"), ("falls", "Waterfalls and quarries", "Waterfall or quarry"),
         ("sea", "Beaches", "Beach"), ("pool", "Sea pools", "Sea pool"), ("venue", "Pools you book", "Paid venue"))
PLACE_TYPES = {"River": "river", "Lake": "lake", "Loch": "lake", "Tarn": "lake", "Reservoir": "lake", "Waterfall pool": "falls",
               "Quarry pool": "falls", "Tidal pool": "pool", "Marine lake": "pool", "Beach": "sea"}
# Towns the Ordnance Survey's list cannot give: it covers Great Britain only. The same as the wider search's
# (site/placesearch.js), which a test holds them to.
CITIES = [["Belfast", 54.60, -5.93], ["Derry", 55.00, -7.31], ["Dublin", 53.35, -6.26], ["Cork", 51.90, -8.47],
          ["Galway", 53.27, -9.06], ["Limerick", 52.66, -8.63], ["Waterford", 52.26, -7.11], ["Sligo", 54.27, -8.47]]
THUMB = 192   # a card's picture is 72 px square; this holds on a phone's denser screen
START = 4     # cards shown before the reader asks for any
# The four first cards: one river, one lake, one waterfall and one sea pool, picked for their photos, from England and
# Scotland. The rule in first_cards fills any place that is missing or now carries a warning.
PICKS = ("wharfe-burnsall", "semerwater", "swim-dog-falls", "swim-clevedon-marine-lake")
PICKED = "Here are a river, a lake, a waterfall and a sea pool to start with."
HERO = ("lake-district", "derwentwater")   # the page's opening photo: a guide's own, with its credit
# A guide card's line, after its count of waters, so no two cards say the same thing.
ABOUT = {"lake-district": "compared by boats, buses and toilets", "scotland": "and what each asks of a swimmer",
         "wales": "and which ones you book", "sea-pools": "and what the tide does to each"}
FORECAST = ("", "Daily sewage forecast", "Trial sewage forecast")   # a row's "forecast": none, daily, a labelled trial


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def _thumb(src: Path, out: Path) -> bool:
    from PIL import Image, ImageOps
    try:
        with Image.open(src) as im:
            out.parent.mkdir(parents=True, exist_ok=True)
            ImageOps.fit(im.convert("RGB"), (THUMB, THUMB)).save(out, "WEBP", quality=72)
        return True
    except OSError:
        return False


def access_note(p: dict) -> str:
    """What a free place's own record says about whether you may swim, where it does not say yes."""
    said = next((fig for name, fig, _ in p.get("tiles") or [] if name == "Access"), "")
    return {"Not confirmed": "Access not confirmed", "Ask first": "Ask before you swim", "Booked sessions": "Booked sessions only"}.get(said, "")


def finder_rows(site: Path, venues: list[dict] | None = None, places: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """Every place the finder can show, and the credit each picture needs. Reads what the build has written:
    data/spots.json (the forecast's places) and water/index.json (every other water with a page). A place with no
    page in the build is not listed."""
    venues = venue_pages.read() if venues is None else venues
    places = swim_places.read() if places is None else places
    rows, credits = [], []
    thumbs = site / FOLDER / "thumbs"

    def picture(ident: str, src: Path, name: str, photo: dict) -> str:
        if not photo or not _thumb(src, thumbs / f"{ident}.webp"):
            return ""
        url = photo.get("licence_url") or (photo.get("licence", "") if photo.get("licence", "").startswith("http") else "")
        credits.append({"name": name, **photo, "licence_url": url, "licence": region_guide.LICENCES.get(url if url.endswith("/") else url + "/", photo.get("licence", ""))})
        return f"{FOLDER}/thumbs/{ident}.webp"

    for s in _read(site / "data" / "spots.json").get("spots") or []:
        if not (site / "spot" / s["id"] / "index.html").exists():
            continue
        photos = (s.get("guide") or {}).get("photos") or []
        photo = next((p for p in photos if p.get("topic") == "overview"), photos[0] if photos else None)
        rated = region_guide.rating(s).get("class", "")
        note = "Read the local advice first" if s["id"] in LOCAL_ADVICE else "Water rated poor" if rated == "poor" else ""
        rows.append({"name": s["name"], "href": f"spot/{s['id']}/", "type": s.get("kind") if s.get("kind") in ("river", "lake") else "river",
                     "where": s.get("area") or "", "lat": s["lat"], "lon": s["lon"], "forecast": 0 if s.get("error") else 2 if s.get("trial") else 1, "note": note, "rating": rated,
                     "img": picture(s["id"], site / "guides" / "photos" / photo["file"], s["name"], photo) if photo else ""})
    have = {r["href"] for r in rows}
    held = {v["id"]: v for v in venues} | {p["id"]: p for p in places}
    for name, ident, country, lat, lon, kind, _ in _read(site / water_pages.FOLDER / "index.json").get("waters") or []:
        href = f"{water_pages.FOLDER}/{ident}/"
        if not (site / href / "index.html").exists() or href in have:
            continue
        p = held.get(ident) or {}
        type_ = "venue" if kind == "venue" else PLACE_TYPES.get(p.get("kind"), "sea") if kind == "place" else kind if kind in ("river", "lake", "sea") else "lake"
        rows.append({"name": name, "href": href, "type": type_, "where": p.get("town") or country, "lat": lat, "lon": lon, "forecast": 0,
                     "note": access_note(p) if kind == "place" else "", "rating": "",
                     "img": picture(ident, site / href / "photo.jpg", name, p.get("photo") or {})})
    return rows, credits


def first_cards(rows: list[dict]) -> list[dict]:
    """What is shown before the reader asks: places with a picture whose way in is not in doubt (an official bathing
    water rated good or excellent, or a venue), one of a kind or region at a time. Not a ranking."""
    fit = [r for r in rows if r["img"] and not r["note"] and (r["rating"] in ("good", "excellent") or r["type"] == "venue")]
    by = {r["href"].split("/")[1]: r for r in rows if r["img"] and not r["note"]}
    out = [by[i] for i in PICKS if i in by]
    seen = {(r["type"], r["where"]) for r in out}
    for again in (False, True):
        for r in sorted(fit, key=lambda r: (r["type"] == "venue", r["name"])):
            key = (r["type"], r["where"])
            if len(out) < START and r not in out and (again or (key not in seen and sum(o["type"] == r["type"] for o in out) < 2)):
                out.append(r)
                seen.add(key)
    return out


def card(r: dict) -> str:
    """One place in the finder. The script draws the same for the places it finds (card() there)."""
    word = next(w for k, _, w in TYPES if k == r["type"])
    pic = (f'<img src="../{escape(r["img"], quote=True)}" width="72" height="72" alt="" loading="lazy">' if r["img"]
           else f'<i class="dv-blank dv-{r["type"]}" aria-hidden="true"></i>')
    tags = f'<em class="dv-yes">{FORECAST[r["forecast"]]}</em>' if r["forecast"] else ""
    tags += f'<em class="dv-warn">{escape(r["note"])}</em>' if r["note"] else ""
    return (f'<li><a href="../{escape(r["href"], quote=True)}">{pic}<span><b>{escape(r["name"])}</b>'
            f'<small>{escape(" · ".join(x for x in (word, r["where"]) if x))}</small>{tags}</span></a></li>')


def finder(rows: list[dict]) -> str:
    if not rows:
        return ""
    have = {r["type"] for r in rows}
    chips = '<button type="button" data-t="" aria-pressed="true">All</button>' + "".join(
        f'<button type="button" data-t="{k}" aria-pressed="false">{escape(label)}</button>' for k, label, _ in TYPES if k in have)
    n, daily = len(rows), sum(bool(r["forecast"]) for r in rows)
    trial = sum(r["forecast"] == 2 for r in rows)
    first = first_cards(rows)
    start = PICKED if [r["href"].split("/")[1] for r in first] == list(PICKS) else "Here are a few to start with."
    of_which = f", {trial} of them as a trial in Scotland" if trial else ""
    return ('<section class="dv-find" aria-label="Find water near you">'
            '<div class="dv-ways"><button type="button" class="dv-go" id="dv-locate">Use my location</button>'
            '<form id="dv-town" autocomplete="off"><label class="dv-sr" for="dv-q">Town or village</label>'
            '<input id="dv-q" type="search" placeholder="Or type a town"><button type="submit">Find</button></form></div>'
            '<ul class="dv-towns" id="dv-towns" hidden></ul>'
            f'<div class="dv-types" role="group" aria-label="Kind of water">{chips}</div>'
            f'<p class="dv-said" id="dv-said" aria-live="polite">{n:,} places. {daily} have a daily sewage forecast{of_which}. {start}</p>'
            f'<ul class="dv-cards" id="dv-cards">{"".join(card(r) for r in first)}</ul>'
            '<p class="dv-credit">Miles are in a straight line. Your location stays in this browser. '
            'A place being listed does not mean it is safe or that you may swim there: read its page. <a href="credits.html">Photo credits</a></p>'
            '</section>')


CSS = """
  main.doc.dv { max-width:1040px; }
  @font-face { font-family:"Newsreader"; src:url("Newsreader.woff2") format("woff2"); font-weight:450; font-display:swap; }
  main.doc.dv h1, main.doc.dv h2 { font-family:"Newsreader", Georgia, serif; font-weight:450; letter-spacing:-.015em; }
  .dv h2 + p { color:var(--muted); }
  .dv [hidden] { display:none !important; }
  .dv-sr { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
  .dv-hero { position:relative; display:grid; align-items:end; min-height:340px; overflow:hidden; border-radius:var(--radius); isolation:isolate; color:#fff; }
  .dv-hero img { position:absolute; inset:0; z-index:-2; width:100%; height:100%; object-fit:cover; object-position:50% 70%; }
  .dv-hero::after { content:""; position:absolute; inset:0; z-index:-1; background:linear-gradient(rgba(7,31,40,.15), rgba(7,31,40,.78) 78%); }
  main.doc.dv .dv-hero h1 { margin:0; padding:0 22px 66px; color:#fff; font-size:clamp(2.125rem, 5vw, 3.5rem); line-height:1; }
  .dv-find { position:relative; margin:-48px 12px 0; padding:14px; background:var(--bg); border-radius:var(--radius); box-shadow:0 6px 24px rgba(7,31,40,.14); }
  .dv-ways { display:flex; flex-wrap:wrap; gap:10px; margin:0; }
  .dv-ways form { display:flex; flex:1 1 260px; gap:8px; max-width:420px; margin:0; }
  .dv-ways input { -webkit-appearance:none; appearance:none; flex:1; min-width:0; min-height:48px; padding:0 14px; font:inherit; color:var(--ink); background:var(--card); border:1px solid var(--line); border-radius:var(--radius); }
  .dv-ways button, .dv-types button, .dv-towns button { min-height:48px; padding:0 18px; font:600 var(--fs-note)/1.2 var(--font-text); color:var(--link); background:var(--card); border:1px solid var(--line); border-radius:var(--radius); cursor:pointer; }
  .dv-ways .dv-go { background:var(--brand); border-color:var(--brand); color:#fff; }
  main.doc .dv-towns { list-style:none; display:flex; flex-wrap:wrap; gap:8px; padding:0; margin:10px 0 0; }
  .dv-towns li { margin:0; }
  .dv-types { display:flex; flex-wrap:wrap; gap:8px; margin:12px 0 0; }
  .dv-types button { min-height:44px; padding:0 14px; color:var(--ink); }
  .dv-types button[aria-pressed=true] { background:var(--brand-tint); border-color:var(--brand); color:var(--brand-deep); }
  .dv-said { margin:14px 0 0; font-size:var(--fs-note); color:var(--muted); }
  main.doc .dv-cards { list-style:none; padding:0; margin:10px 0 0; display:grid; grid-template-columns:repeat(auto-fill, minmax(min(100%, 320px), 1fr)); gap:10px; }
  main.doc .dv-cards li { margin:0; }
  .dv-cards a { display:grid; grid-template-columns:72px minmax(0, 1fr); gap:12px; align-items:start; height:100%; padding:10px; background:var(--card); border-radius:var(--radius); color:var(--ink); text-decoration:none; }
  .dv-cards a:hover b { text-decoration:underline; }
  .dv-cards img, .dv-blank { width:72px; height:72px; border-radius:8px; object-fit:cover; }
  .dv-blank { display:block; background:var(--brand-tint) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%230b6e78' stroke-width='1.5' stroke-linecap='round'%3E%3Cpath d='M3 10c2-2 4-2 6 0s4 2 6 0 4-2 6 0M3 15c2-2 4-2 6 0s4 2 6 0 4-2 6 0'/%3E%3C/svg%3E") center/36px no-repeat; }
  .dv-cards b { display:block; line-height:1.25; color:var(--link); }
  .dv-cards small { display:block; font-size:var(--fs-meta); color:var(--muted); line-height:1.4; margin-top:2px; }
  .dv-cards em { display:inline-block; margin:4px 8px 0 0; font-style:normal; font-size:var(--fs-meta); font-weight:600; line-height:1.3; }
  .dv-yes { color:var(--brand-deep); } .dv-warn { color:#855817; }
  .dv-guides { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:16px; margin:16px 0 0; }
  .dv-guide:first-child:nth-last-child(odd) { grid-column:1 / -1; }
  .dv-guide { position:relative; display:grid; align-items:end; min-height:240px; overflow:hidden; border-radius:var(--radius); isolation:isolate; color:#fff; text-decoration:none; }
  .dv-guide img { position:absolute; inset:0; z-index:-2; width:100%; height:100%; object-fit:cover; }
  .dv-guide::after { content:""; position:absolute; inset:0; z-index:-1; background:linear-gradient(rgba(7,31,40,0) 35%, rgba(7,31,40,.86)); }
  .dv-guide span { display:block; padding:16px; }
  main.doc .dv-more { list-style:none; display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap:10px; padding:0; margin:12px 0 0; }
  main.doc .dv-more li { margin:0; } .dv-guide small { display:block; font-size:var(--fs-note); line-height:1.35; }
  .dv-guide b { display:block; font-family:"Newsreader", Georgia, serif; font-weight:450; font-size:1.5rem; line-height:1.1; margin-bottom:6px; }
  .dv-credit { font-size:var(--fs-meta); color:var(--muted); margin:8px 0 0; }
  .dv-field { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:16px; margin:16px 0 0; }
  .dv-field a { color:inherit; text-decoration:none; }
  .dv-field img { display:block; width:100%; height:auto; border-radius:var(--radius); margin-bottom:8px; }
  .dv-field b { display:block; color:var(--link); line-height:1.25; }
  .dv-field small, .dv-list small { display:block; font-size:var(--fs-note); color:var(--muted); line-height:1.4; margin-top:2px; }
  @media (max-width:619px) { .dv-field { grid-template-columns:1fr; gap:12px; }
    .dv-field a { display:grid; grid-template-columns:112px minmax(0, 1fr); gap:12px; align-items:center; } .dv-field img { margin:0; }
    .dv-guides { grid-template-columns:1fr; gap:10px; } .dv-guide { min-height:150px; } .dv-guide span { padding:12px 14px; } .dv-guide b { margin:0; }
    .dv-hero { min-height:190px; } main.doc.dv .dv-hero h1 { padding:0 16px 60px; } .dv-find { margin:-48px 0 0; padding:12px; }
    .dv-types button { padding:0 12px; } }
  main.doc .dv-list { list-style:none; padding:0; margin:12px 0 0; display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 420px), 1fr)); column-gap:24px; }
  main.doc .dv-list li { margin:0; border-top:1px solid var(--line); }
  .dv-list a { display:block; min-height:56px; padding:12px 0; text-decoration:none; font-weight:600; }
  .dv-list small { font-weight:400; }
"""


def guide_cards(site: Path, guides: list[tuple[str, str]], source: Path = region_guide.SOURCE) -> list[dict]:
    """What a card needs of each region guide the build wrote: its opening photo, credit and count of waters. The Lake
    District first, the sea pools last."""
    cards = []
    for slug, title in sorted(guides, key=lambda g: (g[0] != "lake-district", g[0] == "sea-pools", g[1])):
        g = region_guide.read(slug, source)
        photo = next((l for l in g["lake"] if l["id"] == g["hero"]), g["lake"][0])["photo"]
        stem = photo["file"].rsplit(".", 1)[0]
        if (site / "guide" / slug / f"{stem}.webp").exists():
            cards.append({"slug": slug, "title": title, "img": f"guide/{slug}/{stem}.webp",
                          "small": f"guide/{slug}/{stem}-sm.webp", "photo": photo, "credit": region_guide._credit(photo),
                          "line": f"{len(g['lake'])} {g['word'][1 if len(g['lake']) > 1 else 0]}, {ABOUT.get(slug, 'with where to get in')}"})
    return cards


def guide_card(c: dict) -> str:
    srcset = f' srcset="../{c["small"]} 720w, ../{c["img"]} 1600w" sizes="(max-width: 900px) 100vw, 500px"' if c.get("img") else ""
    return (f'<a class="dv-guide" href="../guide/{c["slug"]}/"><img src="../{c["small"]}"{srcset} alt="{escape(c["photo"]["caption"], quote=True)}" loading="lazy">'
            f'<span><b>{escape(c["title"])}</b><small>{escape(c["line"])}</small></span></a>')


def _there(site: Path, address: str) -> bool:
    return (site / address / "index.html" if address.endswith("/") else site / address).exists()


def hero(site: Path, source: Path = region_guide.SOURCE) -> tuple[str, str] | None:
    """The opening photo as a tag, and its credit: None where the build has not written that guide's picture."""
    slug, lake = HERO
    if not (site / "guide" / slug / f"{lake}.webp").exists():
        return None
    p = next(l for l in region_guide.read(slug, source)["lake"] if l["id"] == lake)["photo"]
    base = f"../guide/{slug}/{lake}"
    return (f'<img src="{base}-sm.webp" srcset="{base}-sm.webp 720w, {base}.webp 1280w" sizes="(max-width: 1040px) 100vw, 1008px" '
            f'alt="{escape(p["caption"], quote=True)}" fetchpriority="high">', region_guide._credit(p))


def body(site: Path, cards: list[dict], rows: list[dict] | None = None) -> str:
    """The page's <main>. Addresses are relative to discover/. Guides are the region guides; the lists made from the
    places' records (discover_collections.SLUGS) come after them, and smaller."""
    head = "<h1>Find somewhere to swim</h1>"
    shot = hero(site)
    out = [f'<div class="dv-hero">{shot[0]}{head}</div>' if shot else head, finder(rows or [])]
    guides = [c for c in cards if c["slug"] not in discover_collections.SLUGS]
    lists = [c for c in cards if c["slug"] in discover_collections.SLUGS]
    if guides:
        out.append('<h2>Guides</h2><p>Where to get in, what to watch for, and who says so.</p><div class="dv-guides">')
        out += [guide_card(c) for c in guides]
        out.append('</div>')
    if lists:
        out.append('<h2>Lists</h2><ul class="dv-cards dv-more">' + "".join(
            f'<li><a href="../guide/{c["slug"]}/"><img src="../{escape(c["small"], quote=True)}" width="72" height="72" alt="" loading="lazy">'
            f'<span><b>{escape(c["title"])}</b><small>{escape(c["line"])}</small></span></a></li>' for c in lists) + '</ul>')
    credited = ([("Opening photo", shot[1])] if shot else []) + [(c["title"], c["credit"]) for c in cards]
    if credited:
        out.append('<details class="dv-credit"><summary>Photo credits</summary><p>'
                   + "<br>".join(f'{escape(t)}: {c}' for t, c in credited) + '</p></details>')
    field = [f for f in FIELD if _there(site, f"field-guide/{f[0]}/")]
    if field:
        out.append('<h2>How the water works</h2><p>The Water Field Guide: drawings you can change. Simple models, not forecasts.</p><div class="dv-field">')
        out += [f'<a href="../field-guide/{s}/"><img src="../field-guide/covers/{cover}.webp" width="800" height="600" alt="" loading="lazy">'
                f'<span><b>{escape(h)}</b><small>{escape(t)}</small></span></a>' for s, cover, h, t in field]
        out.append('</div>')
    items = [f'<li><a href="../{a}">{escape(h)}<small>{escape(t)}</small></a></li>' for a, h, t in MORE if _there(site, a)]
    if items:
        out.append(f'<h2>Maps, data and accuracy</h2><ul class="dv-list">{"".join(items)}</ul>')
    return "\n".join(x for x in out if x)


SCRIPT = """<script>
(() => {
  const box = document.getElementById('dv-cards'); if (!box) return;
  const said = document.getElementById('dv-said'), towns = document.getElementById('dv-towns'), q = document.getElementById('dv-q');
  const WORDS = __WORDS__, FORECAST = __FORECAST__, start = { cards: box.innerHTML, said: said.textContent };
  let rows, names, here = null, place = '', type = '';
  // A town's name as typed: no accents, stops or hyphens, and without a leading article, so "Bala" finds "Y Bala".
  const norm = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase().replace(/['’.]/g, '').replace(/[-\\s]+/g, ' ').trim().replace(/^(y|yr|the) /, '');
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
  const json = u => fetch(u).then(r => { if (!r.ok) throw new Error(u); return r.json(); });
  const load = () => rows || (rows = json('places.json').then(d => d.places).catch(e => { rows = null; throw e; }));
  const miles = (a, b) => { const r = Math.PI / 180, x = (b.lat - a.lat) * r, y = (b.lon - a.lon) * r;
    return 7918 * Math.asin(Math.sqrt(Math.sin(x / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(y / 2) ** 2)); };
  const far = m => m < 1 ? 'under a mile' : Math.round(m) === 1 ? '1 mile' : Math.round(m) + ' miles';
  function card(p, m) {
    const li = el('li'), a = el('a'), s = el('span'); a.href = '../' + p.href;
    if (p.img) { const i = el('img'); i.src = '../' + p.img; i.width = i.height = 72; i.alt = ''; i.loading = 'lazy'; a.append(i); }
    else { const i = el('i', '', 'dv-blank'); i.setAttribute('aria-hidden', 'true'); a.append(i); }
    s.append(el('b', p.name), el('small', [m === null ? '' : far(m), WORDS[p.type], p.where].filter(Boolean).join(' · ')));
    if (p.forecast) s.append(el('em', FORECAST[p.forecast], 'dv-yes'));
    if (p.note) s.append(el('em', p.note, 'dv-warn'));
    a.append(s); li.append(a); return li;
  }
  async function draw() {
    if (!here && !type) { box.innerHTML = start.cards; said.textContent = start.said; return; }
    let all; try { all = await load(); } catch (e) { said.textContent = 'The list of places did not load. Check your connection and try again.'; return; }
    const of = all.filter(p => !type || p.type === type);
    const list = here ? of.map(p => [p, miles(here, p)]).sort((a, b) => a[1] - b[1]).slice(0, 12)
      : of.filter(p => p.img).concat(of.filter(p => !p.img)).slice(0, 12).map(p => [p, null]);
    box.replaceChildren(...list.map(([p, m]) => card(p, m)));
    said.textContent = here ? 'Nearest to ' + place + '.' + (list[0] && list[0][1] > 40 ? ' The closest is ' + far(list[0][1]) + ' away.' : '')
      : of.length.toLocaleString('en-GB') + ' places of this kind. Use your location or type a town to see the nearest.';
  }
  document.querySelector('.dv-types').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return; type = b.dataset.t;
    for (const x of b.parentNode.children) x.setAttribute('aria-pressed', String(x === b)); draw();
  });
  document.getElementById('dv-locate').addEventListener('click', () => {
    towns.hidden = true;
    if (!navigator.geolocation) { said.textContent = 'This browser cannot give a location. Type a town instead.'; return; }
    said.textContent = 'Finding you…';
    navigator.geolocation.getCurrentPosition(p => { here = { lat: p.coords.latitude, lon: p.coords.longitude }; place = 'you'; draw(); },
      () => { said.textContent = 'Your location is not available. Type a town instead.'; }, { maximumAge: 600000, timeout: 10000 });
  });
  const pick = t => { here = { lat: t[1], lon: t[2] }; place = t[0]; towns.hidden = true; draw(); };
  const gazetteer = () => names || (names = Promise.all(['../data/places.json', '../data/places_scotland.json'].map(json))
    .then(d => __CITIES__.concat(d.flatMap(x => x.places))).catch(e => { names = null; throw e; }));
  q.addEventListener('focus', () => { gazetteer().catch(() => {}); load().catch(() => {}); }, { once: true });
  document.getElementById('dv-town').addEventListener('submit', async e => {
    e.preventDefault(); const want = norm(q.value); towns.hidden = true; if (!want) { here = null; draw(); return; }
    let all, list; try { [all, list] = await Promise.all([gazetteer(), load()]); } catch (x) { said.textContent = 'The list of towns did not load. Try again.'; return; }
    let got = all.filter(t => norm(t[0]) === want);
    if (!got.length) got = all.filter(t => norm(t[0]).startsWith(want + ' '));   // "Bowness" before "Bownessie"
    if (!got.length) got = all.filter(t => norm(t[0]).startsWith(want));
    got = got.filter((t, i) => !got.slice(0, i).some(u => miles({ lat: t[1], lon: t[2] }, { lat: u[1], lon: u[2] }) < 3)).slice(0, 6);
    // A hamlet or an Irish town the list lacks, or has only far away (Kilkenny): the town a listed place is in.
    const in_ = list.find(p => p.where && !/^(england|scotland|wales|ireland|northern ireland|republic of ireland)$/i.test(p.where) && norm(p.where.split(',')[0]).replace(/ city$/, '') === want);
    if (in_ && got.every(t => miles({ lat: t[1], lon: t[2] }, in_) > 30)) got = got.slice(0, 5).concat([[in_.where.split(',')[0], in_.lat, in_.lon]]);
    if (!got.length) { said.textContent = 'No town found by that name. Try a nearby town.'; return; }
    if (got.length === 1) { pick(got[0]); return; }
    towns.replaceChildren(...got.map(t => { const at = { lat: t[1], lon: t[2] }, near = list.reduce((a, b) => miles(at, b) < miles(at, a) ? b : a);
      const li = el('li'), b = el('button', t[0] + ' (near ' + near.name + ')'); b.type = 'button'; b.addEventListener('click', () => pick(t)); li.append(b); return li; }));
    towns.hidden = false; said.textContent = 'Which ' + got[0][0] + '?';
  });
})();
</script>""".replace("__WORDS__", json.dumps({k: w for k, _, w in TYPES})).replace("__FORECAST__", json.dumps(FORECAST)).replace("__CITIES__", json.dumps(CITIES))


def credits_page(credits: list[dict], foot: str = "") -> str:
    items = "".join(f'<li>{escape(c["name"])}: <a href="{escape(c.get("source") or "", quote=True)}">{escape(c.get("credit") or "")}</a>, '
                    + (f'<a href="{escape(c["licence_url"], quote=True)}">{escape(c["licence"])}</a>' if c.get("licence_url") else escape(c.get("licence") or ""))
                    + ". Cropped and resized.</li>" for c in credits)
    return ('<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex"><title>Photo credits · SwimSignal</title><link rel="stylesheet" href="../page.css"></head>'
            f'<body><main class="doc"><h1>Photo credits</h1><p><a href="./">Back to Discover</a></p><ul>{items}</ul></main>{foot}</body></html>\n')


def write_finder(site: Path, rows: list[dict], credits: list[dict], source: Path = region_guide.SOURCE) -> None:
    """discover/places.json, the credits page and the heading font."""
    out = site / FOLDER
    out.mkdir(parents=True, exist_ok=True)
    keep = ("name", "href", "type", "where", "lat", "lon", "forecast", "note", "img")
    (out / "places.json").write_text(json.dumps({"places": [{k: r[k] for k in keep} for r in rows]}, ensure_ascii=False, separators=(",", ":")))
    (out / "credits.html").write_text(credits_page(credits))
    font = source / "lake-district" / "Newsreader.woff2"
    if font.exists():
        shutil.copyfile(font, out / "Newsreader.woff2")
