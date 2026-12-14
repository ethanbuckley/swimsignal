"""TANK-SPOTS (docs/TANK-SPOT-LEVELS-2026-12.md): the pure parts of scripts/tank_spot_levels.py on made-up rows.
Fast: no model, no rain, no bench rows, few bootstrap draws."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import tank_spot_levels as t  # noqa: E402


def test_is_tank_reads_the_returns_wording():
    got = t.is_tank(["Storm tank at WwTW", "Storm Tank at WwTW - with treatment", "Inlet SO at WwTW", None])
    assert got.tolist() == [True, True, False, False]


def test_tank_factors_own_rate_shrink_and_company_fallback():
    tank = [True, True, True, False, True]
    company = ["A", "A", "A", "A", "B"]
    rec = [1.0, np.nan, 4.0, 9.0, np.nan]
    exp = [10.0, 5.0, 4.0, 1.0, 2.0]
    k = t.tank_factors(tank, company, rec, exp)
    assert k[0] == pytest.approx(0.1) and k[2] == pytest.approx(1.0)
    assert k[1] == pytest.approx(5.0 / 14.0)    # A's pooled ratio over usable tanks
    assert k[3] == 1.0 and k[4] == 1.0          # not a tank; no usable tank at B
    ks = t.tank_factors(tank, company, rec, exp, shrink=5.0)
    assert ks[0] == pytest.approx(6.0 / 15.0)


def test_scale_caps_at_one():
    P = np.array([[0.2, 0.6], [0.5, 0.1]])
    out = t.scale(P, np.array([2.0, 0.5]))
    assert np.allclose(out, [[0.4, 1.0], [0.25, 0.05]])


def test_level_index_uses_the_pages_cuts():
    assert t.level_index([0.0, 0.1497, 0.40, 0.694, 0.699, np.nan]).tolist() == [0, 1, 2, 2, 3, -1]


def test_transitions_counts_moves():
    tr = t.transitions([2, 2, 1, 0, -1], [1, 2, 2, 0, 1])
    assert tr["days"] == 4 and tr["changed"] == 2 and tr["up"] == 1 and tr["down"] == 1
    assert tr["high_or_above"] == 2 and tr["high_or_above_to_below_high"] == 1
    assert tr["moves"] == {"high -> moderate": 1, "moderate -> high": 1}


def test_spearman_and_auc():
    assert t.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert np.isnan(t.spearman([1, 1, 1], [1, 2, 3]))
    assert t.auc([0.1, 0.9, 0.5, 0.5], [0, 1, 0, 1]) == pytest.approx(0.875)
    assert np.isnan(t.auc([0.1, 0.2], [0, 0]))


def test_boot_within_site_identical_arms_give_zero():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"site": np.repeat(["a", "b"], 15), "y": rng.normal(size=30)})
    df["production"] = df["y"] + rng.normal(size=30)
    df["same"] = df["production"]
    r = t.boot_within_site(df, "same", "production", "y", draws=20)
    assert r["diff"] == 0 and r["lo"] == 0 and r["hi"] == 0
    loo = t.leave_one_site_out(df, "same", "production", "y")
    assert loo == {"a": 0.0, "b": 0.0}


def test_tw_bench_sites_are_ledger_spots():
    led = json.loads(t.LEDGER.read_text())
    bw = t.bench_sites(led)
    assert all(s in bw for s in t.TW_BENCH)
