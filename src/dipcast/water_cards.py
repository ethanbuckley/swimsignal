"""A water's share card (11 December 2026; photo-led from 1 January 2027): cards/water/<id>.jpg at 1200 x 630, the
picture a link to a water's page shows on Facebook or WhatsApp (its og:image), in place of the site's icons/share.jpg.

The water's photo or satellite picture, its name, where it is and one line from the page's own tiles. Advice against
bathing or a Poor rating takes a red band instead (warning). No level: SwimSignal forecasts none of these waters.

A card is drawn only when its words or picture change. They are hashed; a card already drawn, in `cache`, is copied.
The hash goes on the picture's address (?v=), so an app that kept an old preview fetches the new one.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from html import escape, unescape
from pathlib import Path

from dipcast import beach_pictures, share_art, water_pages, water_photos

FOLDER = "cards/water"
FOOT = "SwimSignal makes no forecast for this water. Check the official page and the signs."
# A water that is a forecast place (water_pages.forecast_place: the Scotland trial's three SEPA waters, 11 December
# 2026). No level: a preview is kept for days.
TRIAL_FOOT = "SwimSignal forecasts this water as a trial. Check the official page and the signs."
FORECAST_FOOT = "SwimSignal forecasts this water. Check the official page and the signs."
TILE = re.compile(r'<section class="wt" id="([^"]+)"[^>]*><h2 class="wt-name">(.*?)</h2><p class="wt-face">(.*?)</p>', re.S)
TAG = re.compile(r"<[^>]+>")
VERSION = "2"   # drawn differently: change it, and every card is drawn again
OG_ALT = "SwimSignal: your wild swimming companion"   # profile.share_tags's alt
# Seconds a build may spend drawing cards (measured 11 Dec 2026: about 8 ms a card drawn and saved on an idle Mac,
# 30 ms under load, so 906 from cold take 7 to 27 s). Past this, a water whose card is not already kept keeps the
# shared picture, and a later build draws it; copying a kept card costs well under a millisecond.
DRAW_BUDGET_S = 20.0


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(TAG.sub("", html))).strip()


def foot(page_html: str) -> str:
    """The card's small foot, from the page's dateline (water_pages.opening): no forecast, or the forecast place that
    is this water, a trial one in Scotland."""
    if f"· {water_pages.TRIAL_FORECAST}</p>" in page_html:
        return TRIAL_FOOT
    if f"· {water_pages.FORECAST}</p>" in page_html:
        return FORECAST_FOOT
    return FOOT


def where_said(nation: str, site: dict) -> str:
    """"Bathing water in England", as the page's dateline says it."""
    kind = "Bathing water" if water_pages.designated(nation, site) else "Monitored water"
    return f"{kind} in {water_pages.NATIONS[nation]['place']}"


def alt(name: str, where: str, said: str, warn: tuple[str, str, str] | None = None, foot_: str = FOOT) -> str:
    return f"{name}. {where}. {f'{warn[1]}. {warn[2]}' if warn else said + '.'} {foot_}"


POOR = "Rated Poor for water quality"
ADVISED = re.compile(r'<p class="wt-advice">(?:<b>|<strong>)')
RATING = re.compile(r'<section class="wt" id="rating"[^>]*>.*?<span class="fig[^"]*">(.*?)</span>', re.S)


def warning(page_html: str, advice_raised: bool = False) -> tuple[str, str, str] | None:
    """The card's band, where the page keeps advice or a Poor rating in view above its tiles (water_tiles.py
    advised_against), or the Environment Agency's risk is raised. No day is named: a preview is kept."""
    m = RATING.search(page_html)
    if m and _text(m.group(1)).startswith("Poor"):
        return ("advice", POOR, "Read what this means on the page before you get in.")
    if ADVISED.search(page_html):
        return ("advice", "Official advice on bathing here", "Read it on the page before you get in.")
    if advice_raised:
        return ("danger", "Check the official advice", "Pollution warnings are issued here. Read today's before you get in.")
    return None


def line(page_html: str) -> str:
    """What the page has, in one line: the rating, then the sea and the tides where it shows them."""
    keys = {k for k, _, _ in TILE.findall(page_html)}
    m = RATING.search(page_html)
    rating = _text(m.group(1)) if m else ""
    has = [x for k, x in (("sea", "sea temperature"), ("tide-times", "tides"), ("samples", "water samples")) if k in keys][:2]
    first = f"Rated {rating}" if rating in ("Excellent", "Good", "Sufficient") else ""
    rest = " and ".join(has)
    return " · ".join(x for x in (first, rest[:1].upper() + rest[1:]) if x) or "Official records for this water"


def picture(site: Path, water: dict) -> tuple[Path | None, tuple[str, ...]]:
    """The water's photo (water_photos.py), else its satellite picture as placed in the site (beach_pictures.py), with
    the credit the card carries; (None, ()) for drawn water."""
    p = water_photos.table().get(water["id"])
    f = water_photos.PICTURES / f"{water['id']}.webp"
    if p and p.get("licence") in water_photos.LICENCES and f.is_file():
        return f, share_art.photo_credit({**p, "licence_name": water_photos.LICENCES[p["licence"]]})
    sat = beach_pictures.table()["waters"].get(water["id"])
    f = site / beach_pictures.FOLDER / f"{water['id']}.webp"
    if sat and f.is_file():
        return f, (f"Satellite picture: contains modified Copernicus Sentinel data {str(sat.get('date') or '')[:4]}",)
    return None, ()


def key(words: list) -> str:
    """The hash of everything the card draws."""
    return hashlib.sha256(json.dumps([VERSION, share_art.VERSION, *words], ensure_ascii=False).encode()).hexdigest()[:12]


def draw(name: str, where: str, said: str, warn: tuple[str, str, str] | None = None, photo: Path | None = None,
         credit: tuple[str, ...] = (), foot_: str = FOOT):
    """The card (share_art.draw): the picture, the water's name large, where it is, and one line, over the credit and
    the foot."""
    credit = (foot_, *credit)
    if warn:
        said = "Read the warning before you go"
    try:
        return share_art.draw(name, where, said, photo, credit, warn)
    except ValueError:   # a very long name: its first part
        return share_art.draw(name.split(",")[0][:48], where, said, photo, credit, warn)


def write(site: Path, nation: str, water: dict, page_html: str, cache: Path | None = None,
          may_draw: bool = True) -> tuple[str, str, bool] | None:
    """site/cards/water/<id>.jpg for one water, from its page as written. Returns (the address from the site's root
    with ?v=, the alt text, whether it was drawn), or None when `cache` has no card for the same words and picture and
    `may_draw` is False (the build's time for drawing is spent: the page keeps the shared picture until a later
    build draws it)."""
    name, where, said = water["name"], where_said(nation, water), line(page_html)
    warn = warning(page_html, (water.get("advice") or {}).get("state") == "increased")
    photo, credit = picture(site, water)
    foot_ = foot(page_html)
    k = key([name, where, said, warn, credit, foot_, photo.stat().st_size if photo else 0])
    out = site / FOLDER / f"{water['id']}.jpg"
    kept = cache / f"{water['id']}-{k}.jpg" if cache else None
    drawn = not (kept and kept.exists())
    if drawn and not may_draw:
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    if not drawn:
        shutil.copyfile(kept, out)
    else:
        share_art.save(draw(name, where, said, warn, photo, credit, foot_), out, quality=74)
        if kept:
            kept.parent.mkdir(parents=True, exist_ok=True)
            for old in kept.parent.glob(f"{water['id']}-*.*"):   # one kept card a water
                old.unlink()
            shutil.copyfile(out, kept)
    return f"{FOLDER}/{water['id']}.jpg?v={k}", alt(name, where, said, warn, foot_), drawn


def with_card(page_html: str, root: str, src: str, alt_text: str, name: str = "") -> str:
    """The page's preview picture swapped from the shared icons/share.jpg (profile.share_tags) to the water's card,
    and with `name` the title a shared link shows cut to the water's name, which apps otherwise clip."""
    old = f'<meta property="og:image" content="{escape(root + "icons/share.jpg")}">'
    if old not in page_html:
        return page_html
    if name:
        short = f'<meta property="og:title" content="{escape(name)} · SwimSignal">'
        page_html = re.sub(r'<meta property="og:title" content="[^"]*">', lambda _: short, page_html, count=1)
    return (page_html.replace(old, f'<meta property="og:image" content="{escape(root + src)}">', 1)
            .replace(f'<meta property="og:image:alt" content="{escape(OG_ALT)}">',
                     f'<meta property="og:image:alt" content="{escape(alt_text)}">', 1))
