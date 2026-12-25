"""lake/<slug>/ for a lake with two or more listed places, and lake/ listing them (docs/SEARCH-2026-12.md).

A pilot, written only with DIPCAST_LAKE_PAGES=1 (switches.toml). What a lake's page holds that no other page does: the
places on that one water side by side, the storm overflows upstream of any of them in one table with each one's latest
annual return, and the Environment Agency's measured water temperatures for the lake, month by month.

No SwimSignal level: these pages can be read from a search result days after they were written. The temperature
estimates are shown with their day, and only on the day. Nothing here says water is safe or clean.
"""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

import pandas as pd

from dipcast.overflow_names import overflow_names
from dipcast.overflow_record import company_name
from dipcast.profile import share_tags
from dipcast.water_tiles import COLD_C, cold_html

FOLDER = "lake"
MIN_PLACES = 2
MONTHS = {5: "May", 6: "June", 7: "July", 8: "August", 9: "September"}
TITLE_MAX = 60
DESCRIPTION_MAX = 155
BASIN = re.compile(r" \([^)]*Basin\)$")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def plan(results: list[dict]) -> list[dict]:
    """[{name, slug, places, wb_ids}] for each lake with MIN_PLACES or more listed places, by name. A lake is the
    place's WFD water body; Windermere's two basins are one lake."""
    lakes: dict[str, dict] = {}
    for r in results:
        wb = r.get("water_body") or {}
        if r.get("kind") != "lake" or not wb.get("name") or not wb.get("id"):
            continue
        name = BASIN.sub("", str(wb["name"]))
        lake = lakes.setdefault(name, {"name": name, "slug": slug(name), "places": [], "wb_ids": set()})
        lake["places"].append(r)
        lake["wb_ids"].add(str(wb["id"]))
    out = [x for x in lakes.values() if len(x["places"]) >= MIN_PLACES]
    for x in out:
        x["places"].sort(key=lambda r: str(r["name"]).casefold())
    return sorted(out, key=lambda x: x["name"])


def overflows(lake: dict, upstream: dict[str, list[dict]]) -> list[dict]:
    """Each overflow upstream of any of the lake's places, once, with its shortest distance by water to one of them."""
    out: dict[str, dict] = {}
    for place in lake["places"]:
        for row in upstream.get(place["id"]) or []:
            oid = str(row.get("site_id") or "")
            if not oid:
                continue
            km = float(row.get("distance_km") or 0) + float(row.get("lake_distance_km") or 0)
            held = out.get(oid)
            if held is None or km < held["km"]:
                out[oid] = {"id": oid, "row": row, "km": km, "near": str(place["name"])}
    return sorted(out.values(), key=lambda o: (o["km"], o["id"]))


def _latest(returns: pd.DataFrame | None) -> str:
    """The newest annual return's count in words. No return and no count say so: missing is not none."""
    if returns is None or not len(returns):
        return "No annual return filed under this id"
    year, r = int(returns.index[-1]), returns.iloc[-1]
    if pd.isna(r["spills"]):
        return f"No count in the {year} return"
    n = int(r["spills"])
    said = f"{n:,} spill{'' if n == 1 else 's'} in {year}"
    if not pd.isna(r.get("spill_hours")):
        said += f", {float(r['spill_hours']):,.0f} hours"
    up = r.get("edm_operational_pct")
    if up is not None and not pd.isna(up) and up < 90:
        said += f" (monitor working {up:.0f}% of the year)"
    return said


def _counts(r: dict) -> tuple[int, int]:
    """(overflows its forecast counts, traced ones too far to count), as the place's own page gives them."""
    u = r.get("upstream_summary") or {}
    return int(u.get("overflows") or 0), int(u.get("too_far") or 0)


def _place_row(r: dict) -> str:
    c = r.get("classification") or {}
    rating = (f"Bathing water, rated {escape(str(c['class']).title())} for {int(c['year'])} (Environment Agency)"
              if c.get("class") and c.get("year") else "Not a designated bathing water")
    n, far = _counts(r)
    if n or far:
        traced = f"Its forecast counts {n} monitored overflow{'' if n == 1 else 's'} upstream"
        if far:
            traced += f", and {far} more {'is' if far == 1 else 'are'} too far away to count"
    else:
        traced = "No monitored overflow traced upstream"
    return (f'<li><a href="spot/{escape(r["id"])}/">{escape(str(r["name"]))}</a><br>'
            f'<span class="n">{rating}. {traced}.</span></li>')


def _temperatures(lake: dict, temps: dict) -> str:
    """The export's monthly middle values, a table for each basin with readings."""
    tables = []
    for x in temps.get("lakes") or []:
        if x.get("wb_id") not in lake["wb_ids"] or not x.get("monthly"):
            continue
        rows = "".join(f'<tr><th scope="row">{MONTHS[m["month"]]}</th><td>{m["median"]:.1f} °C</td>'
                       f'<td>{m["p25"]:.1f} to {m["p75"]:.1f} °C</td><td>{m["n"]}</td></tr>'
                       for m in x["monthly"] if m.get("month") in MONTHS and m.get("n"))
        s = x.get("summary") or {}
        tables.append(f'<h3>{escape(str(x["name"]))}</h3><p class="small">{s.get("readings", 0):,} readings, '
                      f'{str(s.get("first", ""))[:4]} to {str(s.get("last", ""))[:4]}.</p>'
                      '<div class="scroll"><table><thead><tr><th scope="col">Month</th><th scope="col">Middle reading</th>'
                      f'<th scope="col">Middle half</th><th scope="col">Readings</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if not tables:
        return ""
    return ('<h2 id="temperature">Water temperature in past years</h2><p>Temperatures the Environment Agency measured '
            'at its sampling points in the lake, May to September. They are past measurements, not today\'s temperature, '
            'and not measured where you get in.</p>' + "".join(tables)
            + '<p><a href="lake-temperatures.html">Every lake\'s temperature readings</a>.</p>')


def _today(lake: dict, today: str) -> str:
    """Each place's estimated water temperature for `today` (its `water_temp_est`, as its own page gives it), or ''
    with none dated today: an older figure is never shown as today's. The typical error, or that the month was not
    tested, goes with the figures."""
    held = [(r, e) for r in lake["places"] if (e := r.get("water_temp_est") or {}).get("date") == today
            and e.get("temp_c") is not None]
    if not held:
        return ""
    rows = "".join(f'<tr><th scope="row"><a href="spot/{escape(r["id"])}/">{escape(str(r["name"]))}</a></th>'
                   f'<td>About {e["temp_c"]} °C</td></tr>' for r, e in held)
    errors = [e["typical_c"] for _, e in held if e.get("typical_c") is not None]
    season = {e.get("test") for _, e in held if e.get("typical_c") is not None}
    tested = (f' In a test on past {"winters" if season == {"winter"} else "years"}, the typical error at lakes was '
              f'{max(errors):.1f} °C.' if len(errors) == len(held) else " These months have not been checked in a test.")
    cold = cold_html() if any(e["temp_c"] < COLD_C for _, e in held) else ""
    day = pd.Timestamp(today)
    return (f'<h2 id="today">Water temperature on {day.day} {day:%B %Y}</h2>{cold}<p>Estimates from the last 7 days\' '
            f'air temperature. Nobody measured the water for them.{tested}</p><div class="scroll"><table><thead><tr>'
            f'<th scope="col">Place</th><th scope="col">Estimate</th></tr></thead><tbody>{rows}</tbody></table></div>')


def _page(path: str, title: str, desc: str, body: str, root: str, mark: str, depth: int) -> str:
    url = f"{root}{path}"
    ld = json.dumps({"@context": "https://schema.org", "@type": "WebPage", "name": title, "url": url,
                     "description": desc}, ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="{'../' * depth}"><title>{escape(title)} · SwimSignal</title>
<meta name="description" content="{escape(desc)}">
<link rel="canonical" href="{escape(url)}">
{share_tags(f"{title} · SwimSignal", desc, url, root)}<script type="application/ld+json">{ld}</script>
<link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="page.css"><link rel="preload" href="fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>
<style>ul.places {{ list-style:none; padding:0; }} ul.places li {{ padding:10px 0; border-bottom:1px solid var(--line); }}
.n {{ color:var(--muted); font-size:var(--fs-note); }} .scroll {{ overflow-x:auto; }} main.doc tbody th {{ border-bottom:1px solid var(--line); font-weight:400; }}</style></head>
<body><header class="top"><a class="brand" href="./">{mark}SwimSignal</a><nav aria-label="Site"><a href="plan/">Plan a swim</a><a href="saved/">Saved</a><a href="about.html">About</a></nav></header>
<main class="doc">
{body}
</main>
<footer class="site-foot"><div class="rule"><p>A forecast, not a water test: check the signs at the water before you swim.</p>
<p><a href="about.html">About SwimSignal</a> · <a href="terms.html#data">Data credits</a> · <a href="privacy.html">Privacy</a></p></div></footer>
</body></html>
"""


def page(lake: dict, upstream: dict[str, list[dict]], returns: dict, temps: dict, overflow_pages: set[str],
         as_of: str, root: str, mark: str, today: str = "") -> str:
    name, places = lake["name"], lake["places"]
    # A place with nothing upstream has no file; one with overflows and no file is a fault, never "none found".
    lost = [r["id"] for r in places if any(_counts(r)) and not upstream.get(r["id"])]
    if lost:
        raise ValueError(f"no upstream overflows file for {', '.join(lost)}")
    found = overflows(lake, upstream)
    title = f"{name} water temperature and sewage overflows"
    if len(title) > TITLE_MAX:
        title = f"{name} water temperature"
    n, m = len(places), len(found)
    traced = f"{m} monitored storm overflow{'' if m == 1 else 's'} upstream" if m else "the overflow trace"
    now_temps = _today(lake, today)
    temp_said = "estimated water temperature today, past readings" if now_temps else "past water temperatures"
    desc = f"{name}: {temp_said}, {n} swimming places and {traced}. Not a water test."
    if len(desc) > DESCRIPTION_MAX:
        desc = f"{name}: {temp_said}, {n} swimming places. Not a water test."
    body = [f"<h1>{escape(name)}</h1>",
            f'<p class="lead">The {n} places on {escape(name)} that SwimSignal lists, the storm overflows traced upstream '
            f'of them, and {"estimated and past" if now_temps else "past"} water temperatures. Each place\'s page has its five-day sewage spill '
            'risk forecast. It is a forecast, not a water test.</p>',
            now_temps,
            '<h2 id="places">Places on this lake</h2>',
            '<ul class="places">' + "".join(_place_row(r) for r in places) + "</ul>",
            '<p class="small">A rating is a summary of samples from earlier seasons. It does not describe the water '
            'today.</p>',
            '<h2 id="overflows">Storm overflows upstream</h2>']
    if found:
        rows = []
        for o in found:
            plain, _ = overflow_names(o["row"].get("site_name"), o["id"])
            label = escape(plain)
            if o["id"] in overflow_pages:
                label = f'<a href="overflow/{escape(o["id"])}/">{label}</a>'
            rows.append(f'<tr><th scope="row">{label}<br><span class="n">{escape(company_name(o["row"].get("company") or ""))}</span></th>'
                        f'<td>{escape(_latest(returns.get(o["id"])))}</td><td>{o["km"]:.1f} km from {escape(o["near"])}</td></tr>')
        body.append('<p>Each overflow counted upstream of at least one place above, nearest first. A spill is counted '
                    'by the Environment Agency\'s 12/24 method and does not measure how much was discharged.</p>'
                    '<div class="scroll"><table><thead><tr><th scope="col">Overflow</th><th scope="col">Latest annual return</th>'
                    f'<th scope="col">Distance by water</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    else:
        body.append("<p>No monitored storm overflow was traced upstream of these places in this build. That is not a "
                    "finding that the water is unpolluted: there are other sources, and not every outfall is monitored.</p>")
    body.append('<p class="small">SwimSignal traces overflows up to 60 km upstream on the river network. Ones further '
                'away, or with no monitor, are not in this table. Some listed here are so far by water that the forecast '
                'gives them no weight.</p>')
    body.append(_temperatures(lake, temps))
    body.append(f'<p class="small">Contains Environment Agency data, Open Government Licence v3.0, and OS data © Crown '
                f'copyright and database right. Written {escape(as_of)}. <a href="lake/">Other lakes</a>.</p>')
    return _page(f"{FOLDER}/{lake['slug']}/", title, desc, "\n".join(x for x in body if x), root, mark, 2)


def index_page(lakes: list[dict], root: str, mark: str) -> str:
    items = "".join(f'<li><a href="lake/{x["slug"]}/">{escape(x["name"])}</a> '
                    f'<span class="n">{len(x["places"])} places</span></li>' for x in lakes)
    desc = ("Lakes with more than one listed swimming place: the storm overflows upstream and past water "
            "temperatures. Not a water test.")
    body = ('<h1>Lakes</h1><p class="lead">Lakes where SwimSignal lists two or more places. Each page compares them, '
            'lists the storm overflows traced upstream and gives water temperatures from past years.</p>'
            f'<ul class="places">{items}</ul>')
    return _page(f"{FOLDER}/", "Lakes: swimming places and sewage overflows", desc, body, root, mark, 1)


def read_temperatures(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}   # the pages then have no temperature section
