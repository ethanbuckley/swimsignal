"""beach-card/<id>.json: what a beach's card on another website shows (embed.html?beach=<id>, embed-beach.js).

SwimSignal forecasts no pollution at these beaches, so the card holds no level. It holds the official advice in force
and where to check it, what the overflow monitors reported, the sea temperature, waves, wind and tide, and the last
official rating. Every figure is one the beach's own page gives, worked out by the same functions, so the two cannot
disagree. Each figure that belongs to a time is kept with that time, so an old copy never passes for now.

beach-card/index.json: the beaches that have one, by country and stretch of coast, for widget.html's list."""
from __future__ import annotations

import html
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from dipcast import (beach_quick, beaches_page, coast_hours, coastal, coastal_spills, ireland, northern_ireland, scotland, scotland_spills,
                     sea_temp, tide_gauge, water_pages, wales)

FOLDER = "beach-card"
UK = water_pages.UK_TIME
TAGS = re.compile(r"<[^>]+>")
TAGS_P = re.compile(r"</?(p|b)\b[^>]*>")   # a credit keeps its links
AGENCY_CREDIT = {"england": coastal, "wales": wales, "scotland": scotland, "ireland": ireland,
                 "northern_ireland": northern_ireland}
# The companies' monitors, as the spot card credits them (embed.js, CREDIT). Scotland's has its own words.
OVERFLOW_CREDIT = "Overflows: water companies via the National Storm Overflow Hub and Stream (CC BY 4.0)."


def sea(site: dict) -> bool:
    return water_pages.INDEX_KINDS.get(str(site.get("kind") or "").lower()) == "sea"


def plain(x: str) -> str:
    return html.unescape(TAGS.sub("", x)).strip()


def overflow_line(nation: str, site: dict) -> str:
    """The page's own sentence on what the monitors reported, or "". It never says "none" without the monitors' count.
    With no monitor near the beach the card says nothing: "none on our map" reads as good news on a card this short."""
    if not (site.get("spills_nearby") or {}).get("overflows") and not (site.get("spills_nearby") or {}).get("unavailable"):
        return ""
    line = (scotland_spills.line(site) if nation == "scotland" else coastal_spills.line(site))
    said = plain(line or "")
    return f"{said}." if said and not said.endswith(".") else said


def temperature(site: dict, today: str) -> dict | None:
    """{"kind": "model" or "estimate", "days": {date: °C}} from today on."""
    days = {d: t for d, t in (site.get("sea_temp") or {}).get("days") or [] if d >= today}
    if days:
        return {"kind": "model", "days": days}
    e = site.get("water_temp_est") or {}
    return {"kind": "estimate", "days": {e["date"]: e["temp_c"]}} if e.get("date") == today else None


def hours(water: str, at: tuple[float, float] | None, now: datetime) -> dict | None:
    f = coast_hours.figures(water, at, now) if coast_hours.on() else None
    if f is None:
        return None
    out = {k: f[k] for k in ("start", "hours", "run", "km", "h", "w", "f", "g") if k in f}
    if t := f.get("tide"):
        out["tide"] = {"gauge": t["gauge"], "miles": round(t["km"] / 1.609344), "times": t["times"]}
    return out


def rating(nation: str, site: dict) -> dict | None:
    r, i = site.get("rating") or {}, site.get("indicator") or {}
    if r.get("value") and r.get("year") and water_pages.designated(nation, site):
        return {"words": f"{r['value']}", "year": r["year"]}
    if nation == "northern_ireland" and i.get("code") in ("Excellent", "Good", "Satisfactory", "Poor") and site.get("sampled_at"):
        return {"words": i["code"], "sampled": coastal.instant(site["sampled_at"]).astimezone(UK).date().isoformat()}
    return None


def credits(nation: str, got: dict | None, at, temp: dict | None, overflows: str) -> list[str]:
    """The sources' notices, short, as HTML: only for what this card shows. Every body the beach's page credits for one
    of these figures is here; the page and terms.html#data have the longer words."""
    out = [TAGS_P.sub("", AGENCY_CREDIT[nation].CREDIT_HTML).replace(" The EA does not endorse SwimSignal.", "")]
    model = [name for name, there in (("waves", got), ("sea temperature", temp and temp["kind"] == "model"),
                                      ("tides", got and "tide" in got)) if there]
    if model:
        dois = [coast_hours.DOI] if got else []
        if len(model) > (1 if got else 0):
            dois.append(sea_temp.DOI)
        links = ", ".join(f'<a href="{d}">{d.removeprefix("https://")}</a>' for d in dois)
        out.append(f"Model for {', '.join(model)}: generated using E.U. Copernicus Marine Service Information; {links}.")
    if got and "w" in got:
        out.append('Wind: contains Met Office data © Crown copyright, from <a href="https://open-meteo.com/">Open-Meteo</a>, '
                   'joined and rounded by SwimSignal (<a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>).')
    if got and "tide" in got and (chosen := tide_gauge.pick(at)):
        out.append(tide_gauge.READINGS[chosen["gauge"]["network"]])
    if overflows:
        out.append(TAGS_P.sub("", scotland_spills.CREDIT_HTML) if nation == "scotland" else OVERFLOW_CREDIT)
    return out


def facts(nation: str, site: dict, snapshot: dict, at: tuple[float, float] | None, now: datetime) -> dict:
    today = now.astimezone(UK).date().isoformat()
    n = water_pages.NATIONS[nation]
    got, temp, overflows = hours(site["id"], at, now), temperature(site, today), overflow_line(nation, site)
    out = {"id": site["id"], "name": site["name"], "nation": n["place"], "designated": water_pages.designated(nation, site),
           "made_at": now.astimezone(UTC).isoformat(timespec="seconds"),
           "official": {"agency": n["agency"], "what": n["official"], "href": water_pages.official_href(nation, site)}}
    if said := beach_quick.warning(nation, site, snapshot):
        advice = site.get("advice") or {}
        out["warning"] = {"text": said, **({"expires": advice["expires_at"]} if advice.get("expires_at") and advice.get("state") == "increased" else {})}
    if nation == "england" and coastal.advice_unavailable(snapshot):
        out["advice_unread"] = True
    if snapshot.get("fetched_at"):
        out["advice_read"] = snapshot["fetched_at"]
    for key, value in (("overflows", overflows), ("temp", temp), ("hours", got), ("rating", rating(nation, site))):
        if value:
            out[key] = value
    out["credits"] = credits(nation, got, at, temp, overflows)
    return out


def write(site_dir: Path, directories: dict, written: set[str], points: dict | None, now: datetime | None = None) -> int:
    """One file for each sea water with a page, and the list of them. Returns how many; one that fails is left out."""
    now = now or datetime.now(UTC)
    out = site_dir / FOLDER
    out.mkdir(parents=True, exist_ok=True)
    groups: dict[tuple[int, int, str], list] = {}
    for nation, site, snapshot in water_pages.waters(directories):
        if site["id"] not in written or not sea(site):
            continue
        at = water_pages.position(nation, site, points)
        row = facts(nation, site, snapshot, at, now)
        (out / f"{site['id']}.json").write_text(json.dumps(row, ensure_ascii=False, separators=(",", ":")))
        coast, coasts = beaches_page.coast(nation, site, at), beaches_page.order(nation)
        place = water_pages.NATIONS[nation]["place"].removeprefix("the ")
        key = (beaches_page.ORDER.index(nation), coasts.index(coast) if coast in coasts else len(coasts), f"{place}: {coast}")
        groups.setdefault(key, []).append({"id": site["id"], "name": site["name"]})
    doc = {"groups": [{"area": key[2], "places": sorted(v, key=lambda p: p["name"].lower())} for key, v in sorted(groups.items())]}
    (out / "index.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    return sum(len(v) for v in groups.values())
