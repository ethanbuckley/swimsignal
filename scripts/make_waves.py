"""The daily wave file (docs/WAVES-AHEAD-2026-12.md): one Copernicus Marine request for the wave model's significant
wave height over England, today and the next five UK days, then each point's day figure: the highest hourly value
from 07:00 to 19:00 UK time, rounded to 0.1 m, at the nearest model square with a value at every hour, within 3 km.
Points: data/research/waves/points.v1.json (368 beaches, 36 buoys).

    uvx --with xarray --with netCDF4 python scripts/make_waves.py --out waves.json

Needs the Copernicus Marine login, as scripts/make_sea_temp.py. Self-contained (the Mac job's clone is sparse).
Exit 1, and no file written, if the request fails or fewer than half the beaches get today. No Open-Meteo call.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

REPO = Path(__file__).resolve().parents[1]
POINTS = REPO / "data" / "research" / "waves" / "points.v1.json"
DATASET = "cmems_mod_nws_wav_anfc_1.5km_PT1H-i"
DOI = "https://doi.org/10.48670/moi-00055"
UK = ZoneInfo("Europe/London")
BBOX = {"lat": (49.8, 55.9), "lon": (-6.5, 1.9)}
DAY_HOURS = range(7, 20)
SQUARE_KM = 3.0


def day_figures(times: list[datetime], values: np.ndarray) -> dict[str, float]:
    """{UK day: highest hourly value 07:00-19:00, rounded to 0.1 m}; a day missing any of those hours has none."""
    days: dict[str, list[float]] = {}
    for t, v in zip(times, values, strict=True):
        local = t.astimezone(UK)
        if local.hour in DAY_HOURS and local.minute == 0 and np.isfinite(v):
            days.setdefault(local.date().isoformat(), []).append(float(v))
    return {d: math.floor(max(v) * 10 + 0.5) / 10 for d, v in sorted(days.items()) if len(v) == len(DAY_HOURS)}


def nearest(lat: float, lon: float, glat: np.ndarray, glon: np.ndarray, wet: np.ndarray):
    yy, xx = np.meshgrid(glat, glon, indexing="ij")
    d = np.hypot((yy - lat) * 111.2, (xx - lon) * 111.2 * math.cos(math.radians(lat)))
    d = np.where(wet, d, np.inf)
    i, j = np.unravel_index(np.argmin(d), d.shape)
    return None if d[i, j] > SQUARE_KM else (int(i), int(j), round(float(d[i, j]), 2))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--days", type=int, default=6, help="UK days from today, today included")
    a = ap.parse_args()
    now = datetime.now(UTC)
    today = now.astimezone(UK).date()
    start = datetime(today.year, today.month, today.day, tzinfo=UK).astimezone(UTC)
    end = start + timedelta(days=a.days) - timedelta(hours=1)
    import xarray as xr

    pts = json.loads(POINTS.read_text())
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "vhm0.nc"
        cmd = ["uvx", "copernicusmarine", "subset", "--dataset-id", DATASET, "--variable", "VHM0",
               "--minimum-latitude", str(BBOX["lat"][0]), "--maximum-latitude", str(BBOX["lat"][1]),
               "--minimum-longitude", str(BBOX["lon"][0]), "--maximum-longitude", str(BBOX["lon"][1]),
               "--start-datetime", start.strftime("%Y-%m-%dT%H:%M:%S"),
               "--end-datetime", end.strftime("%Y-%m-%dT%H:%M:%S"),
               "--output-directory", tmp, "--output-filename", f.name]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if not f.exists():
            print(f"subset failed\n{(r.stdout + r.stderr)[-800:]}", file=sys.stderr)
            return 1
        size_mb = f.stat().st_size / 1e6
        with xr.open_dataset(f) as ds:
            arr = ds["VHM0"].to_numpy()
            if arr.ndim == 4:
                arr = arr[:, 0]
            lat, lon = ds["latitude"].to_numpy(), ds["longitude"].to_numpy()
            times = [datetime.fromtimestamp(int(t) / 1e9, UTC)
                     for t in ds["time"].to_numpy().astype("datetime64[ns]").astype("int64")]
    wet = np.isfinite(arr).all(axis=0)
    out = {}
    for kind in ("beaches", "buoys"):
        out[kind], out[f"{kind}_km"] = {}, {}
        for k, (la, lo) in pts[kind].items():
            sq = nearest(la, lo, lat, lon, wet)
            if sq is None:
                continue
            i, j, km = sq
            figs = day_figures(times, arr[:, i, j])
            if figs:
                out[kind][k], out[f"{kind}_km"][k] = figs, km
    have_today = sum(today.isoformat() in v for v in out["beaches"].values())
    if have_today < len(pts["beaches"]) / 2:
        print(f"only {have_today} of {len(pts['beaches'])} beaches have today: no file written", file=sys.stderr)
        return 1
    doc = {"fetched_at": now.isoformat(timespec="seconds"), "dataset": DATASET,
           "credit": f"Generated using E.U. Copernicus Marine Service Information; {DOI}",
           "what": "Each point's highest hourly significant wave height from 07:00 to 19:00 UK time, m, by UK day.",
           **out}
    a.out.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    print(f"waves: {len(out['beaches'])} beaches ({have_today} with today), {len(out['buoys'])} buoys; "
          f"download {size_mb:.0f} MB; file {a.out.stat().st_size / 1e3:.0f} kB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
