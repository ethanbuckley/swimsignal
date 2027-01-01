"""discover/: one page that leads to what is worth browsing beyond a single place's forecast: the region guides, the
Water Field Guide, the ways to find a place, and the data pages. Static, with no level and no request, so a copy
kept for days says nothing out of date. docs/DESIGN.md.

A link is written only if its page is in the build, so a switch that is off leaves no dead link. Written only with
DIPCAST_DISCOVER=1 (switches.toml); the header, the phone's bar and Home then link to it.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

from dipcast import region_guide

FOLDER = "discover"
# The three Field Guide drawings: (folder, cover, heading, one line).
FIELD = (("why-rivers-rise-after-rain", "rivers", "Why do rivers rise after rain?", "Change the rain and the ground."),
         ("what-is-a-storm-overflow", "overflows", "What is a storm overflow?", "Fill a town's sewer until it spills."),
         ("why-lakes-are-cold-below", "lakes", "Why is a lake cold below?", "Lower a thermometer through the year."))
# (address, heading, one line)
FIND = (("choose/", "Choose where to swim", "A map with your own limits for wind, waves and rain."),
        ("beaches/", "Beaches", "Sea waters round the UK and Ireland. No pollution forecast."),
        ("spots.html", "Every river and lake spot", "All of them by area, each with its own page."),
        ("river/", "Rivers", "Storm overflows along each river, and which spilled lately."))
CLOSER = (("warm-up/", "When will my water warm up?", "The usual year at river and lake spots, and when it has reached a temperature."),
          ("lake-temperatures.html", "Measured lake temperatures", "Past Environment Agency readings, May to September."),
          ("lakes.html", "Lakes from space", "How green the water looked from a satellite. Not a toxin test."),
          ("research.html", "Research and data", "What we are testing, with the results."),
          ("verification.html", "How accurate is it?", "The forecast checked against what happened."))

CSS = """
  main.doc.dv { max-width:1040px; }
  .dv h2 + p { color:var(--muted); }
  .dv-guides { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap:16px; margin:16px 0 0; }
  .dv-guide { position:relative; display:grid; align-items:end; min-height:300px; overflow:hidden; border-radius:var(--radius); isolation:isolate; color:#fff; text-decoration:none; }
  .dv-guide img { position:absolute; inset:0; z-index:-2; width:100%; height:100%; object-fit:cover; }
  .dv-guide::after { content:""; position:absolute; inset:0; z-index:-1; background:linear-gradient(rgba(7,31,40,0) 35%, rgba(7,31,40,.86)); }
  .dv-guide span { display:block; padding:18px; }
  .dv-guide b { display:block; font-size:var(--fs-level); line-height:1.1; margin-bottom:6px; }
  .dv-credit { font-size:var(--fs-meta); color:var(--muted); margin:8px 0 0; }
  .dv-field { display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:16px; margin:16px 0 0; }
  .dv-field a { color:inherit; text-decoration:none; }
  .dv-field img { display:block; width:100%; height:auto; border-radius:var(--radius); margin-bottom:8px; }
  .dv-field b { display:block; color:var(--link); line-height:1.25; }
  .dv-field small, .dv-list small { display:block; font-size:var(--fs-note); color:var(--muted); line-height:1.4; margin-top:2px; }
  @media (max-width:619px) { .dv-field { grid-template-columns:1fr; gap:12px; }
    .dv-field a { display:grid; grid-template-columns:112px minmax(0, 1fr); gap:12px; align-items:center; } .dv-field img { margin:0; }
    .dv-guide { min-height:250px; } }
  main.doc .dv-list { list-style:none; padding:0; margin:12px 0 0; display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 420px), 1fr)); column-gap:24px; }
  main.doc .dv-list li { margin:0; border-top:1px solid var(--line); }
  .dv-list a { display:block; min-height:56px; padding:12px 0; text-decoration:none; font-weight:600; }
  .dv-list small { font-weight:400; }
"""


def guide_cards(site: Path, guides: list[tuple[str, str]], source: Path = region_guide.SOURCE) -> list[dict]:
    """What a card needs of each region guide the build wrote: its opening photo, credit and count of waters. The Lake
    District first."""
    cards = []
    for slug, title in sorted(guides, key=lambda g: (g[0] != "lake-district", g[1])):
        g = region_guide.read(slug, source)
        photo = next((l for l in g["lake"] if l["id"] == g["hero"]), g["lake"][0])["photo"]
        stem = photo["file"].rsplit(".", 1)[0]
        if (site / "guide" / slug / f"{stem}.webp").exists():
            cards.append({"slug": slug, "title": title, "img": f"guide/{slug}/{stem}.webp",
                          "small": f"guide/{slug}/{stem}-sm.webp", "photo": photo,
                          "line": "Where to swim, how to get in, and the rules that apply."})
    return cards


def _there(site: Path, address: str) -> bool:
    return (site / address / "index.html" if address.endswith("/") else site / address).exists()


def body(site: Path, cards: list[dict]) -> str:
    """The page's <main>. Addresses are relative to discover/."""
    out = ['<h1>Discover</h1>', '<p class="lead">Guides to choosing a swim, and how the water works.</p>']
    if cards:
        out.append('<h2>Where to swim</h2><p>Waters compared by what matters to you: buses, toilets, boats and water tests.</p><div class="dv-guides">')
        out += [f'<a class="dv-guide" href="../guide/{c["slug"]}/"><img src="../{c["small"]}" srcset="../{c["small"]} 720w, ../{c["img"]} 1600w" '
                f'sizes="(max-width: 900px) 100vw, 500px" alt="{escape(c["photo"]["caption"], quote=True)}"><span><b>{escape(c["title"])}</b>{escape(c["line"])}</span></a>' for c in cards]
        out.append('</div><p class="dv-credit">' + " · ".join(f'{escape(c["title"])}: {region_guide._credit(c["photo"])}' for c in cards) + '</p>')
    field = [f for f in FIELD if _there(site, f"field-guide/{f[0]}/")]
    if field:
        out.append('<h2>How the water works</h2><p>The Water Field Guide: drawings you can change. Simple models, not forecasts.</p><div class="dv-field">')
        out += [f'<a href="../field-guide/{s}/"><img src="../field-guide/covers/{cover}.webp" width="800" height="600" alt="" loading="lazy">'
                f'<span><b>{escape(h)}</b><small>{escape(t)}</small></span></a>' for s, cover, h, t in field]
        out.append('</div>')
    for heading, rows in (("Find a place", FIND), ("Look closer", CLOSER)):
        items = [f'<li><a href="../{a}">{escape(h)}<small>{escape(t)}</small></a></li>' for a, h, t in rows if _there(site, a)]
        if items:
            out.append(f'<h2>{heading}</h2><ul class="dv-list">{"".join(items)}</ul>')
    return "\n".join(out)
