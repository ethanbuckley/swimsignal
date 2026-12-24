"""A water's share card (11 December 2026): cards/water/<id>.png at 1200 x 630, the picture a link to a water's page
shows on Facebook or WhatsApp (its og:image), in place of the site's shared icons/share.jpg.

The card says what the page's own tiles say, read from the page's HTML (water_tiles.py), so the two cannot differ: the
water's name, where it is, and two tiles. For a beach, the sea or water temperature and the next high water where the
page has them; else the bathing water rating and the last sample. Each figure keeps its date and its own caveat line,
since a preview is kept for days. No level, no colour, no verdict: SwimSignal forecasts none of these waters, and the
foot says so; at the three the Scotland trial forecasts under their own ids, the foot says that instead (foot). Drawn with the place cards' faces, colours and header (cards.py, draw_spot).

Speed: drawing all 906 takes seconds, and a card is drawn only when its words change. Each card's words are hashed;
a card already drawn for the same words, in `cache`, is copied, not drawn again. The hash goes on the picture's address
(?v=), so an app that kept an old preview fetches the new picture once the words change, and not before.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from functools import lru_cache
from html import escape, unescape
from pathlib import Path

from dipcast import cards, water_pages

FOLDER = "cards/water"
# The page's tiles a card shows, the first two present, in this order: what a swimmer looks at before a sea swim,
# then the record.
WANTED = ("sea", "tide-times", "rating", "samples")
SHOWN = 2
FOOT = "SwimSignal makes no forecast for this water. Check the official page and the signs."
# A water that is a forecast place (water_pages.forecast_place: the Scotland trial's three SEPA waters, 11 December
# 2026). No level: a preview is kept for days.
TRIAL_FOOT = "SwimSignal forecasts this water as a trial. Check the official page and the signs."
FORECAST_FOOT = "SwimSignal forecasts this water. Check the official page and the signs."
TILE = re.compile(r'<section class="wt" id="([^"]+)"[^>]*><h2 class="wt-name">(.*?)</h2><p class="wt-face">(.*?)</p>', re.S)
TAG = re.compile(r"<[^>]+>")
VERSION = "1"   # drawn differently: change it, and every card is drawn again
OG_ALT = "SwimSignal: your wild swimming companion"   # profile.share_tags's alt
# Seconds a build may spend drawing cards (measured 11 Dec 2026: about 8 ms a card drawn and saved on an idle Mac,
# 30 ms under load, so 906 from cold take 7 to 27 s). Past this, a water whose card is not already kept keeps the
# shared picture, and a later build draws it; copying a kept card costs well under a millisecond.
DRAW_BUDGET_S = 20.0


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(TAG.sub("", html))).strip()


def foot(page_html: str) -> str:
    """The card's foot, from the page's dateline (water_pages.opening): no forecast, or the forecast place that is
    this water, a trial one in Scotland."""
    if f"· {water_pages.TRIAL_FORECAST}</p>" in page_html:
        return TRIAL_FOOT
    if f"· {water_pages.FORECAST}</p>" in page_html:
        return FORECAST_FOOT
    return FOOT


@lru_cache(maxsize=3)
def _base(foot_: str = FOOT):
    """The paper, the header and the foot, the same on every card with that foot: drawn once a build, copied for each."""
    from PIL import Image, ImageDraw

    w, h = cards.SHARE_SIZE
    img = Image.new("RGB", (w, h), cards.PAPER)
    d = ImageDraw.Draw(img)
    top = cards.header(img, d, w, 104) + 20
    return img, top, cards.footer(d, w, h, [foot_])


def facts(page_html: str) -> list[dict]:
    """The tiles a card shows, from the page as written: [{"name", "fig", "small", "say"}]."""
    found = {}
    for key, name, face in TILE.findall(page_html):
        fig = re.search(r'<span class="fig[^"]*">(.*?)</span>', face, re.S)
        if not fig or key in found:
            continue
        small = re.search(r"<small[^>]*>(.*?)</small>", fig.group(1), re.S)
        say = face.partition('<span class="say">')[2].removesuffix("</span>")   # the rest of the face: spans inside it
        say = re.split(r'</span>(?=<span class="(?:say|bq-)|<svg)', say)[0]   # but not the small figures after it (beach_quality.py)
        found[key] = {"name": _text(name), "fig": _text(re.sub(r"<small.*?</small>", "", fig.group(1), flags=re.S)),
                      "small": _text(small.group(1)) if small else "",
                      "say": _text(re.sub(r"<span data-cold hidden>.*?</span>", "", say, flags=re.S))}
    return [found[k] for k in WANTED if k in found][:SHOWN]


def where_said(nation: str, site: dict) -> str:
    """"Bathing water in England", as the page's dateline says it."""
    kind = "Bathing water" if water_pages.designated(nation, site) else "Monitored water"
    return f"{kind} in {water_pages.NATIONS[nation]['place']}"


def alt(name: str, where: str, shown: list[dict], foot_: str = FOOT) -> str:
    said = " ".join(f"{t['name']}: {t['fig']}{' ' + t['small'] if t['small'] else ''}. {t['say']}" for t in shown)
    return f"{name}. {where}. {said} {foot_}".replace("  ", " ").strip()


def key(name: str, where: str, shown: list[dict], foot_: str = FOOT) -> str:
    """The hash of everything the card draws. The usual foot is left out, so the cards that have it kept their hash
    when the other feet came in (11 December 2026) and are not drawn again."""
    words = [VERSION, name, where, shown, *([foot_] if foot_ != FOOT else [])]
    return hashlib.sha256(json.dumps(words, ensure_ascii=False).encode()).hexdigest()[:12]


def _say_lines(draw, say: str, f, width: int, most: int) -> list[str]:
    """The tile's line, sentence by sentence, as many whole sentences as fit in `most` lines (at least the first, cut
    with an ellipsis if even that does not fit)."""
    sentences = re.split(r"(?<=\.)\s+", say)
    # All of it; else the first and the last, since a tile's last sentence is often its caveat ("Not this beach's
    # time."); else the first sentences that fit.
    tries = [sentences, *([[sentences[0], sentences[-1]]] if len(sentences) > 2 else []),
             *[sentences[:n] for n in range(len(sentences) - 1, 0, -1)]]
    for chosen in tries:
        lines = cards.wrap(draw, " ".join(chosen), f, width)
        if len(lines) <= most:
            return lines
    lines = cards.wrap(draw, sentences[0], f, width)[:most]
    return [*lines[:-1], lines[-1].rstrip(".,;:") + "…"]


def draw(name: str, where: str, shown: list[dict], foot_: str = FOOT):
    """The card as a Pillow image: the header, the name (a size smaller before a third line), where it is, then the
    tiles side by side, each its name, its figure and its line, then the foot."""
    from PIL import ImageDraw

    m, width = cards.M, cards.SHARE_SIZE[0] - 2 * cards.M
    base, top, foot_top = _base(foot_)
    img = base.copy()
    d = ImageDraw.Draw(img)
    where_f = cards.font("sans", 30, 400)
    for size in (52, 46, 40):
        name_f = cards.font("serif", size)
        if len(cards.wrap(d, name, name_f, width)) <= (1 if shown else 2):
            break
    y = cards.text_block(d, m, top, name, name_f, cards.INK, width)
    y = cards.text_block(d, m, y + 2, where, where_f, cards.MUTED, width) + 14
    if not shown:
        return img
    gap = 28
    box_w = (width - gap * (len(shown) - 1)) // len(shown)
    box_h = foot_top - 20 - y
    label_f, fig_f, small_f, say_f = (cards.font("sans", 28, 500), cards.font("sans", 50, 700), cards.font("sans", 30, 600),
                                      cards.font("sans", 28, 400))
    pad = 20
    most = max(1, (box_h - 2 * pad - cards.lh(label_f) - cards.lh(fig_f) - 8) // cards.lh(say_f))
    for i, t in enumerate(shown):
        x = m + i * (box_w + gap)
        d.rounded_rectangle((x, y, x + box_w, y + box_h), radius=18, fill="#ffffff", outline=cards.LINE, width=2)
        ty = y + pad
        d.text((x + pad, ty), t["name"], font=label_f, fill=cards.MUTED)
        ty += cards.lh(label_f)
        fig = t["fig"]
        while d.textlength(fig, font=fig_f) > box_w - 2 * pad and len(fig) > 1:   # a long word ("Unclassified")
            fig_f = cards.font("sans", max(cards.MIN_PX, fig_f.size - 6), 700)
            if fig_f.size == cards.MIN_PX:
                break
        d.text((x + pad, ty), fig, font=fig_f, fill=cards.INK)
        if t["small"]:
            d.text((x + pad + d.textlength(fig, font=fig_f) + 10, ty + fig_f.size - small_f.size), t["small"], font=small_f,
                   fill=cards.MUTED)
        ty += cards.lh(fig_f) + 8
        for line in _say_lines(d, t["say"], say_f, box_w - 2 * pad, most):
            d.text((x + pad, ty), line, font=say_f, fill=cards.MUTED)
            ty += cards.lh(say_f)
        fig_f = cards.font("sans", 50, 700)
    return img


def save(img, out: Path) -> None:
    """In 32 colours: the card is flat colours and type, and looks the same. About 18 KB a card instead of 52, so
    906 add about 16 MB to the site and the cache, not 50, and quantising is faster than the full-colour PNG's
    compression (measured 11 Dec 2026)."""
    from PIL import Image

    img.quantize(32, method=Image.Quantize.FASTOCTREE).save(out, "PNG", compress_level=6)


def write(site: Path, nation: str, water: dict, page_html: str, cache: Path | None = None,
          may_draw: bool = True) -> tuple[str, str, bool] | None:
    """site/cards/water/<id>.png for one water, from its page as written. Returns (the address from the site's root
    with ?v=, the alt text, whether it was drawn), or None when `cache` has no card for the same words and
    `may_draw` is False (the build's time for drawing is spent: the page keeps the shared picture until a later
    build draws it)."""
    name, where = water["name"], where_said(nation, water)
    shown, foot_ = facts(page_html), foot(page_html)
    k = key(name, where, shown, foot_)
    out = site / FOLDER / f"{water['id']}.png"
    kept = cache / f"{water['id']}-{k}.png" if cache else None
    drawn = not (kept and kept.exists())
    if drawn and not may_draw:
        return None
    out.parent.mkdir(parents=True, exist_ok=True)
    if not drawn:
        shutil.copyfile(kept, out)
    else:
        save(draw(name, where, shown, foot_), out)
        if kept:
            kept.parent.mkdir(parents=True, exist_ok=True)
            for old in kept.parent.glob(f"{water['id']}-*.png"):   # one kept card a water
                old.unlink()
            shutil.copyfile(out, kept)
    return f"{FOLDER}/{water['id']}.png?v={k}", alt(name, where, shown, foot_), drawn


def with_card(page_html: str, root: str, src: str, alt_text: str) -> str:
    """The page's preview picture swapped from the shared icons/share.jpg (profile.share_tags) to the water's card."""
    old = f'<meta property="og:image" content="{escape(root + "icons/share.jpg")}">'
    if old not in page_html:
        return page_html
    return (page_html.replace(old, f'<meta property="og:image" content="{escape(root + src)}">', 1)
            .replace(f'<meta property="og:image:alt" content="{escape(OG_ALT)}">',
                     f'<meta property="og:image:alt" content="{escape(alt_text)}">', 1))
