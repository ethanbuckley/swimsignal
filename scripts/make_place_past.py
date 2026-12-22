"""The daily records "How today compares" sets today against: data/processed/place_past.v1.json.gz. Read by
src/dipcast/place_past.py (docs/HOW-TODAY-COMPARES-2026-12.md).

For the listed places in England: each one's river or lake level gauge (the one its page already reads, from a built
spots.json), the nearest rain gauge with a long record, and the water temperature sensors the site already compares
(data/processed/water_temp_usual.v1.json). One value a day from FIRST_YEAR to the day the file is made, all from the
Environment Agency's Hydrology API (OGL v3):

- a level is the middle of the day's lowest and highest, in millimetres (as scripts/make_lake_level_usual.py);
- rain is the day's total, in tenths of a millimetre. A total the EA marks incomplete is left out: part of a day is
  not a dry day;
- a temperature is the mean of the day's readings, in hundredths of a degree, with at least MIN_READINGS of them.

A day the EA marks Suspect or Missing, or gives no value for, is null. Nothing is filled in.

A level gauge is kept only when the reading the site shows (the flood-monitoring API) and this record's own 15-minute
stage agree at the same moment, within SAME_DATUM_M: two records on different marks cannot be compared. Tidal gauges are
left out, and so is a gauge whose level moves within an ordinary day by more than STEADY of the whole spread between its
10th and 90th percentiles: one reading there cannot be set against a day's middle level. A rain gauge is
the nearest within RAIN_KM whose 30-day totals can be used (place_past.total) in ten past years, else in five, and with a
day's total in the last RECENT days and a usable total for the 30 days before it.

    PYTHONPATH=src python scripts/make_place_past.py --spots spots.json --cache DIR [--out PATH]

About 500 requests the first time, each kept in --cache. No key or account.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from statistics import median, quantiles

from dipcast import place_past

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "processed" / "place_past.v1.json.gz"
HYDRO = "https://environment.data.gov.uk/hydrology"
FLOOD = "https://environment.data.gov.uk/flood-monitoring"
HEAD = {"User-Agent": "swimsignal-place-past/1.0 (+https://swimsignal.co.uk/)"}
FIRST_YEAR = 2006      # as scripts/make_lake_level_usual.py: twenty complete years
MIN_READINGS = 12      # as scripts/make_water_temp_usual.py
DROP = {"Suspect", "Missing", "Rejected"}
SAME_DATUM_M = 0.02
STEADY = 0.25
RAIN_KM = 10.0
MIN_YEARS = (10, 5)     # years with a usable 30-day total: the nearest gauge with ten, else the nearest with five
RECENT = 7
TRY_GAUGES = 6


def cached(cache: Path, url: str) -> str:
    f = cache / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".gz")
    if f.exists():
        return gzip.decompress(f.read_bytes()).decode()
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=180) as r:
                text = r.read().decode()
            break
        except OSError:
            if i == 4:
                raise
            time.sleep(20 * 2**i)      # the EA answers 429 to too many at once: wait, and ask again
    f.write_bytes(gzip.compress(text.encode()))
    return text


def water_day(stamp: str) -> date:
    """The day a daily lowest or highest covers: 09:00 to 09:00 GMT (scripts/make_lake_level_usual.py, water_day)."""
    return (datetime.fromisoformat(stamp) - timedelta(hours=9)).date()


def daily(text: str, level: bool) -> dict[date, float]:
    out = {}
    for r in csv.DictReader(io.StringIO(text)):
        if r.get("quality") in DROP or (not level and r.get("completeness") == "Incomplete"):
            continue
        try:
            v = float(r["value"])
            out[water_day(r["dateTime"]) if level else date.fromisoformat(r["date"])] = v
        except (KeyError, ValueError):
            continue
    return out


def mids(lows: dict[date, float], highs: dict[date, float]) -> dict[date, float]:
    return {d: (lows[d] + highs[d]) / 2 for d in lows.keys() & highs.keys() if highs[d] >= lows[d]}


def series(by: dict[date, float], scale: int) -> dict:
    """{"from": first day, "v": one whole number a day, null where there is none}."""
    a, b = min(by), max(by)
    return {"from": a.isoformat(), "v": [round(by[d] * scale) if (d := a + timedelta(days=i)) in by else None for i in range((b - a).days + 1)]}


def km(a, b, c, d) -> float:
    p = math.radians
    h = math.sin(p(c - a) / 2) ** 2 + math.cos(p(a)) * math.cos(p(c)) * math.sin(p(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def one(x):
    return x[0] if isinstance(x, list) and x else x


def tail(m: dict) -> str:
    return m["@id"].rsplit("/", 1)[-1]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spots", type=Path, required=True, help="a built spots.json: which gauge each place reads")
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--to", type=date.fromisoformat, default=datetime.now(UTC).date(), help="the last day asked for")
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    get = lambda url: cached(a.cache, url)  # noqa: E731
    today = a.to
    q = urllib.parse.urlencode
    readings = lambda m, start, end: get(f"{HYDRO}/data/readings.csv?" + q({"measure": m, "mineq-date": start, "max-date": end, "_limit": 200000}))  # noqa: E731
    whole = lambda m: readings(m, f"{FIRST_YEAR}-01-01", today.isoformat())  # noqa: E731
    spots = json.loads(a.spots.read_text())["spots"]
    said: dict[str, str] = {}
    doc = {"schema": "swimsignal.place-past", "version": "1", "made_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "licence": "Open Government Licence v3.0", "source": f"{HYDRO}/data/readings.csv",
           "rules": {"first_year": FIRST_YEAR, "level": "mm, middle of the day's lowest and highest", "rain": "tenths of a mm, day's total",
                     "temp": "hundredths of a degree C, day's mean", "rain_km": RAIN_KM}, "level": {}, "rain": {}, "temp": {}, "rain_at": {}}

    # ---- levels
    want = {}
    for s in spots:
        rs = s.get("river_state") or {}
        m = str(rs.get("measure") or "")
        if rs.get("source") != "SEPA" and "-level-" in m and "-tidal_" not in m and rs.get("same_river"):
            want.setdefault(m, rs)

    def level(item):
        m, rs = item
        ref = m.split("-level-")[0]
        items = json.loads(get(f"{HYDRO}/id/stations?" + q({"stationReference": ref, "observedProperty": "waterLevel", "_limit": 50})))["items"]
        for st in items:
            ms = [tail(x) for x in st.get("measures") or []]
            lo, hi, sub = (next((x for x in ms if k in x), None) for k in ("level-min-86400", "level-max-86400", "level-i-900"))
            if not (lo and hi and sub):
                continue
            lows, highs = daily(whole(lo), True), daily(whole(hi), True)
            by = mids(lows, highs)
            if not by:
                return m, "no daily record"
            spread = quantiles(by.values(), n=10)
            moves = median(highs[d] - lows[d] for d in by) / ((spread[8] - spread[0]) or 1)
            if moves > STEADY:
                return m, f"moves within a day by {moves:.0%} of its whole spread"
            live = {}
            day = today - timedelta(days=4)
            for r in json.loads(get(f"{FLOOD}/id/measures/{m}/readings?" + q({"startdate": day, "enddate": day, "_limit": 500})))["items"]:
                if isinstance(v := one(r.get("value")), int | float):
                    live[r["dateTime"][:16]] = v
            past = {r["dateTime"][:16]: float(r["value"]) for r in csv.DictReader(io.StringIO(readings(sub, day, day + timedelta(days=1)))) if r.get("value")}
            gaps = [live[t] - past[t] for t in live.keys() & past.keys()]
            if len(gaps) < 24:
                return m, f"only {len(gaps)} moments to check the two records against each other"
            if abs(median(gaps)) > SAME_DATUM_M:
                return m, f"the two records differ by {median(gaps):.2f} m"
            return m, {"low": lo, "high": hi, "gauge": rs.get("station"), **series(by, 1000)}
        return m, "not in the Hydrology record with a daily lowest and highest"

    with ThreadPoolExecutor(2) as pool:
        for m, got in pool.map(level, want.items()):
            if isinstance(got, str):
                said[m] = got
            else:
                doc["level"][m] = got
    print(f"levels: {len(doc['level'])} of {len(want)} gauges", flush=True)

    # ---- rain
    gauges = []
    for st in json.loads(get(f"{HYDRO}/id/stations?" + q({"observedProperty": "rainfall", "_limit": 10000})))["items"]:
        d = next((tail(x) for x in st.get("measures") or [] if "rainfall-t-86400" in x["@id"]), None)
        la, lo = one(st.get("lat")), one(st.get("long"))
        if d and isinstance(la, int | float) and isinstance(lo, int | float):
            gauges.append((d, str(one(st.get("label"))), la, lo))
    kept: dict[str, tuple | None] = {}

    def rain(m: str) -> tuple[dict, float] | None:
        """The gauge's days, and how many past years have a usable 30-day total, on average over the twelve month ends."""
        by = {d: v for d, v in daily(whole(m), False).items() if v >= 0}
        if not by or (today - max(by)).days > RECENT or place_past.total(by, max(by)) is None:
            return None
        ends = [date(2025, k, 28) for k in range(1, 13)]
        return by, sum(place_past.total(by, place_past.day_in(y, e)) is not None for e in ends for y in range(FIRST_YEAR, today.year)) / 12

    for s in spots:
        near = sorted((km(s["lat"], s["lon"], g[2], g[3]), g) for g in gauges)[:TRY_GAUGES]
        near = [(d, g) for d, g in near if d <= RAIN_KM]
        for _, g in near:
            if g[0] not in kept:
                kept[g[0]] = rain(g[0])
        held = [(d, g) for d, g in near if kept[g[0]]]
        pick = next((x for least in MIN_YEARS for x in held if kept[x[1][0]][1] >= least), None)
        if pick:
            d, g = pick
            doc["rain_at"][s["id"]] = [g[0], round(d, 1)]
            doc["rain"].setdefault(g[0], {"gauge": " ".join(g[1].split()), **series(kept[g[0]][0], 10)})
        else:
            said[s["id"]] = f"no rain gauge within {RAIN_KM:.0f} km with a long record ({len(near)} looked at)"
    print(f"rain: {len(doc['rain_at'])} of {len(spots)} places, {len(doc['rain'])} gauges", flush=True)

    # ---- temperatures: the sensors the site already compares, where a place reads one now
    usual = json.loads((REPO / "data" / "processed" / "water_temp_usual.v1.json").read_text())["stations"]
    for ref in sorted({str((s.get("water_temp") or {}).get("station_id")) for s in spots} & usual.keys()):
        mid = usual[ref]["measure"]
        by = defaultdict(list)
        for y in range(min(y for e in usual[ref]["days"] if e for y in e[4]), today.year + 1):   # from the first year the comparison uses
            for r in csv.DictReader(io.StringIO(readings(mid, f"{y}-01-01", min(date(y + 1, 1, 1), today).isoformat()))):
                try:
                    v = float(r["value"])
                except (KeyError, ValueError):
                    continue
                if r.get("quality") not in DROP and -1 <= v <= 35:
                    by[date.fromisoformat(r["date"])].append(v)
        days = {d: sum(v) / len(v) for d, v in by.items() if len(v) >= MIN_READINGS}
        if not days:
            said[ref] = "no day with enough readings"
        else:
            doc["temp"][ref] = {"measure": mid, **series(days, 100)}
    print(f"temperatures: {len(doc['temp'])} sensors", flush=True)
    a.out.write_bytes(gzip.compress((json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n").encode(), 9, mtime=0))
    print(f"{a.out.name}: {a.out.stat().st_size / 1e6:.2f} MB")
    for k, v in sorted(said.items()):
        print(f"left out: {k}: {v}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
