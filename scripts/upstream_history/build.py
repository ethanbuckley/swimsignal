"""Data for the upstream explorer and the "compared with the past" component (docs/UPSTREAM-HISTORY-2026-12.md):

    <out>/<place>.latest.json    the river network above a place and what was measured and reported on it in the 48
                                 hours to the last poll of the spill feeds
    <out>/<place>.replay.json    the same for the 48 hours round the place's highest river or lake level of the last
                                 REPLAY_DAYS days: 30 hours up to that reading and 18 after it
    <out>/<place>.history.json   the place against its own past: level, rain, water temperature, reported spills, lab
                                 samples, yearly ratings, and how the issued spill forecasts did
    <out>/index.json             the places, and which files each has

    DIPCAST_ROOT=<checkout> DIPCAST_STATE=<copy of the state release> DIPCAST_CACHE=<scratch> \\
        python scripts/upstream_history/build.py --network river_network.pkl --cache CACHE --out OUT

A demonstration build for the places in PLACES, run by hand. It is not part of site.yml and writes nothing outside
--out, --cache and DIPCAST_STATE (the overflow table, rebuilt there). Every input is one the site already uses, under
the Open Government Licence v3.0 or CC BY 4.0: Environment Agency river levels and rain gauges (measured), the water
companies' live overflow feeds as the build polled them, OS Open Rivers, and the committed history files. No Open-Meteo
value is read. Answers are cached in --cache, so a second run asks for nothing.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import logging
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import httpx
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from make_lake_level_usual import water_day  # noqa: E402

from dipcast import config, replay, seasonal  # noqa: E402
from dipcast.model.transport import (  # noqa: E402
    locate_pin,
    river_velocity,
    spot_hints,
    upstream_overflows,
)
from dipcast.network.names import river_words  # noqa: E402
from dipcast.network.rivers import RiverNetwork, lonlat_to_bng  # noqa: E402
from dipcast.overflow_names import plain_name  # noqa: E402
from dipcast.overflows import build_overflows  # noqa: E402
from upstream_history import rules  # noqa: E402

log = logging.getLogger("upstream_history")
REPO = Path(__file__).resolve().parents[2]
FLOOD, HYDRO = "https://environment.data.gov.uk/flood-monitoring", "https://environment.data.gov.uk/hydrology"
WQA = "https://environment.data.gov.uk/water-quality"
WATER_TEMP = "0076"
REPLAY_DAYS = 14
FRAME_W = 1000             # the map's own units across; build once, drawn at any width
SIMPLIFY_M = 60.0
MIN_STREAM_M = 4000.0      # a stream with less river than this above it is left off the drawing (its overflows are not)
SNAP_M = 250.0             # a level gauge farther than this from the river it names is left out
RAIN_SNAP_M = 5000.0
MAX_GAUGES, MAX_RAIN = 12, 10
FIRST_YEAR = 2006          # as scripts/make_lake_level_usual.py: twenty complete years
OGL = "Open Government Licence v3.0"
EA = "Environment Agency"

# The places of the demonstration. `gauge`: the flood-monitoring station that speaks for the place, checked by hand to be
# on the same river or lake. `rain`: the rain gauge for the long record. `temp`: ("sensor", Hydrology station reference)
# or ("lake", water body id in lake_temperature_obs.v1.json).
PLACES: dict[str, dict] = {
    "bw-uke4100-08901": {"gauge": "F1902", "temp": ("sensor", "E07263A")},
    "avon-warleigh-weir": {"gauge": None, "temp": None},
    "dart-spitchwick": {"gauge": None, "temp": None},
    "osm-windermere-waterhead": {"gauge": "735225", "temp": ("lake", "GB31247007")},
}
BEACHES = ("ukk4304-34700",)


class Source:
    """GETs with a file cache. Each request's address names its file, so nothing is asked for twice."""

    def __init__(self, cache: Path):
        self.dir, self.asked, self.held = cache, 0, 0
        cache.mkdir(parents=True, exist_ok=True)
        self.http = httpx.Client(timeout=120, headers=config.EA_HEADERS, follow_redirects=True)

    def text(self, url: str, params: dict | None = None, post: bool = False) -> str:
        full = url + ("?" + urlencode(params) if params else "")
        f = self.dir / (hashlib.sha256((("POST " if post else "") + full).encode()).hexdigest()[:24] + ".gz")
        if f.exists():
            self.held += 1
            return gzip.decompress(f.read_bytes()).decode()
        for i in range(4):
            try:
                r = self.http.post(full, headers={"Accept": "application/ld+json"}) if post else self.http.get(full)
                r.raise_for_status()
                break
            except httpx.HTTPError:
                if i == 3:
                    raise
                time.sleep(4 * 2**i)
        self.asked += 1
        f.write_bytes(gzip.compress(r.text.encode()))
        return r.text

    def json(self, url: str, params: dict | None = None, post: bool = False):
        return json.loads(self.text(url, params, post))


def one(x):
    return x[0] if isinstance(x, list) and x else x


# ------------------------------------------------------------------ the stations


STAGE_UNITS = ("m", "mASD")      # both are metres above the gauge's own zero, which its usual range is given in


def level_stations(src: Source) -> list[dict]:
    """Every EA river or lake level station with a 15-minute stage, its river and its usual range."""
    out = []
    for s in src.json(f"{FLOOD}/id/stations", {"parameter": "level", "_view": "full", "_limit": 10000})["items"]:
        la, lo, ref = one(s.get("lat")), one(s.get("long")), one(s.get("stationReference"))
        ms = [m for m in s.get("measures") or [] if isinstance(m, dict) and m.get("parameter") == "level"
              and m.get("qualifier") == "Stage" and m.get("period") == 900 and str(m.get("unitName")) in STAGE_UNITS]
        if not ms or not isinstance(la, int | float) or not isinstance(lo, int | float):
            continue
        sc = s.get("stageScale") if isinstance(s.get("stageScale"), dict) else {}
        lo_m, hi_m = one(sc.get("typicalRangeLow")), one(sc.get("typicalRangeHigh"))
        ok = isinstance(lo_m, int | float) and isinstance(hi_m, int | float) and hi_m > lo_m
        out.append({"id": ref, "name": str(one(s.get("label"))), "river": str(one(s.get("riverName")) or ""), "lat": la, "lon": lo,
                    "measures": [m["@id"].rsplit("/", 1)[-1] for m in ms], "low": lo_m if ok else None, "high": hi_m if ok else None})
    return out


def rain_stations(src: Source) -> list[dict]:
    names = {}
    for s in src.json(f"{HYDRO}/id/stations", {"observedProperty": "rainfall", "_limit": 10000})["items"]:
        day = next((m["@id"].rsplit("/", 1)[-1] for m in s.get("measures") or [] if "rainfall-t-86400" in m["@id"]), None)
        names[str(one(s.get("stationReference")))] = (str(one(s.get("label"))), day)
    out = []
    for s in src.json(f"{FLOOD}/id/stations", {"parameter": "rainfall", "_limit": 10000})["items"]:
        la, lo, ref = one(s.get("lat")), one(s.get("long")), str(one(s.get("stationReference")))
        ms = [m["@id"].rsplit("/", 1)[-1] for m in s.get("measures") or [] if m.get("period") == 900 and m.get("unitName") == "mm"]
        if ms and isinstance(la, int | float) and isinstance(lo, int | float):
            name, day = names.get(ref, (None, None))
            out.append({"id": ref, "name": name, "lat": la, "lon": lo, "measures": ms[:1], "daily": day})
    return out


def readings(src: Source, measure: str, start: datetime, end: datetime) -> dict[datetime, float]:
    """A measure's 15-minute readings. A value that is not a number is a missing slot; so is a negative total of rain."""
    doc = src.json(f"{FLOOD}/id/measures/{measure}/readings",
                   {"startdate": start.date().isoformat(), "enddate": end.date().isoformat(), "_limit": 10000})
    out = {}
    for r in doc.get("items") or []:
        v = one(r.get("value"))
        if isinstance(v, int | float) and not ("rainfall" in measure and not 0 <= v <= 50):
            t = rules.utc(r["dateTime"])
            if t <= end:
                out[t] = float(v)
    return out


def first_reporting(src: Source, g: dict, start: datetime, end: datetime) -> dict[datetime, float]:
    """A gauge's readings, from the first of its measures that has any. A gauge moved from "m" to "mASD" keeps the old
    measure, silent, in the stations list: 224 did on 21 December 2026, ten of the twelve above Warleigh Weir with them."""
    for m in g["measures"]:
        if got := readings(src, m, start, end):
            return got
    return {}


# ------------------------------------------------------------------ the river above a place


class Above:
    """The network above one place: how far along the river each link is, and where a point on it sits."""

    def __init__(self, net: RiverNetwork, row: dict):
        kind, river = spot_hints(row["kind"], row["river"])
        self.net, self.row = net, row
        self.pin = locate_pin(net, float(row["lon"]), float(row["lat"]), kind_hint=kind, river_hint=river, name=row["name"])
        self.cap = config.MAX_UPSTREAM_KM * 1000.0
        self.off = self.pin.trace_offset_m if self.pin.mode == "river" else 0.0
        self.edges = {k: v for k, v in net.upstream_edges(self.pin.trace_node, self.cap).items() if not k.startswith("repair:")}
        self.links = net.links.loc[[k for k in self.edges if k in net.links.index]]
        self.words = river_words(row["river"] or row["name"])

    def km_at(self, lid: str, frac: float) -> float:
        """Kilometres along the river from a point `frac` of the way down a link to the place."""
        return (self.edges[lid] + (1 - frac) * self.net.links.loc[lid, "length"] + self.off) / 1000.0

    def named(self, lid: str) -> frozenset:
        r = self.net.links.loc[lid]
        return river_words(" ".join(str(r[c]) for c in ("watercourse_name", "watercourse_name_alternative")
                                    if c in r.index and isinstance(r[c], str)))

    def put(self, lat: float, lon: float, river: str) -> dict | None:
        """Where a level gauge sits above the place: on a link of the river it names, or, for a gauge that names none
        the map knows, on the nearest link of all. None when that is not above the place."""
        from shapely.geometry import Point
        x, y = lonlat_to_bng(lon, lat)
        near = self.net.candidates_xy(x, y, SNAP_M)
        if near.empty:
            return None
        want = river_words(river)
        same = [i for i in near["id"] if want and want & self.named(i)]
        lid = (same or list(near["id"]))[0]
        own = self.pin.snap.link_id if self.pin.mode == "river" and self.pin.snap is not None else None
        if lid not in self.edges and lid != own:
            return None
        r = self.net.links.loc[lid]
        frac = r.geometry.project(Point(x, y), normalized=True)
        # Measured the way the overflows are, so that the two can stand on one scale: along the rivers, then straight
        # across a lake the place is on.
        one_row = pd.DataFrame([{"site_id": "gauge", "lat": lat, "lon": lon, "link_id": lid, "frac": frac,
                                 "link_length": r["length"], "start_node": r["start_node"], "end_node": r["end_node"]}])
        got = upstream_overflows(self.net, self.pin, one_row, velocity_ms=river_velocity(None))
        if got.empty:
            return None
        km = float(got["distance_m"].iloc[0] + got["lake_distance_m"].iloc[0]) / 1000
        return {"link": lid, "km": km, "net_km": self.km_at(lid, frac) if lid in self.edges else km}

    def rain_here(self, lat: float, lon: float) -> bool:
        """A rain gauge counts when the nearest river to it, of every river on the map, is one above the place. It is a
        stand-in for "in the catchment", which this build has no outline of, and the page says it that way."""
        s = self.net.snap_lonlat(lon, lat, max_m=RAIN_SNAP_M)
        return s is not None and s.link_id in self.edges


def frame(lines, extra):
    """The drawing's own units: FRAME_W across, north up, from the British grid."""
    xs = [c[0] for g in lines for c in g.coords] + [p[0] for p in extra]
    ys = [c[1] for g in lines for c in g.coords] + [p[1] for p in extra]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    side = max(x1 - x0, (y1 - y0) / 1.25, 5000.0)      # never taller than 5:4, never closer than 5 km
    pad = side * 0.05
    k = FRAME_W / (max(x1 - x0, side * 0.7) + 2 * pad)
    ox = x0 - pad - (max(x1 - x0, side * 0.7) - (x1 - x0)) / 2
    h = round((y1 - y0 + 2 * pad) * k)
    return (lambda x, y: [round((x - ox) * k, 1), round((y1 + pad - y) * k, 1)]), h, round(k * 1000, 3)


def shade_links(ab: Above, gauges: list[dict]) -> dict[str, int]:
    """Which gauge's level shades each link: the nearest one along the same river, up or down, within SHADE_KM, with no
    other gauge between. A link of another river, or farther, takes none and is drawn as not measured."""
    out = {}
    for lid in ab.links.index:
        words, at = ab.named(lid), ab.km_at(lid, 0.5)
        if not words:
            continue
        near = [(abs(g["net_km"] - at), i) for i, g in enumerate(gauges)
                if g.get("net_km") is not None and g["words"] & words and abs(g["net_km"] - at) <= SHADE_KM]
        if near:
            out[lid] = min(near)[1]
    return out


SHADE_KM = 8.0
HERE_KM = 5


def choose_gauges(ab: Above, stations: list[dict], here: str | None) -> tuple[list[dict], int]:
    found = []
    for s in stations:
        p = ab.put(s["lat"], s["lon"], s["river"])
        if p and s["id"] != here:
            up = ab.net.link_upstream_m(p["link"])
            found.append({**s, **p, "up_m": up, "words": river_words(s["river"]) or ab.named(p["link"])})
    # The place's own river first, then the tributaries with most river above them.
    found.sort(key=lambda g: (not (g["words"] & ab.words), -g["up_m"], g["id"]))
    keep = found[:MAX_GAUGES]
    return sorted(keep, key=lambda g: g["km"]), len(found) - len(keep)


# ------------------------------------------------------------------ the 48 hours


def network_part(ab: Above, gauges, rain, ov, here) -> dict:
    links = ab.links
    lines = {lid: g for lid, g in zip(links.index, links.geometry, strict=True) if ab.net.link_upstream_m(lid) >= MIN_STREAM_M}
    if ab.pin.mode == "river" and ab.pin.snap is not None:
        from shapely.ops import substring
        lines[ab.pin.snap.link_id] = substring(ab.net.links.loc[ab.pin.snap.link_id].geometry, 0.0, ab.pin.snap.frac, normalized=True)
    px, py = lonlat_to_bng(float(ab.row["lon"]), float(ab.row["lat"]))
    pts = [(px, py)] + [lonlat_to_bng(g["lon"], g["lat"]) for g in [*gauges, *rain, *([here] if here else [])]]
    pts += [lonlat_to_bng(a, b) for a, b in zip(ov["lon"], ov["lat"], strict=True)]
    at, h, per_km = frame(lines.values(), pts)
    shade = shade_links(ab, gauges + ([here] if here else []))
    if here and here.get("link") is None:      # the place's own gauge is not above it: its river still takes its level
        for lid in lines:
            if ab.named(lid) & here["words"] and lid in ab.edges and ab.km_at(lid, 0.5) <= SHADE_KM and lid not in shade:
                shade[lid] = len(gauges)
    out = []
    for lid, g in lines.items():
        up = ab.net.link_upstream_m(lid)
        c = [v for x, y in g.simplify(SIMPLIFY_M).coords for v in at(x, y)]
        out.append({"p": c, "w": 1 + sum(up >= k for k in (25e3, 100e3, 300e3)), "g": shade.get(lid, -1)})
    return {"w": FRAME_W, "h": h, "per_km": per_km, "place": at(px, py), "lines": join(out), "_at": at}


def join(lines: list[dict]) -> list[dict]:
    """Runs of links that meet end to start with the same width and shade become one line, to keep the file small."""
    start = defaultdict(list)
    for i, ln in enumerate(lines):
        start[tuple(ln["p"][:2]), ln["w"], ln["g"]].append(i)
    ends = {(tuple(ln["p"][-2:]), ln["w"], ln["g"]) for ln in lines}
    used, out = set(), []
    order = sorted(range(len(lines)), key=lambda i: ((tuple(lines[i]["p"][:2]), lines[i]["w"], lines[i]["g"]) in ends, i))
    for i in order:
        if i in used:
            continue
        used.add(i)
        p, w, g = list(lines[i]["p"]), lines[i]["w"], lines[i]["g"]
        while nxt := next((j for j in start.get((tuple(p[-2:]), w, g), []) if j not in used), None):
            used.add(nxt)
            p += lines[nxt]["p"][2:]
        out.append({"p": p, "w": w, "g": g})
    return out


def window_file(ab: Above, kind: str, start: datetime, ctx: dict) -> dict:
    end = start + timedelta(hours=rules.HOURS)
    gauges, rain, ov, here, polled = ctx["gauges"], ctx["rain"], ctx["ov"], ctx["here"], ctx["polled"]
    part = network_part(ab, gauges, rain, ov, here)
    at = part.pop("_at")
    xy = lambda la, lo: at(*lonlat_to_bng(lo, la))  # noqa: E731
    doc = {"schema": "swimsignal.upstream-48h", "version": "1", "kind": kind,
           "made_at": ctx["made"], "window": {"from": iso(start), "to": iso(end), "hours": rules.HOURS},
           "place": ctx["place"], "reach_km": config.MAX_UPSTREAM_KM, "map": part, "gauges": [], "rain": [], "overflows": [], "polls": {}}
    for g in [*gauges, *([here] if here else [])]:
        doc["gauges"].append({
            "id": g["id"], "name": g["name"], "river": g["river"], "own": bool(g["words"] & ab.words), "here": g is here,
            "km": None if g.get("km") is None else round(g["km"], 1), "below": bool(g.get("below")), "xy": xy(g["lat"], g["lon"]),
            "low": g["low"], "high": g["high"], "mm": rules.level_series(ctx["levels"][g["id"]], start)})
    low = rules.reads_low({g["id"]: {t: v for t, v in ctx["rains"][g["id"]].items() if start < t <= end} for g in rain})
    for g in rain:
        doc["rain"].append({"low": g["id"] in low, "id": g["id"], "name": g["name"], "xy": xy(g["lat"], g["lon"]),
                            "mm": rules.rain_hours(ctx["rains"][g["id"]], start)})
    for r in ov.sort_values("distance_m").to_dict("records"):
        co = str(r["company"])
        gaps = rules.poll_gaps(ctx["polls"].get(co, []), polled - timedelta(days=REPLAY_DAYS + 3), polled)
        cur = {**r, "fetched_at": r.get("fetched_at")}
        hist = ctx["history"].get(str(r["site_id"]), [])
        # The records are read as they stand now, so a spill whose end came after the window is still closed by it.
        spans = [rules.spill_span(s, start, end, polled) for s in replay.spill_intervals(hist, cur, pd.Timestamp(polled), gaps)]
        off = []
        for o in replay.offline_spans(hist, cur, pd.Timestamp(polled)):
            a, b = max(o["from"], pd.Timestamp(start)), min(o["to"] if o["to"] is not None else pd.Timestamp(polled), pd.Timestamp(end))
            if a < b:
                off.append([rules.minutes(a, start), rules.minutes(b, start)])
        doc["overflows"].append({
            "id": str(r["site_id"]), "name": plain_name(r["site_name"]) if isinstance(r["site_name"], str) else "Storm overflow",
            "company": co, "km": round((r["distance_m"] + r["lake_distance_m"]) / 1000, 1), "lake": r["lake_distance_m"] > 0 and ab.pin.mode != "lake",
            "xy": xy(r["lat"], r["lon"]), "spills": [s for s in spans if s], "offline": off, "feed": bool(r["has_live"] and hist)})
    for co in sorted({o["company"] for o in doc["overflows"]}):
        got = [t for t in ctx["polls"].get(co, []) if start <= t <= end]
        gaps = rules.poll_gaps(got, start, end)
        doc["polls"][co] = {"n": len(got), "at": [rules.minutes(t, start) for t in sorted(got)],
                            "longest_gap_h": round(max(((b - a).total_seconds() / 3600 for a, b in gaps), default=0), 1)}
    if kind == "replay":
        doc["picked"] = {"by": ctx["picked"], "days": REPLAY_DAYS}
    doc["left_out"] = {"gauges": ctx["more_gauges"], "rain": ctx["more_rain"]}
    doc["sources"] = [
        {"what": "River and lake levels, rain gauges", "who": EA, "licence": OGL, "kind": "measured",
         "url": "https://environment.data.gov.uk/flood-monitoring/doc/reference",
         "credit": "This uses Environment Agency flood and river level data from the real-time data API (Beta)."},
        {"what": "Storm overflow activity", "who": ", ".join(doc["polls"]) or "none", "licence": "CC BY 4.0", "kind": "reported",
         "url": "https://www.streamwaterdata.co.uk/", "credit": "Water companies' live feeds, through the National Storm Overflow Hub."},
        {"what": "Rivers", "who": "Ordnance Survey, OS Open Rivers", "licence": OGL, "kind": "map",
         "url": "https://www.ordnancesurvey.co.uk/products/os-open-rivers",
         "credit": "Contains OS data © Crown copyright and database right 2026."}]
    if ctx["place"].get("osm"):
        doc["sources"].append({"what": "The place's position", "who": "OpenStreetMap contributors", "licence": "ODbL 1.0", "kind": "map",
                               "url": "https://www.openstreetmap.org/copyright", "credit": "© OpenStreetMap contributors."})
    return doc


def iso(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ")


# ------------------------------------------------------------------ the past


def hydro_daily(src: Source, measure: str) -> dict[date, float]:
    text = src.text(f"{HYDRO}/data/readings.csv", {"measure": measure, "mineq-date": f"{FIRST_YEAR}-01-01",
                                                   "max-date": "2026-12-22", "_limit": 200000})
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        if r.get("quality") in ("Suspect", "Missing", "Rejected"):
            continue
        try:
            out[water_day(r["dateTime"]) if "level" in measure else date.fromisoformat(r["date"])] = float(r["value"])
        except (KeyError, ValueError):
            continue
    return out


def hydro_station(src: Source, ref: str, prop: str) -> dict | None:
    items = src.json(f"{HYDRO}/id/stations", {"stationReference": ref, "observedProperty": prop, "_limit": 50})["items"]
    return items[0] if items else None


def daily_levels(src: Source, ref: str) -> dict[date, float]:
    s = hydro_station(src, ref, "waterLevel")
    ms = [m["@id"].rsplit("/", 1)[-1] for m in (s or {}).get("measures", [])]
    lo, hi = (next((m for m in ms if f"level-{k}-86400" in m), None) for k in ("min", "max"))
    if not lo or not hi:
        return {}
    a, b = hydro_daily(src, lo), hydro_daily(src, hi)
    return {d: (a[d] + b[d]) / 2 for d in a.keys() & b.keys() if b[d] >= a[d]}


def sensor_days(src: Source, ref: str, today: date) -> tuple[dict[date, float], str] | None:
    s = hydro_station(src, ref, "temperature")
    m = next((m["@id"].rsplit("/", 1)[-1] for m in (s or {}).get("measures", []) if "-temp-" in m["@id"]), None)
    if not m:
        return None
    by = defaultdict(list)
    first = int(str(s.get("dateOpened") or "2015")[:4])
    for y in range(max(first, 2010), today.year + 1):
        text = src.text(f"{HYDRO}/data/readings.csv", {"measure": m, "mineq-date": f"{y}-01-01", "max-date": f"{y + 1}-01-01", "_limit": 100000})
        for r in csv.DictReader(io.StringIO(text)):
            try:
                v = float(r["value"])
            except (KeyError, ValueError):
                continue
            if r.get("quality") not in ("Suspect", "Missing", "Rejected") and -1 <= v <= 35:
                by[date.fromisoformat(r["date"])].append(v)
    return {d: sum(v) / len(v) for d, v in by.items() if len(v) >= rules.TEMP_DAY_READINGS}, str(s["label"])


def lake_readings(src: Source, wb: str) -> tuple[list, dict]:
    """Every water temperature the EA took at its sampling points in the lake, any month."""
    lake = next(x for x in committed("data/research/lake_temperature_obs.v1.json")["lakes"] if x["wb_id"] == wb)
    rows = {}
    for p in lake["points"]:            # the service gives more than a year at once only for a single point
        skip = 0
        while True:
            got = src.json(f"{WQA}/data/observation", {"determinand": WATER_TEMP, "dateFrom": f"{FIRST_YEAR}-01-01", "limit": 250,
                                                       "pointNotation": p["point"], "skip": skip}, post=True).get("member") or []
            for o in got:
                try:
                    rows[(o["hasSamplingPoint"]["notation"], o["phenomenonTime"][:10])] = float(o["hasSimpleResult"])
                except (KeyError, TypeError, ValueError):
                    continue
            if len(got) < 250:
                break
            skip += 250
    return [(date.fromisoformat(d), v) for (_, d), v in rows.items() if 0 <= v <= 32], lake


def committed(path: str):
    p = REPO / path
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes())


def level_block(by: dict[date, float], now_m: float | None, at: datetime | None, g: dict, today: date) -> dict | None:
    s = rules.same_weeks(by, today, range(FIRST_YEAR, today.year))
    if not s:
        return None
    out = {"gauge": g["name"], "river": g["river"], "unit": "m",
           "months": rules.month_table(by, min(s["years"]), today, "median"),
           "weeks": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items() if k not in ("values", "by_year")}}
    out["weeks"]["by_year"] = [[y, round(v, 3)] for y, v in s["by_year"]]
    if now_m is not None:
        out["now"] = {"v": round(now_m, 3), "at": iso(at), "band": rules.band(now_m, s), "below": round(rules.share_below(now_m, s["values"]), 3)}
    return out


def rain_block(by: dict[date, float], g: dict, today: date) -> dict | None:
    if not by:
        return None
    last = max(by)
    now = rules.window_total(by, last) if (today - last).days <= 5 else None
    past = {y: t for y in range(FIRST_YEAR, today.year) if (t := rules.window_total(by, rules.day_in(y, last))) is not None}
    out = {"gauge": g["name"], "unit": "mm", "months": rules.month_table(by, min(d.year for d in by), today, "sum")}
    if now is not None and len(past) >= rules.MIN_YEARS:
        out["thirty"] = {"v": now, "to": last.isoformat(), "by_year": [[y, t] for y, t in sorted(past.items())],
                         "wetter_than": sum(t < now for t in past.values())}
    return out


def history_file(pid: str, ctx: dict, src: Source, today: date) -> dict:
    place, conf = ctx["place"], ctx["conf"]
    doc = {"schema": "swimsignal.then-and-now", "version": "1", "made_at": ctx["made"], "today": today.isoformat(), "place": place,
           "missing": {}, "sources": []}
    miss = doc["missing"]
    use = lambda what, who, lic, url, credit=None: doc["sources"].append(  # noqa: E731
        {"what": what, "who": who, "licence": lic, "url": url, "credit": credit})

    g, days = ctx.get("here"), {}
    if g:
        days = daily_levels(src, g["id"])
        got = {t: v for t, v in ctx["levels"][g["id"]].items() if ctx["polled"] - t <= timedelta(hours=6)}
        at = max(got) if got else None
        doc["level"] = level_block(days, got.get(at), at, g, today)
    if not doc.get("level"):
        doc.pop("level", None)
        miss["level"] = ("A beach has no river gauge. Tide height is on its tide times." if place["kind"] == "coast"
                         else "The gauge here has fewer than five years of daily records." if g else f"No level gauge sits on this river within {HERE_KM} km upstream.")
    else:
        use("River and lake levels", f"{EA}, Hydrology", OGL, "https://environment.data.gov.uk/hydrology")

    r, wet = ctx.get("rain_long"), {}
    if r:
        wet = hydro_daily(src, r["daily"])
        doc["rain"] = rain_block(wet, r, today)
        doc["rain"]["km"] = round(r["away_km"], 1)
        use("Daily rain at a gauge", f"{EA}, Hydrology", OGL, "https://environment.data.gov.uk/hydrology")
    else:
        miss["rain"] = "No rain gauge within 10 km has a long daily record."

    if days and wet:
        aw = rules.after_wet_days(wet, days)
        if aw:
            doc["after_rain_level"] = {**aw, "wet_mm": rules.WET_MM, "rain_gauge": r["name"], "gauge": g["name"]}

    t = conf.get("temp")
    if t and t[0] == "sensor" and (sd := sensor_days(src, t[1], today)):
        by, label = sd
        ys = sorted({d.year for d in by})
        months = rules.month_table(by, ys[0], today, "median")
        s = rules.same_weeks(by, today, range(ys[0], today.year), least_years=3)
        last = max(by)
        doc["temp"] = {"where": label, "unit": "°C", "kind": "sensor", "months": months, "first": min(by).isoformat(), "last": last.isoformat()}
        if s:
            doc["temp"]["weeks"] = {"years": s["years"], "days": s["days"], **{k: round(s[k], 1) for k in ("p10", "p50", "p90")}}
            if (today - last).days <= 2:
                doc["temp"]["now"] = {"v": round(by[last], 1), "day": last.isoformat(), "band": rules.band(by[last], s)}
        use("Water temperature sensor", f"{EA}, Hydrology", OGL, "https://environment.data.gov.uk/hydrology")
    elif t and t[0] == "lake":
        rows, lake = lake_readings(src, t[1])
        got = defaultdict(list)
        for d, v in rows:
            got[d.year, d.month].append(v)
        months = {str(y): [[round(float(pd.Series(got[y, m]).median()), 1), len(got[y, m])] if (y, m) in got else None for m in range(1, 13)]
                  for y in range(min(y for y, _ in got), today.year + 1)}
        doc["temp"] = {"where": lake["name"], "unit": "°C", "kind": "visits", "months": months, "readings": len(rows),
                       "points": len(lake["points"]), "first": min(d for d, _ in rows).isoformat(), "last": max(d for d, _ in rows).isoformat()}
        use("Water temperature taken on sampling visits", f"{EA}, Water Quality Archive", OGL, "https://environment.data.gov.uk/water-quality")
    else:
        miss["temp"] = ("Sea temperature has no comparison: the long record and today's figure come from different models, and they "
                        "differed by more than 1 °C too often to compare (checked 20 December 2026)." if place["kind"] == "coast"
                        else "No water temperature sensor here has a long record.")

    sp = committed("data/raw/seasonal_spills.json")
    e = sp["spots"].get(pid)
    if e and ctx.get("ov") is not None and e["fp"] == seasonal.fingerprint(ctx["ov"]["site_id"]) and e["years"]:
        doc["spills"] = {"overflows": e["overflows"], "years": {y: {"covered": v["covered"], "days": v["spill"]} for y, v in e["years"].items()},
                         "short": e["short"]}
        use("Start and stop records of storm overflows", EA, OGL, "https://environment.data.gov.uk/", sp["sources"]["ea"])
        if any(int(y) < 2024 for y in e["years"]):
            use("Start and stop records before 2024", "United Utilities, Northumbrian Water, Wessex Water", "CC BY 4.0", "https://www.streamwaterdata.co.uk/")
    else:
        miss["spills"] = ("SwimSignal does not trace overflows to beaches, so it has no monthly count here." if place["kind"] == "coast"
                          else "The spill records held do not cover enough of the overflows upstream.")

    rows, line, rating = [], 900, None
    after = None
    if place["kind"] == "coast":
        s = next(x for x in committed("data/research/sample_history_england_coast.v1.json.gz")["sites"] if x["id"] == pid)
        rows, line = [(date.fromisoformat(a[:10]), *rules.count(b)) for a, b, _ in s["rows"]], s["line"]
        rating = committed("data/raw/coastal_rating_history.json")["sites"].get(pid)
        c = committed("data/research/coastal_rain_history.v1.json")["sites"].get(pid)
        if c and c.get("after_rain") and c.get("dry"):
            after = {"line": f"{10} mm or more in the 48 hours before", "other": "less than 1 mm", "wet": c["after_rain"]["samples"],
                     "wet_mid": c["after_rain"]["median"], "dry": c["dry"]["samples"], "dry_mid": c["dry"]["median"],
                     "first": c["first_year"], "last": c["last_year"], "rain_kind": "a weather record's estimate, not a gauge"}
            use("Rain before each sample", "ERA5-Land, Copernicus Climate Change Service", "CC BY 4.0", "https://cds.climate.copernicus.eu/")
    else:
        s = next((x for x in committed("data/research/ecoli_evidence.v1.json")["sites"] if x["spot_id"] == pid), None)
        if s:
            rows = [(date.fromisoformat(x["t"][:10]), float(x["ecoli"]), x["q"] if x["q"] in ("<", ">") else "") for x in s["samples"]]
            rating = committed("data/raw/bathing_water_classifications.json")["sites"].get(s["bw_id"], {}).get("history")
        c = committed("data/research/after_rain_samples.v1.json")["sites"].get(pid)
        if c:
            after = {"line": "10 mm or more in the 48 hours before", "other": "less than 10 mm", "wet": c["after_rain"]["samples"],
                     "wet_mid": c["after_rain"]["median"], "dry": c["after_less"]["samples"], "dry_mid": c["after_less"]["median"],
                     "first": c["first_year"], "last": c["last_year"], "rain_kind": "a weather record's estimate, not a gauge"}
            use("Rain before each sample", "Open-Meteo archive", "CC BY 4.0", "https://open-meteo.com/")
    if rows:
        doc["samples"] = {"n": len(rows), "line": line, "over": sum(v > line for _, v, _ in rows), "first": min(rows)[0].isoformat(),
                          "last": max(rows)[0].isoformat(), "months": rules.sample_months(rows, min(rows)[0].year, max(rows)[0].year)}
        use("Bathing water lab samples and ratings", EA, OGL, "https://environment.data.gov.uk/bwq/")
        if after:
            doc["after_rain_samples"] = after
    else:
        miss["samples"] = "The Environment Agency takes no regular lab samples here: it is not a designated bathing water."
    if rating:
        doc["ratings"] = [[int(y), str(c).lower()] for y, c in sorted(rating)]
    else:
        miss["ratings"] = "Only designated bathing waters are rated."

    sc = ctx.get("scores")
    if sc and sc.get("spill_days"):
        doc["record"] = sc
        use("SwimSignal's issued forecasts, scored against the companies' feeds", "SwimSignal", None, "https://swimsignal.co.uk/verification.html")
    else:
        miss["record"] = ("SwimSignal issues no spill forecast for beaches, so there is none to score." if place["kind"] == "coast"
                          else "No scored forecasts for the overflows upstream are held here.")
    return doc


# ------------------------------------------------------------------ the run


def spots() -> dict[str, dict]:
    out = {}
    for f in ("spots.csv", "spots-osm.csv"):
        for r in csv.DictReader((REPO / f).open(newline="")):
            out[r["id"]] = {**r, "osm": f == "spots-osm.csv"}
    return out


def here_gauge(ab: Above, stations: list[dict], ref: str | None) -> dict | None:
    """The gauge that speaks for the place. Named in PLACES, or the nearest one on its own river, up to HERE_KM above it."""
    if ref is None:
        near = [(p["km"], s) for s in stations if (p := ab.put(s["lat"], s["lon"], s["river"])) and p["km"] <= HERE_KM
                and (river_words(s["river"]) or ab.named(p["link"])) & ab.words]
        if not near:
            return None
        ref = min(near, key=lambda x: x[0])[1]["id"]
    s = next(x for x in stations if x["id"] == ref)
    p = ab.put(s["lat"], s["lon"], s["river"])
    if p:
        return {**s, **p, "words": river_words(s["river"]) or ab.words}
    a, b = lonlat_to_bng(s["lon"], s["lat"]), lonlat_to_bng(float(ab.row["lon"]), float(ab.row["lat"]))
    away = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 / 1000
    return {**s, "km": None, "link": None, "below": True, "away_km": round(away, 1), "words": ab.words}


def long_rain(lat: float, lon: float, stations: list[dict], src: Source) -> dict | None:
    """The nearest rain gauge within 10 km whose daily record has at least ten of the years since FIRST_YEAR."""
    x, y = lonlat_to_bng(lon, lat)
    near = sorted(((((a - x) ** 2 + (b - y) ** 2) ** 0.5 / 1000, s["id"], s) for s in stations if s["daily"]
                  for a, b in [lonlat_to_bng(s["lon"], s["lat"])]), key=lambda q: q[:2])
    for away, _, s in near[:4]:
        if away <= 10:
            by = hydro_daily(src, s["daily"])
            if len({d.year for d in by}) >= 10 and max(by).year == 2026:
                return {**s, "away_km": round(away, 1)}
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--network", type=Path, required=True)
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--scored", type=Path, help="verification_live.csv, the published scored forecasts")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    src, clock = Source(a.cache), time.time()
    net = RiverNetwork.load(a.network)
    ov_all = build_overflows(net)
    log.info("network and overflows: %.0f s", time.time() - clock)
    polls_log = pd.read_parquet(config.state_read("poll_log.parquet"))
    polls_log = polls_log[polls_log["n_rows"] > 0]
    polls = {c: [t.to_pydatetime() for t in g["fetched_at"]] for c, g in polls_log.groupby("company")}
    polled = max(t for v in polls.values() for t in v)
    end = polled.replace(minute=0, second=0, microsecond=0)
    today = pd.Timestamp(polled).tz_convert("Europe/London").date()
    made = iso(polled)
    lv, rn = level_stations(src), rain_stations(src)
    scored = None
    if a.scored:
        from dipcast import spot_scores
        scored = spot_scores.read_rows(a.scored)
    rows, index = spots(), []
    a.out.mkdir(parents=True, exist_ok=True)
    history = pd.read_parquet(config.state_read("live_history.parquet"))

    def put(name: str, doc: dict) -> None:
        text = json.dumps(doc, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        (a.out / name).write_text(text + "\n", encoding="utf-8")
        log.info("%s %.1f kB, %.1f kB gzipped", name, len(text.encode()) / 1000, len(gzip.compress(text.encode())) / 1000)

    since = end - timedelta(days=REPLAY_DAYS)
    for pid, conf in PLACES.items():
        t0, row = time.time(), rows[pid]
        ab = Above(net, row)
        here = here_gauge(ab, lv, conf["gauge"])
        gauges, more_g = choose_gauges(ab, lv, here["id"] if here else None)
        rs = [s for s in rn if s["lat"] and ab.rain_here(s["lat"], s["lon"])]
        px, py = lonlat_to_bng(float(row["lon"]), float(row["lat"]))
        rs.sort(key=lambda s: (lambda q: (q[0] - px) ** 2 + (q[1] - py) ** 2)(lonlat_to_bng(s["lon"], s["lat"])))
        keep = [rs[i] for i in rules.spread([lonlat_to_bng(s["lon"], s["lat"]) for s in rs], MAX_RAIN)]
        ov = upstream_overflows(net, ab.pin, ov_all, velocity_ms=river_velocity(None))
        every = [*gauges, *([here] if here else []), *keep]
        with ThreadPoolExecutor(4) as ex:
            got = dict(zip([g["measures"][0] for g in every], ex.map(lambda g: first_reporting(src, g, since, end), every), strict=True))
        pull = lambda gs: {g["id"]: got[g["measures"][0]] for g in gs}  # noqa: E731
        lead = [here] if here else []
        kind = row["kind"] if row["kind"] in ("river", "lake") else "river"
        ctx = {"made": made, "polled": polled, "conf": conf, "gauges": gauges, "more_gauges": more_g, "here": here, "rain": keep,
               "more_rain": len(rs) - len(keep), "ov": ov, "polls": polls, "levels": pull([*gauges, *lead]), "rains": pull(keep),
               "history": replay.group_history(history, set(ov["site_id"].astype(str))),
               "place": {"id": pid, "name": row["name"], "kind": kind, "water": ab.pin.watercourse or row["river"], "area": row["area"],
                         "osm": row["osm"]},
               "rain_long": long_rain(float(row["lat"]), float(row["lon"]), rn, src)}
        if scored is not None:
            sc = spot_scores.summarise(scored, {pid: [{"site_id": i} for i in ov["site_id"]]})["spots"].get(pid)
            ctx["scores"] = {**sc, "warn_at": spot_scores.SPILL_WARN_AT, "min_spills": spot_scores.MIN_SPILLS} if sc else None
        put(f"{pid}.latest.json", window_file(ab, "latest", end - timedelta(hours=rules.HOURS), ctx))
        files = ["latest"]
        # The replay is the 48 hours around the highest level of the last fortnight, at the place's own gauge or, with
        # none, the nearest on the same river, or the nearest of all.
        pick = here or next((g for g in gauges if g["words"] & ab.words), gauges[0] if gauges else None)
        own = {t: v for t, v in ctx["levels"].get(pick["id"], {}).items() if t >= since} if pick else {}
        if own:
            ctx["picked"] = pick["name"]
            peak = max(own, key=lambda t: (own[t], -t.timestamp()))
            top = min(peak.replace(minute=0) + timedelta(hours=18), end)
            put(f"{pid}.replay.json", window_file(ab, "replay", max(top - timedelta(hours=rules.HOURS), since), ctx))
            files.append("replay")
        put(f"{pid}.history.json", history_file(pid, ctx, src, today))
        index.append({**ctx["place"], "files": [*files, "history"]})
        log.info("%s: %d gauges, %d rain gauges, %d overflows, %.0f s", pid, len(gauges) + len(lead), len(keep), len(ov), time.time() - t0)
    for pid in BEACHES:
        s = next(x for x in committed("data/research/sample_history_england_coast.v1.json.gz")["sites"] if x["id"] == pid)
        g = committed("data/processed/beach_rain_gauges.v1.json")["beaches"].get(pid, [])
        near = [{**r, "away_km": km} for ref, km in g for r in rn if r["id"] == ref and r["daily"]]
        near = [r for r in near if len({d.year for d in hydro_daily(src, r["daily"])}) >= 10]
        ctx = {"made": made, "polled": polled, "conf": {}, "rain_long": near[0] if near else None,
               "place": {"id": pid, "name": s["name"], "kind": "coast", "water": "The sea", "area": s["district"], "osm": False}}
        put(f"{pid}.history.json", history_file(pid, ctx, src, today))
        index.append({**ctx["place"], "files": ["history"]})
    put("index.json", {"made_at": made, "places": index})
    log.info("asked %d, from the cache %d, %.0f s in all", src.asked, src.held, time.time() - clock)
    return 0


if __name__ == "__main__":
    sys.exit(main())
