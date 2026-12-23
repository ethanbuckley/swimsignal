"""river_passport: a river page's gauges, rain, group samples, links and sources (docs/DESIGN.md, "River passports")."""

import re
from datetime import UTC, datetime
from types import SimpleNamespace

from dipcast import river_passport as pp
from dipcast import river_recovery as rr

NOW = datetime(2026, 12, 20, 12, 10, tzinfo=UTC)
STEM = SimpleNamespace(name="River Testwater")


def km_at(net, stem, lon, lat, eidx):   # place_km stand-in: km is the longitude x 10, None far away
    return None if lon > 50 else lon * 10


def spot(i, lon, rs=None, rain=None, groups=None, name=None):
    return {"id": i, "name": name or f"River Testwater, Place {i}", "river": "River Testwater", "lat": 54.0, "lon": lon,
            "river_state": rs, "rain_timeline": rain, "group_samples": groups}


def rs(level=0.5, at="2026-12-20T11:30:00Z", measure="m1", **kw):
    return {"station": "Gaugeham", "river": "River Testwater", "level_m": level, "observed_at": at, "same_river": True,
            "typical_low_m": 0.1, "typical_high_m": 1.0, "measure": measure, "station_lat": 54.0, "station_lon": 2.0, **kw}


def text(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<svg.*?</svg>", "", h, flags=re.S)))


def test_gauge_current_says_where_against_the_range_and_its_source():
    inp = pp.Inputs(spots=[spot("a", 3, rs())])
    body, foot = pp.sections(STEM, None, None, inp, NOW, km_at)
    t = text(body)
    assert "0.50 m at 11:30 on Sun 20 Dec" in t and "inside the usual range" in t
    assert "Environment Agency gauge" in t and "20 km down" in t
    assert "not a measure of water quality" in t and "says nothing about bacteria in the water" in t
    assert "1 gauge; latest readings" in text(foot)


def test_old_reading_gives_no_word_and_says_how_old():
    inp = pp.Inputs(spots=[spot("a", 3, rs(at="2026-12-18T09:00:00Z"))])
    t = text(pp.sections(STEM, None, None, inp, NOW, km_at)[0])
    assert "No reading in the 24 hours before this update" in t and "inside the usual range" not in t


def test_stale_reading_within_a_day_gives_no_word():
    inp = pp.Inputs(spots=[spot("a", 3, rs(at="2026-12-20T02:00:00Z"))])
    t = text(pp.sections(STEM, None, None, inp, NOW, km_at)[0])
    assert "Not current" in t and "inside the usual range" not in t


def test_other_watercourse_gauge_and_duplicates_left_out():
    inp = pp.Inputs(spots=[spot("a", 3, rs()), spot("b", 4, rs()), spot("c", 5, rs(measure="m2", same_river=False))])
    gs = pp.gauges(STEM, None, None, inp, NOW, km_at)
    assert len(gs) == 1 and [p[0] for p in gs[0]["places"]] == ["a", "b"]


def test_no_gauge_is_not_a_reading():
    t = text(pp.sections(STEM, None, None, pp.Inputs(spots=[spot("a", 3)]), NOW, km_at)[0])
    assert "No river level gauge" in t and "not a reading of a usual or low river" in t


def test_recovery_said_wording():
    f = rr.facts({"t0": "2026-12-19T00:00:00Z", "step_min": 60, "mm": [800, 1200, 1400, 1100, 900, 800],
                  "range": {"low_m": 0.1, "high_m": 1.0}})
    s = pp.recovery_said(f)
    assert "Highest in these readings: 1.40 m at 02:00 on Sat 19 Dec" in s
    assert "back inside it at 04:00 on Sat 19 Dec, 2 hours after the highest reading" in s
    assert "safe" not in s.lower() and "clean" not in s.lower()


def test_rain_gap_is_never_zero():
    rain = {"fetched_at": "2026-12-20T12:04:00+00:00",
            "days": [{"date": f"2026-12-{d}", "fallen": 1.0} for d in range(13, 19)] + [{"date": "2026-12-19"}, {"date": "2026-12-20", "ahead": 2}]}
    t = text(pp.sections(STEM, None, None, pp.Inputs(spots=[spot("a", 3, rain=rain)]), NOW, km_at)[0])
    assert "no estimate" in t and "no total" in t and "estimated by a weather model, not measured" in t


def test_group_points_matched_and_unmatched_with_licence():
    g = {"group": "Test Group", "site": "Bridge", "lat": 54.0, "lon": 3.0, "samples": 1, "first": "2021-07-01",
         "last": "2021-07-01", "ecoli": {"n": 1, "over": 0}, "method_kind": ["kit"], "url": "https://example.org", "licence": "CC-BY-4.0"}
    un = {"group": "Test Group", "site": "Far Weir", "lat": 54.0, "lon": 6.0, "samples": 3, "first": "2020-01-01", "last": "2021-01-01"}
    inp = pp.Inputs(spots=[spot("a", 3, groups=[g])], unmatched={"testwater": [un]},
                    groups={"Test Group": {"group": "Test Group", "url": "https://example.org", "licence": "CC-BY-4.0"}})
    body, foot = pp.sections(STEM, None, None, inp, NOW, km_at)
    t = text(body)
    assert "2 sampling points" in t and "1 sampling occasion, 2021-07-01." in t and "3 sampling occasions" in t
    assert "field test kit, not by a laboratory" in t and "Past samples, not today's water" in t
    assert "licence not given" not in text(foot) and "CC-BY-4.0" in text(foot)


def test_sources_say_none_for_missing_inputs():
    t = text(pp.sections(STEM, None, None, pp.Inputs(), NOW, km_at)[1])
    assert t.count("None") >= 3 and "not that there is none or that it was zero" in t


def test_explore_links_storm_replay_on_the_wharfe_only():
    assert "lab/storm/" in pp.explore_section("River Wharfe", None)
    assert pp.explore_section("River Testwater", None) == ""
    assert "notebook/x/" in pp.explore_section("River Testwater", "notebook/x/")


def test_short_name():
    assert pp.short_name("River Wharfe, Burnsall", "River Wharfe") == "Burnsall"
    assert pp.short_name("Wharfe at Cromwheel, Ilkley", "River Wharfe") == "Cromwheel, Ilkley"


def test_the_week_s_line_carries_real_readings_for_its_label():
    doc = {"station": "Gaugeham", "t0": "2026-12-20T00:00:00Z", "step_min": 15, "mm": [500 + i for i in range(9)] + [None, 900, 510]}
    h = pp.spark(doc, None)
    line = dict(p.split(":") for p in re.search(r'data-line="([^"]+)"', h).group(1).split(","))
    assert line == {"0": "500", "60": "504", "120": "508", "150": "900", "165": "510"}, "one an hour, the highest and the last"
    assert 'data-start="1797724800000"' in h and 'role="img"' in h and "<svg" in h
