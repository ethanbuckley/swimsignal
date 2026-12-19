"""UPSTREAM-1 helpers (scripts/upstream_one.py): delay, the development-only guard, events and the four measures."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import upstream_one as U  # noqa: E402

T0 = pd.Timestamp("2016-01-01", tz="UTC")


def ts(h):
    return T0 + pd.Timedelta(hours=h)


def test_build_gaps_and_since_last_build():
    starts = [ts(0), ts(1), ts(5)]
    assert list(U.build_gaps(starts)) == [1.0, 4.0]
    s = U.since_last_build(starts, ts(0), ts(6), step_min=60)
    assert list(s) == [0.0, 0.0, 1.0, 2.0, 3.0, 0.0]


def test_delay_rounds_up_to_quarter_hour():
    assert U.delay_h(0.6, 0.9) == 1.5
    assert U.delay_h(0.61, 0.9) == 1.75
    assert U.delay_h(1.0, 1.0) == 2.0


@pytest.mark.parametrize("params", [
    {"mineq-date": "2019-10-01", "max-date": "2020-10-02"},
    {"mineq-date": "2020-10-01", "max-date": "2021-10-01"},
    {"mineq-date": "2014-10-01", "max-date": "2015-10-01"},
    {"latest": ""},
])
def test_guard_refuses_anything_outside_development(params):
    with pytest.raises(SystemExit):
        U.guard_dev_only("https://environment.data.gov.uk/hydrology/id/measures/x/readings.csv", params)


def test_guard_allows_development_years_and_non_readings():
    U.guard_dev_only("https://environment.data.gov.uk/hydrology/id/measures/x/readings.csv",
                     {"mineq-date": "2019-10-01", "max-date": "2020-10-01"})
    U.guard_dev_only("https://environment.data.gov.uk/flood-monitoring/id/stations/F1902", {})


def series(points, hours=200):
    """A flat 15-minute series with steps up at the given hours: {hour: level after the step}."""
    idx = pd.date_range(T0, T0 + pd.Timedelta(hours=hours), freq="15min", inclusive="left")
    s = pd.Series(0.0, index=idx)
    for h, v in points.items():
        s[s.index >= ts(h)] = v
    return s


def test_onsets_one_per_48h():
    s = series({10: 1.0, 20: 2.0, 80: 3.0})
    assert U.onsets(s, rng=1.0) == [ts(10), ts(80)]
    assert U.onsets(s, rng=0) == []


def test_match_flags_nearest_before_within_window():
    assert U.match_flags([ts(50)], [ts(10), ts(45), ts(55)]) == [ts(45)]
    assert U.match_flags([ts(50)], [ts(5)]) == [None]


def test_score_pair_measures():
    spot = [ts(20), ts(100)]
    up = [ts(14), ts(150)]       # 6 h before the first rise; the second flag has no rise after it
    persist = pd.DatetimeIndex([ts(20), ts(100)])
    m = U.score_pair(spot, up, persist, n_h=6.0, d_h=2.0)
    # rise 1: upstream available at 16, comparator at 22: 6 h extra, hit, lag 6 within the band
    # rise 2: no upstream flag within 36 h: extra 0, not a hit
    assert m["median_extra_h"] == 3.0
    assert m["hit_rate"] == 0.5
    assert m["false_alarm_rate"] == 0.5
    assert m["lag_honesty"] == 1.0


def test_false_alarms_skip_flags_without_spot_readings():
    m = U.score_pair([ts(20)], [ts(14), ts(150)], pd.DatetimeIndex([ts(20)]), 6.0, 2.0,
                     covered=lambda f: f < ts(50))
    assert m["flags"] == 1 and m["false_alarm_rate"] == 0.0


def test_storm_blocks_and_bootstrap():
    ids = U.storm_ids([ts(0), ts(10), ts(100), ts(5)])
    assert ids[0] == ids[1] == ids[3] != ids[2]
    ci = U.boot_median_ci([1, 2, 3, 4], [0, 0, 1, 1], n=200)
    assert ci[0] <= 2.5 <= ci[1]
    assert U.boot_median_ci([1], [0]) is None


def test_passes_needs_all_four():
    good = {"median_extra_h": 1.5, "hit_rate": 0.6, "false_alarm_rate": 0.2, "lag_honesty": 0.7}
    assert U.passes(good, (0.2, 2.0))
    assert not U.passes(good, (-0.1, 2.0))
    assert not U.passes({**good, "false_alarm_rate": 0.4}, (0.2, 2.0))


def test_choose_pair_follows_the_frozen_rule():
    c = pd.DataFrame({"up": ["A", "B", "C", "D"], "same_name": [True, True, False, True],
                      "along_km": [2.0, 10.0, 4.0, 5.0], "area_ratio": [0.9, 0.5, 0.9, 0.1]})
    assert U.choose_pair(c, lambda r: True)["up"] == "B"
    assert U.choose_pair(c, lambda r: r != "B") is None


def test_to_grid_drops_bad_quality_and_test_years():
    df = pd.DataFrame({"dateTime": ["2016-01-01T00:00:00", "2016-01-01T00:15:00", "2020-10-01T00:00:00"],
                       "value": ["1.0", "2.0", "3.0"], "quality": ["Good", "Suspect", "Good"]})
    s = U.to_grid(df)
    assert s[T0] == 1.0 and np.isnan(s[ts(0.25)]) and s.index.max() < U.TEST_START


def test_managed_by_label():
    assert U.managed("Teddington Lock") and U.managed("Barton Mills Sluice")
    assert not U.managed("Ilkley")
