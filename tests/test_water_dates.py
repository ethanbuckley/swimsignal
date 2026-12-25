"""The line under a place's water temperature (src/dipcast/water_dates.py). No network."""
from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

from dipcast import water_dates as wd

NOW = datetime(2026, 12, 23, 9, 0, tzinfo=ZoneInfo("Europe/London"))


def test_the_file_covers_places_with_their_own_samples() -> None:
    data = json.loads(wd.FILE.read_text())
    assert len(data["places"]) == 98
    for spot, p in data["places"].items():
        assert len(p["low"]) == len(p["high"]) == len(data["weeks"]), spot
        assert all(lo <= hi for lo, hi in zip(p["low"], p["high"])), spot
        assert p["years"][0] >= 2005 and p["years"][1] <= 2025, spot


def test_at_day_is_a_straight_line_and_wraps() -> None:
    weeks, values = [4, 11, 361], [1.0, 2.0, 9.0]
    assert wd.at_day(weeks, values, 4) == 1.0
    assert wd.at_day(weeks, values, 7.5) == 1.5
    assert wd.at_day(weeks, values, 365) == 5.0
    assert wd.at_day(weeks, values, 0) == 5.0


def test_attach_gives_todays_range_and_leaves_the_sensor_tile_alone() -> None:
    results = [{"id": "bw-ukd1203-45700"}, {"id": "bw-uke4100-08901", "water_season": {"x": 1}}, {"id": "no-such-place"}]
    assert wd.attach(results, NOW) == 1
    got = results[0]["water_dates"]
    assert got["day"] == "2026-12-23" and got["low"] <= got["high"] and got["ukceh"] is True
    assert "water_dates" not in results[1] and "water_dates" not in results[2]


def test_a_missing_file_stops_nothing(tmp_path) -> None:
    assert wd.attach([{"id": "bw-ukd1203-45700"}], NOW, tmp_path / "none.json") == 0
