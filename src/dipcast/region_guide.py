"""guide/<slug>/: one region's waters, for someone choosing where to swim. The Lake District is the first.

A guide is one file, guides/regions/<slug>.toml, with its pictures beside it in guides/regions/<slug>/. The file holds
the lakes, the shores where a person can get in, and who says so: each fact was read on the page named under it on the
day in `read`. The page adds what the build knows today: official ratings, notices, the sewage risk by day, and past
spill days by month. A shore with `page = "water"` is a water page the forecast does not cover: it
gets a link and any official rating, and no level. Levels are written with their dates and the script shows only the reader's own day, so a copy kept
overnight never shows yesterday's level as today's.

The reader picks what matters (no motorboats, a bus, toilets, an accessible path, a good rating, no overflow found upstream) and the lakes
that do not fit step back. Ratings and overflows are read from the build's own data each time, never from the file, so a
rating that is lost leaves the choice by itself. A shore with advice against swimming (local_advice.py) or a notice in
force that restricts it is left out, and a lake with no shore left goes too. Nothing here ranks lakes or says that a
swim is safe. No prices: they change.

Written only with DIPCAST_REGION_GUIDES=1 (switches.toml).
"""

from __future__ import annotations

import json
import shutil
import tomllib
from datetime import date
from html import escape
from pathlib import Path

from dipcast.local_advice import LOCAL_ADVICE
from dipcast.water_tiles import COLD_C, COLD_LINE, COLD_URL

FOLDER = "guide"
SOURCE = Path(__file__).resolve().parents[2] / "guides" / "regions"
LEVELS = {"low": ("low", "Low risk"), "moderate": ("moderate", "Moderate risk"), "high": ("high", "High risk"),
          "very high": ("veryhigh", "Very high risk"), "no overflows": ("clear", "No overflow found upstream")}
LICENCES = {"https://creativecommons.org/licenses/by-sa/2.0/": "CC BY-SA 2.0", "https://creativecommons.org/licenses/by/4.0/": "CC BY 4.0",
            "https://creativecommons.org/licenses/by/3.0/": "CC BY 3.0", "https://creativecommons.org/licenses/by/2.0/": "CC BY 2.0",
            "https://creativecommons.org/licenses/by-sa/4.0/": "CC BY-SA 4.0", "https://pixabay.com/service/license-summary/": "Pixabay licence"}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
GOOD = ("good", "excellent")
TOP_C = 24   # the top of the water temperature chart


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def read_on(g: dict) -> str:
    return f'on {day(g["read"])}'


def q(s: str) -> str:
    return escape(str(s), quote=True)


def number(n: int) -> str:
    return NUMBERS[n] if n < len(NUMBERS) else str(n)


def listed(names: list[str]) -> str:
    return " and ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)


def read(slug: str, source: Path = SOURCE) -> dict:
    """A guide's file with its map's shapes. A file that cannot be read stops here: the build says so and goes on."""
    return {"no": [], "town": []} | tomllib.loads((source / f"{slug}.toml").read_text()) | {"map": json.loads((source / slug / "map.json").read_text())}


def slugs(source: Path = SOURCE) -> list[str]:
    return sorted(f.stem for f in source.glob("*.toml"))


def fill(g: dict, spots: dict[str, dict], levels: dict[str, dict], waters: dict[str, dict] | None = None) -> dict:
    """The guide with what the build knows of each shore, without those it must leave out (`left`: id and why)."""
    lakes, left = [], []
    for lake in g["lake"]:
        shores = []
        for h in lake["shore"]:
            if h.get("page") == "water":   # a page in water/: no forecast there
                s, lv = (waters or {}).get(h["id"]) or {}, {}
            else:
                s, lv = spots.get(h["id"]) or {}, levels.get(h["id"]) or {}
            why = ("no place page" if not s else "local advice" if h["id"] in LOCAL_ADVICE else
                   "official notice" if any(o.get("restricts") and o.get("state") != "gone" for o in s.get("official") or []) else
                   "rated poor" if rating(s).get("class") == "poor" else "")
            if why:
                left.append((h["id"], why))
                continue
            shores.append(h | {"days": lv.get("days") or [], "official": lv.get("official") or "", "rating": rating(s),
                               "seasonal": s.get("seasonal") or {}, "level": lv.get("level") or ""})
        if not shores:
            continue
        has = [k for k in lake["has"]]
        if any(h["rating"].get("class") in GOOD for h in shores):
            has.append("rated")
        if all(h["level"] == "no overflows" for h in shores):
            has.append("clear")
        lakes.append(lake | {"shore": shores, "has": has, "poor": _poor(spots.get(lake.get("avoid") or "") or {}, g)})
    return g | {"lake": lakes, "left": left}


def rating(s: dict) -> dict:
    """The official rating: the Environment Agency's, or SEPA's for a place in Scotland. {} where nobody rates it."""
    if s.get("classification"):
        return s["classification"]
    got = (s.get("sepa") or {}).get("rating") or {}
    return {"class": got["value"].lower(), "year": got["year"]} if got.get("value") and got.get("year") else {}


def _poor(s: dict, g: dict) -> str:
    """A nearby official site that is rated poor now, and since when. Nothing once its rating improves."""
    r = s.get("classification") or {}
    if r.get("class") != "poor":
        return ""
    years = []
    for y, got in r.get("history") or []:
        if got != "poor":
            break
        years.append(int(y))
    since = f" every year since {min(years)}" if len(years) > 1 else f" in {r['year']}"
    name = s["name"].split(" at ")[-1]
    return f"{name}, on the same {g['word'][0]}, has been rated poor{since}. {g['tester']} advises against swimming there."


def spill_days(g: dict) -> tuple[list[tuple[str, list[int], list[int]]], list[str], list[str]]:
    """Per lake, the share of days in each month with a spill recorded upstream, from its shore with the fullest record:
    (name, twelve percentages, years). Then the lakes with no overflow found, and those with no record to show."""
    rows, clear, none = [], [], []
    for lake in g["lake"]:
        got = [h["seasonal"] for h in lake["shore"] if h["seasonal"].get("days")]
        if "clear" in lake["has"]:
            clear.append(lake["name"])
        elif got:
            s = max(got, key=lambda s: (sum(s["days"]), sum(s["spill"])))
            rows.append((lake["name"], [round(100 * x / d) if d else 0 for x, d in zip(s["spill"], s["days"])], s["years"]))
        else:
            none.append(lake["name"])
    return rows, clear, none


def _sources(pair: list[str]) -> str:
    return ", ".join(f'<a href="{q(u)}">{escape(n)}</a>' for n, u in zip(pair[::2], pair[1::2]))


def _credit(p: dict) -> str:
    year = f', {p["taken"]}' if p.get("taken") else ""
    return (f'<a href="{q(p["source"])}">Photo: {escape(p["credit"])}{year}</a>, <a href="{q(p["licence"])}">{LICENCES[p["licence"]]}</a>, '
            "cropped and toned")


def _today(h: dict) -> str:
    """The shore's line for today: every day the forecast covers, each hidden until the script finds the reader's own."""
    if h["official"]:   # a notice in force comes before any level, as on the place's own page
        return f'<p class="rg-notice">{escape(h["official"])}</p>'
    out = []
    for d in h["days"]:
        key, words = LEVELS.get(d["level"], ("unknown", "No forecast today"))
        out.append(f'<p class="rg-day rg-{key}" data-day="{d["date"]}" hidden><i></i>{words}<span class="rg-sr"> today</span></p>')
    return "".join(out)


def _range(shores: list[dict]) -> str:
    """One line for a folded lake: the lowest and highest level among its shores, for every day that all of them have."""
    order = list(LEVELS)
    by = [{d["date"]: d["level"] for d in h["days"]} for h in shores]
    out = []
    for when in sorted(set.intersection(*map(set, by))) if not any(h["official"] for h in shores) else []:
        got = sorted({order.index(b[when]) for b in by if b[when] in order and b[when] != "no overflows"})
        if any(b[when] not in order for b in by) or not got:
            key, words = ("clear", "No overflow found") if all(b[when] == "no overflows" for b in by) else ("unknown", "No forecast today")
        else:
            key, words = LEVELS[order[got[-1]]]
            words = words if len(got) == 1 else f"{order[got[0]].capitalize()} to {words.lower()}"
        out.append(f'<span class="rg-day rg-{key}" data-day="{when}" hidden><i></i>{words}<span class="rg-sr"> today</span></span>')
    return "".join(out)


def _shore(h: dict, lake: dict) -> str:
    r = h["rating"]
    rated = f'<p class="rg-rated">Official bathing water, rated {escape(r["class"])} in {r["year"]}.</p>' if r.get("class") else ""
    return (f'<li><div class="rg-row"><h4><a href="{"water" if h.get("page") == "water" else "spot"}/{q(h["id"])}/">{escape(h["name"])}</a></h4>{_today(h)}</div>'
            f'<p>{escape(h["say"])}</p>{rated}'
            f'<details><summary>Getting there and toilets</summary><dl><div><dt>Getting there</dt><dd>{escape(h["there"])}</dd></div>'
            f'<div><dt>Toilets</dt><dd>{escape(h["loos"])}</dd></div></dl><p class="rg-src">{_sources(h["source"])}</p></details></li>')


def _picture(slug: str, p: dict, w: int, h: int, sizes: str) -> str:
    focus = f' style="object-position:{p["focus"]}% 50%"' if "focus" in p else ""   # what a narrow crop must keep
    base = f'{FOLDER}/{slug}/{p["file"].rsplit(".", 1)[0]}'
    return (f'<img src="{base}.webp" srcset="{base}-sm.webp 720w, {base}.webp {w}w" sizes="{sizes}" width="{w}" height="{h}" '
            f'alt="{q(p["caption"])}" loading="lazy" decoding="async"{focus}>')


def _lake(g: dict, lake: dict, labels: dict[str, str], size: tuple[int, int]) -> str:
    tags = "".join(f'<li data-is="{k}">{escape(labels[k])}</li>' for k in labels if k in lake["has"])
    more = f' <span class="rg-src">{_sources(lake["boats_source"])}</span>' if lake.get("boats_source") else ""
    n = len(lake["shore"])
    ways = f"{number(n).capitalize()} ways in" if n > 1 else lake.get("about", "Where to get in")   # `about`: a shore with no page that describes the way in
    boats = f'<p class="rg-boats"><b>Boats</b> {escape(lake["boats"])}{more}</p>' if lake.get("boats") else ""
    poor = f'<p class="rg-notice">{escape(lake["poor"])}</p>' if lake["poor"] else ""
    return (f'<article class="rg-lake" id="{lake["id"]}" data-has="{" ".join(lake["has"])}">'
            f'<div class="rg-photo">{_picture(g["slug"], lake["photo"], *size, "(min-width:960px) 56vw, 100vw")}'
            f'<div class="rg-over"><h3>{escape(lake["name"])}</h3><p>{escape(lake["line"])}</p></div></div>'
            f'<div class="rg-panel"><ul class="rg-tags">{tags}</ul>{poor}<details class="rg-more" open><summary><span>{ways}</span>{_range(lake["shore"])}</summary>{boats}'
            f'<ul class="rg-shores">{"".join(_shore(h, lake) for h in lake["shore"])}</ul></details></div>'
            f'<p class="rg-by">{escape(lake["photo"]["caption"])}. {_credit(lake["photo"])}</p></article>')


def _map(g: dict, path: str) -> str:
    m = g["map"]
    w, h = m["w"], m["h"]
    on = {lake["id"]: lake.get("short") or lake["name"] for lake in g["lake"]}
    shapes = "".join(f'<path class="rg-no" d="{m["lakes"][n["key"]]}"/>' for n in g["no"])
    shapes += "".join(f'<a href="{path}#{i}" data-lake="{i}" tabindex="-1"><path d="{m["lakes"][i]}"/></a>' for i in on)

    def tag(at: list, inner: str) -> str:
        side = f'right:{100 - 100 * at[0] / w:.2f}%' if at[2:] == ["l"] else f'left:{100 * at[0] / w:.2f}%'
        return inner.replace("@", f'style="{side};top:{100 * at[1] / h:.2f}%"')
    names = "".join(tag(g["labels"][i], f'<a class="rg-name" @ href="{path}#{i}" data-lake="{i}">{escape(n)}</a>')
                    for i, n in on.items())
    names += "".join(tag(n["label"], f'<span class="rg-name rg-off" @>{escape(n["name"])}</span>') for n in g["no"])
    names += "".join(tag([*t["at"], "r"], f'<span class="rg-town" @>{escape(t["name"])}</span>') for t in g["town"])
    return (f'<div class="rg-map"><img src="{FOLDER}/{g["slug"]}/map.webp" width="1200" height="{round(1200 * h / w)}" alt="Relief map of the region" decoding="async">'
            f'<svg viewBox="0 0 {w} {h}" aria-hidden="true">{shapes}</svg>{names}</div>')


def _rules_link(g: dict, path: str) -> str:
    return f'<a class="rg-first" href="{path}#rules">{escape(g["rules_title"])}</a>' if g.get("rule") else ""


def _rules(g: dict) -> str:
    """What the law or an owner says about being in the water here, for a region where that needs more than a line."""
    if not g.get("rule"):
        return ""
    cards = "".join(f'<div class="rg-glass"><h3>{escape(r["title"])}</h3><p>{escape(r["say"])}</p><p class="rg-src">{_sources(r["source"])}</p></div>' for r in g["rule"])
    return f'<section class="rg-when" id="rules"><div class="rg-wrap"><h2>{escape(g["rules_title"])}</h2><div class="rg-two">{cards}</div></div></section>'


def _months(g: dict) -> str:
    if "months" not in g:   # no measured water temperature for the region
        return ""
    m = g["months"]
    rows, clear, none = spill_days(g)
    def y(c: float) -> float:
        return round(100 * c / TOP_C, 1)
    bars = "".join(f'<button type="button" data-m="{i}" aria-pressed="false" aria-label="{MONTHS[i]}: water usually {round(m["lo"][i])} to {round(m["hi"][i])} °C">'
                   f'<b>{round(m["mid"][i])}°</b><span class="rg-col"><i style="bottom:{y(m["lo"][i])}%;height:{y(m["hi"][i] - m["lo"][i])}%"></i>'
                   f'<em style="bottom:{y(m["mid"][i])}%"></em></span><small>{MONTHS[i][:3]}</small></button>' for i in range(12))
    table = "".join(f'<li data-p="{",".join(map(str, p))}"><span>{escape(n)}</span><i><u style="width:{p[6]}%"></u></i><b>{p[6]}%</b></li>' for n, p, _ in rows)
    years = sorted({y for _, _, ys in rows for y in ys})
    said = (f'No monitored overflow found upstream: {listed(clear)}. ' if clear else "") + (f'No full record: {listed(none)}.' if none else "")
    data = escape(json.dumps({k: m[k] for k in ("mid", "lo", "hi", "rain", "light")}), quote=True)
    return f"""<section class="rg-when" id="when" data-months="{data}"><div class="rg-wrap"><h2>When to go</h2>
<p class="rg-say">Pick a month. {escape(m["say"])}</p>
<div class="rg-year" role="group" aria-label="Month"><span class="rg-cold" style="bottom:calc(26px + (100% - 58px) * {COLD_C / TOP_C:.4f})">{COLD_C} °C</span>{bars}</div>
<div class="rg-two"><div class="rg-glass"><h3 data-o="month">July</h3>
<dl><div><dt>Water</dt><dd><b data-o="mid">{round(m["mid"][6])} °C</b> <span data-o="range">{round(m["lo"][6])} to {round(m["hi"][6])} °C on most days</span></dd></div>
<div><dt>Daylight</dt><dd><b data-o="light">{round(m["light"][6])} hours</b> <span>sunrise to sunset</span></dd></div>
<div><dt>Rain</dt><dd><b data-o="rain">{m["rain"][6]} mm</b> <span>{escape(m["rain_at"])}, in an average year</span></dd></div></dl>
<p class="rg-warn">{escape(COLD_LINE)} <a href="{COLD_URL}">RNLI</a></p></div>
<div class="rg-glass"><h3>Days with a sewage spill upstream</h3><ul class="rg-spill">{table}</ul>
<p class="rg-src">Share of days in <span data-o="month2">July</span>, {years[0]} to {years[-1]}, when a monitored storm overflow upstream recorded a spill. This is not a test of the water. A {g["word"][0]} fed by a large area has more overflows above it, and some are far away. {escape(said)}</p></div></div>
</div></section>""" if rows else ""


def _html(g: dict, mark: str, root: str, body: str) -> str:
    path = f'{FOLDER}/{g["slug"]}/'
    url, title, desc = f"{root}{path}", f'Where to swim in {g["title"].replace("The ", "the ", 1)} · SwimSignal', g["description"]
    share = f"{root}{path}share.jpg"
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<base href="../../"><title>{escape(title)}</title><meta name="description" content="{q(desc)}">
<link rel="canonical" href="{q(url)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="SwimSignal"><meta property="og:title" content="{q(title)}">
<meta property="og:description" content="{q(desc)}"><meta property="og:url" content="{q(url)}"><meta property="og:image" content="{q(share)}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#071f28"><link rel="icon" href="icons/icon.svg" type="image/svg+xml">
<link rel="stylesheet" href="page.css"><link rel="preload" href="fonts/Figtree-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{path}Newsreader.woff2" as="font" type="font/woff2" crossorigin>
{STYLE.replace("@PATH@", path)}</head>
<body class="wide rg-body"><header class="top"><a class="brand" href="./">{mark}SwimSignal</a></header>
<main class="rg" id="main">
{body}
</main>
<footer class="site-foot"><div class="rule"><p>Not a water test: check the official page and the signs at the water before you swim.</p>
<p><a href="about.html">About SwimSignal</a> · <a href="terms.html#data">Data credits</a> · <a href="privacy.html">Privacy</a></p></div></footer>
{SCRIPT}</body></html>
"""


def page(g: dict, mark: str, root: str, sizes: dict[str, tuple[int, int]]) -> str:
    """guide/<slug>/index.html, from a filled guide. In-page links carry the page's own path: <base> points them at the
    site's root otherwise."""
    path = f'{FOLDER}/{g["slug"]}/'
    n = len(g["lake"])
    labels = {c["key"]: c["label"] for c in g["choice"] if any(c["key"] in lake["has"] for lake in g["lake"])}
    chips = "".join(f'<button type="button" class="rg-chip" data-c="{c["key"]}" aria-pressed="false" data-say="{q(c["say"])}">{escape(c["label"])}</button>'
                    for c in g["choice"] if c["key"] in labels)
    hero = next((lake for lake in g["lake"] if lake["id"] == g["hero"]), g["lake"][0])["photo"]
    base = f'{path}{hero["file"].rsplit(".", 1)[0]}'
    big = f", {base}-xl.webp {sizes[hero['file'][:-5] + '-xl'][0]}w" if hero["file"][:-5] + "-xl" in sizes else ""
    w, h = sizes[hero["file"][:-5]]
    lakes = "".join(_lake(g, lake, labels, sizes[lake["photo"]["file"][:-5]]) for lake in g["lake"])
    one, many = g["word"]
    key = ('<p class="rg-key" hidden>The level by each name is today’s risk of sewage pollution, from our forecast. It misses most spills, '
           'and it does not cover cold, depth or algae.</p>') if any(h["days"] for lake in g["lake"] for h in lake["shore"]) else ""
    care = "".join(f"<li>{escape(c)}</li>" for c in g["care"])
    at = f' style="object-position:{g["hero_focus"]}% 60%"' if "hero_focus" in g else ""   # what a phone's crop must keep
    body = f"""<div class="rg-hero"><img src="{base}.webp" srcset="{base}-sm.webp 720w, {base}.webp {w}w{big}" sizes="(max-aspect-ratio:4/3) 134vh, 100vw" width="{w}" height="{h}" alt="{q(hero["caption"])}" fetchpriority="high"{at}>
<div class="rg-title rg-wrap"><h1>{escape(g["title"])}</h1><p>{escape(g["lead"].replace("{n}", number(n).capitalize()))}</p><a class="rg-go" href="{path}#choose">Choose a {one}</a>{_rules_link(g, path)}</div></div>
<div class="rg-split rg-wrap" id="choose"><section class="rg-pick" aria-label="Choose a {one}"><h2>What matters to you?</h2>
<div class="rg-chips" hidden>{chips}</div><p class="rg-count" aria-live="polite" data-one="{q(one)}" data-many="{q(many)}">All {number(n)} {many}. Tap a name to read about it.</p>
{_map(g, path)}</section>
<div class="rg-lakes">{key}{lakes}
<p class="rg-none" hidden>No {one} fits all of those. Take one away.</p></div></div>
{_rules(g)}{_months(g)}
<section class="rg-last rg-wrap"><div><h2>{escape(g["off"][0])}</h2><p>{escape(g["off"][1])}</p>
<p>{escape(g["unsure"])}</p>{f'<p class="rg-src">{_sources(g["off_source"])}</p>' if g.get("off_source") else ""}</div>
<div><h2>Before you get in</h2><ul>{care}</ul></div></section>
<p class="rg-end rg-wrap">{escape(g.get("rules_lead", "Swimming and boat rules are from"))} {_sources(g["rules"])}. We read the pages named here {read_on(g)}. Check there before you travel. Maps contain OS data © Crown copyright and database right 2026. {escape(g["data"])} Opening photo: {_credit(hero)}.</p>
<a class="rg-back" href="{path}#choose" hidden>{one.capitalize()} map</a>"""
    return _html(g, mark, root, body)


def write(site: Path, spots: list[dict], levels: dict[str, dict], mark: str, root: str, wrap=lambda html: html, source: Path = SOURCE,
          waters: dict[str, dict] | None = None) -> list[dict]:
    """Every guide's page with its pictures and font. Returns the guides written, as filled."""
    from PIL import Image
    by, made = {s["id"]: s for s in spots}, []
    for slug in slugs(source):
        g = fill(read(slug, source), by, levels, waters)
        if len(g["lake"]) < 3:   # fewer is not a guide
            continue
        out = site / FOLDER / slug
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        sizes = {}
        for f in sorted((source / slug).iterdir()):
            if f.suffix == ".json":
                continue
            shutil.copyfile(f, out / f.name)
            if f.suffix == ".webp":
                with Image.open(f) as im:
                    sizes[f.stem] = im.size
        (out / "index.html").write_text(wrap(page(g, mark, root, sizes)))
        made.append(g)
    return made


STYLE = """<style>
  /* The launch pictures' look: real photographs of the named lake, white serif headings, dark glass. Orange marks what the
     reader chose and nothing else, so no colour says that one lake is better. */
  @font-face { font-family:"Newsreader"; src:url("@PATH@Newsreader.woff2") format("woff2"); font-weight:450; font-display:swap; }
  .rg-body { --bg:#071f28; --ink:#fff; --line:rgba(255, 255, 255, .16); --rg-soft:#b9ccd0; --rg-pick:#ffa869; background:#071f28; color:#fff; }
  .rg-body .top { --bar:#071f28; --bar-ink:#c9d8db; --bar-hover:rgba(255, 255, 255, .1); }
  .rg-body .phone-nav { --bg:#0b2a34; --float:#0b2a34; --bar:#0b2a34; --card:#0b2a34; background:#0b2a34; --muted:#c9d8db; --bar-ink:#c9d8db; --brand:#ffa869; }
  .rg-body .site-foot { --muted:#b9ccd0; --link:#fff; color:#b9ccd0; } .rg-body .site-foot a { color:#fff; }
  .rg { overflow-x:clip; font-size:var(--fs-body); line-height:1.5; } .rg [hidden] { display:none !important; }
  .rg-sr { position:absolute; width:1px; height:1px; overflow:hidden; clip-path:inset(50%); white-space:nowrap; }
  .rg-wrap { max-width:1304px; margin:0 auto; padding-left:16px; padding-right:16px; }
  .rg h1, .rg h2, .rg h3 { font-family:"Newsreader", Georgia, serif; font-weight:450; letter-spacing:-.022em; margin:0; text-wrap:balance; }
  .rg h2 { font-size:clamp(2.125rem, 4vw, 3rem); line-height:1.04; } .rg p { margin:0; } .rg a { color:inherit; text-underline-offset:3px; text-decoration-color:rgba(255, 255, 255, .4); }
  .rg a:hover { text-decoration-color:currentColor; } .rg :focus-visible { outline:3px solid var(--rg-pick); outline-offset:3px; border-radius:6px; }
  .rg-hero { position:relative; display:grid; align-items:end; min-height:min(84svh, 860px); isolation:isolate; }
  .rg-hero > img { position:absolute; inset:0; z-index:-2; width:100%; height:100%; object-fit:cover; object-position:62% 60%; }
  .rg-hero::after { content:""; position:absolute; inset:0; z-index:-1; background:linear-gradient(180deg, rgba(7, 31, 40, .30), rgba(7, 31, 40, 0) 30%, rgba(7, 31, 40, .55) 66%, #071f28 100%); }
  .rg-title { width:100%; padding-top:120px; padding-bottom:44px; } .rg h1 { font-size:clamp(3.625rem, 10.5vw, 9.25rem); line-height:.9; letter-spacing:-.035em; }
  .rg-title p { max-width:27em; text-wrap:balance; margin:18px 0 22px; font-size:clamp(1.125rem, 1.6vw, 1.3125rem); line-height:1.4; }
  .rg a.rg-go { margin-right:22px; display:inline-flex; align-items:center; min-height:50px; padding:0 26px; border-radius:25px; background:#fff; color:#071f28; font-weight:700; text-decoration:none; } .rg a.rg-go:hover { background:var(--rg-pick); }
  .rg a.rg-first { display:inline-flex; align-items:center; min-height:50px; font-weight:600; } #rules h2 { margin-bottom:28px; } #rules .rg-src { margin-top:10px; }
  .rg-split { display:grid; gap:40px; padding-top:28px; scroll-margin-top:0; } .rg-pick, .rg-lakes { min-width:0; }
  .rg-chips { display:flex; flex-wrap:wrap; gap:8px; margin:18px 0 0; }
  .rg-chip { min-height:44px; padding:8px 16px; border:1.5px solid rgba(255, 255, 255, .3); border-radius:22px; background:rgba(24, 66, 78, .5); color:#fff; font:600 var(--fs-note)/1.2 var(--font-text); cursor:pointer; text-align:left; }
  .rg-chip:hover { border-color:#fff; } .rg-chip[aria-pressed=true] { background:var(--rg-pick); border-color:var(--rg-pick); color:#071f28; }
  .rg .rg-count { margin:14px 0 12px; min-height:3em; color:var(--rg-soft); font-size:var(--fs-note); } .rg-count b { color:#fff; }
  .rg-map { position:relative; border-radius:24px; overflow:hidden; box-shadow:inset 0 0 0 1px rgba(255, 255, 255, .16); }
  .rg-map img { display:block; width:100%; height:auto; } .rg-map svg { position:absolute; inset:0; width:100%; height:100%; }
  .rg-map path { fill:#9be3ea; stroke:#d9fbff; stroke-width:.8; transition:fill .2s, opacity .2s; filter:drop-shadow(0 0 5px rgba(120, 225, 235, .65)); } .rg-map .rg-no { fill:#7d8f93; stroke:none; opacity:.55; filter:none; }
  .rg-map a:hover path, .rg-map .rg-here path { fill:#fff; } .rg-picked .rg-map a:not(.rg-out) path { fill:var(--rg-pick); stroke:#ffe0c7; filter:drop-shadow(0 0 5px rgba(255, 168, 105, .7)); }
  .rg-map .rg-out path { opacity:.3; filter:none; } .rg-map a.rg-name.rg-out { opacity:.42; }
  .rg-name, .rg-town { position:absolute; transform:translateY(-50%); white-space:nowrap; font-size:0.8125rem; line-height:1; font-weight:600; text-shadow:0 0 4px #071f28, 0 0 4px #071f28, 0 1px 8px #071f28; }
  .rg a.rg-name { padding:8px 4px; margin:0 -4px; color:#fff; text-decoration:none; } .rg a.rg-name:hover, .rg a.rg-name.rg-here { text-decoration:underline; text-decoration-color:currentColor; }
  .rg-off { font-weight:500; color:#a9b9bc; font-size:0.75rem; } .rg-town { padding-left:9px; font-weight:500; font-size:0.75rem; color:#dbe7e9; } .rg-town::before { content:""; position:absolute; left:-2px; top:50%; width:5px; height:5px; margin-top:-2.5px; border-radius:1px; background:#fff; }
  .rg-key { padding:0 0 20px; color:var(--rg-soft); font-size:var(--fs-note); max-width:44em; }
  .rg-lake { margin:0 0 56px; scroll-margin-top:16px; } .rg-photo { position:relative; border-radius:28px 28px 0 0; overflow:hidden; }
  .rg-photo img { display:block; width:100%; height:auto; aspect-ratio:1 / 1; object-fit:cover; background:#0b434b; }
  .rg-photo::after { content:""; position:absolute; inset:0; background:linear-gradient(180deg, rgba(7, 31, 40, 0) 36%, rgba(7, 31, 40, .82) 94%); }
  .rg-over { position:absolute; z-index:1; left:20px; right:20px; bottom:20px; } .rg-over h3 { font-size:clamp(2.625rem, 5vw, 4.25rem); line-height:.95; } .rg-over p { margin:10px 0 0; max-width:34em; line-height:1.42; }
  .rg-panel { padding:18px 20px 6px; border-radius:0 0 28px 28px; background:linear-gradient(160deg, #18424e, #0e303b); }
  .rg-tags { list-style:none; margin:0 0 14px; padding:0; display:flex; flex-wrap:wrap; gap:6px; } .rg-tags:empty { display:none; } .rg-tags li { margin:0; padding:6px 11px; border-radius:14px; background:rgba(255, 255, 255, .1); font-size:var(--fs-meta); line-height:1.2; font-weight:600; } .rg-tags li.rg-on { background:var(--rg-pick); color:#071f28; }
  .rg .rg-more > summary { justify-content:space-between; gap:8px 14px; min-height:48px; border-top:1px solid var(--line); font-size:var(--fs-body); } .rg-more > summary::after, .rg-more > summary > span { flex:none; } .rg-more > summary .rg-day { margin-left:auto; font-size:var(--fs-note); } .rg-more[open] > summary .rg-day { display:none; }
  .rg-boats { font-size:var(--fs-note); color:#dbe7e9; } .rg-boats b { margin-right:6px; color:#fff; } .rg .rg-src { color:var(--rg-soft); font-size:var(--fs-meta); line-height:1.45; }
  .rg-shores { list-style:none; margin:14px 0 0; padding:0; } .rg-shores > li { margin:0; padding:14px 0 4px; border-top:1px solid var(--line); } .rg-shores p { font-size:var(--fs-note); color:#dbe7e9; } .rg-shores .rg-rated { margin-top:4px; color:#fff; }
  .rg-row { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:4px 14px; margin:0 0 4px; } .rg h4 { margin:0; font:700 1.1875rem/1.3 var(--font-text); color:#fff; letter-spacing:-.01em; } .rg h4 a { display:inline-block; padding:4px 0; }
  .rg .rg-day { display:inline-flex; align-items:center; gap:8px; font-weight:700; color:var(--c); } .rg-day i { width:10px; height:10px; border-radius:50%; background:currentColor; }
  .rg-low { --c:#74d8a4; } .rg-moderate { --c:#ffd25e; } .rg-high { --c:#ff9a63; } .rg-veryhigh { --c:#ff8b82; } .rg-clear { --c:#9be3ea; } .rg-unknown { --c:#c9d8db; }
  .rg .rg-notice a { text-decoration-color:currentColor; }
  .rg p.rg-notice { margin:0 0 14px; padding:12px 14px; border-radius:14px; background:#fff4dc; color:#0c2a30; font-size:var(--fs-note); } .rg-row .rg-notice { flex-basis:100%; }
  .rg summary { display:flex; align-items:center; min-height:44px; font-size:var(--fs-note); font-weight:600; cursor:pointer; list-style:none; } .rg summary::-webkit-details-marker { display:none; }
  .rg summary::after { content:""; width:7px; height:7px; margin:0 0 4px 10px; border:solid currentColor; border-width:0 2px 2px 0; transform:rotate(45deg); } .rg details[open] > summary::after { transform:rotate(-135deg); margin-bottom:-4px; }
  .rg dl { margin:0; } .rg-lake dl div { padding:8px 0; border-top:1px solid var(--line); font-size:var(--fs-note); } .rg dt { color:var(--rg-soft); } .rg dd { margin:0; } .rg details .rg-src { padding:8px 0 12px; }
  .rg .rg-by { margin:10px 4px 0; color:var(--rg-soft); font-size:var(--fs-meta); }
  .rg-when { padding:72px 0; background:linear-gradient(180deg, #071f28, #0c3b47 45%, #071f28); } .rg-say { margin:12px 0 0 !important; max-width:38em; color:#dbe7e9; }
  .rg-year { position:relative; display:grid; grid-template-columns:repeat(12, minmax(0, 1fr)); height:270px; margin:28px 0 24px; }
  .rg-year button { position:relative; display:grid; grid-template-rows:24px 1fr 26px; justify-items:center; padding:8px 0 0; border:0; border-radius:14px; background:none; color:#dbe7e9; font:600 var(--fs-note)/1 var(--font-text); cursor:pointer; } .rg-year button:hover { background:rgba(255, 255, 255, .07); }
  .rg-year button[aria-pressed=true] { background:rgba(255, 255, 255, .13); color:#fff; } .rg-year small { align-self:center; font-size:0.75rem; }
  .rg-col { position:relative; width:min(20px, 60%); } .rg-col i { position:absolute; left:0; right:0; border-radius:8px; background:rgba(155, 227, 234, .45); } .rg-col em { position:absolute; left:-2px; right:-2px; height:4px; margin-bottom:-2px; border-radius:2px; background:#fff; } .rg-year button[aria-pressed=true] i { background:var(--rg-pick); }
  .rg-cold { position:absolute; left:0; right:0; border-top:1.5px dashed rgba(255, 255, 255, .38); padding:4px 4px 0 0; text-align:left; font-size:0.75rem; color:#dbe7e9; pointer-events:none; }
  .rg-two { display:grid; gap:20px; } .rg-glass { padding:22px 20px; border-radius:28px; background:linear-gradient(160deg, rgba(34, 86, 100, .55), rgba(9, 38, 48, .62)); border:1.5px solid rgba(255, 255, 255, .2); box-shadow:0 18px 50px rgba(3, 18, 25, .35), inset 0 1px 0 rgba(255, 255, 255, .14); }
  .rg-glass h3 { font-size:2rem; line-height:1.05; margin:0 0 12px; } .rg-glass dl div { display:grid; grid-template-columns:86px 1fr; align-items:baseline; padding:12px 0; border-top:1px solid var(--line); } .rg-glass dd b { font-size:1.625rem; letter-spacing:-.02em; margin-right:6px; } .rg-glass dd span { color:#dbe7e9; font-size:var(--fs-note); }
  .rg p.rg-warn { padding:14px 0 0; border-top:1px solid var(--line); font-size:var(--fs-note); color:#dbe7e9; }
  .rg-spill { list-style:none; margin:0 0 14px; padding:0; } .rg-spill li { display:grid; grid-template-columns:118px 1fr 44px; align-items:center; gap:10px; margin:0; min-height:40px; border-top:1px solid var(--line); font-size:var(--fs-note); font-weight:600; } .rg-spill i { height:12px; border-radius:6px; background:rgba(255, 255, 255, .13); overflow:hidden; } .rg-spill u { display:block; height:100%; border-radius:6px; background:#dbe7e9; transition:width .3s; } .rg-spill b { text-align:right; font-variant-numeric:tabular-nums; }
  .rg-last { display:grid; gap:44px; padding-top:20px; } .rg-last p, .rg-last ul { margin:14px 0 0; max-width:34em; color:#dbe7e9; } .rg-last ul { padding-left:20px; } .rg-last li { margin:0 0 8px; }
  .rg .rg-end { margin:52px auto 0; padding-bottom:36px; color:var(--rg-soft); font-size:var(--fs-meta); line-height:1.55; } .rg-none { padding:28px 0 60px; font-size:1.25rem; }
  .rg a.rg-back { position:fixed; z-index:30; right:16px; bottom:calc(76px + env(safe-area-inset-bottom)); display:grid; place-items:center; min-width:72px; min-height:46px; padding:0 20px; border-radius:23px; background:#fff; color:#071f28; font-weight:700; text-decoration:none; box-shadow:0 6px 24px rgba(0, 0, 0, .4); }
  @media (min-width:640px) { .rg .rg-more > summary { display:none; } .rg-wrap { padding-left:24px; padding-right:24px; } .rg-photo img { aspect-ratio:16 / 10; } .rg-over { left:28px; right:28px; bottom:26px; } .rg-panel { padding:20px 28px 10px; } .rg-year { height:300px; } .rg-glass { padding:28px; } .rg-lake dl div { display:grid; grid-template-columns:120px 1fr; gap:12px; } .rg-spill li { grid-template-columns:150px 1fr 48px; } }
  @media (min-width:960px) { .rg-wrap { padding-left:32px; padding-right:32px; } .rg-split { grid-template-columns:minmax(0, 5fr) minmax(0, 7fr); gap:56px; padding-top:40px; } .rg-pick { position:sticky; top:0; align-self:start; padding:20px 0; } .rg-pick .rg-map { width:min(100%, calc((100vh - 350px) * .845)); min-width:320px; } .rg-key { padding-top:28px; } .rg-lakes { padding-bottom:20px; } .rg-lake { scroll-margin-top:24px; } .rg-two, .rg-last { grid-template-columns:1fr 1fr; gap:28px; } .rg a.rg-back { display:none; } }
  @media (prefers-reduced-motion:no-preference) { html { scroll-behavior:smooth; } }
  @media print { .rg-hero, .rg-map, .rg-back { display:none; } }
</style>
"""

SCRIPT = """<script>(() => {
  const main = document.getElementById('main'), all = s => [...main.querySelectorAll(s)], one = s => main.querySelector(s);
  // The day in Britain. A day that the page does not hold shows no level.
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/London', year: 'numeric', month: '2-digit', day: '2-digit' }).format(Date.now());
  const got = all('.rg-day[data-day="' + today + '"]');
  got.forEach(p => { p.hidden = false; });
  if (got.length) one('.rg-key').hidden = false;

  // On a phone each lake's ways in start folded. Without this script they lie open.
  if (matchMedia('(max-width:639px)').matches) all('.rg-more').forEach(d => { d.open = false; });

  // What matters: each choice takes away the lakes without it. The address keeps the choices, so a link can be sent on.
  const chips = all('.rg-chip'), lakes = all('.rg-lake'), count = one('.rg-count'), first = count.textContent;
  const words = ['No', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten', 'Eleven', 'Twelve'];
  const choose = () => {
    const want = chips.filter(c => c.getAttribute('aria-pressed') === 'true'), keys = want.map(c => c.dataset.c);
    let n = 0;
    lakes.forEach(l => {
      const has = l.dataset.has.split(' '), fits = keys.every(k => has.includes(k));
      l.hidden = !fits; n += fits;
      all('[data-lake="' + l.id + '"]').forEach(a => a.classList.toggle('rg-out', !fits));
      l.querySelectorAll('.rg-tags li').forEach(t => t.classList.toggle('rg-on', keys.includes(t.dataset.is)));
    });
    main.classList.toggle('rg-picked', keys.length > 0);
    one('.rg-none').hidden = n > 0;
    count.textContent = keys.length ? '' : first;
    if (keys.length) {
      const b = document.createElement('b');
      b.textContent = (words[n] || n) + ' ' + (n === 1 ? count.dataset.one + ' fits. ' : count.dataset.many + ' fit. ');
      count.append(b, want[want.length - 1].dataset.say);
    }
    history.replaceState(null, '', location.pathname + (keys.length ? '?with=' + keys.join('+') : '') + location.hash);
  };
  const asked = (new URLSearchParams(location.search).get('with') || '').split(/[ +]/);
  chips.forEach(c => {
    c.setAttribute('aria-pressed', asked.includes(c.dataset.c));
    c.addEventListener('click', () => { c.setAttribute('aria-pressed', c.getAttribute('aria-pressed') !== 'true'); choose(); });
  });
  if (chips.length) one('.rg-chips').hidden = false;
  if (chips.some(c => c.getAttribute('aria-pressed') === 'true')) choose();
  // A name on the map that does not fit is still a link: it clears the choices, so that the lake is there to go to.
  all('[data-lake]').forEach(a => a.addEventListener('click', () => {
    const lake = document.getElementById(a.dataset.lake);
    lake.querySelector('.rg-more').open = true;
    if (!lake.hidden) return;
    chips.forEach(c => c.setAttribute('aria-pressed', 'false')); choose();
  }));

  // The lake being read is lit on the map, and on a phone a button goes back to the map.
  if ('IntersectionObserver' in window) {
    const here = new IntersectionObserver(es => es.forEach(e => {
      all('[data-lake="' + e.target.id + '"]').forEach(a => a.classList.toggle('rg-here', e.isIntersecting));
    }), { rootMargin: '-45% 0px -50% 0px' });
    lakes.forEach(l => here.observe(l));
    new IntersectionObserver(es => es.forEach(e => { one('.rg-back').hidden = !e.isIntersecting; }), { rootMargin: '0px 0px -70% 0px' }).observe(one('.rg-lakes'));
  }

  // When to go.
  const when = one('#when');
  if (when) {
    const d = JSON.parse(when.dataset.months), names = 'January February March April May June July August September October November December'.split(' ');
    const put = (k, v) => { when.querySelector('[data-o="' + k + '"]').textContent = v; };
    const show = m => {
      when.querySelectorAll('[data-m]').forEach(b => b.setAttribute('aria-pressed', +b.dataset.m === m));
      put('month', names[m]); put('month2', names[m]); put('mid', Math.round(d.mid[m]) + ' \\u00b0C'); put('range', Math.round(d.lo[m]) + ' to ' + Math.round(d.hi[m]) + ' \\u00b0C on most days');
      put('light', Math.round(d.light[m]) + ' hours'); put('rain', d.rain[m] + ' mm');
      when.querySelectorAll('.rg-spill li').forEach(l => { const p = l.dataset.p.split(',')[m]; l.querySelector('u').style.width = p + '%'; l.querySelector('b').textContent = p + '%'; });
    };
    when.querySelectorAll('[data-m]').forEach(b => b.addEventListener('click', () => show(+b.dataset.m)));
    show(+today.slice(5, 7) - 1);
  }
})();</script>
"""
