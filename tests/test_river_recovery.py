"""river_recovery: the measured facts of a gauge's week (docs/DESIGN.md, "Since the peak", 20 December 2026)."""

import json

from dipcast import river_recovery as rr

RANGE = {"low_m": 0.1, "high_m": 1.0, "from": "according to the Environment Agency"}


def doc(mm, t0="2026-12-13T12:00:00Z", step=15, rng=RANGE):
    return {"station": "Testford", "t0": t0, "step_min": step, "mm": mm, "range": rng}


def test_never_above():
    f = rr.facts(doc([500, 600, 700, 650, None, 600]))
    assert f["ever_above"] is False
    assert f["peak_mm"] == 700 and f["peak_at"] == "2026-12-13T12:30:00Z"
    assert f["now_mm"] == 600 and f["below_peak_mm"] == 100
    assert f["missing"] == 1 and f["slots"] == 6
    assert "back_at" not in f and "above_now" not in f


def test_back_inside_after_a_spell_above():
    f = rr.facts(doc([800, 1200, 1400, 1100, 900, 800]))
    assert f["ever_above"] and f["above_now"] is False
    assert f["above_from"] == "2026-12-13T12:15:00Z"
    assert f["last_above_at"] == "2026-12-13T12:45:00Z"
    assert f["back_at"] == "2026-12-13T13:00:00Z" and f["back_gap"] is False
    assert f["hours_after_peak"] == 0.5


def test_a_reading_at_the_top_is_not_above_it_and_the_first_of_equal_peaks_is_named():
    f = rr.facts(doc([900, 1000, 1200, 1100, 1200, 1000, 900]))
    assert f["above_from"] == "2026-12-13T12:30:00Z"      # not 12:15, when it read the top itself
    assert f["back_at"] == "2026-12-13T13:15:00Z"
    assert f["peak_at"] == "2026-12-13T12:30:00Z"
    assert rr.facts(doc([900, 1000, 900]))["ever_above"] is False


def test_return_across_missing_readings_is_a_span():
    f = rr.facts(doc([800, 1400, 1100, None, None, 900]))
    assert f["back_gap"] is True
    assert f["last_above_at"] == "2026-12-13T12:30:00Z" and f["back_at"] == "2026-12-13T13:15:00Z"


def test_still_above():
    f = rr.facts(doc([800, 1200, 1500, 1300]))
    assert f["above_now"] is True and f["over_top_mm"] == 300 and "back_at" not in f


def test_peak_at_window_start_flagged():
    f = rr.facts(doc([1500, 1300, 1100, 900]))
    assert f["peak_at_start"] is True and f["above_from_start"] is True


def test_latest_spell_is_the_one_described():
    f = rr.facts(doc([1200, 900, 800, 1100, 1050, 950]))
    assert f["above_from"] == "2026-12-13T12:45:00Z" and f["back_at"] == "2026-12-13T13:15:00Z"


def test_no_range_says_nothing_against_it():
    f = rr.facts(doc([500, 900, 700], rng=None))
    assert f["ever_above"] is None and f["range"] is None


def test_cut_at_the_reading_the_page_shows():
    f = rr.facts(doc([500, 600, 1500, 1600]), upto="2026-12-13T12:15:00Z")
    assert f["now_mm"] == 600 and f["ever_above"] is False


def test_too_few_readings_or_bad_file():
    assert rr.facts(doc([None, 500, None])) is None
    assert rr.facts({"t0": "nope", "step_min": 15, "mm": [1, 2]}) is None
    assert rr.facts(None) is None


def test_attach_reads_the_files_the_build_wrote(tmp_path):
    (tmp_path / "g.json").write_text(json.dumps(doc([800, 1200, 900])))
    results = [{"river_state": {"history": "levels/g.json", "observed_at": "2026-12-13T12:30:00Z"}},
               {"river_state": {"history": "levels/missing.json"}}, {"river_state": None}, {}]
    assert rr.attach(results, tmp_path) == 1
    assert results[0]["river_state"]["recovery"]["back_at"] == "2026-12-13T12:30:00Z"
    assert "recovery" not in results[1]["river_state"]
