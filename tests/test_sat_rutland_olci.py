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
