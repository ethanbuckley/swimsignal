"""TIDE-TIMES: choose each site's model square and fit `tide-v1` on the fit year, then freeze
(docs/TIDE-TIMES-2026-12.md). Reads the model boxes only; no gauge reading.

    uv run python scripts/tide_times/fit.py freeze --model "$HOME/dipcast-scratch/tide-times/model" \
        --static "$HOME/dipcast-scratch/tide-times/meta/static_deptho.npz"

Writes data/research/tide_times/frozen.v1.json and prints its SHA-256. `squares` (the same rule, any points) is the
part the beaches use after a pass: scripts/tide_times/make_tide_times.py.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
from dipcast import tide_times as tt  # noqa: E402

GAUGES = REPO / "docs" / "tide-times" / "gauges.csv"
FROZEN = REPO / "data" / "research" / "tide_times" / "frozen.v1.json"
FIT0, FIT1 = np.datetime64("2024-12-05T00:00:00"), np.datetime64("2025-12-05T00:00:00")
STEPS = 365 * 96                  # 15-minute steps in the fit year
MAX_KM, DRY_MARGIN, LAND_FILL = 3.0, 0.5, 21.202


def slug(s: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in s)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Depth:
    """The static grid's depth below the geoid at the nearest grid point; None on land."""

    def __init__(self, path: Path):
        st = np.load(path)
        self.d, self.lat, self.lon = st["deptho"], st["latitude"], st["longitude"]

    def at(self, lat: float, lon: float):
        i, j = int(np.abs(self.lat - lat).argmin()), int(np.abs(self.lon - lon).argmin())
        v = float(self.d[i, j])
        return None if abs(v - LAND_FILL) < 1e-3 else v


def square(box: dict, lat: float, lon: float, depth: Depth) -> dict | None:
    """The statement's rule: the nearest square within MAX_KM whose sea level is present at every step of the fit
    year and whose lowest fit-year value stays more than DRY_MARGIN above minus its depth. Returns its index, place,
    distance and depth, or None."""
    t = box["time"]
    fy = (t >= FIT0) & (t < FIT1)
    if fy.sum() != STEPS:
        raise SystemExit(f"fit year has {fy.sum()} steps, not {STEPS}")
    z = box["zos"][fy]
    glat, glon = np.meshgrid(box["latitude"], box["longitude"], indexing="ij")
    km = np.hypot((glat - lat) * 111.2, (glon - lon) * 111.2 * math.cos(math.radians(lat)))
    best = None
    for i, j in zip(*np.unravel_index(np.argsort(km, axis=None), km.shape), strict=True):
        if km[i, j] > MAX_KM:
            break
        col = z[:, i, j]
        d = depth.at(float(glat[i, j]), float(glon[i, j]))
        if d is None or not np.isfinite(col).all() or col.min() <= -d + DRY_MARGIN:
            continue
        best = {"i": int(i), "j": int(j), "lat": round(float(glat[i, j]), 5), "lon": round(float(glon[i, j]), 5),
                "km": round(float(km[i, j]), 2), "depth": round(d, 1)}
        break
    return best


def fit_square(box: dict, sq: dict) -> tuple[np.ndarray, dict]:
    t = box["time"]
    fy = (t >= FIT0) & (t < FIT1)
    s, z = tt.unix(t), box["zos"][:, sq["i"], sq["j"]].astype(float)
    coef = tt.fit(s[fy], z[fy])
    res = z[fy] - tt.level(coef, s[fy])
    later = (t >= FIT1) & np.isfinite(z)
    info = {"fit_rmse": round(float(np.sqrt(np.mean(res ** 2))), 3)}
    if later.any():     # the model's own later sea level (weather and all): how much the fitted tide explains of it
        r = z[later] - tt.level(coef, s[later])
        info["later_model_r2"] = round(float(1 - np.var(r) / np.var(z[later])), 4)
        info["later_model_rmse"] = round(float(np.sqrt(np.mean(r ** 2))), 3)
    return coef, info


def do_freeze(a) -> int:
    depth = Depth(a.static)
    sites, none, boxes = {}, [], {}
    for r in csv.DictReader(open(GAUGES)):
        if r["scored"] != "1":
            continue
        f = a.model / f"ssh_{slug(r['station'])}.npz"
        if not f.exists():
            raise SystemExit(f"{f.name}: missing")
        box = dict(np.load(f))
        sq = square(box, float(r["lat"]), float(r["lon"]), depth)
        boxes[r["station"]] = sha(f)
        if sq is None:
            none.append(r["station"])
            continue
        coef, info = fit_square(box, sq)
        sites[r["station"]] = {"network": r["network"], "label": r["label"], "lat": float(r["lat"]),
                               "lon": float(r["lon"]), "square": sq, **info, "m2": round(tt.amplitude(coef, "M2"), 3),
                               "coef": [round(float(c), 5) for c in coef]}
    doc = {"method": "tide-v1", "statement": "docs/TIDE-TIMES-2026-12.md",
           "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "tide_times_py_sha256": sha(REPO / "src" / "dipcast" / "tide_times.py"),
           "fit_year_utc": [str(FIT0), str(FIT1)], "t0": tt.T0, "waves": tt.WAVES,
           "rule": {"max_km": MAX_KM, "dry_margin_m": DRY_MARGIN},
           "source": "Copernicus Marine cmems_mod_nws_phy-ssh_anfc_1.5km-2D_PT15M-i (zos), DOI 10.48670/moi-00054",
           "box_sha256": boxes, "no_square": none, "sites": sites}
    FROZEN.parent.mkdir(parents=True, exist_ok=True)
    FROZEN.write_text(json.dumps(doc, indent=1) + "\n")
    net = {}
    for s in sites.values():
        net[s["network"]] = net.get(s["network"], 0) + 1
    r2 = [s["later_model_r2"] for s in sites.values() if "later_model_r2" in s]
    print(json.dumps({"fitted": len(sites), "by_network": net, "no_square": none,
                      "later_model_r2_median": float(np.median(r2)) if r2 else None,
                      "frozen_sha256": sha(FROZEN)}, indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("freeze")
    f.add_argument("--model", type=Path, required=True)
    f.add_argument("--static", type=Path, required=True)
    a = ap.parse_args()
    return do_freeze(a)


if __name__ == "__main__":
    raise SystemExit(main())
