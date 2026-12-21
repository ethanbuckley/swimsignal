"""Water Today's counting rules, on small tables, and its committed page (docs/WATER-TODAY-2026-12.md)."""

import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.water_today import briefing, build, rules

T = pd.Timestamp("2026-12-21 21:00", tz="UTC")
H = pd.Timedelta(hours=1)


def hist(*rows):
    """(site, status, start hours ago, end hours ago or None, first seen hours ago, last seen hours ago)."""
    at = lambda x: pd.NaT if x is None else T - x * H
    return pd.DataFrame([{"site_id": s, "status": st, "latest_event_start": at(a), "latest_event_end": at(b), "first_fetched_at": at(f), "fetched_at": at(z)}
                         for s, st, a, b, f, z in rows])


@pytest.fixture(scope="module")
def doc():
    return json.loads((build.PROTO / "data" / "water-today.json").read_text())


@pytest.fixture(scope="module")
def html():
    return (build.PROTO / "index.html").read_text()


# ---- the rules -----------------------------------------------------------------------------------------------------

def test_one_discharge_written_twice_is_one_and_two_minutes_apart_are_two():
    s = 1 / 3600
    sp = rules.spells(hist(("A", 0, 5, 4, 4, 3), ("A", 0, 5 - 0.5 * s, 4 - 0.5 * s, 3, 2), ("B", 0, 5, 4.9, 4, 3), ("B", 0, 5 - 120 * s, 4, 3, 2)))
    assert sp.groupby("site_id").size().to_dict() == {"A": 1, "B": 2}
    assert sp.set_index("site_id").loc["A", "rows"] == 2


def test_the_same_start_at_two_overflows_is_two_discharges():
    assert len(rules.spells(hist(("A", 0, 5, 4, 4, 3), ("B", 0, 5, 4, 4, 3)))) == 2


def test_an_overflow_that_starts_three_times_counts_once():
    sp = rules.spells(hist(("A", 0, 9, 8, 8, 7), ("A", 0, 6, 5, 5, 4), ("A", 1, 1, None, 1, 0), ("B", 0, 30, 29, 28, 0)))
    assert rules.started(sp, T - 24 * H, T) == {"A"}
    assert rules.ended(sp, T - 24 * H, T) == {"A"}
    assert rules.started(sp, T - 48 * H, T - 24 * H) == {"B"}


def test_an_end_before_its_start_is_no_end():
    assert rules.spells(hist(("A", 1, 2, 5, 2, 0)))["end"].isna().all()


def test_running_needs_a_current_reading():
    assert rules.running(pd.DataFrame({"status": [1, 1, 0, -1], "data_state": ["live", "stale", "live", "offline"]})).tolist() == [True, False, False, False]


def test_the_replay_stops_a_discharge_when_the_monitor_goes_offline():
    """Its start stays in the feed with no end. Drawing it until the last poll added 65 to 105 overflows an hour."""
    sp = rules.spells(hist(("A", 1, 40, None, 40, 30), ("A", -1, 40, None, 29, 0), ("B", -1, 45, None, 44, 0), ("C", 1, 3, None, 3, 0)))
    rows, n = rules.hourly_running(sp, {"C"}, T, 48)
    by = {r["site_id"]: r for r in rows}
    assert (by["A"]["a"], by["A"]["b"], by["A"]["ended"]) == (8, 18, False)
    assert by["B"]["a"] == by["B"]["b"]                 # listed, never drawn: no poll showed it discharging
    assert by["C"]["open"] and n[48] == 1
    assert n[10] == 1 and n[20] == 0


def test_the_replay_counts_an_overflow_once_an_hour():
    sp = rules.spells(hist(("A", 0, 9.9, 9.5, 9, 9), ("A", 0, 9.2, 8.5, 8, 8), ("B", 0, 400, 5, 5, 0)))
    _, n = rules.hourly_running(sp, set(), T, 24)
    assert max(n) == 2 and n[24] == 0 and n[0] == 1     # B began before the window


def test_replay_gap_compares_with_what_each_poll_showed():
    h = hist(("A", 1, 10, None, 10, 5), ("B", 0, 10, 6, 5, 0))
    rows, _ = rules.hourly_running(rules.spells(h), set(), T, 24)
    g = rules.replay_gap(rows, h, pd.Series([T - 8 * H, T - 5.5 * H]), T, 24)
    assert g == {"polls": 2, "middle_pct": 50.0, "largest_pct": 100.0, "higher": 1}


def test_like_for_like_needs_a_current_reading_every_day():
    cov = pd.DataFrame({"site_id": ["A", "A", "B", "B", "C"], "day": pd.to_datetime(["2026-12-20", "2026-12-21"] * 2 + ["2026-12-21"]),
                        "n_known": [3, 3, 3, 3, 3], "n_stale": [0, 0, 0, 3, 0]})
    days = ["2026-12-20", "2026-12-21"]
    assert rules.steady_reporters(cov, days) == {"A"}
    assert rules.read_on(cov, days) == {"A", "B", "C"}


def test_a_day_is_a_uk_day():
    summer = pd.DataFrame({"site_id": ["A"], "start": [pd.Timestamp("2026-10-10 23:30", tz="UTC")]})
    cov = pd.DataFrame({"site_id": ["A"], "day": pd.to_datetime(["2026-10-11"]), "n_known": [1], "n_stale": [0]})
    d = rules.by_day(summer, cov, pd.Series(pd.to_datetime(["2026-10-11 05:00"], utc=True)), "2026-10-10", "2026-10-11")
    assert [(x["n"], x["of"], x["polls"]) for x in d] == [(0, 0, 0), (1, 1, 1)]


def gauge(ref, now, was, low=1.0, high=2.0, age=1.0):
    g = {"ref": ref, "measure": ref, "lat": 52, "lon": -1, "river": "R", "name": ref, "low": low, "high": high}
    at = T - age * H
    return g, ({"measure": ref, "at": at, "value": now} if now is not None else None), ({"measure": ref, "at": at - 24 * H, "value": was} if was is not None else None)


def test_river_gauges():
    rows = [gauge("above", 2.5, 1.5), gauge("fell", 1.5, 1.7), gauge("steady", 1.5, 1.45), gauge("fault", -27.6, 1.5), gauge("old", 1.5, 1.5, age=7),
            gauge("silent", None, None), gauge("nothing before", 0.9, None)]
    x = rules.level_states(pd.DataFrame([r[0] for r in rows]), pd.DataFrame([r[1] for r in rows if r[1]]), pd.DataFrame([r[2] for r in rows if r[2]]), T).set_index("ref")
    assert x["state"].to_dict() == {"above": "above", "fell": "within", "steady": "within", "fault": "odd", "old": "none", "silent": "none", "nothing before": "below"}
    assert x["move"].to_dict() == {"above": "rising", "fell": "falling", "steady": "steady", "fault": "none", "old": "none", "silent": "none", "nothing before": "none"}


def test_a_rain_gauge_needs_most_of_its_day_and_no_fault():
    at = pd.date_range("2026-12-20", periods=96, freq="15min", tz="UTC")
    full = pd.DataFrame({"measure": "full", "at": at, "value": 0.1})
    r = pd.concat([full, full.head(3), full.head(50).assign(measure="short"), full.assign(measure="fault", value=[99.0] + [0.0] * 95)])
    ok, out = rules.rain_day(r)
    assert ok.to_dict("records") == [{"measure": "full", "mm": 9.6}]       # the repeated rows are not added twice
    assert out == {"gauges": 3, "incomplete": 1, "implausible": 1}


def test_comparable_only_with_nine_in_ten_reporting():
    assert rules.comparable(90, 100) and not rules.comparable(89, 100) and not rules.comparable(0, 0)


def test_notices_never_have_a_count():
    rows = rules.advice_rows({"coastal": {"catalogue_error": 429}, "wales": {"error": 429}, "ireland": {"error": 403}})
    assert len(rows) == 5
    assert not any(r["read"] or {"count", "n", "value"} & set(r) for r in rows)


def test_no_samples_is_said_not_zero():
    r = rules.sample_row("Wales", 10, [None], T)
    assert r["newest"] is None and r["within_30d"] is None and r["why"]


# ---- the committed page --------------------------------------------------------------------------------------------

SUMS = ("overflows", "live", "now", "read24", "new24", "end24", "steady", "wk", "prev", "gauges", "read", "above", "below", "moved_of", "rising", "falling", "rain_gauges")


def test_the_page_is_what_its_source_and_data_make(doc, html):
    assert build.page(doc) == html
    assert doc["metrics"] == briefing.metrics(doc)
    assert doc["briefing"] == briefing.briefings(doc)
    for k in ("daily", "weekly"):
        assert (build.PROTO / "reports" / f"{k}.txt").read_text() == briefing.as_text(doc, k) == doc["reports"][k]


def test_the_parts_add_up_to_the_nation(doc):
    off = doc["health"]["unplaced"]
    for k in SUMS:
        d, c = (sum(x[k] for x in doc[p]) for p in ("districts", "catchments"))
        assert d == c
        assert 0 <= doc["nation"][k] - d <= max(off, 2), k
    for x in [doc["nation"], *doc["districts"], *doc["catchments"]]:
        assert x["now"] <= x["live"] <= x["overflows"]
        assert max(x["new24"], x["end24"]) <= x["read24"] <= x["overflows"]
        assert max(x["wk"], x["prev"]) <= x["steady"] and x["above"] + x["below"] <= x["read"] and x["rising"] + x["falling"] <= x["moved_of"]


def test_the_replay_ends_at_the_headline_figure(doc):
    assert doc["hourly"][-1] == doc["nation"]["now"] == sum(o[3] == 1 for o in doc["map"]["ov"])


def test_every_figure_has_its_definition_denominator_time_and_source(doc):
    for k, m in doc["metrics"].items():
        assert all(m[f] for f in ("label", "means", "of_words", "coverage", "asof", "source")), k
        assert isinstance(m["of"], int) and m["of"] > 0, k


def test_every_number_in_a_briefing_is_one_of_the_figures_it_names(doc):
    areas = {r["name"]: r for r in doc["districts"]}
    sets = [(doc["nation"], doc["briefing"]["daily"] + doc["briefing"]["weekly"])] + [(areas[k], v) for k, v in doc["briefing"]["districts"].items()]
    assert len(sets) == 11
    for x, lines in sets:
        for s in lines:
            text = re.sub(r"\d\d:\d\d on \d+ \w+ \d{4}|\d+ \w+ 2026|24 hours|7 days", "", s["text"])
            have = {float(v) for u in s["uses"] for v in (doc["floods"].values() if u == "floods" else [x[u]])}
            if {"overflows", "live"} <= set(s["uses"]):
                have.add(float(x["overflows"] - x["live"]))
            said = {float(v.replace(",", "")) for v in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}
            assert said <= have, s["text"]


def test_no_overflow_or_company_is_named_beside_a_discharge(doc):
    """No list names an overflow, and no company has a discharge figure (Ethan, 19 November 2026)."""
    assert set(doc["health"]["feeds"][0]) == {"company", "overflows", "live", "offline", "stale", "updated", "polls", "missed"}
    names = [f["company"] for f in doc["health"]["feeds"]]
    assert names == sorted(names) and len(names) == 9
    rest = json.dumps({k: v for k, v in doc.items() if k != "health"})
    assert not [n for n in names if n in rest]
    assert not re.search(r"\b(AWS|SBB|TWL|UUG|YWS)\d{4,}", rest)


def test_notices_and_contamination_are_worded_with_care(doc, html):
    for k in ("daily", "weekly"):
        assert "That does not mean there are none." in doc["reports"][k]
        assert "not a measure of contamination" in doc["reports"][k]
    assert all(not a["read"] for a in doc["advice"])
    assert not re.search(r"no (?:official )?(?:bathing )?(?:notices|incidents) (?:are |were )?in force", html, re.I)


def test_the_page_asks_for_nothing_and_is_not_published(html):
    head = re.sub(r"<script>.*?</script>", "", html, flags=re.S)
    assert 'content="noindex' in head
    assert not re.search(r"<(?:script|img|iframe|link)[^>]+(?:src|href)=[\"']?(?:https?:|//)", head)
    assert not re.search(r"\b(?:fetch|XMLHttpRequest|sendBeacon|WebSocket|EventSource|importScripts)\s*\(", (build.PROTO / "src" / "page.js").read_text())
    site = "".join(p.read_text() for p in (build.ROOT / ".github" / "workflows").glob("*.yml"))
    assert "water_today" not in site and "water-today" not in site
