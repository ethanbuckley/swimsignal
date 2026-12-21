"""The sizes of the places' opening photos that the pages ask for beside the guide's own 640 px copy.

    PYTHONPATH=src python scripts/photo_sizes.py --larger <folder from fetch_post_photos.py>

For every guide's opening photo (hero_photos.hero): a 200 px copy, for a row's small picture, and, where the photographer
published one, a larger copy of up to 1,280 px, for the wide pictures. Both are WebP, with no metadata, resized and never
enlarged. They are written to guides/photos/sizes/, with index.json: each file's sizes, and where the larger one came
from. A larger copy is taken only if <folder>/licence-check.json shows that its source's own record names the same
photographer as the guide and CC BY-SA 2.0; the copies stay under that licence, with the credit the page already gives.
"""

from __future__ import annotations

import argparse
import json
import tomllib
from pathlib import Path

from PIL import Image, ImageOps

from dipcast import hero_photos

GUIDES = Path(__file__).resolve().parents[1] / "guides"
OUT = GUIDES / "photos" / "sizes"
SMALL, LARGE = 200, 1280


def ok(rec: dict | None, credit: str) -> bool:
    """The source's own record agrees with the guide: the photographer, and the licence."""
    return bool(rec) and rec.get("gg_author") == credit and "licenses/by-sa/2.0" in str(rec.get("gg_licence"))


def write(src: Path, out: Path, width: int, quality: int) -> list[int]:
    im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    if im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(out, "WEBP", quality=quality, method=6)
    return [im.width, im.height]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--larger", type=Path, required=True)
    a = ap.parse_args()
    man = json.loads((a.larger / "manifest.json").read_text())
    check = json.loads((a.larger / "licence-check.json").read_text())
    OUT.mkdir(exist_ok=True)
    index, refused = {}, []
    for path in sorted(GUIDES.glob("*.toml")):
        h = hero_photos.hero(tomllib.loads(path.read_text()).get("photo"))
        if not h or not (GUIDES / "photos" / h["file"]).is_file():
            continue
        stem = Path(h["file"]).stem
        big = a.larger / h["file"]
        use = big.is_file() and h["file"] in man and h["licence_name"] == "CC BY-SA 2.0" and ok(check.get(h["file"]), h["credit"])
        if big.is_file() and not use:
            refused.append(h["file"])
        rec = {"sm": write(big if use else GUIDES / "photos" / h["file"], OUT / f"{stem}-sm.webp", SMALL, 72)}
        if use and man[h["file"]]["w"] > h["w"]:
            rec["lg"] = write(big, OUT / f"{stem}-lg.webp", LARGE, 76)
            rec["from"] = "Geograph" if man[h["file"]]["via"].startswith("geograph") else "Wikimedia Commons"
        index[h["file"]] = rec
    (OUT / "index.json").write_text(json.dumps(index, indent=0, sort_keys=True) + "\n")
    print(len(index), "photos,", sum("lg" in r for r in index.values()), "with a larger copy; refused:", refused)


if __name__ == "__main__":
    main()
