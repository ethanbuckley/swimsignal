"""Water quality first on a beach's page, and the map's preview of a beach (docs/DESIGN.md, "Water quality first on a
beach's page", 23 December 2026): beach_quality.py and beach_quick.py."""

import re
from datetime import UTC, date, datetime

import pytest

import test_water_tiles as beach
from dipcast import beach_quality as q
from dipcast import beach_quick, coast_hours, water_tiles

NOW = datetime(2026, 12, 23, 11, 30, tzinfo=UTC)


@pytest.fixture
def rain(monkeypatch):
    """Six days of wind and rain at the test beach from midnight UTC on 23 December: 1 mm in each hour of the 24th."""
    monkeypatch.setenv(coast_hours.ENV, "1")
    start = int(datetime(2026, 12, 23, tzinfo=UTC).timestamp())
    row = {"r": [1.0 if 24 <= k < 48 else 0.0 for k in range(144)], "w": [k % 24 for k in range(144)]}
    coast_hours.use({"wind": {"start": start, "waters": {beach.SITE["id"]: row}}})
    yield row
    coast_hours.use(None)


def test_the_rating_is_marked_among_all_four_and_a_year_without_one_is_a_gap():
    fig = q.rating_figure("Good", 2026, [[2026, "Good"], [2025, "Poor"], [2023, "Excellent"]])
    assert re.findall(r"<span class=on>(\w+)</span>", fig) == ["Good"] and fig.count("bq-step") == 3
    assert "bq-step" not in q.rating_figure("Good", 2026, [[2025, "Good"], [2024, "Good"]])   # an older record's history
    assert q.rating_figure("Closed", 2026, None) == ""


def test_the_bars_after_rain_are_shares_of_every_sample():
    fig = q.rain_figure((5, 43), (0, 80), "10")
    assert "width:11.6%" in fig and "width:0.0%" in fig and "5 of 43" in fig
    assert "dry" not in q.rain_figure((5, 43), None, "10")


def test_rain_ahead_is_whole_days_and_a_missing_hour_drops_its_day(rain):
    fig = q.rain_ahead(beach.SITE["id"], NOW)
    assert "Thursday 24" in fig and "A forecast of rain, not of the water." in fig
    rain["r"][30] = None
    assert "Thursday" not in q.rain_ahead(beach.SITE["id"], NOW)
    assert q.rain_ahead("elsewhere", NOW) == ""


def test_an_age_is_in_plain_words():
    assert q.age(date(2026, 9, 24), NOW) == "90 days ago"


def test_the_groups_come_in_order_and_an_empty_one_has_no_heading():
    html = q.groups([("sea", "SEA"), ("rating", "RATING"), ("other", "OTHER")], "Lead.")
    assert re.findall(r"<h2[^>]*>(.*?)</h2>", html) == ["Water quality", "In the water", "Nature nearby"]
    assert html.index("RATING") < html.index("SEA") < html.index("OTHER")


def test_a_kept_sample_is_dated_and_said_to_be_kept_when_the_source_does_not_answer():
    site = {**beach.SITE, "sample": {"state": "unavailable"}}
    hist = {"line": 500, "samples": [{"t": "2026-09-14T10:00", "ecoli": 813, "q": None, "ie": 79}]}
    face = water_tiles.latest_tile("ireland", site, [], hist, [], NOW)
    assert "813" in face and "14 Sep 2026" in face and "did not answer for this update, so there may be a later one" in face


def test_the_advice_is_the_nhs_and_rnli_s_and_claims_nothing_about_this_beach():
    t = beach.tiles_of(beach.main_of(beach.page()))
    said = beach.text(t["stings"])
    for x in ("at least 30 minutes", "sea water, not fresh water", "Call 999 or go to A&E", "does not know whether weever fish or jellyfish are here"):
        assert x in said, x
    assert water_tiles.NHS_STINGS in t["stings"] and water_tiles.RNLI_STINGS in t["stings"]
    assert water_tiles.COLD_LINE in beach.text(t["cold"]) and "ask for the coastguard" in beach.text(t["cold"])
    lake = beach.tiles_of(beach.main_of(beach.page({**beach.SITE, "kind": "lake"})))
    assert "cold" in lake and "stings" not in lake and "forecast" not in lake   # the sea's fish, and tests on the coast


def test_the_map_s_row_gives_official_advice_first_and_leaves_out_what_is_not_known(rain):
    snap = beach.SNAPSHOT
    poor = {**beach.SITE, "rating": {"value": "Poor", "year": 2026}, "rating_history": [[2026, "Poor"], [2025, "Good"]]}
    gauges = {}
    row = beach_quick.facts("england", poor, snap, beach.AT, NOW, gauges)
    assert row["a"].startswith("Advice against bathing applies here") and "<" not in row["a"]
    assert row["r"] == ["Poor", 2026] and row["g"] == "Newlyn" and len(gauges["Newlyn"]) >= 8
    assert row["w"]["2026-12-23"] == 19 and list(row["w"])[0] == "2026-12-23"
    assert "a" not in beach_quick.facts("england", beach.SITE, snap, beach.AT, NOW, {})   # not read is not "no advice": nothing is said
    silent = {**beach.SITE, "spills_nearby": {**beach.SITE["spills_nearby"], "reporting": 0, "spilled": 0}}
    assert "s" not in beach_quick.facts("england", silent, snap, beach.AT, NOW, {})
    assert beach_quick.facts("scotland", {"id": "x", "name": "X", "kind": "lake", "rating": None, "page": "https://example.org"}, {"sites": []}, None, NOW, {}) == {}


def test_an_overflow_with_no_name_is_said_to_have_none():
    site = {**beach.SITE, "spills_nearby": {**beach.SITE["spills_nearby"], "spilled": 1, "spilled_list": [
        {"name": None, "km": 0.6, "running": False, "start": "2026-12-10T10:00:00+00:00", "end": "2026-12-10T11:00:00+00:00"}]}}
    face = water_tiles.overflows_tile(site, beach.AT)
    assert "An overflow with no name on record" in face and "nan" not in beach.text(face)
