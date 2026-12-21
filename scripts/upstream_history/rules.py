"""The counting rules behind the upstream explorer and the "compared with the past" component
(docs/UPSTREAM-HISTORY-2026-12.md). Pure functions: no request, no file, no clock. build.py calls them.

Two rules hold everywhere. A value that is not there is None, never 0. And nothing here works out when, or whether,
water or sewage from upstream reaches a place: the held-out test of an upstream-gauge notice failed
(docs/UPSTREAM-1-TEST-2026-12.md), so distances along the river are given and arrival times are not.
"""

from __future__ import annotations

import calendar
import math
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from statistics import median, quantiles

SLOT_MIN = 15
HOURS = 48
RAIN_HOUR_SLOTS = 4        # an hour's rain needs all four of its 15-minute readings
SEASON_DAYS = 15           # "the same weeks": this many days either side of the date
MIN_DAYS_A_YEAR = 10       # a year counts in the same-weeks comparison with this many of its days
MIN_YEARS = 5
LEVEL_MONTH_DAYS = 20      # a month's middle level needs this many days
RAIN_MONTH_MISSING = 2     # a month's rain total may miss this many days, no more: a missing day is not a dry one
TEMP_DAY_READINGS = 12
TEMP_MONTH_DAYS = 15
WET_MM = 10.0              # the line the site's own "samples after rain" uses, there for 48 hours, here for one day
DRY_BEFORE_MM = 2.0        # the most rain in all of the DRY_BEFORE_DAYS before a wet day, so rises are not run together
DRY_BEFORE_DAYS = 2
AFTER_DAYS = 5
MIN_WET_DAYS = 10


def utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


def minutes(t: datetime, start: datetime) -> int:
    return round((t - start).total_seconds() / 60)


def level_series(readings: dict[datetime, float], start: datetime, hours: int = HOURS) -> list[int | None]:
    """A gauge's level in mm on 15-minute slots from `start` to `start + hours`, both ends in. A slot with no reading
    is None: nothing is carried forward or drawn across it."""
    out = []
    for i in range(hours * 60 // SLOT_MIN + 1):
        v = readings.get(start + timedelta(minutes=SLOT_MIN * i))
        out.append(None if v is None else round(v * 1000))
    return out


def rain_hours(readings: dict[datetime, float], start: datetime, hours: int = HOURS) -> list[float | None]:
    """Rain in each whole hour after `start`, in mm. A reading is the total for the 15 minutes up to its time, so hour i
    is the four readings after start + i h up to start + (i + 1) h. An hour missing any of them is None."""
    out = []
    for i in range(hours):
        t0 = start + timedelta(hours=i)
        got = [readings.get(t0 + timedelta(minutes=SLOT_MIN * k)) for k in range(1, RAIN_HOUR_SLOTS + 1)]
        out.append(None if any(v is None for v in got) else round(sum(got), 1))
    return out


def reads_low(gauges: dict[str, dict[datetime, float]], share: float = 0.1, least_mm: float = 10.0) -> set[str]:
    """Rain gauges that caught under a tenth of what the middle one of the others did, over the same readings, when that
    was at least 10 mm: most likely blocked or frozen. They are shown, marked, and left out of every total."""
    out = set()
    for k, own in gauges.items():
        others = [sum(o.get(t, 0.0) for t in own) for j, o in gauges.items() if j != k]
        if own and len(others) >= 2 and (mid := median(others)) >= least_mm and sum(own.values()) < share * mid:
            out.add(k)
    return out


def spill_span(spill: dict, start: datetime, end: datetime, now: datetime) -> dict | None:
    """One reported spill (dipcast.replay.spill_intervals) as minutes in the window, or None when no part of it is in it.

    a, b       the part the company's feed reported as discharging
    maybe      where b is only the last time the feed showed it discharging: the minute by which it had stopped. The
               stop lies somewhere between, and the page draws that part as not known
    open       the feed never gave a stop at all
    before     it began before the window; after: it was still discharging when the window ended"""
    s = spill["start"]
    if spill["running"]:
        e, by, never = now, None, False
    elif spill.get("end") is not None:
        e, by, never = spill["end"], None, False
    else:
        e = spill.get("end_after") or s
        by = spill.get("end_by") or spill.get("stop_by")
        never = by is None
    last = by or e
    if s > end or last < start:
        return None
    clip = lambda t: min(max(t, start), end)  # noqa: E731
    out = {"a": minutes(clip(s), start), "b": minutes(clip(e), start)}
    if by is not None and by > start and e < end:
        out["maybe"] = minutes(clip(by), start)
    if never:
        out["open"] = True
    if s < start:
        out["before"] = True
    if e > end or (spill["running"] and now >= end):
        out["after"] = True
    return out


def poll_gaps(times: list[datetime], start: datetime, end: datetime, least_h: float = 1.5) -> list[list[datetime]]:
    """The stretches of at least `least_h` hours in which a company's feed was not read."""
    edges = [start, *sorted(t for t in times if start <= t <= end), end]
    return [[a, b] for a, b in zip(edges, edges[1:], strict=False) if (b - a).total_seconds() >= least_h * 3600]


def spread(points: list[tuple[float, float]], most: int) -> list[int]:
    """Indices of at most `most` points that cover the ground: the first, then each time the one farthest from those
    already taken. Order in, order out, so the choice does not depend on anything but the points."""
    if len(points) <= most:
        return list(range(len(points)))
    took = [0]
    while len(took) < most:
        far = max((i for i in range(len(points)) if i not in took),
                  key=lambda i: (min(math.dist(points[i], points[j]) for j in took), -i))
        took.append(far)
    return sorted(took)


# ---------------------------------------------------------------- the past


def day_in(y: int, d: date) -> date:
    """The same calendar date in year y; 29 February becomes 28 February where there is none."""
    return date(y, d.month, min(d.day, calendar.monthrange(y, d.month)[1]))


def same_weeks(by: dict[date, float], today: date, years: range, least_years: int = MIN_YEARS) -> dict | None:
    """The daily values within SEASON_DAYS of today's date in each earlier year. The window follows the calendar across
    the new year (a window round 28 December 2020 runs into January 2021 and is 2020's)."""
    per = {}
    for y in years:
        c = day_in(y, today)
        got = [by[d] for k in range(-SEASON_DAYS, SEASON_DAYS + 1) if (d := c + timedelta(days=k)) in by and d.year < today.year]
        if len(got) >= MIN_DAYS_A_YEAR:
            per[y] = got
    if len(per) < least_years:
        return None
    every = [v for g in per.values() for v in g]
    q = quantiles(every, n=10, method="inclusive")
    return {"years": sorted(per), "days": len(every), "p10": q[0], "p50": q[4], "p90": q[8],
            "min": min(every), "max": max(every), "by_year": [[y, median(g)] for y, g in sorted(per.items())], "values": every}


def band(v: float, s: dict) -> str:
    """The site's three words, from the 10th and 90th percentiles (docs/DESIGN.md, "The water temperature against the
    same weeks in past years")."""
    return "low" if v < s["p10"] else "high" if v > s["p90"] else "middle"


def share_below(v: float, values: list[float]) -> float:
    """The share of past days lower than v; a tie counts half."""
    return sum(1.0 if x < v else 0.5 if x == v else 0.0 for x in values) / len(values)


def month_table(by: dict[date, float], first: int, last: date, how: str) -> dict[str, list]:
    """{year: [12 cells]}, each cell [value, days counted] or None where the month has too few days. how: "median" (a
    level) or "sum" (rain, where the month may miss RAIN_MONTH_MISSING days). The running month is never a cell of a
    sum: a part month would read as a dry one."""
    days = defaultdict(list)
    for d, v in by.items():
        if d.year >= first and d <= last:
            days[d.year, d.month].append(v)
    out = {}
    for y in range(first, last.year + 1):
        row = []
        for m in range(1, 13):
            got, full = days.get((y, m), []), calendar.monthrange(y, m)[1]
            if how == "sum":
                ok = len(got) >= full - RAIN_MONTH_MISSING and date(y, m, full) <= last
                row.append([round(sum(got), 1), len(got)] if ok else None)
            else:
                row.append([round(median(got), 3), len(got)] if len(got) >= LEVEL_MONTH_DAYS else None)
        out[str(y)] = row
    return out


def window_total(by: dict[date, float], last: date, days: int = 30, missing: int = RAIN_MONTH_MISSING) -> float | None:
    got = [by[d] for k in range(days) if (d := last - timedelta(days=k)) in by]
    return round(sum(got), 1) if len(got) >= days - missing else None


def after_wet_days(rain: dict[date, float], level: dict[date, float]) -> dict | None:
    """What the gauge did after a wet day that followed drier ones: the level each day less the level the day before the
    rain, for the wet day and the AFTER_DAYS after it. Every such day in the records counts, whatever fell later, so the
    later days carry later rain too; the page says so. Middle value and middle half of the days."""
    rows = []
    for d in sorted(rain):
        before = [rain.get(d - timedelta(days=k)) for k in range(1, DRY_BEFORE_DAYS + 1)]
        base = level.get(d - timedelta(days=1))
        if rain[d] < WET_MM or base is None or any(b is None for b in before) or sum(before) > DRY_BEFORE_MM:
            continue
        after = [level.get(d + timedelta(days=k)) for k in range(AFTER_DAYS + 1)]
        if all(a is not None for a in after):
            rows.append([a - base for a in after])
    if len(rows) < MIN_WET_DAYS:
        return None
    out = []
    for k in range(AFTER_DAYS + 1):
        q = quantiles([r[k] for r in rows], n=4, method="inclusive")
        out.append([round(q[0], 3), round(q[1], 3), round(q[2], 3)])
    return {"n": len(rows), "change_m": out}


def count(s) -> tuple[float, str]:
    """A lab count as published: "<10" is (10, "<")."""
    s = str(s).strip()
    q = s[0] if s[:1] in "<>" else ""
    return float(s.lstrip("<>")), q


def sample_months(rows: list[tuple[date, float, str]], first: int, last: int) -> dict[str, list]:
    """{year: [12 cells]}, each [middle result, its qualifier, samples, highest, its qualifier] or None with no sample.
    With an even number the middle is the higher of the two in the middle, so it is always a result that was measured."""
    got = defaultdict(list)
    for d, v, q in rows:
        got[d.year, d.month].append((v + {"<": -0.5, ">": 0.5}.get(q, 0), v, q))
    out = {}
    for y in range(first, last + 1):
        row = []
        for m in range(1, 13):
            g = sorted(got.get((y, m), []))
            row.append([g[len(g) // 2][1], g[len(g) // 2][2], len(g), g[-1][1], g[-1][2]] if g else None)
        out[str(y)] = row
    return out
