#!/usr/bin/env python3
"""A sample weekly report for one area of the spot list, built from the files the site already publishes.

    python scripts/weekly_report.py --area "Cumbria and the Lake District" --out report.html

A sample for judging the idea (25 December 2026). Nothing builds, links or publishes it. It reads data/spots.json,
data/spots-lite.json and data/upstream/<id>.json from --site (the live site, or a built site folder) and makes no other request. It needs Node, for the levels.

What it can count, and what it cannot: each overflow's published row holds its latest spill alone, so the report says
which overflows had a spill in the week, never how many spills or for how long. No water samples are taken at these
places outside the bathing season, so it reports none. Nothing here says water is safe or clean.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")
ROOT = "https://swimsignal.co.uk/"
LEVELS_JS = Path(__file__).resolve().parents[1] / "src" / "dipcast" / "river_page_levels.cjs"
HIGH = ("high", "very high")
RAIN = {"drier": "Less than usual", "same": "About usual", "wetter": "More than usual"}


def read(site: str, path: str) -> dict | None:
    """The file's JSON, or None where it does not exist (a place with nothing upstream has no file)."""
    if not site.startswith("http"):
        f = Path(site) / path
        return json.loads(f.read_text()) if f.is_file() else None
    try:
        with urllib.request.urlopen(f"{site.rstrip('/')}/{path}", timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def site_levels(lite: dict, today: str) -> dict:
    """Each place's level by day as the site itself shows it: levels.js in Node, as the river pages use it
    (src/dipcast/river_page_levels.cjs). spots.json's own `label` is not the shown level: levels.js raises some."""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "spots-lite.json"
        f.write_text(json.dumps(lite))
        run = subprocess.run(["node", str(LEVELS_JS), str(f), today], check=True, capture_output=True, text=True,
                             timeout=120)
    return json.loads(run.stdout)


def day(d: date) -> str:
    return f"{d.day} {d:%B}"


def when(iso: str) -> datetime:
    t = datetime.fromisoformat(iso)
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(LONDON)


def overflows_of(places: list[dict], upstream: dict[str, list[dict]]) -> dict[str, dict]:
    """Each overflow upstream of any place, once, with the names of the places it is upstream of."""
    out: dict[str, dict] = {}
    for p in places:
        for row in upstream.get(p["id"]) or []:
            held = out.setdefault(str(row["site_id"]), {**row, "places": []})
            held["places"].append(p["name"])
    return out


def spilled(row: dict, since: datetime) -> str | None:
    """'now' for an overflow reported discharging on a live feed, 'week' for one whose latest spill ended at or after
    `since`, else None."""
    if row.get("status") == 1 and row.get("data_state") == "live":
        return "now"
    end = row.get("latest_event_end")
    return "week" if end and when(end) >= since else None


def table(head: list[str], rows: list[list[str]]) -> str:
    h = "".join(f'<th scope="col">{escape(x)}</th>' for x in head)
    b = "".join(f'<tr><th scope="row">{r[0]}</th>' + "".join(f"<td>{c}</td>" for c in r[1:]) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def link(p: dict) -> str:
    return f'<a href="{ROOT}spot/{escape(p["id"])}/">{escape(p["name"])}</a>'


def report(area: str, spots: dict, upstream: dict[str, list[dict]], levels: dict) -> str:
    places = sorted((s for s in spots["spots"] if s.get("area") == area), key=lambda s: s["name"].casefold())
    if not places:
        raise ValueError(f"no places in {area!r}")
    lost = [p["id"] for p in places if (p.get("upstream_summary") or {}).get("overflows") and p["id"] not in upstream]
    if lost:   # missing is not none
        raise ValueError(f"no upstream overflows file for {', '.join(lost)}")
    made = when(spots["generated_at"])
    today = made.date()
    since = datetime.combine(today - timedelta(days=7), datetime.min.time(), LONDON)
    n = len(places)

    # Rain
    weeks = {p["id"]: w for p in places if (w := (p.get("rain_timeline") or {}).get("week"))}
    words = [w["word"] for w in weeks.values()]
    rain_rows = [[link(p), f"{w['mm']:.0f} mm", f"{w['low']:.0f} to {w['high']:.0f} mm", RAIN[w["word"]]]
                 for p in places if (w := weeks.get(p["id"]))]
    if weeks:
        mm = [w["mm"] for w in weeks.values()]
        rain_said = (f"Rain in the seven days to {day(date.fromisoformat(next(iter(weeks.values()))['to']))} was "
                     f"{min(mm):.0f} to {max(mm):.0f} mm across the {len(weeks)} places with a comparison "
                     f"(middle value {median(mm):.0f} mm). It was less than usual at {words.count('drier')}, about "
                     f"usual at {words.count('same')} and more than usual at {words.count('wetter') or 'none'}.")
    else:
        rain_said = "There is no rain comparison in this update."

    # Overflows
    found = overflows_of(places, upstream)
    states = {k: spilled(v, since) for k, v in found.items()}
    hit = [found[k] for k, s in states.items() if s]
    unread = sum(r.get("data_state") != "live" for r in found.values())
    spill_said = (f"{len(hit)} of the {len(found)} monitored storm overflows traced upstream of these places reported a "
                  f"spill since {day(since.date())}. {sum(s == 'now' for s in states.values())} were discharging at "
                  f"{made:%H:%M} on {day(today)}. {unread} had no current live reading, so a spill there could be missing.")
    # By the water each one discharges into, naming no overflow or company: overflows are named one catchment at a time
    # and never as a national list (Ethan, 19 November 2026), and a report for every area would add up to one.
    waters: dict[str, dict] = {}
    for r in hit:
        name = " ".join(str(r.get("receiving_watercourse") or "An unnamed water").split())
        w = waters.setdefault(name.casefold(), {"name": name, "n": 0, "now": 0, "places": set()})
        w["n"] += 1
        w["now"] += states[str(r["site_id"])] == "now"
        w["places"].update(r["places"])
    spill_rows = []
    for w in sorted(waters.values(), key=lambda w: (-w["now"], -w["n"], w["name"].casefold())):
        near = sorted(w["places"])
        said = "; ".join(near[:3]) + (f"; and {len(near) - 3} more" if len(near) > 3 else "")
        spill_rows.append([escape(w["name"]), str(w["n"]), str(w["now"]), escape(said)])

    # Next five days
    shown = {p["id"]: {d["date"]: d["level"] for d in (levels.get(p["id"]) or {}).get("days") or []} for p in places}
    dates = sorted({d for by in shown.values() for d in by if d >= today.isoformat()})[:5]
    level_rows, low, clear, none = [], [], [], []
    for p in places:
        by = shown[p["id"]]
        said = {by.get(d) for d in dates}
        if not any(said):
            none.append(p["name"])
        elif said == {"low"}:
            low.append(p["name"])
        elif said == {"no overflows"}:
            clear.append(p["name"])
        else:
            level_rows.append([link(p)] + [escape(str(by.get(d) or "No forecast").capitalize()) for d in dates])
    others = "".join(f"<p><b>{label}:</b> {escape('; '.join(names))}.</p>" for label, names in
                     ((f"Low on all {len(dates)} days", low), ("No monitored overflow upstream", clear),
                      ("No forecast", none)) if names)
    heads = ["Place"] + [f"{date.fromisoformat(d):%a} {date.fromisoformat(d).day}" for d in dates]
    higher = sum(any(shown[p["id"]].get(d) in HIGH for d in dates) for p in places)
    next_said = (f"{higher} of {n} places have a high or very high sewage spill risk on at least one of the next "
                 f"{len(dates)} days, as forecast at {made:%H:%M} on {day(today)}.")

    # Temperature and notices
    temps = [e["temp_c"] for p in places if (e := p.get("water_temp_est") or {}).get("date") == today.isoformat()]
    temp_said = (f"Estimated water temperature on {day(today)}: {min(temps)} to {max(temps)} °C. These are estimates "
                 "from air temperature, not measurements. Below 15 °C is cold water, the RNLI says."
                 if temps else "No water temperature estimate dated today.")
    notices: dict[str, dict] = {}
    for p in places:
        for a in p.get("flood_alerts") or []:
            notices.setdefault(a["area_id"], {**a, "places": []})["places"].append(p["name"])
    notice_items = [f'<li><a href="{escape(a["url"])}">{escape(a["severity"])}: {escape(a["area"])}</a> '
                    f'({escape(", ".join(a["places"]))})</li>' for a in notices.values()]
    notice_items += [f'<li>{link(p)}: {escape(a["line"])}</li>' for p in places if (a := p.get("local_advice") or {}).get("line")]

    notice_items += [f'<li>{link(p)}: {escape(said)}</li>' for p in places
                     if (said := (levels.get(p["id"]) or {}).get("official"))]
    title = f"{area}: swimming report, {day(since.date())} to {day(today)} {today.year}"
    body = f"""<h1>{escape(title)}</h1>
<p class="lead">Rain, storm overflow spills and the forecast for the {n} river and lake places SwimSignal lists here.
It was written at {made:%H:%M} on {day(today)} and does not change after that. It is not a water test.</p>
<h2>In short</h2><ul><li>{rain_said}</li><li>{spill_said}</li><li>{next_said}</li><li>{temp_said}</li></ul>
<h2>Warnings and notices when written</h2>
{'<ul>' + "".join(notice_items) + '</ul>' if notice_items else '<p>None held by SwimSignal for these places. Check the signs at the water.</p>'}
<h2>The next {len(dates)} days</h2>
<p>Sewage spill risk. Low is a forecast about sewage, not a safety check. Each place's page has the newest forecast.</p>
{table(heads, level_rows) if level_rows else ""}
{others}
<h2>Where overflows spilled in the week</h2>
<p>Storm overflows by the water they discharge into. The companies' live feeds give each overflow's latest spill, so
this report cannot say how often each one spilled, or for how long. An overflow far upstream may have little effect on
a place. Each place's page names the overflows upstream of it.</p>
{table(["Water", "Overflows with a spill", "Discharging when written", "Upstream of"], spill_rows) if spill_rows else "<p>None reported.</p>"}
<h2>Rain in the past week</h2>
<p>"Usual" is the middle half of the same calendar week in 2023 to 2025. Three years is a short record.</p>
{table(["Place", "This week", "Usual", "Compared"], rain_rows)}
<h2>What this report does not cover</h2>
<p>It has no water samples: none are taken at these places in winter. Farm runoff, wildlife, algae and flow speed are
not counted in the spill figures.</p>
<p class="n">Contains Environment Agency data, Open Government Licence v3.0, and OS data © Crown copyright and
database right. Storm overflow data from the water
companies via the National Storm Overflow Hub. Weather data by Open-Meteo.com.</p>"""
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{escape(title)}</title>
<style>
body {{ font-family: system-ui, sans-serif; line-height:1.5; margin:0; }} main {{ max-width:760px; margin:0 auto; padding:16px; }}
table {{ border-collapse:collapse; width:100%; font-size:12px; }} th, td {{ text-align:left; padding:6px 4px 6px 0;
border-bottom:1px solid #ccd; vertical-align:top; }} tbody th {{ font-weight:400; }} .scroll {{ overflow-x:auto; }}
.n {{ color:#556; font-size:13px; }} h1 {{ font-size:26px; line-height:1.2; }}</style></head>
<body><main>
{body}
</main></body></html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--area", default="Cumbria and the Lake District")
    ap.add_argument("--site", default=ROOT, help="the live site, or a built site folder")
    ap.add_argument("--out", default="weekly-report.html")
    a = ap.parse_args(argv)
    spots = read(a.site, "data/spots.json")
    upstream = {p["id"]: doc.get("overflows") or [] for p in spots["spots"]
                if p.get("area") == a.area and (doc := read(a.site, f"data/upstream/{p['id']}.json"))}
    levels = site_levels(read(a.site, "data/spots-lite.json"), when(spots["generated_at"]).date().isoformat())
    Path(a.out).write_text(report(a.area, spots, upstream, levels))
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
