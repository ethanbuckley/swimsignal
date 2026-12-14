"""High and low water from fitted tidal waves (src/dipcast/tide_times.py), the method TIDE-TIMES froze."""
import numpy as np
import pytest

from dipcast import tide_times as tt

NAMES = list(tt.WAVES)


def coef(**waves):
    """Coefficients with the given waves, each (amplitude m, phase degrees), and a mean of 0."""
    c = np.zeros(1 + 2 * len(NAMES))
    for name, (amp, deg) in waves.items():
        k = NAMES.index(name)
        c[2 * k + 1], c[2 * k + 2] = amp * np.cos(np.deg2rad(deg)), amp * np.sin(np.deg2rad(deg))
    return c


def test_nodal_factors_match_the_moons_cycle():
    # The node was near 0 degrees in early 2025, where M2 is smallest and O1 and K1 largest in the 18.6-year cycle.
    s = tt.unix(np.datetime64("2025-03-01"))
    assert np.rad2deg(tt._node(s)) % 360 == pytest.approx(358.4, abs=0.5)
    f, u = tt.nodal(s)
    assert float(f["M2"]) == pytest.approx(0.963, abs=0.002)
    assert float(f["O1"]) == pytest.approx(1.183, abs=0.002)
    assert float(f["K1"]) == pytest.approx(1.113, abs=0.002)
    assert float(f["S2"]) == 1 and float(u["S2"]) == 0
    assert float(f["M4"]) == pytest.approx(float(f["M2"]) ** 2)


def test_a_year_of_noisy_sea_level_gives_back_its_waves():
    t = np.arange(np.datetime64("2024-12-05T00:00"), np.datetime64("2025-12-05T00:00"), np.timedelta64(15, "m"))
    s = tt.unix(t)
    true = coef(M2=(1.8, 40), S2=(0.6, 80), N2=(0.35, 20), K1=(0.08, 100), M4=(0.12, 200), Sa=(0.05, 10))
    true[0] = 0.1
    z = tt.level(true, s) + np.random.default_rng(1).normal(0, 0.15, s.size)
    z[::97] = np.nan                                     # gaps are left out of the fit
    got = tt.fit(s, z)
    assert np.abs(got - true).max() < 0.01
    assert tt.amplitude(got, "M2") == pytest.approx(1.8, abs=0.01)


def test_turning_points_are_high_and_low_water_in_order():
    c = coef(M2=(2.0, 0))
    ev = tt.events(c, tt.unix(np.datetime64("2026-03-01T00:00")), 25)
    kinds = [e[2] for e in ev]
    assert kinds in (["high", "low"] * 2, ["low", "high"] * 2) or len(ev) in (3, 4, 5)
    assert all(a != b for a, b in zip(kinds, kinds[1:]))
    gaps = np.diff([e[0] for e in ev]) / 3600
    assert gaps == pytest.approx(np.full(len(gaps), 360 / 28.9841042 / 2), abs=0.05)
    highs = [e[1] for e in ev if e[2] == "high"]
    assert highs == pytest.approx([2.0 * float(tt.nodal(tt.unix(np.datetime64("2026-03-01")))[0]["M2"])] * len(highs),
                                  abs=0.01)


def test_a_small_dip_near_high_water_is_a_stand_not_two_tides():
    w = 2 * np.pi / 44714
    x2 = np.arange(-3 * 3600, 10 * 3600, 60.0)                 # a dip of 2 cm between two humps: one high water
    tps2 = tt.turning_points(x2, np.cos(w * x2) - 0.3 * np.cos(2 * w * x2))
    assert [k for _, _, k in tps2] == ["high", "low"]
    double = np.cos(w * x2) - 0.6 * np.cos(2 * w * x2)        # a dip of 0.2 m or more: two high waters
    assert [k for _, _, k in tt.turning_points(x2, double)] == ["high", "low", "high", "low"]


def test_the_waves_tell_each_other_apart_in_a_year():
    speeds = sorted(tt.WAVES.values())
    year_h = 365 * 24
    assert min(np.diff(speeds)) * year_h >= 360 - 1           # Rayleigh: a cycle apart over the fit year
