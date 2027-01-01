"""Sewage overflows near each English coastal bathing water, and which reported a spill in the last 48 hours.

An observation from the companies' live feeds, beside the EA's own information on the coverage page. It is not a
forecast, not a water test and not the EA's advice: it says what the monitors reported, not how much came out or
where it went.

Which overflows count is the coastal baselines' rule (docs/COASTAL-BASELINES-2026-11.md, section 4, #692), with
its two outer groups joined: within NEAR_KM of the EA's sampling point in a straight line, or on a river from which
the network runs downstream, within RIVER_MAX_KM, to a network node within RIVER_NODE_KM of the sampling point.
#692 kept a 2 to 5 km ring apart for its spill test; a ring overflow not on such a river is left out here, as the
row says "near or upstream of the sampling point". Overflow positions are the overflow table's, which are often not where the
pipe comes out (docs/OVERFLOW-SEA-OUTFALLS-2026-10.md), so the link is a rough one, and the page says so."""

from __future__ import annotations

import numpy as np
import pandas as pd

NEAR_KM = 2.0
RIVER_NODE_KM = 2.0
RIVER_MAX_KM = 30.0
WINDOW_H = 48
LISTED = 3      # the water's own page names this many of the overflows that spilled, nearest first
# A monitor reading "running" for longer than this may be stuck: 260 of 785,284 spills in the Environment Agency's
# 2024 and 2025 records lasted longer (0.03%; docs/DESIGN.md, "A monitor that has read as spilling for weeks").
# It is still counted and named, with that said, and left out of the line under a page's opening.
LONG_D = 30
C2_DOC = "https://github.com/ethanbuckley/swimsignal/blob/main/docs/COASTAL-C2-SPILLS-STATEMENT-2026-12.md"
C3_DOC = "https://github.com/ethanbuckley/swimsignal/blob/main/docs/COASTAL-C3-CURRENTS-STATEMENT-2026-12.md"


def _bng(lon, lat):
    from pyproj import Transformer
    t = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
    return t.transform(np.asarray(lon, dtype=float), np.asarray(lat, dtype=float))


def river_links(net, xy: dict[str, tuple[float, float]]) -> dict[str, set]:
    """For each site (British National Grid x, y), the river links from which the network runs downstream, within
    RIVER_MAX_KM, to a node within RIVER_NODE_KM of it (the walk in scripts/coastal_baselines/build.py)."""
    from scipy.spatial import cKDTree
    pts = net.node_points()
    nodes = np.array(pts.index)
    tree = cKDTree(np.c_[pts.x.to_numpy(), pts.y.to_numpy()])
    g, cap, out = net.graph, RIVER_MAX_KM * 1000, {}
    for sid, (x, y) in xy.items():
        start = nodes[tree.query_ball_point([x, y], RIVER_NODE_KM * 1000)]
        dist = {n: 0.0 for n in start}
        links: set = set()
        stack = list(start)
        while stack:
            n = stack.pop()
            for pred in g.predecessors(n):
                ed = g.edges[pred, n]
                links.add(ed["link"])
                d = dist[n] + ed["length"]
                if d <= cap and d < dist.get(pred, np.inf):
                    dist[pred] = d
                    stack.append(pred)
        out[sid] = links
    return out


def link(points: dict[str, tuple[float, float]], ov: pd.DataFrame, net=None) -> dict[str, list]:
    """Each site's overflows, as index labels of `ov` (lat, lon, and link_id and snap_confidence for the river
    group). `points` is {site id: (lat, lon)}. Without `net`, the straight-line group alone."""
    if ov.empty or not points:
        return {sid: [] for sid in points}
    ok = ov["lat"].notna() & ov["lon"].notna()
    ov = ov[ok]
    ox, oy = _bng(ov["lon"], ov["lat"])
    sx, sy = _bng([p[1] for p in points.values()], [p[0] for p in points.values()])
    xy = dict(zip(points, zip(sx, sy)))
    rl = river_links(net, xy) if net is not None else {}
    on_net = ov["link_id"].notna() & ~ov.get("snap_confidence", pd.Series(None, index=ov.index)).isin(["marine", "ground"]) \
        if "link_id" in ov else pd.Series(False, index=ov.index)
    by_link = ov[on_net].groupby("link_id").groups if on_net.any() else {}
    labels = ov.index
    out = {}
    for sid, (x, y) in xy.items():
        mask = np.hypot(ox - x, oy - y) <= NEAR_KM * 1000
        river = [i for lid in rl.get(sid, ()) if lid in by_link for i in by_link[lid]]
        if river:
            mask |= labels.isin(river)
        out[sid] = labels[mask].tolist()   # in the table's order
    return out


def summarise(ov: pd.DataFrame, now: pd.Timestamp, point: tuple[float, float] | None = None) -> dict:
    """What the overflows in `ov` reported: how many there are, how many report live, and which spilled in the
    WINDOW_H hours to `now` (a spill running at the last poll, counted as forecast.live_counts does whatever the
    feed's state, one that ended inside the window, or one whose monitor went quiet before giving an end and that was
    last known to be running inside it: transport.spill_end). A quiet overflow counts as reporting only on a current
    feed (data_state live): a stale, offline or unfed monitor cannot say there was no spill."""
    from dipcast.ingest.live import LIVE
    from dipcast.model.transport import lost_spill, running, spill_end
    if ov.empty:
        return {"overflows": 0, "reporting": 0, "spilled": 0, "running": 0}
    run = running(ov)
    ov = ov.assign(**{c: pd.to_datetime(ov[c], utc=True, errors="coerce") for c in ("latest_event_start", "latest_event_end")})
    lost = lost_spill(ov) & ~run
    end = spill_end(ov)
    start = pd.to_datetime(ov["latest_event_start"], utc=True, errors="coerce")
    since = now - pd.Timedelta(hours=WINDOW_H)
    ended = (end >= since) & (start <= now)
    spilled = run | ended.fillna(False).to_numpy(dtype=bool)
    live = (ov["data_state"] == LIVE).to_numpy(dtype=bool) if "data_state" in ov else np.zeros(len(ov), bool)
    ids = ov.loc[spilled, "site_id"].astype(str).tolist() if "site_id" in ov else []
    out = {"overflows": int(len(ov)), "reporting": int((live | spilled).sum()), "spilled": int(spilled.sum()),
           "running": int(run.sum()), "spilled_ids": ids}
    long = int((run & (start < now - pd.Timedelta(days=LONG_D)).fillna(False).to_numpy(dtype=bool)).sum())
    if long:
        out["long"] = long
    if point is not None and spilled.any() and "site_name" in ov:
        out["spilled_list"] = listed(ov[spilled], run[spilled], start[spilled], end[spilled], point, lost[spilled])
    return out


def listed(ov: pd.DataFrame, run, start, end, point: tuple[float, float], lost=None) -> list[dict]:
    """The overflows that spilled, nearest the sampling point first, LISTED at most: each one's plain name
    (overflow_names.plain_name, as the spot pages print it), its straight-line distance, and its latest spill. A spill
    lost sight of (`lost`) has no end and says so (`end_unknown`): the time it left the count by is not when it stopped."""
    from dipcast.overflow_names import plain_name
    km = np.hypot((ov["lat"].to_numpy(float) - point[0]) * 111.2,
                  (ov["lon"].to_numpy(float) - point[1]) * 111.2 * np.cos(np.radians(point[0])))
    rows = []
    for i in np.argsort(km, kind="stable")[:LISTED]:
        a, b = start.iloc[i], end.iloc[i]
        raw = str(ov["site_name"].iloc[i])   # three beaches read "nan" on 23 December 2026: a feed row with no name
        rows.append({"name": plain_name(raw) if raw.lower() not in ("nan", "none", "") else None, "km": round(float(km[i]), 1), "running": bool(run[i]),
                     "start": None if pd.isna(a) else a.isoformat(),
                     "end": None if run[i] or pd.isna(b) or (lost is not None and lost[i]) else b.isoformat(),
                     **({"end_unknown": True} if lost is not None and lost[i] else {})})
    return rows


def attach(sites: list[dict], points: dict, ov: pd.DataFrame, net, now: pd.Timestamp) -> dict:
    """Each English site with a sampling point gets `spills_nearby` ({window_h, to, overflows, reporting, spilled,
    running, spilled_ids}); one without gets none. Returns the build's health entry."""
    from dipcast.ingest.live import with_data_states
    ov = with_data_states(ov)
    pts = {s["id"]: (float(points[s["id"]][0]), float(points[s["id"]][1])) for s in sites if s.get("id") in points}
    groups = link(pts, ov, net)
    out = {"sites": 0, "with_overflows": 0, "with_spill": 0, "no_point": len(sites) - len(pts)}
    for s in sites:
        if s.get("id") not in groups:
            continue
        summary = summarise(ov.loc[groups[s["id"]]], now, pts[s["id"]])
        s["spills_nearby"] = {"window_h": WINDOW_H, "to": now.isoformat(), **summary}
        out["sites"] += 1
        out["with_overflows"] += summary["overflows"] > 0
        out["with_spill"] += summary["spilled"] > 0
    return out


def coverage(s: dict) -> str:
    """"7 of 10 monitors reporting" ("1 of 1 monitor reporting" for one): how many of the overflows near the water
    reported live or reported a spill (summarise's `reporting`)."""
    n, rep = s["overflows"], s["reporting"]
    return f'{rep} of {n} {"monitor" if n == 1 else "monitors"} reporting'


def line(site: dict) -> str:
    """One line under a site in the coverage page's directory, as HTML (its time is a <time>), or '' when the build
    attached nothing.

    The headline never says "none" unqualified (Ethan's review, 15 Dec 2026, standardised across the nations with
    scotland_spills.line): a quiet result is "No spills reported by reporting monitors", always followed by how many
    monitors were reporting, and with no monitor reporting it says the spills are unavailable."""
    from dipcast.coastal import when
    s = site.get("spills_nearby")
    if not s:
        return ''
    n, k, rep = s["overflows"], s["spilled"], s.get("reporting", s["overflows"])
    if not n:
        return 'No sewage overflow on our map near or upstream of the sampling point'
    to, h = when(s["to"]), s["window_h"]
    if not rep:   # k is 0 too: an overflow that reported a spill counts as reporting
        who = ("the sewage overflow near or upstream of the sampling point is not reporting live" if n == 1 else
               f"none of the {n} sewage overflows near or upstream of the sampling point is reporting live")
        return f'Spills unavailable: {who}, so a spill could have gone unseen'
    if not k:
        return (f'No spills reported by reporting monitors in the {h} hours to {to}. {coverage(s)}, near or upstream '
                'of the sampling point')
    ran = (f' ({"still spilling" if n == 1 else str(s["running"]) + " still spilling"} at the last update)'
           if s["running"] else '')
    who = "The sewage overflow" if n == 1 else f'{k} of {n} sewage overflows'
    return f'{who} near or upstream of the sampling point reported a spill in the {h} hours to {to}{ran}. {coverage(s)}'


NOTE = ('<p class="small">"Sewage overflows near or upstream of the sampling point" are those within 2 km of the EA\'s sampling '
        'point, or upstream on a river that reaches within 2 km of it, up to 30 km along the river. A sewage overflow '
        'is a pipe that lets untreated sewage, mixed with rainwater, out when the sewers fill. The counts are what '
        'the water companies\' monitors reported: when a spill started and stopped, not how much came out or where '
        'it went. Not every overflow counted drains towards the beach, and some further away can matter. This is '
        'not a water test, a forecast or the EA\'s advice.</p>')


def _lasted(start: str | None, end: str | None) -> str:
    """How long a finished spill ran, in words, or '' when either time is missing or they are out of order."""
    try:
        m = (pd.Timestamp(end) - pd.Timestamp(start)).total_seconds() / 60
    except (ValueError, TypeError):
        return ''
    if not m == m or m < 0:
        return ''
    if m < 1:
        return 'under a minute'
    h, mins = divmod(int(round(m)), 60)
    if h >= 48:
        return f'{h // 24} days'
    return f'{h} h {mins} min' if h and mins else f'{h} h' if h else f'{mins} min'


def long_note(x: dict, s: dict) -> str:
    """For a running overflow whose start is more than LONG_D days before the count: that the monitor may be faulty."""
    if not (x.get("start") and s.get("to") and pd.Timestamp(s["to"]) - pd.Timestamp(x["start"]) > pd.Timedelta(days=LONG_D)):
        return ""
    return f". That is over {LONG_D} days without a break, so the monitor may be faulty"


def facts(site: dict) -> list[str]:
    """The water's own page: one line of HTML for each listed overflow that spilled, what its monitor reported."""
    from html import escape

    from dipcast.coastal import when
    out = []
    for x in (site.get("spills_nearby") or {}).get("spilled_list") or []:
        name = escape(x.get("name") or "An overflow with no name on record")
        if x.get("running"):
            said = ('spilling at the last update' + (f', since {when(x["start"])}' if x.get("start") else '')
                    + long_note(x, site["spills_nearby"]))
        elif x.get("end_unknown"):
            said = f'reported a spill that began {when(x["start"])}. When it stopped is not known'
        else:
            lasted = _lasted(x.get("start"), x.get("end"))
            said = (f'spilled for {lasted}, ending {when(x["end"])}' if lasted and x.get("end")
                    else f'reported a spill that ended {when(x["end"])}' if x.get("end") else 'reported a spill')
        out.append(f'<b>{name}</b>, {x["km"]:g} km from the sampling point in a straight line: {said}')
    return out


def section(site: dict) -> list[str]:
    """The water's own page, English coast: the overflows near the sampling point as their own section, with the ones
    that spilled named, and what SwimSignal's tests found such records are worth. [] when no overflow is linked."""
    s = site.get("spills_nearby")
    if not s or not s.get("overflows"):
        return []
    rows, more = facts(site), (s.get("spilled") or 0) - len(s.get("spilled_list") or [])
    out = ['<h2>Sewage overflows near this water</h2>', f'<p>{line(site)}.</p>']
    if rows:
        out.append('<ul class="lines">' + "".join(f"<li>{x}</li>" for x in rows) + '</ul>')
        if more > 0:
            out.append(f'<p class="small">{more} more reported a spill; these are the nearest {len(rows)}.</p>')
    out.append(TESTED)
    return out


TESTED = ('<p class="small"><b>What we tested.</b> These are facts about the overflows, not a risk level for the water. '
          'SwimSignal checked whether spill records like these help to tell when a beach sample will come back bad. '
          'In three tests in December 2026, on about 14,000 official samples from seasons kept back, rain at the '
          'beach did. Spill records added nothing we could measure on top of rain, whether counted by distance '
          f'(<a href="{C2_DOC}">the distance tests</a>) or by where the sea current carried them '
          f'(<a href="{C3_DOC}">the currents test</a>). That does not show sewage never reaches a beach: the records say when '
          'a monitor ran, not how much came out, and the last test had too few bad samples to settle it.</p>')
