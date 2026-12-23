"""Tide times at the nearest gauge (src/dipcast/tide_gauge.py): which gauges, which beaches, the times and the words."""

import hashlib
import importlib.util
import json
from datetime import UTC, date, datetime
from pathlib import Path

from dipcast import tide_gauge as tg
from dipcast import tide_times, water_pages

REPO = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)


def _gauge(name):
    return next(g for g in tg.read()["gauges"].values() if g["name"] == name)


def test_the_file_is_the_read_and_the_frozen_code():
    doc = tg.read()
    spec = importlib.util.spec_from_file_location("make_tide_gauges", REPO / "scripts" / "make_tide_gauges.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    assert doc == json.loads(json.dumps(mk.make()))      # remade from the frozen files, it is the same
    assert doc["made_from"]["tide_times_py_sha256"] == hashlib.sha256((REPO / "src/dipcast/tide_times.py").read_bytes()).hexdigest()


def test_only_national_and_irish_gauges_that_passed_high_water():
    gauges = tg.read()["gauges"].values()
    assert len(gauges) == 47 and {g["network"] for g in gauges} == {"national", "ie"}
    assert all(g["high"]["pass"] for g in gauges)
    names = {g["name"] for g in gauges}
    assert not names & {"Bournemouth", "Portrush", "Lowestoft", "Millport", "Wexford Harbour"}   # failed on unseen days
    assert {"Howth", "Bangor, County Down", "St Mary's, Isles of Scilly"} <= names


def test_a_beach_near_a_failing_gauge_gets_nothing_and_a_far_one_nothing():
    assert tg.pick((50.72, -1.88)) is None          # Bournemouth pier: Bournemouth failed
    assert tg.pick((50.70, -1.30)) is None          # Isle of Wight north shore: Cowes failed
    assert tg.pick((57.0, -14.0)) is None           # far out in the Atlantic: no gauge within 20 miles
    c = tg.pick((51.12, 1.33))                      # by Dover's gauge
    assert c["gauge"]["name"] == "Dover" and c["km"] < 1 and c["items"] == ("high", "low")


def test_low_water_only_where_it_passed():
    av = _gauge("Avonmouth")
    assert av["high"]["pass"] and not av["low"]["pass"]
    c = tg.pick((av["lat"] + 0.01, av["lon"]))
    assert c is None or c["items"] == ("high",)


def test_times_move_by_the_gauges_own_offset_and_round_to_five_minutes():
    g = _gauge("Dover")
    days = tg.times(g, ("high", "low"), date(2026, 12, 8))
    assert [d for d, _ in days] == [date(2026, 12, 8 + i) for i in range(6)]   # the sixth is hidden until needed
    for d, found in days:
        assert 1 <= len(found["high"]) <= 2 and 1 <= len(found["low"]) <= 2
        assert all(t.minute % 5 == 0 and t.date() == d for k in found for t in found[k])
    start = datetime(2026, 12, 8, tzinfo=UTC).timestamp()
    raw = [t for t, _, k in tide_times.events(g["coef"], start, 24) if k == "high"][0]
    moved = raw - g["offset"]["high"] * 60
    assert abs(days[0][1]["high"][0].timestamp() - moved) <= 150     # within the rounding


def test_the_small_rise_in_weymouths_low_water_is_not_a_high_water():
    """23 Dec 2026, Kimmeridge Bay: "high water about 05:45, 12:15 and 18:20". 12:15 was the small rise between
    Weymouth's two dips, an eighth of the way up. Both dips stay. Read on the 24th since tide-v3, which makes the 23rd's
    rise under 10 cm, a stand and not a turn (tide_times.STAND)."""
    first, second = (d for _, d in tg.times(_gauge("Weymouth"), ("high", "low"), date(2026, 12, 23))[:2])
    assert [f"{t:%H:%M}" for t in first["high"]] == ["05:35", "18:15"]   # 05:45 and 18:20 before tide-v3
    assert [f"{t:%H:%M}" for t in second["high"]] == ["06:35", "19:15"]
    assert [f"{t:%H:%M}" for t in second["low"]] == ["11:35", "14:40", "23:45"]
    for start in (date(2026, 12, 23), date(2027, 1, 1), date(2027, 6, 10)):      # springs and neaps, six days each
        highs = [t for _, d in tg.times(_gauge("Weymouth"), ("high", "low"), start) for t in d["high"]]
        assert all(10 < (b - a).total_seconds() / 3600 < 15 for a, b in zip(highs, highs[1:], strict=False))


def test_every_other_gauge_keeps_all_its_tides():
    start = datetime(2026, 12, 1, tzinfo=UTC).timestamp()
    for g in tg.read()["gauges"].values():
        found = tide_times.events(g["coef"], start, 24 * 30)
        assert (tg._main(found) == found) == (g["name"] != "Weymouth"), g["name"]


def test_the_section_says_the_gauge_not_the_beach_and_never_safe():
    c = tg.pick((51.12, 1.33))
    html = "\n".join(tg.section(c, "under a mile north", "england", NOW))
    assert '<h2 id="tide-times">Tide times at the nearest gauge</h2>' in html
    assert "At the Dover tide gauge, under a mile north of this beach. These are the gauge's times, not this beach's." in html
    assert '<li data-day="2026-12-08">Tue 8 Dec: high water about ' in html and '<li data-day="2026-12-09">Wed 9 Dec: ' in html
    assert "low water about" in html
    # Five days shown (days 3 to 5 checked 11 Dec 2026, docs/tide-times/leads.json), and a sixth, hidden: the page's
    # script shows it once the first has passed (water_pages.DAY_SCRIPT).
    assert '<li data-day="2026-12-12">Sat 12 Dec: ' in html and '<ul class="lines" data-days="5">' in html
    assert '<li data-day="2026-12-13" hidden>Sun 13 Dec: ' in html
    assert "held at only half of them" in html and "Tide only" in html and "says nothing about whether to swim" in html
    assert "Open Government Licence" in html and "10.48670/moi-00054" in html
    assert "safe" not in html.lower()
    assert tg.section(None, "", "england", NOW) == []


def test_irish_times_in_irish_time_and_credited_to_the_marine_institute():
    g = _gauge("Galway Port")
    c = tg.pick((g["lat"] - 0.01, g["lon"] - 0.02))
    html = "\n".join(tg.section(c, "2 miles north-east", "ireland", NOW))
    assert "Galway Port tide gauge" in html and "Marine Institute" in html and "CC BY 4.0" in html


def test_the_water_page_puts_it_before_the_tides_stream_only_at_a_beach_with_a_sea_square():
    snapshot = json.loads((REPO / "tests" / "fixtures" / "water_pages.json").read_text())["coastal"]
    fits = json.loads((REPO / "data" / "raw" / "tide_streams.json").read_text())["sites"]
    site = next(x for x in snapshot["sites"] if x["id"] in fits)
    at = (51.12, 1.33)                                      # placed by Dover's gauge for the test
    page = water_pages.body("england", site, snapshot, at=at, now=NOW)
    assert 'id="tide-times"' in page and "Dover tide gauge" in page
    if 'id="tide"' in page:
        assert page.index('id="tide-times"') < page.index('id="tide"')
    assert "tide-times" not in water_pages.body("england", {**site, "id": "no-fit"}, snapshot, at=at, now=NOW)
    assert "tide-times" not in water_pages.body("england", site, snapshot, now=NOW)      # no position: no gauge


def test_a_days_times_do_not_depend_on_the_day_they_are_worked_out():
    """Why days 3 to 5 could be checked like days 1 and 2: the sum has no issue time in it, only the day shown."""
    g = _gauge("Dover")
    early = dict(tg.times(g, ("high", "low"), date(2026, 12, 8)))
    late = dict(tg.times(g, ("high", "low"), date(2026, 12, 12)))
    assert early[date(2026, 12, 12)] == late[date(2026, 12, 12)] and early[date(2026, 12, 13)] == late[date(2026, 12, 13)]


def test_days_3_to_5_met_the_same_bar_as_days_1_and_2():
    """docs/tide-times/leads.json (scripts/tide_times/leads.py): the shown gauges on tide-v2's unseen days, by lead."""
    doc = json.loads((Path(__file__).resolve().parents[1] / "docs" / "tide-times" / "leads.json").read_text())
    for lead in "01234":
        r = doc["gap_days"][lead]
        assert r["gauges_pass_high"] == [47, 47] and r["gauges_pass_low"] == [46, 46], lead
        assert r["high"]["median_abs_min"] <= 15 and r["high"]["p90_abs_min"] <= 30, lead
        f = doc["fresh_days"][lead]
        assert f["high"]["median_abs_min"] <= 15 and f["high"]["p90_abs_min"] <= 30, lead


def test_the_tides_the_sea_model_leaves_out_are_added_and_the_others_kept():
    """tide-v3 (docs/TIDE-TIMES-2026-12.md): six small waves worked out from the large ones, with no gauge reading."""
    import sys
    sys.path.insert(0, str(REPO / "scripts" / "tide_times"))
    from missing import FROM, with_missing
    frozen = json.loads((REPO / "data/research/tide_times/frozen.v1.json").read_text())["sites"]
    names = list(tide_times.WAVES)
    for gid, g in tg.read()["gauges"].items():
        before, after = frozen[gid]["coef"], g["coef"]
        assert after == with_missing(before)
        assert all(before[k] == after[k] for k in range(len(before)) if k == 0 or names[(k - 1) // 2] not in FROM)
        # The moon's NU2 is about a fifth of its N2 all round these coasts; the model has a tenth of that.
        assert 0.1 < tide_times.amplitude(after, "NU2") / tide_times.amplitude(after, "N2") < 0.3, g["name"]
