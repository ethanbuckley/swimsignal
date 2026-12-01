"""The Environment Agency's River Thames stream warnings, by lock reach, as a dated reading at the listed Thames spots
(docs/THAMES-STREAM-WARNINGS-2026-11.md). Beside the river state, never part of the pollution level: nothing here
reads or changes a forecast.

Source: GOV.UK's content API for the Agency's guidance page "River Thames: current river conditions" (FEED_URL), the
same page as PAGE_URL in JSON. Its body holds three tables, 45 reaches in all, each a reach named by its locks ("Buscot
Lock to Grafton Lock", "Upstream of St John's Lock") and the Agency's words for it ("No stream warnings", "Yellow
caution: stream increasing"). The page says it is updated "once a day by 11am"; `public_updated_at` is its own time.
Published by the Environment Agency; the page's footer says "All content is available under the Open Government
Licence v3.0, except where otherwise stated", and the body states nothing otherwise (checked 29 November 2026). No
archive: the page holds only today's board, so TABLE keeps each build's reading.

One request a build (fetch), no retry: the reading is beside the forecast, and a failed one says it is unavailable.

Which reach a spot is in is worked out by position along the river, not by name: the spot and each lock are put on
the Thames's main line (data/raw/thames_line.json, from OS Open Rivers) and measured along it; a spot is in the reach
that ends at the first lock below it. Beside a lock, a spot gets the reaches on both sides of it,
because a lock sits on a cut and a spot by a weir can be in either (NEAR_LOCK_SLACK_M). The lock positions are OpenStreetMap's
(data/raw/thames_locks.csv); scripts/make_thames_reaches.py makes both files.
"""

from __future__ import annotations

import csv
import html
import json
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path

from dipcast import config

log = logging.getLogger(__name__)

FEED_URL = "https://www.gov.uk/api/content/guidance/river-thames-current-river-conditions"
PAGE_URL = "https://www.gov.uk/guidance/river-thames-current-river-conditions"
LICENCE = "Open Government Licence v3.0"
CREDIT = "Environment Agency, River Thames: current river conditions (GOV.UK), Open Government Licence v3.0"
TIMEOUT_S = 20.0
# A reading is stale, so unavailable, once the page's own time is over STALE_H hours old. The page says it is updated
# once a day by 11am. Its 703 updates from 1 January 2025 to 29 November 2026 (the page's change history) were a
# median 24.0 h apart; 690 gaps were 29.9 h or less, and the other 13 were 45.4 to 51.3 h, a day with no update. So
# 30 h is the longest normal gap, as 8 h is for the forecast (builds a median 4.6 h apart, none over 7.71 h).
STALE_H = 30.0
# Beside a lock, a spot gets the reaches on both sides of it: where the two are closer along the line than their two
# distances off it, plus NEAR_LOCK_SLACK_M for the line's 10 m simplification and the lock's own length. How far off
# the line a point is bounds how far out its place along the line can be (a lock on its cut is up to 170 m off).
NEAR_LOCK_SLACK_M = 100.0
MAX_OFF_M = 400.0     # further from the Thames's main line than this, a spot is on other water
HEAD_M = 3000.0       # "Upstream of St John's Lock" reaches to the head of navigation, about 2 km above the lock
LOCKS = config.RAW / "thames_locks.csv"
LINE = config.RAW / "thames_line.json"
TABLE = "obs_thames_stream_v1"   # in the state database (config.DUCKDB_PATH), with the other logs
COLUMNS = ("fetched_at", "issue_day", "feed_updated_at", "heading_date", "state", "reach", "section", "status",
           "warning", "spot_ids", "error", "version")
NONE_WORDS = re.compile(r"^\s*no stream warnings?\.?\s*$", re.I)


def key(name: str | None) -> str:
    """A lock or reach name for matching: lower case, letters only ("St John’s Lock" and "St.John's Lock" agree)."""
    return re.sub(r"[^a-z]", "", str(name or "").lower())


def reach_locks(reach: str) -> tuple[str | None, str | None]:
    """The locks a reach runs between, as the page names them: ("Buscot Lock", "Grafton Lock"), or (None, "St John’s
    Lock") for "Upstream of St John’s Lock". (None, None) for anything else."""
    text = " ".join(str(reach or "").split())
    m = re.fullmatch(r"(?i)upstream of (.+ lock)", text)
    if m:
        return None, m.group(1)
    m = re.fullmatch(r"(?i)(.+ lock) to (.+ lock)", text)
    return (m.group(1), m.group(2)) if m else (None, None)


class _Tables(HTMLParser):
    """Each table row's two cells, with the h3 above its table."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.heading, self.section = [], None, None
        self._tag, self._text, self._cells, self._in_td = None, [], [], False

    def handle_starttag(self, tag, attrs):
        if tag in ("h2", "h3"):
            self._tag, self._text = tag, []
        elif tag == "tr":
            self._cells = []
        elif tag == "td":
            self._in_td, self._text = True, []

    def handle_endtag(self, tag):
        if tag in ("h2", "h3") and self._tag == tag:
            text = " ".join("".join(self._text).split())
            if tag == "h3":
                self.section = text
            elif self.heading is None and text.lower().startswith("current river conditions"):
                self.heading = text
            self._tag = None
        elif tag == "td" and self._in_td:
            self._cells.append(" ".join("".join(self._text).split()))
            self._in_td = False
        elif tag == "tr" and len(self._cells) == 2:
            self.rows.append((self.section, *self._cells))

    def handle_data(self, data):
        if self._tag or self._in_td:
            self._text.append(data)


def _time(value) -> datetime | None:
    try:
        t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def parse(doc: dict) -> dict:
    """The page's reaches and its own time. Raises ValueError where the page has no reach table or no time."""
    details = doc.get("details") if isinstance(doc, dict) else None
    body = details.get("body") if isinstance(details, dict) else None
    if not isinstance(body, str):
        raise ValueError("no body in the page")
    p = _Tables()
    p.feed(body)
    reaches = []
    for section, reach, status in p.rows:
        if reach_locks(reach) == (None, None):
            continue   # a row of some other table
        status = html.unescape(status).strip()
        reaches.append({"reach": reach, "section": section, "status": status or None,
                        "warning": None if not status else not NONE_WORDS.match(status)})
    if not reaches:
        raise ValueError("no reach table in the page")
    updated = _time(doc.get("public_updated_at"))
    if updated is None:   # the newest entry in its change history, which public_updated_at repeats
        stamps = [_time(c.get("public_timestamp")) for c in (details.get("change_history") or []) if isinstance(c, dict)]
        updated = max([t for t in stamps if t], default=None)
    if updated is None:
        raise ValueError("no update time in the page")
    day = None
    if p.heading:
        m = re.search(r"(\d{1,2} [A-Z][a-z]+ \d{4})\s*$", p.heading)
        if m:
            try:
                day = datetime.strptime(m.group(1), "%d %B %Y").date().isoformat()
            except ValueError:
                day = None
    return {"updated_at": updated.astimezone(UTC).isoformat(), "heading_date": day, "reaches": reaches}


def fetch(get=None, now: datetime | None = None) -> dict:
    """One request for the page. {"state": "ok", "updated_at", "heading_date", "reaches", "fetched_at"}, or
    {"state": "failed", "error", "fetched_at"}. Never raises."""
    now = now or datetime.now(UTC)
    out = {"fetched_at": now.astimezone(UTC).isoformat(), "requests": 1}
    try:
        if get is None:
            import httpx
            get = httpx.get
        r = get(FEED_URL, headers={"User-Agent": config.USER_AGENT, "Accept": "application/json"}, timeout=TIMEOUT_S,
                follow_redirects=True)
        r.raise_for_status()
        return {**out, "state": "ok", **parse(r.json())}
    except Exception as e:  # noqa: BLE001 - a reading beside the forecast must not sink the build
        log.warning("Thames stream warnings not read: %s", e)
        return {**out, "state": "failed", "error": str(e) or type(e).__name__}


def state_at(feed: dict | None, now: datetime) -> str:
    """"ok", "stale" (the page's own time over STALE_H hours before now) or "failed"."""
    if not feed or feed.get("state") != "ok":
        return "failed"
    t = _time(feed.get("updated_at"))
    if t is None:
        return "failed"
    return "stale" if (now - t).total_seconds() / 3600 > STALE_H else "ok"


# ------------------------------------------------------------------------------------------------ where a spot is
@dataclass(frozen=True)
class Lock:
    name: str
    km: float
    off_m: float


@lru_cache(maxsize=4)
def _line(path: str):
    from shapely.geometry import LineString
    doc = json.loads(Path(path).read_text())
    return LineString(doc["coords"])


def _bng(lon: float, lat: float) -> tuple[float, float]:
    return _to_bng().transform(lon, lat)


@lru_cache(maxsize=1)
def _to_bng():
    from pyproj import Transformer
    return Transformer.from_crs(4326, 27700, always_xy=True)


def along(line, lat: float, lon: float) -> tuple[float, float]:
    """A point's distance along the line from its upstream end, and its distance off the line, in metres."""
    from shapely.geometry import Point
    pt = Point(*_bng(lon, lat))
    return float(line.project(pt)), float(line.distance(pt))


def read_locks(path: Path = LOCKS) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        rows = csv.DictReader(x for x in f if not x.startswith("#"))   # the first line credits the positions
        return [{**r, "lat": float(r["lat"]), "lon": float(r["lon"])} for r in rows]


def thames_locks(rows: list[dict], line) -> list[Lock]:
    """The Thames's own locks (not the Kennet's Blake's Lock), upstream first, placed on the line. Raises
    ValueError if the line does not put them in the order the page lists them: the table or the line is wrong."""
    out = []
    for r in rows:
        if r.get("river", "River Thames") != "River Thames":
            continue
        km, off = along(line, r["lat"], r["lon"])
        out.append(Lock(r["name"], km / 1000, off))
    if any(b.km <= a.km for a, b in zip(out, out[1:])):
        raise ValueError("the Thames locks are not in order along the line")
    return out


def reaches_at(lat: float, lon: float, locks: list[Lock], line) -> dict:
    """The reach or reaches a point is in, by its position along the line: {"reaches": [name, ...], "km", "off_m",
    "lock"} (lock: the lock it is beside, when it gets both reaches), or {"reason": why none, "km", "off_m"}."""
    m, off = along(line, lat, lon)
    km = m / 1000
    out = {"km": round(km, 3), "off_m": round(off)}
    if off > MAX_OFF_M:
        return {**out, "reason": f"{off:.0f} m from the Thames's main line"}
    names = [f"Upstream of {locks[0].name}"] + [f"{a.name} to {b.name}" for a, b in zip(locks, locks[1:])]
    if km < locks[0].km - HEAD_M / 1000:
        return {**out, "reason": f"above the head of navigation, {locks[0].km - km:.1f} km above {locks[0].name}"}
    near = min(range(len(locks)), key=lambda i: abs(locks[i].km - km))
    close = abs(locks[near].km - km) * 1000 <= locks[near].off_m + off + NEAR_LOCK_SLACK_M
    if km > locks[-1].km and not close:
        return {**out, "reason": f"below {locks[-1].name}: the tidal Thames is not in this page"}
    if close:
        # The reach ending at the lock and the one starting there; by Teddington, only the first (the tideway below
        # is not in the page).
        return {**out, "reaches": names[near:near + 2], "lock": locks[near].name}
    below = next(i for i, lk in enumerate(locks) if lk.km > km)
    return {**out, "reaches": [names[below]], "lock": None}


def is_thames_spot(r: dict) -> bool:
    return key(r.get("river")) == "riverthames" and r.get("kind") != "lake"


# ------------------------------------------------------------------------------------------------ the build
def attach(results: list[dict], feed: dict | None, now: datetime, locks_path: Path = LOCKS,
           line_path: Path = LINE) -> dict:
    """Give each listed Thames spot that has a reach `thames_stream`: its reach or reaches with the page's words, the
    page's own time, when it was read and the reading's state ("ok", "stale" or "failed"; a reach the page did not
    list has no status). A spot with no reach gets nothing. Only adds that one field: no other field of any spot
    changes. Returns the build's health entry, with which spot is in which reach. Never raises."""
    health = {"state": state_at(feed, now), "updated_at": (feed or {}).get("updated_at"),
              "reaches": len((feed or {}).get("reaches") or []),
              "warnings": sum(bool(x.get("warning")) for x in (feed or {}).get("reaches") or []),
              "mapped": {}, "unmapped": {}}
    if feed and feed.get("error"):
        health["error"] = feed["error"]
    try:
        line = _line(str(line_path))
        locks = thames_locks(read_locks(locks_path), line)
    except Exception as e:  # noqa: BLE001
        log.warning("Thames reaches not worked out: %s", e)
        return {**health, "state": "no reach table", "error": str(e) or type(e).__name__}
    by_reach = {key(x["reach"]): x for x in (feed or {}).get("reaches") or []} if health["state"] != "failed" else {}
    for r in results:
        if not is_thames_spot(r):
            continue
        try:
            at = reaches_at(float(r["lat"]), float(r["lon"]), locks, line)
        except Exception as e:  # noqa: BLE001
            at = {"reason": f"not placed: {e}"}
        if not at.get("reaches"):
            health["unmapped"][r["id"]] = at.get("reason")
            log.info("Thames stream: %s gets no reach (%s)", r["id"], at.get("reason"))
            continue
        health["mapped"][r["id"]] = at["reaches"]
        log.info("Thames stream: %s is in %s", r["id"], " and ".join(at["reaches"]))
        reaches = []
        for name in at["reaches"]:
            got = by_reach.get(key(name))
            reaches.append({"reach": got["reach"] if got else name, "status": got["status"] if got else None,
                            "warning": got["warning"] if got else None})
        r["thames_stream"] = {"reaches": reaches, "lock": at.get("lock"), "state": health["state"],
                              "updated_at": health["updated_at"] if health["state"] != "failed" else None,
                              "fetched_at": (feed or {}).get("fetched_at")}
    health["spots"] = len(health["mapped"])
    return health


def log_rows(feed: dict | None, health: dict, now: datetime, version: str | None = None) -> list[tuple]:
    """This build's rows for TABLE: one a reach the page listed, with the listed spots in it, or one row saying the
    reading failed."""
    from dipcast.forecast_log import LOCAL_TZ
    import pandas as pd
    fetched = _time((feed or {}).get("fetched_at")) or now
    day = pd.Timestamp(fetched).tz_convert(LOCAL_TZ).date()
    state = state_at(feed, now)
    updated = _time((feed or {}).get("updated_at"))
    heading = (feed or {}).get("heading_date")
    heading = datetime.fromisoformat(heading).date() if heading else None
    if state == "failed":
        return [(fetched, day, updated, heading, state, None, None, None, None, None,
                 str((feed or {}).get("error") or health.get("error") or "not read"), version)]
    spots: dict[str, list[str]] = {}
    for sid, names in (health.get("mapped") or {}).items():
        for n in names:
            spots.setdefault(key(n), []).append(sid)
    return [(fetched, day, updated, heading, state, x["reach"], x.get("section"), x.get("status"), x.get("warning"),
             ",".join(sorted(spots.get(key(x["reach"]), []))) or None, None, version)
            for x in feed.get("reaches") or []]


def log_reading(feed: dict | None, health: dict, now: datetime, version: str | None = None, path=None) -> int:
    """Append this build's reading to TABLE in the state database. Returns the rows added; never raises."""
    try:
        from dipcast.forecast_log import _LOCK, _conn, append_rows
        rows = log_rows(feed, health, now, version)
        with _LOCK:
            con = _conn(path)
            try:
                con.execute(f"""
                    CREATE TABLE IF NOT EXISTS {TABLE} (
                        fetched_at TIMESTAMPTZ, issue_day DATE, feed_updated_at TIMESTAMPTZ, heading_date DATE,
                        state VARCHAR, reach VARCHAR, section VARCHAR, status VARCHAR, warning BOOLEAN,
                        spot_ids VARCHAR, error VARCHAR, version VARCHAR)""")
                append_rows(con, TABLE, COLUMNS, rows)
            finally:
                con.close()
        return len(rows)
    except Exception as e:  # noqa: BLE001 - a log beside the forecast must never stop it
        log.warning("Thames stream log not written: %s", e)
        return 0
