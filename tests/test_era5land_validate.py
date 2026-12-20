"""The ERA5-Land norm check (scripts/era5land/validate_norm.py) on made-up series: day labels, the 28-year rule, the
classes and the gauge's leave-one-year-out norm. Sends nothing."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1] / "scripts" / "era5land"
sys.modules.pop("fetch", None)
spec = importlib.util.spec_from_file_location("era5land_validate_norm", HERE / "validate_norm.py")
v = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = v
spec.loader.exec_module(v)


def series(start, end, mm=1.0):
    idx = pd.date_range(start, end, freq="h", tz="UTC")
    return pd.Series(mm, index=idx)


def test_utc_days_take_the_hours_ending_01_to_24():
    d = v.days(series("2020-01-01 01:00", "2020-01-03 00:00"))
    assert d.loc["2020-01-01"] == 24.0 and d.loc["2020-01-02"] == 24.0


def test_ea_days_end_at_0900_and_carry_the_end_date():
    d = v.days(series("2020-01-01 10:00", "2020-01-03 09:00"), 9)
    assert list(d.index.strftime("%Y-%m-%d")) == ["2020-01-02", "2020-01-03"] and (d == 24.0).all()


def test_a_missing_hour_leaves_the_day_without_a_total():
    s = series("2020-01-01 01:00", "2020-01-02 00:00")
    s.iloc[5] = np.nan
    assert np.isnan(v.days(s).loc["2020-01-01"])


def test_fewer_than_28_good_years_gives_no_norm():
    h = series("1991-01-01 01:00", "2017-12-31 23:00")
    assert len(v.good_years(h)) == 27 and v.cut_points(v.weeks(v.days(h)), v.good_years(h)) is None


def test_classes_against_the_cut_points():
    rng = np.random.default_rng(1)
    idx = pd.date_range("1991-01-01 01:00", "2021-01-01 00:00", freq="h", tz="UTC")
    h = pd.Series(rng.gamma(0.3, 0.5, len(idx)), index=idx)
    cut = v.cut_points(v.weeks(v.days(h)), v.good_years(h))
    t = pd.Timestamp("2021-06-15")
    lo, hi = cut.loc[t.dayofyear]
    assert lo < hi
    assert v.klass(lo - 1, cut, t) == "drier" and v.klass(hi + 1, cut, t) == "wetter" and v.klass((lo + hi) / 2, cut, t) == "same"


def test_the_gauge_norm_leaves_its_own_year_out():
    idx = pd.date_range("2000-01-01", "2012-12-31", freq="D")
    w = pd.Series(10.0, index=idx)
    w[w.index.year == 2012] = 50.0
    assert v.gauge_class(w, pd.Timestamp("2012-06-01")) == "wetter"
    assert v.gauge_class(w[w.index.year >= 2003], pd.Timestamp("2012-06-01")) is None   # 9 other years
