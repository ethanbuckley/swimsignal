"""docs/LAKE-SATVIEW-2026-12.md: a lake from space on its place's page. Off unless DIPCAST_LAKE_SATVIEW=1.

1. All year: the lake's newest clear Sentinel-2 true-colour image, cropped to its outline's box, as a small WebP.
2. May to September: the weekly "algae likely" call of the frozen candidate that passed on 2018-19
   (docs/LAKE-ALGAE-WEEKLY-2026-12.md; scripts/lake_algae_weekly_candidate.py, unchanged), at the places the Research
   Lab shows it for, on the core masks frozen in data/research/lake_satview_cores.v1.json. Since amendment 2 the page
   no longer shows the week's call (a within-lake claim, not validated); the build still reads and keeps it.
3. Amendment 2: "often appears green", a lake-level fact frozen from the Lab's 2026 season
   (data/research/lake_often_green.v1.json), and for those places the newest usable scene on their core, all year.

    lake_satview.py freeze-cores                 offline, once: the Lab's 2026 masks -> the cores file (private cache)
    lake_satview.py freeze-often                 offline: the Lab's 2026 season (space.json) -> the often-green file
    lake_satview.py read OUT [--day YYYY-MM-DD]  the build's daily read, into a scratch folder (as build_site does)
    lake_satview.py coverage OUT START END       every scene over the outlines, START to END: how often a clear image

Source: Earth Search, sentinel-2-c1-l2a (public, no account): the collection the algae test passed on, so the picture
in season is the image the call reads. Every request goes through net.Capped (hosts listed, no credentials, stop on
429 or 5xx, nothing retried, a ledger a day), with this file's caps.
"""

from __future__ import annotations

import base64
import io
import json
import math
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
for _d in (HERE, HERE / "lake_algae_sat_eval", HERE / "lake_chlorophyll_eval"):
    if str(_d) not in sys.path:
        sys.path.insert(0, str(_d))
import cog  # noqa: E402
import lake_algae_weekly_candidate as cand  # noqa: E402
import protocol as pr  # noqa: E402

CORES = ROOT / "data" / "research" / "lake_satview_cores.v1.json"
OFTEN = ROOT / "data" / "research" / "lake_often_green.v1.json"
LAB_SPACE = ROOT / "prototypes" / "research-lab" / "algae-weather" / "space.json"
SEARCH = "https://earth-search.aws.element84.com/v1/search"
COLLECTION = "sentinel-2-c1-l2a"
PAGE = 250
FIELDS = {"include": ["id", "geometry", "properties.datetime", "properties.eo:cloud_cover", "properties.grid:code",
                      "properties.proj:epsg", "properties.proj:code", "properties.s2:processing_baseline",
                      "assets.scl", "assets.visual", "assets.red", "assets.rededge1"],
          "exclude": ["links"]}

# --- the picture's rules (docs/LAKE-SATVIEW-2026-12.md, section 2), fixed before any read
PICTURE_DAYS = 45            # no picture from an image over 45 days old, image date to the page's day
CLEAR = pr.CLEAR             # #377's clear classes: dark, vegetation, bare, water, unclassified
CLEAR_SHARE = 0.90           # at least 9 in 10 of the 20 m pixels inside the outline clear
MIN_INSIDE = 25              # an outline with fewer 20 m pixels inside is not pictured (1 ha)
SKIP_CLOUD = 98.0            # a scene whose tile is 98% cloud or more is not read
MARGIN_M = 150.0             # around the outline's box
MIN_SIDE_M = 2000.0          # the crop at least this wide and tall, centred on the lake (a 300 m tarn is 30 pixels)
LONG_SIDE_PX = 640           # the picture's long side at most; the overview is the first at or under it
WEBP_QUALITY = 70
# Amendment 1 (run log 2), after the first pictures: the scene classification called valley fog over Brothers Water
# water and dark ground. Open water is dark in the true-colour image, so the lake itself must be too.
LAKE_BRIGHT_MAX = 60         # median over the lake of each pixel's brightest colour (0 to 255), at most
GAIN_MAX, GAIN_TO = 3.0, 220  # one factor for all three colours: the crop's 98th percentile to 220, at most 3 times
# --- the algae call (the frozen candidate; in season only)
SEASON = (5, 6, 7, 8, 9)
# --- "often appears green" (amendment 2, docs/LAKE-SATVIEW-2026-12.md): a lake-level fact, not a within-lake change.
# A place qualifies when at least OFTEN_MIN_CLEAR of its May-September weeks had a clear image and at least
# OFTEN_MIN_SHARE of those weeks' images were at or over the frozen candidate's threshold.
OFTEN_MIN_CLEAR = 6
OFTEN_MIN_SHARE = 1 / 3
# --- the build's read
KEEP_DAYS = 60               # each scene read is kept this long, so none is read twice
LEDGER_DAYS = 14
MAX_REQUESTS, MAX_BYTES = 2000, 250 * 1024**2   # a day's caps
CREDIT = "Contains modified Copernicus Sentinel data {year}"


# ------------------------------------------------------------------ places
def picture_lakes():
    """(outlines by wb_id in EPSG:27700, {spot id: wb_id}): #964's mapping, as #980 uses it."""
    import lake_satellite_temp as sat
    polys = sat.outlines()
    spots = sat.spot_lakes(polys)
    return polys.loc[sorted(set(spots.values()))], spots


def often_green_of(space: dict) -> dict[str, dict]:
    """Each Lab place's season, counted: weeks with a clear image, how many of those were "algae likely", and whether
    that makes it a lake that often appears green. A week with no clear image counts for nothing either way."""
    out = {}
    for p in space.get("places") or []:
        clear = [w for w in p.get("weeks") or [] if w.get("likely") is not None]
        green = sum(1 for w in clear if w["likely"] is True)
        out[p["id"]] = {"name": p.get("name"), "clear_weeks": len(clear), "green_weeks": green,
                        "often": len(clear) >= OFTEN_MIN_CLEAR and green >= OFTEN_MIN_SHARE * len(clear)}
    return dict(sorted(out.items()))


def freeze_often(src: Path = LAB_SPACE, dest: Path = OFTEN) -> dict:
    """The often-green file from the Lab's season file (in the repository, so this needs no private cache)."""
    import hashlib
    space = json.loads(src.read_text())
    doc = {"schema": "swimsignal.lake-often-green", "version": "1.0.0",
           "description": ("Lake places that often appear green in Sentinel-2 imagery: the share of May-September "
                           "weeks with a clear image whose image was at or over the frozen candidate's NDCI threshold. "
                           "A lake-level fact for comparing lakes, not a change within a lake, not chlorophyll, "
                           "not blue-green algae and not toxins."),
           "protocol": "docs/LAKE-SATVIEW-2026-12.md, amendment 2",
           "season": space["season"], "months": [5, 6, 7, 8, 9],
           "source": str(src.relative_to(ROOT)), "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
           "candidate": space["candidate"],
           "rule": {"min_clear_weeks": OFTEN_MIN_CLEAR, "min_green_share": round(OFTEN_MIN_SHARE, 4)},
           "places": often_green_of(space)}
    dest.write_text(json.dumps(doc, indent=1) + "\n")
    return doc


def load_often(path: Path = OFTEN) -> dict[str, dict]:
    """{place id: its counts} for the places that often appear green; {} if the file is missing."""
    if not path.is_file():
        return {}
    doc = json.loads(path.read_text())
    return {k: v | {"season": doc["season"]} for k, v in (doc.get("places") or {}).items() if v.get("often")}


def load_cores(path: Path = CORES) -> dict[str, dict]:
    """{place id: {"lon", "lat", "lake", "tiles": {grid code: bool core mask}}}, the frozen masks."""
    doc = json.loads(Path(path).read_text())
    out = {}
    for pid, p in doc["places"].items():
        tiles = {}
        for t, m in p["tiles"].items():
            bits = np.unpackbits(np.frombuffer(base64.b64decode(m["bits"]), np.uint8))[: m["shape"][0] * m["shape"][1]]
            tiles[t] = bits.reshape(m["shape"]).astype(bool)
        out[pid] = {"lon": p["lon"], "lat": p["lat"], "lake": p.get("lake"), "tiles": tiles}
    return out


def freeze_cores() -> None:
    """The Lab's masks (lake_algae_weekly.season_geometry, its 2026 cache, read only) for each place with a passing
    tile, packed to bits. Run once, offline; the file is committed."""
    import hashlib
    import lake_algae_weekly as wk
    out = wk.PRIVATE / "lake-algae-weekly" / "season-2026"
    places = {}
    for p in wk.lab_places():
        geom = wk.season_geometry(out, p)
        tiles = {}
        for t, g in sorted(geom.items()):
            if g["passes"]:
                c = np.asarray(g["core"], bool)
                tiles[t] = {"shape": list(c.shape), "n_core": int(c.sum()),
                            "bits": base64.b64encode(np.packbits(c.ravel())).decode()}
        if tiles:
            places[p["id"]] = {"name": p["name"], "lake": p["wfd_name"], "wb_id": p["wfd_lake"], "lon": p["lon"],
                               "lat": p["lat"], "tiles": tiles}
    doc = {"schema": "swimsignal.lake-satview-cores", "version": "1.0.0",
           "description": ("Core pixel masks (#377's rule) of the Research Lab's weekly algae line, 2026 season, frozen "
                           "for the place-page line. Each mask is on the 20 m SCL window of radius 1 km around the point "
                           "(stac.window_for), per Sentinel-2 tile."),
           "source": "scripts/lake_algae_weekly.py season_geometry, out=swimsignal-private/lake-algae-weekly/season-2026",
           "candidate": {"code": hashlib.sha256((HERE / "lake_algae_weekly_candidate.py").read_bytes()).hexdigest(),
                         "params": hashlib.sha256(cand.PARAMS.read_bytes()).hexdigest()},
           "places": places}
    CORES.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"{len(places)} places with a passing tile ->", CORES)


# ------------------------------------------------------------------ the network
def capped(ledger: Path | None, max_requests: int = MAX_REQUESTS, max_bytes: int = MAX_BYTES):
    from net import Capped
    return Capped(ledger=ledger, max_requests=max_requests, max_bytes=max_bytes, max_requests_total=max_requests,
                  max_bytes_total=max_bytes)


def search(net, start: str, end: str, geometry: dict) -> list[dict]:
    """Every item intersecting `geometry`, start to end (UTC dates, inclusive), following 'next' links."""
    body = {"collections": [COLLECTION], "intersects": geometry, "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z",
            "limit": PAGE, "fields": FIELDS}
    items, url, method = [], SEARCH, "POST"
    while True:
        page = net.post_json(url, body) if method == "POST" else net.get_json(url)
        items.extend(page.get("features", []))
        nxt = next((link for link in page.get("links", []) if link.get("rel") == "next"), None)
        if not nxt or len(page.get("features", [])) < PAGE:
            break
        url, method = nxt["href"], nxt.get("method", "GET").upper()
        if method == "POST":
            body = {**body, **nxt.get("body", {})} if nxt.get("merge") else nxt.get("body", body)
    return sorted({i["id"]: i for i in items}.values(), key=lambda i: (i["properties"]["datetime"], i["id"]))


def epsg_of(item: dict) -> int:
    p = item["properties"]
    return int(p.get("proj:epsg") or str(p["proj:code"]).split(":")[1])


class Cogs:
    """Each asset's header read once a run (a scene's lakes share its files)."""

    def __init__(self, net):
        self.net, self.open = net, {}

    def window(self, url: str, level: int, r0: int, r1: int, c0: int, c1: int) -> np.ndarray:
        fetch = lambda s, e: self.net.get_range(url, s, e)  # noqa: E731
        key = (url, level)
        if key not in self.open:
            self.open[key] = cog.open_cog(fetch, level)
        return cog.read_window(self.open[key], fetch, r0, r1, c0, c1)


# ------------------------------------------------------------------ 1. the picture
def to_crs(geom, epsg: int):
    import shapely
    from pyproj import Transformer
    tf = Transformer.from_crs(27700, epsg, always_xy=True)
    return shapely.transform(geom, lambda xy: np.column_stack(tf.transform(xy[:, 0], xy[:, 1])))


def box_window(t: list[float], bounds, scale: int = 1) -> tuple[int, int, int, int]:
    """Rows and columns [r0, r1) x [c0, c1) covering `bounds` (x0, y0, x1, y1) on a grid of transform `t`, at an
    overview `scale` times coarser."""
    res = abs(t[0]) * scale
    c0 = int(math.floor((bounds[0] - t[2]) / res))
    c1 = int(math.ceil((bounds[2] - t[2]) / res))
    r0 = int(math.floor((t[5] - bounds[3]) / res))
    r1 = int(math.ceil((t[5] - bounds[1]) / res))
    return r0, r1, c0, c1


def inside_mask(outline, t: list[float], win: tuple[int, int, int, int], scale: int = 1) -> np.ndarray:
    import shapely
    r0, r1, c0, c1 = win
    res = abs(t[0]) * scale
    xs = t[2] + (np.arange(c0, c1) + 0.5) * res
    ys = t[5] - (np.arange(r0, r1) + 0.5) * res
    X, Y = np.meshgrid(xs, ys)
    return shapely.contains_xy(outline, X, Y)


def crop_box(b) -> tuple[float, float, float, float]:
    """The outline's box plus MARGIN_M, widened to MIN_SIDE_M on each axis about its centre."""
    x0, y0, x1, y1 = b[0] - MARGIN_M, b[1] - MARGIN_M, b[2] + MARGIN_M, b[3] + MARGIN_M
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hw, hh = max(x1 - x0, MIN_SIDE_M) / 2, max(y1 - y0, MIN_SIDE_M) / 2
    return cx - hw, cy - hh, cx + hw, cy + hh


def picture_level(long_m: float, levels: int = 5) -> int:
    """The first overview of the 10 m image whose pixels put the crop's long side at or under LONG_SIDE_PX."""
    lv = 0
    while lv < levels and long_m / (10.0 * 2**lv) > LONG_SIDE_PX:
        lv += 1
    return lv


def brighten_gain(bright: np.ndarray) -> float:
    """One factor for R, G and B together, so a low winter sun is visible and the hue stays ESA's."""
    p98 = float(np.percentile(bright, 98))
    return float(min(GAIN_MAX, max(1.0, GAIN_TO / max(p98, 1.0))))


def clear_share(scl: np.ndarray, inside: np.ndarray) -> tuple[float, int]:
    n = int(inside.sum())
    return (float((np.isin(scl, CLEAR) & inside).sum()) / n if n else 0.0), n


def webp(rgb: np.ndarray) -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.fromarray(rgb, "RGB").save(b, "WEBP", quality=WEBP_QUALITY, method=6)
    return b.getvalue()


def read_picture(cogs: Cogs, item: dict, outline_27700, img_dir: Path, wb: str) -> dict:
    """One scene at one lake: the clear share inside the outline (SCL, 20 m); if clear, the true-colour crop of the
    outline's box plus MARGIN_M, from the first overview at or under LONG_SIDE_PX, as a WebP."""
    epsg = epsg_of(item)
    outline = to_crs(outline_27700, epsg)
    bounds = crop_box(outline.bounds)
    rec = {"date": item["properties"]["datetime"][:10], "cc": item["properties"].get("eo:cloud_cover")}
    t20 = item["assets"]["scl"]["proj:transform"]
    w20 = box_window(t20, outline.bounds)
    scl = cogs.window(item["assets"]["scl"]["href"], 0, *w20)
    share, n = clear_share(scl, inside_mask(outline, t20, w20))
    rec |= {"clear_share": round(share, 4), "n_inside": n}
    if n < MIN_INSIDE or share < CLEAR_SHARE:
        return rec | {"ok": False}
    t10 = item["assets"]["visual"]["proj:transform"]
    lv = picture_level(max(bounds[2] - bounds[0], bounds[3] - bounds[1]))
    win = box_window(t10, bounds, 2**lv)
    rgb = cogs.window(item["assets"]["visual"]["href"], lv, *win)
    if rgb.ndim != 3 or rgb.shape[2] != 3:
        return rec | {"ok": False, "why": "not three bands"}
    if float((rgb.max(axis=2) == 0).mean()) > 0.01:   # the scene's edge: no data in the crop
        return rec | {"ok": False, "why": "no data in the crop"}
    bright = rgb.max(axis=2)
    lake = float(np.median(bright[inside_mask(outline, t10, win, 2**lv)]))
    rec["lake_bright"] = lake
    if lake > LAKE_BRIGHT_MAX:
        return rec | {"ok": False, "why": "the lake is bright in the picture: haze, fog, cloud or ice"}
    gain = brighten_gain(bright)
    rgb = np.clip(rgb.astype(float) * gain, 0, 255).astype(np.uint8)
    rec["gain"] = round(gain, 3)
    body = webp(np.ascontiguousarray(rgb))
    img_dir.mkdir(parents=True, exist_ok=True)
    name = f"{wb}-{item['id']}.webp"
    (img_dir / name).write_bytes(body)
    return rec | {"ok": True, "img": name, "w": int(rgb.shape[1]), "h": int(rgb.shape[0]), "level": lv,
                  "img_bytes": len(body)}


def holds(item: dict, geom_ll) -> bool:
    from shapely.geometry import shape
    return shape(item["geometry"]).contains(geom_ll)


# ------------------------------------------------------------------ 2. the algae call
def read_algae_scl(net, item: dict, site: dict) -> dict | None:
    """#377's usable rule on the frozen core of this tile; None where the place has no passing core on it."""
    import stac
    core = site["tiles"].get(item["properties"]["grid:code"])
    if core is None:
        return None
    w, _ = stac.site_scl(net, item, site["lon"], site["lat"])
    if w.shape != core.shape:
        raise ValueError(f"{item['id']}: SCL window {w.shape} does not match the frozen core {core.shape}")
    clear, ok = pr.scene_clear(w, core)
    return {"item_id": item["id"], "tile": item["properties"]["grid:code"], "scene_date": item["properties"]["datetime"][:10],
            "clear_core": clear, "usable": bool(ok), "read": False, "reading": None, "core_brightness": None,
            "index_iqr": None}


def read_algae_bands(net, item: dict, site: dict, rec: dict) -> dict:
    """The scene's reading (median NDCI over clear core pixels) and contract 1.4's two measures, as the Lab's."""
    import stac
    from lake_algae_weekly import scene_values
    w, _ = stac.site_scl(net, item, site["lon"], site["lat"])
    b4, b5 = stac.site_bands(net, item, site["lon"], site["lat"])
    b4 = pr.b4_to_20m(pr.reflectance(b4, item["assets"]["red"]["raster:bands"][0]))
    b5 = pr.reflectance(b5, item["assets"]["rededge1"]["raster:bands"][0])
    return rec | scene_values(w, site["tiles"][rec["tile"]], b4, b5) | {"read": True}


def week_call(scenes: list[dict], day: date, params: dict) -> dict:
    img = cand.week_image([s for s in scenes if s.get("read")], day, params)
    return {"week_to": day.isoformat(), "image": img["scene_date"] if img else None, "likely": cand.flag(img, params),
            "ndci": round(img["reading"], 4) if img else None, "scene": img["item_id"] if img else None}


def in_season(d: date) -> bool:
    return d.month in SEASON


# ------------------------------------------------------------------ the daily read
def _write(f: Path, body) -> None:
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(body, indent=0, sort_keys=True))
    os.replace(tmp, f)


def search_area(polys_ll, cores: dict, with_algae: bool) -> dict:
    """The outlines' boxes, and with the algae call each core place's point (a small box), as one MultiPolygon."""
    from shapely.geometry import MultiPolygon, box, mapping
    parts = [box(*g.bounds) for g in polys_ll]
    if with_algae:
        parts += [box(c["lon"] - 0.002, c["lat"] - 0.002, c["lon"] + 0.002, c["lat"] + 0.002) for c in cores.values()]
    return mapping(MultiPolygon(parts))


def latest_usable(recs: list[dict], today: date) -> str | None:
    """The newest scene date, at most PICTURE_DAYS old, whose core passed #377's usable rule; None if none was read."""
    lo = (today - timedelta(days=PICTURE_DAYS)).isoformat()
    days = [r["scene_date"] for r in recs if r and r.get("usable") and lo <= r["scene_date"] <= today.isoformat()]
    return max(days, default=None)


def read_day(today: date, folder: Path, net=None, lakes=None, cores=None, now_utc=None, often=None) -> dict:
    """The newest clear picture of each lake, and in season each core place's week, read at most once a UK day.

    The first call of the day searches the last PICTURE_DAYS of scenes. Pictures: each lake's scenes newer than its
    newest clear picture are read newest first, and the read stops at the first clear one, so a lake costs one or two
    scenes a day. Algae (May to September): every scene of the last 7 days on a tile with the place's core is checked
    for usable (SCL), then bands are read newest usable first until the week has a reading, as the Lab's run reads.
    Every scene read is kept (cache.json, KEEP_DAYS) so none is read twice. A cap, a 429 or a server error stops the
    read and keeps what was read.

    Amendment 2: for each place in the often-green file, all year, the scenes of the last PICTURE_DAYS on its core
    are checked for usable (SCL only) newest first until one is, so its page can date the latest clear image."""
    from net import CapReached, Stop
    from shapely.geometry import Point
    day_file, cache_file, img_dir = folder / "day.json", folder / "cache.json", folder / "img"
    if day_file.is_file():
        d = json.loads(day_file.read_text())
        if d.get("day") == today.isoformat():
            return d | {"read": False}
    folder.mkdir(parents=True, exist_ok=True)
    polys, spots = lakes if lakes is not None else picture_lakes()
    cores = cores if cores is not None else load_cores()
    often = often if often is not None else load_often()
    dated = {p: c for p, c in cores.items() if p in often}   # places whose latest usable scene is looked for
    params = cand.load()
    season = in_season(today)
    cache = json.loads(cache_file.read_text()) if cache_file.is_file() else {}
    keep = (today - timedelta(days=KEEP_DAYS)).isoformat()
    cache = {k: v for k, v in cache.items() if str(v.get("date") or v.get("scene_date") or "") >= keep}
    for f in folder.glob("ledger-*.jsonl"):
        if f.stem.removeprefix("ledger-") < (today - timedelta(days=LEDGER_DAYS)).isoformat():
            f.unlink()
    net = net or capped(folder / f"ledger-{today.isoformat()}.jsonl")
    polys_ll = polys.to_crs(4326).geometry
    stopped, pictured, algae_read = None, 0, 0
    items: list[dict] = []
    try:
        items = search(net, (today - timedelta(days=PICTURE_DAYS)).isoformat(), today.isoformat(),
                       search_area(polys_ll, cores if season else dated, season or bool(dated)))
        cogs = Cogs(net)
        for wb, outline in polys.geometry.items():
            best = max((v["date"] for k, v in cache.items() if k.startswith("pic|") and k.endswith(f"|{wb}") and v.get("ok")),
                       default="")
            todo = [it for it in items if f"pic|{it['id']}|{wb}" not in cache and it["properties"]["datetime"][:10] > best
                    and (it["properties"].get("eo:cloud_cover") or 0) < SKIP_CLOUD and holds(it, polys_ll[wb])]
            for it in sorted(todo, key=lambda i: (i["properties"]["datetime"], i["id"]), reverse=True):
                rec = read_picture(cogs, it, outline, img_dir, wb)
                cache[f"pic|{it['id']}|{wb}"] = rec
                pictured += 1
                if rec.get("ok"):
                    break
        if season:
            lo = (today - timedelta(days=params["window_days"] - 1)).isoformat()
            for pid, site in sorted(cores.items()):
                pt = Point(site["lon"], site["lat"])
                week = [it for it in items if lo <= it["properties"]["datetime"][:10] <= today.isoformat()
                        and it["properties"]["grid:code"] in site["tiles"] and holds(it, pt)]
                for it in week:
                    k = f"alg|{it['id']}|{pid}"
                    if k not in cache:
                        cache[k] = read_algae_scl(net, it, site)
                        algae_read += 1
                while True:
                    recs = [cache[f"alg|{it['id']}|{pid}"] for it in week]
                    if cand.week_image([r for r in recs if r["read"]], today, params) is not None:
                        break
                    nxt = sorted((r for r in recs if r["usable"] and not r["read"]),
                                 key=lambda r: (r["scene_date"], r["clear_core"]), reverse=True)
                    if not nxt:
                        break
                    it = next(i for i in week if i["id"] == nxt[0]["item_id"])
                    cache[f"alg|{it['id']}|{pid}"] = read_algae_bands(net, it, site, nxt[0])
                    algae_read += 1
        for pid, site in sorted(dated.items()):
            pt = Point(site["lon"], site["lat"])
            near = sorted((it for it in items if it["properties"]["grid:code"] in site["tiles"] and holds(it, pt)
                           and (it["properties"].get("eo:cloud_cover") or 0) < SKIP_CLOUD),
                          key=lambda i: (i["properties"]["datetime"], i["id"]), reverse=True)
            for it in near:
                k = f"alg|{it['id']}|{pid}"
                if k not in cache:
                    cache[k] = read_algae_scl(net, it, site)
                    algae_read += 1
                if cache[k] and cache[k].get("usable"):
                    break
    except (CapReached, Stop) as e:
        stopped = str(e)[:300]
    seen = (now_utc or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    for v in cache.values():
        v.setdefault("first_seen", seen)
    pictures = {}
    for k, v in cache.items():
        if k.startswith("pic|") and v.get("ok"):
            wb = k.split("|")[2]
            old = pictures.get(wb)
            if old is None or (v["date"], v.get("clear_share", 0)) > (old["date"], old.get("clear_share", 0)):
                pictures[wb] = {x: v[x] for x in ("date", "img", "w", "h", "clear_share")} | {"scene": k.split("|")[1]}
    algae = {}
    if season:
        for pid in cores:
            recs = [v for k, v in cache.items() if k.startswith("alg|") and k.endswith(f"|{pid}") and v]
            algae[pid] = week_call(recs, today, params)
    latest = {}
    for pid in dated:
        latest[pid] = latest_usable([v for k, v in cache.items() if k.startswith("alg|") and k.endswith(f"|{pid}")], today)
    # pictures no longer in the cache go
    keep_imgs = {v.get("img") for v in cache.values() if v.get("img")}
    for f in img_dir.glob("*.webp") if img_dir.is_dir() else []:
        if f.name not in keep_imgs:
            f.unlink()
    doc = {"day": today.isoformat(), "spots": spots, "pictures": dict(sorted(pictures.items())),
           "algae": dict(sorted(algae.items())), "latest_usable": dict(sorted(latest.items())), "season": season, "lakes": len(polys), "algae_places": len(cores),
           "scenes": len(items), "pictures_read": pictured, "algae_read": algae_read, "stopped": stopped,
           **net.summary()}
    _write(cache_file, cache)
    _write(day_file, doc)
    return doc | {"read": True}


# ------------------------------------------------------------------ coverage (description, for the record)
def coverage(out: Path, start: str, end: str) -> dict:
    """Every scene over each outline, start to end: the clear share inside the outline (SCL only, no picture), so the
    record can say how often a clear image exists. Scenes at SKIP_CLOUD or more are counted as not clear unread."""
    polys, spots = picture_lakes()
    out.mkdir(parents=True, exist_ok=True)
    net = capped(out / f"ledger-coverage-{start}-{end}.jsonl", 6000, 1024**3)
    polys_ll = polys.to_crs(4326).geometry
    items = search(net, start, end, search_area(polys_ll, {}, False))
    cogs = Cogs(net)
    f = out / f"coverage-{start}-{end}.json"
    rows = json.loads(f.read_text()) if f.is_file() else {}
    from net import CapReached, Stop
    try:
        for wb, outline in polys.geometry.items():
            for it in items:
                k = f"{it['id']}|{wb}"
                if k in rows or not holds(it, polys_ll[wb]):
                    continue
                if (it["properties"].get("eo:cloud_cover") or 0) >= SKIP_CLOUD:
                    rows[k] = {"date": it["properties"]["datetime"][:10], "skipped": True, "ok": False}
                    continue
                epsg = epsg_of(it)
                o = to_crs(outline, epsg)
                t20 = it["assets"]["scl"]["proj:transform"]
                w20 = box_window(t20, o.bounds)
                share, n = clear_share(cogs.window(it["assets"]["scl"]["href"], 0, *w20), inside_mask(o, t20, w20))
                rows[k] = {"date": it["properties"]["datetime"][:10], "clear_share": round(share, 4), "n": n,
                           "ok": n >= MIN_INSIDE and share >= CLEAR_SHARE}
    except (CapReached, Stop) as e:
        print("stopped:", e)
    f.write_text(json.dumps(rows, indent=0, sort_keys=True))
    print("coverage:", len(rows), "scene-lake pairs,", sum(r["ok"] for r in rows.values()), "clear;", net.summary())
    return rows


def main() -> None:
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    if a[0] == "freeze-cores":
        return freeze_cores()
    if a[0] == "freeze-often":
        doc = freeze_often()
        print({k: v for k, v in doc["places"].items() if v["often"]})
        return
    if a[0] == "read":
        day = date.fromisoformat(a[3]) if len(a) > 3 and a[2] == "--day" else date.today()
        doc = read_day(day, Path(a[1]))
        print(json.dumps({k: v for k, v in doc.items() if k not in ("spots",)}, indent=1, default=str))
        return
    if a[0] == "coverage":
        coverage(Path(a[1]), a[2], a[3])
        return
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
