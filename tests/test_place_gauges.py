"""Rain measured at the gauge nearest a place (place_gauges.py): only the hours held, whole days only when covered,
a stale gauge said as such, no line with nothing held, and the beach fetch keeps the places' measures."""

from datetime import UTC, datetime

from dipcast import beach_gauges as bg
from dipcast import place_gauges as pg

NOW = datetime(2026, 12, 19, 15, 0, tzinfo=UTC)


def slots(start: datetime, end: datetime, mm: float = 0.25) -> dict[datetime, float]:
    out, t = {}, start + bg.SLOT
    while t <= end:
        out[t] = mm
        t += bg.SLOT
    return out


def test_whole_days_only_where_the_readings_cover_them_then_today_to_the_latest():
    held = slots(datetime(2026, 12, 17, 6, 0, tzinfo=UTC), datetime(2026, 12, 19, 14, 45, tzinfo=UTC))
    m = pg.measured(held, NOW)
    assert m["state"] == "ok" and m["latest"].startswith("2026-12-19T14:45")
    assert m["mm_24h"] == 24.0
    # The 17th is held from 06:00 only: under 90% of its slots, so no figure for it, not a smaller one.
    assert m["days"] == [{"date": "2026-12-18", "mm": 24.0},
                         {"date": "2026-12-19", "mm": 14.8, "to": "2026-12-19T14:45:00+00:00"}]


def test_a_gap_in_the_last_day_gives_no_24_hour_total():
    held = slots(datetime(2026, 12, 18, 14, 0, tzinfo=UTC), datetime(2026, 12, 19, 14, 45, tzinfo=UTC))
    for t in list(held)[10:30]:
        del held[t]
    assert pg.measured(held, NOW)["mm_24h"] is None


def test_a_stale_gauge_says_when_it_last_read_and_nothing_held_gives_no_line():
    held = slots(datetime(2026, 12, 18, 0, 0, tzinfo=UTC), datetime(2026, 12, 19, 9, 0, tzinfo=UTC))
    m = pg.measured(held, NOW)
    assert m["state"] == "no recent reading" and "mm_24h" not in m and "days" not in m
    assert pg.measured({}, NOW) is None


def test_attach_only_on_places_with_a_timeline_and_a_held_gauge(monkeypatch):
    t = {"schema": pg.SCHEMA, "version": "1.0", "places": {"a": ["g1", 3.2], "b": ["g2", 1.0]},
         "gauges": {"g1": {"name": "Ilkley", "lat": 53.93, "lon": -1.86, "measure": "m1"},
                    "g2": {"name": None, "lat": 54.0, "lon": -1.9, "measure": "m2"}}}
    monkeypatch.setattr(pg, "table", lambda: t)
    monkeypatch.setattr(bg, "off", lambda: False)
    bg._by_measure.clear()
    bg._by_measure["m1"] = slots(datetime(2026, 12, 18, 14, 0, tzinfo=UTC), datetime(2026, 12, 19, 14, 45, tzinfo=UTC))
    res = [{"id": "a", "lat": 53.93, "lon": -1.81, "rain_timeline": {"days": []}},
           {"id": "b", "lat": 54.0, "lon": -1.9, "rain_timeline": {"days": []}},   # its gauge holds nothing
           {"id": "c", "lat": 54.0, "lon": -1.9}]
    try:
        assert pg.attach(res, NOW) == 1
    finally:
        bg._by_measure.clear()
    m = res[0]["rain_timeline"]["measured"]
    assert (m["gauge"], m["ref"], m["km"], m["away"]) == ("Ilkley", "g1", 3.2, "2 miles west")
    assert "measured" not in res[1]["rain_timeline"]


def test_the_beach_fetch_keeps_the_places_measures_with_no_page_of_its_own(monkeypatch, tmp_path):
    monkeypatch.setattr(bg, "_cache_file", lambda: tmp_path / "readings.json")
    monkeypatch.setattr(bg, "table", lambda: {"gauges": {"b1": {"measure": "beach-m"}}})
    monkeypatch.setattr(pg, "measures", lambda: {"place-m"})
    pages = []

    def fetch(params):
        pages.append(params)
        return [{"measure": "x/place-m", "dateTime": "2026-12-19T14:45:00Z", "value": 0.4},
                {"measure": "x/other-m", "dateTime": "2026-12-19T14:45:00Z", "value": 0.4}]
    bg.load(NOW, fetch, source="")
    assert bg.held("place-m") and not bg.held("other-m")
    n_with = len(pages)
    pages.clear()
    monkeypatch.setattr(pg, "measures", lambda: set())
    (tmp_path / "readings.json").unlink()
    bg.load(NOW, fetch, source="")
    assert len(pages) == n_with   # the same pages either way
    bg._by_measure.clear()
