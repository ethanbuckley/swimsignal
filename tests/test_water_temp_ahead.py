"""The water temperature on the next four days at a river spot, October to December (dipcast.water_temp_ahead;
PR #902, docs/WATER-TEMP-DAYS-2026-12.md): the month gate, the frozen method, the forecast's age, the log and the
rollback rule."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from dipcast import water_temp_ahead as wta
from dipcast.model import water_temp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def air(end: str, days: int = 35, temp: float = 9.0, issued: str | None = "build day") -> pd.DataFrame:
    """Hourly UTC rows covering `days` whole London days up to and including `end`, stamped as fetched at 05:00 UTC
    four days before `end` (the build's day when `end` is day +4), or at `issued`."""
    last = pd.Timestamp(end, tz="Europe/London")
    t = pd.date_range(last - pd.Timedelta(days=days - 1), last + pd.Timedelta(days=1), freq="h", inclusive="left").tz_convert("UTC")
    df = pd.DataFrame({"time": t, "air_c": temp + np.sin(np.arange(len(t)) / 24.0), "precip_mm": 0.0})
    if issued == "build day":
        df["issued_at"] = (last - pd.Timedelta(days=4)).tz_convert("UTC") + pd.Timedelta(hours=5)
    elif issued:
        df["issued_at"] = pd.Timestamp(issued)
    return df


def ahead(hourly, today, kind="river"):
    return wta.ahead(water_temp.estimate_any, water_temp.load(), hourly, pd.Timestamp(today), kind, upstream=50.0, elevation=80.0)


def test_the_method_is_the_one_pr_902_froze(tmp_path):
    assert wta.frozen_ok()
    for rel in wta.FROZEN:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    assert wta.frozen_ok(tmp_path)
    (tmp_path / "data/processed/water_temp_winter.json").write_text("{}")
    assert not wta.frozen_ok(tmp_path)     # a changed curve is a different method: the days ahead go off


def test_the_gate_is_october_to_december_by_the_day_shown():
    assert wta.MONTHS == (10, 11, 12) and wta.LEADS == (1, 2, 3, 4) and wta.KINDS == ("river",)
    days, why = ahead(air("2026-11-14"), "2026-11-10")
    assert why is None and [d["lead"] for d in days] == [1, 2, 3, 4]
    assert [d["date"] for d in days] == ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-14"]
    assert {d["route"] for d in days} == {"river_off_season"} and all(isinstance(d["temp_c"], int) for d in days)
    # Late December stops at the 31st: January is not in the test (read about mid-May 2027).
    days, _ = ahead(air("2027-01-02"), "2026-12-29")
    assert [d["date"] for d in days] == ["2026-12-30", "2026-12-31"]
    # Late September shows only the October days: the test's rows were dated by the day measured.
    days, _ = ahead(air("2026-10-02"), "2026-09-28")
    assert [(d["lead"], d["date"]) for d in days] == [(3, "2026-10-01"), (4, "2026-10-02")]
    # May to September failed; January to April untested.
    assert ahead(air("2026-07-18"), "2026-07-14") == ([], "month")
    assert ahead(air("2027-02-14"), "2027-02-10") == ([], "month")


def test_lakes_an_old_forecast_and_missing_air_show_no_later_day():
    assert ahead(air("2026-11-14"), "2026-11-10", kind="lake") == ([], "kind")
    assert ahead(air("2026-11-14", issued=None), "2026-11-10") == ([], "old forecast")
    # A forecast fetched the day before: its day +4 would be five days out, longer than tested.
    assert ahead(air("2026-11-14", issued="2026-11-09T22:00Z"), "2026-11-10") == ([], "old forecast")
    # The air ends with day +2: days +3 and +4 have no figure.
    days, _ = ahead(air("2026-11-12", issued="2026-11-10T05:00Z"), "2026-11-10")
    assert [d["lead"] for d in days] == [1, 2]
    assert ahead(air("2026-11-10", issued="2026-11-10T05:00Z"), "2026-11-10") == ([], "air")


def test_a_lead_comes_off_once_its_9_in_10_error_is_more_than_half_a_degree_over_3():
    assert wta.GIVE_OR_TAKE_C == 3 and wta.ROLLBACK_OVER_C == 0.5
    assert wta.leads_kept({1: 2.4, 2: 2.6, 3: 3.5, 4: 3.6}) == (1, 2, 3)
    assert wta.leads_kept({1: 3.51, 2: 2.0}) == (2, 3, 4)   # each lead on its own; one not measured is not judged
    assert wta.leads_kept({}) == (1, 2, 3, 4)


def test_the_build_attaches_the_days_and_the_log_keeps_every_issued_figure(tmp_path):
    import build_site
    m = water_temp.load()

    def spots():
        return [{"id": "r", "name": "A river", "kind": "river", "lat": 53.9, "lon": -1.8},
                {"id": "l", "name": "A lake", "kind": "lake", "lat": 54.4, "lon": -2.9, "location": {"lake_area_km2": 14.8}}]
    nov = spots()
    h = build_site.attach_water_temperature_estimate(nov, forecast=lambda c: air("2026-11-14").assign(elevation_m=80.0), model=m,
                                                     upstream=lambda r: 50.0, now=pd.Timestamp("2026-11-10T09:00", tz="Europe/London"))
    assert h["estimated"] == 2 and h["days_ahead"] == {"spots": 1, "none": {"kind": 1}}
    w = nov[0]["water_temp_days"]
    assert w["give_or_take_c"] == 3 and w["forecast_at"].startswith("2026-11-10T05:00")
    assert [d["date"] for d in w["days"]] == ["2026-11-11", "2026-11-12", "2026-11-13", "2026-11-14"]
    assert "water_temp_days" not in nov[1] and nov[0]["water_temp_est"]["date"] == "2026-11-10"   # today's is unchanged
    july = spots()
    h = build_site.attach_water_temperature_estimate(july, forecast=lambda c: air("2026-07-18").assign(elevation_m=80.0), model=m,
                                                     upstream=lambda r: 50.0, now=pd.Timestamp("2026-07-14T09:00", tz="Europe/London"))
    assert h["days_ahead"]["none"] == {"month": 1, "kind": 1} and "water_temp_days" not in july[0]

    db = tmp_path / "state.duckdb"
    at = pd.Timestamp("2026-11-10T09:05Z")
    assert wta.log_days(nov, at, "test", path=db) == 5      # today's and the four days ahead
    assert wta.log_days(nov, at + pd.Timedelta(hours=1), "test", path=db) == 5   # every build's, only ever added to
    assert wta.log_days(july, at, "test", path=db) == 0
    con = duckdb.connect(str(db))
    df = con.execute(f"SELECT * FROM {wta.TABLE} ORDER BY issued_at, lead").df()
    con.close()
    assert list(df.columns) == list(wta.COLUMNS) and len(df) == 10
    first = df.iloc[:5]
    assert list(first["lead"]) == [0, 1, 2, 3, 4] and set(first["spot"]) == {"r"}
    assert [str(d)[:10] for d in first["target_day"]] == ["2026-11-10", "2026-11-11", "2026-11-12", "2026-11-13", "2026-11-14"]
    assert list(first["temp_c"]) == [nov[0]["water_temp_est"]["temp_c"]] + [d["temp_c"] for d in nov[0]["water_temp_days"]["days"]]
    assert set(df["rule"]) == {wta.RULE} and set(df["version"]) == {"test"} and df["models"].iloc[0].count(":") == 3
    assert str(df["issue_day"].iloc[0])[:10] == "2026-11-10" and df["forecast_at"].notna().all()


def test_a_changed_method_turns_the_days_off_and_says_why(monkeypatch):
    import build_site
    monkeypatch.setattr(wta, "frozen_ok", lambda repo=wta.REPO: False)
    r = [{"id": "r", "name": "A river", "kind": "river", "lat": 53.9, "lon": -1.8}]
    h = build_site.attach_water_temperature_estimate(r, forecast=lambda c: air("2026-11-14").assign(elevation_m=80.0),
                                                     model=water_temp.load(), upstream=lambda x: 50.0,
                                                     now=pd.Timestamp("2026-11-10T09:00", tz="Europe/London"))
    assert h["estimated"] == 1 and h["days_ahead"] == {"spots": 0, "off": "not the method PR #902 tested"}
    assert "water_temp_days" not in r[0]
