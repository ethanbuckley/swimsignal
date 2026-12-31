"""York's own page, york/: the two rivers in one place (31 December 2026). Levels now and how they have moved, read by
the visitor's browser from the Environment Agency (site/yorklevels.js), the Blue Bridge place's days, what the companies'
feeds report upstream of it, and what none of this can say. Written with the river pages from what they already hold, so
it makes no request. The two rivers' own pages carry the same level cards (river_section)."""
from __future__ import annotations

import html

import pandas as pd

from dipcast import config

PATH = "york"
SPOT = "ouse-york-blue-bridge"
OUSE, FOSS = "river-ouse-york", "river-foss"
JS = "yorklevels.js"
EA = "https://check-for-flooding.service.gov.uk/station/"
# (station, measure, the check-for-flooding page's number, name, where it is). Read on 31 December 2026 from
# environment.data.gov.uk/flood-monitoring/id/stations/<station>. Upstream first.
GAUGES = {
    OUSE: (("F2405", "F2405-level-stage-i-15_min-m", "8184", "Skelton", "Upstream of the city"),
           ("L2406", "L2406-level-stage-i-15_min-m", "8208", "Viking Recorder", "In the city centre"),
           ("L2404", "L2404-level-stage-i-15_min-mAOD", "8081", "Foss Barrier, Ouse side", "By Blue Bridge")),
    # Not Castle Mills Sluices (L2471), by the Foss's mouth: it stayed between 7.56 and 7.59 mAOD over 1 to 31
    # December 2026, held there by the sluices, so it shows nothing of the river.
    FOSS: (("F2470", "F2470-level-stage-i-15_min-m", "8235", "Huntington", "Upstream of the city"),),
}
# The one gauge the plain sentence at the top of york/ is about, and the one upstream it names. Boroughbridge's changes
# led the Viking Recorder's by about six hours over 1 to 31 December 2026 (correlation 0.75 of hourly changes); the
# Swale at Crakehill and the Nidd at Skip Bridge led it by none, so they are no early sign and are left out.
CITY = GAUGES[OUSE][1]
UPSTREAM = ("L2201", "L2201-level-stage-i-15_min-mAOD")
# "Low-lying land flooding possible" from 2.20 m at the Viking Recorder: its check-for-flooding page, read 31 December 2026.
FLOOD_FROM_M = 2.2
ORDER = ("low", "moderate", "high", "very high")
NAMES = {OUSE: "River Ouse", FOSS: "River Foss"}
CREDIT = "This uses Environment Agency flood and river level data from the real-time data API (Beta)."
CSS = """
.yk-gs { display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); gap:12px; margin:8px 0; }
.yk-g { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:14px 16px; min-width:0; }
main.doc .yk-g h3 { margin:0; padding:0; border:0; font-size:var(--fs-note); }
.yk-g .where, .yk-g .say, .yk-credit { margin:0; font-size:var(--fs-note); line-height:1.4; color:var(--muted); }
.yk-g .fig { display:block; margin:8px 0 2px; font-size:30px; font-weight:700; line-height:1.1; font-variant-numeric:tabular-nums; }
.yk-g svg { display:block; width:100%; height:44px; margin:8px 0 6px; }
.yk-g path { fill:none; stroke:var(--brand); stroke-width:2; vector-effect:non-scaling-stroke; }
.yk-now { max-width:560px; margin:8px 0 20px; }
.opening .yk-credit { margin-bottom:24px; }
main.doc .yk-now p { margin:0; }
.yk-photo { max-width:560px; margin:0 0 14px; }
.yk-photo img { display:block; width:100%; height:170px; object-fit:cover; border-radius:18px; }
.yk-photo figcaption, main.doc .yk-now .yk-note { font-size:var(--fs-note); line-height:1.4; color:var(--muted); margin-top:4px; }
main.doc .yk-now .yk-note strong { color:var(--ink); }
.yk-head { display:flex; flex-wrap:wrap; align-items:center; gap:2px 14px; }
.yk-word { font-size:30px; font-weight:700; line-height:1.15; }
.yk-move { display:inline-flex; align-items:center; gap:4px; font-size:22px; font-weight:600; }
.yk-move svg { width:1em; height:1em; flex:none; fill:none; stroke:currentColor; stroke-width:2.5; stroke-linecap:round; stroke-linejoin:round; }
.yk-scale { position:relative; height:220px; margin:20px 0 16px; font-size:var(--fs-note); line-height:1.2; font-variant-numeric:tabular-nums; }
.yk-scale[hidden], .yk-strip[hidden] { display:none; }
.yk-scale div { position:absolute; }
.yk-tube { left:36%; width:22%; top:0; bottom:0; border:1px solid var(--line); border-radius:10px; overflow:hidden; background:var(--card); }
.yk-usual { left:0; right:0; background:#d5e6e4; }
.yk-water { left:0; right:0; bottom:0; background:rgba(34,118,160,.75); border-top:3px solid #0f4a69; }
.yk-mark { transform:translateY(50%); }
.yk-left { right:68%; text-align:right; white-space:nowrap; }
.yk-left b { display:block; font-size:22px; }
.yk-right { left:62%; right:0; }
.yk-flood { left:34%; right:40%; border-top:2px dashed #a33a1f; }
.yk-top { left:36%; right:40%; border-top:2px solid #56666f; }
.yk-was { left:32%; width:30%; border-top:3px dotted #17242b; }
main.doc .yk-now .yk-warn { padding:10px 14px; border:1px solid var(--line); border-radius:12px; background:var(--card); font-weight:600; }
main.doc .yk-now .yk-warn:empty { display:none; }
.yk-strip { display:grid; grid-template-columns:auto 1fr auto; align-items:center; gap:10px; margin:14px 0; }
.yk-strip .node { font-weight:700; line-height:1.3; }
.yk-strip .node .yk-move { display:flex; font-size:var(--fs-note); }
.yk-strip .gap { border-bottom:2px dashed #7d8f97; text-align:center; font-size:var(--fs-note); color:var(--muted); padding-bottom:2px; }
main.doc .yk-now h2 { margin:22px 0 8px; padding:0; border:0; font-size:20px; }
main.doc .yk-tiles { display:grid; grid-template-columns:repeat(5, minmax(0, 1fr)); gap:3px; margin:0 0 6px; padding:0; list-style:none; text-align:center; }
main.doc .yk-tiles li { display:flex; flex-direction:column; gap:5px; margin:0; padding:5px 1px; border:2px solid transparent; border-radius:12px; }
main.doc .yk-tiles li.best { border-color:#17242b; }
.yk-tiles .dn { font-weight:700; }
.yk-tiles .bar { display:flex; align-items:center; justify-content:center; min-height:52px; border-radius:8px; padding:2px; font-size:13px; font-weight:700; line-height:1.15; color:#10181c; }
.yk-tiles .vh .bar { color:#fff; }
.yk-tiles .tag { font-size:12px; font-weight:700; min-height:1.3em; }
.yk-links { display:flex; flex-wrap:wrap; gap:8px; margin:14px 0; }
.yk-links a { flex:1 1 200px; padding:12px; border:1px solid var(--line); border-radius:12px; background:var(--card); text-align:center; font-weight:700; text-decoration:none; }
.yk-now summary { cursor:pointer; font-weight:700; color:var(--brand); padding:8px 0; }
main.doc .yk-now details p { margin:0 0 8px; font-size:var(--fs-note); line-height:1.45; }
"""

DANGER = "City river: moving boats, fast water after rain, very cold. The University of York says never go in."
# The opening photo (also the place's, guides/ouse-york-blue-bridge.toml).
PHOTO = ('<figure class="yk-photo"><img src="guides/photos/geograph-1790742.jpg" width="640" height="480" '
         'alt="The blue footbridge over the mouth of the River Foss, seen across the water of the Ouse">'
         '<figcaption>Photo from 3 April 2010 · David Dixon · <a href="https://creativecommons.org/licenses/by-sa/2.0/">CC BY-SA 2.0</a>'
         ' · <a href="https://www.geograph.org.uk/photo/1790742">Geograph</a></figcaption></figure>')


def cards(slug: str, gauges: tuple | None = None) -> str:
    out = []
    for station, measure, rloi, name, where in gauges or GAUGES[slug]:
        out.append(f'<article class="yk-g" data-station="{station}" data-measure="{measure}"><h3>{html.escape(name)}</h3>'
                   f'<p class="where">{where}</p><div class="now"><p class="say">Reading the gauge…</p></div>'
                   f'<p class="say"><a href="{EA}{rloi}">Environment Agency gauge page</a></p></article>')
    note = ('<p class="yk-credit">Sluices near the mouth hold the lower Foss at a near-constant level, so we show '
            'the gauge upstream.</p>' if slug == FOSS else "")
    return f'<div class="yk-gs">{"".join(out)}</div>{note}'


def _script() -> str:
    return f'<p class="yk-credit">{CREDIT}</p><script src="{JS}" defer></script>'


def now_box(days_html: str = "", links: str = "") -> str:
    """The river at York in pictures: the script draws the gauge, its direction and the strip from upstream. The days
    at Blue Bridge (`days_html`) are written by the build."""
    station, measure, rloi = CITY[:3]
    days = (f'<h2>Sewage spill risk at Blue Bridge</h2>{days_html}<p class="yk-note">A forecast about sewage, not a safety check.</p>'
            if days_html else "")
    return (f'<div class="yk-now" data-station="{station}" data-measure="{measure}" data-flood="{FLOOD_FROM_M}" '
            f'data-up-station="{UPSTREAM[0]}" data-up-measure="{UPSTREAM[1]}">'
            f'<p class="yk-head"><span class="yk-word">Reading the river…</span><span class="yk-move"></span></p>'
            f'<p class="yk-note yk-when"></p><div class="yk-scale" role="img" hidden></div><p class="yk-warn"></p>'
            f'<div class="yk-strip" hidden></div>{days}'
            f'<p class="yk-note"><strong>{DANGER}</strong></p>'
            f'<div class="yk-links"><a href="{EA}{rloi}">Agency\'s 36-hour level forecast</a>{links}</div>'
            f'<details><summary>How we know this</summary>'
            f'<p>Level: the Environment Agency\'s Viking Recorder gauge, read as you open the page. The usual range is the Agency\'s. As on our place pages, "high" means the top two fifths of that range, so the river can be high before it passes the top. '
            f'The Agency says low-lying land can flood from {FLOOD_FROM_M:.2f} m. We forecast no level here.</p>'
            f'<p>Upstream: over 1 to 31 December 2026 the Ure at Boroughbridge moved about six hours before York. One month is little evidence.</p>'
            f'<p>Sewage risk: our spill forecast. It does not test the water or count farm runoff, and we cannot say when spill water will have passed.</p>'
            f'</details></div>')


def tiles(days: list[dict], day_bar, day_word) -> str:
    """The five days as one row. The lowest of them are outlined and labelled, where a day is below high and not all are alike."""
    known = [ORDER.index(d["level"]) for d in days if d["level"] in ORDER]
    # Only a day below high is picked out: an outline on a high day reads as advice to swim then.
    best = min(known) if known and len(set(known)) > 1 and min(known) < ORDER.index("high") else None
    out = []
    for d in days:
        low = best is not None and d["level"] in ORDER and ORDER.index(d["level"]) == best
        cls = " ".join(c for c, on in (("best", low), ("vh", d["level"] == "very high")) if on)
        word = d["level"].capitalize() if d["level"] in ORDER else day_word(d["level"])
        out.append(f'<li class="{cls}"><span class="dn">{html.escape(d["day"])}</span>'
                   f'<span class="bar" style="background:{day_bar(d["level"])}">{html.escape(word)}</span>'
                   f'<span class="tag">{"Lowest" if low else ""}</span></li>')
    return f'<ol class="yk-tiles" aria-label="Sewage spill risk by day">{"".join(out)}</ol>' if out else ""


def river_section(slug: str, place: dict | None = None, day_bar=None, day_word=None) -> str:
    """What the Ouse's and the Foss's own pages add for York. The Ouse's opens with the photo and the river in
    pictures; the Foss's has its gauge's card."""
    if slug not in GAUGES:
        return ""
    link = f'<a href="{PATH}/">York: both rivers</a>'
    if slug == OUSE:
        row = tiles(place.get("days", []), day_bar, day_word) if place else ""
        spot = f'<a href="spot/{SPOT}/">Blue Bridge page</a>' if place else ""
        return f'<style>{CSS}</style>{PHOTO if place else ""}{now_box(row, spot + link)}{_script()}'
    return (f'<style>{CSS}</style><section class="rv"><h2>River level at York</h2>{cards(slug)}'
            f'<p>{link}</p>{_script()}</section>')


def upstream(joins: list, places: list[dict], state) -> dict | None:
    """What the Ouse's page knows of the overflows above Blue Bridge (its own and its streams', the Foss among them):
    {total, discharging, recent}. None when the place is not on the river's line."""
    km = next((p["km"] for p in places if p["id"] == SPOT), None)
    if km is None:
        return None
    states = [state(j) for j in joins if j.km <= km]
    return {"total": len(states), "discharging": states.count("discharging"), "recent": states.count("recent")}


def page(rows: list[dict], level: dict | None, now: pd.Timestamp, foot: str, brand: str, day_bar, day_word) -> str:
    """The page's HTML. `rows` are the river pages' rows, `level` the Blue Bridge place's entry in the river pages'
    levels (its days, and an official notice where there is one)."""
    e = html.escape
    by = {r["slug"]: r for r in rows}
    as_of = now.tz_convert("Europe/London").strftime("%H:%M on %A %-d %B")
    place = ""
    if level:
        row = tiles(level.get("days", []), day_bar, day_word)
        notice = f'<p><strong>{e(level["official"])}</strong></p>' if level.get("official") else ""
        shown = (f'{row}<p class="yk-note">A forecast about sewage, not a safety check.</p>' if row
                 else "<p>No forecast for this place at this update.</p>")
        place = (f'<section class="rv yk-now"><h2>Sewage spill risk at Blue Bridge</h2>{notice}{shown}'
                 f'<p><a href="spot/{SPOT}/">The full forecast and what is known about swimming here</a></p></section>')
    up = (by.get(OUSE) or {}).get("york")
    spills = ""
    if up:
        spills = (f'<p>Of {up["total"]} monitored storm overflows upstream of Blue Bridge, on the Ouse and the rivers and streams that feed it, '
                  f'<strong>{up["discharging"]}</strong> {"was" if up["discharging"] == 1 else "were"} discharging at this update and '
                  f'<strong>{up["recent"]}</strong> more spilled in the last 48 hours.</p>')
    links = "".join(f'<p><a href="river/{sl}/">Overflows along the {NAMES[sl]}</a></p>' for sl in (OUSE, FOSS) if sl in by)
    rivers = (f'<section class="rv"><h2>The gauges</h2>{cards(OUSE, (CITY,) + GAUGES[FOSS])}'
              f'<p class="yk-credit">The Foss card is upstream at Huntington, because sluices hold the lower Foss nearly level.</p></section>')
    why = ('<section class="rv"><h2>Why the river can rise on a dry day</h2>'
           '<p>The Ouse carries rain that fell upstream, on the Yorkshire Dales. York can be dry while the river comes up.</p></section>')
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="../"><title>York rivers: Ouse and Foss levels and sewage spills · SwimSignal</title>
<meta name="description" content="The River Ouse and River Foss in York: level now and how it has moved, reported sewage spills, and the forecast at Blue Bridge.">
<link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="page.css"><link rel="stylesheet" href="preview/marks.css">
<style>{CSS}</style></head>
<body class="wide"><header class="top"><a class="brand" href="./">{brand}SwimSignal</a><nav aria-label="Site"><a href="index.html?map=1">Map</a><a href="plan/">Plan a swim</a><a href="saved/">Saved places</a><a href="about.html">About</a></nav></header>
<main class="doc wide">
<div class="opening"><div><h1>York's rivers</h1>
<p class="dateline">River Ouse and River Foss · spills updated {e(as_of)} · river level read as you open the page</p></div></div>
{now_box()}{place}{why}
<section class="rv"><h2>Reported spills</h2>{spills or "<p>No count at this update.</p>"}
<p class="small">From the water companies' live feeds. A spill at a monitor that is offline does not show.</p>{links}</section>
{rivers}
<section class="rv"><h2>What we don't know</h2>
<ul><li>Whether the water is safe to enter today.</li>
<li>How much bacteria is in it now. <a href="https://www.yahoo.com/news/world/articles/campaigners-river-bacteria-levels-too-131532728.html">BBC News reported on 26 October 2026</a> that 21 weekly samples at Blue Bridge by the group Ouse It or Lose It averaged 1,379 E. coli per 100 ml. We have not seen the results or how they were tested.</li>
<li>What comes off farmland and streets, which the spill forecast does not count.</li>
<li>Where it is permitted to get in. We found no owner's statement.</li></ul></section>
<p class="small">River network: OS Open Rivers, contains OS data © Crown copyright and database right. The forecast at Blue Bridge counts overflows within {config.MAX_UPSTREAM_KM:.0f} km upstream of it.</p>
{_script()}
</main>
{foot}
<script src="preview/marks.js" defer></script>
</body></html>
"""
