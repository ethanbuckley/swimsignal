"""WATER-TEMP-DAYS (docs/WATER-TEMP-DAYS-2026-12.md): the pure parts of scripts/water_temp_days.py on made-up rows.
Fast: no request, no reading, few bootstrap draws."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import water_temp_days as t  # noqa: E402


def test_frozen_files_match_the_statement():
    t.check_frozen()


def test_issue_time_is_six_in_london():
    assert t.issue_time("2026-07-01") == pd.Timestamp("2026-07-01 05:00", tz="UTC")     # BST
    assert t.issue_time("2026-11-01") == pd.Timestamp("2026-11-01 06:00", tz="UTC")     # GMT


def test_issued_takes_latest_run_then_forecast_by_days_before_the_hour():
    time = pd.date_range("2026-11-01", periods=24 * 7, freq="h", tz="UTC")
    air = pd.DataFrame({"time": time, **{f"lead{k}": np.full(len(time), float(k)) for k in range(6)}})
    issue = t.issue_time("2026-11-02")                      # 06:00 UTC on 2 Nov
    s = t.issued(air, issue).set_index("time")["air_c"]
    assert s[pd.Timestamp("2026-11-02 06:00", tz="UTC")] == 0       # at the issue time: the latest run
    assert s[pd.Timestamp("2026-11-02 07:00", tz="UTC")] == 1       # 1 hour after: issued a day before
    assert s[pd.Timestamp("2026-11-03 06:00", tz="UTC")] == 1       # exactly 24 h after
    assert s[pd.Timestamp("2026-11-03 07:00", tz="UTC")] == 2
    assert s[pd.Timestamp("2026-11-07 06:00", tz="UTC")] == 5
    assert np.isnan(s[pd.Timestamp("2026-11-07 07:00", tz="UTC")])  # beyond five days: nothing


def test_choose_cells_lakes_first_then_rivers_in_hash_order():
    rows = pd.DataFrame({"type": ["lake", "river", "river", "lake", "river"],
                         "cell": ["a", "a", "b", "c", "d"]})
    plan = t.choose_cells(rows)
    assert set(plan["lake_cells"]) == {"a", "c"}
    assert set(plan["river_cells"]) == {"b", "d"}                    # "a" counts as a lake cell
    assert plan["river_cells"] == sorted(["b", "d"], key=t.cell_hash)


def test_wquantile():
    assert t.wquantile(np.array([1, 2, 3, 4]), np.ones(4), 0.5) == 2
    assert t.wquantile(np.array([1, 2, 3, 4]), np.array([0, 0, 0, 1.0]), 0.9) == 4
    assert t.wquantile(np.arange(1, 11), np.ones(10), 0.9) == 9


def test_two_way_equal_arms_give_zero_difference():
    rng = np.random.default_rng(0)
    e = rng.normal(size=200)
    groups = np.repeat(np.arange(20), 10)
    blocks = np.tile(np.arange(10), 20)
    s = t.two_way(groups, blocks, {"lead1": e, "pers1": e.copy()}, {"lead1": "pers1"}, draws=30)
    assert s["lead1-pers1"]["rmse_diff"] == 0 and s["lead1-pers1"]["lo"] == 0 and s["lead1-pers1"]["hi"] == 0
    assert s["lead1"]["rmse"] == pytest.approx(float(np.sqrt(np.mean(e * e))))
    assert s["lead1"]["g90_lo"] <= s["lead1"]["g90"] <= s["lead1"]["g90_hi"]


def test_lead_verdict_and_leads_shown():
    assert t.lead_verdict(2.6, 0.05) == {"A": True, "B": True, "holds": True, "give_or_take": 3}
    assert t.lead_verdict(3.1, -0.5)["holds"] is False
    assert t.lead_verdict(2.0, 0.11)["holds"] is False                # inside the margin only up to +0.10
    v = {1: {"holds": True}, 2: {"holds": True}, 3: {"holds": False}, 4: {"holds": True}}
    assert t.leads_shown(v) == 2
    assert t.leads_shown({1: {"holds": False}, 2: {"holds": True}}) == 0
