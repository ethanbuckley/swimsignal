"""What a river gauge has done since its highest reading of the week: the observed half of the river recovery clock
(docs/RIVER-RECOVERY-2026-12.md; docs/DESIGN.md, "Since the peak: the river's level after a high", 20 December 2026).

Everything here is measured. From one gauge's page file (data/levels/<gauge>.json, level_history.page_doc: readings on
the gauge's own time step, a missing reading as null, and the usual range the River level row uses) it finds:

- the highest reading in the file's window (seven days) and its time, and whether it sits at the window's start, in
  which case the real peak may have been earlier;
- whether any reading was above the top of the usual range, and for the latest spell above it: when it started (or
  that it started before the readings do), when it ended, and, where readings are missing around the end, the two
  readings the return lies between;
- the latest reading, how far it is below the peak and, while still above, how far above the top of the range;
- how many readings are missing.

"Usual range" is exactly the range the page already draws: the EA's typical range for the gauge (its own 5% and 95%
exceedance levels; the EA does not publish the years) or SEPA's 5th to 95th percentile of daily means. Back inside
means the first reading at or below the range's top after the last reading above it.

Nothing here forecasts. When a level will be back inside its usual range is a research question
(docs/RIVER-RECOVERY-2026-12.md) and stays off the place pages until a frozen-model backtest supports it. A river back
inside its usual range says nothing about bacteria: the page says so every time it says anything.

The facts go on the spot's river_state as `recovery` (attach) and are read by the place page (preview/recovery.js) and
the river pages (river_passport.py), so both say the same thing from the same build.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

log = logging.getLogger(__name__)

RULE = "recovery-observed-v1"
EDGE_SLOTS = 2          # a peak within this many slots of the window's first reading may have been earlier


def _iso(ms: float) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def points(doc: dict) -> list[tuple[float, int | None]]:
    """The file's series as [(epoch ms, mm or None)], one a slot. [] for a file that cannot be read."""
    try:
        t0 = datetime.fromisoformat(str(doc["t0"]).replace("Z", "+00:00")).timestamp() * 1000
        step = float(doc["step_min"]) * 60000
        mm = doc["mm"]
    except (KeyError, TypeError, ValueError):
        return []
    if not (step > 0) or not isinstance(mm, list):
        return []
    return [(t0 + i * step, int(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None) for i, x in enumerate(mm)]


def facts(doc: dict | None, upto: str | None = None) -> dict | None:
    """The measured facts of one gauge's week, as described above, or None when the file has fewer than two readings.
    `upto` (an ISO time, the reading the page shows) cuts readings after it, so the page and these facts end on the
    same reading."""
    if not doc:
        return None
    pts = points(doc)
    if upto:
        try:
            cut = datetime.fromisoformat(upto.replace("Z", "+00:00")).timestamp() * 1000 + 60000
            pts = [p for p in pts if p[0] <= cut]
        except ValueError:
            pass
    while pts and pts[-1][1] is None:    # the window ends at the latest reading
        pts.pop()
    got = [(i, t, v) for i, (t, v) in enumerate(pts) if v is not None]
    if len(got) < 2:
        return None
    first_i = got[0][0]
    pi, pt, pv = max(got, key=lambda g: (g[2], -g[1]))    # the highest; the earliest of equal highs
    li, lt, lv = got[-1]
    rng = doc.get("range") or None
    out = {
        "rule": RULE, "from": _iso(got[0][1]), "to": _iso(lt), "step_min": int(doc.get("step_min") or 0),
        "slots": len(pts) - first_i, "missing": sum(1 for _, v in pts[first_i:] if v is None),
        "peak_mm": pv, "peak_at": _iso(pt), "peak_at_start": pi - first_i < EDGE_SLOTS,
        "now_mm": lv, "below_peak_mm": pv - lv,
        "range": None, "ever_above": None,
    }
    if not rng or not isinstance(rng.get("high_m"), (int, float)):
        return out
    top = int(round(float(rng["high_m"]) * 1000))
    out["range"] = {"low_m": rng.get("low_m"), "high_m": rng["high_m"], "from": rng.get("from")}
    above = [g for g in got if g[2] > top]
    out["ever_above"] = bool(above)
    if not above:
        return out
    ai, at, _ = above[-1]                        # the last reading above the top
    # The spell above that ends there: back through readings above the top, across missing slots, to the first.
    si, st = ai, at
    for i in range(ai - 1, first_i - 1, -1):
        v = pts[i][1]
        if v is None:
            continue
        if v > top:
            si, st = i, pts[i][0]
        else:
            break
    out["above_from"] = _iso(st)
    out["above_from_start"] = si - first_i < EDGE_SLOTS
    out["above_now"] = lv > top
    if out["above_now"]:
        out["over_top_mm"] = lv - top
        return out
    bi, bt, _ = next(g for g in got if g[0] > ai)   # the first reading at or below the top after the last above
    out["back_at"] = _iso(bt)
    out["back_gap"] = bi - ai > 1                    # missing readings between: the return lies between at and bt
    out["last_above_at"] = _iso(at)
    out["hours_after_peak"] = round((bt - pt) / 36e5, 1) if pt <= bt else None
    return out


def attach(results: list[dict], levels_dir: Path) -> int:
    """Each spot whose river_state names a level file the build wrote gets river_state.recovery. Returns how many.
    Reads files only; a file that cannot be read leaves that spot without it."""
    n = 0
    for r in results:
        rs = r.get("river_state")
        h = rs.get("history") if isinstance(rs, dict) else None
        if not h or not str(h).startswith("levels/"):
            continue
        p = levels_dir / str(h)[len("levels/"):]
        try:
            doc = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        f = facts(doc, rs.get("observed_at"))
        if f is not None:
            rs["recovery"] = f
            n += 1
    return n


def age_hours(iso: str | None, now: datetime) -> float | None:
    """Hours from an ISO time to `now`, or None for a time that cannot be read."""
    try:
        return (now - datetime.fromisoformat(str(iso).replace("Z", "+00:00"))).total_seconds() / 3600
    except (TypeError, ValueError):
        return None


def stale(iso: str | None, now: datetime, hours: float = 6.0) -> bool:
    """A reading older than `hours` at `now` (or with no readable time) is not current: the river warning's own rule."""
    a = age_hours(iso, now)
    return a is None or a > hours or a < -timedelta(minutes=10).total_seconds() / 3600
