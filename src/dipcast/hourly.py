"""The weather by the hour at each listed place, for the next six days (docs/HOURLY-CONDITIONS-2026-12.md).

Weather beside the forecast, never an input to it: no level, score or word of the spill forecast reads this.

Read point by point from the files Open-Meteo publishes in a public bucket (AWS Open Data), so it makes none of the
API calls the rain forecast is rationed on, and costs nothing. The first two days or so are the Met Office's 2 km
model. The hours after it are its 10 km world model, whose rain at that range is one figure for three hours and which
has no UV index: `coarse_from` is the first such hour. Every figure of an hour comes from one model.

An hour H carries wind, gusts, temperature, cloud and UV at H, and rain and its chance in the hour after H. The files give
the gust for the wind of the same time (docs/HOURLY-CONDITIONS-2026-12.md, "The gust's hour").

One answer is kept in the rain cache, so it goes with the state, and is used again while under REFRESH_H old. A failed
read leaves the last one standing until it is KEEP_H old; the page then has its daily figures only.
"""

from __future__ import annotations

import json
import logging
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
import numpy as np
from pyproj import CRS, Transformer

from dipcast import apart, daylight

log = logging.getLogger(__name__)

SCHEMA = "swimsignal.hourly-weather"
ROOT = "https://openmeteo.s3.amazonaws.com/"
HOURS = 144            # six days, so a weekend is in reach from any weekday but Sunday's end
REFRESH_H = 3.0        # read from the public files, so it costs no API call
KEEP_H = 24.0          # an answer older than this is not published, and the page does not draw one
MIN_HOURS = 48         # an answer with fewer known hours than this is a failed one
BUDGET_S = 150.0       # the whole read. The build has 25 minutes and this is not what it is for
WORKERS = 24
CACHE_NAME = "hourly.json"
UKV, MOGREPS, GLOBAL = "ukmo_uk_deterministic_2km", "ukmo_uk_ensemble_2km", "ukmo_global_deterministic_10km"
NOW_VARS = {"wind": "wind_speed_10m", "gust": "wind_gusts_10m", "from": "wind_direction_10m", "air": "temperature_2m", "cloud": "cloud_cover", "uv": "uv_index"}
AFTER_VARS = {"rain": "precipitation"}
KMH = ("wind", "gust")   # metres a second in the files
DIGITS = {"rain": 1, "uv": 1, "air": 1}
CREDIT = ("Met Office forecasts © Crown copyright, CC BY-SA 4.0, from the Open-Meteo Weather API Database on AWS Open Data, CC BY 4.0. "
          "SwimSignal joined two forecasts and rounded the figures, which stay under CC BY-SA 4.0.")
# The 2 km grid as Open-Meteo's meta.json states it: 1,042 by 970 points from its south-west corner.
_LAEA = Transformer.from_crs(4326, CRS.from_proj4("+proj=laea +lat_0=54.9 +lon_0=-2.5 +R=6371229 +units=m"), always_xy=True)
_X0, _Y0, _STEP, _NX, _NY = -1158000.0, -1036000.0, 2000.0, 1042, 970


def grid_cell(lat: float, lon: float) -> tuple[int, int] | None:
    """Row and column of the nearest point of the 2 km grid, or None outside it."""
    x, y = _LAEA.transform(lon, lat)
    c, r = round((x - _X0) / _STEP), round((y - _Y0) / _STEP)
    return (r, c) if 0 <= r < _NY and 0 <= c < _NX else None


def global_cell(lat: float, lon: float) -> tuple[int, int]:
    """Row and column of the nearest point of the world grid."""
    return round((lat + 90) / 0.09375), round((lon + 180) / 0.140625) % 2560


class Bucket:
    """The bucket's files as omfiles reads them: a size, and bytes from one place to another. Past `deadline` it answers
    nothing more, so a slow bucket cannot hold the build."""

    def __init__(self, deadline: float):
        self.deadline = deadline
        self.http = httpx.Client(timeout=20, limits=httpx.Limits(max_connections=WORKERS), transport=httpx.HTTPTransport(retries=2, limits=httpx.Limits(max_connections=WORKERS)))

    def _ask(self, method: str, path: str, **kw) -> httpx.Response:
        if time.monotonic() > self.deadline:
            raise TimeoutError("the hourly weather's time is up")
        r = self.http.request(method, ROOT + path, **kw)
        if r.status_code in (403, 404):
            raise FileNotFoundError(path)
        r.raise_for_status()
        return r

    def size(self, path: str) -> int:
        return int(self._ask("HEAD", path).headers["content-length"])

    def cat_file(self, path: str, start: int | None = None, end: int | None = None, **_) -> bytes:
        got = self._ask("GET", path, headers={"Range": f"bytes={start or 0}-{'' if end is None else end - 1}"})
        if got.status_code != 206:
            raise OSError(f"{path}: asked for a part, was sent {got.status_code}")
        return got.content

    def meta(self, model: str) -> dict:
        return self._ask("GET", f"data/{model}/static/meta.json").json()

    def open(self, path: str):
        from omfiles import OmFileReader
        return OmFileReader.from_fsspec(self, path)


def read(bucket, jobs: dict[str, tuple], workers: int = WORKERS, hours: int = HOURS) -> dict[str, np.ndarray]:
    """{name: (cells, hours)} for jobs {name: (model, variable, cells, first unix hour, hours in a file)}; NaN where the
    files have nothing."""
    out = {k: np.full((len(j[2]), hours), np.nan) for k, j in jobs.items()}
    files = [(k, j, n) for k, j in jobs.items() for n in range(j[3] // j[4], (j[3] + hours - 1) // j[4] + 1)]

    def opened(job):
        k, (model, var, _, _, _), n = job
        try:
            return bucket.open(f"data/{model}/{var}/chunk_{n}.om")
        except FileNotFoundError:
            return None

    def cell(task):
        f, k, (_, _, cells, first, size), n, at = task
        a, b = max(first, n * size), min(first + hours, (n + 1) * size)
        r, c = cells[at]
        out[k][at, a - first:b - first] = f[r, c, a - n * size:b - n * size]

    with ThreadPoolExecutor(workers) as pool:
        readers = list(pool.map(opened, files))
        list(pool.map(cell, [(f, *job, i) for f, job in zip(readers, files, strict=True) if f is not None for i in range(len(job[1][2]))]))
    return out


def join(got: dict[str, np.ndarray]) -> int:
    """Fill the hours after the 2 km model from the 10 km one, in place, and return the first hour filled."""
    keys = [k for k in (*NOW_VARS, *AFTER_VARS) if k != "uv"]
    known = np.all([np.isfinite(got[k]).all(axis=0) for k in keys], axis=0)
    first = len(known) if known.all() else int(np.argmin(known))
    for k in keys:
        got[k][:, first:] = got[f"g_{k}"][:, first:]
    got["uv"][:, first:] = np.nan
    return first


def _list(a: np.ndarray, digits: int) -> list:
    return [None if not np.isfinite(v) else round(float(v), digits) if digits else round(float(v)) for v in a]


def fetch(points: list[tuple[float, float]], now: datetime, bucket=None) -> dict:
    """The figures for every distinct 2 km square the points fall in: {start, hours, coarse_from, runs, cells: {"r,c": {...}}}."""
    start = int(now.timestamp()) // 3600
    bucket = bucket or Bucket(time.monotonic() + BUDGET_S)
    where = {c: p for p in points if (c := grid_cell(*p))}
    if not where:
        raise ValueError("no place is on the 2 km grid")
    cells, wide = list(where), [global_cell(*p) for p in where.values()]
    m = {k: bucket.meta(k) for k in (UKV, MOGREPS, GLOBAL)}
    size = lambda k: int(m[k]["chunk_time_length"])
    got = read(bucket, {**{k: (UKV, v, cells, start, size(UKV)) for k, v in NOW_VARS.items()},
                        **{k: (UKV, v, cells, start + 1, size(UKV)) for k, v in AFTER_VARS.items()},
                        **{f"g_{k}": (GLOBAL, v, wide, start, size(GLOBAL)) for k, v in NOW_VARS.items() if k != "uv"},
                        **{f"g_{k}": (GLOBAL, v, wide, start + 1, size(GLOBAL)) for k, v in AFTER_VARS.items()},
                        "chance": (MOGREPS, "precipitation_probability", cells, start + 1, size(MOGREPS))})
    coarse = join(got)
    if np.isfinite(got["wind"]).all(axis=0).sum() < MIN_HOURS:
        raise ValueError(f"fewer than {MIN_HOURS} hours have a wind")
    for k in KMH:
        got[k] = got[k] * 3.6
    iso = lambda t: datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%MZ")
    run = lambda k: iso(m[k]["last_run_initialisation_time"])
    return {"made_at": iso(now.timestamp()), "start": iso(start * 3600), "hours": HOURS, "coarse_from": coarse,
            "runs": {"near": run(UKV), "later": run(GLOBAL), "chance": run(MOGREPS)},
            "cells": {f"{r},{c}": {k: _list(got[k][i], DIGITS.get(k, 0)) for k in (*NOW_VARS, *AFTER_VARS, "chance")}
                      for i, (r, c) in enumerate(cells)}}


def _age_h(doc: dict, now: datetime) -> float:
    return (now - datetime.fromisoformat(doc["made_at"])).total_seconds() / 3600


def current(points: list[tuple[float, float]], cache: Path, now: datetime, ask=fetch) -> dict | None:
    """The kept answer while it is fresh and covers every point, else a new one, else the kept one while it is not too old."""
    try:
        kept = json.loads(cache.read_text())
        age = _age_h(kept, now)
        kept = kept if 0 <= age < KEEP_H and isinstance(kept["cells"], dict) else None
    except (OSError, ValueError, KeyError, TypeError):
        kept, age = None, KEEP_H
    wanted = {f"{c[0]},{c[1]}" for p in points if (c := grid_cell(*p))}
    if kept and age < REFRESH_H and wanted <= set(kept["cells"]):
        return kept
    try:
        doc = ask(points, now)
    except Exception as e:  # noqa: BLE001 - weather beside the forecast must not sink the build
        log.warning("hourly weather not read (%s: %s)%s", type(e).__name__, e, "; the last one stands" if kept else "")
        return kept
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(doc, separators=(",", ":")))
    except OSError as e:
        log.warning("hourly weather cache not written: %s", e)
    return doc


def write(out: Path, spots: list[dict], cache: Path, now: datetime | None = None, ask=None) -> dict:
    """data/hourly/<id>.json, one file a listed place. Returns what the health file says of it. Never raises."""
    now = now or datetime.now(UTC)
    crashes: list[str] = []
    if ask is None:   # the read in a process of its own: a native crash there must not end the build (apart.py)
        ask = lambda points, at: apart.call(fetch, points, at, timeout=2 * BUDGET_S + 60, notes=crashes)
    said = lambda health: {**health, "note": "; ".join(crashes)} if crashes else health
    shutil.rmtree(out, ignore_errors=True)   # no file left from an older answer or a place that has gone
    try:
        doc = current([(s["lat"], s["lon"]) for s in spots], cache, now, ask)
        if doc is None:
            return said({"files": 0})
        out.mkdir(parents=True)
        head, n = {k: v for k, v in doc.items() if k != "cells"}, 0
        start = datetime.fromisoformat(doc["start"])
        for s in spots:
            c = grid_cell(s["lat"], s["lon"])
            figures = doc["cells"].get(f"{c[0]},{c[1]}") if c else None
            if figures is None:
                continue
            (out / f"{s['id']}.json").write_text(json.dumps(
                {"schema": SCHEMA, "id": s["id"], **head, "light": daylight.days(s["lat"], s["lon"], start, HOURS // 24 + 1),
                 "hourly": figures, "credit": CREDIT}, ensure_ascii=False, separators=(",", ":")))
            n += 1
        return said({"files": n, "made_at": doc["made_at"], "coarse_from": doc["coarse_from"]})
    except Exception as e:  # noqa: BLE001 - weather beside the forecast must not sink the build
        log.warning("hourly weather not written: %s", e)
        shutil.rmtree(out, ignore_errors=True)
        return said({"files": 0, "error": str(e)})
