"""data/raw/regional_buoys.json: the regional wave buoys, and for each English and Welsh sea water the nearest by water.

    uv run --with h5py --with scipy python scripts/coast_measured/make_buoys.py --files <folder of station .nc files> \
        --land <world-atlas land-10m.json>

By water, not across land: the buoy nearest St Ives in a straight line is Penzance's, on
the other side of Cornwall.
The land is Natural Earth's 1:10m outline (public domain) on a 500 m grid, so a narrow harbour mouth can be shut and a
distance is good to about a kilometre. Steps go to the 8 neighbours, which makes a path up to 8% too long, never
shorter. A water or buoy the grid puts on land moves to the nearest sea square, at most SNAP_KM away.
"""

import argparse
import json
from pathlib import Path

import h5py
import numpy as np
import pyproj
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

REPO = Path(__file__).resolve().parents[2]
REACH_KM = 25.0     # wavenet.REACH_KM
SNAP_KM = 3.0
STEP = 500.0        # m
BOX = (80_000, -20_000, 680_000, 680_000)     # England and Wales, British National Grid
GRID = pyproj.Transformer.from_crs(4326, 27700, always_xy=True)


def land(path: Path):
    """The TopoJSON land, as one geometry in National Grid metres."""
    t = json.loads(path.read_text())
    sx, sy = t["transform"]["scale"]
    dx, dy = t["transform"]["translate"]
    arcs = [np.cumsum(np.array(a), 0) * (sx, sy) + (dx, dy) for a in t["arcs"]]

    def ring(ix):
        parts = [arcs[i] if i >= 0 else arcs[~i][::-1] for i in ix]
        return np.concatenate([parts[0], *[p[1:] for p in parts[1:]]])
    window, out = shapely.box(-12, 48, 5, 60), []
    for g in t["objects"]["land"]["geometries"]:
        for poly in g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]:
            p = shapely.make_valid(shapely.Polygon(ring(poly[0]), [ring(h) for h in poly[1:]]))
            p = shapely.intersection(p, window)
            if not p.is_empty:
                out.append(p)
    return shapely.transform(shapely.union_all(out), lambda c: np.column_stack(GRID.transform(c[:, 0], c[:, 1])))


def buoys(folder: Path) -> dict:
    out = {}
    for f in sorted(folder.glob("NO_TS_MO_*.nc")):
        with h5py.File(f) as d:
            if "VHM0" not in d:
                continue
            name = d.attrs["platform_name"]
            name = name.decode() if isinstance(name, bytes) else str(name)
            out[f.name.split("_")[3]] = {"name": name[:-10] if name.lower().endswith(" wave buoy") else name, "lat": round(float(d["LATITUDE"][()]), 5),
                                         "lon": round(float(d["LONGITUDE"][()]), 5)}
    return out


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--files", type=Path, required=True)
    a.add_argument("--land", type=Path, required=True)
    a = a.parse_args()
    found = buoys(a.files)
    waters = {k: v[3:5] for k, v in json.loads((REPO / "data/raw/coast_cells.json").read_text())["waters"].items()
              if k.startswith("uk")}
    x, y = np.arange(BOX[0], BOX[2], STEP), np.arange(BOX[1], BOX[3], STEP)
    xx, yy = np.meshgrid(x, y)
    ground = land(a.land)
    shapely.prepare(ground)
    sea = ~shapely.contains_xy(ground, xx, yy)
    n, idx = sea.size, np.arange(sea.size).reshape(sea.shape)
    r, c, w = [], [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        p, q = (np.s_[:-dy or None, max(0, -dx):sea.shape[1] - max(0, dx)], np.s_[dy:, max(0, dx):sea.shape[1] + min(0, dx)])
        ok = sea[p] & sea[q]
        if dx and dy:      # no slipping between two land squares that touch at a corner
            ok &= sea[dy:, max(0, -dx):sea.shape[1] - max(0, dx)] | sea[:-dy, max(0, dx):sea.shape[1] + min(0, dx)]
        r.append(idx[p][ok])
        c.append(idx[q][ok])
        w.append(np.full(ok.sum(), STEP * np.hypot(dx, dy) / 1000))
    graph = coo_matrix((np.concatenate(w), (np.concatenate(r), np.concatenate(c))), shape=(n, n)).tocsr()
    sx, sy, sid = xx[sea], yy[sea], idx[sea]

    def square(lat, lon):
        e, m = GRID.transform(lon, lat)
        d = np.hypot(sx - e, sy - m)
        i = int(d.argmin())
        return (int(sid[i]), d[i] / 1000) if d[i] <= SNAP_KM * 1000 else (None, None)
    codes = list(found)
    at = [square(found[k]["lat"], found[k]["lon"])[0] for k in codes]
    if None in at:
        raise SystemExit("a buoy is on land")
    far = dijkstra(graph, directed=False, indices=at, limit=REACH_KM + SNAP_KM)
    beaches, adrift = {}, []
    for k, (lat, lon) in waters.items():
        s, off = square(lat, lon)
        if s is None:
            adrift.append(k)
            continue
        i = int(far[:, s].argmin())
        if far[i, s] + off <= REACH_KM:
            beaches[k] = [codes[i], round(float(far[i, s] + off), 1)]
    doc = {"schema": "swimsignal.regional-buoys/v1",
           "rule": f"for each English and Welsh sea water, the regional buoy nearest by water, within {REACH_KM:g} km by water",
           "land": "Natural Earth 1:10m (public domain), 500 m grid", "not_placed": adrift, "buoys": found, "beaches": beaches}
    (REPO / "data/raw/regional_buoys.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n")
    print(len(found), "buoys;", len(beaches), "of", len(waters), "waters; on land:", adrift)


if __name__ == "__main__":
    main()
