"""The frozen candidate of docs/LAKE-ALGAE-WEEKLY-2026-12.md: the weekly "algae likely" line from Sentinel-2.

Pure functions, no I/O beyond reading the parameter file. The parameter file
(data/research/lake_algae_weekly_candidate.v1.json) and this file are hashed in the statement before any 2018 or 2019
outcome is fetched; the score step refuses to run if either hash differs.

For a lake point on day d (May to September):
1. Its scenes are the usable ones (#377's rules: at least 9 core pixels on the tile, at least 80% of them clear) dated
   d - 6 to d (UTC dates), whose reading is not marked low-signal by contract 1.4 (core brightness under 0.015 or
   pixel NDCI spread of 0.1 or more), with a reading.
2. The week's image is the latest such scene; two on that date (two tiles), the one with more clear core pixels, then
   the first item id.
3. No such scene: "no clear image this week". That is missing, never a negative.
4. Otherwise "algae likely" when its reading is at or above the threshold: the NDCI at which model A of #626
   (data/research/satellite/chl_shadow_model.v1.json, fitted on seen 2021-2026 pairs) estimates 20 µg/l of
   chlorophyll. Below it the line says nothing about algae.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import date, timedelta
from pathlib import Path

PARAMS = Path(__file__).resolve().parents[1] / "data" / "research" / "lake_algae_weekly_candidate.v1.json"


def load(path: Path = PARAMS) -> dict:
    p = json.loads(Path(path).read_text())
    a, b = p["model_A"]["a"], p["model_A"]["b"]
    t = (math.log10(p["label_ugl"]) - a) / b
    if abs(t - p["threshold_ndci"]) > 1e-9:
        raise ValueError("threshold_ndci does not follow from model A and label_ugl")
    return p


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def low_signal(brightness, iqr, rule: dict) -> bool:
    """Contract 1.4's mark. A scene with neither measurement cannot be checked and counts as marked."""
    if brightness is None and iqr is None:
        return True
    return bool((brightness is not None and brightness < rule["brightness_below"])
                or (iqr is not None and iqr >= rule["iqr_at_least"]))


def week_image(scenes: list[dict], day: date, params: dict) -> dict | None:
    """The week's image for one point on `day`, or None ("no clear image this week").

    Each scene: {"scene_date": "YYYY-MM-DD", "item_id", "usable": bool, "reading": float | None, "clear_core": int,
    "core_brightness": float | None, "index_iqr": float | None}."""
    lo = day - timedelta(days=params["window_days"] - 1)
    keep = []
    for s in scenes:
        d = date.fromisoformat(s["scene_date"])
        r = s.get("reading")
        if not (lo <= d <= day) or not s.get("usable") or r is None or not math.isfinite(r):
            continue
        if low_signal(s.get("core_brightness"), s.get("index_iqr"), params["low_signal"]):
            continue
        keep.append(s)
    if not keep:
        return None
    latest = max(s["scene_date"] for s in keep)
    same = [s for s in keep if s["scene_date"] == latest]
    same.sort(key=lambda s: (-int(s["clear_core"]), s["item_id"]))
    return same[0]


def flag(image: dict | None, params: dict) -> bool | None:
    """True: "algae likely". False: an image, below the threshold (the line says nothing). None: no clear image."""
    if image is None:
        return None
    return bool(image["reading"] >= params["threshold_ndci"])
