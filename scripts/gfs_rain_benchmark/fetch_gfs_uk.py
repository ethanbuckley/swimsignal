"""Fetch GFS 0.25 run-total precipitation (APCP 0-f h) over a UK box for given cycles and forecast hours.

NOAA GFS on the AWS open data registry (noaa-gfs-bdp-pds; NODD: open to the public). For each record we read the
.idx and fetch only the APCP "0-f hour acc" record by byte range, decode it, keep lat 48..62, lon -10..4 and drop
the rest. Output: one npz per cycle with acc[f] (mm) on the box, NaN where a record was missing.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import time
from pathlib import Path

import numpy as np
import requests

BASE = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
UA = {"User-Agent": "research-client"}
LAT = np.arange(62.0, 47.99, -0.25)            # GFS rows run north to south
LON = np.arange(-10.0, 4.01, 0.25)
ROWS = ((90 - LAT) / 0.25).round().astype(int)
COLS = (np.mod(LON, 360) / 0.25).round().astype(int)
S = requests.Session()


def get(url, rng=None, tries=6):
    h = dict(UA)
    if rng:
        h["Range"] = f"bytes={rng[0]}-{rng[1]}"
    for i in range(tries):
        try:
            r = S.get(url, headers=h, timeout=60)
            if r.status_code in (200, 206):
                return r.content
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(min(2 ** i, 30))
    return None


def record(day, cyc, f):
    url = f"{BASE}/gfs.{day}/{cyc:02d}/atmos/gfs.t{cyc:02d}z.pgrb2.0p25.f{f:03d}"
    idx = get(url + ".idx")
    if idx is None:
        return None
    lines = idx.decode().strip().split("\n")
    # GFS labels a run total at a whole number of days "0-N day acc" rather than "0-24N hour acc"
    wants = [f":APCP:surface:0-{f} hour acc fcst:"] + ([f":APCP:surface:0-{f // 24} day acc fcst:"] if f % 24 == 0 else [])
    for i, ln in enumerate(lines):
        if any(w in ln for w in wants):
            start = int(ln.split(":")[1])
            end = int(lines[i + 1].split(":")[1]) - 1 if i + 1 < len(lines) else ""
            b = get(url, (start, end))
            if b is None:
                return None
            import pygrib
            g = np.asarray(pygrib.fromstring(b).values, "float32")
            return g[np.ix_(ROWS, COLS)]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles", required=True, help="file of YYYYMMDDHH lines")
    ap.add_argument("--hours", required=True, help="e.g. 1-6 or 1-120,123,126")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=24)
    a = ap.parse_args()
    hours = []
    for part in a.hours.split(","):
        lo, _, hi = part.partition("-")
        hours += list(range(int(lo), int(hi or lo) + 1))
    a.out.mkdir(parents=True, exist_ok=True)
    cycles = [c.strip() for c in open(a.cycles) if c.strip()]
    jobs = [(c, f) for c in cycles if not (a.out / f"{c}.npz").exists() for f in hours]
    print(f"{len(cycles)} cycles, {len(jobs)} records", flush=True)
    res: dict = {}
    t0 = time.time()
    with cf.ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(record, c[:8], int(c[8:]), f): (c, f) for c, f in jobs}
        for n, fu in enumerate(cf.as_completed(futs), 1):
            c, f = futs[fu]
            try:
                v = fu.result()
            except Exception:  # noqa: BLE001 - an unreadable record counts as missing
                v = None
            res.setdefault(c, {})[f] = v
            if len(res[c]) == len(hours):
                acc = np.stack([res[c][h] if res[c][h] is not None else np.full((len(LAT), len(LON)), np.nan, "float32")
                                for h in hours])
                np.savez_compressed(a.out / f"{c}.npz", hours=np.array(hours), acc=acc, lat=LAT, lon=LON,
                                    missing=np.array([h for h in hours if res[c][h] is None]))
                del res[c]
            if n % 1000 == 0:
                print(f"{n}/{len(jobs)} {time.time() - t0:.0f}s", flush=True)
    print(f"done {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
