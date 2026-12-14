"""WATER-TEMP-SUMMER distance check (docs/WATER-TEMP-SUMMER-2026-12.md): pure parts of
scripts/water_temp_offset_distance.py on made-up points. Fast: no private file."""

import sys
from pathlib import Path

import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import water_temp_offset_distance as t  # noqa: E402


def test_km_between_is_about_right():
    assert t.km_between(52.0, -1.0, 52.009, -1.0) == pytest.approx(1.0, rel=0.01)
    assert t.km_between(52.0, -1.0, 52.0, -1.0146) == pytest.approx(1.0, rel=0.02)


def test_donors_nearest_in_band_same_group_only():
    pts = pd.DataFrame({"point": ["a", "b", "c", "d"], "group": ["g", "g", "g", "h"],
                        "lat": [52.0, 52.003, 52.0135, 52.003], "lon": [-1.0, -1.0, -1.0, -1.0]})
    d = t.donors(pts, {"b": 1.0, "c": 2.0, "d": 3.0})
    a = d[d["point"] == "a"].set_index("band")
    assert a.loc["0.25-0.5 km", "donor"] == "b"          # about 0.33 km
    assert a.loc["1.0-2.0 km", "donor"] == "c"           # about 1.5 km
    assert "d" not in set(d["donor"][d["point"] == "a"])  # another group
    assert not ((d["point"] == d["donor"]).any())


def test_river_key():
    assert t.river_key("river:river test:00A386C4") == "river test"
    assert t.river_key("pt:NE-SSN1025") is None


def test_spot_coverage_counts_same_river_and_any():
    spots = pd.DataFrame({"lat": [52.0, 53.0], "lon": [-1.0, -1.0], "river": ["River Test", "River Exe"]})
    pts = pd.DataFrame({"point": ["a", "b"], "group": ["river:river test:x", "river:river avon:y"],
                        "lat": [52.0003, 53.0003], "lon": [-1.0, -1.0]})
    c = t.spot_coverage(spots, pts, {"a": 1.0, "b": 1.0}, (0.05,))
    assert c == {"river_spots": 2, "same_river_within_50_m": 1, "any_within_50_m": 2}
