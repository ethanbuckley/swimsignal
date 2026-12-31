"""lake_weather: the weather figure at English lakes with no thermometer (docs/LAKE-TEMPERATURE-WEATHER-2026-12.md)."""
from datetime import UTC, datetime, timedelta

import numpy as np

from dipcast import config, lake_weather as L

DOC = L.load()
SPOT, KEY = next(iter(DOC["spots"].items()))
NOW = datetime(2027, 7, 15, 12, tzinfo=UTC)


def weather(first, last, air=15.0, skip=()):
    n = (last - first).days + 1
    hours = {"temperature_2m": np.full(n * 24, air), "relative_humidity_2m": np.full(n * 24, 80.0), "cloud_cover": np.full(n * 24, 60.0),
             "shortwave_radiation": np.full(n * 24, 180.0), "wind_speed_10m": np.full(n * 24, 4.0)}
    return {k: {d: v for d, v in L.daily(lake, hours, first).items() if d not in skip} for k, lake in DOC["lakes"].items()}


def asked(doc, first, last, bucket):
    return weather(first, last)


def place(spot=SPOT, kind="lake", route="lake_curve", **extra):
    return {"id": spot, "name": "A place", "kind": kind,
            "water_temp_est": {"temp_c": 14, "date": "2027-07-15", "route": route, "air_7d_c": 15.0}, **extra}


def apply(tmp_path, results, ask=asked, now=NOW):
    return L.apply(results, tmp_path / "days.json", now, doc=DOC, ask=ask)


def test_the_file_covers_english_lakes_and_their_places():
    assert len(DOC["lakes"]) == 19 and len(DOC["spots"]) == 25
    assert set(DOC["spots"].values()) == set(DOC["lakes"])
    assert all(k["area_km2"] >= 0.045 and k["lat"] < 55.9 for k in DOC["lakes"].values())
    assert not any("Windermere" in k["name"] for k in DOC["lakes"].values())


def test_a_listed_lake_gets_the_figure_and_its_range(tmp_path):
    r = place()
    assert apply(tmp_path, [r]) == {"listed": 1, "replaced": 1}
    e = r["water_temp_est"]
    assert e["route"] == "lake_weather" and e["formula_temp_c"] == 14 and e["date"] == "2027-07-15"
    assert e["low_c"] <= e["temp_c"] <= e["high_c"] and 10 < e["temp_c"] < 25 and e["typical_c"] == 1.1


def test_rivers_sensors_and_other_lakes_are_left_alone(tmp_path):
    rows = [place(kind="river", route="river_model"), place(water_temp={"temp_c": 16.0}), place(spot="not-listed"),
            place(water_temp_est={"temp_c": 9, "date": "2027-07-14", "route": "lake_curve"})]
    before = [dict(r["water_temp_est"]) for r in rows]
    assert apply(tmp_path, rows) == {"listed": 0, "replaced": 0}
    assert [r["water_temp_est"] for r in rows] == before


def test_a_river_correction_cannot_reach_the_same_figure(tmp_path):
    # water_temp_c1 changes only the tested river model; this changes only lake places
    r = place()
    apply(tmp_path, [r])
    assert r["water_temp_est"]["route"] == "lake_weather" and "c1" not in r["water_temp_est"]


def test_with_no_weather_the_formula_stands(tmp_path):
    def down(*_):
        raise TimeoutError("no answer")
    r = place()
    assert apply(tmp_path, [r], ask=down)["replaced"] == 0
    assert r["water_temp_est"]["temp_c"] == 14 and r["water_temp_est"]["route"] == "lake_curve"


def test_a_missing_day_close_to_today_leaves_the_formula(tmp_path):
    def holed(doc, first, last, bucket):
        return weather(first, last, skip={"2027-07-10"})
    r = place()
    assert apply(tmp_path, [r], ask=holed)["replaced"] == 0


def test_the_days_are_kept_and_only_the_last_are_read_again(tmp_path):
    calls = []
    def noting(doc, first, last, bucket):
        calls.append((first, last))
        return weather(first, last)
    apply(tmp_path, [place()], ask=noting)
    assert (calls[-1][1] - calls[0][0]).days == L.SPIN_DAYS
    calls.clear()
    apply(tmp_path, [place()], ask=noting, now=NOW + timedelta(hours=1))
    assert calls == []
    apply(tmp_path, [place()], ask=noting, now=NOW + timedelta(hours=6))
    assert calls == [(NOW.date() - timedelta(days=2), NOW.date())]


def test_the_switch_is_off_unless_set():
    assert config.LAKE_WEATHER is False
