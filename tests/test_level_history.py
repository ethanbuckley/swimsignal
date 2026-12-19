"""The river level chart's data (src/dipcast/level_history.py; preview/river.js; docs/DESIGN.md, "River level over the
last week on a place's page"): readings kept between builds, asked for only since the newest kept, put on the gauge's
own time step with missing slots left null, never filled in."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from dipcast import level_history as lh

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 19, 14, 0, tzinfo=UTC)


def iso(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def quarter_hours(start: datetime, n: int, level: float = 0.5, skip=()) -> list[tuple[str, float]]:
    return [(iso(start + timedelta(minutes=15 * i)), level + i / 1000) for i in range(n) if i not in skip]


def test_gauge_keys():
    assert lh.gauge_key({"measure": "F1902-level-stage-i-15_min-m"}) == "F1902-level-stage-i-15_min-m"
    assert lh.gauge_key({"source": "SEPA", "station_no": "234333"}) == "sepa-234333"
    assert lh.gauge_key({"measure": "../etc/passwd"}) is None   # never a path out of data/levels/
    assert lh.gauge_key({"source": "SEPA"}) is None
    assert lh.gauge_key(None) is None


def test_merge_keeps_one_row_a_time_and_the_window():
    old = NOW - timedelta(days=9)
    rows = lh.merge([], [(iso(old), 1.0), (iso(NOW - timedelta(hours=1)), 0.5)], NOW)
    assert rows == [[int((NOW - timedelta(hours=1)).timestamp()), 0.5]]   # nine days back is past the eight kept
    rows = lh.merge(rows, [(iso(NOW - timedelta(hours=1)), 0.6), (iso(NOW + timedelta(hours=2)), 9.0), ("bad", 1.0)], NOW)
    assert rows == [[int((NOW - timedelta(hours=1)).timestamp()), 0.6]]   # a new value replaces; the future is dropped


def test_asks_only_since_the_newest_kept():
    assert lh.since([], NOW) == NOW - timedelta(days=lh.KEEP_DAYS)
    t = int((NOW - timedelta(minutes=30)).timestamp())
    assert lh.since([[t, 0.4]], NOW) == datetime.fromtimestamp(t + 1, UTC)


def test_a_missing_reading_is_a_null_not_a_value_between():
    rows = lh.merge([], quarter_hours(NOW - timedelta(hours=3), 12, skip={5, 6}), NOW)
    ser = lh.page_series(rows, NOW)
    assert ser["step_min"] == 15 and len(ser["mm"]) == 12
    assert ser["mm"][5] is None and ser["mm"][6] is None
    assert ser["mm"][4] == 504 and ser["mm"][7] == 507   # whole millimetres, as read


def test_an_hourly_gauge_keeps_its_own_step():
    rows = lh.merge([], [(iso(NOW - timedelta(hours=h)), 1.0) for h in range(10, 0, -1)], NOW)
    ser = lh.page_series(rows, NOW)
    assert ser["step_min"] == 60 and None not in ser["mm"]   # hourly readings are not 3 gaps an hour


def test_too_few_readings_draw_nothing():
    assert lh.page_series(lh.merge([], quarter_hours(NOW - timedelta(hours=1), 1), NOW), NOW) is None


def test_the_usual_range_says_where_it_comes_from():
    rows = lh.merge([], quarter_hours(NOW - timedelta(hours=2), 8), NOW)
    ea = lh.page_doc({"station": "Ilkley", "typical_low_m": 0.09, "typical_high_m": 1.8}, rows, NOW)
    assert ea["range"] == {"low_m": 0.09, "high_m": 1.8, "from": "according to the Environment Agency"} and ea["source"] == "EA"
    sepa = lh.page_doc({"source": "SEPA", "typical_low_m": 0.39, "typical_high_m": 1.34}, rows, NOW, (2021, 2026))
    assert sepa["range"]["from"] == "from SEPA daily means, 2021 to 2026"
    none = lh.page_doc({"typical_low_m": None, "typical_high_m": 1.0}, rows, NOW)
    assert none["range"] is None   # no range from the gauge: none drawn, none made up


def spot(i, rs):
    return {"id": f"s{i}", "river_state": rs}


def test_update_writes_one_file_a_gauge_and_names_it(tmp_path):
    ea_rs = {"measure": "F1902-level-stage-i-15_min-m", "station": "Ilkley", "typical_low_m": 0.09, "typical_high_m": 1.8,
             "level_m": 1.1, "stale": False}
    sepa_rs = {"source": "SEPA", "station_no": "234333", "station": "Woodend", "typical_low_m": 0.39, "typical_high_m": 1.34,
               "level_m": 0.9, "stale": False}
    stale = {"measure": "X1-level", "stale": True}
    results = [spot(1, ea_rs), spot(2, dict(ea_rs)), spot(3, sepa_rs), spot(4, stale), spot(5, None)]
    asked = []

    def ea_get(url, params):
        asked.append((url, params["since"]))
        start = NOW - timedelta(hours=4)
        return {"items": [{"dateTime": t, "value": v} for t, v in quarter_hours(start, 16)]}

    sepa_urls = []

    def sepa_get(url):
        sepa_urls.append(url)
        return [{"ts_id": "58482010", "data": [[t, v] for t, v in quarter_hours(NOW - timedelta(hours=4), 16, 0.9)]}]

    picks = tmp_path / "picks.json"
    picks.write_text(json.dumps({"at": NOW.timestamp(), "stations": {"234333": {"recent": "58482010"}}}))
    store, out = tmp_path / "state" / "gauge_levels.json", tmp_path / "site" / "data" / "levels"
    c = lh.update(results, store, out, NOW, ea_get=ea_get, sepa_get=sepa_get, sepa_picks=picks)
    assert c["gauges"] == 2 and c["requests"] == 2 and c["failed"] == 0 and c["files"] == 2
    assert len(asked) == 1 and asked[0][1] == iso(NOW - timedelta(days=lh.KEEP_DAYS))   # one gauge, two spots: one request
    assert "ts_id=58482010" in sepa_urls[0]
    assert results[0]["river_state"]["history"] == results[1]["river_state"]["history"] == "levels/F1902-level-stage-i-15_min-m.json"
    assert results[2]["river_state"]["history"] == "levels/sepa-234333.json"
    assert "history" not in results[3]["river_state"]
    doc = json.loads((out / "sepa-234333.json").read_text())
    assert doc["range"]["from"] == "from SEPA daily means, 2021 to 2026" and len(doc["mm"]) == 16
    # The next build asks only since the newest kept reading.
    asked.clear()
    lh.update(results, store, None, NOW + timedelta(minutes=30), ea_get=ea_get, sepa_get=sepa_get, sepa_picks=picks)
    assert asked[0][1] == iso(NOW - timedelta(hours=4) + timedelta(minutes=15 * 15, seconds=1))


def test_a_failed_request_keeps_what_was_kept(tmp_path):
    rs = {"measure": "F1902-level-stage-i-15_min-m", "level_m": 1.0, "stale": False}
    store = tmp_path / "gauge_levels.json"
    lh.write_store(store, {"F1902-level-stage-i-15_min-m": lh.merge([], quarter_hours(NOW - timedelta(hours=2), 6), NOW)})

    def boom(url, params):
        raise TimeoutError("slow")
    results = [spot(1, rs)]
    c = lh.update(results, store, tmp_path / "out", NOW, ea_get=boom)
    assert c["failed"] == 1 and c["files"] == 1   # the kept readings still draw
    assert len(lh.read_store(store)["F1902-level-stage-i-15_min-m"]) == 6
    assert results[0]["river_state"]["history"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_the_chart_in_the_page():
    r = subprocess.run(["node", "--test", str(ROOT / "tests" / "site_river_chart.test.cjs")], capture_output=True, text=True,
                       timeout=60, check=False)
    assert r.returncode == 0, r.stdout + r.stderr
