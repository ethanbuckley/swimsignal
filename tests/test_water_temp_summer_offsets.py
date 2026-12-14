"""WATER-TEMP-SUMMER (docs/WATER-TEMP-SUMMER-2026-12.md): the pure parts of scripts/water_temp_summer_offsets.py on
made-up rows. Fast: no request, no private file, few bootstrap draws."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import water_temp_summer_offsets as t  # noqa: E402


def _points(n_points=40, n_rows=30, offset_sd=1.0, noise_sd=1.0, seed=0):
    rng = np.random.default_rng(seed)
    off = rng.normal(0, offset_sd, n_points)
    p = np.repeat([f"p{i}" for i in range(n_points)], n_rows)
    r = np.repeat(off, n_rows) + rng.normal(0, noise_sd, n_points * n_rows)
    return pd.Series(p), pd.Series(r), off


def test_shrink_k_recovers_the_variance_ratio():
    p, r, _ = _points(n_points=400, offset_sd=1.0, noise_sd=1.5)
    k = t.shrink_k(p, r)
    assert k["within"] == pytest.approx(2.25, rel=0.05)
    assert k["between"] == pytest.approx(1.0, rel=0.2)
    assert k["k"] == pytest.approx(2.25, rel=0.25)


def test_point_offsets_shrink_toward_zero():
    p = pd.Series(["a", "a", "b"])
    r = pd.Series([2.0, 2.0, 3.0])
    o = t.point_offsets(p, r, k=2.0)
    assert o == {"a": pytest.approx(1.0), "b": pytest.approx(1.0)}


def test_apply_offsets_leaves_unknown_points_unchanged():
    out = t.apply_offsets(pd.Series(["a", "z"]), np.array([15.0, 15.0]), {"a": 2.0})
    assert out.tolist() == [13.0, 15.0]


def test_split_half_finds_a_lasting_offset_and_none_in_noise():
    p, r, _ = _points(offset_sd=1.0, noise_sd=0.5)
    dates = pd.Series(pd.date_range("2026-05-01", periods=len(p), freq="h"))
    s = t.split_half(p, dates, r)
    assert s["corr"] > 0.8 and s["offset_var"] == pytest.approx(1.0, rel=0.5)
    p, r, _ = _points(offset_sd=0.0, noise_sd=1.0)
    assert abs(t.split_half(p, dates, r)["corr"]) < 0.4


def test_verdict_needs_both_conditions():
    s = {"cand-live": {"hi": -0.06}, "cand": {"g90_hi": 2.9}}
    assert t.verdict(s, {"cand": {"g90_hi": 2.95}})["passes"]
    assert not t.verdict(s, {"cand": {"g90_hi": 3.05}})["passes"]           # hot rows miss the bar
    assert t.verdict(s, None)["passes"] and t.verdict(s, None)["condition_2_hot"] is None
    assert not t.verdict({"cand-live": {"hi": -0.04}, "cand": {"g90_hi": 2.9}}, None)["passes"]


def test_score_block_gate_and_two_way():
    rng = np.random.default_rng(1)
    n = 400
    d = pd.DataFrame({"group": np.repeat([f"g{i}" for i in range(40)], 10),
                      "date": pd.Series(pd.date_range("2024-05-01", periods=n, freq="D")[np.arange(n) % 120]),
                      "temp": rng.normal(15, 3, n)})
    live = d["temp"].to_numpy() + rng.normal(0, 2, n)
    cand = d["temp"].to_numpy() + rng.normal(0, 1, n)
    s = t.score_block(d, cand, live, draws=40)
    assert s["stats"]["cand-live"]["hi"] < 0
    assert t.score_block(d.head(100), cand[:100], live[:100], draws=40)["verdict"] == "too few to judge"


def test_frozen_offsets_file_holds_its_rule():
    doc = json.loads(t.OFFSETS.read_text())
    assert doc["trained_on"]["years"] == "2000-2022"
    assert doc["model_sha256"] == t.wd.FROZEN[t.wd.MODEL_FILE]
    k = doc["shrinkage"]
    assert k["k"] == pytest.approx(k["within"] / k["between"])
    assert len(doc["offsets"]) > 1000 and all(abs(v) < 15 for v in doc["offsets"].values())
