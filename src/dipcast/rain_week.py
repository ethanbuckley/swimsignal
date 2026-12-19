"""The last 7 days' estimated rain at a place against the same weeks in 2023 to 2025, as one word for the Rain tile
(docs/DESIGN.md, "The week's rain against the same weeks in 2023 to 2025", 19 December 2026).

The tile's figure is the 7 whole UK days before today (rain_timeline). This classes it against the place's square's
25th and 75th percentiles of the 7-day totals ending within 15 days of yesterday's date in 2023, 2024 and 2025
(data/processed/rain_week_norm.v1.json, made once by scripts/rain_week_norm.py from the cached archive). Below the
25th is "drier", above the 75th "wetter", else "same". Only at places whose square has all three years; anywhere
else, and whenever a day of the week has no figure, nothing.

Checked (docs/RAIN-NORM-CHECK-2026-12.md, development evidence): the archive's classes agree with EA gauges' own
classes in 0.73 of weeks, and the live figure's class equals the archive's in 0.84. Three years is not "usual", so the
words name the years and never say "usual". It sets no level, colour or alert.
"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

from dipcast import config

log = logging.getLogger(__name__)

NORM_FILE = config.ROOT / "data" / "processed" / "rain_week_norm.v1.json"
RULE = "rain-week-2023-2025-v1"


@lru_cache(maxsize=2)
def norm(path: Path = NORM_FILE) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        log.warning("rain week: no norm file: %s", e)
        return {}


def doy365(d: date) -> int:
    if d.month == 2 and d.day == 29:
        d = d.replace(day=28)
    return (date(2001, d.month, d.day) - date(2001, 1, 1)).days


def past7(days: list[dict]) -> tuple[float | None, str | None]:
    """(total, last day) of the 7 whole days before today, as the tile adds them; None if any has no figure."""
    week = [d for d in days if "fallen" in d and "ahead" not in d]
    if len(week) != 7 or any(d.get("fallen") is None for d in week):
        return None, None
    return round(sum(float(d["fallen"]) for d in week), 1), week[-1]["date"]


def compare(lat: float, lon: float, days: list[dict], doc: dict | None = None) -> dict | None:
    """{rule, word, years, mm, low, high, to} or None."""
    from dipcast.ingest.rainfall import cell_key, grid_cell
    doc = norm() if doc is None else doc
    cells = doc.get("cells") or {}
    cl, cn = grid_cell(lat, lon)
    c = cells.get(cell_key(float(cl), float(cn)))
    if not c:
        return None
    mm, last = past7(days)
    if mm is None:
        return None
    k = doy365(date.fromisoformat(last))
    lo, hi = c["p25"][k], c["p75"][k]
    if lo is None or hi is None:
        return None
    word = "drier" if mm < lo else "wetter" if mm > hi else "same"
    first = (date.fromisoformat(last) - timedelta(days=6)).isoformat()
    years = doc.get("years") or [2023, 2024, 2025]
    return {"rule": RULE, "word": word, "years": [years[0], years[-1]], "mm": mm, "low": lo, "high": hi,
            "from": first, "to": last}
