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
