"""The forecast verification archive (src/dipcast/verification_archive.py) and the spill feed delay log
(src/dipcast/spill_feed_delay.py)."""
import json

import duckdb
import numpy as np
import pandas as pd
import pytest

from dipcast import spill_feed_delay as sfd
from dipcast import verification_archive as va
from dipcast.forecast_log import _conn as state_conn
from dipcast.forecast_log import append_rows

NOW = pd.Timestamp("2026-12-15T09:00:00Z")
RIVER_BW = "uke4100-08901"      # Wharfe at Cromwheel, a river bathing water
RAYRIGG = "ukd1203-45675"       # one of the lake winter seal's three lakes


def _seals(tmp_path, extra=()):
    doc = json.loads(va.SEALS_PATH.read_text())
    doc["seals"] += list(extra)
    p = tmp_path / "seals.json"
    p.write_text(json.dumps(doc))
    return va.load_seals(p)


def test_the_committed_seals_cover_the_preregistered_reads_this_archive_could_touch():
    seals = {s.id: s for s in va.load_seals()}
    assert {"lake-winter-2026-27", "primary-2027", "ml-v2-live-2027", "lake-range-2027", "waves-ahead-part2"} <= set(seals)
    assert all(s.mode == "external" for s in seals.values())
    lw = seals["lake-winter-2026-27"]
    assert lw.locations == {"ukd1203-45675", "ukd1101-45800", "ukj2310-11945"}
    s = va.load_seals()
    assert va.seal_of("ecoli_gt900", RAYRIGG, "2027-01-10", s).id == "lake-winter-2026-27"
    assert va.seal_of("ecoli_gt900", "bw-" + RAYRIGG, "2027-01-10", s).id == "lake-winter-2026-27"   # spot id form
    assert va.seal_of("ecoli_gt900", RAYRIGG, "2026-10-31", s) is None
    assert va.seal_of("ecoli_gt900", RIVER_BW, "2027-06-01", s).id in ("primary-2027", "ml-v2-live-2027")
    assert va.seal_of("ecoli_gt900", RIVER_BW, "2028-06-01", s).id == "ml-v2-live-2027"
    assert va.seal_of("river_sewage_risk", "anything", "2027-07-01", s).id == "primary-2027"
    assert va.seal_of("water_temp", RIVER_BW, "2027-07-01", s) is None


def test_every_forecast_has_a_kind_the_report_knows():
    meta = json.loads(va.FORECASTS_PATH.read_text())["forecasts"]
    assert set(meta) >= {"river_sewage_risk", "ecoli_gt900", "lake_ecoli_range", "water_temp", "river_level", "sea_temp",
                         "wave_height", "ea_prf", "ecoli_gt900_ml_v2_live"}
    assert {m["kind"] for m in meta.values()} <= {"index", "probability", "range", "continuous", "category"}


def _state_with_points(path, issued):
    con = state_conn(path)
    rows = []
    for t in issued:
        for lead in range(3):
            day = (t.tz_convert("Europe/London").normalize() + pd.Timedelta(days=lead)).date()
            rows.append((t, 53.93189, -1.81618, "river", "Wharfe", 0.05, day, lead, 0.1 + lead / 10, 0.2, 4.0,
                         "v1", [0.05, 0.3], None, 0.2))
    from dipcast.forecast_log import POINT_COLUMNS
    append_rows(con, "forecast_points", POINT_COLUMNS, rows)
    con.close()


def test_forecast_points_are_copied_once_with_ids_baselines_and_intervals(tmp_path):
    state, arch = tmp_path / "state.duckdb", tmp_path / "arch.duckdb"
    issued = [pd.Timestamp("2026-12-14T07:00:00Z"), pd.Timestamp("2026-12-14T12:00:00Z"), pd.Timestamp("2026-12-15T07:00:00Z")]
    _state_with_points(state, issued)
    seals = _seals(tmp_path)
    out = va.archive_tables(NOW, state, arch, seals, per_run=4)
    assert out["forecast_points"] == 2 * 3 * 2          # two issues, three leads, risk and E. coli
    assert out["water_temp_days_v1"] == "no table"
    out = va.archive_tables(NOW, state, arch, seals, per_run=4)
    assert out["forecast_points"] == 6                   # the third issue, from the watermark
    assert va.archive_tables(NOW, state, arch, seals)["forecast_points"] == 0
    con = duckdb.connect(str(arch))
    df = con.execute("SELECT forecast, location_id, prediction, interval_low, interval_high, baseline_prediction, inputs "
                     "FROM archive_v1 ORDER BY forecast").df()
    con.close()
    assert len(df) == 18 and set(df["location_id"]) == {RIVER_BW}
    risk = df[df["forecast"] == "river_sewage_risk"]
    assert np.allclose(risk["interval_low"], 0.05) and np.allclose(risk["interval_high"], 0.3)   # logged as 4-byte floats
    assert (risk["baseline_prediction"] == 0.05).all() and (risk["inputs"] == "not logged").all()
    assert (df[df["forecast"] == "ecoli_gt900"]["inputs"] == "complete").all()


def test_daily_files_log_every_day_they_hold_with_persistence_as_baseline():
    doc = {"fetched_at": "2026-12-15T05:10:00+00:00",
           "sites": {"ukc1": {"2026-12-15": 9.4, "2026-12-16": 9.1, "2026-12-17": None}}}
    df = va.from_daily_file(doc, "sites", "sea_temp", "sea", "sea temperature file")
    assert list(df["lead_days"]) == [0, 1, 2]
    assert list(df["inputs"]) == ["complete", "complete", "missing"]
    assert (df["baseline_prediction"] == 9.4).all() and (df["evidence_status"] == "prospective").all()
    assert va.from_daily_file({"sites": {}}, "sites", "sea_temp", "sea", "x").empty


def test_prf_only_where_the_ea_provides_a_forecast():
    sites = [{"id": "ukk1", "kind": "coastal", "advice": {"state": "increased", "origin": "PRF_PROVIDED",
                                                          "predicted_at": "2026-12-15T08:00:00+00:00"}},
             {"id": "ukk2", "kind": "coastal", "advice": {"state": "no_forecast", "origin": "NON_PRF_SITE",
                                                          "predicted_at": "2026-12-15T08:00:00+00:00"}},
             {"id": "ukk3", "kind": "coastal", "advice": {"state": "unavailable"}}]
    df = va.from_prf(sites)
    assert list(df["location_id"]) == ["ukk1"] and df["prediction"].iloc[0] == 1.0


def test_capture_files_is_idempotent(tmp_path):
    arch = tmp_path / "a.duckdb"
    sea = {"fetched_at": "2026-12-15T05:10:00+00:00", "sites": {"ukc1": {"2026-12-15": 9.4, "2026-12-16": 9.1}}}
    waves = {"fetched_at": "2026-12-16T05:10:00+00:00", "beaches": {"ukc1": {"2026-12-16": 1.2}}}
    seals = _seals(tmp_path)
    out = va.capture_files(NOW, arch, seals, coastal_sites=[], sea_doc=sea, waves_doc=waves)
    assert out == {"sea_temp": 2, "wave_height": 1, "ea_prf": 0}
    assert va.capture_files(NOW, arch, seals, coastal_sites=[], sea_doc=sea, waves_doc=waves)["sea_temp"] == 0
    con = duckdb.connect(str(arch))
    assert con.execute("SELECT seal_id FROM archive_v1 WHERE forecast = 'wave_height'").fetchone()[0] == "waves-ahead-part2"
    con.close()


def _records(rows, seals, now=NOW):
    return va.finish(pd.DataFrame(rows), seals, now)


def test_sealed_outcomes_never_reach_the_development_store_or_report(tmp_path):
    arch, sealed = tmp_path / "a.duckdb", tmp_path / "s.duckdb"
    archive_seal = {"id": "test-archive-seal", "record": "test", "forecasts": ["ecoli_gt900"],
                    "locations": ["uke2203-08903"], "valid_from": "2026-12-01", "valid_to": "2026-12-31",
                    "read_on_or_after": "2027-01-15", "mode": "archive"}
    seals = _seals(tmp_path, [archive_seal])
    base = {"forecast": "ecoli_gt900", "water_type": "river", "lead_days": 0, "model_version": "v1", "inputs": "complete",
            "evidence_status": "production", "source": "test", "baseline_prediction": 0.1}
    t = pd.Timestamp("2026-12-10T07:00:00Z")
    recs = _records([{**base, "location_id": RIVER_BW, "issued_at": t, "valid_day": "2026-12-10", "prediction": 0.6},
                     {**base, "location_id": "uke2203-08903", "issued_at": t, "valid_day": "2026-12-10", "prediction": 0.3},
                     {**base, "forecast": "lake_ecoli_range", "location_id": RAYRIGG, "issued_at": t,
                      "valid_day": "2026-12-10", "prediction": 50, "interval_low": 10, "interval_high": 200}], seals)
    assert list(recs["seal_id"]) == [None, "test-archive-seal", "lake-winter-2026-27"]
    con = va._conn(arch)
    va.insert(con, "archive_v1", recs)
    con.close()
    samples = pd.DataFrame({"bw_id": [RIVER_BW, "uke2203-08903", RAYRIGG],
                            "sample_time": pd.to_datetime(["2026-12-10T10:00:00Z"] * 3, utc=True),
                            "ecoli": [1200.0, 50.0, 30.0]})
    out = va.join_observations(NOW, arch, sealed, seals, samples)
    assert out == {"observed": 1, "sealed_kept_apart": 1, "sealed_records_not_paired": 1}
    con = duckdb.connect(str(arch))
    assert con.execute("SELECT count(*) FROM observed_v1").fetchone()[0] == 1
    con.close()
    rep = va.report(NOW, arch, seals, tmp_path / "r.json", spill_delays={"rows": 0})
    e = rep["forecasts"]["ecoli_gt900"]
    assert e["overall"]["n"] == 1 and e["overall"]["brier"] == pytest.approx(0.16)
    assert e["sealed"] == {"test-archive-seal": 1}
    assert "overall" not in rep["forecasts"]["lake_ecoli_range"]
    assert rep["forecasts"]["lake_ecoli_range"]["sealed"] == {"lake-winter-2026-27": 1}
    # The held-apart outcome opens only through sealed_read, once, on or after its date.
    ledger = tmp_path / "reads.jsonl"
    va_load = va.load_seals
    try:
        va.load_seals = lambda path=None: seals
        with pytest.raises(ValueError, match="not before"):
            va.sealed_read("test-archive-seal", NOW, sealed, ledger)
        got = va.sealed_read("test-archive-seal", pd.Timestamp("2027-01-15T12:00:00Z"), sealed, ledger)
        assert list(got["observation"]) == [50.0]
        with pytest.raises(ValueError, match="already read"):
            va.sealed_read("test-archive-seal", pd.Timestamp("2027-01-16T12:00:00Z"), sealed, ledger)
        with pytest.raises(ValueError, match="not a seal"):
            va.sealed_read("lake-winter-2026-27", pd.Timestamp("2027-07-01T12:00:00Z"), sealed, ledger)
    finally:
        va.load_seals = va_load


def test_a_seal_added_later_covers_records_archived_before_it(tmp_path):
    arch = tmp_path / "a.duckdb"
    seals = _seals(tmp_path)
    rec = _records([{"forecast": "water_temp", "location_id": "x", "water_type": "river", "issued_at": NOW,
                     "valid_day": "2026-12-16", "lead_days": 1, "model_version": "v", "prediction": 7.0,
                     "baseline_prediction": 6.0}], seals)
    assert rec["seal_id"].iloc[0] is None
    con = va._conn(arch)
    va.insert(con, "archive_v1", rec)
    va.insert(con, "observed_v1", pd.DataFrame({"record_id": rec["record_id"], "observed_at": [NOW + pd.Timedelta(days=1)],
                                                "observation": [8.0], "obs_source": "t", "rule": "t", "joined_at": NOW}),
              va.OBS_COLUMNS)
    con.close()
    assert va.report(NOW, arch, seals, tmp_path / "r.json")["forecasts"]["water_temp"]["overall"]["n"] == 1
    later = _seals(tmp_path, [{"id": "new", "record": "t", "forecasts": ["water_temp"], "locations": ["*"],
                               "valid_from": "2026-12-01", "valid_to": "2026-12-31", "read_on_or_after": "2027-02-01",
                               "mode": "external"}])
    rep = va.report(NOW, arch, later, tmp_path / "r.json")["forecasts"]["water_temp"]
    assert "overall" not in rep and rep["sealed"] == {"new": 1}


def test_same_day_observations_and_scores():
    t0, t1 = pd.Timestamp("2026-12-14T06:30:00Z"), pd.Timestamp("2026-12-15T06:30:00Z")
    recs = pd.DataFrame({"record_id": ["a", "b", "c"], "forecast": "river_level", "location_id": "g1",
                         "issued_at": [t0, t0, t1], "issue_day": ["2026-12-14", "2026-12-14", "2026-12-15"],
                         "valid_day": ["2026-12-15", "2026-12-16", "2026-12-16"], "lead_days": [1, 2, 1],
                         "prediction": [1.0, 1.1, 1.2], "baseline_prediction": [0.8, 0.8, 0.9]})
    obs = va.same_day_observations(recs, "level", "t")
    assert list(obs["record_id"]) == ["a"] and obs["observation"].iloc[0] == 0.9
    g = pd.DataFrame({"prediction": [1.0, 2.0], "observation": [1.5, 2.0], "baseline_prediction": [2.0, 2.0],
                      "interval_low": [0.5, np.nan], "interval_high": [1.4, np.nan]})
    s = va.scores(g, "continuous", None)
    assert s["mae"] == pytest.approx(0.25) and s["baseline_mae"] == pytest.approx(0.25)
    assert s["interval_coverage"] == 0.0 and s["n_interval"] == 1


def test_run_never_raises_and_says_what_happened(tmp_path, monkeypatch):
    monkeypatch.setattr(va.config, "STATE", tmp_path)
    monkeypatch.setattr(va.config, "DUCKDB_PATH", tmp_path / "dipcast.duckdb")
    from dipcast import sea_temp, waves_ahead
    monkeypatch.setattr(sea_temp, "load", lambda *a, **k: None)      # the two published files could not be read
    monkeypatch.setattr(waves_ahead, "load", lambda *a, **k: None)
    out = va.run(NOW, coastal_sites=[])
    assert out["state"] == "ok" and "archived" in out and "report" in out
    assert (tmp_path / va.REPORT_FILE).exists()


# ---------------------------------------------------------------- spill feed delays

def _poll(rows, at):
    df = pd.DataFrame(rows)
    df["fetched_at"] = pd.Timestamp(at)
    for c in ("status_start", "latest_event_start", "latest_event_end", "last_updated"):
        df[c] = pd.to_datetime(df.get(c), utc=True)
    return df


def test_new_starts_and_stops_are_logged_with_the_delay_a_build_saw(tmp_path):
    prev = _poll([{"site_id": "A", "company": "X", "status": 0, "latest_event_end": "2026-12-15T05:00:00Z"},
                  {"site_id": "B", "company": "X", "status": 1, "status_start": "2026-12-15T04:00:00Z"},
                  {"site_id": "C", "company": "Y", "status": 1, "status_start": "2026-12-15T03:00:00Z"}],
                 "2026-12-15T08:00:00Z")
    cur = _poll([{"site_id": "A", "company": "X", "status": 1, "status_start": "2026-12-15T07:30:00Z",
                  "latest_event_end": "2026-12-15T05:00:00Z", "last_updated": "2026-12-15T08:10:00Z"},
                 {"site_id": "B", "company": "X", "status": 0, "status_start": None,
                  "latest_event_end": "2026-12-15T08:20:00Z"},
                 {"site_id": "C", "company": "Y", "status": 1, "status_start": "2026-12-15T03:00:00Z"},
                 {"site_id": "D", "company": "Y", "status": 1, "status_start": "2026-12-15T08:00:00Z"}],
                "2026-12-15T08:30:00Z")
    ch = sfd.changes(cur, prev).set_index("site_id")
    assert set(ch.index) == {"A", "B"}                       # C unchanged; D has no previous snapshot
    a, b = ch.loc["A"], ch.loc["B"]
    assert a["change"] == "start" and a["seen_lag_min"] == 60.0 and a["stamp_lag_min"] == 40.0
    assert bool(a["missed_by_prev_poll"]) and a["prev_lag_min"] == 30.0
    assert b["change"] == "stop" and b["seen_lag_min"] == 10.0 and not bool(b["missed_by_prev_poll"])
    db = tmp_path / "s.duckdb"
    assert sfd.log_poll(cur, prev, db)["rows"] == 2
    out = sfd.log_poll(cur, None, db)
    assert out["state"] == "ok" and out["rows"] == 0 and out["not_new"] == {"precision": 0, "older": 0}
    s = sfd.summary(db)
    assert s["rows"] == 2 and {(x["change"], x["n"]) for x in s["by"]} == {("start", 1), ("stop", 1)}


def test_a_carried_row_keeps_its_last_status_so_a_running_spill_is_not_new():
    prev = _poll([{"site_id": "A", "company": "X", "status": -3, "last_status": 1.0,
                   "status_start": "2026-12-15T04:00:00Z"}], "2026-12-15T06:00:00Z")
    cur = _poll([{"site_id": "A", "company": "X", "status": 1, "status_start": "2026-12-15T04:00:00Z"}],
                "2026-12-15T08:30:00Z")
    assert sfd.changes(cur, prev).empty


def test_a_time_republished_with_other_sub_second_digits_is_not_a_new_event():
    # UUP00116 on 15 Dec 2026: 21:06:22.879 at the 21:31 poll, 21:06:22.000 at the 21:52 poll
    prev = _poll([{"site_id": "A", "company": "X", "status": 1, "status_start": "2026-12-15T21:06:22.879Z"},
                  {"site_id": "B", "company": "X", "status": 0, "latest_event_end": "2026-12-02T21:27:49.783Z"}],
                 "2026-12-15T21:31:31Z")
    cur = _poll([{"site_id": "A", "company": "X", "status": 1, "status_start": "2026-12-15T21:06:22Z"},
                 {"site_id": "B", "company": "X", "status": 0, "latest_event_end": "2026-12-02T21:27:49Z"}],
                "2026-12-15T21:52:40Z")
    ch = sfd.changes(cur, prev)
    assert ch.empty and ch.attrs["not_new"] == {"precision": 2, "older": 0}


def test_an_event_time_older_than_one_already_seen_is_a_revision_not_a_late_report(tmp_path):
    # WXW00906 on 15 Dec 2026: latest event end 21:04 that day, then 28 November at the next poll
    prev = _poll([{"site_id": "W", "company": "X", "status": 0, "status_start": "2026-12-15T21:04:00Z",
                   "latest_event_start": "2026-12-15T21:02:00Z", "latest_event_end": "2026-12-15T21:04:00Z"},
                  {"site_id": "U", "company": "X", "status": 0, "status_start": "2025-05-08T00:30:00Z"}],
                 "2026-12-15T21:31:31Z")
    cur = _poll([{"site_id": "W", "company": "X", "status": 0, "status_start": "2026-11-28T14:48:00Z",
                  "latest_event_start": "2026-11-28T14:16:00Z", "latest_event_end": "2026-11-28T14:48:00Z"},
                 {"site_id": "U", "company": "X", "status": 0, "status_start": "2025-05-08T00:30:00Z",
                  "latest_event_end": "2025-01-01T09:28:12Z"}],
                "2026-12-15T21:52:40Z")
    ch = sfd.changes(cur, prev)
    assert ch.empty and ch.attrs["not_new"] == {"precision": 0, "older": 2}
    out = sfd.log_poll(cur, prev, tmp_path / "s.duckdb")
    assert out["rows"] == 0 and out["not_new"]["older"] == 2


def test_an_event_restored_after_a_rollback_is_not_logged_twice(tmp_path):
    # Ethan's review of PR 1021: 21:04 at the 21:05 poll, rolled back to 28 November at 21:30, restored at 22:00
    def p(end, at):
        return _poll([{"site_id": "W", "company": "X", "status": 0, "status_start": end, "latest_event_end": end}], at)
    p0 = p("2026-12-15T20:00:00Z", "2026-12-15T20:35:00Z")
    p1 = p("2026-12-15T21:04:00Z", "2026-12-15T21:05:00Z")
    p2 = p("2026-11-28T14:48:00Z", "2026-12-15T21:30:00Z")
    p3 = p("2026-12-15T21:04:00Z", "2026-12-15T22:00:00Z")
    db = tmp_path / "s.duckdb"
    sfd.log_poll(p0, None, db)
    first = sfd.log_poll(p1, p0, db)
    assert first["rows"] == 1                                 # the original event
    assert sfd.log_poll(p2, p1, db)["rows"] == 0              # the rollback
    third = sfd.log_poll(p3, p2, db)
    assert third["rows"] == 0 and third["not_new"]["older"] == 1   # the restore: seen before, not new
    assert sfd.summary(db)["rows"] == 1
    p4 = p("2026-12-15T22:10:00Z", "2026-12-15T22:30:00Z")
    assert sfd.log_poll(p4, p3, db)["rows"] == 1              # a later event is still logged


def test_a_future_time_does_not_hide_later_events():
    prev = _poll([{"site_id": "A", "company": "X", "status": 0, "latest_event_end": "2027-06-01T00:00:00Z"}],
                 "2026-12-15T21:00:00Z")
    known = sfd.latest_known(prev, None, None)
    assert known.empty                                        # over an hour past its poll: ignored
    cur = _poll([{"site_id": "A", "company": "X", "status": 0, "latest_event_end": "2026-12-15T21:20:00Z"}],
                "2026-12-15T21:30:00Z")
    ok = _poll([{"site_id": "A", "company": "X", "status": 0, "latest_event_end": "2026-12-15T20:00:00Z"}],
               "2026-12-15T21:00:00Z")
    assert len(sfd.changes(cur, ok, sfd.latest_known(ok, None, None))) == 1


def test_the_delay_log_never_raises():
    assert sfd.log_poll(pd.DataFrame({"x": [1]}), pd.DataFrame({"y": [1]}))["state"] == "error"


def test_backfilled_records_keep_issue_time_values_and_do_not_guess_display_state(tmp_path):
    """Rows copied long after issue keep every logged field; the E. coli baseline comes from the model the row was
    stamped with, and whether the page showed it is marked not logged rather than read from today's rules."""
    old, new = "spill=x;cal=y;ecoli=55b5d280;code=0", "spill=x;cal=y;ecoli=f70c7723;code=0"
    df = pd.DataFrame({"issued_at": pd.to_datetime(["2026-10-01T07:00:00Z", "2026-12-15T08:30:00Z", "2026-09-20T07:00:00Z"]),
                       "lat": 54.37816, "lon": -2.9225, "mode": "lake", "target_day": ["2026-10-01", "2026-12-15", "2026-09-20"],
                       "lead": 0, "risk": 0.1, "now_risk": 0.1, "p_ecoli": 0.02, "rain_48h": 3.0,
                       "version": [old, new, None], "risk_members": None})
    recs = va.finish(va.from_forecast_points(df), va.load_seals(), NOW)
    ec = recs[recs["forecast"] == "ecoli_gt900"].set_index("issue_day")
    from datetime import date
    assert ec.loc[date(2026, 10, 1), "baseline_prediction"] == 0.025       # the model in force then, not today's 0.0269
    assert ec.loc[date(2026, 12, 15), "baseline_prediction"] == 0.0269
    assert np.isnan(ec.loc[date(2026, 9, 20), "baseline_prediction"])       # unstamped: unknown, so none
    assert ec.loc[date(2026, 10, 1), "evidence_status"] == va.NOT_LOGGED_STATUS
    assert ec.loc[date(2026, 12, 15), "evidence_status"] == "computed"      # copied within hours: a lake, never shown
    assert ec.loc[date(2026, 10, 1), "archive_lag_h"] > va.LIVE_COPY_H
    risk = recs[recs["forecast"] == "river_sewage_risk"]
    assert (risk["evidence_status"] == "production").all()                  # the headline level, shown throughout


# ---------------------------------------------------------------- seals fail closed (review of 15 Dec 2026)

def _waters(tmp_path, content):
    p = tmp_path / "bw.json"
    p.write_text(content if isinstance(content, str) else json.dumps(content))
    return p


@pytest.mark.parametrize("content", [
    None,                                                                    # missing
    "{not json",                                                             # unreadable
    [],                                                                      # empty list
    {"id": "x"},                                                             # not a list
    [{"id": "uke1", "kind": "river"}, {"name": "no id", "kind": "lake"}],     # a record without an id
    [{"id": "uke1", "kind": "river"}, {"id": "ukd1", "kind": "reservoir"}],   # an unknown kind
    [{"id": "uke1", "kind": "river"}],                                       # the lake group comes out empty
])
def test_seals_fail_closed_on_missing_malformed_or_empty_metadata(tmp_path, content):
    p = tmp_path / "absent.json" if content is None else _waters(tmp_path, content)
    with pytest.raises(va.SealsUnresolved):
        va.load_seals(waters=p)


def test_normal_metadata_protects_every_group_member():
    seals = {s.id: s for s in va.load_seals()}
    bws = json.loads((va.config.RAW / va.BW_FILE).read_text())
    lakes = {b["id"] for b in bws if b["kind"] == "lake"}
    rivers = {b["id"] for b in bws if b["kind"] == "river"}
    assert len(lakes) == 18 and len(rivers) == 20
    s = va.load_seals()
    assert all(va.seal_of("lake_ecoli_range", x, "2027-07-01", s).id == "lake-range-2027" for x in lakes)
    assert all(va.seal_of("ecoli_gt900_ml_v2_live", x, "2027-07-01", s).id == "ml-v2-live-2027" for x in rivers)
    assert seals["ml-v2-live-2027"].locations == rivers


def test_an_unknown_location_name_in_a_seal_is_an_error_not_a_literal_id(tmp_path):
    doc = json.loads(va.SEALS_PATH.read_text())
    doc["seals"][1]["locations"] = ["inland-lake-bathing-water"]   # a typo of the group's name
    p = tmp_path / "seals.json"
    p.write_text(json.dumps(doc))
    with pytest.raises(va.SealsUnresolved, match="no group or known bathing water"):
        va.load_seals(p)


def test_pairing_and_scoring_refuse_to_run_without_seals(tmp_path):
    with pytest.raises(va.SealsUnresolved):
        va.join_observations(NOW, tmp_path / "a.duckdb", tmp_path / "s.duckdb", [], pd.DataFrame())
    with pytest.raises(va.SealsUnresolved):
        va.report(NOW, tmp_path / "a.duckdb", [], tmp_path / "r.json")


def test_unresolved_seals_keep_collecting_but_pair_and_score_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(va.config, "STATE", tmp_path)
    monkeypatch.setattr(va.config, "DUCKDB_PATH", tmp_path / "dipcast.duckdb")
    monkeypatch.setattr(va.config, "RAW", tmp_path / "raw")          # no bathing-water file there
    sea = {"fetched_at": "2026-12-15T05:10:00+00:00", "sites": {"ukc1": {"2026-12-15": 9.4, "2026-12-16": 9.1}}}
    real = va.capture_files
    monkeypatch.setattr(va, "capture_files", lambda now, **kw: real(now, **kw, sea_doc=sea, waves_doc={}))
    out = va.run(NOW, coastal_sites=[])
    assert out["state"] == "seals unresolved" and out["seals"]["state"] == "unresolved"
    assert out["prospective"]["sea_temp"] == 2                          # collection carried on
    assert "joined" not in out and "report" not in out
    assert not (tmp_path / va.REPORT_FILE).exists()


def test_a_truncated_file_that_lost_one_protected_place_fails_closed(tmp_path):
    """Both groups non-empty, one lake gone: still an error (review, 15 Dec 2026 evening)."""
    bws = json.loads((va.config.RAW / va.BW_FILE).read_text())
    for drop in ("ukd1203-45675", "uke4100-08901"):          # a lake under two seals; a river under v2-live
        p = _waters(tmp_path, [b for b in bws if b["id"] != drop])
        with pytest.raises(va.SealsUnresolved, match="frozen place"):
            va.load_seals(waters=p)
    p = _waters(tmp_path, bws + [{"id": "ukx9999-00001", "kind": "lake"}])   # a new water joins, nothing is lost
    lr = {s.id: s for s in va.load_seals(waters=p)}["lake-range-2027"]
    assert "ukx9999-00001" in lr.locations and len(lr.locations) == 19


def test_the_frozen_lists_match_the_file_as_committed():
    doc = json.loads(va.SEALS_PATH.read_text())["frozen_groups"]
    bws = json.loads((va.config.RAW / va.BW_FILE).read_text())
    assert sorted(doc["inland-river-bathing-waters"]) == sorted(b["id"] for b in bws if b["kind"] == "river")
    assert sorted(doc["inland-lake-bathing-waters"]) == sorted(b["id"] for b in bws if b["kind"] == "lake")
