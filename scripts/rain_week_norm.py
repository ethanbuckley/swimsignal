"""The frozen file behind "Wetter than this week in 2023 to 2025" on the Rain tile (docs/DESIGN.md, "The week's rain
against the same weeks in 2023 to 2025", 19 December 2026; the check: docs/RAIN-NORM-CHECK-2026-12.md).

For each listed place whose 0.1 degree square has the cached archive rain for all of 2023, 2024 and 2025 (the shared
cache, read only, no request), the 25th and 75th percentiles of the 7-day totals ending within HALF_WINDOW days of each
date in those three years. Days are UTC days (hour-ending stamps 01:00 to 24:00), as the live-versus-archive check
used. Writes data/processed/rain_week_norm.v1.json; the build only reads that file.

    PYTHONPATH=src python scripts/rain_week_norm.py --cache /path/to/data/cache
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "rain_week_norm.v1.json"
CACHE_DIRS = ("rain", "rain_multi", "rain_nine")
YEARS = (2023, 2024, 2025)
HALF_WINDOW = 15
LOW, HIGH = 25, 75
MIN_REF = 60          # 7-day totals in a date's reference set; 3 whole years give 93
NAME = re.compile(r"archive_(-?\d+\.\d{3})_(-?\d+\.\d{3})_(\d{4})\.parquet$")


def cell_key(lat: float, lon: float) -> str:
    snap = lambda x: round(round(x / 0.1) * 0.1, 3) + 0.0
    return f"{snap(lat):.3f}_{snap(lon):.3f}"


def archive_files(cache: Path) -> dict[str, dict[int, Path]]:
    out: dict[str, dict[int, Path]] = defaultdict(dict)
    for d in CACHE_DIRS:
        for f in sorted((cache / d).glob("archive_*.parquet")):
            m = NAME.match(f.name)
            if m:
                out[f"{m.group(1)}_{m.group(2)}"].setdefault(int(m.group(3)), f)
    return out


def utc_days(files: list[Path]) -> pd.Series:
    """Daily totals of UTC days; a day short of 24 hours is NaN."""
    s = pd.concat([pd.read_parquet(f, columns=["time", "precip_mm"]).set_index("time")["precip_mm"] for f in files])
    s = s[~s.index.duplicated()].sort_index()
    day = (pd.DatetimeIndex(s.index) - pd.Timedelta(minutes=1)).normalize()
    g = s.groupby(day)
    tot = g.sum(min_count=1)
    tot[g.count() < 24] = np.nan
    tot.index = tot.index.tz_localize(None) if tot.index.tz is not None else tot.index
    return tot


def doy365(d: date) -> int:
    """0 to 364 on a non-leap calendar; 29 February counts as 28 February."""
    if d.month == 2 and d.day == 29:
        d = d.replace(day=28)
    return (date(2001, d.month, d.day) - date(2001, 1, 1)).days


def cut_points(daily: pd.Series) -> tuple[list[float | None], list[float | None]]:
    """p25 and p75 for each non-leap day of the year, to 0.1 mm."""
    weeks = daily.asfreq("D").rolling(7, min_periods=7).sum()
    weeks = weeks[weeks.index.year.isin(YEARS)].dropna()
    k = np.array([doy365(d.date()) for d in weeks.index])
    v = weeks.to_numpy()
    lo, hi = [], []
    for day in range(365):
        dist = np.abs(k - day)
        dist = np.minimum(dist, 365 - dist)
        ref = v[dist <= HALF_WINDOW]
        if len(ref) < MIN_REF:
            lo.append(None)
            hi.append(None)
            continue
        a, b = np.percentile(ref, [LOW, HIGH])
        lo.append(round(float(a), 1))
        hi.append(round(float(b), 1))
    return lo, hi


def build(cache: Path) -> dict:
    files = archive_files(cache)
    places = [r for f in ("spots.csv", "spots-osm.csv") for r in csv.DictReader((ROOT / f).open(encoding="utf-8"))]
    cells: dict[str, dict] = {}
    skipped = 0
    for p in places:
        k = cell_key(float(p["lat"]), float(p["lon"]))
        held = files.get(k, {})
        if not all(y in held for y in YEARS):
            skipped += 1
            continue
        if k not in cells:
            daily = utc_days([held[y] for y in YEARS])
            whole = [int(daily[daily.index.year == y].notna().sum()) for y in YEARS]
            if min(whole) < 360:
                skipped += 1
                continue
            lo, hi = cut_points(daily)
            cells[k] = {"places": [], "p25": lo, "p75": hi}
        cells[k]["places"].append(p["id"])
    return {"schema": "swimsignal.rain-week-norm", "version": 1, "rule": "rain-week-2023-2025-v1",
            "years": list(YEARS), "half_window_days": HALF_WINDOW, "percentiles": [LOW, HIGH],
            "days": "UTC days; 7-day totals labelled by their last day; index 0 is 1 January, 29 February uses 28 February",
            "source": "Open-Meteo historical weather API (default model), cached; CC BY 4.0",
            "check": "docs/RAIN-NORM-CHECK-2026-12.md", "places": sum(len(c["places"]) for c in cells.values()),
            "places_without": skipped, "cells": dict(sorted(cells.items()))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, required=True, help="a data/cache folder, read only")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    doc = build(a.cache)
    a.out.write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{doc['places']} places in {len(doc['cells'])} squares; {doc['places_without']} without all three years")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

