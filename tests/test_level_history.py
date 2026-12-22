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


BELLEVER = {"typical_low_m": 0.451, "typical_high_m": 1.5, "record_low_m": 0.35, "record_high_m": 2.243}
NO_RECORD = {"typical_low_m": 0.451, "typical_high_m": 1.5}


def series(*levels: float, end: datetime = NOW) -> list:
    n = len(levels)
    return [[int((end - timedelta(minutes=15 * (n - 1 - i))).timestamp()), v] for i, v in enumerate(levels)]


@pytest.mark.parametrize("rs", [BELLEVER, NO_RECORD])
def test_a_lone_fault_is_a_gap(rs):
    rows = series(0.84, 0.843, 0.848, 856.7, 0.826, 0.833, 0.838)   # as the EA sent Bellever's, 21 December 2026
    good = lh.trusted(rows, rs)
    assert [v for _, v in good] == [0.84, 0.843, 0.848, 0.826, 0.833, 0.838]
    assert lh.page_series(good, NOW)["mm"][3] is None
    for i in (0, 6):   # first or last in the window, with a neighbour on one side only
        edge = [list(r) for r in rows if r[1] < 5]
        edge[i if i == 0 else -1][1] = 856.7
        assert max(v for _, v in lh.trusted(edge, rs)) < 1


def test_a_fault_well_under_the_record_limit_is_a_gap_too():
    assert max(v for _, v in lh.trusted(series(0.8, 0.8, 2.6, 0.8, 0.8, 0.8, 0.8), BELLEVER)) == 0.8
    assert min(v for _, v in lh.trusted(series(1.4, 1.4, 1.4, 0.0, 1.4, 1.4, 1.4), BELLEVER)) == 1.4


def test_a_fault_that_lasts_is_left_out_where_the_gauge_has_a_record():
    assert max(v for _, v in lh.trusted(series(0.8, 0.8, 0.8, *[856.7] * 8, 0.8), BELLEVER)) == 0.8


def test_a_record_flood_is_kept_whole():
    flood = series(0.8, 0.9, 1.2, 1.7, 2.3, 2.9, 3.2, 3.1, 2.6, 2.0)   # a metre past the gauge's highest
    assert lh.trusted(flood, BELLEVER) == flood
    jump = series(0.8, 0.8, 0.8, 0.8, 0.8, 2.2, 2.3, 2.4, 2.4)   # over the usual range's width in one step
    assert lh.trusted(jump, BELLEVER) == jump
    assert lh.trusted(jump[:7], BELLEVER) == jump[:5]   # not yet confirmed


def test_with_nothing_to_judge_by_the_readings_are_as_sent():
    rows = series(0.8, 5.0, 0.8)
    assert lh.trusted(rows, {}) == rows and lh.trusted([], BELLEVER) == []


def test_a_suspect_latest_reading_gives_way_or_nothing_is_shown():
    def spot():
        return {"river_state": {"station": "Bellever", "measure": "46123-m", "level_m": 856.7, "observed_at": iso(NOW),
                                "stale": False, "label": "very high", "index": 816.0, **BELLEVER}}
    r = spot()
    kept = {"46123-m": series(0.7, 0.7, 0.7, 0.71, end=NOW - timedelta(minutes=15))}
    assert lh.screen([r], kept, NOW) == 1
    assert (r["river_state"]["level_m"], r["river_state"]["label"]) == (0.71, "normal")
    assert r["river_state"]["observed_at"] == iso(NOW - timedelta(minutes=15))
    r = spot()
    assert lh.screen([r], {}, NOW) == 1 and r["river_state"] is None   # no other reading: no level, not a wrong one
    r = spot()
    r["river_state"]["level_m"] = 0.72
    assert lh.screen([r], kept, NOW) == 0 and r["river_state"]["level_m"] == 0.72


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


def test_a_build_without_the_gauge_keeps_its_week(tmp_path):
    # A build whose latest-levels lookup failed has no EA gauge at any spot: the kept readings stay for the next build.
    store = tmp_path / "gauge_levels.json"
    lh.write_store(store, {"F1902-level-stage-i-15_min-m": [[(NOW - timedelta(hours=1)).timestamp(), 1.0]],
                           "gone": [[(NOW - timedelta(days=9)).timestamp(), 1.0]]})
    lh.update([spot(1, None)], store, None, NOW)
    assert list(lh.read_store(store)) == ["F1902-level-stage-i-15_min-m"]


def test_the_spot_takes_the_newest_kept_reading():
    # 19 Dec 2026, Ilkley: the latest lookup gave 16:00, 0.976 m; the history asked after it had 16:15, 0.964 m. The row
    # and the chart's last point must be the same reading, so the row moves on to 16:15 (label worked out again).
    rs = {"station": "Ilkley", "level_m": 0.976, "observed_at": "2026-12-19T16:00:00Z", "typical_low_m": 0.09,
          "typical_high_m": 1.8, "index": 0.52, "label": "normal", "age_hours": 0.7, "stale": False, "rise_6h_m": -0.02}
    now = datetime(2026, 12, 19, 16, 47, tzinfo=UTC)
    t = datetime(2026, 12, 19, 16, 15, tzinfo=UTC).timestamp()
    assert lh.newest_reading(rs, [[t - 900, 0.976], [t, 0.964]], now)
    assert rs["observed_at"] == "2026-12-19T16:15:00Z" and rs["level_m"] == 0.964 and rs["label"] == "normal"
    assert rs["index"] == round((0.964 - 0.09) / 1.71, 2) and rs["age_hours"] == 0.5 and rs["rise_6h_m"] == -0.02
    # Same time or older: nothing moves. A kept reading too old to be current never replaces one.
    assert not lh.newest_reading(rs, [[t, 0.9]], now) and rs["level_m"] == 0.964
    old = {**rs, "observed_at": "2026-12-17T10:00:00Z"}
    assert not lh.newest_reading(old, [[now.timestamp() - 30 * 3600, 1.0]], now) and old["level_m"] == 0.964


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
