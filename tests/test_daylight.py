"""Sunrise and sunset worked out locally (src/dipcast/daylight.py), against the times Open-Meteo gave four places in the
live build of 11 Dec 2026 (spots.json, weather.days). Over all 141 places and 705 days that build held, the local times
were the same minute or one minute apart."""

from datetime import UTC, date, datetime

import pytest

from dipcast import daylight

# name, lat, lon, [(date, sunrise, sunset)] as Open-Meteo gave them.
OPEN_METEO = [
    ("Wharfe at Cromwheel, Ilkley", 53.93189, -1.81618, [("2026-12-11", "08:15", "15:45"), ("2026-12-15", "08:19", "15:45")]),
    ("Windermere, Lakeside YMCA", 54.3004, -2.96146, [("2026-12-11", "08:22", "15:47"), ("2026-12-15", "08:26", "15:47")]),
    ("Dores, Loch Ness", 57.38371, -4.33595, [("2026-12-11", "08:47", "15:33"), ("2026-12-15", "08:52", "15:32")]),
    ("Hampstead Heath (Ladies Pond)", 51.56672, -0.16009, [("2026-12-11", "07:56", "15:51"), ("2026-12-15", "07:59", "15:51")]),
]


def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


@pytest.mark.parametrize("name,lat,lon,days", OPEN_METEO)
def test_sunrise_and_sunset_are_within_a_minute_of_open_meteos(name, lat, lon, days):
    for d, rise, sets in days:
        got = daylight.day(lat, lon, date.fromisoformat(d))
        assert abs(minutes(got["sunrise"]) - minutes(rise)) <= 1, (name, d, got)
        assert abs(minutes(got["sunset"]) - minutes(sets)) <= 1, (name, d, got)


def test_first_and_last_light_frame_the_day_and_the_length_is_sunrise_to_sunset():
    d = daylight.day(50.21528, -5.48342, date(2026, 12, 10))   # Porthmeor
    assert d["first"] < d["sunrise"] < d["sunset"] < d["last"]
    assert d["minutes"] == pytest.approx(minutes(d["sunset"]) - minutes(d["sunrise"]), abs=1)
    assert daylight.length_said(489) == "8&nbsp;h 09&nbsp;min"


def test_summer_times_are_on_the_british_summer_time_clock():
    # 29 March 2026 is the first day of BST: sunset in Penzance is after 19:30, not 18:30.
    d = daylight.days(50.12, -5.54, datetime(2026, 3, 29, 0, 30, tzinfo=UTC), 1)[0]
    assert d["date"] == "2026-03-29" and "19:40" < d["sunset"] < "20:00"


def test_the_days_start_from_the_given_moment_on_the_uk_clock_and_never_read_the_clock():
    # 23:30 UTC on 31 May is 00:30 on 1 June in the UK.
    out = daylight.days(51.5, -0.1, datetime(2026, 5, 31, 23, 30, tzinfo=UTC), 3)
    assert [x["date"] for x in out] == ["2026-06-01", "2026-06-02", "2026-06-03"]


def test_shetland_in_midwinter_still_has_a_sunrise_and_sunset():
    d = daylight.day(60.15, -1.15, date(2026, 12, 21))   # Lerwick
    assert "09:00" < d["sunrise"] < "09:15" and "14:50" < d["sunset"] < "15:05"
