"""Which EA water days come before a sample (src/dipcast/notebook_windows.py): 09:00-to-09:00 GMT days, GMT
timestamps all year, UK local sample times, and a pre-sample window that never ends after the sample."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from dipcast import notebook_windows as W

UK = ZoneInfo("Europe/London")
Z = timezone.utc


def uk(*a):
    return datetime(*a, tzinfo=UK)


def test_a_water_day_runs_09_to_09_gmt_and_09_00_starts_its_own_day():
    assert W.start(date(2021, 1, 19)) == datetime(2021, 1, 19, 9, tzinfo=Z)
    assert W.end(date(2021, 1, 19)) == datetime(2021, 1, 20, 9, tzinfo=Z)
    assert W.label_of(datetime(2021, 1, 20, 8, 45)) == date(2021, 1, 19)     # a maximum at 08:45 GMT: the day before
    assert W.label_of(datetime(2021, 1, 20, 9, 0)) == date(2021, 1, 20)      # 09:00 GMT: its own day
    # The same rule in summer: timestamps are GMT, not BST.
    assert W.label_of(datetime(2021, 7, 11, 8, 59)) == date(2021, 7, 10)


@pytest.mark.parametrize("sampled, known, last_label, ends", [
    # Date only, winter: the day starts 00:00 GMT; the last whole water day ends 09:00 GMT the day before.
    (uk(2021, 1, 20), False, date(2021, 1, 18), datetime(2021, 1, 19, 9, tzinfo=Z)),
    # Date only, summer: the day starts 23:00 GMT the day before; still ends 09:00 GMT the day before.
    (uk(2021, 7, 12), False, date(2021, 7, 10), datetime(2021, 7, 11, 9, tzinfo=Z)),
    # Time known, 08:30 BST = 07:30 GMT: before 09:00 GMT, so the day ending 09:00 GMT today is after the sample.
    (uk(2021, 7, 12, 8, 30), True, date(2021, 7, 10), datetime(2021, 7, 11, 9, tzinfo=Z)),
    # 09:30 BST = 08:30 GMT: still before 09:00 GMT.
    (uk(2021, 7, 12, 9, 30), True, date(2021, 7, 10), datetime(2021, 7, 11, 9, tzinfo=Z)),
    # 10:00 BST = 09:00 GMT exactly: the day ending then counts (it ends at the sample, not after).
    (uk(2021, 7, 12, 10, 0), True, date(2021, 7, 11), datetime(2021, 7, 12, 9, tzinfo=Z)),
    # 09:00 GMT in winter, the same boundary.
    (uk(2021, 1, 20, 9, 0), True, date(2021, 1, 19), datetime(2021, 1, 20, 9, tzinfo=Z)),
    (uk(2021, 1, 20, 8, 59), True, date(2021, 1, 18), datetime(2021, 1, 19, 9, tzinfo=Z)),
    # The clock changes: 28 March 2021 (a 23-hour day) and 31 October 2021 (a 25-hour day), date only and timed.
    (uk(2021, 3, 28), False, date(2021, 3, 26), datetime(2021, 3, 27, 9, tzinfo=Z)),
    (uk(2021, 3, 29), False, date(2021, 3, 27), datetime(2021, 3, 28, 9, tzinfo=Z)),   # starts 23:00 GMT on the 28th
    (uk(2021, 3, 28, 10, 30), True, date(2021, 3, 27), datetime(2021, 3, 28, 9, tzinfo=Z)),   # 10:30 BST = 09:30 GMT
    (uk(2021, 10, 31), False, date(2021, 10, 29), datetime(2021, 10, 30, 9, tzinfo=Z)),   # starts 23:00 GMT on the 30th
    (uk(2021, 11, 1), False, date(2021, 10, 30), datetime(2021, 10, 31, 9, tzinfo=Z)),
    (uk(2021, 10, 31, 9, 30), True, date(2021, 10, 30), datetime(2021, 10, 31, 9, tzinfo=Z)),   # 09:30 GMT, after the change
])
def test_the_pre_sample_window_ends_at_or_before_the_cutoff(sampled, known, last_label, ends):
    c = W.cutoff(sampled, known)
    assert W.last_before(c) == last_label and W.end(last_label) == ends
    assert ends <= c                                     # never after the sample, nor after the day's start
    assert W.end(last_label + timedelta(days=1)) > c     # and the next water day would be


def test_a_date_only_cutoff_is_the_start_of_the_uk_day():
    assert W.cutoff(uk(2021, 1, 20, 15), False) == datetime(2021, 1, 20, 0, tzinfo=Z)
    assert W.cutoff(uk(2021, 7, 12, 15), False) == datetime(2021, 7, 11, 23, tzinfo=Z)


def days(*pairs):
    return {d: v for d, v in pairs}


def test_rain_before_is_two_whole_days_and_around_is_descriptive():
    r = W.rain(days(("2021-01-17", 1.0), ("2021-01-18", 11.8), ("2021-01-19", 39.4), ("2021-01-20", 26.4)),
               uk(2021, 1, 20), False, last="2021-12-31")
    b, a = r["before"], r["around"]
    assert (b["labels"], b["mm"], b["from"], b["to"]) == (["2021-01-17", "2021-01-18"], 12.8, "2021-01-17T09:00Z", "2021-01-19T09:00Z")
    assert b["how"] == "start of the sampling day, UK time"
    # The heavy rain from 09:00 GMT on the 19th is not "before": it is only in the descriptive window.
    assert (a["labels"], a["mm"]) == (["2021-01-19", "2021-01-20"], 65.8) and a["how"].startswith("descriptive")


def test_a_missing_day_is_no_total_and_unpublished_days_are_said_apart():
    r = W.rain(days(("2021-01-18", 2.0)), uk(2021, 1, 20), False, last="2021-01-19")
    assert r["before"]["mm"] is None and r["before"]["missing"] == ["2021-01-17"]
    assert r["around"]["mm"] is None and r["around"]["not_published"] == ["2021-01-20"]


def test_level_before_is_one_water_day_and_around_the_higher_of_two():
    lv = W.level(days(("2021-01-18", 1.212), ("2021-01-19", 2.542), ("2021-01-20", 2.463)), uk(2021, 1, 20, 8, 0), True)
    assert (lv["before"]["labels"], lv["before"]["m"]) == (["2021-01-18"], 1.212)
    assert lv["around"]["m"] == 2.542 and "after the sample" in lv["around"]["how"]
