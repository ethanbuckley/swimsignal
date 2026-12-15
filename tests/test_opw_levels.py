"""scripts/opw_levels.py: OPW's latest levels, read from the permitted file only, switched off until the courtesy
notice is sent (docs/IRELAND-OPW-NOTICE-2026-12.md)."""

import copy
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

import opw_levels as ol

FIX = Path(__file__).parent / "fixtures" / "opw"
NOW = datetime(2026, 12, 15, 18, 20, tzinfo=UTC)


def _latest():
    return json.loads((FIX / "latest_2026-12-15_inland.json").read_text())


def _places():
    return json.loads((FIX / "inland_places_2026-12-15.json").read_text())["places"]


def _feature(ref, name, lat, lon, sensor="0001", value="1.000", when="2026-12-15T18:15:00Z"):
    return {"type": "Feature", "properties": {"station_ref": ref, "station_name": name, "sensor_ref": sensor,
            "datetime": when, "value": value, "err_code": 99}, "geometry": {"type": "Point", "coordinates": [lon, lat]}}


def test_parse_keeps_republishable_level_readings_only():
    doc = _latest()
    doc["features"] += [_feature("0000093002", "Listowel Bridge", 52.442, -9.479),          # outside 00001-41000
                        _feature("0000025341", "Portumna Bridge", 53.09, -8.19, sensor="0002"),  # temperature
                        _feature("0000025999", "Broken", 53.0, -8.0, value="n/a")]
    got = ol.parse_latest(doc, NOW)
    assert len(got) == 44 and {s["ref"] for s in got}.isdisjoint({"0000093002", "0000025999"})
    portumna = next(s for s in got if s["ref"] == "0000025341")
    assert portumna["level_m"] == 1.496 and portumna["observed_at"] == "2026-12-15T18:15Z" and not portumna["stale"]
    stale = {s["name"] for s in got if s["stale"]}
    assert stale == {"Ballinalack", "Rathgorgin"}        # 14 Dec and 10 Dec readings
    assert next(s for s in got if s["ref"] == "0000027001")["name"] == "Inch Bridge Claureen"


def test_no_current_irish_bathing_lake_has_a_gauge_on_the_lake():
    """15 Dec 2026: 44 gauges within 15 km, none named for the lake, so no card would get a level."""
    out = ol.scout(_places(), _latest(), NOW)
    assert out["places"] == 20 and out["stations"] == 44 and out["with_lake_gauge"] == 0


def test_a_gauge_named_for_the_lake_is_picked():
    doc = _latest()
    doc["features"].append(_feature("0000025999", "Lough Derg at Killaloe", 52.81, -8.44))
    ballycuggeran = next(p for p in _places() if p["name"] == "Ballycuggeran")
    pick = ol.pick_lake_gauge(ballycuggeran, ol.parse_latest(doc, NOW))
    assert pick["station"]["name"] == "Lough Derg at Killaloe" and pick["distance_km"] < 5
    # another lough's gauge never matches on the word "Lough" alone
    rinn = ol.parse_latest(_latest(), NOW)
    assert ol.pick_lake_gauge({"name": "Lough Owel", "lat": 53.9, "lon": -7.86}, rinn) is None


def test_switched_off_sends_nothing(tmp_path):
    def opener(*a, **k):
        raise AssertionError("no request may be made while the switch is off")
    with pytest.raises(ol.SwitchedOff):
        ol.fetch_latest(tmp_path / "opw.json", env={}, opener=opener)


def test_at_most_one_request_in_fifteen_minutes(tmp_path):
    calls = []

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, *a):
            return json.dumps(_latest()).encode()

    def opener(req, timeout):
        calls.append(req.full_url)
        return R()
    cache = tmp_path / "opw.json"
    env = {ol.SWITCH: "1"}
    ol.fetch_latest(cache, env=env, opener=opener)
    ol.fetch_latest(cache, now=cache.stat().st_mtime + 60, env=env, opener=opener)
    assert calls == [ol.LATEST_URL]
    ol.fetch_latest(cache, now=cache.stat().st_mtime + ol.MIN_INTERVAL_S + 1, env=env, opener=opener)
    assert len(calls) == 2


def test_only_permitted_files_are_named():
    assert ol.LATEST_URL == "https://waterlevel.ie/geojson/latest/"
    assert copy.copy(ol.REPUBLISH) == (1, 41000)
