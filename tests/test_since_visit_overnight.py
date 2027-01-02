"""since_visit.py: the rain gauge days and the spills still running that Home's "Since you looked" reads."""
from dipcast import rain_timeline, since_visit


def test_gauge_days_are_carried_only_from_a_gauge_reading_now():
    m = {"state": "ok", "gauge": "Grimwith", "away": "2 miles north-east",
         "days": [{"date": "2026-12-30", "mm": 8.8}, {"date": "2026-12-31", "mm": 3.4, "to": "2026-12-31T13:00:00+00:00"}]}
    rows = [{"id": "a", "rain_timeline": {"measured": m}}, {"id": "b", "rain_timeline": {"measured": {**m, "state": "no recent reading"}}},
            {"id": "c"}]
    assert since_visit.gauges(rows) == {"a": {"n": "Grimwith", "away": "2 miles north-east",
                                              "d": {"2026-12-30": 8.8, "2026-12-31": 3.4}, "part": "2026-12-31"}}


def test_a_weather_day_gets_the_models_day_total_where_whole():
    r = {"rain_timeline": {"days": [{"date": "2026-12-31", "fallen": 3.4, "ahead": 2.6}, {"date": "2027-01-01", "ahead": None}]},
         "weather": {"days": [{"date": "2026-12-31"}, {"date": "2027-01-01"}, {"date": "2027-01-02"}]}}
    rain_timeline.day_totals([r, {"weather": None}])
    assert [d.get("rain_mm") for d in r["weather"]["days"]] == [6.0, None, None]
