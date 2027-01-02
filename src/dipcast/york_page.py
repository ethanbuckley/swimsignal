"""York on the river pages (31 December 2026). The Ouse's page opens with the river: a plain sentence, the level as a
curve, both drawn by the visitor's browser from the Environment Agency's readings (site/yorklevels.js), and the Blue
Bridge place's days. The Foss's page carries its gauge's card.

The Environment Agency can take most of a minute to answer, so the build saves the last readings into both pages
(read_saved): the script draws those at once, with their time, then replaces them with what it reads itself."""
from __future__ import annotations

import html
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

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
KM_TO_VIKING = {SPOT: 1.0, "ouse-york-clifton-ings": 1.7}   # York's Ouse spots, straight line
UPSTREAM = ("L2201", "L2201-level-stage-i-15_min-mAOD")
# "Low-lying land flooding possible" from 2.20 m at the Viking Recorder: its check-for-flooding page, read 31 December 2026.
FLOOD_FROM_M = 2.2
ORDER = ("low", "moderate", "high", "very high")
NAMES = {OUSE: "River Ouse", FOSS: "River Foss"}
# The gauges the two pages draw, with the hours of readings each needs.
DRAWN = ((CITY[0], CITY[1], 120), (UPSTREAM[0], UPSTREAM[1], 48), (GAUGES[FOSS][0][0], GAUGES[FOSS][0][1], 48))
SAVED_TIMEOUT_S = 60.0      # a first request for a gauge's readings took up to 60 s on 31 December 2026
SAVED_REUSE_S = 900         # a second caller in the same build reads the file
SAVED_KEEP_H = 48           # a gauge that could not be asked keeps its last answer this long; the page shows its time
log = logging.getLogger(__name__)
CREDIT = "This uses Environment Agency flood and river level data from the real-time data API (Beta)."
CSS = """
.yk-gs { display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); gap:12px; margin:8px 0; }
.yk-g { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:14px 16px; min-width:0; }
main.doc .yk-g h3 { margin:0; padding:0; border:0; font-size:var(--fs-note); }
.yk-g .where, .yk-g .say, .yk-credit { margin:0; font-size:var(--fs-note); line-height:1.4; color:var(--muted); }
.yk-g .fig { display:block; margin:8px 0 2px; font-size:30px; font-weight:700; line-height:1.1; font-variant-numeric:tabular-nums; }
.yk-g svg { display:block; width:100%; height:44px; margin:8px 0 6px; }
.yk-g path { fill:none; stroke:var(--brand); stroke-width:2; vector-effect:non-scaling-stroke; }
.yk-spots ul { list-style:none; margin:12px 0 8px; padding:0; display:grid; gap:12px; }
main.doc .yk-spots li { margin:0; }
.yk-spots .yk-tiles { gap:3px; }
.yk-spots li a { display:block; background:var(--card); border:1px solid var(--line); border-radius:18px; padding:14px 10px 6px; text-decoration:none; color:var(--ink); }
.yk-name { display:block; font-weight:700; margin:0 0 10px; }
main.doc .yk-spots h1 { margin:0; }
.yk-now.yk-strip { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:2px 16px 10px; margin-top:16px; }
main.doc .yk-now.yk-strip .yk-fig { font-size:24px; margin-top:6px; }
main.doc .yk-now.yk-strip .yk-word { font-size:var(--fs-head); }
main.doc .yk-strip h2 { margin:14px 0 4px; }
.yk-strip .yk-card { border:0; padding:0; margin:0; }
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
main.doc .yk-now .yk-force { font-weight:600; line-height:1.4; margin:0 0 4px; }
.yk-force:empty { display:none; }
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
.yk-tiles .bar { display:flex; align-items:center; justify-content:center; min-height:46px; border-radius:8px; padding:2px; font-size:12px; letter-spacing:-.01em; font-weight:700; line-height:1.15; color:#10181c; }
.yk-tiles .vh .bar { color:#fff; }
.yk-tiles .vh-only { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); }
main.doc .yk-spots .yk-low { margin:2px 0 8px; font-size:var(--fs-meta); line-height:1.35; color:var(--muted); }
main.doc .yk-spots .yk-key { margin:6px 0 0; font-size:var(--fs-note); line-height:1.4; }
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

DANGER = ("City river: moving boats, strong currents, cold water and banks that can give way. Do not get in when it is "
          "high or fast. The University of York says never go in.")
def _ask(path: str, **params) -> object:
    from dipcast import config
    r = httpx.get(f"{config.EA_FLOOD_MONITORING}/{path}", params=params, headers=config.EA_HEADERS, timeout=SAVED_TIMEOUT_S)
    r.raise_for_status()
    return r.json()["items"]


def read_saved(path: Path, now: datetime | None = None, ask=_ask) -> dict:
    """{station: {"scale": the gauge's usual range, "readings": [[time, metres], ...]}} for the gauges the pages draw,
    kept in the file at `path`. A gauge that does not answer keeps what the file has, up to SAVED_KEEP_H old; a failure
    only leaves a gauge out, and nothing here can stop a build."""
    now = now or datetime.now(UTC)
    try:
        kept = json.loads(path.read_text())
        if time.time() - path.stat().st_mtime < SAVED_REUSE_S and len(kept) == len(DRAWN):
            return kept
    except (OSError, ValueError, TypeError):
        kept = {}

    def one(gauge) -> tuple[str, dict | None]:
        station, measure, hours = gauge
        try:
            since = (now - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:00:00Z")
            items = ask(f"id/measures/{measure}/readings", since=since, _sorted="", _limit=800)
            readings = sorted([r["dateTime"], float(r["value"])] for r in items if isinstance(r.get("value"), (int, float)))
            scale = ask(f"id/stations/{station}").get("stageScale")
            scale = {k: scale[k] for k in ("typicalRangeLow", "typicalRangeHigh") if isinstance(scale.get(k), (int, float))}
            return station, {"scale": scale, "readings": readings} if readings else None
        except Exception as e:  # noqa: BLE001 - a saved reading beside the live one must not stop the build
            log.warning("York gauge %s: %s", station, e)
            return station, None

    with ThreadPoolExecutor(max_workers=len(DRAWN)) as pool:
        fresh = dict(pool.map(one, DRAWN))
    oldest = (now - timedelta(hours=SAVED_KEEP_H)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {}
    for station, got in fresh.items():
        got = got or (kept.get(station) if isinstance(kept, dict) else None)
        if got and got["readings"] and got["readings"][-1][0] >= oldest:
            out[station] = got
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, separators=(",", ":")))
    except OSError as e:
        log.warning("York gauge readings not kept: %s", e)
    return out


def fill_level(results: list[dict], path: Path, read=read_saved, now: datetime | None = None) -> None:
    """Give York's Ouse spots the Viking Recorder's reading where the build's own gauge lookup gave them none, or gave
    a level without the gauge's usual range (the pages then say "No reading"). The lookup waits only four seconds, and
    a place new to it has no earlier answer to fall back on (31 December 2026)."""
    from dipcast.ingest.flows import RiverState, reading_fields

    def wants(state: dict | None) -> bool:
        return not state or (state.get("rloi") == CITY[2] and state.get("typical_high_m") is None
                             and state.get("level_m") is not None)

    wanting = [r for r in results if r.get("id") in KM_TO_VIKING and wants(r.get("river_state"))]
    if not wanting:
        return
    got = read(path).get(CITY[0]) or {"readings": [], "scale": {}}
    scale = got["scale"]
    for spot in wanting:
        old = spot.get("river_state")
        if old:
            at, level = old["observed_at"], old["level_m"]
        elif got["readings"]:
            at, level = got["readings"][-1]
        else:
            continue
        st = RiverState(station="Viking Recorder", river="River Ouse", lat=53.958791, lon=-1.085536, level_m=level,
                        typical_low=scale.get("typicalRangeLow", 0.045),   # the Agency's figures on 31 December 2026
                        typical_high=scale.get("typicalRangeHigh", 1.9), observed_at=at, rloi=CITY[2],
                        measure=CITY[1], record_low=-0.082, record_high=5.4)
        spot["river_state"] = {**(old or {}), **reading_fields(st, now or datetime.now(UTC)), "rloi": st.rloi,
                               "measure": st.measure, "record_low_m": st.record_low, "record_high_m": st.record_high,
                               "distance_km": KM_TO_VIKING[spot["id"]], "station_lat": st.lat, "station_lon": st.lon,
                               "same_river": True}


def _saved_tag(saved: dict | None) -> str:
    """The saved readings as data in the page. Every value is a time from the Agency or a number."""
    if not saved:
        return ""
    body = json.dumps(saved, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/json" id="yk-saved">{body}</script>'


def cards(slug: str) -> str:
    out = []
    for station, measure, rloi, name, where in GAUGES[slug]:
        out.append(f'<article class="yk-g" data-station="{station}" data-measure="{measure}"><h3>{html.escape(name)}</h3>'
                   f'<p class="where">{where}</p><div class="now"><p class="say">Reading the gauge…</p></div>'
                   f'<p class="say"><a href="{EA}{rloi}">Environment Agency gauge page</a></p></article>')
    note = ('<p class="yk-credit">Sluices near the mouth hold the lower Foss at a near-constant level, so we show '
            'the gauge upstream.</p>' if slug == FOSS else "")
    return f'<div class="yk-gs">{"".join(out)}</div>{note}'


def _script(saved: dict | None = None) -> str:
    return f'<p class="yk-credit">{CREDIT}</p>{_saved_tag(saved)}<script src="{JS}" defer></script>'


# The swim spots on the Ouse at York, upstream first: (id, short name).
SPOTS = (("ouse-york-clifton-ings", "Clifton Ings"), (SPOT, "Blue Bridge"))


def now_box() -> str:
    """The level as a small strip: the figure, what it means in one line, and the five-day curve behind a tap. All
    drawn by the script."""
    station, measure, rloi = CITY[:3]
    return (f'<div class="yk-now yk-strip" data-station="{station}" data-measure="{measure}" data-flood="{FLOOD_FROM_M}" '
            f'data-up-station="{UPSTREAM[0]}" data-up-measure="{UPSTREAM[1]}">'
            f'<h2>River level</h2><p class="yk-word">Reading the river…</p><p class="yk-force"></p><p class="yk-warn"></p>'
            f'<div class="yk-card" hidden><p class="yk-fig"></p><p class="yk-note yk-when"></p>'
            f'<details><summary>Last five days</summary><div class="yk-chart" role="img"></div><p class="yk-note yk-up"></p>'
            f'<p>The usual range is the Environment Agency\'s, and it says low-lying land can flood from {FLOOD_FROM_M:.2f} m. '
            f'We forecast no level. <a href="{EA}{rloi}">Agency\'s 36-hour forecast</a></p></details></div></div>')


def spot_list(places: list[dict], day_bar, day_word) -> str:
    """Each swim spot with its five days of spill risk, the whole block a link to its page."""
    by = {p["id"]: p for p in places}
    out = []
    for spot, name in SPOTS:
        if spot not in by:
            continue
        out.append(f'<li><a href="spot/{spot}/"><span class="yk-name">{name} <span aria-hidden="true">›</span></span>'
                   f'{tiles(by[spot].get("days", []), day_bar, day_word)}</a></li>')
    if not out:
        return ""
    return (f'<div class="yk-spots"><h1>Swimming the Ouse at York</h1><p class="yk-key">Sewage spill risk by day. A forecast about sewage, not a safety check.</p><ul>{"".join(out)}</ul>'
            f'<p class="yk-danger">{DANGER}</p></div>')


def tiles(days: list[dict], day_bar, day_word) -> str:
    """The five days as one row. The lowest of them are outlined, with a line saying what that means, where a day is below high and not all are alike."""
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
                   f'{"<span class=vh-only> lowest risk of these days</span>" if low else ""}</li>')
    said = '<p class="yk-low">Outlined: the lowest risk of these five days. It can still be unsafe.</p>' if best is not None else ""
    return f'<ol class="yk-tiles" aria-label="Sewage spill risk by day">{"".join(out)}</ol>{said}' if out else ""


def river_section(slug: str, places: list[dict] | None = None, day_bar=None, day_word=None, saved: dict | None = None) -> str:
    """What the Ouse's and the Foss's own pages add for York. The Ouse's opens with the photo and the river; the
    Foss's has its gauge's card."""
    if slug not in GAUGES:
        return ""
    if slug == OUSE:
        return f'<style>{CSS}</style>{spot_list(places or [], day_bar, day_word)}{now_box()}{_script(saved)}'
    return (f'<style>{CSS}</style><section class="rv"><h2>River level at York</h2>{cards(slug)}'
            f'{_script(saved)}</section>')


def overflow_stats(figures: list[tuple[str, str]]) -> str:
    """The Ouse's page's counts in one row, under its river view: [(figure, words)]."""
    return '<div class="yk-stats">' + "".join(f'<div><b>{html.escape(f)}</b><span>{html.escape(w)}</span></div>' for f, w in figures) + "</div>"
