"""Research Lab exhibit 11, the Wharfe storm replay (scripts/make_storm_replay.py): the builder's rules, and the
committed file checked against the river twin's snapshot it was made from."""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import make_storm_replay as m  # noqa: E402

DOC = json.loads(m.OUT.read_text())
SNAP = json.loads((ROOT / "prototypes" / "river-twin" / "data" / "wharfe-2026-12-15.json").read_text())
T0 = datetime(2026, 12, 12, 19, tzinfo=timezone.utc)


def test_hourly_means_levels_sums_rain_and_keeps_gaps():
    rows = [(T0 + timedelta(minutes=k), v) for k, v in ((0, 1.0), (15, 2.0), (45, 3.0), (120, 0.4), (135, 0.2))]
    rows.append((T0 - timedelta(minutes=15), 9.0))   # before the window: ignored
    assert m.hourly(rows, "mean", T0, 4) == [2.0, None, 0.3, None]
    assert m.hourly(rows, "sum", T0, 4) == [6.0, None, 0.6, None]   # an hour with no reading is a gap, never 0


def test_clip_events_never_invents_an_end():
    ev = [(T0 - timedelta(hours=5), T0 - timedelta(hours=1), "reported"),        # ended before the window
          (T0 - timedelta(hours=1), T0 + timedelta(minutes=30), "reported"),     # starts before: clamped to 0
          (T0 + timedelta(hours=2), None, "running"),                            # no end seen
          (T0 + timedelta(hours=10), T0 + timedelta(hours=11), "next poll")]     # after a 4-hour window: dropped
    assert m.clip_events(ev, T0, 4) == [[0, 30, "reported"], [120, None, "running"]]


def test_rain_gauges_are_named_by_where_they_are():
    marks = [("Ilkley", 53.925, -1.82)]
    assert m.nearest({"lat": 53.93, "lon": -1.82}, marks) == "near Ilkley"
    assert m.nearest({"lat": 54.015, "lon": -1.82}, marks) == "10 km north of Ilkley"


def test_the_file_is_a_replay_of_its_window():
    w = DOC["window"]
    assert DOC["schema"] == m.SCHEMA and DOC["kind"] == "replay" and DOC["title"].startswith("Replay of ")
    assert (w["start"], w["end"], w["issue"], w["issue_i"], w["hours"]) == ("2026-12-12T19:00Z", "2026-12-19T13:00Z", "2026-12-15T18:00Z", 71, 163)
    assert w["issue"] == SNAP["time"]["now"] and w["start"] == SNAP["time"]["start"]
    assert DOC["outcomes_to"] == "2026-12-19" and DOC["made"] == "2026-12-19"


def test_levels_are_the_snapshots_own_readings_before_the_forecast():
    obs = {g["id"]: g["obs"] for g in SNAP["model"]}
    assert len(DOC["gauges"]) == 10
    for g in DOC["gauges"]:
        assert len(g["level"]) == DOC["window"]["hours"]
        for k, v in enumerate(obs[g["id"]]):
            if v is not None:
                assert abs(g["level"][k] - v) <= 0.0065, (g["id"], k)


def test_the_forecast_is_the_one_made_at_6_pm_and_starts_after_it():
    fc = {g["id"]: g for g in SNAP["model"]}
    n = DOC["window"]["hours"] - DOC["window"]["issue_i"] - 1
    for g in DOC["gauges"]:
        for q in ("p10", "p50", "p90"):
            assert g["fc"][q] == [round(v, 3) for v in fc[g["id"]][q][:n]], (g["id"], q)
        assert all(a <= b <= c for a, b, c in zip(g["fc"]["p10"], g["fc"]["p50"], g["fc"]["p90"], strict=True))


def test_rain_is_measured_and_the_estimate_stops_at_the_forecast():
    snap = {g["id"]: g["hourly"] for g in SNAP["rain_gauges"]}
    for g in DOC["rain_gauges"]:
        diff = sum(1 for k, v in enumerate(snap[g["id"]]) if v is None or abs(v - g["mm"][k]) > 0.11)
        assert diff == g["late_hours"], g["id"]   # only hours the snapshot lacked, arrived late from the gauge
    est = DOC["rain_estimate"]
    assert est["step_h"] == 3 and len(est["mm"]) * 3 == DOC["window"]["issue_i"] + 1   # nothing drawn after 6 pm 15 Dec
    assert DOC["window"]["rain_estimate_to"] == DOC["window"]["issue"]
    assert est["mm"] == [[round(v, 1) for v in row] for row in SNAP["rain_field_3h"][:24]]


def test_overflow_events_sit_inside_the_window():
    end = DOC["window"]["hours"] * 60
    assert len(DOC["overflows"]) == len(SNAP["overflows"])
    for o in DOC["overflows"]:
        for a, b, kind in o["events"]:
            assert 0 <= a < end and (b is None or a <= b <= end) and kind in ("reported", "next poll", "running", "unknown")
            assert b is not None or kind in ("running", "unknown")
    # the snapshot's events in the window are all still there (the replay only adds the polls after 15 Dec)
    start = T0
    for o, s in zip(DOC["overflows"], SNAP["overflows"], strict=True):
        assert o["id"] == s["id"]
        for a, b, _ in s["events"]:
            if b is not None and datetime.fromisoformat(b.replace("Z", "+00:00")) >= start:
                mins = max(0, round((datetime.fromisoformat(a.replace("Z", "+00:00")) - start).total_seconds() / 60))
                assert any(abs(e[0] - mins) <= 1 for e in o["events"]), (o["id"], a)


def test_every_sentence_is_computed_from_the_file():
    assert DOC["tour"] == m.story(DOC) and DOC["answer"] == m.answer(DOC)
    assert len(DOC["tour"]) == 8 and [s["h"] for s in DOC["tour"]] == sorted(s["h"] for s in DOC["tour"])
    ids = {g["id"] for g in DOC["gauges"]}
    assert all(s["gauge"] in ids and 0 <= s["h"] < DOC["window"]["hours"] for s in DOC["tour"])
    text = " ".join(s["text"] + " " + s["look"] for s in DOC["tour"]) + DOC["answer"]["say"] + DOC["answer"]["more"]
    assert "\u2014" not in text and "now" not in text.lower().split()


def test_each_step_is_short_and_says_where_to_look():
    layers = {"levels", "rain", "estimate", "overflows", "forecast"}
    ids = {g["id"] for g in DOC["gauges"]}
    for s in DOC["tour"]:
        assert len(s["text"].split()) <= 40 and s["look"], s["title"]
        assert set(s["focus"]["gauges"]) <= ids and set(s["focus"]["layers"]) <= layers
        assert s["focus"]["gauges"] or s["focus"]["layers"], s["title"]


def test_scale_bar_matches_the_frame():
    # 1000 frame units across about 74 km: the Wharfe above Tadcaster runs about 70 km west to east
    assert 60 < DOC["frame"]["w"] / DOC["frame"]["per_km"] < 90


@pytest.mark.parametrize("words", ["Open Government Licence v3.0", "CC BY 4.0", "\u00a9 Crown copyright", "Environment Agency"])
def test_credits(words):
    assert words in " ".join(DOC["sources"].values())


def test_the_page_says_replay_not_live():
    page = (ROOT / "prototypes" / "research-lab" / "storm" / "index.html").read_text()
    assert "A replay of 12 to 19 December 2026, from records." in page and "Not a live forecast." in page
    js = (ROOT / "prototypes" / "research-lab" / "storm" / "storm.js").read_text()
    assert "Replay" in page and "'Now'" not in js and '"Now"' not in js


def test_the_backtest_quoted_is_the_one_on_record():
    doc = (ROOT / m.BACKTEST["doc"]).read_text()
    assert "worse than persistence at every lead" in doc and f"hold only {m.BACKTEST['interval_hold']} of levels" in doc
    assert m.BACKTEST["interval_hold"] in DOC["answer"]["more"]
    assert m.BACKTEST["interval_hold"] in (ROOT / "prototypes" / "research-lab" / "storm" / "index.html").read_text()
