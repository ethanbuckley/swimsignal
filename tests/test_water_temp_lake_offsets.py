"""LAKE-TEMP L1 (docs/WATER-TEMP-LAKES-OFFSET-2026-12.md): the pure parts of scripts/water_temp_lake_offsets.py on
made-up rows. Fast: no request, no private file."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import water_temp_lake_offsets as t  # noqa: E402


def test_shown_rounds_to_a_whole_degree_not_below_zero():
    assert t.shown([-0.6, 0.4, 2.5, 3.51]).tolist() == [0.0, 0.0, 2.0, 4.0]


def test_freeze_cannot_see_readings_after_the_offset_years():
    d = pd.DataFrame({"year": [2021, 2022, 2023, 2026], "temp": [10.0, 11.0, 12.0, 13.0]})
    m = t.mask_truth_after(d, 2022)
    assert m["temp"].tolist()[:2] == [10.0, 11.0] and m["temp"].iloc[2:].isna().all()
    assert d["temp"].notna().all()   # the input is not changed


def test_lake_offsets_follow_c1s_shrinkage():
    o = t.lake_offsets(pd.Series(["a", "a", "b"]), pd.Series([2.0, 2.0, 3.0]), k=2.0)
    assert o == {"a": pytest.approx(1.0), "b": pytest.approx(1.0)}


def test_apply_leaves_a_lake_with_no_offset_unchanged():
    out = t.apply(pd.Series(["a", "z"]), [15.0, 15.0], {"a": 1.5})
    assert out.tolist() == [13.5, 15.0]


def test_other_point_offset_leaves_out_the_rows_own_point():
    sums = t.lake_point_sums(pd.Series(["L", "L", "L", "M"]), pd.Series(["p", "p", "q", "r"]),
                             pd.Series([1.0, 1.0, 4.0, 2.0]))
    assert sums == {"L": {"p": [2.0, 2], "q": [4.0, 1]}, "M": {"r": [2.0, 1]}}
    assert t.other_point_offset(sums, "L", "p", k=1.0) == pytest.approx(4.0 / 2)    # q only
    assert t.other_point_offset(sums, "L", "new", k=1.0) == pytest.approx(6.0 / 4)  # a point with no rows: all of L
    assert np.isnan(t.other_point_offset(sums, "M", "r", k=1.0))                    # no other point
    assert np.isnan(t.other_point_offset(sums, "Z", "x", k=1.0))                    # no lake


def _lakes(drift: float, n_lakes=60, n_rows=20, seed=1):
    """Each lake has an offset; with drift, its second half of rows has an unrelated one."""
    rng = np.random.default_rng(seed)
    a, b = rng.normal(0, 1, n_lakes), rng.normal(0, 1, n_lakes)
    lake, date, res = [], [], []
    for i in range(n_lakes):
        for j in range(n_rows):
            later = j >= n_rows // 2
            off = (1 - drift) * a[i] + drift * b[i] if later else a[i]
            lake.append(f"L{i}")
            date.append(pd.Timestamp("2000-05-01") + pd.Timedelta(days=30 * j))
            res.append(off + rng.normal(0, 0.3))
    return pd.Series(lake), pd.Series(date), pd.Series(res)


def test_halves_tell_a_lasting_offset_from_a_drifting_one():
    lake, date, res = _lakes(drift=0.0)
    alt, chrono = t.halves(lake, date, res, "alternate"), t.halves(lake, date, res, "chrono")
    assert alt["corr"] > 0.9 and chrono["corr"] > 0.9 and chrono["share"] > 0.8
    lake, date, res = _lakes(drift=1.0)
    alt, chrono = t.halves(lake, date, res, "alternate"), t.halves(lake, date, res, "chrono")
    assert alt["corr"] > 0.8 and abs(chrono["corr"]) < 0.4


def test_halves_put_an_odd_row_in_the_later_half_and_skip_small_lakes():
    lake = pd.Series(["A"] * 11 + ["B"] * 3)
    date = pd.Series(pd.date_range("2001-05-01", periods=14, freq="D"))
    res = pd.Series([0.0] * 5 + [1.0] * 6 + [9.0] * 3)
    h = t.halves(lake, date, res, "chrono", min_n=10)
    assert h["lakes"] == 1 and h["means"] == {}   # under 3 lakes: no correlation, no means
    three = pd.Series(["A"] * 11 + ["C"] * 10 + ["D"] * 10)
    r3 = pd.Series([0.0] * 5 + [1.0] * 6 + [2.0] * 10 + [3.0] * 10)
    d3 = pd.Series(list(pd.date_range("2001-05-01", periods=11)) + list(pd.date_range("2001-05-01", periods=10)) * 2)
    assert t.halves(three, d3, r3, "chrono")["means"]["A"] == [0.0, 1.0]   # 5 earlier rows, 6 later
    with pytest.raises(ValueError):
        t.halves(lake, date, res, "random")


def test_verdict_needs_both_conditions_and_large_lakes_when_judged():
    good = {"cand-live": {"hi": -0.06}, "cand": {"g90_hi": 2.9}}
    assert t.verdict(good, None)["passes"] is True
    assert t.verdict(good, {"cand": {"g90_hi": 3.1}})["passes"] is False
    assert t.verdict({"cand-live": {"hi": -0.04}, "cand": {"g90_hi": 2.0}}, None)["passes"] is False


def test_size_band():
    assert t.size_band(pd.Series([0.2, 1.0, np.nan])).tolist() == ["under 1 km2", "1 km2 and over", "unknown"]
