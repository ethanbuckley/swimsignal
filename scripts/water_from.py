"""The storm behind "Where your water comes from" (docs/WATER-FROM-2026-12.md), and how a place gets a newer one.

A place's committed file (data/research/water_from/<id>.v1.json) holds what stays put: the land that drains to it,
its rivers, its gauges and its storm overflows. A storm is what was recorded over three days: readings at those gauges
and what the water companies' feeds said of those overflows. make_water_from.py writes the first storm by hand. After
that the build looks once a day at each place's own river gauge, and after a big rise records the new storm into the
build's state (state/water_from/). Measured and reported readings only: nothing is modelled.
"""

from __future__ import annotations

import json
import logging
import tempfile
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd
from upstream_history import build as ub
from upstream_history import rules

from dipcast import replay

log = logging.getLogger("water_from")
HOURS = 72
LOOK_BACK = timedelta(days=14)   # the flood-monitoring service keeps about four weeks of readings
SETTLE = timedelta(hours=3)      # after a window ends, before it is recorded: late readings arrive
ROSE = 0.5                       # a big rise climbs this share of the gauge's usual range, and ends above its top
MOST = 5                         # new storms in one build, about 12 requests each
SECONDS = 90                     # no new place is started after this long in one build
TIME = "%Y-%m-%dT%H:%MZ"


def find_rise(vals: dict[datetime, float], low: float | None, high: float | None, after: datetime | None,
              now: datetime) -> datetime | None:
    """Where the three days of a storm should start, or None. A storm is a peak above the top of the gauge's usual range
    (`high`), the highest reading for 12 hours each side, later than the last storm recorded (`after`), that climbed at
    least half the usual range. The window is the peak's day and the two before it, and it must be over."""
    if low is None or high is None:
        return None
    half = timedelta(hours=12)
    for t, v in sorted(vals.items(), key=lambda x: (-x[1], x[0])):
        if v <= high:
            return None
        if after is not None and t <= after:
            continue
        if any(u > v for s, u in vals.items() if abs(s - t) <= half):
            continue   # still rising or falling from a higher reading: not a peak
        start = datetime(t.year, t.month, t.day, tzinfo=UTC) - timedelta(days=2)
        if now < start + timedelta(hours=HOURS) + SETTLE:
            return None   # wait for the window to end
        before = [u for s, u in vals.items() if start <= s <= t]
        if v - min(before) >= ROSE * (high - low):
            return start
    return None


def record(doc: dict, src: ub.Source, state: Path, start: datetime, hours: int = HOURS) -> dict | None:
    """One storm at one place, or None where the place's own gauge sent too little to tell it."""
    end = start + timedelta(hours=hours)
    stations = doc["stations"]

    def hourly(vals):   # 15-minute readings to one value an hour (the reading on the hour), None where missing
        return [None if (v := vals.get(start + timedelta(hours=h))) is None else round(v, 3) for h in range(hours + 1)]

    gauges = []
    for s in stations["levels"]:
        ser = hourly(ub.first_reporting(src, s, start, end))
        if sum(v is not None for v in ser) < hours * 0.8:
            continue
        gauges.append({**{k: s[k] for k in ("id", "name", "river", "xy", "low", "high")},
                       "m": ser, "own": s["id"] == stations["own"]})
    if not any(g["own"] for g in gauges):
        return None
    raw = {s["id"]: {t: v for t, v in ub.readings(src, s["measure"], start, end).items() if start < t <= end}
           for s in stations["rain"]}
    low = rules.reads_low(raw)
    rain = []
    for s in stations["rain"]:
        mm = rules.rain_hours(raw[s["id"]], start, hours)
        if s["id"] in low or sum(v is not None for v in mm) < hours * 0.95:
            continue
        rain.append({"id": s["id"], "xy": s["xy"], "mm": mm, "total": round(sum(v or 0 for v in mm), 1)})
    return {"from": ub.iso(start), "hours": hours, "gauges": gauges, "rain": rain,
            "overflows": spills(doc["overflows"], state, start, hours)}


def spills(overflows: list[dict], state: Path, start: datetime, hours: int) -> dict[str, dict]:
    """What each overflow's feed said in the window, from the build's own poll history."""
    end = start + timedelta(hours=hours)
    ids = {o["id"] for o in overflows}
    by = replay.group_history(replay.load_history(state / "live_history.parquet"), ids)
    latest = pd.read_parquet(state / "live_latest.parquet")
    now_rows = {str(r["site_id"]): r for r in latest[latest["site_id"].isin(ids)].to_dict("records")}
    poll = replay.load_poll_log(state / "poll_log.parquet")
    polled = pd.to_datetime(poll["fetched_at"], utc=True).max()
    out = {}
    for o in overflows:
        ok = (poll.company == o["company"]) & (poll.n_rows > 0)
        times = sorted(t.to_pydatetime() for t in pd.to_datetime(poll[ok]["fetched_at"], utc=True))
        gaps = rules.poll_gaps(times, start - timedelta(days=3), polled.to_pydatetime())
        cur = now_rows.get(o["id"], {"site_id": o["id"]})
        h = by.get(o["id"], [])
        said = [rules.spill_span(s, start, end, polled.to_pydatetime())
                for s in replay.spill_intervals(h, cur, pd.Timestamp(polled), gaps)]
        off = [[max(0, rules.minutes(s["from"], start)), min(hours * 60, rules.minutes(s["to"] or polled, start))]
               for s in replay.offline_spans(h, cur, pd.Timestamp(polled))
               if s["from"] < end and (s["to"] or polled) > start]
        out[o["id"]] = {"spills": [s for s in said if s], "offline": off, "feed": bool(o.get("has_live") and h)}
    return out


def with_storm(doc: dict, storm: dict) -> dict:
    """The file the page reads: the place with one storm on it."""
    said = storm["overflows"]
    none = {"spills": [], "offline": [], "feed": False}
    return {**{k: v for k, v in doc.items() if k != "stations"},
            "storm": {k: storm[k] for k in ("from", "hours", "gauges", "rain")},
            "overflows": [{**o, **said.get(o["id"], none)} for o in doc["overflows"]]}


def newest(doc: dict, state: Path) -> dict | None:
    """The newer of the committed storm and the one the build recorded, or None where there is neither."""
    kept = doc.get("storm") and {**doc["storm"], "overflows": {o["id"]: o for o in doc["overflows"] if "spills" in o}}
    f = state / "water_from" / f"{doc['place']['id']}.json"
    try:
        made = json.loads(f.read_text())
    except (OSError, ValueError):
        return kept
    return made if not kept or made["from"] > kept["from"] else kept


def refresh(docs: list[dict], state: Path, now: datetime | None = None, src: ub.Source | None = None,
            most: int = MOST) -> int:
    """Looks at each place's own gauge, once a day, and records a storm after a big rise. Returns how many were recorded.
    A place that fails is left as it was and tried again tomorrow."""
    now = now or datetime.now(UTC)
    folder = state / "water_from"
    folder.mkdir(parents=True, exist_ok=True)
    seen_file = folder / "checked.json"
    try:
        seen = json.loads(seen_file.read_text())
    except (OSError, ValueError):
        seen = {}
    today = date.isoformat(now.date())
    made, began = 0, time.monotonic()
    with tempfile.TemporaryDirectory() as cache:   # never kept: a kept answer would hide the readings that came later
        if src is None:
            src = ub.Source(Path(cache))
            src.http.timeout = 45
        for doc in docs:
            pid = doc["place"]["id"]
            if made >= most or time.monotonic() - began > SECONDS:
                break
            if seen.get(pid) == today:
                continue
            seen[pid] = today
            try:
                own = next(s for s in doc["stations"]["levels"] if s["id"] == doc["stations"]["own"])
                have = newest(doc, state)
                after = have and datetime.fromisoformat(have["from"].replace("Z", "+00:00")) + timedelta(hours=have["hours"])
                since = max(now - LOOK_BACK, after - timedelta(hours=12)) if after else now - LOOK_BACK
                start = find_rise(ub.first_reporting(src, own, since, now), own["low"], own["high"], after, now)
                if start and (storm := record(doc, src, state, start)):
                    (folder / f"{pid}.json").write_text(json.dumps(storm, separators=(",", ":")))
                    made += 1
            except Exception as e:   # the page keeps its last storm; the site's build never stops for this
                log.warning("water_from: %s not refreshed: %r", pid, e)
    seen_file.write_text(json.dumps(seen))
    return made
