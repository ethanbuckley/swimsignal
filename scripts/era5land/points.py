"""ERA5-Land hourly rain at the places' own 0.1 degree squares, from the CDS point time-series product
(docs/ERA5-LAND-POINT-NORM-2026-12.md). For a long 7-day rain norm (1991 to 2020) per place. From this Mac, never from
CI. It sends no Open-Meteo request.

    python scripts/era5land/points.py --out "$HOME/dipcast-scratch/era5land-points" --dry-run
    uv run --extra era5 --with "cdsapi>=0.7.7" python scripts/era5land/points.py --out "$HOME/dipcast-scratch/era5land-points"
    python scripts/era5land/points.py --out "$HOME/dipcast-scratch/era5land-points" --status
    python scripts/era5land/points.py --out "$HOME/dipcast-scratch/era5land-points" --convert

What it asks for: dataset reanalysis-era5-land-timeseries, variable total_precipitation, every hour, as CSV, one
request per square, from 1 January 1991 to the end date (default: 6 days ago, so the years after 2020 overlap the
live rain and the EA gauges for the check). The CDS picks the nearest 0.1 degree grid point to the location asked for.

The rules are fetch.py's:
  * --dry-run and --status send nothing and need no CDS key. Without a key (~/.cdsapirc, or CDSAPI_URL and
    CDSAPI_KEY) the run stops before any request and says what to make. The key is never printed.
  * A square whose file is on disk is never asked for again, so the same command resumes. Files are written as .part
    and renamed only when whole.
  * The first failure stops the run (a missing licence fails every square alike).
  * Ceilings: --max-requests, --max-gb, --max-hours, and 2 GB of free disk kept.
  * Every request is one line of <out>/ledger.jsonl.
  * --out must not be inside a data/cache folder.

--convert reads the downloaded files and writes <out>/cache/rain/archive_<lat>_<lon>_<year>.parquet, the cached
files' four columns, plus POINTS_MANIFEST.json. The product's precipitation is stated as de-accumulated to hourly
(the product user guide); the converter checks that and stops if the series looks like a running total instead.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import shutil
import sys
import time
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import era5land_core as core  # noqa: E402
import fetch  # noqa: E402

DATASET = "reanalysis-era5-land-timeseries"
VARIABLE = "total_precipitation"
FIRST_DAY = "1991-01-01"
LAG_DAYS = 6                     # the product runs about 5 days behind
OK, NO_KEY, FAILED, CEILING, BAD_OUT = fetch.OK, fetch.NO_KEY, fetch.FAILED, fetch.CEILING, fetch.BAD_OUT
DEFAULT_MAX_REQUESTS = 150
DEFAULT_MAX_GB = 5.0
DEFAULT_MAX_HOURS = 12.0
# Per square, 1991 to 2026 is about 315,000 hours. Not measured: the first file gives the real size and time.
ASSUMED_MB_PER_SQUARE = (3.0, 15.0)
ASSUMED_MINUTES = (1.0, 10.0)
# A running total falls only when it restarts at 01 UTC. A per-hour series falls at any hour.
ACCUMULATED_SHARE = 0.9
MIN_FALLS = 50
SPOT_FILES = ("spots.csv", "spots-osm.csv")


# ------------------------------------------------------------------ the squares
def place_squares(files: tuple[Path, ...] | None = None) -> pd.DataFrame:
    """One row a 0.1 degree square holding a listed place: cell_lat, cell_lon, key and the place ids in it."""
    files = files or tuple(ROOT / f for f in SPOT_FILES)
    rows = []
    for f in files:
        with open(f, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                lat, lon = float(r["lat"]), float(r["lon"])
                rows.append({"id": r["id"], "cell_lat": float(core.snap(lat)), "cell_lon": float(core.snap(lon))})
    df = pd.DataFrame(rows)
    g = df.groupby(["cell_lat", "cell_lon"])["id"].apply(lambda s: sorted(s)).reset_index(name="places")
    g["key"] = [core.cell_key(a, b) for a, b in zip(g.cell_lat, g.cell_lon)]
    return g.sort_values("key").reset_index(drop=True)


def default_end(today: date) -> str:
    return (today - timedelta(days=LAG_DAYS)).isoformat()


def point_request(lat: float, lon: float, start: str, end: str) -> dict:
    """The CDS request for one square. Keys as the time-series products take them (location, date range, CSV); the
    first real request confirms them, and a refusal stops the run with the CDS's message."""
    return {"variable": [VARIABLE], "location": {"longitude": round(lon, 3), "latitude": round(lat, 3)},
            "date": [f"{start}/{end}"], "data_format": "csv"}


def raw_file(out: Path, key: str) -> Path:
    return out / "raw" / f"era5land_point_{key}.csv"


def todo(out: Path, squares: pd.DataFrame) -> pd.DataFrame:
    return squares[[not raw_file(out, k).exists() for k in squares.key]]


def dry_run(out: Path | None, squares: pd.DataFrame, start: str, end: str) -> dict:
    left = todo(out, squares) if out is not None else squares
    lo, hi = ASSUMED_MINUTES
    mlo, mhi = ASSUMED_MB_PER_SQUARE
    first = left.iloc[0] if len(left) else squares.iloc[0]
    return {"dataset": DATASET, "variable": VARIABLE, "first_day": start, "last_day": end,
            "squares": len(squares), "places": int(sum(len(p) for p in squares.places)),
            "on_disk": len(squares) - len(left), "requests_left": len(left),
            "assumed_mb_per_square": [mlo, mhi], "gb_left": [round(len(left) * mlo / 1e3, 2), round(len(left) * mhi / 1e3, 2)],
            "assumed_minutes_per_request": [lo, hi],
            "hours_one_at_a_time": [round(len(left) * lo / 60, 1), round(len(left) * hi / 60, 1)],
            "open_meteo_calls": 0,
            "example_request": point_request(first.cell_lat, first.cell_lon, start, end)}


def status(out: Path, squares: pd.DataFrame) -> dict:
    left = todo(out, squares)
    rows = fetch.ledger_rows(out)
    ok = [r for r in rows if r.get("outcome") == "ok"]
    mean_s = sum(r["seconds"] for r in ok) / len(ok) if ok else None
    mean_b = sum(r["bytes"] for r in ok) / len(ok) if ok else None
    return {"squares": len(squares), "on_disk": len(squares) - len(left), "left": len(left),
            "requests_logged": len(rows), "failures_logged": sum(r.get("outcome") != "ok" for r in rows),
            "last_outcome": rows[-1].get("outcome") if rows else None,
            "mean_minutes_per_request": round(mean_s / 60, 1) if mean_s else None,
            "mean_mb_per_square": round(mean_b / 1e6, 1) if mean_b else None,
            "projected_hours_left": round(len(left) * mean_s / 3600, 1) if mean_s else None}


# ------------------------------------------------------------------ the run
def run(out: Path, squares: pd.DataFrame, start: str, end: str, *, max_requests: int = DEFAULT_MAX_REQUESTS,
        max_gb: float = DEFAULT_MAX_GB, max_hours: float = DEFAULT_MAX_HOURS,
        client_factory: Callable = fetch._client, now: Callable[[], datetime] = lambda: datetime.now(UTC),
        clock: Callable[[], float] = time.monotonic,
        free_bytes: Callable[[Path], int] = lambda p: shutil.disk_usage(p).free, config: tuple | None = None) -> int:
    problem = core.out_ok(out)
    if problem:
        print(problem)
        return BAD_OUT
    url, key, where = config if config is not None else fetch.cds_config()
    problem = fetch.config_problem(url, key, where)
    if problem:
        print(problem)
        return NO_KEY
    out.mkdir(parents=True, exist_ok=True)
    left = todo(out, squares)
    if left.empty:
        print("Every square is on disk. Nothing to do.")
        return OK
    client = client_factory()
    t_start, got, sent = clock(), 0, 0
    for r in left.itertuples():
        if sent >= max_requests:
            print(f"Stopped at the request ceiling ({max_requests}). Run again to carry on.")
            return CEILING
        if got >= max_gb * 1e9:
            print(f"Stopped at the download ceiling ({max_gb} GB this run). Run again to carry on.")
            return CEILING
        if max_hours and clock() - t_start >= max_hours * 3600:
            print(f"Stopped at the time ceiling ({max_hours} h). Run again to carry on.")
            return CEILING
        if free_bytes(out) < fetch.MIN_FREE_BYTES:
            print("Stopped: under 2 GB of free disk.")
            return CEILING
        req = point_request(r.cell_lat, r.cell_lon, start, end)
        final = raw_file(out, r.key)
        final.parent.mkdir(parents=True, exist_ok=True)
        part = final.with_name(final.name + ".part")
        part.unlink(missing_ok=True)
        at, t0 = now(), clock()
        sent += 1
        row = {"at": at.isoformat(timespec="seconds"), "square": r.key, "dataset": DATASET, "request": req,
               "file": str(final.relative_to(out))}
        try:
            client.retrieve(DATASET, req, str(part))
        except Exception as e:   # the client raises plain Exceptions with the CDS's message
            outcome, hint = fetch.classify(str(e))
            row.update(outcome=outcome, seconds=round(clock() - t0, 1), bytes=0, error=str(e)[:500], hint=hint)
            fetch._log(out, row)
            part.unlink(missing_ok=True)
            print(f"{r.key}: {outcome}. {hint}\nError: {str(e)[:300]}")
            return FAILED
        data = part.read_bytes() if part.exists() else b""
        try:
            text = csv_text(data)
        except ValueError as e:
            row.update(outcome="bad_file", seconds=round(clock() - t0, 1), bytes=len(data), error=str(e)[:300])
            fetch._log(out, row)
            part.unlink(missing_ok=True)
            print(f"{r.key}: {e}. Stopped.")
            return FAILED
        part.unlink()
        final.write_text(text, encoding="utf-8")
        got += len(data)
        row.update(outcome="ok", seconds=round(clock() - t0, 1), bytes=len(data),
                   sha256=hashlib.sha256(data).hexdigest())
        fetch._log(out, row)
        print(f"{r.key}: {len(data) / 1e6:.1f} MB in {row['seconds'] / 60:.1f} min")
    print("Every square asked for is on disk.")
    return OK


# ------------------------------------------------------------------ reading and converting
def csv_text(data: bytes) -> str:
    """The CSV inside a download: the bytes themselves, or the one .csv in a zip."""
    if data.startswith(b"PK\x03\x04"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".csv")]
            if len(names) != 1:
                raise ValueError(f"the zip holds {len(names)} CSV files, not 1")
            data = z.read(names[0])
    if core.file_kind(data[:8]):
        raise ValueError(f"a {core.file_kind(data[:8])} file, not CSV")
    text = data.decode("utf-8", errors="strict")
    if "," not in text.split("\n", 1)[0]:
        raise ValueError("no CSV header")
    return text


TIME_COLS = ("valid_time", "time", "date")
TP_COLS = ("tp", "total_precipitation")


def read_point(text: str) -> tuple[pd.DataFrame, dict]:
    """(hourly frame with `time` UTC and `precip_m`, facts) from one square's CSV. Facts: the grid point the CDS used,
    when the file says."""
    df = pd.read_csv(io.StringIO(text), comment="#")
    cols = {c.lower(): c for c in df.columns}
    tcol = next((cols[c] for c in TIME_COLS if c in cols), None)
    pcol = next((cols[c] for c in TP_COLS if c in cols), None)
    if tcol is None or pcol is None:
        raise ValueError(f"no time or precipitation column in {list(df.columns)}")
    t = pd.to_datetime(df[tcol], utc=True)
    facts = {}
    for name in ("latitude", "longitude"):
        if name in cols:
            v = df[cols[name]].dropna().unique()
            facts[f"grid_{name[:3]}"] = float(v[0]) if len(v) == 1 else None
    out = pd.DataFrame({"time": t, "precip_m": pd.to_numeric(df[pcol], errors="coerce")})
    out = out.drop_duplicates("time").sort_values("time").reset_index(drop=True)
    return out, facts


def looks_accumulated(t: pd.Series, v: np.ndarray) -> bool:
    """True when the series falls almost only at 01 UTC, the restart of ERA5-Land's daily running total."""
    d = np.diff(v)
    falls = np.flatnonzero(d < -1e-9) + 1
    if len(falls) < MIN_FALLS:
        return False
    hours = pd.DatetimeIndex(t.iloc[falls]).hour
    return float(np.mean(hours == 1)) >= ACCUMULATED_SHARE


def to_hourly_mm(frame: pd.DataFrame, step: float = 0.1) -> tuple[pd.DataFrame, dict]:
    """Every hour from the first to the last, in mm, labelled by the end of the hour as the product labels it;
    a missing hour stays NaN. Negative values (stored precision) become 0 and are counted."""
    if looks_accumulated(frame["time"], frame["precip_m"].to_numpy(dtype=float)):
        raise ValueError("the series falls almost only at 01 UTC, so it looks like a running total, not hourly rain; "
                         "stopped rather than guess")
    full = pd.date_range(frame["time"].iloc[0], frame["time"].iloc[-1], freq="h", tz="UTC")
    mm = frame.set_index("time")["precip_m"].reindex(full).to_numpy(dtype=float) * 1000.0
    neg = int(np.sum(mm < -0.05))
    mm = np.where(mm < 0, 0.0, mm)
    mm = core.round_to(mm, step)
    return pd.DataFrame({"time": full, "precip_mm": mm}), {"hours": len(full), "missing_hours": int(np.isnan(mm).sum()),
                                                          "below_minus_0.05mm": neg}


def write_years(hourly: pd.DataFrame, cells_out: Path, lat: float, lon: float) -> dict:
    """archive_<lat>_<lon>_<year>.parquet per calendar year (UTC, by the hour's end label), the cached files' columns
    and types. Returns hours held a year."""
    cells_out.mkdir(parents=True, exist_ok=True)
    held = {}
    t = hourly["time"]
    for year, part in hourly.groupby(t.dt.year):
        df = pd.DataFrame({"cell_lat": float(lat), "cell_lon": float(lon),
                           "time": part["time"].astype("datetime64[us, UTC]").to_numpy(),
                           "precip_mm": part["precip_mm"].astype("float64").to_numpy()})
        df["time"] = pd.to_datetime(df["time"], utc=True).astype("datetime64[us, UTC]")
        p = cells_out / f"archive_{core.cell_key(lat, lon)}_{int(year)}.parquet"
        tmp = p.with_suffix(".tmp")
        df.to_parquet(tmp, index=False)
        tmp.replace(p)
        held[int(year)] = int(df["precip_mm"].notna().sum())
    return held


def convert(out: Path, squares: pd.DataFrame, step: float = 0.1) -> dict:
    problem = core.out_ok(out)
    if problem:
        raise SystemExit(problem)
    cells_out = out / "cache" / "rain"
    manifest = {"dataset": DATASET, "variable": VARIABLE, "rules": {"round_mm": step, "label": "end of hour, UTC",
                "negative_to_zero": True, "accumulated_check_share_at_01utc": ACCUMULATED_SHARE}, "squares": {}}
    for r in squares.itertuples():
        f = raw_file(out, r.key)
        if not f.exists():
            continue
        frame, facts = read_point(f.read_text(encoding="utf-8"))
        hourly, counts = to_hourly_mm(frame, step)
        years = write_years(hourly, cells_out, r.cell_lat, r.cell_lon)
        manifest["squares"][r.key] = {**facts, **counts, "places": list(r.places), "hours_by_year": years,
                                      "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    (out / "POINTS_MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True, help="a scratch folder outside every checkout's data/cache")
    ap.add_argument("--start", default=FIRST_DAY)
    ap.add_argument("--end", default=None, help=f"last day (default: {LAG_DAYS} days ago)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan and its size; send nothing")
    ap.add_argument("--status", action="store_true", help="print progress from the ledger; send nothing")
    ap.add_argument("--convert", action="store_true", help="write the cache-shaped yearly files; send nothing")
    ap.add_argument("--max-requests", type=int, default=DEFAULT_MAX_REQUESTS)
    ap.add_argument("--max-gb", type=float, default=DEFAULT_MAX_GB)
    ap.add_argument("--max-hours", type=float, default=DEFAULT_MAX_HOURS)
    a = ap.parse_args(argv)
    end = a.end or default_end(date.today())
    squares = place_squares()
    if a.dry_run:
        print(json.dumps(dry_run(a.out, squares, a.start, end), indent=1))
        return OK
    if a.status:
        print(json.dumps(status(a.out, squares), indent=1))
        return OK
    if a.convert:
        m = convert(a.out, squares)
        print(f"Converted {len(m['squares'])} of {len(squares)} squares.")
        return OK
    return run(a.out, squares, a.start, end, max_requests=a.max_requests, max_gb=a.max_gb, max_hours=a.max_hours)


if __name__ == "__main__":
    sys.exit(main())
