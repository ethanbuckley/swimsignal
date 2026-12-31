"""beaches/: every sea bathing water with a page, by country and stretch of coast (docs/DESIGN.md, "A page for beaches").

Home's Beaches button opened Plan a swim with nothing on it until a place was typed. This page answers at once: a box
that finds a beach by name or coast, "Near me", and each country's coasts as folds. The HTML holds names, links and
pictures only. The page's script reads water/index.json for where each beach is and its highest wave today and
tomorrow, by date, so a copy kept overnight never shows yesterday's figure as today's. Beaches are listed A to Z, or
nearest first once a reader gives their location. They are never put in order of waves, and nothing here says which is
better.
"""

from __future__ import annotations

import re
from html import escape

from dipcast import beach_pictures
from dipcast.water_pages import FOLDER as WATER, INDEX_KINDS, NATIONS, path, share_tags, waters

FOLDER = "beaches"
TITLE = "Beaches in the UK and Ireland: waves, wind and tide"
ORDER = ("england", "wales", "scotland", "northern_ireland", "ireland")

# An English or Welsh water's id opens with its statistical area. Clockwise round each coast.
AREAS = {
    "england": (("Northumberland", ("ukc21",)), ("Tyne and Wear", ("ukc22", "ukc23")), ("Durham and Teesside", ("ukc11", "ukc12", "ukc14")),
                ("Yorkshire", ("uke12", "uke22")), ("Lincolnshire", ("uke13", "ukf31")), ("Norfolk", ("ukh13",)), ("Suffolk", ("ukh14",)),
                ("Essex", ("ukh31", "ukh33")), ("Kent", ("ukj42",)), ("Sussex", ("ukj21", "ukj22", "ukj24")), ("Hampshire", ("ukj31", "ukj33")),
                ("Isle of Wight", ("ukj34",)), ("Dorset", ("ukk21", "ukk22")), ("Devon", ("ukk41", "ukk42", "ukk43")), ("Cornwall", ("ukk30", "ukk31")),
                ("Somerset", ("ukk12", "ukk23")), ("Merseyside", ("ukd53", "ukd54", "ukd74")), ("Lancashire", ("ukd42", "ukd43")), ("Cumbria", ("ukd11",))),
    "wales": (("Anglesey", ("ukl11",)), ("Gwynedd", ("ukl12",)), ("Conwy and Denbighshire", ("ukl13",)), ("Ceredigion", ()), ("Pembrokeshire", ("ukl14",)), ("Carmarthenshire", ()),
              ("Swansea and Gower", ("ukl18",)), ("Neath Port Talbot and Bridgend", ("ukl17",)), ("Vale of Glamorgan", ("ukl22",))),
}
SCOTLAND = ("Borders, East Lothian and Edinburgh", "Fife", "Dundee and Angus", "Aberdeen and Aberdeenshire", "Moray and the Highlands",
            "Argyll, Ayrshire and the Clyde", "Dumfries and Galloway")
NORTHERN_IRELAND = ("County Antrim and the north coast", "County Down")
IRELAND = ("Louth", "Meath", "Dublin", "Wicklow", "Wexford", "Waterford", "Cork", "Kerry", "Limerick", "Clare", "Galway", "Mayo", "Sligo", "Leitrim", "Donegal")
OTHER = "Elsewhere"


def coast(nation: str, site: dict, at: tuple[float, float] | None) -> str:
    """The stretch of coast a beach is listed under. Scotland and Northern Ireland publish none, so theirs is by position."""
    if at and str(site["id"]).startswith("ukl14"):   # one area for three counties
        return "Ceredigion" if at[0] > 52.115 else "Carmarthenshire" if at[1] > -4.65 else "Pembrokeshire"
    if nation in AREAS:
        return next((name for name, ids in AREAS[nation] if str(site["id"]).startswith(ids or "-")), OTHER)
    if nation == "ireland":
        return site["county"] if site.get("county") in IRELAND else OTHER
    if at is None:
        return OTHER
    lat, lon = at
    if nation == "northern_ireland":
        return NORTHERN_IRELAND[lat < 54.7]
    if lon < -4.4 and lat < 56.9:
        return "Argyll, Ayrshire and the Clyde"
    if lat < 55.1:
        return "Dumfries and Galloway"
    if lat < 56.4:
        return "Fife" if lat > 56.1 or (lat > 56.03 and lon < -3) else "Borders, East Lothian and Edinburgh"
    if lat < 56.9:
        return "Dundee and Angus"
    return "Aberdeen and Aberdeenshire" if lon > -2.7 else "Moray and the Highlands"


def slug(area: str) -> str:
    """The part of the page a stretch of coast is, as Home's search links it (preview/model.js, COASTS)."""
    return re.sub(r"[^a-z]+", "-", area.lower()).strip("-")


def order(nation: str) -> tuple[str, ...]:
    return (*(name for name, _ in AREAS[nation]), OTHER) if nation in AREAS else (
        *{"scotland": SCOTLAND, "northern_ireland": NORTHERN_IRELAND, "ireland": IRELAND}[nation], OTHER)


def _row(site: dict) -> str:
    i, name = escape(str(site["id"]), quote=True), escape(str(site["name"]))
    p = beach_pictures.of(site["id"])
    pic = (f'<img src="{beach_pictures.FOLDER}/{i}.webp" alt="" width="900" height="640" loading="lazy" decoding="async">'
           f'<i style="left:{p["at"][0] / beach_pictures.W:.1%};top:{p["at"][1] / beach_pictures.H:.1%}"></i>' if p else "")
    return f'<li data-id="{i}"><a href="{path(site)}"><span class="be-pic">{pic}</span><span class="be-text"><b>{name}</b><span class="be-w"></span></span></a></li>'


def page(directories: dict, written: set[str], points: dict, mark: str, root: str) -> str:
    """beaches/index.html. points: {id: (lat, lon) or None}. written: the ids whose pages were written."""
    by: dict[str, dict[str, list[dict]]] = {}
    for nation, site, _ in waters(directories):
        if site["id"] in written and INDEX_KINDS.get(str(site.get("kind") or "")) == "sea":
            by.setdefault(nation, {}).setdefault(coast(nation, site, points.get(site["id"])), []).append(site)
    n = sum(len(rows) for areas in by.values() for rows in areas.values())
    said = [(k, NATIONS[k]["place"].removeprefix("the "), sum(map(len, by[k].values()))) for k in ORDER if by.get(k)]
    chips = "".join(f'<li><a href="{FOLDER}/#{k.replace("_", "-")}">{escape(name)} <span>{m}</span></a></li>' for k, name, m in said)
    parts = []
    for k, name, m in said:
        folds = "".join(
            f'<details class="be-coast" id="{slug(area)}"><summary><b>{escape(area)}</b> <span>{len(by[k][area])}</span></summary><ul class="be-list">'
            + "".join(_row(s) for s in sorted(by[k][area], key=lambda s: str(s["name"]).casefold())) + "</ul></details>"
            for area in order(k) if by[k].get(area))
        parts.append(f'<section class="be-land" aria-labelledby="{k.replace("_", "-")}"><h2 id="{k.replace("_", "-")}">{escape(name)}</h2>{folds}</section>')
    title, url = f"{TITLE} · SwimSignal", f"{root}{FOLDER}/"
    desc = f"{n} beaches in England, Wales, Scotland, Northern Ireland and Ireland, with waves, wind and weather by the hour. No pollution forecast."
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="../"><title>{escape(title)}</title><meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{escape(url)}">
{share_tags(title, desc, url, root)}<meta name="theme-color" content="#edf4f3"><link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="page.css"><link rel="preload" href="fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>
{STYLE}</head>
<body><header class="top"><a class="brand" href="./">{mark}SwimSignal</a></header>
<main class="doc wide be">
<h1>Beaches</h1>
<p class="lead">{n} beaches and sea bathing waters in the UK and Ireland. Most have waves and wind by the hour, a satellite view and six days of weather. SwimSignal makes no pollution forecast for them.</p>
<div class="be-tools" hidden><label class="be-find"><span class="be-sr">Find a beach by name or coast</span>
<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/></svg><input id="be-q" type="search" placeholder="Beach or coast, such as Cornwall" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="search"></label>
<button type="button" id="be-near">Near me</button><a class="be-map" href="?view=map">Map</a></div>
<p class="be-said" role="status"></p>
<section id="be-got" aria-labelledby="be-got-h" hidden><h2 id="be-got-h"></h2><ul class="be-list"></ul></section>
<div id="be-all"><nav aria-label="Countries"><ul class="be-chips">{chips}</ul></nav>
{"".join(parts)}</div>
<p class="meta be-note">The wave height is a forecast for open water off the beach, at its highest between 07:00 and 19:00. It is not advice on whether to swim. Read the signs and look at the sea. Generated using E.U. Copernicus Marine Service Information; <a href="https://doi.org/10.48670/moi-00055">doi.org/10.48670/moi-00055</a>. Pictures: contains modified Copernicus Sentinel data. The ring marks the beach. They show the place, not today's sea.</p>
<p class="meta">Lakes and rivers with official records are in <a href="{WATER}/">every bathing water</a>.</p>
</main>
<footer class="site-foot"><div class="rule"><p>Not a water test: check the official page and the signs at the water before you swim.</p>
<p><a href="about.html">About SwimSignal</a> · <a href="terms.html#data">Data credits</a> · <a href="privacy.html">Privacy</a></p></div></footer>
{SCRIPT}</body></html>
"""


STYLE = """<style>
  /* Pictures and ink. No colour or order here says which beach is better (docs/DESIGN.md, "A page for beaches"). */
  .be-sr { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
  .be [hidden] { display:none !important; }
  main.doc.wide.be > .lead { max-width:720px; }
  .be-tools { display:flex; align-items:center; flex-wrap:wrap; gap:8px; margin:16px 0 0; max-width:720px; }
  .be-find { position:relative; flex:1 1 100%; } .be-find svg { position:absolute; left:7px; top:7px; box-sizing:border-box; width:38px; height:38px; padding:10px; border-radius:8px; background:#fe782e; color:#1c1006; fill:none; stroke:currentColor; stroke-width:1.75; stroke-linecap:round; pointer-events:none; }
  .be-find input::placeholder { color:var(--muted); opacity:1; text-overflow:ellipsis; } .be-find input { box-sizing:border-box; width:100%; height:52px; padding:0 16px 0 56px; border:1px solid var(--line); border-radius:12px; background:var(--card); color:inherit; font:400 1rem/1.2 var(--font-text); }
  .be-tools button, .be-tools .be-map { flex:1; display:inline-flex; align-items:center; justify-content:center; box-sizing:border-box; min-height:44px; padding:0 20px; border:1px solid var(--line); border-radius:12px;
    background:var(--card); color:var(--ink); font:600 var(--fs-note)/1 var(--font-text); text-decoration:none; cursor:pointer; }
  @media (min-width:640px) { .be-find { flex:1 1 300px; } .be-tools button, .be-tools .be-map { flex:none; min-height:52px; } }
  .be-tools :is(input, button, a):focus-visible, .be-coast summary:focus-visible { outline:3px solid var(--brand); outline-offset:2px; }
  p.be-said { margin:12px 0 0; color:var(--muted); font-size:var(--fs-note); } p.be-said:empty { display:none; }
  main.doc.wide.be .be-chips li, main.doc.wide.be .be-list li { margin:0; padding:0; }
  main.doc.wide.be label { margin:0; }
  ul.be-chips { display:flex; flex-wrap:wrap; gap:8px; list-style:none; margin:24px 0 0; padding:0; }
  .be-chips a { display:inline-flex; align-items:center; gap:6px; min-height:44px; padding:0 14px; border:1px solid var(--line); border-radius:999px; background:var(--card); color:var(--ink); font-weight:600; font-size:var(--fs-note); text-decoration:none; }
  .be-chips span, .be-coast summary span { color:var(--muted); font-weight:400; font-variant-numeric:tabular-nums; }
  main.doc.wide.be h2 { margin:32px 0 8px; padding:0; border:0; scroll-margin-top:16px; }
  .be-coast { border-top:1px solid var(--line); } .be-land .be-coast:last-child { border-bottom:1px solid var(--line); }
  .be-coast summary { display:flex; align-items:center; gap:8px; min-height:52px; cursor:pointer; list-style:none; } .be-coast summary::-webkit-details-marker { display:none; }
  .be-coast summary span { margin-left:auto; } .be-coast summary::after { content:""; flex:none; width:8px; height:8px; margin:0 4px 4px 4px; border:solid var(--brand); border-width:0 2px 2px 0; transform:rotate(45deg); }
  .be-coast[open] summary::after { transform:rotate(-135deg); margin-bottom:-4px; }
  ul.be-list { list-style:none; margin:0; padding:4px 0 16px; display:grid; gap:12px; grid-template-columns:minmax(0, 1fr); }
  .be-list a { display:grid; grid-template-columns:104px minmax(0, 1fr); gap:14px; align-items:center; color:var(--ink); text-decoration:none; border-radius:12px; }
  .be-pic { display:block; aspect-ratio:900 / 640; border-radius:12px; overflow:hidden; background:#14343b; position:relative; }
  .be-pic i { position:absolute; width:10px; height:10px; margin:-7px 0 0 -7px; border:2px solid #fff; border-radius:50%; box-shadow:0 0 0 1.5px rgba(4, 28, 34, .8), inset 0 0 0 1.5px rgba(4, 28, 34, .8); }
  .be-pic img { display:block; width:100%; height:100%; max-width:none; margin:0; border-radius:0; object-fit:cover; }
  .be-text { min-width:0; } .be-text b { display:block; line-height:1.3; overflow-wrap:anywhere; } .be-list a:hover b { text-decoration:underline; }
  .be-text > span { display:block; margin-top:2px; color:var(--muted); font-size:var(--fs-note); line-height:1.4; font-variant-numeric:tabular-nums; }
  .be-text > .be-poor { color:var(--ink); font-weight:600; }
  @media (min-width:640px) { ul.be-list { grid-template-columns:repeat(auto-fill, minmax(200px, 1fr)); gap:20px 16px; padding:8px 0 28px; } .be-list a { grid-template-columns:minmax(0, 1fr); gap:8px; align-content:start; } }
  main.doc.wide.be .be-note { margin-top:32px; max-width:720px; }
</style>
"""

SCRIPT = """<script>(() => {
  const $ = s => document.querySelector(s), all = $('#be-all'), got = $('#be-got'), box = $('#be-q'), said = $('.be-said'), near = $('#be-near');
  const flat = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  const rows = [...all.querySelectorAll('li[data-id]')].map(li => { const area = li.closest('details').querySelector('summary b').textContent, land = li.closest('section').querySelector('h2').textContent;
    return { li, id: li.dataset.id, area, land, name: flat(li.querySelector('b').textContent), words: flat(li.querySelector('b').textContent + ' ' + area + ' ' + land) }; });
  let index = null, here = null;
  const wait = fetch('water/index.json').then(r => { if (!r.ok) throw 0; return r.json(); }).then(d => { index = new Map(d.waters.map(w => [w[1], w])); waves(d.waves); poor(d.poor || {}); });
  wait.catch(() => {});
  // The day in Britain, against the file's own dates: a day that is not in it has no figure.
  function waves(w) { if (!w || !Array.isArray(w.days)) return;
    const day = n => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' }).format(Date.now() + n * 864e5);
    const a = w.days.indexOf(day(0)), b = w.days.indexOf(day(1)), high = m => m < 0.05 ? 'hardly any' : m.toFixed(1) + ' m';
    for (const r of rows) { const v = w.waters[r.id], t = v && a >= 0 ? v[a] : null, n = v && b >= 0 ? v[b] : null;
      if (typeof t === 'number') r.li.querySelector('.be-w').textContent = `Waves ${high(t)} today` + (typeof n === 'number' ? `, ${high(n)} tomorrow` : ''); } }
  // A rating of Poor, with its year, before the waves: the lists are read by people choosing a beach.
  function poor(p) { for (const r of rows) if (p[r.id]) { const s = document.createElement('span'); s.className = 'be-poor'; s.textContent = `Rated Poor in ${p[r.id]}`; r.li.querySelector('.be-w').before(s); } }
  function show(list, title, extra) { const ul = got.querySelector('ul'); ul.replaceChildren(...list.map(r => { const li = r.li.cloneNode(true), s = document.createElement('span');
      s.textContent = extra ? extra(r) : `${r.area}, ${r.land}`; li.querySelector('b').after(s); return li; }));
    got.querySelector('h2').textContent = title; got.hidden = !list.length; }
  function find() { const q = flat(box.value); said.textContent = '';
    if (q.length < 2) { all.hidden = false; if (here) nearest(); else got.hidden = true; return; }
    const parts = q.split(' '), hits = rows.filter(r => parts.every(p => (' ' + r.words).includes(' ' + p)));
    hits.sort((a, b) => b.name.startsWith(q) - a.name.startsWith(q));
    all.hidden = true; show(hits.slice(0, 60), 'Beaches found');
    if (hits.length > 60) said.textContent = `The first 60 of ${hits.length}. Type more to narrow them.`;
    else if (hits.length) said.textContent = `${hits.length} beach${hits.length === 1 ? '' : 'es'}`;
    else { const a = document.createElement('a'); a.href = '?q=' + encodeURIComponent(box.value.trim()); a.textContent = 'Search by town or postcode'; said.append('No beach here by that name. ', a, '.'); } }
  const km = (a, b, c, d) => { const r = Math.PI / 180, h = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 12742 * Math.asin(Math.sqrt(h)); };
  function nearest() { const list = rows.map(r => { const w = index.get(r.id); return w && typeof w[3] === 'number' ? { ...r, km: km(here[0], here[1], w[3], w[4]) } : null; }).filter(Boolean).sort((a, b) => a.km - b.km).slice(0, 12);
    show(list, 'Nearest beaches to you', r => { const m = r.km / 1.609344; return m < 1 ? 'under a mile away' : `${Math.round(m)} mile${Math.round(m) === 1 ? '' : 's'} away, in a straight line`; }); }
  near.addEventListener('click', () => { const fail = t => { said.textContent = t; near.disabled = false; };
    if (!navigator.geolocation) return fail('This browser gives no location. Type a name instead.');
    near.disabled = true; said.textContent = 'Finding where you are…';
    navigator.geolocation.getCurrentPosition(p => wait.then(() => { here = [p.coords.latitude, p.coords.longitude]; box.value = ''; near.disabled = false; said.textContent = ''; all.hidden = false; nearest(); })
      .catch(() => fail('The list of positions could not be read just now. Try again in a moment.')), () => fail('No location was given. Type a name instead.'), { maximumAge: 600000, timeout: 15000 }); });
  box.addEventListener('input', find);
  const open = () => { const h = location.hash.slice(1), el = h && document.getElementById(h); if (!el) return; if (el.matches('details')) el.open = true; el.scrollIntoView(); };
  addEventListener('hashchange', open); $('.be-tools').hidden = false; if (box.value) find(); else open();
})();</script>
"""
