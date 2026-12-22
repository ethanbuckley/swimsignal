"""Fetch the site's own published files for the three regions: the same files the live pages load.

    python scripts/earth/live_files.py <folder>"""

import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from regions import REGIONS, inside

SITE, out = "https://swimsignal.co.uk/", Path(sys.argv[1])
http = httpx.Client(timeout=60, transport=httpx.HTTPTransport(retries=2))


def get(path: str, to: str) -> None:
    r = http.get(SITE + path)
    if r.status_code == 404:
        return
    r.raise_for_status()
    (out / to).parent.mkdir(parents=True, exist_ok=True)
    (out / to).write_bytes(r.content)


get("data/spots-lite.json", "lite.json")
jobs = [("data/coastal.json", "coastal.json"), ("preview/hero-photos.json", "hero.json")]
tile = lambda la, lo: (int((lo + 180) / 360 * 1024), int((1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * 1024))
for reg in REGIONS.values():
    s, w, n, e = reg["box"]
    (x0, y0), (x1, y1) = tile(n, w), tile(s, e)
    jobs += [(f"data/overflows/{x}-{y}.json",) * 2 for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
    for p in json.loads((out / "lite.json").read_text())["spots"]:
        if inside(reg["box"], p["lat"], p["lon"]):
            jobs += [(f"data/spot/{p['id']}-trace.json",) * 2, (f"data/hourly/{p['id']}.json",) * 2]
            if p.get("lake_satview"):
                jobs.append((p["lake_satview"]["img"],) * 2)
jobs = [(a, b.removeprefix("data/")) for a, b in dict.fromkeys(jobs)]
with ThreadPoolExecutor(8) as pool:
    list(pool.map(lambda j: get(*j), jobs))
print(len(jobs), "files")
