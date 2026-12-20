"""rain_week.py and scripts/rain_week_norm.py: the week against the same weeks in 2023 to 2025. Offline; the norm
builder reads made-up files in a temporary folder."""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import rain_week

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rain_week_norm", ROOT / "scripts" / "rain_week_norm.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def _days(vals, today="2026-12-19"):
    t = date.fromisoformat(today)
    out = [{"date": (pd.Timestamp(t) - pd.Timedelta(days=7 - k)).date().isoformat(), "fallen": v} for k, v in enumerate(vals)]
    return out + [{"date": today, "fallen": 1.0, "ahead": 2.0}, {"date": "2026-12-20", "ahead": 3.0}]


def _doc(lo=5.0, hi=12.0, key="51.800_-1.300"):
    return {"years": [2023, 2024, 2025], "cells": {key: {"places": ["a"], "p25": [lo] * 365, "p75": [hi] * 365}}}


def test_past7_is_the_tiles_week():
    mm, last = rain_week.past7(_days([1, 2, 3, 0, 0, 4, 5.5]))
    assert mm == 15.5 and last == "2026-12-18"
    assert rain_week.past7(_days([1, None, 3, 0, 0, 4, 5]))[0] is None


def test_words_and_edges():
    d = _days([1, 2, 3, 0, 0, 4, 5.5])          # 15.5 mm
    w = rain_week.compare(51.76, -1.26, d, _doc())
    assert w["word"] == "wetter" and w["years"] == [2023, 2025] and w["to"] == "2026-12-18" and w["from"] == "2026-12-12"
    assert rain_week.compare(51.76, -1.26, d, _doc(16, 20))["word"] == "drier"
    assert rain_week.compare(51.76, -1.26, d, _doc(15.5, 15.5))["word"] == "same"   # on a cut-point is the middle
    assert rain_week.compare(54.5, -2.9, d, _doc()) is None                         # a square without all three years
    assert rain_week.compare(51.76, -1.26, _days([1, None, 3, 0, 0, 4, 5]), _doc()) is None


def test_leap_day_uses_28_february():
    assert rain_week.doy365(date(2024, 2, 29)) == rain_week.doy365(date(2023, 2, 28)) == 58
    assert rain_week.doy365(date(2024, 12, 31)) == 364
    assert builder.doy365(date(2024, 3, 1)) == rain_week.doy365(date(2025, 3, 1))


def test_builder_needs_all_three_years(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    (cache / "rain").mkdir(parents=True)
    rng = np.random.default_rng(1)
    for y in (2023, 2024, 2025):
        t = pd.date_range(f"{y}-01-01 01:00", f"{y + 1}-01-01 00:00", freq="h", tz="UTC")
        df = pd.DataFrame({"cell_lat": 51.8, "cell_lon": -1.3, "time": t.astype("datetime64[us, UTC]"),
                           "precip_mm": np.round(rng.gamma(0.3, 1.0, len(t)), 1)})
        df.to_parquet(cache / "rain" / f"archive_51.800_-1.300_{y}.parquet", index=False)
    (cache / "rain" / "archive_54.500_-2.900_2024.parquet").write_bytes(b"")   # one year only: never read
    spots = tmp_path / "root"
    spots.mkdir()
    (spots / "spots.csv").write_text("id,name,lat,lon\na,A,51.76,-1.26\nb,B,54.5,-2.9\n", encoding="utf-8")
    (spots / "spots-osm.csv").write_text("id,name,lat,lon\n", encoding="utf-8")
    monkeypatch.setattr(builder, "ROOT", spots)
    doc = builder.build(cache)
    assert doc["places"] == 1 and doc["places_without"] == 1
    c = doc["cells"]["51.800_-1.300"]
    assert len(c["p25"]) == len(c["p75"]) == 365
    assert all(lo <= hi for lo, hi in zip(c["p25"], c["p75"]))


def test_committed_norm_file():
    doc = json.loads(rain_week.NORM_FILE.read_text(encoding="utf-8"))
    assert doc["years"] == [2023, 2024, 2025] and doc["percentiles"] == [25, 75]
    assert doc["places"] == 79
    for c in doc["cells"].values():
        assert len(c["p25"]) == 365 and all(v is not None for v in c["p25"] + c["p75"])
