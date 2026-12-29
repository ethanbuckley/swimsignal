"""Windermere's reading from the sensor at its outflow (src/dipcast/lake_outflow.py). No network."""
from __future__ import annotations

from dataclasses import dataclass

from dipcast import lake_outflow


@dataclass
class Sensor:
    station_id: str
    temp_c: float = 7.7
    observed_at: str = "2026-12-28T09:00:00Z"
    age_hours: float = 0.5
    quality: str = "Unchecked"
    place: str = "Newby Bridge"
    river: str = "Leven"
    url: str = "https://environment.data.gov.uk/hydrology/station/E08160A"


def test_six_windermere_places_get_the_reading_and_how_close_it_came() -> None:
    results = [{"id": i} for i in (*lake_outflow.PLACES, "bassenthwaite")]
    assert lake_outflow.attach(results, [Sensor("other", temp_c=1.0), Sensor(lake_outflow.STATION)]) == 6
    by = {r["id"]: r.get("water_temp") for r in results}
    assert by["bassenthwaite"] is None
    assert by["bw-ukd1203-45700"]["temp_c"] == 7.7
    assert by["bw-ukd1203-45700"]["close"] == {"of": "south of the lake", "within_c": 1.2, "days": 123}
    assert by["osm-windermere-waterhead"]["close"]["within_c"] == 1.5


def test_no_sensor_leaves_the_estimate_alone() -> None:
    results = [{"id": "bw-ukd1203-45700", "water_temp_est": {"temp_c": 9}}]
    assert lake_outflow.attach(results, [Sensor("other")]) == 0
    assert "water_temp" not in results[0]
