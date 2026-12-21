"""The spot-by-spot track record (scripts/forecast_evidence/record.py)."""

import importlib.util
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("forecast_evidence_record", ROOT / "scripts" / "forecast_evidence" / "record.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)


def rows(spot, observed, forecast, start="2026-10-12", lead=1, climatology=0.1):
    days = pd.date_range(start, periods=len(observed))
    return pd.DataFrame({"spot_id": spot, "day": days, "lead": lead, "observed": observed, "forecast": forecast,
                         "climatology": climatology})


def test_high_line_rounds_as_the_published_file_says():
    assert list(record.high(pd.Series([0.3944, 0.395, 0.4]))) == [False, True, True]


def test_counts_hits_misses_false_alarms_and_spells():
    r = record.records(rows("a", [0.9, 0.9, 0.0, 0.9, 0.0], [0.9, 0.1, 0.9, 0.9, 0.0]))["a"]["1"]
    assert (r["high_days"], r["other_days"], r["spells"]) == (3, 2, 2)
    assert (r["hits"], r["misses"], r["false_alarms"]) == (2, 1, 1)
    assert not r["comparable"] and "against_long_run" not in r


def test_an_unobserved_day_is_counted_as_forecast_but_not_checked():
    r = record.records(rows("a", [0.9, None], [0.9, 0.9]))["a"]["1"]
    assert (r["days_forecast"], r["days_checked"]) == (2, 1)


def test_one_long_wet_spell_is_not_enough_to_compare():
    r = record.records(rows("a", [0.9] * 12 + [0.0] * 12, [0.9] * 12 + [0.0] * 12))["a"]["1"]
    assert r["high_days"] == 12 and r["spells"] == 1 and not r["comparable"]


def test_spots_are_never_pooled():
    d = pd.concat([rows("a", [0.9] * 6, [0.9] * 6), rows("b", [0.0] * 6, [0.0] * 6)])
    out = record.records(d)
    assert out["a"]["1"]["high_days"] == 6 and out["b"]["1"]["high_days"] == 0


def test_comparison_needs_both_counts_and_spells_and_says_which_is_closer():
    observed = ([0.9, 0.9] + [0.0] * 5) * 6
    r = record.records(rows("a", observed, observed))["a"]["1"]
    assert r["comparable"] and r["spells"] == 6
    assert r["against_long_run"]["verdict"] == "closer"


def test_the_previous_day_reference_is_the_last_whole_day_before_the_issue_day():
    # Twelve High and twelve quiet days in six spells. A lead-1 forecast for day n was issued on day n-1, so the
    # reference is day n-2's observed index: with observed values repeating every 7 days, it is often wrong.
    observed = ([0.9, 0.9] + [0.0] * 5) * 6
    d = pd.concat([rows("a", observed, observed, lead=0), rows("a", observed, observed, lead=1)])
    against = record.records(d)["a"]["1"]["against_previous"]
    assert against["days"] == len(observed) - 2   # the first two days have no earlier observation
    assert against["verdict"] == "closer"


def test_the_2027_primary_window_is_left_out(tmp_path):
    f = tmp_path / "v.csv"
    pd.concat([rows("a", [0.9], [0.9], start="2027-04-30"), rows("a", [0.9], [0.9], start="2027-05-01")]).to_csv(f, index=False)
    assert len(record.read(f)) == 1
