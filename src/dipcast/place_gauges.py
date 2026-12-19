"""Rain measured at the Environment Agency gauge nearest a listed place, for its own line in the place's Rain day by
day sheet (docs/DESIGN.md, "Rain day by day on a place's page", 19 December 2026). A measurement at a point, kept
apart from the estimated columns and never added to them.

Which gauge: data/processed/place_rain_gauges.v1.json (scripts/place_rain_gauges.py), the nearest with a 15-minute
rainfall measure within 10 km: 112 of 122 places, 82 gauges.

No request of its own. The beach gauge fetch (beach_gauges.load) already reads the whole network's readings each
build and keeps the measures it is given; this table's are added to them (measures). So the line has only the hours
that cache holds: up to beach_gauges.KEEP_H (96 hours), and less for a gauge first kept since the cache last filled.
A whole UK day counts only with beach_gauges.COVER of its 96 slots; today runs to the latest reading. With no reading
in beach_gauges.STALE_H hours the line says when the last one was, never a figure; with none held, no line.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, time, timedelta
from functools import lru_cache

from dipcast import config

log = logging.getLogger(__name__)

FILE = config.PROCESSED / "place_rain_gauges.v1.json"
SCHEMA = "swimsignal.place-rain-gauges"


@lru_cache(maxsize=1)
def table() -> dict:
    """The gauge file, or {} when missing or of another schema."""
    try:
        doc = json.loads(FILE.read_text())
    except (OSError, ValueError):
        return {}
    return doc if doc.get("schema") == SCHEMA and str(doc.get("version", "")).startswith("1.") else {}


def measures() -> set[str]:
    """The live measures this table needs, for beach_gauges.load to keep."""
    return {g["measure"] for g in (table().get("gauges") or {}).values() if g.get("measure")}


def measured(held: dict[datetime, float], now: datetime, days: int = 7) -> dict | None:
    """{state, latest, mm_24h, days: [{date, mm, to?}]} from one gauge's 15-minute totals, or None with none held.
    days: whole UK days the readings cover (beach_gauges.COVER of their slots), back at most `days` days, then today
    to the latest reading as `to`."""
    from dipcast import beach_gauges as bg
    if not held:
        return None
    latest = max(held)
    out = {"state": "ok", "latest": latest.isoformat(), "from": min(held).isoformat()}
    if (now - latest).total_seconds() > bg.STALE_H * 3600:
        return {**out, "state": "no recent reading"}
    out["mm_24h"] = bg.total(held, latest, 24)
    today = latest.astimezone(bg.UK).date()
    rows = []
    for k in range(days, -1, -1):
        d = today - timedelta(days=k)
        start = datetime.combine(d, time(), tzinfo=bg.UK).astimezone(UTC)
        end = latest if k == 0 else datetime.combine(d + timedelta(days=1), time(), tzinfo=bg.UK).astimezone(UTC)
        slots = (end - start) / bg.SLOT
        got = [v for t, v in held.items() if start < t <= end]
        if slots >= 1 and len(got) >= bg.COVER * slots:
            rows.append({"date": d.isoformat(), "mm": round(sum(got), 1), **({"to": latest.isoformat()} if k == 0 else {})})
    out["days"] = rows
    return out


def attach(results: list[dict], now: datetime | None = None) -> int:
    """`measured` on each place's rain_timeline whose gauge has readings held. Returns how many. Never raises."""
    from dipcast import beach_gauges as bg
    from dipcast.water_pages import miles_said
    t = table()
    if bg.off() or not t:
        return 0
    now, n = now or datetime.now(UTC), 0
    for r in results:
        tl, near = r.get("rain_timeline"), (t.get("places") or {}).get(str(r.get("id")))
        if not tl or not near:
            continue
        try:
            g = t["gauges"][near[0]]
            m = measured(dict(bg.held(g["measure"])), now)
            if m is None:
                continue
            tl["measured"] = {"gauge": g.get("name"), "ref": near[0], "km": near[1],
                              "away": miles_said((float(r["lat"]), float(r["lon"])), (g["lat"], g["lon"])), **m}
            n += 1
        except Exception as e:  # noqa: BLE001 - one place's gauge must not stop the build
            log.warning("place gauge: %s: %s", r.get("id"), e)
    return n
