"""The live-status shadow (model/live_status.py, docs/LIVE-STATUS-SHADOW-TEST-2026-10.md): the three status
inputs from the poller's files, when a status is stale or missing and the overflow falls back to the production
forecast, what the forecast log keeps, and that the published forecast and the rain requests do not change.
No test here touches the network."""

from datetime import date

import duckdb
import numpy as np
import pandas as pd
import pytest

from dipcast import config
from dipcast.model import live_status as ls

DAY = date(2026, 10, 20)   # the issue day; the window is 13-19 Oct, all summer time
UTC = "UTC"


def _local(s: str) -> pd.Timestamp:
    return pd.Timestamp(s, tz="Europe/London")


def _cov(site: str, readings: list[str]) -> pd.DataFrame:
    """live_coverage.parquet rows for `site`, with a current reading in the half-hour slot of each local time."""
    rows = {}
    for r in readings:
        t = _local(r)
        d = t.date()
        rows[d] = rows.get(d, 0) | (1 << (t.hour * 2 + t.minute // 30))
    return pd.DataFrame({"site_id": site, "day": list(rows), "n_known": 1, "n_unknown": 0, "n_stale": 0,
                         "slots": list(rows.values())})


def _every(hours: float, first: str = "2026-10-12 00:10", last: str = "2026-10-20 09:10") -> list[str]:
    return [str(t.tz_localize(None)) for t in pd.date_range(_local(first), _local(last), freq=f"{int(hours * 60)}min")]


def _hist(rows: list[tuple]) -> pd.DataFrame:
    """live_history.parquet rows: (site, status, event start, event end, fetched), local times or None."""
    t = lambda s: pd.NaT if s is None else _local(s).tz_convert(UTC)
    return pd.DataFrame([{"site_id": s, "company": "Yorkshire Water", "status": st, "status_start": t(a),
                          "latest_event_start": t(a), "latest_event_end": t(b), "fetched_at": t(f)}
                         for s, st, a, b, f in rows])


# ------------------------------------------------------------------ the inputs
def test_the_inputs_come_from_the_polls_by_the_labels_own_rule():
    h = _hist([
        # A: two overlapping sightings of one spill across midnight 18/19 Oct, then a short one on the 19th.
        ("A", 1, "2026-10-18 22:00", None, "2026-10-18 23:00"),
        ("A", 0, "2026-10-18 22:00", "2026-10-19 03:00", "2026-10-19 06:00"),
        ("A", 0, "2026-10-19 10:00", "2026-10-19 10:30", "2026-10-19 12:00"),
        # A spill on the 12th is before the window, one on the 13th inside it.
        ("A", 0, "2026-10-12 10:00", "2026-10-12 11:00", "2026-10-12 12:00"),
        ("A", 0, "2026-10-13 10:00", "2026-10-13 11:00", "2026-10-13 12:00"),
        # B: discharging since the 17th and still running at the last poll, 08:00 today.
        ("B", 1, "2026-10-17 20:00", None, "2026-10-20 08:00"),
        # C: today only, so nothing in the window.
        ("C", 0, "2026-10-20 01:00", "2026-10-20 02:00", "2026-10-20 03:00"),
    ])
    cov = pd.concat([_cov(s, _every(3)) for s in "ABC"])
    t = ls.status_table(DAY, h, cov)
    # A: 13th, 18th and 19th are spill-days; on the 19th it spilled 00:00-03:00 and 10:00-10:30.
    assert t.loc["A", "spill_days_7d"] == 3 and t.loc["A", "spill_hours_24h"] == pytest.approx(3.5)
    # B: 17th, 18th, 19th; all 24 hours of the 19th, and no more however long it ran.
    assert t.loc["B", "spill_days_7d"] == 3 and t.loc["B", "spill_hours_24h"] == 24.0
    assert t.loc["C", "spill_days_7d"] == 0 and t.loc["C", "spill_hours_24h"] == 0.0
    assert (t["window_gap_h"] == 3.0).all()


def _ov(states=("live",), status=(0,), sites=("A",)) -> pd.DataFrame:
    return pd.DataFrame({"site_id": list(sites), "status": list(status), "data_state": list(states)})


def _known(readings, now="2026-10-20 09:20", state="live", status=0) -> bool:
    t = ls.status_table(DAY, _hist([]), _cov("A", readings))
    return bool(ls.status_known(_ov((state,), (status,)), _local(now), t)["status_known"].iloc[0])


def test_a_status_watched_at_the_pollers_cadence_is_known():
    assert _known(_every(7.5))                     # the longest gap between polls since 28 Sep was 7.71 h
    assert _known(_every(8))                       # 8 h exactly: the limit, MAX_GAP_H
    out = ls.status_known(_ov(status=(1,)), _local("2026-10-20 09:20"), ls.status_table(DAY, _hist([]), _cov("A", _every(3))))
    assert out.iloc[0][ls.STATUS].tolist() == [1.0, 0.0, 0.0]


def test_a_stale_or_missing_status_is_not_known():
    assert not _known(_every(8.5))                                        # a gap over 8 h in the window
    gap = [r for r in _every(2) if not ("2026-10-15 06:00" <= r <= "2026-10-15 16:00")]
    assert not _known(gap)                                                # one 10-hour hole, 15 Oct
    assert not _known(_every(2), now="2026-10-20 18:00")                  # last reading 09:10, 8.8 h before issue
    assert not _known(_every(2, first="2026-10-13 06:10"))                # first reading inside the window: its start unwatched
    for state in ("stale", "offline", "no_feed"):
        assert not _known(_every(2), state=state)                         # no current status at the poll
    # An overflow the poller never saw has no row: not known.
    t = ls.status_table(DAY, _hist([]), _cov("A", _every(2)))
    out = ls.status_known(_ov(sites=("Z",)), _local("2026-10-20 09:20"), t)
    assert not out["status_known"].iloc[0] and out[ls.STATUS].isna().all(axis=None)


def test_a_hole_before_the_window_does_not_count():
    early = [r for r in _every(2) if not ("2026-10-12 02:00" <= r <= "2026-10-12 18:00")]
    assert _known(early)


# ------------------------------------------------------------------ the fallback
class _ByStatus:
    """A candidate whose chance is 0.9 for an overflow spilling at issue, 0.05 otherwise."""

    def predict(self, df):
        return np.where(df["spilling_at_issue"].fillna(0).to_numpy() == 1, 0.9, 0.05)


def _frame(sites, days):
    return pd.DataFrame([{"site_id": s, "day": d, "ok": True, **{f: 0.0 for f in ls.ALL_FEATURES}}
                         for s in sites for d in days])


def test_unknown_overflows_fall_back_to_the_production_forecast(monkeypatch):
    days = pd.date_range("2026-10-18", periods=7, freq="D", tz="Europe/London")   # two past days, then leads 0-4
    ov = pd.DataFrame({"site_id": ["A", "B", "C"], "status": [1, 0, 1], "data_state": ["live", "live", "stale"]})
    table = ls.status_table(DAY, _hist([]), pd.concat([_cov(s, _every(2)) for s in "ABC"]))
    monkeypatch.setattr(ls, "candidates", lambda: {k: _ByStatus() for k in ls.LEADS})
    monkeypatch.setattr(ls, "_status_for", lambda d: table)
    p_cal = np.full((3, 7), 0.2)
    sd = _frame("ABC", days)
    sd.loc[(sd["site_id"] == "B") & (sd["day"] == days[3]), "ok"] = False   # no rain for B at lead 1
    got = ls.shadow_forecast(sd, ov, days, 2, _local("2026-10-20 09:20"), p_cal)
    assert got["known"].tolist() == [True, True, False]
    assert np.allclose(got["p"][0], [0.2, 0.2, 0.9, 0.9, 0.9, 0.9, 0.9])     # past days stay production's
    assert np.allclose(got["p"][1], [0.2, 0.2, 0.05, 0.2, 0.05, 0.05, 0.05])  # no rain: production's (NaN there in a build)
    assert np.allclose(got["p"][2], 0.2)                                      # stale: production's throughout
    assert np.isnan(got["inputs"][2]).all() and got["inputs"][0].tolist() == [1.0, 0.0, 0.0]


def test_without_the_candidates_the_shadow_is_off(monkeypatch, tmp_path):
    monkeypatch.setattr(ls, "CANDIDATE_DIR", tmp_path)
    ls.candidates.cache_clear()
    try:
        assert ls.candidates() == {}
        assert ls.shadow_forecast(pd.DataFrame(), pd.DataFrame(), pd.DatetimeIndex([]), 0, _local("2026-10-20"), np.zeros((0, 0))) is None
    finally:
        ls.candidates.cache_clear()


def test_the_candidates_are_the_ones_pr_254_scored():
    ls.candidates.cache_clear()
    models = ls.candidates()
    assert sorted(models) == [0, 1, 2, 3, 4]
    assert all(m.features[-3:] == ls.STATUS for m in models.values())


# ------------------------------------------------------------------ the log
def test_the_log_keeps_the_shadow_beside_the_forecast(tmp_path, monkeypatch):
    from dipcast import forecast_log as fl
    monkeypatch.setattr(config, "STATE", tmp_path)
    monkeypatch.setattr(config, "DUCKDB_PATH", tmp_path / "t.duckdb")
    issued = _local("2026-10-20 07:00")
    days = pd.date_range("2026-10-20", periods=2, freq="D", tz="Europe/London")
    ov = pd.DataFrame({"site_id": ["A", "B"], "has_live": [True, True], "weight": [0.5, 0.1], "travel_h": [3.5, 1.0]})
    p = np.full((2, 2), 0.2)
    shadow = {"p": np.array([[0.7, np.nan], [0.2, 0.2]]), "known": np.array([True, False]),
              "inputs": np.array([[1.0, 2.5, 3.0], [np.nan] * 3])}
    fl.log_forecast(issued, 54.0, -2.0, "river", "R", 0.0, days, np.array([0.1, 0.1]), ov, p, p, shadow=shadow)
    fl.log_forecast(issued, 54.1, -2.0, "river", "R", 0.0, days, np.array([0.1, 0.1]), ov, p, p)
    con = duckdb.connect(str(tmp_path / "t.duckdb"))
    got = con.execute("SELECT lat, site_id, lead, p_cal, p_status, status_known, spilling_at_issue, spill_hours_24h, spill_days_7d "
                      "FROM forecast_overflows ORDER BY lat, site_id, lead").fetchall()
    assert got[0][1:] == ("A", 0, 0.2, 0.7, True, 1.0, 2.5, 3.0)
    assert got[1][4] is None                                  # NaN (no rain) logged as NULL
    assert got[2][1:] == ("B", 0, 0.2, 0.2, False, None, None, None)
    assert all(r[4:] == (None,) * 5 for r in got if r[0] == 54.1)


# ------------------------------------------------------------------ nothing published changes
def _point(tmp_path, monkeypatch):
    """forecast_point on two Yorkshire overflows with fixed rain and a stand-in model (A1 0.55, B2 0.33), both
    watched every 2 h for nine days. Returns run(models) -> (the result without its issue time, rain requests)."""
    from dipcast.model import forecast
    from dipcast.model.transport import PinLocation, clear_time, live_now_risk

    monkeypatch.setattr(config, "STATE", tmp_path)
    monkeypatch.setattr(config, "DUCKDB_PATH", tmp_path / "t.duckdb")
    now = pd.Timestamp.now(tz="UTC")
    ov = pd.DataFrame({
        "site_id": ["A1", "B2"], "company": "Yorkshire Water", "site_name": ["Weir CSO", "Burley CSO"],
        "receiving_watercourse": "River Wharfe", "lat": [53.93, 53.91], "lon": [-1.82, -1.75],
        "status": [1, 0], "has_live": True, "latest_event_start": [now - pd.Timedelta(hours=2), pd.NaT],
        "latest_event_end": pd.NaT, "lta_spills": [200.0, 120.0], "spill_hours": 100.0, "edm_operational_pct": 95.0,
        "snap_confidence": "high", "distance_m": [6000.0, 9000.0], "lake_distance_m": 0.0, "travel_h": [3.3, 5.0],
        "weight": [0.8, 0.6]})
    calls = []

    def rain(cells, ensemble=False):
        calls.append(len(cells))
        t = pd.date_range(now.floor("D") - pd.Timedelta(days=40), periods=24 * 50, freq="h")
        return pd.concat([pd.DataFrame({"cell_lat": a, "cell_lon": b, "time": t, "precip_mm": 0.4}) for a, b in cells],
                         ignore_index=True)

    class Model:
        trained_on = "test"

        def predict(self, sd):
            return np.where(sd["site_id"] == "A1", 0.55, 0.33)

    monkeypatch.setattr(forecast, "_net", lambda: None)
    monkeypatch.setattr(forecast, "_overflows", lambda: ov)
    monkeypatch.setattr(forecast, "_model", lambda: Model())
    monkeypatch.setattr(forecast, "_lead_calibration", dict)
    monkeypatch.setattr(forecast, "locate_pin", lambda *a, **k: PinLocation(mode="river", x=0.0, y=0.0, snap=None,
                                                                             watercourse="River Wharfe"))
    monkeypatch.setattr(forecast, "upstream_overflows", lambda *a, **k: ov.copy())
    monkeypatch.setattr(forecast, "fetch_forecast", rain)
    monkeypatch.setattr(forecast.ecoli, "load", lambda: None)
    monkeypatch.setattr(forecast, "live_now_risk", live_now_risk)
    monkeypatch.setattr(forecast, "clear_time", clear_time)
    # Each reading keeps its offset: a bare London time is ambiguous in the hour the clocks go back (_local would raise
    # on any run within nine days after it).
    readings = [str(t.tz_convert("Europe/London")) for t in pd.date_range(now - pd.Timedelta(days=9), now, freq="2h")]
    table = ls.status_table(now.tz_convert("Europe/London").date(), _hist([]),
                            pd.concat([_cov(s, readings) for s in ("A1", "B2")]))
    monkeypatch.setattr(ls, "_status_for", lambda d: table)

    def run(models):
        monkeypatch.setattr(ls, "candidates", lambda: models)
        calls.clear()
        out = forecast.forecast_point(53.92, -1.70, days_ahead=4, gauge=False, log_to_store=True)
        out["query"].pop("issued_at")
        return out, len(calls)

    return run


def test_the_published_forecast_and_the_rain_requests_do_not_change(tmp_path, monkeypatch):
    from dipcast.model import forecast
    run = _point(tmp_path, monkeypatch)
    # One clock for both runs: forecast_point reads its own, and a minute passing between them moved clears_at
    # (16:22 against 16:23 on #849's run, 5 Dec 2026). Only here: the switch test below tells its runs apart by issue time.
    issued = pd.Timestamp.now(tz=forecast.LOCAL_TZ)
    monkeypatch.setattr(forecast, "_now", lambda: issued)
    off, n_off = run({})
    on, n_on = run({k: _ByStatus() for k in ls.LEADS})
    assert n_on == n_off                     # the shadow asks for no rain of its own
    assert on == off                         # and changes nothing the page or the API gets
    con = duckdb.connect(str(tmp_path / "t.duckdb"))
    rows = con.execute("SELECT site_id, lead, p_cal, p_status, status_known FROM forecast_overflows "
                       "WHERE p_status IS NOT NULL ORDER BY site_id, lead").fetchall()
    assert len(rows) == 10 and all(r[4] for r in rows)
    assert [r[3] for r in rows] == pytest.approx([0.9] * 5 + [0.05] * 5)   # A1 spilling at issue, B2 not
    assert [r[2] for r in rows] == pytest.approx([0.55] * 5 + [0.33] * 5)  # production unchanged beside it


# ------------------------------------------------------------------ the switch (docs/LIVE-STATUS-BACKTEST-2026-11.md)
def test_the_switch_takes_the_candidate_for_english_overflows_only():
    ov = pd.DataFrame({"site_id": ["A", "B", "C", "D"],
                       "company": ["Yorkshire Water", "Yorkshire Water", "Dwr Cymru Welsh Water", "United Utilities"]})
    p_cal = np.array([[0.2, 0.2], [0.3, 0.3], [0.4, 0.4], [np.nan, 0.1]])
    shadow = {"p": np.array([[0.9, 0.2], [0.3, 0.3], [0.8, 0.8], [0.7, np.nan]]), "known": np.array([True, False, True, True]),
              "inputs": np.zeros((4, 3))}
    got = ls.adopted(p_cal, shadow, ov)
    assert got[0].tolist() == [0.9, 0.2]            # known English overflow: the candidate where it has one
    assert got[1].tolist() == [0.3, 0.3]            # status not known: the shadow is production's figure already
    assert got[2].tolist() == [0.4, 0.4]            # Wales: production, whatever the shadow says
    assert np.isnan(got[3][0]) and got[3][1] == 0.1   # no rain stays unknown; no candidate figure keeps production
    assert ls.adopted(p_cal, None, ov) is p_cal     # shadow failed or off: production unchanged


def test_the_switch_is_off_by_default_and_changes_the_forecast_and_stamp_when_on(tmp_path, monkeypatch):
    from dipcast.model import forecast
    assert config.LIVE_STATUS is False         # off unless DIPCAST_LIVE_STATUS=1
    run = _point(tmp_path, monkeypatch)
    models = {k: _ByStatus() for k in ls.LEADS}
    forecast.model_version.cache_clear()
    off, _ = run(models)
    assert "status=" not in forecast.model_version()
    monkeypatch.setattr(config, "LIVE_STATUS", True)
    forecast.model_version.cache_clear()
    try:
        on, _ = run(models)
        assert forecast.model_version().endswith(";status=live-status-v1")
    finally:
        forecast.model_version.cache_clear()
    assert on["days"] != off["days"]          # A1 is spilling at issue: its candidate raises the risk
    con = duckdb.connect(str(tmp_path / "t.duckdb"))
    last = con.execute("SELECT site_id, lead, p_cal, p_status FROM forecast_overflows WHERE p_status IS NOT NULL "
                       "ORDER BY issued_at DESC, site_id, lead LIMIT 10").fetchall()
    assert [r[2] for r in last] == pytest.approx([r[3] for r in last])   # with it on, the log's forecast is the candidate's


# ------------------------------------------------------------------ the check (scripts/live_status_shadow_check.py)
def _check_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("live_status_shadow_check", config.ROOT / "scripts" / "live_status_shadow_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _rows(better: bool, n_days: int = 28, per_day: int = 120, seed: int = 1) -> pd.DataFrame:
    """Scored rows for the window, joined to the log: two companies, every lead, a quarter falling back."""
    rng = np.random.default_rng(seed)
    out = []
    for d in pd.date_range("2026-10-26", periods=n_days, freq="D"):
        for k in range(5):
            risk = rng.choice([0.02, 0.5], size=per_day, p=[0.85, 0.15])   # each row's true chance
            y = (rng.random(per_day) < risk).astype(int)
            prod = np.clip(0.092 + 0.02 * rng.standard_normal(per_day), 0.01, 0.99)   # right on average only
            sharp = risk if better else 0.52 - risk                                    # calibrated, or backwards
            known = rng.random(per_day) < 0.75
            out.append(pd.DataFrame({
                "overflow_id": [f"S{i}" for i in range(per_day)], "company": np.where(np.arange(per_day) % 2, "Yorkshire Water", "Anglian Water"),
                "day": d.strftime("%Y-%m-%d"), "lead": k, "forecast_calibrated": prod.round(4), "observed": y,
                "p_db": prod, "p_status": np.where(known, sharp, prod), "status_known": known,
                "spilling_at_issue": np.where(known, 0.0, np.nan), "spill_hours_24h": np.where(known, 0.0, np.nan),
                "spill_days_7d": np.where(known, 0.0, np.nan)}))
    return pd.concat(out, ignore_index=True)


def test_the_check_passes_a_better_shadow_and_fails_a_worse_one():
    chk = _check_module()
    good = chk.check(_rows(better=True), n_boot=300)
    assert good["sane"] and good["enough_data"] and good["weeks"] == 4 and good["days"] == 28   # 26 Oct 2026 is a Monday: four ISO weeks
    assert good["verdict"] == {k: "passes" for k in range(5)}
    bad = chk.check(_rows(better=False), n_boot=300)
    assert bad["verdict"] == {k: "fails" for k in range(5)}
    c = bad["leads"][2]["conditions"]
    assert not c["1_gain"] and not c["2_no_company_clearly_worse"] and not c["4_dry_start"]


def test_the_check_stops_when_the_join_or_the_fallback_is_wrong():
    chk = _check_module()
    r = _rows(better=True, n_days=3)
    r.loc[r.index[:5], "p_db"] += 0.3                      # the log's production figure is not the published one
    assert chk.check(r, n_boot=50)["verdict"].startswith("stopped")
    r = _rows(better=True, n_days=3)
    fb = r.index[~r["status_known"]][:3]
    r.loc[fb, "p_status"] += 0.01                          # a fallback row that is not production's forecast
    assert chk.check(r, n_boot=50)["verdict"].startswith("stopped")
    r = _rows(better=True, n_days=3)
    assert chk.check(r, n_boot=50)["verdict"].startswith("not enough data")


def test_window_2_amendment_sets_a_single_forecast_fallback_to_the_published_one():
    # From 7 Dec 2026 the page's chance at leads 2 to 4 is the ensemble mean; the shadow fell back to the single
    # forecast until the fix of 14 Dec (docs/LIVE-FORECAST-2026-12.md). Only an unknown row whose shadow is exactly
    # its single forecast takes the published figure; any other mismatch still stops the check.
    chk = _check_module()
    r = _rows(better=True, n_days=3)
    r["p_single"] = r["p_db"]
    fb = r.index[(~r["status_known"]) & (r["lead"] >= 2)]
    r.loc[fb, "p_db"] = r.loc[fb, "p_db"] + 0.05            # published: the members' mean
    r.loc[fb, "forecast_calibrated"] = r.loc[fb, "p_db"].round(4)
    assert chk.check(r, n_boot=50)["verdict"].startswith("stopped")   # as the statement's check reads it
    fixed, n = chk.published_fallback(r)
    assert n == {"rows_set_to_published": len(fb), "by_lead": {k: int((r.loc[fb, "lead"] == k).sum()) for k in (2, 3, 4)},
                 "other_mismatches_left": 0}
    assert chk.check(fixed, n_boot=50)["sane"]
    known = r["status_known"]
    assert fixed.loc[known, "p_status"].tolist() == r.loc[known, "p_status"].tolist()   # the candidate's rows untouched
    other = fb[:3]
    r.loc[other, "p_status"] += 0.01                         # a fallback that is neither: left, and the check stops
    fixed, n = chk.published_fallback(r)
    assert n["other_mismatches_left"] == 3 and chk.check(fixed, n_boot=50)["verdict"].startswith("stopped")
    no_col = _rows(better=True, n_days=1)                    # rows logged before p_cal_single: nothing set
    assert chk.published_fallback(no_col)[1]["rows_set_to_published"] == 0


def test_coverage_readings_across_the_hour_the_clocks_go_back():
    """The fixture's readings carry their offset, so the repeated 01:00-02:00 on 25 Oct 2026 is no longer ambiguous:
    00:30 and 01:30 UTC are 01:30 BST and 01:30 GMT, the same local slot on the same day."""
    readings = [str(t.tz_convert("Europe/London")) for t in pd.to_datetime(["2026-10-25 00:30", "2026-10-25 01:30"], utc=True)]
    assert readings == ["2026-10-25 01:30:00+01:00", "2026-10-25 01:30:00+00:00"]
    cov = _cov("A1", readings)
    assert list(cov["day"]) == [date(2026, 10, 25)] and list(cov["slots"]) == [1 << 3]


def test_the_build_passes_the_switch_and_it_is_off_unless_set(monkeypatch):
    """The repository variable reaches the build step (15 Nov 2026: before this, setting it did nothing), and only "1"
    turns it on."""
    import importlib
    from pathlib import Path
    site = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "site.yml").read_text()
    assert "DIPCAST_LIVE_STATUS: ${{ vars.DIPCAST_LIVE_STATUS }}" in site
    for value, on in (("", False), ("0", False), ("1", True)):
        monkeypatch.setenv("DIPCAST_LIVE_STATUS", value)
        assert importlib.reload(config).LIVE_STATUS is on
    monkeypatch.delenv("DIPCAST_LIVE_STATUS")
    importlib.reload(config)


def test_the_switch_can_name_its_companies_and_a_typo_publishes_nothing_new(monkeypatch, caplog):
    # "1" is every English company, as before; a list names fewer (the unseen 2022 backtest passed at Northumbrian and
    # Wessex, docs/UNSEEN-2020-22-BACKTEST-PROTOCOL.md); a name that matches none is left out, never guessed.
    import importlib
    from dipcast.model import forecast
    for value, want in (("", ()), ("0", ()), ("1", ls.ENGLISH_NINE),
                        ("Northumbrian Water,Wessex Water", ("Northumbrian Water", "Wessex Water")),
                        ("wessex, northumbrian", ("Northumbrian Water", "Wessex Water")),
                        ("Anglian,Northumbrian,Severn,South West,Southern,Thames,Wessex,Yorkshire",
                         tuple(c for c in ls.ENGLISH_NINE if c != "United Utilities")),
                        ("Northumbrain", ())):
        monkeypatch.setenv("DIPCAST_LIVE_STATUS", value)
        importlib.reload(config)
        assert ls.switch_companies() == want, value
    assert "Northumbrain" in caplog.text
    monkeypatch.setenv("DIPCAST_LIVE_STATUS", "Northumbrian Water,Wessex Water")
    importlib.reload(config)
    assert forecast.live_status_stamp() == ";status=live-status-v1:Northumbrian+Wessex"
    monkeypatch.setenv("DIPCAST_LIVE_STATUS", "1")
    importlib.reload(config)
    assert forecast.live_status_stamp() == ";status=live-status-v1", "all nine: the stamp is as it was"
    monkeypatch.setenv("DIPCAST_LIVE_STATUS", "Northumbrain")
    importlib.reload(config)
    assert forecast.live_status_stamp() == "", "a switch that covers no company stamps nothing"
    monkeypatch.delenv("DIPCAST_LIVE_STATUS")
    importlib.reload(config)
    # Only the named companies take the candidate.
    ov = pd.DataFrame({"site_id": ["A", "B", "C"], "company": ["Wessex Water", "Thames Water", "United Utilities"]})
    p_cal = np.array([[0.2], [0.3], [0.4]])
    shadow = {"p": np.array([[0.9], [0.8], [0.7]]), "known": np.array([True, True, True]), "inputs": np.zeros((3, 3))}
    assert ls.adopted(p_cal, shadow, ov, ("Northumbrian Water", "Wessex Water"))[:, 0].tolist() == [0.9, 0.3, 0.4]
    assert ls.adopted(p_cal, shadow, ov, ()) is p_cal


def test_the_method_page_rewords_the_one_company_sentences_only_while_the_switch_is_on(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_site_words", config.ROOT / "scripts" / "build_site.py")
    bs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bs)
    page = (config.ROOT / "src" / "dipcast" / "pages" / "methods.html").read_text()
    assert bs.with_live_status(page) == page.replace(bs.LIVE_STATUS_MARK, "")
    monkeypatch.setattr(config, "LIVE_STATUS", True)
    monkeypatch.setattr(config, "LIVE_STATUS_COMPANIES", None)
    on = bs.with_live_status(page)   # raises if a sentence it rewords has gone
    for old, new in bs.LIVE_STATUS_REWORDS:
        assert new in on
    assert "only United Utilities publishes" not in on and "learned from all nine English water companies" in on


def test_coverage_counts_live_overflows_of_the_switched_companies_whose_status_is_usable(monkeypatch):
    monkeypatch.setattr(config, "LIVE_STATUS", True)
    monkeypatch.setattr(config, "LIVE_STATUS_COMPANIES", None)
    now = pd.Timestamp("2026-12-20 09:00", tz="Europe/London")
    table = pd.DataFrame({"spill_days_7d": 0.0, "spill_hours_24h": 0.0, "last_reading": now.tz_convert("UTC"),
                          "window_gap_h": [2.0, 12.0, 2.0, 2.0]}, index=pd.Index(list("ABCD"), name="site_id"))
    monkeypatch.setattr(ls, "_status_for", lambda day: table)
    ov = pd.DataFrame({"site_id": list("ABCD"), "company": ["Wessex Water"] * 3 + ["Scottish Water"],
                       "status": 0, "data_state": ["live", "live", "stale", "live"]})
    assert ls.coverage(ov, now) == {"live": 2, "known": 1,   # B had a 12 h gap; C is not live; D is not switched
                                    "companies": {"Wessex Water": {"total": 3, "known": 1, "feed_age_h": None}}}


def test_the_spill_figures_not_known_line_is_reworded_only_while_the_switch_is_on(monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_site_figures", config.ROOT / "scripts" / "build_site.py")
    bs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bs)
    line = lambda: next(f for f in bs.figures_doc()["figures"] if f["id"] == "spill-risk")["not_known"]
    monkeypatch.setattr(config, "LIVE_STATUS", False)
    assert bs.FIGURES_LIVE_STATUS_REWORD[0] in line()   # fails if the catalogue's sentence changes
    monkeypatch.setattr(config, "LIVE_STATUS", True)
    monkeypatch.setattr(config, "LIVE_STATUS_COMPANIES", None)
    assert bs.FIGURES_LIVE_STATUS_REWORD[1] in line()
