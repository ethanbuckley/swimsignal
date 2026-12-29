"""docs/LAKE-SPACE-2026-12.md: a lake's year from space, on its place's page. Off unless DIPCAST_LAKE_SPACE=1.

For each lake #964 maps a listed place to, and each further water in data/research/lake_year_outlines.v1.json: one wide Sentinel-2 true-colour picture a month for the last twelve months,
and the newest picture with the lake clear. All pictures of one lake share one frame and one grid, so the page can lay
one over another. They are pictures of a day. Nothing is measured from them.

    lake_year.py read OUT [--day YYYY-MM-DD] [--lakes WB,WB]   as the build does, into a scratch folder

It reads the same public collection as lake_satview.py (Earth Search, sentinel-2-c1-l2a), with its own daily ledger and
caps. A first fill is larger than one day's cap, so it takes several days: what was read is kept, and the next day goes
on from there.
"""

from __future__ import annotations

import json
import logging
import math
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import lake_satview as sv  # noqa: E402 - also puts the reader's folders on the path

log = logging.getLogger(__name__)
OUTLINES = HERE.parent / "data" / "research" / "lake_year_outlines.v1.json"   # make_lake_year_outlines.py

MONTHS = 12                  # this calendar month and the eleven before it
FRAME_ASPECT = 1.5           # width over height, before the tile's edge cuts it
FRAME_MIN_H_M = 4200.0       # a tarn's frame is 6.3 by 4.2 km, so it has its fells round it
FRAME_PAD_M = 600.0
LONG_SIDE_PX = 1600          # the picture's long side at most
THUMB_W = 176
LOOK_BACK_DAYS = 60          # every pass this recent is looked at for the newest picture
TRIES_A_MONTH = 6            # scenes tried for one month, least cloud first
FRAME_CLEAR_SHARE = 0.75     # a month's picture: at least this much of the whole frame clear (the lake itself: 0.90)
SNOW_SCL = 11
GAIN_MAX, GAIN_TO, GAMMA = 3.2, 205.0, 0.88
TONE_PCT = 95                # the clear ground's brightest colour at this percentile goes to GAIN_TO
LAND_SCL = (4, 5)            # vegetation and bare ground: what the brightening is set by, so no cloud sets it
QUALITY, THUMB_QUALITY = 74, 70
# The scene classification calls thin cloud and low winter haze clear. Both turn the ground blue, so a picture with
# this share of its pixels bright and blue is not used (docs/LAKE-SPACE-2026-12.md, "Haze": 0.45 and over was haze on
# every picture looked at, 0.41 and under could be read). Dark water is blue too, and is not counted.
HAZE_MAX = 0.43
HAZE_BRIGHT = 70
TILE_M = 109_800.0           # a Sentinel-2 tile's side
MAX_REQUESTS, MAX_BYTES = 1500, 300 * 1024**2
LEDGER_DAYS = 14
MAX_SECONDS = 240            # the read is inside the site build: no new scene is started after this long


def lakes_to_read(path: Path = OUTLINES):
    """(outlines by key in EPSG:27700, {spot id: key}): #964's lakes, and the further waters of the outlines file
    (small waters and Scottish lochs from OpenStreetMap, and two pins just over 300 m from their lake)."""
    import geopandas as gpd
    import pandas as pd
    import shapely
    polys, spots = sv.picture_lakes()
    if not path.is_file():
        return polys, spots
    doc = json.loads(path.read_text())
    spots = dict(spots)
    if set(doc["wfd"].values()) - set(polys.index):   # a lake no other place is on: its outline from the whole file
        import lake_satellite_temp as sat
        whole = sat.outlines()
        polys = whole.loc[sorted(set(polys.index) | (set(doc["wfd"].values()) & set(whole.index)))]
    spots.update({pid: wb for pid, wb in doc["wfd"].items() if wb in polys.index})
    extra = gpd.GeoDataFrame(
        geometry=[shapely.make_valid(shapely.geometry.shape(w["geometry"])) for w in doc["waters"].values()],
        index=list(doc["waters"]), crs=4326).to_crs(27700)
    for key, w in doc["waters"].items():
        spots.update({pid: key for pid in w["places"]})
    return pd.concat([polys[["geometry"]], extra]), spots


def months_back(today: date, n: int = MONTHS) -> list[str]:
    """'YYYY-MM' for this month and the n - 1 before it, newest first."""
    y, m, out = today.year, today.month, []
    for _ in range(n):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out


def frame_box(b) -> tuple[float, float, float, float]:
    """A landscape frame centred on the outline's box."""
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    h = max(b[3] - b[1] + 2 * FRAME_PAD_M, FRAME_MIN_H_M)
    w = max(h * FRAME_ASPECT, b[2] - b[0] + 2 * FRAME_PAD_M)
    h = max(h, w / FRAME_ASPECT)
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


def tile_extent(item: dict) -> tuple[float, float, float, float]:
    t = item["assets"]["visual"]["proj:transform"]
    return t[2], t[5] - TILE_M, t[2] + TILE_M, t[5]


def clip(a, b):
    return max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])


def choose_frame(items: list[dict], outline_27700) -> dict | None:
    """One tile for the lake: the one whose cut of the frame is largest among those that hold the whole outline."""
    best = None
    for grid in sorted({i["properties"]["grid:code"] for i in items}):
        it = next(i for i in items if i["properties"]["grid:code"] == grid)
        epsg = sv.epsg_of(it)
        o = sv.to_crs(outline_27700, epsg).bounds
        box = clip(frame_box(o), tile_extent(it))
        if not (box[0] <= o[0] and box[1] <= o[1] and box[2] >= o[2] and box[3] >= o[3]):
            continue
        # whole pixels of the 20 m grid, inward, so every scene of this tile gives the same size
        t = it["assets"]["scl"]["proj:transform"]
        box = [t[2] + math.ceil((box[0] - t[2]) / 20) * 20, t[5] - math.floor((t[5] - box[1]) / 20) * 20,
               t[2] + math.floor((box[2] - t[2]) / 20) * 20, t[5] - math.ceil((t[5] - box[3]) / 20) * 20]
        area = (box[2] - box[0]) * (box[3] - box[1])
        if best is None or area > best[0]:
            best = (area, {"grid": grid, "epsg": epsg, "box": box})
    return best[1] if best else None


def tone(rgb: np.ndarray, clear: np.ndarray) -> np.ndarray:
    """Lighten so the clear ground of a low winter sun can be seen. One factor for red, green and blue at each pixel,
    so no colour changes hue."""
    top = rgb.max(axis=2).astype(np.float32)
    sample = top[clear] if clear.sum() > 100 else top.ravel()
    gain = min(GAIN_MAX, max(1.0, GAIN_TO / max(float(np.percentile(sample, TONE_PCT)), 1.0)))
    lut = np.arange(256, dtype=np.float32)
    lut = np.minimum(255.0, 255.0 * (np.minimum(lut * gain, 255.0) / 255.0) ** GAMMA)
    lut[1:] /= np.arange(1, 256, dtype=np.float32)          # the factor for a pixel whose brightest colour is v
    out = rgb.astype(np.float32) * lut[top.astype(np.uint8)][..., None]
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def haze(rgb: np.ndarray) -> float:
    """The share of a picture's pixels that are bright and blue: thin cloud, haze or blue winter shadow."""
    r, g, b = (rgb[..., i].astype(np.int16) for i in range(3))
    return round(float(((b > r + 8) & (b >= g) & (rgb.max(axis=2) >= HAZE_BRIGHT)).mean()), 4)


def clear_enough(pic: dict, img_dir: Path) -> bool:
    """Whether a picture held is free of haze. One read before the rule is judged from its own file, once."""
    if "haze" not in pic:
        from PIL import Image
        pic["haze"] = haze(np.asarray(Image.open(img_dir / pic["img"]).convert("RGB")))
        if "clear" in pic:
            pic["clear"] = round(pic["clear"] * (1 - pic["haze"]), 4)
    return pic["haze"] <= HAZE_MAX


def read_scene(cogs, item: dict, frame: dict, outline_27700) -> dict:
    """The clear shares of one scene: of the lake, and of the whole frame."""
    outline = sv.to_crs(outline_27700, frame["epsg"])
    t = item["assets"]["scl"]["proj:transform"]
    win = sv.box_window(t, frame["box"])
    scl = cogs.window(item["assets"]["scl"]["href"], 0, *win)
    lake, n = sv.clear_share(scl, sv.inside_mask(outline, t, win))
    return {"lake": round(lake, 4), "n": n, "frame": round(float(np.isin(scl, sv.CLEAR + (SNOW_SCL,)).mean()), 4),
            "scl": scl}


def picture(cogs, item: dict, frame: dict, outline_27700, scl: np.ndarray, img_dir: Path, wb: str) -> dict | None:
    """The frame's true-colour picture and its thumbnail. None where the frame has no data, the lake looks bright
    (haze, fog, cloud or ice: lake_satview.py, amendment 1) or the picture is hazy (HAZE_MAX)."""
    from PIL import Image
    box = frame["box"]
    lv = 0
    while max(box[2] - box[0], box[3] - box[1]) / (10.0 * 2**lv) > LONG_SIDE_PX and lv < 5:
        lv += 1
    t = item["assets"]["visual"]["proj:transform"]
    win = sv.box_window(t, box, 2**lv)
    rgb = cogs.window(item["assets"]["visual"]["href"], lv, *win)
    if rgb.ndim != 3 or rgb.shape[2] != 3 or float((rgb.max(axis=2) == 0).mean()) > 0.01:
        return None
    inside = sv.inside_mask(sv.to_crs(outline_27700, frame["epsg"]), t, win, 2**lv)
    if float(np.median(rgb.max(axis=2)[inside])) > sv.LAKE_BRIGHT_MAX:
        return None
    h, w = rgb.shape[:2]
    land = Image.fromarray(np.isin(scl, LAND_SCL).astype(np.uint8)).resize((w, h), Image.NEAREST)
    toned = tone(rgb, np.asarray(land) == 1)
    misty = haze(toned)
    if misty > HAZE_MAX:
        return None
    img = Image.fromarray(toned, "RGB")
    img_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{wb}-{item['id']}"
    img.save(img_dir / f"{stem}.webp", "WEBP", quality=QUALITY, method=6)
    img.resize((THUMB_W, round(THUMB_W * h / w)), Image.LANCZOS).save(img_dir / f"{stem}-s.webp", "WEBP", quality=THUMB_QUALITY, method=6)
    return {"date": item["properties"]["datetime"][:10], "img": f"{stem}.webp", "thumb": f"{stem}-s.webp", "w": w, "h": h, "haze": misty}


def _order(it: dict):
    return (it["properties"].get("eo:cloud_cover") or 0, it["properties"]["datetime"], it["id"])


def read_lake(cogs, lake: dict, items: list[dict], outline_27700, today: date, img_dir: Path, wb: str,
              until: float | None = None) -> None:
    """Fill what one lake lacks. `lake` is kept from day to day and changed in place, so a cap loses nothing.
    `complete` is set once every month has had its turn: the page shows nothing of a lake before that."""
    frame = lake.get("frame") or choose_frame(items, outline_27700)
    if frame is None:
        return
    lake["frame"] = frame
    wanted = months_back(today)
    months, tried = lake.setdefault("months", {}), lake.setdefault("tried", {})
    here = [i for i in items if i["properties"]["grid:code"] == frame["grid"]
            and (i["properties"].get("eo:cloud_cover") or 0) < sv.SKIP_CLOUD]

    # a picture held that turns out hazy is let go, and its scene not tried again
    for key, held in [*months.items(), ("latest", lake.get("latest"))]:
        if not held or not (img_dir / held["img"]).is_file() or clear_enough(held, img_dir):
            continue
        months.pop(key, None) if key != "latest" else lake.pop("latest", None)
        for rec in tried.values():
            if (rec.get("pic") or {}).get("img") == held["img"]:
                del rec["pic"]
                rec["refused"] = True

    def scene(it, need_frame: float) -> dict | None:
        """The picture of a scene that passes, or None. What was seen of each scene is kept, so none is read twice."""
        old = tried.get(it["id"])
        if old is not None:
            if old.get("pic") and (img_dir / old["pic"]["img"]).is_file():
                return old["pic"] if old["frame"] >= need_frame and clear_enough(old["pic"], img_dir) else None
            if old["lake"] < sv.CLEAR_SHARE or old["frame"] < need_frame or old.get("refused"):
                return None
        if until is not None and time.monotonic() > until:
            from net import CapReached
            raise CapReached(f"time budget ({MAX_SECONDS} s)")
        got = read_scene(cogs, it, frame, outline_27700)
        scl = got.pop("scl")
        rec = got | {"date": it["properties"]["datetime"][:10]}
        pic = None
        if rec["n"] >= sv.MIN_INSIDE and rec["lake"] >= sv.CLEAR_SHARE and rec["frame"] >= need_frame:
            pic = picture(cogs, it, frame, outline_27700, scl, img_dir, wb)
            if pic:
                # which recent picture to show first: the share of the whole frame clear, less the hazy share
                pic["clear"] = round(rec["frame"] * (1 - pic["haze"]), 4)
            rec |= {"pic": pic} if pic else {"refused": True}
        tried[it["id"]] = rec
        return pic

    # 1. the newest picture with the lake itself clear, however cloudy the land round it
    have = lake.get("latest")
    if have and not (img_dir / have["img"]).is_file():
        del lake["latest"]
        have = None
    floor = max(have["date"] if have else "", (today - timedelta(days=LOOK_BACK_DAYS)).isoformat())
    for it in sorted(here, key=lambda i: (i["properties"]["datetime"], i["id"]), reverse=True):
        if it["properties"]["datetime"][:10] <= floor:
            break
        pic = scene(it, 0.0)
        if pic:
            lake["latest"] = pic
            break
    # 2. one picture a month, newest month first
    for m in wanted:
        if m in months and (img_dir / months[m]["img"]).is_file():
            continue
        of_month = sorted((i for i in here if i["properties"]["datetime"].startswith(m)), key=_order)
        for it in of_month[:TRIES_A_MONTH]:
            pic = scene(it, FRAME_CLEAR_SHARE)
            if pic:
                months[m] = pic
                break
    for m in [m for m in months if m not in wanted]:
        del months[m]
    lake["complete"] = True
    old = (today - timedelta(days=400)).isoformat()
    lake["tried"] = {k: v for k, v in tried.items() if v["date"] >= old}


def frames_of(lake: dict) -> list[dict]:
    """The pictures the page shows, oldest first, one a date."""
    by = {p["date"]: p for p in (lake.get("months") or {}).values()}
    if lake.get("latest"):
        by[lake["latest"]["date"]] = lake["latest"]
    return [by[d] for d in sorted(by)]


def read_day(today: date, folder: Path, net=None, lakes=None) -> dict:
    """Once a UK day. Returns {"day", "spots": {spot id: wb}, "lakes": {wb: {...}}, "stopped", "requests", "bytes"}."""
    from net import CapReached, Stop
    day_file, keep_file, img_dir = folder / "day.json", folder / "lakes.json", folder / "img"
    if day_file.is_file():
        d = json.loads(day_file.read_text())
        if d.get("day") == today.isoformat():
            return d | {"read": False}
    folder.mkdir(parents=True, exist_ok=True)
    polys, spots = lakes if lakes is not None else lakes_to_read()
    keep = json.loads(keep_file.read_text()) if keep_file.is_file() else {}
    for f in folder.glob("ledger-*.jsonl"):
        if f.stem.removeprefix("ledger-") < (today - timedelta(days=LEDGER_DAYS)).isoformat():
            f.unlink()
    net = net or sv.capped(folder / f"ledger-{today.isoformat()}.jsonl", MAX_REQUESTS, MAX_BYTES)
    polys_ll = polys.to_crs(4326).geometry
    stopped, items = None, []
    until = time.monotonic() + MAX_SECONDS
    try:
        first = date.fromisoformat(months_back(today)[-1] + "-01")
        items = sv.search(net, first.isoformat(), today.isoformat(), sv.search_area(polys_ll, {}, False))
        cogs = sv.Cogs(net)
        # lakes already shown first (a day's update is small), then the unfinished ones, England's WFD lakes before
        # the added waters; a lake is shown only once whole, so each is finished before the next is begun
        order = lambda w: (not keep.get(w, {}).get("complete"), w.startswith("osm-"), w)
        for wb in sorted(polys.index, key=order):
            here = [i for i in items if sv.holds(i, polys_ll[wb])]
            read_lake(cogs, keep.setdefault(wb, {}), here, polys.geometry[wb], today, img_dir, wb, until)
    except (CapReached, Stop) as e:
        stopped = str(e)[:300]
    except Exception as e:  # noqa: BLE001 - a dropped connection or a bad file: keep what was read, and no retry today
        log.warning("lake year from space: %s", e)
        stopped = f"{type(e).__name__}: {e}"[:300]
    out = {}
    for wb in polys.index:
        lake = keep.get(wb, {})
        shown = frames_of(lake)
        if not shown or not lake.get("complete"):
            continue
        newest = shown[-1]["date"]
        dates = {i["properties"]["datetime"][:10] for i in items if sv.holds(i, polys_ll[wb])}
        out[wb] = {"frames": shown, "frame": lake["frame"],
                   # days the satellite passed after the newest picture; left out if the read stopped early, since a
                   # day not looked at is not a cloudy one
                   # (nor if the newest picture is older than the days every pass was looked at)
                   "passes_since": None if stopped or (today - date.fromisoformat(newest)).days > LOOK_BACK_DAYS
                   else len({d for d in dates if d > newest})}
    named = {f[k] for lake in keep.values() for f in frames_of(lake) for k in ("img", "thumb")}   # half-read lakes too
    for f in img_dir.glob("*.webp") if img_dir.is_dir() else []:
        if f.name not in named:
            f.unlink()
    doc = {"day": today.isoformat(), "spots": spots, "lakes": out, "stopped": stopped, **net.summary()}
    sv._write(keep_file, keep)
    sv._write(day_file, doc)
    return doc | {"read": True}


def marker(lon: float, lat: float, frame: dict) -> list[float] | None:
    """Where a place falls in the picture, as shares of its width and height from the top left; None if outside."""
    from pyproj import Transformer
    x, y = Transformer.from_crs(4326, frame["epsg"], always_xy=True).transform(lon, lat)
    x0, y0, x1, y1 = frame["box"]
    fx, fy = (x - x0) / (x1 - x0), (y1 - y) / (y1 - y0)
    return [round(fx, 4), round(fy, 4)] if 0 <= fx <= 1 and 0 <= fy <= 1 else None


def main() -> None:
    a = sys.argv[1:]
    if not a or a[0] != "read":
        raise SystemExit(__doc__)
    day = date.fromisoformat(a[a.index("--day") + 1]) if "--day" in a else date.today()
    lakes = None
    if "--lakes" in a:
        polys, spots = lakes_to_read()
        pick = a[a.index("--lakes") + 1].split(",")
        lakes = polys.loc[pick], {k: v for k, v in spots.items() if v in pick}
    doc = read_day(day, Path(a[1]), lakes=lakes)
    print(json.dumps({k: v for k, v in doc.items() if k != "lakes"}))
    for wb, lake in doc["lakes"].items():
        print(wb, [f["date"] for f in lake["frames"]], lake.get("passes_since"))


if __name__ == "__main__":
    main()
