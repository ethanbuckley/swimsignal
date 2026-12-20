"""Rain day by day (rain_timeline.py): the days split at the fetch, the cover rule, clock changes, the file's age and
the catchment line, from a cache in a temporary folder."""

import os

import numpy as np
import pandas as pd

from dipcast import rain_timeline as rt
from dipcast.ingest.rainfall import cell_key, grid_cell

LON = "Europe/London"


def hourly(start: str, end: str, mm: float = 1.0) -> pd.Series:
    idx = pd.date_range(start, end, freq="h", tz="UTC")
    return pd.Series(mm, index=idx)


def test_days_split_at_the_fetch_hour():
    rows = rt.days(hourly("2026-12-01", "2026-12-26"), pd.Timestamp("2026-12-19 10:30", tz="UTC"),
                   pd.Timestamp("2026-12-19", tz=LON))
    assert [r["date"] for r in rows][0] == "2026-12-12" and rows[-1]["date"] == "2026-12-23"
    assert len(rows) == 12
    assert all(r == {"date": r["date"], "fallen": 24.0} for r in rows[:7])
    # Hours stamped 01:00 to 10:00 are the rain that fell to 10:00; the hour ending 11:00 is still forecast.
    assert rows[7] == {"date": "2026-12-19", "fallen": 10.0, "ahead": 14.0}
    assert all(r == {"date": r["date"], "ahead": 24.0} for r in rows[8:])


def test_a_fetch_before_midnight_keeps_seven_whole_days():
    # A build at 01:10 on 20 Dec reading rain fetched at 23:33 on the 19th (19 Dec 2026, the week line went missing).
    rows = rt.days(hourly("2026-12-01", "2026-12-26"), pd.Timestamp("2026-12-19 23:33", tz="UTC"),
                   pd.Timestamp("2026-12-20", tz=LON))
    whole = [r for r in rows if "fallen" in r and "ahead" not in r]
    assert [r["date"] for r in whole] == [f"2026-12-{d}" for d in range(12, 19)]
    assert rows[7] == {"date": "2026-12-19", "fallen": 23.0, "ahead": 1.0}
    assert rows[8] == {"date": "2026-12-20", "ahead": 24.0}


def test_a_fetch_at_midnight_is_the_day_before_whole():
    rows = rt.days(hourly("2026-12-01", "2026-12-26"), pd.Timestamp("2026-12-20 00:00", tz="UTC"),
                   pd.Timestamp("2026-12-20", tz=LON))
    assert rows[0]["date"] == "2026-12-13" and rows[6] == {"date": "2026-12-19", "fallen": 24.0}
    assert rows[7] == {"date": "2026-12-20", "ahead": 24.0}


def test_an_hour_belongs_to_the_day_its_first_minute_is_in():
    s = pd.Series(0.0, index=pd.date_range("2026-12-01", "2026-12-26", freq="h", tz="UTC"))
    s[pd.Timestamp("2026-12-18 00:00", tz="UTC")] = 5.0   # rain from 23:00 to midnight on the 17th
    rows = rt.days(s, pd.Timestamp("2026-12-19 12:00", tz="UTC"), pd.Timestamp("2026-12-19", tz=LON))
    by = {r["date"]: r for r in rows}
    assert by["2026-12-17"]["fallen"] == 5.0 and by["2026-12-18"]["fallen"] == 0.0


def test_a_part_with_missing_hours_has_no_figure_never_zero():
    s = hourly("2026-12-01", "2026-12-26")
    s[(s.index >= "2026-12-15 06:00") & (s.index < "2026-12-15 12:00")] = np.nan   # 6 of 24 hours: under 90%
    s[s.index == pd.Timestamp("2026-12-16 06:00", tz="UTC")] = np.nan                # 1 of 24: a figure still
    rows = {r["date"]: r for r in rt.days(s, pd.Timestamp("2026-12-19 10:30", tz="UTC"), pd.Timestamp("2026-12-19", tz=LON))}
    assert rows["2026-12-15"]["fallen"] is None
    assert rows["2026-12-16"]["fallen"] == 23.0
    # Past the end of the file: no figure for the last days, not 0.
    short = hourly("2026-12-01", "2026-12-21 00:00")
    rows = {r["date"]: r for r in rt.days(short, pd.Timestamp("2026-12-19 10:30", tz="UTC"), pd.Timestamp("2026-12-19", tz=LON))}
    assert rows["2026-12-20"]["ahead"] == 24.0 and rows["2026-12-21"]["ahead"] is None


def test_a_clock_change_day_has_its_own_number_of_hours():
    rows = {r["date"]: r for r in rt.days(hourly("2026-10-10", "2026-11-05"), pd.Timestamp("2026-11-01 10:00", tz="UTC"),
                                         pd.Timestamp("2026-11-01", tz=LON))}
    assert rows["2026-10-25"]["fallen"] == 25.0   # the clocks went back
    rows = {r["date"]: r for r in rt.days(hourly("2026-03-10", "2026-04-05"), pd.Timestamp("2026-04-01 10:00", tz="UTC"),
                                         pd.Timestamp("2026-04-01", tz=LON))}
    assert rows["2026-03-29"]["fallen"] == 23.0   # the clocks went forward


def _write(cache, lat, lon, s: pd.Series, mtime: float):
    cl, cn = grid_cell(lat, lon)
    p = cache / f"forecast_{cell_key(float(cl), float(cn))}.parquet"
    pd.DataFrame({"time": s.index, "precip_mm": s.to_numpy()}).to_parquet(p)
    os.utime(p, (mtime, mtime))
    return p


def test_timeline_reads_the_cell_file_and_splits_at_its_time(tmp_path):
    fetched = pd.Timestamp("2026-12-19 10:30", tz="UTC")
    _write(tmp_path, 54.05, -1.95, hourly("2026-11-18", "2026-12-25"), fetched.timestamp())
    t = rt.timeline(54.05, -1.95, pd.Timestamp("2026-12-19 11:00", tz=LON), tmp_path, wall=fetched.timestamp() + 1800)
    assert t["rule"] == rt.RULE and t["fetched_at"].startswith("2026-12-19T10:30")
    assert t["days"][7] == {"date": "2026-12-19", "fallen": 10.0, "ahead": 14.0}


def test_an_old_or_missing_file_gives_nothing(tmp_path):
    fetched = pd.Timestamp("2026-12-17 10:30", tz="UTC")
    _write(tmp_path, 54.05, -1.95, hourly("2026-11-18", "2026-12-25"), fetched.timestamp())
    wall = fetched.timestamp() + rt.MAX_AGE_S + 60
    assert rt.timeline(54.05, -1.95, pd.Timestamp("2026-12-18 11:00", tz=LON), tmp_path, wall=wall) is None
    assert rt.timeline(51.0, -0.5, pd.Timestamp("2026-12-18 11:00", tz=LON), tmp_path, wall=wall) is None


def test_attach_adds_the_catchment_only_where_a_gauge_lists_the_place(tmp_path, monkeypatch):
    from dipcast import river_level_ahead as rla
    fetched = pd.Timestamp("2026-12-19 10:30", tz="UTC")
    cells = ["54.300_-1.900", "54.300_-2.100"]
    for c, mm in zip(cells, (1.0, 3.0), strict=True):
        lat, lon = (float(x) for x in c.split("_"))
        _write(tmp_path, lat, lon, hourly("2026-11-18", "2026-12-25", mm), fetched.timestamp())
    _write(tmp_path, 54.05, -1.95, hourly("2026-11-18", "2026-12-25"), fetched.timestamp())
    _write(tmp_path, 54.15, -1.95, hourly("2026-11-18", "2026-12-25"), fetched.timestamp())
    monkeypatch.setattr(rla, "gauges", lambda: {"g1": {"label": "Ilkley", "river": "River Wharfe", "spots": ["a"], "cells": cells}})
    res = [{"id": "a", "lat": 54.05, "lon": -1.95}, {"id": "b", "lat": 54.15, "lon": -1.95}, {"id": "c", "error": "x"}]
    n = rt.attach(res, pd.Timestamp("2026-12-19 11:00", tz=LON), tmp_path, wall=fetched.timestamp() + 600)
    assert n == 2
    c = res[0]["rain_timeline"]["catchment"]
    assert (c["gauge"], c["river"], c["squares"], c["used"]) == ("Ilkley", "River Wharfe", 2, 2)
    assert c["days"][0]["fallen"] == 48.0   # the mean of 1 and 3 mm an hour
    assert "catchment" not in res[1]["rain_timeline"] and "rain_timeline" not in res[2]
