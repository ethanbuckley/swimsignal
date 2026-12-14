"""The ensemble headline switch (D4, docs/ENSEMBLE-RAIN-TEST-2026-11.md, "The read that decides"): at
config.ENSEMBLE_HEADLINE_LEADS each overflow's calibrated chance is the members' mean where the build has three
finite members, the single forecast elsewhere; the spot risk is built from that; the log keeps the single forecast
(p_cal_single) beside the published p_cal; the version stamp says so; and () rolls it back."""

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

from dipcast import config
from dipcast.model import forecast as fc
from dipcast.model.transport import combine_daily

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ensemble_rain_check import check, load_rows  # noqa: E402


# ------------------------------------------------------------------ the switch itself
def _members(p):
    return {"p": np.asarray(p, dtype=float), "members": len(p)}


def test_the_mean_replaces_p_at_leads_2_to_4_only():
    # Seven days from lead -2 (two days of history) to lead 4; two overflows.
    p = np.full((2, 7), 0.1)
    avail = np.ones((2, 7), dtype=bool)
    mem = _members([np.full((2, 7), 0.2), np.full((2, 7), 0.3), np.full((2, 7), 0.7)])
    head, av, sw = fc.ensemble_headline(p, avail, mem, first_lead=-2, leads=(2, 3, 4))
    assert sw[:, 4:].all() and not sw[:, :4].any()          # columns 4, 5, 6 are leads 2, 3, 4
    assert head[:, 4:] == pytest.approx(np.full((2, 3), 0.4))
    assert head[:, :4] == pytest.approx(np.full((2, 4), 0.1))
    assert av.all()
    assert p[0, 6] == 0.1                                    # the single forecast is not changed in place


def test_a_row_without_three_finite_members_keeps_p():
    p = np.full((2, 5), 0.1)
    m = [np.full((2, 5), 0.5) for _ in range(3)]
    m[1][0, 3] = np.nan                                      # overflow 0, lead 3: one member has no rain
    head, _, sw = fc.ensemble_headline(p, np.ones((2, 5), dtype=bool), _members(m), first_lead=0, leads=(2, 3, 4))
    assert head[0, 3] == 0.1 and not sw[0, 3]
    assert head[1, 3] == 0.5 and head[0, 2] == 0.5 and head[0, 4] == 0.5


def test_no_members_two_members_or_no_leads_keep_the_single_forecast():
    p, avail = np.full((1, 5), 0.1), np.ones((1, 5), dtype=bool)
    for mem, leads in ((None, (2, 3, 4)), (_members([np.full((1, 5), 0.9)] * 2), (2, 3, 4)),
                       (_members([np.full((1, 5), 0.9)] * 3), ())):
        head, _, sw = fc.ensemble_headline(p, avail, mem, first_lead=0, leads=leads)
        assert (head == p).all() and not sw.any()


def test_a_switched_cell_has_rain_where_the_single_forecast_had_none():
    p = np.array([[0.1, 0.1, np.nan]])
    avail = np.array([[True, True, False]])
    head, av, sw = fc.ensemble_headline(p, avail, _members([np.full((1, 3), 0.3)] * 3), first_lead=0, leads=(2,))
    assert head[0, 2] == pytest.approx(0.3) and av[0, 2] and sw[0, 2]


def test_the_stamp_names_the_leads():
    assert fc.head_stamp((2, 3, 4)) == ";head=ens-mean-2-4"
    assert fc.head_stamp((4,)) == ";head=ens-mean-4"
    assert fc.head_stamp((2, 4)) == ";head=ens-mean-2+4"
    assert fc.head_stamp(()) == ""
    assert config.ENSEMBLE_HEADLINE_LEADS == (2, 3, 4) and fc.head_stamp() == ";head=ens-mean-2-4"


# ------------------------------------------------------------------ forecast_point end to end
@pytest.fixture
def point(tmp_path, monkeypatch):
    """forecast_point on two overflows with a fixed stand-in model (0.2 each), and members fixed at 0.5, 0.6 and 0.7
    for every overflow and day. Returns run(ensemble) -> the result; the log is in tmp_path."""
    from dipcast.model.transport import PinLocation
    monkeypatch.setattr(config, "STATE", tmp_path)
    monkeypatch.setattr(config, "DUCKDB_PATH", tmp_path / "t.duckdb")
    now = pd.Timestamp.now(tz="UTC")
    ov = pd.DataFrame({
        "site_id": ["A1", "B2"], "company": "Yorkshire Water", "site_name": ["Weir CSO", "Burley CSO"],
        "receiving_watercourse": "River Wharfe", "lat": [53.93, 53.91], "lon": [-1.82, -1.75],
        "status": [0, 0], "has_live": True, "latest_event_start": pd.NaT, "latest_event_end": pd.NaT,
        "lta_spills": [200.0, 120.0], "spill_hours": 100.0, "edm_operational_pct": 95.0, "snap_confidence": "high",
        "distance_m": [6000.0, 9000.0], "lake_distance_m": 0.0, "travel_h": [3.3, 5.0], "weight": [0.8, 0.6]})

    def rain(cells, ensemble=False):
        t = pd.date_range(now.floor("D") - pd.Timedelta(days=40), periods=24 * 50, freq="h")
        return pd.concat([pd.DataFrame({"cell_lat": a, "cell_lon": b, "time": t, "precip_mm": 0.4}) for a, b in cells],
                         ignore_index=True)

    class Model:
        trained_on = "test"

        def predict(self, sd):
            return np.full(len(sd), 0.2)

    def members(ov_, days, model, rain_, hist, weights, travel):
        p = np.stack([np.full((len(ov_), len(days)), v) for v in (0.5, 0.6, 0.7)])
        return {"p": p, "rain": np.full(p.shape, 3.0), "risk": np.stack([combine_daily(m, weights, travel) for m in p]),
                "members": 3, "issued_at": now - pd.Timedelta(hours=2)}

    monkeypatch.setattr(fc, "_net", lambda: None)
    monkeypatch.setattr(fc, "_overflows", lambda: ov)
    monkeypatch.setattr(fc, "_model", lambda: Model())
    monkeypatch.setattr(fc, "_lead_calibration", dict)
    monkeypatch.setattr(fc, "locate_pin", lambda *a, **k: PinLocation(mode="river", x=0.0, y=0.0, snap=None,
                                                                       watercourse="River Wharfe"))
    monkeypatch.setattr(fc, "upstream_overflows", lambda *a, **k: ov.copy())
    monkeypatch.setattr(fc, "fetch_forecast", rain)
    monkeypatch.setattr(fc, "ensemble_members", members)
    monkeypatch.setattr(fc.ecoli, "load", lambda: None)

    def run(ensemble=True):
        return fc.forecast_point(53.92, -1.70, days_ahead=4, gauge=False, log_to_store=True, ensemble=ensemble)
    return run


def _log(tmp_path):
    con = duckdb.connect(str(tmp_path / "t.duckdb"))
    try:
        return con.execute("SELECT version, site_id, lead, p_cal, p_cal_single, rain_available FROM forecast_overflows "
                           "ORDER BY issued_at, site_id, lead").df()
    finally:
        con.close()


def test_days_3_to_5_take_the_members_mean_and_the_log_keeps_both(point, tmp_path):
    single = point(ensemble=False)
    head = point(ensemble=True)
    rs, rh = [d["risk"] for d in single["days"]], [d["risk"] for d in head["days"]]
    assert rh[:2] == rs[:2]                                  # days 1 and 2 (leads 0 and 1): unchanged
    assert all(h > s for h, s in zip(rh[2:], rs[2:], strict=True))   # days 3 to 5: from the mean, 0.6 against 0.2
    assert [c["p_spill_days"][2:] for c in head["contributors"]] == [[0.6] * 3] * 2
    assert head["assumptions"]["version"].endswith(";head=ens-mean-2-4")
    assert head["assumptions"]["rain_ensemble"]["headline_leads"] == [2, 3, 4]
    assert "head=" not in single["assumptions"]["version"]
    # The band is still the members' own spot risks.
    assert head["days"][4]["band"]["high"] > head["days"][4]["band"]["low"]
    log = _log(tmp_path)
    old, new = log[~log["version"].str.contains("head=")], log[log["version"].str.contains("head=")]
    assert old["p_cal_single"].tolist() == pytest.approx(old["p_cal"].tolist())   # no members: the same, logged
    sw = new[new["lead"].isin([2, 3, 4])]
    assert sw["p_cal"].tolist() == pytest.approx([0.6] * len(sw))                 # what the page publishes
    assert sw["p_cal_single"].tolist() == pytest.approx([0.2] * len(sw))          # the single forecast, recoverable
    rest = new[~new["lead"].isin([2, 3, 4])]
    assert rest["p_cal"].tolist() == pytest.approx(rest["p_cal_single"].tolist())
    assert new["rain_available"].all()


def test_an_empty_setting_rolls_the_headline_back(point, tmp_path, monkeypatch):
    single = point(ensemble=False)
    monkeypatch.setattr(config, "ENSEMBLE_HEADLINE_LEADS", ())
    off = point(ensemble=True)
    assert [d["risk"] for d in off["days"]] == [d["risk"] for d in single["days"]]
    assert "head=" not in off["assumptions"]["version"]
    assert "headline_leads" not in off["assumptions"]["rain_ensemble"]
    assert "band" in off["days"][4]                           # the band stays
    log = _log(tmp_path)
    assert log["p_cal"].tolist() == pytest.approx(log["p_cal_single"].tolist())


def test_the_spot_risk_comes_from_the_switched_p_not_the_members_risks(point):
    head = point(ensemble=True)
    w, t = np.array([0.8, 0.6]), np.array([3.3, 5.0])
    # Day 5 alone: the switched p is 0.6 on days 3 to 5 and on the travel-time days before; combine_daily of it.
    hist = head["upstream_summary"]["history_days"]
    p = np.full((2, hist + 5), 0.2)
    p[:, hist + 2:] = 0.6
    want = combine_daily(p, w, t)[hist + 4]
    assert head["days"][4]["risk"] == pytest.approx(round(float(want), 3))
    # Not the mean of the three members' spot risks (they coincide only for a linear rule).
    members = [combine_daily(np.full((2, hist + 5), v), w, t)[hist + 4] for v in (0.5, 0.6, 0.7)]
    assert head["days"][4]["risk"] != pytest.approx(round(float(np.mean(members)), 3), abs=1e-4)


# ------------------------------------------------------------------ the log
def test_an_old_table_takes_p_cal_single_and_it_is_null_without_it(tmp_path, monkeypatch):
    from dipcast import forecast_log as fl
    monkeypatch.setattr(config, "STATE", tmp_path)
    monkeypatch.setattr(config, "DUCKDB_PATH", tmp_path / "t.duckdb")
    con = duckdb.connect(str(tmp_path / "t.duckdb"))
    con.execute("""CREATE TABLE forecast_overflows (issued_at TIMESTAMPTZ, issue_day DATE, lat DOUBLE, lon DOUBLE,
        site_id VARCHAR, has_live BOOLEAN, target_day DATE, lead INTEGER, p_raw DOUBLE, p_cal DOUBLE, weight DOUBLE)""")
    con.close()
    issued = pd.Timestamp("2026-12-08 07:00", tz="Europe/London")
    days = pd.date_range("2026-12-08", periods=2, freq="D", tz="Europe/London")
    ov = pd.DataFrame({"site_id": ["A"], "has_live": [True], "weight": [0.5], "travel_h": [3.0]})
    p = np.full((1, 2), 0.3)
    fl.log_forecast(issued, 54.0, -2.0, "river", "R", 0.0, days, np.array([0.1, 0.1]), ov, p, p,
                    p_cal_single=np.array([[0.2, np.nan]]))
    fl.log_forecast(issued, 54.1, -2.0, "river", "R", 0.0, days, np.array([0.1, 0.1]), ov, p, p)
    con = duckdb.connect(str(tmp_path / "t.duckdb"))
    got = con.execute("SELECT lat, lead, p_cal_single FROM forecast_overflows ORDER BY lat, lead").fetchall()
    con.close()
    assert got[0] == (54.0, 0, pytest.approx(0.2)) and got[1][2] is None
    assert got[2][2] is None and got[3][2] is None


# ------------------------------------------------------------------ the monitoring read
def test_the_check_compares_the_members_with_the_single_forecast_after_the_switch(tmp_path):
    db = tmp_path / "log.duckdb"
    con = duckdb.connect(str(db))
    con.execute("""CREATE TABLE forecast_overflows (issued_at TIMESTAMPTZ, issue_day DATE, lat DOUBLE, lon DOUBLE,
        site_id VARCHAR, has_live BOOLEAN, target_day DATE, lead INTEGER, p_raw DOUBLE, p_cal DOUBLE, weight DOUBLE,
        rain_available BOOLEAN, version VARCHAR, rain_mm DOUBLE, travel_h DOUBLE, p_cal_members FLOAT[], rain_members FLOAT[],
        p_cal_single DOUBLE)""")
    ins = ("INSERT INTO forecast_overflows VALUES ('2026-12-08 06:00:00+00', '2026-12-08', 54.0, -2.0, ?, TRUE, "
           "'2026-12-11', 3, 0.2, ?, 1.0, TRUE, ?, 4.0, 1.0, [0.3, 0.4, 0.5], [1.0, 2.0, 3.0], ?)")
    con.execute(ins, ["S1", 0.4, "spill=a;head=ens-mean-2-4", 0.2])     # switched: p_cal is the mean
    con.execute(ins, ["S2", 0.2, "spill=a", None])                      # before the switch: p_cal is the single
    con.execute(ins, ["S3", 0.4, "spill=a;head=ens-mean-2-4", None])    # switched, the single had no rain
    con.close()
    scored = pd.DataFrame({"overflow_id": ["S1", "S2", "S3"], "company": "Anglian Water", "day": "2026-12-11", "lead": 3,
                           "issued_at": "2026-12-08T06:00+00:00", "forecast_raw": 0.2,
                           "forecast_calibrated": [0.4, 0.2, 0.4], "climatology": 0.05, "observed": [1, 0, 1]})
    rows = load_rows(str(db), scored, "2026-12-08", "2026-12-31").set_index("overflow_id")
    assert rows["head"].tolist() == [True, False, True]
    assert rows.loc["S1", "p_single"] == pytest.approx(0.2) and np.isnan(rows.loc["S3", "p_single"])


def test_after_the_switch_the_check_reads_the_same_two_forecasts_as_before():
    # Rows as the decided read saw them (headline = single forecast), and the same rows as a switched build logs
    # them (headline = members' mean, the single forecast in p_single): the questions come out the same.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from test_ensemble_rain_check import units_where
    rows = units_where(lambda rng, err, n, p: 0.0)
    y = rows["observed"].to_numpy()
    rows = rows.assign(m1=np.where(y == 1, 0.5, 0.0), m2=np.where(y == 1, 0.5, 0.0))
    before = check(rows, n_boot=100)
    mean = rows[["m0", "m1", "m2"]].mean(axis=1)
    after = check(rows.assign(head=True, p_single=rows["forecast_calibrated"], forecast_calibrated=mean, p_db=mean),
                  n_boot=100)
    assert after["sane"] and after["rows_switched"] == len(rows)
    assert after["question2"] == before["question2"]
    assert after["headline"] == before["headline"] == "switches to the members' mean at leads 2 to 4"


def test_a_log_from_before_the_switch_reads_as_before(tmp_path):
    db = tmp_path / "log.duckdb"
    con = duckdb.connect(str(db))
    con.execute("""CREATE TABLE forecast_overflows (issued_at TIMESTAMPTZ, issue_day DATE, lat DOUBLE, lon DOUBLE,
        site_id VARCHAR, has_live BOOLEAN, target_day DATE, lead INTEGER, p_raw DOUBLE, p_cal DOUBLE, weight DOUBLE,
        rain_available BOOLEAN, version VARCHAR, rain_mm DOUBLE, travel_h DOUBLE, p_cal_members FLOAT[], rain_members FLOAT[])""")
    con.execute("INSERT INTO forecast_overflows VALUES ('2026-10-25 06:10:00+00', '2026-10-25', 54.0, -2.0, 'UU1', TRUE, "
                "'2026-10-28', 3, 0.2, 0.2, 1.0, TRUE, 'v', 4.0, 1.0, [0.1, 0.2, 0.3], [3.0, 4.0, 5.0])")
    con.close()
    scored = pd.DataFrame({"overflow_id": ["UU1"], "company": "United Utilities", "day": "2026-10-28", "lead": 3,
                           "issued_at": "2026-10-25T07:10+01:00", "forecast_raw": 0.2, "forecast_calibrated": 0.2,
                           "climatology": 0.05, "observed": 1})
    got = load_rows(str(db), scored, "2026-10-25", "2026-11-21")
    assert not got["head"].iloc[0] and np.isnan(got["p_single"].iloc[0])


def test_the_live_status_shadow_and_switch_fall_back_to_the_members_mean(point, tmp_path, monkeypatch):
    # No status is known here (the state folder has no polls), so the live-status shadow is production everywhere, and
    # production at leads 2 to 4 is the members' mean the page shows. Before 14 Dec 2026 the shadow was computed
    # before the headline switch: it logged the single forecast there, and DIPCAST_LIVE_STATUS=1 would have published
    # it (docs/LIVE-FORECAST-2026-12.md).
    on = point(ensemble=True)
    log = _log(tmp_path)
    con = duckdb.connect(str(tmp_path / "t.duckdb"))
    try:
        st = con.execute("SELECT lead, p_cal, p_status, status_known FROM forecast_overflows ORDER BY site_id, lead").df()
    finally:
        con.close()
    assert not st["status_known"].fillna(False).any()
    assert st["p_status"].tolist() == pytest.approx(st["p_cal"].tolist())   # the fallback is what was published
    assert st.loc[st["lead"].isin([2, 3, 4]), "p_status"].tolist() == pytest.approx([0.6] * 6)
    assert log["p_cal_single"].tolist() == pytest.approx([0.2] * len(log))
    monkeypatch.setattr(config, "LIVE_STATUS", True)
    fc.model_version.cache_clear()
    try:
        switched = point(ensemble=True)
    finally:
        fc.model_version.cache_clear()
    assert [d["risk"] for d in switched["days"]] == [d["risk"] for d in on["days"]], "unknown status: the headline stays"
