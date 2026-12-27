"""docs/BEACH-RECENT-2026-12.md: the latest clear satellite picture of each beach, in place of the summer one.
Off unless DIPCAST_BEACH_RECENT=1.

Each water that has a picture (data/raw/beach_pictures.json) and a frame (data/research/beach_frames.v1.json) is read
on that same frame, so the ring and the arrows drawn over it stay where they are. A pass is used when the ground round
the beach and nearly all of the frame are clear and it is not hazy. A picture over KEEP_DAYS old is dropped, and the
page goes back to its summer picture.

    beach_recent.py read OUT [--day YYYY-MM-DD] [--only id,id]   as the build does, into a scratch folder

The same public collection, caps and rules of the network as lake_year.py. A first fill takes many days: the waters
with no recent picture are read first, then the oldest.
"""

from __future__ import annotations

import json
import logging
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import lake_satview as sv  # noqa: E402 - also puts the reader's folders on the path
import lake_year as ly  # noqa: E402

log = logging.getLogger(__name__)

ROOT = HERE.parent
FRAMES = ROOT / "data" / "research" / "beach_frames.v1.json"    # make_beach_frames.py
TABLE = ROOT / "data" / "raw" / "beach_pictures.json"
LOOK_BACK_DAYS = 45
KEEP_DAYS = 60
FRESH_DAYS = 10              # a picture this new is not looked past: the reading goes to older ones
FRAME_CLEAR_SHARE = 0.90
NEAR_CLEAR_SHARE = 0.95      # of the ground within NEAR_PX of the beach's ring
NEAR_PX = 40                 # 20 m pixels each way: 800 m
WATER_SCL = 6
QUALITY = 74
TRIES = 40                   # passes looked at for one beach, newest first
MAX_REQUESTS, MAX_BYTES = 3000, 450 * 1024**2
LEDGER_DAYS = 14
MAX_SECONDS = 240            # inside the site build, once a day


def frames(frames_file: Path = FRAMES, table_file: Path = TABLE) -> dict:
    """{water id: its frame and ring}, for the waters that have both."""
    fr = json.loads(frames_file.read_text())["waters"]
    table = json.loads(table_file.read_text())["waters"]
    return {w: fr[w] | {"at": table[w]["at"]} for w in sorted(fr) if w in table}


def footprint(f: dict):
    """A frame's box in longitude and latitude."""
    from pyproj import Transformer
    import shapely
    to = Transformer.from_crs(f["epsg"], 4326, always_xy=True).transform
    return shapely.transform(shapely.box(*f["box"]).segmentize(1000), to, interleaved=False)


def search_area(shapes: list) -> dict:
    """A few loose polygons round every frame: hundreds of boxes are too long a question for the search."""
    import shapely
    loose = shapely.unary_union([s.envelope.buffer(0.15, quad_segs=1) for s in shapes]).simplify(0.05)
    return shapely.geometry.mapping(loose)


def on_tile(item: dict, f: dict) -> bool:
    return item["properties"]["grid:code"] == f["grid"] and sv.epsg_of(item) == f["epsg"]


def judge(scl: np.ndarray, at: list) -> bool:
    """Whether the sky was clear enough: over the frame, and round the ring (`at`, in 10 m pixels)."""
    ok = np.isin(scl, sv.CLEAR + (ly.SNOW_SCL,))
    cx, cy = at[0] // 2, at[1] // 2
    near = ok[max(cy - NEAR_PX, 0):cy + NEAR_PX, max(cx - NEAR_PX, 0):cx + NEAR_PX]
    return float(ok.mean()) >= FRAME_CLEAR_SHARE and bool(near.size) and float(near.mean()) >= NEAR_CLEAR_SHARE


def picture(cogs, item: dict, f: dict, scl: np.ndarray, dest: Path) -> bool:
    """Write the frame's picture. False where it has no data or the ground is hazy (lake_year.HAZE_MAX, the sea left
    out of the count: open water in sunlight is bright and blue without any haze)."""
    from PIL import Image
    asset = item["assets"]["visual"]
    rgb = cogs.window(asset["href"], 0, *sv.box_window(asset["proj:transform"], f["box"]))
    if rgb.ndim != 3 or rgb.shape[2] != 3 or float((rgb.max(axis=2) == 0).mean()) > 0.01:
        return False
    size = (rgb.shape[1], rgb.shape[0])
    at_10m = lambda mask: np.asarray(Image.fromarray(mask.astype(np.uint8)).resize(size, Image.NEAREST)) == 1
    toned = ly.tone(rgb, at_10m(np.isin(scl, ly.LAND_SCL)))
    ground = ~at_10m(scl == WATER_SCL)
    if ground.mean() > 0.05 and ly.haze(toned[ground][None]) > ly.HAZE_MAX:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(toned, "RGB").save(dest, "WEBP", quality=QUALITY, method=6)
    return True


def read_water(cogs, kept: dict, items: list[dict], f: dict, dest: Path, until: float | None = None) -> None:
    """Look for a pass newer than the picture held. `kept` is changed in place; no pass is looked at twice."""
    tried = kept.setdefault("tried", {})
    newer = sorted((i for i in items if i["properties"]["datetime"][:10] > kept.get("date", "")),
                   key=lambda i: (i["properties"]["datetime"], i["id"]), reverse=True)
    for it in newer[:TRIES]:
        if it["id"] in tried:
            continue
        if until is not None and time.monotonic() > until:
            from net import CapReached
            raise CapReached(f"time budget ({MAX_SECONDS} s)")
        day = it["properties"]["datetime"][:10]
        asset = it["assets"]["scl"]
        scl = cogs.window(asset["href"], 0, *sv.box_window(asset["proj:transform"], f["box"]))
        if judge(scl, f["at"]) and picture(cogs, it, f, scl, dest):
            kept["date"] = day
            return
        tried[it["id"]] = day


def in_england(water_id: str) -> bool:
    """England's bathing water ids start with a region code, ukc to ukk; ukl is Wales."""
    return water_id[:3] in {f"uk{c}" for c in "cdefghijk"}


def read_day(today: date, folder: Path, net=None, waters=None) -> dict:
    """Once a UK day. Returns {"day", "waters": {id: {"date"}}, "stopped", "requests", "bytes"}."""
    from net import CapReached, Stop
    day_file, keep_file, img = folder / "day.json", folder / "waters.json", folder / "img"
    if day_file.is_file():
        d = json.loads(day_file.read_text())
        if d.get("day") == today.isoformat():
            return d | {"read": False}
    folder.mkdir(parents=True, exist_ok=True)
    waters = frames() if waters is None else waters
    keep = json.loads(keep_file.read_text()) if keep_file.is_file() else {}
    old = (today - timedelta(days=KEEP_DAYS)).isoformat()
    look = (today - timedelta(days=LOOK_BACK_DAYS)).isoformat()
    for wid, k in keep.items():
        k["tried"] = {s: d for s, d in k.get("tried", {}).items() if d >= look}
        if k.get("date") and (k["date"] < old or not (img / f"{wid}.webp").is_file()):
            del k["date"]
    for f in folder.glob("ledger-*.jsonl"):
        if f.stem.removeprefix("ledger-") < (today - timedelta(days=LEDGER_DAYS)).isoformat():
            f.unlink()
    net = net or sv.capped(folder / f"ledger-{today.isoformat()}.jsonl", MAX_REQUESTS, MAX_BYTES)
    stopped = None
    until = time.monotonic() + MAX_SECONDS
    try:
        shapes = {w: footprint(f) for w, f in waters.items()}
        items = sv.search(net, look, today.isoformat(), search_area(list(shapes.values())))
        items = [i for i in items if (i["properties"].get("eo:cloud_cover") or 0) < sv.SKIP_CLOUD]
        cogs = sv.Cogs(net)
        fresh = (today - timedelta(days=FRESH_DAYS)).isoformat()
        # none yet first, then the oldest; England first among equals
        for wid in sorted(waters, key=lambda w: (keep.get(w, {}).get("date", ""), not in_england(w), w)):
            if keep.get(wid, {}).get("date", "") >= fresh:
                break
            here = [i for i in items if on_tile(i, waters[wid]) and sv.holds(i, shapes[wid])]
            read_water(cogs, keep.setdefault(wid, {}), here, waters[wid], img / f"{wid}.webp", until)
    except (CapReached, Stop) as e:
        stopped = str(e)[:300]
    except Exception as e:  # noqa: BLE001 - a dropped connection or a bad file: keep what was read, and no retry today
        log.warning("recent beach pictures: %s", e)
        stopped = f"{type(e).__name__}: {e}"[:300]
    out = {w: {"date": k["date"]} for w, k in sorted(keep.items()) if w in waters and k.get("date")}
    for f in img.glob("*.webp") if img.is_dir() else []:
        if f.stem not in out:
            f.unlink()
    doc = {"day": today.isoformat(), "waters": out, "stopped": stopped, **net.summary()}
    sv._write(keep_file, keep)
    sv._write(day_file, doc)
    return doc | {"read": True}


def main() -> None:
    a = sys.argv[1:]
    if not a or a[0] != "read":
        raise SystemExit(__doc__)
    day = date.fromisoformat(a[a.index("--day") + 1]) if "--day" in a else date.today()
    waters = None
    if "--only" in a:
        pick = a[a.index("--only") + 1].split(",")
        waters = {w: f for w, f in frames().items() if w in pick}
    doc = read_day(day, Path(a[1]), waters=waters)
    print(json.dumps({k: v for k, v in doc.items() if k != "waters"}))
    for wid, w in doc["waters"].items():
        print(wid, w["date"])


if __name__ == "__main__":
    main()
