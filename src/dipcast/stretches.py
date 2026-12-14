"""A paddle down a river from one listed spot to another: the route between them and the monitored overflows on it.

For an outing's finish (Swim Together S4, docs/SWIM-TOGETHER-2026-10.md): a paddler who starts at one listed river spot
and gets out at another downstream sees both spots' levels, and what drains into the water between. Neither level is
one for the water between, and the page says so. The build gives each river spot `downstream` in the lite file (the
listed river spots it can paddle to, with the distance) and `stretches` in data/spot/<id>.json (build_site.DETAIL_FIELDS),
one a finish, each overflow in one of three groups:

- `route`: on the route itself. The route is the way down OS Open Rivers' links from the start's place on the network
  to the finish's (RiverNetwork, the links as the forecast mends them, never along a canal: spot_links._out), the
  shortest where a river splits. An overflow is on it when its link is on it, or it is on the start's link below the
  start or on the finish's link above the finish. The route is never longer than MAX_KM, under the forecast's 60 km,
  so every monitored overflow the forecast places on it is listed.
- `side`: on a stream that joins the route between the two, or on a branch of a split river beside it: counted by the
  finish's forecast and not by the start's, and not on the route. Each with where its water first meets the route,
  as km below the start. Only those the finish's forecast counts, within 60 km of the finish by water: a long side
  river has more further up.
- `above`: how many the start's forecast counts that the finish's counts too. They are in both levels.

A pair is left out, rather than guessed, where either spot is not placed on a river link, where its pin was moved
to a main channel (PinLocation.adopted_main_channel; Ethan, 29 Oct 2026: keep refusing them as a paddle's ends), where
the route crosses a lake, or where no route down joins them within MAX_KM.

`river_below` in the lite file is the same walk without that one refusal: the listed river spots below a spot, with
the km, where a pin moved to a main channel stands where the forecast traces from. It is for putting a river's places
in order (the preview's waters and the places among the overflows upstream), not a paddle: an outing's finish reads
`downstream` alone. A pin moved to a main channel stands on it where the side arm leaves, or at the nearest main
channel link, so its km is from there, as the forecast's km to each overflow is. Overflows are the monitored storm overflows the forecast knows; unmonitored outfalls, farm and road
runoff are in no group, and the page says so.
"""

from __future__ import annotations

import heapq
import logging

from dipcast.model.transport import locate_pin, spot_hints
from dipcast.spot_links import _out

log = logging.getLogger(__name__)

MAX_KM = 50.0


def _place(net, r):
    """The spot's pin as forecast_point places it, or None where it is not on a river link. A pin moved to a main
    channel is returned: `walk` keeps it out of the paddles and in the river's order."""
    kind_hint, river_hint = spot_hints(r.kind, r.river)
    pin = locate_pin(net, float(r.lon), float(r.lat), kind_hint=kind_hint, river_hint=river_hint, name=r.name)
    if pin.mode != "river" or pin.snap is None:
        return None
    return pin


def _down(net, node: str, cap_m: float) -> tuple[dict[str, float], dict[str, tuple[str, str]]]:
    """The nodes below `node` within cap_m by the shortest way down, with the metres to each and the edge each was
    reached by (for the path back)."""
    dist, prev, heap = {node: 0.0}, {}, [(0.0, node)]
    while heap:
        d, n = heapq.heappop(heap)
        if d > dist.get(n, float("inf")):
            continue
        for m, e in _out(net, n):
            nd = d + float(e["length"])
            if nd <= cap_m and nd < dist.get(m, float("inf")):
                dist[m], prev[m] = nd, (n, e["link"])
                heapq.heappush(heap, (nd, m))
    return dist, prev


def _link_length(net, lid: str) -> float:
    return float(net.repairs.get(lid, 0.0)) if lid.startswith("repair:") else float(net.links.loc[lid, "length"])


def route(net, a, b, max_km: float = MAX_KM) -> dict | None:
    """The route down from pin a to pin b: its metres, its links (`inner`, wholly on it), each node on it with its
    metres below a, and the two end links with the share of each on it. None where there is none within max_km,
    or it crosses a lake."""
    la, fa, lb, fb = a.snap.link_id, a.snap.frac, b.snap.link_id, b.snap.frac
    len_a = _link_length(net, la)
    if la == lb:
        if fb <= fa:
            return None
        metres = (fb - fa) * len_a
        return None if metres > max_km * 1000 else {"m": metres, "inner": set(), "nodes": {}, "a": (la, fa, fb), "b": (lb, fa, fb)}
    a_end = net.link_nodes(la)[1]
    b_start = net.link_nodes(lb)[0]
    head = (1 - fa) * len_a
    dist, prev = _down(net, a_end, max_km * 1000 - head)
    if b_start not in dist:
        return None
    metres = head + dist[b_start] + fb * _link_length(net, lb)
    if metres > max_km * 1000:
        return None
    inner, nodes, n = set(), {b_start: head + dist[b_start]}, b_start
    while n != a_end:
        p, lid = prev[n]
        inner.add(lid)
        nodes[p] = head + dist[p]
        n = p
    if any(not lid.startswith("repair:") and net.links.loc[lid, "form"] == "lake" for lid in inner | {la, lb}):
        return None
    return {"m": metres, "inner": inner, "nodes": nodes, "a": (la, fa, 1.0), "b": (lb, 0.0, fb)}


def on_route(rt: dict, link_id: str, frac: float) -> bool:
    """Whether an overflow at (link_id, frac) is on the route: on a link wholly on it, or on an end link's part on it."""
    if link_id in rt["inner"]:
        return True
    return any(link_id == lid and lo < frac < hi for lid, lo, hi in (rt["a"], rt["b"]))


def km_below_start(net, rt: dict, link_id: str, frac: float) -> float | None:
    """Where an overflow on the route is, as km below the start."""
    la, fa, _ = rt["a"]
    if link_id == la:
        return (frac - fa) * _link_length(net, la) / 1000
    start = net.link_nodes(link_id)[0]
    if start in rt["nodes"]:
        return (rt["nodes"][start] + frac * _link_length(net, link_id)) / 1000
    return None


def joins_at(net, rt: dict, link_id: str, cap_m: float) -> float | None:
    """Where water from an overflow on a link off the route first meets the route, as km below the start; None
    where it does not within cap_m (as on a branch whose water meets the route only at or below the finish)."""
    if not rt["nodes"]:
        return None
    end = net.link_nodes(link_id)[1]
    dist, _ = _down(net, end, cap_m)
    met = [rt["nodes"][n] for n in dist if n in rt["nodes"]]
    return min(met) / 1000 if met else None


def between(net, rt: dict, where: dict[str, tuple[str, float]], counted_a: set[str], counted_b: set[str], places: int = 1) -> dict:
    """The overflows between the two ends of a route (`route`), in the module's three groups: { km, route: [[site_id,
    km below the start]], side: [[site_id, km below the start where its water joins, or None]], above }. where:
    site_id -> (link_id, frac); counted_a and counted_b: the overflows the upper and the lower end's forecasts count.
    Used for a paddle between two listed spots (`stretches`) and for a course between two points that are not
    spots (scripts/course_briefing.py). `places` is the rounding of each km."""
    on = sorted(((s, km_below_start(net, rt, *where[s])) for s in where if on_route(rt, *where[s])),
                key=lambda x: (x[1] is None, x[1], x[0]))
    on_ids = {s for s, _ in on}
    off = counted_b - counted_a - on_ids
    side = sorted(([s, None if s not in where else joins_at(net, rt, where[s][0], 60_000.0)] for s in off),
                  key=lambda x: (x[1] is None, x[1] if x[1] is not None else 0, x[0]))
    return {"km": round(rt["m"] / 1000, places),
            "route": [[s, None if k is None else round(k, places)] for s, k in on],
            "side": [[s, None if k is None else round(k, places)] for s, k in side],
            "above": len(counted_a & counted_b)}


def walk(net, spots, upstream: dict[str, list[dict]], overflows,
         max_km: float = MAX_KM) -> tuple[dict[str, list[dict]], dict[str, list[list]]]:
    """For each river spot (spots: the build's frame), (1) the paddles: the listed river spots downstream within
    max_km, nearest first, each { to, km, route: [[site_id, km below the start]], side: [[site_id, km below the start
    where it joins, or None]], above }, from and to pins as placed, never one moved to a main channel; (2) the river's
    order: [[id, km]] to every listed river spot below within max_km, any pin. upstream: spot id -> every overflow its
    forecast counts; overflows: the forecast's table (site_id, link_id, frac)."""
    rivers = spots[spots["kind"].astype(str).str.lower() == "river"]
    pins = {}
    for r in rivers.itertuples(index=False):
        try:
            p = _place(net, r)
        except Exception as e:  # noqa: BLE001 - a finish must never sink the site
            log.warning("%s: not placed for a finish (%s)", r.name, e)
            p = None
        if p is not None:
            pins[r.id] = p
    paddle = {i for i, p in pins.items() if not getattr(p, "adopted_main_channel", False) and upstream.get(i) is not None}
    where = {o.site_id: (o.link_id, float(o.frac)) for o in overflows.itertuples(index=False)
             if isinstance(o.link_id, str) and o.frac == o.frac}
    counted = {sid: {o["site_id"] for o in rows if o.get("site_id")} for sid, rows in upstream.items()}
    out: dict[str, list[dict]] = {}
    below: dict[str, list[list]] = {}
    for a, pa in pins.items():
        found, down = [], []
        for b, pb in pins.items():
            if b == a:
                continue
            rt = route(net, pa, pb, max_km)
            if rt is None:
                continue
            down.append([b, round(rt["m"] / 1000, 1)])
            if a in paddle and b in paddle:
                found.append({"to": b, **between(net, rt, where, counted[a], counted[b])})
        if found:
            out[a] = sorted(found, key=lambda x: (x["km"], x["to"]))
        if down:
            below[a] = sorted(down, key=lambda x: (x[1], x[0]))
    return out, below


def stretches(net, spots, upstream: dict[str, list[dict]], overflows, max_km: float = MAX_KM) -> dict[str, list[dict]]:
    """The paddles alone (`walk`'s first part)."""
    return walk(net, spots, upstream, overflows, max_km)[0]


def attach(results: list[dict], spots, upstream: dict[str, list[dict]], net, overflows) -> int:
    """Each river spot's `downstream` ([[id, km]]) and `stretches` (module doc), and `river_below` ([[id, km]], the
    river's order), into its result. Returns how many spots have a finish to offer."""
    found, below = walk(net, spots, upstream, overflows)
    for s in results:
        st = found.get(s["id"])
        if st:
            s["downstream"] = [[x["to"], x["km"]] for x in st]
            s["stretches"] = st
        if below.get(s["id"]):
            s["river_below"] = below[s["id"]]
    return len(found)
