"""The dated wave files that WAVES Part 2 reads, made from the Met Office's open archive of its past forecasts
(docs/WAVES-AHEAD-2026-12.md, "Amendment, 25 December 2026"). It replaces the Mac job's dated copies, which were never kept.

    uv run --with h5py --with fsspec --with aiohttp python scripts/waves_check/from_archive.py --first 2026-12-16 --last 2026-12-25 --out DIR

No login, no charge and no Open-Meteo call. The file for day d holds the forecast that started at 00:00 UTC the day before,
which is the newest one a 06:30 job on day d could have had: each run reaches the archive at about 08:00 UTC. Each file
is about 70 MB of reads. The points, squares, hours and rounding are make_waves.py's. A day whose forecast is not in the
archive gets no file, and the script says so and exits 1. Files already in DIR are kept. No buoy reading is opened here.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime, timedelta
from multiprocessing import get_context
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import make_waves as mw  # noqa: E402

ARCHIVE = "https://met-office-nws-ocean-model-data.s3.eu-west-2.amazonaws.com/nws-ocean"
CREDIT = "Contains Met Office data, British Crown copyright, the Met Office, licensed under CC BY-SA 4.0"
DAYS = 6
WORKERS = 6


def url(run: date, day: date) -> str:
    return f"{ARCHIVE}/{run:%Y/%m/%d}/T0000Z/level1_wave_amm15_NWS_WAV_b{run:%Y%m%d}_hi{day:%Y%m%d}.nc"


def read_day(run: date, day: date):
    """(latitudes, longitudes, [times], wave height by hour) for the 13 hours of UK day `day` that count, from `run`."""
    import fsspec
    import h5py
    with fsspec.open(url(run, day), block_size=1 << 20).open() as f, h5py.File(f, "r") as h:
        when = [datetime.fromtimestamp(int(t), UTC) for t in h["time"][:]]
        units = h["time"].attrs["units"]
        if not (units.decode() if isinstance(units, bytes) else str(units)).startswith("seconds since 1970-01-01"):
            raise ValueError(f"the archive's clock has changed: {units}")
        started = datetime.fromtimestamp(int(np.ravel(h["forecast_reference_time"][()])[0]), UTC)
        if started != datetime(run.year, run.month, run.day, tzinfo=UTC):
            raise ValueError(f"the file says its forecast started at {started}")
        v = h["VHM0"]
        keep = [n for n, t in enumerate(when) if (u := t.astimezone(mw.UK)).date() == day and u.hour in mw.DAY_HOURS]
        raw = np.stack([v[n] for n in keep])
        height = np.where(raw == np.ravel(v.attrs["_FillValue"])[0], np.nan, raw * float(np.ravel(v.attrs["scale_factor"])[0]))
        return h["latitude"][:], h["longitude"][:], [when[n] for n in keep], height


def figures(got: list, points: dict) -> dict:
    """make_waves.py's file body from the days read: {"beaches", "beaches_km", "buoys", "buoys_km"}."""
    lat, lon = got[0][0], got[0][1]
    rows, cols = ((ax >= lo) & (ax <= hi) for ax, (lo, hi) in ((lat, mw.BBOX["lat"]), (lon, mw.BBOX["lon"])))
    times = [t for g in got for t in g[2]]
    arr = np.concatenate([g[3][:, rows][:, :, cols] for g in got])
    wet, out = np.isfinite(arr).all(axis=0), {}
    for kind in ("beaches", "buoys"):
        out[kind], out[f"{kind}_km"] = {}, {}
        for k, (la, lo) in points[kind].items():
            sq = mw.nearest(la, lo, lat[rows], lon[cols], wet)
            if sq and (figs := mw.day_figures(times, arr[:, sq[0], sq[1]])):
                out[kind][k], out[f"{kind}_km"][k] = figs, sq[2]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", type=date.fromisoformat, required=True)
    ap.add_argument("--last", type=date.fromisoformat, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    points, missing = json.loads(mw.POINTS.read_text()), []
    with get_context("spawn").Pool(WORKERS) as pool:
        for n in range((a.last - a.first).days + 1):
            issue = a.first + timedelta(days=n)
            run, dest = issue - timedelta(days=1), a.out / f"waves_{issue}.json"
            if dest.exists():
                continue
            try:
                got = pool.starmap(read_day, [(run, issue + timedelta(days=k)) for k in range(DAYS)])
            except (OSError, ValueError, KeyError) as e:
                missing.append(str(issue))
                print(f"{issue}: no file ({type(e).__name__}: {e})", file=sys.stderr)
                continue
            doc = {"issue_day": str(issue), "run": f"{run}T00:00:00+00:00", "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
                   "source": ARCHIVE, "credit": CREDIT,
                   "what": "Each point's highest hourly significant wave height from 07:00 to 19:00 UK time, m, by UK day.",
                   **figures(got, points)}
            part = dest.with_suffix(".part")
            part.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
            part.rename(dest)
            print(f"{issue}: {len(doc['beaches'])} beaches, {len(doc['buoys'])} buoys", flush=True)
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
