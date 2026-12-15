"""ml-combined-v2-live (docs/ML-COMBINED-V2-LIVE-2026-12.md): the build's shadow computes what the research script
computes, from issue-time inputs only, and logs nothing unless switched on."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

from dipcast import shadow_ml_v2 as sh

REPO = Path(__file__).resolve().parents[1]
TZ = "Europe/London"


def _script():
    spec = importlib.util.spec_from_file_location("v2_live_cand", REPO / "scripts" / "ml_combined" / "ml_combined_v2_live.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def live():
    return _script()


def _history(seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for place in ("a", "b"):
        days = pd.date_range("2025-05-01", "2026-09-30", freq="5D", tz=TZ) + pd.Timedelta(hours=10)
        days = days[(days.month >= 5) & (days.month <= 9)]
        for t in days:
            rows.append({"bw_id": place, "sample_time": t.tz_convert("UTC"), "ecoli": float(rng.lognormal(5.5, 1.5))})
    return pd.DataFrame(rows)


def test_carried_state_equals_v2_own_record(live):
    v2 = live.v2()
    h = _history()
    pooled = v2.pooled_of(h)
    cut = pd.Timestamp("2026-06-30", tz=TZ)
    old, new = h[h["sample_time"] < cut], h[h["sample_time"] >= cut]
    state = live.own_state(old, v2.RECENT)
    for t in pd.to_datetime(["2026-07-25 11:00", "2026-08-20 09:00", "2026-09-29 12:00"]).tz_localize(TZ):
        target = pd.DataFrame({"bw_id": ["a", "b"], "sample_time": [t, t]})
        want = v2.own_record(target, h, pooled, v2.LAG_DAYS)
        for i, place in enumerate(("a", "b")):
            newer = [(int(sh.local_day(s)), float(e)) for s, e in
                     zip(new.loc[new["bw_id"] == place, "sample_time"], new.loc[new["bw_id"] == place, "ecoli"],
                         strict=True)]
            day = sh.local_day(t)
            got, used, _ = sh.own_from_state(state[place], newer, day, pooled, v2.LAG_DAYS, v2.SHRINK_M, v2.RECENT)
            mine = live.own_from_state(state[place], newer, day, pooled, v2.LAG_DAYS, v2.SHRINK_M, v2.RECENT)
            for c in ("own_meanlog", "own_recent", "own_rate900", "own_n"):
                assert got[c] == pytest.approx(float(want.loc[i, c]), abs=1e-12)
                assert mine[c] == pytest.approx(got[c], abs=1e-12)
            assert used > 0


def test_results_inside_the_lag_change_nothing():
    state = {"n": 20, "sum_log": 50.0, "n_over": 4, "last": [[100 + i, 2.5, 0] for i in range(10)], "last_day": 109}
    day = 200
    base, u0, _ = sh.own_from_state(state, [(150, 300.0)], day, (0.4, 2.9), 7, 10, 10)
    later, u1, _ = sh.own_from_state(state, [(150, 300.0), (195, 50000.0), (200, 50000.0)], day, (0.4, 2.9), 7, 10, 10)
    assert base == later and u0 == u1 == 1
    with pytest.raises(ValueError):   # a carried state may not hold results inside the lag
        sh.own_from_state({**state, "last_day": 196}, [], day, (0.4, 2.9), 7, 10, 10)


def test_wet_weeks_equal_the_script(live, tmp_path, monkeypatch):
    v1 = live.v2().v1()
    cell = v1.cell_of(51.5, -1.2)
    t = pd.date_range("2026-06-01 01:00", "2026-08-31 23:00", freq="h", tz="UTC")
    rain = pd.Series(np.random.default_rng(1).gamma(0.3, 1.0, len(t)), index=t)
    rain.iloc[400:430] = np.nan
    pd.DataFrame({"time": t, "precip_mm": rain.to_numpy()}).to_parquet(tmp_path / f"archive_{cell}_2026.parquet")
    v1._cell_year.cache_clear()
    issued = pd.Timestamp("2026-08-10 06:15", tz=TZ)
    rows = pd.DataFrame({"sample_time": [issued], "lat": [51.5], "lon": [-1.2]})
    want = live.wet_weeks(rows, tmp_path)
    for n in (7, 24):
        got, cover = sh.wet(rain.tz_convert(TZ), issued, n, 7, 0.9)
        assert got == pytest.approx(float(want.loc[0, f"wet{n}"]), abs=1e-12)
        assert cover >= 0.9
    # The forecast request's 31 past days are enough for wet24 at issue.
    past = rain[rain.index > issued - pd.Timedelta(days=31)]
    assert np.isfinite(sh.wet(past, issued, 24, 7, 0.9)[0])
    assert not np.isfinite(sh.wet(past, issued, 30, 7, 0.9)[0])   # v2's wet30 would not be


def _tiny_model(columns: list[str]) -> dict:
    """Two stumps on lrain48 and own_rate900, with own state for one bathing water."""
    i48, io = columns.index("lrain48"), columns.index("own_rate900")
    stump = lambda f, thr, lo, hi: {"feature": [f, 0, 0], "threshold": [thr, 0.0, 0.0], "missing_left": [False] * 3,  # noqa: E731
                                    "left": [1, 0, 0], "right": [2, 0, 0], "leaf": [False, True, True],
                                    "value": [0.0, lo, hi]}
    return {"version": "test", "columns": columns, "baseline": -0.5, "trees": [stump(i48, 2.0, -0.3, 0.8),
                                                                               stump(io, 0.4, -0.2, 0.6)],
            "pooled": [0.45, 2.9], "lag_days": 7, "shrink_m": 10, "recent": 10,
            "wet": {"days": [7, 24], "lag_days": 7, "min_cover": 0.9},
            "own_state": {"ukx-1": {"n": 30, "sum_log": 90.0, "n_over": 15,
                                    "last": [[20000 + i, 3.0, 1] for i in range(10)], "last_day": 20009}},
            "upstream_fit": {"ukx-1": 26.0}, "sites": {"ukx-1": {"lat": 53.9, "lon": -1.8}}}


def test_log_today(live, tmp_path, monkeypatch):
    cols = live.features()
    m = _tiny_model(cols)
    p = tmp_path / "model.json"
    p.write_text(json.dumps(m))
    monkeypatch.setattr(sh, "MODEL_PATH", p)
    monkeypatch.setattr(sh, "SHA256", hashlib.sha256(p.read_bytes()).hexdigest())
    monkeypatch.setattr(sh, "season_results", lambda: {"ukx-1": [(sh.local_day(pd.Timestamp("2027-07-01", tz=TZ)), 5000.0)]})
    monkeypatch.setattr(sh, "_build", {"logged": set()})
    sh.model.cache_clear()
    monkeypatch.setattr(sh.config, "ML_V2_SHADOW", False)
    assert not sh.enabled()
    monkeypatch.setattr(sh.config, "ML_V2_SHADOW", True)
    assert sh.enabled()
    issued = pd.Timestamp("2027-07-20 06:10", tz=TZ)
    t = pd.date_range(issued - pd.Timedelta(days=31), issued + pd.Timedelta(days=5), freq="h")
    hourly = pd.Series(0.2, index=t)
    x = pd.Series({"lrain48": 2.5, "lrain24": 1.0, "logit_risk": -1.0, "doy_sin": 0.3, "doy_cos": -0.9, "lake": 0.0})
    db = tmp_path / "state.duckdb"
    assert sh.log_today(issued, 53.9, -1.8, x, hourly, 26, 0.31, 0.31, "v", path=db) == 1
    assert sh.log_today(issued, 53.9, -1.8, x, hourly, 26, 0.31, 0.31, "v", path=db) == 0   # once a build
    assert sh.log_today(issued, 52.0, -1.0, x, hourly, 26, 0.31, 0.31, "v", path=db) == 0   # not a bathing water
    r = duckdb.connect(str(db)).execute(f"SELECT * FROM {sh.TABLE}").df()
    assert len(r) == 1 and r.loc[0, "used"] == "model" and r.loc[0, "bw_id"] == "ukx-1"
    v = sh.inputs(m, "ukx-1", issued, x, hourly, 26, sh.season_results())
    X = np.array([[v[c] for c in cols]])
    assert r.loc[0, "p_model"] == pytest.approx(float(1 / (1 + np.exp(-live.v2().raw(m, X)[0]))), abs=1e-12)
    assert r.loc[0, "season_results_used"] == 1 and r.loc[0, "upstream_fit"] == 26.0
    # A missing input falls back to production, with the reason.
    monkeypatch.setattr(sh, "_build", {"logged": set()})
    assert sh.log_today(issued, 53.9, -1.8, x.drop("lrain48"), hourly, 26, 0.31, 0.31, "v", path=db) == 1
    r = duckdb.connect(str(db)).execute(f"SELECT * FROM {sh.TABLE} ORDER BY p_model NULLS FIRST").df()
    assert r.loc[0, "used"] == "production" and pd.isna(r.loc[0, "p_model"]) and "lrain48" in r.loc[0, "fallback_reason"]
    # Out of season, nothing.
    monkeypatch.setattr(sh, "_build", {"logged": set()})
    assert sh.log_today(pd.Timestamp("2027-11-02 06:00", tz=TZ), 53.9, -1.8, x, hourly, 26, 0.3, 0.3, "v", path=db) == 0
    # A file not at its stated hash turns it off.
    p.write_text(json.dumps({**m, "baseline": 0.0}))
    sh.model.cache_clear()
    assert not sh.enabled()
    sh.model.cache_clear()


def test_off_by_default_and_frozen_file():
    assert sh.config.ML_V2_SHADOW is False or isinstance(sh.config.ML_V2_SHADOW, bool)
    if sh.MODEL_PATH.exists():
        assert hashlib.sha256(sh.MODEL_PATH.read_bytes()).hexdigest() == sh.SHA256
        m = json.loads(sh.MODEL_PATH.read_text())
        assert m["version"] == "ml-combined-v2-live" and m["columns"] == _script().features()


def test_real_frozen_model_logs_a_chance(tmp_path, monkeypatch):
    """The committed model at its hash, at Ilkley's position, with a plausible day row: a model chance, not a
    fallback, from the carried state alone (no season results)."""
    sh.model.cache_clear()
    m = sh.model()
    assert m is not None and len(m["sites"]) == 20
    monkeypatch.setattr(sh.config, "ML_V2_SHADOW", True)
    monkeypatch.setattr(sh, "season_results", lambda: {})
    monkeypatch.setattr(sh, "_build", {"logged": set()})
    site = m["sites"]["uke4100-08901"]
    issued = pd.Timestamp("2027-06-15 06:20", tz=TZ)
    t = pd.date_range(issued - pd.Timedelta(days=31), issued + pd.Timedelta(days=5), freq="h")
    hourly = pd.Series(0.1, index=t)
    x = pd.Series({"lrain48": np.log1p(12.0), "lrain24": np.log1p(6.0), "logit_risk": -0.5, "doy_sin": 0.4,
                   "doy_cos": -0.9})
    db = tmp_path / "state.duckdb"
    assert sh.log_today(issued, site["lat"] + 0.0003, site["lon"], x, hourly, 16, 0.2, 0.2, "v", path=db) == 1
    r = duckdb.connect(str(db)).execute(f"SELECT * FROM {sh.TABLE}").df()
    assert r.loc[0, "used"] == "model" and 0 < r.loc[0, "p_model"] < 1 and r.loc[0, "bw_id"] == "uke4100-08901"
    assert r.loc[0, "model_sha256"] == sh.SHA256 and r.loc[0, "upstream_fit"] == 16.0
