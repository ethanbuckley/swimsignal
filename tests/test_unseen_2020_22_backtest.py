"""The unseen 2020-22 backtest's harness (docs/UNSEEN-2020-22-BACKTEST-PROTOCOL.md): the earlier-year period, the
status rule across the year boundary, the covariate stand-in, the bar's verdicts and the calibration line, on
synthetic rows."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import unseen_2020_22_backtest as m  # noqa: E402

LST_GLOBALS = ("DAY0", "N_DAYS", "T0", "T_END")


@pytest.fixture
def period():
    """set_period moves #254's module dates; put them back for the other harness tests."""
    saved = {g: getattr(m.lst, g) for g in LST_GLOBALS}
    yield
    for g, v in saved.items():
        setattr(m.lst, g, v)


def test_set_period_covers_the_year_before_and_the_year(period):
    m.set_period(2022)
    assert m.lst.DAY0 == pd.Timestamp("2021-01-01", tz="UTC")
    assert m.lst.N_DAYS == 365 + 365
    assert m.lst.T0 == pd.Timestamp("2021-12-01", tz="UTC")
    assert m.lst.T_END == pd.Timestamp("2023-01-01", tz="UTC")
    assert m.days_in(2021) == 365 and m.days_in(2024) == 366


def test_status_known_uses_each_years_own_rule(period):
    m.set_period(2022)
    day0 = m.lst.DAY0
    ev = pd.DataFrame({"site_id": ["A", "B"],
                       "event_start": [day0 + pd.Timedelta(days=364, hours=22), day0 + pd.Timedelta(days=370, hours=1)],
                       "event_end": [day0 + pd.Timedelta(days=365, hours=2), day0 + pd.Timedelta(days=370, hours=3)]})
    # A is known in 2021 and 2022; B only in 2022.
    st = m.StatusY(ev, pd.Index(["A", "B"]), {"A"}, {"A", "B"}, m.days_in(2021))
    sites = pd.Series(["A", "B", "B"])
    days = pd.Series([pd.Timestamp("2022-01-01", tz="UTC"), pd.Timestamp("2022-01-03", tz="UTC"),
                      pd.Timestamp("2022-01-10", tz="UTC")])
    f = st.features(sites, days, 0)
    # A ran through 00:00 of 1 January 2022 and spilled on 31 December 2021 (known in 2021)
    assert f.loc[0, "spilling_at_issue"] == 1 and f.loc[0, "spill_hours_24h"] == pytest.approx(2.0)
    # B's 7-day window on 3 January reads 2021 days, unknown for B; by 10 January it reads 2022 days only
    assert np.isnan(f.loc[1, "spill_days_7d"]) and f.loc[1, "spilling_at_issue"] == 0
    assert f.loc[2, "spill_days_7d"] == 1


def _returns(lta_2021: bool) -> pd.DataFrame:
    rows = []
    for year in (2021, 2022):
        for sid, sp in (("N1", 12.0), ("N2", 0.0), ("N3", 40.0)):
            rows.append({"site_id": sid, "company": "Northumbrian Water", "year": year, "lat": 55.0, "lon": -1.6,
                         "spills": sp + year - 2021, "spill_hours": 3 * sp, "edm_operational_pct": 99.0,
                         "lta_spills": (sp + 0.5) if (year == 2022 or lta_2021) else np.nan})
    return pd.DataFrame(rows)


def _events() -> pd.DataFrame:
    t = pd.Timestamp("2022-03-01 10:00", tz="UTC")
    return pd.DataFrame({"site_id": ["N1", "N3"], "event_start": [t, t], "event_end": [t, t]})


def test_counted_spills_stand_in_where_the_return_has_no_long_term_average():
    sites, _counts, info = m.covariate_sites(_returns(lta_2021=False), _events(), ["Northumbrian Water"], 2022)
    got = dict(zip(sites["site_id"], sites["lta_spills"], strict=True))
    # 2022 rows read the 2021 return: its own counted spills (12, 40), never the 2022 return's (13, 41).
    # N2 has no 2022 event and its 2022 return says 1 spill: not covered, so the frozen rule drops it.
    assert got == {"N1": 12.0, "N3": 40.0}
    assert info["covariate_return"] == 2021 and info["lta_stand_in"] is not None


def test_the_long_term_average_is_kept_where_the_return_has_one():
    sites, _counts, info = m.covariate_sites(_returns(lta_2021=True), _events(), ["Northumbrian Water"], 2022)
    got = dict(zip(sites["site_id"], sites["lta_spills"], strict=True))
    assert got["N1"] == 12.5 and info["lta_stand_in"] is None


def test_cell_and_verdict():
    assert m.cell_state(-0.01, -0.02, -0.001) == "below"
    assert m.cell_state(-0.01, -0.02, 0.001) == "spans zero"
    assert m.cell_state(0.01, 0.001, 0.02) == "above"
    below = {f"c{i}": "below" for i in range(6)}
    assert m.verdict_of(below) == "pass"
    assert m.verdict_of({**below, "c0": "spans zero"}) == "inconclusive"
    assert m.verdict_of({**below, "c0": "spans zero", "c1": "above"}) == "fail"


def test_calibration_line_is_observed_over_forecast_at_040_and_above():
    y = np.array([1, 0, 1, 1, 0], float)
    p = np.array([0.5, 0.5, 0.39, 0.8, 0.1])
    r = m.calibration_rows("x", 1, "all", "all", y, p)
    assert r["rows_at_or_above"] == 3 and r["spill_rows"] == 2
    assert r["observed_over_forecast"] == pytest.approx(2 / 1.8)
    empty = m.calibration_rows("x", 1, "all", "all", y, np.zeros(5))
    assert empty["rows_at_or_above"] == 0 and empty["observed_over_forecast"] is None
