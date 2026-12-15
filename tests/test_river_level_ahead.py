"""RIVER-LEVEL-AHEAD (scripts/river_level_ahead): the pieces the backtest rests on, on made-up rows."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "river_level_ahead"))
import model  # noqa: E402


def test_bands_match_the_tile():
    # flows.RiverState.label: low < 0.15 <= usual < 0.6 <= high < 1.0 <= very high
    assert list(model.band(np.array([0.0, 0.149, 0.15, 0.59, 0.6, 0.99, 1.0, 3.0]))) == [0, 0, 1, 1, 2, 2, 3, 3]


def test_level_now_is_the_last_reading_before_the_cut_and_not_older_than_allowed():
    t = pd.to_datetime(["2025-03-01 03:00", "2025-03-01 04:45", "2025-03-01 05:15"], utc=True)
    lv = pd.Series([1.0, 2.0, 9.0], index=t)
    when = pd.DatetimeIndex(pd.to_datetime(["2025-03-01 05:00", "2025-03-02 05:00"], utc=True))
    got = model.at_or_before(lv, when, 24)
    assert got[0] == 2.0            # 05:15 is after the cut
    assert got[1] == 9.0            # within 24 h
    got = model.at_or_before(lv, pd.DatetimeIndex(pd.to_datetime(["2025-03-03 06:00"], utc=True)), 24)
    assert np.isnan(got[0])         # the last reading is over 24 h old


def test_a_day_of_rain_needs_twenty_hours():
    t = pd.date_range("2025-01-01", periods=48, freq="h", tz="UTC")
    v = pd.Series(1.0, index=t)
    v.iloc[24:29] = np.nan          # day two keeps 19 hours
    s = model.day_sum(v)
    assert s.iloc[0] == 24.0
    assert np.isnan(s.iloc[1])


def test_climatology_uses_only_its_years_and_wraps_the_year_end():
    days = pd.date_range("2019-01-01", "2026-12-31", freq="D")
    daily = pd.Series(np.where(days.year >= 2025, 100.0, 1.0), index=days)
    daily[(days.year < 2025) & (days.dayofyear <= 10)] = 2.0
    c = model.climatology(daily)
    # 31 Jan 2025 is inside the window, but one day in ~120 does not move a median
    assert c[200] == 1.0
    assert c[365] == 1.0 or c[365] == 2.0
    assert c[1] == 2.0 or c[1] == 1.0
    assert not c.isna().any()


def test_features_never_include_a_later_days_rain():
    for k in model.LEADS:
        f = model.feats(k)
        assert all(int(x[3:]) <= k for x in f if x.startswith("f_d"))
        assert "target_m" not in f and "delta_idx" not in f and "clim_m" not in f
