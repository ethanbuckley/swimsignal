"""SPILL-CHANGE (docs/SPILL-CHANGE-2026-12.md): cleaning, the three expectations, intervals and the held-out guards,
on made-up returns. No real file is read except where a test says so."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parents[1] / "scripts" / "spill_change"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"spill_change_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


sc = _load("spill_change")
core = sc.core


def returns(rows):
    cols = ["site_id", "company", "year", "site_name", "spills", "spill_hours", "edm_operational_pct",
            "ngr_easting", "ngr_northing", "has_data"]
    return pd.DataFrame(rows, columns=cols)


def three_years(sid, comp, x, y, counts, pct=(100, 100, 100), years=(2021, 2022, 2023)):
    return [[sid, comp, yr, sid, n, n * 2.0, pc, x, y, 1] for yr, n, pc in zip(years, counts, pct)]


def test_clean_keeps_data_rows_and_drops_ambiguous_years():
    raw = returns([
        ["A", "Co", 2021, "A", None, None, None, 0, 0, 0],      # empty twin of the next row
        ["A", "Co", 2021, "A", 5, 3.0, 99, 0, 0, 1],
        ["B", "Co", 2021, "B", 4, 1.0, 99, 0, 0, 1],           # two rows with data: ambiguous
        ["B", "Co", 2021, "B2", 7, 1.0, 99, 0, 0, 1],
        [None, "Co", 2021, "C", 1, 1.0, 99, 0, 0, 1],
    ])
    c, info = core.clean(raw)
    assert list(c["site_id"]) == ["A"]
    assert info["ambiguous_overflow_years"] == 1 and info["no_site_id"] == 1
    assert core.ambiguous_pairs(raw) == {("B", 2021)}


def test_panel_needs_a_working_monitor_in_all_three_years():
    raw = returns(three_years("A", "Co", 1000, 1000, (2, 4, 6))
                  + three_years("B", "Co", 2000, 1000, (2, 4, 6), pct=(100, 80, 100)))
    c, _ = core.clean(raw)
    p = core.panel(c, 2023)
    assert list(p.index) == ["A"]
    assert p.loc["A", "b"] == 6 and p.loc["A", "o"] == 6 and p.loc["A", "x_km"] == 1.0


def test_r0_r1_and_c_by_hand():
    # Four overflows of one company on a line, 1 km apart. Base sums and year-T counts.
    p = pd.DataFrame({"company": ["Co"] * 4, "x_km": [0.0, 1.0, 2.0, 50.0], "y_km": [0.0] * 4,
                      "o": [10.0, 2.0, 4.0, 30.0], "b": [20.0, 8.0, 8.0, 20.0]}, index=list("ABCD"))
    assert np.allclose(core.expect(p, "R0"), (p["b"] + 0.5) / 2)
    # R1 for A: other overflows T sum 36, base sum 36
    assert core.expect(p, "R1")[0] == pytest.approx(20.5 * 36 / 36)
    # C for A, r = 5 km, m = 1: peers B and C; T 6, base 16
    assert core.expect(p, "C", 5, 1)[0] == pytest.approx(20.5 * 6 / 16)
    # D has nobody within 5 km: its m = 2 nearest are C and B
    assert core.expect(p, "C", 5, 2)[3] == pytest.approx(20.5 * 6 / 16)


def test_zero_base_among_peers_means_no_change():
    p = pd.DataFrame({"company": ["Co"] * 2, "x_km": [0.0, 1.0], "y_km": [0.0, 0.0],
                      "o": [3.0, 5.0], "b": [4.0, 0.0]}, index=list("AB"))
    assert core.expect(p, "C", 5, 1)[0] == pytest.approx((4 + 0.5) / 2)
    assert core.expect(p, "R1")[0] == pytest.approx((4 + 0.5) / 2)


def test_place_rule_excludes_every_upstream_overflow_from_peers():
    p = pd.DataFrame({"company": ["Co"] * 4, "x_km": [0.0, 1.0, 2.0, 3.0], "y_km": [0.0] * 4,
                      "o": [10.0, 10.0, 1.0, 1.0], "b": [10.0, 10.0, 10.0, 10.0]}, index=list("ABCD"))
    ix, mask = core.place_rows(p, ["A", "B", "Z"])
    assert list(ix) == [0, 1]
    e = core.expect(p, "C", 10, 1, rows=ix, exclude=mask)
    # peers of A and B are C and D only: T 2, base 20
    assert np.allclose(e, 10.5 * 2 / 20)
    e1 = core.expect(p, "R1", rows=ix, exclude=mask)
    assert np.allclose(e1, 10.5 * 2 / 20)


def test_deviance_is_zero_at_the_truth_and_handles_zero_counts():
    assert core.deviance(np.array([5.0]), np.array([5.0]))[0] == pytest.approx(0)
    assert core.deviance(np.array([0.0]), np.array([2.0]))[0] == pytest.approx(4.0)


def test_fit_k_recovers_overdispersion_and_intervals_cover():
    rng = np.random.default_rng(1)
    e = rng.uniform(1, 60, 20000)
    k = 3.0
    o = rng.negative_binomial(k, k / (k + e))
    kh = core.fit_k(o, e)
    assert 2.6 < kh < 3.4
    lo, hi = core.interval(e, kh)
    cover = ((o >= lo) & (o <= hi)).mean()
    assert 0.78 < cover < 0.88   # inclusive discrete interval holds at least 80%


def test_bootstrap_difference_sign_and_reproducible():
    rng = np.random.default_rng(2)
    cl = rng.integers(0, 40, 1000)
    a = rng.uniform(0, 1, 1000)
    b = a + 0.5
    r1 = core.boot_rel_diff(a, b, cl)
    r2 = core.boot_rel_diff(a, b, cl)
    assert r1 == r2 and r1["high"] < 0 and r1["low"] <= r1["estimate"] <= r1["high"]


def test_place_sum_range_contains_the_mean():
    lo, hi = core.place_sum(np.array([10.0, 20.0, 5.0]), 2.0, n=5000)
    assert lo < 35 < hi


def test_guard_refuses_the_held_out_year():
    with pytest.raises(sc.Refused):
        sc.guard_year(2025)
    sc.guard_year(2024)


def test_heldout_refuses_a_tampered_frozen_file(tmp_path, monkeypatch):
    f = tmp_path / "spill_change_frozen.v1.json"
    f.write_text(json.dumps({"core_sha256": core.file_sha256(sc.CORE), "inputs": {}}))
    (tmp_path / "spill_change_frozen.v1.json.sha256").write_text("0" * 64 + "  x\n")
    monkeypatch.setattr(sc, "FROZEN", f)
    with pytest.raises(sc.Refused, match="sha256"):
        sc.load_frozen()


def test_heldout_refuses_changed_core(tmp_path, monkeypatch):
    f = tmp_path / "spill_change_frozen.v1.json"
    f.write_text(json.dumps({"core_sha256": "x" * 64, "inputs": {}}))
    (tmp_path / "spill_change_frozen.v1.json.sha256").write_text(core.file_sha256(f) + "  x\n")
    monkeypatch.setattr(sc, "FROZEN", f)
    with pytest.raises(sc.Refused, match="core.py"):
        sc.load_frozen()


def test_heldout_reads_once(tmp_path, monkeypatch):
    out = tmp_path / "heldout.json"
    out.write_text("{}")
    monkeypatch.setattr(sc, "HELDOUT_OUT", out)
    with pytest.raises(sc.Refused, match="has been read"):
        sc.heldout(None)


def test_word():
    assert sc.word(5, 10, 20) == "fewer" and sc.word(25, 10, 20) == "more" and sc.word(15, 10, 20) == "within"


def test_ledger_places_lists_upstream_overflows():
    places = sc.ledger_places()   # reads the committed ledger
    ilkley = next(p for p in places if p["id"] == "bw-uke4100-08901")
    assert len(ilkley["upstream"]) == 16


def test_a1_bands_fit_their_own_k_and_cover():
    rng = np.random.default_rng(3)
    e = rng.uniform(0.2, 80, 30000)
    k_true = np.where(e < 10, 1.0, 6.0)
    o = rng.negative_binomial(k_true, k_true / (k_true + e))
    kb = core.fit_k_bands(o, e)
    assert len(kb) == len(core.K_BINS) and kb[0] < kb[-1]
    lo, hi = core.interval_bands(e, kb)
    big = e >= 40
    assert 0.78 < ((o[big] >= lo[big]) & (o[big] <= hi[big])).mean() < 0.88
    plo, phi = core.place_sum_bands(np.array([5.0, 50.0]), kb, n=4000)
    assert plo < 55 < phi


def test_committed_place_file_follows_the_read():
    doc = json.loads((Path(__file__).resolve().parents[1] / "data" / "research" / "spill_change.v1.json").read_text())
    held = json.loads((Path(__file__).resolve().parents[1] / "docs" / "SPILL-CHANGE-2026-12-heldout.json").read_text())
    assert doc["conditions"] == held["conditions"]
    # condition 1 failed as stated, so the company-wide model is used; 3 failed, so no ranges or words anywhere
    assert doc["model"] == "R1" and doc["ranges_shown"] is None
    for p in doc["places"]:
        for t, y in p["years"].items():
            assert "low80" not in y and "word" not in y
            assert all("low80" not in o for o in y["overflows"])
            if "expected" in y:
                assert y["scored"] >= core.MIN_PLACE
                assert y["observed"] == sum(o["observed"] for o in y["overflows"])
            assert y["scored"] + len(y["excluded"]) == p["overflows_upstream"]


# ---- RESTORE first check (scripts/spill_change/restore.py) ----

def _restore():
    spec = importlib.util.spec_from_file_location("spill_change_restore", HERE / "restore.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


rs = _restore()


def test_restore_groups_from_the_2024_return():
    rec = pd.DataFrame({"site_id": ["a", "b", "c", "d", "c", "d"], "year": [2024, 2024, 2024, 2024, 2025, 2025],
                        "improvement": ["UWWTR improvement completed, Operational improvement completed",
                                        "Operational improvement completed", rs.NONE, rs.NONE, rs.NONE,
                                        "Operational improvement ongoing"]})
    g = rs.groups(rec)
    assert g.to_dict() == {"a": "CAP", "b": "OP", "c": "NONE", "d": "OTHER"}


def test_restore_expectation_uses_only_unimproved_peers():
    p = pd.DataFrame({"company": ["Co"] * 4, "o": [1.0, 10.0, 5.0, 100.0], "b": [20.0, 20.0, 20.0, 20.0],
                      "group": ["CAP", "NONE", "NONE", "OP"]}, index=list("abcd"))
    e = rs.expect_from_none(p)
    assert e[0] == pytest.approx(20.5 * 15 / 40)   # NONE b and c only
    assert e[1] == pytest.approx(20.5 * 5 / 20)    # itself excluded


def test_restore_band_adjustment_removes_a_pure_size_effect():
    # NONE overflows in the high band fall by half beyond E, in the low band they match E. A CAP group made only of
    # high-band overflows that also fall by half shows 1 on the primary measure but under 1 on the plain one.
    p = pd.DataFrame({"o": [10.0, 50.0, 50.0, 10.0], "e": [10.0, 100.0, 100.0, 10.0], "b": [10.0, 200.0, 200.0, 10.0],
                      "group": ["NONE", "NONE", "CAP", "NONE"]})
    m = rs.measures(p, "CAP")
    assert m["primary"] == pytest.approx(1.0)
    assert m["plain"] < 1


# ---- RESTORE case notes and hours (scripts/spill_change/restore_notes.py) ----

def _notes():
    spec = importlib.util.spec_from_file_location("spill_change_restore_notes", HERE / "restore_notes.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


rn = _notes()


def test_hours_keep_the_count_bands():
    # Hours far larger than counts must not move an overflow into another band: bands come from counts.
    q = pd.DataFrame({"company": ["Co"] * 3, "o": [1.0, 2.0, 3.0], "b": [2.0, 30.0, 200.0],
                      "oh": [500.0, 5.0, 5.0], "bh": [900.0, 10.0, 10.0], "group": ["CAP", "NONE", "NONE"]},
                     index=list("abc"))
    h = rn.as_hours(q)
    assert list(h["band"]) == [0, 1, 3]
    assert list(h["o"]) == [500.0, 5.0, 5.0]


def test_hours_primary_ignores_a_pure_size_effect():
    h = pd.DataFrame({"o": [10.0, 50.0, 50.0, 10.0], "e": [10.0, 100.0, 100.0, 10.0], "band": [0, 3, 3, 0],
                      "group": ["NONE", "NONE", "CAP", "NONE"]})
    m = rn.measures_h(h, "CAP")
    assert m["primary"] == pytest.approx(1.0)
    assert m["plain"] < 1


def test_spread_falls_back_to_all_companies_when_peers_are_few():
    rows = {"x": ("A", "CAP", 1.0, 10.0)}
    rows.update({f"a{i}": ("A", "NONE", 5.0, 10.0) for i in range(5)})           # 5 same-company peers: too few
    rows.update({f"b{i}": ("B", "NONE", float(i), 10.0) for i in range(30)})     # 30 elsewhere, ratios 0 to 2.9
    d = pd.DataFrame.from_dict(rows, orient="index", columns=["company", "group", "o", "e"])
    d["band"] = 1
    s = rn.spread(d, "x")
    assert s["scope"] == "all companies, same band" and s["peers"] == 35
    assert s["share_at_or_below"] == pytest.approx(2 / 35)                        # b0 (0.0) and b1 (0.1) are <= 0.1


def test_case_notes_file_matches_the_record():
    r = json.loads((HERE.parents[1] / "docs" / "RESTORE-CASE-NOTES-2026-12.json").read_text())
    assert len(r["places"]) == rn.N_PLACES
    assert r["part1_hours"]["reading"] == "not shown in hours"
    assert "not weather alone" in r["comparator"]
    for pl in r["places"]:
        assert pl["cap"] or pl["cap_without_working_monitor"]
