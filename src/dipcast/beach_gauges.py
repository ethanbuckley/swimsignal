"""Rain measured now at the Environment Agency rain gauges nearest an English beach, on its water page
(docs/AMBITION-APP-2026-12.md, step 15; docs/BEACH-GAUGES-2026-12.md). An observation, not a forecast: it sets no
level, no colour and no verdict, and a gauge with no reading is said to have none, never to have had no rain.

Which gauges: data/processed/beach_rain_gauges.v1.json (scripts/beach_rain_gauges.py), the nearest two with a
15-minute rainfall measure within 10 km of each English bathing water: 414 of 464 beaches, 206 gauges.

The requests (sized in docs/BEACH-GAUGES-2026-12.md, measured 14 Dec 2026). Asked one gauge at a time, the API took 4
to 60 seconds a request and a third timed out, so 206 requests cannot fit a build. Instead the build reads the whole
network's rainfall readings, PAGE rows a page (3.5 MB). Two ways (load):
- a top-up, most builds: today's readings newest first (`_sorted`), back to OVERLAP_H before the newest reading the
  cache holds, at most MAX_PAGES. A page is about 2.75 hours of the 1,045 gauges, so a build three hours after the last
  needs two or three. Sorting is the slow part: the same page took 13 s, 80 s and over 120 s that evening.
- a fill, when the cache does not reach COLD_H hours back without a gap: every unsorted page of today and yesterday
  (about 20; unsorted pages took 3 to 15 s), once.
The fetch runs in a thread from the start of the build (start), within BUDGET_S, and the water pages take whatever it
holds when they are written (collect, at most COLLECT_S more), the cache's readings if it is still running. Only the
table's gauges are kept, in one cache file that persists with the state. DIPCAST_BEACH_GAUGES=off asks nothing and
shows nothing.

What a total needs: readings for at least COVER of the window's 15-minute slots, and a latest reading no older than
STALE_H at the build. The page says when the gauge last read, and the reader's browser takes the tile away SHOW_H
after that, since a page can wait for its next build.
"""

from __future__ import annotations

import json
import logging
import math
import os
import threading
import time
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from dipcast import config

log = logging.getLogger(__name__)

FILE = config.PROCESSED / "beach_rain_gauges.v1.json"
SCHEMA = "swimsignal.beach-rain-gauges"
ENV = "DIPCAST_BEACH_GAUGES"
UK = ZoneInfo("Europe/London")
SLOT = timedelta(minutes=15)
WINDOWS_H = (3, 24)          # the face's two totals
KEEP_H = 96                  # held in the cache: the beach rain word's 72 hours to 06:00, read as late as 23:59
COLD_H = 27                  # asked for on a gauge the cache does not hold
COVER = 0.9                  # C1G's own rule for a covered window (data/research/coastal/c1f_gauge_frozen.v1.json)
STALE_H = 3.0
SHOW_H = 6.0
MAX_MM = 50.0                # a 15-minute total above this is not read as rain
PAGE = 10_000                # the API's most rows a request
MAX_PAGES = 5                # a top-up: newest first
MAX_FILL_PAGES = 24          # a fill: every unsorted page of today and yesterday, about 20
OVERLAP_H = 3.0              # a gauge's late batch of readings is still caught
BUDGET_S = 600.0             # the thread's own limit: the build takes about 14 minutes
COLLECT_S = 30.0             # the longest the water pages wait for it
TIMEOUT_S = 150.0
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
CREDIT = ('Rain gauge readings: this uses Environment Agency rainfall data from the real-time data API (Beta), '
          f'<a href="{OGL}">Open Government Licence v3.0</a>. Gauge names from the Environment Agency\'s Hydrology API.')

_readings: dict[str, dict[datetime, float]] = {}
_by_measure: dict[str, dict[datetime, float]] = {}


def held(measure: str) -> dict[datetime, float]:
    """The readings held for one measure id, {} when none."""
    return _by_measure.get(measure, {})


@lru_cache(maxsize=1)
def off() -> bool:
    """DIPCAST_BEACH_GAUGES=off: no fetch and no tile."""
    return os.environ.get(ENV, "").lower() == "off"


def table() -> dict:
    """The gauge file, or {} when missing or of another schema."""
    try:
        doc = json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}
    return doc if doc.get("schema") == SCHEMA and str(doc.get("version", "")).startswith("1.") else {}


def near(site_id: str) -> list[dict]:
    """[{"ref", "name", "lat", "lon", "measure", "km"}] for the beach's gauges, nearest first; [] for none."""
    t = table()
    return [{"ref": ref, "km": k, **t["gauges"][ref]} for ref, k in (t.get("beaches") or {}).get(site_id, [])
            if ref in t.get("gauges", {})]


def _cache_file() -> Path:
    return config.CACHE / "beach_gauges" / "readings.json"


def parse(items: list[dict], keep: set[str] | None = None) -> dict[str, dict[datetime, float]]:
    """{measure id: {slot end (UTC): mm}} from a readings response, for the measures in keep (all when None). A value
    that is not a number, negative or over MAX_MM is left out, so it counts as a missing slot, not as dry."""
    out: dict[str, dict[datetime, float]] = {}
    for x in items:
        m = str(x.get("measure") or "").rsplit("/", 1)[-1]
        if keep is not None and m not in keep:
            continue
        try:
            t = datetime.fromisoformat(str(x["dateTime"]).replace("Z", "+00:00")).astimezone(UTC)
            v = float(x["value"])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isfinite(v) and 0 <= v <= MAX_MM:
            out.setdefault(m, {})[t] = v
    return out


def oldest(items: list[dict]) -> datetime | None:
    ts = []
    for x in items:
        try:
            ts.append(datetime.fromisoformat(str(x["dateTime"]).replace("Z", "+00:00")).astimezone(UTC))
        except (KeyError, TypeError, ValueError):
            continue
    return min(ts, default=None)


def read_cache() -> dict[str, dict[datetime, float]]:
    try:
        raw = json.loads(_cache_file().read_text())
        return {m: {datetime.fromisoformat(t): float(v) for t, v in rows.items()} for m, rows in raw["readings"].items()}
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return {}


def read_since() -> datetime | None:
    """The time from which the cache holds every page without a gap, or None."""
    try:
        return datetime.fromisoformat(json.loads(_cache_file().read_text())["since"])
    except (OSError, ValueError, TypeError, KeyError):
        return None


def write_cache(held: dict[str, dict[datetime, float]], since: datetime | None = None) -> None:
    f = _cache_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps({"since": since.isoformat() if since else None,
                               "readings": {m: {t.isoformat(): v for t, v in sorted(rows.items())}
                                            for m, rows in sorted(held.items())}}, separators=(",", ":")))
    tmp.replace(f)   # a build that ends mid-write keeps the last whole file


def _get(params: dict) -> list[dict]:
    import httpx
    r = httpx.get(f"{config.EA_FLOOD_MONITORING}/data/readings",
                  params={"parameter": "rainfall", "_limit": PAGE, **params},   # `_sorted` only where the caller asks
                  headers=config.EA_HEADERS, timeout=TIMEOUT_S)
    r.raise_for_status()
    return r.json().get("items") or []


def ask(fetch, params: dict) -> list[dict]:
    """One page, asked again once if the first try fails: the API drops the odd request (14 Dec 2026)."""
    try:
        return fetch(params)
    except Exception as e:  # noqa: BLE001
        log.info("beach gauge page %s failed once (%s); asking again", params, e)
        return fetch(params)


def by_ref(held_by_measure: dict[str, dict[datetime, float]]) -> dict[str, dict[datetime, float]]:
    """The readings keyed by gauge reference, every table gauge present (empty when none is held)."""
    gauges = table().get("gauges") or {}
    return {ref: held_by_measure.get(g["measure"], {}) for ref, g in gauges.items()}


def load(now: datetime | None = None, fetch=None, budget_s: float = BUDGET_S, source: str | None = None) -> dict:
    """Fill or top up the cache from the network's readings, keep the table's gauges and KEEP_H hours, and hold them
    for summary(). Never raises. Returns the build's health entry.

    Fill, when the cache does not reach COLD_H hours back without a gap (the first build, a lost cache, or builds
    missed for longer than MAX_PAGES can reach): every unsorted page of today and of the days back to COLD_H, up to
    MAX_FILL_PAGES. Unsorted pages were the fast ones (3 to 15 s). Top-up, otherwise: newest-first pages back to
    OVERLAP_H before the newest reading held, up to MAX_PAGES."""
    global _readings
    source = os.environ.get(ENV, "") if source is None else source
    if source.lower() == "off":
        _readings = {}
        return {"state": "off", "gauges": 0}
    gauges = table().get("gauges") or {}
    if not gauges:
        _readings = {}
        return {"state": "no table", "gauges": 0}
    now, fetch = now or datetime.now(UTC), fetch or _get
    from dipcast import beach_rain_word   # imported here: it imports this module
    from dipcast import place_gauges   # the places' own gauges (place_gauges.py), from the same pages: no request
    keep = {g["measure"] for g in gauges.values()} | beach_rain_word.measures() | place_gauges.measures()
    cut, need = now - timedelta(hours=KEEP_H), now - timedelta(hours=COLD_H)
    held = {m: {t: v for t, v in rows.items() if t > cut} for m, rows in read_cache().items() if m in keep}
    since = read_since()
    newest = max((t for rows in held.values() for t in rows), default=None)
    fill = since is None or since > need or newest is None or newest < now - timedelta(hours=MAX_PAGES * 2.5)
    t0, pages, rows_kept, state = time.monotonic(), 0, 0, "shown"

    def take(items: list[dict]) -> None:
        nonlocal rows_kept
        for m, rows in parse(items, keep).items():
            held.setdefault(m, {}).update({t: v for t, v in rows.items() if t > cut})
            rows_kept += len(rows)

    try:
        if fill:
            days = [now.date() - timedelta(days=i) for i in range((now.date() - need.date()).days + 1)]
            done = True
            for day in days:
                offset = 0
                while True:
                    if pages >= MAX_FILL_PAGES or time.monotonic() - t0 > budget_s:
                        done = False
                        break
                    base = {"today": ""} if day == now.date() else {"date": day.isoformat()}
                    items = ask(fetch, base | ({"_offset": offset} if offset else {}))
                    pages += 1
                    take(items)
                    if len(items) < PAGE:
                        break
                    offset += PAGE
                if not done:
                    break
            if done:
                since = datetime(need.year, need.month, need.day, tzinfo=UTC)
            else:
                state = "partial"
        else:
            stop = newest - timedelta(hours=OVERLAP_H)
            reached = False
            for day in (now.date(), now.date() - timedelta(days=1)):
                if day < now.date() and stop.date() >= now.date():
                    break
                offset = 0
                while pages < MAX_PAGES and time.monotonic() - t0 < budget_s:
                    base = {"today": "", "_sorted": ""} if day == now.date() else {"date": day.isoformat(), "_sorted": ""}
                    items = ask(fetch, base | ({"_offset": offset} if offset else {}))
                    pages += 1
                    take(items)
                    low = oldest(items)
                    if low is not None and low <= stop:
                        reached = True
                        break
                    if len(items) < PAGE:
                        break
                    offset += PAGE
                if reached or pages >= MAX_PAGES or time.monotonic() - t0 >= budget_s:
                    break
            if not reached:
                state = "partial"
                low = min((t for rows in held.values() for t in rows if t > newest), default=None)
                since = low   # a gap behind the rows just read: the next build fills
    except Exception as e:  # noqa: BLE001 - a feed that is down leaves the cache's readings, never a failed build
        log.warning("beach gauge readings not fetched: %s", e)
        state = "partial" if pages else "unavailable"
    try:
        write_cache(held, since)
    except OSError as e:
        log.warning("beach gauge cache not written: %s", e)
    _readings = by_ref(held)
    _by_measure.clear()
    _by_measure.update(held)
    fresh = sum(1 for ref in gauges if (s := summary(ref, now)) and s["state"] == "ok")
    if not fresh:
        state = "unavailable"
    return {"state": state, "mode": "fill" if fill else "top-up", "gauges": len(gauges), "pages": pages,
            "rows_kept": rows_kept, "fresh": fresh, "seconds": round(time.monotonic() - t0, 1)}


_thread: threading.Thread | None = None
_health: dict = {}


def start(now: datetime | None = None, fetch=None, source: str | None = None) -> None:
    """Begin load() in a thread, once a build. Until it ends, the cache's readings are held, so collect() always has
    something to give when the cache is warm."""
    global _thread, _readings, _health
    if _thread is not None:
        return
    source = os.environ.get(ENV, "") if source is None else source
    if source.lower() != "off" and table():
        cut = (now or datetime.now(UTC)) - timedelta(hours=KEEP_H)
        cached = {m: {t: v for t, v in rows.items() if t > cut} for m, rows in read_cache().items()}
        _readings = by_ref(cached)
        _by_measure.clear()
        _by_measure.update(cached)
    _health = {"state": "running"}

    def run() -> None:
        global _health
        _health = load(now, fetch, source=source)
    _thread = threading.Thread(target=run, name="beach-gauges", daemon=True)
    _thread.start()


def collect(wait_s: float = COLLECT_S) -> dict:
    """Wait at most wait_s for the thread start() began (starting it now if none was), then return its health entry.
    A thread still running leaves the cache's readings in use, and says so."""
    if _thread is None:
        start()
    _thread.join(wait_s)
    return dict(_health) if not _thread.is_alive() else {"state": "late, cache used", "gauges": len(_readings)}


def reset() -> None:
    """Forget the thread (tests)."""
    global _thread, _health
    _thread, _health = None, {}


def use(readings: dict[str, dict[datetime, float]] | None) -> None:
    """Set the readings directly (tests)."""
    global _readings
    _readings = readings or {}
    _by_measure.clear()
    _by_measure.update({g["measure"]: _readings[ref] for ref, g in (table().get("gauges") or {}).items() if ref in _readings})


def total(held: dict[datetime, float], end: datetime, hours: float) -> float | None:
    """The rain in the `hours` before `end` (slots ending after end - hours, up to end), or None when fewer than
    COVER of its slots have a reading."""
    start = end - timedelta(hours=hours)
    got = [v for t, v in held.items() if start < t <= end]
    return round(sum(got), 1) if len(got) >= COVER * hours * 4 else None


def summary(ref: str, now: datetime) -> dict | None:
    """{"state": "ok" | "no recent reading" | "no reading", "latest", "mm": {3: x, 24: y}} for one gauge, or None
    when the gauge is not held. mm values are None where the window is not covered."""
    if ref not in _readings:
        return None
    held = _readings[ref]
    if not held:
        return {"state": "no reading", "latest": None, "mm": {}}
    latest = max(held)
    if (now - latest).total_seconds() > STALE_H * 3600:
        return {"state": "no recent reading", "latest": latest, "mm": {}}
    return {"state": "ok", "latest": latest, "mm": {h: total(held, latest, h) for h in WINDOWS_H}}


def pick(site_id: str, now: datetime | None = None) -> list[dict]:
    """The beach's gauges with their summaries, nearest first; [] when the beach has none in the table or nothing
    was loaded (the feed off or down: no tile at all)."""
    if not _readings:
        return []
    now = now or datetime.now(UTC)
    return [{**g, "summary": summary(g["ref"], now)} for g in near(site_id) if g["ref"] in _readings]


def said_name(g: dict) -> str:
    """"the Hartlepool gauge", or "an Environment Agency gauge" when the gauge has no name."""
    return f"the {g['name']} gauge" if g.get("name") else "an Environment Agency gauge"


def when(t: datetime) -> str:
    """"20:45 on Mon 14 Dec", in UK time."""
    u = t.astimezone(UK)
    return f"{u:%H:%M} on {u:%a} {u.day} {u:%b}"


def mm(x: float) -> str:
    return f"{x:g}" if x >= 1 or x == 0 else f"{x:.1f}"
