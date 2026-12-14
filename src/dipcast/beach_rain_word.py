"""Today's rain against usual at an English beach's own C1G gauge, May to September, behind a switch that is off
(docs/BEACH-RAIN-WORD-2026-12.md; docs/AMBITION-APP-2026-12.md, step 8).

C1G (docs/COASTAL-C1F-STATEMENT-2026-12.md, stage B) was supported on 2012 to 2021 samples it never saw: with the rain
at the beach's gauge in the 24 and 72 hours to 06:00 on the sample's day, it put samples in order better than the same
model without rain. Its statement said what follows a pass: an order word for today, never a chance (C1's skill over
the base rate was 2.9%), with a wording record for Ethan and the switch off until he decides. This is that word.

The word: s = b24 * log1p(rain 24 h) + b72 * log1p(rain 72 h), the rain part of C1G with its frozen weights, against
the thirds of s on the gauge's own May to September days since 2012 (data/processed/beach_rain_word.v1.json, made by
scripts/coastal_c1/rain_word.py cuts, frozen by SHA256 here). Over the upper third "more", under the lower "less", else
"about".

Not stretched past the test: May to September only (C1G's months), today only (06:00 today is its window's end),
at the gauge C1G used for that beach (not the nearest gauge on the page if that differs), and only when the gauge's
live readings cover 90% of both windows and reach 06:00. Otherwise no word, and nothing said in its place: the gauge
tile already says when a gauge has no reading. It sets no level, no colour and no alert, and nothing is logged.

DIPCAST_BEACH_RAIN_WORD=1 shows it. Unset or anything else: off.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from dipcast import beach_gauges, config

log = logging.getLogger(__name__)

RULE = "beach-rain-word-v1"
FILE = config.PROCESSED / "beach_rain_word.v1.json"
SHA256 = "fb372648ca8d9afb461562a1aefe933c745440762703ff1af8cab0b1db39a123"
ENV = "DIPCAST_BEACH_RAIN_WORD"
MONTHS = (5, 6, 7, 8, 9)
UK = ZoneInfo("Europe/London")
ISSUE_HOUR = 6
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
        log.warning("beach rain word off: %s is not the frozen file", FILE.name)
        return {}
    return json.loads(raw)


def measures() -> set[str]:
    """The live measures the word needs: beach_gauges.load keeps these too, in season, while the switch is on."""
    return {b["measure"] for b in (rules().get("beaches") or {}).values()} if on() else set()


def issue(now: datetime) -> datetime | None:
    """06:00 UK time today, in UTC, when today is in May to September and it is past 06:00; else None."""
    local = now.astimezone(UK)
    if local.month not in MONTHS or local.hour < ISSUE_HOUR:
        return None
    return local.replace(hour=ISSUE_HOUR, minute=0, second=0, microsecond=0).astimezone(UTC)


def word(s: float, low: float, high: float) -> str:
    return "more" if s > high else "less" if s < low else "about"


def today(site_id: str, now: datetime | None = None) -> dict | None:
    """{"word", "said", "mm24", "mm72", "name", "km", "issue", "until"} for the beach today, or None: switch off, out of
    season, before 06:00, a beach with no C1G gauge, or a gauge whose readings do not cover both windows to 06:00."""
    if not on():
        return None
    now = now or datetime.now(UTC)
    at, b = issue(now), (rules().get("beaches") or {}).get(site_id)
    if at is None or not b:
        return None
    held = beach_gauges.held(b["measure"])
    if not held or max(held) < at:
        return None
    r24, r72 = beach_gauges.total(held, at, 24), beach_gauges.total(held, at, 72)
    if r24 is None or r72 is None:
        return None
    w = rules()["weights"]
    s = w["b24"] * math.log1p(r24) + w["b72"] * math.log1p(r72)
    k = word(s, b["low"], b["high"])
    midnight = (at.astimezone(UK).replace(hour=0) + timedelta(days=1)).astimezone(UTC)
    return {"word": k, "said": WORDS[k], "mm24": r24, "mm72": r72, "name": b.get("name"), "km": b["km"],
            "issue": at, "until": midnight, "days": b.get("days"), "first": b.get("first")}
