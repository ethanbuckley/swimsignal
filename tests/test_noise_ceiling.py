"""NOISE-CEILING helpers on synthetic data (docs/NOISE-CEILING-2026-12.md)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "noise_ceiling"))
import noise_ceiling as nc  # noqa: E402


def synthetic(noise_sd=0.2, n_points=6, days=40, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n_points):
        for d in range(days):
            z = 2.5 + rng.normal(0, 0.5)
            for k in range(2 if d % 2 == 0 else 1):
                rows.append({"source": "T", "point": f"p{p}", "system": "s", "qual": "=",
                             "time": pd.Timestamp(2020, 6, 1) + pd.Timedelta(days=d, hours=9 + 2 * k),
                             "value": 10 ** (z + rng.normal(0, noise_sd))})
    return nc.prepare(pd.DataFrame(rows))


def test_within_day_variance_recovers_noise():
    d = synthetic()
    v = nc.anova_var(nc.groups(d), "all")
    assert abs(v - 0.04) < 0.015


def test_pairs_and_censored_ml_agree_without_censoring():
    p = nc.pairs(synthetic())
    r = nc.sigma2_rules(p)
    assert abs(r["censored_ml"] - r["limit_as_value"]) < 1e-3
    assert set(p["type"]) == {"1 to 6 hours"}


def test_censored_difference_is_an_interval():
    p = pd.DataFrame({"y1": [1.0, 1.0, 2.0], "q1": ["<", "<", "="], "y2": [2.0, 1.0, 2.5], "q2": ["=", "<", ">"]})
    lo, hi = nc.diff_interval(p)
    assert lo[0] == -np.inf and hi[0] == -1.0
    assert lo[1] == -np.inf and hi[1] == np.inf
    assert lo[2] == -np.inf and hi[2] == -0.5


def test_ceiling_falls_as_noise_rises():
    d = synthetic()
    places = nc.within_place(d)
    rng = np.random.default_rng(0)
    low = nc.simulate_ceiling(places, 0.01, rng, sims=50)["normal"]["mean"]
    high = nc.simulate_ceiling(places, 0.15, rng, sims=50)["normal"]["mean"]
    assert 0.9 < low <= 1.0 and high < low
