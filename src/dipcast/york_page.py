"""York on the river pages (31 December 2026). The Ouse's page opens with the river: a plain sentence, the level as a
curve, both drawn by the visitor's browser from the Environment Agency's readings (site/yorklevels.js), and the Blue
Bridge place's days. The Foss's page carries its gauge's card. Written with the river pages, so it makes no request."""
from __future__ import annotations

import html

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
# The one gauge the plain sentence at the top of the Ouse's page is about, and the one upstream it names. Boroughbridge's changes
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
@media (min-width:900px) { .yk-hero img { height:340px; } .yk-hero + .yk-now { display:grid; grid-template-columns:minmax(0,1.25fr) minmax(0,1fr); column-gap:32px; align-items:start; } .yk-hero + .yk-now { padding-left:24px; padding-right:24px; } .yk-now .yk-days-col { padding-top:4px; } }
"""

DANGER = "City river: moving boats, fast water after rain, very cold. The University of York says never go in."
def cards(slug: str) -> str:
    out = []
    for station, measure, rloi, name, where in GAUGES[slug]:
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


def now_box(days_html: str = "", button: str = "", title: str = "") -> str:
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
            f'<div class="yk-links"><a href="{EA}{rloi}">Agency\'s 36-hour level forecast</a></div>'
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
    if slug == OUSE:
        row = tiles(place.get("days", []), day_bar, day_word) if place else ""
        button = f'<a class="yk-go" href="spot/{SPOT}/">Blue Bridge forecast</a>' if place else ""
        return (f'<style>{CSS}</style>{PHOTO if place else ""}'
                f'{now_box(row, button, title="River Ouse at York")}{_script()}')
    return (f'<style>{CSS}</style><section class="rv"><h2>River level at York</h2>{cards(slug)}'
            f'{_script()}</section>')


def overflow_stats(figures: list[tuple[str, str]]) -> str:
    """The Ouse's page's counts in one row, under its river view: [(figure, words)]."""
    return '<div class="yk-stats">' + "".join(f'<div><b>{html.escape(f)}</b><span>{html.escape(w)}</span></div>' for f, w in figures) + "</div>"
