"""The wind, rain and air forecast as a grid over each region, from the same public files and models as the live hourly
weather (src/dipcast/hourly.py): the Met Office 2 km model, then its 10 km one. No API call. Hours are UTC.

    python scripts/earth/field.py <out folder> <first hour, e.g. 2026-12-22T11:00Z>"""

from __future__ import annotations

import base64
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from regions import REGIONS

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from dipcast import hourly as H  # noqa: E402

HOURS, STEP_KM = 121, 3.5
VARS = {"wind": "wind_speed_10m", "from": "wind_direction_10m", "air": "temperature_2m", "gust": "wind_gusts_10m", "rain": "precipitation"}


def block(bucket, model, var, rows, cols, first, size) -> np.ndarray:
    """(rows, cols, HOURS) of one variable, NaN where the files have nothing."""
    r0, r1, c0, c1 = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
    out = np.full((r1 - r0, c1 - c0, HOURS), np.nan, np.float32)
    for n in range(first // size, (first + HOURS - 1) // size + 1):
        a, b = max(first, n * size), min(first + HOURS, (n + 1) * size)
        try:
            f = bucket.open(f"data/{model}/{var}/chunk_{n}.om")
        except FileNotFoundError:
            continue
        out[..., a - first:b - first] = f[int(r0):int(r1), int(c0):int(c1), int(a - n * size):int(b - n * size)]
    return out[rows - r0, cols - c0]


def region(bucket, meta, box, start) -> dict:
    s, w, n, e = box
    ny = round((n - s) * 111.2 / STEP_KM) + 1
    nx = round((e - w) * 111.2 * np.cos(np.radians((s + n) / 2)) / STEP_KM) + 1
    lat, lon = np.meshgrid(np.linspace(n, s, ny), np.linspace(w, e, nx), indexing="ij")
    near = np.array([H.grid_cell(a, b) for a, b in zip(lat.ravel(), lon.ravel(), strict=True)])
    far = np.array([H.global_cell(a, b) for a, b in zip(lat.ravel(), lon.ravel(), strict=True)])
    jobs = [(k, m, c) for k in VARS for m, c in ((H.UKV, near), (H.GLOBAL, far))]
    with ThreadPoolExecutor(10) as pool:
        got = dict(zip([(k, m) for k, m, _ in jobs], pool.map(lambda j: block(
            bucket, j[1], VARS[j[0]], j[2][:, 0], j[2][:, 1], start + (j[0] in ("gust", "rain")), int(meta[j[1]]["chunk_time_length"])), jobs), strict=True))
    known = np.all([np.isfinite(got[k, H.UKV]).all(axis=0) for k in VARS], axis=0)
    coarse = HOURS if known.all() else int(np.argmin(known))
    v = {k: np.concatenate([got[k, H.UKV][:, :coarse], got[k, H.GLOBAL][:, coarse:]], axis=1) for k in VARS}
    last = np.all([np.isfinite(v[k]).all(axis=0) for k in VARS], axis=0)
    hours = HOURS if last.all() else int(np.argmin(last))
    to = np.radians(v["from"] + 180)
    pack = lambda a, scale, off=0: base64.b64encode(np.clip(np.round(a[:, :hours].T * scale + off), 0, 255).astype(np.uint8).tobytes()).decode()
    return {"nx": nx, "ny": ny, "box": box, "hours": hours, "coarse_from": coarse,
            # one byte a figure, hour by hour: u and v in km/h plus 128, gust in km/h, rain in 0.1 mm (25.5 at most), air in half degrees plus 40
            "u": pack(v["wind"] * 3.6 * np.sin(to), 1, 128), "v": pack(v["wind"] * 3.6 * np.cos(to), 1, 128),
            "gust": pack(v["gust"] * 3.6, 1), "rain": pack(v["rain"], 10), "air": pack(v["air"], 2, 40)}


if __name__ == "__main__":
    folder, start = Path(sys.argv[1]), int(datetime.fromisoformat(sys.argv[2]).timestamp()) // 3600
    folder.mkdir(parents=True, exist_ok=True)
    bucket = H.Bucket(time.monotonic() + 400)
    meta = {m: bucket.meta(m) for m in (H.UKV, H.GLOBAL)}
    iso = lambda t: datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%MZ")
    runs = {"near": iso(meta[H.UKV]["last_run_initialisation_time"]), "later": iso(meta[H.GLOBAL]["last_run_initialisation_time"])}
    for key, reg in REGIONS.items():
        doc = {"start": iso(start * 3600), "runs": runs, "credit": H.CREDIT, **region(bucket, meta, reg["box"], start)}
        (folder / f"{key}-field.json").write_text(json.dumps(doc, separators=(",", ":")))
        print(key, doc["nx"], doc["ny"], doc["hours"], "coarse from", doc["coarse_from"], runs)
