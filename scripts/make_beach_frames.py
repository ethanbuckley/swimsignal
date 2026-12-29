"""data/research/beach_frames.v1.json: the ground each beach's satellite picture shows, so a newer picture can take its
place (scripts/beach_recent.py; docs/BEACH-RECENT-2026-12.md).

make_beach_pictures.py moves each frame towards the sea and did not keep where it ended up. This works it out again from
the same scene and the same rule, so the beach's ring and the arrows' places in open water (data/raw/beach_pictures.json)
stay right on a newer picture. Run by hand after make_beach_pictures.py. Needs what that needs (rasterio, pyproj, scipy,
httpx, numpy).

    make_beach_frames.py <index.json>     the site's water/index.json, for each water's point
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import rasterio
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_beach_pictures as m  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "data" / "research" / "beach_frames.v1.json"
ITEM = "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/"


def one(water: str, scene: str, lat: float, lon: float, http: httpx.Client) -> dict:
    r = http.get(ITEM + scene)
    r.raise_for_status()
    f = r.json()
    fr = m.frame(m.classes(f, lat, lon))
    with rasterio.open(f["assets"]["visual"]["href"]) as d:
        x, y = Transformer.from_crs(4326, d.crs, always_xy=True).transform(lon, lat)
        row, col = d.index(x, y)
        x0, y1 = d.transform * (col + fr["dx"] - m.W // 2, row + fr["dy"] - m.H // 2)
        epsg = d.crs.to_epsg()
    return {"grid": "MGRS-" + scene.split("_")[1], "epsg": epsg,
            "box": [round(x0), round(y1 - 10 * m.H), round(x0 + 10 * m.W), round(y1)]}


def main() -> None:
    points = {w[1]: (w[3], w[4]) for w in json.loads(Path(sys.argv[1]).read_text())["waters"]}
    table = json.loads(m.TABLE.read_text())["waters"]
    got, failed = {}, []

    def run(item):
        water, p = item
        for _ in range(3):
            try:
                with rasterio.Env(**m.ENV), httpx.Client(timeout=60) as http:
                    return water, one(water, p["scene"], *points[water], http)
            except Exception as e:  # noqa: BLE001 - one beach must not stop the rest
                err = f"{type(e).__name__}: {e}"
        return water, err

    with ThreadPoolExecutor(10) as pool:
        for water, v in pool.map(run, [(w, p) for w, p in table.items() if w in points]):
            if isinstance(v, str):
                failed.append((water, v))
            else:
                got[water] = v
    doc = {"schema": "swimsignal.beach-frames", "version": "1.0.0",
           "source": "the scenes named in data/raw/beach_pictures.json and make_beach_pictures.frame",
           "waters": dict(sorted(got.items()))}
    OUT.write_text(json.dumps(doc, separators=(",", ":")).replace('},"', '},\n"') + "\n")
    print(len(got), "frames;", len(failed), "failed", failed[:5])


if __name__ == "__main__":
    main()
