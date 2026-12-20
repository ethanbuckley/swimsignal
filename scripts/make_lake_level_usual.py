"""The level each EA lake gauge has read at each time of year: data/processed/lake_level_usual.v1.json, frozen. Read by
water_season.py to put a lake place's level in its seasonal context (docs/DESIGN.md, "The lake level against the same
weeks in past years").

The gauges are those the build keeps as a lake's own (build_site.lake_gauge): on 20 December 2026 Far Sawrey
(Windermere), Brown Howe (Coniston Water), Glenridding and Pooley Bridge steamer piers (Ullswater) and Castle Howe
(Bassenthwaite Lake). Each one's daily lowest and highest qualified 15-minute level from the EA Hydrology API (OGL v3),
FIRST_YEAR to LAST_YEAR. LAST_YEAR is the last complete year, so no day of the year being compared is in its own
baseline. The live reading is the same gauge's 15-minute stage on the same datum (checked on 20 December 2026: 0.98 m
at Far Sawrey in both feeds at 16:30).

A day's level is the middle of its lowest and highest, for the EA's water day from 09:00 to 09:00 (water_day): a lake moves a few centimetres in a day, so this stands for a
reading at any hour. Days the EA marks Suspect or Missing, or with either value absent, are dropped. For each day of the
year, the window is the WINDOW days either side; a year counts with at least MIN_DAYS days in the window, and with at
least MIN_YEARS years the file keeps the 10th, 50th and 90th percentiles of the days' levels, the number of days and the
years. Otherwise that day has no baseline and the page says nothing.

Why from 2006: twenty complete years, recent enough that the lakes' outflows and the gauges are as they are now, and
enough years that one unusual year moves the range little. Pooley Bridge opened in 2012, so it has fewer.

    python -I scripts/make_lake_level_usual.py [--out PATH]

Two requests a gauge (its daily lowest and highest, about 1 MB of CSV each). No key or account.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
import urllib.request
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from statistics import quantiles

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "processed" / "lake_level_usual.v1.json"
HYDRO = "https://environment.data.gov.uk/hydrology"
HEAD = {"User-Agent": "swimsignal-lake-level-usual/1.0 (+https://swimsignal.co.uk/)"}
# The flood-monitoring id the build's river_state carries (its `measure` starts with it), the Hydrology station's
# measure prefix, and the name.
GAUGES = {
    "735225": ("f74528c6-fb85-4c47-87d4-0ebf597651fe", "Far Sawrey"),
    "737536": ("24808577-051b-4a4a-9b23-e0735fae51e7", "Brown Howe"),
    "761514": ("7bc81759-ea30-4673-bd86-f84928a84857", "Glenridding Steamer Pier"),
    "761595": ("e1685a6b-1185-42e7-ab6a-48d228d6446a", "Pooley Bridge Steamer Pier"),
    "751020": ("c0fe494a-f7e9-4d1c-8953-8d848894e4c0", "Castle Howe"),
}
FIRST_YEAR = 2006
LAST_YEAR = 2025
WINDOW = 15
MIN_DAYS = 10
MIN_YEARS = 5
DROP = {"Suspect", "Missing"}


def get(url: str) -> bytes:
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=180) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == 3:
                raise
            print(f"  retry after {e}", file=sys.stderr)
            time.sleep(5 * 2 ** i)
    raise RuntimeError


def water_day(stamp: str) -> date:
    """The EA's daily lowest and highest cover a water day from 09:00 to 09:00 GMT, and each row's `dateTime` is when
    the lowest or highest came, not the day it covers: the low of the day from 09:00 on 13 January 2024 came at 08:15
    on the 14th. A row belongs to the day that starts at or before its time (fixed after review, 20 December 2026:
    keying by `date` paired one day's low with another's high and lost about half the days)."""
    return (datetime.fromisoformat(stamp) - timedelta(hours=9)).date()


def parse(text: str) -> dict[date, float]:
    """{water day: value} from one series' CSV, FIRST_YEAR to LAST_YEAR, dropped qualities left out."""
    out: dict[date, float] = {}
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("quality") in DROP:
            continue
        try:
            d, v = water_day(row["dateTime"]), float(row["value"])
        except (KeyError, ValueError):
            continue
        if FIRST_YEAR <= d.year <= LAST_YEAR:
            out[d] = v
    return out


def daily(measure: str) -> dict[date, float]:
    """One series. The request runs to 2 January so the water day from 09:00 on 31 December is complete."""
    raw = get(f"{HYDRO}/data/readings.csv?measure={measure}&mineq-date={FIRST_YEAR}-01-01&max-date={LAST_YEAR + 1}-01-02"
              "&_limit=200000")
    return parse(raw.decode("utf-8"))


def levels(prefix: str) -> dict[date, float]:
    lo = daily(f"{prefix}-level-min-86400-m-qualified")
    time.sleep(0.5)
    hi = daily(f"{prefix}-level-max-86400-m-qualified")
    return {d: (lo[d] + hi[d]) / 2 for d in lo.keys() & hi.keys() if hi[d] >= lo[d]}


def _leap(y: int) -> bool:
    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def usual(by: dict[date, float]) -> list[list | None]:
    """366 entries (1 January to 31 December, 29 February included): [p10, p50, p90, days, [years]] or None."""
    out: list[list | None] = []
    years = sorted({d.year for d in by})
    for doy in range(366):
        vals: list[float] = []
        per_year: dict[int, int] = {}
        for y in years:
            centre = date(y, 1, 1) + timedelta(days=doy if _leap(y) or doy < 59 else doy - 1)
            got = [by[d] for d in (centre + timedelta(days=off) for off in range(-WINDOW, WINDOW + 1)) if d in by]
            if len(got) >= MIN_DAYS:
                per_year[y] = len(got)
                vals += got
        if len(per_year) < MIN_YEARS:
            out.append(None)
            continue
        q = quantiles(vals, n=10, method="inclusive")
        out.append([round(q[0], 3), round(q[4], 3), round(q[8], 3), sum(per_year.values()), sorted(per_year)])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    doc = {"schema": "swimsignal.lake-level-usual", "version": "1", "made_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "source": f"{HYDRO}/data/readings.csv", "licence": "Open Government Licence v3.0",
           "rules": {"first_year": FIRST_YEAR, "last_year": LAST_YEAR, "window_days": WINDOW, "min_days_a_year": MIN_DAYS,
                     "min_years": MIN_YEARS, "dropped_quality": sorted(DROP), "day_level": "middle of the day's lowest and highest",
                     "percentiles": [10, 50, 90],
                     "entry": "[p10, p50, p90 in metres, days counted, years], index 0 = 1 January, 59 = 29 February"},
           "stations": {}}
    for sid, (prefix, label) in GAUGES.items():
        by = levels(prefix)
        days = usual(by)
        print(f"{sid} {label}: {len(by)} days, {sum(1 for x in days if x)} days of the year with a baseline", file=sys.stderr)
        doc["stations"][sid] = {"label": label, "measure": prefix, "first": min(by).isoformat() if by else None,
                                "last": max(by).isoformat() if by else None, "days": days}
        time.sleep(0.5)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    print(f"wrote {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
