"""data/watch.json: what the alert service needs for "Watch my swims" that alerts.json does not hold (push/src/watch.js,
push/README.md, "Watch my swims"). Written only while DIPCAST_PUSH_WATCH is on, from figures the build already has: no
request of its own.

    {"generated_at": as in alerts.json, "dates": [today, tomorrow],
     "rivers": {spot id: {"floods": ["Flood alert: Upper River Wharfe"], "unread": true, "word": "high", "rise_m", "station"}},
     "beaches": {water id: {"name", "m": [highest wave forecast 07:00 to 19:00 today, tomorrow]}}}

`rivers` names only places with something to say, or whose flood alerts could not be read ("unread")."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from dipcast import coast_hours

DAY = range(7, 19)   # the hours that count: 07:00 up to 19:00, UK time
# Gauges whose level words may send a message, by RLOI id. Each was looked at over two years of its readings: tides
# move the level at some gauges, and there "rising fast" comes and goes twice a day (Trowlock Island, 7269, on the
# tidal Thames). A gauge nobody has looked at sends nothing.
GAUGES = frozenset({"2086", "3049", "3315", "3374", "6126", "7047", "7084", "8080", "8106", "8138", "8169"})


def rivers(results: list[dict], levels: bool) -> dict[str, dict]:
    """Each place's flood alerts in force and, with `levels`, its gauge's word (build_site.attach_flow_state)."""
    out = {}
    for r in results:
        alerts, state = r.get("flood_alerts"), r.get("river_state") or {}
        row: dict = {"unread": True} if alerts is None else {}
        floods = sorted({f"{a['severity']}: {a['area']}" for a in alerts or [] if a.get("severity") and a.get("area")})
        if floods:
            row["floods"] = floods
        word = r.get("flow_state")
        if levels and word and str(state.get("rloi")) in GAUGES:
            row.update(word=word, station=state.get("station"))
            if word == "rising fast" and state.get("rise_6h_m") is not None:
                row["rise_m"] = state["rise_6h_m"]
        if row:
            out[r["id"]] = row
    return out


def beaches(names: dict[str, str], now: datetime) -> dict[str, dict]:
    """The highest wave forecast in the day hours of today and tomorrow, at each water with hourly figures. A day with an
    hour missing is null."""
    out = {}
    if not coast_hours.on():
        return out
    begin = coast_hours.midnight(now)
    for water, name in names.items():
        f = coast_hours._from(coast_hours._doc.get("waves"), water, ("h",), begin)   # figures() works out the tide as well
        if not f:
            continue
        days: dict = {}
        for k, h in enumerate(f["h"]):
            at = datetime.fromtimestamp(begin + 3600 * k, UTC).astimezone(coast_hours.UK)
            if at.hour in DAY:
                days.setdefault(at.date(), []).append(h)
        first = now.astimezone(coast_hours.UK).date()
        m = [max(v) if len(v := days.get(first + timedelta(days=n), [])) == len(DAY) and None not in v else None for n in (0, 1)]
        if any(x is not None for x in m):
            out[water] = {"name": name, "m": m}
    return out


def document(results: list[dict], names: dict[str, str], generated_at: str, levels: bool) -> dict:
    now = datetime.fromisoformat(generated_at)
    today = now.astimezone(coast_hours.UK).date()
    return {"generated_at": generated_at, "dates": [(today + timedelta(days=n)).isoformat() for n in (0, 1)],
            "rivers": rivers(results, levels), "beaches": beaches(names, now)}
