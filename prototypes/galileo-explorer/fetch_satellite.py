"""Fetch one cloud-free Sentinel-2 true-colour image of the Wharfe catchment for the Galileo Explorer.

Research prototype. Reads the "visual" (true colour, 10 m) asset of named Sentinel-2 L2A scenes from the public
Earth Search bucket (e84-earth-search-sentinel-data, Copernicus Sentinel data, free and open licence), reprojects
each onto one longitude/latitude grid over the catchment, keeps the first valid pixel, and writes a PNG plus a JSON
file with the image bounds and the scene list. Only overview levels are read, so a run moves a few megabytes.

Needs rasterio, numpy, pillow and boto3 (not project dependencies):

    python -I prototypes/galileo-explorer/fetch_satellite.py --snapshot prototypes/river-twin/data/wharfe-2026-12-15.json \
      --scenes S2A_T30UWE_20261116T112248_L2A S2A_T30UXE_20261116T112248_L2A S2A_T30UWF_20261116T112248_L2A \
      --out prototypes/galileo-explorer/data/sentinel2-2026-11-16
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import boto3
import numpy as np
import rasterio
from botocore import UNSIGNED
from botocore.config import Config
from PIL import Image
from rasterio.warp import Resampling, reproject

BUCKET = "e84-earth-search-sentinel-data"


def item(s3, name: str) -> dict:
    # S2A_T30UWE_20261116T112248_L2A -> sentinel-2-c1-l2a/30/U/WE/2026/11/<name>/<name>.json
    tile, date = name.split("_")[1], name.split("_")[2]
    key = f"sentinel-2-c1-l2a/{tile[1:3]}/{tile[3]}/{tile[4:6]}/{date[:4]}/{int(date[4:6])}/{name}/{name}.json"
    return json.loads(s3.get_object(Bucket=BUCKET, Key=key)["Body"].read())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--scenes", nargs="+", required=True)
    ap.add_argument("--out", required=True, help="output path without extension")
    ap.add_argument("--width", type=int, default=1600)
    a = ap.parse_args()

    S = json.loads(Path(a.snapshot).read_text())
    lons = [p[0] for p in S["outline"]]
    lats = [p[1] for p in S["outline"]]
    pad = 0.02
    w, e, s, n = min(lons) - pad, max(lons) + pad, min(lats) - pad, max(lats) + pad
    W = a.width
    H = int(round(W * (n - s) / ((e - w) * np.cos(np.radians((n + s) / 2)))))
    dst_tf = rasterio.transform.from_bounds(w, s, e, n, W, H)
    out = np.zeros((3, H, W), dtype=np.uint8)
    s3 = boto3.client("s3", region_name="us-west-2", config=Config(signature_version=UNSIGNED))
    used = []
    for name in a.scenes:
        it = item(s3, name)
        href = it["assets"]["visual"]["href"]
        if href.startswith("s3://"):
            href = "/vsis3/" + href[5:]
        with rasterio.Env(AWS_NO_SIGN_REQUEST="YES", AWS_REGION="us-west-2", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
            with rasterio.open(href) as src:
                # read a decimated copy (about 30 m), enough for a 1600-pixel-wide map of the catchment
                f = 3
                data = src.read(out_shape=(3, src.height // f, src.width // f), resampling=Resampling.average)
                tf = src.transform * src.transform.scale(src.width / data.shape[2], src.height / data.shape[1])
                tmp = np.zeros((3, H, W), dtype=np.uint8)
                for b in range(3):
                    reproject(data[b], tmp[b], src_transform=tf, src_crs=src.crs, dst_transform=dst_tf,
                              dst_crs="EPSG:4326", resampling=Resampling.bilinear, src_nodata=0, dst_nodata=0)
        empty = out.sum(axis=0) == 0
        for b in range(3):
            out[b][empty] = tmp[b][empty]
        p = it["properties"]
        used.append({"id": name, "datetime": p["datetime"], "cloud_cover_pct": round(p.get("eo:cloud_cover", -1), 2),
                     "sun_elevation_deg": round(p.get("view:sun_elevation", -1), 1)})
    Image.fromarray(np.moveaxis(out, 0, -1)).save(a.out + ".jpg", quality=82, optimize=True)
    meta = {"bounds": [w, s, e, n], "width": W, "height": H, "scenes": used, "asset": "visual (true colour, L2A)",
            "source": "Copernicus Sentinel-2 data (ESA), L2A via Earth Search (Element 84) public bucket; free and open "
                      "licence with attribution",
            "covered_pct": round(float((out.sum(axis=0) > 0).mean() * 100), 1)}
    Path(a.out + ".json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
