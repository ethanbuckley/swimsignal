"""The E. coli rain window ends at 12:00 Europe/London wall-clock time on every target day, clock-change days
included (Ethan, 16 Dec 2026): 11:00 UTC in summer time, 12:00 UTC in winter. Local midnight plus 12 hours, the rule
before, gave 13:00 on 28 Mar 2027 and 11:00 on 31 Oct 2027."""
import numpy as np
import pandas as pd
import pytest

from dipcast.model import ecoli
from dipcast.model.forecast import day_grid


@pytest.mark.parametrize("day,utc", [
    ("2027-03-27", "12:00"), ("2027-03-28", "11:00"), ("2027-03-29", "11:00"),
    ("2027-07-01", "11:00"),
    ("2027-10-30", "11:00"), ("2027-10-31", "12:00"), ("2027-11-01", "12:00"),
    ("2026-10-25", "12:00"), ("2027-01-15", "12:00"),
])
def test_window_ends_at_local_midday(day, utc):
    for given in (pd.Timestamp(day), pd.Timestamp(day, tz="Europe/London")):
        t = ecoli.window_ends([given])[0]
        assert t.strftime("%H:%M") == "12:00" and t.tz_convert("UTC").strftime("%H:%M") == utc
        assert t.date() == pd.Timestamp(day).date()


def test_the_forecasts_days_across_both_changes_all_end_at_midday_with_48_hours_each():
    for now in ("2027-03-26 07:00", "2027-10-29 07:00"):
        days = day_grid(pd.Timestamp(now, tz="Europe/London"), 2, 4)
        ends = ecoli.window_ends(days)
        assert (ends.strftime("%H:%M") == "12:00").all()
        hours = pd.date_range(ends[0] - pd.Timedelta(hours=60), ends[-1], freq="h")
        r48, r24 = ecoli.rain_windows(pd.Series(1.0, index=hours), ends)
        assert np.array_equal(r48, np.full(len(days), 48.0)) and np.array_equal(r24, np.full(len(days), 24.0))
