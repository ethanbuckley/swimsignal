"""SEA-TEMP's route and bar (scripts/sea_temp_check/check.py) on made-up numbers."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "sea_temp_check"))
import check as c  # noqa: E402


def test_hours_in_day_follows_the_clock():
    assert c.hours_in_day(pd.Timestamp("2025-03-30")) == 23
    assert c.hours_in_day(pd.Timestamp("2025-10-26")) == 25
    assert c.hours_in_day(pd.Timestamp("2025-07-01")) == 24


def test_daily_value_is_the_uk_day_mean_and_needs_every_hour():
    t = np.arange(np.datetime64("2025-06-30T23:00"), np.datetime64("2025-07-02T23:00"), np.timedelta64(1, "h"))
    v = np.full(len(t), 12.0)
    v[:24] = 14.4          # 1 July 00:00 to 23:00 BST is 30 June 23:00 to 1 July 22:00 UTC
    v[-1] = np.nan         # 2 July 23:00 BST is missing: that day has no value
    d = c.daily_values(t, v)
    assert list(d.index) == [pd.Timestamp("2025-07-01")]
    assert abs(d.loc["2025-07-01", "mean"] - 14.4) < 1e-9 and d.loc["2025-07-01", "shown"] == 14.0


def test_round_half_up():
    assert list(c.round_half_up([10.5, 10.49, -0.5])) == [11.0, 10.0, 0.0]


def test_nearest_square_skips_land_and_far_squares():
    glat, glon = np.array([50.0, 50.0135]), np.array([-4.0, -3.9697])
    wet = np.array([[False, True], [True, True]])
    i, j, km = c.nearest_square(50.0, -4.0, glat, glon, wet)
    assert (i, j) == (1, 0) and abs(km - 1.5) < 0.05
    assert c.nearest_square(50.2, -4.0, glat, glon, wet) is None


def test_match_takes_the_nearest_water_within_500_m():
    b = pd.DataFrame({"id": ["a", "b"], "lat": [50.0, 50.01], "lon": [-4.0, -4.0]})
    p = pd.DataFrame({"lat": [50.003, 50.0095, 50.05], "lon": [-4.0, -4.0, -4.0]}, index=["x", "y", "z"])
    m = c.match(p, b)
    assert m["x"] == "a" and m["y"] == "b" and m["z"] is None


def test_judge_gate_and_conditions():
    rng = np.random.default_rng(1)
    rows = pd.DataFrame({"water": np.repeat([f"w{i}" for i in range(40)], 10), "err": rng.normal(0.2, 1.0, 400)})
    j = c.judge(rows, "coast")
    assert j["verdict"] == "pass" and j["rmse_interval"][0] < j["rmse"] < j["rmse_interval"][1]
    assert c.judge(rows.iloc[:200], "coast")["verdict"] == "too few to judge"
    biased = rows.assign(err=rows["err"] + 1.2)
    assert c.judge(biased, "coast")["conditions"]["2_bias"] is False


def test_seasons_say_which_months_get_the_line():
    days = pd.to_datetime(["2025-07-01"] * 120 + ["2025-12-01"] * 50)
    rows = pd.DataFrame({"date": days, "water": "w", "err": [2.5] * 120 + [0.0] * 50})
    s = c.seasons(rows)
    assert s["may_sep"]["line"] == "not shown" and s["oct_apr"]["line"] == "not checked in these months"


import leads as lt  # noqa: E402


def test_sea_leads_scores_the_k_day_old_figure_on_shared_rows():
    days = pd.date_range("2025-07-01", periods=10)
    series = {"w": pd.Series(np.arange(10) * 0.3 + 15.0, index=days)}     # warming 0.3 °C a day
    rows = pd.DataFrame({"water": ["w", "w"], "date": [days[4], days[8]], "temp": [16.2, 17.4], "shown": [16.0, 17.0]})
    scored, counts = lt.part_a(rows, series)
    assert counts["rows_lost_no_earlier_day"] == 1 and counts["rows_scored"] == 1   # day 4 has no day -1
    r = scored.iloc[0]
    assert r["p0"] == 17.0 and r["p5"] == 16.0 and r["e5"] == 16.0 - 17.4
    m = lt.lead_metrics(scored, 5)
    assert m["d_rmse"] > 0 and m["same_as_today"] == 0.0


def test_sea_leads_interval_is_zero_when_leads_agree():
    g = np.array(["a", "a", "b", "c"])
    e = np.array([1.0, -1.0, 0.5, 2.0])
    assert lt.boot_diff(g, e, e, n=50) == (0.0, 0.0)
