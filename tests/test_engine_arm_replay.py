"""The offline four-arm replay (engine/arm_replay.py) and the weather-cache changes it brought (wx.arms_at, the
EARLIEST skip, gfs.write_record). No network: every provider is a test double."""

from __future__ import annotations

import threading

import numpy as np
import pandas as pd

from dipcast.engine import arm_replay, gfs, wx

H = lambda h: pd.Timedelta(hours=h)  # noqa: E731


def _fake(rate=0.5, lag_h=3.5, seen=None):
    grid = np.ones((len(gfs.LAT), len(gfs.LON)), dtype="float32")

    def fetch(cycle, f):
        if seen is not None:
            seen.add(cycle)
        return grid * rate * f, cycle + H(lag_h)
    return fetch


def test_a_run_younger_than_earliest_is_not_requested():
    seen: set = set()
    t = pd.Timestamp("2026-12-16T07:00:00Z")           # 06z is one hour old: no provider publishes that fast
    r = wx.forecast_hours("aifs", t, t + H(30), fetch=_fake(lag_h=5.4, seen=seen))
    assert pd.Timestamp("2026-12-16T06:00:00Z") not in seen
    assert r["cycle"] == pd.Timestamp("2026-12-16T00:00:00Z")


def test_earliest_changes_no_choice_when_a_run_is_old_enough():
    t = pd.Timestamp("2026-12-16T13:00:00Z")
    r = wx.forecast_hours("aifs", t, t + H(30), fetch=_fake(lag_h=5.4))
    assert r["cycle"] == pd.Timestamp("2026-12-16T06:00:00Z")


def test_arms_at_is_what_a_build_at_that_time_would_get(monkeypatch, tmp_path):
    from dipcast import config
    monkeypatch.setattr(config, "CACHE", tmp_path)
    t = pd.Timestamp("2026-10-15T02:30:00Z")
    fake = {n: _fake(rate=r) for n, r in (("gfs", 0.4), ("gefs", 0.2), ("ifs", 0.6), ("aifs", 0.8))}
    a = wx.arms_at(t, t + H(80), fetch=fake, back_h=48)
    wx.clear_build()
    b = wx.for_build(t, t + H(80), fetch=fake)
    wx.clear_build()
    for arm in wx.ARMS:
        assert a[arm]["state"] == "ok"
        assert a[arm]["published"] <= t
    after = a["mm4"]["times"] > a["mm4"]["cycle"] + H(6)
    assert np.allclose(a["mm4"]["grid"][after], (0.4 + 0.2 + 0.6 + 0.8) / 4)
    assert np.allclose(a["aifs"]["grid"][a["aifs"]["times"] > a["aifs"]["cycle"]], 0.8)
    # the same forecast hours as the build path (which fetches a longer chain behind them)
    for arm in wx.ARMS:
        ta, tb = a[arm]["times"], b[arm]["times"]
        common = ta.intersection(tb)
        assert len(common) > 72
        assert np.allclose(a[arm]["grid"][ta.get_indexer(common)], b[arm]["grid"][tb.get_indexer(common)])


def test_cached_records_are_never_read_half_written(tmp_path):
    key = tmp_path / "2026101500_f003"
    grid = np.arange(2800, dtype="float32").reshape(50, 56)
    errors = []

    def writer():
        for _ in range(200):
            gfs.write_record(key, grid, {"last_modified": "2026-10-15T04:00:00+00:00"})

    def reader():
        for _ in range(2000):
            try:
                if key.with_suffix(".json").exists():
                    assert np.load(key.with_suffix(".npy")).shape == (50, 56)
            except Exception as e:  # noqa: BLE001
                errors.append(e)
    ts = [threading.Thread(target=writer), threading.Thread(target=reader), threading.Thread(target=writer)]
    [x.start() for x in ts]
    [x.join() for x in ts]
    assert not errors
    assert not list(tmp_path.glob("*.tmp"))


def _ref():
    rows = []
    for d, t in (("2026-10-01", "2026-10-01T05:00:00Z"), ("2026-10-02", "2026-10-02T03:00:00Z")):
        for s in ("a", "b"):
            for k in range(4):
                rows.append({"site_id": s, "issue_day": pd.Timestamp(d).date(),
                             "target_day": (pd.Timestamp(d) + pd.Timedelta(days=k)).date(), "lead": k,
                             "issued_at": pd.Timestamp(t) - pd.Timedelta(seconds=30 * (s == "b")),
                             "before_cutoff": True, "p_cal": 0.1})
    return pd.DataFrame(rows)


def test_issue_time_is_the_days_latest_decision_issue():
    it = arm_replay.issue_times(_ref())
    assert list(it["issued_at"]) == [pd.Timestamp("2026-10-01T05:00:00Z"), pd.Timestamp("2026-10-02T03:00:00Z")]
    assert list(it["spread_s"]) == [30.0, 30.0] and list(it["n_overflows"]) == [2, 2]


def test_fallback_counts_rows_without_a_candidate_figure():
    ref = _ref()
    arms = ref[["site_id", "issue_day", "target_day", "lead"]].copy()
    arms["p_gfs"], arms["p_aifs"], arms["p_mm4"] = 0.2, 0.2, np.where(arms["site_id"] == "a", 0.2, np.nan)
    arms = arms[~((arms["site_id"] == "b") & (arms["lead"] == 0) & (arms["issue_day"] == arms["issue_day"].min()))]
    fb = arm_replay.fallback_table(arms, ref).set_index(["arm", "group"])
    assert fb.loc[("gfs", "lead 0"), "fallback"] == 0 and fb.loc[("gfs", "lead 0"), "not_replayed"] == 1
    assert fb.loc[("mm4", "leads 2-3"), "own"] == 4 and fb.loc[("mm4", "leads 2-3"), "fallback"] == 4


def test_compare_is_paired_and_negative_means_the_candidate_is_better():
    rng = np.random.default_rng(1)
    n = 4000
    y = (rng.random(n) < 0.1).astype(int)
    s = pd.DataFrame({"y": y, "lead": rng.integers(0, 4, n), "p_clim": 0.1,
                      "issue_day": (pd.Timestamp("2026-10-01") + pd.to_timedelta(rng.integers(0, 40, n), "D")).date,
                      "p_cal": 0.1, "p_gfs": np.where(y == 1, 0.5, 0.05), "p_aifs": 0.1, "p_mm4": 0.1})
    s.loc[:9, "p_mm4"] = np.nan                       # not every arm has it: out of the paired rows
    c = arm_replay.compare(s, reps=200)
    assert c["n_paired"] == n - 10 and c["n_unpaired"] == 10
    g = c["groups"]["all"]["arms"]
    assert g["gfs"]["brier_minus_ref"] < 0 and g["gfs"]["brier_minus_ref_ci95"][1] < 0
    assert abs(g["aifs"]["brier_minus_ref"]) < 1e-12
    assert set(c["groups"]) == {"lead 0", "lead 1", "leads 2-3", "all"}


def test_day_resampling_is_wider_than_row_resampling_when_days_move_together():
    days = np.repeat(np.arange(20), 100)
    d = np.repeat(np.linspace(-1, 1, 20), 100)        # all the variation is between days
    lo, hi = arm_replay._day_boot(days, d, reps=500)
    assert hi - lo > 0.3


def test_reliability_bins_are_fixed_and_cover_every_row():
    p = np.array([0.0, 0.01, 0.06, 0.25, 0.9, 1.0])
    y = np.array([0, 0, 0, 1, 1, 1])
    r = arm_replay.reliability(y, p)
    assert sum(b["n"] for b in r) == len(p)
    assert r[-1]["bin"] == "0.70-1.00" and r[-1]["observed"] == 1.0
