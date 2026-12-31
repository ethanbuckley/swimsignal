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
.yk-now h2 { margin-top:0; }
.yk-now .head { font-size:24px; font-weight:700; line-height:1.3; margin:0 0 8px; }
.yk-days { margin:8px 0; padding:0; list-style:none; }
.yk-days li { display:grid; grid-template-columns:3.5em 28px 1fr; gap:10px; align-items:center; margin:6px 0; }
.yk-days .bar { display:block; height:10px; border-radius:5px; }
"""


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


def now_box() -> str:
    """The plain answer at the top: filled by the script, and honest where it cannot be."""
    station, measure, rloi = CITY[:3]
    return (f'<section class="rv yk-now" data-station="{station}" data-measure="{measure}" data-flood="{FLOOD_FROM_M}" '
            f'data-up-station="{UPSTREAM[0]}" data-up-measure="{UPSTREAM[1]}">'
            f'<p class="head">Reading the river…</p><p class="detail"></p><p class="warn"></p><p class="up"></p>'
            f'<p><a href="{EA}{rloi}">The Environment Agency forecasts this level 36 hours ahead</a>. We don\'t forecast it.</p></section>')


def least_bad(days: list[dict]) -> str:
    """Which of the days has the lowest forecast level, without calling any of them safe."""
    known = [d for d in days if d["level"] in ORDER]
    if not known:
        return ""
    best = min(ORDER.index(d["level"]) for d in known)
    names = [d["day"] for d in known if ORDER.index(d["level"]) == best]
    if len(names) == len(known) > 1:
        return f"All {len(known)} days are {ORDER[best]} risk, so none stands out."
    joined = names[0] if len(names) == 1 else f'{", ".join(names[:-1])} and {names[-1]}'
    return f"Lowest of the next {len(known)} days: {joined}, at {ORDER[best]} risk."


def river_section(slug: str) -> str:
    """The level cards on the Ouse's and the Foss's own pages, with the way to york/."""
    if slug not in GAUGES:
        return ""
    answer, gauges = (now_box(), (CITY,)) if slug == OUSE else ("", None)
    return (f'<style>{CSS}</style>{answer}<section class="rv"><h2>River level at York</h2>{cards(slug, gauges)}'
            f'<p><a href="{PATH}/">York: both rivers on one page</a></p>{_script()}</section>')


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
        days = "".join(f'<li class="d"><span class="dn">{e(d["day"])}</span> <span class="bar" style="background:{day_bar(d["level"])}">'
                       f'</span> <span class="dw">{e(day_word(d["level"]))}</span></li>' for d in level.get("days", []))
        notice = f'<p><strong>{e(level["official"])}</strong></p>' if level.get("official") else ""
        best = least_bad(level.get("days", []))
        shown = ((f'<p><strong>{e(best)}</strong></p>' if best else "")
                 + f'<p>Sewage spill risk by day. Low is a forecast about sewage, not a safety check. We can\'t say when '
                 f'water from today\'s spills will have passed.</p><ul class="yk-days">{days}</ul>'
                 if days else "<p>No forecast for this place at this update.</p>")
        place = (f'<section class="rv"><h2>Sewage risk at Blue Bridge</h2>{notice}'
                 f'{shown}'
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
{now_box()}
<p>This is a city-centre river with moving boats, fast water after rain and very cold water. The University of York tells students never to enter York's rivers.</p>{place}{why}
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
