"""scripts/own_record: the offset formulas (docs/OWN-RECORD-2026-12.md) and the scorer, on synthetic rows."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _load(name: str):
    """Load scripts/own_record/<name>.py under its own module name: other script folders also have fit.py and
    score.py, and a bare import would pick up whichever the test session imported first."""
    spec = importlib.util.spec_from_file_location(f"own_record_{name}", ROOT / "scripts" / "own_record" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


score = _load("score")
offsets = _load("fit").offsets

IDENTITY = {"leads": {str(k): {"iso_x": [0.0, 1.0], "iso_y": [0.0, 1.0]} for k in range(5)}}


def test_offsets_take_the_company_level_out():
    agg = pd.DataFrame({"site_id": ["A", "B", "C", "D"], "company": ["X", "X", "X", "Y"],
                        "lat": [51.0, 51.01, 52.0, 51.0], "lon": [-1.0, -1.0, -1.0, -1.0],
                        "n": [30.0, 10.0, 20.0, 5.0], "e": [10.0, 10.0, 10.0, 5.0]})
    o = offsets(agg).set_index("site_id")
    r_x = 60 / 30
    assert np.isclose(o.loc["A", "r_company"], r_x)
    assert np.isclose(o.loc["A", "off_ref_company"], np.log(r_x))
    assert np.isclose(o.loc["A", "off_c1_own"], np.log((30 + 15 * r_x) / (10 + 15)) - np.log(r_x))
    assert np.isclose(o.loc["A", "off_ref_pooled"], np.log((30 + 15) / (10 + 15)))
    # A and B are about 1 km apart; C is 111 km away; D is another company.
    assert o.loc["A", "neighbours"] == 1 and o.loc["C", "neighbours"] == 0 and o.loc["D", "neighbours"] == 0
    r_nb_a = (10 + 15 * r_x) / (10 + 15)
    assert np.isclose(o.loc["A", "off_c2_neighbours"], np.log((30 + 15 * r_nb_a) / 25) - np.log(r_x))
    # No neighbours: the neighbourhood is the company, so C2 equals C1.
    assert np.isclose(o.loc["C", "off_c2_neighbours"], o.loc["C", "off_c1_own"])
    # An overflow spilling at exactly its company's ratio gets no C1 offset.
    assert np.isclose(o.loc["D", "off_c1_own"], 0.0)


def scored_rows(n_days=40, seed=0):
    rng = np.random.default_rng(seed)
    out = []
    for c, ids in {"Thames Water": ["T1", "T2"], "Wessex Water": ["W1", "W2"], "United Utilities": ["U1"]}.items():
        for sid in ids:
            for i in range(n_days):
                d = (pd.Timestamp("2026-10-01") + pd.Timedelta(days=i)).strftime("%Y-%m-%d")
                for k in range(5):
                    out.append({"company": c, "overflow_id": sid, "day": d, "lead": k,
                                "issued_at": (pd.Timestamp(d) - pd.Timedelta(days=k)).strftime("%Y-%m-%dT07:00+01:00"),
                                "forecast_raw": 0.1, "forecast_calibrated": 0.1,
                                "observed": int(rng.random() < (0.3 if sid.endswith("1") else 0.02)),
                                "spill": score.SPILL_STAMP})
    return pd.DataFrame(out)


def test_scorer_rebuilds_current_and_finds_a_real_gain():
    rows = scored_rows()
    offs = {arm: {"T1": 1.0, "W1": 1.0, "T2": -1.5, "W2": -1.5} for arm in score.ARMS}
    res = score.run(rows, [IDENTITY], offs)
    assert res["face_mae"] < 1e-12
    assert res["united_utilities_rows"] == 200
    p = res["pooled"]
    assert p["brier_C1_own"] < p["brier_current"]
    assert p["interval_C1_own"][1] < 0
    assert res["verdicts"]["C1_own"]["A_shown_better_pooled"]


def test_scorer_drops_other_spill_models_and_says_too_few():
    rows = scored_rows(n_days=5)
    rows.loc[rows["day"] == "2026-10-01", "spill"] = "deadbeef"
    res = score.run(rows, [IDENTITY], {arm: {} for arm in score.ARMS})
    assert res["stamps"]["deadbeef"] == 4 * 5
    assert res["verdict"].startswith("inconclusive")


def test_read2_scorer_maps_layer1_and_says_too_few():
    read2 = _load("score_read2")
    rng = np.random.default_rng(1)
    rows = []
    for c, ids in {"Thames Water": ["T1", "T2"], "Wessex Water": ["W1", "W2"]}.items():
        for sid in ids:
            for i in range(30):
                d = (pd.Timestamp("2026-09-01") + pd.Timedelta(days=i)).strftime("%Y-%m-%d")
                rows.append({"overflow_id": sid, "company": c, "day": d, "lead": 0, "forecast_raw": 0.1,
                             "observed": float(rng.random() < (0.3 if sid.endswith("1") else 0.02))})
    w = pd.DataFrame(rows)
    up, down = np.log(3.0), np.log(0.2)
    offs = {arm: {"T1": up, "W1": up, "T2": down, "W2": down} for arm in read2.ARMS}
    offs["R_company"] = {k: 0.0 for k in ("T1", "T2", "W1", "W2")}
    out = read2.run(w, [IDENTITY], offs)
    p = out["pooled"]
    # Every offset 0 and an identity map: current is production's layer-1 chance as it stands.
    assert np.isclose(p["mean_current"], 0.1) and np.isclose(p["brier_R_company"], p["brier_current"])
    assert p["brier_C1_own"] < p["brier_current"]
    assert out["verdict"] == "inconclusive: fewer than 1,000 spill rows"
    assert set(out["spill_rows_by_iso_week"]) == {36, 37, 38, 39, 40}
