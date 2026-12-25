"""What changed since yesterday (src/dipcast/since_yesterday.py): the issue kept nearest 24 hours before, only if 20 to
28 hours older; issued records compared with issued records; the place gauge's reading 24 hours apart on its own time
step; estimated rain on whole UK days; missing said, never zero. Built from two real issues of the live site
(tests/fixtures/forecast_why, 29 Oct 18:57 and 30 Oct 17:49 UTC, 22.9 hours apart)."""

import json
import shutil
from pathlib import Path

import pandas as pd

from dipcast import issue_history as H
from dipcast import since_yesterday as Y

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "forecast_why"
OLD, NEW = FIX / "issue-2026-10-29T1857.json", FIX / "issue-2026-10-30T1749.json"


def at(p: Path) -> pd.Timestamp:
    return pd.Timestamp(json.loads(p.read_text())["generated_at"])


def hist(*times: str) -> pd.DataFrame:
    return pd.DataFrame([{"issue_id": f"c-{i}", "issued_at": pd.Timestamp(t), "commit": "c", "source": "issued", "spot": "a",
                          "record": "{}"} for i, t in enumerate(times)])


def test_the_issue_nearest_24_hours_before_inside_20_to_28_hours():
    now = pd.Timestamp("2026-12-20T12:00Z")
    meta, rows = Y.pick(hist("2026-12-19T09:00Z", "2026-12-19T13:00Z", "2026-12-19T16:30Z", "2026-12-20T09:00Z"), now)
    assert meta["issued_at"].startswith("2026-12-19T13:00") and len(rows) == 1
    # The nearest to 24 hours, not the latest: 19:00 is 17 hours before, outside.
    meta, _ = Y.pick(hist("2026-12-18T12:00Z", "2026-12-19T19:00Z"), now)
    assert meta == {"why": "none in window", "nearest_before": "2026-12-18T12:00:00+00:00"}
    # The window's two ends are in it; a minute past either is out.
    for hours, inside in ((20, True), (28, True), (20 - 1 / 60, False), (28 + 1 / 60, False)):
        meta, _ = Y.pick(hist((now - pd.Timedelta(hours=hours)).isoformat()), now)
        assert ("issued_at" in meta) is inside, hours
    assert Y.pick(hist(), now)[0] == {"why": "none kept"}
    # This issue itself, and any after it, are never the comparison.
    assert Y.pick(hist("2026-12-20T12:00Z"), now)[0]["why"] == "none in window"


def test_records_compare_issued_with_issued_and_say_what_is_missing():
    cur = {"days": [{"date": "2026-12-20", "level": "high"}], "discharging": 3, "gap": False, "reporting": 9, "upstream": 10,
           "official": {"key": "k2", "brief": "Advice against bathing"}, "rating": "poor 2026", "sample": "2026-12-19T10:00Z", "algae": None}
    prev = {"days": [{"date": "2026-12-19", "level": "low"}], "discharging": None, "gap": True, "reporting": None, "upstream": 10,
            "official": None, "rating": "poor 2026", "sample": "2026-12-01T10:00Z", "algae": None}
    d = Y.records_diff(prev, cur, "2026-12-20")
    # The earlier issue did not cover today: said, not taken as low.
    assert d["today"] == {"date": "2026-12-20", "was": None, "now": "high", "was_in": False}
    assert d["overflows"]["was"] is None and d["overflows"]["was_gap"] is True
    assert d["official"] == {"was": None, "now": "Advice against bathing"}
    assert d["sample"]["now"] == "2026-12-19T10:00Z" and "rating" not in d and "algae" not in d
    assert Y.records_diff(None, cur, "2026-12-20") == {"in_previous": False}
    # Official advice compared by what it says, not by the day it was checked.
    same = {**cur, "official": {"key": "k2", "brief": "Advice against bathing · checked 20 Dec"}}
    assert "official" not in Y.records_diff(same, cur, "2026-12-20")


def levels(tmp: Path, mm: list) -> Path:
    d = tmp / "levels"
    d.mkdir(parents=True)
    (d / "g.json").write_text(json.dumps({"station": "G", "t0": "2026-12-19T00:00:00Z", "step_min": 60, "mm": mm}))
    return d


def test_the_gauge_reading_24_hours_before_on_its_own_step(tmp_path):
    mm = list(range(100, 136))   # 19 Dec 00:00 to 20 Dec 11:00, hourly
    d = levels(tmp_path, mm)
    rs = {"history": "levels/g.json", "station": "G", "observed_at": "2026-12-20T11:00:00Z", "source": "EA"}
    g = Y.gauge_fact(rs, d, pd.Timestamp("2026-12-20T12:00Z"))
    assert (g["then_at"], g["then_mm"], g["now_at"], g["now_mm"]) == ("2026-12-19T11:00:00Z", 111, "2026-12-20T11:00:00Z", 135)
    # Missing 24 hours before: said, with no comparison.
    mm[11] = None
    g = Y.gauge_fact(rs, levels(tmp_path / "b", mm), pd.Timestamp("2026-12-20T12:00Z"))
    assert g["why"] == "missing then" and "then_mm" not in g
    # Over 6 hours old at the issue: not compared.
    assert Y.gauge_fact(rs, d, pd.Timestamp("2026-12-20T17:30Z"))["why"] == "stale"
    # No level history: nothing to say.
    assert Y.gauge_fact({"history": None}, d, pd.Timestamp("2026-12-20T12:00Z")) is None


def test_rain_is_whole_uk_days_and_missing_is_none():
    rt = {"fetched_at": "x", "days": [{"date": "2026-12-18", "fallen": 0.0}, {"date": "2026-12-20", "fallen": 0.0, "ahead": 1.0}]}
    r = Y.rain_fact(rt, "2026-12-20")
    assert (r["yesterday"], r["yesterday_mm"], r["before"], r["before_mm"]) == ("2026-12-19", None, "2026-12-18", 0.0)
    assert Y.rain_fact(None, "2026-12-20") is None


def test_the_build_step_writes_the_file_from_the_kept_history(tmp_path):
    site, state = tmp_path / "site", tmp_path / "state"
    (site / "data").mkdir(parents=True)
    shutil.copy(OLD, site / "data" / "spots-lite.json")
    h = H.record_and_publish(site, "92a4ebd", now=at(OLD), state=state)
    assert h["yesterday_why"] == "none kept"
    first = json.loads((site / "data" / "since-yesterday.json").read_text())
    assert first["previous"] is None and all("today" not in e for e in first["spots"].values())
    shutil.copy(NEW, site / "data" / "spots-lite.json")
    h = H.record_and_publish(site, "746eddb", now=at(NEW), state=state)
    assert h["yesterday"] == "92a4ebd-20261029T1857Z"
    out = json.loads((site / "data" / "since-yesterday.json").read_text())
    assert out["schema"] == "swimsignal.since-yesterday" and out["today"] == "2026-10-30"
    assert sorted(out["spots"]) == ["avon-warleigh-weir", "medway-tonbridge", "osm-dart-dartington"]
    assert all(e["in_previous"] and e["today"]["was_in"] for e in out["spots"].values())


def test_a_failure_costs_only_this_file(tmp_path, monkeypatch):
    site, state = tmp_path / "site", tmp_path / "state"
    (site / "data").mkdir(parents=True)
    shutil.copy(OLD, site / "data" / "spots-lite.json")
    monkeypatch.setattr(Y, "publish", lambda *a, **k: (_ for _ in ()).throw(ValueError("boom")))
    h = H.record_and_publish(site, "92a4ebd", now=at(OLD), state=state)
    assert h["yesterday_warning"] == "boom" and (site / "data" / "since-last.json").is_file()
