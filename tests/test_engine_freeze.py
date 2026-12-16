"""The frozen weather candidate (engine/freeze.py, docs/ENGINE-WX-PROSPECTIVE-2026-12.md). A failure here means a
file that makes the frozen candidate's forecasts has changed after the freeze. Do not update the hash: write a new
manifest version (wx_candidate_frozen.v2.json) and record the change in the plan, or undo the change."""

from __future__ import annotations

import numpy as np
import pandas as pd

from dipcast.engine import arm_replay, freeze


def test_frozen_engine_and_model_files_are_unchanged():
    assert freeze.check()["files"] == []


def test_production_functions_the_candidate_runs_are_unchanged():
    # Also checked at scoring time (replay_arms.py score writes freeze.deviations), so a later production change
    # is recorded against the prospective result even if this test is not run.
    assert freeze.check()["functions"] == []


def test_the_manifest_names_one_primary_and_fixed_dates():
    m = freeze.load()
    assert m["candidate"]["primary"].startswith("mm4")
    assert m["evaluation"]["issue_days"] == ["2026-12-17", "2027-03-16"]
    assert pd.Timestamp(m["evaluation"]["issue_days"][0]) > pd.Timestamp(m["frozen_at"]).tz_localize(None)
    assert m["storm"]["threshold_mm"] == 8.22 and m["storm"]["min_run_days"] == 2


def test_published_scoring_keeps_rows_where_the_candidate_fell_back():
    s = pd.DataFrame({"y": [1, 0, 0, 1], "lead": [0, 0, 1, 2], "p_cal": [0.5, 0.5, 0.2, 0.3],
                      "p_mm4": [0.9, np.nan, 0.1, np.nan], "issue_day": pd.to_datetime(["2027-01-01"] * 2 + ["2027-01-02"] * 2).date})
    c = arm_replay.compare_published(s, arms=("mm4",), reps=50)
    a = c["groups"]["all"]["arms"]["mm4"]
    assert c["n"] == 4 and a["own_share"] == 0.5
    # the fallback rows score as production's, so they add nothing either way
    assert np.isclose(a["brier_minus_ref"], ((0.9 - 1) ** 2 - 0.25 + 0.01 - 0.04) / 4)


def test_storm_periods_need_consecutive_storm_days():
    days = pd.date_range("2027-01-01", periods=8).date
    rain = pd.Series([1, 9, 10, 2, 9, 1, 9, 12], index=days)
    sd = arm_replay.storm_days(rain, 8.22, 2)
    assert sd["storm"].sum() == 5
    assert list(sd.loc[sd["storm_period"], "day"]) == [days[1], days[2], days[6], days[7]]
    gap = rain.drop(days[2])
    assert not arm_replay.storm_days(gap, 8.22, 2).loc[lambda d: d["day"] == days[1], "storm_period"].item()
