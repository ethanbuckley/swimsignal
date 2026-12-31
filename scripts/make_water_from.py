"""One place's page "Where your water comes from": the land that drains to it, its rivers, gauges and storm overflows,
and one past storm as it was recorded (docs/WATER-FROM-2026-12.md). Run by hand, like the other make_ scripts.

    uv run --with rasterio --with pillow python scripts/make_water_from.py PLACE_ID \\
        --from 2026-12-28 --days 3 --network river_network.pkl --state STATE_DIR --dem DEM_DIR --cache CACHE

Writes data/research/water_from/<id>.v1.json and <id>.webp. Inputs: Copernicus DEM GLO-30 tiles (surface heights),
OS Open Rivers (the site's network), Environment Agency level and rain readings (measured), the site's published list
of overflows above the place, and the build's poll history of the companies' feeds (reported). Nothing is modelled
and nothing here says when water from anywhere reaches the place.
"""

from __future__ import annotations

import argparse
import glob
import heapq
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from PIL import Image
from pyproj import Transformer
from rasterio.features import rasterize, shapes
from rasterio.merge import merge
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from shapely.geometry import Point, shape
from shapely.ops import substring

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from upstream_history import build as ub  # noqa: E402
from upstream_history import rules  # noqa: E402

from dipcast import replay  # noqa: E402
from dipcast.network.rivers import RiverNetwork  # noqa: E402
from dipcast.overflow_names import plain_name  # noqa: E402

TO_BNG = Transformer.from_crs(4326, 27700, always_xy=True)
RES = 50.0          # metres per cell of the height grid
W = 1000            # the drawing's own units across


def rain_stations(src) -> list[dict]:
    """EA rain gauges with 15-minute totals, from the flood-monitoring service alone."""
    out = []
    for s in src.json(f"{ub.FLOOD}/id/stations", {"parameter": "rainfall", "_limit": 10000})["items"]:
        ms = [m["@id"].rsplit("/", 1)[-1] for m in s.get("measures") or [] if m.get("period") == 900 and m.get("unitName") == "mm"]
        lat, lon = ub.one(s.get("lat")), ub.one(s.get("long"))
        if ms and isinstance(lat, int | float) and isinstance(lon, int | float):
            out.append({"id": str(ub.one(s.get("stationReference"))), "lat": lat, "lon": lon, "measures": ms[:1]})
    return out


def heights(dem: str, x0, y0, x1, y1):
    srcs = [rasterio.open(p) for p in sorted(glob.glob(f"{dem}/*.tif"))]
    arr, tf = merge(srcs)
    out = np.full((int((y1 - y0) / RES), int((x1 - x0) / RES)), np.nan, "float32")
    dst = from_origin(x0, y1, RES, RES)
    reproject(arr[0], out, src_transform=tf, src_crs=srcs[0].crs, dst_transform=dst, dst_crs="EPSG:27700",
              resampling=Resampling.bilinear, dst_nodata=np.nan)
    return out, dst


def burn(z, tf, links, depth=10.0):
    """Lower the cells under every mapped river by `depth` metres ("stream burning"), so that on flat ground the water
    follows the mapped channel and not a bank, hedge or bridge in the surface model. Every river in the window is cut,
    not only those above the place, so the choice does not favour the answer."""
    cut = rasterize(((g, 1) for g in links.geometry), out_shape=z.shape, transform=tf, all_touched=True, dtype="uint8")
    return np.where(cut == 1, z - depth, z)


def drain(z):
    """Priority-flood (Barnes et al. 2014): cells are taken lowest first from the window's edge inwards, and each cell
    drains to the neighbour that took it. Returns each cell's parent, the order, and how many cells drain through."""
    h, w = z.shape
    ok = np.isfinite(z)
    zz = np.where(ok, z, -10.0).ravel().tolist()
    parent, seen, heap = [-1] * (h * w), bytearray(h * w), []
    edge = ~ok
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    for i in np.flatnonzero(edge).tolist():
        seen[i] = 1
        heap.append((zz[i], i))
    heapq.heapify(heap)
    order = []
    while heap:
        v, i = heapq.heappop(heap)
        order.append(i)
        r, c = divmod(i, w)
        for rr in (r - 1, r, r + 1):
            if not 0 <= rr < h:
                continue
            for cc in (c - 1, c, c + 1):
                j = rr * w + cc
                if 0 <= cc < w and not seen[j]:
                    seen[j], parent[j] = 1, i
                    heapq.heappush(heap, (zz[j] if zz[j] > v else v + 1e-4, j))
    acc = [1] * (h * w)
    for i in reversed(order):
        if parent[i] >= 0:
            acc[parent[i]] += acc[i]
    return parent, order, np.array(acc).reshape(h, w)


def basin(parent, order, acc, tf, x, y, within=200.0):
    """The cells that drain to the biggest channel within `within` metres of a point."""
    c, r, k = int((x - tf.c) / RES), int((tf.f - y) / RES), int(within / RES)
    win = acc[r - k:r + k + 1, c - k:c + k + 1]
    rr, cc = np.unravel_index(np.argmax(win), win.shape)
    inside = bytearray(acc.size)
    inside[(r - k + rr) * acc.shape[1] + (c - k + cc)] = 1
    for i in order:
        if parent[i] >= 0 and inside[parent[i]]:
            inside[i] = 1
    return np.frombuffer(bytes(inside), "uint8").reshape(acc.shape).astype(bool)


def relief(z, mask, path: Path, width=900):
    """Shaded heights: the land that drains to the place in colour, the rest dim."""
    zf = np.where(np.isfinite(z), z, 0)
    gy, gx = np.gradient(zf * 2.2, RES)
    az, alt = np.radians(315), np.radians(45)
    slope, aspect = np.arctan(np.hypot(gx, gy)), np.arctan2(gy, -gx)
    shade = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - np.pi / 2 - aspect), 0, 1)
    lo, hi = np.percentile(zf[mask], [2, 99])
    t = np.clip((zf - lo) / (hi - lo), 0, 1)
    stops = np.array([[14, 52, 56], [28, 82, 70], [86, 108, 76], [150, 138, 100], [206, 196, 170]], float)
    rgb = np.stack([np.interp(t, np.linspace(0, 1, len(stops)), stops[:, i]) for i in range(3)], -1)
    rgb = rgb * (0.45 + 0.75 * shade)[..., None]
    out = np.stack([np.full(z.shape, v, float) for v in (12, 22, 30)], -1) * (0.55 + 0.9 * shade)[..., None]
    rgb = np.where(mask[..., None], rgb, out)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))
    img.resize((width, round(width * img.height / img.width)), Image.LANCZOS).save(path, quality=68, method=6)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("place")
    a.add_argument("--from", dest="start", required=True)
    a.add_argument("--days", type=int, default=3)
    a.add_argument("--network", required=True)
    a.add_argument("--state", required=True)
    a.add_argument("--dem", required=True)
    a.add_argument("--cache", required=True)
    a.add_argument("--gauge", help="the EA station that speaks for the place")
    args = a.parse_args()
    start = datetime.fromisoformat(args.start).replace(tzinfo=UTC)
    hours = args.days * 24
    end = start + timedelta(hours=hours)

    spots = pd.read_csv(REPO / "spots.csv").set_index("id")
    row = spots.loc[args.place].to_dict() | {"id": args.place}
    net = RiverNetwork.load(Path(args.network))
    ab = ub.Above(net, row)
    src = ub.Source(Path(args.cache))
    px, py = TO_BNG.transform(row["lon"], row["lat"])

    # The window of ground: the river links above the place, with room round them for the hills.
    xs = [c[0] for g in ab.links.geometry for c in g.coords] + [px]
    ys = [c[1] for g in ab.links.geometry for c in g.coords] + [py]
    z, tf = heights(args.dem, min(xs) - 9000, min(ys) - 9000, max(xs) + 9000, max(ys) + 9000)
    lo_x, lo_y, hi_x, hi_y = min(xs) - 9000, min(ys) - 9000, max(xs) + 9000, max(ys) + 9000
    parent, order, acc = drain(burn(z, tf, net.links.cx[lo_x:hi_x, lo_y:hi_y]))
    mask = basin(parent, order, acc, tf, px, py)
    r, c = np.nonzero(mask)
    if r.min() <= 1 or c.min() <= 1 or r.max() >= z.shape[0] - 2 or c.max() >= z.shape[1] - 2:
        raise SystemExit("the land that drains here reaches the edge of the window: widen it or add height tiles")
    area = mask.sum() * RES * RES / 1e6
    polys = [shape(g) for g, v in shapes(mask.astype("uint8"), mask=mask, transform=tf, connectivity=8) if v]
    land = max(polys, key=lambda p: p.area).simplify(120)

    # The frame: the basin with a margin, north up.
    bx0, by0, bx1, by1 = land.bounds
    pad = max(bx1 - bx0, by1 - by0) * 0.05
    x0, y0, x1, y1 = bx0 - pad, by0 - pad, bx1 + pad, by1 + pad
    k = W / (x1 - x0)
    at = lambda x, y: [round((x - x0) * k, 1), round((y1 - y) * k, 1)]  # noqa: E731
    xy = lambda lat, lon: at(*TO_BNG.transform(lon, lat))  # noqa: E731
    i0, i1 = int((x0 - tf.c) / RES), int((x1 - tf.c) / RES)
    j0, j1 = int((tf.f - y1) / RES), int((tf.f - y0) / RES)
    out = REPO / "data" / "research" / "water_from"
    out.mkdir(parents=True, exist_ok=True)
    relief(z[j0:j1, i0:i1], mask[j0:j1, i0:i1], out / f"{args.place}.webp")

    # Rivers: every mapped link above the place, its own link cut at the place.
    lines, total = [], 0.0
    geoms = dict(zip(ab.links.index, ab.links.geometry, strict=True))
    if ab.pin.mode == "river" and ab.pin.snap is not None:
        geoms[ab.pin.snap.link_id] = substring(net.links.loc[ab.pin.snap.link_id].geometry, 0, ab.pin.snap.frac, normalized=True)
    for lid, g in geoms.items():
        total += g.length
        up = net.link_upstream_m(lid)
        lines.append({"p": [v for x, y in g.simplify(90).coords for v in at(x, y)],
                      "w": 1 + sum(up >= s for s in (5e3, 20e3, 60e3, 150e3))})

    near = land.buffer(1000)
    inside = lambda s: near.contains(Point(*TO_BNG.transform(s["lon"], s["lat"])))  # noqa: E731
    levels = [s for s in ub.level_stations(src) if inside(s)]
    rains = [s for s in rain_stations(src) if inside(s)]

    def hourly(vals):   # 15-minute readings to one value an hour (the reading on the hour), None where missing
        return [None if (v := vals.get(start + timedelta(hours=h))) is None else round(v, 3) for h in range(hours + 1)]

    gauges = []
    for s in levels:
        got = ub.first_reporting(src, s, start, end)
        ser = hourly(got)
        if sum(v is not None for v in ser) < hours * 0.8:
            continue
        gauges.append({"id": s["id"], "name": s["name"], "river": s["river"], "xy": xy(s["lat"], s["lon"]),
                       "low": s["low"], "high": s["high"], "m": ser, "own": s["id"] == args.gauge})
    rain = []
    raw = {s["id"]: {t: v for t, v in ub.readings(src, s["measures"][0], start, end).items() if start < t <= end} for s in rains}
    low = rules.reads_low(raw)
    for s in rains:
        mm = rules.rain_hours(raw[s["id"]], start, hours)
        if s["id"] in low or sum(v is not None for v in mm) < hours * 0.95:
            continue
        rain.append({"id": s["id"], "xy": xy(s["lat"], s["lon"]), "mm": mm,
                     "total": round(sum(v or 0 for v in mm), 1)})

    # Overflows: the site's own list above the place; what each company's feed said in the window.
    up = json.loads(src.text(f"https://swimsignal.co.uk/data/upstream/{args.place}.json"))["overflows"]
    hist = replay.load_history(Path(args.state) / "live_history.parquet")
    by = replay.group_history(hist, {o["site_id"] for o in up})
    poll = replay.load_poll_log(Path(args.state) / "poll_log.parquet")
    polled = pd.to_datetime(poll["fetched_at"], utc=True).max()
    overflows = []
    for o in up:
        times = sorted(t.to_pydatetime() for t in pd.to_datetime(poll[(poll.company == o["company"]) & (poll.n_rows > 0)]["fetched_at"], utc=True))
        gaps = rules.poll_gaps(times, start - timedelta(days=3), polled.to_pydatetime())
        cur = {**o, "status": o.get("status"), "fetched_at": None}
        h = by.get(o["site_id"], [])
        spans = [rules.spill_span(s, start, end, polled.to_pydatetime())
                 for s in replay.spill_intervals(h, cur, pd.Timestamp(polled), gaps)]
        off = [[max(0, rules.minutes(s["from"], start)), min(hours * 60, rules.minutes(s["to"] or polled, start))]
               for s in replay.offline_spans(h, cur, pd.Timestamp(polled))
               if s["from"] < end and (s["to"] or polled) > start]
        overflows.append({"id": o["site_id"], "name": plain_name(o["site_name"]), "company": o["company"],
                          "km": o["distance_km"], "xy": xy(o["lat"], o["lon"]), "hours_a_year": o.get("spill_hours"),
                          "spills": [s for s in spans if s], "offline": off, "feed": bool(o.get("has_live") and h)})

    ring = [v for p in land.exterior.coords for v in at(*p)]
    doc = {"schema": "swimsignal.water-from", "version": 1, "made": datetime.now(UTC).strftime("%Y-%m-%dT%H:%MZ"),
           "place": {"id": args.place, "name": row["name"], "xy": at(px, py), "lat": row["lat"], "lon": row["lon"]},
           "frame": {"w": W, "h": round((y1 - y0) * k), "per_km": round(k * 1000, 2)},
           "area_km2": round(float(area), 1), "river_km": round(total / 1000),
           "top_m": int(np.nanmax(z[mask])), "place_m": int(z[int((tf.f - py) / RES), int((px - tf.c) / RES)]),
           "land": ring, "rivers": lines,
           "storm": {"from": ub.iso(start), "hours": hours, "gauges": gauges, "rain": rain},
           "overflows": sorted(overflows, key=lambda o: o["km"])}
    (out / f"{args.place}.v1.json").write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    print(f"{area:.0f} km2, {total / 1000:.0f} km of river, {len(gauges)} level and {len(rain)} rain gauges, "
          f"{len(overflows)} overflows, {sum(bool(o['spills']) for o in overflows)} spilled")


if __name__ == "__main__":
    main()
