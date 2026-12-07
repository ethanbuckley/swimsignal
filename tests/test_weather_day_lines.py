"""Thunder, UV and the lake's sheltered shore (7 Dec 2026; docs/DESIGN.md, "Thunder, UV and the sheltered shore").

The three ride on the daily weather request the build already makes (build_site.attach_weather): eight daily variables
over five days still weigh one Open-Meteo call a location. The shore is geometry on the lake outlines the map's clicks
use (build_site.lake_fetch), read from a file, with no request. All on fixtures: no network.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from shapely.geometry import Polygon

from dipcast.ingest import rainfall

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as bs  # noqa: E402


@pytest.fixture
def ledger(monkeypatch, tmp_path):
    monkeypatch.setattr(rainfall, "CACHE", tmp_path)
    return tmp_path


def test_eight_daily_variables_still_weigh_one_call_a_location():
    names = bs.WEATHER_DAILY.split(",")
    assert len(names) == 8 and {"weather_code", "uv_index_max", "wind_direction_10m_dominant"} <= set(names)
    # Open-Meteo's rule: max(1, v/10, v/10 x days/14) a location. 8/10 x 5/14 = 0.29, so 1.
    assert rainfall.call_weight(1, bs.config.FORECAST_DAYS, len(names)) == 1.0
    assert rainfall.call_weight(50, bs.config.FORECAST_DAYS, len(names)) == rainfall.call_weight(50, bs.config.FORECAST_DAYS, 5) == 50
    # The headroom: up to ten variables are one a location; an eleventh would make it 1.1.
    assert rainfall.call_weight(1, bs.config.FORECAST_DAYS, 10) == 1.0 < rainfall.call_weight(1, bs.config.FORECAST_DAYS, 11)


def _answer(**daily):
    base = {"time": ["2026-07-02", "2026-07-03", "2026-07-04"], "temperature_2m_max": [24.2, 21.0, 19.0],
            "sunrise": ["2026-07-02T04:40", "2026-07-03T04:41", "2026-07-04T04:42"],
            "sunset": ["2026-07-02T21:40", "2026-07-03T21:40", "2026-07-04T21:39"],
            "wind_speed_10m_max": [12.0, 31.4, None], "wind_gusts_10m_max": [25.0, 52.0, None]}
    return {**base, **daily}


def test_thunder_uv_and_direction_come_back_on_each_day(ledger, tmp_path):
    def request(url, params, timeout=30):
        assert params["daily"] == bs.WEATHER_DAILY
        return [{"daily": _answer(weather_code=[95, 3, 99], uv_index_max=[7.45, 5.2, None],
                                  wind_direction_10m_dominant=[225.4, 359.6, None])} for _ in params["latitude"].split(",")]
    spots = [{"id": "a", "name": "A", "lat": 54.3, "lon": -2.9}]
    assert bs.attach_weather(spots, request=request, cache=tmp_path / "w.json") == 1
    d1, d2, d3 = spots[0]["weather"]["days"]
    assert d1["thunder"] is True and d1["uv"] == 7 and d1["wind_from"] == 225
    assert "thunder" not in d2 and d2["uv"] == 5 and d2["wind_from"] == 0   # 359.6 rounds to 360, which is north, 0
    assert d3["thunder"] is True and "uv" not in d3 and "wind_from" not in d3
    assert rainfall.calls_today()["by"] == {"weather": 1}


def test_an_answer_cached_before_the_new_variables_still_reads(ledger, tmp_path):
    def request(url, params, timeout=30):
        return [{"daily": _answer()} for _ in params["latitude"].split(",")]
    spots = [{"id": "a", "name": "A", "lat": 54.3, "lon": -2.9}]
    assert bs.attach_weather(spots, request=request, cache=tmp_path / "w.json") == 1
    assert not any(k in d for d in spots[0]["weather"]["days"] for k in ("thunder", "uv", "wind_from"))


# A lake 1,000 m east to west and 200 m north to south, its south west corner at (300000, 500000), with a square island
# 40 m across in the middle of its eastern half.
LAKE = Polygon([(300000, 500000), (301000, 500000), (301000, 500200), (300000, 500200)],
               holes=[[(300700, 500080), (300740, 500080), (300740, 500120), (300700, 500120)]])
N, NE, E, SE, S, SW, W, NW = range(8)


def test_fetch_is_the_water_upwind_of_the_spot_to_the_first_shore():
    f = bs.lake_fetch(LAKE, 300010, 500100)["fetch_m"]          # 10 m out from the west shore, halfway up
    assert f[W] == 10 and f[N] == 100 and f[S] == 100            # a west wind comes off the land here
    assert f[E] == 690                                           # an east wind crosses the lake to the island's west side
    assert f[NE] == 140                                          # diagonally, the north shore is 100 m away: 141 m along


def test_a_pin_on_the_beach_is_moved_to_the_water_and_one_too_far_is_none():
    beach = bs.lake_fetch(LAKE, 299950, 500100)["fetch_m"]       # 50 m west of the shore: moved 5 m into the water
    assert beach[W] <= 10 and beach[E] == 700
    assert bs.lake_fetch(LAKE, 299500, 500100) is None           # 500 m away: perhaps another water
    assert bs.lake_fetch(None, 300010, 500100) is None


def test_lake_shore_only_for_lakes_with_an_outline(monkeypatch):
    from dipcast.ingest import flows
    monkeypatch.setattr(flows, "bng", lambda lat, lon: None if lat is None else (300010.0, 500100.0))
    spots = [{"id": "l", "name": "Lake", "kind": "lake", "lat": 54.0, "lon": -2.0, "location": {}},
             {"id": "r", "name": "River", "kind": "river", "lat": 54.0, "lon": -2.0, "location": {}},
             {"id": "p", "name": "Pond", "kind": "lake", "lat": 54.0, "lon": -2.0, "location": {}}]
    seen = []

    def lake_at(x, y):
        seen.append((x, y))
        return LAKE if len(seen) == 1 else None
    assert bs.attach_lake_shore(spots, lake_at=lake_at) == 1
    assert spots[0]["lake_shore"]["fetch_m"][E] == 690
    assert "lake_shore" not in spots[1] and "lake_shore" not in spots[2]
    assert len(seen) == 2   # never asked for the river
