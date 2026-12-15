"""Today's rain against usual at an English beach's grid square, October to April, behind a switch that is off
(docs/BEACH-WINTER-STATEMENT-2026-12.md; docs/AMBITION-APP-2026-12.md, step 9).

The statement's word, read once on 15 December 2026 on past winter samples at ten English beaches that no model here
had used: both conditions passed (each beach's days in order 0.401, 0.282 to 0.514; with each beach's month means
taken off 0.504, 0.304 to 0.655; bar 0.15). Its outcome table says what follows a pass: the word on English beach
pages whose rain square the build holds, October to April, behind a switch that is off, with what it rests on, and
cut-points for those beaches made the same way from their own squares. This is that word.

The word: the rain in the 2 days to midday today at the beach's 0.1 degree square, the figure the page's Rain tile
already shows (`site["rain_now"]`, rain_history.attach_live / attach_cached), against the thirds of the same square's
ERA5-Land rain over the 48 hours to 12:00 on October to April days from 1 February 2012 to 30 April 2026
(data/processed/beach_winter_rain_usual.v1.json, made by scripts/beach_winter/cuts_all.py with the read's own
cut-point function, frozen by SHA256 here). Over the upper third "more", under the lower "less", else "about".

Not stretched past the test: October to April only, today only, the beach's own square only (no word when the Rain
tile took a neighbouring square's rain, whose cut-points are not held), and at coast and estuary waters (the test's
sea-water points; two of its ten beaches are estuaries). Otherwise no word, and nothing said in its place: the Rain
tile already says when there is no rain figure. It sets no level, no colour and no alert, and nothing is logged.

A known difference, measured on rain alone (docs/beach-winter/source_check.json): today's figure is the forecast
service's and the thirds are ERA5-Land's. At 27 inland squares in the winters of 2024 and 2025 the two gave the same
word on 78% of days and opposite words on 0.3%; the forecast service said "less" on 45% of days against ERA5-Land's 37%.

DIPCAST_BEACH_WINTER_WORD=1 shows it. Unset or anything else: off.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from dipcast import config

log = logging.getLogger(__name__)

RULE = "beach-winter-rain-word-v1"
FILE = config.PROCESSED / "beach_winter_rain_usual.v1.json"
SHA256 = "df570489d4f3b9bf013e56fecddb1c842c78446412364e293418d771ca470297"
ENV = "DIPCAST_BEACH_WINTER_WORD"
MONTHS = (10, 11, 12, 1, 2, 3, 4)
KINDS = ("coast", "estuary")
UK = ZoneInfo("Europe/London")
WORDS = {"more": "More rain than usual", "about": "About the usual rain", "less": "Less rain than usual"}


def on() -> bool:
    return os.environ.get(ENV, "") == "1"


@lru_cache(maxsize=1)
def rules() -> dict:
    """The frozen file, or {} when it is missing or not the frozen one."""
    try:
        raw = FILE.read_bytes()
    except OSError:
        return {}
    if hashlib.sha256(raw).hexdigest() != SHA256:
        log.warning("beach winter word off: %s is not the frozen file", FILE.name)
        return {}
    return json.loads(raw)


def square(lat: float, lon: float) -> str:
    """The 0.1 degree square's key, as rain_history gives a page its rain."""
    return f"{round(round(lat / 0.1) * 0.1, 1) + 0.0:.3f}_{round(round(lon / 0.1) * 0.1, 1) + 0.0:.3f}"


def word(mm: float, low: float, high: float) -> str:
    r = round(float(mm), 1)
    return "more" if r > high else "less" if r < low else "about"


def today(site: dict, at: tuple[float, float] | None, now: datetime | None = None) -> dict | None:
    """{"word", "said", "mm", "low", "high", "until"} for the beach today, or None: switch off, a month from May to
    September, no rain figure for today, a neighbouring square's figure, a water that is not coast or estuary, or a
    square with no cut-points."""
    if not on() or not at:
        return None
    now = (now or datetime.now(UTC)).astimezone(UK)
    r = site.get("rain_now") or {}
    if now.month not in MONTHS or (site.get("kind") or "coast") not in KINDS or r.get("km") is not None:
        return None
    try:
        day, mm = date.fromisoformat(str(r.get("date"))), float(r["mm"])
    except (KeyError, TypeError, ValueError):
        return None
    if day != now.date():
        return None
    c = (rules().get("squares") or {}).get(square(float(at[0]), float(at[1])))
    if not c or not c.get("word"):
        return None
    k = word(mm, c["lower"], c["upper"])
    midnight = (now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).astimezone(UTC)
    return {"word": k, "said": WORDS[k], "mm": mm, "low": c["lower"], "high": c["upper"], "until": midnight}
