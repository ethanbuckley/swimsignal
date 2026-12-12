"""C1 at the river spots that are an EA sampling point (src/dipcast/water_temp_c1.py, scripts/water_temp_c1_spots.py,
docs/WATER-TEMP-SUMMER-2026-12.md): off by default with the build's output unchanged, on it moves only the matched
spots' summer figure by the frozen offset, and the frozen offsets reproduce #916's held-out result."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from dipcast import config, water_temp_c1
from dipcast.model import water_temp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "water_temperature_model_eval"))

ILKLEY = {"id": "bw-uke4100-08901", "name": "Wharfe at Cromwheel, Ilkley", "kind": "river", "lat": 53.93189, "lon": -1.81618}
MATCHED = {"bw-uke4100-08901": "NE-49705000", "bw-ukd4308-46501": "NW-88003439", "eden-armathwaite": "NW-88006301",
           "barle-tarr-steps": "SW-70581085", "fowey-respryn": "SW-81520205", "south-tyne-featherstone": "NE-43200307",
           "osm-test-chilbolton": "SO-G0003926"}


def hourly_air(end: str, temp: float = 16.0, days: int = 31) -> pd.DataFrame:
    start = pd.Timestamp(end, tz="Europe/London") - pd.Timedelta(days=days - 1)
    t = pd.date_range(start, pd.Timestamp(end, tz="Europe/London") + pd.Timedelta(days=1), freq="h",
                      inclusive="left").tz_convert("UTC")
    return pd.DataFrame({"time": t, "air_c": float(temp), "precip_mm": 0.0, "elevation_m": 80.0})


def spots() -> list[dict]:
    return [dict(ILKLEY), {"id": "r", "name": "A river", "kind": "river", "lat": 53.9, "lon": -1.8},
            {"id": "s", "name": "A small lake", "kind": "lake", "lat": 54.4, "lon": -2.9, "location": {"lake_area_km2": 0.4}}]


def run(day: str, temp: float = 16.0) -> tuple[list[dict], dict]:
    import build_site
    r = spots()
    h = build_site.attach_water_temperature_estimate(r, forecast=lambda c: hourly_air(day, temp), model=water_temp.load(),
                                                     upstream=lambda s: 50.0, now=pd.Timestamp(f"{day}T09:00", tz="Europe/London"))
    return r, h


# Today's output for these inputs, from the build step as it was before C1 (main at 90c176ad), as JSON.
BEFORE_JULY = ('[{"id": "bw-uke4100-08901", "kind": "river", "lat": 53.93189, "lon": -1.81618, "name": "Wharfe at Cromwheel, Ilkley", '
               '"water_temp_est": {"air_7d_c": 16.2, "date": "2026-07-14", "route": "river_model", "temp_c": 16, "tested": true, '
               '"typical_c": 1.56, "within_c": 2.0}}, {"id": "r", "kind": "river", "lat": 53.9, "lon": -1.8, "name": "A river", '
               '"water_temp_est": {"air_7d_c": 16.2, "date": "2026-07-14", "route": "river_model", "temp_c": 16, "tested": true, '
               '"typical_c": 1.56, "within_c": 2.0}}, {"id": "s", "kind": "lake", "lat": 54.4, "location": {"lake_area_km2": 0.4}, '
               '"lon": -2.9, "name": "A small lake", "water_temp_est": {"air_7d_c": 16.2, "date": "2026-07-14", "route": "lake_model", '
               '"temp_c": 19, "tested": false, "typical_c": 1.7}}]')
BEFORE_JULY_HEALTH = ('{"days_ahead": {"none": {"kind": 1, "month": 2}, "spots": 0}, "estimated": 3, "missing": {}, '
                      '"routes": {"lake_model": 1, "river_model": 2}}')


def as_json(x) -> str:
    return json.dumps(x, sort_keys=True)


# ---- the switch off ------------------------------------------------------------------------------------------------
def test_switch_off_gives_todays_output_byte_for_byte(monkeypatch):
    monkeypatch.setattr(config, "WATER_TEMP_C1", False)

    def boom(*a, **k):
        raise AssertionError("C1 called with its switch off")
    monkeypatch.setattr(water_temp_c1, "load", boom)
    monkeypatch.setattr(water_temp_c1, "apply", boom)
    r, h = run("2026-07-14")
    assert as_json(r) == BEFORE_JULY and as_json(h) == BEFORE_JULY_HEALTH


def test_the_switch_is_on_unless_set_to_0(monkeypatch):
    # 12 December 2026: Ethan switched C1 on. The workflow passes no value, so unset means on; "0" is the way off.
    import importlib
    for value, on in (("", True), ("1", True), ("true", True), ("0", False)):
        monkeypatch.setenv("DIPCAST_WATER_TEMP_C1", value)
        assert importlib.reload(config).WATER_TEMP_C1 is on
    monkeypatch.delenv("DIPCAST_WATER_TEMP_C1")
    assert importlib.reload(config).WATER_TEMP_C1 is True


def test_the_log_has_its_old_columns_with_the_switch_off(tmp_path, monkeypatch):
    import build_site
    monkeypatch.setattr(config, "WATER_TEMP_C1", False)
    r, _ = run("2026-07-14")
    log = tmp_path / "w.parquet"
    assert build_site.log_water_temp_estimates(r, pd.Timestamp("2026-07-14T08:00Z"), log) == 3
    assert list(pd.read_parquet(log).columns) == ["issued_at", "spot", "kind", "date", "route", "temp_c", "air_7d_c", "sensor_c",
                                                  "sensor_at", "sensor_km", "sensor_dir"]


# ---- the switch on -------------------------------------------------------------------------------------------------
def test_switch_on_moves_only_the_matched_spots_summer_figure_by_its_frozen_offset(monkeypatch, tmp_path):
    import build_site
    monkeypatch.setattr(config, "WATER_TEMP_C1", True)
    off = json.loads(BEFORE_JULY)
    r, h = run("2026-07-14")
    m = water_temp.load()
    raw = water_temp_c1.river_raw(m, hourly_air("2026-07-14"), pd.Timestamp("2026-07-14"), 50.0, 80.0)
    e = r[0]["water_temp_est"]
    assert e["temp_c"] == round(max(0.0, raw + 1.4344)) == 17 and off[0]["water_temp_est"]["temp_c"] == 16   # Ilkley: -1.43
    assert e["c1"] == {"point": "NE-49705000", "offset_c": -1.4344, "live_temp_c": 16}
    assert {k: v for k, v in e.items() if k not in ("temp_c", "c1")} == {k: v for k, v in off[0]["water_temp_est"].items()
                                                                          if k != "temp_c"}   # words unchanged
    assert r[1] == off[1] and r[2] == off[2]   # a river that is not an EA point, and a lake: as before
    assert h["c1"] == {"spots": 7, "applied": 1}
    # the log keeps the live figure beside the one shown
    log = tmp_path / "w.parquet"
    build_site.log_water_temp_estimates(r, pd.Timestamp("2026-07-14T08:00Z"), log)
    d = pd.read_parquet(log).set_index("spot")
    assert d.loc[ILKLEY["id"], "temp_c"] == 17 and d.loc[ILKLEY["id"], "c1_live_temp_c"] == 16
    assert d.loc[ILKLEY["id"], "c1_offset_c"] == -1.4344 and np.isnan(d.loc["r", "c1_live_temp_c"])


def test_switch_on_leaves_october_to_april_and_the_days_ahead_alone(monkeypatch):
    monkeypatch.setattr(config, "WATER_TEMP_C1", False)
    before, hb = run("2026-11-10", temp=8.0)
    monkeypatch.setattr(config, "WATER_TEMP_C1", True)
    after, ha = run("2026-11-10", temp=8.0)
    assert before == after and ha.pop("c1") == {"spots": 7, "applied": 0} and ha == hb
    assert after[0]["water_temp_est"]["route"] == "river_off_season"


def test_apply_needs_a_matched_spot_the_tested_route_and_the_live_figure():
    m, h, d = water_temp.load(), hourly_air("2026-08-01", 18.0), pd.Timestamp("2026-08-01")
    est = water_temp.estimate_any(m, h, d, "river", upstream=200.0, elevation=40.0)
    spots = water_temp_c1.load()
    kw = dict(upstream=200.0, elevation=40.0)
    assert water_temp_c1.apply(est, "r", spots, m, h, d, **kw) is est                                  # not an EA point
    assert water_temp_c1.apply({**est, "route": "lake_model"}, ILKLEY["id"], spots, m, h, d, **kw)["temp_c"] == est["temp_c"]
    assert water_temp_c1.apply(None, ILKLEY["id"], spots, m, h, d, **kw) is None
    wrong = {**est, "temp_c": est["temp_c"] + 3}   # not the figure the rebuilt estimate gives: left alone
    assert water_temp_c1.apply(wrong, ILKLEY["id"], spots, m, h, d, **kw) is wrong
    got = water_temp_c1.apply(est, "osm-test-chilbolton", spots, m, h, d, **kw)   # +0.99: reads cooler
    raw = water_temp_c1.river_raw(m, h, d, **kw)
    assert got["temp_c"] == round(raw - 0.9886) and got["c1"]["live_temp_c"] == est["temp_c"]


@pytest.mark.parametrize("temp", [4.0, 11.0, 16.0, 21.0, 26.0])
@pytest.mark.parametrize("upstream,elevation", [(None, None), (8.0, 220.0), (900.0, 15.0)])
def test_the_rebuilt_estimate_rounds_to_the_live_one(temp, upstream, elevation):
    m = water_temp.load()
    for day in ("2026-05-20", "2026-07-14", "2026-09-28"):
        h, d = hourly_air(day, temp), pd.Timestamp(day)
        live = water_temp.estimate_any(m, h, d, "river", upstream=upstream, elevation=elevation)
        assert water_temp_c1.shown(water_temp_c1.river_raw(m, h, d, upstream, elevation)) == live["temp_c"]


def test_the_frozen_water_temperature_code_is_untouched():
    from dipcast import water_temp_ahead
    assert water_temp_ahead.frozen_ok()   # C1 lives in its own file: the days ahead stay on


# ---- the spots file ------------------------------------------------------------------------------------------------
def test_the_spots_file_copies_the_frozen_offsets_for_the_matched_spots_only():
    frozen = ROOT / "data" / "research" / "water_temp_point_offsets.v1.json"
    assert hashlib.sha256(frozen.read_bytes()).hexdigest() == water_temp_c1.OFFSETS_SHA
    offs = json.loads(frozen.read_text())["offsets"]
    doc = json.loads(water_temp_c1.SPOTS_FILE.read_text())
    assert doc["offsets_sha256"] == water_temp_c1.OFFSETS_SHA
    assert {s: v["point"] for s, v in doc["spots"].items()} == MATCHED
    assert all(v["offset_c"] == offs[v["point"]] for v in doc["spots"].values())
    assert "osm-dart-dartington" in doc["not_matched"] and "osm-dart-dartington" not in doc["spots"]
    rivers = pd.concat([pd.read_csv(ROOT / f) for f in ("spots.csv", "spots-osm.csv")]).query("kind == 'river'")
    assert set(MATCHED) <= set(rivers["id"])
    assert set(water_temp_c1.load()) == set(MATCHED)


def test_the_script_writes_the_same_spots_file():
    import water_temp_c1_spots as t
    body = t.spot_offsets(json.loads((ROOT / "data" / "research" / "water_temp_point_offsets.v1.json").read_text())["offsets"])
    assert body == json.loads(water_temp_c1.SPOTS_FILE.read_text())["spots"]


def test_a_spots_file_not_made_from_the_frozen_offsets_is_refused(tmp_path):
    p = tmp_path / "s.json"
    doc = json.loads(water_temp_c1.SPOTS_FILE.read_text())
    p.write_text(json.dumps({**doc, "offsets_sha256": "0" * 64}))
    assert water_temp_c1.load(p) == {}
    assert water_temp_c1.load(tmp_path / "missing.json") == {}


def test_the_scripts_pure_parts():
    import water_temp_c1_spots as t
    a = pd.DataFrame({"day": [1, 2, 3], "temp": [10.0, 12.0, 14.0], "at": pd.to_datetime(["2024-06-01 10:00"] * 3)})
    b = pd.DataFrame({"day": [2, 3, 4], "temp": [12.5, 13.0, 9.0], "at": pd.to_datetime(["2024-06-01 10:30"] * 3)})
    got = t.same_day_pairs(a, b)
    assert got["days"] == 2 and got["mean_diff"] == pytest.approx(-0.25) and got["max_abs_diff"] == 1.0
    assert got["minutes_apart_median"] == 30
    assert t.same_day_pairs(a, b.assign(day=[7, 8, 9])) == {"days": 0}
    assert t.rounded_grid(280000, 61300) and not t.rounded_grid(367206, 561066)


# ---- #916's held-out result, from the frozen file ------------------------------------------------------------------
def test_the_frozen_offsets_reproduce_916s_held_out_rmse():
    import water_temp_c1_spots as t
    if not t.so.HELD_OUT.exists():
        pytest.skip("the model test's private held-out rows are not on this machine")
    ho, live, cand = t.heldout()
    temp = ho["temp"].to_numpy(float)
    rmse = lambda e: math.sqrt(float(np.mean(e * e)))  # noqa: E731
    assert len(ho) == 66577 and ho["group"].nunique() == 3798
    assert round(rmse(live - temp), 2) == 1.52 and round(rmse(cand - temp), 2) == 1.30
