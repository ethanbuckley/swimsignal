"""WATER-TEMP-SUMMER offset age check (docs/WATER-TEMP-SUMMER-2026-12.md): pure parts of
scripts/water_temp_offset_age.py on made-up rows. Fast: no private file."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import water_temp_days as wd  # noqa: E402
import water_temp_offset_age as t  # noqa: E402


def _tr():
    return pd.DataFrame({"point": ["a"] * 4 + ["b"] * 2,
                         "year": [2005, 2012, 2015, 2020, 2010, 2011],
                         "date": pd.to_datetime(["2005-07-01", "2012-07-01", "2015-07-01", "2020-07-01",
                                                 "2010-07-01", "2011-07-01"]),
                         "res": [1.0, 3.0, -1.0, -3.0, 2.0, 2.0]})


def test_fit_offsets_keeps_years_and_fixed_k():
    o = t.fit_offsets(_tr(), k=1.0, last_year=2012)
    assert o["a"] == pytest.approx((1 + 3) / (2 + 1))
    assert o["b"] == pytest.approx(4 / 3)
    o22 = t.fit_offsets(_tr(), k=1.0, last_year=2022)
    assert o22["a"] == pytest.approx(0 / 5)


def test_recent_offsets_take_the_latest_n_rows():
    o = t.recent_offsets(_tr(), pd.Series({"a": 2, "b": 1}), k=1.0)
    assert o["a"] == pytest.approx((-1 - 3) / 3)   # 2015 and 2020
    assert o["b"] == pytest.approx(2 / 2)          # 2011 only


def test_band_label_inclusive():
    lab = t.band_label(pd.Series([10, 11, 13, 14, 16, 17, 25, 26]), t.O12_BANDS)
    assert lab.tolist() == [None, "11-13", "11-13", "14-16", "14-16", "17-25", "17-25", None]


def test_boot_rmse_matches_two_way_draws():
    rng = np.random.default_rng(1)
    n = 400
    groups = pd.Series(rng.integers(0, 40, n)).astype(str)
    blocks = pd.Series(rng.integers(0, 12, n)).astype(str)
    live = rng.normal(0.3, 1.5, n)
    cand = live * 0.8
    mine = t.boot_rmse(groups, blocks, {"cand": cand, "live": live}, (("cand", "live"),), draws=200, seed=7)
    ref = wd.two_way(groups, blocks, {"cand": cand, "live": live}, {"cand": "live"}, draws=200, seed=7)
    for key in ("rmse_diff", "lo", "hi"):
        assert mine["cand-live"][key] == pytest.approx(ref["cand-live"][key])
    assert mine["live"]["rmse_lo"] == pytest.approx(ref["live"]["rmse_lo"])


def test_still_helps_and_age_limit():
    assert t.still_helps({"verdict": "too few to judge"}) is None
    assert t.still_helps({"stats": {"o12-live": {"hi": -0.05}}}) is True
    assert t.still_helps({"stats": {"o12-live": {"hi": -0.04}}}) is False
    assert t.age_limit({"11-13": True, "14-16": True, "17-25": False}) == 16
    assert t.age_limit({"11-13": True, "14-16": None, "17-25": True}) == 13
    assert t.age_limit({"11-13": True, "14-16": True, "17-25": True}) == 25
    assert t.age_limit({"11-13": False, "14-16": True, "17-25": True}) is None


def test_per_point_share_lowered():
    d = pd.DataFrame({"point": ["a"] * 5 + ["b"] * 5 + ["c"] * 2})
    live = np.array([2.0] * 5 + [1.0] * 5 + [9.0] * 2)
    arm = np.array([1.0] * 5 + [1.5] * 5 + [0.0] * 2)
    r = t.per_point(d, {"live": live, "o12": arm}, min_rows=5)
    assert r["points"] == 2                       # c has too few rows
    assert r["o12"]["share_lowered"] == pytest.approx(0.5)
    assert r["o12"]["median_rmse_change"] == pytest.approx(np.median([-1.0, 0.5]))


def test_gap_curve():
    c = t.gap_curve(pd.Series([11, 11, 12]), np.array([2.0, 2.0, 1.0]), np.array([1.0, 1.0, 1.0]))
    assert c[11] == {"rows": 2, "live": 2.0, "arm": 1.0, "diff": -1.0}
    assert c[12]["diff"] == 0.0
