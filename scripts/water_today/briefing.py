"""The words of Water Today: what each figure means, and the daily and weekly briefings.

Every sentence is a fixed template filled from the data file, so the same data always gives the same words. No model
writes any of it. Each briefing sentence names the metrics it uses, and a test checks that its numbers are theirs.
"""

from __future__ import annotations

import pandas as pd

LONDON = "Europe/London"
FEED = "The nine English water companies' live storm overflow feeds, National Storm Overflow Hub, CC BY 4.0"
LEVELS = "Environment Agency real-time flood-monitoring API (Beta), Open Government Licence v3.0"
RETURNS = "Environment Agency storm overflow annual returns, Open Government Licence v3.0"
CAVEAT = ("A count of discharges says nothing of how much was discharged or what is in the water. "
          "It is not a measure of contamination and not swimming advice.")


def when(iso: str) -> str:
    return pd.Timestamp(iso).tz_convert(LONDON).strftime("%H:%M on %-d %B %Y")


def day(d: str) -> str:
    return pd.Timestamp(d).strftime("%-d %B %Y")


def n(x: float) -> str:
    return f"{x:,}"


def pct(a: int, b: int) -> str:
    """A share as a whole per cent, or '-' with nothing to divide by; never '0%' for some."""
    if not b:
        return "-"
    p = 100 * a / b
    return "under 1%" if 0 < p < 1 else f"{round(p)}%"


def count(a: int, one: str, many: str, zero: str = "No") -> str:
    return f"{zero} {many}" if a == 0 else f"{a:,} {one if a == 1 else many}"


def metrics(d: dict) -> dict[str, dict]:
    """One entry for each headline figure: value, `of` (its denominator), and in words what is counted, what it is
    counted from, when, and where it came from."""
    x, a, e = d["nation"], d["asof"], d["events"]
    ov, lev, rain = when(a["overflows"]), when(a["levels"]), day(a["rain_day"])
    cov = f"{n(x['live'])} of {n(x['overflows'])} overflows had a current reading. The rest were offline or their record had stopped updating."
    cov24 = (f"{n(x['read24'])} of {n(x['overflows'])} overflows had a current reading at least once on that day or the day before. "
             "A feed gives only each overflow's latest event, so a short discharge between two readings can be missed.")
    return {
        "now": {"label": "Discharging when last read", "value": x["now"], "of": x["live"], "of_words": "overflows with a current reading",
                "means": "Storm overflows whose monitor was reporting a discharge when the feeds were last read.",
                "coverage": cov, "asof": ov, "source": FEED},
        "new24": {"label": "Began in the last 24 hours", "value": x["new24"], "of": x["read24"], "of_words": "overflows read in that time",
                  "means": "Overflows with at least one discharge that began in the 24 hours to the last reading. An overflow counts once, however many times it started.",
                  "coverage": cov24, "asof": ov, "source": FEED},
        "end24": {"label": "Ended in the last 24 hours", "value": x["end24"], "of": x["read24"], "of_words": "overflows read in that time",
                  "means": "Overflows with at least one discharge that the company reported as ended in those 24 hours. The same overflow can also be in the figure for discharges that began.",
                  "coverage": cov24 + " An end is missed when a new discharge replaces it in the feed first, so this is the more likely of the two to be low.", "asof": ov, "source": FEED},
        "week": {"label": "Began in the last 7 days", "value": x["wk"], "of": x["steady"], "of_words": "overflows that reported every day for 15 days",
                 "means": "Overflows with at least one discharge that began in the 7 days to the last reading, among those with a current reading on every one of the last 15 days, so both weeks count the same overflows.",
                 "coverage": f"{n(x['steady'])} of {n(x['overflows'])} overflows are in the comparison.", "asof": ov, "source": FEED},
        "before": {"label": "Began in the 7 days before", "value": x["prev"], "of": x["steady"], "of_words": "the same overflows",
                   "means": "The same count for the 7 days before that.", "coverage": f"{n(x['steady'])} of {n(x['overflows'])} overflows are in the comparison.", "asof": ov, "source": FEED},
        "above": {"label": "River gauges above their typical range", "value": x["above"], "of": x["read"], "of_words": "gauges with a reading in the last 6 hours",
                  "means": "River gauges reading above the typical range the Environment Agency publishes for them. The range is one range for the whole year, so this does not say whether a river is high for the time of year.",
                  "coverage": f"{n(x['read'])} of {n(x['gauges'])} river gauges with a typical range had a recent reading.", "asof": lev, "source": LEVELS},
        "rising": {"label": "River gauges rising", "value": x["rising"], "of": x["moved_of"], "of_words": "gauges with a reading 24 hours earlier",
                   "means": "Gauges up by at least a tenth of their typical range since 24 hours before their latest reading.",
                   "coverage": f"{n(x['moved_of'])} of {n(x['read'])} gauges could be compared.", "asof": lev, "source": LEVELS},
        "falling": {"label": "River gauges falling", "value": x["falling"], "of": x["moved_of"], "of_words": "gauges with a reading 24 hours earlier",
                    "means": "Gauges down by at least a tenth of their typical range since 24 hours before their latest reading.",
                    "coverage": f"{n(x['moved_of'])} of {n(x['read'])} gauges could be compared.", "asof": lev, "source": LEVELS},
        "rain": {"label": "Rain at the middle gauge", "value": x["rain_mid"], "of": x["rain_gauges"], "of_words": "rain gauges",
                 "means": "The median of the gauges' totals for the day, midnight to midnight UTC: half the gauges had more, half had less. The gauges are not evenly spread, so it is not the average rain over the land.",
                 "coverage": f"{n(x['rain_gauges'])} gauges had at least 90% of the day's readings and a position. {n(d['health']['rain']['incomplete'])} more were incomplete.",
                 "asof": rain, "source": LEVELS},
        "long": {"label": "Reported as discharging for over a week", "value": e["long_running"], "of": x["now"], "of_words": "overflows discharging when last read",
                 "means": "Overflows whose current discharge began more than 7 days before the last reading. Some may be real and some may be a stuck monitor. The feed does not say which.",
                 "coverage": cov, "asof": ov, "source": FEED},
    }


def _rain(x: dict, d: dict, where: str) -> dict:
    if not x["rain_gauges"]:
        return {"text": f"No rain gauge {where} had a full day of readings on {day(d['asof']['rain_day'])}.", "uses": []}
    return {"text": f"On {day(d['asof']['rain_day'])} the middle one of {n(x['rain_gauges'])} Environment Agency rain gauges {where} recorded {x['rain_mid']} mm, and the wettest {x['rain_max']} mm.",
            "uses": ["rain_gauges", "rain_mid", "rain_max"]}


def _rivers(x: dict, d: dict, where: str) -> dict:
    if not x["read"]:
        return {"text": f"No river gauge {where} had a recent reading.", "uses": []}
    s = f"{n(x['above'])} of {n(x['read'])} river gauges {where} were above their typical range at {when(d['asof']['levels'])}."
    if x["moved_of"]:
        s += f" Over 24 hours {n(x['rising'])} rose and {n(x['falling'])} fell, of {n(x['moved_of'])} that could be compared."
    return {"text": s, "uses": ["above", "read", "rising", "falling", "moved_of"]}


def _overflows(x: dict, d: dict, where: str) -> dict:
    if not x["overflows"]:
        return {"text": f"No storm overflow in these feeds is {where}.", "uses": []}
    s = (f"{n(x['now'])} of {n(x['live'])} storm overflows {where} with a current reading {'was' if x['now'] == 1 else 'were'} reported as discharging at "
         f"{when(d['asof']['overflows'])}.")
    return {"text": s, "uses": ["now", "live"]}


def _new(x: dict) -> dict:
    return {"text": f"In the 24 hours before that, a discharge began at {n(x['new24'])} overflows and ended at {n(x['end24'])}.", "uses": ["new24", "end24"]}


def _week(x: dict) -> dict:
    w, p = x["wk"], x["prev"]
    s = f"Over 7 days a discharge began at {n(w)} overflows, against {n(p)} in the 7 days before, counting the same {n(x['steady'])} overflows both times."
    return {"text": s, "uses": ["wk", "prev", "steady"]}


def _missing(x: dict) -> dict:
    m = x["overflows"] - x["live"]
    return {"text": f"{n(m)} of {n(x['overflows'])} overflows had no current reading, so what they were doing is not known.", "uses": ["overflows", "live"]}


def _notices(d: dict) -> dict:
    f = d["floods"]
    return {"text": (f"{count(f['severe'], 'severe flood warning', 'severe flood warnings')}, {count(f['warnings'], 'flood warning', 'flood warnings', 'no')} and "
                     f"{count(f['alerts'], 'flood alert', 'flood alerts', 'no')} were in force in England at {when(d['asof']['levels'])}. "
                     "Official bathing notices could not be read in full for any nation, so none are counted here. That does not mean there are none."), "uses": ["floods"]}


def briefings(d: dict) -> dict:
    x = d["nation"]
    eng = "in the nine English companies' feeds"
    out = {"daily": [_overflows(x, d, eng), _new(x), _missing(x), _rain(x, d, "in England"), _rivers(x, d, "in England"), _notices(d)],
           "weekly": [_week(x), _overflows(x, d, eng), _rivers(x, d, "in England"), _missing(x), _notices(d)], "districts": {}}
    for r in d["districts"]:
        w = "in this district"
        out["districts"][r["name"]] = [_overflows(r, d, w), *([_new(r)] if r["overflows"] else []), _rain(r, d, w), _rivers(r, d, w)]
    return out


def as_text(d: dict, kind: str) -> str:
    """The briefing as plain text to paste, with its definitions and credits."""
    m = d["metrics"]
    use = {"daily": ("now", "new24", "end24", "rain", "above", "rising"), "weekly": ("week", "before", "now", "above")}[kind]
    head = {"daily": "Water Today, daily briefing", "weekly": "Water Today, weekly briefing"}[kind]
    lines = [f"{head}: {when(d['asof']['overflows'])}", "PROTOTYPE. Not published by SwimSignal and not for quotation.", ""]
    lines += [f"- {s['text']}" for s in d["briefing"][kind]]
    lines += ["", CAVEAT, "", "How each figure is counted"]
    lines += [f"- {m[k]['label']}: {m[k]['means']} {m[k]['coverage']}" for k in use]
    lines += ["", "Sources", f"- {FEED}", f"- {LEVELS}", "", "Written by fixed rules from the data, not by a language model."]
    return "\n".join(lines) + "\n"
