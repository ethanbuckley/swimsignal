"""Three guides made from records the site already publishes, written with Discover: official river and lake bathing
waters, tidal pools and marine lakes, and venues that take bookings. Each says only what the place's own page says.
None ranks places or says that a swim is safe, and none writes a forecast level, so a copy kept for days stays true.
"""

from __future__ import annotations

import json
import shutil
from datetime import date
from html import escape
from pathlib import Path

from dipcast import region_guide, swim_places, venue_pages
from dipcast.local_advice import LOCAL_ADVICE

SLUGS = ("official-waters", "sea-pools", "book-a-swim")
SAID = ("places, with their water ratings", "pools and marine lakes", "venues, by country")

CSS = """<style>
  @font-face { font-family:"Newsreader"; src:url("discover/Newsreader.woff2") format("woff2"); font-weight:450; font-display:swap; }
  main.doc.gc { max-width:1040px; }
  main.doc.gc h1, main.doc.gc h2, main.doc.gc h3 { font-family:"Newsreader", Georgia, serif; font-weight:450; letter-spacing:-.015em; }
  main.doc .gc-list { list-style:none; padding:0; margin:12px 0 0; display:grid; grid-template-columns:repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap:16px; }
  main.doc .gc-list li { margin:0; display:flex; flex-direction:column; background:var(--card); border-radius:var(--radius); overflow:hidden; }
  .gc-jump { display:flex; flex-wrap:wrap; gap:8px; margin:12px 0 0; }
  main.doc .gc-jump a { display:inline-flex; align-items:center; gap:6px; min-height:44px; padding:0 14px; background:var(--card); border:1px solid var(--line); border-radius:var(--radius); font-size:var(--fs-note); font-weight:600; text-decoration:none; }
  .gc-jump span { color:var(--muted); font-weight:400; }
  .gc h2[id] { scroll-margin-top:12px; }
  @media (max-width:619px) {
    main.doc .gc-list { gap:10px; }
    main.doc .gc-list li { display:grid; grid-template-columns:96px minmax(0, 1fr); align-items:start; }
    main.doc .gc-list li > a { grid-column:1; } .gc-list li > a img { width:96px; height:96px; aspect-ratio:1; margin:12px 0 0 12px; width:84px; height:84px; border-radius:8px; }
    main.doc .gc-list li > div { grid-column:2; } main.doc .gc-list li > div:only-child { grid-column:1 / -1; } }
  .gc-list img { display:block; width:100%; height:auto; aspect-ratio:3/2; object-fit:cover; }
  .gc-list div { padding:12px 14px 14px; }
  main.doc .gc-list h3 { margin:0; font-size:var(--fs-head); line-height:1.15; }
  .gc-list p { margin:6px 0 0; font-size:var(--fs-note); line-height:1.4; }
  .gc-list .gc-where, .gc-list .gc-by, .gc-list .gc-src { color:var(--muted); font-size:var(--fs-meta); }
  .gc-list .gc-warn { color:#855817; font-weight:600; }
  .gc-list dl { margin:8px 0 0; font-size:var(--fs-note); line-height:1.4; }
  .gc-list dl div { display:grid; grid-template-columns:6.5em 1fr; gap:8px; padding:0; }
  .gc-list dt { color:var(--muted); } .gc-list dd { margin:0; }
</style>"""


def _q(s) -> str:
    return escape(str(s), quote=True)


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def _licence(p: dict) -> tuple[str, str]:
    """A picture's licence address and name. A guide's photo holds the address in `licence`, a place's the name."""
    said = p.get("licence") or ""
    url = p.get("licence_url") or (said if said.startswith("http") else "")
    return url, region_guide.LICENCES.get(url if url.endswith("/") else url + "/", "licence" if said.startswith("http") else said)


def _item(name: str, href: str, where: str, inside: str, img: str = "", photo: dict | None = None) -> str:
    pic = by = ""
    if img and photo:
        pic = f'<a href="{_q(href)}" tabindex="-1" aria-hidden="true"><img src="{_q(img)}" alt="" loading="lazy" decoding="async"></a>'
        licence, named = _licence(photo)
        said = f'<a href="{_q(licence)}">{escape(named)}</a>' if licence else escape(named)
        by = f'<p class="gc-by">Photo: <a href="{_q(photo.get("source") or href)}">{escape(photo.get("credit") or "")}</a>, {said}</p>'
    return f'<li>{pic}<div><h3><a href="{_q(href)}">{escape(name)}</a></h3><p class="gc-where">{escape(where)}</p>{inside}{by}</div></li>'


def _facts(tiles: list) -> str:
    rows = "".join(f'<div><dt>{escape(n)}</dt><dd>{escape(f)}</dd></div>' for n, f, _ in tiles[:4])
    return f"<dl>{rows}</dl>"


def _sections(groups: dict[str, list[str]], slug: str) -> str:
    """The lists by area or country, with a link to each at the top when there is more than one. The links carry the
    page's own address: <base> would point them at the site's root otherwise."""
    got = {k: v for k, v in groups.items() if v}
    ids = {k: "".join(c for c in k.lower().replace(" ", "-") if c.isalnum() or c == "-") for k in got}
    jump = "".join(f'<a href="guide/{slug}/#{ids[k]}">{escape(k)} <span>{len(v)}</span></a>' for k, v in got.items())
    return ((f'<nav class="gc-jump" aria-label="Areas">{jump}</nav>' if len(got) > 1 else "")
            + "".join(f'<h2 id="{ids[k]}">{escape(k)}</h2><ul class="gc-list">{"".join(v)}</ul>' for k, v in got.items()))


def official_waters(site: Path) -> tuple[str, int, dict | None]:
    """The forecast's own places that have an official bathing water rating, by area."""
    try:
        spots = json.loads((site / "data" / "spots.json").read_text()).get("spots") or []
    except (OSError, ValueError):
        return "", 0, None
    groups: dict[str, list[str]] = {}
    n, cover = 0, None
    for s in sorted(spots, key=lambda s: (s.get("area") or "", s.get("name") or "")):
        r = region_guide.rating(s)
        if not r.get("class") or not (site / "spot" / s["id"] / "index.html").exists():
            continue
        photos = (s.get("guide") or {}).get("photos") or []
        p = next((p for p in photos if p.get("topic") == "overview"), photos[0] if photos else None)
        img = f"guides/photos/{p['file']}" if p and (site / "guides" / "photos" / p["file"]).exists() else ""
        word = r["class"]
        inside = '<p' + (' class="gc-warn"' if word == "poor" else "") + f'>Rated {escape(word)} in {escape(str(r["year"]))}'
        inside += ". Read its page for the official advice.</p>" if word == "poor" else ".</p>"
        if s["id"] in LOCAL_ADVICE:
            inside += '<p class="gc-warn">There is local advice about swimming here. Read its page first.</p>'
        groups.setdefault(s.get("area") or "Elsewhere", []).append(
            _item(s["name"], f"spot/{s['id']}/", "Lake" if s.get("kind") == "lake" else "River", inside, img, p))
        n += 1
        if img and word in ("good", "excellent") and not cover:
            cover = {"img": img, "caption": s["name"], "photo": p}
    return _sections(groups, "official-waters"), n, cover


def _made(site: Path, slug: str, records: list[dict], keep) -> tuple[str, int, dict | None]:
    """Places or venues that have a page in the build, by country, with their picture and their own tiles."""
    groups: dict[str, list[str]] = {c: [] for c in ("England", "Scotland", "Wales", "Northern Ireland", "Republic of Ireland")}
    n, cover = 0, None
    for v in sorted(records, key=lambda v: v["name"].casefold()):
        href = f"water/{v['id']}/"
        if not keep(v) or not (site / href / "index.html").exists():
            continue
        p = v.get("photo")
        img = f"{href}photo.jpg" if p and (site / href / "photo.jpg").exists() else ""
        inside = _facts(v.get("tiles") or [])
        if v.get("care"):
            inside += f'<p class="gc-warn">{escape(v["care"][0])}</p><p>{escape(v["care"][1])}</p>'
        host = v["url"].split("/")[2].removeprefix("www.")
        inside += f'<p class="gc-src">From <a href="{_q(v["url"])}">{escape(host)}</a>, read {_day(v["checked"])}.</p>'
        groups.setdefault(v["country"], []).append(_item(v["name"], href, v["town"], inside, img, p))
        n += 1
        if img and not cover:
            cover = {"img": img, "caption": v["name"], "photo": p}
    return _sections(groups, slug), n, cover


def _page(slug: str, title: str, lead: str, body: str, foot: str, mark: str, root: str) -> str:
    url = f"{root}guide/{slug}/"
    return (f'<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'
            f'<base href="../../"><title>{escape(title)} · SwimSignal</title><meta name="description" content="{_q(lead)}">'
            f'<link rel="canonical" href="{_q(url)}"><meta property="og:title" content="{_q(title)}"><meta property="og:description" content="{_q(lead)}">'
            f'<meta property="og:url" content="{_q(url)}"><meta name="theme-color" content="#edf4f3">'
            f'<link rel="icon" href="icons/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="page.css">{CSS}</head>'
            f'<body class="wide"><header class="top"><a class="brand" href="./">{mark}SwimSignal</a></header>'
            f'<main class="doc wide gc" id="main"><p><a href="discover/">Discover</a></p><h1>{escape(title)}</h1><p class="lead">{escape(lead)}</p>{body}<p>{foot}</p></main>'
            f'<footer class="site-foot"><div class="rule"><p>Not a water test: check the official page and the signs at the water before you swim.</p>'
            f'<p><a href="about.html">About SwimSignal</a> · <a href="terms.html#data">Data credits</a> · <a href="privacy.html">Privacy</a></p></div></footer></body></html>\n')


def write(site: Path, mark: str, root: str, wrap=lambda html: html, venues: list[dict] | None = None,
          places: list[dict] | None = None) -> list[dict]:
    """The guides that have at least three places, and a card for each for Discover."""
    venues = venue_pages.read() if venues is None else venues
    places = swim_places.read() if places is None else places
    made = (
        ("official-waters", "Tested rivers and lakes",
         "The places in our river and lake forecast that are official bathing waters, with each one's latest rating.",
         official_waters(site),
         "Ratings come from the Environment Agency and SEPA. They test in the bathing season, not in winter. "
         "A rating describes past seasons, not the water today: open a place for its forecast."),
        ("sea-pools", "Tidal pools",
         "Tidal pools and marine lakes, with what the people who run or list each one say.",
         _made(site, "sea-pools", places, lambda p: p.get("kind") in ("Tidal pool", "Marine lake")),
         "SwimSignal has no forecast or water test at these places. Tides and weather can close them."),
        ("book-a-swim", "Swims you can book",
         "Lakes and pools where a venue runs paid open water swimming sessions.",
         _made(site, "book-a-swim", venues, lambda v: True),
         "SwimSignal does not test or forecast these waters. Opening months and rules change: check with the venue."),
    )
    cards = []
    for (slug, title, lead, (body, n, cover), foot), said in zip(made, SAID):
        out = site / "guide" / slug
        shutil.rmtree(out, ignore_errors=True)
        if n < 3 or not cover:
            continue
        out.mkdir(parents=True)
        (out / "index.html").write_text(wrap(_page(slug, title, lead, body, foot, mark, root)))
        p = cover["photo"]
        credit = f'<a href="{_q(p.get("source") or "")}">Photo: {escape(p.get("credit") or "")}</a>, <a href="{_q(_licence(p)[0])}">{escape(_licence(p)[1])}</a>'
        cards.append({"slug": slug, "title": title, "small": cover["img"], "photo": {"caption": cover["caption"]},
                      "credit": credit, "line": f"{n} {said}"})
    return cards
