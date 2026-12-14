"""River pages: one page for a river, from its top down to the water it runs into (draft, December 2026).

A listed place shows the overflows upstream of one point. A river page shows the whole river: every monitored
overflow on it and within config.MAX_UPSTREAM_KM up the streams that feed it, which of them spilled in the last
config.RECENT_SPILL_HOURS, where the water from those spills may be now, and the listed places along it. Nothing here
fetches weather or forecasts: the network, the overflow table and the live feed's state are enough.

The river is the network's own: links that carry the same `watercourse_name` and touch, starting from a seed link
(a listed place on it), so a different River Avon elsewhere is never joined in. Its main stem runs from the mouth up,
taking at each fork the arm with the most network upstream (`RiverNetwork.upstream_m`). Distances are along the stem,
in km from the top.

Where spill water may be is the spill map's arithmetic (docs/PLUME-MAP-2026-10.md), at the forecast's fixed speed
config.RIVER_VELOCITY_MS and die-off config.T90_HOURS: water released at time t is (now - t) x speed downstream of the
overflow. It is a model estimate, not a measurement, and the page says so in the spill map's words.

Every spill in the window is drawn, as the spill map draws them: the spills are the catchment replay's
(replay.spill_intervals, from the poll history live_history.parquet), kept when last known spilling within
config.RECENT_SPILL_HOURS, and each is released as plume.js's plumeReleases says: solid where the feed reported it
discharging, dashed where it did not say when it stopped. One rule differs from the replay's: a spill the feed never
closed counts from the last poll that saw it discharging, not from now, and its dashed part ends where the feed shows it
had stopped (close_spills). Without the poll history only each
overflow's latest event is known, and only that is drawn.
"""
from __future__ import annotations

import html
import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from shapely.geometry import Point

from dipcast import config
from dipcast.network.rivers import RiverNetwork, lonlat_to_bng
from dipcast.overflow_names import overflow_names

LONDON = ZoneInfo("Europe/London")
NOTICE = "A model estimate of where water from reported spills may be, not a measurement of pollution."
TRIBUTARY_MIN_KM = 15.0    # a stream is named on the river line when this much network runs into it
PLACE_SNAP_M = 1500.0      # a listed place joins the river when it is this near a stem link
GAP_M = 6000.0             # a reach named otherwise (a pool, a cut) bridged when the name starts again this near


@dataclass
class Stem:
    name: str
    links: list[str]                 # source to mouth
    node_km: dict[str, float]        # stem node -> km from the top
    length_km: float
    comp: set[str]                   # every link of the river (arms and braids included)
    into: str | None                 # the water below the mouth, by name
    tidal_from_km: float | None = None
    slug: str = ""
    title: str = ""                  # the page's name: the river's, with a qualifier when two share it
    welsh: str | None = None
    end_kind: str = "meets"          # meets (another river) | runs (on, under another name) | sea


@dataclass
class Join:
    site_id: str
    km: float                        # where its water reaches the stem
    to_stem_m: float                 # from the overflow to that point (0 on the stem)
    via: str | None                  # the stream it is on, when not the river itself
    row: dict = field(default_factory=dict)
    spills: list[dict] | None = None   # its reported spills (replay.spill_intervals); None without the poll history


def edge_index(net: RiverNetwork) -> dict[str, tuple[str, str, float]]:
    """link -> (upstream node, downstream node, length), as the mended graph has it."""
    return {d["link"]: (u, v, float(d["length"])) for u, v, d in net.graph.edges(data=True)}


def _names(net: RiverNetwork) -> dict[str, str]:
    """link -> the river's name in English. OS Open Rivers names a river in Wales (the Wye, the Severn, on both
    sides of the border) in Welsh first, "Afon Gwy", with the English name as the alternative: that is used."""
    main = net.links["watercourse_name"].fillna("")
    alt = net.links["watercourse_name_alternative"].fillna("")
    return {k: (a if a and m.startswith("Afon ") else m) for k, m, a in zip(main.index, main, alt)}


def welsh_names(net: RiverNetwork) -> dict[str, str]:
    """English name -> Welsh name, for the rivers _names gives in English."""
    m = net.links["watercourse_name"].fillna("")
    a = net.links["watercourse_name_alternative"].fillna("")
    pick = m.str.startswith("Afon ") & (a != "")
    return dict(zip(a[pick], m[pick]))


def river_component(net: RiverNetwork, eidx, names, seed_link: str) -> set[str]:
    """The links of the seed's river: the same name, touching, walked both ways."""
    name = names.get(seed_link, "")
    if not name:
        return {seed_link}
    comp, stack = {seed_link}, [seed_link]
    g = net.graph
    while stack:
        u, v, _ = eidx[stack.pop()]
        for n in (u, v):
            for a, b in list(g.in_edges(n)) + list(g.out_edges(n)):
                lid = g.edges[a, b]["link"]
                if lid not in comp and names.get(lid) == name:
                    comp.add(lid)
                    stack.append(lid)
    return comp


def _walk(net: RiverNetwork, eidx, start: str, down: bool, max_m: float) -> dict[str, tuple[float, str | None]]:
    """Nodes reached from `start` along flow (down) or against it, within max_m: node -> (distance, link in)."""
    g = net.graph
    best = {start: (0.0, None)}
    stack = [start]
    while stack:
        n = stack.pop()
        d0 = best[n][0]
        nbrs = [(s, g.edges[n, s]) for s in g.successors(n)] if down else [(p, g.edges[p, n]) for p in g.predecessors(n)]
        for m, ed in nbrs:
            d = d0 + ed["length"]
            if d <= max_m and d < best.get(m, (math.inf,))[0]:
                best[m] = (d, ed["link"])
                stack.append(m)
    return best


def _path(net: RiverNetwork, eidx, reach, node: str, down: bool) -> list[str]:
    out = []
    while reach[node][1] is not None:
        lid = reach[node][1]
        out.append(lid)
        node = eidx[lid][0] if down else eidx[lid][1]
    return out


def grow_river(net: RiverNetwork, eidx, names, comp: set[str], gap_m: float = GAP_M) -> set[str]:
    """Bridge short reaches named otherwise (a pool, a weir cut, a lock): where the same name starts again within
    gap_m downstream of the river's lowest point, or upstream of its top, the gap and that part join the river."""
    name = names[next(iter(comp))]
    g = net.graph
    comp = set(comp)
    for _ in range(50):
        grew = False
        heads = {eidx[l][0] for l in comp}
        tails = {eidx[l][1] for l in comp}
        # downstream: from each end node with no same-name link below it
        for n in [t for t in tails if not any(g.edges[t, s]["link"] in comp for s in g.successors(t))]:
            reach = _walk(net, eidx, n, True, gap_m)
            hits = [(d, m) for m, (d, lid) in reach.items() if lid is not None and m != n and names.get(lid) == name
                    and lid not in comp]
            if hits:
                d, m = min(hits)
                comp |= set(_path(net, eidx, reach, m, True))
                comp |= river_component(net, eidx, names, reach[m][1])
                grew = True
                break
        if grew:
            continue
        for n in [h for h in heads if not any(g.edges[p, h]["link"] in comp for p in g.predecessors(h))]:
            reach = _walk(net, eidx, n, False, gap_m)
            hits = [(d, m) for m, (d, lid) in reach.items() if lid is not None and m != n and names.get(lid) == name
                    and lid not in comp]
            if hits:
                d, m = min(hits)
                comp |= set(_path(net, eidx, reach, m, False))
                comp |= river_component(net, eidx, names, reach[m][1])
                grew = True
                break
        if not grew:
            return comp
    return comp


def main_stem(net: RiverNetwork, eidx, names, comp: set[str], name: str) -> Stem:
    g = net.graph
    up = net.upstream_m

    def below(v):   # same-name links leaving node v
        return [g.edges[v, s]["link"] for s in g.successors(v) if g.edges[v, s]["link"] in comp]

    mouths = [lid for lid in comp if not below(eidx[lid][1])]
    mouth = max(mouths, key=lambda lid: up.get(eidx[lid][1], 0.0))
    stem, lid = [mouth], mouth
    while True:
        u = eidx[lid][0]
        arms = [g.edges[p, u]["link"] for p in g.predecessors(u) if g.edges[p, u]["link"] in comp]
        arms = [a for a in arms if a not in stem]
        if not arms:
            break
        lid = max(arms, key=lambda a: up.get(eidx[a][0], 0.0) + eidx[a][2])
        stem.append(lid)
    stem.reverse()
    node_km, km = {eidx[stem[0]][0]: 0.0}, 0.0
    tidal = None
    forms = net.links["form"]
    for lid in stem:
        if tidal is None and forms.get(lid) == "tidalRiver":
            tidal = km
        km += eidx[lid][2] / 1000
        node_km[eidx[lid][1]] = km
    end = eidx[stem[-1]][1]
    nxt = [g.edges[end, s]["link"] for s in g.successors(end)]
    into = next((names[x] for x in nxt if names.get(x) and names[x] != name), None)
    n1 = next((x for x in nxt if into and names.get(x) == into), None)
    if into is None:   # the next link is unnamed: the first name downstream, within 10 km
        reach = _walk(net, eidx, end, True, 10000.0)
        named = sorted((d, names[lid], lid) for d, lid in reach.values() if lid and names.get(lid) and names[lid] != name)
        into, n1 = (named[0][1], named[0][2]) if named else (None, None)
    # "meets" when the next water also comes in from above the river's end (the Ouse above the Wharfe's mouth);
    # otherwise the channel only takes another name ("Woolwich Reach" below the Thames, the Ouse below the Ure)
    preds = {g.edges[p, end]["link"] for p in g.predecessors(end)} - comp
    joins_bigger = bool(into) and any(names.get(l) == into for l in preds)
    if into and n1 and not joins_bigger:   # or joins a link or two below (two rivers into one harbour)
        reach = _walk(net, eidx, eidx[n1][1], False, 3000.0 + eidx[n1][2])
        joins_bigger = any(l and l != n1 and l not in comp and names.get(l) == into for _, l in reach.values())
    return Stem(name=name, links=stem, node_km=node_km, length_km=km, comp=comp, into=into, tidal_from_km=tidal,
                end_kind="sea" if not nxt else "meets" if joins_bigger else "runs")


def overflow_joins(net: RiverNetwork, eidx, names, stem: Stem, overflows: pd.DataFrame,
                   max_km: float = config.MAX_UPSTREAM_KM) -> list[Join]:
    """Each overflow whose water reaches the stem within max_km, and where. Overflows are first cut to the river's
    box widened by max_km, then walked down the network."""
    stem_links = set(stem.links)
    xs, ys = [], []
    for lid in stem.links:
        if lid not in net.links.index:   # a repair join: no geometry of its own
            continue
        geom = net.links.at[lid, "geometry"]
        b = geom.bounds
        xs += [b[0], b[2]]
        ys += [b[1], b[3]]
    pad = max_km * 1000
    ov = overflows.dropna(subset=["link_id"])
    bx = ov.apply(lambda r: lonlat_to_bng(r["lon"], r["lat"]), axis=1, result_type="expand")
    keep = (bx[0] > min(xs) - pad) & (bx[0] < max(xs) + pad) & (bx[1] > min(ys) - pad) & (bx[1] < max(ys) + pad)
    out = []
    for _, r in ov[keep].iterrows():
        lid = r["link_id"]
        if lid not in eidx:
            continue
        u, v, length = eidx[lid]
        frac = float(r["frac"]) if pd.notna(r["frac"]) else 1.0
        if lid in stem_links:
            out.append(Join(r["site_id"], stem.node_km[u] + frac * length / 1000, 0.0, None, r.to_dict()))
            continue
        first = (1 - frac) * length
        if first > max_km * 1000:
            continue
        reach = net.downstream_nodes(v, max_km * 1000 - first)
        hits = [(d, n) for n, d in reach.items() if n in stem.node_km]
        if not hits:
            continue
        d, n = min(hits)
        via = names.get(lid) or None
        if via == stem.name:
            via = None
        out.append(Join(r["site_id"], stem.node_km[n], first + d, via, r.to_dict()))
    return out


def tributaries(net: RiverNetwork, eidx, names, stem: Stem, min_km: float = TRIBUTARY_MIN_KM) -> list[tuple[float, str]]:
    """Named streams joining the stem with at least min_km of network upstream: (km, name), one per name."""
    g, seen, out = net.graph, set(), []
    stem_links = set(stem.links)
    for n, km in stem.node_km.items():
        for p in g.predecessors(n):
            lid = g.edges[p, n]["link"]
            nm = names.get(lid, "")
            if lid in stem_links or not nm or nm == stem.name or nm in seen:
                continue
            if net.upstream_m.get(p, 0.0) + eidx[lid][2] >= min_km * 1000:
                seen.add(nm)
                out.append((km, nm))
    return sorted(out)


def place_km(net: RiverNetwork, stem: Stem, lon: float, lat: float, eidx) -> float | None:
    """A listed place's km on the stem: the nearest stem link within PLACE_SNAP_M."""
    pt = Point(*lonlat_to_bng(lon, lat))
    sub = net.links.loc[[l for l in stem.links if l in net.links.index]]
    d = sub.geometry.distance(pt)
    lid = d.idxmin()
    if d[lid] > PLACE_SNAP_M:
        return None
    geom = sub.at[lid, "geometry"]
    frac = geom.project(pt, normalized=True)
    u = eidx[lid][0]
    return stem.node_km[u] + frac * eidx[lid][2] / 1000


# --------------------------------------------------------------------------- live state and spill water

def live_state(j: Join) -> str:
    """discharging | recent | quiet | stale | offline | none, from the live feed's row (as overflow pages read it)."""
    r = j.row
    if not r.get("has_live") or r.get("data_state") == "no_feed":
        return "none"
    if r.get("data_state") == "offline":
        return "offline"
    if r.get("data_state") == "live" and r.get("status") == 1:
        return "discharging"
    if r.get("_recent"):
        return "recent"
    return "quiet" if r.get("data_state") == "live" else "stale"


def _t(x) -> pd.Timestamp | None:
    if x is None or x == "" or (not isinstance(x, pd.Timestamp) and pd.isna(x)):
        return None
    t = pd.Timestamp(x)
    return None if pd.isna(t) else (t.tz_localize("UTC") if t.tzinfo is None else t)


def latest_spill(row: dict, now: pd.Timestamp) -> list[dict]:
    """The one spill the live feed's row gives (its latest event), as replay.spill_intervals would give it: what is
    drawn when there is no poll history."""
    s, e = _t(row.get("latest_event_start")), _t(row.get("latest_event_end"))
    if row.get("status") == 1 and row.get("data_state") == "live" and s is not None:
        return [{"start": s, "end": None, "running": True, "end_known": False}]
    if s is None or e is None or e < s:
        return []
    return [{"start": s, "end": e, "running": False, "end_known": True}]


def close_spills(spills: list[dict], rows: list[dict]) -> list[dict]:
    """Each spill the feed never closed (not running, no end), with `stop_by`: the earliest time the feed itself shows it
    had stopped, when it shows one. That is the stop the feed gave (`end_by`), the start of the overflow's next reported
    spill, or a later poll that found it not discharging (status 0; the first poll that saw that state when the history
    knows it, else the last). `rows` are the overflow's poll history rows and its current poll. Without any of them
    there is no `stop_by`, and the spill is last known when it was last seen discharging."""
    out = []
    for i, sp in enumerate(spills):
        sp = dict(sp)
        if not sp.get("running") and not sp.get("end_known"):
            seen = sp.get("end_after") or sp["start"]
            cands = [sp["end_by"]] if sp.get("end_by") is not None else []
            if i + 1 < len(spills):
                cands.append(spills[i + 1]["start"])
            for r in rows:
                if r.get("status") != 0:
                    continue
                first, last = _t(r.get("first_fetched_at")), _t(r.get("fetched_at"))
                t = first if first is not None and first > seen else last if last is not None and last > seen else None
                if t is not None:
                    cands.append(t)
            sp["stop_by"] = min(cands) if cands else None
        out.append(sp)
    return out


def last_known(sp: dict, now: pd.Timestamp) -> pd.Timestamp:
    """When a spill was last known to be spilling, for the window: its end; now while it runs; for one the feed never
    closed, the stop the feed gave, or else the last poll that saw it discharging. The replay counts an unclosed spill
    with no stop as last known now (replay.spot_replay), so a spill last seen in September stays in its window."""
    if sp.get("running"):
        return now
    return sp.get("end") or sp.get("end_by") or sp.get("end_after") or sp["start"]


def window_spills(j: Join, now: pd.Timestamp, hours: float = config.RECENT_SPILL_HOURS) -> list[dict]:
    """An overflow's spills in the window, oldest first: those last known spilling (last_known) within `hours` of now."""
    spills = j.spills if j.spills is not None else latest_spill(j.row, now)
    since = now - pd.Timedelta(hours=hours)
    return [s for s in spills if last_known(s, now) >= since]


def mark_recent(joins: list[Join], now: pd.Timestamp, hours: float = config.RECENT_SPILL_HOURS) -> None:
    for j in joins:
        j.row["_recent"] = bool(window_spills(j, now, hours))


def releases(sp: dict, now: pd.Timestamp) -> list[tuple[pd.Timestamp, pd.Timestamp, bool]]:
    """What a spill released up to now, as (from, to, sure): plume.js's plumeReleases at the update. Sure where the
    feed reported it discharging; not sure from the last poll that saw it to the stop the feed gave (or to now), when
    the feed never gave its end. Nothing after now: a running spill's water is drawn as far as it was released. The
    not-sure part ends where the feed shows the spill had stopped (close_spills), else now, as on the spill map."""
    a = sp["start"]
    if sp.get("end_known") and sp.get("end") is not None:
        return [(a, sp["end"], True)]
    if sp.get("running"):
        return [(a, now, True)]
    seen = sp.get("end_after") or a
    by = min(sp.get("end_by") or sp.get("stop_by") or now, now)
    return ([(a, seen, True)] if seen > a else []) + ([(seen, by, False)] if by > seen else [])


def spill_water(joins: list[Join], stem: Stem, now: pd.Timestamp, v_ms: float = config.RIVER_VELOCITY_MS,
                t90_h: float = config.T90_HOURS, hours: float = config.RECENT_SPILL_HOURS) -> list[dict]:
    """Where water from every spill in the window may be on the stem now, one entry for each stretch a spill released:
    {site_id, from_km, to_km, age_h, strength, sure, past}. Water released at t is (now - t) x v below the overflow, so
    a stretch released from a to b lies from (now - b) x v to (now - a) x v below it. Water still on its way down a
    stream is an entry with `eta_h` and no km; a stretch all past the river's end is an entry with `past` True."""
    out = []
    for j in joins:
        if live_state(j) not in ("discharging", "recent"):
            continue
        for sp in window_spills(j, now, hours):
            for a, b, sure in releases(sp, now):
                if b < a:
                    continue
                lead = (now - a).total_seconds() * v_ms - j.to_stem_m
                tail = (now - b).total_seconds() * v_ms - j.to_stem_m
                age = (now - b).total_seconds() / 3600
                base = dict(site_id=j.site_id, start=sp["start"], sure=sure, age_h=age,
                            strength=10 ** (-max(age, 0) / t90_h), past=False)
                if lead <= 0:
                    out.append(dict(base, from_km=None, to_km=None, eta_h=-lead / v_ms / 3600))
                    continue
                lo = j.km + max(0.0, tail) / 1000
                if lo >= stem.length_km:
                    out.append(dict(base, from_km=None, to_km=None, eta_h=None, past=True))
                    continue
                out.append(dict(base, from_km=lo, to_km=min(stem.length_km, j.km + lead / 1000), eta_h=None))
    return out


# --------------------------------------------------------------------------- words

def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def when(ts, now: pd.Timestamp) -> str:
    """A time and its weekday, as the page's own time is given: a page can be read hours after it was written,
    so never "today" or "yesterday"."""
    t = pd.Timestamp(ts).tz_convert(LONDON)
    n = now.tz_convert(LONDON)
    day = t.strftime("%A") if (n.date() - t.date()).days < 6 else t.strftime("%A %-d %B")
    return f"{t.strftime('%H:%M')} on {day}"


def hours(h: float) -> str:
    if h < 1:
        return "less than an hour"
    h = round(h)
    return f"{h} hour{'s' if h != 1 else ''}" if h < 48 else f"{round(h / 24)} days"


def km_said(km: float) -> str:
    return f"{km:.0f} km" if km >= 10 else f"{km:.1f} km"


def overflow_said(j: Join, now: pd.Timestamp) -> tuple[str, str]:
    """(name, sentence) for an overflow in the river's list."""
    plain, _ = overflow_names(j.row.get("site_name"), j.site_id)
    st = live_state(j)
    top = j.km < 0.5
    if j.via:
        where = f"On the {j.via}, {km_said(j.to_stem_m / 1000)} upstream of " + (
            "the top of the river" if top else f"the river at {km_said(j.km)} from the top")
    else:
        where = "On the river at its top" if top else f"On the river at {km_said(j.km)} from the top"
    spills = window_spills(j, now)
    if st == "discharging":
        run = next((s for s in spills if s.get("running")), None)
        s = run["start"] if run else _t(j.row.get("latest_event_start"))
        said = f"Discharging when the page was updated, since {when(s, now)}." if s else "Discharging when the page was updated."
        before = len(spills) - (run is not None)
        if before:
            said += f" It also spilled {times(before)} before that in the last {config.RECENT_SPILL_HOURS:.0f} hours."
    elif spills:
        last = spills[-1]
        stop = stopped(last, now)
        said = (stop[0].upper() + stop[1:] + "." if len(spills) == 1 else
                f"Spilled {times(len(spills))} in the last {config.RECENT_SPILL_HOURS:.0f} hours. The last {stop}.")
    else:
        said = f"Spilled in the last {config.RECENT_SPILL_HOURS:.0f} hours."
    return plain, f"{said} {where}. {j.row.get('company', '')}."


def times(n: int) -> str:
    return "once" if n == 1 else "twice" if n == 2 else f"{n} times"


def stopped(sp: dict, now: pd.Timestamp) -> str:
    """How a spill ended, lower case: its stop and how long it ran, or the bounds the feed gave when it gave no end."""
    if sp.get("end_known") and sp.get("end") is not None:
        return f"stopped at {when(sp['end'], now)} after {hours((sp['end'] - sp['start']).total_seconds() / 3600)}"
    by = sp.get("end_by") or sp.get("stop_by")
    if by is not None:
        return f"started at {when(sp['start'], now)} and had stopped by {when(by, now)}; the feed did not give the exact time"
    return f"started at {when(sp['start'], now)}; the feed did not say when it stopped"


def water_said(ws: list[dict], stem: Stem) -> str:
    """Where one overflow's spill water may be now, in words, from its entries of spill_water."""
    on = [w for w in ws if w["from_km"] is not None]
    eta = [w["eta_h"] for w in ws if w["eta_h"] is not None]
    if on:
        a, b = km_said(min(w["from_km"] for w in on)), km_said(max(w["to_km"] for w in on))
        one = len({w["start"] for w in on}) == 1
        whose = "Its water" if one else "Water from these spills"
        where = f"about {a}" if a == b else (f"{a} to {b}" if len(on) == 1 else f"between {a} and {b}")
        later = (f" Water from its latest spill may reach the river in about {hours(min(eta))}."
                 if eta and not any(w["start"] == max(x["start"] for x in ws) for w in on) else "")
        return f"{whose} may now be {where} down the river (model estimate).{later}"
    if eta:
        return f"Its water may reach the river in about {hours(min(eta))} (model estimate)."
    if any(w["past"] for w in ws):
        return "Its water is modelled to have run past the end of the river (model estimate)."
    return ""


# --------------------------------------------------------------------------- the page

LEVEL_COLOUR = {"low": "#2f9e5f", "moderate": "#d8980a", "high": "#e2622b", "very high": "#c2302f"}
LEVEL_WORD = {"low": "#1d7341", "moderate": "#855a00", "high": "#ad4311", "very high": "#a12322"}


def short_label(s: str, n: int = 40) -> str:
    """A name cut to n characters at a word, for the river line; the list below the line has it whole."""
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def end_said(stem: Stem) -> str:
    if stem.end_kind == "sea" or (not stem.into and stem.tidal_from_km is not None):
        return "Reaches the sea"
    if not stem.into:
        return "Below here the map data gives the channel no name"
    return f"Meets the {stem.into}" if stem.end_kind == "meets" else f"Then {stem.into}"


class _Column:
    """Label slots down one side of the river line: a label goes where it fits nearest its point, or not at all."""

    def __init__(self):
        self.taken: list[tuple[float, float]] = []

    def place(self, y: float, h: float, reach: int = 2) -> float | None:
        for k in range(0, reach + 1):
            for d in ((0,) if k == 0 else (k * (h + 2), -k * (h + 2))):
                lo, hi = y + d - h / 2, y + d + h / 2
                if all(hi + 2 <= a + 1e-9 or lo - 2 >= b - 1e-9 for a, b in self.taken):
                    self.taken.append((lo, hi))
                    return y + d
        return None


def river_line_svg(stem: Stem, joins: list[Join], water: list[dict], places: list[dict], tribs: list[tuple[float, str]],
                   now: pd.Timestamp, narrow: bool = False) -> str:
    """The river drawn as one line from the top down, to scale in km. Wide: streams and the overflows that spilled on the
    left, listed places on the right. Narrow (a phone): the line at the left and every label to its right. Grey dots are
    overflows with no spill in the last 48 hours; a label goes only where there is room near its point."""
    L = stem.length_km
    H = max(520, min(1500, L * 9))
    top = 28
    W, X = (340, 16) if narrow else (720, 340)
    y = lambda km: top + (km / L) * H if L else top
    e = html.escape
    parts = [f'<svg class="rl {"rl-n" if narrow else "rl-w"}" viewBox="0 0 {W} {H + top + 40}" role="img" aria-labelledby="rl-t{int(narrow)}">',
             f'<title id="rl-t{int(narrow)}">{e(stem.title or stem.name)} from the top down, {km_said(L)}, with its overflows and places</title>']
    step = 10 if L <= 120 else 25
    if not narrow:
        for k in range(0, int(L) + 1, step):
            parts.append(f'<line x1="{X - 5}" x2="{X + 5}" y1="{y(k):.1f}" y2="{y(k):.1f}" class="tick"/>'
                         f'<text x="{X + 10}" y="{y(k) + 4:.1f}" class="km">{k} km</text>' if k else
                         f'<text x="{X + 10}" y="{y(k) + 4:.1f}" class="km">Top</text>')
    tidal = stem.tidal_from_km
    if tidal is not None:
        parts.append(f'<line x1="{X}" x2="{X}" y1="{y(tidal):.1f}" y2="{y(L):.1f}" class="tidal"/>')
    parts.append(f'<line x1="{X}" x2="{X}" y1="{y(0):.1f}" y2="{y(tidal if tidal is not None else L):.1f}" class="river"/>')
    # oldest (faintest) first, so fresher water is drawn over it; not-sure water dashed, as on the spill map
    for w in sorted((w for w in water if w["from_km"] is not None), key=lambda w: (w["sure"], w["strength"])):
        op = 0.25 + 0.6 * w["strength"]
        parts.append(f'<line x1="{X}" x2="{X}" y1="{y(w["from_km"]):.1f}" y2="{y(max(w["to_km"], w["from_km"] + L / H)):.1f}" '
                     f'class="water{"" if w["sure"] else " unsure"}" style="opacity:{op:.2f}"/>')
    side = (lambda j: X if not j.via else X + 12) if narrow else (lambda j: X if not j.via else X - 14)
    for j in joins:
        st = live_state(j)
        if st not in ("discharging", "recent"):
            parts.append(f'<circle cx="{side(j)}" cy="{y(j.km):.1f}" r="2.6" class="{"ov-q" if st == "quiet" else "ov-u"}"/>')
    spilled = sorted((j for j in joins if live_state(j) in ("discharging", "recent")), key=lambda j: j.km)
    for j in spilled:
        parts.append(f'<circle cx="{side(j)}" cy="{y(j.km):.1f}" r="5" class="ov-{"dis" if live_state(j) == "discharging" else "rec"}"/>')
    for p in places:
        parts.append(f'<circle cx="{X}" cy="{y(p["km"]):.1f}" r="6.5" class="place"/>')
    left, right = _Column(), _Column()
    ovcol, tx_ov, anchor = (right, X + 40, "start") if narrow else (left, X - 50, "end")
    lead_x = X + 34 if narrow else X - 46
    # places first (they always show), then discharging overflows, streams, the other spills
    for p in sorted(places, key=lambda p: p["km"]):
        yy = y(p["km"])
        col = right
        ly = col.place(yy, 32, reach=12) if narrow else col.place(yy, 34, reach=12)
        if ly is None:
            continue
        lvl = p.get("level")
        word = f'{lvl.capitalize()} risk today' if lvl in LEVEL_COLOUR else "No level today"
        tx = X + 40 if narrow else X + 76
        parts.append(f'<path d="M{X + 8} {yy:.1f} L{tx - 6} {ly:.1f}" class="lead"/>'
                     f'<a href="spot/{e(p["id"])}/"><text x="{tx}" y="{ly - 1:.1f}" class="pl">{e(p["name"])}</text></a>'
                     f'<text x="{tx}" y="{ly + 14:.1f}" class="lv" style="fill:{LEVEL_WORD.get(lvl, "#56666f")}">{word}</text>')
    cands = ([(0, j.km, "ov", j) for j in spilled if live_state(j) == "discharging"]
             + [(1, km, "trib", nm) for km, nm in tribs]
             + [(2, j.km, "ov", j) for j in spilled if live_state(j) == "recent"])
    for _, km, kind, item in sorted(cands, key=lambda c: (c[0], c[1])):
        yy = y(km)
        ly = ovcol.place(yy, 15)
        if ly is None:
            continue
        if kind == "trib":
            parts.append(f'<path d="M{lead_x} {ly:.1f} L{X + (8 if narrow else -8)} {yy:.1f}" class="lead"/>'
                         f'<text x="{tx_ov}" y="{ly + 4:.1f}" class="trib" text-anchor="{anchor}">{e(item)}</text>')
        else:
            plain, _ = overflow_names(item.row.get("site_name"), item.site_id)
            cx = side(item)
            parts.append(f'<path d="M{lead_x} {ly:.1f} L{cx + (6 if narrow else -6)} {yy:.1f}" class="lead"/>'
                         f'<text x="{tx_ov}" y="{ly + 4:.1f}" class="ovl" text-anchor="{anchor}">{e(short_label(plain, 34 if narrow else 40))}</text>')
    parts.append(f'<text x="{X + (40 if narrow else 10)}" y="{y(L) + 22:.1f}" class="km">{e(end_said(stem))}, {km_said(L)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def page(stem: Stem, joins: list[Join], water: list[dict], places: list[dict], tribs, now: pd.Timestamp,
         overflow_pages: set[str], foot: str = "") -> str:
    """The page's HTML. `foot` is the site's foot (water.html's); the caller adds the shared header and phone bar."""
    states = [live_state(j) for j in joins]
    n_dis, n_rec = states.count("discharging"), states.count("recent")
    n_none = sum(s in ("none", "offline", "stale") for s in states)
    on = sum(1 for j in joins if not j.via)
    as_of = now.tz_convert(LONDON).strftime("%H:%M on %A %-d %B")
    e = html.escape
    end = end_said(stem)
    into = (f" to the {e(stem.into)}" if end.startswith("Meets") else " to the sea" if end == "Reaches the sea"
            else f", then {e(stem.into)}" if stem.into else "")
    tiles = [
        ("Spilling now", f"{n_dis}", f"of {len(joins)} overflows were discharging at {now.tz_convert(LONDON).strftime('%H:%M')}."
         if joins else "No storm overflow on this river in the companies' lists."),
        ("Spilled in the last 48 hours", f"{n_rec}", "stopped since, by the companies' live feeds."),
        ("Storm overflows", f"{len(joins)}", f"{on} on the river itself, {len(joins) - on} up the streams that feed it, within {config.MAX_UPSTREAM_KM:.0f} km."),
        ("No current reading", f"{n_none}", "offline, out of date or not in a live feed, so a spill there would not show here."),
    ]
    tile_html = "".join(f'<section class="wt"><h2 class="wt-name">{e(h)}</h2><p class="wt-face"><span class="fig">{f}</span>'
                        f'<span class="say">{e(s)}</span></p></section>' for h, f, s in tiles)
    spilled = sorted((j for j in joins if live_state(j) in ("discharging", "recent")),
                     key=lambda j: (live_state(j) != "discharging", j.km))
    items = []
    for j in spilled:
        plain, said = overflow_said(j, now)
        said = f'{said} {water_said([w for w in water if w["site_id"] == j.site_id], stem)}'.rstrip()
        name = (f'<a href="overflow/{e(j.site_id)}/">{e(plain)}</a>' if j.site_id in overflow_pages else e(plain))
        dot = "dis" if live_state(j) == "discharging" else "rec"
        items.append(f'<li><span class="dot dot-{dot}" aria-hidden="true"></span><b>{name}</b> {e(said)}</li>')
    FIRST = 10
    more = (f'<details class="more"><summary>The other {len(items) - FIRST}</summary><ul class="ovs">{"".join(items[FIRST:])}</ul></details>'
            if len(items) > FIRST else "")
    spill_list = (f'<ul class="ovs">{"".join(items[:FIRST])}</ul>{more}' if items else
                  '<p>None of its monitored overflows reported a spill in the last 48 hours.</p>')
    pl_items = []
    for p in sorted(places, key=lambda p: p["km"]):
        cells = "".join(
            f'<span class="d"><span class="dn">{e(d["day"])}</span><span class="bar" style="background:{LEVEL_COLOUR.get(d["level"], "#c9d2d6")}"></span>'
            f'<span class="dw" style="color:{LEVEL_WORD.get(d["level"], "#56666f")}">{e(d["level"].capitalize() if d["level"] in LEVEL_COLOUR else "No level")}</span></span>'
            for d in p.get("days", []))
        pl_items.append(f'<li><a href="spot/{e(p["id"])}/">{e(p["name"])}</a> <span class="pkm">{km_said(p["km"])} down</span>'
                        f'<div class="days">{cells}</div></li>')
    places_html = ('<p class="rl-note">Sewage spill risk by day, the forecast at each place, not along the water between them. '
                   f'Low risk is the forecast for sewage pollution, not a safety check.</p><ul class="pls">{"".join(pl_items)}</ul>'
                   if pl_items else "<p>No listed place on this river yet.</p>")
    svg = river_line_svg(stem, joins, water, places, tribs, now) + river_line_svg(stem, joins, water, places, tribs, now, narrow=True)
    unsure_key = ('<span><i class="k-wu"></i>Where it may be, if the feed gave no stop time</span>'
                  if any(w["from_km"] is not None and not w["sure"] for w in water) else "")
    head = stem.title or stem.name
    title = f"{head}: sewage overflows and spills today"
    desc = (f"{head}: {len(joins)} storm overflows on the river and the streams that feed it, "
            f"{n_dis} discharging and {n_rec} more spilled in the last 48 hours at {as_of}, with where that water may be.")
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="../../"><title>{e(title)} · SwimSignal</title><meta name="description" content="{e(desc)}">
<link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="page.css"><link rel="preload" href="fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>{RIVER_CSS}</style></head>
<body class="wide"><header class="top"><a class="brand" href="./">{BRAND_SVG}SwimSignal</a><nav aria-label="Site"><a href="index.html?map=1">Map</a><a href="plan/">Plan a swim</a><a href="saved/">Saved places</a><a href="about.html">About</a></nav></header>
<main class="doc wide">
<div class="opening"><div><h1>{e(head)}</h1>
<p class="dateline">{(e(stem.welsh) + " in Welsh · ") if stem.welsh else ""}River · {km_said(stem.length_km)} from the top{into} · updated {e(as_of)}</p>
<p>Every storm overflow on the {e(stem.name)} and up the streams that feed it, which of them spilled in the last 48 hours, and where that water may be now. Spills are as the water companies' live feeds report them.</p>
</div></div>
<div class="wt-grid">{tile_html}</div>
<section class="rv"><h2>Down the river</h2>
<p class="rl-note">{e(NOTICE)} It moves at the forecast's {config.RIVER_VELOCITY_MS * 3.6:.2f} km an hour and fades as bacteria die off.</p>
<div class="rl-sec">{svg}
<p class="key"><span><i class="k-dis"></i>Discharging</span><span><i class="k-rec"></i>Spilled in the last 48 hours</span><span><i class="k-q"></i>No spill in 48 hours</span><span><i class="k-u"></i>No current reading</span><span><i class="k-w"></i>Where spill water may be now</span>{unsure_key}</p>
</div></section>
<section class="rv"><h2>Overflows that spilled in the last 48 hours</h2>{spill_list}</section>
<section class="rv"><h2>Places on the {e(stem.name)}</h2>{places_html}</section>
<p class="small">River network: OS Open Rivers, contains OS data © Crown copyright and database right. Overflow spills: the water companies' live feeds via the National Storm Overflow Hub. A spill not in a feed, or at an overflow with no current reading, does not show. Farm runoff and other sources are not counted. This page is not a test of the water.</p>
</main>
{foot}
</body></html>
"""


BRAND_SVG = ('<svg viewBox="0 0 512 512" aria-hidden="true"><rect width="512" height="512" fill="#0f5a61"/>'
             '<path d="M430-20C330 110 470 230 300 290S110 380 190 540" fill="none" stroke="#5CC2B5" stroke-width="70" stroke-linecap="round"/>'
             '<circle cx="318" cy="138" r="38" fill="#F08A4B"/><circle cx="165" cy="358" r="46" fill="none" stroke="#fff" stroke-width="22"/></svg>')

RIVER_CSS = """
/* The tiles: water.html's (an English beach's tiles), so a river page's tiles are a beach page's. */
:root { --river:#b9d3dc; --veryhigh:#c2302f; --ov-quiet:#5b6470; --ov-none:#7b848c; }
.wt-grid { --radius-tile:18px; --fs-fig:30px; display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:12px; margin:0 0 8px; }
@media (min-width: 620px) { .wt-grid { grid-template-columns:repeat(4, minmax(0, 1fr)); margin-top:8px; } }
section.wt { position:relative; display:flex; flex-direction:column; gap:6px; min-width:0; padding:14px 16px 16px;
  background:var(--card); border:1px solid var(--line); border-radius:var(--radius-tile); }
main.doc.wide section.wt > h2.wt-name { margin:0; padding:0; border:0; font:400 var(--fs-note)/1.3 var(--font-text);
  letter-spacing:0; color:var(--muted); }
p.wt-face { display:grid; gap:4px; margin:0; }
.wt-face .fig { font-size:var(--fs-fig); font-weight:700; letter-spacing:-.02em; line-height:1.1; font-variant-numeric:tabular-nums; }
.wt-face .say { font-size:var(--fs-note); line-height:1.4; color:var(--muted); }
/* The river line: the river top to bottom, to scale; marks as the map's (preview.css: --veryhigh, --ov-quiet, --ov-none)
   and spill water as the spill map draws it (plume.js: the brick line, fading as it ages). */
.rl-sec { margin-top:12px; padding:16px 18px; background:var(--card); border:1px solid var(--line); border-radius:18px; }
.rl.rl-n { display:none; } @media (max-width: 619px) { .rl.rl-w { display:none; } .rl.rl-n { display:block; } .rl-sec { padding:14px 12px; } }
.rl { width:100%; max-width:720px; height:auto; display:block; margin:6px auto 0; font-family:var(--font-text); }
.rl .river { stroke:var(--river); stroke-width:7; stroke-linecap:round; } .rl .tidal { stroke:var(--river); stroke-width:7; stroke-dasharray:2 5; }
.rl .water { stroke:var(--veryhigh); stroke-width:7; stroke-linecap:butt; }
.rl .tick { stroke:var(--line); } .rl .km { font-size:12px; fill:var(--muted); }
.rl .lead { stroke:var(--line); fill:none; } .rl .trib { font-size:13px; fill:var(--muted); }
.rl .ov-q { fill:var(--ov-quiet); } .rl .ov-u { fill:var(--card); stroke:var(--ov-none); stroke-width:1.3; stroke-dasharray:2 1.5; }
.rl .ov-dis { fill:var(--veryhigh); stroke:var(--card); stroke-width:2; } .rl .ov-rec { fill:var(--card); stroke:var(--veryhigh); stroke-width:2.4; }
.rl .ovl { font-size:13px; font-weight:600; fill:var(--ink); }
.rl .place { fill:var(--card); stroke:var(--brand); stroke-width:3; } .rl .pl { font-size:15px; font-weight:700; fill:var(--ink); }
.rl a:hover .pl, .rl a:focus .pl { fill:var(--brand); text-decoration:underline; } .rl .lv { font-size:13px; font-weight:600; }
.rl-note { font-size:var(--fs-note); color:var(--muted); margin:0; max-width:640px; }
.key { font-size:13px; color:var(--muted); display:flex; flex-wrap:wrap; gap:6px 16px; align-items:center; margin:10px 0 0; }
.key span { display:inline-flex; align-items:center; gap:6px; }
.key i { display:inline-block; width:11px; height:11px; border-radius:50%; box-sizing:border-box; }
.k-dis { background:var(--veryhigh); } .k-rec { border:2.4px solid var(--veryhigh); } .k-q { background:var(--ov-quiet); width:7px !important; height:7px !important; }
.rl .water.unsure { stroke-dasharray:6 5; }
.k-u { border:1.3px dashed var(--ov-none); } .k-w { background:var(--veryhigh); border-radius:2px !important; width:18px !important; height:6px !important; opacity:.7; }
.k-wu { width:18px !important; height:6px !important; border-radius:0 !important; opacity:.7;
  background:repeating-linear-gradient(90deg, var(--veryhigh) 0 6px, transparent 6px 10px); }
details.more summary { cursor:pointer; color:var(--brand); font-weight:600; padding:8px 0; }
.ovs, .pls { list-style:none; padding:0; margin:8px 0; }
.ovs li { padding:10px 0; border-top:1px solid var(--line); font-size:var(--fs-note); line-height:1.45; }
.ovs li b { font-weight:600; } .ovs .dot { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:8px; box-sizing:border-box; }
.dot-dis { background:var(--veryhigh); } .dot-rec { border:2.4px solid var(--veryhigh); }
.pls li { padding:12px 0; border-top:1px solid var(--line); } .pls a { font-weight:700; } .pkm { color:var(--muted); font-size:var(--fs-note); margin-left:6px; }
.days { display:grid; grid-template-columns:repeat(5, minmax(0, 1fr)); gap:10px; margin-top:8px; max-width:560px; }
.d { display:flex; flex-direction:column; gap:3px; } .dn { font-size:13px; color:var(--muted); } .bar { height:6px; border-radius:3px; }
.dw { font-size:13px; font-weight:600; }
"""


# --------------------------------------------------------------------------- the pages, for the build and the script

# Two rivers share a name: the usual way of telling them apart, by one of their listed places. A stand-in; all rivers
# would need a rule (the county the river reaches the sea or another river in, from OS Open Names).
QUALIFIER = {"avon-warleigh-weir": "Bristol", "avon-barton-farm": "Bristol", "bw-ukj3308-19001": "Hampshire",
             "bw-ukk1500-19002": "Hampshire", "osm-wye-chee-dale": "Derbyshire"}
LIVE_COLS = ["status", "data_state", "has_live", "latest_event_start", "latest_event_end", "site_name", "company"]
FOLDER = "river"
LEVELS_JS = Path(__file__).with_name("river_page_levels.cjs")   # the places' levels by levels.js, in Node


def live_table(geo: dict) -> pd.DataFrame:
    """Each overflow's live state, by site id, from a build's overflows.geojson."""
    df = pd.DataFrame([f["properties"] for f in geo.get("features", [])])
    if df.empty:
        return pd.DataFrame(columns=LIVE_COLS)
    df = df.drop_duplicates("site_id").set_index("site_id")
    for c in LIVE_COLS:
        if c not in df:
            df[c] = None
    for c in ("latest_event_start", "latest_event_end"):
        df[c] = pd.to_datetime(df[c], utc=True, errors="coerce")
    return df[LIVE_COLS]


def with_live(table: pd.DataFrame, live: pd.DataFrame) -> pd.DataFrame:
    """The overflow table (each overflow's link and place on it) with the live columns in place of its own: only the
    overflows in both."""
    return table.drop(columns=[c for c in LIVE_COLS if c in table.columns]).join(live, on="site_id", how="inner")


class Spills:
    """Each overflow's reported spills, as the catchment replay reads them (replay.spill_intervals), from a build's poll
    history (live_history.parquet, with first_fetched_at), its current poll (live_latest.parquet) and its company's poll
    gaps in the window (poll_log.parquet), then closed where the feed shows a stop (close_spills)."""

    HISTORY_COLS = ["site_id", "status", "status_start", "latest_event_start", "latest_event_end", "fetched_at", "first_fetched_at"]

    def __init__(self, history: pd.DataFrame, latest: pd.DataFrame, poll_log: pd.DataFrame | None, sites: set[str],
                 now: pd.Timestamp):
        from dipcast import replay
        self.replay, self.now = replay, now
        history = history[pd.to_datetime(history["fetched_at"], utc=True) <= now]   # a later poll is not this build's
        self.by_site = replay.group_history(history[[c for c in self.HISTORY_COLS if c in history.columns]], sites)
        self.current = {str(r["site_id"]): r for r in latest.to_dict("records")}
        since = now - pd.Timedelta(hours=config.RECENT_SPILL_HOURS)
        self.coverage = replay.poll_coverage(poll_log, set(latest["company"].dropna()), since, now)

    @classmethod
    def read(cls, history: Path, latest: Path, poll_log: Path, sites: set[str], now: pd.Timestamp) -> Spills | None:
        """From the three files; None when the history or the current poll is missing (then only each overflow's
        latest event is known)."""
        if not (history.is_file() and latest.is_file()):
            return None
        h = pd.read_parquet(history)
        return cls(h, pd.read_parquet(latest), pd.read_parquet(poll_log) if poll_log.is_file() else None, sites, now)

    def of(self, site_id: str, row: dict) -> list[dict]:
        current = self.current.get(site_id, row)
        gaps = self.replay._gap_spans(self.coverage.get(current.get("company")))
        rows = self.by_site.get(site_id) or []
        return close_spills(self.replay.spill_intervals(rows, current, self.now, gaps), [*rows, current])


def plan_rivers(net: RiverNetwork, eidx, names, levels: dict, say: Callable[[str], None] = lambda _: None) -> list[tuple[Stem, list[str]]]:
    """The rivers to write, each with its listed places, from `levels` ({id: {name, river, kind, lat, lon, trial, ...}},
    river_page_levels.cjs). A river starts from its listed places: each place on a river snaps to the nearest link that
    carries the river's English name within PLACE_SNAP_M, the places are grouped by the river they reach (two rivers
    can share a name), and a group whose places all lie near a longer group's stem is that river (a braided side
    channel). Places in the Scotland trial are left out: Scottish Water's overflows join the overflow table only with
    the trial on, and their spills are not in the poll history. Titles are qualified only when two rivers share a name;
    slugs are unique."""
    english = pd.Series(names).reindex(net.links.index)
    welsh = welsh_names(net)
    by_river: dict[str, list[tuple[str, dict]]] = {}
    for k, v in levels.items():
        if v.get("kind") == "river" and v.get("river") and v.get("trial") != "scotland":
            by_river.setdefault(v["river"], []).append((k, v))
    out, used = [], set()
    for name in sorted(by_river):
        named = net.links[english == name]
        snaps = {}
        for k, v in by_river[name]:
            pt = Point(*lonlat_to_bng(v["lon"], v["lat"]))
            idx = named.sindex.nearest(pt, return_all=False, max_distance=PLACE_SNAP_M) if not named.empty else None
            if idx is None or idx.shape[1] == 0:
                say(f"{name}: {k} is not within {PLACE_SNAP_M / 1000:.1f} km of a link of that name")
                continue
            snaps[k] = named.index[idx[1, 0]]
        groups: list[tuple[set[str], list[str]]] = []
        for k, lid in snaps.items():
            g = next((g for g in groups if lid in g[0]), None)
            if g is None:
                g = (grow_river(net, eidx, names, river_component(net, eidx, names, lid)), [])
                groups.append(g)
            g[1].append(k)
        stems = [main_stem(net, eidx, names, c, name) for c, _ in groups]
        kept: list[int] = []
        for i in sorted(range(len(groups)), key=lambda i: -stems[i].length_km):
            host = next((j for j in kept if all(place_km(net, stems[j], levels[k]["lon"], levels[k]["lat"], eidx) is not None
                                                for k in groups[i][1])), None)
            if host is None:
                kept.append(i)
            else:
                groups[host][1].extend(groups[i][1])
        for i in kept:
            keys, stem = groups[i][1], stems[i]
            qual = next((QUALIFIER[k] for k in keys if k in QUALIFIER), None) if len(kept) > 1 else None
            stem.title = f"{name} ({qual})" if qual else name
            if slug(stem.title) in used:   # two rivers of the name and no qualifier: the first place names it
                qual = re.sub(rf"^{re.escape(name)}(,| at)\s*", "", levels[keys[0]]["name"])
                stem.title = f"{name} ({qual})"
            stem.welsh, stem.slug = welsh.get(name), slug(stem.title)
            if stem.slug in used:
                continue
            used.add(stem.slug)
            out.append((stem, keys))
    return out


def places_on(net: RiverNetwork, eidx, stem: Stem, levels: dict) -> list[dict]:
    """The listed places on the river's stem, each with its km from the top and its levels, its name less the river's."""
    name, out = stem.name, []
    for k, v in levels.items():
        if v.get("kind") != "river" or v.get("river") != name or v.get("trial") == "scotland":
            continue
        km = place_km(net, stem, v["lon"], v["lat"], eidx)
        if km is None:
            continue
        short = re.sub(rf"^{re.escape(name)}(,| at| in)\s*|,\s*{re.escape(name)}$", "", v["name"])
        short = re.sub(rf"^{re.escape(name.removeprefix('River '))} at\s+", "", short)
        out.append(dict(id=k, name=short, km=km, level=v.get("level"), days=v.get("days", [])))
    return out


def build_pages(out: Path, net: RiverNetwork, table: pd.DataFrame, levels: dict, now: pd.Timestamp, overflow_pages: set[str],
                foot: str, wrap: Callable[[str, str], str], spills: Spills | None = None,
                say: Callable[[str], None] = lambda _: None) -> list[dict]:
    """Write out/river/<slug>/index.html for every river with a listed place, and return a row for each page written:
    {slug, title, river, km, into, overflows, states, places (ids), spills_in_window, water}. `table` is the overflow
    table with the live columns (with_live); `wrap(html, slug)` adds the site's header, share tags and counter."""
    eidx, names = edge_index(net), _names(net)
    rows = []
    for stem, _ in plan_rivers(net, eidx, names, levels, say):
        joins = overflow_joins(net, eidx, names, stem, table)
        if spills is not None:
            for j in joins:
                j.spills = spills.of(j.site_id, j.row)
        mark_recent(joins, now)
        water = spill_water(joins, stem, now)
        tribs = tributaries(net, eidx, names, stem)
        places = places_on(net, eidx, stem, levels)
        d = out / FOLDER / stem.slug
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(wrap(page(stem, joins, water, places, tribs, now, overflow_pages, foot), stem.slug))
        states = Counter(live_state(j) for j in joins)
        rows.append(dict(slug=stem.slug, title=stem.title or stem.name, river=stem.name, km=round(stem.length_km, 1),
                         into=stem.into, overflows=len(joins), on_river=sum(1 for j in joins if not j.via), states=dict(states),
                         places=[p["id"] for p in places], tributaries=len(tribs),
                         spills_in_window=sum(len(window_spills(j, now)) for j in joins if live_state(j) in ("discharging", "recent")),
                         water=[w for w in water if w["from_km"] is not None or w["eta_h"] is not None]))
        say(f"{stem.title}: {stem.length_km:.0f} km into {stem.into}, {len(joins)} overflows {dict(states)}, {len(places)} places")
    return rows


def index(rows: list[dict]) -> dict:
    """river/index.json: each listed place's river page, {"places": {place id: [slug, title]}}, for the place page's
    link (preview/app.js, riverLink)."""
    return {"places": {pid: [r["slug"], r["title"]] for r in rows for pid in r["places"]}}
