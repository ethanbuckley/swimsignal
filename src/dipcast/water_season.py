"""The water temperature for the time of year at a river place (docs/DESIGN.md, "The water temperature against the same
weeks in past years", 20 December 2026). Idea 9 of the wildlife and nature brief.

The place's measured reading (build_site.attach_water_temperature: the nearest EA sensor on its river) against every
reading the same sensor sent within 15 days of the same date in earlier years, from data/processed/
water_temp_usual.v1.json (scripts/make_water_temp_usual.py, frozen; 2025 and before, so no reading being compared is in
its own baseline). No request.

Three words, from the baseline's 10th and 90th percentiles: "Colder" below the 10th, "Warmer" above the 90th, "Middle"
between. They name the years and never say "usual" (DESIGN.md, "The week's rain against the same weeks in 2023 to
2025"). A measurement against past measurements: never an estimate, never a forecast, nothing about whether the water
is clean or safe, and nothing about the level.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "water_temp_usual.v1.json"
UK = ZoneInfo("Europe/London")
log = logging.getLogger(__name__)


def read(path: Path = FILE) -> dict | None:
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and doc.get("schema") == "swimsignal.water-temp-usual" else None


def day_index(d: date) -> int:
    """0 for 1 January, 59 for 29 February, 365 for 31 December, in any year."""
    n = (d - date(d.year, 1, 1)).days
    leap = d.year % 4 == 0 and (d.year % 100 != 0 or d.year % 400 == 0)
    return n if leap or n < 59 else n + 1


def years_said(years: list[int]) -> str:
    """"2017 to 2025" when every year between is there, else the years named."""
    if years == list(range(years[0], years[-1] + 1)):
        return f"{years[0]} to {years[-1]}"
    return ", ".join(str(y) for y in years[:-1]) + " and " + str(years[-1])


def compare(temp_c: float, entry: list) -> str:
    lo, _, hi = entry[0], entry[1], entry[2]
    return "colder" if temp_c < lo else "warmer" if temp_c > hi else "middle"


def block(wt: dict, doc: dict) -> dict | None:
    """{"observed_at", "face", "html"} for a place's water_temp, or None where the sensor or the day has no baseline."""
    st = (doc.get("stations") or {}).get(wt.get("station_id"))
    t, at = wt.get("temp_c"), wt.get("observed_at")
    if not st or not isinstance(t, (int, float)) or not isinstance(at, str):
        return None
    try:
        when = datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone(UK)
    except ValueError:
        return None
    entry = (st.get("days") or [None] * 366)[day_index(when.date())]
    if not entry:
        return None
    lo, mid, hi, days, years = entry
    word = compare(t, entry)
    span = years_said(years)
    clock, day = when.strftime("%H:%M"), f"{when.day} {when.strftime('%B')}"
    where = wt.get("where") or "nearby"
    said = {"colder": f"Colder than 9 in 10 readings there in the same weeks of {span}.",
            "warmer": f"Warmer than 9 in 10 readings there in the same weeks of {span}.",
            "middle": f"Within the middle 8 in 10 of readings there in the same weeks of {span}."}[word]
    fig = {"colder": "Colder", "warmer": "Warmer", "middle": "Middle range"}[word]
    line = f"{t:.1f} °C measured {where} at {clock}. {said}"
    face = (f'<span class="fig-k">Against the same weeks in past years</span><span class="fig words">{fig}</span>'
            f'<span class="say">{escape(line)}</span>')
    away = wt.get("river_km")
    rel = (f"{away:g} km {wt.get('direction')} along the river" if isinstance(away, (int, float)) and wt.get("direction")
           else f"{wt['distance_km']:g} km away" if isinstance(wt.get("distance_km"), (int, float))
           else "not at your swim spot")
    html = ('<section class="theplace wseason" id="wseason" aria-labelledby="wseason-h"><h2 id="wseason-h">Water temperature '
            'for the time of year</h2>\n'
            f"<p><b>{escape(said)}</b> The Environment Agency's sensor {escape(where)} read {t:.1f}&nbsp;°C at {clock} on {day}.</p>\n"
            f"<p>Compared with every hourly reading the same sensor sent within 15 days of {day} in {escape(span)}: "
            f"{days:,} days in {len(years)} years. 1 in 10 readings was below {lo:.1f}&nbsp;°C, half were below "
            f"{mid:.1f}&nbsp;°C and 9 in 10 were below {hi:.1f}&nbsp;°C.</p>\n"
            "<p>What this does not tell you: a few years make a short record, and one more unlike them would move the range. "
            f"The sensor is {escape(rel)}, so the water where you swim may differ. The reading is the EA's provisional one, "
            "not yet checked. It is a measurement against past measurements, not an estimate or a forecast, and it says "
            "nothing about whether the water is clean or safe to swim in.</p>\n"
            '<p class="small">Readings from the Environment Agency\'s <a href="https://environment.data.gov.uk/hydrology/doc/reference">'
            "Hydrology API</a>, © Environment Agency copyright and/or database right, "
            '<a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>. '
            "Readings the EA marks suspect or missing are left out.</p>\n</section>")
    return {"observed_at": at, "face": face, "html": html, "word": word}


def attach(results: list[dict], path: Path = FILE) -> dict:
    """Give each river place with a measured reading and a baseline its `water_season`. Returns counts."""
    doc = read(path)
    if doc is None:
        log.warning("%s missing or unreadable: no water temperature for the time of year", path)
        return {"placed": 0}
    placed = 0
    for r in results:
        wt = r.get("water_temp")
        got = block(wt, doc) if isinstance(wt, dict) else None
        if got:
            r["water_season"] = got
            placed += 1
    return {"placed": placed}


# The lake level for the time of year (docs/DESIGN.md, "The lake level against the same weeks in past years", 20 December
# 2026): a lake place's own EA gauge (build_site.lake_gauge, river_state with water "lake") against the level the same
# gauge read within 15 days of the same date in 2006 to 2025, from data/processed/lake_level_usual.v1.json
# (scripts/make_lake_level_usual.py, frozen). The same three words, "Lower", "Higher" and "Middle range", from the 10th and
# 90th percentiles. A level against past levels: it says nothing about depth where you swim, the water's temperature or
# cleanliness, whether it is safe, or what the level will do next.
LAKE_FILE = FILE.parent / "lake_level_usual.v1.json"


def read_lake(path: Path = LAKE_FILE) -> dict | None:
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and doc.get("schema") == "swimsignal.lake-level-usual" else None


def lake_block(rs: dict, doc: dict) -> dict | None:
    """{"observed_at", "face", "html", "word"} for a lake place's current gauge reading, or None where the reading is
    stale, the place is not on a lake, or the gauge or the day has no baseline."""
    if rs.get("water") != "lake" or rs.get("stale"):
        return None
    m, at = rs.get("measure"), rs.get("observed_at")
    # Only the gauge's stage, the series the baseline's datum was checked against: the build's picker can fall back to
    # another level measure on the same station, which may sit on another datum (review, 20 December 2026).
    if not isinstance(m, str) or "-level-stage-" not in m:
        return None
    level = rs.get("level_m")
    st = (doc.get("stations") or {}).get(str(m).split("-")[0]) if isinstance(m, str) else None
    if not st or not isinstance(level, (int, float)) or not isinstance(at, str):
        return None
    try:
        when = datetime.fromisoformat(at.replace("Z", "+00:00")).astimezone(UK)
    except ValueError:
        return None
    entry = (st.get("days") or [None] * 366)[day_index(when.date())]
    if not entry:
        return None
    lo, mid, hi, days, years = entry
    word = "lower" if level < lo else "higher" if level > hi else "middle"
    # 14 years spelt out make a tile no one reads: a gap in the run says how many, and between which.
    span = years_said(years) if years == list(range(years[0], years[-1] + 1)) else f"{len(years)} years between {years[0]} and {years[-1]}"
    clock, day = when.strftime("%H:%M"), f"{when.day} {when.strftime('%B')}"
    gauge = st.get("label") or rs.get("station") or "the lake"
    said = {"lower": f"Lower than on 9 in 10 days in the same weeks of {span}.",
            "higher": f"Higher than on 9 in 10 days in the same weeks of {span}.",
            "middle": f"Within the middle 8 in 10 of days in the same weeks of {span}."}[word]
    fig = {"lower": "Lower", "higher": "Higher", "middle": "Middle range"}[word]
    line = f"{level:.2f} m on the gauge at {gauge} at {clock}. {said}"
    face = (f'<span class="fig-k">Against the same weeks in past years</span><span class="fig words">{fig}</span>'
            f'<span class="say">{escape(line)}</span>')
    away = rs.get("distance_km")
    rel = f"{away:g} km from here" if isinstance(away, (int, float)) and away >= 0.5 else "beside this place"
    html = ('<section class="theplace wseason lseason" id="lseason" aria-labelledby="lseason-h"><h2 id="lseason-h">Lake level '
            'for the time of year</h2>\n'
            f"<p><b>{escape(said)}</b> The Environment Agency's gauge at {escape(gauge)} read {level:.2f}&nbsp;m at {clock} on {day}.</p>\n"
            f"<p>Compared with the level on each day within 15 days of {day} in {escape(span)}, taking each day's level as "
            f"the middle of its lowest and highest: {days:,} days in {len(years)} years. On 1 in 10 days the lake was below "
            f"{lo:.2f}&nbsp;m, on half below {mid:.2f}&nbsp;m and on 9 in 10 below {hi:.2f}&nbsp;m.</p>\n"
            "<p>What this does not tell you: metres on the gauge are measured from the gauge's own fixed mark, not the "
            f"depth of the water. The gauge is {escape(rel)}. {len(years)} years make a short record, and one more unlike them "
            "would move the range. The reading now is "
            "the EA's provisional one, not yet checked. It is a measurement against past measurements, not a forecast of "
            "what the lake will do, and it says nothing about how cold or clean the water is or whether it is safe to "
            "swim in.</p>\n"
            '<p class="small">Levels from the Environment Agency\'s <a href="https://environment.data.gov.uk/hydrology/doc/reference">'
            "Hydrology API</a> and flood-monitoring API, © Environment Agency copyright and/or database right, "
            '<a href="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/">Open Government Licence v3.0</a>. '
            "Days the EA marks suspect or missing are left out. Only Environment Agency gauges in England are covered: "
            "SEPA's lake gauges in Scotland are not.</p>\n</section>")
    return {"observed_at": at, "face": face, "html": html, "word": word}


def attach_lake(results: list[dict], path: Path = LAKE_FILE) -> dict:
    """Give each lake place with a current reading on its own gauge and a baseline its `lake_season`. Returns counts."""
    doc = read_lake(path)
    if doc is None:
        log.warning("%s missing or unreadable: no lake level for the time of year", path)
        return {"placed": 0}
    placed = 0
    for r in results:
        rs = r.get("river_state")
        got = lake_block(rs, doc) if isinstance(rs, dict) else None
        if got:
            r["lake_season"] = got
            placed += 1
    return {"placed": placed}
