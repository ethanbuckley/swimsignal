"""How today compares (src/dipcast/place_past.py; docs/HOW-TODAY-COMPARES-2026-12.md): the rules, the recent days and
what a place is given."""

import gzip
import json
from datetime import UTC, date, datetime, timedelta

import pytest

from dipcast import place_past as pp
from dipcast import water_season

TODAY = date(2026, 12, 21)
NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)


def every_day(first: date, last: date, f) -> dict:
    return {d: f(d) for i in range((last - first).days + 1) if (d := first + timedelta(days=i))}


def test_the_same_weeks_leave_out_this_year_and_need_five_years():
    by = every_day(date(2020, 1, 1), TODAY, lambda d: float(d.year))
    s = pp.same_weeks(by, TODAY)
    assert s["years"] == [2020, 2021, 2022, 2023, 2024, 2025] and s["days"] == 31 * 6
    assert max(s["values"]) == 2026.0   # January 2026 belongs to 2025's window, round 21 December 2025
    assert 2026 not in s["years"]
    assert pp.same_weeks({d: v for d, v in by.items() if d.year >= 2023}, TODAY) is None
    # A year with nine of the 31 days does not count.
    thin = {d: v for d, v in by.items() if not (d >= date(2022, 12, 15) and d <= date(2023, 1, 10))}
    assert 2022 not in pp.same_weeks(thin, TODAY)["years"]


def test_no_day_of_todays_own_window_is_in_its_baseline():
    by = every_day(date(2010, 1, 1), date(2026, 1, 3), lambda d: 1.0)
    by |= every_day(date(2025, 12, 20), date(2026, 1, 3), lambda d: 99.0)
    s = pp.same_weeks(by, date(2026, 1, 3))
    assert s["years"][-1] == 2025 and max(s["values"]) == 1.0


def test_29_february_has_a_day_in_every_year():
    assert pp.day_in(2025, date(2028, 2, 29)) == date(2025, 2, 28)


def test_the_words_come_from_the_10th_and_90th_percentiles():
    assert [pp.band(v, 1.0, 2.0) for v in (0.99, 1.0, 2.0, 2.01)] == ["low", "middle", "middle", "high"]
    assert pp.share_below(2, [1, 2, 3, 4]) == 0.375


def test_thirty_days_of_rain_may_miss_two_and_no_more():
    by = every_day(date(2026, 11, 1), date(2026, 12, 18), lambda d: 1.0)
    last = date(2026, 12, 18)
    assert pp.total(by, last) == 30.0
    for k in (3, 9):
        del by[last - timedelta(days=k)]
    assert pp.total(by, last) == 28.0
    del by[last - timedelta(days=12)]
    assert pp.total(by, last) is None


def test_a_month_with_too_few_days_and_the_running_month_have_no_figure():
    by = every_day(date(2026, 10, 1), TODAY, lambda d: 2.0)
    rain = pp.months(by, TODAY, "rain")["2026"]
    assert rain[9] == [62, 31] and rain[10] == [60, 30] and rain[11] is None and rain[8] is None
    level = pp.months(by, TODAY, "level")["2026"]
    assert level[11] == [2.0, 21]
    del by[date(2026, 10, 5)], by[date(2026, 10, 6)], by[date(2026, 10, 7)]
    assert pp.months(by, TODAY, "rain")["2026"][9] is None


CSV = '"measure","dateTime","date","value","completeness","quality","qcode"\n'


def row(m, at, v, complete="Complete", quality="Unchecked"):
    return f'"http://x/id/measures/{m}","{at}","{at[:10]}","{v}","{complete}","{quality}",""\n'


def test_parse_leaves_out_part_days_and_puts_a_level_in_its_water_day():
    text = CSV + row("a-rainfall-t-86400-mm-qualified", "2026-12-18T09:00:00", 22.8) + row("a-rainfall-t-86400-mm-qualified", "2026-12-19T09:00:00", 0.03, "Incomplete") \
        + row("a-rainfall-t-86400-mm-qualified", "2026-12-17T09:00:00", 5, quality="Suspect") + row("b-level-min-86400-m-qualified", "2026-12-19T08:15:00", 0.4) \
        + "".join(row("c-temp-i-subdaily-C", f"2026-12-18T{h:02d}:00:00", 7) for h in range(12)) + "".join(row("c-temp-i-subdaily-C", f"2026-12-19T{h:02d}:00:00", 7) for h in range(11))
    got = pp.parse(text)
    assert got["a-rainfall-t-86400-mm-qualified"] == {date(2026, 12, 18): 22.8}
    assert got["b-level-min-86400-m-qualified"] == {date(2026, 12, 18): 0.4}
    assert got["c-temp-i-subdaily-C"] == {date(2026, 12, 18): 7.0}


def test_recent_days_are_asked_for_once_in_twelve_hours_and_a_failure_is_asked_again(tmp_path):
    asked, m, store = [], "a-rainfall-t-86400-mm-qualified", tmp_path / "s.json"

    def get(ms, start):
        asked.append((ms, start))
        return CSV + row(m, "2026-12-18T09:00:00", 3)

    def broken(ms, start):
        raise OSError("no")
    ends = {m: date(2026, 12, 15)}
    got, n = pp.refresh(ends, store, 1000.0 + 1e9, broken)
    assert got == {m: {}} and n["failed"] == 1
    got, n = pp.refresh(ends, store, 1001.0 + 1e9, get)
    assert got[m] == {date(2026, 12, 18): 3.0} and asked == [([m], date(2026, 12, 8))]
    got, n = pp.refresh(ends, store, 1002.0 + 1e9, get)
    assert len(asked) == 1 and got[m] == {date(2026, 12, 18): 3.0}
    pp.refresh(ends, store, 1e9 + 13 * 3600, get)
    assert asked[1] == ([m], date(2026, 12, 11))   # the last week again: the EA completes its newest days


@pytest.fixture
def record(tmp_path):
    first = date(2006, 1, 1)
    n = (date(2026, 12, 18) - first).days + 1
    doc = {"schema": "swimsignal.place-past", "level": {"G1-level-stage-i-15_min-m": {"low": "lo", "high": "hi", "gauge": "Ilkley", "from": "2006-01-01",
                                                                                 "v": [500 + (first + timedelta(days=i)).year % 10 * 10 for i in range(n)]}},
           "rain": {"r-rainfall": {"gauge": "Silsden", "from": "2006-01-01", "v": [(first + timedelta(days=i)).year - 2000 for i in range(n)]}},
           "temp": {}, "rain_at": {"a": ["r-rainfall", 2.4], "b": ["r-rainfall", 9.1]}}
    p = tmp_path / "past.json.gz"
    p.write_bytes(gzip.compress(json.dumps(doc).encode()))
    return p


def place(**rs):
    return {"id": "a", "river_state": {"measure": "G1-level-stage-i-15_min-m", "station": "Ilkley", "level_m": 0.9, "observed_at": "2026-12-21T11:45:00Z",
                                       "stale": False, "same_river": True, "distance_km": 1.0, **rs}}


def test_a_place_gets_each_comparison_and_a_calendar(record, tmp_path):
    a, out = place(), tmp_path / "site"
    count = pp.attach([a], out, tmp_path / "s.json", now=NOW, path=record, ask=False)
    h = a["how_today"]
    assert count["placed"] == count["level"] == count["rain"] == 1
    assert h["level"]["band"] == "high" and h["level"]["below"] == 1.0 and h["level"]["years"] == list(range(2006, 2026))
    assert h["rain"]["wetter"] == 20 and h["rain"]["drier"] == 0 and h["rain"]["to"] == "2026-12-18" and h["rain"]["km"] == 2.4
    assert h["lack"] == ["water temperature"]
    cal = json.loads((out / "a.json").read_text())
    assert h["calendar"] == "past/a.json" and cal["rain"]["months"]["2026"][11] is None and cal["rain"]["months"]["2026"][10] == [78, 30]


@pytest.mark.parametrize("change", [{"stale": True}, {"level_m": None}, {"same_river": False}, {"measure": "other"}, {"source": "SEPA"}])
def test_no_level_is_compared_without_a_current_reading_on_the_places_own_river(record, tmp_path, change):
    a = place(**change)
    pp.attach([a], None, tmp_path / "s.json", now=NOW, path=record, ask=False)
    assert "level" not in a["how_today"] and "the level" in a["how_today"]["lack"]


def test_old_rain_is_not_the_last_30_days(record, tmp_path):
    b = {"id": "b"}
    pp.attach([b], None, tmp_path / "s.json", now=NOW + timedelta(days=4), path=record, ask=False)
    assert "how_today" not in b


def test_no_record_no_section(tmp_path):
    a = place()
    assert pp.attach([a], None, tmp_path / "s.json", now=NOW, path=tmp_path / "none", ask=False) == {"placed": 0}
    assert "how_today" not in a


def test_the_committed_record_agrees_with_the_lake_levels_already_shown():
    doc, lakes = pp.read(), water_season.read_lake()
    same = 0
    for m, e in doc["level"].items():
        held = lakes["stations"].get(m.split("-")[0])
        if held:
            s, row = pp.same_weeks(pp.days_of(e, 1000), TODAY), held["days"][water_season.day_index(TODAY)]
            assert s["p10"] == pytest.approx(row[0], abs=0.012) and s["p90"] == pytest.approx(row[2], abs=0.012)
            same += 1
    assert same >= 3


def test_the_committed_record_says_what_it_is():
    doc = pp.read()
    assert doc["licence"] == "Open Government Licence v3.0" and doc["rules"]["first_year"] == 2006
    assert len(doc["level"]) >= 40 and len(doc["rain_at"]) >= 90 and set(g for g, _ in doc["rain_at"].values()) == set(doc["rain"])
    assert all(km <= 10 for _, km in doc["rain_at"].values())
    assert all(v is None or v >= 0 for e in doc["rain"].values() for v in e["v"])
