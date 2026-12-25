"""One plain line under a place's water temperature (docs/DESIGN.md, "Samples near the date").

Where 8 water samples in 10 near this place fell, around today's date, in the years named. From
data/processed/water_temp_dates.v1.json (frozen; samples to 2025). Places with enough samples of their own only.

Observations beside the forecast: never an input to it or to the water temperature estimate."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "water_temp_dates.v1.json"
UK = ZoneInfo("Europe/London")
log = logging.getLogger(__name__)

def at_day(weeks: list[int], values: list[float], day: int) -> float:
    """A straight line between the weekly points either side of a day of the year, wrapping over the new year."""
    n = len(weeks)
    i = next((k for k, w in enumerate(weeks) if w > day), n)
    a, b = (i - 1) % n, i % n
    start = weeks[a] - 365 if i == 0 else weeks[a]
    end = weeks[b] + 365 if i == n else weeks[b]
    return values[a] + (values[b] - values[a]) * (day - start) / (end - start)


def block(spot_id: str, data: dict, now: datetime) -> dict | None:
    """{"day", "low", "high", "years"} (and "ukceh" where the samples include theirs) for a place with enough samples, else None."""
    p = data["places"].get(spot_id)
    if not p:
        return None
    today = now.astimezone(UK).date()
    day = today.timetuple().tm_yday
    credit = {"ukceh": True} if p.get("ukceh") else {}
    return {**credit, "day": today.isoformat(), "low": round(at_day(data["weeks"], p["low"], day)),
            "high": round(at_day(data["weeks"], p["high"], day)), "years": p["years"]}


def attach(results: list[dict], now: datetime | None = None, path: Path = FILE) -> int:
    """Give each place with enough samples its range for today. Returns how many. Nothing here can stop a build."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        log.warning("%s missing or unreadable: no water sample ranges (%s)", path, e)
        return 0
    now = now or datetime.now(UK)
    n = 0
    for r in results:
        # A river place with the sensor's own "for the time of year" tile has that comparison already.
        if r.get("water_season"):
            continue
        got = block(r.get("id"), data, now)
        if got:
            r.setdefault("water_dates", {}).update(got)
            n += 1
    return n
