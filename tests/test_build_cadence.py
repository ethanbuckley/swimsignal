"""scripts/build_cadence.py's day rule: the scorer's 6 polls and 8 hours, with the stretches over midnight counted."""

import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_cadence as bc  # noqa: E402

UTC = timezone.utc


def every(hours: float, start: datetime, end: datetime) -> list[datetime]:
    out, t = [], start
    while t < end:
        out.append(t)
        t += timedelta(hours=hours)
    return out


def test_every_three_hours_passes_and_ten_hours_apart_fails():
    d = date(2026, 12, 10)   # GMT: UK days are UTC days
    three = every(3, datetime(2026, 12, 9, 23, tzinfo=UTC), datetime(2026, 12, 11, 3, tzinfo=UTC))
    row = bc.day_rows(three, d, d)[0]
    assert row["builds"] == 8 and row["longest_gap_h"] == 3.0 and row["passes"]
    ten = every(10, datetime(2026, 12, 9, 20, tzinfo=UTC), datetime(2026, 12, 11, 12, tzinfo=UTC))
    assert not bc.day_rows(ten, d, d)[0]["passes"]


def test_a_long_stretch_over_midnight_fails_the_next_day_too():
    # Six builds bunched in the afternoon of the 10th, then nothing until 09:00 on the 11th: the 11th's first stretch
    # runs from the 10th's last build, as the scorer's gap from the last poll before midnight does.
    starts = every(1, datetime(2026, 12, 10, 12, tzinfo=UTC), datetime(2026, 12, 10, 18, tzinfo=UTC))
    starts += every(2, datetime(2026, 12, 11, 9, tzinfo=UTC), datetime(2026, 12, 12, 1, tzinfo=UTC))
    r10, r11 = bc.day_rows(starts, date(2026, 12, 10), date(2026, 12, 11))
    assert r10["builds"] == 6 and r10["longest_gap_h"] == 16.0 and not r10["passes"]
    assert r11["longest_gap_h"] == 16.0 and not r11["passes"]


def test_five_builds_fail_however_close_and_triggers_are_counted():
    d = date(2026, 12, 10)
    starts = every(4, datetime(2026, 12, 10, 2, tzinfo=UTC), datetime(2026, 12, 10, 22, tzinfo=UTC))
    starts = [datetime(2026, 12, 9, 22, tzinfo=UTC)] + starts + [datetime(2026, 12, 11, 2, tzinfo=UTC)]
    events = ["schedule"] + ["workflow_dispatch", "push", "workflow_dispatch", "schedule", "workflow_dispatch"] + ["push"]
    row = bc.day_rows(starts, d, d, events)[0]
    assert row["builds"] == 5 and row["longest_gap_h"] == 8.0 and not row["passes"], "8 h is allowed; 5 builds are not"
    assert row["by_trigger"] == {"workflow_dispatch": 3, "push": 1, "schedule": 1}


def test_the_uk_day_follows_british_summer_time():
    # 23:30 UTC on 1 July is 00:30 on 2 July in London, so it belongs to the 2nd.
    starts = [datetime(2026, 7, 1, 23, 30, tzinfo=UTC)]
    r1, r2 = bc.day_rows(starts, date(2026, 7, 1), date(2026, 7, 2))
    assert r1["builds"] == 0 and r2["builds"] == 1
