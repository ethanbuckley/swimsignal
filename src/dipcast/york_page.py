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
main.doc:has(> .yk-hero) { padding-top:0; }
.yk-hero { position:relative; margin:0; }
.yk-hero img { display:block; width:100%; height:250px; object-fit:cover; border-radius:18px; }
.yk-hero figcaption { position:absolute; right:8px; top:8px; background:rgba(12,42,48,.74); color:#fff; font-size:11px; line-height:1.4; padding:3px 8px; border-radius:8px; }
.yk-hero figcaption a { color:#fff; }
.yk-now { --yk-usual:#e3efee; --yk-above:#fbedcc; --yk-flood:#f6dcd5; --yk-water:#14597c; margin:0 0 20px; }
main.doc .yk-now p { margin:0; }
html.dk .yk-now { --yk-usual:#12343b; --yk-above:#3a2f12; --yk-flood:#3d2019; --yk-water:#7cc4e4; }
html.dk .yk-hero + .yk-now { background:var(--bank); }
html.dk .yk-tiles .vh .bar { color:#10181c; }
.yk-hero + .yk-now { position:relative; margin-top:-24px; padding-top:18px; background:var(--bg); border-radius:22px 22px 0 0; }
.yk-hero + .yk-now { padding-left:16px; padding-right:16px; }
main.doc .yk-now h1 { margin:0; font-size:var(--fs-head); line-height:1.3; }
main.doc .yk-now .yk-word { font-size:var(--fs-title); font-weight:700; line-height:1.15; margin:2px 0 4px; text-wrap:balance; }
main.doc .yk-now .yk-note { font-size:var(--fs-note); line-height:1.45; color:var(--muted); }
main.doc .yk-now .yk-warn { font-size:var(--fs-note); color:var(--muted); }
main.doc .yk-now .yk-warn.on { margin:8px 0 0; padding:10px 14px; border:1px solid var(--notice-line); background:var(--notice-bg); color:var(--ink); border-radius:12px; font-weight:600; }
.yk-card { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:16px; margin:20px 0 0; }
.yk-card[hidden] { display:none; }
main.doc .yk-now .yk-fig { font-size:40px; font-weight:700; line-height:1; margin:0 0 6px; font-variant-numeric:tabular-nums; }
.yk-chart svg { display:block; width:100%; height:auto; margin:12px 0 10px; border-radius:8px; }
.yk-chart text { font-size:12px; fill:var(--ink); font-weight:600; paint-order:stroke; stroke-width:3px; stroke-linejoin:round; }
.yk-chart .usual { fill:var(--yk-usual); } .yk-chart .above { fill:var(--yk-above); } .yk-chart .flood { fill:var(--yk-flood); }
.yk-chart .tu { stroke:var(--yk-usual); } .yk-chart .ta { stroke:var(--yk-above); } .yk-chart .tf { stroke:var(--yk-flood); }
.yk-chart .day { font-weight:400; fill:var(--muted); stroke:none; }
.yk-chart .grid { stroke:var(--ink); stroke-opacity:.12; }
.yk-chart .water { fill:var(--yk-water); fill-opacity:.25; }
.yk-chart .line { fill:none; stroke:var(--yk-water); stroke-width:3; stroke-linejoin:round; }
.yk-chart .dot { fill:var(--yk-water); stroke:var(--card); stroke-width:2.5; }
main.doc .yk-now h2 { margin:28px 0 10px; padding:0; border:0; font-size:var(--fs-head); }
main.doc .yk-tiles { display:grid; grid-template-columns:repeat(5, minmax(0, 1fr)); gap:4px; margin:0 0 8px; padding:0; list-style:none; text-align:center; }
main.doc .yk-tiles li { display:flex; flex-direction:column; gap:5px; margin:0; padding:2px 0; border:2px solid transparent; border-radius:10px; }
main.doc .yk-tiles li.best { border-color:var(--ink); }
.yk-tiles .dn { font-size:var(--fs-note); }
.yk-tiles .bar { display:flex; align-items:center; justify-content:center; min-height:46px; border-radius:8px; padding:2px; font-size:13px; font-weight:700; line-height:1.15; color:#10181c; }
.yk-tiles .vh .bar { color:#fff; }
.yk-tiles .tag { font-size:12px; font-weight:700; }
.yk-tiles .tag:empty { display:none; }
main.doc .yk-now .yk-danger { margin:12px 0 0; font-size:var(--fs-note); font-weight:600; line-height:1.45; }
main.doc .yk-now a.yk-go { display:block; margin:16px 0 10px; padding:14px; border-radius:var(--radius); background:var(--brand); color:var(--on-fill); text-align:center; font-weight:700; text-decoration:none; }
.yk-links { display:flex; flex-wrap:wrap; gap:6px 20px; font-size:var(--fs-note); font-weight:600; }
.yk-now summary { cursor:pointer; font-size:var(--fs-note); font-weight:600; color:var(--link); padding:14px 0 6px; }
main.doc .yk-now details p { margin:0 0 8px; font-size:var(--fs-note); line-height:1.45; }
.yk-stats { display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; text-align:center; background:var(--card); border:1px solid var(--line); border-radius:18px; padding:14px 8px; margin:8px 0; }
.yk-stats b { display:block; font-size:var(--fs-level); line-height:1.1; font-variant-numeric:tabular-nums; }
.yk-stats span { display:block; font-size:var(--fs-meta); line-height:1.3; color:var(--muted); }
@media (max-width:700px) { .yk-hero { margin-left:calc(50% - 50vw); margin-right:calc(50% - 50vw); } .yk-hero img { border-radius:0; } .yk-hero + .yk-now { margin-left:calc(50% - 50vw); margin-right:calc(50% - 50vw); } }
@media (min-width:900px) { .yk-hero img { height:340px; } .yk-hero + .yk-now, .yk-now.yk-wide { display:grid; grid-template-columns:minmax(0,1.25fr) minmax(0,1fr); column-gap:32px; align-items:start; } .yk-hero + .yk-now { padding-left:24px; padding-right:24px; } .yk-now .yk-days-col { padding-top:4px; } }
"""

DANGER = "City river: moving boats, fast water after rain, very cold. The University of York says never go in."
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


# The opening photo (also the place's, guides/ouse-york-blue-bridge.toml).
PHOTO = ('<figure class="yk-hero"><img src="guides/photos/geograph-7084957.jpg" width="640" height="427" '
         'alt="The River Foss joining the Ouse under the blue footbridge, with houses behind">'
         '<figcaption>Jan 2022 · <a href="https://www.geograph.org.uk/photo/7084957">DS Pugh</a> · '
         '<a href="https://creativecommons.org/licenses/by-sa/2.0/">CC BY-SA 2.0</a></figcaption></figure>')


def now_box(days_html: str = "", button: str = "", links: str = "", title: str = "") -> str:
    """The river at York: the answer, then the level as a filled curve of five days, both drawn by the script, then
    the days at Blue Bridge (`days_html`), written by the build. On a wide screen the days sit beside the level."""
    station, measure, rloi = CITY[:3]
    days = (f'<h2>Sewage spill risk at Blue Bridge</h2>{days_html}<p class="yk-note">A forecast about sewage, not a safety check.</p>'
            if days_html else "")
    heading = f"<h1>{html.escape(title)}</h1>" if title else ""
    return (f'<div class="yk-now" data-station="{station}" data-measure="{measure}" data-flood="{FLOOD_FROM_M}" '
            f'data-up-station="{UPSTREAM[0]}" data-up-measure="{UPSTREAM[1]}"><div>'
            f'{heading}<p class="yk-word">Reading the river…</p><p class="yk-warn"></p>'
            f'<div class="yk-card" hidden><p class="yk-fig"></p><p class="yk-note yk-when"></p>'
            f'<div class="yk-chart" role="img"></div><p class="yk-note yk-up"></p></div></div>'
            f'<div class="yk-days-col">{days}<p class="yk-danger">{DANGER}</p>{button}'
            f'<div class="yk-links"><a href="{EA}{rloi}">Agency\'s 36-hour level forecast</a>{links}</div>'
            f'<details><summary>How we know this</summary>'
            f'<p>Level: the Environment Agency\'s Viking Recorder gauge, read as you open the page. The usual range is the Agency\'s. '
            f'As on our place pages, "high" means the top two fifths of that range, so the river can be high before it passes the top. '
            f'The Agency says low-lying land can flood from {FLOOD_FROM_M:.2f} m. We forecast no level here.</p>'
            f'<p>Upstream: over 1 to 31 December 2026 the Ure at Boroughbridge moved about six hours before York. One month is little evidence.</p>'
            f'<p>Sewage risk: our spill forecast. It does not test the water or count farm runoff, and we cannot say when spill water will have passed.</p>'
            f'</details></div></div>')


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
    """What the Ouse's and the Foss's own pages add for York. The Ouse's opens with the photo and the river; the
    Foss's has its gauge's card."""
    if slug not in GAUGES:
        return ""
    link = f'<a href="{PATH}/">York: both rivers</a>'
    if slug == OUSE:
        row = tiles(place.get("days", []), day_bar, day_word) if place else ""
        button = f'<a class="yk-go" href="spot/{SPOT}/">Blue Bridge forecast</a>' if place else ""
        return (f'<style>{CSS}</style>{PHOTO if place else ""}'
                f'{now_box(row, button, link, title="River Ouse at York")}{_script()}')
    return (f'<style>{CSS}</style><section class="rv"><h2>River level at York</h2>{cards(slug)}'
            f'<p>{link}</p>{_script()}</section>')


def overflow_stats(figures: list[tuple[str, str]]) -> str:
    """The Ouse's page's counts in one row, under its river view: [(figure, words)]."""
    return '<div class="yk-stats">' + "".join(f'<div><b>{html.escape(f)}</b><span>{html.escape(w)}</span></div>' for f, w in figures) + "</div>"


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
