"""The forecast engine shadow (src/dipcast/engine/, docs/FORECAST-ENGINE-2026-12.md), on synthetic fixtures only."""
import dataclasses
import json
import math

import duckdb
import numpy as np
import pandas as pd
import pytest

from dipcast import verification_archive as va
from dipcast.engine import build, engine, features, models, monitor, replay, schedule, storage
from dipcast.engine.inputs import SPECS, Snapshot, Value, as_of, check
from dipcast.forecast_log import POINT_COLUMNS, append_rows
from dipcast.forecast_log import _conn as state_conn

T = pd.Timestamp("2026-12-16T07:00:00Z")
RIVER_BW = "uke4100-08901"           # Wharfe at Cromwheel (53.93189, -1.81618)
RAYRIGG = "ukd1203-45675"            # a lake in the winter seal


def H(h):
    return pd.Timedelta(hours=h)


def snap(t=T, location=RIVER_BW, lead=0, **over):
    """A full snapshot: every input fresh and held before t, unless `over` replaces one (None drops it)."""
    vals = {
        "production_p": Value("production_p", 0.12, t - H(0.2), t - H(0.2), "fixture"),
        "rain_48h": Value("rain_48h", 8.0, t - H(1), t - H(0.5), "fixture"),
        "rain_obs_24h": Value("rain_obs_24h", 4.0, t - H(1), t - H(0.75), "fixture"),
        "rain_fcst_day": Value("rain_fcst_day", 6.0, t - H(5), t - H(1.5), "fixture"),
        "flow_ratio": Value("flow_ratio", 1.8, t - H(1), t - H(0.5), "fixture"),
        "base_rate": Value("base_rate", 0.15, t, t, "fixture"),
    }
    for k, v in over.items():
        if v is None:
            vals.pop(k, None)
        else:
            vals[k] = v
    day = (t.tz_convert("Europe/London").normalize() + pd.Timedelta(days=lead)).date().isoformat()
    return Snapshot(t, location, 53.93189, -1.81618, "river", day, lead, vals)


# ------------------------------------------------------------------ inputs
def test_every_check_state():
    s = SPECS["rain_obs_24h"]
    assert check(None, s, T).state == "missing"
    assert check(Value("r", float("nan"), T, T), s, T).state == "missing"
    assert check(Value("r", 1.0, T - H(1), None), s, T).state == "inconsistent"           # no available_at
    assert check(Value("r", 1.0, T, T - H(1)), s, T).state == "inconsistent"              # read after it was held
    assert check(Value("r", -2.0, T - H(1), T - H(1)), s, T).state == "inconsistent"      # out of range
    assert check(Value("r", 1.0, T - H(1), T + H(0.1)), s, T).state == "not_yet_available"
    assert check(Value("r", 1.0, T - H(4), T - H(1)), s, T).state == "stale"
    assert check(Value("r", 1.0, T - H(2), T - H(1)), s, T).state == "ok"


def test_a_cross_check_marks_inconsistent_rain():
    c = snap(rain_obs_24h=Value("rain_obs_24h", 90.0, T - H(1), T - H(1))).checks()
    assert c["rain_obs_24h"].state == "inconsistent" and c["rain_48h"].state == "ok"


def test_as_of_gives_only_what_was_held_and_the_latest_revision():
    s = pd.DataFrame({"valid_at": [T - H(3), T - H(2), T - H(1), T - H(2)],
                      "available_at": [T - H(2.5), T - H(1.5), T + H(1), T - H(0.5)],   # third arrives late; fourth revises the second
                      "value": [1.0, 2.0, 3.0, 2.5]})
    v = as_of(s, "x", T)
    assert v.value == 2.5 and v.valid_at == T - H(2) and v.available_at == T - H(0.5)
    assert as_of(s, "x", T - H(3)) is None
    assert as_of(s, "x", T + H(2)).value == 3.0


def test_snapshot_round_trips_and_fingerprints():
    a = snap()
    b = Snapshot.from_json(json.loads(json.dumps(a.to_json())))
    assert b.fingerprint() == a.fingerprint()
    later = dataclasses.replace(a, issued_at=T + H(1))
    assert later.fingerprint() != a.fingerprint() and later.inputs_fingerprint() == a.inputs_fingerprint()


# ------------------------------------------------------------------ registry and models
def plumbing() -> list:
    """The retired f1 entries (production, climatology and the two hand-set log-linear placeholders) made active again
    for features f2 at fresh hashes: the plumbing tests below exercise every family and cadence with them."""
    import dataclasses
    out = []
    for m in _LOAD():
        if m.status != "retired":
            continue
        m = dataclasses.replace(m, features_version=feat_version())
        out.append(dataclasses.replace(m, status="active", stated_sha=m.sha()))
    return out


def feat_version() -> str:
    return features.FEATURES_VERSION


_LOAD = models.load


@pytest.fixture(autouse=True)
def _plumbing_registry(monkeypatch, request):
    """Every test but those named test_real_registry_* runs the engine on the plumbing registry; the committed registry's
    recipe models have their own tests."""
    if not request.node.name.startswith("test_real_registry_"):
        monkeypatch.setattr(models, "load", lambda *a, **k: plumbing())


def test_real_registry_is_at_its_hashes_with_one_reference():
    reg = models.load()
    assert all(m.sha() == m.stated_sha for m in reg)                       # retired entries too: never edited
    assert all(m.verified() == (True, "") for m in reg if m.status == "active")
    assert [m.name for m in reg if m.role == "reference" and m.status == "active"] == ["production"]
    # every f1 entry is retired, not deleted
    assert {m.key for m in reg if m.status == "retired"} == {"production@1", "climatology@1", "rain48@0.1",
                                                             "issue_rain@0.1"}


def test_chance_and_interval_come_from_one_distribution():
    m = next(x for x in plumbing() if x.name == "issue_rain")
    f = features.features(snap(), snap().checks())
    p = m.predict(f)
    sigma = m.params["sigma"]
    assert p.q50 == pytest.approx((p.q10 + p.q90) / 2)
    assert p.p == pytest.approx(1 - models._phi((models.LOG10_900 - p.q50) / sigma))
    clim = next(x for x in plumbing() if x.name == "climatology")
    assert clim.predict(f).p == pytest.approx(0.15, abs=1e-6)        # climatology gives back the base rate
    assert models._phi(models._phi_inv(0.9)) == pytest.approx(0.9, abs=1e-9)


def test_more_rain_raises_the_rain_models_chance():
    m = next(x for x in plumbing() if x.name == "rain48")
    lo = m.predict(features.features(snap(), snap().checks())).p
    wet = snap(rain_48h=Value("rain_48h", 40.0, T - H(1), T - H(0.5)))
    assert m.predict(features.features(wet, wet.checks())).p > lo


# ------------------------------------------------------------------ one issue
def _by_model(rows):
    return {r["model"]: r for _, r in rows.iterrows()}


def test_all_models_issue_when_inputs_are_good():
    rows, snaps, s = engine.issue([snap()])
    r = _by_model(rows)
    assert set(r) == {"production", "climatology", "rain48", "issue_rain"}
    assert all(r[m]["used"] == m and r[m]["fallback_reason"] is None for m in r)
    assert r["production"]["p"] == pytest.approx(0.12) and math.isnan(r["production"]["q10"])
    assert list(snaps) == [rows["snapshot_sha"].iloc[0]] and s["rows"] == 4


def test_a_stale_input_falls_back_to_production_and_says_why():
    stale = Value("rain_obs_24h", 4.0, T - H(5), T - H(4))
    r = _by_model(engine.issue([snap(rain_obs_24h=stale)])[0])
    ir = r["issue_rain"]
    assert ir["used"] == "production" and ir["p"] == pytest.approx(0.12) and pd.isna(ir["p_model"])
    assert "rain_obs_24h stale" in ir["fallback_reason"]
    assert r["rain48"]["used"] == "rain48"                            # a model that does not need it still runs


def test_a_value_not_yet_held_at_issue_is_refused_not_used():
    late = Value("rain_fcst_day", 30.0, T - H(1), T + H(0.25))
    r = _by_model(engine.issue([snap(rain_fcst_day=late)])[0])
    assert r["issue_rain"]["used"] == "production" and "not_yet_available" in r["issue_rain"]["fallback_reason"]
    assert "not_yet_available" in json.loads(r["issue_rain"]["input_states"])["rain_fcst_day"]


def test_an_optional_input_may_be_missing():
    r = _by_model(engine.issue([snap(flow_ratio=None)])[0])
    assert r["issue_rain"]["used"] == "issue_rain"


def test_with_production_missing_too_nothing_is_issued():
    r = _by_model(engine.issue([snap(production_p=None, rain_obs_24h=None)])[0])
    assert r["issue_rain"]["used"] == "none" and pd.isna(r["issue_rain"]["p"])
    assert r["production"]["used"] == "none"


def test_a_tampered_registry_entry_is_not_run():
    reg = plumbing()
    bad = [dataclasses.replace(m, params={**m.params, "intercept": 9.0}) if m.name == "rain48" else m for m in reg]
    rows, _, s = engine.issue([snap()], bad)
    r = _by_model(rows)
    assert r["rain48"]["used"] == "production" and "not at its stated sha256" in r["rain48"]["fallback_reason"]
    assert "rain48@0.1" in s["model_off"]


# ------------------------------------------------------------------ schedule
def test_cadence_and_unchanged_inputs():
    last = schedule.Last(T, "fp")
    assert schedule.due("15min", T + H(0.2), last, "fp2") == (False, "15min: last issue 12 min ago")
    assert schedule.due("15min", T + H(0.3), last, "fp")[1] == "inputs unchanged"
    assert schedule.due("15min", T + H(0.3), last, "fp2") == (True, "inputs changed")
    assert schedule.due("hourly", T + H(6.5), last, "fp") == (True, "quiet limit")
    # daily: 07:00 UTC is 07:00 in December; the next is the next local day from 06:00
    assert schedule.due("daily", T + H(3), last, "x")[1] == "daily: already issued today"
    assert schedule.due("daily", pd.Timestamp("2026-12-17T05:30:00Z"), last, "x")[0] is False
    assert schedule.due("daily", pd.Timestamp("2026-12-17T06:10:00Z"), last, "x")[0] is True


def test_runner_time_arithmetic():
    c = schedule.cost(2.2, 96, private=True)
    assert c["minutes_per_month"] == 3 * 96 * 30 and c["share_of_free_allowance"] == pytest.approx(4.32)
    assert "share_of_free_allowance" not in schedule.cost(13, 48, private=False)


# ------------------------------------------------------------------ the log, scheduling from it, and replay
def test_write_is_idempotent_and_drives_the_schedule(tmp_path):
    db = tmp_path
    rows, snaps, _ = engine.issue([snap(), snap(lead=1)])
    assert engine.write(rows, snaps, db) == 8
    assert engine.write(rows, snaps, db) == 0
    last = engine.last_issues(db, now=T + H(0.3))
    assert len(last) == 8
    # 20 minutes on, same inputs: only nothing is due (15 min passed for issue_rain, but its inputs did not change)
    again, _, s = engine.issue([dataclasses.replace(snap(), issued_at=T + H(1 / 3))], last=last)
    assert again.empty and s["not_due"]["inputs unchanged"] == 1
    # new rain: issue_rain re-issues; hourly and daily models wait
    wet = snap(T + H(1 / 3), rain_obs_24h=Value("rain_obs_24h", 9.0, T + H(0.2), T + H(0.25)))
    again, _, _ = engine.issue([wet], last=last)
    assert list(again["model"]) == ["issue_rain"] and again["issue_gap_min"].iloc[0] == pytest.approx(20.0)


def test_replay_gives_the_logged_result_and_catches_a_changed_model(tmp_path):
    db = tmp_path
    stale = Value("rain_obs_24h", 4.0, T - H(5), T - H(4))
    rows, snaps, _ = engine.issue([snap(), snap(T + H(1), rain_obs_24h=stale)])
    engine.write(rows, snaps, db)
    logged, stored = replay.read_log(db)
    out = replay.verify(logged, stored)
    assert out["same"] == 8 and out["differ"] == [] and out["not_replayable"] == 0
    # a parameter changed under the same stamp: the stamp no longer matches, so the row cannot be replayed with it
    reg = [dataclasses.replace(m, params={**m.params, "sigma": 0.9}) if m.name == "climatology" else m
           for m in plumbing()]
    assert replay.verify(logged, stored, reg)["not_replayable"] == 2


def test_backfill_uses_only_what_was_held_and_goes_to_its_own_table(tmp_path):
    def series(*pts):
        return pd.DataFrame(pts, columns=["valid_at", "available_at", "value"])
    s = {RIVER_BW: {
        "production_p": series((T - H(1), T - H(0.9), 0.1), (T + H(5), T + H(5.1), 0.4)),
        "base_rate": series((T - H(100), T - H(100), 0.15)),
        "rain_48h": series((T - H(2), T - H(1.5), 5.0)),
        "rain_obs_24h": series((T - H(1), T + H(3), 20.0)),     # this reading arrived three hours after 07:00
        "rain_fcst_day": series((T - H(5), T - H(1), 6.0)),
    }}
    places = [{"location": RIVER_BW, "lat": 53.93189, "lon": -1.81618, "water_type": "river", "leads": (0, 1)}]
    rows, _ = replay.backfill([T], places, s)
    ir = rows[rows["model"] == "issue_rain"]
    assert len(ir) == 2 and (ir["used"] == "production").all() and ir["fallback_reason"].str.contains("missing").all()
    assert replay.write_backfill(rows, tmp_path / "backfill.parquet") == len(rows)
    with pytest.raises(ValueError):
        replay.write_backfill(rows, tmp_path / "engine-2026-12.parquet")
    assert storage.months(tmp_path) == []          # nothing reached the shadow log


# ------------------------------------------------------------------ the verification archive
def test_the_archive_copies_each_model_as_its_own_record_and_seals_mirror(tmp_path):
    state, arch = tmp_path / "state.duckdb", tmp_path / "arch.duckdb"
    issue = pd.Timestamp("2026-12-16T07:00:00Z")
    rows, snaps, _ = engine.issue([snap(issue), snap(issue, lead=1)])
    engine.write(rows, snaps, tmp_path)
    seals = va.load_seals()
    assert va.archive_tables(issue + H(1), state, arch, seals)["shadow_engine_v1"] == 8
    con = duckdb.connect(str(arch))
    df = con.execute("SELECT * FROM archive_v1 WHERE forecast = 'ecoli_gt900_engine'").df()
    con.close()
    assert len(df) == 8 and df["record_id"].nunique() == 8 and set(df["location_id"]) == {RIVER_BW}
    assert df["model_version"].str.startswith(("production@1+", "climatology@1+", "rain48@0.1+", "issue_rain@0.1+")).all()
    assert df["seal_id"].isna().all()                                 # a river in December: no seal
    # the mirror seals: a lake in the winter, and anywhere in the 2027 season
    assert va.seal_of("ecoli_gt900_engine", RAYRIGG, "2027-01-10", seals).id == "engine-lake-winter-2026-27"
    assert va.seal_of("ecoli_gt900_engine", RIVER_BW, "2027-06-01", seals).id in ("engine-primary-2027",
                                                                                 "engine-ml-v2-live-2027")
    assert va.seal_of("ecoli_gt900_engine", RIVER_BW, "2028-06-01", seals).id == "engine-ml-v2-live-2027"
    assert va.seal_of("ecoli_gt900_engine", RIVER_BW, "2027-01-10", seals) is None


ECOLI_FORECASTS = {"ecoli_gt900", "lake_ecoli_range", "lake_ecoli_range_published", "ecoli_gt900_ml_v2_live"}
MIRROR = {"lake-winter-2026-27": "engine-lake-winter-2026-27", "lake-range-2027": "engine-lake-2026-27",
          "lake-range-published-2026-27": "engine-lake-2026-27", "primary-2027": "engine-primary-2027",
          "ml-v2-live-2027": "engine-ml-v2-live-2027"}


def test_every_e_coli_seal_has_an_engine_mirror_at_least_as_wide():
    """A seal on any E. coli forecast protects samples; the engine forecasts the same samples, so it needs a mirror.
    A seal added later on an E. coli forecast fails this test until it has one."""
    seals = {s.id: s for s in va.load_seals()}
    _, ids = va.seal_groups()
    lakes = va.seal_groups()[0]["inland-lake-bathing-waters"]
    for s in seals.values():
        if not s.forecasts & ECOLI_FORECASTS:
            continue
        assert s.id in MIRROR, f"seal {s.id} protects E. coli samples and has no engine mirror"
        e = seals[MIRROR[s.id]]
        assert "ecoli_gt900_engine" in e.forecasts
        assert e.valid_from <= s.valid_from and e.valid_to >= s.valid_to and e.read_on_or_after >= s.read_on_or_after
        # "*" on the lake-range forecasts means every lake place: those forecasts exist only at lakes
        want = lakes if (s.locations == {"*"} and s.forecasts <= {"lake_ecoli_range_published", "lake_ecoli_range"}) \
            else s.locations
        assert "*" in e.locations or want <= e.locations, s.id


def test_the_archive_pairs_and_reports_model_by_model(tmp_path):
    state, arch = tmp_path / "state.duckdb", tmp_path / "arch.duckdb"
    t1, t2 = pd.Timestamp("2026-12-16T06:00:00Z"), pd.Timestamp("2026-12-16T08:00:00Z")
    a, sa, _ = engine.issue([snap(t1)])
    b, sb, _ = engine.issue([snap(t2, production_p=Value("production_p", 0.3, t2, t2))])
    engine.write(a, sa, tmp_path)
    engine.write(b, sb, tmp_path)
    seals = va.load_seals()
    va.archive_tables(t2 + H(4), state, arch, seals)
    samples = pd.DataFrame({"bw_id": [RIVER_BW], "sample_time": [pd.Timestamp("2026-12-16T10:30:00Z")],
                            "ecoli": [1500.0]})
    out = va.join_observations(t2 + H(5), arch, tmp_path / "sealed.duckdb", seals, samples)
    assert out["observed"] == 4            # one per model: each model's latest record before the sample
    con = duckdb.connect(str(arch))
    got = con.execute("SELECT a.model_version, a.prediction, epoch_ms(a.issued_at) FROM archive_v1 a "
                      "JOIN observed_v1 o USING (record_id)").fetchall()
    con.close()
    assert len({g[0] for g in got}) == 4 and all(g[2] == t2.value // 10**6 for g in got)
    prod = next(g for g in got if g[0].startswith("production@"))
    assert prod[1] == pytest.approx(0.3)
    rep = va.report(t2 + H(5), arch, seals, tmp_path / "report.json")
    e = rep["forecasts"]["ecoli_gt900_engine"]
    assert e["records"] == 8 and len(e["by_model"]) == 4 and e["overall"]["n"] == 4


# ------------------------------------------------------------------ monitoring
def _season(n_days=60, seed=1, start="2026-10-01"):
    """Synthetic issues and samples at three river places: issue_rain knows the truth, production half of it."""
    rng = np.random.default_rng(seed)
    places = [(RIVER_BW, 53.93189, -1.81618), ("uke4100-x1", 53.9, -1.8), ("uke4100-x2", 53.8, -1.7)]
    snaps, samples = [], []
    for d in range(n_days):
        t = pd.Timestamp(f"{start}T06:00:00Z") + pd.Timedelta(days=d)
        for loc, la, lo in places:
            rain = float(rng.gamma(0.8, 6))
            truth = 2.0 + 0.6 * math.log1p(rain) + rng.normal(0, 0.5)
            s = snap(t, loc, rain_obs_24h=Value("rain_obs_24h", rain, t - H(1), t - H(0.5)),
                     rain_48h=Value("rain_48h", rain * 1.5, t - H(1), t - H(0.5)),
                     production_p=Value("production_p", 0.15 + 0.1 * (rain > 10), t, t))
            snaps.append(dataclasses.replace(s, lat=la, lon=lo))
            samples.append((loc, t + H(4), 10 ** truth))
    rows, _, _ = engine.issue(snaps)
    return rows, pd.DataFrame(samples, columns=["bw_id", "sample_time", "ecoli"])


def test_monitor_pairs_unsealed_rows_and_scores_each_model_against_production():
    rows, samples = _season()
    paired = monitor.pair(rows, samples, va.load_seals())
    assert set(paired["model"]) == {"production", "climatology", "rain48", "issue_rain"}
    sc = monitor.scores(paired)
    ir = sc["issue_rain@0.1"]["own"]
    assert ir["n"] == 180 and ir["places"] == 3 and 0 <= ir["coverage80"] <= 1
    assert len(ir["diff_ci"]) == 2 and ir["diff_ci"][0] <= ir["diff_ci"][1]
    assert sc["production@1"]["own"]["skill"] == pytest.approx(0.0)


def test_monitor_never_pairs_a_sealed_row():
    rows, samples = _season(5, start="2026-12-01")
    rows = rows.assign(location=RAYRIGG)            # a sealed lake in the winter window
    samples = samples.assign(bw_id=RAYRIGG)
    assert monitor.pair(rows, samples, va.load_seals()).empty
    oct_rows, oct_samples = _season(5, start="2026-10-01")   # before the window: paired
    assert len(monitor.pair(oct_rows.assign(location=RAYRIGG), oct_samples.assign(bw_id=RAYRIGG), va.load_seals()))
    with pytest.raises(va.SealsUnresolved):
        monitor.pair(rows, samples, [])


def test_health_alarms_when_a_required_input_fails_across_the_latest_issue():
    stale = Value("rain_obs_24h", 4.0, T - H(5), T - H(4))
    rows, _, _ = engine.issue([snap(rain_obs_24h=stale), snap(lead=1, rain_obs_24h=stale)])
    h = monitor.health(rows, plumbing())
    assert h["latest"]["rain_obs_24h"] == {"stale": 1.0}
    assert {"model": "issue_rain@0.1", "input": "rain_obs_24h", "not_ok_share": 1.0} in h["alarms"]


def test_cusum_alarms_on_a_sustained_loss_and_psi_on_a_shift():
    assert not monitor.cusum(np.full(100, 0.005))["alarm"]
    c = monitor.cusum(np.r_[np.zeros(50), np.full(50, 0.05)])
    assert c["alarm"] and 50 < c["first_alarm_at"] < 70
    rng = np.random.default_rng(0)
    assert monitor.psi(rng.normal(0, 1, 500), rng.normal(0, 1, 500)) < 0.1
    assert monitor.psi(rng.normal(0, 1, 500), rng.normal(1.5, 1, 500)) > monitor.PSI_ALARM


# ------------------------------------------------------------------ the build adapter
def _points(path, issued, p=0.2, rain=12.0, version="m ecoli=abcdef12 x"):
    con = state_conn(path)
    rows = []
    for lead in range(2):
        day = (issued.tz_convert("Europe/London").normalize() + pd.Timedelta(days=lead)).date()
        rows.append((issued, 53.93189, -1.81618, "river", "Wharfe", 0.05, day, lead, 0.1, p, rain, version,
                     [0.05, 0.3], None, p))
    append_rows(con, "forecast_points", POINT_COLUMNS, rows)
    con.close()


def test_the_build_adapter_reads_this_builds_rows_and_falls_back_honestly(tmp_path):
    db = tmp_path / "state.duckdb"
    _points(db, T - H(5), p=0.9)             # an older build: outside the window
    _points(db, T - H(0.1))
    df = build.read_rows(T, db)
    assert len(df) == 2 and (df["p_ecoli"] == 0.2).all()
    snaps = build.snapshots(df, base_rates={"abcdef12": {"river": 0.18}}, rain_times=lambda la, lo: T - H(0.5))
    assert {s.location for s in snaps} == {RIVER_BW}
    rows, _, _ = engine.issue(snaps)
    r = rows[rows["lead"] == 0].set_index("model")
    assert r.at["rain48", "used"] == "rain48" and r.at["climatology", "p"] == pytest.approx(0.18, abs=1e-6)
    assert r.at["issue_rain", "used"] == "production"       # no observed rain in the build yet: it says so
    assert "rain_obs_24h missing" in r.at["issue_rain", "fallback_reason"]
    # no rain cache stamp: the rain's age is unknown, so the rain model falls back too
    rows2, _, _ = engine.issue(build.snapshots(df, base_rates={"abcdef12": {"river": 0.18}}, rain_times=lambda la, lo: None))
    assert "rain_48h inconsistent" in rows2.set_index(["model", "lead"]).at[("rain48", 0), "fallback_reason"]


def test_the_build_call_is_off_by_default_and_never_raises(monkeypatch):
    assert build.run_build(T) == {"on": False}
    monkeypatch.setattr(build, "enabled", lambda: True)
    monkeypatch.setattr(build, "read_rows", lambda now: (_ for _ in ()).throw(RuntimeError("boom")))
    assert build.run_build(T) == {"on": True, "error": "boom"}


# ------------------------------------------------------------------ review follow-ups (16 Dec): storage, times, row kinds
def test_each_row_says_its_kind_build_and_times(monkeypatch):
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("GITHUB_SHA", "abcdef1234567890")
    stale = Value("rain_obs_24h", 4.0, T - H(5), T - H(4))
    approx = Value("rain_48h", 8.0, T - H(1), T - H(0.5), "cache", "fetch_stamp")
    rows, _, _ = engine.issue([snap(rain_obs_24h=stale, rain_48h=approx)], ran_at=T + H(0.01))
    r = _by_model(rows)
    assert r["issue_rain"]["row_kind"] == "fallback" and r["rain48"]["row_kind"] == "own"
    assert r["production"]["row_kind"] == "own"
    assert (rows["build_id"] == "123.2").all() and (rows["commit"] == "abcdef123456").all()
    assert (rows["ran_at"] == T + H(0.01)).all() and (rows["production_issued_at"] == T - H(0.2)).all()
    times = json.loads(r["rain48"]["input_times"])
    assert times["rain_obs_24h"] == [300.0, 240.0, "exact"] and times["rain_48h"][2] == "fetch_stamp"
    assert (rows["fetch_stamp_inputs"] == "rain_48h").all()
    none = _by_model(engine.issue([snap(production_p=None, rain_obs_24h=None)])[0])
    assert none["issue_rain"]["row_kind"] == "none" and none["production"]["row_kind"] == "none"


def test_monthly_files_split_at_the_month_and_keep_each_input_set_once(tmp_path):
    t1, t2, t3 = (pd.Timestamp("2026-12-31T22:00:00Z"), pd.Timestamp("2026-12-31T23:00:00Z"),
                  pd.Timestamp("2027-01-01T00:30:00Z"))
    same = snap(t1)
    rows, sn, _ = engine.issue([same, dataclasses.replace(same, issued_at=t2), dataclasses.replace(same, issued_at=t3)])
    assert engine.write(rows, sn, tmp_path) == 12
    assert storage.months(tmp_path) == ["2026-12", "2027-01"]
    dec = pd.read_parquet(tmp_path / "engine-inputs-2026-12.parquet")
    assert len(dec) == 1                     # two issues, one set of inputs
    assert len(pd.read_parquet(tmp_path / "engine-inputs-2027-01.parquet")) == 1
    import pyarrow.parquet as pq
    assert pq.ParquetFile(tmp_path / "engine-2026-12.parquet").metadata.row_group(0).column(0).compression == "ZSTD"
    logged, stored = replay.read_log(tmp_path)
    assert replay.verify(logged, stored)["same"] == 12
    got, upto = storage.read_since(-1, 4, tmp_path)   # whole issue times only: 4 rows an issue
    assert len(got) == 4 and upto == t1.value // 10**6
    assert len(storage.read_since(-1, 5, tmp_path)[0]) == 8   # the fifth row starts the second issue: all of it


def test_the_report_keeps_candidate_and_fallback_rows_apart(tmp_path):
    stale = Value("rain_obs_24h", 4.0, T - H(5), T - H(4))
    rows, sn, _ = engine.issue([snap(), snap(T + H(2), rain_obs_24h=stale)])
    engine.write(rows, sn, tmp_path)
    s = monitor.summary(storage.read(tmp_path))
    assert s["issue_rain@0.1"] == {"rows": 2, "own": 1, "fallback": 1, "none": 0, "own_share": 0.5,
                                   "fallback_reasons": {"rain_obs_24h stale": 1}}
    assert s["_input_age_min"]["rain_obs_24h"]["time_basis"] == ["exact"]
    out = monitor.write_report(T + H(3), plumbing(), tmp_path, tmp_path / "engine_report.json")
    rep = json.loads((tmp_path / "engine_report.json").read_text())
    assert out["rows"] == 8 and rep["models"]["issue_rain@0.1"]["fallback"] == 1


def test_the_archive_report_scores_own_forecasts_apart_from_fallbacks(tmp_path):
    state, arch = tmp_path / "state.duckdb", tmp_path / "arch.duckdb"
    stale = Value("rain_obs_24h", 4.0, T - H(5), T - H(4))
    t1, t2 = pd.Timestamp("2026-12-16T06:00:00Z"), pd.Timestamp("2026-12-17T06:00:00Z")
    rows, sn, _ = engine.issue([snap(t1), snap(t2, rain_obs_24h=Value("rain_obs_24h", 4.0, t2 - H(5), t2 - H(4)))])
    engine.write(rows, sn, tmp_path)
    seals = va.load_seals()
    va.archive_tables(t2 + H(1), state, arch, seals)
    samples = pd.DataFrame({"bw_id": [RIVER_BW, RIVER_BW], "sample_time": [t1 + H(4), t2 + H(4)], "ecoli": [100.0, 2000.0]})
    va.join_observations(t2 + H(5), arch, tmp_path / "sealed.duckdb", seals, samples)
    e = va.report(t2 + H(5), arch, seals, tmp_path / "r.json")["forecasts"]["ecoli_gt900_engine"]
    ir = next(k for k in e["by_model"] if k.startswith("issue_rain@"))
    assert e["by_model"][ir]["n"] == 2 and e["by_model_own"][ir]["n"] == 1
    assert e["records_by_model"][ir] == {"complete": 1, "fallback": 1}
    assert stale  # the same staleness rule as the engine test above


def test_the_build_adapter_issues_at_the_clock_and_marks_the_rain_stamp(tmp_path):
    db = tmp_path / "state.duckdb"
    _points(db, T - H(0.1))
    snaps = build.snapshots(build.read_rows(T, db), base_rates={"abcdef12": {"river": 0.18}},
                            rain_times=lambda la, lo: T - H(0.5), issued_at=T)
    assert {s.issued_at for s in snaps} == {T}
    assert snaps[0].values["rain_48h"].time_basis == "fetch_stamp"
    rows, _, _ = engine.issue(snaps, ran_at=T)
    assert (rows["production_issued_at"] == T - H(0.1)).all() and (rows["fetch_stamp_inputs"] == "rain_48h").all()


# ------------------------------------------------------------------ the trial (16 Dec): a genuine candidate and controls
LAT, LON = 53.93189, -1.81618


def _gfs_fake(rate=0.5, lag_h=3.5):
    """A GFS record for any cycle and hour: `rate` mm every hour everywhere, published lag_h after the run."""
    from dipcast.engine import gfs
    grid = np.ones((len(gfs.LAT), len(gfs.LON)), dtype="float32")

    def fetch(cycle, f):
        return grid * rate * f, cycle + H(lag_h)
    return fetch


def _trial_state(tmp_path, monkeypatch, t0):
    """A state folder with one build's E. coli lines at Cromwheel (5 leads), its rain cache file, and the production
    figure computed exactly as model/forecast.py computes p_ecoli_plain. Network calls raise."""
    from dipcast import config
    from dipcast.engine import gfs
    from dipcast.ingest import rainfall
    from dipcast.model import ecoli
    state, cache = tmp_path / "state", tmp_path / "cache"
    state.mkdir()
    monkeypatch.setattr(config, "STATE", state)
    monkeypatch.setattr(config, "DUCKDB_PATH", state / "dipcast.duckdb")
    monkeypatch.setattr(config, "CACHE", cache)
    monkeypatch.setattr(rainfall, "CACHE", cache / "rain")
    monkeypatch.setattr(build, "enabled", lambda: True)
    monkeypatch.setattr(rainfall, "_http_get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("Open-Meteo call")))
    monkeypatch.setattr(gfs, "_get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("NOAA call")))
    (cache / "rain").mkdir(parents=True)
    hours = pd.date_range(t0 - H(24 * 4), t0 + H(24 * 6), freq="h", tz="UTC")
    rain = np.where(np.arange(len(hours)) % 7 == 0, 2.5, 0.1)
    cl, cn = rainfall.grid_cell(LAT, LON)
    pd.DataFrame({"cell_lat": float(cl), "cell_lon": float(cn), "time": hours, "precip_mm": rain, "air_c": 5.0,
                  "elevation_m": 100.0, "issued_at": t0 - H(0.4)}).to_parquet(
        cache / "rain" / f"forecast_{rainfall.cell_key(float(cl), float(cn))}.parquet", index=False)
    # production, as model/forecast.py
    em = ecoli.load()
    issued = t0 - H(0.1)
    days = pd.DatetimeIndex([issued.tz_convert("Europe/London").normalize() + pd.Timedelta(days=k) for k in range(5)])
    hourly = pd.Series(rain, index=hours.tz_convert("Europe/London"))
    r48, r24 = ecoli.rain_windows(hourly, pd.DatetimeIndex([d + H(ecoli.SAMPLE_HOUR) for d in days]))
    risk = np.array([0.1, 0.3, 0.05, 0.6, 0.2])
    p_plain = em.predict(ecoli.features(r48, r24, risk, np.zeros(5), days))
    con = state_conn(config.DUCKDB_PATH)
    append_rows(con, "forecast_points", POINT_COLUMNS,
                [(issued, LAT, LON, "river", "Wharfe", 0.05, days[k].date(), k, float(risk[k]), float(p_plain[k]) + 0.01,
                  float(r48[k]), "m ecoli=abcdef12 x", None, None, float(p_plain[k])) for k in range(5)])
    con.close()
    return state, p_plain, risk, days


def _table_digest(path):
    con = duckdb.connect(str(path), read_only=True)
    try:
        tables = sorted(r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall())
        rows = con.execute("SELECT count(*), sum(hash(issued_at, lat, lon, target_day, lead, risk, p_ecoli, "
                           "p_ecoli_plain)) FROM forecast_points").fetchall()[0]
    finally:
        con.close()
    return tables, rows


def test_real_registry_recipe_replica_gives_production_back_and_gfs_is_a_genuine_candidate(tmp_path, monkeypatch):
    from dipcast.model import ecoli
    t0 = pd.Timestamp.now(tz="UTC").floor("h")
    state, p_plain, risk, days = _trial_state(tmp_path, monkeypatch, t0)
    before = _table_digest(state / "dipcast.duckdb")
    out = build.run_build(t0, gfs_fetch=_gfs_fake())
    assert out["on"] and "error" not in out, out
    rows = storage.read(state)
    by = {m: g.sort_values("lead") for m, g in rows.groupby("model")}
    # the replica reproduces production's own plain figure on every line: same model, same rain
    assert (by["recipe_om"]["row_kind"] == "own").all() and len(by["recipe_om"]) == 5
    assert np.allclose(by["recipe_om"]["p"].to_numpy(), p_plain, atol=1e-12)
    assert out["replica"] == {"n": 5, "max_abs_diff": pytest.approx(0, abs=1e-12), "n_over_tol": 0,
                              "tol": build.REPLICA_TOL}
    # the candidate is its own forecast, not a fallback: GFS rain (0.5 mm an hour) in the same model
    g = by["recipe_gfs"]
    assert (g["row_kind"] == "own").all() and (g["used"] == "recipe_gfs").all()
    want = ecoli.load().predict(ecoli.features(np.full(5, 24.0), np.full(5, 12.0), risk, np.zeros(5), days))
    assert np.allclose(g["p"].to_numpy(), want, atol=1e-6)
    assert not np.allclose(g["p"].to_numpy(), p_plain)
    # GFS times are exact: the cycle and NOAA's publication time, both before the issue
    times = json.loads(g.iloc[0]["input_times"])
    assert times["gfs_rain_48h"][2] == "exact" and times["om_rain_48h"][2] == "fetch_stamp"
    assert out["weather"]["gfs"]["state"] == "ok" and out["weather"]["ledger"]["requests"] == 0
    # isolation: production's table and the database's tables are unchanged; only engine files are new
    assert _table_digest(state / "dipcast.duckdb") == before
    new = sorted(p.name for p in state.iterdir() if p.name != "dipcast.duckdb")
    assert all(n.startswith("engine-") or n == "engine_report.json" for n in new), new
    assert json.loads((state / "engine_report.json").read_text())["this_build"]["replica"]["n_over_tol"] == 0


def test_real_registry_recipe_falls_back_when_gfs_is_missing_or_the_model_file_moves(tmp_path, monkeypatch):
    import dataclasses as dc
    t0 = pd.Timestamp.now(tz="UTC").floor("h")
    state, *_ = _trial_state(tmp_path, monkeypatch, t0)
    # no GFS cycle published in time: every candidate row is production's, and says why
    out = build.run_build(t0, gfs_fetch=_gfs_fake(lag_h=30))
    g = storage.read(state).query("model == 'recipe_gfs'")
    assert (g["row_kind"] == "fallback").all() and g["fallback_reason"].str.contains("gfs_rain_48h missing").all()
    assert out["weather"]["gfs"]["state"] != "ok"
    # a model file not at its stated hash is never run
    m = next(x for x in models.load() if x.name == "recipe_gfs")
    bad = dc.replace(m, params={**m.params, "model_sha256": "0" * 64})
    bad = dc.replace(bad, stated_sha=bad.sha())
    assert bad.verified()[0] is False and "sha256" in bad.verified()[1]


def test_real_registry_trial_ends_by_itself_and_on_a_bad_date(monkeypatch):
    from dipcast import config
    monkeypatch.setattr(build, "enabled", lambda: True)
    monkeypatch.setattr(config, "ENGINE_SHADOW_UNTIL", "2026-12-23T07:00:00Z")
    assert build.run_build(pd.Timestamp("2026-12-23T07:00:00Z")) == {"on": False, "ended": "2026-12-23 07:00:00+00:00"}
    monkeypatch.setattr(config, "ENGINE_SHADOW_UNTIL", "23rd of Dec")
    assert build.run_build(T)["on"] is False
    monkeypatch.setattr(config, "ENGINE_SHADOW_UNTIL", "")
    assert build.trial_end() is None


def test_gfs_series_deaccumulates_chains_and_refuses_late_records():
    from dipcast.engine import gfs
    t = pd.Timestamp("2026-12-16T12:00:00Z")
    gfs.reset_ledger()
    r = gfs.hourly([(LAT, LON)], t, t + H(30), fetch=_gfs_fake(rate=0.5))
    s = r["series"][0]
    assert r["state"] == "ok" and r["cycle"] == pd.Timestamp("2026-12-16T06:00:00Z")
    assert r["chain_cycles"] == 10 and s.index.min() == r["cycle"] - H(59)
    assert np.allclose(s.to_numpy(), 0.5) and s.index.is_unique and (s.index.to_series().diff().dropna() == H(1)).all()
    late = gfs.hourly([(LAT, LON)], t, t + H(30), fetch=_gfs_fake(lag_h=7))   # 06z published 13:00: use 00z
    assert late["cycle"] == pd.Timestamp("2026-12-16T00:00:00Z") and late["published"] <= t


def test_gfs_cache_keeps_the_chain_a_month_and_the_rest_four_days(tmp_path, monkeypatch):
    from dipcast import config
    from dipcast.engine import gfs
    monkeypatch.setattr(config, "CACHE", tmp_path)
    for name in ("2026111000_f001", "2026121000_f001", "2026121000_f030", "2026121512_f030"):
        for ext in (".npy", ".json"):
            (gfs.cache_dir() / f"{name}{ext}").write_text("x")
    assert gfs.prune(pd.Timestamp("2026-12-16T12:00:00Z")) == 4
    assert sorted(p.stem for p in gfs.cache_dir().iterdir()) == ["2026121000_f001"] * 2 + ["2026121512_f030"] * 2


# ------------------------------------------------------------------ the rain window's end across clock changes (16 Dec)
@pytest.mark.parametrize("day,local,utc", [
    ("2027-03-28", "12:00", "11:00"),   # clocks go forward at 01:00: local midnight + 12 h would be 13:00
    ("2027-07-01", "12:00", "11:00"),
    ("2027-10-31", "12:00", "12:00"),   # clocks go back at 02:00: local midnight + 12 h would be 11:00
    ("2027-03-27", "12:00", "12:00"),
    ("2027-11-01", "12:00", "12:00"),
])
def test_rain_window_ends_at_local_midday_on_clock_change_days(day, local, utc):
    t = features.window_end(day)
    assert t.tz_convert("Europe/London").strftime("%H:%M") == local and t.strftime("%H:%M") == utc
    assert build._ends([day])[0] == t
    # and the window holds exactly 48 hourly stamps across the change
    from dipcast.model import ecoli
    hours = pd.date_range(t - H(80), t + H(5), freq="h")
    r48, r24 = ecoli.rain_windows(pd.Series(1.0, index=hours.tz_convert("Europe/London")), build._ends([day]))
    assert (r48[0], r24[0]) == (48.0, 24.0)


def test_engine_rows_log_the_window_end():
    rows, _, _ = engine.issue([snap()])
    assert (rows["window_end"] == features.window_end(snap().target_day)).all()


# ------------------------------------------------------------------ end-to-end weather pipelines (16 Dec)
def _overflows():
    return pd.DataFrame({"site_id": ["a", "b", "c"], "lat": [54.02, 53.98, 53.95], "lon": [-1.95, -1.90, -1.84],
                         "company": ["Yorkshire Water"] * 3, "lta_spills": [40.0, 12.0, 80.0],
                         "spill_hours": [300.0, 60.0, 900.0], "edm_operational_pct": [99.0, 98.0, 100.0]})


def _om_rain(cells, t0):
    hours = pd.date_range(t0 - H(24 * 32), t0 + H(24 * 6), freq="h", tz="UTC")
    rain = np.where(np.arange(len(hours)) % 11 == 0, 3.0, 0.05)
    return pd.concat([pd.DataFrame({"cell_lat": a, "cell_lon": b, "time": hours, "precip_mm": rain,
                                    "issued_at": t0 - H(0.5)}) for a, b in cells], ignore_index=True)


def test_end_to_end_exposure_replicates_production_and_gfs_replaces_every_overflows_rain(monkeypatch):
    from dipcast import scotland_trial
    from dipcast.engine import exposure
    from dipcast.ingest.rainfall import cells_for_sites
    from dipcast.model import forecast as fc
    monkeypatch.setattr(build, "enabled", lambda: True)
    exposure.reset()
    from dipcast.engine import wx
    wx.clear_build()
    now = pd.Timestamp.now(tz="UTC").floor("h")
    ov, model, hist = _overflows(), fc._model(), 2
    days = fc.day_grid(now.tz_convert(fc.LOCAL_TZ), hist, 4)   # local days, as forecast_point: UTC days get no rain once the clocks change
    weights, travel = np.array([0.5, 0.3, 0.9]), np.array([10.0, 30.0, 4.0])
    rain = _om_rain(cells_for_sites(ov["lat"], ov["lon"]), now)
    # production, as forecast_point
    p_raw, avail = fc.spill_probabilities(ov, days, model, rain=rain)
    p_prod = scotland_trial.calibrate(fc.calibrate_by_lead(p_raw, first_lead=-hist), p_raw, ov)
    prod_risk = fc.combine_daily(p_prod, weights, travel)
    exposure.capture(now, LAT, LON, ov, days, model, hist, weights, travel, rain, p_prod, avail,
                     fetchers=build._fetchers(_gfs_fake(rate=0.4)))
    r = exposure.RESULTS[exposure.key(LAT, LON)]
    ok = np.isfinite(r["single"])
    assert ok[hist:].all()
    assert np.allclose(r["om"][ok], r["single"][ok], atol=1e-12) and np.allclose(r["single"][ok], prod_risk[ok])
    for arm in ("gfs", "aifs", "mm4"):
        a = r["arms"][arm]
        assert a["state"] == "ok" and np.isfinite(a["risk"][hist:]).all()
        assert not np.allclose(a["risk"][hist:], r["om"][hist:])      # different rain at the overflows
    rep = exposure.replica()
    assert rep["n_over_tol"] == 0 and rep["spots_checked"] == 1 and rep["n"] == int(ok.sum())
    day = days[hist + 1].date()
    e = exposure.lookup(LAT, LON, day)
    assert set(e["arms"]) == {"gfs", "aifs", "mm4"}
    assert all(a["cycle"] is not None and a["published"] <= now for a in e["arms"].values())
    # off: nothing is captured
    exposure.reset()
    monkeypatch.setattr(build, "enabled", lambda: False)
    exposure.capture(now, LAT, LON, ov, days, model, hist, weights, travel, rain, p_prod, avail)
    assert exposure.RESULTS == {}
    wx.clear_build()


def test_real_registry_gfs_e2e_is_its_own_forecast_with_gfs_exposure(tmp_path, monkeypatch):
    from dipcast.engine import exposure, wx
    t0 = pd.Timestamp.now(tz="UTC").floor("h")
    state, p_plain, risk, days = _trial_state(tmp_path, monkeypatch, t0)
    exposure.reset()
    wx.clear_build()
    exposure.RESULTS[exposure.key(LAT, LON)] = {
        "issued_at": t0 - H(0.1), "days": [d.date().isoformat() for d in days], "single": risk, "om": risk,
        "om_stamp": t0 - H(0.4),
        "arms": {a: {"risk": risk * f, "state": "ok", "cycle": t0 - H(10), "published": t0 - H(6)}
                 for a, f in (("gfs", 0.5), ("aifs", 0.6), ("mm4", 0.7))}}
    out = build.run_build(t0, gfs_fetch=_gfs_fake())
    rows = storage.read(state)
    by = {m: g.sort_values("lead") for m, g in rows.groupby("model")}
    for m in ("gfs_e2e", "aifs_e2e", "mm4_e2e", "e2e_om"):
        assert (by[m]["row_kind"] == "own").all() and (by[m]["used"] == m).all(), m
    # e2e_om with production's exposure is the replica again; gfs_e2e moves with the GFS exposure
    assert np.allclose(by["e2e_om"]["p"].to_numpy(), p_plain, atol=1e-12)
    assert (by["gfs_e2e"]["p"].to_numpy() < by["recipe_gfs"]["p"].to_numpy()).all()
    assert out["exposure_replica"]["n_over_tol"] == 0 and exposure.RESULTS == {}   # cleared after the build


def test_real_registry_rows_carry_weather_run_publication_and_ingestion_times(tmp_path, monkeypatch):
    t0 = pd.Timestamp.now(tz="UTC").floor("h")
    state, *_ = _trial_state(tmp_path, monkeypatch, t0)
    build.run_build(t0, gfs_fetch=_gfs_fake())
    rows = storage.read(state).set_index(["model", "lead"])
    g, o = rows.loc[("recipe_gfs", 0)], rows.loc[("recipe_om", 0)]
    assert g["weather_run_at"] < g["weather_published_at"] <= g["issued_at"] and pd.notna(g["weather_ingested_at"])
    assert pd.isna(o["weather_run_at"]) and o["weather_ingested_at"] == t0 - H(0.4)   # Open-Meteo: fetch stamp only
    assert rows["published_at"].isna().all() and pd.isna(rows.loc[("production", 0), "weather_run_at"])



# ------------------------------------------------------------------ WX-CANDIDATES v1 arms (wx.py)
def test_wx_steps_follow_each_providers_output():
    from dipcast.engine import wx
    assert wx.steps("aifs", 20) == [6, 12, 18, 24]
    assert wx.steps("ifs", 150)[-3:] == [141, 144, 150] and wx.steps("ifs", 150)[:2] == [3, 6]
    assert wx.steps("gefs", 7) == [3, 6, 9]


def test_gefs_buckets_add_up_to_run_totals(monkeypatch):
    from dipcast.engine import wx
    grid = np.ones((2, 2), dtype="float32")
    monkeypatch.setattr(wx, "_gefs_bucket", lambda c, f, client=None: (grid * 0.5 * (f - (f - 1) // 6 * 6), T))
    for f in (3, 6, 9, 12, 15):
        assert np.allclose(wx.record_gefs(T, f)[0], 0.5 * f)


def test_wx_forecast_hours_spread_steps_evenly_and_skip_unpublished_runs():
    from dipcast.engine import wx
    t = pd.Timestamp("2026-12-16T13:00:00Z")
    r = wx.forecast_hours("aifs", t, t + H(30), fetch=_gfs_fake(rate=0.25, lag_h=5.4))
    assert r["state"] == "ok" and r["cycle"] == pd.Timestamp("2026-12-16T06:00:00Z")
    assert np.allclose(r["grid"], 0.25) and r["times"][0] == r["cycle"] + H(1) and r["times"][-1] >= t + H(30)
    late = wx.forecast_hours("aifs", t, t + H(30), fetch=_gfs_fake(lag_h=8))   # 06z not out until 14:00: use 00z
    assert late["cycle"] == pd.Timestamp("2026-12-16T00:00:00Z")


def test_mm4_is_the_equal_hourly_mean_and_needs_all_four():
    from dipcast.engine import gfs, wx
    t = pd.Timestamp("2026-12-16T13:00:00Z")
    chain = gfs.hourly_grid(t, t + H(30), fetch=_gfs_fake(rate=0.4))
    arms = {n: wx.splice(chain, wx.forecast_hours(n, t, t + H(30), fetch=_gfs_fake(rate=r, lag_h=5)))
            for n, r in (("gefs", 0.8), ("ifs", 1.2), ("aifs", 1.6))}
    m = wx.mean_of({"gfs": chain, **arms})
    after = m["times"] > max(a["cycle"] for a in arms.values())
    assert np.allclose(m["grid"][after], (0.4 + 0.8 + 1.2 + 1.6) / 4)
    assert np.allclose(m["grid"][m["times"] <= chain["cycle"]], 0.4)       # before every run: the GFS chain
    assert m["cycles"]["ifs"] == str(arms["ifs"]["cycle"])
    assert wx.mean_of({"gfs": chain, **arms, "ifs": {"grid": None}})["grid"] is None
