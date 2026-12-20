"""RECOVERY-1's issue and target rules (docs/RIVER-RECOVERY-2026-12.md), on made-up series."""
import importlib.util
from datetime import date, timedelta
from pathlib import Path

spec = importlib.util.spec_from_file_location("rb", Path(__file__).parents[1] / "scripts" / "river_recovery" / "recovery_backtest.py")
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)
D0 = date(2020, 1, 1)


def series(vals):
    return {D0 + timedelta(days=i): v for i, v in enumerate(vals) if v is not None}


def test_one_issue_per_spell_on_its_first_falling_day():
    s = series([0.5, 1.2, 1.5, 1.4, 1.3, 1.1, 0.9, 0.8, 1.3, 1.2, 0.7] + [0.5] * 20)
    iss = rb.issues(s, 1.0, D0, D0 + timedelta(days=30))
    assert [(i["day"], i["k"]) for i in iss] == [("2020-01-04", 3), ("2020-01-10", 1)]


def test_missing_day_before_return_drops_the_target():
    s = series([0.5, 1.5, 1.4, None, 0.8] + [0.5] * 20)
    assert rb.issues(s, 1.0, D0, D0 + timedelta(days=20))[0]["k"] is None


def test_not_back_within_14_days_is_censored():
    s = series([0.5, 1.5, 1.4] + [1.3] * 20)
    assert rb.issues(s, 1.0, D0, D0 + timedelta(days=5))[0]["k"] == rb.CENSOR


def test_recession_prediction():
    assert rb.c1_predict(2.0, 0.5, 0.5, 1.0) == 2      # 0.5 + 1.5 * 0.25 = 0.875
    assert rb.c1_predict(2.0, 0.5, 0.99, 1.0) == rb.CENSOR


def test_read_series_takes_highest_valid_row():
    text = ('"measure","dateTime","date","value","completeness","quality","qcode"\n'
            '"m","2020-01-01T01:00:00","2020-01-01","1.2","Complete","Good",""\n'
            '"m","2020-01-01T05:00:00","2020-01-01","1.5","Incomplete","Unchecked",""\n'
            '"m","2020-01-02T05:00:00","2020-01-02","","Incomplete","Missing",""\n'
            '"m","2020-01-03T05:00:00","2020-01-03","9","Complete","Rejected",""\n')
    assert rb.read_series(text) == {date(2020, 1, 1): 1.5}
