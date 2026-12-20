"""RIVER-NEIGHBOUR (docs/RIVER-NEIGHBOUR-2026-12.md): availability windows, own history, folds, the month guard,
residuals, the bootstrap and the commit guard, on made-up rows. No real file is read."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1] / "scripts" / "river_neighbour"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"river_neighbour_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


rn = _load("rn")
D = pd.Timestamp


def days(rows):
    return pd.DataFrame(rows, columns=["point", "day"]).assign(day=lambda d: pd.to_datetime(d["day"]))


def test_latest_before_respects_lag_and_window():
    d = days([("A", "2024-06-01"), ("A", "2024-06-08"), ("A", "2024-06-11"), ("A", "2024-06-25"),
              ("B", "2024-06-12")])
    e = rn.latest_before(d, {"B": ["A"]}, lag=3, window=14)
    got = e.loc[d["point"] == "B"].iloc[0]
    # 06-11 is only 1 day before: not available; 06-08 is 4 days before: the latest available
    assert got["partner"] == "A" and got["partner_day"] == D("2024-06-08")
    e = rn.latest_before(d, {"B": ["A"]}, lag=12, window=14)
    assert e.loc[d["point"] == "B"].iloc[0]["partner"] is None  # 06-01 is 11 days before: inside the lag
    d2 = days([("A", "2024-06-25"), ("B", "2024-06-12")])
    assert rn.latest_before(d2, {"B": ["A"]})["partner"].isna().all()  # a later partner day is never used


def test_latest_before_ties_go_to_first_listed_partner():
    d = days([("A", "2024-06-05"), ("C", "2024-06-05"), ("B", "2024-06-12")])
    e = rn.latest_before(d, {"B": ["C", "A"]})
    assert e.loc[d["point"] == "B"].iloc[0]["partner"] == "C"


def test_history_uses_only_days_at_least_lag_before():
    y = days([("A", "2024-06-01"), ("A", "2024-06-10"), ("A", "2024-06-12")]).assign(y=[1.0, 2.0, 3.0])
    h = rn.history(y, lag=3)
    assert list(h["h_n"]) == [0, 1, 1]           # 06-10 is only 2 days before 06-12
    assert h["own_last"].iloc[2] == 1.0 and h["own_last"].iloc[1] == 1.0
    h0 = rn.history(y, lag=0)
    assert list(h0["h_n"]) == [0, 1, 2]          # lag 0: strictly earlier days, never the same day
    y2 = days([("A", "2024-05-01"), ("A", "2024-06-10")]).assign(y=[1.0, 2.0])
    h2 = rn.history(y2, lag=3)
    assert h2["h_n"].iloc[1] == 1 and np.isnan(h2["own_last"].iloc[1])  # older than the 14-day window


def test_prior_mean_uses_strictly_earlier_days():
    y = days([("A", "2024-06-01"), ("A", "2024-06-02"), ("A", "2024-06-03")]).assign(y=[1.0, 3.0, 8.0])
    pm = rn.prior_mean(y)
    assert np.isnan(pm.iloc[0]) and pm.iloc[1] == 1.0 and pm.iloc[2] == 2.0


def test_folds_keep_river_systems_whole():
    rows = pd.DataFrame({"point": [f"p{i}" for i in range(40) for _ in range(i % 5 + 1)]})
    cl = pd.Series({f"p{i}": f"s{i // 3}" for i in range(40)})
    f = rn.folds(rows, cl)
    by = pd.DataFrame({"sys": rows["point"].map(cl), "f": f}).groupby("sys")["f"].nunique()
    assert (by == 1).all() and set(f) == set(range(rn.K_FOLDS))
    assert (rn.folds(rows, cl) == f).all()       # seeded


def test_month_guard_stops_on_a_winter_row():
    df = pd.DataFrame({"material": ["RIVER / RUNNING SURFACE WATER"] * 2,
                       "purpose": ["MONITORING (NATIONAL AGENCY POLICY)"] * 2,
                       "time": ["2024-06-01T10:00:00", "2024-11-01T10:00:00"], "result": ["10", "20"]})
    with pytest.raises(SystemExit):
        rn.keep(df)
    ok = rn.keep(df.iloc[:1])
    assert len(ok) == 1 and ok["day"].iloc[0] == D("2024-06-01")


def test_keep_drops_reactive_and_non_river_rows():
    df = pd.DataFrame({"material": ["RIVER / RUNNING SURFACE WATER", "SEA WATER", "RIVER / RUNNING SURFACE WATER"],
                       "purpose": ["PLANNED  INVESTIGATION (LOCAL MONITORING)", "MONITORING (NATIONAL AGENCY POLICY)",
                                   "STATUTORY FAILURES (FOLLOW UPS AT DESIGNATED SAMPLING POINTS)"],
                       "time": ["2024-06-01T10:00:00"] * 3, "result": ["1", "2", "3"]})
    assert list(rn.keep(df)["result"]) == ["1"]


def test_residuals_come_from_the_partner_day():
    rows = pd.DataFrame({"point": ["A", "B"], "day": [D("2024-06-01"), D("2024-06-10")], "y": [2.0, 3.0],
                         "up_point": [None, "A"], "up_day": [pd.NaT, D("2024-06-01")],
                         "down_point": [None, None], "down_day": [pd.NaT, pd.NaT]})
    r = rn.add_residuals(rows, np.array([1.5, 2.0]))
    assert np.isnan(r["up_res"].iloc[0]) and r["up_res"].iloc[1] == 0.5


def test_boot_sign_and_blocks():
    n = 400
    rows = pd.DataFrame({"point": [f"p{i % 20}" for i in range(n)],
                         "day": [D(f"{2015 + i % 4}-06-01") for i in range(n)]})
    sq = {"B": np.full(n, 1.0), "U": np.full(n, 0.9)}
    square = pd.Series({f"p{i}": f"q{i % 5}" for i in range(20)})
    cl = pd.Series({f"p{i}": f"s{i}" for i in range(20)})
    out = rn.boot(rows, cl, sq, np.ones(n, bool), [("U_minus_B", [("U", 1), ("B", -1)])], square)
    assert out["blocks"] == 20 and out["clusters"] == 20
    assert out["U_minus_B"]["diff"] == pytest.approx(-0.1) and out["U_minus_B"]["high95"] < 0


def test_verdict_rules():
    p = {"P_up": {"mse_B": 1.0, "U_minus_B": {"diff": -0.02, "low95": -0.03, "high95": -0.005}},
         "P_up_and_unc": {"U_minus_X": {"diff": -0.01, "low95": -0.02, "high95": 0.001}}}
    assert rn.verdict(p) == {"C1_adds_information": True, "C2_practical_1pct": True,
                             "C3_more_than_unconnected": False}
    p["P_up"]["U_minus_B"] = {"diff": -0.005, "low95": -0.01, "high95": -0.001}
    assert rn.verdict(p)["C2_practical_1pct"] is False


def test_run_refuses_without_a_committed_statement(monkeypatch):
    monkeypatch.setattr(rn, "STATEMENT", rn.REPO / "docs" / "RIVER-NEIGHBOUR-NOT-A-FILE.md")
    with pytest.raises(SystemExit):
        rn.committed()
