"""The Wharfe twin's prospective log (src/dipcast/river_twin_log.py; docs/RIVER-TWIN-PHASE2-2026-12.md section 8)."""

import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from dipcast import river_twin_log as rtl

FIX = Path(__file__).parent / "fixtures" / "river_twin" / "physics_parity.json"


def test_python_physics_matches_the_backtest_javascript():
    d = json.loads(FIX.read_text())
    got = rtl.physics(d["P"], d["model"])
    assert max(abs(a - b) for a, b in zip(got, d["level"])) < 1e-8


def test_interp_between_and_beyond_listed_leads():
    pairs = [[3, 1.0], [6, 0.4], [12, 0.1]]
    assert rtl.interp(pairs, 1) == 1.0
    assert rtl.interp(pairs, 9) == pytest.approx(0.25)
    assert rtl.interp(pairs, 120) == 0.1


def test_hour_level_needs_two_readings_in_the_hour():
    h = pd.Timestamp("2026-12-16T05:00Z")
    rs = [("2026-12-16T05:00:00Z", 1.0), ("2026-12-16T05:45:00Z", 1.2), ("2026-12-16T06:00:00Z", 9.0)]
    assert rtl.hour_level(rs, h) == pytest.approx(1.1)
    assert rtl.hour_level(rs[:1], h) is None


def mods():
    m = {"params": {"lag": 2, "kq": 6, "ks": 48, "wet": 0}, "line": [0.5, 0.05, 0.01, 0.0], "wMean": 1.0,
         "beta": [[1, 1.0], [120, 0.0]], "q10": [[3, -0.1], [120, -0.3]], "q90": [[3, 0.1], [120, 0.4]]}
    return {"grid": [[54.0, -2.0, ["G1"]], [54.0, -1.9, ["G1"]]], "measures": {"G1": "G1-level-stage-i-15_min-m"},
            "models": {"HY0": {"G1": m}, "HY1": {"G1": {**m, "line": [0.4, 0.06, 0.01, 0.0]}}}}


def fake_rain(now):
    start = pd.Timestamp(now).floor("D") - pd.Timedelta(days=rtl.PAST_DAYS)
    hours = pd.date_range(start, periods=(rtl.PAST_DAYS + rtl.FORECAST_DAYS) * 24, freq="h")
    keys = [h.strftime("%Y-%m-%dT%H") for h in hours]
    return lambda grid: (keys, [[1.0 if i % 10 == 0 else 0.0 for i in range(len(keys))] for _ in grid])


def readings(now):
    h = pd.Timestamp(now).floor("h") - pd.Timedelta(hours=1)
    return lambda m: [((h + pd.Timedelta(minutes=k)).isoformat(), 0.8) for k in (0, 15, 30, 45)]


def test_off_by_default(monkeypatch):
    monkeypatch.delenv("DIPCAST_RIVER_TWIN_LOG", raising=False)
    assert rtl.log_issue(pd.Timestamp("2026-12-16T01:30Z")) == {"on": False}


def test_one_slot_logs_once_with_every_lead(monkeypatch, tmp_path):
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now, db = pd.Timestamp("2026-12-16T01:30Z"), tmp_path / "s.duckdb"
    h = rtl.log_issue(now, "v", path=db, rain_fetch=fake_rain(now), recent=readings(now))
    assert h["state"] == "ok" and h["rows"] == len(rtl.LEADS)
    again = rtl.log_issue(now + pd.Timedelta(hours=2), "v", path=db, rain_fetch=fake_rain(now), recent=readings(now))
    assert again["state"] == "slot done"
    con = duckdb.connect(str(db))
    rows = con.execute(f"SELECT lead, now_m, pers_m, hy1_lo_m, hy1_m, hy1_hi_m FROM {rtl.TABLE} ORDER BY lead").fetchall()
    assert [r[0] for r in rows] == list(rtl.LEADS)
    assert all(r[1] == pytest.approx(0.8) and r[2] == pytest.approx(0.8) and r[3] < r[4] < r[5] for r in rows)


def test_hybrid_starts_from_the_level_at_issue(monkeypatch):
    m = mods()
    P = [0.0] * 300
    f = rtl.forecasts(P, 100, 2.0, "G1", m)
    # beta 1 at lead 1 falling to 0 at 120: at lead 3 the hybrid is close to the level now
    assert abs(f[3]["hy1_m"] - 2.0) < abs(f[120]["hy1_m"] - 2.0)


def test_outside_the_window_and_when_calls_are_not_spare(monkeypatch, tmp_path):
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    assert rtl.log_issue(pd.Timestamp("2026-12-16T07:30Z"), path=tmp_path / "a.duckdb")["state"] == "outside the slot window"
    at = pd.Timestamp("2026-12-16T13:00Z")
    h = rtl.log_issue(at, path=tmp_path / "a.duckdb", spare=lambda w: False, recent=readings(at))
    assert h["state"] == "daily rain ration spent"


def test_the_log_checks_the_daily_ration_not_the_builds_pacing(monkeypatch, tmp_path):
    """From 15 to 16 Dec 2026 the pacing rule (spare_for) left no slot; the log asks only the hard ration."""
    from dipcast.ingest import rainfall
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now = pd.Timestamp("2026-12-16T12:10Z")
    asked, spent = [], []
    monkeypatch.setattr(rainfall, "spare_for", lambda w, now=None: False)
    monkeypatch.setattr(rainfall, "may_spend", lambda w, what, now=None: asked.append((w, what)) or True)
    monkeypatch.setattr(rainfall, "spend", lambda w, what, *a, **k: spent.append((w, what)))
    monkeypatch.setattr(rtl, "fetch_rain", fake_rain(now))
    h = rtl.log_issue(now, "v", path=tmp_path / "r.duckdb", recent=readings(now))
    assert h["state"] == "ok" and h["rows"] == len(rtl.LEADS)
    assert [a[1] for a in asked] == ["river_twin"] and [s[1] for s in spent] == ["river_twin"]
    monkeypatch.setattr(rainfall, "may_spend", lambda w, what, now=None: False)
    h = rtl.log_issue(now + pd.Timedelta(hours=12), "v", path=tmp_path / "r.duckdb",
                      recent=readings(now + pd.Timedelta(hours=12)))
    assert h["state"] == "daily rain ration spent" and h["rows"] == 0


def test_a_failed_gauge_read_drops_only_that_gauge(monkeypatch, tmp_path):
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now = pd.Timestamp("2026-12-16T12:10Z")

    def boom(m):
        raise RuntimeError("EA down")
    h = rtl.log_issue(now, path=tmp_path / "b.duckdb", rain_fetch=fake_rain(now), recent=boom)
    assert h["state"] == "no levels" and h["rows"] == 0 and h["skipped"] == {"readings": ["G1"]}


def _ledger(monkeypatch, now):
    """The real may_spend/spend calls replaced by a recorder; the rain request counted."""
    from dipcast.ingest import rainfall
    spent, fetched = [], []
    monkeypatch.setattr(rainfall, "may_spend", lambda w, what, now=None: True)
    monkeypatch.setattr(rainfall, "spend", lambda w, what, *a, **k: spent.append(w))
    rain = fake_rain(now)
    monkeypatch.setattr(rtl, "fetch_rain", lambda grid: fetched.append(1) or rain(grid))
    return spent, fetched


def test_every_gauge_down_spends_at_most_max_attempts_a_slot(monkeypatch, tmp_path):
    """Review of PR 1027: with no gauge readable, each build in the slot spent 65 calls and saved nothing."""
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now, db = pd.Timestamp("2026-12-16T12:10Z"), tmp_path / "down.duckdb"
    spent, fetched = _ledger(monkeypatch, now)

    def down(m):
        raise RuntimeError("EA down")
    states = [rtl.log_issue(now + pd.Timedelta(minutes=30 * k), "v", path=db, recent=down)["state"] for k in range(5)]
    # 16 Dec 2026 12Z: the gauges are read before the rain, so unreadable gauges cost no calls and no attempt
    assert states == ["no levels"] * 5 and fetched == [] and spent == []
    # a build later in the same slot whose reads work still fills it, as attempt 1
    later = now + pd.Timedelta(hours=3)
    h = rtl.log_issue(later, "v", path=db, recent=readings(later))
    assert h["state"] == "ok" and h["attempt"] == 1 and len(fetched) == 1
    # the next slot starts afresh
    h = rtl.log_issue(pd.Timestamp("2026-12-17T00:20Z"), "v", path=db, recent=readings(pd.Timestamp("2026-12-17T00:20Z")))
    assert h["state"] == "ok" and h["attempt"] == 1 and len(fetched) == 2


def test_levels_without_rain_hours_still_spend_at_most_max_attempts_a_slot(monkeypatch, tmp_path):
    """The attempt cap still holds when the gauges read fine and a rain request yields no rows."""
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now, db = pd.Timestamp("2026-12-16T12:10Z"), tmp_path / "norain.duckdb"
    spent, fetched = _ledger(monkeypatch, now)
    monkeypatch.setattr(rtl, "fetch_rain", lambda grid: fetched.append(1) or ([], []))
    states = [rtl.log_issue(now + pd.Timedelta(minutes=30 * k), "v", path=db, recent=readings(now))["state"]
              for k in range(4)]
    assert states == ["no rows", "no rows", "slot attempts used", "slot attempts used"]
    assert len(fetched) == rtl.MAX_ATTEMPTS == 2 and len(spent) == 2


def test_the_log_reads_levels_with_its_own_longer_timeout(monkeypatch):
    from dipcast.ingest import flows
    seen = {}
    monkeypatch.setattr(flows, "recent_levels", lambda m, limit, timeout: seen.setdefault(m, timeout) and [])
    rtl.read_levels(mods(), pd.Timestamp("2026-12-16T12:10Z"))
    assert set(seen.values()) == {rtl.READ_TIMEOUT_S} and rtl.READ_TIMEOUT_S > flows.EA_TIMEOUT_S


def test_a_failed_rain_request_still_counts_as_an_attempt(monkeypatch, tmp_path):
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now, db = pd.Timestamp("2026-12-16T00:40Z"), tmp_path / "fail.duckdb"
    spent, fetched = _ledger(monkeypatch, now)

    def broken(grid):
        fetched.append(1)
        raise RuntimeError("open-meteo 502")
    monkeypatch.setattr(rtl, "fetch_rain", broken)
    assert [rtl.log_issue(now, "v", path=db, recent=readings(now))["state"] for _ in range(3)] == \
        ["error", "error", "slot attempts used"]
    assert len(fetched) == 2


def test_a_retry_after_a_no_rows_attempt_can_still_fill_the_slot(monkeypatch, tmp_path):
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now, db = pd.Timestamp("2026-12-16T12:10Z"), tmp_path / "retry.duckdb"
    spent, fetched = _ledger(monkeypatch, now)
    monkeypatch.setattr(rtl, "fetch_rain", lambda grid, r=fake_rain(now): fetched.append(1) or
                        (([], []) if len(fetched) == 1 else r(grid)))
    assert rtl.log_issue(now, "v", path=db, recent=readings(now))["state"] == "no rows"
    h = rtl.log_issue(now + pd.Timedelta(minutes=30), "v", path=db, recent=readings(now))
    assert h["state"] == "ok" and h["attempt"] == 2 and h["rows"] == len(rtl.LEADS)
    assert rtl.log_issue(now + pd.Timedelta(hours=1), "v", path=db, recent=readings(now))["state"] == "slot done"
    assert len(fetched) == 2


# ------------------------------------------------------------------ the real frozen file, no stand-in models
def test_the_real_models_file_loads_and_matches_its_frozen_hash():
    rtl.models.cache_clear()
    m = rtl.models()
    assert m is not None, "models file missing or not the frozen one"
    assert set(m["measures"]) == set(m["models"]["HY0"]) and len(m["measures"]) == 10
    assert len(m["grid"]) == 65 and all(any(g in p[2] for p in m["grid"]) for g in m["measures"])


def test_the_real_models_forecast_every_gauge_and_lead():
    rtl.models.cache_clear()
    m = rtl.models()
    for g in m["measures"]:
        P = [0.5 if i % 7 == 0 else 0.0 for i in range(24 * 66)]
        f = rtl.forecasts(P, 24 * 60, 0.6, g, m)
        assert sorted(f) == list(rtl.LEADS)
        for v in f.values():
            assert v["hy0_lo_m"] <= v["hy0_m"] <= v["hy0_hi_m"]
            assert all(abs(v[k]) < 20 for k in ("ph0_m", "hy0_m"))
            assert v["hy1_lo_m"] <= v["hy1_m"] <= v["hy1_hi_m"]
            assert all(abs(v[k]) < 20 for k in ("ph1_m", "hy1_m"))


def test_the_real_hy1_matches_the_backtest_javascript():
    """HY1 as frozen in v3, run by the logger, against backtest.js on the same rain (fixture from backtest.js)."""
    rtl.models.cache_clear()
    m = rtl.models()
    d = json.loads((FIX.parent / "hy1_parity.json").read_text())
    P = [(0.5 if i % 7 == 0 else 0.0) + (3.0 if i % 31 == 0 else 0.0) for i in range(24 * 66)]
    assert set(d["gauges"]) == set(m["models"]["HY1"]) == set(m["measures"])
    for g, by_lead in d["gauges"].items():
        assert m["models"]["HY1"][g]["line"][3] == 0
        f = rtl.forecasts(P, d["t"], d["now_m"], g, m)
        for lead, want in by_lead.items():
            assert f[int(lead)]["ph1_m"] == pytest.approx(want["ph1_m"], abs=1e-9)
            assert f[int(lead)]["hy1_m"] == pytest.approx(want["hy1_m"], abs=1e-9)


def test_log_issue_with_the_real_models_writes_rows(monkeypatch, tmp_path):
    """Only the network is replaced (rain and gauge readings); the models are the frozen file's."""
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    rtl.models.cache_clear()
    now, db = pd.Timestamp("2026-12-16T00:40Z"), tmp_path / "real.duckdb"
    h = rtl.log_issue(now, "v", path=db, rain_fetch=fake_rain(now), recent=readings(now))
    assert h["state"] == "ok" and h["gauges"] == 10 and h["rows"] == 10 * len(rtl.LEADS)
    con = duckdb.connect(str(db))
    assert con.execute(f"SELECT count(DISTINCT models) FROM {rtl.TABLE}").fetchone()[0] == 1
    assert con.execute(f"SELECT min(models) FROM {rtl.TABLE}").fetchone()[0] == rtl.MODELS_SHA256[:16]


# ------------------------------------------------------------------ times (review of PR 1022)
def test_generation_reference_and_target_times_are_kept_apart(monkeypatch, tmp_path):
    """A build at 14:45 forecasts from the 13:00 hour: nominal lead 3 h, effective 1.25 h to the 16:00 target."""
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now, db = pd.Timestamp("2026-12-16T14:45Z"), tmp_path / "t.duckdb"
    h = rtl.log_issue(now, "v", path=db, rain_fetch=fake_rain(now), recent=readings(now), clock=lambda: now)
    assert h["state"] == "ok"
    con = duckdb.connect(str(db))
    r = con.execute(f"""SELECT ref_hour, generated_at, obs_latest_at, target_hour, effective_lead_h FROM {rtl.TABLE}
                        WHERE lead = 3""").fetchone()
    ref, gen, obs, target = (pd.Timestamp(x).tz_convert("UTC") for x in r[:4])
    eff = r[4]
    assert ref == pd.Timestamp("2026-12-16T13:00Z")
    assert gen == now
    assert obs == pd.Timestamp("2026-12-16T13:45Z") and ref <= obs < gen
    assert target == pd.Timestamp("2026-12-16T16:00Z")
    assert eff == pytest.approx(1.25)


def test_generation_time_is_taken_after_the_inputs_are_read(monkeypatch, tmp_path):
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    now = pd.Timestamp("2026-12-16T12:10Z")
    order = []

    def recent(m):
        order.append("read")
        return readings(now)(m)

    def clock():
        order.append("clock")
        return now + pd.Timedelta(minutes=3)
    rtl.log_issue(now, path=tmp_path / "o.duckdb", rain_fetch=fake_rain(now), recent=recent, clock=clock)
    assert order == ["read", "clock"]


def test_horizon_report_separates_nominal_and_effective_leads(monkeypatch, tmp_path):
    monkeypatch.setenv("DIPCAST_RIVER_TWIN_LOG", "1")
    monkeypatch.setattr(rtl, "models", mods)
    db = tmp_path / "h.duckdb"
    for now in (pd.Timestamp("2026-12-16T00:30Z"), pd.Timestamp("2026-12-16T17:50Z")):
        rtl.log_issue(now, path=db, rain_fetch=fake_rain(now), recent=readings(now), clock=lambda now=now: now)
    rep = rtl.horizon_report(db)
    assert sorted(rep) == list(rtl.LEADS)
    assert rep[3]["rows"] == 2
    assert rep[3]["effective_min_h"] == pytest.approx(70 / 60, abs=1e-3)   # made 17:50 from the 16:00 hour: 19:00 target
    assert rep[3]["effective_max_h"] == pytest.approx(1.5)                 # made 00:30 from the 23:00 hour: 02:00 target


def test_gauges_are_read_concurrently_and_one_failure_drops_only_that_gauge():
    import threading
    import time
    many = {"grid": [], "measures": {f"G{i}": f"G{i}-level-stage-i-15_min-m" for i in range(10)}}
    live, peak, lock = [0], [0], threading.Lock()

    def recent(m):
        with lock:
            live[0] += 1
            peak[0] = max(peak[0], live[0])
        time.sleep(0.05)
        with lock:
            live[0] -= 1
        if m.startswith("G3-"):
            raise RuntimeError("EA timed out")
        return [("t", 1.0)]
    read, failed = rtl.read_levels(many, pd.Timestamp("2026-12-16T12:10Z"), recent)
    assert failed == ["G3"] and len(read) == 9 and "G3-level-stage-i-15_min-m" not in read
    assert 1 < peak[0] <= rtl.READ_WORKERS
