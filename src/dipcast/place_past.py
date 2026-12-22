"""How today compares: a place's level, its last 30 days of rain and its water temperature, each against the same
gauge's own past (docs/HOW-TODAY-COMPARES-2026-12.md; preview/howtoday.js draws it).

Two sources. data/processed/place_past.v1.json.gz (scripts/make_place_past.py) holds one value a day for each gauge from
2006. The days since it was made are asked for from the Hydrology API at most once every ASK_H hours, for all gauges
together in a few requests, and kept in the build's cache. Losing that cache costs one longer round of requests.

The rules, all decided before this module (docs/DESIGN.md, "The water temperature against the same weeks in past years"
and "The lake level against the same weeks in past years"; docs/UPSTREAM-HISTORY-2026-12.md):

- "the same weeks" are SEASON_DAYS days either side of today's date. A year counts with MIN_DAYS of them, and there is
  no comparison under MIN_YEARS years. The year being compared is never in its own baseline;
- below the 10th percentile is "low", above the 90th "high", else "middle";
- 30 days of rain may miss RAIN_MISSING days, no more, in this year or a past one: a missing day is not a dry one;
- a month in the calendar needs LEVEL_MONTH_DAYS or TEMP_MONTH_DAYS days, and the month still running has no total;
- a temperature keeps the frozen baseline of water_temp_usual.v1.json, and a lake level that of lake_level_usual.v1.json,
  so this never gives another word than those files do.

It compares measurements with measurements. It is not a forecast, and it says nothing about whether the water is clean
or safe. It changes no level, colour or alert, and nothing in it can stop a build.
"""

from __future__ import annotations

import calendar
import csv
import gzip
import io
import json
import logging
import time
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from statistics import median, quantiles
from zoneinfo import ZoneInfo

from dipcast import water_season

FILE = water_season.FILE.parent / "place_past.v1.json.gz"
LAKE_TEMPS = Path(__file__).resolve().parents[2] / "data" / "research" / "lake_temperature_obs.v1.json"
STORE_NAME = "place_past_recent.json"
HYDRO = "https://environment.data.gov.uk/hydrology"
UK = ZoneInfo("Europe/London")
SEASON_DAYS = 15
MIN_DAYS = 10
MIN_YEARS = 5
LEVEL_MONTH_DAYS = 20
TEMP_MONTH_DAYS = 15
TEMP_DAY_READINGS = 12
RAIN_DAYS = 30
RAIN_MISSING = 2
RAIN_MAX_LAG = 5          # the rain's last day may be this many days ago: the EA's daily totals come two or three days late
ASK_H = 12.0
AGAIN_DAYS = 7            # days asked for again each time: the EA completes and corrects its newest days
TOGETHER = 25             # measures in one request
DEADLINE_S = 60.0
DROP = {"Suspect", "Missing", "Rejected"}
SCALE = {"level": 1000, "rain": 10, "temp": 100}
log = logging.getLogger(__name__)

Days = dict[date, float]


# ------------------------------------------------------------------ the rules: no file, no request, no clock


def day_in(y: int, d: date) -> date:
    """The same date in another year; 29 February is 28 February where there is none."""
    return date(y, d.month, min(d.day, calendar.monthrange(y, d.month)[1]))


def same_weeks(by: Days, today: date, least_years: int = MIN_YEARS) -> dict | None:
    """The days within SEASON_DAYS of today's date in each earlier year. A window that crosses the new year belongs to
    the year of its middle, and no day of today's own year, or of today's own window, is in it."""
    per = {}
    if not by:
        return None
    for y in range(min(by).year, today.year):
        c = day_in(y, today)
        got = [by[d] for k in range(-SEASON_DAYS, SEASON_DAYS + 1) if (d := c + timedelta(days=k)) in by and d < today - timedelta(days=SEASON_DAYS)]
        if len(got) >= MIN_DAYS:
            per[y] = got
    if len(per) < least_years:
        return None
    every = [v for g in per.values() for v in g]
    q = quantiles(every, n=10, method="inclusive")
    return {"years": sorted(per), "days": len(every), "p10": q[0], "p90": q[8],
            "by_year": [[y, median(g)] for y, g in sorted(per.items())], "values": every}


def band(v: float, lo: float, hi: float) -> str:
    return "low" if v < lo else "high" if v > hi else "middle"


def share_below(v: float, values: list[float]) -> float:
    """The share of past days lower than v. A tie counts half."""
    return sum(1.0 if x < v else 0.5 if x == v else 0.0 for x in values) / len(values)


def total(by: Days, last: date) -> float | None:
    """The rain in the RAIN_DAYS days to `last`, or None where more than RAIN_MISSING of them have no figure."""
    got = [by[d] for k in range(RAIN_DAYS) if (d := last - timedelta(days=k)) in by]
    return round(sum(got), 1) if len(got) >= RAIN_DAYS - RAIN_MISSING else None


def months(by: Days, today: date, kind: str) -> dict[str, list]:
    """{year: [12 cells]}, a cell [value, days counted], or None where the month has too few days. Rain is the month's
    total, and the running month has none: part of a month would read as a dry one. The others are the middle day."""
    got = defaultdict(list)
    for d, v in by.items():
        if d <= today:
            got[d.year, d.month].append(v)
    out = {}
    for y in range(min(by).year, today.year + 1) if by else []:
        row: list[list | None] = []
        for m in range(1, 13):
            v, full = got.get((y, m), []), calendar.monthrange(y, m)[1]
            if kind == "rain":
                ok = len(v) >= full - RAIN_MISSING and date(y, m, full) < today
                row.append([round(sum(v)), len(v)] if ok else None)
            else:
                ok = len(v) >= (LEVEL_MONTH_DAYS if kind == "level" else TEMP_MONTH_DAYS)
                row.append([round(median(v), 2 if kind == "level" else 1), len(v)] if ok else None)
        out[str(y)] = row
    return out


# ------------------------------------------------------------------ the records


def read(path: Path = FILE) -> dict | None:
    try:
        doc = json.loads(gzip.decompress(path.read_bytes()))
    except (OSError, ValueError, EOFError):
        return None
    return doc if isinstance(doc, dict) and doc.get("schema") == "swimsignal.place-past" else None


def days_of(entry: dict, scale: int) -> Days:
    a = date.fromisoformat(entry["from"])
    return {a + timedelta(days=i): v / scale for i, v in enumerate(entry["v"]) if v is not None}


def read_store(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return {"asked_at": 0, "days": {}}
    if not isinstance(doc, dict) or not isinstance(doc.get("days"), dict) or not isinstance(doc.get("asked_at"), int | float):
        return {"asked_at": 0, "days": {}}
    return doc


def _get(measures: list[str], start: date) -> str:
    import httpx

    from dipcast import config
    r = httpx.get(f"{HYDRO}/data/readings.csv", params=[*(("measure", m) for m in measures), ("mineq-date", start.isoformat()), ("_limit", "200000")],
                  headers=config.EA_HEADERS, timeout=30.0)
    r.raise_for_status()
    return r.text


def parse(text: str) -> dict[str, Days]:
    """{measure: {day: value}} from a readings CSV. A daily lowest or highest belongs to the water day it falls in,
    09:00 to 09:00 (scripts/make_lake_level_usual.py, water_day). A temperature is the mean of a day's readings, with
    TEMP_DAY_READINGS of them. What the EA marks suspect or missing is left out, and so is rain it
    marks incomplete: part of a day would read as a dry one."""
    got: dict[str, dict[date, list[float]]] = defaultdict(lambda: defaultdict(list))
    for r in csv.DictReader(io.StringIO(text)):
        m = str(r.get("measure") or "").rsplit("/", 1)[-1]
        if not m or r.get("quality") in DROP or ("rainfall" in m and r.get("completeness") == "Incomplete"):
            continue
        try:
            v, at = float(r["value"]), datetime.fromisoformat(r["dateTime"])
            d = (at - timedelta(hours=9)).date() if "-level-" in m else date.fromisoformat(r["date"])
        except (KeyError, TypeError, ValueError):
            continue
        if ("-temp-" in m and not -1 <= v <= 35) or ("rainfall" in m and v < 0):
            continue
        got[m][d].append(v)
    return {m: {d: sum(v) / len(v) for d, v in by.items() if "-temp-" not in m or len(v) >= TEMP_DAY_READINGS} for m, by in got.items()}


def refresh(measures: dict[str, date], path: Path, now: float | None = None, get=_get, clock=time.monotonic) -> tuple[dict[str, Days], dict]:
    """The days since the frozen file, for each measure ({measure: its last frozen day}), asked for when the last time
    was over ASK_H hours ago. A request that fails leaves what was kept, and is asked again by the next build."""
    now, store = time.time() if now is None else now, read_store(path)
    kept, count = store["days"], {"requests": 0, "failed": 0, "measures": len(measures)}
    if now - store["asked_at"] >= ASK_H * 3600 and measures:
        start = clock()
        since = {m: max([last, *(date.fromisoformat(d) for d in kept.get(m, {}))]) - timedelta(days=AGAIN_DAYS) for m, last in measures.items()}
        order = sorted(measures, key=lambda m: (since[m], m))
        for i in range(0, len(order), TOGETHER):
            some = order[i:i + TOGETHER]
            if clock() - start > DEADLINE_S:
                count["failed"] += 1
                continue
            count["requests"] += 1
            try:
                new = parse(get(some, since[some[0]]))
            except Exception as e:  # noqa: BLE001 - an observation beside the forecast must not sink the build
                log.info("place past, recent days: %s", e)
                count["failed"] += 1
                continue
            for m in some:
                kept[m] = {**kept.get(m, {}), **{d.isoformat(): round(v, 3) for d, v in new.get(m, {}).items()}}
        if not count["failed"]:
            store["asked_at"] = now
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"asked_at": store["asked_at"], "days": {m: kept[m] for m in measures if m in kept}}, separators=(",", ":")))
        tmp.replace(path)
    return {m: {date.fromisoformat(d): v for d, v in kept.get(m, {}).items()} for m in measures}, count


# ------------------------------------------------------------------ one place


def level_part(rs: dict, by: Days, entry: dict, today: date, lakes: dict | None) -> dict | None:
    v, at = rs.get("level_m"), rs.get("observed_at")
    s = same_weeks(by, today)
    if not s or rs.get("stale") or not isinstance(v, int | float) or not isinstance(at, str):
        return None
    lo, hi, years, days = s["p10"], s["p90"], s["years"], s["days"]
    held = ((lakes or {}).get("stations") or {}).get(str(rs.get("measure")).split("-")[0]) if rs.get("water") == "lake" else None
    row = held and (held.get("days") or [None] * 366)[water_season.day_index(today)]
    if row:
        lo, hi, days, years = row[0], row[2], row[3], row[4]
    return {"v": round(v, 2), "at": at, "band": band(v, lo, hi), "below": round(share_below(v, s["values"]), 3), "lo": round(lo, 3), "hi": round(hi, 3),
            "years": years, "days": days, "by_year": [[y, round(x, 3)] for y, x in s["by_year"]], "gauge": entry.get("gauge") or rs.get("station"),
            "km": rs.get("distance_km"), "water": "lake" if rs.get("water") == "lake" else "river"}


def rain_part(by: Days, entry: dict, away: float, today: date) -> dict | None:
    past_days = [d for d in by if d < today]
    if not past_days:
        return None
    last = max(past_days)
    v = total(by, last) if (today - last).days <= RAIN_MAX_LAG else None
    past = [[y, t] for y in range(min(by).year, today.year) if day_in(y, last) < last and (t := total(by, day_in(y, last))) is not None]
    if v is None or len(past) < MIN_YEARS:
        return None
    return {"v": round(v), "to": last.isoformat(), "by_year": [[y, round(t)] for y, t in past], "wetter": sum(t < v for _, t in past),
            "drier": sum(t > v for _, t in past), "gauge": entry["gauge"], "km": away}


def temp_part(wt: dict, usual: dict, by: Days, today: date) -> dict | None:
    """The reading and the word water_season.block gives it; the years' own dots come from the daily means."""
    got = water_season.block(wt, usual)
    if not got:
        return None
    at = datetime.fromisoformat(wt["observed_at"].replace("Z", "+00:00")).astimezone(UK).date()
    lo, _, hi, days, years = usual["stations"][wt["station_id"]]["days"][water_season.day_index(at)]
    s = same_weeks(by, today, least_years=3) or {"by_year": []}
    return {"v": round(wt["temp_c"], 1), "at": wt["observed_at"], "band": {"colder": "low", "warmer": "high", "middle": "middle"}[got["word"]],
            "lo": lo, "hi": hi, "years": years, "days": days, "by_year": [[y, round(x, 1)] for y, x in s["by_year"] if y in years],
            "gauge": wt.get("where") or wt.get("station"), "km": wt.get("river_km") or wt.get("distance_km"), "way": wt.get("direction")}


def visits(path: Path = LAKE_TEMPS) -> dict[str, dict]:
    """{place id: {"name", "months"}}: the EA's temperatures from sampling visits to a lake, May to September."""
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    out = {}
    for lake in doc.get("lakes") or []:
        got = defaultdict(list)
        for d, t in zip(lake["readings"]["date"], lake["readings"]["temp"], strict=True):
            if d >= "2006":
                got[int(d[:4]), int(d[5:7])].append(t)
        if len({y for y, _ in got}) < MIN_YEARS:
            continue
        ys = range(min(y for y, _ in got), max(y for y, _ in got) + 1)
        table = {str(y): [[round(median(got[y, m]), 1), len(got[y, m])] if (y, m) in got else None for m in range(1, 13)] for y in ys}
        for s in lake.get("spots") or []:
            out[s["spot_id"]] = {"name": lake["name"], "months": table}
    return out


LACK = {"level": "the level", "rain": "rain", "temp": "water temperature"}


def attach(results: list[dict], out_dir: Path | None, store_path: Path, now: datetime | None = None, get=_get, path: Path = FILE,
           ask: bool = True) -> dict:
    """Give each place with a comparison its `how_today`, and write its months to `out_dir`/<id>.json. Returns counts."""
    doc = read(path)
    if doc is None:
        log.warning("%s missing or unreadable: no comparison with past years", path)
        return {"placed": 0}
    now = now or datetime.now(UTC)
    today, clock = now.astimezone(UK).date(), time.monotonic()
    usual, lakes, visited = water_season.read() or {"stations": {}}, water_season.read_lake(), visits()
    plan, ends = [], {}
    end = lambda e: date.fromisoformat(e["from"]) + timedelta(days=len(e["v"]) - 1)  # noqa: E731
    for r in results:
        rs, wt, at = r.get("river_state") or {}, r.get("water_temp") or {}, doc["rain_at"].get(r.get("id"))
        lv = doc["level"].get(rs.get("measure")) if rs.get("same_river") and rs.get("source") != "SEPA" else None
        rn, tp = doc["rain"].get(at[0]) if at else None, doc["temp"].get(wt.get("station_id"))
        for ms, e in (((lv["low"], lv["high"]) if lv else (), lv), ((at[0],) if rn else (), rn), ((tp["measure"],) if tp else (), tp)):
            ends.update({m: end(e) for m in ms})
        if lv or rn or tp or r.get("id") in visited:
            plan.append((r, rs, wt, at, lv, rn, tp))
    recent, count = refresh(ends, store_path, now.timestamp(), get) if ask else ({}, {"requests": 0, "failed": 0})
    held: dict[str, Days] = {}

    def level_days(lv: dict) -> Days:
        if lv["low"] not in held:
            a, b = recent.get(lv["low"], {}), recent.get(lv["high"], {})
            held[lv["low"]] = {**days_of(lv, SCALE["level"]), **{d: (a[d] + b[d]) / 2 for d in a.keys() & b.keys() if b[d] >= a[d]}}
        return held[lv["low"]]

    def plain_days(m: str, e: dict, kind: str) -> Days:
        if m not in held:
            held[m] = {**days_of(e, SCALE[kind]), **recent.get(m, {})}
        return held[m]

    count.update(placed=0, level=0, rain=0, temp=0, calendars=0)
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
    for r, rs, wt, at, lv, rn, tp in plan:
        got, cal = {}, {}
        if lv:
            by = level_days(lv)
            got["level"] = level_part(rs, by, lv, today, lakes)
            cal["level"] = {"gauge": lv.get("gauge") or rs.get("station"), "water": "lake" if rs.get("water") == "lake" else "river", "months": months(by, today, "level")}
        if rn:
            by = plain_days(at[0], rn, "rain")
            got["rain"] = rain_part(by, rn, at[1], today)
            cal["rain"] = {"gauge": rn["gauge"], "km": at[1], "months": months(by, today, "rain")}
        if tp:
            by = plain_days(tp["measure"], tp, "temp")
            got["temp"] = temp_part(wt, usual, by, today)
            cal["temp"] = {"gauge": wt.get("where") or wt.get("station"), "months": months(by, today, "temp")}
        elif r["id"] in visited:
            cal["temp"] = {"gauge": visited[r["id"]]["name"], "visits": True, "months": visited[r["id"]]["months"]}
        got = {k: v for k, v in got.items() if v}
        if not got:
            continue
        r["how_today"] = {"day": today.isoformat(), **got, "lack": [LACK[k] for k in LACK if k not in got]}
        count["placed"] += 1
        for k in got:
            count[k] += 1
        if out_dir and cal:
            (out_dir / f"{r['id']}.json").write_text(json.dumps({"day": today.isoformat(), **cal}, separators=(",", ":"), ensure_ascii=False))
            r["how_today"]["calendar"] = f"past/{r['id']}.json"
            count["calendars"] += 1
    count["seconds"] = round(time.monotonic() - clock, 1)
    return count
