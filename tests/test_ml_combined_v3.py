"""ml-combined-v3 (docs/ML-COMBINED-V3-2026-12.md): its new inputs use only readings from before issue, the chance is
the stated function of the predicted count, the export reproduces scikit-learn, and the held-back half cannot be
built or read before the statement is on origin. Made-up rows only."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
HOUR = 3600 * 10**9


def _load(name: str):
    here = REPO / "scripts" / "ml_combined"
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    spec = importlib.util.spec_from_file_location(f"{name}_t", here / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def v3():
    return _load("ml_combined_v3")


def _series(hours: int = 120, start: str = "2025-06-01T00:00:00Z", step_min: int = 15):
    t = pd.date_range(start, periods=hours * 60 // step_min, freq=f"{step_min}min").as_unit("ns")
    return t.asi8, np.linspace(0.0, 1.0, len(t))


def test_level_uses_only_readings_an_hour_or_more_before_issue(v3):
    t, idx = _series()
    issue = np.array([t[0] + 80 * HOUR])
    f = v3.level_features(t, idx, issue)
    want_now = idx[t <= issue[0] - HOUR][-1]
    assert f["lv_now"].iloc[0] == pytest.approx(want_now)
    # a later reading changing does not change anything
    idx2 = idx.copy()
    idx2[t > issue[0] - HOUR] = 99.0
    assert v3.level_features(t, idx2, issue).equals(f)
    t0 = t[t <= issue[0] - HOUR][-1]
    assert f["lv_d24"].iloc[0] == pytest.approx(want_now - idx[t == t0 - 24 * HOUR][0])
    assert f["lv_d48"].iloc[0] == pytest.approx(want_now - idx[t == t0 - 48 * HOUR][0])
    assert f["lv_max48"].iloc[0] == pytest.approx(want_now)   # the series rises, so the highest is now


def test_level_missing_when_the_gauge_went_quiet(v3):
    t, idx = _series()
    issue = np.array([t[-1] + 8 * HOUR])   # newest reading more than 6 h before issue minus the hour
    f = v3.level_features(t, idx, issue)
    assert f.isna().all(axis=None)
    gap = t[0] + 60 * HOUR
    keep = (t < gap - 30 * HOUR) | (t > gap - 20 * HOUR)   # no reading near 24 h before
    f = v3.level_features(t[keep], idx[keep], np.array([gap]))
    assert np.isfinite(f["lv_now"].iloc[0]) and np.isnan(f["lv_d24"].iloc[0])


def test_weather_windows_end_at_issue(v3):
    t = pd.date_range("2025-06-01T01:00:00Z", periods=96, freq="1h").as_unit("ns").asi8
    sw = np.full(len(t), 100.0)          # 100 W/m2 every hour
    tc = np.arange(len(t), dtype=float)
    issue = np.array([t[60]])
    f = v3.weather_features(t, sw, tc, issue)
    assert f["sw24"].iloc[0] == pytest.approx(24 * 100 * 3600 / 1e6)
    assert f["sw48"].iloc[0] == pytest.approx(48 * 100 * 3600 / 1e6)
    assert f["t24"].iloc[0] == pytest.approx(tc[37:61].mean())
    tc2 = tc.copy()
    tc2[61:] = 1000.0                     # later hours change nothing
    assert v3.weather_features(t, sw, tc2, issue).equals(f)
    sw3 = sw.copy()
    sw3[40:50] = np.nan                   # too few hours: missing
    assert np.isnan(v3.weather_features(t, sw3, tc, issue)["sw24"].iloc[0])


def test_chance_is_normal_tail_of_predicted_count(v3):
    sigma = {"0": 1.0, "1": 0.8, "2": 0.7, "3": 0.6}
    mu = np.array([v3.LOG900, v3.LOG900 + 0.6, v3.LOG900 - 0.7])
    n = np.array([0, 40, 12])
    p = v3.chance_from(mu, n, sigma)
    from scipy.stats import norm
    assert p == pytest.approx([0.5, norm.cdf(1.0), norm.cdf(-1.0)])


def test_group_folds_keep_groups_whole(v3):
    g = pd.Series(list("aaabbbccddddeeffgh"))
    folds = v3.group_folds(g, 3)
    seen = []
    for tr, te in folds:
        assert not set(g.iloc[tr]) & set(g.iloc[te])
        seen += list(te)
    assert sorted(seen) == list(range(len(g)))


def test_export_reproduces_scikit_learn(v3):
    rng = np.random.default_rng(1)
    X = pd.DataFrame(rng.normal(size=(400, 3)), columns=["lrain48", "lv_now", "sw24"])
    X.iloc[::7, 1] = np.nan
    y = X["lrain48"] * 0.5 - X["sw24"] * 0.2 + rng.normal(scale=0.3, size=400)
    clf = v3.make_model(list(X.columns)).fit(X, y)
    m = v3.export({"clf": clf, "pooled": (0.4, 2.9), "groups": ("P",), "columns": list(X.columns),
                   "sigma": {0: 1.0}, "settings": {}, "lag_days": 7})
    assert np.max(np.abs(v3.deviation_X(m, X.to_numpy(float)) - clf.predict(X))) < 1e-9


def test_held_back_steps_refuse_before_the_statement_is_pushed(monkeypatch):
    v = _load("v3")
    calls = []

    def fake_run(cmd, *a, **k):
        calls.append(cmd)

        class R:
            returncode = 0
            stdout = "abc\n" if cmd[:2] == ["git", "rev-parse"] else ""
        return R()
    monkeypatch.setattr(v.subprocess, "run", fake_run)
    with pytest.raises(SystemExit, match="not on origin"):
        v.check_pushed([v.STATEMENT])
