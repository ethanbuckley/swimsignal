"""ERA5-Land air temperature, 10 m wind and solar radiation at the 18 lake bathing waters, from the Copernicus CDS
(docs/LAKE-ALGAE-WEATHER-2026-12.md). From this Mac, never from CI. No Open-Meteo request. Outcome-blind: nothing here
reads an EA algae check.

    uv run python scripts/lake_algae_weather/fetch_weather.py --out "$HOME/dipcast-scratch/algae-weather/era5" --dry-run
    uv run --extra era5 --with "cdsapi>=0.7.7" python scripts/lake_algae_weather/fetch_weather.py \
        --out "$HOME/dipcast-scratch/algae-weather/era5"

The same route as #702 (scripts/era5land/fetch.py): dataset reanalysis-era5-land, hourly, NetCDF, one request a month,
a ledger line per request, a month on disk never asked for again, the first failure stops the run. Differences: four
variables instead of rain, a small box around the lakes, and only 15 to 30 April plus May to September of 2020 to
2026 (the checks run 1 May to 30 September; April's second half feeds the days before 1 May). Up to --workers
requests wait in the CDS queue at once.
"""

from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "era5land"))
import era5land_core as core  # noqa: E402
import fetch as e5  # noqa: E402

VARIABLES = ["2m_temperature", "10m_u_component_of_wind", "10m_v_component_of_wind",
             "surface_solar_radiation_downwards"]
# N, W, S, E: every lake bathing water (51.16 to 54.59 N, 3.14 to 0.16 W) with at least one cell of margin.
AREA = (54.7, -3.3, 51.1, -0.1)
SEASONS = range(2020, 2027)
MONTHS = (4, 5, 6, 7, 8, 9)
APRIL_FIRST_DAY = 15
MIN_FREE_BYTES = 2 * 1024 ** 3
MAX_REQUESTS = 50
MAX_GB = 3.0


def plan() -> list[tuple[int, int]]:
    return [(y, m) for y in sorted(SEASONS, reverse=True) for m in MONTHS]


def request(y: int, m: int) -> dict:
    first = APRIL_FIRST_DAY if m == 4 else 1
    return {"variable": VARIABLES, "year": f"{y:04d}", "month": f"{m:02d}",
            "day": [f"{d:02d}" for d in range(first, calendar.monthrange(y, m)[1] + 1)],
            "time": [f"{h:02d}:00" for h in range(24)], "data_format": "netcdf",
            "download_format": "unarchived", "area": list(AREA)}


def target(out: Path, y: int, m: int) -> Path:
    return out / "raw" / f"era5land_wx_{y:04d}-{m:02d}.nc"


def dry_run(out: Path) -> dict:
    rows, cols = core.area_points(AREA)
    p = plan()
    left = [k for k in p if not target(out, *k).exists()]
    hours = sum(len(request(*k)["day"]) * 24 for k in p)
    upper = rows * cols * hours * len(VARIABLES) * 4
    med, worst = 4.4, 22.6   # minutes a request: median and slowest of #702's 177 logged requests
    return {"dataset": core.DATASET, "variables": VARIABLES, "area_N_W_S_E": AREA, "grid_points": rows * cols,
            "requests": len(p), "left": len(left), "fields_per_request_max": 31 * 24 * len(VARIABLES),
            "upper_bound_gb_uncompressed": round(upper / 1e9, 2),
            "hours_one_at_a_time_median_pace": round(len(left) * med / 60, 1),
            "hours_one_at_a_time_slowest_pace": round(len(left) * worst / 60, 1),
            "example_request": request(*p[0])}


def run(out: Path, workers: int) -> int:
    if (problem := core.out_ok(out)):
        print(problem)
        return e5.BAD_OUT
    url, key, where = e5.cds_config()
    if (problem := e5.config_problem(url, key, where)):
        print(problem)
        return e5.NO_KEY
    left = [k for k in plan() if not target(out, *k).exists()]
    if len(left) > MAX_REQUESTS:
        print(f"{len(left)} requests is over the ceiling of {MAX_REQUESTS}.")
        return e5.CEILING
    import cdsapi
    lock, state = Lock(), {"bytes": 0, "failed": False}

    def one(k: tuple[int, int]) -> None:
        y, m = k
        with lock:
            if state["failed"] or state["bytes"] >= MAX_GB * 1e9 or shutil.disk_usage(out).free < MIN_FREE_BYTES:
                return
        req, final = request(y, m), target(out, y, m)
        final.parent.mkdir(parents=True, exist_ok=True)
        part = final.with_name(final.name + ".part")
        part.unlink(missing_ok=True)
        row = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "month": f"{y}-{m:02d}",
               "dataset": core.DATASET, "request": req, "file": str(final.relative_to(out))}
        t0 = time.monotonic()
        try:
            cdsapi.Client(quiet=True).retrieve(core.DATASET, req, str(part))
        except Exception as e:
            outcome, hint = e5.classify(str(e))
            row.update(outcome=outcome, seconds=round(time.monotonic() - t0, 1), bytes=0, error=str(e)[:500])
            with lock:
                state["failed"] = True
                e5._log(out, row)
            part.unlink(missing_ok=True)
            print(f"{y}-{m:02d}: {outcome}. {hint}", flush=True)
            return
        data = part.read_bytes()
        kind = core.file_kind(data[:8])
        row.update(seconds=round(time.monotonic() - t0, 1), bytes=len(data),
                   sha256=hashlib.sha256(data).hexdigest(), kind=kind)
        with lock:
            if kind not in ("netcdf4", "netcdf3", "zip"):
                row["outcome"] = "bad_file"
                state["failed"] = True
                part.unlink(missing_ok=True)
            else:
                part.replace(final)
                row["outcome"] = "ok"
                state["bytes"] += len(data)
            e5._log(out, row)
        print(f"{y}-{m:02d}: {row['outcome']} {len(data) / 1e6:.1f} MB in {row['seconds'] / 60:.1f} min", flush=True)

    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, left))
    left = [k for k in plan() if not target(out, *k).exists()]
    print(f"Left: {len(left)} of {len(plan())}.")
    return e5.FAILED if state["failed"] else (e5.OK if not left else e5.CEILING)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(argv)
    if a.dry_run:
        print(json.dumps(dry_run(a.out), indent=1))
        return e5.OK
    return run(a.out, a.workers)


if __name__ == "__main__":
    sys.exit(main())
