"""High and low water at the nearest tide gauge, on a beach's water page: the gauge's times, named and placed.

What was shown (docs/TIDE-TIMES-2026-12.md, tide-v2's read): the model tide frozen in tide-v1, moved by a gauge's own
offset, gave high and low water within tide-v1's bars at that gauge on 185 days it had never seen, at 31 of 35 national
gauges and 16 of 17 Irish ones. What was not: that a gauge's times hold at a beach nearby. A correction carried from
one gauge to another 10 km away held at only half of them. So the page names the gauge and its distance, says the
times are the gauge's, and gives that gauge's own error on the unseen days. Ethan's decision, 8 Dec 2026 (DESIGN.md,
"Tide times at the nearest gauge").

Which beaches: those with a tide-stream fit (a sea square within 3 km, tide_stream.py), with a gauge that passed
within REACH_KM, and no scored gauge of any network that failed within WITHHOLD_KM (tide-v1's rule). Low water only
where the named gauge passed it and no gauge within WITHHOLD_KM failed it. The numbers are data/raw/tide_gauges.json
(scripts/make_tide_gauges.py). Since 23 Dec 2026 they hold six small tides the sea model leaves out, without which
times ran up to 20 minutes early, then late, in some weeks (tide-v3 in the same record); the sums are tide_times.py, the code TIDE-TIMES froze. No request.
"""

from __future__ import annotations

import json
import math
import os
from datetime import UTC, date, datetime, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from dipcast import tide_times

FILE = Path(__file__).resolve().parents[2] / "data" / "raw" / "tide_gauges.json"
REACH_KM = 20 * 1.609344      # 20 miles, the reach Plan a swim and Nearby already use
WITHHOLD_KM = 15.0            # tide-v1: a failing gauge withholds the item from beaches within 15 km
ROUND_MIN = 5
# A turn both of whose sides are under this share of the tide around it is a ripple, not a tide of its own. Weymouth's
# low water has two dips, and until 23 Dec 2026 the page named the small rise between them high water (12:15 on a day
# whose high waters were 05:45 and 18:20). Over a year Weymouth is the only one of the 47 gauges with any.
RIPPLE = 0.25
SHOWN = 5   # days on the page: the build's day and the four after it (days 3 to 5 checked 11 Dec 2026, TIDE-TIMES)
# One day more than is shown, hidden: after midnight, until the next build, the page's script (water_pages.DAY_SCRIPT)
# drops the build's day, which has passed, and shows this one, so the reader still sees two days from their own.
DAYS = SHOWN + 1
ZONES = {"ireland": ZoneInfo("Europe/Dublin")}
UK = ZoneInfo("Europe/London")
CREDIT = ('Sea model: generated using E.U. Copernicus Marine Service Information; '
          '<a href="https://doi.org/10.48670/moi-00054">doi.org/10.48670/moi-00054</a>.')
READINGS = {"national": "Gauge readings: Environment Agency, the UK national tide gauge network, Open Government "
                        "Licence v3.0.",
            "ie": "Gauge readings: Marine Institute, Irish National Tide Gauge Network, CC BY 4.0."}

# Gauges fitted to their own past readings (scripts/coast_measured/make_tide_own.py). OFF unless DIPCAST_OWN_TIDE_GAUGES
# is "on": the pages are then exactly as without them.
OWN_ENV = "DIPCAST_OWN_TIDE_GAUGES"
OWN_FILE = FILE.with_name("tide_gauges_own.json")
_GESLA = 'taken from <a href="https://doi.org/10.5281/zenodo.22712060">GESLA 4.1</a> (CC BY 4.0) and fitted by SwimSignal.'
OWN_CREDITS = {"regional": "Gauge readings: Regional Coastal Monitoring Programmes of England. Contains public sector "
                           "information licensed under the Open Government Licence v3.0, " + _GESLA,
               "ie_own": "Gauge readings: Marine Institute, Irish National Tide Gauge Network, CC BY 4.0, " + _GESLA}

_doc: dict | None = None


def read() -> dict:
    """The file, or an empty one when it is missing or unreadable: the pages then have no section."""
    global _doc
    if _doc is None:
        try:
            _doc = json.loads(FILE.read_text())
        except (OSError, ValueError):
            _doc = {"gauges": {}, "failing": {"high": [], "low": []}}
        if os.environ.get(OWN_ENV, "off").strip().lower() in ("on", "1"):
            try:
                more = json.loads(OWN_FILE.read_text(encoding="utf-8"))
                _doc = {**_doc, "gauges": {**_doc["gauges"], **more["gauges"]},
                        "failing": {item: _doc["failing"].get(item, []) + more["failing"][item] for item in ("high", "low")}}
            except (OSError, ValueError, KeyError):
                pass   # without the file, the gauges the page already had
    return _doc


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    r = math.pi / 180
    h = (math.sin((b[0] - a[0]) * r / 2) ** 2
         + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def pick(at: tuple[float, float] | None, doc: dict | None = None) -> dict | None:
    """The gauge a beach at `at` names: {"id", "gauge", "km", "items"}, items ("high",) or ("high", "low"). None when
    nothing passed within REACH_KM, or a gauge that failed high water is within WITHHOLD_KM."""
    doc = doc or read()
    if not at:
        return None
    near_fail = {item: any(km(at, (f[0], f[1])) <= WITHHOLD_KM for f in doc["failing"].get(item, []))
                 for item in ("high", "low")}
    if near_fail["high"]:
        return None
    best = min(((km(at, (g["lat"], g["lon"])), gid) for gid, g in doc["gauges"].items() if g["high"]["pass"]),
               default=None)
    if best is None or best[0] > REACH_KM:
        return None
    g = doc["gauges"][best[1]]
    items = ("high", "low") if g["low"]["pass"] and not near_fail["low"] else ("high",)
    return {"id": best[1], "gauge": g, "km": best[0], "items": items}


def _rounded(t: datetime) -> datetime:
    m = (t.hour * 60 + t.minute + t.second / 60 + ROUND_MIN / 2) // ROUND_MIN * ROUND_MIN
    return t.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=m)


def _main(found: list[tuple[float, float, str]]) -> list[tuple[float, float, str]]:
    """High and low waters without the small rise between two dips of one low water, or the small dip between two peaks
    of one high water (RIPPLE). Both dips, or both peaks, stay. The first two and last two turns are never judged."""
    rise = [abs(a[1] - b[1]) for a, b in zip(found, found[1:], strict=False)]
    return [t for i, t in enumerate(found)
            if not 2 <= i < len(found) - 2 or max(rise[i - 1], rise[i]) >= RIPPLE * min(rise[i - 2], rise[i + 1])]


def times(gauge: dict, items: tuple[str, ...], first: date, zone: ZoneInfo = UK) -> list[tuple[date, dict]]:
    """[(day, {"high": [datetime, ...], "low": [...]})] for DAYS local days from `first`: tide-v1's high and low
    waters at the gauge, each moved by the gauge's own offset for its kind, rounded to ROUND_MIN minutes, local time."""
    start = datetime(first.year, first.month, first.day, tzinfo=zone).astimezone(UTC)
    last = first + timedelta(days=DAYS)
    end = datetime(last.year, last.month, last.day, tzinfo=zone).astimezone(UTC)
    pad = 15 * 3600   # an offset can move a turning point across a day's edge, and _main needs the tides either side
    found = _main(tide_times.events(gauge["coef"], start.timestamp() - pad, (end - start).total_seconds() / 3600 + 2 * pad / 3600))
    days = [(first + timedelta(days=i), {item: [] for item in items}) for i in range(DAYS)]
    for unix_s, _, kind in found:
        if kind not in items:
            continue
        t = _rounded(datetime.fromtimestamp(unix_s - gauge["offset"][kind] * 60, UTC).astimezone(zone))
        for d, out in days:
            if t.date() == d:
                out[kind].append(t)
    return days


def _list(ts: list[datetime]) -> str:
    said = [t.strftime("%H:%M") for t in ts]
    return said[0] if len(said) == 1 else ", ".join(said[:-1]) + " and " + said[-1]


def _day(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def section(chosen: dict | None, distance: str, nation: str, now: datetime) -> list[str]:
    """The section's HTML lines, or none. chosen: pick(); distance: from the beach to the gauge in words, "8 miles
    north-east" (water_pages.miles_said)."""
    if not chosen:
        return []
    g, items = chosen["gauge"], chosen["items"]
    zone = ZONES.get(nation, UK)
    rows = []
    for d, found in times(g, items, now.astimezone(zone).date(), zone):
        parts = [f"{'high' if k == 'high' else 'low'} water about {_list(found[k])}" for k in items if found[k]]
        if parts:
            hide = " hidden" if len(rows) >= SHOWN else ""
            rows.append(f'<li data-day="{d.isoformat()}"{hide}>{_day(d)}: {"; ".join(parts)}</li>')
    if not rows:
        return []
    hi, lo = g["high"], g["low"]
    err = (f"high water at this gauge came typically within {round(hi['median_min'])} minutes of the time worked out, "
           f"and 9 times in 10 within {round(hi['p90_min'])}")
    if "low" in items:
        err += f"; low water typically within {round(lo['median_min'])}, and 9 times in 10 within {round(lo['p90_min'])}"
    how = ("SwimSignal worked these out from the gauge's own readings, June 2023 to May 2025. Over the next 12 months, "
           "which that work had not used, " if g.get("own") else
           "SwimSignal worked these out from the tide in the Copernicus Marine sea model at the gauge, with six small "
           "tides the model leaves out added, moved by the gauge's own average difference from its readings over a year. On days that work had not used, ")
    elsewhere = ("The tide at this beach can turn earlier or later than at the gauge." if g.get("own") else
                 "Moved to another gauge about 10 km away, a correction like this held at only half of them, so the "
                 "tide at this beach can turn earlier or later.")
    note = (f"{how}"
            f"{err}. {elsewhere} Tide only: wind and air pressure move the sea too. It says "
            "nothing about whether to swim.")
    if "low" not in items:
        note += " Low water is left out: it missed the check at this gauge or one within 15 km."
    return ['<h2 id="tide-times">Tide times at the nearest gauge</h2>',
            f"<p>At the {escape(g['name'])} tide gauge, {distance} of this beach. These are the gauge's times, not this "
            "beach's.</p>",
            f'<ul class="lines" data-days="{SHOWN}">' + "".join(rows) + "</ul>",
            f'<p class="small">{note} {OWN_CREDITS[g["network"]] if g.get("own") else READINGS[g["network"]] + " " + CREDIT}</p>']
