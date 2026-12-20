"""RIVER-LEVEL-AHEAD (scripts/river_level_ahead): the pieces the backtest rests on, on made-up rows."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# The scripts import each other by bare name ("fetch"), as another research folder's do: import them with that folder
# first on the path, then put the path and the module cache back, so no other test gets this "fetch".
_DIR = str(Path(__file__).resolve().parents[1] / "scripts" / "river_level_ahead")
_saved = {k: sys.modules.pop(k) for k in ("fetch", "model") if k in sys.modules}
sys.path.insert(0, _DIR)
try:
    import model  # noqa: E402
finally:
    sys.path.remove(_DIR)
    for k in ("fetch", "model"):
        sys.modules.pop(k, None)
    sys.modules.update(_saved)


def test_bands_match_the_tile():
    # flows.RiverState.label: low < 0.15 <= usual < 0.6 <= high < 1.0 <= very high
    assert list(model.band(np.array([0.0, 0.149, 0.15, 0.59, 0.6, 0.99, 1.0, 3.0]))) == [0, 0, 1, 1, 2, 2, 3, 3]


def test_level_now_is_the_last_reading_before_the_cut_and_not_older_than_allowed():
    t = pd.to_datetime(["2025-03-01 03:00", "2025-03-01 04:45", "2025-03-01 05:15"], utc=True)
    lv = pd.Series([1.0, 2.0, 9.0], index=t)
    when = pd.DatetimeIndex(pd.to_datetime(["2025-03-01 05:00", "2025-03-02 05:00"], utc=True))
    got = model.at_or_before(lv, when, 24)
    assert got[0] == 2.0            # 05:15 is after the cut
    assert got[1] == 9.0            # within 24 h
    got = model.at_or_before(lv, pd.DatetimeIndex(pd.to_datetime(["2025-03-03 06:00"], utc=True)), 24)
    assert np.isnan(got[0])         # the last reading is over 24 h old


def test_a_day_of_rain_needs_twenty_hours():
    t = pd.date_range("2025-01-01", periods=48, freq="h", tz="UTC")
    v = pd.Series(1.0, index=t)
    v.iloc[24:29] = np.nan          # day two keeps 19 hours
    s = model.day_sum(v)
    assert s.iloc[0] == 24.0
    assert np.isnan(s.iloc[1])


def test_climatology_uses_only_its_years_and_wraps_the_year_end():
    days = pd.date_range("2019-01-01", "2026-12-31", freq="D")
    daily = pd.Series(np.where(days.year >= 2025, 100.0, 1.0), index=days)
    daily[(days.year < 2025) & (days.dayofyear <= 10)] = 2.0
    c = model.climatology(daily)
    # 31 Jan 2025 is inside the window, but one day in ~120 does not move a median
    assert c[200] == 1.0
    assert c[365] == 1.0 or c[365] == 2.0
    assert c[1] == 2.0 or c[1] == 1.0
    assert not c.isna().any()


def test_features_never_include_a_later_days_rain():
    for k in model.LEADS:
        f = model.feats(k)
        assert all(int(x[3:]) <= k for x in f if x.startswith("f_d"))
        assert "target_m" not in f and "delta_idx" not in f and "clim_m" not in f


# ------------------------------------------------------------------ the build's side (src/dipcast/river_level_ahead.py)
from dipcast import river_level_ahead as rla  # noqa: E402


def test_the_build_uses_the_frozen_inputs_and_hash():
    for k in model.LEADS:
        assert rla.feats(k) == model.feats(k)
    assert rla.BANDS == model.BANDS
    frozen = __import__("json").loads((model.DOCS / "frozen.json").read_text())
    assert rla.MODELS_SHA256 == frozen["models_sha256"]
    assert rla.models() is not None
    assert rla.MODELS_FILE.read_bytes() == (model.DOCS / "frozen_models.pkl").read_bytes()
    assert rla.SHOWN == (1, 2, 3)
    assert set(rla.gauges()) == set(__import__("json").loads((model.DOCS / "result.json").read_text())["leads"]["1"]["by_gauge"])


def test_station_ref_from_a_measure():
    assert rla.ref_of("F1903-level-stage-i-15_min-m") == "F1903"
    assert rla.ref_of("2200TH-level-stage-i-15_min-mASD") == "2200TH"
    assert rla.ref_of(None) is None and rla.ref_of("nonsense") is None


def _fixture(tmp_path, monkeypatch):
    """One gauge's readings every 15 min for 6 days to 05:45 UTC, and rain cache files for its cells."""
    g = rla.gauges()["F1902"]
    t = pd.date_range("2026-11-25 06:00", "2026-12-01 05:45", freq="15min", tz="UTC")
    readings = [(x.isoformat(), 0.5 + 0.0001 * i) for i, x in enumerate(t)][::-1]
    hours = pd.date_range("2026-11-20", "2026-12-06", freq="h", tz="UTC")
    for c in g["cells"]:
        pd.DataFrame({"time": hours, "precip_mm": 0.2}).to_parquet(tmp_path / f"forecast_{c}.parquet")
    monkeypatch.setattr(rla.config, "CACHE", tmp_path.parent)
    (tmp_path.parent / "rain").mkdir(exist_ok=True)
    for c in g["cells"]:
        (tmp_path.parent / "rain" / f"forecast_{c}.parquet").write_bytes((tmp_path / f"forecast_{c}.parquet").read_bytes())
    results = [{"id": "ilkley", "river_state": {"measure": "F1902-level-stage-i-15_min-m", "stale": False}},
               {"id": "lake", "river_state": None}]
    return results, (lambda m: readings)


def test_off_by_default_and_nothing_is_attached(tmp_path, monkeypatch):
    monkeypatch.delenv("DIPCAST_RIVER_LEVEL_AHEAD", raising=False)
    monkeypatch.delenv("DIPCAST_RIVER_LEVEL_AHEAD_SHADOW", raising=False)
    results, recent = _fixture(tmp_path, monkeypatch)
    now = pd.Timestamp("2026-12-01 06:30", tz="UTC")
    assert rla.log_day(results, now, path=tmp_path / "s.duckdb", recent=recent) == {"on": False}
    assert rla.attach(results, now, path=tmp_path / "s.duckdb") == 0
    assert "ahead" not in results[0]["river_state"]


def test_shadow_logs_once_a_day_after_six_and_a_letter_shows_days_1_to_3(tmp_path, monkeypatch):
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD_SHADOW", "1")
    monkeypatch.delenv("DIPCAST_RIVER_LEVEL_AHEAD", raising=False)
    results, recent = _fixture(tmp_path, monkeypatch)
    db = tmp_path / "s.duckdb"
    assert rla.log_day(results, pd.Timestamp("2026-12-01 05:50", tz="UTC"), path=db, recent=recent)["state"] == "before 06:00 UTC"
    got = rla.log_day(results, pd.Timestamp("2026-12-01 06:10", tz="UTC"), path=db, recent=recent)
    assert got["state"] == "ok" and got["rows"] == 4 and got["gauges"] == 1
    assert rla.log_day(results, pd.Timestamp("2026-12-01 09:10", tz="UTC"), path=db, recent=recent)["state"] == "done today"
    assert rla.attach(results, pd.Timestamp("2026-12-01 09:10", tz="UTC"), path=db) == 0   # the shadow alone shows nothing
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD", "b")
    assert rla.attach(results, pd.Timestamp("2026-12-01 09:10", tz="UTC"), path=db) == 1
    a = results[0]["river_state"]["ahead"]
    assert [x["lead"] for x in a] == [1, 2, 3] and [x["day"] for x in a] == ["2026-12-02", "2026-12-03", "2026-12-04"]
    assert results[0]["river_state"]["ahead_wording"] == "b"
    assert all(x["band"] in rla.BAND_NAMES and x["change"] in ("higher", "lower", "same") for x in a)
    assert {x["issued_at"] for x in a} == {"2026-12-01T06:10:00Z"}   # the page says when the forecast was made


def test_a_withheld_gauge_is_logged_but_not_shown(tmp_path, monkeypatch):
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD_SHADOW", "1")
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD", "a")
    results, recent = _fixture(tmp_path, monkeypatch)
    db, now = tmp_path / "s.duckdb", pd.Timestamp("2026-12-01 09:10", tz="UTC")
    monkeypatch.setattr(rla, "withheld", lambda: frozenset({"F1902"}))
    assert rla.log_day(results, now, path=db, recent=recent)["rows"] == 4   # the shadow log stays complete
    assert rla.attach(results, now, path=db) == 0 and "ahead" not in results[0]["river_state"]


def test_the_withheld_list_is_the_release_checks_seven():
    # docs/RIVER-LEVEL-AHEAD-RELEASE-CHECK-2026-12.md: the seven worse than persistence on day 1 and on bands, days 1-3.
    rla.withheld.cache_clear()
    held = rla.withheld()
    assert held == {"43165", "43123", "E21227", "2625", "52111", "4001", "53129"}
    assert held <= set(rla.gauges())
    doc = json.loads(rla.WITHHELD_FILE.read_text())
    assert "pending investigation" in doc["what"] and "RELEASE-CHECK" in doc["source"]


def test_only_todays_issue_is_shown(tmp_path, monkeypatch):
    # A UTC day whose issue has not been made (before 06:00, or a failed log) shows nothing, not yesterday's rows.
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD_SHADOW", "1")
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD", "a")
    results, recent = _fixture(tmp_path, monkeypatch)
    db = tmp_path / "s.duckdb"
    rla.log_day(results, pd.Timestamp("2026-12-01 06:10", tz="UTC"), path=db, recent=recent)
    assert rla.attach(results, pd.Timestamp("2026-12-01 23:50", tz="UTC"), path=db) == 1
    results[0]["river_state"].pop("ahead")
    assert rla.attach(results, pd.Timestamp("2026-12-02 03:00", tz="UTC"), path=db) == 0
    assert "ahead" not in results[0]["river_state"]


def test_each_skipped_gauge_is_counted_by_its_reason(tmp_path, monkeypatch):
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD_SHADOW", "1")
    monkeypatch.delenv("DIPCAST_RIVER_LEVEL_AHEAD", raising=False)
    results, recent = _fixture(tmp_path, monkeypatch)   # F1902 has fresh rain cells
    results += [{"id": "a", "river_state": {"measure": "2200TH-level-stage-i-15_min-mASD"}},   # no rain cells, no fill
                {"id": "b", "river_state": {"measure": "F1906-level-stage-i-15_min-m"}}]   # F1902's cells, so rain
    good = recent("x")

    def rec(m):
        if m.startswith("F1906"):
            return [(t, v) for t, v in good if t < "2026-11-29"]   # last reading two days before the issue
        return good

    got = rla.log_day(results, pd.Timestamp("2026-12-01 06:10", tz="UTC"), path=tmp_path / "s.duckdb", recent=rec,
                      fetch_rain=lambda cells: None, spare_rain=lambda w: True)
    assert got["rows"] == 4 and got["gauges"] == 1 and got["read_by_spots"] == 3
    assert got["skipped"] == {"readings": 0, "no rain": 1, "no level now": 1}
    assert got["skipped_gauges"] == {"no rain": ["2200TH"], "no level now": ["F1906"]}


def test_a_later_build_fills_in_only_the_gauges_still_missing(tmp_path, monkeypatch):
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD_SHADOW", "1")
    monkeypatch.delenv("DIPCAST_RIVER_LEVEL_AHEAD", raising=False)
    monkeypatch.setattr(rla, "READ_TRIES", 1)
    results, recent = _fixture(tmp_path, monkeypatch)
    db, asked = tmp_path / "s.duckdb", []

    def down(m):
        asked.append(m)
        raise TimeoutError("The read operation timed out")

    got = rla.log_day(results, pd.Timestamp("2026-12-01 06:10", tz="UTC"), path=db, recent=down)
    assert got["state"] == "ok" and got["rows"] == 0 and got["skipped"]["readings"] == 1 and len(asked) == 1
    got = rla.log_day(results, pd.Timestamp("2026-12-01 06:40", tz="UTC"), path=db, recent=recent)
    assert got["rows"] == 4 and got["gauges_today"] == 1 and got["logged_before"] == 0
    got = rla.log_day(results, pd.Timestamp("2026-12-01 07:10", tz="UTC"), path=db, recent=down)
    assert got["state"] == "done today" and len(asked) == 1   # nothing asked once every gauge has its rows


def test_readings_are_tried_twice_and_a_slow_gauge_stops_at_the_deadline():
    import time as _t
    tries = []

    def flaky(m):
        tries.append(m)
        if len(tries) == 1:
            raise TimeoutError("first try")
        return [("2026-12-01T06:00:00Z", 1.0)]

    assert rla.read_all({"A": "a"}, flaky) == {"A": [("2026-12-01T06:00:00Z", 1.0)]} and len(tries) == 2
    got = rla.read_all({"S": "s"}, lambda m: _t.sleep(1.0) or [], deadline_s=0.1)
    assert isinstance(got["S"], TimeoutError)


def test_rain_fill_asks_only_for_missing_cells_and_only_from_spare_calls(tmp_path):
    g = rla.gauges()["F1902"]
    have = g["cells"][: len(g["cells"]) // 2 - 1] if len(g["cells"]) > 2 else []
    for c in have:
        pd.DataFrame({"time": pd.date_range("2026-11-20", periods=3, freq="h", tz="UTC"), "precip_mm": 0.0}).to_parquet(
            tmp_path / f"forecast_{c}.parquet")
    asked = []
    out = rla.fill_rain({"F1902": "m"}, fetch=asked.extend, spare=lambda w: True, cache_dir=tmp_path)
    assert out["gauges_short"] == 1 and out["cells"] == len(g["cells"]) - len(have) and out["calls"] > 0
    assert sorted(f"{a:.3f}_{b:.3f}" for a, b in asked) == sorted(set(g["cells"]) - set(have))
    held = rla.fill_rain({"F1902": "m"}, fetch=asked.extend, spare=lambda w: False, cache_dir=tmp_path)
    assert held["held"] and held["calls"] == 0
    assert rla.fill_rain({"F1902": "m"}, done={"F1902"}, fetch=asked.extend, spare=lambda w: True,
                         cache_dir=tmp_path)["cells"] == 0


def test_too_few_fresh_rain_cells_gives_no_forecast(tmp_path):
    g = rla.gauges()["F1902"]
    rain, used = rla.catchment_rain(g["cells"], tmp_path, 0.0)
    assert rain is None and used == 0


def test_the_shadow_log_stops_after_its_last_day(tmp_path, monkeypatch):
    monkeypatch.setenv("DIPCAST_RIVER_LEVEL_AHEAD_SHADOW", "1")
    monkeypatch.delenv("DIPCAST_RIVER_LEVEL_AHEAD", raising=False)
    assert rla.log_day([], pd.Timestamp("2027-06-01 07:00", tz="UTC"), path=tmp_path / "s.duckdb")["state"] == "ended"
