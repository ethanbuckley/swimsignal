"""The last seven days of each spot gauge's level, for the river level chart on a place's page (preview/river.js;
docs/DESIGN.md, "River level over the last week on a place's page", 19 December 2026).

Where the readings come from. The build already knows every spot's gauge (build_site.attach_river_levels for the EA,
attach_sepa_levels for SEPA). This keeps a rolling store of each gauge's readings in the state folder
(`gauge_levels.json`, a cache: losing it costs one longer request a gauge, never a gap the source does not have) and
asks each source only for what came in since the newest kept reading:

- EA: one request a gauge, `/id/measures/<measure>/readings?since=<newest kept>`. About 60 gauges; a few readings each
  on a usual build, up to seven days (about 670 readings, 200 kB) on the first build or after a lost store.
- SEPA: one request for all of the Scotland trial's gauges together (getTimeseriesValues with every ts_id), from the
  oldest newest-kept reading. Under 1,000 values on a usual build: one of SEPA's 5,000 daily credits.

Nothing is filled in. A reading the source did not give is missing on the chart: `page_series` puts readings on the
gauge's own time step and leaves a slot with no reading as null, and the page draws a gap there. The "usual range"
drawn is the one the River level row already uses: the EA's own typical range for the gauge (the EA publishes how it
is set, 5% and 95% exceedance over its record, but not the years), or for SEPA the 5th to 95th percentile of the
station's daily means over the five years before the station list was last read (fetch_sepa_levels.usual_range).

Nothing here changes a forecast, and nothing can stop a build. The one change to a page's words: where a kept reading
is newer than the spot's latest reading, the spot's reading becomes that one (newest_reading), so the River level row
and the chart's last point always show the same reading from the same build. It runs before the flow words read it.
"""

from __future__ import annotations

import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import median

log = logging.getLogger(__name__)

STORE_NAME = "gauge_levels.json"
AGREE = 3                     # readings in a row that must agree before a jump is taken as the river's (see trusted)
KEEP_DAYS = 8                 # kept in the store; the page shows seven
SHOW_DAYS = 7
EA_LIMIT = 2000               # 15-minute readings: about 20 days, more than a week of backfill
EA_TIMEOUT_S = 20.0           # a week of one gauge's readings took 7 s and 13 s on 19 Dec 2026
WORKERS = 8
DEADLINE_S = 90.0             # all of the EA's requests together; a gauge not asked in time keeps what it has
_SAFE = re.compile(r"[A-Za-z0-9_.-]+")


def gauge_key(rs: dict | None) -> str | None:
    """The store's and the page file's name for a spot's gauge: the EA measure id, or "sepa-<station number>"."""
    if not rs:
        return None
    if rs.get("source") == "SEPA":
        no = str(rs.get("station_no") or "")
        return f"sepa-{no}" if no and _SAFE.fullmatch(no) else None
    m = str(rs.get("measure") or "")
    return m if m and _SAFE.fullmatch(m) else None


def _when(s) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _iso(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_store(path: Path) -> dict:
    """{key: [[epoch seconds, metres], ...]}, oldest first. An unreadable store is an empty one."""
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    out = {}
    for k, rows in (doc.get("gauges") or {}).items() if isinstance(doc, dict) else []:
        if isinstance(rows, list):
            out[k] = [[int(t), float(v)] for t, v in (r for r in rows if isinstance(r, list) and len(r) == 2)]
    return out


def write_store(path: Path, store: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"version": 1, "gauges": store}, separators=(",", ":")))
    tmp.replace(path)


def merge(rows: list, readings: list[tuple[str, float]], now: datetime, keep_days: float = KEEP_DAYS) -> list:
    """Kept rows with new (time, metres) readings added: one row a time (a new value replaces a kept one at the same
    time), oldest first, none older than `keep_days` before `now` and none after it. Kept as
    sent, suspect or not: `trusted` decides what is shown, so a rule changed later can be run on the same readings."""
    by = {int(t): float(v) for t, v in rows}
    for s, v in readings:
        t = _when(s)
        if t is None or v is None:
            continue
        try:
            by[int(t.timestamp())] = float(v)
        except (TypeError, ValueError):
            continue
    lo, hi = (now - timedelta(days=keep_days)).timestamp(), now.timestamp() + 60
    return [[t, by[t]] for t in sorted(by) if lo <= t <= hi]


def _num(x) -> float | None:
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def trusted(rows: list, rs: dict) -> list:
    """The rows that may be shown as the river's level. A suspect one is left out, never corrected or scaled, so the
    chart has a gap there. On 21 December 2026 the EA's feed gave 856.7 m for Bellever, once, among readings near 0.8 m;
    the feed carries no quality flag, and the page gave it as the week's highest. Each gauge is judged by its own
    figures (`rs`, the spot's river_state), with no one limit for all:

    1. Its record. A reading further outside the lowest and highest the EA holds for the gauge than the whole distance
       between those two is suspect, however long it lasts. A record flood is inside that. SEPA gives no record here.
    2. Its neighbours. A reading that jumps from the last trusted one by more than the gauge's usual range (its top
       less its bottom) waits until AGREE readings in a row, each within that distance of the one before, say the same;
       then all of them count. A lone wild value never gets there. A real rise that fast shows AGREE readings late."""
    lo, hi = _num(rs.get("typical_low_m")), _num(rs.get("typical_high_m"))
    ends = [x for x in (_num(rs.get("record_low_m")), _num(rs.get("record_high_m"))) if x is not None]
    if len(ends) == 2:
        a, b = min(ends + [x for x in (lo, hi) if x is not None]), max(ends + [x for x in (lo, hi) if x is not None])
        rows = [r for r in rows if a - (b - a) <= r[1] <= b + (b - a)]
    if lo is None or hi is None or hi <= lo or not rows:
        return rows
    width, out, wait = hi - lo, [], []
    # The first reading has none before it: it is set against the usual range and the middle of the first few.
    last = median([v for _, v in rows[:2 * AGREE - 1]])
    for row in rows:
        if abs(row[1] - last) <= width:
            wait = []
        else:
            wait = [*wait, row] if wait and abs(row[1] - wait[-1][1]) <= width else [row]
            if len(wait) < AGREE:
                continue
        out += wait or [row]
        last, wait = row[1], []
    return out


def screen(results: list[dict], store: dict | Path, now: datetime | None = None) -> int:
    """Check each spot's latest reading against its gauge's kept ones (trusted). A suspect one gives way to the newest
    trusted reading while that is current, and otherwise the spot has no river level: nothing is shown as measured that
    was not believed. Returns how many readings were held back."""
    now = now or datetime.now(UTC)
    store = store if isinstance(store, dict) else read_store(store)
    held = 0
    for r in results:
        rs = r.get("river_state")
        t, v = _when((rs or {}).get("observed_at")), _num((rs or {}).get("level_m"))
        if t is None or v is None or rs.get("stale"):
            continue
        at = int(t.timestamp())
        rows = [x for x in store.get(gauge_key(rs), []) if x[0] < at]
        good = trusted([*rows, [at, v]], rs)
        if good and good[-1][0] == at:
            continue
        held += 1
        log.warning("river level at %s: %s m at %s is suspect and not shown", rs.get("station"), v, rs.get("observed_at"))
        if not (good and _show(rs, good[-1], now)):
            r["river_state"] = None
    return held


def since(rows: list, now: datetime, keep_days: float = KEEP_DAYS) -> datetime:
    """Where to ask from: just after the newest kept reading, or `keep_days` back when nothing recent is kept."""
    floor = now - timedelta(days=keep_days)
    if not rows:
        return floor
    newest = datetime.fromtimestamp(rows[-1][0], UTC) + timedelta(seconds=1)
    return max(newest, floor)


def step_minutes(rows: list) -> int:
    """The gauge's own time step, from the median gap between its readings, in whole minutes (5 at least)."""
    gaps = [b[0] - a[0] for a, b in zip(rows, rows[1:], strict=False) if b[0] > a[0]]
    if not gaps:
        return 15
    return max(5, int(round(median(gaps) / 60 / 5)) * 5)


def page_series(rows: list, now: datetime, days: float = SHOW_DAYS) -> dict | None:
    """The page's compact series: readings in whole millimetres on the gauge's own time step, from the first slot at
    or after `days` before `now`. A slot with no reading is null, never a value between its neighbours. A reading
    is put in the slot nearest its time (EA and SEPA readings fall on the quarter hour, so this moves almost none);
    with two in one slot the later wins. None with fewer than two readings in the window."""
    lo = (now - timedelta(days=days)).timestamp()
    pts = [(t, v) for t, v in rows if lo <= t <= now.timestamp() + 60]
    if len(pts) < 2:
        return None
    step = step_minutes(pts) * 60
    t0 = pts[0][0]
    n = int(round((pts[-1][0] - t0) / step)) + 1
    v: list[int | None] = [None] * n
    for t, x in pts:
        v[min(n - 1, int(round((t - t0) / step)))] = int(round(x * 1000))
    return {"t0": _iso(datetime.fromtimestamp(t0, UTC)), "step_min": step // 60, "mm": v}


def page_doc(rs: dict, rows: list, now: datetime, sepa_years: tuple[int, int] | None = None) -> dict | None:
    """One gauge's file for the page: where it is, the series and the usual range the River level row uses, with
    where that range comes from. None with too few readings to draw."""
    ser = page_series(rows, now)
    if ser is None:
        return None
    sepa = rs.get("source") == "SEPA"
    lo, hi = rs.get("typical_low_m"), rs.get("typical_high_m")
    rng = None
    if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and hi > lo:
        rng = {"low_m": lo, "high_m": hi,
               # Read after "the usual range ": "according to the Environment Agency", or SEPA's with its years.
               "from": ("from SEPA daily means" + (f", {sepa_years[0]} to {sepa_years[1]}" if sepa_years else ", last five years"))
               if sepa else "according to the Environment Agency"}
    return {"station": rs.get("station"), "river": rs.get("river"), "source": "SEPA" if sepa else "EA",
            "updated": _iso(now), **ser, "range": rng}


def fetch_ea(measure: str, start: datetime, get=None, timeout: float = EA_TIMEOUT_S) -> list[tuple[str, float]]:
    """A gauge's EA readings since `start`, as (time, metres). Raises on a failed request."""
    if get is None:
        import httpx

        from dipcast import config

        def get(url, params):
            r = httpx.get(url, params=params, headers=config.EA_HEADERS, timeout=timeout)
            r.raise_for_status()
            return r.json()
        base = config.EA_FLOOD_MONITORING
    else:
        base = "https://environment.data.gov.uk/flood-monitoring"
    doc = get(f"{base}/id/measures/{measure}/readings", {"_sorted": "", "_limit": EA_LIMIT, "since": _iso(start)})
    out = []
    for it in (doc or {}).get("items", []):
        try:
            out.append((str(it["dateTime"]), float(it["value"])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _sepa():
    """scripts/fetch_sepa_levels.py, which holds SEPA's request words, as build_site.attach_sepa_levels loads it."""
    import sys
    here = str(Path(__file__).resolve().parents[2] / "scripts")
    if here not in sys.path:
        sys.path.append(here)
    import fetch_sepa_levels
    return fetch_sepa_levels


def sepa_values_url(ts_ids: list[str], start: datetime, now: datetime) -> str:
    """Every listed series' 15-minute levels from `start` to now, in one request."""
    return _sepa().url("getTimeseriesValues", ts_id=",".join(ts_ids), returnfields="Timestamp,Value",
                       **{"from": _iso(start), "to": _iso(now + timedelta(hours=1))})


def update(results: list[dict], store_path: Path, out_dir: Path | None, now: datetime | None = None,
           ea_get=None, sepa_get=None, sepa_picks: Path | None = None, clock=time.monotonic) -> dict:
    """Bring each spot gauge's kept readings up to date, write one page file a gauge under `out_dir` (None: none
    written) and set `river_state.history` to that file's address under data/. Returns counts for the build health.
    A gauge whose request fails keeps what it had; nothing raises."""
    now = now or datetime.now(UTC)
    store = read_store(store_path)
    gauges: dict[str, dict] = {}
    for r in results:
        rs = r.get("river_state")
        k = gauge_key(rs)
        if k and not rs.get("stale"):
            gauges.setdefault(k, rs)
    counts = {"gauges": len(gauges), "requests": 0, "failed": 0, "files": 0, "readings_added": 0}
    ea = [k for k, rs in gauges.items() if rs.get("source") != "SEPA" and not rs.get("kept")]   # kept: the EA is not answering
    sepa = [k for k, rs in gauges.items() if rs.get("source") == "SEPA"]
    start = clock()

    def one(k: str):
        if clock() - start > DEADLINE_S:
            return k, None
        try:
            return k, fetch_ea(k, since(store.get(k, []), now), get=ea_get)
        except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
            log.info("level history for %s: %s", k, e)
            return k, None

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for k, got in pool.map(one, ea):
            counts["requests"] += 1
            if got is None:
                counts["failed"] += 1
                continue
            before = len(store.get(k, []))
            store[k] = merge(store.get(k, []), got, now)
            counts["readings_added"] += max(0, len(store[k]) - before)
    sepa_years = None
    if sepa:
        try:
            kept = json.loads(sepa_picks.read_text()) if sepa_picks else {}
        except (OSError, ValueError):
            kept = {}
        stations = kept.get("stations") or {}
        if isinstance(kept.get("at"), (int, float)):
            y = datetime.fromtimestamp(kept["at"], UTC).year
            sepa_years = (y - 5, y)
        ts = {k: (stations.get(gauges[k].get("station_no")) or {}).get("recent") for k in sepa}
        ts = {k: str(v) for k, v in ts.items() if v}
        if ts:
            first = min(since(store.get(k, []), now) for k in ts)
            counts["requests"] += 1
            try:
                sl = _sepa()
                doc = (sepa_get or (lambda u: sl.fetch(u, pause=0, timeout=30.0)))(sepa_values_url(sorted(set(ts.values())), first, now))
                by_ts = sl.values_by_ts(doc)
                for k, tid in ts.items():
                    before = len(store.get(k, []))
                    store[k] = merge(store.get(k, []), by_ts.get(tid, []), now)
                    counts["readings_added"] += max(0, len(store[k]) - before)
            except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
                counts["failed"] += 1
                log.info("level history from SEPA: %s", e)
    # Drop every row past the window, and a gauge once none of its rows is left. A gauge no spot reads this build is
    # kept until then: a failed latest-levels lookup (19 Dec 2026, the EA's bulk answer cut short) leaves every EA spot
    # without a gauge for one build, and must not cost the next build a week of readings.
    store = {k: kept for k, rows in store.items() if (kept := merge(rows, [], now))}
    try:
        write_store(store_path, store)
    except OSError as e:
        log.warning("level history not kept for the next build: %s", e)
    good = {k: trusted(store.get(k, []), rs) for k, rs in gauges.items()}
    counts["suspect"] = {k: n for k, rs in gauges.items() if (n := len(store.get(k, [])) - len(good[k]))}
    if counts["suspect"]:
        log.warning("river level readings left out as suspect: %s", counts["suspect"])
    counts["latest_held"] = screen(results, store, now)
    files = {}
    for k, rs in gauges.items():
        doc = page_doc(rs, good[k], now, sepa_years if rs.get("source") == "SEPA" else None)
        if doc is None:
            continue
        files[k] = doc
        if out_dir is not None:
            try:
                out_dir.mkdir(parents=True, exist_ok=True)
                (out_dir / f"{k}.json").write_text(json.dumps(doc, separators=(",", ":")))
            except OSError as e:
                log.warning("level history file for %s: %s", k, e)
                files.pop(k)
                continue
    counts["files"] = len(files)
    counts["reading_moved_on"] = 0
    for r in results:
        rs = r.get("river_state")
        k = gauge_key(rs)
        if k in files and not rs.get("stale"):
            rs["history"] = f"levels/{k}.json"
            counts["reading_moved_on"] += newest_reading(rs, good[k], now)
    return counts


def newest_reading(rs: dict, rows: list, now: datetime) -> bool:
    """Make the spot's reading the newest one kept, when that is newer than the one the latest lookup gave (the EA's
    and SEPA's "latest" can trail a gauge's own readings by a step or two, and the history is asked for after it). The
    page's River level row and the chart's last point then show the same reading. The level, index, label, age and
    staleness are worked out again by the rule the lookup used (flows.reading_fields); the rest of the row (station,
    range, rise, links) is kept. Returns whether it moved."""
    t = _when(rs.get("observed_at"))
    if not rows or t is None or rows[-1][0] <= t.timestamp():
        return False
    return _show(rs, rows[-1], now)


def _show(rs: dict, row: list, now: datetime) -> bool:
    """Make `row` the spot's reading, unless it is too old to be the level now. Returns whether it was."""
    from dipcast.ingest import flows
    at = _iso(datetime.fromtimestamp(row[0], UTC))
    st = flows.RiverState(station=rs.get("station"), river=rs.get("river"), lat=0.0, lon=0.0, level_m=row[1],
                          typical_low=rs.get("typical_low_m"), typical_high=rs.get("typical_high_m"), observed_at=at)
    fresh = flows.reading_fields(st, now)
    if fresh["stale"]:
        return False
    rs.update({f: fresh[f] for f in ("level_m", "index", "label", "observed_at", "age_hours", "stale")})
    return True
