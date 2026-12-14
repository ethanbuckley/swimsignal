"""Measured waves and sea temperature at the nearest Cefas WaveNet buoy, on an English or Welsh beach's water page.

The source is Cefas's near real-time WaveNet feed: every buoy's readings over the past 48 hours, one row per reading
(recordset 12651 of holding 21682, https://data.cefas.co.uk/view/21682). Read 11 Dec 2026 from the holding's own
metadata: "Publicly available data licensed under the Open Government Licence v3.0", reuse condition "Public data - no
limitations to reuse", with the statement "Contains public sector information licensed under the Open Government
Licence v3.0". Cefas's WaveNet data policy (https://www.cefas.co.uk/data-and-publications/wavenet/data-policy/) asks for
"© Crown copyright" and the year. Times are UTC and mark the start of a 30-minute measurement. The feed says the
readings are not fully quality checked.

One request a build (about 0.8 MB on 11 Dec 2026: 18 buoys, 10,100 rows), kept in DIPCAST_CACHE and read again
instead of asking while it is under CACHE_MIN minutes old, since the buoys report every 30 minutes. DIPCAST_WAVENET
may name a path or an https URL to read instead, or "off". Down, unreadable or empty: no section anywhere.

What a page shows (DESIGN.md, "Wave buoy readings on a beach's page"):
- Which buoy: the nearest within REACH_KM of the water's position, England and Wales only. 66 sampling points have a
  buoy that close (Poole Bay 27, Scarweather 14, Liverpool Bay 10, South Knock 6, Hastings 5, Southwold 4). Each is
  in the buoy's own bay or channel. The next buoys out are offshore stations in open sea (Tyne Tees 38 km from the
  nearest beach, Dowsing 56 km, the Isles of Scilly buoy 66 km).
- How old: nothing when the reading is over MAX_AGE_H hours old, at the build and again in the reader's browser
  (the page may wait hours for the next build). Over the 48 hours read on 11 Dec 2026, the wave height 3 hours later
  was within 11% of the earlier reading half the time and within 27% nine times in ten; by 6 hours, 17% and 44%.
- Named as the buoy's sea, never the beach's, with its distance and the half hour it measured.
"""

from __future__ import annotations

import csv
import io
import math
import os
from datetime import UTC, datetime, timedelta
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

URL = "https://data-api.cefas.co.uk/api/export/12651?format=csv"
HOLDING = "https://data.cefas.co.uk/view/21682"
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
ENV = "DIPCAST_WAVENET"
REACH_KM = 25.0
MAX_AGE_H = 3.0
CACHE_MIN = 25
NATIONS = {"england", "wales"}
UK = ZoneInfo("Europe/London")
# The page's name for each buoy (Cefas's site names). A deployment code not here is not shown: a new buoy waits for
# its name rather than showing a code.
NAMES = {"POOLEBAYWN": "Poole Bay", "HASTINGSWN": "Hastings", "LIVBAYWN": "Liverpool Bay",
         "SCARWTHRWN": "Scarweather", "STHKNOCKWN": "South Knock", "STHWOLDWN": "Southwold Approaches",
         "WESTGAB2WN": "West Gabbard", "DOWSINGWN": "Dowsing", "TYNETEESWN": "Tyne Tees",
         "SWSCILLYWN": "Isles of Scilly"}
CREDIT = (f'Wave buoy readings: Cefas WaveNet, <a href="{HOLDING}">near real-time feed</a>, © Crown copyright '
          '{year}. Contains public sector information licensed under the '
          f'<a href="{OGL}">Open Government Licence v3.0</a>.')

_latest: dict | None = None


def parse(text: str) -> dict:
    """{deployment: {"lat", "lon", "t" (UTC datetime), "Hm0", "Tpeak", "TEMP"}}: each buoy's latest half hour with a
    wave height, and the period and temperature from that same half hour only."""
    slots: dict[str, dict[datetime, dict]] = {}
    for r in csv.DictReader(io.StringIO(text.lstrip("﻿"))):
        try:
            t = datetime.fromisoformat(r["Date/Time"]).replace(tzinfo=UTC)
            v = float(r["ResultMean"])
            lat, lon = float(r["Latitude"]), float(r["Longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(v):
            continue
        s = slots.setdefault(r.get("Deployment") or "", {}).setdefault(t, {"lat": lat, "lon": lon, "t": t})
        s[r.get("Parameter")] = v
    out = {}
    for dep, by_t in slots.items():
        good = [s for s in by_t.values() if 0 <= s.get("Hm0", -1) < 30]
        if dep and good:
            out[dep] = max(good, key=lambda s: s["t"])
    return out


def _cache_file() -> Path:
    from dipcast import config
    return config.CACHE / "wavenet" / "latest.csv"


def _get(url: str) -> str:
    import httpx
    r = httpx.get(url, timeout=30, follow_redirects=True, headers={"User-Agent": "swimsignal-build"})
    r.raise_for_status()
    return r.text


def load(source: str | None = None, fetch=None, now: datetime | None = None) -> dict:
    """Read the feed once for this build and keep each buoy's latest reading for pick(). Returns the build's health
    entry: {"state": "shown" | "off" | "unavailable", "buoys": n}."""
    global _latest
    _latest = {}
    source = os.environ.get(ENV, URL) if source is None else source
    if not source or source.lower() == "off":
        return {"state": "off", "buoys": 0}
    now = now or datetime.now(UTC)
    try:
        if source.startswith("https://"):
            cache = _cache_file()
            fresh = cache.exists() and now.timestamp() - cache.stat().st_mtime < CACHE_MIN * 60
            if fresh:
                text = cache.read_text(encoding="utf-8")
            else:
                text = (fetch or _get)(source)
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(text, encoding="utf-8")
        else:
            text = Path(source).expanduser().read_text(encoding="utf-8")
        _latest = parse(text)
    except Exception:  # noqa: BLE001 - a buoy feed that is down means no section, never a failed build
        _latest = {}
        return {"state": "unavailable", "buoys": 0}
    return {"state": "shown" if _latest else "unavailable", "buoys": len(_latest)}


def use(latest: dict | None) -> None:
    """Set the readings directly (tests)."""
    global _latest
    _latest = latest


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    r = math.pi / 180
    h = (math.sin((b[0] - a[0]) * r / 2) ** 2
         + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def pick(at: tuple[float, float] | None, nation: str, now: datetime | None = None) -> dict | None:
    """{"id", "name", "reading", "km"} for the nearest named buoy within REACH_KM whose latest reading is no older than
    MAX_AGE_H. None when there is no position, the nation is not England or Wales, or no buoy qualifies. A buoy with
    an old reading does not hand the beach to a further one: the nearest is the only candidate."""
    if not at or nation not in NATIONS or not _latest:
        return None
    now = now or datetime.now(UTC)
    best = min(((km(at, (r["lat"], r["lon"])), dep) for dep, r in _latest.items() if dep in NAMES), default=None)
    if best is None or best[0] > REACH_KM:
        return None
    r = _latest[best[1]]
    age_h = (now - r["t"]).total_seconds() / 3600
    if age_h > MAX_AGE_H or age_h < -1:
        return None
    return {"id": best[1], "name": NAMES[best[1]], "reading": r, "km": best[0]}


def _period(s: float) -> str:
    return f"every {round(s)} seconds"


def section(chosen: dict | None, distance: str) -> list[str]:
    """The block's HTML lines, or none: one <section> holding the heading, the figures, the note and the credit, and a
    small script that removes it once the reading is MAX_AGE_H old in the reader's browser. distance: from the beach to
    the buoy in words, "7 miles south-east" (water_pages.miles_said)."""
    if not chosen:
        return []
    r, name = chosen["reading"], escape(chosen["name"])
    start = r["t"].astimezone(UK)
    end = start + timedelta(minutes=30)
    when = f"{start:%H:%M} to {end:%H:%M} on {start:%a} {start.day} {start:%b}"
    figures = [f"Waves about {r['Hm0']:.1f}&nbsp;m"
               + (f", {_period(r['Tpeak'])}" if isinstance(r.get("Tpeak"), float) and 0 < r["Tpeak"] < 40 else "")]
    if isinstance(r.get("TEMP"), float) and -2 < r["TEMP"] < 35:
        figures.append(f"sea {r['TEMP']:.1f}&nbsp;°C")
    until = (r["t"] + timedelta(hours=MAX_AGE_H)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return [f'<section id="waves" class="buoy" data-until="{until}">',
            '<h2>Waves at the nearest buoy</h2>',
            f"<p><strong>{'; '.join(figures)}.</strong></p>",
            f"<p>Measured at the {name} wave buoy, {escape(distance)} of this beach, {when}.</p>",
            '<p class="small">This is the sea at the buoy, offshore, not at this beach: a bay, a pier or a harbour can be '
            "much calmer, and the shallows warmer or colder. The wave height is the average of the highest third of "
            "the waves; single waves can be twice that. The readings are live and not fully checked. Shown for "
            f"{MAX_AGE_H:.0f} hours after they were measured. It says nothing about whether to swim. "
            + CREDIT.format(year=start.year) + "</p>",
            "</section>",
            # Removes the block in the reader's browser once the reading is too old: the page can wait hours for its
            # next build.
            "<script>(function(){var s=document.getElementById('waves');"
            "if(s&&Date.now()>Date.parse(s.getAttribute('data-until')))s.remove();})();</script>"]
