"""The weekly "algae likely" line (docs/LAKE-ALGAE-WEEKLY-2026-12.md): the frozen candidate's hashes and rules, the
label, and the measures, on made-up scenes and samples (the caches are private)."""
import hashlib
import json
import math
import sys
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import lake_algae_weekly as W  # noqa: E402
import lake_algae_weekly_candidate as C  # noqa: E402


def scene(d, reading, usable=True, clear=50, bright=0.05, iqr=0.02, item="x"):
    return {"scene_date": d, "item_id": item, "usable": usable, "reading": reading, "clear_core": clear,
            "core_brightness": bright, "index_iqr": iqr}


def test_frozen_files_match_the_statement():
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    assert sha(ROOT / "scripts" / "lake_algae_weekly_candidate.py") == W.CANDIDATE_CODE_SHA
    assert sha(C.PARAMS) == W.CANDIDATE_PARAMS_SHA
    doc = (ROOT / "docs" / "LAKE-ALGAE-WEEKLY-2026-12.md").read_text()
    assert W.CANDIDATE_CODE_SHA in doc and W.CANDIDATE_PARAMS_SHA in doc


def test_threshold_is_model_a_at_20():
    p = C.load()
    shadow = json.loads((ROOT / "data" / "research" / "satellite" / "chl_shadow_model.v1.json").read_text())
    a, b = shadow["models"]["A"]["a"], shadow["models"]["A"]["b"]
    assert (p["model_A"]["a"], p["model_A"]["b"]) == (a, b)
    assert math.isclose(a + b * p["threshold_ndci"], math.log10(20))
    assert p["low_signal"] == {"brightness_below": shadow["low_signal"]["brightness_below"],
                               "iqr_at_least": shadow["low_signal"]["iqr_at_least"]}


def test_week_image_is_the_latest_clean_scene_in_seven_days():
    p = C.load()
    s = [scene("2018-06-01", 0.30, item="a"), scene("2018-06-05", 0.01, item="b"),
         scene("2018-06-06", 0.40, bright=0.01, item="dark"),          # low-signal: not used
         scene("2018-06-06", 0.40, iqr=0.2, item="spread"),            # low-signal: not used
         scene("2018-06-07", 0.50, usable=False, item="cloudy")]       # not usable
    assert C.week_image(s, date(2018, 6, 7), p)["item_id"] == "b"
    assert C.flag(C.week_image(s, date(2018, 6, 7), p), p) is False
    assert C.week_image(s, date(2018, 6, 4), p)["item_id"] == "a"
    assert C.flag(C.week_image(s, date(2018, 6, 4), p), p) is True
    assert C.week_image(s, date(2018, 6, 8), p)["item_id"] == "b"      # 3 days back, inside the week
    assert C.week_image(s, date(2018, 5, 31), p) is None               # nothing before: missing, not negative
    assert C.flag(None, p) is None
    assert C.week_image(s, date(2018, 6, 11), p)["item_id"] == "b"     # d - 6 is inside
    assert C.week_image(s, date(2018, 6, 12), p) is None               # d - 7 is not


def test_two_tiles_one_date_more_clear_pixels_wins():
    p = C.load()
    s = [scene("2018-07-01", 0.0, clear=20, item="b"), scene("2018-07-01", 0.3, clear=40, item="c"),
         scene("2018-07-01", 0.2, clear=40, item="a")]
    assert C.week_image(s, date(2018, 7, 2), p)["item_id"] == "a"


def test_scene_without_measurements_counts_as_marked():
    assert C.low_signal(None, None, C.load()["low_signal"]) is True


def test_chl_label():
    assert W.chl_label("25") == 1.0
    assert W.chl_label("20") == 1.0
    assert W.chl_label("19.9") == 0.0
    assert W.chl_label("<2") == 0.0          # limit 2: under 20
    assert W.chl_label("<40") is None        # limit 40: cannot tell
    assert W.chl_label(">30") == 1.0
    assert W.chl_label("n/a") is None


def test_measures_and_lift():
    p = pd.DataFrame({"flag": [True, True, False, False, None], "y": [1.0, 0.0, 1.0, 0.0, 1.0],
                      "wb": ["a", "b", "a", "b", "a"]})
    m = W.measures(p)
    assert m["pairs"] == 4 and m["flagged"] == 2 and m["positive"] == 2
    assert m["base_rate"] == 0.5 and m["precision"] == 0.5 and m["lift"] == 0.0 and m["sensitivity"] == 0.5


def test_lab_file_says_missing_as_missing_and_never_clear():
    d = json.loads((ROOT / "prototypes" / "research-lab" / "algae-weather" / "space.json").read_text())
    assert d["candidate"]["code"] == W.CANDIDATE_CODE_SHA and d["candidate"]["params"] == W.CANDIDATE_PARAMS_SHA
    for p in d["places"]:
        assert p["weeks"] or p["why"]
        for w in p["weeks"]:
            assert (w["image"] is None) == (w["likely"] is None) == (w["ndci"] is None)
            if w["image"] is not None:
                assert w["image"] <= w["week_to"] and (date.fromisoformat(w["week_to"]) - date.fromisoformat(w["image"])).days <= 6
                t = C.load()["threshold_ndci"]   # ndci is rounded to 3 places: skip the rounding band
                if abs(w["ndci"] - t) > 0.0006:
                    assert w["likely"] == (w["ndci"] > t)
    js = (ROOT / "prototypes" / "research-lab" / "algae-weather" / "space.js").read_text().lower()
    for word in ("safe", "clear of algae", "no algae", "algae-free"):
        assert word not in js
