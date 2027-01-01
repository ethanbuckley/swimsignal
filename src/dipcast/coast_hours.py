"""Waves and wind by the hour at UK and Irish sea waters, today and tomorrow (docs/COAST-HOURS-2026-12.md).

Off unless DIPCAST_COAST_HOURS=1. Nothing here is a pollution forecast, a score or a word on whether to swim.

Waves: the Met Office's 1.5 km shelf model as Copernicus Marine publishes it, read from its open store over plain HTTPS,
with no login, as scripts/make_sea_temp_usual.py reads the temperature. One file an hour covers every water, so a build
reads 50 hours of five figures (about 200 MB) once for each daily run, and keeps the figures. Each water has its own
square (data/raw/coast_cells.json), the nearest along the water and within 3 km.

Which days: today and tomorrow, the leads at which past runs passed at buoys near English beaches. The day after missed
one of the five marks, narrowly, and is never shown. A lead counts from the previous day's run, so the run of day D
gives nothing after D + 2, and a run two days old gives only today.

Wind: the Met Office's 2 km model, then its 10 km one, through hourly.py's reader. A failed read of the wind leaves the
waves, with the wind said as not read. Without waves there is no section.
"""

from __future__ import annotations

import json
import logging
import math
import os
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import numpy as np

from dipcast import apart, beach_pictures, config, daylight, hourly, tide_gauge, tide_stream, tide_times

log = logging.getLogger(__name__)

ENV = "DIPCAST_COAST_HOURS"
CELLS = Path(__file__).resolve().parents[2] / "data" / "raw" / "coast_cells.json"
STORE = ("https://s3.waw3-1.cloudferro.com/mdl-arco-time-041/arco/NWSHELF_ANALYSISFORECAST_WAV_004_014/"
         "cmems_mod_nws_wav_anfc_1.5km_PT1H-i_202511/timeChunked.zarr")
DOI = "https://doi.org/10.48670/moi-00055"
UK = ZoneInfo("Europe/London")
HOURS = 50               # two local days, the longest pair (a clock change makes one 25 hours) and one over
LAST_LEAD = 2            # days after the run's own day: "1 day ahead" on a page that holds the previous day's run
WIND_REFRESH_H, WIND_KEEP_H = 6.0, 24.0
WAVES_BUDGET_S, WIND_BUDGET_S, COLLECT_S = 180.0, 240.0, 260.0
WORKERS, WEATHER_WORKERS = 12, 40
MPH = 2.2369362921
CACHE_NAME = "coast_hours.json"
# height m, mean gap between waves s, where they come from, and the main swell's height and gap
WAVE = {"h": ("VHM0", 1), "p": ("VTM02", 0), "d": ("VMDR", 0), "s": ("VHM0_SW1", 1), "q": ("VTM01_SW1", 0)}
WIND = {"w": "wind_speed_10m", "f": "wind_direction_10m", "g": "wind_gusts_10m"}   # all three at the hour itself
AIR = {"a": "temperature_2m", "c": "cloud_cover", "u": "uv_index", "r": "precipitation"}   # rain is the hour after; no UV in the 10 km model
WEATHER_HOURS = 145      # six local days from midnight, one of them 25 hours
WEATHER_SCHEMA = "swimsignal.hourly-weather"   # hourly.py's, which preview/hours.js reads
WEATHER_FOLDER = "water/hours"


def on() -> bool:
    return os.environ.get(ENV, "").strip().lower() in ("1", "on", "true")


def cells(path: Path = CELLS) -> dict[str, list[float]]:
    """{water id: [the square's latitude, its longitude, km along the water, the beach's latitude, its longitude]}; empty when the file cannot be read."""
    try:
        return json.loads(path.read_text())["waters"]
    except (OSError, ValueError, KeyError):
        return {}


def midnight(now: datetime) -> int:
    """The unix time at which the UK day of `now` began."""
    d = now.astimezone(UK).date()
    return int(datetime(d.year, d.month, d.day, tzinfo=UK).timestamp())


def day_ends(begin: int) -> list[int]:
    """How many hours after `begin`, a local midnight, today ends and tomorrow ends."""
    d = datetime.fromtimestamp(begin, UK).date()
    return [(midnight(datetime(x.year, x.month, x.day, 12, tzinfo=UK)) - begin) // 3600 for x in (d + timedelta(days=1), d + timedelta(days=2))]


def _list(a: np.ndarray, digits: int) -> list:
    return [None if not np.isfinite(v) else round(float(v), digits) if digits else round(float(v)) for v in a]


class Store:
    """The wave model's open Zarr store, one file an hour. Past its budget it answers nothing more."""

    def __init__(self, url: str = STORE, budget_s: float = WAVES_BUDGET_S, get=None):
        self.url, self.deadline = url, time.monotonic() + budget_s
        self.http = None if get else httpx.Client(timeout=60, transport=httpx.HTTPTransport(retries=2))
        self._get = get or self._ask
        self.meta = json.loads(self._get(f"{url}/.zmetadata"))["metadata"]
        self.lat, self.lon, self.time = (self._axis(k) for k in ("latitude", "longitude", "time"))
        if self.meta["time/.zattrs"]["units"].split("T")[0] != "seconds since 1970-01-01":
            raise ValueError(f"the store's clock has changed: {self.meta['time/.zattrs']['units']}")

    def _ask(self, url: str) -> bytes:
        if time.monotonic() > self.deadline:
            raise TimeoutError("the waves' time is up")
        r = self.http.get(url)
        r.raise_for_status()
        return r.content

    def _block(self, name: str, idx: tuple[int, ...]) -> np.ndarray:
        import numcodecs
        za, raw = self.meta[f"{name}/.zarray"], self._get(f"{self.url}/{name}/{'.'.join(map(str, idx))}")
        if za.get("compressor"):
            raw = numcodecs.get_codec(za["compressor"]).decode(raw)
        return np.frombuffer(raw, dtype=za["dtype"]).reshape(za["chunks"])

    def _axis(self, name: str) -> np.ndarray:
        za = self.meta[f"{name}/.zarray"]
        n = za["shape"][0]
        return np.concatenate([self._block(name, (k,)) for k in range(math.ceil(n / za["chunks"][0]))])[:n].astype(float)

    def run_day(self) -> date:
        """The day of the newest run: a run starts at 00:00 UTC and its last hour is 23:00 on the sixth day after."""
        return datetime.fromtimestamp(self.time[-1], UTC).date() - timedelta(days=6)

    def at(self, name: str, unix_s: int, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
        """One figure at one hour in every square asked for; NaN where the store has none."""
        k = int(np.searchsorted(self.time, unix_s))
        if k >= len(self.time) or self.time[k] != unix_s:
            return np.full(len(rows), np.nan)
        za, more = self.meta[f"{name}/.zarray"], self.meta[f"{name}/.zattrs"]
        if za["chunks"][0] != 1 or za["chunks"][1:] != za["shape"][1:]:
            raise ValueError(f"the store's files have changed shape: {za['chunks']}")
        v = self._block(name, (k, 0, 0))[0][rows, cols].astype(float)
        v[v == za["fill_value"]] = np.nan
        return v * more.get("scale_factor", 1.0) + more.get("add_offset", 0.0)


def read_waves(store: Store, start: int, places: dict[str, list[float]]) -> dict:
    """{"run", "start", "waters": {id: {h, p, d, s, q}}}, with nothing after the last day the check passed."""
    ids = list(places)
    rows = np.array([int(np.abs(store.lat - places[i][0]).argmin()) for i in ids])
    cols = np.array([int(np.abs(store.lon - places[i][1]).argmin()) for i in ids])
    off = max(max(abs(store.lat[r] - places[i][0]) for i, r in zip(ids, rows, strict=True)),
              max(abs(store.lon[c] - places[i][1]) for i, c in zip(ids, cols, strict=True)))
    if off > 0.001:
        raise ValueError("the model's grid has moved: the squares must be chosen again")
    run = store.run_day()
    end = midnight(datetime(run.year, run.month, run.day, 12, tzinfo=UTC) + timedelta(days=LAST_LEAD + 1))   # its last day, whole
    hours = [start + 3600 * k for k in range(HOURS) if start + 3600 * k < end]
    jobs = [(k, var, t) for k, (var, _) in WAVE.items() for t in hours]
    with ThreadPoolExecutor(WORKERS) as pool:
        got = list(pool.map(lambda j: store.at(j[1], j[2], rows, cols), jobs))
    grid = {k: np.full((len(ids), HOURS), np.nan) for k in WAVE}
    for (k, _, t), v in zip(jobs, got, strict=True):
        grid[k][:, (t - start) // 3600] = v
    if np.isfinite(grid["h"][:, :24]).all(axis=1).mean() < 0.5:
        raise ValueError("fewer than half the waters have waves for today")
    return {"run": run.isoformat(), "start": start,
            "waters": {i: {k: _list(grid[k][n], WAVE[k][1]) for k in WAVE} for n, i in enumerate(ids)}}


def read_wind(places: dict[str, tuple], now: datetime, start: int, bucket=None) -> dict:
    """{"made_at", "start", "coarse_from", "run", "waters": {id: {w, f, g, a, c, u, r}}}, from the 2 km model, then the
    10 km one. places: {id: (latitude, longitude, the beach's latitude, its longitude)}. The wind (mph) is over the
    sea, at the waves' square; the air, cloud, UV and rain are at the beach, or at the square where it has no point."""
    bucket = bucket or hourly.Bucket(time.monotonic() + WIND_BUDGET_S)
    spot = {i: {"sea": (p[0], p[1]), "land": tuple(p[2:4]) if len(p) >= 4 else (p[0], p[1])} for i, p in places.items()}
    spot = {i: v for i, v in spot.items() if all(hourly.grid_cell(*x) for x in v.values())}
    part = {**dict.fromkeys(WIND, "sea"), **dict.fromkeys(AIR, "land")}
    names, uv = {**WIND, **AIR}, "u"
    near = {w: {i: hourly.grid_cell(*v[w]) for i, v in spot.items()} for w in ("sea", "land")}
    wide = {w: {i: hourly.global_cell(*v[w]) for i, v in spot.items()} for w in ("sea", "land")}
    nears, wides = ({w: list(dict.fromkeys(c.values())) for w, c in x.items()} for x in (near, wide))
    meta = {m: bucket.meta(m) for m in (hourly.UKV, hourly.GLOBAL)}
    size = {m: int(v["chunk_time_length"]) for m, v in meta.items()}
    first = {k: start // 3600 + (k == "r") for k in names}
    got = hourly.read(bucket, {**{k: (hourly.UKV, v, nears[part[k]], first[k], size[hourly.UKV]) for k, v in names.items()},
                               **{f"g_{k}": (hourly.GLOBAL, v, wides[part[k]], first[k], size[hourly.GLOBAL]) for k, v in names.items() if k != uv}},
                      workers=WEATHER_WORKERS, hours=WEATHER_HOURS)
    known = np.all([np.isfinite(got[k]).all(axis=0) for k in names if k != uv], axis=0)
    late = WEATHER_HOURS if known.all() else int(np.argmin(known))
    if late == 0:
        raise ValueError("the 2 km model has no weather for today")
    row, wrow = ({w: {c: n for n, c in enumerate(x[w])} for w in x} for x in (nears, wides))
    scale, digits, out = {"w": MPH, "g": MPH}, {"a": 1, "u": 1, "r": 1}, {}
    for i in spot:
        out[i] = {}
        for k, w in part.items():
            v = got[k][row[w][near[w][i]]].copy()
            v[late:] = np.nan if k == uv else got[f"g_{k}"][wrow[w][wide[w][i]], late:]
            out[i][k] = _list(v * scale.get(k, 1), digits.get(k, 0))
    return {"made_at": now.isoformat(timespec="seconds"), "start": start, "coarse_from": late,
            "run": datetime.fromtimestamp(meta[hourly.UKV]["last_run_initialisation_time"], UTC).strftime("%Y-%m-%dT%H:%MZ"), "waters": out}


def current(cache: Path, now: datetime, store=Store, wind=read_wind) -> dict:
    """{"waves", "wind", "note"}: the kept figures where they still serve, else new ones, else the kept ones. Never raises."""
    try:
        doc = json.loads(cache.read_text())
        doc = {"waves": doc.get("waves"), "wind": doc.get("wind")}
    except (OSError, ValueError, AttributeError):
        doc = {"waves": None, "wind": None}
    start, places, notes = midnight(now), cells(), []

    def waves_part():
        kept = doc["waves"]
        try:
            s = store()
            if kept and kept["start"] == start and kept["run"] == s.run_day().isoformat() and set(places) <= set(kept["waters"]):
                return kept
            return read_waves(s, start, places)
        except Exception as e:  # noqa: BLE001 - conditions beside the record must not sink the build
            notes.append(f"waves: {type(e).__name__}: {e}")
            return kept

    def wind_part():
        kept = doc["wind"]
        try:
            age = (now - datetime.fromisoformat(kept["made_at"])).total_seconds() / 3600 if kept else WIND_KEEP_H
        except (KeyError, ValueError, TypeError):
            kept, age = None, WIND_KEEP_H
        if kept and "run" in kept and kept["start"] == start and 0 <= age < WIND_REFRESH_H:
            return kept
        try:
            return wind({i: (c[0], c[1], *c[3:5]) for i, c in places.items()}, now, start)
        except Exception as e:  # noqa: BLE001
            notes.append(f"wind: {type(e).__name__}: {e}")
            return kept if kept and age < WIND_KEEP_H else None

    if not places:
        return {"waves": None, "wind": None, "note": "no squares"}
    with ThreadPoolExecutor(2) as pool:
        a, b = pool.submit(waves_part), pool.submit(wind_part)
        out = {"waves": a.result(), "wind": b.result()}
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(out, separators=(",", ":")))
    except OSError as e:
        notes.append(f"cache: {e}")
    return {**out, "note": "; ".join(notes)}


def _not_asked(*_):
    raise RuntimeError("not asked again")


def read_apart(cache: Path, now: datetime, read=current) -> dict:
    """current() in a process of its own, so that a native crash in a reader cannot end the build (apart.py). When that
    fails, the kept figures, on current()'s own rules. Never raises."""
    crashes: list[str] = []
    try:
        doc = apart.call(read, cache, now, timeout=COLLECT_S - 10, notes=crashes)
    except Exception as e:  # noqa: BLE001 - conditions beside the record must not sink the build
        doc = current(cache, now, store=_not_asked, wind=_not_asked)
        doc["note"] = f"not read ({type(e).__name__}), the kept figures stand where they still serve"
    if crashes:
        doc["note"] = "; ".join([*crashes, doc.get("note") or ""]).strip("; ")
    return doc


# ------------------------------------------------------------------ one read a build, in a thread
_thread: threading.Thread | None = None
_doc: dict = {}


def start(now: datetime | None = None, cache: Path | None = None) -> None:
    """Begin the read in a thread, once a build. Off: nothing."""
    global _thread
    if _thread is not None or not on():
        return

    def run() -> None:
        global _doc
        _doc = read_apart(cache or config.CACHE / CACHE_NAME, now or datetime.now(UTC))
    _thread = threading.Thread(target=run, name="coast-hours", daemon=True)
    _thread.start()


def collect(wait_s: float = COLLECT_S) -> dict:
    """Wait for the read and return the build's health entry."""
    if not on():
        return {"state": "off"}
    start()
    if _thread is not None:
        _thread.join(wait_s)
        if _thread.is_alive():
            return {"state": "late"}
    w, v = _doc.get("waves"), _doc.get("wind")
    out = {"state": "shown" if w else "unavailable", "waters": len(w["waters"]) if w else 0, "run": w["run"] if w else None,
           "wind": v["made_at"] if v else None}
    return {**out, "note": _doc["note"]} if _doc.get("note") else out


def use(doc: dict | None) -> None:
    """Set the figures directly (tests and previews); None forgets them."""
    global _doc, _thread
    _doc, _thread = doc or {}, None


# ------------------------------------------------------------------ a water's own figures
def _from(part: dict | None, water: str, keys, begin: int) -> dict | None:
    """The part's figures from `begin` on, HOURS of them: a kept answer may have begun on an earlier day."""
    row = ((part or {}).get("waters") or {}).get(water)
    if not row:
        return None
    k = (begin - part["start"]) // 3600
    if not 0 <= k < HOURS:
        return None
    return {x: [*row[x][k:], *[None] * k] for x in keys}


DAY_HOURS = range(7, 20)   # 07:00 to 19:00: the hours whose highest wave the check compared (docs/WAVES-AHEAD-2026-12.md)


def day_highest(h: list, begin: int) -> list[float | None]:
    """The highest wave from 07:00 to 19:00 today and tomorrow, for hours that start at `begin`, a local midnight; None
    for a day that is not whole."""
    out, a = [], 0
    for b in day_ends(begin):
        day = [v for k, v in enumerate(h[:b]) if k >= a and datetime.fromtimestamp(begin + 3600 * k, UK).hour in DAY_HOURS]
        out.append(max(day) if len(h) >= b and None not in h[a:b] else None)
        a = b
    return out


def listed(near: list[dict], now: datetime) -> set[str]:
    """The ids of the waters near a beach that its section lists with their waves today."""
    begin = midnight(now)
    return {w["id"] for w in near if on() and _doc and (g := _from(_doc["waves"], w["id"], ("h",), begin)) and day_highest(g["h"], begin)[0] is not None}


def daily(now: datetime) -> dict | None:
    """{"days": [today, tomorrow], "waters": {id: [m, m]}} for the site's lists and its map: each water's highest wave
    from 07:00 to 19:00, as its own page says it. None while the switch is off or there are no waves."""
    part = _doc.get("waves") if on() else None
    if not part:
        return None
    begin, waters = midnight(now), {}
    for water in part["waters"]:
        f = _from(part, water, ("h",), begin)
        if f and (got := day_highest(f["h"], begin))[0] is not None:
            waters[water] = got if got[1] is not None else got[:1]
    first = datetime.fromtimestamp(begin, UK).date()
    return {"days": [first.isoformat(), (first + timedelta(days=1)).isoformat()], "waters": waters} if waters else None


def tide(water: str, at: tuple[float, float] | None, begin: int) -> dict | None:
    """High (and low) water at the nearest gauge that passed its check, and the tide's shape between: 0 at the lowest of
    the days shown and 100 at the highest, every half hour. The shape is moved by the gauge's own offsets, high and low
    water each by its own, so that it turns at the times named. No height is given. Where low water's times did not pass
    ("shape" is None) there is no curve, which would show them. The same waters as the High water tile's."""
    chosen = tide_gauge.pick(at) if water in tide_stream.read()["sites"] else None
    if not chosen:
        return None
    g, day = chosen["gauge"], datetime.fromtimestamp(begin, UK).date()
    s = np.arange(begin - 86400, begin + HOURS * 3600 + 86400, 300, dtype=float)
    z = tide_times.level(g["coef"], s)
    turns = tide_times.turning_points(s, z)
    if len(turns) < 2:
        return None
    moved = np.interp(s, [t for t, _, _ in turns], [t - g["offset"][k] * 60 for t, _, k in turns])
    v = None if "low" not in chosen["items"] else np.interp(np.arange(begin, begin + HOURS * 3600 + 1, 1800, dtype=float), moved, z)
    end = begin + HOURS * 3600
    times = sorted([int(t.timestamp()), kind] for _, found in tide_gauge.times(g, chosen["items"], day)
                   for kind, ts in found.items() for t in ts if begin <= t.timestamp() < end)
    return {"gauge": g["name"], "km": chosen["km"], "times": times,
            "shape": None if v is None else [round(float(x)) for x in (v - v.min()) / max(v.max() - v.min(), 1e-6) * 100]}


def stream(water: str, begin: int, n: int) -> dict | None:
    """The tide's stream at each hour, {"c": mph, "b": the bearing it moves towards}: the figures of the stream tile's own
    picture, so none where that gives none. A bearing is None while the stream hardly moves (tide_stream.STILL)."""
    doc = tide_stream.read()
    fit = doc["sites"].get(water)
    if not fit or fit["r2"] < tide_stream.MIN_R2 or fit["p95"] < tide_stream.QUIET:
        return None
    got = [tide_stream.stream(doc, fit, datetime.fromtimestamp(begin + 3600 * k, UTC)) for k in range(n)]
    return {"c": [round(ms * tide_stream.MPH, 1) for ms, _ in got], "b": [None if ms < tide_stream.STILL else round(b) for ms, b in got]}


def figures(water: str, at: tuple[float, float] | None, now: datetime) -> dict | None:
    """What the page's section draws, or None: no waves for the whole of today."""
    begin = midnight(now)
    waves = _from(_doc.get("waves"), water, WAVE, begin)
    if not waves:
        return None
    known = next((k for k, v in enumerate(waves["h"]) if v is None), HOURS)
    n = max((e for e in day_ends(begin) if e <= known), default=0)   # whole days only
    if not n:
        return None
    wind = _from(_doc.get("wind"), water, WIND, begin)
    point = at or tuple(cells()[water][:2])
    t = tide(water, at, begin)
    return {"start": begin, "hours": n, "run": _doc["waves"]["run"], "km": cells()[water][2],
            **{k: v[:n] for k, v in waves.items()}, **({k: v[:n] for k, v in wind.items()} if wind else {}), **(stream(water, begin, n) or {}),
            "light": [[x["sunrise"], x["sunset"]] for x in daylight.days(*point, now, 2)], "tide": t}


ARROWS = """<h3>Arrows on the picture</h3>
<p>They show which way the wind, the waves and the tide's stream move at the hour shown. Every arrow points the way something moves. The words name where the wind and waves come from, as weather forecasts do, so wind from the west has an arrow that points east. The arrows are for open water. They do not show rip currents or the water at the edge.</p>
<p>We compared the wave direction with buoys in the open sea only. It was within 30 degrees on 89 days in 100. The stream is what the tide alone does, worked out from a model of the sea. We found no measurements to test it. Wind and waves move the water too.</p>
"""
def write_weather(out: Path, now: datetime | None = None) -> int:
    """<out>/<id>.json, the next days' weather by the hour at each water with a section, in the form of a place's own
    file (hourly.write), which preview/hours.js draws. Its chance of rain is not read. How many were written; never raises."""
    shutil.rmtree(out, ignore_errors=True)
    now = now or datetime.now(UTC)
    part, waves = _doc.get("wind") if on() else None, _doc.get("waves")
    try:
        if not part or not waves or "run" not in part or (now - datetime.fromisoformat(part["made_at"])).total_seconds() > WIND_KEEP_H * 3600:
            return 0
        out.mkdir(parents=True)
        begun, n, places = datetime.fromtimestamp(part["start"], UTC), 0, cells()
        hours = (midnight(begun + timedelta(days=6, hours=12)) - part["start"]) // 3600   # six whole local days
        head = {"made_at": part["made_at"], "start": begun.strftime("%Y-%m-%dT%H:%MZ"), "hours": hours,
                "coarse_from": part["coarse_from"], "runs": {"near": part["run"]}}
        for water, v in part["waters"].items():
            if water not in waves["waters"] or water not in places:
                continue
            kmh = {name: [None if x is None else round(x * 1.609344, 1) for x in v[k]] for name, k in (("wind", "w"), ("gust", "g"))}
            (out / f"{water}.json").write_text(json.dumps(
                {"schema": WEATHER_SCHEMA, "id": water, **head, "light": daylight.days(*(places[water][3:5] or places[water][:2]), begun, 7),
                 "hourly": {**kmh, "from": v["f"], "air": v["a"], "cloud": v["c"], "uv": v["u"], "rain": v["r"], "chance": []},
                 "credit": hourly.CREDIT}, ensure_ascii=False, separators=(",", ":")))
            n += 1
        return n
    except Exception as e:  # noqa: BLE001 - weather beside the record must not sink the build
        log.warning("beach weather not written: %s", e)
        shutil.rmtree(out, ignore_errors=True)
        return 0


# Drawn by the script on a place's own page (preview/hours.js), told that there is no pollution forecast or water estimate.
WEATHER_HEAD = '<link rel="stylesheet" href="preview/hours.css">'
WEATHER = """<section class="co co-weather" id="weather" aria-labelledby="wx-h" hidden>
<h2 id="wx-h">Weather by the hour, six days ahead</h2>
<div data-weather="{water}"></div>
</section>"""
WEATHER_SCRIPT = """<script src="preview/hours.js"></script><script>(() => {
  const s = document.getElementById('weather'), el = s && s.querySelector('[data-weather]'); if (!el || !window.SwimHours) return;
  const id = el.dataset.weather;
  const read = () => fetch('water/hours/' + encodeURIComponent(id) + '.json').then(r => r.ok ? r.json() : null).then(d => {
    const doc = d && d.id === id ? SwimHours.fromNow(d, Date.now()) : null; if (!doc) return;
    s.hidden = false; SwimHours.draw(el, doc, { sea: true, hour: 0, dates: [], answer: () => null, onHour: () => {} });
  }).catch(() => { s.hidden = true; });
  read();
})();</script>"""


def weather(water: str) -> str:
    """The six days' weather for the page, or "" where the build holds none. Hidden until its script has the figures."""
    held = on() and water in ((_doc.get("wind") or {}).get("waters") or {}) and "run" in _doc["wind"]
    return WEATHER.format(water=escape(water, quote=True)) if held else ""


POINTS = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
CREDIT = ('Waves: generated using E.U. Copernicus Marine Service Information; '
          f'<a href="{DOI}">doi.org/10.48670/moi-00055</a>.')
WIND_CREDIT = ('Wind: contains Met Office data © Crown copyright, from <a href="https://open-meteo.com/">Open-Meteo</a>, '
               'joined and rounded by SwimSignal. The wind figures here stay under '
               '<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.')


def picture(water: str, name: str) -> tuple[dict | None, str]:
    """What the page's script needs to draw on the picture, and the picture; None and "" where the water has none."""
    p = beach_pictures.of(water)
    if not p:
        return None, ""
    d, (x, y), w, h = date.fromisoformat(p["date"]), p["at"], beach_pictures.W, beach_pictures.H
    # a winter pass can show brown or dark water near a beach; that is not a sewage reading
    note = " It cannot show whether the water is clean." if p.get("recent") else ""
    return {"tilt": p["tilt"], "spots": p["spots"], "at": p["at"]}, f'''<figure class="co-pic"><div class="co-frame"><img src="{beach_pictures.FOLDER}/{escape(water)}.webp" width="{w}" height="{h}" loading="lazy" decoding="async" alt="Satellite picture of {escape(name)} and the sea off it, north at the top">
<div class="co-over" aria-hidden="true"></div><span class="co-here" style="left:{x / w:.1%};top:{y / h:.1%}"></span><span class="co-scale" aria-hidden="true">1 km</span></div>
<figcaption>The ring is the beach. Picture from {d.day} {d:%b %Y}, not today\'s sea.{note}</figcaption></figure>'''


def credits(water: str) -> list[str]:
    """The credits for the section's figures and picture, for the page's Sources: in view there without opening anything."""
    p, wind = beach_pictures.of(water), "w" in ((_doc.get("wind") or {}).get("waters") or {}).get(water, {})
    return [f'<p class="small">{CREDIT}{" " + WIND_CREDIT if wind else ""}</p>',
            *([f'<p class="small">Satellite picture: contains modified Copernicus Sentinel data {p["date"][:4]}.</p>'] if p else [])]


def section(water: str, at: tuple[float, float] | None, now: datetime, nation: str = "england", near: list[dict] | None = None,
            name: str = "this beach") -> str:
    """The section above a water's tiles, or "" while the switch is off or there is nothing for it. The words for the
    hour the page was built are in the HTML, with that hour named; the page's script draws the rest and moves it to the
    reader's hour. near: the other waters near it (water_pages.nearby), nearest first; those with waves are listed."""
    from dipcast.water_pages import NATIONS   # it imports this module
    f = figures(water, at, now) if on() else None
    if f is None:
        return ""
    begin, waves = f["start"], _doc["waves"]
    f["high"] = day_highest(f["h"], begin)
    f["near"] = [[w["name"], w["id"], w["said"], got] for w in near or []
                 if (g := _from(waves, w["id"], ("h",), begin)) and (got := day_highest(g["h"], begin))[0] is not None]
    f["pic"], pic = picture(water, name)
    high = '<p class="co-where" data-high hidden></p>' if f["high"][0] is None else f'<p class="co-where" data-high>Highest waves today, 07:00 to 19:00: about {f["high"][0]:.1f} m.</p>'
    k = int((now.timestamp() - f["start"]) // 3600)
    hour, run, t = datetime.fromtimestamp(f["start"] + 3600 * k, UK), date.fromisoformat(f["run"]), f["tide"]
    where = "less than 1 km" if f["km"] < 1 else f"about {f['km']:.0f} km"
    wind = "w" in f and None not in (f["w"][k], f["f"][k], f["g"][k])
    # The hour's figures, each with one line under it; the script moves them. Without it they are the build's hour.
    marks = [("waves", "Waves, about", "Hardly any" if f["h"][k] < 0.05 else f"{f['h'][k]:.1f} m", ""),
             ("wind", "Wind", f"{f['w'][k]} mph", f"from the {POINTS[round(f['f'][k] / 45) % 8]}, gusts to {f['g'][k]}") if wind
             else ("wind", "Wind", "Not known", "We could not read the wind.")]
    figs = "".join(f'<div data-fig="{key}"><dt>{name}</dt><dd>{value}</dd><dd class="co-sub">{sub}</dd></div>' for key, name, value, sub in marks)
    buoys = ("It forecast waves too low in Weymouth Bay, off Chesil Beach and in Start Bay. The buoys float up to 10 km out, so they do not test the waves on the beach." if nation == "england" else
             "All of those buoys are in England. We have not tested the waves here.")
    tide_words = (f'<p>The times are for the {escape(t["gauge"])} tide gauge, {t["km"] / 1.609344:.0f} miles away in a straight '
                  'line. The tide can turn earlier or later at this beach. ' + ("The curve shows when the water rises and falls, "
                  "not how deep it is." if t["shape"] else "We leave out low water, because its times did not pass our check near here.") + '</p>' if t else
                  '<p>We show no tide times here, because no tide gauge near enough passed our check. '
                  '<a href="https://easytide.admiralty.co.uk/">Admiralty EasyTide</a> has official times.</p>')
    data = escape(json.dumps(f, separators=(",", ":"), ensure_ascii=False), quote=True)
    return f'''<section class="co" id="by-the-hour" aria-labelledby="co-h" data-co="{data}">
<div class="co-top"><h2 id="co-h">Waves and wind</h2><div class="co-days" role="group" aria-label="Day" hidden></div></div>
<div class="co-light" hidden></div>
<div class="co-view">{pic}<div class="co-tell">
<p class="co-now"><span class="co-when">{hour:%a} {hour.day} {hour:%b}, {hour:%H:%M}</span> <span class="co-kind">Predicted</span></p>
<dl class="co-figs">{figs}</dl>
<p class="co-where" data-swell hidden></p>
<div class="co-strip" hidden></div>
{high}
<p class="co-where">Open water, {where} from the beach. Waves can be higher or lower where you get in. Forecast made {run:%a} {run.day} {run:%b}.</p>
</div></div>
<div class="co-folds"><details class="co-all" hidden><summary>Every hour</summary><div class="co-hours" tabindex="0" role="region" aria-label="Every hour in a table, scrolls sideways"></div></details>
<details class="co-near" hidden></details>
<details class="co-more"><summary>How far to trust it</summary><div>
<h3>Waves</h3>
<p>The height is the average of the highest third of the waves. Some waves will be higher, and now and then one is about twice as high. The gap is the average time from one wave to the next. Long swell has 10 seconds or more between waves. It carries more energy than choppy waves of the same height.</p>
<p>The figure is for a square of sea 1.5 km wide. It does not show how waves break on the beach, or where rip currents are. A harbour or a sheltered bay can be calmer.</p>
<p>We compared past forecasts with 36 wave buoys. The highest wave height between 07:00 and 19:00 was within 0.3 m, or a quarter, on 90 days in 100 for today and 86 for tomorrow. {buoys} The forecast for the day after tomorrow just missed our mark, so we leave it out.</p>
<h3>Wind</h3>
<p>Wind blowing from the land out to sea can make the water look calm, and can push swimmers, boards and inflatables away from the beach. Check which way it blows when you arrive. We have not tested these wind figures at beaches.</p>
{ARROWS if pic else ""}<h3>Tide</h3>
{tide_words}
<h3>Who says what</h3>
<p>The Met Office forecasts the waves and wind. The rest of this page is what {escape(NATIONS[nation]["agency"])} publishes, with dates, and any line SwimSignal has worked out itself, which says so.</p>
<h3>The chart</h3>
<p>The grey parts are before sunrise and after sunset.</p>
<h3>Before you go in</h3>
<p>These figures do not say if it is safe to swim. Read the signs and look at the sea. <a href="https://rnli.org/safety/choose-your-activity/swimming-at-the-beach">The RNLI's advice on swimming at the beach</a>. If someone is in trouble, call 999 and ask for the Coastguard.</p>
</div></details></div>
</section>'''


STYLE = """<style>
  /* Waves and wind by the hour (coast_hours.py; docs/DESIGN.md). Ink and water only: no colour says good or bad. */
  section.co { margin:20px 0 40px; min-width:0; }
  section.co-weather { padding:20px; background:var(--card); border:1px solid var(--line); border-radius:18px; }
  .co-top { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px; margin:0 0 12px; }
  main.doc.wide section.co .co-top h2 { margin:0; padding:0; border:0; }
  p.co-now { margin:0 0 10px; color:var(--muted); font-size:var(--fs-note); } .co-now .co-when { color:var(--ink); font-weight:600; }
  .co-figs { display:grid; grid-auto-flow:column; grid-auto-columns:minmax(0, 1fr); gap:16px; margin:0; } .co-figs dt { color:var(--muted); font-size:var(--fs-note); }
  .co-figs dd { margin:0; font-size:1.625rem; font-weight:700; letter-spacing:-.02em; line-height:1.2; font-variant-numeric:tabular-nums; }
  .co-figs dd.co-sub { margin-top:2px; color:var(--muted); font-size:var(--fs-note); font-weight:400; letter-spacing:0; line-height:1.35; }
  .co-days { display:flex; gap:8px; margin:0; } .co-days[hidden], .co-strip[hidden] { display:none; }
  .co-days button { min-height:44px; padding:0 16px; border:1px solid var(--line); border-radius:12px; background:var(--card); color:inherit;
    font:600 var(--fs-note)/1 var(--font-text); cursor:pointer; }
  .co-days button[aria-pressed=true] { background:var(--ink); border-color:var(--ink); color:var(--card); }
  p.co-where { color:var(--muted); font-size:var(--fs-note); }
  p.co-where { margin:6px 0 0; text-wrap:pretty; }
  .co-light { margin:0 0 16px; max-width:720px; font-variant-numeric:tabular-nums; } .co-light[hidden] { display:none; }
  .co-light p { margin:0 0 6px; color:var(--muted); font-size:var(--fs-note); text-wrap:pretty; } .co-light p b { color:var(--ink); }
  .co-cols { display:grid; grid-auto-flow:column; grid-auto-columns:minmax(0, 1fr); } .co-cols.named { grid-template-columns:auto; }
  .co-cols > * { display:grid; grid-template-rows:1.5rem 1.875rem 1.875rem; align-items:center; justify-items:center; padding:2px 0; border:0; background:none; color:inherit; font:600 1.0625rem/1.2 var(--font-text); }
  .co-cols > span { justify-items:start; padding-right:8px; color:var(--muted); font-size:var(--fs-meta); font-weight:400; }
  .co-cols button { border-bottom:3px solid var(--line); cursor:pointer; } .co-cols button[aria-pressed=true] { border-bottom-color:var(--ink); background:var(--card); }
  .co-cols time { color:var(--muted); font-size:var(--fs-meta); font-weight:400; }
  .co-cols i { display:inline-block; margin-left:2px; font-style:normal; font-weight:400; color:var(--muted); }
  .co-strip { margin:20px 0 4px; } .co-name { margin:0 0 4px; font-size:var(--fs-note); font-weight:600; }
  .co-plot { position:relative; height:128px; margin:0 14px; cursor:pointer; }
  .co-plot svg { position:absolute; inset:24px 0 0; width:100%; height:104px; overflow:visible; }
  .co-night { fill:var(--ink); opacity:.07; } .co-fill { fill:var(--brand); opacity:.16; }
  .co-curve { fill:none; stroke:var(--brand); stroke-width:2; stroke-dasharray:6 4; vector-effect:non-scaling-stroke; }
  .co-mark { stroke:var(--ink); stroke-width:2; vector-effect:non-scaling-stroke; }
  .co-turn { position:absolute; top:0; transform:translateX(-50%); font-size:var(--fs-note); line-height:1.25rem; white-space:nowrap; }
  .co-turn.first { transform:none; } .co-turn.last { transform:translateX(-100%); }
  .co-slide { display:block; box-sizing:border-box; width:calc((100% - 28px) * 23 / 24 + 28px); height:44px; margin:0; padding:0; border:0; border-radius:0;
    appearance:none; -webkit-appearance:none; background:linear-gradient(var(--line), var(--line)) center / 100% 4px no-repeat; cursor:pointer; }
  .co-slide::-webkit-slider-thumb { -webkit-appearance:none; width:28px; height:28px; border:3px solid var(--card); border-radius:50%; background:var(--ink); box-shadow:0 0 0 1px var(--ink); }
  .co-slide::-moz-range-thumb { box-sizing:border-box; width:28px; height:28px; border:3px solid var(--card); border-radius:50%; background:var(--ink); box-shadow:0 0 0 1px var(--ink); }
  .co-axis { display:flex; justify-content:space-between; margin:0 14px; color:var(--muted); font-size:var(--fs-note); font-variant-numeric:tabular-nums; }
  .co-axis span { width:0; display:flex; justify-content:center; }
  /* Three folds in one row, each its own small button; the one that is open takes the row under them. */
  .co-folds { display:flex; flex-wrap:wrap; gap:8px; margin-top:16px; } .co-folds details { flex:none; min-width:0; } .co-folds details[open] { flex:1 0 100%; order:1; }
  .co-folds summary { display:inline-flex; align-items:center; gap:8px; min-height:44px; padding:0 14px; border:1px solid var(--line); border-radius:999px; font-size:var(--fs-note); font-weight:600; cursor:pointer; list-style:none; }
  .co-folds summary::-webkit-details-marker { display:none; } .co-folds summary::after { content:"+"; font-weight:400; } .co-folds details[open] > summary::after { content:"\\2212"; }
  .co-folds details[open] > summary { background:var(--ink); border-color:var(--ink); color:var(--card); margin-bottom:12px; }
  .co-near ul { list-style:none; margin:0; padding:0; } .co-near p { margin:8px 0 4px; }
  .co-near li { display:grid; grid-template-columns:minmax(0, 1fr) auto; column-gap:12px; padding:10px 0; border-bottom:1px solid var(--line); }
  .co-plot:not(:has(.co-turn)) { height:104px; } .co-plot:not(:has(.co-turn)) svg { top:0; }
  .co-near li span { grid-column:1; color:var(--muted); font-size:var(--fs-note); } .co-near li b { grid-column:2; grid-row:1 / 3; align-self:center; font-variant-numeric:tabular-nums; }
  section.co-weather details { border-top:1px solid var(--line); margin-top:12px; padding-top:4px; }
  section.co-weather summary { min-height:44px; display:list-item; line-height:2.75rem; font-weight:600; cursor:pointer; }
  section.co details h3 { margin:16px 0 6px; } section.co details p { max-width:720px; }
  .co-near[hidden], .co-all[hidden] { display:none; }
  .co-hours { position:relative; overflow-x:auto; }
  .co-hours table { border-collapse:collapse; font-size:var(--fs-note); font-variant-numeric:tabular-nums; }
  .co-hours th, .co-hours td { padding:8px 10px; border-bottom:1px solid var(--line); text-align:center; white-space:nowrap; }
  .co-hours th[scope=row] { position:sticky; left:0; background:var(--card); text-align:left; }
  /* The picture: white marks on a dark edge, so they read on any sea or land. */
  .co-pic { margin:0 0 16px; } .co-frame { position:relative; aspect-ratio:900 / 640; overflow:hidden; border-radius:12px; background:#14343b; color:#fff; }
  .co-frame img, .co-over, .co-over svg { position:absolute; inset:0; display:block; width:100%; height:100%; max-width:none; margin:0; border-radius:0; }
  .co-over path { fill:none; stroke:#fff; stroke-width:7; stroke-linecap:round; stroke-linejoin:round; } .co-over path.halo { stroke:rgba(4, 28, 34, .6); stroke-width:15; }
  .co-tag { position:absolute; transform:translateX(-50%); padding:3px 8px; border-radius:8px; background:rgba(4, 28, 34, .82); text-align:center;
    font-size:0.8125rem; font-weight:600; line-height:1.25; white-space:nowrap; font-variant-numeric:tabular-nums; } .co-tag span { display:block; font-weight:400; }
  .co-stamp { position:absolute; right:12px; top:10px; padding:4px 10px; border-radius:999px; background:#fff; color:#0d2a30; font-size:0.8125rem; font-weight:600; font-variant-numeric:tabular-nums; }
  .co-tag.above { transform:translate(-50%, -100%); }
  .co-here { position:absolute; width:16px; height:16px; margin:-11px 0 0 -11px; border:3px solid #fff; border-radius:50%; box-shadow:0 0 0 2px rgba(4, 28, 34, .8), inset 0 0 0 2px rgba(4, 28, 34, .8); }
  .co-scale { position:absolute; left:12px; bottom:8px; box-sizing:border-box; width:11.11%; min-width:0; border-bottom:3px solid #fff; font-size:0.75rem; font-weight:600; line-height:1.5; text-align:center; white-space:nowrap; text-shadow:0 0 3px #041c22, 0 0 3px #041c22; }
  .co-pic figcaption { margin:8px 0 0; color:var(--muted); font-size:var(--fs-note); line-height:1.45; }
  @media (min-width: 900px) { .co-view:has(.co-pic) { display:grid; grid-template-columns:minmax(0, 1.15fr) minmax(0, 1fr); column-gap:28px; align-items:start; } }
  @media (max-width: 619px) { section.co-weather { padding:16px; } .co-figs { gap:12px; } .co-figs dd { font-size:1.375rem; } .co-figs dd.co-sub { font-size:var(--fs-meta); } .co-days button { padding:0 12px; } .co-turn b { display:block; } .co-turn { text-align:center; } .co-turn.first { text-align:left; }
    .co-pic { margin:0 -16px 12px; } .co-frame { border-radius:0; } .co-pic figcaption { margin:6px 16px 0; } .co-tag { padding:2px 7px; font-size:0.75rem; line-height:1.2; }
    .co-plot { height:148px; } .co-plot svg { top:44px; } section.co-weather summary { line-height:1.4; padding:12px 0; } }
  .co-weather[hidden] { display:none; } main.doc.wide .co-weather > h2 { margin:0 0 12px; padding:0; border:0; } main.doc.wide .co-weather h3 { margin:0; font-size:1.0625rem; }
  @media print { .co-days, .co-strip, .co-all, .co-near { display:none; } }
</style>"""


SCRIPT = r"""<script>(() => {
  const s = document.getElementById('by-the-hour'); if (!s) return;
  const f = JSON.parse(s.dataset.co), $ = c => s.querySelector(c);
  const uk = o => { const g = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/London', ...o }); return t => g.format(t * 1000); };
  const clock = uk({ hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }), date = uk({ weekday: 'short', day: 'numeric', month: 'short' });
  const from = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
  const point = d => from[Math.round(d / 45) % 8], num = v => v === null || v === undefined ? '\u2013' : v;
  const now = Math.floor((Date.now() / 1000 - f.start) / 3600);
  if (now >= f.hours) {
    $('.co-now').textContent = 'These figures have passed. Reload for new ones.'; $('.co-figs').textContent = ''; $('[data-swell]').hidden = true; return;
  }
  const at = k => f.start + 3600 * k, first = Math.max(0, now), days = [];
  for (let k = 0; k < f.hours; k++) { const d = date(at(k)); if (!days.length || days[days.length - 1].d !== d) days.push({ d, a: k }); days[days.length - 1].b = k; }
  const waves = k => f.h[k] < 0.05 ? 'Hardly any waves' : 'Waves about ' + f.h[k].toFixed(1) + ' m';
  const wind = k => f.w && f.w[k] !== null ? 'Wind ' + f.w[k] + ' mph from the ' + point(f.f[k]) + ', gusts to ' + f.g[k] + ' mph.' : 'We could not read the wind.';
  const stream = k => !f.c ? '' : f.b[k] === null ? ' The tide\'s stream hardly moves.' : ' The tide\'s stream moves ' + point(f.b[k]) + ' at ' + f.c[k].toFixed(1) + ' mph.';
  // The marks on the picture: a bearing's angle on it is the bearing less the picture's own tilt. Wind and waves are named
  // by where they come from, so their marks point the other way; the stream's bearing is already where it goes.
  const ARROW = 'M0 48V-44M-26 -18L0 -46L26 -18', CREST = 'M-46 30Q0 8 46 30M-46 4Q0 -18 46 4M-46 -22Q0 -44 46 -22';
  const paint = () => { const box = $('.co-over'); if (!box || !f.pic) return; const k = hour, m = [];
    if (f.h[k] >= 0.05 && f.d[k] !== null) m.push(['Waves', f.h[k].toFixed(1) + ' m', f.d[k] + 180, CREST]);
    if (f.w && f.w[k] !== null && f.f[k] !== null) m.push(['Wind', f.w[k] + ' mph', f.f[k] + 180, ARROW]);
    if (f.c && f.b[k] !== null) m.push(['Tide\'s stream', f.c[k].toFixed(1) + ' mph', f.b[k], ARROW]);
    const set = m.slice(0, f.pic.spots.length).map((x, i) => [...x, f.pic.spots[i]]);
    box.innerHTML = '<svg viewBox="0 0 900 640">' + set.map(([, , to, d, [x, y]]) => '<g transform="translate(' + x + ' ' + y + ') rotate(' + Math.round(to - f.pic.tilt) + ')"><path class="halo" d="' + d + '"/><path d="' + d + '"/></g>').join('') + '</svg>'
      + set.map(([name, said, , , [x, y]]) => { const [rx, ry] = f.pic.at, dx = Math.abs(rx - x), above = dx < 125 && ry - y > 30 && ry - y < 190 && y > 160
          && !f.pic.spots.some(([a, b]) => Math.abs(a - x) < 230 && b < y && y - b < 340);   // the ring would be under the words
        return '<span class="co-tag' + (above ? ' above' : '') + '" style="left:' + x / 9 + '%;top:' + (above ? y - 55 : y + 55) / 6.4 + '%">' + name + '<span>' + said + '</span></span>'; }).join('');
    // The picture comes before the day's buttons on a beach's page, so it says the hour its marks are for.
    if (typeof s !== 'undefined' && s.classList.contains('bh')) box.insertAdjacentHTML('beforeend', '<span class="co-stamp">' + $('.co-when').textContent + '</span>'); };
  const gap = k => f.h[k] < 0.05 || f.p[k] === null ? '' : f.p[k] + ' seconds between waves' + (f.s[k] >= 0.3 && f.q[k] >= 10 ? ', with long swell of ' + f.s[k].toFixed(1) + ' m, ' + f.q[k] + ' seconds apart' : '') + (f.d[k] === null ? '' : ', from the ' + point(f.d[k])) + '. ';
  // The same in figures: a name, the figure and one line under it. Every word here is the script's own, never a name read from the page.
  const figs = k => { const calm = f.h[k] < 0.05, out = [['Waves, about', calm ? 'Hardly any' : f.h[k].toFixed(1) + ' m',
      calm ? '' : [f.d[k] === null ? '' : 'from the ' + point(f.d[k]), f.p[k] === null ? '' : 'every ' + f.p[k] + ' seconds'].filter(Boolean).join(', ')]];
    out.push(f.w && f.w[k] !== null ? ['Wind', f.w[k] + ' mph', 'from the ' + point(f.f[k]) + ', gusts to ' + f.g[k]] : ['Wind', 'Not known', 'We could not read the wind.']);
    if (f.c) out.push(['Tide\'s stream', f.b[k] === null ? 'Hardly any' : f.c[k].toFixed(1) + ' mph', f.b[k] === null ? '' : 'moving ' + point(f.b[k])]);
    return out; };
  let hour = first, day = days.findIndex(d => hour <= d.b), slide, opened = false;
  // The hours of a day with light in them that have not passed: what a swimmer picks from.
  const mins = h => h.slice(0, 2) * 60 + +h.slice(3);
  const lit = i => { const sun = f.light[i], out = []; if (!sun || !days[i]) return out;
    for (let k = Math.max(days[i].a, Math.max(0, now)); k <= days[i].b; k++) { const m = mins(clock(at(k))); if (m >= mins(sun[0]) && m <= mins(sun[1])) out.push(k); }
    return out; };
  const picks = ks => ks.filter((k, i) => !(i % Math.ceil(ks.length / 6)));   // at most six of them, evenly
  const light = () => {
    const box = $('.co-light'), ks = lit(day); box.hidden = !ks.length; box.textContent = ''; if (!ks.length) return;
    const shown = picks(ks), sun = f.light[day];
    const el = (tag, text) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; return e; };
    const head = el('p'), b = el('b', (day === today ? 'Today' : day === today + 1 ? 'Tomorrow' : days[day].d.replace(',', '')) + ' in daylight');
    const high = f.tide ? f.tide.times.filter(t => t[1] === 'high' && t[0] >= at(days[day].a) && t[0] < at(days[day].b + 1)
      && mins(clock(t[0])) >= mins(sun[0]) && mins(clock(t[0])) <= mins(sun[1])).map(t => clock(t[0])) : [];
    head.append(b, ', ' + sun[0] + ' to ' + sun[1] + (high.length ? '. High water ' + high.join(' and ') : '') + (opened && day !== today ? '. Today\'s light has gone' : '') + '.');
    const cols = el('div'); cols.className = 'co-cols named';
    const key = el('span'); key.setAttribute('aria-hidden', 'true'); key.append(el('span', ''), el('span', 'Waves, m')); if (f.w) key.append(el('span', 'Wind, mph'));
    cols.append(key);
    for (const k of shown) { const x = el('button'), wd = el('span', f.w ? num(f.w[k]) : ''); x.type = 'button'; x.dataset.k = k;
      if (f.w && f.w[k] !== null && f.f[k] !== null) { const a = el('i', '\u2191'); a.style.transform = 'rotate(' + Math.round(f.f[k] + 180) + 'deg)'; a.setAttribute('aria-hidden', 'true'); wd.append(a); }
      x.append(el('time', clock(at(k))), el('span', f.h[k].toFixed(1)), wd);
      x.setAttribute('aria-label', clock(at(k)) + ', ' + waves(k) + '. ' + wind(k));
      x.addEventListener('click', () => { hour = k; say(); }); cols.append(x); }
    box.append(head, cols);
  };
  const say = () => {
    for (const x of s.querySelectorAll('.co-cols button')) x.setAttribute('aria-pressed', +x.dataset.k === hour);
    $('.co-when').textContent = hour === now ? 'Now, ' + clock(at(hour)) : days[day].d.replace(',', '') + ', ' + clock(at(hour));
    $('.co-figs').innerHTML = figs(hour).map(([n, v, sub]) => '<div><dt>' + n + '</dt><dd>' + v + '</dd><dd class="co-sub">' + sub + '</dd></div>').join('');
    const long = f.s[hour] >= 0.3 && f.q[hour] >= 10, swell = $('[data-swell]'); swell.hidden = !long;
    swell.textContent = long ? 'Long swell ' + f.s[hour].toFixed(1) + ' m, every ' + f.q[hour] + ' seconds.' : '';
    paint(); const x = (hour - days[day].a) / (days[day].b - days[day].a + 1) * 240, m = $('.co-mark'); m.setAttribute('x1', x); m.setAttribute('x2', x);
    slide.value = hour - days[day].a; slide.setAttribute('aria-valuetext', clock(at(hour)) + ', ' + waves(hour) + '. ' + gap(hour) + wind(hour) + stream(hour));
  };
  const draw = () => {
    const { a, b } = days[day], n = b - a + 1, X = t => (t - at(a)) / (3600 * n) * 240;
    const curve = f.tide && f.tide.shape, top = Math.max(1, ...f.h.slice(0, f.hours)), pts = [];
    if (curve) for (let i = a * 2; i <= (b + 1) * 2; i++) pts.push([X(f.start + 1800 * i), 100 - f.tide.shape[i] * .92]);
    else for (let k = a; k <= Math.min(b + 1, f.hours - 1); k++) pts.push([X(at(k)), 100 - f.h[k] / top * 92]);
    const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(''), end = pts[pts.length - 1][0].toFixed(1);
    const sun = f.light[day], mins = h => (h.slice(0, 2) * 60 + +h.slice(3)) / 1440 * 240;
    const night = sun ? '<rect class="co-night" y="0" height="100" x="0" width="' + mins(sun[0]) + '"/><rect class="co-night" y="0" height="100" x="' + mins(sun[1]) + '" width="' + (240 - mins(sun[1])) + '"/>' : '';
    const high = f.high[day];
    $('[data-high]').hidden = high == null; if (high != null) $('[data-high]').textContent = 'Highest waves ' + (day === today ? 'today' : 'tomorrow') + ', 07:00 to 19:00: about ' + high.toFixed(1) + ' m.';
    const turns = f.tide ? f.tide.times.filter(t => t[0] >= at(a) && t[0] < at(b + 1)).map(t => { const x = X(t[0]) / 2.4;
      return '<span class="co-turn' + (x < 12 ? ' first' : x > 88 ? ' last' : '') + '" style="left:' + x.toFixed(1) + '%"><b>' + (t[1] === 'high' ? 'High' : 'Low') + '</b> ' + clock(t[0]) + '</span>'; }).join('') : '';
    const name = curve ? 'Tide at the ' + f.tide.gauge + ' gauge' : 'Wave height' + (f.tide ? ', and high water at the ' + f.tide.gauge + ' gauge' : '');
    $('.co-strip').innerHTML = '<p class="co-name"></p><div class="co-plot"><svg viewBox="0 0 240 100" preserveAspectRatio="none" aria-hidden="true">' + night
      + '<path class="co-fill" d="' + line + 'L' + end + ' 100L0 100Z"/><path class="co-curve" d="' + line + '"/><line class="co-mark" y1="0" y2="100"/></svg>' + turns + '</div>'
      + '<input class="co-slide" type="range" min="0" step="1" aria-label="Hour" max="' + (n - 1) + '"><div class="co-axis" aria-hidden="true">'
      + ['00:00', '06:00', '12:00', '18:00', '24:00'].map(h => '<span>' + h + '</span>').join('') + '</div>';
    $('.co-name').textContent = name;
    slide = $('.co-slide');
    slide.addEventListener('input', () => { hour = Math.max(first, a + +slide.value); say(); });
    // Pointing at an hour reads it and a click or a tap picks it, as the slider does. Hours gone by are neither.
    const plot = $('.co-plot'), under = e => { const r = plot.getBoundingClientRect(), k = a + Math.floor((e.clientX - r.left) / r.width * n); return k < first || k > b ? null : { k, x: r.left + (k - a) / n * r.width, y: r.top }; };
    plot.addEventListener('click', e => { const p = under(e); if (p) { slide.value = p.k - a; slide.dispatchEvent(new Event('input')); } });
    if (window.Marks && Marks.over) Marks.over(plot, e => { const p = under(e); return p && { ...p, words: [clock(at(p.k)), waves(p.k), wind(p.k).replace(/( mph)?\.$/, '')].join('\n') }; }, { tap: false });
    const ks = []; for (let k = Math.max(a, first); k <= b; k++) ks.push(k);
    const row = (t, v) => '<tr><th scope="row">' + t + '</th>' + ks.map(k => '<td>' + v(k) + '</td>').join('') + '</tr>';
    $('.co-hours').innerHTML = '<table><thead><tr><th scope="row">Time</th>' + ks.map(k => '<th scope="col">' + clock(at(k)) + '</th>').join('') + '</tr></thead><tbody>'
      + row('Waves, m', k => f.h[k].toFixed(1)) + row('Gap, seconds', k => num(f.p[k])) + row('Waves from', k => f.d[k] === null ? '\u2013' : point(f.d[k]))
      + (f.w ? row('Wind, mph', k => num(f.w[k])) + row('Gusts, mph', k => num(f.g[k])) + row('Wind from', k => f.f[k] === null ? '\u2013' : point(f.f[k])) : '')
      + (f.c ? row('Stream, mph', k => f.c[k].toFixed(1)) + row('Stream moves', k => f.b[k] === null ? 'hardly' : point(f.b[k])) : '') + '</tbody></table>';
    const near = f.near.filter(w => w[3][day] != null), box = $('.co-near'); box.hidden = !near.length; box.textContent = '';
    if (near.length) { const h = document.createElement('summary'), ul = document.createElement('ul'), p = document.createElement('p');
      h.textContent = 'Nearby beaches'; p.className = 'small'; p.textContent = 'Waves ' + (day === today ? 'today' : 'tomorrow') + ', nearest first. Each is the highest from 07:00 to 19:00 in open water off that beach.';
      for (const w of near) { const li = document.createElement('li'), a = document.createElement('a'), m = document.createElement('span'), v = document.createElement('b');
        a.href = 'water/' + encodeURIComponent(w[1]) + '/'; a.textContent = w[0]; m.textContent = w[2]; v.textContent = w[3][day] < 0.05 ? 'Hardly any' : 'About ' + w[3][day].toFixed(1) + ' m'; li.append(a, m, v); ul.append(li); }
      box.append(h, ul, p); }
    for (const [i, x] of [...$('.co-days').children].entries()) x.setAttribute('aria-pressed', i === day);
    light(); say();
  };
  const today = days.findIndex(d => now <= d.b);
  days.forEach((d, i) => { const x = document.createElement('button'); x.type = 'button'; x.hidden = i < today;
    x.textContent = i === today ? 'Today' : i === today + 1 ? 'Tomorrow' : d.d.replace(',', '');
    x.addEventListener('click', () => { day = i; const p = picks(lit(i)); hour = i === today ? first : p.length ? p[Math.floor(p.length / 2)] : d.a + 12; draw(); }); $('.co-days').append(x); });
  for (const c of ['.co-days', '.co-strip', '.co-all']) $(c).hidden = false;
  // With no daylight left today the page opens on tomorrow: the hour now is in the dark. "Today" still reads it.
  if (day === today && !lit(today).length && lit(today + 1).length) { day = today + 1; const p = picks(lit(day)); hour = p[Math.floor(p.length / 2)]; opened = true; }
  draw();
})();</script>"""
