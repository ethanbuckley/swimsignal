"""A real photo near the top of a few much-visited beach pages (water_tiles.main).

The list is data/raw/water_photos.json, {water id: {width, height, caption, credit, taken, source, licence, title}},
and each water's picture is data/raw/water_photos/<water id>.webp, 1,280 px wide at most. Each was looked at by eye.
A water not listed, or whose file is missing, has none, and no photo can stop the build.
"""

from __future__ import annotations

import json
import logging
import shutil
from functools import cache
from html import escape
from pathlib import Path

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2] / "data" / "raw"
TABLE, PICTURES = ROOT / "water_photos.json", ROOT / "water_photos"
FOLDER = "water-photos"            # in the site, beside water/ and not a water's folder
LICENCES = {"https://creativecommons.org/licenses/by-sa/2.0/": "CC BY-SA 2.0",
            "https://creativecommons.org/licenses/by-sa/3.0/": "CC BY-SA 3.0",
            "https://creativecommons.org/licenses/by-sa/4.0/": "CC BY-SA 4.0",
            "https://creativecommons.org/licenses/by/2.0/": "CC BY 2.0",
            "https://creativecommons.org/licenses/by/3.0/": "CC BY 3.0",
            "https://creativecommons.org/licenses/by/4.0/": "CC BY 4.0",
            "https://creativecommons.org/publicdomain/zero/1.0/": "CC0"}


@cache
def table(path: Path = TABLE) -> dict:
    try:
        doc = json.loads(path.read_text())
        return doc if isinstance(doc, dict) else {}
    except (OSError, ValueError):
        return {}


def place(site: Path) -> int:
    """Copy the listed pictures into the site."""
    out, n = site / FOLDER, 0
    shutil.rmtree(out, ignore_errors=True)
    try:
        out.mkdir(parents=True, exist_ok=True)
        for water in table():
            if (PICTURES / f"{water}.webp").is_file():
                shutil.copy(PICTURES / f"{water}.webp", out / f"{water}.webp")
                n += 1
    except OSError as e:
        log.warning("water photos: %s", e)
    return n


def figure(water: str) -> str:
    """The photo with its caption and credit, or "" for a water with none."""
    p = table().get(water)
    if not p or p.get("licence") not in LICENCES or not (PICTURES / f"{water}.webp").is_file():
        return ""
    year = str(p.get("taken") or "")[:4]
    return (f'<figure class="wt-photo"><img src="{FOLDER}/{escape(water)}.webp" width="{int(p["width"])}" height="{int(p["height"])}" '
            f'alt="{escape(p["caption"], quote=True)}" decoding="async" fetchpriority="high">'
            f'<figcaption>{escape(p["caption"])} {f"A photo from {escape(year)}, not today." if year else "An older photo, not today."} '
            f'<a href="{escape(p["source"], quote=True)}">{escape(p["credit"])}</a>, '
            f'<a href="{escape(p["licence"], quote=True)}">{LICENCES[p["licence"]]}</a>, resized and cropped to fit.</figcaption></figure>')
