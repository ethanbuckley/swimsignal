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
"""
from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass, field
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


def mark_recent(joins: list[Join], now: pd.Timestamp, hours: float = config.RECENT_SPILL_HOURS) -> None:
    for j in joins:
        end = j.row.get("latest_event_end")
        end = pd.Timestamp(end) if end not in (None, "") and pd.notna(end) else None
        j.row["_recent"] = bool(end is not None and now - end <= pd.Timedelta(hours=hours))


def spill_water(joins: list[Join], stem: Stem, now: pd.Timestamp, v_ms: float = config.RIVER_VELOCITY_MS,
                t90_h: float = config.T90_HOURS) -> list[dict]:
    """Where water from each recent or running spill may be on the stem now: {from_km, to_km, age_h, site_id}.
    Water released at t is (now - t) x v below the overflow; the band runs from the end of the spill (now, if it is
    running) to its start. Water still on its way down a stream shows nothing on the stem yet."""
    out = []
    for j in joins:
        st = live_state(j)
        if st not in ("discharging", "recent"):
            continue
        start = j.row.get("latest_event_start")
        if start in (None, "") or pd.isna(start):
            continue
        start = pd.Timestamp(start)
        end = now if st == "discharging" else pd.Timestamp(j.row["latest_event_end"])
        if end < start:
            continue
        lead = (now - start).total_seconds() * v_ms - j.to_stem_m
        tail = (now - end).total_seconds() * v_ms - j.to_stem_m
        if lead <= 0:
            out.append(dict(site_id=j.site_id, from_km=None, to_km=None, eta_h=-lead / v_ms / 3600, age_h=0.0))
            continue
        a = j.km + max(0.0, tail) / 1000
        b = min(stem.length_km, j.km + lead / 1000)
        if a >= stem.length_km:
            continue
        age = (now - end).total_seconds() / 3600
        out.append(dict(site_id=j.site_id, from_km=a, to_km=b, eta_h=None, age_h=age,
                        strength=10 ** (-max(age, 0) / t90_h)))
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
    if st == "discharging":
        s = j.row.get("latest_event_start")
        said = f"Discharging when the page was updated, since {when(s, now)}" if s else "Discharging when the page was updated"
    else:
        s, e = j.row.get("latest_event_start"), j.row.get("latest_event_end")
        dur = (pd.Timestamp(e) - pd.Timestamp(s)).total_seconds() / 3600 if s and e else None
        said = f"Stopped at {when(e, now)}" + (f" after {hours(dur)}" if dur is not None else "")
    return plain, f"{said}. {where}. {j.row.get('company', '')}."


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
    for w in water:
        if w["from_km"] is None:
            continue
        op = 0.25 + 0.6 * w["strength"]
        parts.append(f'<line x1="{X}" x2="{X}" y1="{y(w["from_km"]):.1f}" y2="{y(max(w["to_km"], w["from_km"] + L / H)):.1f}" '
                     f'class="water" style="opacity:{op:.2f}"/>')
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
        w = next((w for w in water if w["site_id"] == j.site_id), None)
        if w and w["from_km"] is not None:
            a_, b_ = km_said(w["from_km"]), km_said(w["to_km"])
            said += (f" Its water may now be about {a_} down the river (model estimate)." if a_ == b_ else
                     f" Its water may now be {a_} to {b_} down the river (model estimate).")
        elif w and w["eta_h"] is not None:
            said += f" Its water may reach the river in about {hours(w['eta_h'])} (model estimate)."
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
    head = stem.title or stem.name
    title = f"{head}: sewage overflows and spills today"
    desc = (f"{head}: {len(joins)} storm overflows on the river and the streams that feed it, "
            f"{n_dis} discharging and {n_rec} more spilled in the last 48 hours at {as_of}, with where that water may be.")
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="../../"><title>{e(title)} · SwimSignal</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="https://swimsignal.co.uk/river/{e(stem.slug)}/"><link rel="icon" href="icons/icon.svg" type="image/svg+xml">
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
<p class="key"><span><i class="k-dis"></i>Discharging</span><span><i class="k-rec"></i>Spilled in the last 48 hours</span><span><i class="k-q"></i>No spill in 48 hours</span><span><i class="k-u"></i>No current reading</span><span><i class="k-w"></i>Where spill water may be now</span></p>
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
.k-u { border:1.3px dashed var(--ov-none); } .k-w { background:var(--veryhigh); border-radius:2px !important; width:18px !important; height:6px !important; opacity:.7; }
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
