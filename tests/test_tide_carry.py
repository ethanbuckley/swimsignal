"""tide-v2's carry rule (scripts/tide_times/carry.py): a time offset from other tide gauges, never the place's own."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "tide_times"))
import carry  # noqa: E402
import fetch_gauges  # noqa: E402

DONORS = {  # along a line of latitude 50: about 71.5 km a degree of longitude
    "a": {"lat": 50.0, "lon": 0.0, "setting": "harbour", "offset": -10.0},
    "b": {"lat": 50.0, "lon": 0.2, "setting": "estuary", "offset": -30.0},
    "c": {"lat": 50.0, "lon": 0.5, "setting": "open coast", "offset": 20.0},
}


def test_nearest_donor():
    off, used = carry.carried((50.0, 0.05), DONORS, "A")
    assert off == -10.0 and [k for k, _ in used] == ["a"]


def test_two_nearest_weighted_by_inverse_distance():
    off, used = carry.carried((50.0, 0.05), DONORS, "B")      # about 3.6 km from a, 10.7 km from b
    da, db = (d for _, d in used)
    assert [k for k, _ in used] == ["a", "b"]
    assert off == pytest.approx((-10 / da - 30 / db) / (1 / da + 1 / db), abs=0.2)


def test_coast_rule_skips_estuary_gauges():
    off, used = carry.carried((50.0, 0.05), DONORS, "C")
    assert [k for k, _ in used] == ["a", "c"]


def test_a_place_never_uses_its_own_gauge_and_nothing_beyond_50_km():
    off, used = carry.carried((50.0, 0.0), DONORS, "A", leave_out="a")
    assert [k for k, _ in used] == ["b"]
    assert carry.carried((50.0, 2.0), DONORS, "B") == (None, [])


def test_gap_days_never_overlap_the_blocks():
    gaps, seen = set(fetch_gauges.days(fetch_gauges.gap_blocks)), set(fetch_gauges.days())
    assert len(gaps) == 185 and not gaps & seen
