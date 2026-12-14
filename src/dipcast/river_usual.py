"""Whether a river spot's E. coli figure is higher or lower than usual there
(docs/RIVER-ORDER-LINE-PROPOSAL-2026-11.md, decided 17 November 2026): one word on each in-season day, beside the
chance of a sample over 900 that the page already gives. The figure and the level are unchanged.

Usual is the middle third of the spot's own figures on May to September days of 2023 to 2026, hindcast at lead 0
(scripts/river_usual.py). FILE holds each spot's two cut-points, keyed by its position in the spot lists, and is
frozen before 1 May 2027 so the 2027 season can judge the words. A figure under the lower cut-point is "lower", over
the upper one "higher", else "about".

No word out of season, at a lake, for a point that is not a listed spot, for a spot with no cut-points, or when the
file is missing or is not the frozen one. It sets no level, colour or alert, and nothing is logged.

From October to April there is a second word, behind a switch that is off (config.RIVER_WINTER_LINE,
docs/RIVER-WINTER-LINE-2026-11.md): `winter_direction`, for today's day only, from the river model WITHOUT soil
moisture, against the spot's own figures on winter days (WINTER_FILE, scripts/river_usual_winter.py). That figure's
order was tested on winter samples it never saw (docs/RIVER-WINTER-READ-2026-11.md); the soil-moisture model's was
not. With the switch off it returns None and nothing differs.

A second switch, also off (config.RIVER_WINTER_DAYS, docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md), lets the caller
give the word to days 1 to 4 as well (`winter_lead_ok`): the same frozen figure, with the forecast's rain and spills,
kept the winter days in order at every lead from 1 to 4 on 2024-25 samples."""

from __future__ import annotations

import hashlib
import json
import logging
from functools import lru_cache

from dipcast import config

log = logging.getLogger(__name__)

RULE = "river-usual-v1"
FILE = config.PROCESSED / "river_usual.v1.json"
SHA256 = "feaa2fa3629377ca0f246f5208f4673af0bb484292491a27566d785f97337c0f"
SEASON = range(5, 10)      # the months the figure is tested for

WINTER_RULE = "river-usual-winter-v1"
WINTER_FILE = config.PROCESSED / "river_usual_winter.v1.json"
WINTER_SHA256 = "8c9dc701df6e4c7255615de2fed48c375d2bc691c65b72de014fba6c31ae0240"
WINTER = (10, 11, 12, 1, 2, 3, 4)   # the months the winter read scored


def key(lat: float, lon: float) -> str:
    """A spot's position as the file keys it: five decimal places, about a metre."""
    return f"{float(lat):.5f},{float(lon):.5f}"


@lru_cache(maxsize=1)
def cuts() -> dict:
    """{position key: (lower cut-point, upper cut-point)}; empty when the file is missing or not the frozen one."""
    if not FILE.exists():
        log.info("river usual off: %s missing", FILE.name)
        return {}
    raw = FILE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        log.warning("river usual off: %s is not the frozen file", FILE.name)
        return {}
    return {k: (float(v["low"]), float(v["high"])) for k, v in json.loads(raw)["spots"].items()}


@lru_cache(maxsize=1)
def winter_cuts() -> dict:
    """{position key: (lower, upper)} for October to April; empty when the file is missing or not the frozen one."""
    if not WINTER_FILE.exists():
        log.info("river winter line off: %s missing", WINTER_FILE.name)
        return {}
    raw = WINTER_FILE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != WINTER_SHA256:
        log.warning("river winter line off: %s is not the frozen file", WINTER_FILE.name)
        return {}
    return {k: (float(v["low"]), float(v["high"])) for k, v in json.loads(raw)["spots"].items()}


def winter_on() -> bool:
    """The switch (DIPCAST_RIVER_WINTER_LINE=1). Off by default."""
    return bool(config.RIVER_WINTER_LINE)


def winter_days_on() -> bool:
    """The second switch (DIPCAST_RIVER_WINTER_DAYS=1): the word on days 1 to 4 too. Off by default; nothing without
    the first switch."""
    return winter_on() and bool(config.RIVER_WINTER_DAYS)


def winter_lead_ok(lead: int) -> bool:
    """Whether the day `lead` days after today may carry the winter word: today always (the first switch still
    decides whether there is a word at all), days 1 to config.RIVER_WINTER_DAYS_AHEAD only with the second switch."""
    return lead == 0 or (winter_days_on() and 1 <= lead <= config.RIVER_WINTER_DAYS_AHEAD)


def winter_direction(lat: float, lon: float, p_plain: float | None, month: int) -> str | None:
    """"higher", "lower" or "about" from October to April for the river model's figure WITHOUT soil moisture, as
    published figures are rounded (three decimal places), or None: switch off, in season, no figure, not a listed
    spot, no cut-points, or the file is not the frozen one. The caller gives it the days `winter_lead_ok` allows."""
    if not winter_on() or p_plain is None or month not in WINTER:
        return None
    c = winter_cuts().get(key(lat, lon))
    if c is None:
        return None
    return "lower" if p_plain < c[0] else "higher" if p_plain > c[1] else "about"


def clear_cache() -> None:
    cuts.cache_clear()
    winter_cuts.cache_clear()


def direction(lat: float, lon: float, p: float | None, month: int) -> str | None:
    """"higher", "lower" or "about" for a figure as published (three decimal places), or None: see the module's
    docstring for where there is no word."""
    if p is None or month not in SEASON:
        return None
    c = cuts().get(key(lat, lon))
    if c is None:
        return None
    return "lower" if p < c[0] else "higher" if p > c[1] else "about"
