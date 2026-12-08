"""The daily sea temperature file for English beaches (src/dipcast/sea_temp.py): one Copernicus Marine request over
England for today and the next five UK days, then each checked water's square (data/raw/sea_temp_waters.json) as the
UK day's mean of the hourly values. About 36 MB is downloaded to a temporary folder and deleted; the file is about
30 kB.

    uvx --with xarray --with netCDF4 python scripts/make_sea_temp.py --out sea_temp.json

Needs the Copernicus Marine login: ~/.copernicusmarine on a Mac, or COPERNICUSMARINE_SERVICE_USERNAME and
COPERNICUSMARINE_SERVICE_PASSWORD in the environment (a CI runner). Exit 1, and no file written, if the request fails
or fewer than half the waters get today. Makes no Open-Meteo call.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import xarray as xr

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sea_temp", REPO / "src" / "dipcast" / "sea_temp.py")
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)

BBOX = {"lat": (49.8, 55.9), "lon": (-6.5, 1.9)}   # every checked square, with a margin


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--days", type=int, default=6, help="UK days from today, today included")
    a = ap.parse_args()
    now = datetime.now(UTC)
    today = now.astimezone(st.UK).date()
    start = datetime(today.year, today.month, today.day, tzinfo=st.UK).astimezone(UTC)
    end = start + timedelta(days=a.days) - timedelta(hours=1)
    ws = st.waters()
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "sst.nc"
        cmd = ["uvx", "copernicusmarine", "subset", "--dataset-id", st.DATASET, "--variable", "thetao",
               "--minimum-latitude", str(BBOX["lat"][0]), "--maximum-latitude", str(BBOX["lat"][1]),
               "--minimum-longitude", str(BBOX["lon"][0]), "--maximum-longitude", str(BBOX["lon"][1]),
               "--start-datetime", start.strftime("%Y-%m-%dT%H:%M:%S"),
               "--end-datetime", end.strftime("%Y-%m-%dT%H:%M:%S"),
               "--output-directory", tmp, "--output-filename", f.name]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if not f.exists():
            print(f"subset failed\n{(r.stdout + r.stderr)[-800:]}", file=sys.stderr)
            return 1
        with xr.open_dataset(f) as ds:
            da = ds["thetao"]
            if "depth" in da.dims:
                da = da.isel(depth=0)
            lat, lon = ds["latitude"].to_numpy(), ds["longitude"].to_numpy()
            times = [datetime.fromtimestamp(int(t) / 1e9, UTC) for t in ds["time"].to_numpy().astype("datetime64[ns]").astype("int64")]
            # each water's square: the frozen centre, found on this grid to within half a square
            ii = {k: int(np.abs(lat - w["lat"]).argmin()) for k, w in ws.items()}
            jj = {k: int(np.abs(lon - w["lon"]).argmin()) for k, w in ws.items()}
            arr = da.to_numpy()
    sites = {}
    for k in ws:
        i, j = ii[k], jj[k]
        if abs(lat[i] - ws[k]["lat"]) > 0.005 or abs(lon[j] - ws[k]["lon"]) > 0.01:
            continue   # the grid has moved: no value rather than a different square
        means = st.daily_means(times, [None if not np.isfinite(v) else float(v) for v in arr[:, i, j]])
        if means:
            sites[k] = {d: round(v, 2) for d, v in means.items()}
    have_today = sum(today.isoformat() in v for v in sites.values())
    if have_today < len(ws) / 2:
        print(f"only {have_today} of {len(ws)} waters have today: no file written", file=sys.stderr)
        return 1
    doc = {"fetched_at": now.isoformat(timespec="seconds"), "dataset": st.DATASET, "credit": st.CREDIT,
           "what": "Each water's UK-day mean sea surface temperature, °C, at its SEA-TEMP square, unrounded.",
           "sites": sites}
    a.out.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    print(f"{len(sites)} waters, {have_today} with today ({today}); {a.out.stat().st_size / 1e3:.0f} kB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
