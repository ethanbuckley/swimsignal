"""ALGAE-WEATHER's 2027 shadow log and scorer (scripts/lake_algae_weather_shadow.py, docs/LAKE-ALGAE-WEATHER-2027.md).
No network: Open-Meteo is a fake; the frozen models are the real ones."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "scripts" / "lake_algae_weather"))

import lake_algae_weather_shadow as sh  # noqa: E402
import model as md  # noqa: E402  (scripts/lake_algae_weather/model.py)

from dipcast import config  # noqa: E402
from dipcast.ingest import rainfall as rf  # noqa: E402

SPEC = json.loads(sh.FROZEN.read_text())
SITES = json.loads(sh.SITES.read_text())["sites"]
CELLS = sorted({sh.cell(s["lat"], s["lon"]) for s in SITES})
DOC = (REPO / "docs" / "LAKE-ALGAE-WEATHER-2027.md").read_text()


def hourly(start: str, days: int, t=15.0, ws=3.0, sw=200.0) -> dict:
    times = pd.date_range(start, periods=days * 24, freq="h", tz="UTC")
    n = len(times)
    return {"time": [x.strftime("%Y-%m-%dT%H:%M") for x in times], "temperature_2m": [t] * n,
            "wind_speed_10m": [ws] * n, "shortwave_radiation": [sw] * n}


def fake_fetch(day: date, **kw):
    start = (pd.Timestamp(day) - pd.Timedelta(days=sh.PAST_DAYS)).strftime("%Y-%m-%d")

    def f(cells):
        return {c: hourly(start, sh.PAST_DAYS + 1, **kw) for c in cells} | {"_calls": 12.0}
    return f


NO_CHECKS = (pd.DataFrame(columns=["wqa_point", "sample_time", "result"]), None)


# ------------------------------------------------------------------ frozen files
def test_frozen_files_are_the_ones_the_statement_names():
    for path, pin in ((sh.FROZEN, sh.FROZEN_SHA256), (sh.SITES, sh.SITES_SHA256)):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == pin
        assert pin in DOC
    assert sh.frozen() is not None
    assert len(SITES) == 18 and len(CELLS) == 12
    assert {s["wqa_point"] for s in SITES} == set(SPEC["own_rates"])
    assert SPEC["B"] == pytest.approx(0.0037113756606078894)


def test_a_changed_frozen_file_turns_the_log_off(tmp_path, monkeypatch):
    bad = tmp_path / "frozen.json"
    bad.write_text(json.dumps({**SPEC, "B": 0.0}))
    monkeypatch.setattr(sh, "FROZEN", bad)
    assert sh.frozen() is None
    out = sh.run_day(pd.Timestamp("2027-07-01 09:00", tz="Europe/London"), path=tmp_path / "db.duckdb")
    assert out["state"] == "off"
    assert not (tmp_path / "db.duckdb").exists()


def test_the_grid_and_the_records_window_match():
    assert sh.GRID_DEG == config.RAIN_GRID_DEG
    for s in SITES:
        assert sh.cell(s["lat"], s["lon"]) == tuple(float(v) for v in rf.grid_cell(s["lat"], s["lon"]))
    assert sh.WINDOW_DAYS == md.WINDOW_DAYS and sh.MIN_HOURS == md.MIN_HOURS
    assert sh.LEVELS == md.LEVELS and sh.LAST == md.LAST


# ------------------------------------------------------------------ the inputs and the models
def test_daily_follows_the_records_rules():
    h = hourly("2027-06-01", 3, t=10.0, ws=2.0, sw=100.0)
    h["temperature_2m"][30] = 25.0                       # 2 June 06:00 (index 24 + 6)
    d = sh.daily(h).set_index("day_utc")
    assert d.loc[date(2027, 6, 2), "tmax"] == 25.0
    assert d.loc[date(2027, 6, 1), "tmax"] == 10.0
    assert d.loc[date(2027, 6, 1), "wind"] == pytest.approx(2.0)
    # Sunshine counts the hours ending 01:00 to 24:00. The hours here run from 00:00 on 1 June to 23:00 on 3 June: the
    # first value is 31 May's last hour, and 3 June lacks the hour ending at 24:00, so it has no total.
    assert d.loc[date(2027, 6, 1), "sun"] == pytest.approx(100.0 * 24 * 3600 / 1e6)
    assert d.loc[date(2027, 6, 2), "sun"] == pytest.approx(100.0 * 24 * 3600 / 1e6)
    assert np.isnan(d.loc[date(2027, 6, 3), "sun"])
    h3 = hourly("2027-06-01", 2, sw=100.0)
    h3["shortwave_radiation"][24] = 1000.0               # stamped 00:00 on 2 June: the last hour of 1 June
    d3 = sh.daily(h3).set_index("day_utc")
    assert d3.loc[date(2027, 6, 1), "sun"] == pytest.approx((23 * 100.0 + 1000.0) * 3600 / 1e6)
    h2 = hourly("2027-06-01", 2)
    for i in range(24, 29):
        h2["temperature_2m"][i] = None                   # 5 hours missing on 2 June: 19 left
    d2 = sh.daily(h2).set_index("day_utc")
    assert np.isnan(d2.loc[date(2027, 6, 2), "tmax"]) and np.isfinite(d2.loc[date(2027, 6, 2), "wind"])


def test_window_is_the_seven_days_before_and_needs_all_of_them():
    d = sh.daily(hourly("2027-06-01", 12, t=12.0))
    w = sh.window(d, date(2027, 6, 10))
    assert w["tmax"] == pytest.approx(12.0) and w["wind"] == pytest.approx(3.0)
    assert w["sun"] == pytest.approx(200 * 0.0864)
    d.loc[d["day_utc"] == date(2027, 6, 3), "tmax"] = np.nan   # the 7th day back
    assert sh.window(d, date(2027, 6, 10))["tmax"] is None
    assert sh.window(d, date(2027, 6, 11))["tmax"] is not None   # 3 June is outside 4 to 10 June
    d.loc[d["day_utc"] == date(2027, 6, 10), "wind"] = np.nan   # the issue day itself is not used
    assert sh.window(d, date(2027, 6, 10))["wind"] is not None


def test_chance_is_the_frozen_models_prediction():
    rng = np.random.default_rng(1)
    pts = sorted(SPEC["own_rates"])
    df = pd.DataFrame({"wqa_point": rng.choice(pts, 40), "month": rng.choice(md.MONTHS, 40),
                       "last": rng.choice(md.LAST, 40), "tmax": rng.normal(18, 4, 40), "wind": rng.normal(3, 1, 40),
                       "sun": rng.normal(16, 4, 40)})
    for arm in sh.ARMS:
        want = md.predict(SPEC["models"][arm], df, SPEC["own_rates"], SPEC["pooled_rate"])
        got = [sh.chance(SPEC["models"][arm], r.month, SPEC["own_rates"][r.wqa_point], r.last,
                         {"tmax": r.tmax, "wind": r.wind, "sun": r.sun}) for r in df.itertuples()]
        assert np.allclose(got, want)
    assert sh.chance(SPEC["models"]["W"], 7, 0.3, "0", {"tmax": None, "wind": 3.0, "sun": 15.0}) is None
    assert sh.chance(SPEC["models"]["R2"], 7, 0.3, "0", {"tmax": None, "wind": None, "sun": None}) is not None


def test_last_check_is_this_seasons_latest_before_the_issue():
    t = pd.Timestamp
    c = pd.DataFrame({"wqa_point": ["A", "A", "A", "A", "B"],
                      "sample_time": [t("2026-09-20 11:00", tz="Europe/London"), t("2027-05-10 11:00", tz="Europe/London"),
                                      t("2027-06-01 12:00", tz="Europe/London"), t("2027-06-02 07:30", tz="Europe/London"),
                                      t("2027-06-01 12:00", tz="Europe/London")],
                      "result": ["Sufficient to be objectionable >6 items", "Trace present - 1 or 2 items",
                                 "Some at intervals - 3 to 6 items", "No material present", "Not recorded"]})
    at = t("2027-06-02 06:10", tz="Europe/London").tz_convert("UTC")
    assert sh.last_check(c, "A", at) == ("2", t("2027-06-01 12:00", tz="Europe/London").tz_convert("UTC"))
    assert sh.last_check(c, "A", t("2027-05-02 06:00", tz="UTC"))[0] == "none"   # last September is another season
    assert sh.last_check(c, "B", at)[0] == "none"                                # unknown wording is not a level
    assert sh.last_check(c.iloc[:0], "A", at) == ("none", None)


# ------------------------------------------------------------------ the day's step
def test_season_and_hour(tmp_path):
    db = tmp_path / "db.duckdb"
    assert sh.run_day(pd.Timestamp("2027-04-30 09:00", tz="Europe/London"), path=db)["state"] == "out of season"
    assert sh.run_day(pd.Timestamp("2027-10-01 09:00", tz="Europe/London"), path=db)["state"] == "out of season"
    assert sh.run_day(pd.Timestamp("2027-06-01 05:59", tz="Europe/London"), path=db)["state"] == "before 06:00"


def test_a_day_writes_eighteen_rows_once(tmp_path):
    import duckdb
    db = tmp_path / "db.duckdb"
    now = pd.Timestamp("2027-07-14 06:05", tz="Europe/London")
    checks = (pd.DataFrame({"wqa_point": ["TH-PGWB0004"], "sample_time": [pd.Timestamp("2027-07-12 11:00", tz="Europe/London")],
                            "result": ["Some at intervals - 3 to 6 items"]}), pd.Timestamp("2027-07-14 04:00", tz="UTC"))
    out = sh.run_day(now, path=db, fetch=fake_fetch(now.date(), t=22.0), checks=checks, version="t",
                     clock=lambda: now.tz_convert("UTC"))
    assert out["state"] == "ok" and out["rows"] == 18 and out["rows_with_weather"] == 18
    assert sh.run_day(now + pd.Timedelta(hours=1), path=db, fetch=fake_fetch(now.date()), checks=checks)["state"] == \
        "done today"
    con = duckdb.connect(str(db), read_only=True)
    try:
        lg = sh.read_table(con, sh.LOG)
        dy = sh.read_table(con, sh.DAYS)
    finally:
        con.close()
    assert len(lg) == 18 and len(dy) == 1 and dy["status"].iloc[0] == "ok"
    assert (lg["issue_day"].astype(str) == "2027-07-14").all() and (lg["month"] == 7).all()
    assert (lg["tmax"] == 22.0).all() and lg[["p_r1", "p_r2", "p_w1", "p_w"]].notna().all().all()
    r = lg.set_index("wqa_point").loc["TH-PGWB0004"]
    assert r["last"] == "2" and (lg.set_index("wqa_point").drop("TH-PGWB0004")["last"] == "none").all()
    want = sh.chance(SPEC["models"]["W"], 7, SPEC["own_rates"]["TH-PGWB0004"], "2",
                     {"tmax": 22.0, "wind": 3.0, "sun": 200 * 0.0864})
    assert r["p_w"] == pytest.approx(want)
    assert (lg["frozen_sha"] == sh.FROZEN_SHA256).all() and (lg["om_model"] == "best_match").all()
    assert (lg["issued_at"] > pd.Timestamp("2027-07-14 05:00", tz="UTC")).all()


def test_a_failed_request_is_tried_three_times_and_a_held_one_writes_nothing(tmp_path):
    import duckdb
    db = tmp_path / "db.duckdb"
    now = pd.Timestamp("2027-06-01 06:30", tz="Europe/London")

    def broken(cells):
        raise RuntimeError("timeout")

    def held(cells):
        raise sh.HeldError("not spare")

    assert sh.run_day(now, path=db, fetch=held, checks=NO_CHECKS)["state"] == "held"
    for k in range(3):
        out = sh.run_day(now + timedelta(minutes=30 * k), path=db, fetch=broken, checks=NO_CHECKS)
        assert out["state"] == "weather failed" and out["rows"] == 0
    assert sh.run_day(now + timedelta(hours=3), path=db, fetch=fake_fetch(now.date()), checks=NO_CHECKS)["state"] == \
        "done today"
    con = duckdb.connect(str(db), read_only=True)
    try:
        assert con.execute(f"SELECT count(*) FROM {sh.LOG}").fetchone()[0] == 0
        assert con.execute(f"SELECT count(*) FROM {sh.DAYS}").fetchone()[0] == 3
    finally:
        con.close()


def test_fetch_books_twelve_calls_and_waits_for_spare_ones(monkeypatch):
    seen = {}

    def req(url, params, **kw):
        seen.update(params)
        return [{"hourly": hourly("2027-06-01", 9)} for _ in params["latitude"].split(",")]
    booked = []
    monkeypatch.setattr(rf, "spare_for", lambda w, now=None: True)
    monkeypatch.setattr(rf, "spend", lambda w, what, now=None: booked.append((w, what)))
    got = sh.fetch_weather(CELLS, request=req)
    assert booked == [(12.0, "algae_weather_shadow")] and got["_calls"] == 12.0
    assert seen["hourly"] == sh.HOURLY and seen["wind_speed_unit"] == "ms" and seen["timezone"] == "UTC"
    assert seen["past_days"] == 8 and "models" not in seen
    monkeypatch.setattr(rf, "spare_for", lambda w, now=None: False)
    with pytest.raises(sh.HeldError):
        sh.fetch_weather(CELLS, request=req)


def test_the_switch_is_off_unless_set(monkeypatch):
    monkeypatch.setattr(config, "ALGAE_WEATHER_SHADOW", False)
    assert sh.log_day(pd.Timestamp("2027-06-01 07:00", tz="Europe/London")) == {"on": False}
    src = (REPO / "scripts" / "build_site.py").read_text()
    assert 'health["algae_weather_shadow"] = lake_algae_weather_shadow.log_day(' in src
    assert "DIPCAST_ALGAE_WEATHER_SHADOW: ${{ vars.DIPCAST_ALGAE_WEATHER_SHADOW }}" in DOC


# ------------------------------------------------------------------ the read
def _season(rng, gain: bool):
    """A fake season: shadow rows each UK day at the 18 points, and checks at 11:00 on a third of them."""
    days = pd.date_range("2027-05-01", "2027-09-30", freq="D")
    rows, checks = [], []
    for d in days:
        for s in SITES:
            y = rng.random() < 0.27
            base = 0.27
            pw = min(max(base + (0.25 if y else -0.09) * (1 if gain else 0) + rng.normal(0, 0.02), 0.01), 0.99)
            rows.append({"issued_at": pd.Timestamp(d, tz="Europe/London").tz_convert("UTC") + pd.Timedelta(hours=5),
                         "issue_day": d.date(), "wqa_point": s["wqa_point"], "water_body": s["water_body"],
                         "p_r1": base, "p_r2": base, "p_w1": pw, "p_w": pw})
            if rng.random() < 0.33:
                checks.append({"wqa_point": s["wqa_point"],
                               "sample_time": pd.Timestamp(d, tz="Europe/London") + pd.Timedelta(hours=11),
                               "result": "Trace present - 1 or 2 items" if y else "No material present"})
    return pd.DataFrame(checks), pd.DataFrame(rows)


def test_judge_passes_a_weather_model_that_helps_and_not_one_that_does_not():
    rng = np.random.default_rng(7)
    c, s = _season(rng, gain=True)
    out = sh.judge(c, s)
    assert out["rows"] >= sh.GATE_ROWS and out["verdict"] == "passes", out
    c2, s2 = _season(np.random.default_rng(8), gain=False)
    out2 = sh.judge(c2, s2)
    assert out2["verdict"] == "fails as stated" and not out2["conditions"]["C1"]


def test_judge_leaves_out_late_missing_and_unknown_rows_and_says_too_few():
    t = pd.Timestamp
    s = pd.DataFrame([{"issued_at": t("2027-06-01 10:00", tz="UTC"), "issue_day": date(2027, 6, 1), "wqa_point": "A",
                       "water_body": "x", "p_r1": .2, "p_r2": .2, "p_w1": .3, "p_w": .3},
                      {"issued_at": t("2027-06-02 05:00", tz="UTC"), "issue_day": date(2027, 6, 2), "wqa_point": "A",
                       "water_body": "x", "p_r1": .2, "p_r2": .2, "p_w1": None, "p_w": None},
                      {"issued_at": t("2027-06-03 05:00", tz="UTC"), "issue_day": date(2027, 6, 3), "wqa_point": "A",
                       "water_body": "x", "p_r1": .2, "p_r2": .2, "p_w1": .3, "p_w": .3}])
    c = pd.DataFrame({"wqa_point": ["A"] * 5,
                      "sample_time": [t("2027-06-01 10:30", tz="Europe/London"),   # 09:30 UTC: before the 10:00 issue
                                      t("2027-06-02 11:00", tz="Europe/London"), t("2027-06-03 11:00", tz="Europe/London"),
                                      t("2027-06-04 11:00", tz="Europe/London"), t("2027-06-03 12:00", tz="Europe/London")],
                      "result": ["No material present"] * 4 + ["Not recorded"]})
    m, left = sh.judged_rows(c, s)
    assert left == {"checks": 4, "no_row_that_day": 1, "issued_after_sample": 1, "no_weather": 1}
    assert len(m) == 1 and m["issue_day"].iloc[0] == date(2027, 6, 3)
    assert sh.judge(c, s, b=0.0037)["verdict"] == "too few to judge"


def test_outlook_shows_only_the_logged_chance_and_only_in_season(tmp_path, monkeypatch):
    """docs/LAKE-ALGAE-OUTLOOK-2026-12.md: the page's number is the log's W chance for today; other days show none."""
    from dipcast.forecast_log import append_rows
    db = tmp_path / "s.duckdb"
    lock, con = sh._db(db)
    with lock:
        sh.ensure_tables(con)
        bw = sh.frozen()[1][0]["bw_id"]
        row = {c: None for c in sh.columns(sh.LOG)} | {"issued_at": pd.Timestamp("2027-07-01T06:10Z"),
               "issue_day": pd.Timestamp("2027-07-01").date(), "bw_id": bw, "p_w": 0.3456}
        append_rows(con, sh.LOG, sh.columns(sh.LOG), [tuple(row.values())])
        con.close()
    got = sh.today_chances(pd.Timestamp("2027-07-01T12:00Z"), db)
    assert len(got) == 18 and got[bw] == {"date": "2027-07-01", "chance": 0.346}
    assert sh.today_chances(pd.Timestamp("2027-07-02T12:00Z"), db)[bw] == {}
    assert sh.today_chances(pd.Timestamp("2027-12-01T12:00Z"), db)[bw] == {}
    spot = [{"id": "bw-" + bw}]
    monkeypatch.setattr(config, "ALGAE_OUTLOOK", False)
    assert sh.attach_outlook(spot, pd.Timestamp("2027-07-01T12:00Z"), db) == 0 and "algae_outlook" not in spot[0]
    monkeypatch.setattr(config, "ALGAE_OUTLOOK", True)
    assert sh.attach_outlook(spot, pd.Timestamp("2027-07-01T12:00Z"), db) == 1
    assert spot[0]["algae_outlook"]["chance"] == 0.346
