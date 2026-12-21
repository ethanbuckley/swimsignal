"""The counting rules behind the upstream explorer and "How today compares" (scripts/upstream_history/rules.py,
docs/UPSTREAM-HISTORY-2026-12.md), and the saved demonstration files they made."""

import json
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from upstream_history import rules  # noqa: E402

DEMO = ROOT / "prototypes" / "upstream-history-2026-12"
T0 = datetime(2026, 12, 19, 21, tzinfo=UTC)
END = T0 + timedelta(hours=48)


def at(m):
    return T0 + timedelta(minutes=m)


def test_a_missing_reading_is_none_and_never_carried_forward():
    s = rules.level_series({at(0): 0.5, at(15): 0.512, at(45): 0.0}, T0, hours=1)
    assert s == [500, 512, None, 0, None]


def test_an_hour_of_rain_needs_all_four_readings():
    got = {at(15 * k): 0.2 for k in range(1, 9)}
    del got[at(75)]
    assert rules.rain_hours(got, T0, hours=2) == [0.8, None]
    assert rules.rain_hours({at(0): 5.0, **{at(15 * k): 0.0 for k in range(1, 5)}}, T0, hours=1) == [0.0]  # 21:00's is the hour before


def spill(start, end=None, running=False, **k):
    return {"start": at(start), "end": None if end is None else at(end), "running": running, **k}


def test_spill_spans():
    now = at(2890)
    assert rules.spill_span(spill(60, 90), T0, END, now) == {"a": 60, "b": 90}
    assert rules.spill_span(spill(-60, 30), T0, END, now) == {"a": 0, "b": 30, "before": True}
    assert rules.spill_span(spill(-60, -30), T0, END, now) is None
    assert rules.spill_span(spill(2900, 2950), T0, END, now) is None
    assert rules.spill_span(spill(2800, running=True), T0, END, now) == {"a": 2800, "b": 2880, "after": True}
    # The feed last showed it at 100 and showed it stopped at 300: the end is somewhere between, and is said to be.
    assert rules.spill_span(spill(60, end_after=at(100), end_by=at(300)), T0, END, now) == {"a": 60, "b": 100, "maybe": 300}
    assert rules.spill_span(spill(60, end_after=at(100)), T0, END, now) == {"a": 60, "b": 100, "open": True}


def test_a_gauge_far_below_its_neighbours_is_marked():
    wet, dry = {at(15 * k): 1.0 for k in range(20)}, {at(15 * k): 0.01 for k in range(20)}
    assert rules.reads_low({"a": wet, "b": wet, "c": dry}) == {"c"}
    assert rules.reads_low({"a": wet, "c": dry}) == set()          # one neighbour cannot say which of the two is wrong
    assert rules.reads_low({"a": dry, "b": dry, "c": {t: 0.0 for t in dry}}) == set()  # no rain to speak of


def test_poll_gaps_and_spread():
    assert rules.poll_gaps([at(10), at(200)], T0, at(210)) == [[at(10), at(200)]]
    assert rules.spread([(0, 0), (1, 0), (10, 0), (5, 0)], 3) == [0, 2, 3]


def test_same_weeks_needs_five_years_and_names_them():
    by = {date(y, 12, 21) + timedelta(days=k): float(y - 2000) for y in range(2019, 2026) for k in range(-15, 16)}
    s = rules.same_weeks(by, date(2026, 12, 21), range(2006, 2026))
    assert s["years"] == list(range(2019, 2026))
    assert s["p10"] <= s["p50"] <= s["p90"]
    assert rules.same_weeks({d: v for d, v in by.items() if d.year in (2020, 2021)}, date(2026, 12, 21), range(2006, 2026)) is None


def test_share_below_counts_a_tie_as_half():
    assert rules.share_below(2, [1, 2, 3, 4]) == 0.375
    assert rules.band(1, {"p10": 1, "p90": 2}) == "middle"


def test_a_part_month_of_rain_is_not_a_dry_month():
    by = {date(2026, 11, 1) + timedelta(days=k): 2.0 for k in range(50)}      # to 20 December
    row = rules.month_table(by, 2026, date(2026, 12, 20), "sum")["2026"]
    assert row[10] == [60.0, 30]
    assert row[11] is None and row[0] is None
    for k in (3, 4, 5):
        del by[date(2026, 11, k)]
    assert rules.month_table(by, 2026, date(2026, 12, 20), "sum")["2026"][10] is None


def test_after_wet_days_skips_days_that_followed_rain():
    d0, rain, level = date(2020, 1, 1), {}, {}
    for i in range(200):
        d = d0 + timedelta(days=i)
        rain[d], level[d] = (12.0 if i % 10 == 5 else 0.0), 1.0 + (0.3 if i % 10 == 6 else 0.0)
    got = rules.after_wet_days(rain, level)
    assert got["n"] == 19 and got["change_m"][1] == [0.3, 0.3, 0.3]     # day 195's five days after run past the records
    rain = {d: 12.0 for d in rain}
    assert rules.after_wet_days(rain, level) is None


def test_sample_months_keep_the_less_than_sign():
    rows = [(date(2025, 6, 2), 10.0, "<"), (date(2025, 6, 9), 10.0, ""), (date(2025, 6, 16), 700.0, "")]
    assert rules.sample_months(rows, 2025, 2025)["2025"][5] == [10.0, "", 3, 700.0, ""]
    assert rules.count("<10") == (10.0, "<")


# ------------------------------------------------------------------ the saved files the demonstration shows

WINDOWS = sorted(DEMO.glob("data/*.latest.json")) + sorted(DEMO.glob("data/*.replay.json"))
PASTS = sorted(DEMO.glob("data/*.history.json"))


@pytest.mark.parametrize("path", WINDOWS, ids=lambda p: p.stem)
def test_a_window_file_is_whole(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    t0, t1 = (rules.utc(d["window"][k]) for k in ("from", "to"))
    assert (t1 - t0) == timedelta(hours=48) and t1 <= rules.utc(d["made_at"])
    for g in d["gauges"]:
        assert len(g["mm"]) == 193
        assert g["km"] is None or 0 <= g["km"] <= d["reach_km"]
    assert all(len(r["mm"]) == 48 for r in d["rain"])
    for o in d["overflows"]:
        assert 0 <= o["km"] <= d["reach_km"]
        for s in o["spills"]:
            assert 0 <= s["a"] <= s["b"] <= 2880 and s["b"] <= s.get("maybe", 2880)
    assert all(ln["g"] < len(d["gauges"]) for ln in d["map"]["lines"])
    assert all(s["licence"] and s["credit"] for s in d["sources"])


@pytest.mark.parametrize("path", PASTS, ids=lambda p: p.stem)
def test_every_part_of_the_past_is_shown_or_said_to_be_missing(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    for part in ("level", "rain", "temp", "spills", "samples", "ratings", "record"):
        assert (part in d) != (part in d["missing"]), part


def test_no_file_carries_a_modelled_value():
    """Nothing predicted, weighted or timed gets into the files, so the page cannot show it."""
    for p in WINDOWS + PASTS:
        keys = set(re.findall(r'"([a-z_0-9]+)":', p.read_text(encoding="utf-8")))
        assert not keys & {"travel_h", "weight", "decay", "arrival", "arrives", "eta", "probability", "risk"}, p.name
