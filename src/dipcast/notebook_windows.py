"""Which EA daily values come before a sample, for the community notebook (src/dipcast/notebook.py).

The EA Hydrology API's daily rain totals and daily level maxima are on "water days" of 09:00 to 09:00 GMT, and its
timestamps are GMT all year (no clock change). Checked on 20 December 2026 against the 15-minute series at Grimwith
(rain) and Ilkley (level), recorded in docs/NOTEBOOK-2026-12.md:

- a rain total timestamped 09:00 on D is the rain from 09:00 GMT on D to 09:00 GMT on D+1 (January and July);
- a daily maximum level is timestamped at the moment of the maximum, inside its 09:00-to-09:00 GMT window, so two
  maxima can carry the same calendar date: a value belongs to the window that starts at 09:00 GMT on the date of
  (timestamp minus 9 hours);
- the 15-minute series has 96 readings on both clock-change days of 2021, including 01:00 to 02:00 GMT on 28 March,
  an hour that UK clocks skip, so the timestamps are not UK local time.

Here a water day is named by the date its window starts ("label"). A sample's time is UK local time. Two windows are
kept apart, and only the first is "before the sample":

- **before**: the two latest water days that end at or before a cutoff. The cutoff is the sample time when the group
  gave one, else the start of the sampling day in UK time (00:00 GMT in winter, 23:00 GMT the day before in summer),
  because a sample with only a date may have been taken at any time that day. With a date only, the window ends at
  09:00 GMT the day before the sample: a day and a half of rain just before the sample is left out rather than risk
  counting rain that fell after it.
- **around**: the water days labelled D-1 and D, 09:00 GMT the day before to 09:00 GMT the day after, which hold the
  whole UK sampling day in both seasons. Descriptive only: it may include rain after the sample, says so, and is
  never used as a pre-sample value.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
DAY_START = timedelta(hours=9)        # a water day starts at 09:00 GMT
RULE = "water-days-09gmt-v1"


def label_of(t: datetime) -> date:
    """The water day holding a GMT moment: 09:00 GMT is the first moment of its own day."""
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return (t.astimezone(timezone.utc) - DAY_START).date()


def start(label: date) -> datetime:
    return datetime.combine(label, time(0), timezone.utc) + DAY_START


def end(label: date) -> datetime:
    return start(label) + timedelta(days=1)


def cutoff(sampled_at: datetime, time_known: bool) -> datetime:
    """The moment a pre-sample value must end by: the sample time if known, else 00:00 UK time on the sampling day."""
    local = sampled_at.astimezone(UK) if sampled_at.tzinfo else sampled_at.replace(tzinfo=UK)
    if not time_known:
        local = datetime.combine(local.date(), time(0), UK)
    return local.astimezone(timezone.utc)


def last_before(c: datetime) -> date:
    """The latest water day whose end is at or before the cutoff."""
    return label_of(c) - timedelta(days=1)


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def _window(labels: list[date], days: dict[str, float], how: str, last: str | None) -> dict:
    vals = [days.get(d.isoformat()) for d in labels]
    # A day after the series' last published day is "not published yet", not missing data.
    later = [d.isoformat() for d, v in zip(labels, vals) if v is None and last is not None and d.isoformat() > last]
    gone = [d.isoformat() for d, v in zip(labels, vals) if v is None and d.isoformat() not in later]
    out = {"from": _iso(start(labels[0])), "to": _iso(end(labels[-1])), "labels": [d.isoformat() for d in labels],
           "values": vals, "how": how}
    if later:
        out["not_published"] = later
    if gone:
        out["missing"] = gone
    return out


def rain(days: dict[str, float], sampled_at: datetime, time_known: bool, last: str | None = None) -> dict:
    """{before, around} for rain: before sums two whole water days ending by the cutoff, or is None where either is
    missing (never a partial sum); around is the two days holding the UK sampling day, labelled descriptive."""
    x = last_before(cutoff(sampled_at, time_known))
    b = _window([x - timedelta(days=1), x], days, "sample time" if time_known else "start of the sampling day, UK time", last)
    b["mm"] = None if None in b["values"] else round(sum(b["values"]), 1)
    d = (sampled_at.astimezone(UK) if sampled_at.tzinfo else sampled_at).date()
    a = _window([d - timedelta(days=1), d], days, "descriptive: may include rain after the sample", last)
    a["mm"] = None if None in a["values"] else round(sum(a["values"]), 1)
    return {"rule": RULE, "before": b, "around": a}


def level(days: dict[str, float], sampled_at: datetime, time_known: bool, last: str | None = None) -> dict:
    """{before, around} for the daily maximum level: before is the one water day ending by the cutoff; around the
    highest of the two days holding the UK sampling day, labelled descriptive (the peak may be after the sample)."""
    x = last_before(cutoff(sampled_at, time_known))
    b = _window([x], days, "sample time" if time_known else "start of the sampling day, UK time", last)
    b["m"] = b["values"][0]
    d = (sampled_at.astimezone(UK) if sampled_at.tzinfo else sampled_at).date()
    a = _window([d - timedelta(days=1), d], days, "descriptive: the highest level may be after the sample", last)
    a["m"] = None if None in a["values"] else max(a["values"])
    return {"rule": RULE, "before": b, "around": a}
