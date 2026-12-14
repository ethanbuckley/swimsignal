"""TIDE-TIMES: the Copernicus model's 15-minute sea level in a small box round each site (docs/TIDE-TIMES-2026-12.md).

    uv run python scripts/tide_times/fetch_model.py --out "$HOME/dipcast-scratch/tide-times/model"
    uvx --with xarray --with netCDF4 python scripts/tide_times/unpack.py "$HOME/dipcast-scratch/tide-times/model"

Needs the Copernicus Marine login on this machine (~/.copernicusmarine). One `copernicusmarine subset` a box, at most
two at a time: latitude ±0.03° and longitude ±0.055° round the site (3 km and more each way), `zos` from START to END.
--points takes a JSON file of {id: [lat, lon]} instead of the scored gauges (the beaches, after a pass), with
--end for the fit year alone.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GAUGES = REPO / "docs" / "tide-times" / "gauges.csv"
DATASET = "cmems_mod_nws_phy-ssh_anfc_1.5km-2D_PT15M-i"
START, END = "2024-12-05T00:00:00", "2026-12-04T23:45:00"
DLAT, DLON = 0.03, 0.055


def slug(s: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in s)


def one(out: Path, sid: str, lat: float, lon: float, end: str) -> str:
    f = out / f"ssh_{slug(sid)}.nc"
    if f.exists() or f.with_suffix(".npz").exists():
        return f"{sid}: have"
    cmd = ["uvx", "copernicusmarine", "subset", "--dataset-id", DATASET, "--variable", "zos",
           "--minimum-latitude", f"{lat - DLAT:.4f}", "--maximum-latitude", f"{lat + DLAT:.4f}",
           "--minimum-longitude", f"{lon - DLON:.4f}", "--maximum-longitude", f"{lon + DLON:.4f}",
           "--start-datetime", START, "--end-datetime", end, "--disable-progress-bar",
           "--output-directory", str(out), "--output-filename", f.name]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return f"{sid}: {'ok' if f.exists() else 'FAILED ' + (r.stdout + r.stderr)[-300:]}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--points", type=Path, help="JSON {id: [lat, lon]}; default: the scored gauges")
    ap.add_argument("--end", default=END)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.points:
        pts = {k: (float(v[0]), float(v[1])) for k, v in json.loads(a.points.read_text()).items()}
    else:
        pts = {r["station"]: (float(r["lat"]), float(r["lon"])) for r in csv.DictReader(open(GAUGES)) if r["scored"] == "1"}
    failed = 0
    with ThreadPoolExecutor(max_workers=2) as ex:
        for msg in ex.map(lambda kv: one(a.out, kv[0], *kv[1], a.end), pts.items()):
            failed += "FAILED" in msg
            print(msg, flush=True)
    print(json.dumps({"boxes": len(pts), "failed": failed}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
