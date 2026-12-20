"""SAT-RUTLAND pure pieces (docs/SAT-RUTLAND-OLCI-2026-12.md)."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "sat_rutland_olci"))
import olci  # noqa: E402


def test_tie_interp_linear_between_tie_points():
    tie = np.array([[0.0, 64.0, 128.0], [10.0, 10.0, 10.0]])
    got = olci.tie_interp(tie, np.array([0, 32, 64, 96, 128]))
    assert got[0].tolist() == [0, 32, 64, 96, 128] and got[1].tolist() == [10] * 5


def test_flags_by_name_and_missing_listed():
    bits, missing = olci.flag_bits([1, 2, 4, 8], "INVALID WATER LAND CLOUD", ("INVALID", "LAND", "CLOUD", "ADJAC"))
    assert bits == 1 | 4 | 8 and missing == ["ADJAC"]
    q = np.array([0, 2, 4, 2 | 8], dtype=np.uint64)
    assert olci.valid(q, bits).tolist() == [True, True, False, False]


def test_adds_uses_the_day_before_and_after():
    o = {date(2026, 6, 1), date(2026, 6, 5), date(2026, 6, 10)}
    s = {date(2026, 6, 2), date(2026, 6, 10)}
    assert olci.adds(o, s) == [date(2026, 6, 5)]


def test_s2_days_clear_share_and_period():
    series = [{"date": "2026-05-31", "clear_core": 10, "n_core": 10, "ndci": 0.1},
              {"date": "2026-06-01", "clear_core": 8, "n_core": 10, "ndci": 0.2},
              {"date": "2026-06-02", "clear_core": 7, "n_core": 10, "ndci": 0.3},
              {"date": "2026-08-31", "clear_core": 10, "n_core": 10, "ndci": 0.4}]
    assert olci.s2_days(series) == {date(2026, 6, 1): 0.2, date(2026, 8, 31): 0.4}


def test_spearman_ranks():
    assert abs(olci.spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1) < 1e-12
    assert abs(olci.spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1) < 1e-12


def test_hosts_are_limited():
    import rangefile
    assert rangefile.ALLOWED == ("https://sentinel3euwest.blob.core.windows.net/", "https://planetarycomputer.microsoft.com/")


def test_scalar_reads_one_element_attributes():
    assert olci.scalar(np.array([1e-6])) == 1e-6 and olci.scalar(None, 1.0) == 1.0 and olci.scalar(2) == 2.0


def test_window_from_nearest_tie_point_even_when_none_is_inside():
    from shapely.geometry import box
    lat = np.repeat(np.linspace(52.0, 53.0, 101)[:, None], 5, axis=1)
    lon = np.repeat(np.array([-1.0, -0.8, -0.6, -0.4, -0.2])[None, :], 101, axis=0)
    w = olci.window(lat, lon, box(-0.66, 52.62, -0.58, 52.68), rows_half=5)
    assert w is not None and w[0] <= 65 <= w[1] and w[2] == 64 and w[3] == 3 * 64 + 1
    assert olci.window(lat, lon, box(5.0, 40.0, 5.1, 40.1)) is None


def test_a1_drops_land_and_needs_inland_water():
    masks, names = [1, 2, 4, 8], "LAND INLAND_WATER CLOUD ADJAC"
    q = np.array([1 | 2, 1, 1 | 2 | 4, 2, 0], dtype=np.uint64)
    assert olci.valid_a1(q, masks, names).tolist() == [True, False, False, True, False]
    bits, _ = olci.flag_bits(masks, names)
    assert not olci.valid(q, bits)[0]  # the stated rule rejects inland water flagged LAND


def test_outcome_counts_days_and_pairs():
    read = [{"datetime": "2026-06-05T10:00", "v": 5}, {"datetime": "2026-06-09T10:00", "v": 6},
            {"datetime": "2026-06-20T10:00", "v": 3}]
    s2 = {date(2026, 6, 9): 0.1}
    refl = [{"rule": "a1", "date": "2026-06-09", "n": 6, "ndci_olci": 0.2}]
    res = olci.outcome(read, "v", s2, refl, "a1")
    assert res["olci_usable_days"] == ["2026-06-05", "2026-06-09"]
    assert res["olci_days_without_s2_within_a_day"] == ["2026-06-05"] and res["pairs"] == 1
    assert res["spearman_s2_vs_olci_ndci"] is None and res["outcome"].startswith("adds days, agreement weak")
