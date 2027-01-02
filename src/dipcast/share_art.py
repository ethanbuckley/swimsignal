"""The picture a shared link shows (1 January 2027; docs/DESIGN.md, "Photo share cards"): the place's own photo
filling 1200 x 630, its name large, the brand, and one line. A beach without a photo takes its satellite picture; a
place with neither takes drawn water. Never a day's level: an app keeps a preview for days.

A warning changes the card, so it cannot read as an invitation: official advice against bathing greys the photo and
leads with a red band, a danger in the water leads with an amber one. Neither says to come and swim.

Pillow only. The photo's credit is drawn on the card, since a card travels without the page around it.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)

W, H = 1200, 630
M = 56
HERE = Path(__file__).resolve().parent
FACE = HERE / "pages" / "fonts" / "Figtree-latin.woff2"
ICON = HERE / "site" / "icons" / "icon-512.png"
PHOTOS = HERE.parents[1] / "guides" / "photos"
TEAL, DEEP, WHITE, SOFT = "#0f5a61", "#04262b", "#ffffff", "#e3eef0"
RED, AMBER, AMBER_INK = "#a32d2d", "#f2b441", "#231a05"
VERSION = "2"   # drawn differently: change it, and every cached card is drawn again


@lru_cache(maxsize=32)
def face(size: int, weight: int = 500):
    from PIL import ImageFont

    f = ImageFont.truetype(str(FACE), size)
    f.set_variation_by_axes([weight])
    return f


def wrap(d, text: str, f, width: int) -> list[str]:
    lines, line = [], ""
    for word in str(text).split():
        trial = f"{line} {word}".strip()
        if d.textlength(trial, font=f) <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    return lines + ([line] if line else [])


def clip(d, text: str, f, width: int, most: int) -> list[str]:
    """At most `most` lines, the last ending in an ellipsis where the words did not fit."""
    lines = wrap(d, text, f, width)
    if len(lines) <= most:
        return lines
    last = lines[most - 1]
    while last and d.textlength(f"{last}…", font=f) > width:
        last = last.rpartition(" ")[0]
    return [*lines[:most - 1], f"{last.rstrip(' .,;:')}…"]


def cover(photo: Path, focus: float = 0.5):
    """The photo filling the card, cropped about `focus` of its height (0 top, 1 bottom)."""
    from PIL import Image, ImageFilter

    with Image.open(photo) as src:
        img = src.convert("RGB")
    k = max(W / img.width, H / img.height)
    img = img.resize((max(W, round(img.width * k)), max(H, round(img.height * k))), Image.LANCZOS)
    x, y = (img.width - W) // 2, round((img.height - H) * focus)
    img = img.crop((x, y, x + W, y + H))
    return img.filter(ImageFilter.UnsharpMask(radius=1.6, percent=60, threshold=2)) if k > 1.2 else img


@lru_cache(maxsize=1)
def _water():
    """Drawn water, for a place with no picture: a deep teal with long soft swells, calmer towards the top."""
    import math

    from PIL import Image, ImageDraw

    k = 2
    img = Image.new("RGB", (W * k, H * k), TEAL)
    d = ImageDraw.Draw(img, "RGBA")
    top, bottom = (20, 112, 119), (4, 40, 46)
    for y in range(H * k):
        t = y / (H * k - 1)
        d.line((0, y, W * k, y), fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    for i in range(9):
        base, amp = (150 + i * 58) * k, (7 + i * 2.4) * k
        wave = (330 + i * 34) * k
        pts = [(x, base + amp * math.sin(x / wave * 2 * math.pi + i * 1.7)) for x in range(0, W * k + 8, 8)]
        d.line(pts, fill=(255, 255, 255, 30), width=3 * k)
    d.ellipse((920 * k, 70 * k, 1040 * k, 190 * k), fill=(254, 120, 46, 235))   # the mark's orange head, as a low sun
    return img.resize((W, H), Image.LANCZOS)


def _shade(img, top: int = 185, bottom: int = 235, start: float = 0.28):
    """Darkened at the top for the brand and, from `start` down, for the words."""
    from PIL import Image

    alpha = Image.new("L", (1, H))
    for y in range(H):
        t = y / (H - 1)
        head = top * max(0.0, 1 - t / 0.30) ** 1.2
        foot = bottom * min(1.0, max(0.0, (t - start) / (0.92 - start))) ** 1.15
        alpha.putpixel((0, y), round(max(head, foot)))
    return Image.composite(Image.new("RGB", (W, H), DEEP), img, alpha.resize((W, H)))


def _brand(img, d):
    from PIL import Image, ImageDraw

    size, k = 68, 4
    mask = Image.new("L", (size * k, size * k), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size * k - 1, size * k - 1), radius=15 * k, fill=255)
    with Image.open(ICON) as icon:
        img.paste(icon.convert("RGB").resize((size, size), Image.LANCZOS), (M, 40), mask.resize((size, size), Image.LANCZOS))
    d.text((M + size + 20, 40 + size // 2), "SwimSignal", font=face(42, 750), fill=WHITE, anchor="lm")


def draw(name: str, kicker: str, line: str, photo: Path | None = None, credit: tuple[str, ...] = (),
         warn: tuple[str, str, str] | None = None, focus: float = 0.5):
    """The card. warn: (kind "advice" or "danger", its title, its words). Raises ValueError where the name
    does not fit in two lines at any size."""
    from PIL import ImageDraw, ImageEnhance

    img = cover(photo, focus) if photo else _water().copy()
    if warn and warn[0] == "advice":
        img = ImageEnhance.Brightness(ImageEnhance.Color(img).enhance(0.15)).enhance(0.72)
    if any(c.startswith("Satellite") for c in credit):   # a picture from above is dim and flat: lifted, and shaded less
        img = ImageEnhance.Color(ImageEnhance.Brightness(img).enhance(1.22)).enhance(1.08)
        img = _shade(img, top=150, bottom=225, start=0.20 if warn else 0.46)
    else:
        img = _shade(img, start=0.16 if warn else 0.30)
    d = ImageDraw.Draw(img)
    _brand(img, d)
    width = W - 2 * M

    for size in (88, 76, 66, 56, 48):
        name_f = face(size, 750)
        names = wrap(d, name, name_f, width)
        if len(names) <= (1 if size > 66 else 2):
            break
    else:
        raise ValueError(f"{name}: too long for the share card")

    # The credit is never cut: a long original's address moves to its own line.
    f = face(16, 500)
    small = [x for c in credit for x in wrap(d, c, f, width)]
    y = H - 22 - 22 * len(small)
    for i, c in enumerate(small):
        d.text((M, y + 22 * i), c, font=f, fill="#b9cdd0")
    y -= 24
    say_f = face(34, 600)
    y -= 42
    d.text((M, y), clip(d, line, say_f, width, 1)[0], font=say_f, fill=SOFT)
    y -= 14
    for text in reversed(names):
        y -= round(name_f.size * 1.08)
        d.text((M, y), text, font=name_f, fill=WHITE)
    if warn:
        kind, title, words = warn
        fill, ink = (RED, WHITE) if kind == "advice" else (AMBER, AMBER_INK)
        title_f, words_f = face(38, 800), face(28, 600)
        said = clip(d, words, words_f, width - 56, 2)
        box_h = 22 + 46 + 36 * len(said) + 18
        top = y - box_h - 18
        d.rounded_rectangle((M, top, M + width, top + box_h), radius=18, fill=fill)
        d.text((M + 28, top + 20), clip(d, title, title_f, width - 56, 1)[0], font=title_f, fill=ink)
        for i, text in enumerate(said):
            d.text((M + 28, top + 70 + 36 * i), text, font=words_f, fill=ink)
    elif kicker:
        f = face(30, 700)
        text = clip(d, kicker, f, width - 40, 1)[0]
        tw = d.textlength(text, font=f)
        top = y - 66
        d.rounded_rectangle((M, top, M + tw + 40, top + 50), radius=25, fill=WHITE)
        d.text((M + 20, top + 25), text, font=f, fill=TEAL, anchor="lm")
    return img


def save(img, out: Path, quality: int = 80) -> None:
    """A progressive JPEG: a photo card is 60 to 130 KB, inside what messaging apps will show."""
    img.save(out, "JPEG", quality=quality, optimize=True, progressive=True)


# ------------------------------------------------------------------------------ what a place's card draws on
def spot_photo(spot: dict) -> dict | None:
    """A spot's opening photo (hero_photos.py, the site's own rule) with the file to draw from, the larger
    published size where one is held. None without a photo whose licence can be named."""
    from dipcast import hero_photos

    h = hero_photos.hero(((spot.get("guide") or {}).get("photos")))
    if not h or not h["licence_name"]:
        return None
    large = PHOTOS / "sizes" / f"{Path(h['file']).stem}-lg.webp"
    path = large if large.is_file() else PHOTOS / h["file"]
    return {**h, "path": path} if path.is_file() else None


def photo_credit(p: dict) -> tuple[str, ...]:
    """The two lines under a photo, as the site's story card gives them (docs/DESIGN.md, "The photo's licence"):
    title, photographer, date, the original's address, the licence and its address, and what was changed."""
    taken = str(p.get("taken") or "")[:4]
    address = str(p.get("source") or "").removeprefix("https://").removeprefix("www.")
    licence = str(p.get("licence") or "").removeprefix("https://").rstrip("/")
    what = f"Photo: “{p['title']}”" if p.get("title") else "Photo"
    return (" ".join(x for x in [f"{what} by {p['credit']}", taken, f"· {address}" if address else ""] if x),
            f"{p['licence_name']} ({licence}) · cropped, words added; this picture is shared under the same licence")


# ------------------------------------------------------------------------------ the site's own card
def home(photo: Path):
    """icons/share.jpg, the picture a link to Home and to every page without its own shows: our own lake photograph
    (assets/brand/swimmer-2026-12/share-photo.jpg), left bright, darkened only behind the words. Written by
    scripts/make_share_image.py and committed."""
    from PIL import Image, ImageDraw

    img = cover(photo)
    shade = Image.new("L", (W, 1))
    for x in range(W):
        shade.putpixel((x, 0), round(225 * min(1.0, max(0.0, (0.80 - x / W) / 0.62)) ** 1.1))
    img = Image.composite(Image.new("RGB", (W, H), DEEP), img, shade.resize((W, H)))
    d = ImageDraw.Draw(img)
    _brand(img, d)
    y = 178
    for text in ("Your wild", "swimming", "companion"):
        d.text((M, y), text, font=face(96, 750), fill=WHITE)
        y += 98
    d.text((M, y + 34), "Sewage spill forecasts, five days ahead", font=face(36, 600), fill=SOFT)
    return img
