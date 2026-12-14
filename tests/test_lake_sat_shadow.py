"""LAKE-SAT-FRESH's shadow log and scorer (scripts/lake_sat_shadow.py, docs/LAKE-SAT-FRESH-2027.md). No network: the
Landsat reader, its network and Open-Meteo are fakes; the live lake model is the real one."""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

import lake_sat_shadow as ls  # noqa: E402

from dipcast import config  # noqa: E402
from dipcast.model import water_temp as wt  # noqa: E402

CAND = json.loads(ls.CANDIDATE.read_text())
LAKES = json.loads(ls.LAKES.read_text())["lakes"]
SMALL = next(x for x in LAKES if x["area_km2"] < 1)
LARGE = next(x for x in LAKES if x["area_km2"] >= 1)
MODEL = wt.load()


# ------------------------------------------------------------------ frozen files
def test_frozen_files_are_the_ones_the_statement_names():
    doc = (REPO / "docs" / "LAKE-SAT-FRESH-2027.md").read_text()
    for path, pin in ((ls.CANDIDATE, ls.CANDIDATE_SHA256), (ls.LAKES, ls.LAKES_SHA256)):
        assert hashlib.sha256(path.read_bytes()).hexdigest() == pin
        assert pin in doc
    assert ls.frozen() is not None
    assert (CAND["max_age_days"], CAND["tau_days"], CAND["w"], CAND["c"]) == (5, 10.0, 0.3, 0.3738)
    assert len(LAKES) == 150 and sum(x["linked"] for x in LAKES) == 14


def test_a_changed_frozen_file_turns_the_log_off(tmp_path, monkeypatch):
    bad = tmp_path / "candidate.v1.json"
    bad.write_text(json.dumps({**CAND, "w": 0.4}))
    monkeypatch.setattr(ls, "CANDIDATE", bad)
    assert ls.frozen() is None
    assert ls.run_day(pd.Timestamp("2027-07-01 09:00", tz="Europe/London"), path=tmp_path / "db.duckdb")["state"] == "off"
    assert not (tmp_path / "db.duckdb").exists()


# ------------------------------------------------------------------ the rule
def test_candidate_is_the_frozen_rule():
    for age in range(6):
        want = 15.0 + math.exp(-age / 10.0) * (0.3 * (17.0 - 14.0) + 0.3738)
        assert ls.candidate(15.0, 14.0, 17.0, age, CAND) == pytest.approx(want)
    assert ls.candidate(15.0, 14.0, 17.0, 6, CAND) == 15.0
    assert ls.candidate(15.0, 14.0, 17.0, -1, CAND) == 15.0
    assert ls.candidate(15.0, None, 17.0, 2, CAND) == 15.0
    assert ls.candidate(15.0, 14.0, float("nan"), 2, CAND) == 15.0


def test_shown_is_half_up_and_never_below_zero():
    assert list(ls.shown([12.5, 13.5, 12.49, -0.7, 0.5])) == [13.0, 14.0, 12.0, 0.0, 1.0]


def hourly_air(last_day: str, days: int = 44, base: float = 14.0, lat: float = 54.5, lon: float = -3.0) -> pd.DataFrame:
    t = pd.date_range(pd.Timestamp(last_day, tz="UTC") - pd.Timedelta(days=days), periods=(days + 2) * 24, freq="h")
    air = base + 3 * np.sin(np.arange(len(t)) * 2 * np.pi / 24) + np.arange(len(t)) / 400
    return pd.DataFrame({"cell_lat": lat, "cell_lon": lon, "time": t, "precip_mm": 0.0, "air_c": air, "elevation_m": 120.0})


@pytest.mark.parametrize("lake", [SMALL, LARGE], ids=["model route", "curve route"])
def test_live_raw_is_estimate_any_before_rounding(lake):
    h = hourly_air("2027-07-10")
    for day in ("2027-07-10", "2027-07-05", "2027-07-01"):
        raw = ls.live_raw(MODEL, h, day, lake["area_km2"], 120.0)
        est = wt.estimate_any(MODEL, h, pd.Timestamp(day), "lake", elevation=120.0, lake_area_km2=lake["area_km2"])
        assert raw is not None and est is not None
        assert int(round(max(0.0, raw[0]))) == est["temp_c"]
        assert raw[1] == est["route"]
    assert ls.live_raw(MODEL, h, "2027-04-28", SMALL["area_km2"], 120.0) is None   # outside May to September
    assert ls.live_raw(MODEL, h.iloc[:200], "2027-07-10", SMALL["area_km2"], 120.0) is None   # not 30 days of air


def reads_frame(rows):
    return pd.DataFrame(rows, columns=list(ls.columns(ls.READS)))


def test_fresh_takes_the_newest_reading_read_before_the_issue():
    t = pd.Timestamp("2027-07-10 06:30", tz="UTC")
    early = t - pd.Timedelta(days=1)
    rd = reads_frame([
        ("A", "w1", "2027-07-05", 15.0, 40, 50, None, early),     # 5 days old: in
        ("B", "w1", "2027-07-07", 16.0, 30, 50, None, early),     # newer: wins
        ("C", "w2", "2027-07-04", 15.0, 40, 50, None, early),     # 6 days old: out
        ("D", "w3", "2027-07-09", 15.0, 40, 50, None, t + pd.Timedelta(minutes=1)),   # read after the issue: out
        ("E", "w4", "2027-07-08", None, 3, 50, "cloud", early),   # no reading: out
        ("F", "w5", "2027-07-08", 14.0, 20, 50, None, early),
        ("G", "w5", "2027-07-08", 14.5, 60, 50, None, early),     # same day, more pixels: wins
    ])
    fr = ls.fresh(rd, "2027-07-10", t, 5).set_index("wb_id")
    assert sorted(fr.index) == ["w1", "w5"]
    assert fr.loc["w1", "scene"] == "B" and fr.loc["w5", "scene"] == "G"
    may = reads_frame([("A", "w1", "2027-04-30", 15.0, 40, 50, None, early)])
    assert ls.fresh(may, "2027-05-02", t, 5).empty   # before 1 May, as the candidate was fitted


# ------------------------------------------------------------------ the day's step, with fakes
class FakeNet:
    def __init__(self):
        self.requests, self.bytes = 0, 0

    def summary(self):
        return {"requests": self.requests, "bytes": self.bytes}


class FakeSat:
    """outlines(): a 2 km square at each of the 150 lakes' points; one scene whose footprint holds SMALL and LARGE."""
    FULL_CLOUD = 100.0

    def __init__(self, scenes, readings):
        self.scenes, self.readings, self.searches, self.read_calls = scenes, readings, 0, []

    def outlines(self):
        import geopandas as gpd
        from shapely.geometry import box
        g = gpd.GeoDataFrame({"wb_id": [x["wb_id"] for x in LAKES]},
                             geometry=[box(x["lon"] - 0.01, x["lat"] - 0.01, x["lon"] + 0.01, x["lat"] + 0.01) for x in LAKES],
                             crs=4326).to_crs(27700)
        return g.set_index("wb_id")

    def lake_box(self, polys):
        return [-6, 49.9, 2, 55.9]

    def search(self, net, start, end, box):
        self.searches += 1
        net.requests += 1
        return [s for s in self.scenes if start <= s["date"] <= end]

    def run_reads(self, net, items, pairs, polys, order):
        self.read_calls.append(sorted(pairs))
        net.requests += len(pairs)
        return [{"scene": s, "wb_id": w, "date": items[s]["date"], **self.readings[(s, w)]} for s, w in pairs], None


def scene(sid, day, lakes, cc=10.0):
    """A scene whose footprint holds only these lakes' squares."""
    from shapely.geometry import box, mapping
    from shapely.ops import unary_union
    fp = unary_union([box(x["lon"] - 0.015, x["lat"] - 0.015, x["lon"] + 0.015, x["lat"] + 0.015) for x in lakes])
    return {"id": sid, "datetime": f"{day}T11:00:00Z", "date": day, "cc": cc, "epsg": 32630, "transform": [30, 0, 0, 0, -30, 0],
            "platform": "landsat-9", "footprint": mapping(fp)}


def clock_from(t0):
    state = {"t": pd.Timestamp(t0).tz_convert("UTC")}

    def tick():
        state["t"] += pd.Timedelta(seconds=1)
        return state["t"]
    return tick


def fetch_ok(cells):
    return {c: hourly_air("2027-07-10", lat=c[0], lon=c[1]) for c in cells}


def db_rows(path, table):
    import duckdb
    con = duckdb.connect(str(path), read_only=True)
    try:
        return ls.read_table(con, table)
    finally:
        con.close()


def test_off_season_and_before_six_do_nothing(tmp_path):
    db = tmp_path / "db.duckdb"
    assert ls.run_day(pd.Timestamp("2027-12-01 09:00", tz="Europe/London"), path=db)["state"] == "out of season"
    assert ls.run_day(pd.Timestamp("2027-07-01 05:59", tz="Europe/London"), path=db)["state"] == "before 06:00"
    assert not db.exists()


def test_a_day_logs_the_scenes_reads_and_fresh_lakes_once(tmp_path):
    db = tmp_path / "db.duckdb"
    other = next(x for x in LAKES if x["wb_id"] not in (SMALL["wb_id"], LARGE["wb_id"]))
    scenes = [scene("S1", "2027-07-07", [SMALL, LARGE]), scene("S0", "2027-07-01", [SMALL]),   # S0: 9 days old, not read
              scene("S2", "2027-07-09", [other], cc=100.0)]                                    # full cloud, not read
    readings = {("S1", SMALL["wb_id"]): {"reading": 18.2, "n": 40, "n_in": 50},
                ("S1", LARGE["wb_id"]): {"reading": None, "n": 2, "n_in": 50, "why": "too few clear pixels"}}
    sat = FakeSat(scenes, readings)
    now = pd.Timestamp("2027-07-10 06:05", tz="Europe/London")
    got = ls.run_day(now, path=db, sat=sat, net=FakeNet(), fetch=fetch_ok, model=MODEL, clock=clock_from(now),
                     folder=tmp_path / "ledgers", version="t")
    assert got["state"] == "ok" and got["new_scenes"] == 3 and got["read_pairs"] == 2 and got["rows"] == 1
    assert sat.read_calls == [sorted([("S1", SMALL["wb_id"]), ("S1", LARGE["wb_id"])])]
    sc = db_rows(db, ls.SCENES)
    assert sorted(sc["scene"]) == ["S0", "S1", "S2"]
    assert (pd.to_datetime(sc["first_seen"], utc=True) >= now.tz_convert("UTC")).all()
    row = db_rows(db, ls.LOG).iloc[0]
    assert row["wb_id"] == SMALL["wb_id"] and row["scene"] == "S1" and row["age_days"] == 3
    h = hourly_air("2027-07-10")
    d = ls.live_raw(MODEL, h, "2027-07-10", SMALL["area_km2"], 120.0)[0]
    a = ls.live_raw(MODEL, h, "2027-07-07", SMALL["area_km2"], 120.0)[0]
    assert row["live_d"] == pytest.approx(d) and row["live_a"] == pytest.approx(a)
    assert row["candidate"] == pytest.approx(d + math.exp(-0.3) * (0.3 * (18.2 - a) + 0.3738))
    assert row["live_shown"] == ls.shown(d) and row["candidate_shown"] == ls.shown(row["candidate"])
    est = wt.estimate_any(MODEL, h, pd.Timestamp("2027-07-10"), "lake", elevation=120.0, lake_area_km2=SMALL["area_km2"])
    assert row["live_shown"] == est["temp_c"]   # the comparator is what the page would show
    assert pd.Timestamp(row["read_at"]) <= pd.Timestamp(row["issued_at"])
    assert row["candidate_sha"] == ls.CANDIDATE_SHA256 and row["rule"] == ls.RULE
    # the same day again: no search, no read, no row
    again = ls.run_day(now + pd.Timedelta(hours=3), path=db, sat=sat, net=FakeNet(), fetch=fetch_ok, model=MODEL,
                       clock=clock_from(now + pd.Timedelta(hours=3)), folder=tmp_path / "ledgers")
    assert again["state"] == "done today" and sat.searches == 1 and len(db_rows(db, ls.LOG)) == 1
    # the next day: S1 is still fresh (4 days); nothing is read twice; the first-seen times are kept
    nxt = now + pd.Timedelta(days=1)
    got2 = ls.run_day(nxt, path=db, sat=sat, net=FakeNet(), fetch=fetch_ok, model=MODEL, clock=clock_from(nxt),
                      folder=tmp_path / "ledgers")
    assert got2["new_scenes"] == 0 and got2["read_pairs"] == 0 and got2["rows"] == 1
    lg = db_rows(db, ls.LOG)
    assert sorted(lg["age_days"]) == [3, 4] and len(db_rows(db, ls.READS)) == 2
    assert pd.to_datetime(lg["scene_first_seen"], utc=True).nunique() == 1


def test_an_air_failure_is_tried_again_at_most_three_times(tmp_path):
    db = tmp_path / "db.duckdb"
    sat = FakeSat([scene("S1", "2027-07-08", [SMALL])], {("S1", SMALL["wb_id"]): {"reading": 17.0, "n": 40, "n_in": 50}})

    def fail(cells):
        raise RuntimeError("503 from open-meteo")
    now = pd.Timestamp("2027-07-10 07:00", tz="Europe/London")
    states = [ls.run_day(now + pd.Timedelta(minutes=30 * i), path=db, sat=sat, net=FakeNet(), fetch=fail, model=MODEL,
                         clock=clock_from(now + pd.Timedelta(minutes=30 * i)), folder=tmp_path / "l")["state"]
              for i in range(4)]
    assert states == ["air failed", "air failed", "air failed", "done today"]
    assert len(db_rows(db, ls.READS)) == 1 and len(db_rows(db, ls.LOG)) == 0
    assert list(db_rows(db, ls.DAYS)["air_error"].str[:3]) == ["503"] * 3


def test_the_switch_and_the_build_never_failing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LAKE_SAT_SHADOW", False)
    assert ls.log_day(pd.Timestamp("2027-07-10 07:00", tz="Europe/London"), path=tmp_path / "db.duckdb") == {"on": False}
    assert not (tmp_path / "db.duckdb").exists()
    monkeypatch.setattr(config, "LAKE_SAT_SHADOW", True)

    class Broken(FakeSat):
        def search(self, *a):
            raise ConnectionError("no route to host")
    got = ls.log_day(pd.Timestamp("2027-07-10 07:00", tz="Europe/London"), path=tmp_path / "db.duckdb",
                     sat=Broken([], {}), net=FakeNet(), folder=tmp_path / "l")
    assert got["on"] is True and got["state"] == "error" and "no route" in got["error"]


# ------------------------------------------------------------------ the read
def synthetic(n_lakes: int, per_lake: int, better: float, seed: int = 1):
    rng = np.random.default_rng(seed)
    ea, lg = [], []
    lakes = LAKES[:n_lakes]
    for i, lk in enumerate(lakes):
        for j in range(per_lake):
            day = pd.Timestamp("2027-05-03") + pd.Timedelta(days=(j * 7 + i) % 150)
            temp = 15 + rng.normal(0, 2)
            live = temp + rng.normal(0, 2)
            cand = temp + (live - temp) * (1 - better)
            ea.append({"wb_id": lk["wb_id"], "date": day, "temp": temp})
            lg.append({"wb_id": lk["wb_id"], "issue_day": day, "issued_at": day + pd.Timedelta(hours=6),
                       "linked": lk["linked"], "area_km2": lk["area_km2"], "live_shown": float(ls.shown(live)),
                       "candidate_shown": float(ls.shown(cand))})
    return pd.DataFrame(ea), pd.DataFrame(lg)


def test_judge_gate_and_conditions():
    ea, lg = synthetic(10, 5, 0.5)
    out = ls.judge(ea, lg, draws=200)
    assert out["rows"] == 50 and out["verdict"] == "too few to judge"
    ea, lg = synthetic(40, 10, 0.6)
    out = ls.judge(ea, lg, draws=200)
    assert out["rows"] == 400 and out["lakes"] == 40
    assert out["verdict"]["condition_1"] is True and out["verdict"]["passes"] is True
    ea, lg = synthetic(40, 10, 0.0)
    assert ls.judge(ea, lg, draws=200)["verdict"]["condition_1"] is False
    # an EA row on a day the log has no row for that lake is not judged
    extra = pd.DataFrame([{"wb_id": LAKES[0]["wb_id"], "date": pd.Timestamp("2027-09-29"), "temp": 12.0}])
    assert ls.judge(pd.concat([ea, extra]), lg, draws=200)["rows"] == 400


def test_counts(tmp_path):
    db = tmp_path / "db.duckdb"
    import duckdb
    con = duckdb.connect(str(db))
    assert ls.counts(con)["tables"] == "not yet made"
    ls.ensure_tables(con)
    from dipcast.forecast_log import append_rows
    t = pd.Timestamp("2027-07-01 11:00", tz="UTC")
    append_rows(con, ls.SCENES, ls.columns(ls.SCENES),
                [(f"S{i}", "landsat-9", t, t.date(), t + pd.Timedelta(days=d), 5.0, 32630) for i, d in enumerate((2, 4, 6, 12))])
    append_rows(con, ls.DAYS, ls.columns(ls.DAYS), [(t.date(), t - pd.Timedelta(hours=1)) + (None,) * 14])
    append_rows(con, ls.SCENES, ls.columns(ls.SCENES),   # imaged before the first search: not timed
                [("OLD", "landsat-8", t - pd.Timedelta(days=9), t.date(), t + pd.Timedelta(days=1), 5.0, 32630)])
    out = ls.counts(con)
    con.close()
    assert out["scenes_timed"] == 4 and out["delay_days"]["within_5"] == 0.5 and out["log_rows"] == 0
