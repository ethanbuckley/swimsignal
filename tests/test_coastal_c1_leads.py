"""C1 on forecast rain by lead (docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md): the issue-time window and the fetch."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    sys.path.insert(0, str(ROOT / "scripts" / "coastal_c1"))
    spec = importlib.util.spec_from_file_location(f"c1_{name}", ROOT / "scripts" / "coastal_c1" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


leads = load("leads")


def test_each_hour_takes_the_forecast_a_build_at_six_would_have_held():
    # 15 July 2025 is BST: 12:00 local is 11:00 UTC, and 06:00 local is 05:00 UTC.
    day = pd.Timestamp("2025-07-15")
    labels, cols = leads.issue_window(day, 0, 24)
    assert labels[-1] == pd.Timestamp("2025-07-15 11:00", tz="UTC") and len(labels) == 24
    # Issued that morning: the hours to 05:00 UTC are past (the latest run), the six after are a day-1 forecast.
    assert list(cols[:18]) == [0] * 18 and list(cols[18:]) == [1] * 6
    # Issued the morning before: the hours to noon on D are 1 to 30 hours ahead, so day 1 then day 2.
    labels, cols = leads.issue_window(day, 1, 24)
    assert list(cols) == [1] * 18 + [2] * 6
    # Four days ahead, the 72 hours: the last hour is 102 hours ahead, day 5; the first is 31 ahead, day 2.
    labels, cols = leads.issue_window(day, 4, 72)
    assert cols[0] == 2 and cols[-1] == 5 and cols.max() == 5 and (np.diff(cols) >= 0).all()
    # In winter time the same rule holds an hour later in UTC.
    labels, _ = leads.issue_window(pd.Timestamp("2025-01-15"), 0, 24)
    assert labels[-1] == pd.Timestamp("2025-01-15 12:00", tz="UTC")


def test_the_window_sums_each_hour_from_its_own_column_and_refuses_thin_cover():
    day = pd.Timestamp("2025-07-15")
    labels, cols = leads.issue_window(day, 1, 24)
    t = pd.DataFrame({f"lead{k}": float(10 ** k) for k in range(6)}, index=labels)
    assert leads.window_rain(t, labels, cols) == 18 * 10 + 6 * 100
    assert np.isnan(leads.window_rain(None, labels, cols))
    thin = t.copy()
    thin.iloc[:3, 1] = np.nan          # 3 of 24 hours missing in the column those hours use: 87.5%
    assert np.isnan(leads.window_rain(thin, labels, cols))
    ok = t.copy()
    ok.iloc[:2, 1] = np.nan            # 2 missing: 91.7%, summed over the hours it has, not rescaled
    assert leads.window_rain(ok, labels, cols) == 16 * 10 + 6 * 100
    era = pd.DataFrame({"precip_mm": 1.0}, index=labels)
    assert leads.window_rain(era, labels, cols, source="era5") == 24.0


def test_the_interval_resamples_whole_weeks_and_a_pass_needs_all_three_rules():
    rng = np.random.default_rng(1)
    diff = rng.normal(-0.01, 0.001, 600)
    lo, hi = leads.week_interval(diff, np.repeat(np.arange(60), 10))
    assert lo < diff.mean() < hi < 0
    assert leads.week_interval(diff, np.repeat(np.arange(60), 10)) == [lo, hi]   # seeded
    assert leads.MIN_EXCEEDANCES == 150 and leads.MIN_SEASONS == 2 and leads.SEED == 20261204


def test_the_fetch_asks_the_previous_runs_archive_for_six_columns_under_the_same_cap():
    f = load("fetch_leads")
    base = f.base
    saved = {k: getattr(base, k) for k in ("URL", "SEASONS", "BATCH", "FIRST_DAY", "FIT_SEASONS", "BACKTEST_SEASONS",
                                           "job_weight", "params", "frames", "USER_AGENT")}
    try:
        f.install()
        d = base.dry_run()
        assert d["cells"] == 185 and d["seasons"] == 3 and d["requests"] == 111
        assert d["calls"] == pytest.approx(3805.7, abs=0.1) and d["cap"] == 1000.0 and d["days_at_cap"] == 4
        p = f.params(2025, [(50.0, -5.1)])
        assert p["hourly"].split(",") == ["precipitation", *[f"precipitation_previous_day{k}" for k in range(1, 6)]]
        assert p["start_date"] == "2025-04-24" and p["end_date"] == "2025-09-30" and "models" not in p
        n = 160 * 24
        hourly = {"time": [t.strftime("%Y-%m-%dT%H:%M") for t in pd.date_range("2025-04-24", periods=n, freq="h")],
                  **{v: [0.1] * n for v in f.VARS}}
        hourly["precipitation_previous_day5"][0] = None
        fr = f.frames(json.dumps({"latitude": 50.0, "longitude": -5.1, "hourly": hourly}).encode(), 2025, [(50.0, -5.1)])[0]
        assert list(fr.columns[:9]) == ["cell_lat", "cell_lon", "time", *[f"lead{k}" for k in range(6)]]
        assert np.isnan(fr["lead5"].iloc[0]) and fr["lead0"].iloc[0] == 0.1      # a null hour is not zero rain
        hourly["precipitation"] = hourly["precipitation"][:-1]
        with pytest.raises(ValueError):
            f.frames(json.dumps({"hourly": hourly}).encode(), 2025, [(50.0, -5.1)])
    finally:
        for k, v in saved.items():
            setattr(base, k, v)
