"""RIVER-WINTER-SIZE's scoring (scripts/river_winter/winter_size.py), on made-up rows only: the bands, the four
conditions, and the refusals that keep the reserve closed until the refit is frozen."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "river_winter"))

import winter_size as ws  # noqa: E402


def rows(n=2400, bias=0.0, seed=1):
    """Made-up reserve rows: 12 systems, 6 winters, a chance from rain, results drawn from that chance plus `bias`."""
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"system": rng.integers(0, 12, n).astype(str), "season": rng.choice([2013, 2015, 2017, 2019, 2021, 2023], n),
                      "month": rng.choice([1, 2, 3, 4, 10, 11, 12], n)})
    d["bw_id"] = d["system"] + "-" + rng.integers(0, 3, n).astype(str)
    z = rng.normal(0, 1.6, n)
    d["p_refit"] = 1 / (1 + np.exp(-z))
    d["over"] = (rng.random(n) < np.clip(d["p_refit"] + bias, 0, 1)).astype(int)
    d["p_usual"] = 0.4829
    d["p_usual_month"] = 0.4829
    d["ecoli_band"] = ws.band(d["p_refit"])
    return d


def test_bands_follow_the_summer_cuts():
    assert list(ws.band(np.array([0.0, 0.099, 0.10, 0.249, 0.25, 0.4999, 0.5, 0.99]))) == \
        ["low", "low", "moderate", "moderate", "high", "high", "very high", "very high"]
    assert ws.band_range("low") == (0.0, pytest.approx(0.15))
    assert ws.band_range("moderate") == (pytest.approx(0.05), pytest.approx(0.30))
    assert ws.band_range("high") == (pytest.approx(0.20), pytest.approx(0.55))
    assert ws.band_range("very high") == (pytest.approx(0.45), 1.0)


def test_a_well_sized_chance_passes_all_four(monkeypatch):
    monkeypatch.setattr(ws, "DRAWS", 40)
    c = ws.conditions(rows())
    assert c["condition_1_pass"] and c["condition_2_pass"] and c["condition_3_pass"] and c["condition_4_pass"], c


def test_a_chance_too_low_by_fifteen_points_fails_on_size(monkeypatch):
    monkeypatch.setattr(ws, "DRAWS", 40)
    c = ws.conditions(rows(bias=0.15))
    assert not c["condition_3_pass"]
    assert c["condition_3_mean_chance_minus_share"]["value"] < -0.075


def test_a_band_with_under_100_rows_is_not_judged():
    d = rows(n=600)
    d = d[d["ecoli_band"] != "low"].copy()
    d = pd.concat([d, rows(n=600).query("ecoli_band == 'low'").head(40)])
    b = ws.bands(d, interval=False)
    assert b["low"]["rows"] == 40 and b["low"]["judged"] is False


def test_the_reserve_stays_shut_until_the_refit_is_frozen(monkeypatch):
    monkeypatch.setattr(ws, "REFIT_SHA", "")
    monkeypatch.setattr(ws.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""})())
    with pytest.raises(SystemExit, match="refit"):
        ws.check_committed()


def test_the_read_half_must_match_the_winter_reads_rows(tmp_path):
    pd.DataFrame({"x": [1]}).to_parquet(tmp_path / "winter_rows_kept.parquet")
    with pytest.raises(SystemExit, match="nothing is fitted"):
        ws.fit(tmp_path)


def test_too_few_rows_or_systems_is_not_run():
    assert ws.outcome({"rows": 1499, "systems": 20}).startswith("not run")
    assert ws.outcome({"rows": 2000, "systems": 9}).startswith("not run")
