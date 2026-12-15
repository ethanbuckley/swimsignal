"""RIVER-LEVEL-AHEAD: fetch the inputs, with caps, one request in flight, every request logged.

    python scripts/river_level_ahead/fetch.py ea   --out <scratch>/ea   [--max-requests 300] [--max-mb 2000]
    python scripts/river_level_ahead/fetch.py rain --out <scratch>/rain [--max-weight 3000]

Imports nothing from dipcast, so nothing here can write to a shared cache. The gauges are the 45 spot gauges of
the river-rises C3 run (docs/RIVER-RISES-C3-2026-11-frozen.json), each with its EA Hydrology 15-minute level
measure, plus the gauge's own position (docs/RIVER-RISES-SCOPE-2026-10-gauges.csv).

ea:   EA Hydrology API (OGL v3) readings.csv, one calendar year a request (about 35,000 rows, under the documented
      soft limit of 100,000), 2021 to 14 Dec 2026. The EA asks for one request in flight; this waits for each.
rain: Open-Meteo previous-runs API, hourly precipitation and precipitation_previous_day1..4, one cell a request,
      for each 0.1 degree cell at a gauge or in its catchment (the C3 run's radar cells). Cells and years already
      in the shared rain cache (data/cache/rain/leads_<cell>_<year>.parquet) are read from there, read-only; the
      shared files stop on 13 Sep 2026, so 2026 is asked again from 1 Sep 2026 for those. Weight by Open-Meteo's
      rule (5 variables: 0.5 x days / 14 a cell).
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pandas as pd

REPO = Path(__file__).resolve().parents[2]
SHARED_RAIN = Path("/Users/ethanbuckley/Documents/GitHub/dipcast/data/cache/rain")
HY = "https://environment.data.gov.uk/hydrology/id/measures/{m}/readings.csv"
PREV = "https://previous-runs-api.open-meteo.com/v1/forecast"
UA = {"User-Agent": "swimsignal-research (river level ahead)"}
YEARS = [2021, 2022, 2023, 2024, 2025, 2026]
LAST_DAY = "2026-12-14"
IN_FLIGHT = 4   # Open-Meteo answers a year of five variables in about a minute; four at once is ~50 calls a minute
VARS = ["precipitation"] + [f"precipitation_previous_day{k}" for k in (1, 2, 3, 4)]


def gauges() -> pd.DataFrame:
    fz = json.loads((REPO / "docs/RIVER-RISES-C3-2026-11-frozen.json").read_text())
    pos = pd.read_csv(REPO / "docs/RIVER-RISES-SCOPE-2026-10-gauges.csv", dtype={"gauge": str}).set_index("gauge")
    rows = []
    for g in fz["gauges"]:
        p = pos.loc[g["gauge"]]
        rows.append({"gauge": g["gauge"], "label": p["label"], "river": p["river"], "lat": float(p["lat"]),
                     "lon": float(p["lon"]), "low": g["low"], "high": g["high"], "system": g["system"],
                     "spots": p["spots"], "measure": g["hydrology_measure"], "radar_cells": g["radar_cells"]})
    return pd.DataFrame(rows)


def cell_of(lat: float, lon: float) -> str:
    return f"{round(lat, 1) + 0.0:.3f}_{round(lon, 1) + 0.0:.3f}"


def log_request(path: Path, status, nbytes, url: str, note: str = "") -> None:
    with path.open("a") as f:
        f.write(f"{datetime.now(UTC).isoformat(timespec='seconds')}\t{status}\t{nbytes}\t{url}\t{note}\n")


def fetch_ea(out: Path, max_requests: int, max_mb: float) -> None:
    out.mkdir(parents=True, exist_ok=True)
    reqlog, n, mb = out / "requests.tsv", 0, 0.0
    with httpx.Client(headers=UA, timeout=180) as c:
        for g in gauges().itertuples():
            for y in YEARS:
                dest = out / f"{g.gauge}_{y}.parquet"
                if dest.exists():
                    continue
                if n >= max_requests or mb >= max_mb:
                    sys.exit(f"cap reached: {n} requests, {mb:.0f} MB; run again to resume")
                end = f"{y + 1}-01-01" if y < 2026 else "2026-12-15"
                url = HY.format(m=g.measure)
                params = {"mineq-date": f"{y}-01-01", "max-date": end, "_limit": 100000}
                for attempt in range(4):
                    try:
                        r = c.get(url, params=params)
                    except httpx.HTTPError as e:
                        log_request(reqlog, "ERR", 0, str(httpx.URL(url, params=params)), repr(e))
                        n += 1
                        time.sleep(5 * (attempt + 1))
                        continue
                    n += 1
                    mb += len(r.content) / 1e6
                    log_request(reqlog, r.status_code, len(r.content), str(r.url))
                    if r.status_code == 200:
                        break
                    time.sleep(5 * (attempt + 1))
                else:
                    print(f"gave up {g.gauge} {y}", file=sys.stderr)
                    continue
                if r.text.strip():
                    df = pd.read_csv(io.StringIO(r.text), usecols=["dateTime", "value", "quality"], dtype={"quality": str})
                else:   # no readings that year (a gauge opened later or closed): an empty file, so it is not asked again
                    df = pd.DataFrame({"dateTime": pd.Series(dtype=str), "value": pd.Series(dtype=float),
                                       "quality": pd.Series(dtype=str)})
                df["time"] = pd.to_datetime(df["dateTime"], utc=True)
                df[["time", "value", "quality"]].to_parquet(dest, index=False)
                print(f"{g.gauge} {y}: {len(df)} rows, {len(r.content) / 1e6:.1f} MB (total {n} req, {mb:.0f} MB)",
                      flush=True)
    print(f"done: {n} requests, {mb:.0f} MB")


def rain_cells() -> list[str]:
    cells = set()
    for g in gauges().itertuples():
        cells.add(cell_of(g.lat, g.lon))
        cells.update(g.radar_cells)
    return sorted(cells)


def weight(days: int) -> float:
    return max(1.0, 0.5, 0.5 * days / 14)


def fetch_rain(out: Path, max_weight: float) -> None:
    out.mkdir(parents=True, exist_ok=True)
    reqlog = out / "requests.tsv"
    jobs = []   # (cell, year, start, end)
    for cell in rain_cells():
        for y in (2024, 2025, 2026):
            shared = SHARED_RAIN / f"leads_{cell}_{y}.parquet"
            if y < 2026 and shared.exists():
                continue
            start = "2026-09-01" if (y == 2026 and shared.exists()) else f"{y}-01-01"
            end = LAST_DAY if y == 2026 else f"{y}-12-31"
            if (out / f"leads_{cell}_{y}_{start}.parquet").exists():
                continue
            jobs.append((cell, y, start, end))
    need = sum(weight((pd.Timestamp(e) - pd.Timestamp(s)).days + 1) for _, _, s, e in jobs)
    print(f"{len(jobs)} requests to make, weight {need:.0f}", flush=True)
    if need > max_weight:
        sys.exit(f"weight {need:.0f} over the cap {max_weight:.0f}")
    lock = threading.Lock()
    stop = threading.Event()
    done = {"n": 0, "w": 0.0}

    def one(job) -> None:
        cell, y, start, end = job
        if stop.is_set():
            return
        w = weight((pd.Timestamp(end) - pd.Timestamp(start)).days + 1)
        lat, lon = (float(x) for x in cell.split("_"))
        params = {"latitude": f"{lat:.3f}", "longitude": f"{lon:.3f}", "start_date": start, "end_date": end,
                  "hourly": ",".join(VARS), "timezone": "UTC"}
        with httpx.Client(headers=UA, timeout=300) as c:
            for attempt in range(3):
                try:
                    r = c.get(PREV, params=params)
                except httpx.HTTPError as e:
                    log_request(reqlog, "ERR", 0, PREV, f"{cell} {start} {e!r}")
                    time.sleep(15 * (attempt + 1))
                    continue
                with lock:
                    done["n"] += 1
                    done["w"] += w
                log_request(reqlog, r.status_code, len(r.content), PREV, f"{cell} {start}..{end} w={w:.1f}")
                if r.status_code == 200:
                    break
                if r.status_code == 429:
                    stop.set()
                    print("429 from Open-Meteo: stopping", flush=True)
                    return
                time.sleep(15 * (attempt + 1))
            else:
                print(f"gave up {cell} {y}", file=sys.stderr, flush=True)
                return
        h = r.json()["hourly"]
        t = pd.to_datetime(h["time"], utc=True)
        parts = [pd.DataFrame({"time": t, "lead": k, "precip_mm": pd.to_numeric(pd.Series(h[v]), errors="coerce")})
                 for k, v in enumerate(VARS)]
        pd.concat(parts, ignore_index=True).to_parquet(out / f"leads_{cell}_{y}_{start}.parquet", index=False)
        print(f"{cell} {y} from {start}: weight {w:.1f} (spent {done['w']:.0f}, {done['n']} requests)", flush=True)

    with ThreadPoolExecutor(max_workers=IN_FLIGHT) as ex:
        list(ex.map(one, jobs))
    spent, nreq = done["w"], done["n"]
    print(f"done: {nreq} requests, weight {spent:.0f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["ea", "rain"])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--max-requests", type=int, default=300)
    ap.add_argument("--max-mb", type=float, default=2000)
    ap.add_argument("--max-weight", type=float, default=3000)
    a = ap.parse_args()
    fetch_ea(a.out, a.max_requests, a.max_mb) if a.what == "ea" else fetch_rain(a.out, a.max_weight)
