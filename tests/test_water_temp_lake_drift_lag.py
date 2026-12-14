"""LAKE-TEMP L2 and L3 (docs/WATER-TEMP-LAKES-DRIFT-LAG-2026-12.md): the pure parts of
scripts/water_temp_lake_drift_lag.py on made-up rows. Fast: no request, no private file."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import water_temp_lake_drift_lag as t  # noqa: E402


def _season(seed: int, n: int = t.SEASON_DAYS) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    days = pd.date_range("2021-04-01", periods=n, freq="D")
    air = 8 + 8 * np.sin(np.pi * np.arange(n) / n) + rng.normal(0, 2.5, n)
    return air, t.sun(days.day_of_year)


def test_shown_rounds_to_a_whole_degree_not_below_zero():
    assert t.shown([-0.6, 0.4, 2.5, 3.51]).tolist() == [0.0, 0.0, 2.0, 4.0]


def test_kappa_and_sun():
    assert t.kappa(1) == pytest.approx(1 - np.exp(-1))
    assert t.sun(172) == pytest.approx(1.0)
    assert t.sun(172 + 365.25 / 2) == pytest.approx(-1.0)


def test_linear_form_equals_the_day_by_day_model():
    air, sn = _season(1)
    beta = np.array([5.0, 1.5, 0.9, 2.0])
    for tau in (1, 7, 45, 90):
        D, FA, FS = t.lag_columns(air[None, :], sn[None, :], tau)
        lin = t.design(D[0], FA[0], FS[0]) @ beta
        assert np.allclose(lin, t.simulate(air, sn, tau, beta))


def test_a_gap_in_the_air_stops_the_lag_columns_from_that_day():
    air, sn = _season(2)
    air[50] = np.nan
    D, FA, FS = t.lag_columns(air[None, :], sn[None, :], 10)
    assert np.isfinite(FA[0, :50]).all() and np.isnan(FA[0, 50:]).all()
    assert np.isfinite(FS[0]).all() and np.isfinite(D[0]).all()


def test_the_estimate_for_a_day_uses_that_day_and_earlier_only():
    air, sn = _season(3)
    a2 = air.copy()
    a2[100:] += 10.0
    D, FA, _ = t.lag_columns(np.vstack([air, a2]), np.vstack([sn, sn]), 20)
    assert np.allclose(FA[0, :100], FA[1, :100]) and not np.isclose(FA[0, 100], FA[1, 100])


def test_shrunk_fit_moves_from_the_class_model_to_the_lake_own_fit():
    rng = np.random.default_rng(4)
    X = np.column_stack([rng.random(40), 1 - rng.random(40), rng.normal(15, 3, 40), rng.normal(0, 1, 40)])
    y = X @ np.array([4.0, 2.0, 0.8, 1.0]) + rng.normal(0, 0.3, 40)
    b0, M = np.array([0.0, 0.0, 1.0, 0.0]), X.T @ X / len(X)
    assert np.allclose(t.shrunk(X, y, b0, M, m=0.0), t.ols(X, y))
    assert np.allclose(t.shrunk(X, y, b0, M, m=1e9), b0, atol=1e-4)
    mid = t.shrunk(X, y, b0, M, m=10.0)
    assert t.rmse(X @ t.ols(X, y) - y) <= t.rmse(X @ mid - y) <= t.rmse(X @ b0 - y)


def _lakes(taus=(3, 45), seasons=range(2010, 2016), per=8, noise=0.2, seed=5):
    """Two made-up lakes in one class, each with its own lag and coefficients, sampled per season."""
    rng = np.random.default_rng(seed)
    rows, X = [], {tau: [] for tau in t.TAUS}
    truth = {"fast": (taus[0], np.array([6.0, 1.0, 1.0, 1.5])), "slow": (taus[1], np.array([4.0, 3.0, 0.8, 3.0]))}
    for g, (tau, beta) in truth.items():
        for y in seasons:
            air, sn = _season(seed + y + len(g))
            w = t.simulate(air, sn, tau, beta)
            days = rng.choice(np.arange(30, t.SEASON_DAYS), per, replace=False)
            cols = {tt: t.lag_columns(air[None, :], sn[None, :], tt) for tt in t.TAUS}
            for d in days:
                rows.append({"group": g, "cls": "no depth", "year": y, "temp": w[d] + rng.normal(0, noise)})
                for tt in t.TAUS:
                    D, FA, FS = cols[tt]
                    X[tt].append(t.design(D[0, d:d + 1], FA[0, d:d + 1], FS[0, d:d + 1])[0])
    df = pd.DataFrame(rows)
    return df, {tt: np.array(v) for tt, v in X.items()}, truth


def test_l3_recovers_each_lake_own_lag():
    df, X, truth = _lakes()
    fit = t.fit_l3(df["group"].to_numpy(), df["cls"].to_numpy(), df["year"].to_numpy(), df["temp"].to_numpy(), X)
    assert fit["lakes"]["fast"]["own_tau"] and fit["lakes"]["slow"]["own_tau"]
    assert fit["lakes"]["fast"]["tau"] <= 5 and fit["lakes"]["slow"]["tau"] >= 30
    l3, l3c = t.predict_l3(fit, df["group"], df["cls"], X)
    assert t.rmse(l3 - df["temp"]) < 0.5 < t.rmse(l3c - df["temp"])


def test_a_lake_with_few_rows_or_seasons_uses_its_class_lag_and_too_few_gets_no_model():
    df, X, _ = _lakes(seasons=range(2010, 2012), per=8)          # 16 rows in 2 seasons: no own lag
    fit = t.fit_l3(df["group"].to_numpy(), df["cls"].to_numpy(), df["year"].to_numpy(), df["temp"].to_numpy(), X)
    assert not fit["lakes"]["fast"]["own_tau"]
    assert fit["lakes"]["fast"]["tau"] == fit["classes"]["no depth"]["tau"]
    small = df.groupby("group").head(t.MIN_LAKE_ROWS - 1).index.to_numpy()
    fit2 = t.fit_l3(df["group"].to_numpy()[small], df["cls"].to_numpy()[small], df["year"].to_numpy()[small],
                    df["temp"].to_numpy()[small], {tt: X[tt][small] for tt in t.TAUS})
    assert fit2["lakes"] == {}
    l3, _ = t.predict_l3(fit2, df["group"], df["cls"], X)
    assert np.isnan(l3).all()


def test_drift_line_is_the_line_carried_to_the_season():
    year = np.array([2000, 2001, 2002, 2003] * 3)
    res = 1.0 - 0.1 * (year - 2000)
    a, b = t.drift_line(year, res, 2006)
    assert b == pytest.approx(-0.1) and a == pytest.approx(0.4)


def test_recent_offsets_use_only_the_last_ten_seasons_and_c1_shrinkage():
    rng = np.random.default_rng(6)
    rows = []
    for i in range(12):
        for y in range(2000, 2020):
            for _ in range(2):
                rows.append({"g": f"l{i}", "year": y, "r": (5.0 if y < 2009 else (i - 5.5) / 5) + rng.normal(0, 0.3)})
    d = pd.DataFrame(rows)
    ro = t.recent_offsets(d["g"], d["year"], d["r"], 2019, d["r"], d["g"])
    assert ro["k_source"] == "window" and ro["k"] > 0
    assert abs(np.mean(list(ro["offsets"].values()))) < 0.3       # the old +5 seasons are left out
    assert ro["offsets"]["l11"] > ro["offsets"]["l0"]


def test_recent_offsets_are_zero_when_no_lake_offset_is_left():
    d = pd.DataFrame({"g": [f"l{i}" for i in range(12) for _ in range(10)], "year": 2018,
                      "r": np.tile(np.linspace(-1, 1, 10), 12)})
    ro = t.recent_offsets(d["g"], d["year"], d["r"], 2019, d["r"], d["g"])
    assert ro["offsets"] == {} and ro["k"] == float("inf")


def test_floor_measures_the_spread_between_points_on_one_lake_day():
    d = pd.DataFrame({"g": ["a", "a", "a", "a", "b", "c", "c"],
                      "t": ["2020-06-01"] * 2 + ["2020-06-02"] * 2 + ["2020-06-01"] + ["2020-07-01"] * 2,
                      "x": [10.0, 12.0, 14.0, 14.0, 9.0, 20.0, 21.0]})
    fl = t.floor(d["g"], d["t"], d["x"])
    assert fl["lake_days"] == 3 and fl["rows"] == 6 and fl["lakes"] == 2
    # deviations: +-1, 0, 0, +-0.5; pooled variance (1 + 1 + 0 + 0 + 0.25 + 0.25) / 3
    assert fl["rms"] == pytest.approx(np.sqrt(2.5 / 3))
    assert fl["rms_shown"] == pytest.approx(np.sqrt(2.5 / 3 + 1 / 12))


def test_depth_class_and_size_band():
    assert t.depth_class([np.nan, 2.9, 3.0, 9.9, 10.0]).tolist() == [
        "no depth", "under 3 m", "3 to 10 m", "3 to 10 m", "10 m and over"]
    assert t.size_band([np.nan, 0.5, 1.0]).tolist() == ["unknown", "under 1 km2", "1 km2 and over"]


def _view(hi, g90_hi, lo=-1.0):
    return {"arm": {"g90_hi": g90_hi}, "diff": {"hi": hi, "lo": lo}}


def test_verdict_needs_all_three_conditions():
    ok = t.verdict(_view(-0.06, 2.9), _view(-0.06, 3.0), _view(0.1, 2.9, lo=-0.2))
    assert ok["passes"]
    assert not t.verdict(_view(-0.04, 2.9), None, _view(0.0, 2.9))["passes"]          # condition 1
    assert not t.verdict(_view(-0.10, 3.1), None, _view(0.0, 2.9))["passes"]          # condition 2, all rows
    assert not t.verdict(_view(-0.10, 2.9), _view(-0.1, 3.2), _view(0.0, 2.9))["passes"]  # condition 2, large lakes
    assert not t.verdict(_view(-0.10, 2.9), None, _view(0.3, 2.9, lo=0.01))["passes"]  # condition 3, the guard
    assert t.verdict(_view(-0.10, 2.9), None, _view(0.3, 2.9, lo=0.0))["passes"]
    assert t.linked_verdict(_view(-0.06, 3.0))["passes_few"] and not t.linked_verdict(_view(-0.06, 3.01))["passes_few"]


def test_forward_chain_fits_never_see_the_scored_season(monkeypatch):
    seen = []
    real = t.fit_l3

    def spy(group, cls, season, y, X):
        seen.append(int(np.max(season)))
        return real(group, cls, season, y, X)

    monkeypatch.setattr(t, "fit_l3", spy)
    df, X, _ = _lakes(seasons=range(2008, 2016), per=6)
    df["live"] = df["temp"] + 0.5
    df["date"] = pd.to_datetime(df["year"].astype(str) + "-06-01")
    monkeypatch.setattr(t, "SCORE_YEARS", (2012, 2015))
    pr, meta = t.chain(df, X)
    assert seen == [2011, 2012, 2013, 2014]
    assert sorted(k for k in meta if k != "fit_2026") == [2012, 2013, 2014, 2015]
    # the drift arm removes the constant +0.5 the live estimate carries here
    assert np.allclose(pr["live"] - pr["L2a"], 0.5)
    assert pr["l3_applies"].all()


def test_previous_residual_takes_the_latest_earlier_day_in_the_same_lake_season():
    g = pd.Series(["a", "a", "a", "a", "b", "a"])
    season = pd.Series([2020, 2020, 2020, 2020, 2020, 2021])
    date = pd.to_datetime(pd.Series(["2020-05-01", "2020-05-01", "2020-05-10", "2020-06-20", "2020-05-11",
                                     "2021-05-05"]))
    res = pd.Series([1.0, 3.0, -1.0, 0.5, 9.0, 4.0])
    prev, gap = t.previous_residual(g, season, date, res, 1)
    assert np.isnan(prev[[0, 1, 4, 5]]).all()                 # first day, another lake, another season
    assert prev[2] == pytest.approx(2.0) and gap[2] == 9      # the mean of 1 May's two points
    assert prev[3] == pytest.approx(-1.0) and gap[3] == 41
    prev28, _ = t.previous_residual(g, season, date, res, 28)
    assert np.isnan(prev28[2]) and prev28[3] == pytest.approx(-1.0)   # 10 May is 41 days before 20 June
