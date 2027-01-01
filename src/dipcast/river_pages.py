"""River pages: one page for a river, from its top down to the water it runs into (draft, December 2026).

A listed place shows the overflows upstream of one point. A river page shows the whole river: every monitored
overflow on it and within config.MAX_UPSTREAM_KM up the streams that feed it, which of them spilled in the last
config.RECENT_SPILL_HOURS, where the water from those spills may be now, and the listed places along it. Nothing here
fetches weather or forecasts: the network, the overflow table and the live feed's state are enough.

The river is the network's own: links that carry the same `watercourse_name` and touch, starting from a seed link
(a listed place on it, or the overflows on it: plan_rivers), so a different River Avon elsewhere is never joined in;
pieces of one river that OS names otherwise between are joined (join_pieces). Its main stem runs from the mouth up,
taking at each fork the arm with most of the river itself above it (_arm). Distances are along the stem, in km from
the top. Two rivers of one name are told apart by the city or town on each (place_name).

The forecast along the river is the tap-any-river forecast's (anypoint.js), worked out at build time in Node for points
down the stem (river_page_forecast.cjs, run_along) from the files the build wrote under data/anypoint/.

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
import json
from functools import lru_cache
import math
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from shapely.geometry import Point

from dipcast import config, river_passport, york_page
from dipcast.network.rivers import RiverNetwork, bng_to_lonlat, lonlat_to_bng
from dipcast.overflow_names import overflow_names

LONDON = ZoneInfo("Europe/London")
NOTICE = "A model estimate of where water from reported spills may be, not a measurement of pollution."
TRIBUTARY_MIN_KM = 15.0    # a stream is named on the river line when this much network runs into it
PLACE_SNAP_M = 1500.0      # a listed place joins the river when it is this near a stem link
ROOT = "https://swimsignal.co.uk/"   # the site's address, for the page's structured data (the build passes its own)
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
    end_kind: str = "meets"          # meets (another river) | runs (on, under another name) | sea | unknown (at_sea)
    middle: tuple[float, float] | None = None   # (lon, lat) halfway down the main stem
    near: str | None = None          # the city or town it is told apart by, when two rivers share the name (place_name)
    on_links: int = 0                # monitored overflows on the river's own links (MIN_OVERFLOWS)


@dataclass
class Join:
    site_id: str
    km: float                        # where its water reaches the stem
    to_stem_m: float                 # from the overflow to that point (0 on the stem)
    via: str | None                  # the stream it is on, when not the river itself
    row: dict = field(default_factory=dict)
    spills: list[dict] | None = None   # its reported spills (replay.spill_intervals); None without the poll history


# How an overflow comes to be on a page, said on every river page (docs/RIVER-MOUTH-AUDIT-2026-12.md: 24 overflows the
# companies name for a river are left off it because their position matches a different stream, 6 of them probably wrongly).
PLACED_NOTE = ("Each overflow is put on the river map at the position its company gives. Where streams meet, a few may "
               "be on the wrong river, or missing from this page.")

@dataclass(frozen=True)
class Possible:
    """An overflow that may discharge into a page's stream but is not placed on it (POSSIBLY_CONNECTED)."""
    site_id: str
    feed: str      # the receiving water in the company's live feed, as given there
    returns: str   # the receiving water in the Environment Agency's annual returns, with the years
    map: str       # how far its position on record is from the stream the map puts it on, and from this one if known


# Six overflows the river-mouth audit judged probably on a page's stream, though their position puts them on another
# (docs/river-mouth-audit-2026-12/uncertain_exclusions_recheck.csv, "probable false negative"; the sources are in
# conflict_evidence.csv). Ethan, 20 December 2026: include them "only in a distinctly labelled 'possibly connected;
# placement unverified' section with source and uncertainty, separate from confirmed counts and forecasts, and never
# assert a verified join". They are not joined: no count, state, list, drawing, forecast or summary row uses them, and
# they stay wherever the map puts them now. The other 40 uncertain placements are not listed here.
POSSIBLE_FEED_READ = "20 December 2026"   # when the feed's receiving water below was read
POSSIBLY_CONNECTED: dict[str, tuple[Possible, ...]] = {
    "aller-brook": (
        Possible("SBB00719", "THE ALLER BROOK (S)", "THE ALLER BROOK (S) in each year, 2021 to 2025",
                 "541 m from Blatchford Brook, the nearest stream on the river map, so the map puts it there"),
        Possible("SBB00859", "THE ALLER BROOK (S)", "THE ALLER BROOK (S) in each year, 2021 to 2025",
                 "153 m from the River Lemon and 999 m from the Aller Brook, so the map puts it on the River Lemon"),
    ),
    "coxhoe-beck": (
        Possible("NWL01008", "Coxhoe Beck", "COXHOE BECK in each year, 2021 to 2025",
                 "28 m from an unnamed stream and 1,341 m from Coxhoe Beck, so the map puts it on the unnamed stream"),
    ),
    "savick-brook": (
        Possible("UUP02221", "Savick Brook", "Savick Brook in 2023, 2024 and 2025 (2022: TBC)",
                 "28 m from the River Ribble, so the map puts it there"),
    ),
    "shirtcliff-brook": (
        Possible("YWS00835", "Shirtcliff Brook", "SHIRTCLIFF BROOK in each year, 2021 to 2025",
                 "1,439 m from Shire Brook, the nearest stream on the river map, so the map puts it there"),
        Possible("YWS00872", "Shirtcliff Brook", "TRIB OF SHIRTCLIFF BROOK (a stream that runs into it) in each year, 2021 to 2025",
                 "975 m from Shire Brook, the nearest stream on the river map, so the map puts it there"),
    ),
}


def possible_status(row: dict | None, now: pd.Timestamp) -> str:
    """A possibly connected overflow's status, as its company's feed gave it at the page's update. Fails closed: it is
    "not discharging" only on a live reading (data state live: the feed updated within 6 hours of the poll); a
    discharge is the company's status for that overflow, never said to reach this river."""
    if not row:
        return "Not in this update's list of overflows with a live feed."
    co = row.get("company") or "The company"
    live = bool(row.get("has_live")) and row.get("data_state") == "live" and row.get("status") in (0, 1)
    if not live:
        said = f"No current reading from the live feed from {co} at this page's update."
    elif row.get("status") == 1:
        return (f"At this page's update, the live feed from {co} gave this overflow as discharging. "
                "Where its water goes is not confirmed.")
    else:
        said = f"At this page's update, the live feed from {co} gave this overflow as not discharging."
    end = _t(row.get("latest_event_end"))
    return f"{said} Its last reported spill ended {when(end, now)}." if end is not None and end <= now else said


def possible_section(stem_slug: str, stem_name: str, rows: dict[str, dict], now: pd.Timestamp,
                     overflow_pages: set[str]) -> str:
    """The page's "Possibly connected; placement unverified" section (POSSIBLY_CONNECTED), or "" for a river with none.
    `rows` is each overflow's row in the build's table, by site id."""
    got = POSSIBLY_CONNECTED.get(stem_slug, ())
    if not got:
        return ""
    e = html.escape
    one = len(got) == 1
    items = []
    for p in got:
        row = rows.get(p.site_id)
        plain = said_name((row or {}).get("site_name"), p.site_id)
        name = f'<a href="overflow/{e(p.site_id)}/">{e(plain)}</a>' if p.site_id in overflow_pages else e(plain)
        co = f" ({e(row['company'])})" if row and row.get("company") else ""
        items.append(f"<li><b>{name}</b>{co}. The company's live feed gives where it discharges as \"{e(p.feed)}\"; the annual "
                     f"returns give {e(p.returns)}. Its position on record is {e(p.map)}. {e(possible_status(row, now))}</li>")
    it, its, verb = ("This overflow", "its", "it is") if one else ("These overflows", "their", "they are")
    return (f'<section class="rv" id="possible"><h2>Possibly connected; placement unverified</h2>'
            f'<p class="rl-note">{it} may discharge into the {e(stem_name)}: {its} company\'s live feed names the '
            f"{e(stem_name)} as {its} receiving water. But {its} position on record is nearer another stream, so "
            f"{verb} not counted on this page: not in the figures above, the river line, the list of spills, the "
            f"forecast or the places' levels. {'It' if one else 'They'} may not reach the {e(stem_name)}. Sources: the "
            f"company's live feed, read on {POSSIBLE_FEED_READ}, and the company's annual returns to the Environment "
            f'Agency for the years given.</p><ul class="ovs">{"".join(items)}</ul></section>')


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
        for n in sorted(t for t in tails if not any(g.edges[t, s]["link"] in comp for s in g.successors(t))):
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
        for n in sorted(h for h in heads if not any(g.edges[p, h]["link"] in comp for p in g.predecessors(h))):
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


ARM_TIE_M = 1000.0   # arms whose own river above differs by less than this are told apart by the network above them


def _own_above(g, eidx, comp: set[str], lid: str) -> float:
    """Metres of the river's own links (comp) at and above a link."""
    seen, stack, total = {lid}, [lid], 0.0
    while stack:
        x = stack.pop()
        total += eidx[x][2]
        u = eidx[x][0]
        for p in g.predecessors(u):
            y = g.edges[p, u]["link"]
            if y in comp and y not in seen:
                seen.add(y)
                stack.append(y)
    return total


def _arm(g, eidx, comp: set[str], arms: list[str], up: dict) -> str:
    """The arm the main stem takes at a fork: the one with the most of the river itself above it, and where two are
    within ARM_TIE_M of that (a braid), the one with the most network above it. Network alone is not enough once
    pieces of an estuary are joined (join_pieces): an estuary reach can carry other rivers' network."""
    if len(arms) == 1:
        return arms[0]
    own = {a: _own_above(g, eidx, comp, a) for a in arms}
    top = max(own.values())
    return max((a for a in arms if own[a] >= top - ARM_TIE_M), key=lambda a: up.get(eidx[a][0], 0.0) + eidx[a][2])


BATHING_POINTS = config.ROOT / "data" / "raw" / "bathing_water_points.json"
INLAND_BATHING = config.ROOT / "data" / "raw" / "bathing_waters_inland.json"


@lru_cache(maxsize=1)
def shore_points() -> tuple[tuple[float, float], ...]:
    """Every coastal bathing water's sampling point in England, in British National Grid metres: the EA samples them on
    the beach, so each marks the shore. The inland bathing waters (bathing_waters_inland.json) are left out. Empty if
    either file cannot be read, which leaves the tidal links as the only sign of the sea."""
    try:
        pts = json.loads(BATHING_POINTS.read_text())["england"]
        inland = {w.get("id") for w in json.loads(INLAND_BATHING.read_text()) if isinstance(w, dict)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ()
    from pyproj import Transformer
    to = Transformer.from_crs(4326, 27700, always_xy=True)
    return tuple(to.transform(lon, lat) for k, (lat, lon) in sorted(pts.items()) if k not in inland)


def at_sea(net: RiverNetwork, nodes: set[str], shore: tuple[tuple[float, float], ...] | None = None) -> set[str]:
    """Which of these end nodes (no link out) are at the sea. The network's own rule (network/fixes.sea_ends): a tidal
    link flows into the node, or a tidal link is within fixes.COAST_M (2 km). And, at the same distance, a coastal
    bathing water's sampling point (shore_points): short streams that run onto a beach often have no tidal link drawn
    (the Sid at Sidmouth, the Lim at Lyme Regis, Dawlish Water). A river that ends anywhere else stops because the map
    data has no channel below it (a culvert, a gap, a link drawn the wrong way), not because it reaches the sea: the
    Medlock in Manchester, the Wheelock and Sketchley Brook said "Reaches the sea" until December 2026.

    Checked on 20 December 2026 on the 98 river pages that said "Reaches the sea": 72 end with no link out and a tidal
    link within 2 km; 9 run on into a tidal channel with no name (end_said's tidal reach, unchanged); 17 end with no link
    out and no tidal link within 2 km. Of those 17, 8 coastal streams end within 1.9 km of a coastal bathing water point
    and 9 inland ones are 36 km or more from one (and 13 km or more from a tidal link). docs/DESIGN.md, "Where a river
    ends"."""
    from dipcast.network import fixes
    g = net.graph
    ends = {n for n in nodes if n in g and g.out_degree(n) == 0}
    sea = {n for n in ends if any(g.edges[p, n].get("form") == "tidalRiver" for p in g.predecessors(n))}
    rest = sorted(ends - sea)
    if not rest:
        return sea
    import geopandas as gpd
    from shapely.geometry import Point
    last = net.links.drop_duplicates("end_node").set_index("end_node").geometry
    rest = [n for n in rest if n in last.index]
    pts = gpd.GeoSeries([Point(last.loc[n].coords[-1]) for n in rest], crs=27700)
    tidal = net.links[net.links["form"] == "tidalRiver"]
    if len(tidal) and len(pts):
        hit = tidal.sindex.nearest(pts, return_all=False, max_distance=fixes.COAST_M)
        sea |= {rest[i] for i in set(hit[0].tolist())}
    shore = shore_points() if shore is None else shore
    if shore and len(pts):
        beach = gpd.GeoSeries([Point(x, y) for x, y in shore], crs=27700)
        hit = beach.sindex.nearest(pts, return_all=False, max_distance=fixes.COAST_M)
        sea |= {rest[i] for i in set(hit[0].tolist())}
    return sea


def main_stem(net: RiverNetwork, eidx, names, comp: set[str], name: str, sea: set[str] | None = None) -> Stem:
    """The river's main stem, source to mouth. `sea`: the end nodes known to be at the sea (at_sea); left out, a river
    that ends with no link below is checked on its own."""
    g = net.graph
    up = net.upstream_m

    def below(v):   # same-name links leaving node v
        return [g.edges[v, s]["link"] for s in g.successors(v) if g.edges[v, s]["link"] in comp]

    mouths = sorted(lid for lid in comp if not below(eidx[lid][1]))
    # the most network above it; two outlets into one node (the Blackwater, the Wheelock) by the river's own length
    # above each, then by id, so that every build picks the same
    mouth = max(mouths, key=lambda lid: (up.get(eidx[lid][1], 0.0), _own_above(g, eidx, comp, lid) if len(mouths) > 1 else 0.0))
    stem, lid = [mouth], mouth
    while True:
        u = eidx[lid][0]
        arms = [g.edges[p, u]["link"] for p in g.predecessors(u) if g.edges[p, u]["link"] in comp]
        arms = [a for a in arms if a not in stem]
        if not arms:
            break
        lid = _arm(g, eidx, comp, arms, up)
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
    if not nxt:
        kind = "sea" if end in (sea if sea is not None else at_sea(net, {end})) else "unknown"
    else:
        kind = "meets" if joins_bigger else "runs"
    return Stem(name=name, links=stem, node_km=node_km, length_km=km, comp=comp, into=into, tidal_from_km=tidal,
                end_kind=kind)


def stem_entries(net: RiverNetwork, stem: Stem) -> list[str]:
    """The stem nodes whose water runs on down the stem: the upper end of each stem link, so every stem node but the
    mouth. Water that reaches the mouth node from elsewhere is in the river below, not in this one: the Ouse at Cawood
    meets the Wharfe's last link there, and the York overflows' water passes the Wharfe's mouth without entering it
    (corrected 20 December 2026, docs/DESIGN.md, "Every river")."""
    g, links = net.graph, set(stem.links)
    return [n for n in stem.node_km if any(g.edges[n, s]["link"] in links for s in g.successors(n))]


def stem_mouth(net: RiverNetwork, stem: Stem) -> str | None:
    """The node at the foot of the stem's last link."""
    g = net.graph
    return next((n for n in stem.node_km if any(g.edges[p, n]["link"] == stem.links[-1] for p in g.predecessors(n))), None) if stem.links else None


def own_arm_to_mouth(stem: Stem, lid: str, v: str, mouth: str | None) -> bool:
    """A link of the river's own, off the stem, that ends at the mouth: an arm of it (one of the Medlock's does). Its water
    is the river's at the mouth; any other link that ends there is the river below's."""
    return v == mouth and lid in stem.comp and lid not in stem.links


def up_to_stem(net: RiverNetwork, stem: Stem, max_m: float) -> dict[str, tuple[float, str]]:
    """Every node whose water enters the river within max_m: node -> (metres down to the stem, the stem node it reaches
    first). Water enters at a node where a stem link leaves it (stem_entries), and at the mouth only down one of the
    river's own links (an arm of it that ends there, as one of the Medlock's does); other water at the mouth node is in
    the river below. One search up the network from the whole stem at once, in place of a walk down from every overflow
    near the river (973,000 walks for the 496 rivers of 14 December 2026, two thirds of the time)."""
    import heapq
    g = net.graph
    entries = stem_entries(net, stem)
    best = {n: (0.0, n) for n in entries}
    heap = [(0.0, n, n) for n in entries]
    mouth = stem_mouth(net, stem)
    for p in (g.predecessors(mouth) if mouth is not None else ()):
        e = g.edges[p, mouth]
        if own_arm_to_mouth(stem, e["link"], mouth, mouth) and e["length"] <= max_m and e["length"] < best.get(p, (math.inf,))[0]:
            best[p] = (e["length"], mouth)
            heapq.heappush(heap, (e["length"], p, mouth))
    while heap:
        d, n, s = heapq.heappop(heap)
        if d > best[n][0]:
            continue
        for p in g.predecessors(n):
            nd = d + g.edges[p, n]["length"]
            if nd <= max_m and nd < best.get(p, (math.inf,))[0]:
                best[p] = (nd, s)
                heapq.heappush(heap, (nd, p, s))
    return best


def overflow_joins(net: RiverNetwork, eidx, names, stem: Stem, overflows: pd.DataFrame,
                   max_km: float = config.MAX_UPSTREAM_KM) -> list[Join]:
    """Each overflow whose water enters the stem within max_km along the network, and where: on the stem, its own place
    on it; up a stream, the first stem node its water runs on down the stem from (up_to_stem). An overflow whose water
    only reaches the mouth, down the river the stem runs into, is not counted."""
    stem_links = set(stem.links)
    up = up_to_stem(net, stem, max_km * 1000)
    mouth = stem_mouth(net, stem)

    def below(lid):   # (metres from the link's foot to the stem, the stem node), or None when its water does not enter
        v = eidx[lid][1]
        return up.get(v) or ((0.0, mouth) if own_arm_to_mouth(stem, lid, v, mouth) else None)

    ov = overflows[overflows["link_id"].map(lambda lid: isinstance(lid, str) and lid in eidx and (lid in stem_links or below(lid) is not None))]
    out = []
    for r in ov.to_dict("records"):
        lid = r["link_id"]
        u, v, length = eidx[lid]
        frac = float(r["frac"]) if pd.notna(r["frac"]) else 1.0
        if lid in stem_links:
            out.append(Join(r["site_id"], stem.node_km[u] + frac * length / 1000, 0.0, None, r))
            continue
        first = (1 - frac) * length
        d, n = below(lid)
        if first + d > max_km * 1000:
            continue
        via = names.get(lid) or None
        if via == stem.name:
            via = None
        out.append(Join(r["site_id"], stem.node_km[n], first + d, via, r))
    return out


def tributaries(net: RiverNetwork, eidx, names, stem: Stem, min_km: float = TRIBUTARY_MIN_KM) -> list[tuple[float, str]]:
    """Named streams joining the stem with at least min_km of network upstream: (km, name), one per name. A stream that
    meets it at the mouth joins the river below, not this one (stem_entries)."""
    g, seen, out = net.graph, set(), []
    stem_links = set(stem.links)
    for n in stem_entries(net, stem):
        km = stem.node_km[n]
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
        return "recent" if r.get("_recent") else "offline"   # a monitor offline now still reported that spill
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
    if s is not None and (e is None or e < s) and row.get("status") in (-1, 0):   # no end given (transport.lost_spill)
        return [{"start": s, "end": None, "running": False, "end_known": False, "end_after": _t(row.get("last_seen_spilling")) or s}]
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
                            strength=10 ** (-max(age, 0) / t90_h), past=False,
                            stream=j.to_stem_m > 0 and tail < 0)   # some of it still on the stream it spilled into
                if lead <= 0:
                    out.append(dict(base, from_km=None, to_km=None, eta_h=-lead / v_ms / 3600))
                    continue
                lo = j.km + max(0.0, tail) / 1000
                if lo >= stem.length_km:
                    out.append(dict(base, from_km=None, to_km=None, eta_h=None, past=True))
                    continue
                out.append(dict(base, from_km=lo, to_km=min(stem.length_km, j.km + lead / 1000), eta_h=None))
    return out


# --------------------------------------------------------------------------- the time control (riverplay.js)
#
# docs/DESIGN.md, "Spill water down the river, hour by hour" (14 December 2026). Play and a slider move the river line
# from PLAY_BACK_H before the update to PLAY_AHEAD_H after it, as the spill map's slider does (plume.js). The page carries
# its spills as play_data; riverplay.js draws from it, and the build draws the update from the same functions here, so
# the page with no script and the page with one say the same at the update (tests/test_river_play.py runs both).

PLAY_BACK_H, PLAY_AHEAD_H = 48, 48    # the slider's reach either side of the update: the spill map's (PLUME_BACK_H, PLUME_AHEAD_H)
PLAY_STEP_S = 900                     # its step, 15 minutes on the clock's quarter hours (PLUME_STEP_H)
PLAY_JS = Path(__file__).with_name("site") / "riverplay.js"


def _half_up(x: float) -> int:
    """JavaScript's Math.round: Python's round() takes 2.5 to 2, which would put the page's words and the build's apart."""
    return math.floor(x + 0.5)


def spilled_joins(joins: list[Join]) -> list[Join]:
    """The overflows drawn as having spilled, top first: the river line's order, and play_data's."""
    return sorted((j for j in joins if live_state(j) in ("discharging", "recent")), key=lambda j: j.km)


def play_releases(sp: dict, now: pd.Timestamp) -> list[tuple[pd.Timestamp, pd.Timestamp | None, bool]]:
    """What a spill released, as the slider sees it: releases() up to the update, and for a spill running at the update
    on after it, not sure and with no end, as if it kept spilling (plume.js, plumeReleases)."""
    out: list[tuple[pd.Timestamp, pd.Timestamp | None, bool]] = list(releases(sp, now))
    if sp.get("running"):
        out.append((now, None, False))
    return out


def play_data(joins: list[Join], places: list[dict], stem: Stem, now: pd.Timestamp, v_ms: float = config.RIVER_VELOCITY_MS,
              t90_h: float = config.T90_HOURS, hours: float = config.RECENT_SPILL_HOURS) -> dict:
    """The page's data for riverplay.js: each spilled overflow (spilled_joins' order) as [km, metres up its stream to the
    river, [[from, to, sure], ...]] with times in whole seconds from the update (to None: as if it kept spilling), and each
    listed place (places' order) as [km, name]."""
    sec = lambda t: _half_up((t - now).total_seconds())
    o = []
    for j in spilled_joins(joins):
        rel = [[sec(a), None if b is None else sec(b), int(sure)]
               for sp in window_spills(j, now, hours) for a, b, sure in play_releases(sp, now) if b is None or b >= a]
        o.append([round(j.km, 3), round(j.to_stem_m, 1), rel])
    return dict(gen=int(now.value // 10**6), v=v_ms, t90=t90_h, len=round(stem.length_km, 3), back=PLAY_BACK_H,
                ahead=PLAY_AHEAD_H, recent=int(hours), o=o, p=[[round(p["km"], 3), p["name"]] for p in places])


def play_water(d: dict, t: float) -> list[dict]:
    """Where spill water may be at t (seconds from the update): {o, from_km, to_km, sure, age_h, stream}, as riverplay.js's
    rpWater. from_km None while all of it is still on its stream; water all past the river's end left out."""
    out = []
    for o, (km, to_m, rel) in enumerate(d["o"]):
        for a, b, sure in rel:
            if t <= a:
                continue
            last = t if b is None else min(b, t)
            head, tail = (t - a) * d["v"] - to_m, (t - last) * d["v"] - to_m
            base = dict(o=o, sure=bool(sure), age_h=(t - last) / 3600, stream=to_m > 0 and tail < 0)
            if head <= 0:
                out.append(dict(base, from_km=None, to_km=None))
                continue
            lo = km + max(0.0, tail) / 1000
            if lo >= d["len"]:
                continue
            out.append(dict(base, from_km=lo, to_km=min(d["len"], km + head / 1000)))
    return out


def play_places(d: dict, t: float) -> list[dict]:
    """Each listed place at t, as riverplay.js's rpPlaces: {state, eta}. 'at' while water from a spill upstream may be at
    it; else 'past' (water may have passed it in the last d["recent"] hours: the forecast counts a spill until 48 hours
    after its water has passed); else 'coming' (released and on its way, arriving by the slider's end); else None. eta,
    in seconds, is when the next water released may arrive, for 'past' and 'coming': a pass is never hidden by more on
    its way, nor more on its way by a pass."""
    out = []
    for pkm, _ in d["p"]:
        at = past = False
        eta = None
        for km, to_m, rel in d["o"]:
            if km > pkm:
                continue
            lag = (to_m + (pkm - km) * 1000) / d["v"]
            for a, b, _s in rel:
                if t <= a:
                    continue
                arrive = a + lag
                if t < arrive:
                    if arrive <= d["ahead"] * 3600:
                        eta = arrive - t if eta is None else min(eta, arrive - t)
                    continue
                if b is None or t < b + lag:
                    at = True
                elif t - (b + lag) <= d["recent"] * 3600:
                    past = True
        out.append(dict(state="at", eta=None) if at else
                   dict(state="past" if past else "coming" if eta is not None else None, eta=eta))
    return out


def play_clock(ms: float, with_date: bool = False) -> str:
    """ "Sat 14:00" in UK time, as plume.js's plumeTime; with the date, "Sat 12 Dec 14:00". """
    t = pd.Timestamp(int(ms), unit="ms", tz="UTC").tz_convert(LONDON)
    return t.strftime("%a %-d %b %H:%M") if with_date else t.strftime("%a %H:%M")


def play_from_update(s: float) -> str:
    """ "6 h after the update", "45 min before the update", "at the update", as plume.js's plumeFromUpdate. """
    m = _half_up(s / 60)
    a = abs(m)
    if a < 8:
        return "at the update"
    d = a // 1440
    h = _half_up((a - d * 1440) / 60)
    said = f"{a} min" if a < 60 else " ".join(x for x in (f"{d} day{'' if d == 1 else 's'}" if d else "", f"{h} h" if h else "") if x)
    return f"{said} {'after' if m > 0 else 'before'} the update"


def play_hours(s: float) -> str:
    h = s / 3600
    if h < 1:
        return "less than an hour"
    n = _half_up(h)
    return f"{n} hour{'s' if n != 1 else ''}" if n < 48 else f"{_half_up(n / 24)} days"


def play_said(d: dict, t: float) -> str:
    """The sentence under the river line for the time shown, as riverplay.js's rpSaid: where spill water may be on the
    river and up the streams that feed it. With none drawn it says what the feeds reported, never that the water is
    clean."""
    count = lambda n: "one overflow" if n == 1 else f"{n} overflows"
    ws = play_water(d, t)
    on = {w["o"] for w in ws if w["from_km"] is not None}
    stream = {w["o"] for w in ws if w["from_km"] is None} - on
    s = f"{play_clock(d['gen'] + t * 1000)} ({play_from_update(t)}): " + (
        f"Water from {count(len(on))} may be on the river" if on else "No reported spill's water is modelled to be on the river")
    if stream:
        s += f"{', and' if on else '; but'} water from {count(len(stream))} may be on its way down the streams that feed it"
    return s + (". Model estimate." if on or stream else ". That is what the feeds reported, not a measurement of the water.")


def play_place_lines(d: dict, t: float) -> list[tuple[str, str]]:
    """Each listed place that spill water may be at, be on its way to or have passed at t, down the river: (name,
    sentence), as riverplay.js's rpPlaceLines. A place with none is left out, not called clear."""
    st = play_places(d, t)
    out = []
    for i in sorted(range(len(st)), key=lambda i: (d["p"][i][0], i)):
        x, name = st[i], d["p"][i][1]
        soon = "" if x["eta"] is None else "in less than an hour" if x["eta"] < 3600 else f"in about {play_hours(x['eta'])}"
        if x["state"] == "at":
            out.append((name, "Spill water may be reaching it."))
        elif x["state"] == "coming":
            out.append((name, f"Spill water may reach it {soon}."))
        elif x["state"] == "past":
            out.append((name, f"Spill water may have passed it in the last {d['recent']} hours" + (f", and more may reach it {soon}." if soon else ".")))
    return out


def play_words(d: dict, t: float) -> str:
    """The words for the time shown, as HTML (riverplay.js's rpWords): the sentence, then the places' lines."""
    e = lambda x: html.escape(x, quote=True)
    lines = "".join(f"<li><b>{e(n)}</b> {e(x)}</li>" for n, x in play_place_lines(d, t))
    return f"<p>{e(play_said(d, t))}</p>" + (f'<ul class="rp-pl">{lines}</ul>' if lines else "")


def play_keys(d: dict) -> set[str]:
    """The place marks the slider can show anywhere on its range ('at', 'past'), for the key: a key names only what the
    page can draw (as the dashed line's, "Every spill in the window")."""
    r = range(-(d["back"] * 3600), d["ahead"] * 3600 + 1, PLAY_STEP_S)
    return {x["state"] for t in r for x in play_places(d, t)} & {"at", "past"}


def play_range(d: dict) -> dict:
    """The slider's ends in seconds from the update, on the clock's quarter hours, its steps and the update's step
    (riverplay.js's rpRange)."""
    g = d["gen"] / 1000
    lo = math.floor((g - d["back"] * 3600) / PLAY_STEP_S) * PLAY_STEP_S - g
    hi = math.ceil((g + d["ahead"] * 3600) / PLAY_STEP_S) * PLAY_STEP_S - g
    return dict(min=lo, max=hi, steps=_half_up((hi - lo) / PLAY_STEP_S), now=_half_up(-lo / PLAY_STEP_S))


def play_control(d: dict, n_none: int, n_all: int) -> str:
    """Play, the slider, the time it shows and the words for that time, as at the update (riverplay.js moves them). With
    no spill in the window, a line in their place that says so, and that a spill where there is no reading would not show."""
    if not d["o"]:
        if not n_all:
            return '<p class="rp-none">Nothing to play: no monitored storm overflow on this river or the streams that feed it.</p>'
        gap = (f" {n_none} of its {n_all} overflows {'has' if n_none == 1 else 'have'} no current reading, so a spill there "
               "would not show." if n_none else "")
        return ('<p class="rp-none">Nothing to play: no monitored overflow on the river or the streams that feed it reported '
                f'a spill in the last {d["recent"]} hours.{gap}</p>')
    r = play_range(d)
    when = f"{play_clock(d['gen'], True)}, {play_from_update(0)}"
    e = html.escape
    return (f'<div class="rp-ctl"><button type="button" class="btn rp-play" aria-pressed="false">Play</button>'
            f'<label class="rp-range"><span class="rp-when" aria-hidden="true">{e(when)}</span>'
            f'<input type="range" min="0" max="{r["steps"]}" step="1" value="{r["now"]}" '
            f'aria-label="Time, from {d["back"]} hours before the update to {d["ahead"]} hours after" aria-valuetext="{e(when)}"></label></div>'
            )


_PLAY_V: list[str] = []


def play_script(d: dict) -> str:
    """The page's spills for riverplay.js, and the script at ?v=<a hash of it>, so a page never runs an older copy.
    Nothing on a page with no spill to play."""
    if not d["o"]:
        return ""
    if not _PLAY_V:
        import hashlib
        _PLAY_V.append(hashlib.sha256(PLAY_JS.read_bytes()).hexdigest()[:8])
    data = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/json" id="rp-data">{data}</script><script src="riverplay.js?v={_PLAY_V[0]}" defer></script>'


NONE_CSS = "\n.rp-none { margin:4px 0 0; font-size:var(--fs-note); line-height:1.4; max-width:640px; }\n"   # a page with nothing to play
PLAY_NOSCRIPT = "<noscript><style>.rp-ctl{display:none}</style></noscript>"   # without a script the page is as at the update
PLAY_CSS = """
/* The time control (riverplay.js): the spill map's Play and slider (plume.js, PLUME_CSS), held at the top of the screen
   while a long river line scrolls under it. A place spill water may be at is filled brick, the colour of the water and of
   an overflow discharging; one it may have passed keeps a brick ring. Under reduced motion there is no Play and nothing
   fades: the slider alone, moved by the reader. */
.rp-ctl { position:sticky; top:0; z-index:1; display:flex; align-items:center; gap:10px; margin:-6px 0 0; padding:6px 0 8px; background:var(--card); }
.rp-play { flex:none; min-width:76px; }
.rp-range { flex:1; display:flex; flex-direction:column; gap:2px; min-width:0; }
.rp-when { font-size:var(--fs-meta); color:var(--ink); font-variant-numeric:tabular-nums; }
.rp-range input { width:100%; min-height:32px; margin:0; padding:0; border:0; background:none; accent-color:var(--brand); }
.rp-said { margin:14px 0 0; padding-top:12px; border-top:1px solid var(--line); font-size:var(--fs-note); line-height:1.45; }
.rp-said p { margin:0; max-width:640px; } .rp-pl { list-style:none; padding:0; margin:8px 0 0; }
.rp-pl li { padding:6px 0; border-top:1px solid var(--line); } .rp-pl li b { font-weight:600; }
.rp-live .rl-w0 { display:none; }
.rl .pl-halo { fill:none; stroke:none; }
.rl .plg.at .place { fill:var(--veryhigh); } .rl .plg.at .pl-halo { fill:var(--veryhigh); opacity:.22; }
.rl .plg.past .pl-halo { stroke:var(--veryhigh); stroke-width:2; }
.rl .place, .rl .pl-halo { transition:fill .22s, opacity .22s; }
.k-at { background:var(--veryhigh); border:3px solid var(--brand); width:13px !important; height:13px !important; }
.k-past { border:3px solid var(--brand); outline:2px solid var(--veryhigh); outline-offset:1px; width:13px !important; height:13px !important; margin:3px; }
/* the time takes two lines on a phone at most times, so it always has room for two: dragging never moves the drawing */
@media (max-width: 619px) { .rp-when { min-height:2.6em; } }
@media (prefers-reduced-motion: reduce) { .rp-play { display:none; } .rl .place, .rl .pl-halo { transition:none; } }
"""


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


def said_name(site_name, site_id) -> str:
    """An overflow's plain name; one the company gives no name is "Overflow" and its id, as a bare code says nothing."""
    plain, _ = overflow_names(site_name, site_id)
    return f"Overflow {plain}" if plain and plain == str(site_id) else plain


def hours(h: float) -> str:
    if h < 1:
        return "less than an hour"
    h = round(h)
    return f"{h} hour{'s' if h != 1 else ''}" if h < 48 else f"{round(h / 24)} days"


def km_said(km: float) -> str:
    return f"{km:.0f} km" if km >= 10 else f"{km:.1f} km"


def monitor_offline(j: Join) -> bool:
    return bool(j.row.get("has_live")) and j.row.get("data_state") == "offline"


def feed_stopped(j: Join) -> bool:
    """It was discharging when its company's feed last updated, and the feed has stopped since (South West Water, 30
    December 2026). Whether it still is, nobody knows, so the page must not say it stopped."""
    return bool(j.row.get("has_live")) and j.row.get("data_state") == "stale" and j.row.get("status") == 1


def overflow_said(j: Join, now: pd.Timestamp) -> tuple[str, str]:
    """(name, sentence) for an overflow in the river's list."""
    plain = said_name(j.row.get("site_name"), j.site_id)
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
    if st == "recent" and monitor_offline(j):
        unended = bool(spills) and not spills[-1].get("end_known") and not spills[-1].get("running")
        said += " Its monitor went offline during that spill." if unended else " Its monitor is offline now."
    if feed_stopped(j):
        said += " Its company's live feed stopped updating while it was discharging, so it may still be."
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


UNKNOWN_END = "Where it flows next is not in the map data"


# A downstream channel the map names for a place rather than a river. The Ouse and the Trent meet at Trent Falls and
# become the Humber, so "joins the Trent Falls" is wrong.
MOUTH_SAID = {"Trent Falls": "Trent at Trent Falls"}


def end_said(stem: Stem) -> str:
    if stem.end_kind == "unknown":
        return UNKNOWN_END
    if stem.end_kind == "sea" or (not stem.into and stem.tidal_from_km is not None):
        return "Reaches the sea"
    if not stem.into:
        return "Below here the map data gives the channel no name"
    return f"Meets the {MOUTH_SAID.get(stem.into, stem.into)}" if stem.end_kind == "meets" else f"Then {stem.into}"


PLACE_CHAR_W = 7.0   # a place name's width per character, in drawing units (Figtree 700 at 15 px measures about 6.7)


def name_lines(name: str, room: float) -> list[str]:
    """A place's name in lines that each fit `room` drawing units, broken only between words and, where it can, after a
    comma or before a bracket ("River Wharfe, Bolton Abbey / (Cavendish Pavilion)"). The name is never cut."""
    most = max(8, int(room / PLACE_CHAR_W))
    words, lines = name.split(" "), []
    while words:
        if len(" ".join(words)) <= most:
            lines.append(" ".join(words))
            break
        fits = [k for k in range(1, len(words)) if len(" ".join(words[:k])) <= most] or [1]
        nice = [k for k in fits if words[k - 1].endswith(",") or words[k].startswith("(")]
        k = max(nice) if nice and max(nice) >= max(fits) - 2 else max(fits)
        lines.append(" ".join(words[:k]))
        words = words[k:]
    return lines


class _Column:
    """Label slots down one side of the river line: a label goes where it fits nearest its point, or not at all."""

    def __init__(self):
        self.taken: list[tuple[float, float]] = []

    def place(self, y: float, h: float, reach: int = 2) -> float | None:
        for k in range(0, reach + 1):
            for d in ((0,) if k == 0 else (k * (h + 2), -k * (h + 2))):
                lo, hi = y + d - h / 2, y + d + h / 2
                if self.free(lo, hi):
                    self.taken.append((lo, hi))
                    return y + d
        return None

    def free(self, lo: float, hi: float) -> bool:
        return all(hi + 2 <= a + 1e-9 or lo - 2 >= b - 1e-9 for a, b in self.taken)

    def first_free_below(self, top: float, above: float, below: float) -> float:
        """The first y at or below `top` where a text reaching `above` over it and `below` under it is clear of every
        slot, and takes it."""
        y = top
        while not self.free(y - above, y + below):
            y = max(b for a, b in self.taken if not (y + below + 2 <= a + 1e-9 or y - above - 2 >= b - 1e-9)) + 2 + above
        self.taken.append((y - above, y + below))
        return y


def mark_said(j: Join) -> str:
    """An overflow's mark in words, for the label over it (preview/marks.js). As at the update, whatever time the
    slider shows, so it says so."""
    st = live_state(j)
    was = {"discharging": "discharging at the update", "recent": "spilled in the 48 hours before the update",
           "quiet": "no spill in the 48 hours before the update"}.get(st, "no current reading")
    return f'{said_name(j.row.get("site_name"), j.site_id)}, {km_said(j.km)} from the top: {was}'


def river_line_svg(stem: Stem, joins: list[Join], water: list[dict], places: list[dict], tribs: list[tuple[float, str]],
                   now: pd.Timestamp, narrow: bool = False, place_states: list[str | None] | None = None) -> str:
    """The river drawn as one line from the top down, to scale in km. Wide: streams and the overflows that spilled on the
    left, listed places on the right. Narrow (a phone): the line at the left and every label to its right. Grey dots are
    overflows with no spill in the last 48 hours; a label goes only where there is room near its point.

    For the time control (riverplay.js): the svg carries where its line runs (data-y0, data-y1, data-x); the water drawn
    here, at the update, is in g.rl-w0 and the script's in g.rl-wt; each spilled overflow's mark has its place in
    play_data (data-o) and each listed place its own (data-p), lit ('at') or ringed ('past') as `place_states` says."""
    L = stem.length_km
    H = max(520, min(1500, L * 9))
    top = 28
    W, X = (340, 16) if narrow else (720, 340)
    y = lambda km: top + (km / L) * H if L else top
    e = html.escape
    parts = [f'<svg class="rl {"rl-n" if narrow else "rl-w"}" viewBox="0 0 {W} {H + top + 40}" role="group" data-marks="xy" aria-labelledby="rl-t{int(narrow)}" '
             f'data-y0="{top}" data-y1="{top + H:.1f}" data-x="{X}">',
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
    side = (lambda j: X if not j.via else X + 12) if narrow else (lambda j: X if not j.via else X - 14)
    by_id = {j.site_id: j for j in joins}
    # oldest (faintest) first, so fresher water is drawn over it; not-sure water dashed, as on the spill map. Water still
    # on the stream it spilled into is a short stretch from the overflow's mark to the river (riverplay.js draws the same).
    parts.append('<g class="rl-w0">')
    for w in sorted(water, key=lambda w: (w["sure"], w["strength"])):
        op = 0.25 + 0.6 * w["strength"]
        cls = f'water{"" if w["sure"] else " unsure"}'
        j = by_id.get(w["site_id"])
        if w.get("stream") and j is not None and side(j) != X and not w.get("past"):
            parts.append(f'<line x1="{side(j)}" x2="{X}" y1="{y(j.km):.1f}" y2="{y(j.km):.1f}" class="{cls}" style="opacity:{op:.2f}"/>')
        if w["from_km"] is not None:
            parts.append(f'<line x1="{X}" x2="{X}" y1="{y(w["from_km"]):.1f}" y2="{y(max(w["to_km"], w["from_km"] + L / H)):.1f}" '
                         f'class="{cls}" style="opacity:{op:.2f}"/>')
    parts.append('</g><g class="rl-wt"></g>')
    for j in joins:
        st = live_state(j)
        if st not in ("discharging", "recent"):
            parts.append(f'<circle cx="{side(j)}" cy="{y(j.km):.1f}" r="2.6" class="{"ov-q" if st == "quiet" else "ov-u"}" data-say="{e(mark_said(j))}"/>')
    spilled = spilled_joins(joins)
    for i, j in enumerate(spilled):
        parts.append(f'<circle cx="{side(j)}" cy="{y(j.km):.1f}" r="5" class="ov-{"dis" if live_state(j) == "discharging" else "rec"}" data-o="{i}" data-say="{e(mark_said(j))}"/>')
    for i, p in enumerate(places):
        s = (place_states or [None] * len(places))[i]
        parts.append(f'<g class="plg{" " + s if s in ("at", "past") else ""}" data-p="{i}" data-say="{e(p["name"])}, {km_said(p["km"])} from the top"><circle cx="{X}" cy="{y(p["km"]):.1f}" r="11" class="pl-halo"/>'
                     f'<circle cx="{X}" cy="{y(p["km"]):.1f}" r="6.5" class="place"/></g>')
    left, right = _Column(), _Column()
    ovcol, tx_ov, anchor = (right, X + 40, "start") if narrow else (left, X - 50, "end")
    lead_x = X + 34 if narrow else X - 46
    # places first (they always show), then discharging overflows, streams, the other spills
    for p in sorted(places, key=lambda p: p["km"]):
        yy = y(p["km"])
        col = right
        tx = X + 40 if narrow else X + 76
        # A long name goes on two lines rather than past the drawing's right edge ("River Wharfe, Bolton Abbey
        # (Cavendish Pavilion)" ran off a phone's); its slot grows by a line, so nothing else is drawn over it.
        lines = name_lines(p["name"], W - tx - 4)
        extra = 17 * (len(lines) - 1)
        slot = (32 if narrow else 34) + extra
        ly = col.place(yy, slot, reach=12)
        if ly is None:
            continue
        lvl = p.get("level")
        # The day by name, never "today": the page is read after midnight too, before the next forecast is made.
        first = (p.get("days") or [{}])[0].get("date")
        on = f' on {pd.Timestamp(first).strftime("%A")}' if first else ""
        word = (f'{lvl.capitalize()} risk{on}' if lvl in LEVEL_COLOUR
                else ALONG_WORD["no overflows"] if lvl == "no overflows" else f"No level{on}")
        # The link's hit area is the label's whole slot, to the drawing's right edge: the name alone was 14-16 px tall.
        # The slot is the column's own, so it never covers another label. Unpainted, so nothing is seen.
        hit = f'<rect x="{tx - 4}" y="{ly - slot / 2:.1f}" width="{W - tx + 4}" height="{slot}" class="hit"/>'
        name = "".join(f'<tspan x="{tx}"{"" if i == 0 else ' dy="17"'}>{e(t)}</tspan>' for i, t in enumerate(lines))
        parts.append(f'<path d="M{X + 8} {yy:.1f} L{tx - 6} {ly:.1f}" class="lead"/>'
                     f'<a href="spot/{e(p["id"])}/">{hit}<text x="{tx}" y="{ly - 1 - extra / 2:.1f}" class="pl">{name}</text></a>'
                     f'<text x="{tx}" y="{ly + 14 + extra / 2:.1f}" class="lv" style="fill:{word_colour(lvl)}">{word}</text>')
    cands = ([(0, j.km, "ov", j) for j in spilled if live_state(j) == "discharging"]
             + [(1, km, "trib", nm) for km, nm in tribs if not (km >= L - 0.5 and end_said(stem).endswith(f" {nm}"))]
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
            plain = said_name(item.row.get("site_name"), item.site_id)
            cx = side(item)
            parts.append(f'<path d="M{lead_x} {ly:.1f} L{cx + (6 if narrow else -6)} {yy:.1f}" class="lead"/>'
                         f'<text x="{tx_ov}" y="{ly + 4:.1f}" class="ovl" text-anchor="{anchor}">{e(short_label(plain, 34 if narrow else 40))}</text>')
    # The line's own last words ("Meets the River Ouse, 122 km") go under its end, below any label already there, so
    # nothing is drawn over them and no label is dropped to make room (#989 reserved their slot first, and on the
    # Wharfe the two overflows at the mouth then found no slot and lost their names). A stream at the mouth that these
    # words name ("River Ouse") is not labelled as well. The drawing grows to hold them.
    end_y = right.first_free_below(y(L) + 22, 13, 4)
    parts.append(f'<text x="{X + (40 if narrow else 10)}" y="{end_y:.1f}" class="km">{e(end_said(stem))}, {km_said(L)}</text>')
    if end_y + 18 > H + top + 40:
        parts[0] = parts[0].replace(f'viewBox="0 0 {W} {H + top + 40}"', f'viewBox="0 0 {W} {end_y + 18:.1f}"', 1)
    parts.append("</svg>")
    return "".join(parts)


def page(stem: Stem, joins: list[Join], water: list[dict], places: list[dict], tribs, now: pd.Timestamp,
         overflow_pages: set[str], foot: str = "", along: list[dict] | None = None, root: str = ROOT,
         passport: tuple[str, str] = ("", ""), possible: str = "", york: dict | None = None) -> str:
    """The page's HTML. `foot` is the site's foot (water.html's); the caller adds the shared header and phone bar.
    `along` is the forecast along the river (along_rows); without it the page has no such section. `passport` is
    river_passport.sections' two parts (after the places, and at the foot); empty without it."""
    states = [live_state(j) for j in joins]
    n_dis, n_rec = states.count("discharging"), states.count("recent")
    n_off = sum(s == "recent" and monitor_offline(j) for s, j in zip(states, joins, strict=True))   # spilled, and offline since
    n_none = sum(s in ("none", "offline", "stale") for s in states) + n_off
    n_old = sum(map(feed_stopped, joins))
    old_rec = sum(s == "recent" and feed_stopped(j) for s, j in zip(states, joins, strict=True))
    old_said = (f" {n_old} more {'was' if n_old == 1 else 'were'} discharging when the company's feed stopped updating; "
                f"what {'it is' if n_old == 1 else 'they are'} doing now is not known." if n_old else "")
    off_said = (f" {n_off} of them {'has a monitor that is' if n_off == 1 else 'have monitors that are'} offline now, so {'it' if n_off == 1 else 'they'} may have run on unseen." if n_off else "")
    on = sum(1 for j in joins if not j.via)
    as_of = now.tz_convert(LONDON).strftime("%H:%M on %A %-d %B")
    e = html.escape
    end = end_said(stem)
    # "49 km long, joins the River Mersey": until 20 December 2026 "49 km from the top to the River Mersey", which read
    # as a distance to somewhere rather than the river's length.
    into = (f", joins the {e(MOUTH_SAID.get(stem.into, stem.into))}" if end.startswith("Meets") else ", reaches the sea" if end == "Reaches the sea"
            else f", then {e(stem.into)}" if stem.into else "")
    tiles = [
        ("Spilling now", f"{n_dis}", f"of {len(joins)} overflows were discharging at {now.tz_convert(LONDON).strftime('%H:%M')}.{old_said}"
         if joins else "No storm overflow on this river in the companies' lists."),
        ("Spilled in the last 48 hours", f"{n_rec}", "stopped since, by the companies' live feeds." if not (n_off or old_rec)
         else f"by the companies' live feeds.{off_said}" + (f" {old_rec} of them may not have stopped, because the feed has." if old_rec else "")),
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
            f'<span class="d"><span class="dn">{e(d["day"])}</span><span class="bar" style="background:{day_bar(d["level"])}"></span>'
            f'<span class="dw" style="color:{word_colour(d["level"])}">{e(day_word(d["level"]))}</span></span>'
            for d in p.get("days", []))
        notice = f'<span class="o-tag">{e(p["official"])}</span>' if p.get("official") else ""   # before the levels, never in them
        pl_items.append(f'<li><a href="spot/{e(p["id"])}/">{e(p["name"])}</a> <span class="pkm">{km_said(p["km"])} down</span>'
                        f'{notice}<div class="days">{cells}</div></li>')
    places_html = ('<p class="rl-note">Sewage spill risk by day at each listed place, checked by hand and forecast with the rain at the place itself. '
                   f'Low risk is the forecast for sewage pollution, not a safety check.</p><ul class="pls">{"".join(pl_items)}</ul>'
                   if pl_items else "<p>No listed place on this river yet.</p>")
    play = play_data(joins, places, stem, now)
    states = [x["state"] for x in play_places(play, 0)]
    svg = (river_line_svg(stem, joins, water, places, tribs, now, place_states=states)
           + river_line_svg(stem, joins, water, places, tribs, now, narrow=True, place_states=states))
    unsure = (any(w["from_km"] is not None and not w["sure"] for w in water)
              or any(not r[2] for o in play["o"] for r in o[2]))   # a spill running at the update, on after it
    unsure_key = '<span><i class="k-wu"></i>Where it may be, if the feed gave no stop time</span>' if unsure else ""
    marks = play_keys(play) if play["o"] else set()
    place_key = (('<span><i class="k-at"></i>Place it may be reaching</span>' if "at" in marks else "")
                 + ('<span><i class="k-past"></i>Place it may have passed, in the last 48 hours</span>' if "past" in marks else ""))
    control = play_control(play, n_none, len(joins))
    head = stem.title or stem.name
    title = page_title(head)
    desc = description(stem, joins, n_dis, n_rec, as_of, bool(along))
    dateline = (f'{(e(stem.welsh) + " in Welsh · ") if stem.welsh else ""}River · {km_said(stem.length_km)} long{into} · '
                f'updated {e(as_of)}')
    intro = (f'{"The sewage spill risk along the " + e(stem.name) + " for the next five days, every" if along else "Every"} storm overflow '
             f'on the {e(stem.name)} and up the streams that feed it, which of them spilled in the last 48 hours, and where that water '
             f"may be now.")
    if stem.slug == york_page.OUSE:   # York's opens with the river itself; what the page counts follows in one row
        opening = (york_page.river_section(stem.slug, places, day_bar, day_word, york)
                   + '<section class="rv"><h2>Sewage overflows on the Ouse</h2>'
                   + york_page.overflow_stats([(str(n_dis), "spilling now"), (str(n_rec), "more in the last 48 hours"),
                                               (str(len(joins)), "overflows in all")])
                   + f'<details class="more"><summary>What this counts</summary><p>{intro} {PLACED_NOTE} {n_none} have no current reading.</p>'
                   f'<p>{dateline}</p></details></section>')
    else:
        # The places are far down a long page (1 January 2027: about 6,300 px on a phone on the Thames, where a link
        # posted to Facebook lands), and they are where a place can be opened and saved. The page has a <base>, so the
        # address is written in full; the script scrolls without loading again where the address carries a query.
        jump = (f'<p><a class="to-places" href="{FOLDER}/{stem.slug}/#places" onclick="document.getElementById(\'places\')'
                f'.scrollIntoView();return false">{len(places)} swim place{"" if len(places) == 1 else "s"} on this river '
                f'<span aria-hidden="true">↓</span></a></p>\n' if places else "")
        opening = (f'<div class="opening"><div><h1>{e(head)}</h1>\n<p class="dateline">{dateline}</p>\n{jump}<p>{intro}</p>\n</div></div>\n'
                   f'<div class="wt-grid">{tile_html}</div>\n{york_page.river_section(stem.slug, saved=york)}')
    play_note = (f'<p class="rl-note">{e(NOTICE)} It moves down at the forecast\'s one speed for every river, '
                 f'{config.RIVER_VELOCITY_MS * 3.6:.2f} km an hour, so its times are approximate. It fades as bacteria die off.</p>')
    spills_section = f'<section class="rv"><h2>Overflows that spilled in the last 48 hours</h2>{spill_list}</section>'
    places_section = f'<section class="rv" id="places"><h2>Places on the {e(stem.name)}</h2>{places_html}</section>'
    if stem.slug == york_page.OUSE:   # York's page keeps its long parts behind a tap, and shows its one place at the top
        play_note = (f'<p class="rl-note">A model estimate of where spill water may be, not a measurement.</p>'
                     f'<details class="more"><summary>How it is estimated</summary>{play_note}</details>')
        spills_section = (f'<section class="rv"><h2>Which overflows spilled</h2><details class="more"><summary>'
                          f'{len(items)} in the last 48 hours, one by one</summary><ul class="ovs">{"".join(items)}</ul></details></section>'
                          if items else spills_section)
        places_section = ""
    url = f"{root}{FOLDER}/{stem.slug}/"
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="../../"><title>{e(title)} · SwimSignal</title><meta name="description" content="{e(desc)}">
<link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="page.css"><link rel="stylesheet" href="preview/marks.css"><link rel="preload" href="fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>{RIVER_CSS}{ALONG_CSS}{PLAY_CSS if play["o"] else NONE_CSS}{PASSPORT_CSS if passport[0] or passport[1] else ""}</style>{PLAY_NOSCRIPT if play["o"] else ""}{structured_data(stem, url, now, root, title)}</head>
<body class="wide"><header class="top"><a class="brand" href="./">{BRAND_SVG}SwimSignal</a><nav aria-label="Site"><a href="index.html?map=1">Map</a><a href="plan/">Plan a swim</a><a href="saved/">Saved places</a><a href="about.html">About</a></nav></header>
<main class="doc wide">
{opening}
{along_section(stem, along, places)}
<section class="rv"><h2>Down the river</h2>
{play_note}
<div class="rl-sec"{' id="rp"' if play["o"] else ""}>{control}{svg}
<p class="key"><span><i class="k-dis"></i>Discharging</span><span><i class="k-rec"></i>Spilled in the last 48 hours</span><span><i class="k-q"></i>No spill in 48 hours</span><span><i class="k-u"></i>No current reading</span><span><i class="k-w"></i>Where spill water may be</span>{unsure_key}{place_key}</p>
{('<div class="rp-said" aria-live="polite">' + play_words(play, 0) + '</div>') if play["o"] else ""}</div>{play_script(play)}
{"" if stem.slug == york_page.OUSE else f'<p class="rl-note">{PLACED_NOTE}</p>'}</section>
{spills_section}{possible}
{places_section}
{passport[0]}{passport[1]}
<p class="small">River network: OS Open Rivers, contains OS data © Crown copyright and database right. Overflow spills: the water companies' live feeds via the National Storm Overflow Hub. A spill not in a feed, or at an overflow with no current reading, does not show. Farm runoff and other sources are not counted. This page is not a test of the water.</p>
</main>
{foot}
<script src="preview/marks.js" defer></script>
</body></html>
"""


DESCRIPTION_MAX = 155   # about what a search result shows before cutting
TITLE_MAX = 60   # a search result shows about this many characters of a title


def page_title(head: str) -> str:
    """What a swimmer would search with: the river's name, sewage and swimming. "River Wharfe: sewage spill risk for
    swimming", as a place's page has it; a long name keeps "sewage spills"."""
    t = f"{head}: sewage spill risk for swimming"
    return t if len(t) <= TITLE_MAX else f"{head}: sewage spills"


def description(stem: Stem, joins: list, n_dis: int, n_rec: int, as_of: str, along: bool) -> str:
    """The figures, each with the time they are as at, within DESCRIPTION_MAX so a search result does not cut the
    caveat off the end. Where the whole would pass it, the least wanted goes first: "for the next five days", then the
    weekday of the time, then the spills of the last 48 hours. The name, the overflow count and the caveat stay."""
    name, n = stem.name, len(joins)
    count = f"{n} storm overflow{'' if n == 1 else 's'}"
    lead = f"{name} sewage spill risk" if along else f"{name} sewage overflows"
    short_as_of = re.sub(r"\b(Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day ", "", as_of)
    text = ""
    for first, spills in [(f"{lead}, next five days: {count}" if along else f"{lead}: {count}",
                           f"{n_dis} discharging, {n_rec} more spilled in the 48 hours to {as_of}"),
                          (f"{lead}: {count}", f"{n_dis} discharging, {n_rec} more spilled in the 48 hours to {as_of}"),
                          (f"{lead}: {count}", f"{n_dis} discharging, {n_rec} more spilled in 48 h to {short_as_of}"),
                          (f"{lead}: {count}", "")]:
        text = f"{first}{'; ' + spills if spills else ''}. A forecast, not a water test."
        if len(text) <= DESCRIPTION_MAX:
            return text
    return text


BRAND_SVG = ('<svg aria-hidden="true" viewBox="0 0 512 512"><rect width="512" height="512" fill="#0f5a61"/><g transform="translate(36 150.562) scale(0.6875)"><path fill="#ffffff" d="M84,150 C79,147 78,141 84,137 C150,92 240,12 310,12 C348,14 382,85 422,130 C462,174 522,192 590,195 C525,214 382,199 300,172 L330,150 C345,125 322,86 285,86 C232,86 158,118 84,150 Z"/><path fill="#ffffff" d="M8,283 C3,281 3,276 8,272 C82,212 182,180 290,195 C380,207 440,232 502,230 C562,228 602,214 632,200 C604,256 532,318 420,318 C330,318 262,276 182,266 C112,257 52,272 8,283 Z"/><circle fill="#fe782e" cx="494" cy="70" r="55"/></g></svg>')

RIVER_CSS = """
/* The tiles: water.html's (an English beach's tiles), so a river page's tiles are a beach page's. */
:root { --river:#b9d3dc; --veryhigh:#c2302f; --ov-quiet:#5b6470; --ov-none:#7b848c; }
.wt-grid { --radius-tile:18px; --fs-fig:1.875rem; display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:12px; margin:0 0 8px; }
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
.rl .hit, .fa .hit { fill:none; pointer-events:all; }
.rl .place { fill:var(--card); stroke:var(--brand); stroke-width:3; } .rl .pl { font-size:15px; font-weight:700; fill:var(--ink); }
.rl a:hover .pl, .rl a:focus .pl { fill:var(--brand); text-decoration:underline; } .rl .lv { font-size:13px; font-weight:600; }
.rl-note { font-size:var(--fs-note); color:var(--muted); margin:0; max-width:640px; }
.key { font-size:0.8125rem; color:var(--muted); display:flex; flex-wrap:wrap; gap:6px 16px; align-items:center; margin:10px 0 0; }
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
.to-places { display:block; padding:12px 16px; border:1px solid var(--line); border-radius:var(--radius); background:var(--card); font-weight:700; text-decoration:none; } #places { scroll-margin-top:12px; }
.pls li { padding:12px 0; border-top:1px solid var(--line); } .pls .o-tag { display:block; margin:3px 0 4px; padding-left:7px; border-left:3px solid var(--notice-line); font-size:var(--fs-note); color:var(--ink); } .pls a { font-weight:700; } .pkm { color:var(--muted); font-size:var(--fs-note); margin-left:6px; }
.days { display:grid; grid-template-columns:repeat(5, minmax(0, 1fr)); gap:10px; margin-top:8px; max-width:560px; }
.d { display:flex; flex-direction:column; gap:3px; } .dn { font-size:0.8125rem; color:var(--muted); } .bar { height:6px; border-radius:3px; }
.dw { font-size:0.8125rem; font-weight:600; }
/* Under 360 px five columns are narrower than "Moderate" or "upstream" (57 px at 13 px), so the word ran out of its
   cell. There the days go in rows of three: the words stay whole and keep "risk". */
@media (max-width: 359px) { .days { grid-template-columns:repeat(3, minmax(0, 1fr)); row-gap:8px; } }
"""


# --------------------------------------------------------------------------- the forecast along the river

ALONG_MAX, ALONG_MIN, ALONG_KM = 60, 6, 2.0   # points on a river: one every ALONG_KM, at least ALONG_MIN, at most ALONG_MAX
NO_OVERFLOW_COLOUR, NOT_COVERED_COLOUR = "#4aa39a", "#98a2aa"   # the map's --clear and --unknown (index.html, colour)
ALONG_WORD = {"no overflows": "No monitored overflow found upstream", "not covered": "Not covered by the forecast"}
CELL_WORD = {"no overflows": "No overflow upstream", "not covered": "Not covered", "no forecast": "No forecast"}
NO_OVERFLOW_WORD = "#17716d"   # page.css --k-clear: the teal shade the app's words "No monitored overflow found upstream" take


def day_word(level: str | None) -> str:
    """A listed place's day under "Places on the river": the level with its noun, "High risk", as everywhere else
    (docs/DESIGN.md, "Words"). A place with no monitored overflow upstream says so, as the forecast along the river's
    cells do, never "No level", which is grey and means no forecast."""
    return f"{level.capitalize()} risk" if level in LEVEL_COLOUR else CELL_WORD.get(level or "", "No level")


def day_bar(level: str | None) -> str:
    return LEVEL_COLOUR.get(level or "") or (NO_OVERFLOW_COLOUR if level == "no overflows" else "#c9d2d6")


def word_colour(level: str | None) -> str:
    return LEVEL_WORD.get(level or "") or (NO_OVERFLOW_WORD if level == "no overflows" else "#56666f")


def along_points(net: RiverNetwork, eidx, stem: Stem) -> list[tuple[float, float, float, float]]:
    """Where the forecast along the river is worked out: the stem cut into equal stretches, each worked out at its
    middle. [(from_km, to_km, lat, lon)]."""
    n = min(ALONG_MAX, max(ALONG_MIN, math.ceil(stem.length_km / ALONG_KM)))
    step = stem.length_km / n
    out = []
    for i in range(n):
        lon, lat = point_at(net, eidx, stem, (i + 0.5) * step)
        out.append((i * step, (i + 1) * step, round(lat, 5), round(lon, 5)))
    return out


def run_along(site: Path, points: dict[str, list], today: str, now: pd.Timestamp, timeout: int = 600) -> dict[str, list]:
    """The forecast at every point, by anypoint.js in Node (river_page_forecast.cjs) from the files the build wrote under
    site/data/anypoint/: {slug: [{days: [{date, level}], why?}]}, one per point."""
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({k: [[p[2], p[3]] for p in v] for k, v in points.items()}, f)
    try:
        run = subprocess.run(["node", str(ALONG_JS), str(site), f.name, today, str(int(now.value // 10**6))],
                             check=True, capture_output=True, text=True, timeout=timeout)
    finally:
        Path(f.name).unlink(missing_ok=True)
    return json.loads(run.stdout)


def along_rows(points: list, got: list) -> list[dict]:
    """Each stretch with its five days: {from_km, to_km, days: [level, ...], dates: [...]}. A point with no daily
    forecast takes its reason (no overflow upstream, not covered) on every day."""
    out = []
    for p, g in zip(points, got):
        days = g.get("days") or []
        why = g.get("why")
        if why in ALONG_WORD:
            lv = [why] * max(len(days), 5)
        else:
            lv = [d["level"] if d["level"] in LEVEL_COLOUR else "no forecast" for d in days]
        out.append(dict(from_km=p[0], to_km=p[1], days=lv, dates=[d["date"] for d in days]))
    return out


def stretches(rows: list[dict], day: int | None = None) -> list[dict]:
    """Neighbouring stretches with the same level on one day (or, with day None, on every day) as one."""
    out = []
    for r in rows:
        key = tuple(r["days"]) if day is None else (r["days"][day] if day < len(r["days"]) else "no forecast",)
        if out and out[-1]["key"] == key:
            out[-1]["to_km"] = r["to_km"]
        else:
            out.append(dict(from_km=r["from_km"], to_km=r["to_km"], key=key))
    return out


def colour(level: str) -> str:
    return LEVEL_COLOUR.get(level) or (NO_OVERFLOW_COLOUR if level == "no overflows" else NOT_COVERED_COLOUR)


def level_said(level: str) -> str:
    return f"{level.capitalize()} risk" if level in LEVEL_COLOUR else ALONG_WORD.get(level, "No forecast")


def day_name(iso: str, short: bool = False) -> str:
    d = pd.Timestamp(iso)
    return d.strftime("%a %-d") if short else d.strftime("%A %-d %B")


def day_summary(rows: list[dict], day: int) -> str:
    """One day along the river in figures, most first: "61 km low risk, 31 km very high risk and 19 km with no monitored
    overflow found upstream"."""
    km = Counter()
    for s in stretches(rows, day):
        km[s["key"][0]] += s["to_km"] - s["from_km"]
    said = {"no overflows": "with no monitored overflow found upstream", "not covered": "not covered by the forecast",
            "no forecast": "with no forecast"}
    parts = [f"{km_said(k)} {lv} risk" if lv in LEVEL_COLOUR else f"{km_said(k)} {said.get(lv, 'with no forecast')}"
             for lv, k in sorted(km.items(), key=lambda x: -x[1])]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def along_svg(stem: Stem, rows: list[dict], places: list[dict], narrow: bool = False) -> str:
    """The five days along the river, one row a day, the river from its top on the left to its end on the right, to
    scale; the listed places marked under the rows. Two drawings, as the river line: a phone gets the narrow one."""
    L = stem.length_km
    dates = next((r["dates"] for r in rows if r["dates"]), [])[:5]
    W, x0, rh, gap = (340, 52, 20, 6) if narrow else (720, 104, 22, 8)
    x1 = W - 12
    xs = lambda km: x0 + (km / L) * (x1 - x0) if L else x0
    e = html.escape
    top = 6
    parts = [f'<svg class="fa {"fa-n" if narrow else "fa-w"}" viewBox="0 0 {W} {{H}}" role="group" data-marks="xy" aria-labelledby="fa-t{int(narrow)}">',
             f'<title id="fa-t{int(narrow)}">Sewage spill risk along the {e(stem.name)} for {len(dates)} days, from the top on the left to its end on the right</title>']
    for d, iso in enumerate(dates):
        y = top + d * (rh + gap)
        parts.append(f'<text x="0" y="{y + rh * 0.7:.1f}" class="fa-d">{e(day_name(iso, short=True) if narrow else pd.Timestamp(iso).strftime("%A"))}</text>')
        for s in stretches(rows, d):
            a, b = xs(s["from_km"]), xs(s["to_km"])
            lv = s["key"][0]
            cls = ' class="fa-nc"' if lv == "not covered" else ""
            say = f'{day_name(iso)}, {along_where(stem, s)}: {CELL_WORD.get(lv, f"{lv} risk").lower()}'
            parts.append(f'<rect x="{a:.1f}" y="{y}" width="{max(b - a, 0.5):.1f}" height="{rh}" fill="{colour(lv)}"{cls} data-say="{e(say)}"/>')
    y = top + len(dates) * (rh + gap) - gap
    # the places: a mark across the rows and the name under them, where there is room
    taken: list[tuple[float, float]] = []
    names_y = y + 34
    for p in sorted(places, key=lambda p: p["km"]):
        x = xs(p["km"])
        parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{top - 3}" y2="{y + 4}" class="fa-p"/>')
        w = len(p["name"]) * (6.4 if narrow else 7.0)
        anchor, lo = ("start", x) if x + w < x1 else ("end", x - w)
        if all(lo + w + 6 <= a or lo >= b + 6 for a, b in taken):
            taken.append((lo, lo + w))
            # A hit area 32 units tall (about 25 px at 320 px wide, where the drawing is drawn at 0.77) around the name,
            # ending at the drawing's foot.
            hit = f'<rect x="{lo - 3:.1f}" y="{names_y - 24}" width="{w + 6:.1f}" height="32" class="hit"/>'
            parts.append(f'<a href="spot/{e(p["id"])}/">{hit}<text x="{x:.1f}" y="{names_y}" class="fa-pl" text-anchor="{anchor}">{e(p["name"])}</text></a>')
    step = 10 if L <= 60 else 25 if L <= 200 else 50
    for k in range(0, int(L) + 1, step):
        parts.append(f'<text x="{xs(k):.1f}" y="{y + 17}" class="km" text-anchor="{"start" if k == 0 else "end" if xs(k) > x1 - 14 else "middle"}">{"Top" if k == 0 else f"{k} km"}</text>')
    H = names_y + 8 if places else y + 24
    parts.append("</svg>")
    return "".join(parts).replace("{H}", str(int(H)), 1)


def along_where(stem: Stem, s: dict) -> str:
    """A stretch in words: "top to 4.1 km", "12 to 18 km", "31 km to the end"."""
    a, b = s["from_km"], s["to_km"]
    end = "the end" if b >= stem.length_km - 0.05 else km_said(b)
    return f'{"top" if a < 0.05 else km_said(a)} to {end}'


def along_table(stem: Stem, rows: list[dict], places: list[dict]) -> str:
    """The same as a table: each stretch where the five days do not change, with the places on it."""
    dates = next((r["dates"] for r in rows if r["dates"]), [])[:5]
    e = html.escape
    head = "".join(f'<th scope="col">{e(pd.Timestamp(d).strftime("%a"))}</th>' for d in dates)
    body = []
    for s in stretches(rows):
        a, b = s["from_km"], s["to_km"]
        where = "Top" if a < 0.05 else km_said(a)
        where += f" to {km_said(b)}" if b < stem.length_km - 0.05 else " to the end"
        on = [p["name"] for p in places if a <= p["km"] < b or (b >= stem.length_km - 0.05 and p["km"] >= a)]
        cells = "".join(f'<td><i style="background:{colour(lv)}"></i>{e(CELL_WORD.get(lv, f"{lv.capitalize()} risk"))}</td>'
                        for lv in s["key"][:len(dates)])
        body.append(f'<tr><th scope="row">{e(where)}{("<span>" + e(", ".join(on)) + "</span>") if on else ""}</th>{cells}</tr>')
    return (f'<table class="fa-t"><caption>Sewage spill risk by stretch, km from the top</caption><thead><tr><th scope="col">Stretch</th>{head}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table>')


def along_section(stem: Stem, rows: list[dict] | None, places: list[dict]) -> str:
    """The forecast along the river: a line of figures for today, the drawing, its key and the table. Nothing when the
    build had no anypoint files to work it out from."""
    if not rows or not any(r["dates"] for r in rows):
        return ""
    dates = next(r["dates"] for r in rows if r["dates"])
    used = {lv for r in rows for lv in r["days"]}
    key = "".join(f'<span><i style="background:{colour(lv)}"></i>{e_(level_said(lv))}</span>'
                  for lv in ["low", "moderate", "high", "very high", "no overflows", "not covered"] if lv in used)
    return (f'<section class="rv" id="along"><h2>Sewage spill risk along the river</h2>'
            f'<p class="fa-lead"><b>{e_(day_name(dates[0]))}:</b> {e_(day_summary(rows, 0))}.</p>'
            f'<div class="rl-sec">{along_svg(stem, rows, places)}{along_svg(stem, rows, places, narrow=True)}'
            f'<p class="key">{key}</p></div>'
            '<p class="rl-note">Each stretch has the forecast a tap on the map gives at its middle: worked out from the '
            f'monitored overflows up to {config.MAX_UPSTREAM_KM:.0f} km upstream and the rain forecast for them, not '
            'hand-checked as a listed place is. A listed place can read higher than the stretch it is on: its level also '
            'counts the E.&#160;coli estimate from the rain at the place itself, which only listed places get. '
            'Low risk is the forecast for sewage pollution, not a safety check. '
            'SwimSignal has overflow data for England only, so a stretch in Wales or Scotland is not covered.</p>'
            f'<details class="more"><summary>The levels by stretch</summary>{along_table(stem, rows, places)}</details></section>')


def e_(s: str) -> str:
    return html.escape(s)


def structured_data(stem: Stem, url: str, now: pd.Timestamp, root: str, title: str) -> str:
    """The page's JSON-LD (as a water's page has it, water_pages.structured_data): the river, a RiverBodyOfWater, with
    its Welsh name, a point halfway down it and the country, and the WebPage about it with the build's time. No level
    and no count: nothing a reader could take for a measurement of the water."""
    place = {"@type": "RiverBodyOfWater", "@id": f"{url}#place", "name": stem.name, "url": url,
             "description": f"A river in the OS Open Rivers network, {km_said(stem.length_km)} from its top"
                            + (f" to the {MOUTH_SAID.get(stem.into, stem.into)}." if stem.end_kind == "meets" and stem.into else "."),
             "containedInPlace": {"@type": "Country", "name": "United Kingdom"}}
    if stem.welsh:
        place["alternateName"] = stem.welsh
    if stem.middle:
        place["geo"] = {"@type": "GeoCoordinates", "latitude": round(stem.middle[1], 5), "longitude": round(stem.middle[0], 5)}
    page_ = {"@type": "WebPage", "@id": url, "url": url, "name": f"{title} · SwimSignal", "about": {"@id": f"{url}#place"},
             "inLanguage": "en-GB", "dateModified": now.tz_convert("UTC").isoformat(timespec="minutes"),
             "isPartOf": {"@type": "WebSite", "name": "SwimSignal", "url": root}}
    data = json.dumps({"@context": "https://schema.org", "@graph": [place, page_]}, ensure_ascii=False, separators=(",", ":"))
    return '<script type="application/ld+json">' + data.replace("<", "\\u003c") + "</script>"


PASSPORT_CSS = river_passport.CSS

ALONG_CSS = """
/* The forecast along the river: one row a day, the level colours of the places' bars (LEVEL_COLOUR) and the map's
   for no overflow upstream and not covered. */
.fa { width:100%; max-width:920px; height:auto; display:block; margin:4px auto 0; font-family:var(--font-text); }
.fa.fa-n { display:none; } @media (max-width: 619px) { .fa.fa-w { display:none; } .fa.fa-n { display:block; } }
.fa .fa-d { font-size:13px; font-weight:600; fill:var(--ink); } .fa .km { font-size:12px; fill:var(--muted); }
.fa .fa-p { stroke:var(--ink); stroke-width:1.5; } .fa .fa-pl { font-size:12.5px; font-weight:600; fill:var(--ink); }
.fa a:hover .fa-pl, .fa a:focus .fa-pl { fill:var(--brand); text-decoration:underline; }
.fa .fa-nc { opacity:.55; }
.fa-lead { margin:6px 0 0; max-width:640px; }
#along .key span i { border-radius:2px; }   /* the along key's level swatches only: the river line's marks are round */
table.fa-t { border-collapse:collapse; width:100%; max-width:720px; font-size:0.8125rem; margin:8px 0; }
.fa-t caption { text-align:left; color:var(--muted); padding:4px 0; }
.fa-t th, .fa-t td { text-align:left; padding:6px 6px 6px 0; border-top:1px solid var(--line); vertical-align:top; }
.fa-t th[scope=row] { font-weight:600; } .fa-t th[scope=row] span { display:block; font-weight:400; color:var(--muted); }
.fa-t td i { display:inline-block; width:8px; height:8px; border-radius:2px; margin-right:5px; }
@media (max-width: 619px) { .fa-t td { font-size:0.75rem; } .fa-t td i { display:block; width:100%; height:5px; margin:0 0 3px; } }
"""


# --------------------------------------------------------------------------- the pages, for the build and the script


JOIN_M = 40_000.0    # pieces of a river named otherwise between them are joined when this near (join_pieces)
CANAL = re.compile(r"(?i)\bcanal\b")   # OS names some canal links as rivers ("Kennet and Avon Canal"): no page
MIN_OVERFLOWS = 5   # a river with no listed place gets a page when at least this many monitored overflows are on it
# The 48 pages first published on 14 December 2026 (PR #945), each with one listed place on it: a page whose title
# changes under the naming rule keeps its old address as a page that sends the reader on (moved_pages).
FIRST_SLUGS = {
    "blackaton-brook": "osm-blackaton-shilley-pool", "burbage-brook": "osm-burbage-padley-gorge",
    "gordale-beck": "gordale-janets-foss", "little-ouse-river": "little-ouse-santon-downham", "river-allen": "allen-plankey-mill",
    "river-avon-hampshire": "bw-ukj3308-19001", "river-avon-bristol": "avon-warleigh-weir", "river-barle": "barle-tarr-steps",
    "river-bradford": "osm-bradford-youlgrave", "river-cam": "bw-ukh1201-09801", "river-coquet": "coquet-rothbury",
    "river-dane": "osm-dane-three-shires-head", "river-dart": "dart-spitchwick", "river-dee": "bw-ukd6300-40752",
    "river-derwent": "derwent-slippery-stones", "river-dove": "dove-dovedale", "river-duddon": "duddon-birks-bridge",
    "river-eden": "eden-armathwaite", "river-esk": "esk-tongue-pot", "river-fowey": "fowey-golitha-falls",
    "river-frome": "bw-ukk2301-36051", "river-great-ouse": "great-ouse-houghton", "river-itchen": "osm-itchen-compton-lock",
    "river-lathkill": "osm-lathkill-dale", "river-lune": "lune-devils-bridge", "river-medway": "medway-tonbridge",
    "river-nidd": "bw-uke2203-08903", "river-ouse": "ouse-barcombe-mills", "river-plym": "plym-cadover-bridge",
    "river-ribble": "bw-ukd4308-46501", "river-rivelin": "osm-rivelin-plunge-pool", "river-severn": "bw-ukg2100-36070",
    "river-south-tyne": "south-tyne-featherstone", "river-stour": "bw-ukh1401-11051", "river-swale": "bw-uke2204-08905",
    "river-tame": "osm-tame-dosthill", "river-tees": "tees-low-force", "river-teign": "teign-fingle-bridge",
    "river-teme": "bw-ukg2200-36060", "river-test": "osm-test-chilbolton", "river-thames": "bw-ukj1102-11941",
    "river-tone": "bw-ukk2304-35201", "river-ure": "ure-aysgarth", "river-waveney": "bw-ukh1406-10712",
    "river-wharfe": "bw-uke4100-08901", "river-windrush": "windrush-minster-lovell", "river-wye": "wye-hereford",
    "river-wye-derbyshire": "osm-wye-chee-dale"}
# Later pages whose address changed, each found by the first link of its river's stem: the Yorkshire Don was written
# as "sheffield-and-south-yorkshire-navigation" until 20 December 2026 (join_pieces), and once it was a River Don
# page the Tyneside Don's "river-don" took a town (qualify). Each old address sends the reader on (moved_pages).
LATER_SLUGS = {"river-don": "54E99BC1-A57C-4921-BAC4-25B1ADAC4DF7",
               "sheffield-and-south-yorkshire-navigation": "A8475D93-5F07-4B33-A5C1-9170E08F6E3E"}
# Each river's region on the index page: the area of the company with most overflows on the river itself.
REGIONS = {"United Utilities": "North West", "Northumbrian Water": "North East", "Yorkshire Water": "Yorkshire",
           "Severn Trent Water": "Midlands", "Anglian Water": "East of England", "Thames Water": "London and the Thames Valley",
           "Southern Water": "South East", "Wessex Water": "Wessex", "South West Water": "Devon and Cornwall",
           "Dwr Cymru Welsh Water": "Wales and the border"}
REGION_SAID = {"North West": "Cumbria, Lancashire, Greater Manchester, Merseyside and Cheshire",
               "North East": "Northumberland, Tyne and Wear, Durham and Teesside", "Yorkshire": "Yorkshire",
               "Midlands": "the East and West Midlands", "East of England": "Lincolnshire, East Anglia and Essex",
               "London and the Thames Valley": "London, Oxfordshire, Berkshire and the Thames Valley",
               "South East": "Kent, Sussex, Hampshire and the Isle of Wight",
               "Wessex": "Somerset, Dorset, Wiltshire and Bristol", "Devon and Cornwall": "Devon and Cornwall",
               "Wales and the border": "rivers mostly in Wales"}
LIVE_COLS = ["status", "data_state", "has_live", "latest_event_start", "latest_event_end", "site_name", "company"]
FOLDER = "river"
LEVELS_JS = Path(__file__).with_name("river_page_levels.cjs")   # the places' levels by levels.js, in Node
ALONG_JS = Path(__file__).with_name("river_page_forecast.cjs")  # the forecast along the river by anypoint.js, in Node
PLACES = config.RAW / "places.json"                              # OS Open Names: cities, towns, then smaller places
WELSH = re.compile(r"^(Y|Yr) |dd|ll|ff|^Caer|^Cas|^Aber|^Llan|^Pont|^Tref|^Ystrad|wy")   # tells a Welsh name of a pair


def towns(path: Path = PLACES) -> tuple[list, list]:
    """(cities, towns) of places.json, which runs cities A-Z, towns A-Z, then smaller places A-Z (as
    scripts/make_waters.py reads it for the search's "near")."""
    if not path.is_file():
        return [], []
    places = json.loads(path.read_text())["places"]
    resets = [i for i in range(1, len(places)) if places[i - 1][0][0] in "WXYZ" and places[i][0][0] == "A"]
    if len(resets) < 2:
        return [], places
    return places[:resets[0]], places[resets[0]:resets[1]]


ON_RIVER_KM = 3.0   # a city or town this near the main stem is on the river (places.json is to 0.01 degree)


def _km(a: tuple[float, float], lon: float, lat: float) -> float:
    return math.hypot((a[1] - lat) * 111.2, (a[2] - lon) * 111.2 * math.cos(math.radians(lat)))


def _english(names: list[str]) -> str:
    """A Welsh place with both names is in the list twice at one point ("Cas-Gwent" and "Chepstow"): the English one."""
    return next((n for n in names if not WELSH.search(n)), names[0])


def place_name(places: tuple[list, list], line: list[tuple[float, float]]) -> str | None:
    """What a river is told apart by: the city on it nearest its end (the Avon at Bristol), else the town on it nearest
    its middle, else "near" the city or town nearest its middle (the Esk in Eskdale passes no town). `line` is
    (lon, lat) every km down the main stem; on it is within ON_RIVER_KM of the line."""
    cities, tns = places
    if not line or not (cities or tns):
        return None
    mid = line[len(line) // 2]

    def on(group):   # place -> (km down the line it is nearest, distance)
        out = {}
        for p in group:
            if abs(p[1] - mid[1]) > 3 or abs(p[2] - mid[0]) > 5:
                continue
            d, k = min((_km(p, lon, lat), k) for k, (lon, lat) in enumerate(line))
            if d <= ON_RIVER_KM:
                out[str(p[0]).split(",")[0].strip()] = (k, d)
        return out
    c = on(cities)
    if c:
        far = max(k for k, _ in c.values())
        return _english(sorted(n for n, (k, _) in c.items() if k == far))
    t = on(tns)
    if t:
        best = min(abs(k - len(line) // 2) for k, _ in t.values())
        return _english(sorted((n for n, (k, _) in t.items() if abs(k - len(line) // 2) == best), key=lambda n: t[n][1]))
    every = cities + tns
    d = [_km(p, *mid) for p in every]
    return "near " + _english([str(every[i][0]).split(",")[0].strip() for i in range(len(every)) if d[i] == min(d)])


def point_at(net: RiverNetwork, eidx, stem: Stem, km: float) -> tuple[float, float]:
    """(lon, lat) of the point km from the top along the stem. A repair join has no geometry of its own: a point on
    one is the end of the drawn link before it (or the start of the one after)."""
    drawn = [lid for lid in stem.links if lid in net.links.index]
    if not drawn:
        raise ValueError("a stem with no drawn link")
    for lid in drawn:
        u, v, _ = eidx[lid]
        a, b = stem.node_km[u], stem.node_km[v]
        if km <= b or lid == drawn[-1]:
            geom = net.links.at[lid, "geometry"]
            p = geom.interpolate(min(max((km - a) / (b - a), 0.0), 1.0) if b > a else 0.0, normalized=True)
            return bng_to_lonlat(p.x, p.y)
    raise AssertionError("unreachable")


@dataclass
class River:
    """One river to write: its links (river_component, grown), its listed places and the overflows on its own links."""
    name: str
    comp: set[str]
    places: list[str] = field(default_factory=list)
    on_links: list[str] = field(default_factory=list)   # site ids of the overflows on the river's own links
    stem: Stem | None = None


def _union(groups: list[set[str]]) -> list[set[str]]:
    """Merge sets that share a member."""
    out: list[set[str]] = []
    for g in groups:
        g = set(g)
        hit = [o for o in out if o & g]
        for o in hit:
            g |= o
            out.remove(o)
        out.append(g)
    return out


def join_pieces(net: RiverNetwork, eidx, names, parts: list[tuple[str, set[str]]],
                join_m: float = JOIN_M) -> list[tuple[str, set[str]]]:
    """Pieces of one river: where the water leaving a piece reaches a piece of the same name within join_m downstream,
    across reaches named otherwise (the Thames below Woolwich Reach, the Severn's estuary below Gloucester, the Great
    Ouse below the Hundred Foot), the two and the way between are one river. grow_river bridges only GAP_M."""
    g = net.graph
    of = {lid: i for i, (_, comp) in enumerate(parts) for lid in comp}
    up = list(range(len(parts)))

    def find(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    extra: dict[int, set[str]] = {}
    forms = net.links["form"]
    for i, (name, comp) in enumerate(parts):
        for t in sorted({eidx[lid][1] for lid in comp}):
            if any(g.edges[t, s]["link"] in comp for s in g.successors(t)):
                continue
            reach = _walk(net, eidx, t, True, join_m)
            # a piece of the same name, not a link of the name inside another river: the Don carries two
            # Sheffield and South Yorkshire Navigation links, and a Navigation piece above it took the Don's page
            hits = sorted((d, m) for m, (d, lid) in reach.items()
                          if lid is not None and names.get(lid) == name and of.get(lid, i) != i and parts[of[lid]][0] == name)
            hits = [(d, m) for d, m in hits if not any(CANAL.search(names.get(x, "")) or forms.get(x) == "canal"
                                                       for x in _path(net, eidx, reach, m, True))]
            if hits:   # never by way of a canal: the Kennet and Avon would join the two Avons
                m = hits[0][1]
                j = of[reach[m][1]]
                a, b = find(i), find(j)
                if a != b:
                    up[a] = b
                extra.setdefault(i, set()).update(_path(net, eidx, reach, m, True))
    out: dict[int, tuple[str, set[str]]] = {}
    for i, (name, comp) in enumerate(parts):
        r = find(i)
        n, c = out.get(r, (name, set()))
        out[r] = (n, c | comp | extra.get(i, set()))
    return list(out.values())


def plan_rivers(net: RiverNetwork, eidx, names, levels: dict, table: pd.DataFrame | None = None,
                min_overflows: int = MIN_OVERFLOWS, places_file: Path = PLACES,
                say: Callable[[str], None] = lambda _: None) -> list[tuple[Stem, list[str]]]:
    """The rivers to write, each with its listed places. A river is the network's own: links of one name that touch
    (river_component), with short reaches named otherwise bridged (grow_river). It starts from a listed place on it
    (each place on a river snaps to the nearest link of the river's English name within PLACE_SNAP_M; places in the
    Scotland trial are left out: Scottish Water's overflows join the overflow table only with the trial on, and their
    spills are not in the poll history), or from the overflows of `table` on its links, when there are at least
    `min_overflows` of them. Two rivers can share a name. A part of a river whose places, or with no place whose top,
    middle and end, all lie within PLACE_SNAP_M of a longer same-name river's main stem is that river (a braided side
    channel). Titles are qualified only when two rivers share a name (qualify); slugs are unique."""
    english = pd.Series(names).reindex(net.links.index)
    welsh = welsh_names(net)
    # seeds: each listed place's link, then each overflow's named link
    seeds: dict[str, list[str]] = {}       # link -> place ids
    for k, v in sorted(levels.items()):
        if v.get("kind") != "river" or not v.get("river") or v.get("trial") == "scotland":
            continue
        named = net.links[english == v["river"]]
        pt = Point(*lonlat_to_bng(v["lon"], v["lat"]))
        idx = named.sindex.nearest(pt, return_all=False, max_distance=PLACE_SNAP_M) if not named.empty else None
        if idx is None or idx.shape[1] == 0:
            say(f"{v['river']}: {k} is not within {PLACE_SNAP_M / 1000:.1f} km of a link of that name")
            continue
        seeds.setdefault(named.index[idx[1, 0]], []).append(k)
    on_link: dict[str, list[str]] = {}     # named link -> overflow site ids on it
    if table is not None and len(table):
        for sid, lid in zip(table["site_id"], table["link_id"]):
            if isinstance(lid, str) and lid in eidx and names.get(lid):
                on_link.setdefault(lid, []).append(str(sid))
    # the raw components, once each
    comp_of: dict[str, int] = {}
    comps: list[set[str]] = []
    for lid in [*seeds, *on_link]:
        if lid not in comp_of:
            c = river_component(net, eidx, names, lid)
            for x in c:
                comp_of[x] = len(comps)
            comps.append(c)
    count = [0] * len(comps)
    for lid, ids in on_link.items():
        count[comp_of[lid]] += len(ids)
    by_name = Counter()
    for i, c in enumerate(comps):
        by_name[names[next(iter(c))]] += count[i]
    placed = {comp_of[lid] for lid in seeds}
    # grow only what could reach a page: a component with a place, or one whose name has enough overflows in all
    grow = [i for i in range(len(comps)) if i in placed or (count[i] and by_name[names[next(iter(comps[i]))]] >= min_overflows)]
    grown = {i: grow_river(net, eidx, names, comps[i]) for i in grow}
    # components that one grown river joins are one river
    merged = _union([{j for x in grown[i] if (j := comp_of.get(x)) is not None} | {i} for i in grow])
    parts = [(names[next(iter(comps[min(g)]))], set().union(*(grown.get(i, comps[i]) for i in g))) for g in merged]
    rivers: list[River] = []
    for name, comp in join_pieces(net, eidx, names, parts):
        if CANAL.search(name):
            continue
        on = sorted({s for lid in comp for s in on_link.get(lid, [])})
        ps = sorted({p for lid in comp for p in seeds.get(lid, [])})
        if ps or len(on) >= min_overflows:
            rivers.append(River(name, comp, ps, on))
    ends = {eidx[lid][1] for r in rivers for lid in r.comp}
    sea = at_sea(net, ends)   # once for every river's possible end, not per river
    for r in rivers:
        r.stem = main_stem(net, eidx, names, r.comp, r.name, sea)
    # side channels: a shorter river of the same name lying along a longer one's stem is that river
    kept: list[River] = []
    for r in sorted(rivers, key=lambda r: (-r.stem.length_km, r.name)):
        def along(host: River) -> bool:
            if r.places:
                return all(place_km(net, host.stem, levels[k]["lon"], levels[k]["lat"], eidx) is not None for k in r.places)
            pts = [point_at(net, eidx, r.stem, km) for km in (0.0, r.stem.length_km / 2, r.stem.length_km)]
            return all(place_km(net, host.stem, lon, lat, eidx) is not None for lon, lat in pts)
        host = next((h for h in kept if h.name == r.name and along(h)), None)
        if host is None:
            kept.append(r)
        else:
            host.places = sorted(set(host.places) | set(r.places))
            host.on_links = sorted(set(host.on_links) | set(r.on_links))
    shared = Counter(r.name for r in kept)
    near = towns(places_file) if any(n > 1 for n in shared.values()) else ([], [])
    for r in kept:
        r.stem.middle = point_at(net, eidx, r.stem, r.stem.length_km / 2)
        if shared[r.name] > 1:
            line = [point_at(net, eidx, r.stem, k) for k in range(0, int(r.stem.length_km) + 1)]
            r.stem.near = place_name(near, line)
    qualify([r.stem for r in kept])
    out, used = [], set()
    for r in sorted(kept, key=lambda r: r.stem.title):
        r.stem.welsh = welsh.get(r.name)
        r.stem.slug = slug(r.stem.title)
        n = 2
        while r.stem.slug in used:   # the qualifier could not tell them apart
            r.stem.slug = f"{slug(r.stem.title)}-{n}"
            n += 1
        used.add(r.stem.slug)
        r.stem.title = TITLE_SAID.get(r.stem.slug, r.stem.title)
        r.stem.on_links = len(r.on_links)
        out.append((r.stem, r.places))
    return out


# A page's name said another way than the town it was told apart by. The address is made from the town, and stays.
TITLE_SAID = {"river-ouse-haywards-heath": "River Ouse (Sussex)"}   # as its listed place says it, "River Ouse (Sussex)"


def qualify(stems: list[Stem]) -> None:
    """Each stem's title: its name, and where two rivers share the name, the city or town it is told apart by
    (place_name): "River Avon (Bristol)", "River Avon (Salisbury)".
    Where two of a name are near the same town, the water each runs into follows ("River Derwent (Keswick, into the
    River Greta)"); a tie after that is left to the slug's number."""
    by = Counter(s.name for s in stems)
    for s in stems:
        s.title = f"{s.name} ({s.near})" if by[s.name] > 1 and s.near else s.name
    titles = Counter(s.title for s in stems)
    for s in stems:
        if titles[s.title] > 1 and by[s.name] > 1 and s.into and s.near:
            s.title = f"{s.name} ({s.near}, to the sea)" if s.end_kind == "sea" else f"{s.name} ({s.near}, into the {s.into})"


def live_table(geo: dict) -> pd.DataFrame:
    """Each overflow's live state, by site id, from a build's overflows.geojson."""
    df = pd.DataFrame([f["properties"] for f in geo.get("features", [])])
    if df.empty:
        return pd.DataFrame(columns=LIVE_COLS)
    df = df.drop_duplicates("site_id").set_index("site_id")
    for c in LIVE_COLS:
        if c not in df:
            df[c] = None
    # ISO 8601 per value: with one format guessed from the first, a time with a fraction of a second
    # ("2026-12-19T00:38:00.400000+00:00", United Utilities and South West Water) was read as none (20 December 2026:
    # 1,011 of 13,820 ends).
    for c in ("latest_event_start", "latest_event_end"):
        df[c] = pd.to_datetime(df[c], utc=True, errors="coerce", format="ISO8601")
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
        """An overflow's spills, worked out once however many rivers it is on."""
        memo = self.__dict__.setdefault("_memo", {})
        if site_id not in memo:
            memo[site_id] = self._of(site_id, row)
        return [dict(x) for x in memo[site_id]]

    def _of(self, site_id: str, row: dict) -> list[dict]:
        current = self.current.get(site_id, row)
        gaps = self.replay._gap_spans(self.coverage.get(current.get("company")))
        rows = self.by_site.get(site_id) or []
        return close_spills(self.replay.spill_intervals(rows, current, self.now, gaps), [*rows, current])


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
        out.append(dict(id=k, name=short, km=km, level=v.get("level"), days=v.get("days", []), official=v.get("official")))
    return out


def build_pages(out: Path, net: RiverNetwork, table: pd.DataFrame, levels: dict, now: pd.Timestamp, overflow_pages: set[str],
                foot: str, wrap: Callable[[str, str], str], spills: Spills | None = None, anypoint: Path | None = None,
                root: str = ROOT, min_overflows: int = MIN_OVERFLOWS, say: Callable[[str], None] = lambda _: None,
                passport=None, york: dict | None = None) -> list[dict]:
    """Write out/river/<slug>/index.html for every river with a listed place or at least `min_overflows` monitored
    overflows on it (plan_rivers), and return a row for each page written: {slug, title, river, km, into, region,
    overflows, on_links, states, places (ids), spills_in_window, water, along}. `table` is the overflow table with the
    live columns (with_live); `wrap(html, path)` adds the site's header, share tags and counter for the page at
    root + path. `anypoint` is a site folder holding data/anypoint/ (the build's own): the forecast along each river is
    worked out from it (run_along); without it, or if that fails, the pages have no such section and `say` says why.
    `passport` (river_passport.Inputs) adds each river's gauges, rain, group samples, links and sources; a failure there
    leaves that page without them and `say` says why."""
    import time
    t0 = time.perf_counter()
    eidx, names = edge_index(net), _names(net)
    table = with_bng(table)
    plan = plan_rivers(net, eidx, names, levels, table, min_overflows=min_overflows, say=say)
    t1 = time.perf_counter()
    points = {stem.slug: along_points(net, eidx, stem) for stem, _ in plan}
    got: dict[str, list] = {}
    if anypoint is not None and (anypoint / "data" / "anypoint" / "overflow_days.json").is_file():
        try:
            got = run_along(anypoint, points, now.tz_convert(LONDON).date().isoformat(), now)
        except Exception as e:  # noqa: BLE001 - the pages stand without the forecast along the river
            say(f"river pages: no forecast along the rivers: {e}")
    elif anypoint is not None:
        say("river pages: no data/anypoint/overflow_days.json, so no forecast along the rivers")
    t2 = time.perf_counter()
    by_site = ({str(r["site_id"]): r for r in table[table["site_id"].isin({p.site_id for ps in POSSIBLY_CONNECTED.values() for p in ps})]
                .to_dict("records")} if "site_id" in table else {})
    rows = []
    for stem, _ in plan:
        joins = overflow_joins(net, eidx, names, stem, table)
        if spills is not None:
            for j in joins:
                j.spills = spills.of(j.site_id, j.row)
        mark_recent(joins, now)
        water = spill_water(joins, stem, now)
        tribs = tributaries(net, eidx, names, stem)
        places = places_on(net, eidx, stem, levels)
        along = along_rows(points[stem.slug], got[stem.slug]) if stem.slug in got else None
        d = out / FOLDER / stem.slug
        d.mkdir(parents=True, exist_ok=True)
        pp, pp_n = ("", ""), {}
        if passport is not None:
            try:
                pp = river_passport.sections(stem, net, eidx, passport, now, place_km, len(places))
                pp_n = river_passport.summary(stem, net, eidx, passport, now, place_km)
            except Exception as ex:  # noqa: BLE001 - the page stands without its passport
                say(f"river pages: no passport for {stem.slug}: {ex}")
        possible = possible_section(stem.slug, stem.name, by_site, now, overflow_pages)
        (d / "index.html").write_text(wrap(page(stem, joins, water, places, tribs, now, overflow_pages, foot, along, root, pp, possible, york),
                                           f"{FOLDER}/{stem.slug}/"))
        states = Counter(live_state(j) for j in joins)
        rows.append(dict(slug=stem.slug, title=stem.title or stem.name, river=stem.name, km=round(stem.length_km, 1), top=stem.links[0],
                         into=stem.into, region=region(joins), overflows=len(joins), on_links=stem.on_links,
                         welsh=stem.welsh, line=find_line(net, eidx, stem),
                         on_river=sum(1 for j in joins if not j.via), states=dict(states),
                         places=[p["id"] for p in places], tributaries=len(tribs), **pp_n,
                         spills_in_window=sum(len(window_spills(j, now)) for j in joins if live_state(j) in ("discharging", "recent")),
                         water=[w for w in water if w["from_km"] is not None or w["eta_h"] is not None],
                         along=None if along is None else {lv: round(sum(s["to_km"] - s["from_km"] for s in stretches(along, 0) if s["key"][0] == lv), 1)
                                                           for lv in {r["days"][0] for r in along if r["days"]}}))
    t3 = time.perf_counter()
    say(f"river pages: {len(rows)} planned in {t1 - t0:.1f} s, forecast along them in {t2 - t1:.1f} s "
        f"({sum(len(v) for v in points.values())} points), written in {t3 - t2:.1f} s")
    (out / FOLDER).mkdir(parents=True, exist_ok=True)
    (out / FOLDER / "index.html").write_text(wrap(index_page(rows, now, foot), f"{FOLDER}/"))
    import shutil
    shutil.copy(PLAY_JS, out / PLAY_JS.name)   # the time control, beside page.css (a page's base is the site's root)
    if any(r["slug"] in york_page.GAUGES for r in rows):   # the script that reads York's gauges, on the Ouse's and Foss's pages
        shutil.copy(Path(__file__).with_name("site") / york_page.JS, out / york_page.JS)
    return rows


def with_bng(table: pd.DataFrame) -> pd.DataFrame:
    """The table with each overflow's British National Grid metres (_x, _y), worked out once for every river."""
    if "_x" in table or not len(table):
        return table
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, 27700, always_xy=True).transform(table["lon"].to_numpy(float), table["lat"].to_numpy(float))
    return table.assign(_x=x, _y=y)


def region(joins: list[Join]) -> str:
    """The river's region: the area of the company with most overflows on the river itself, else up its streams."""
    on = [j.row.get("company") for j in joins if not j.via] or [j.row.get("company") for j in joins]
    c = Counter(REGIONS.get(x) for x in on if REGIONS.get(x))
    return c.most_common(1)[0][0] if c else "Other rivers"


def moved(rows: list[dict]) -> dict[str, str]:
    """The first pages' addresses (FIRST_SLUGS, by place) and later ones (LATER_SLUGS, by the stem's first link) whose
    river is now written under another: old slug -> new slug."""
    now = {r["slug"] for r in rows}
    by_place = {p: r["slug"] for r in rows for p in r["places"]}
    by_top = {r["top"]: r["slug"] for r in rows if r.get("top")}
    out = {old: by_place[pid] for old, pid in FIRST_SLUGS.items() if old not in now and pid in by_place}
    return out | {old: by_top[lid] for old, lid in LATER_SLUGS.items() if old not in now and lid in by_top}


INDEX_TITLE = "Rivers: sewage spill risk and storm overflows"


def index_page(rows: list[dict], now: pd.Timestamp, foot: str = "") -> str:
    """river/index.html: every river page, by region (the area of the company with most overflows on the river), A-Z
    within each, as plain links with the river's length and overflows. No level: it is the way in, and a level here
    would be a day old when a search shows it."""
    e = html.escape
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["region"], []).append(r)
    order = [g for g in REGION_SAID if g in by] + sorted(g for g in by if g not in REGION_SAID)
    toc = "".join(f'<li><a href="river/#{slug(g)}">{e(g)}</a> <span class="n">{len(by[g])}</span></li>' for g in order)
    groups = []
    for g in order:
        items = "".join(f'<li><a href="river/{e(r["slug"])}/">{e(r["title"])}</a> <span class="n">{km_said(r["km"])}, '
                        f'{r["overflows"]} overflow{"s" if r["overflows"] != 1 else ""}</span></li>'
                        for r in sorted(by[g], key=lambda r: r["title"].removeprefix("River ").casefold()))
        said = f'<p class="small">{e(REGION_SAID[g][0].upper() + REGION_SAID[g][1:])}.</p>' if g in REGION_SAID else ""
        groups.append(f'<section class="rg"><h2 id="{slug(g)}">{e(g)}</h2>{said}<ul class="rivers">{items}</ul></section>')
    n = len(rows)
    desc = (f"{n} rivers in England and on the Welsh border: five-day sewage spill risk and every monitored storm "
            "overflow, by region. A forecast, not a water test.")
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="../"><title>{e(INDEX_TITLE)} · SwimSignal</title><meta name="description" content="{e(desc)}">
<link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="page.css"><link rel="preload" href="fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>{INDEX_CSS}</style></head>
<body class="wide"><header class="top"><a class="brand" href="./">{BRAND_SVG}SwimSignal</a><nav aria-label="Site"><a href="index.html?map=1">Map</a><a href="plan/">Plan a swim</a><a href="saved/">Saved places</a><a href="about.html">About</a></nav></header>
<main class="doc wide">
<h1>Rivers</h1>
<p class="lead">{n} rivers in England and on the Welsh border, each with its own page: the sewage spill risk along it for the next five days, every
monitored storm overflow on it and up the streams that feed it, and which of them spilled in the last 48 hours. A river
is here when it has a listed swim spot or at least {MIN_OVERFLOWS} monitored overflows on it. It is a forecast, not a water test.</p>
<div class="rfind" id="rfind" hidden><label for="rq">Find a river</label><input type="search" id="rq" autocomplete="off" spellcheck="false">
<p class="small" id="rsaid" role="status"></p></div>
<nav class="toc" id="rtoc" aria-labelledby="toc-h"><h2 id="toc-h">Regions</h2><ol>{toc}</ol></nav>
{"".join(groups)}
<p class="small">Regions are the water companies' areas: a river is under the company with most overflows on it. River network: OS Open Rivers, contains OS data © Crown copyright and database right. Updated {e(now.tz_convert(LONDON).strftime("%H:%M on %A %-d %B"))}.</p>
</main>
{foot}
{INDEX_JS}
</body></html>
"""


# The find box: hides the rivers whose name does not hold what is typed, and the regions left with none. Without the
# script there is no box and the whole list stays.
INDEX_JS = """<script>
(function () {
  'use strict';
  var $ = function (s) { return document.getElementById(s); }, q = $('rq');
  var plain = function (s) { return s.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '').replace(/[\\u2018\\u2019']/g, '').toLowerCase().replace(/\\s+/g, ' ').trim(); };
  var groups = [].map.call(document.querySelectorAll('.rg'), function (el) {
    return { el: el, li: [].map.call(el.querySelectorAll('li'), function (li) { return { el: li, name: plain(li.querySelector('a').textContent) }; }) }; });
  function draw() {
    var t = plain(q.value), n = 0;
    groups.forEach(function (g) {
      var k = 0;
      g.li.forEach(function (x) { var on = t.split(' ').every(function (w) { return x.name.indexOf(w) >= 0; }); x.el.hidden = !on; if (on) k++; });
      g.el.hidden = !k; n += k;
    });
    $('rtoc').hidden = !!t;
    $('rsaid').textContent = !t ? '' : n ? n + (n === 1 ? ' river' : ' rivers') : 'No river page has that name. A river is here when it has a listed swim spot or enough monitored overflows.';
  }
  q.addEventListener('input', draw); $('rfind').hidden = false; if (q.value) draw();
})();
</script>"""


INDEX_CSS = """
.rfind { max-width:420px; margin:20px 0 8px; } .rfind label { display:block; font-weight:600; margin:0 0 6px; }
.rfind input { width:100%; min-height:48px; padding:0 14px; font:inherit; font-size:1rem; color:var(--ink); }
.rfind p { min-height:1.5em; margin:6px 0 0; }
.toc ol { columns:2; padding-left:0; list-style:none; } .toc li { break-inside:avoid; margin:0; padding:3px 0; }
ul.rivers { list-style:none; padding:0; margin:8px 0 20px; columns:2; column-gap:28px; }
@media (max-width: 619px) { ul.rivers, .toc ol { columns:1; } }
ul.rivers li { break-inside:avoid; margin:0; padding:9px 0; border-top:1px solid var(--line); }
ul.rivers a { font-weight:600; } .n { color:var(--muted); font-size:var(--fs-note); }
"""


FIND_KM = 2.0   # the search's points down a river, this far apart: a town's rivers are those passing within 4 km of it


def find_line(net: RiverNetwork, eidx, stem: Stem) -> list[list[float]]:
    """[lat, lon] from the river's top to its mouth, about every FIND_KM, to three places (about 100 m)."""
    n = max(1, math.ceil(stem.length_km / FIND_KM))
    pts = (point_at(net, eidx, stem, stem.length_km * i / n) for i in range(n + 1))
    return [[round(lat, 3), round(lon, 3)] for lon, lat in pts]


def find_index(rows: list[dict]) -> dict:
    """river/find.json, for the site's search (preview/model.js, riversNamed and riversNear): every river page as
    [slug, title, river's name, Welsh name, length km, overflows, points]."""
    return {"rivers": [[r["slug"], r["title"], r["river"], r.get("welsh") or "", r["km"], r["overflows"], r["line"]]
                       for r in rows]}


def index(rows: list[dict]) -> dict:
    """river/index.json: each listed place's river page, {"places": {place id: [slug, title]}}, for the place page's
    link (preview/app.js, riverLink)."""
    return {"places": {pid: [r["slug"], r["title"]] for r in rows for pid in r["places"]}}
