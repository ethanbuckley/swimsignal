"""Sunrise, sunset, first and last light at a point, worked out from its position and the date (11 December 2026).

No request: NOAA's solar position equations (the NOAA Global Monitoring Laboratory's solar calculator, after Meeus,
Astronomical Algorithms), good to about a minute at UK and Irish latitudes. Sunrise and sunset are when the sun's
upper edge meets a flat, clear horizon at sea level (the sun's centre 0.833 degrees below it, refraction included),
the definition Open-Meteo's sunrise and sunset use; first and last light are civil twilight, the sun's centre 6 degrees
below. Hills, cliffs and cloud are not in it. A place's page has Open-Meteo's times from the weather call; a water's
page has these, as no weather is fetched for its 906 waters (docs/DESIGN.md, "Daylight on a water's page").
"""

from __future__ import annotations

import math
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

UK = ZoneInfo("Europe/London")
SUNRISE_ALT = -0.833   # degrees: the sun's centre at sunrise and sunset, refraction and the sun's half-width
CIVIL_ALT = -6.0       # degrees: civil twilight, first and last light


def _sun(t: datetime) -> tuple[float, float]:
    """The sun's declination (radians) and the equation of time (minutes) at `t`, an aware time."""
    jd = t.timestamp() / 86400 + 2440587.5
    c = (jd - 2451545.0) / 36525   # Julian centuries from J2000
    l0 = math.radians((280.46646 + c * (36000.76983 + c * 0.0003032)) % 360)
    m = math.radians(357.52911 + c * (35999.05029 - 0.0001537 * c))
    e = 0.016708634 - c * (0.000042037 + 0.0000001267 * c)
    centre = (math.sin(m) * (1.914602 - c * (0.004817 + 0.000014 * c)) + math.sin(2 * m) * (0.019993 - 0.000101 * c)
              + math.sin(3 * m) * 0.000289)
    omega = math.radians(125.04 - 1934.136 * c)
    apparent = math.radians(math.degrees(l0) + centre - 0.00569 - 0.00478 * math.sin(omega))
    eps0 = 23 + (26 + (21.448 - c * (46.815 + c * (0.00059 - c * 0.001813))) / 60) / 60
    eps = math.radians(eps0 + 0.00256 * math.cos(omega))
    decl = math.asin(math.sin(eps) * math.sin(apparent))
    y = math.tan(eps / 2) ** 2
    eq = 4 * math.degrees(y * math.sin(2 * l0) - 2 * e * math.sin(m) + 4 * e * y * math.sin(m) * math.cos(2 * l0)
                          - 0.5 * y * y * math.sin(4 * l0) - 1.25 * e * e * math.sin(2 * m))
    return decl, eq


def event(lat: float, lon: float, day: date, alt: float, rising: bool) -> datetime | None:
    """When the sun's centre crosses `alt` degrees on `day` (UTC date of the event near local noon), rising or setting,
    as an aware UTC time; None when it does not that day (never at these latitudes, kept for safety)."""
    midnight = datetime(day.year, day.month, day.day, tzinfo=UTC)
    t = midnight + timedelta(minutes=720 - 4 * lon)
    phi = math.radians(lat)
    for _ in range(3):   # the sun's place at the event itself, not at noon: two passes settle it within seconds
        decl, eq = _sun(t)
        cos_h = (math.sin(math.radians(alt)) - math.sin(phi) * math.sin(decl)) / (math.cos(phi) * math.cos(decl))
        if abs(cos_h) > 1:
            return None
        h = math.degrees(math.acos(cos_h))
        t = midnight + timedelta(minutes=720 - 4 * lon - eq + (-4 * h if rising else 4 * h))
    return t


def hhmm(t: datetime | None, zone: ZoneInfo = UK) -> str | None:
    """The time on the local clock, seconds dropped as Open-Meteo drops them (its "08:15" is 08:15:xx), "08:15"."""
    if t is None:
        return None
    t = t.astimezone(zone)
    return f"{t:%H:%M}"


def day(lat: float, lon: float, d: date, zone: ZoneInfo = UK) -> dict | None:
    """One day's sunrise, sunset, first and last light ("HH:MM", local), and the minutes from sunrise to sunset."""
    rise, sets = event(lat, lon, d, SUNRISE_ALT, True), event(lat, lon, d, SUNRISE_ALT, False)
    if rise is None or sets is None:
        return None
    return {"date": d.isoformat(), "sunrise": hhmm(rise, zone), "sunset": hhmm(sets, zone),
            "first": hhmm(event(lat, lon, d, CIVIL_ALT, True), zone),
            "last": hhmm(event(lat, lon, d, CIVIL_ALT, False), zone),
            "minutes": round((sets - rise).total_seconds() / 60)}


def days(lat: float, lon: float, now: datetime, n: int = 5, zone: ZoneInfo = UK) -> list[dict]:
    """`n` days from `now`'s local date. `now` must be passed: nothing here reads the clock."""
    start = now.astimezone(zone).date()
    return [x for x in (day(lat, lon, start + timedelta(days=i), zone) for i in range(n)) if x]


def length_said(minutes: int) -> str:
    """"7 h 30 min" of daylight."""
    return f"{minutes // 60}&nbsp;h {minutes % 60:02d}&nbsp;min"
