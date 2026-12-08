"""C1 on rain already fallen by the build, stage A (scripts/coastal_c1/fallen.py, docs/COASTAL-C1F-STATEMENT-2026-12.md)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "coastal_c1"))
import c1  # noqa: E402
import fallen  # noqa: E402


def test_the_window_ends_at_six_in_the_morning_on_the_samples_own_day():
    t = pd.Series(pd.to_datetime(["2015-07-01T10:55:00+00:00", "2015-07-01T23:30:00+00:00", "2015-05-01T04:10:00+00:00"]))
    got = fallen.issue_time_utc(t)
    # British Summer Time: 06:00 local is 05:00 UTC. 23:30 UTC on 1 July is 00:30 on 2 July in London.
    assert list(got.strftime("%Y-%m-%dT%H:%M")) == ["2015-07-01T05:00", "2015-07-02T05:00", "2015-05-01T05:00"]


def test_rain_after_six_is_left_out_and_a_short_window_is_not_covered(tmp_path):
    hours = pd.date_range("2015-06-27T00:00", "2015-07-01T23:00", freq="h", tz="UTC")
    rain = pd.Series(0.0, index=hours)
    rain[pd.Timestamp("2015-07-01T05:00", tz="UTC")] = 2.0      # the hour ending 06:00 local: in
    rain[pd.Timestamp("2015-07-01T06:00", tz="UTC")] = 9.0      # the next hour: after the build, out
    issue = fallen.issue_time_utc(pd.Series(pd.to_datetime(["2015-07-01T11:00:00+00:00"])))
    assert c1.window_sums(issue, rain, 24)[0][0] == 2.0 and c1.window_sums(issue, rain, 72)[0][0] == 2.0
    assert np.isnan(c1.window_sums(issue, rain.iloc[80:], 72)[0][0])


def test_the_verdict_follows_the_statements_table():
    base = {"exceedances": 1203, "difference_c1f_minus_c0": -0.0002, "interval_two_way": [-0.0004, -0.0001], "seasons_below_zero": 8}
    assert fallen.verdict(base) == "supported"
    assert fallen.verdict({**base, "interval_two_way": [-0.0004, 0.0001]}) == "mixed"
    assert fallen.verdict({**base, "seasons_below_zero": 5}) == "mixed"
    assert fallen.verdict({**base, "difference_c1f_minus_c0": 0.0}) == "not supported"
    assert fallen.verdict({**base, "exceedances": 299}) == "too few"


def test_a_gauge_hour_needs_all_four_quarters_and_drops_suspect_readings(tmp_path):
    import gzip
    import json

    q = lambda t, v, quality="Good": {"dateTime": t, "value": v, "quality": quality}  # noqa: E731
    items = [q(f"2015-07-01T04:{m:02d}:00", 0.5) for m in (0, 15, 30, 45)]                # the hour ending 05:00: whole
    items += [q(f"2015-07-01T05:{m:02d}:00", 1.0) for m in (0, 15, 30)]                   # three quarters: not an hour
    items += [q(f"2015-07-01T06:{m:02d}:00", 1.0, "Suspect" if m == 15 else "Good") for m in (0, 15, 30, 45)]
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw" / "m_2015.json.gz").write_bytes(gzip.compress(json.dumps({"items": items}).encode()))
    got = fallen.gauge_hours(tmp_path, "m", (2014, 2015))
    assert list(got.index.strftime("%H:%M")) == ["05:00"] and got.iloc[0] == 2.0
    assert fallen.gauge_hours(tmp_path, "other", (2015,)) is None
