"""Wildlife near swim spots, wildlife/index.html: find a place by the wildlife people have recorded near it, with an
optional map (docs/DESIGN.md, "Wildlife near swim spots", 20 December 2026). Ideas 7 and 10 of the wildlife brief.

Read from the same files as the tiles (data/raw/wildlife.json, data/raw/sea_life.json): no request in the build or
the page, but the map's tiles, asked for only when the reader opens the map.

What the page may and may not say:
- a place matches when its file holds an open record of what was picked, and the result says so, with how many
  records, how many species, the latest month, and the area the records come from (about 2 km, or about 25 km for
  sea life offshore). It is not a promise that you will see it;
- a place whose records were not read is "not checked", counted apart, never a place with none;
- the map draws each place's record area as a circle round the place, never a point for a record;
- nothing here bears on water quality or on whether a place is safe, and the order says nothing about either.
"""

from __future__ import annotations

import json
import re
from html import escape

from dipcast import sea_life, wildlife

FOLDER = "wildlife"
# Otters and beavers are left out: the Atlas generalises nearly every record of both, and the 2 km rule drops those.
# What a swimmer may look for: (key, label, source, what the count is). source "near": wildlife.json's `experience`
# (records within about 2 km); "sea": sea_life.json's kinds (within about 25 km, coast and estuary waters only).
LOOK = [
    ("dragonflies", "Dragonflies and damselflies", "near", "species"),
    ("amphibians", "Frogs, toads and newts", "near", "species"),
    ("fish", "Fish", "near", "species"),
    ("water_vole", "Water voles", "near", "records"),
    ("wildflowers", "Wild flowers", "near", "species"),
    ("cetaceans", "Whales, dolphins and porpoises", "sea", "species"),
    ("seals", "Seals", "sea", "species"),
    ("big_fish", "Basking sharks, sunfish and turtles", "sea", "species"),
]
SINCE = (2000, 2016, 2021, 2024)


def _sea(got: dict) -> dict:
    """sea_life.json's rows for a water as [species, records, latest] for each kind."""
    out: dict[str, list] = {}
    for r in got.get("species") or []:
        x = out.setdefault(r[2], [0, 0, ""])
        x[0] += 1
        x[1] += int(r[3])
        x[2] = max(x[2], r[5])
    return out


def rows(places: list[dict], doc: dict | None, sea: dict | None) -> tuple[list[dict], int]:
    """One row a place with records read: {id, name, kind, href, lat, lon, near: {...}, sea: {...}}, and how many
    places were not checked. places: [{id, name, kind, href, lat, lon, group}] where group is "spots" or "waters"."""
    out, unchecked = [], 0
    for p in places:
        got = ((doc or {}).get(p["group"]) or {}).get(p["id"])
        offshore = ((sea or {}).get("waters") or {}).get(p["id"]) if p["kind"] in ("coast", "estuary") else None
        if got is None and offshore is None:
            unchecked += 1
            continue
        out.append({"id": p["id"], "name": p["name"], "kind": p["kind"], "href": p["href"],
                    "lat": round(p["lat"], 4) if isinstance(p.get("lat"), (int, float)) else None,
                    "lon": round(p["lon"], 4) if isinstance(p.get("lon"), (int, float)) else None,
                    "near": (got or {}).get("experience") or {} if got is not None else None,
                    "sea": _sea(offshore) if offshore is not None else None})
    return out, unchecked


def _why(look: tuple, x: list) -> str:
    key, label, source, count = look
    n_sp, n_rec, last = x
    what = (f"{wildlife._plural(n_rec, 'record')}" if count == "records"
            else f"{wildlife._plural(n_sp, 'species', 'species')}, {wildlife._plural(n_rec, 'record')}")
    area = "within about 2&nbsp;km" if source == "near" else "within about 25&nbsp;km offshore"
    return f"{escape(label)}: {what} {area}, the latest {wildlife.when(last)}."


def matches(data: list[dict], key: str, since: int = 2000) -> list[tuple[dict, list]]:
    look = next(x for x in LOOK if x[0] == key)
    out = []
    for r in data:
        held = r.get(look[2])
        if not held or key not in held:
            continue
        x = held[key]
        if int(str(x[2])[:4] or 0) < since:
            continue
        out.append((r, x))
    out.sort(key=lambda t: (t[1][2][:7], t[1][1]), reverse=True)
    return out


def list_html(data: list[dict], key: str, since: int = 2000) -> str:
    look = next(x for x in LOOK if x[0] == key)
    got = matches(data, key, since)
    kind = {"river": "River", "lake": "Lake", "coast": "Sea", "estuary": "Estuary"}
    items = "".join(f'<li><a href="{escape(r["href"], quote=True)}">{escape(r["name"])}</a> '
                    f'<span class="small">{kind.get(r["kind"], "")}</span><br>{_why(look, x)}</li>' for r, x in got)
    return f'<ul class="lines" id="wl-list">{items}</ul>' if items else '<p id="wl-list">No place here has an open record of that.</p>'


SCRIPT_DATA = re.compile(r"</")


def body(data: list[dict], unchecked: int, made: str) -> str:
    first = LOOK[0][0]
    shown = sum(1 for r in data if r.get("near") is not None)
    offshore = sum(1 for r in data if r.get("sea") is not None)
    opts = "".join(f'<option value="{k}">{escape(label)}</option>' for k, label, _, _ in LOOK)
    since = "".join(f'<option value="{y}">{"Any year since 2000" if y == 2000 else f"{y} or later"}</option>' for y in SINCE)
    payload = SCRIPT_DATA.sub(r"<\\/", json.dumps({"rows": data, "look": LOOK}, separators=(",", ":"), ensure_ascii=False))
    return f"""<div class="opening"><div>
<h1>Wildlife near swim spots</h1>
<p class="lead">Find a place by what people have recorded near it. A record says someone saw it there on a day: it is not a
promise you will see it, and a place with no record may still have it.</p>
</div></div>
<div class="wide-body"><div class="wide-text">
<form class="wl-find" id="wl-find" onsubmit="return false">
<label>Looking for <select id="wl-look">{opts}</select></label>
<label>Latest record <select id="wl-since">{since}</select></label>
<label>Water <select id="wl-kind"><option value="">Any</option><option value="river">Rivers</option><option value="lake">Lakes</option><option value="sea">Sea and estuaries</option></select></label>
</form>
<p id="wl-count" role="status">{len(matches(data, first)):,} places match.</p>
<p><button type="button" class="btn" id="wl-map-open" hidden>Show on a map</button></p>
<div id="wl-map" hidden></div>
<p class="small" id="wl-map-say" hidden>Each circle is the area a place's records come from: about 2 km round a place, or about
25 km round a beach for sea life offshore. Records are never shown as points. Map data &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors.</p>
{list_html(data, first)}
<p><button type="button" class="btn" id="wl-more" hidden></button></p>
<h2>How places are matched</h2>
<p>A place matches when the records SwimSignal has read for it include what you picked, with a latest record in or after
the year chosen. Places are listed with the latest record first. Near a place: open records within about 2&nbsp;km, from
2000, for {shown:,} places and bathing waters. Offshore: whales, dolphins, porpoises, seals, basking sharks, sunfish and
turtles within about 25&nbsp;km of {offshore:,} coastal bathing waters in the last ten years; the NBN Atlas blurs these
records to 10&nbsp;km squares.</p>
<p>Otters and beavers are not offered: the NBN Atlas blurs nearly all their records to protect them (on 20 December
2026, all but 3 of over 45,000 open records since 2016), and SwimSignal uses no blurred record near a place.</p>
<p><b>{unchecked:,} places have no records read yet.</b> They are not counted as having none, and are not listed.</p>
<p>The order says nothing about water quality or whether a place is safe to swim. Check a place's own page for that.
Some species are never named anywhere on SwimSignal: birds protected at the nest, freshwater pearl mussel and
white-clawed crayfish. Watch wildlife from a distance, and keep away from nests, seal pups and resting birds.</p>
<p class="small">Records from the <a href="{wildlife.NBN_HOME}">NBN Atlas</a> and its data partners, under CC0, CC BY 4.0 or
the Open Government Licence, read {escape(made)}. Each place's page names the datasets behind it, with their licences.
<a href="terms.html#data">Sources and licences</a>.</p>
</div></div>
<script type="application/json" id="wl-data">{payload}</script>"""


# The page's script: the filters redraw the list from the page's own data, and the map is asked for only when the
# reader opens it (vendor/leaflet, as the site's other maps). Without it the page lists the first choice.
SCRIPT = """<script>
(function () {
  'use strict';
  var D = JSON.parse(document.getElementById('wl-data').textContent), $ = function (s) { return document.getElementById(s); };
  var MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  var KIND = { river: 'River', lake: 'Lake', coast: 'Sea', estuary: 'Estuary' };
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
  var when = function (s) { return s.length === 7 ? MON[+s.slice(5) - 1] + ' ' + s.slice(0, 4) : s.slice(0, 4); };
  var plural = function (n, one, many) { return n.toLocaleString('en-GB') + ' ' + (n === 1 ? one : (many || one + 's')); };
  var map = null, layer = null, STEP = 40, shown = STEP;   // 671 places were 88,900 px of page on a phone
  function picked() {
    var key = $('wl-look').value, since = +$('wl-since').value, kind = $('wl-kind').value;
    var look = D.look.filter(function (l) { return l[0] === key; })[0], out = [];
    D.rows.forEach(function (r) {
      var held = r[look[2]]; if (!held || !held[key]) return;
      if (kind && (kind === 'sea' ? ['coast', 'estuary'].indexOf(r.kind) < 0 : r.kind !== kind)) return;
      var x = held[key]; if (+String(x[2]).slice(0, 4) < since) return;
      out.push([r, x]);
    });
    out.sort(function (a, b) { return a[1][2].slice(0, 7) < b[1][2].slice(0, 7) ? 1 : a[1][2].slice(0, 7) > b[1][2].slice(0, 7) ? -1 : b[1][1] - a[1][1]; });
    return { look: look, out: out };
  }
  function why(look, x) {
    var what = look[3] === 'records' ? plural(x[1], 'record') : plural(x[0], 'species', 'species') + ', ' + plural(x[1], 'record');
    return esc(look[1]) + ': ' + what + (look[2] === 'near' ? ' within about 2&nbsp;km' : ' within about 25&nbsp;km offshore') + ', the latest ' + when(x[2]) + '.';
  }
  function draw(keep) {
    var p = picked(), list = $('wl-list');
    var html = p.out.slice(0, shown).map(function (t) { var r = t[0]; return '<li><a href="' + esc(r.href) + '">' + esc(r.name) + '</a> <span class="small">' + (KIND[r.kind] || '') + '</span><br>' + why(p.look, t[1]) + '</li>'; }).join('');
    var el = document.createElement(html ? 'ul' : 'p'); el.id = 'wl-list'; if (html) { el.className = 'lines'; el.innerHTML = html; } else el.textContent = 'No place here has an open record of that.';
    list.replaceWith(el);
    var left = p.out.length - shown, more = $('wl-more'); more.hidden = left <= 0; more.textContent = 'Show ' + Math.min(STEP, left) + ' more';
    $('wl-count').textContent = plural(p.out.length, 'place') + (p.out.length === 1 ? ' matches.' : ' match.');
    if (map && !keep) shade(p);
  }
  function shade(p) {
    if (layer) layer.remove();
    layer = window.L.layerGroup().addTo(map);
    var pts = [];
    p.out.forEach(function (t) {
      var r = t[0]; if (typeof r.lat !== 'number') return;
      var c = window.L.circle([r.lat, r.lon], { radius: p.look[2] === 'near' ? 2000 : 25000, color: '#0b6e78', weight: 1.5, fillOpacity: 0.12 });
      c.bindPopup('<a href="' + esc(r.href) + '">' + esc(r.name) + '</a><br>' + why(p.look, t[1])); c.addTo(layer); pts.push([r.lat, r.lon]);
    });
    if (pts.length) map.fitBounds(pts, { padding: [30, 30], maxZoom: 11 });
  }
  function load() {
    var css = document.createElement('link'); css.rel = 'stylesheet'; css.href = 'vendor/leaflet/leaflet.css'; document.head.appendChild(css);
    var js = document.createElement('script'); js.src = 'vendor/leaflet/leaflet.js';
    js.onload = function () {
      $('wl-map').hidden = false; $('wl-map-say').hidden = false; $('wl-map-open').hidden = true;
      map = window.L.map('wl-map', { scrollWheelZoom: false }).setView([53.5, -2.3], 6);
      map.attributionControl.setPrefix(false);
      window.L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 17,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' }).addTo(map);
      shade(picked());
    };
    document.head.appendChild(js);
  }
  ['wl-look', 'wl-since', 'wl-kind'].forEach(function (id) { $(id).addEventListener('change', function () { shown = STEP; draw(); }); });
  $('wl-more').addEventListener('click', function () { var n = shown; shown += STEP; draw(true); var a = document.querySelectorAll('#wl-list a')[n]; if (a) a.focus(); });
  $('wl-map-open').hidden = false; $('wl-map-open').addEventListener('click', load);
  draw();
})();
</script>"""

STYLE = """<style>
  form.wl-find { display:flex; flex-wrap:wrap; gap:12px 20px; margin:0 0 12px; }
  form.wl-find label { display:grid; gap:4px; font-size:var(--fs-note); color:var(--muted); }
  form.wl-find select { min-height:44px; font:inherit; font-size:1rem; color:var(--ink); }
  #wl-map { height:420px; margin:0 0 8px; border:1px solid var(--line); border-radius:var(--radius-tile); }
</style>"""


def page(template: str, data: list[dict], unchecked: int, made: str, mark: str, root: str = "") -> str:
    """wildlife/index.html in the water pages' frame (site/water.html), one folder below the site's root."""
    t = "Wildlife near swim spots"
    desc = "Find a swim spot by the wildlife people have recorded near it: otters, dragonflies, seals, dolphins and more."
    slots = {"title": escape(t), "mark": mark, "description": escape(desc), "body": body(data, unchecked, made),
             "head": STYLE, "canonical": f'<link rel="canonical" href="{escape(root)}{FOLDER}/">' if root else "",
             "share": "", "script": SCRIPT}
    html = template.replace('<base href="../../">', '<base href="../">', 1)
    return re.sub(r"\{\{(\w+)\}\}", lambda m: slots[m.group(1)], html)


def places_from(results: list[dict], waters: list[tuple[str, dict]], points: dict) -> list[dict]:
    """The page's places: forecast places that have a page, then bathing waters with a page and a position."""
    out = [{"id": r["id"], "name": r.get("name") or r["id"], "kind": r.get("kind") or "river", "href": f"spot/{r['id']}/",
            "lat": r.get("lat"), "lon": r.get("lon"), "group": "spots"} for r in results if not r.get("unlisted")]
    for nation, w in waters:
        at = (points.get(nation) or {}).get(w["id"])
        out.append({"id": w["id"], "name": w.get("name") or w["id"], "kind": w.get("kind") or "", "href": f"water/{w['id']}/",
                    "lat": at[0] if at else None, "lon": at[1] if at else None, "group": "waters"})
    return out


def made_day(doc: dict | None) -> str:
    stamp = str((doc or {}).get("made_at") or "")[:10]
    return wildlife._day(stamp) if stamp else "on an earlier day"


def held() -> tuple[dict | None, dict | None]:
    return wildlife.read(), sea_life.read()
