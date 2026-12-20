"""The water temperature each EA sensor near a river place has read at each time of year: data/processed/
water_temp_usual.v1.json, frozen. Read by water_season.py to put today's reading in its seasonal context.

For every active Environment Agency temperature sensor (Hydrology API, OGL v3) within MAX_KM in a straight line of a
river place in spots*.csv: its readings from the year it opened to LAST_YEAR, the last complete year, so no reading
from the year being compared is in its own baseline. Readings the EA marks Suspect or Missing, and values outside
-1 to 35 °C, are dropped (the live reading's rules, ingest/water_temperature.py and sondes.py).

For each day of the year, the window is the WINDOW days either side. A day counts when it has at least MIN_READINGS
readings; a year counts when at least MIN_DAYS of its days in the window count. With at least MIN_YEARS years, the
file keeps the 10th, 50th and 90th percentiles of every reading on counted days, the number of days and the years.
Otherwise that day has no baseline and the page says nothing.

    python -I scripts/make_water_temp_usual.py [--out PATH]

One request a sensor a year (about 1 MB of CSV each). No key or account.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from statistics import quantiles

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "processed" / "water_temp_usual.v1.json"
HYDRO = "https://environment.data.gov.uk/hydrology"
HEAD = {"User-Agent": "swimsignal-water-temp-usual/1.0 (+https://swimsignal.co.uk/)"}
SPOT_FILES = ("spots.csv", "spots-osm.csv", "spots-scotland.csv")
MAX_KM = 15.0
LAST_YEAR = 2025
WINDOW = 15
MIN_READINGS = 12
MIN_DAYS = 10
MIN_YEARS = 3
DROP = {"Suspect", "Missing"}
PLAUSIBLE = (-1.0, 35.0)


def get(url: str) -> bytes:
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=120) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == 3:
                raise
            print(f"  retry after {e}", file=sys.stderr)
            time.sleep(5 * 2 ** i)
    raise RuntimeError


def km(a: float, b: float, c: float, d: float) -> float:
    p = math.pi / 180
    h = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def stations() -> list[dict]:
    """Active temperature sensors within MAX_KM of a river place, with the measure each reports."""
    doc = json.loads(get(f"{HYDRO}/id/stations.json?observedProperty=temperature&status=statusActive&_limit=10000"))
    places = []
    for f in SPOT_FILES:
        with (REPO / f).open(newline="") as fh:
            places += [(float(r["lat"]), float(r["lon"])) for r in csv.DictReader(fh) if r.get("kind") == "river"]
    out = []
    for s in doc.get("items") or []:
        la, lo = s.get("lat"), s.get("long")
        ms = [m["@id"].rsplit("/", 1)[-1] for m in s.get("measures") or [] if "-temp-" in m.get("@id", "")]
        if not isinstance(la, (int, float)) or not isinstance(lo, (int, float)) or not ms:
            continue
        if any(km(la, lo, a, b) <= MAX_KM for a, b in places):
            out.append({"id": s.get("stationReference") or s.get("notation"), "label": s.get("label"),
                        "opened": s.get("dateOpened"), "measure": ms[0]})
    return out


def readings(measure: str, first: int) -> dict[date, list[float]]:
    by: dict[date, list[float]] = defaultdict(list)
    for y in range(first, LAST_YEAR + 1):
        raw = get(f"{HYDRO}/data/readings.csv?measure={measure}&mineq-date={y}-01-01&max-date={y + 1}-01-01&_limit=100000")
        for row in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
            if row.get("quality") in DROP:
                continue
            try:
                v, d = float(row["value"]), date.fromisoformat(row["date"])
            except (KeyError, ValueError):
                continue
            if PLAUSIBLE[0] <= v <= PLAUSIBLE[1] and d.year == y:
                by[d].append(v)
        time.sleep(0.5)
    return by


def usual(by: dict[date, list[float]]) -> list[list | None]:
    """366 entries (1 January to 31 December, 29 February included): [p10, p50, p90, days, [years]] or None."""
    good = {d: v for d, v in by.items() if len(v) >= MIN_READINGS}
    out: list[list | None] = []
    for doy in range(366):
        vals: list[float] = []
        per_year: dict[int, int] = defaultdict(int)
        for y in sorted({d.year for d in good}):
            # The same calendar day in year y (29 February is 28 February in a year without one).
            centre = date(y, 1, 1) + timedelta(days=doy if _leap(y) or doy < 59 else doy - 1)
            days = [d for d in (centre + timedelta(days=off) for off in range(-WINDOW, WINDOW + 1)) if d in good]
            if len(days) >= MIN_DAYS:
                per_year[y] = len(days)
                for d in days:
                    vals += good[d]
        if len(per_year) < MIN_YEARS or len(vals) < 10:
            out.append(None)
            continue
        q = quantiles(vals, n=10, method="inclusive")
        out.append([round(q[0], 1), round(q[4], 1), round(q[8], 1), sum(per_year.values()), sorted(per_year)])
    return out


def _leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    doc = {"schema": "swimsignal.water-temp-usual", "version": "1", "made_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "source": f"{HYDRO}/data/readings.csv", "licence": "Open Government Licence v3.0",
           "rules": {"max_km": MAX_KM, "last_year": LAST_YEAR, "window_days": WINDOW, "min_readings_a_day": MIN_READINGS,
                     "min_days_a_year": MIN_DAYS, "min_years": MIN_YEARS, "dropped_quality": sorted(DROP),
                     "plausible_c": list(PLAUSIBLE), "percentiles": [10, 50, 90],
                     "entry": "[p10, p50, p90, days counted, years], index 0 = 1 January, 59 = 29 February"},
           "stations": {}}
    for s in stations():
        first = int(str(s.get("opened") or "2000")[:4])
        if first > LAST_YEAR - MIN_YEARS + 1:
            print(f"{s['id']} {s['label']}: opened {first}, too few years", file=sys.stderr)
            continue
        by = readings(s["measure"], first)
        days = usual(by)
        kept = sum(1 for x in days if x)
        print(f"{s['id']} {s['label']}: {sum(len(v) for v in by.values())} readings, {kept} days with a baseline",
              file=sys.stderr)
        if kept:
            doc["stations"][s["id"]] = {"label": s["label"], "measure": s["measure"], "days": days}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, separators=(",", ":"), sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
