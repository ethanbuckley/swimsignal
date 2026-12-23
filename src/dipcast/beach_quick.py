"""water/quick.json: what the map says about a beach before its page is opened (preview/app.js, beachFacts): the official
advice in force, its rating, its last test in Northern Ireland, the sewage overflows near it, the day's wind, high water,
sea temperature and the date of its satellite picture. Every figure is one the water's own page gives, worked out by the same functions, so the two cannot
disagree. The day's waves are in water/index.json, which the map has already read.

Every figure that belongs to a day is kept by its date, so a copy a browser kept never passes for today's. A figure the
page does not have is left out, never written as none."""
from __future__ import annotations

import html
import re
from datetime import UTC, date, datetime

from dipcast import beach_pictures, coast_hours, coastal, tide_gauge, tide_stream, water_pages, water_tiles
from dipcast.water_tiles import UK

TAGS = re.compile(r"<a\b.*?</a>|<[^>]+>")   # a link goes with its words: there is nothing to press in a preview
POINTERS = ('class="wales-advice"', "on SEPA's page")   # where to find advice, not advice


def warning(nation: str, site: dict, snapshot: dict) -> str:
    """The official advice against bathing that the page keeps above its tiles, as plain words, or "". The Environment
    Agency's "no increased risk" is not a warning, and stays on the page with its dates."""
    if nation == "england":
        lines = [x for x in water_tiles.in_view(site, snapshot)
                 if "<b>" in x or (site.get("advice") or {}).get("state") == "increased"]
    else:
        lines = [x for x in water_tiles.split(nation, site, snapshot)["view"] if not any(p in x for p in POINTERS)]
    said = [re.sub(r"\s+", " ", html.unescape(TAGS.sub("", x))).strip() for x in lines]
    return " ".join(x if x.endswith(".") else x + "." for x in said if x)


def wind(water: str, now: datetime) -> dict[str, int]:
    """{day: mph}, the strongest hour of steady wind from 07:00 to 19:00 (the hours the waves' figure is for), for each
    day with all of those hours forecast."""
    part = (coast_hours._doc.get("wind") or {}) if coast_hours.on() else {}
    row = ((part.get("waters") or {}).get(water) or {}).get("w")
    if not row or "start" not in part:
        return {}
    days: dict[date, list] = {}
    for k, v in enumerate(row):
        t = datetime.fromtimestamp(part["start"] + 3600 * k, UTC).astimezone(UK)
        if 7 <= t.hour <= 19:
            days.setdefault(t.date(), []).append(v)
    today = now.astimezone(UK).date()
    return {d.isoformat(): max(v) for d, v in days.items() if d >= today and len(v) == 13 and None not in v}


def facts(nation: str, site: dict, snapshot: dict, at: tuple[float, float] | None, now: datetime, gauges: dict) -> dict:
    """One water's row. gauges is filled with the high water times of each gauge named, once for all its beaches."""
    today, out = now.astimezone(UK).date().isoformat(), {}
    if said := warning(nation, site, snapshot):
        out["a"] = said
    r, i = site.get("rating") or {}, site.get("indicator") or {}
    if r.get("value"):
        out["r"] = [str(r["value"]), r.get("year")]
    elif i.get("code") in ("Excellent", "Good", "Satisfactory", "Poor") and site.get("sampled_at"):
        out["i"] = [i["code"], coastal.instant(site["sampled_at"]).astimezone(UK).date().isoformat()]
    s = site.get("spills_nearby") or {}
    if s.get("overflows") and s.get("reporting"):   # with no monitor reporting there is no count to give
        out["s"] = [s.get("spilled") or 0, s["reporting"], s["overflows"], int(coastal.instant(s["to"]).timestamp())]
    if w := wind(site["id"], now):
        out["w"] = w
    sea = {d: t for d, t in (site.get("sea_temp") or {}).get("days") or [] if d >= today}
    e = site.get("water_temp_est") or {}
    if sea:
        out["t"] = sea
    elif e.get("date") == today:
        out["e"] = {today: e["temp_c"]}
    if beach_pictures.of(site["id"]):
        out["p"] = beach_pictures.of(site["id"])["date"]
    chosen = tide_gauge.pick(at) if at and site["id"] in tide_stream.read()["sites"] else None   # as the page's own tile
    if chosen:
        g, zone = chosen["gauge"], tide_gauge.ZONES.get(nation, UK)
        if g["name"] not in gauges:
            gauges[g["name"]] = [int(t.timestamp()) for _, found in
                                 tide_gauge.times(g, chosen["items"], now.astimezone(zone).date(), zone) for t in found.get("high", [])]
        if gauges[g["name"]]:
            out["g"] = g["name"]
    return out


def quick(directories: dict, written: set[str], points: dict | None, now: datetime | None = None) -> dict:
    """{"waters": {id: row}, "tides": {gauge: [unix seconds of each high water]}} for every water with a page."""
    now, gauges = now or datetime.now(UTC), {}
    rows = {site["id"]: facts(nation, site, snapshot, water_pages.position(nation, site, points), now, gauges)
            for nation, site, snapshot in water_pages.waters(directories) if site["id"] in written}
    return {"waters": {k: v for k, v in rows.items() if v}, "tides": {k: v for k, v in gauges.items() if v}}
