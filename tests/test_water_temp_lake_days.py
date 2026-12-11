"""scripts/water_temp_lake_days.py (docs/WATER-TEMP-LAKES-DAYS-2026-12.md): the stand-in forecast reads nothing after
the issue time, and the 7-day air and the lake value equal what water_temp.estimate_any gives a lake in winter."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

ld = pytest.importorskip("water_temp_lake_days")


def _air(days=45, start="2026-10-01"):
    idx = pd.date_range(pd.Timestamp(start, tz="UTC"), periods=24 * days, freq="h")
    t = np.arange(len(idx))
    return pd.Series(8 + 3 * np.sin(2 * np.pi * t / 24) - 0.05 * t / 24, index=idx)


def test_stand_in_never_reads_after_issue():
    s = _air()
    issue = pd.Timestamp("2026-10-20 05:00", tz="UTC")
    a = ld.stand_in(s, issue)
    s2 = s.copy()
    s2[s2.index > issue] += 50.0
    b = ld.stand_in(s2, issue)
    pd.testing.assert_series_equal(a, b)
    assert a[a.index <= issue].equals(s[s.index <= issue])
    # an hour after the issue repeats the same hour on the last day before it
    h = issue + pd.Timedelta(hours=30)
    assert a[h] == s[h - pd.Timedelta(hours=48)]


def test_a7_and_lake_value_match_estimate_any():
    from dipcast.model import water_temp as wt
    model = wt.load(ld.wd.MODEL_FILE, ld.wd.WINTER_FILE)
    s = _air(days=45)
    day = pd.Timestamp("2026-11-08")
    hourly = pd.DataFrame({"time": s.index, "air_c": s.to_numpy()})
    e = wt.estimate_any(model, hourly, day, "lake", lake_area_km2=0.4)
    a7 = ld.a7_days(model, s)[day]
    assert e["route"] == "lake_off_season"
    assert e["air_7d_c"] == round(a7, 1)
    assert e["temp_c"] == ld.shown(ld.lake_curve(model, a7, day.month))


def test_issue_table_lead0_with_full_day_equals_archive_when_air_is_periodic():
    from dipcast.model import water_temp as wt
    model = wt.load(ld.wd.MODEL_FILE, ld.wd.WINTER_FILE)
    idx = pd.date_range(pd.Timestamp("2026-10-01", tz="UTC"), periods=24 * 40, freq="h")
    s = pd.Series(7 + 2 * np.sin(2 * np.pi * np.arange(len(idx)) / 24), index=idx)   # the same every day
    D = pd.Timestamp("2026-10-25")   # the clocks change on 25 October: a 25-hour London day
    tab = ld.issue_table(model, s, [D])
    perfect = ld.a7_days(model, s)
    for j in ld.LEADS:
        assert tab[(D, j)] == pytest.approx(perfect[D + pd.Timedelta(days=j)], abs=1e-9)
