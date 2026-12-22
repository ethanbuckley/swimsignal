"""Whether a freshly packed region may replace the one shown. A refresh that fails any of these leaves the last one standing,
with its own date on it, rather than put a map of old or missing figures under a new date."""

from __future__ import annotations

from datetime import datetime

# Of the gauges that sent anything in the file's 48 hours, this share must have sent something in the last 6. One in ten or so
# is out of service at any time (7 of 35 rain gauges in the Lakes on 22 December), and that is not a late feed.
HEARD_H, HEARD_SHARE = 6, 0.8
FORECAST_H = 6                  # the pollution forecast is made again every half hour or so
SPILLS_H = 6                    # past an hour the map itself says "not read since"; past this the layer is of no use
WEATHER_RUN_H, WEATHER_HOURS = 24, 96
LOST_SHARE = 0.1                # no more of the places, gauges or overflows may vanish between two refreshes


def problems(doc: dict, old: dict | None = None) -> list[str]:
    """What stops this file from being shown, in words. Empty when nothing does."""
    at = datetime.fromisoformat
    now, out = at(doc["now"]), []
    age = lambda t: (now - at(t)).total_seconds() / 3600
    for part, name in (("gauges", "river gauges"), ("rain", "rain gauges")):
        all_, last = doc[part], lambda g: g["last"][0] if isinstance(g.get("last"), list) else g.get("last")
        working = [g for g in all_ if g["read"] and last(g)]
        heard = sum(age(last(g)) <= HEARD_H for g in working)
        if not working or heard < HEARD_SHARE * len(working):
            out.append(f"only {heard} of {len(working)} working {name} sent anything in the last {HEARD_H} hours")
        before = sum(bool(g["read"] and last(g)) for g in old[part]) if old else 0
        if len(working) < (1 - LOST_SHARE) * before:
            out.append(f"working {name} fell from {before} to {len(working)}")
    if age(doc["issued"]) > FORECAST_H:
        out.append(f"the pollution forecast is {age(doc['issued']):.0f} hours old")
    if age(doc["polled"]) > SPILLS_H:
        out.append(f"the spill record stops {age(doc['polled']):.0f} hours ago")
    if age(doc["field"]["runs"]["near"]) > WEATHER_RUN_H:
        out.append(f"the weather model's run is {age(doc['field']['runs']['near']):.0f} hours old")
    if doc["field"]["start"] != doc["now"]:
        out.append("the weather does not start at the hour shown")
    if doc["field"]["hours"] < WEATHER_HOURS:
        out.append(f"the weather reaches {doc['field']['hours']} hours, not {WEATHER_HOURS}")
    for part in ("places", "gauges", "rain", "overflows"):
        if old and len(doc[part]) < (1 - LOST_SHARE) * len(old[part]):
            out.append(f"{part} fell from {len(old[part])} to {len(doc[part])}")
    if old and old["now"] > doc["now"]:
        out.append("it is older than the one shown")
    return out
