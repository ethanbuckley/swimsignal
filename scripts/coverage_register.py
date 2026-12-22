"""One row per swimming place the site lists, saying what it holds for each, with nothing counted twice.

    uv run python scripts/coverage_register.py                        # reads the published site's JSON
    uv run python scripts/coverage_register.py --site SITE            # or a built site folder

Writes docs/location-coverage/register.csv and REGISTER.md. It reads the files a build publishes and data/raw/
postcodes.json; it asks no data source for anything, and nothing here feeds the build.

A place with a forecast and an official bathing water under the same id (or 'bw-' and it) is one row, the rule the
site's own map and search follow (preview/model.js, outsideWaters). Sampling points that share a lake and have
their own ids stay separate rows: the official body publishes them separately.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import urllib.request
from collections import Counter
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "location-coverage"
SITE_URL = "https://swimsignal.co.uk/"
DIRECTORIES = {"coastal": "England", "wales": "Wales", "scotland": "Scotland", "ireland": "Republic of Ireland",
               "northern_ireland": "Northern Ireland"}
WITHIN_KM = 15 * 1.609344
COLUMNS = ("id", "name", "nation", "kind", "lat", "lon", "forecast_days", "daily_forecast", "official_record", "latest_sample",
           "sample_age_days", "monitored_spills", "weather", "water_temp", "rain_now", "sea_temp", "toilets", "parking")


def reader(site: str | None):
    """path -> the parsed JSON, from a built folder or the published site."""
    if site:
        return lambda path: json.loads((Path(site) / path).read_text())

    def get(path: str):
        with urllib.request.urlopen(urllib.request.Request(SITE_URL + path, headers={"User-Agent": "coverage-register"}),
                                    timeout=60) as r:
            return json.load(r)
    return get


def day(value) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def latest_sample(record: dict) -> date | None:
    """The newest dated laboratory sample the site holds for a place, from whichever field its source fills."""
    found = [(record.get("sample") or {}).get("taken_at"), (record.get("history") or {}).get("last"),
             record.get("sampled_at"), (record.get("lab_sample") or {}).get("taken_at")]
    days = [d for d in map(day, found) if d]
    return max(days) if days else None


def facilities(path: Path) -> dict[str, tuple[str, str]]:
    """id -> (toilets, parking) from coverage.csv: 'yes' where a source maps one, else 'unknown', never 'no'."""
    if not path.exists():
        return {}
    known = lambda v: "yes" if v not in ("", "unknown") else "unknown"
    with path.open(newline="") as f:
        return {r["id"]: (known(r["toilets"]), known(r["parking"])) for r in csv.DictReader(f)}


def rows(get, facility: dict) -> list[dict]:
    spots = get("data/spots.json")
    today = day(spots["generated_at"])
    positions = {w[1]: (w[3], w[4]) for w in get("water/index.json")["waters"]}
    directory = {}
    for name, nation in DIRECTORIES.items():
        for s in get(f"data/{name}.json")["sites"]:
            directory[str(s["id"])] = (nation, s)
    out, taken = [], set()

    def add(pid, name, nation, kind, lat, lon, record, official, **held):
        sampled = latest_sample(record)
        toilets, parking = facility.get(pid, ("unknown", "unknown"))
        out.append({"id": pid, "name": name, "nation": nation, "kind": kind, "lat": lat, "lon": lon,
                    "official_record": int(official), "latest_sample": sampled.isoformat() if sampled else "",
                    "sample_age_days": (today - sampled).days if sampled else "", "toilets": toilets,
                    "parking": parking, **held})

    for s in spots["spots"]:
        pid = s["id"]
        twin = next((k for k in (pid, pid.removeprefix("bw-")) if k in directory), None)
        other = directory[twin][1] if twin else {}
        if twin:
            taken.add(twin)
        nation = "Scotland" if s.get("trial") == "scotland" or s.get("area") == "Scotland" else "England"
        add(pid, s["name"], nation, s.get("kind", ""), s.get("lat"), s.get("lon"), {**other, **s},
            official=bool(twin) or s.get("source") == "designated",
            forecast_days=len(s.get("days") or []),
            # levels.js's `daily`: the site gives a day's level only where an overflow is counted upstream
            daily_forecast=int(not s.get("error") and (s.get("upstream_summary") or {}).get("overflows", 0) > 0),
            monitored_spills=int((s.get("upstream_summary") or {}).get("overflows", 0) > 0),
            weather=int(bool((s.get("weather") or {}).get("days"))),
            water_temp="measured" if s.get("water_temp") else "estimate" if s.get("water_temp_est") else "",
            rain_now=int(bool(s.get("rain_timeline"))), sea_temp=int(bool(s.get("sea_temp"))))
    for pid, (nation, s) in directory.items():
        if pid in taken:
            continue
        lat, lon = positions.get(pid, (s.get("lat"), s.get("lon")))
        add(pid, s["name"], nation, s.get("kind", ""), lat, lon, s, official=True, forecast_days=0, daily_forecast=0,
            monitored_spills=int((s.get("spills_nearby") or {}).get("overflows", 0) > 0), weather=0,
            water_temp="estimate" if s.get("water_temp_est") else "", rain_now=int(bool(s.get("rain_now"))),
            sea_temp=int(bool(s.get("sea_temp"))))
    return sorted(out, key=lambda r: (r["nation"], str(r["name"]).lower(), r["id"]))


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    return 6371 * math.hypot(x, math.radians(b[0] - a[0]))


def gaps(table: list[dict], districts: dict) -> list[tuple[str, int, int, int]]:
    """(postcode area, districts, districts with no forecast place within 15 miles, with no listed place at all),
    most districts without a forecast first. A district is a rough stand-in for where people live."""
    placed = [r for r in table if r["lat"] is not None and r["lon"] is not None]
    forecast = [(r["lat"], r["lon"]) for r in placed if r["daily_forecast"]]
    every = [(r["lat"], r["lon"]) for r in placed]
    total, no_forecast, none = Counter(), Counter(), Counter()
    for code, at in districts.items():
        area = code.rstrip("0123456789") if code[:2].isalpha() else code[:1]
        total[area] += 1
        if not any(km(at, p) <= WITHIN_KM for p in forecast):
            no_forecast[area] += 1
            if not any(km(at, p) <= WITHIN_KM for p in every):
                none[area] += 1
    return sorted(((a, total[a], no_forecast[a], none[a]) for a in total), key=lambda g: (-g[2], -g[3], g[0]))


def report(table: list[dict], generated: str, districts: dict) -> str:
    forecast = [r for r in table if r["daily_forecast"]]
    rest = [r for r in table if not r["daily_forecast"]]
    five = [r for r in forecast if r["forecast_days"] >= 5]
    unlinked = sum(bool(r["forecast_days"]) for r in rest)
    empty = len(rest) - unlinked

    def row(label, test):
        a, b = sum(map(test, forecast)), sum(map(test, rest))
        return f"| {label} | {a} | {b} | {a + b} |"
    age = lambda n: lambda r: r["sample_age_days"] != "" and r["sample_age_days"] <= n
    g = gaps(table, districts)
    n_all = sum(x[1] for x in g)
    without_f, without_any = sum(x[2] for x in g), sum(x[3] for x in g)
    return "\n".join([
        "# Coverage register", "",
        f"Made by `scripts/coverage_register.py` from the site's published files, build of {datetime.fromisoformat(generated):%-d %B %Y %H:%M %Z}.",
        "One row per place is in `register.csv`. Facility columns draw on OpenStreetMap and are under ODbL 1.0.", "",
        f"**{len(table)} places.** {len(forecast)} have a daily spill forecast ({len(five)} of them for five days). "
        f"{len(rest)} do not. {unlinked} of those have days of rain and river data but no monitored overflow counted "
        f"upstream, so the site gives no daily level. The other {empty} have no days at all.", "",
        "| Places that hold | With a daily forecast | Without | All |", "|---|---:|---:|---:|",
        row("any place", lambda r: 1),
        row("an official bathing-water record", lambda r: r["official_record"]),
        row("a laboratory sample from the last 30 days", age(30)),
        row("a laboratory sample from the last 120 days", age(120)),
        row("a laboratory sample from the last 365 days", age(365)),
        row("a monitored overflow counted nearby or upstream", lambda r: r["monitored_spills"]),
        row("a weather forecast", lambda r: r["weather"]),
        row("a measured water temperature", lambda r: r["water_temp"] == "measured"),
        row("a water temperature estimate only", lambda r: r["water_temp"] == "estimate"),
        row("recent or forecast rain", lambda r: r["rain_now"]),
        row("a sea temperature from a model", lambda r: r["sea_temp"]),
        row("toilets mapped", lambda r: r["toilets"] == "yes"),
        row("parking mapped", lambda r: r["parking"] == "yes"), "",
        "A blank or zero means the site holds nothing, not that nothing exists. Official sampling mostly stops outside",
        "the bathing season, so the 30-day row is small in winter.", "",
        "## Places with no daily forecast", "",
        "| Nation | River or lake | Other | All |", "|---|---:|---:|---:|",
        *[f"| {n} | {sum(r['kind'] in ('river', 'lake', 'inland') for r in rest if r['nation'] == n)} "
          f"| {sum(r['kind'] not in ('river', 'lake', 'inland') for r in rest if r['nation'] == n)} "
          f"| {sum(r['nation'] == n for r in rest)} |" for n in sorted({r["nation"] for r in rest})], "",
        "## Where people are far from a place", "",
        f"Of {n_all} postcode districts in England, Scotland and Wales, {without_f} have no place with a daily forecast within 15 miles",
        f"in a straight line, and {without_any} have no listed place of either kind. A district is only a rough stand-in",
        "for where people live. The 15 postcode areas with the most districts lacking a daily-forecast place:", "",
        "| Postcode area | Districts | No daily forecast within 15 miles | No place at all within 15 miles |", "|---|---:|---:|---:|",
        *[f"| {a} | {t} | {f} | {n} |" for a, t, f, n in g[:15]], ""])


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--site", help="a built site folder; the published site when not given")
    args = p.parse_args()
    get = reader(args.site)
    table = rows(get, facilities(OUT / "coverage.csv"))
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "register.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(table)
    districts = json.loads((ROOT / "data" / "raw" / "postcodes.json").read_text())["districts"]
    (OUT / "REGISTER.md").write_text(report(table, get("data/spots.json")["generated_at"], districts))
    print(f"{len(table)} places written to {OUT}")


if __name__ == "__main__":
    main()
