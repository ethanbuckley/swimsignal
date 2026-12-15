"""scripts/water_temp_lake_l4_sat.py's rule on made-up rows: no network, no private files."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts", ROOT / "src"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
spec = importlib.util.spec_from_file_location("water_temp_lake_l4_sat", ROOT / "scripts" / "water_temp_lake_l4_sat.py")
l4 = importlib.util.module_from_spec(spec)
sys.modules["water_temp_lake_l4_sat"] = l4
spec.loader.exec_module(l4)


def D(s):
    return np.array(s, dtype="datetime64[D]")


def test_newest_available_waits_for_the_delay_and_drops_old_or_other_year_readings():
    rw = np.array(["A", "A", "A", "A", "B"])
    rd = D(["2020-04-28", "2020-05-03", "2020-06-01", "2020-06-20", "2020-06-01"])
    rv = np.array([5.0, 10.0, 15.0, 18.0, 99.0])
    row_wb = np.array(["A", "A", "A", "A", "A", "C"])
    row_d = D(["2020-05-14", "2020-05-15", "2020-06-13", "2020-07-01", "2021-06-10", "2020-06-30"])
    day, val = l4.newest_available(rw, rd, rv, row_wb, row_d, delay=12)
    # 14 May: the 3 May reading is not out yet (needs 15 May); 28 April is before 1 May, so nothing
    assert np.isnan(val[0])
    assert val[1] == 10.0 and day[1] == np.datetime64("2020-05-03")
    assert val[2] == 15.0                               # 1 June is out on 13 June
    assert val[3] == 15.0                               # 20 June is not out until 2 July
    assert np.isnan(val[4])                             # another year
    assert np.isnan(val[5])                             # no reading at that lake
    _, v60 = l4.newest_available(rw, rd, rv, np.array(["A"]), D(["2020-08-05"]), delay=12)
    assert v60[0] == 18.0                               # 46 days old
    _, old = l4.newest_available(rw, rd, rv, np.array(["A"]), D(["2020-08-25"]), delay=12)
    assert np.isnan(old[0])                             # 66 days old: over 60


def test_decay_and_no_decay():
    assert l4.decay(np.array([0.0, 10.0]), 10.0)[1] == pytest.approx(np.exp(-1))
    assert l4.decay(np.array([0.0, 500.0]), float("inf")).tolist() == [1.0, 1.0]


def test_fit_correction_recovers_a_known_rule():
    rng = np.random.default_rng(3)
    n = 4000
    x = rng.normal(0, 2, n)
    age = rng.uniform(12, 60, n)
    e = np.exp(-age / 30.0)
    r = e * (0.6 * x - 0.8) + rng.normal(0, 0.05, n)
    fit = l4.fit_correction(r, x, age)
    assert fit["tau"] == 30.0 and fit["w"] == 0.6 and fit["c"] == pytest.approx(-0.8, abs=0.05)
    out = l4.correct(np.zeros(3), np.array([1.0, 0, 0]), np.array([30.0, 30, 30]), fit)
    assert out[0] == pytest.approx(np.exp(-1) * (0.6 + fit["c"]))


def test_chain_fits_only_on_earlier_seasons_and_needs_enough_rows():
    rng = np.random.default_rng(5)
    year = np.repeat(np.arange(2013, 2019), 40)
    applies = year != 2016
    x = rng.normal(0, 1, len(year))
    age = np.full(len(year), 20.0)
    r = np.exp(-20 / 45) * 0.5 * x
    r[year == 2017] += 100.0                    # a later season cannot reach an earlier fit
    live = np.zeros(len(year))
    out, used, fits = l4.chain(year, applies, r, x, age, live)
    assert not fits[2015]["fitted"] and fits[2015]["rows"] == 80     # 2013-14: under 100 rows
    assert (out[year <= 2015] == 0).all() and not used[year <= 2015].any()
    assert fits[2016]["fitted"] and not used[year == 2016].any()     # fitted, but 2016 has no reading
    assert fits[2017]["train_years"] == [2013, 2015] and abs(fits[2017]["c"]) < 1.0
    assert fits[2018]["c"] > 1.0 and used[year == 2018].all()       # 2017 is earlier than 2018: it counts
