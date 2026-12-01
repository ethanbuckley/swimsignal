"""scripts/regional_shadow_read.py, the regional routing shadow's read (docs/REGIONAL-ROUTING-2026-11.md), on
synthetic rows: the decision join, the harness's checks, the two-way interval, the minimum and its one extension,
the 5% margin and guardrail, and the 2024-25 references."""

import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import regional_shadow_read as R  # noqa: E402

from dipcast import shadow_regional as sr  # noqa: E402

COMPANIES = [*sr.EIGHT, "United Utilities"]
BUILDS = ((6, 0), (7, 30), (12, 0))   # local times; 07:30 is the decision forecast, 12:00 is after the cutoff


def _routed_true(rng, p_true, p_cal, company):
    return p_true


def world(tmp_path, days=28, per_company=5, leads=(0, 1), seed=0, routed=_routed_true):
    """A state database with the shadow table and production's log, and the scored rows the build would publish.
    Each overflow-day has a true chance; production's raw chance is noisy and its shown chance is 0.9 of that; the
    routed chance at the eight is `routed(...)`, production's raw chance elsewhere. Builds outside the decision
    one carry other values, so a wrong pick shows."""
    rng = np.random.default_rng(seed)
    start = pd.Timestamp(R.START)
    shadow, prod, scored = [], [], []
    for k, c in enumerate(COMPANIES):
        for i in range(per_company):
            sid = f"{c[:3].upper()}{k}{i:02d}"   # Southern and South West share their first three letters
            for t in range(days):
                target = start + pd.Timedelta(days=t)
                p_true = rng.uniform(0.01, 0.6)
                y = int(rng.random() < p_true)
                for lead in leads:
                    issue = target - pd.Timedelta(days=lead)
                    p_raw = float(np.clip(p_true + rng.normal(0, 0.2), 0.001, 0.9))
                    p_cal = 0.9 * p_raw
                    eight = c in sr.EIGHT
                    p_reg = float(np.clip(routed(rng, p_true, p_cal, c), 0.0, 0.9)) if eight else p_raw
                    for hh, mm in BUILDS:
                        at = pd.Timestamp(issue.year, issue.month, issue.day, hh, mm, 17, tz="Europe/London")
                        bump = 0.0 if (hh, mm) == (7, 30) else 0.05
                        shadow.append({"issued_at": at.tz_convert("UTC"), "issue_day": issue.date(), "lat": 54.0,
                                       "lon": -2.0, "site_id": sid, "company": c, "target_day": target.date(),
                                       "lead": lead, "p_regional": p_reg + bump,
                                       "route": "v2_offsets" if eight else "production", "p_raw": p_raw + bump,
                                       "p_cal": p_cal + bump, "rule": sr.RULE, "v2_sha": sr.V2_SHA256[:16],
                                       "version": "v"})
                        prod.append({"issued_at": at.tz_convert("UTC"), "issue_day": issue.date(), "site_id": sid,
                                     "has_live": True, "target_day": target.date(), "lead": lead,
                                     "rain_available": True})
                    decided = pd.Timestamp(issue.year, issue.month, issue.day, 7, 30, 17, tz="Europe/London")
                    scored.append({"overflow_id": sid, "company": c, "day": target.strftime("%Y-%m-%d"),
                                   "lead": lead, "issued_at": decided.isoformat(timespec="minutes"),
                                   "forecast_raw": round(p_raw, 4), "forecast_calibrated": round(p_cal, 4),
                                   "climatology": 0.1, "observed": y})
    db = tmp_path / "state.duckdb"
    con = duckdb.connect(str(db))
    sh, pr = pd.DataFrame(shadow), pd.DataFrame(prod)  # noqa: F841 (DuckDB reads both by name in the SQL below)
    con.execute(f"""CREATE TABLE {sr.TABLE} (issued_at TIMESTAMPTZ, issue_day DATE, lat DOUBLE, lon DOUBLE,
                    site_id VARCHAR, company VARCHAR, target_day DATE, lead INTEGER, p_regional DOUBLE, route VARCHAR,
                    p_raw DOUBLE, p_cal DOUBLE, rule VARCHAR, v2_sha VARCHAR, version VARCHAR)""")
    con.execute(f"INSERT INTO {sr.TABLE} SELECT * FROM sh")
    con.execute("""CREATE TABLE forecast_overflows (issued_at TIMESTAMPTZ, issue_day DATE, site_id VARCHAR,
                   has_live BOOLEAN, target_day DATE, lead INTEGER, rain_available BOOLEAN)""")
    con.execute("INSERT INTO forecast_overflows SELECT * FROM pr")
    con.close()
    return db, pd.DataFrame(scored)


def run(db, scored, end=R.FIRST_END, min_known=10, n_boot=200, refs=None):
    rows = R.load_rows(db, scored, end)
    dec = R.decision_counts(db, end, R.shadow_companies(db))
    return R.read(rows, end, dec, refs, n_boot=n_boot, min_known=min_known)


def test_the_join_takes_the_decision_forecast(tmp_path):
    db, scored = world(tmp_path, days=7)
    rows = R.load_rows(db, scored, R.FIRST_END)
    assert len(rows) == len(scored)
    assert (rows["issued_shadow"] == rows["issued_scored"]).all()
    assert np.allclose(rows["p_cal"], rows["forecast_calibrated"], atol=R.ROUNDING)
    s = R.sanity(rows)
    assert s["sane"] and s["shadow_share"] == 1.0 and s["same_issue_share"] == 1.0 and s["stamp_checks"] == "hold"


def test_rows_outside_the_window_are_left_out(tmp_path):
    db, scored = world(tmp_path, days=3)
    early = scored.assign(day="2026-10-30")
    rows = R.load_rows(db, pd.concat([scored, early]), R.FIRST_END)
    assert len(rows) == len(scored)


def test_a_better_routed_chance_is_useful(tmp_path):
    db, scored = world(tmp_path)
    res = run(db, scored)
    assert res["enough_data"] and res["sanity"]["sane"]
    p = res["primary"]
    assert p["rows"] == len(sr.EIGHT) * 5 * 28
    assert p["brier_new"] <= 0.95 * p["brier_ref"] and p["interval"][1] < 0
    assert p["useful"] and res["verdict"] == "useful" and res["fallback"] == []
    uu = res["guardrails_lead0"]["United Utilities"]
    assert uu["note"] == "production by construction" and uu["rows"] == 5 * 28 and "fallback" not in uu
    assert set(res["reported"]) == set(R.LEADS)
    assert res["coverage_at_eight"][0]["share"] == 1.0
    assert res["clusters"]["blocks"] == 4


def test_the_same_chance_is_not_useful(tmp_path):
    db, scored = world(tmp_path, routed=lambda rng, p_true, p_cal, c: p_cal)
    res = run(db, scored)
    assert res["primary"]["difference"] == pytest.approx(0.0, abs=1e-12)
    assert not res["primary"]["useful"] and res["verdict"] == "not useful"


def test_a_small_gain_misses_the_margin(tmp_path):
    """Better than production, but by less than 5% of its Brier: not useful, whatever the interval."""
    db, scored = world(tmp_path, routed=lambda rng, p_true, p_cal, c: 0.98 * p_cal + 0.02 * p_true)
    res = run(db, scored)
    p = res["primary"]
    assert p["brier_new"] < p["brier_ref"] and p["brier_new"] > 0.95 * p["brier_ref"]
    assert not p["useful"]


def test_too_few_known_labels_extend_once_then_read(tmp_path):
    db, scored = world(tmp_path)
    first = run(db, scored, min_known=10**9)
    assert not first["enough_data"]
    assert first["verdict"].startswith("too few known labels") and "2026-12-26" in first["verdict"]
    assert first["primary"]["useful"]                 # computed, but not deciding
    second = run(db, scored, end=R.EXTENDED_END, min_known=10**9)
    assert second["verdict"].startswith("useful (read after the one extension")


def test_known_overflow_days_count_each_overflow_day_once(tmp_path):
    db, scored = world(tmp_path, days=5, leads=(0, 1, 2))
    res = run(db, scored, min_known=1)
    assert res["known_overflow_days_at_eight"] == len(sr.EIGHT) * 5 * 5


def test_a_company_clearly_worse_goes_to_the_fallback(tmp_path):
    def routed(rng, p_true, p_cal, c):
        return 0.9 - p_true if c == "Southern Water" else p_true
    db, scored = world(tmp_path, routed=routed)
    res = run(db, scored)
    assert res["fallback"] == ["Southern Water"]
    g = res["guardrails_lead0"]["Southern Water"]
    assert g["brier_new"] > 1.05 * g["brier_ref"] and g["interval"][0] > 0


def test_a_published_chance_that_differs_stops_the_read(tmp_path):
    db, scored = world(tmp_path, days=7)
    bad = scored.copy()
    bad.loc[bad.index[:3], "forecast_calibrated"] += 0.01
    res = run(db, bad)
    assert not res["sanity"]["sane"] and res["verdict"] == "stopped: a sanity check failed"
    assert "primary" not in res


def test_a_wrong_stamp_stops_the_read(tmp_path):
    db, scored = world(tmp_path, days=7)
    con = duckdb.connect(str(db))
    con.execute(f"UPDATE {sr.TABLE} SET rule = 'regional-v0' WHERE site_id = 'ANG000'")
    con.close()
    res = run(db, scored)
    assert not res["sanity"]["sane"] and res["sanity"]["stamp_checks"] != "hold"


def test_a_missing_shadow_build_is_left_out_of_both_sides(tmp_path):
    db, scored = world(tmp_path, days=7)
    con = duckdb.connect(str(db))   # the decision build failed to log for one overflow-day: an earlier one is picked
    con.execute(f"""DELETE FROM {sr.TABLE} WHERE site_id = 'ANG000' AND target_day = DATE '2026-11-02' AND lead = 0
                    AND strftime(issued_at AT TIME ZONE 'Europe/London', '%H:%M') = '07:30'""")
    con.close()
    rows = R.load_rows(db, scored, R.FIRST_END)
    s = R.sanity(rows)
    assert s["same_issue"] == s["with_shadow_row"] - 1 and s["sane"]
    res = R.read(rows, R.FIRST_END, n_boot=100, min_known=10)
    assert res["rows_left_out_other_issue"] == 1
    assert res["rows_used"] == len(scored) - 1 - len(COMPANIES) * 5   # and 31 Oct at lead 1, issued before the shadow


def test_forecasts_issued_before_the_shadow_are_not_counted_missing(tmp_path):
    """Leads 1 to 4 early in the window were issued before the shadow's first day: no shadow row, not a failure."""
    db, scored = world(tmp_path, days=7, leads=(0, 1, 2))
    con = duckdb.connect(str(db))
    con.execute(f"DELETE FROM {sr.TABLE} WHERE issue_day < DATE '{R.START}'")
    con.close()
    rows = R.load_rows(db, scored, R.FIRST_END)
    s = R.sanity(rows)
    early = len(sr.EIGHT) * 5 * (1 + 2)    # 31 Oct at leads 1 and 2, 1 Nov at lead 2
    assert s["issued_before_the_shadow_at_eight"] == early and s["shadow_share"] == 1.0 and s["sane"]
    res = R.read(rows, R.FIRST_END, n_boot=100, min_known=10)
    assert res["rows_issued_before_the_shadow"] == len(COMPANIES) * 5 * 3
    assert res["rows_used"] == len(scored) - len(COMPANIES) * 5 * 3 and res["rows_left_out_other_issue"] == 0


def test_blocks_count_seven_days_from_the_first_day():
    d = pd.Series(["2026-10-31", "2026-11-06", "2026-11-07", "2026-11-27", "2026-11-28", "2026-12-25"])
    assert R.blocks(d).tolist() == [0, 0, 1, 3, 4, 7]


def test_two_way_interval():
    ov = np.repeat(np.arange(10), 8)
    bl = np.tile(np.arange(8), 10)
    boot = R.TwoWay(ov, bl, n_boot=300, seed=1)
    mask = np.ones(len(ov), dtype=bool)
    assert boot.interval(np.full(len(ov), 0.25), mask) == pytest.approx([0.25, 0.25])
    # Each draw's statistic is the mean weighted by (overflow drawn) x (block drawn): checked by hand on draw 0.
    rng = np.random.default_rng(5)
    d = rng.normal(size=len(ov))
    w = boot.S[0][ov] * boot.W[0][bl]
    assert boot.draws(d, mask)[0] == pytest.approx((w * d).sum() / w.sum())
    # Overflows and blocks are drawn with replacement: the counts sum to the number of each.
    assert (boot.S.sum(1) == 10).all() and (boot.W.sum(1) == 8).all()
    # The same seed gives the same interval; a subset uses the same draws.
    again = R.TwoWay(ov, bl, n_boot=300, seed=1)
    assert boot.interval(d, ov < 5) == again.interval(d, ov < 5)
    assert R.TwoWay(ov, bl).S.shape[0] == R.N_BOOT == 2000 and R.SEED == 20261106


def test_the_stated_constants():
    assert (R.START, R.FIRST_END, R.EXTENDED_END) == ("2026-10-31", "2026-11-27", "2026-12-25")
    assert (pd.Timestamp(R.FIRST_END) - pd.Timestamp(R.START)).days + 1 == 28
    assert (pd.Timestamp(R.EXTENDED_END) - pd.Timestamp(R.FIRST_END)).days == 28
    assert (R.MIN_KNOWN, R.MARGIN, R.GUARD, R.PRIMARY_LEAD, R.BLOCK_DAYS) == (10_000, 0.05, 0.05, 0, 7)


def _returns_and_events():
    ar = pd.DataFrame([
        # site, company, year, spills, edm
        {"site_id": "A1", "company": "Anglian Water", "year": 2023, "spills": 3, "edm_operational_pct": 99},
        {"site_id": "A1", "company": "Anglian Water", "year": 2024, "spills": 3, "edm_operational_pct": 99},
        {"site_id": "A1", "company": "Anglian Water", "year": 2025, "spills": 1, "edm_operational_pct": 99},
        {"site_id": "A2", "company": "Anglian Water", "year": 2023, "spills": 0, "edm_operational_pct": 99},
        {"site_id": "A2", "company": "Anglian Water", "year": 2024, "spills": 0, "edm_operational_pct": 99},
        {"site_id": "A2", "company": "Anglian Water", "year": 2025, "spills": 0, "edm_operational_pct": 10},
    ]).assign(lat=52.0, lon=0.5, lta_spills=1.0, spill_hours=1.0)
    t = pd.to_datetime
    ev = pd.DataFrame({
        "site_id": ["A1", "A1", "A1"],
        # 23:30 UTC on 30 Jun 2024 is 00:30 on 1 Jul in UK time, running to 02:00 on 3 Jul: three local days.
        "event_start": t(["2024-06-30 23:30", "2024-12-31 23:30", "2025-03-01 10:00"], utc=True),
        "event_end": t(["2024-07-03 01:00", "2025-01-01 00:30", None], utc=True),
        "company": "Anglian Water"})
    return ar, ev


def test_local_spill_days():
    _, ev = _returns_and_events()
    sd = R.local_spill_days(ev)
    days = sorted(sd["day"].dt.strftime("%Y-%m-%d"))
    assert days == ["2024-07-01", "2024-07-02", "2024-07-03", "2024-12-31", "2025-01-01", "2025-03-01"]


def test_references_from_2024_25():
    ar, ev = _returns_and_events()
    ref = R.references(ar, ev, companies=["Anglian Water"])
    ov = ref[ref["kind"] == "overflow"].set_index("id")
    # A1 kept both years (events in each); A2 kept in 2024 (0 spills in its return), dropped in 2025 (EDM 10%).
    assert ov.loc["A1", ["days", "spill_days"]].tolist() == [366 + 365, 4 + 2]
    assert ov.loc["A2", ["days", "spill_days"]].tolist() == [366, 0]
    co = ref[ref["kind"] == "company"].set_index("id")
    assert co.loc["Anglian Water", "rate"] == pytest.approx(6 / (366 + 365 + 366))


def test_references_on_rows_fall_back_to_the_company_rate():
    refs = pd.DataFrame({"kind": ["company", "overflow"], "id": ["Anglian Water", "A1"],
                         "company": ["Anglian Water"] * 2, "days": [100, 50], "spill_days": [10, 10]})
    refs["rate"] = refs["spill_days"] / refs["days"]
    rows = pd.DataFrame({"overflow_id": ["A1", "A9"], "company": ["Anglian Water"] * 2})
    out = R.with_refs(rows, refs)
    assert out["p_flat"].tolist() == [0.1, 0.1] and out["p_clim"].tolist() == [0.2, 0.1]
    assert out["clim_own"].tolist() == [True, False]


def test_references_reported_beside_the_primary(tmp_path):
    db, scored = world(tmp_path, days=7)
    ids = scored[["overflow_id", "company"]].drop_duplicates()
    refs = pd.concat([pd.DataFrame({"kind": "company", "id": COMPANIES, "company": COMPANIES, "days": 100,
                                    "spill_days": 20}),
                      pd.DataFrame({"kind": "overflow", "id": ids["overflow_id"], "company": ids["company"],
                                    "days": 100, "spill_days": 30})], ignore_index=True)
    refs["rate"] = refs["spill_days"] / refs["days"]
    res = run(db, scored, refs=refs)
    r0 = res["reported"][0]["references"]
    assert r0["rows_with_rates"] == r0["rows_with_own_climatology"] == len(sr.EIGHT) * 5 * 7
    assert r0["routed_vs_company_flat_rate"]["brier_ref"] is not None
