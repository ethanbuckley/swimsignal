"""Larger copies of the places' Geograph photos, for the Page posts' pictures (src/dipcast/autopost.py).

The guides keep each photo at 640 px (guides/photos/), which looks soft across a 1,080 px post. For each forecast
place's opening photo (hero_photos.hero), this asks Geograph for the 1,024 px copy the photographer uploaded, if any
(<id>_<hash>_1024x1024.jpg, the hash from Geograph's oEmbed answer), then Wikimedia Commons' copy of the same
Geograph photo, and keeps the larger. Each is saved at most 1,600 px wide as <out>/geograph-<id>.jpg, with
<out>/manifest.json: who took it, its licence, its Geograph page, and where the larger copy came from. The credit and
licence are the guide's own (CC BY-SA 2.0), so a picture credits the photo exactly as the place's page does.

One request a second to each host; 109 photos took about four minutes on 14 December 2026.
    PYTHONPATH=src python scripts/fetch_post_photos.py --out <folder> [--spots <file with one id a line>]
The posting job fetches only the photo it is about to use (scripts/autopost.py today --fetch-photo): two requests a
day, and the guide's 640 px copy if Geograph does not answer (docs/AUTOPOST.md).
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from dipcast import autopost as ap

UA = "SwimSignal photo fetch (https://swimsignal.co.uk)"
MAX_W = 1600
_last: dict[str, float] = {}


def get(url: str, host_gap: float = 1.0) -> bytes | None:
    host = urllib.parse.urlparse(url).netloc
    wait = _last.get(host, 0) + host_gap - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last[host] = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
            return r.read()
    except Exception as e:  # noqa: BLE001 - a miss falls back to the next source, then to the guide's copy
        print(f"  miss {url}: {e}", file=sys.stderr)
        return None


def size(data: bytes | None) -> tuple[int, int]:
    from PIL import Image

    if not data:
        return 0, 0
    try:
        return Image.open(io.BytesIO(data)).size
    except Exception:  # noqa: BLE001
        return 0, 0


def geograph_large(gid: str) -> bytes | None:
    raw = get("https://api.geograph.org.uk/api/oembed?" + urllib.parse.urlencode(
        {"url": f"https://www.geograph.org.uk/photo/{gid}", "format": "json"}))
    if not raw:
        return None
    url = json.loads(raw).get("url", "")
    if not re.search(rf"/{gid}_[0-9a-f]+\.jpg$", url):
        return None
    return get(url.replace(".jpg", "_1024x1024.jpg"))


def commons_copy(gid: str) -> bytes | None:
    api = "https://commons.wikimedia.org/w/api.php?"
    raw = get(api + urllib.parse.urlencode({"action": "query", "list": "search", "srnamespace": 6, "format": "json",
                                            "srsearch": f"geograph.org.uk {gid}", "srlimit": 5}))
    if not raw:
        return None
    hits = [h["title"] for h in json.loads(raw).get("query", {}).get("search", []) if h["title"].endswith(f"- {gid}.jpg")]
    if not hits:
        return None
    raw = get(api + urllib.parse.urlencode({"action": "query", "titles": hits[0], "prop": "imageinfo", "iiprop": "url",
                                            "iiurlwidth": MAX_W, "format": "json"}))
    if not raw:
        return None
    pages = json.loads(raw).get("query", {}).get("pages", {})
    info = (next(iter(pages.values()), {}).get("imageinfo") or [{}]) if pages else [{}]
    return get(info[0].get("thumburl") or info[0].get("url") or "")


def save(data: bytes, path: Path) -> tuple[int, int]:
    from PIL import Image

    img = Image.open(io.BytesIO(data)).convert("RGB")
    if img.width > MAX_W:
        img = img.resize((MAX_W, round(img.height * MAX_W / img.width)), Image.LANCZOS)
    img.save(path, "JPEG", quality=86, optimize=True)
    return img.size


def fetch_one(sid: str, photo: dict | None, out: Path, manifest: dict) -> dict | None:
    """The larger copy of one place's photo into out/, its manifest entry added; None when there is none."""
    m = re.search(r"/photo/(\d+)$", (photo or {}).get("source", ""))
    if not photo or not m:
        return None
    if photo["file"] in manifest and (out / photo["file"]).exists():
        return manifest[photo["file"]]
    gid = m[1]
    best, via = None, ""
    for source, fetch in (("geograph-1024", geograph_large), ("commons", commons_copy)):
        data = fetch(gid)
        if size(data)[0] > max(640, size(best)[0]):
            best, via = data, source
        if size(best)[0] >= 1024:
            break
    if best is None:
        print(f"{sid}: no copy over 640 px; the guide's stays")
        return None
    w, h = save(best, out / photo["file"])
    manifest[photo["file"]] = {"w": w, "h": h, "credit": photo["credit"], "licence": photo["licence"],
                               "licence_name": photo.get("licence_name") or "CC BY-SA 2.0", "source": photo["source"],
                               "via": via, "spots": [sid]}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
    print(f"{sid}: {w} x {h} from {via}")
    return manifest[photo["file"]]


def load_manifest(out: Path) -> dict:
    path = out / "manifest.json"
    return json.loads(path.read_text()) if path.exists() else {}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--spots", type=Path, help="one spot id a line; default every place with a photo")
    a = p.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    places = ap.load_places()
    ids = a.spots.read_text().split() if a.spots else sorted(places)
    manifest = load_manifest(a.out)
    for sid in ids:
        if sid in places:
            fetch_one(sid, places[sid].photo, a.out, manifest)
    print(f"{len(manifest)} photos in {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
