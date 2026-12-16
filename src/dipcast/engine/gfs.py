"""NOAA GFS rain as an engine input, with exact times: the run each value came from, and when NOAA published it.

Source: GFS 0.25 degree on the AWS open data registry (noaa-gfs-bdp-pds; NODD: open to the public, attribution
requested), the same records the Galileo issue-time rain test and the API thread's GFS benchmark read. For each
record the .idx is read and only the APCP run-total message ("0-f hour acc", or "0-N day acc" at whole days) is
fetched by byte range and decoded (pygrib, the optional `engine` extra). Nothing else is requested, and NOAA sets no
quota; every request is still counted (LEDGER) for the build's health.

Times, for the input checks (inputs.py):
  valid_at      the cycle's run time (00, 06, 12 or 18 UTC): exact
  available_at  the latest Last-Modified among the records used: when NOAA published them, exact. A cached record
                keeps the time NOAA published it, not the time it was read from the cache

Which cycle: the latest whose run time is at least CYCLE_LAG before the issue and whose records are all published by
then (Last-Modified at or before the issue). Hours after the cycle's run time come from that cycle (hourly totals
A(f) - A(f-1) to f120; GFS writes 3-hourly after that, spread evenly over its three hours). Hours before it come from
a chain of short forecasts: f001 to f006 of each earlier cycle. That chain is the nearest GFS gives to observed rain;
it is not a rain analysis. Values are stamped at the end of their hour, as Open-Meteo's are, so ecoli.rain_windows
treats both sources the same.

Time-boxed: a fetch that would run past `max_seconds` stops and the series it could not finish are missing, so the
models that need them fall back and say so. It never stops the build.
"""

from __future__ import annotations

import json
import logging
import time
from email.utils import parsedate_to_datetime
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

BASE = "https://noaa-gfs-bdp-pds.s3.amazonaws.com"
CYCLE_LAG = pd.Timedelta(hours=4)       # GFS 0.25 completes about 3.5 to 4 h after its run time
LAT = np.arange(61.5, 49.24, -0.25)     # the UK and Ireland, GFS order (north to south)
LON = np.arange(-11.0, 2.76, 0.25)
ROWS = np.round((90 - LAT) / 0.25).astype(int)
COLS = np.round(np.mod(LON, 360) / 0.25).astype(int)
MAX_SECONDS = 240.0
TIMEOUT_S = 30.0
LEDGER: dict = {"requests": 0, "bytes": 0, "cache_hits": 0, "seconds": 0.0, "errors": 0}


def cache_dir() -> Path:
    d = config.CACHE / "engine_gfs"
    d.mkdir(parents=True, exist_ok=True)
    return d


def reset_ledger() -> None:
    LEDGER.update(requests=0, bytes=0, cache_hits=0, seconds=0.0, errors=0)


def _get(url: str, rng: tuple[int, int | str] | None = None, client=None):
    import httpx
    h = {"User-Agent": config.USER_AGENT}
    if rng:
        h["Range"] = f"bytes={rng[0]}-{rng[1]}"
    LEDGER["requests"] += 1
    r = (client or httpx).get(url, headers=h, timeout=TIMEOUT_S)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    LEDGER["bytes"] += len(r.content)
    return r


def _url(cycle: pd.Timestamp, f: int) -> str:
    return f"{BASE}/gfs.{cycle:%Y%m%d}/{cycle:%H}/atmos/gfs.t{cycle:%H}z.pgrb2.0p25.f{f:03d}"


def _decode(b: bytes) -> np.ndarray:
    import pygrib
    return np.asarray(pygrib.fromstring(b).values, dtype="float32")[np.ix_(ROWS, COLS)]


def record(cycle: pd.Timestamp, f: int, client=None) -> tuple[np.ndarray, pd.Timestamp] | None:
    """APCP 0-f h over the box (mm) and NOAA's Last-Modified, from the cache or NOAA. None when not published."""
    key = cache_dir() / f"{cycle:%Y%m%d%H}_f{f:03d}"
    npy, meta = key.with_suffix(".npy"), key.with_suffix(".json")
    if npy.exists() and meta.exists():
        LEDGER["cache_hits"] += 1
        return np.load(npy), pd.Timestamp(json.loads(meta.read_text())["last_modified"])
    url = _url(cycle, f)
    idx = _get(url + ".idx", client=client)
    if idx is None:
        return None
    lines = idx.text.strip().split("\n")
    wants = [f":APCP:surface:0-{f} hour acc fcst:"] + ([f":APCP:surface:0-{f // 24} day acc fcst:"] if f % 24 == 0 else [])
    for i, ln in enumerate(lines):
        if any(w in ln for w in wants):
            start = int(ln.split(":")[1])
            end = int(lines[i + 1].split(":")[1]) - 1 if i + 1 < len(lines) else ""
            r = _get(url, (start, end), client=client)
            if r is None:
                return None
            lm = r.headers.get("Last-Modified")
            if not lm:
                return None   # no publication time: the record cannot show when it was available
            t = pd.Timestamp(parsedate_to_datetime(lm)).tz_convert("UTC")
            grid = _decode(r.content)
            np.save(npy, grid)
            meta.write_text(json.dumps({"last_modified": t.isoformat(), "url": url}))
            return grid, t
    return None


def cycles_before(t: pd.Timestamp) -> list[pd.Timestamp]:
    """Cycle run times at least CYCLE_LAG before t, newest first, two days' worth."""
    last = (t - CYCLE_LAG).floor("6h")
    return [last - pd.Timedelta(hours=6 * k) for k in range(8)]


def _bilinear(grid: np.ndarray, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    fi = (LAT[0] - lat) / 0.25
    fj = (lon - LON[0]) / 0.25
    i0, j0 = np.clip(np.floor(fi).astype(int), 0, len(LAT) - 2), np.clip(np.floor(fj).astype(int), 0, len(LON) - 2)
    di, dj = fi - i0, fj - j0
    return ((1 - di) * (1 - dj) * grid[i0, j0] + (1 - di) * dj * grid[i0, j0 + 1]
            + di * (1 - dj) * grid[i0 + 1, j0] + di * dj * grid[i0 + 1, j0 + 1])


def hourly(points: list[tuple[float, float]], issued_at, until, back_h: int = 60, max_seconds: float = MAX_SECONDS,
           client=None, fetch=record) -> dict:
    """Hourly rain (mm, stamped at the end of each hour, UTC) at each point from back_h hours before the cycle to
    `until`, as a DataFrame (columns = points), with the cycle and its publication time. {"state": ...} says what
    happened; "series" is None when no cycle was complete in time."""
    t0 = time.monotonic()
    t = pd.Timestamp(issued_at).tz_convert("UTC")
    until = pd.Timestamp(until).tz_convert("UTC")
    lat = np.array([p[0] for p in points], dtype=float)
    lon = np.array([p[1] for p in points], dtype=float)

    def out_of_time() -> bool:
        return time.monotonic() - t0 > max_seconds

    def acc_series(cycle, hours):
        """{f: (values at points, last_modified)} for every f in hours, or the reason it could not have them all.
        Records are fetched eight at a time; whatever is not back by the time limit counts as missing."""
        import concurrent.futures as cf
        hours = list(hours)
        remaining = max_seconds - (time.monotonic() - t0)
        if remaining <= 0:
            return {}, "out of time"
        pool = cf.ThreadPoolExecutor(max_workers=8)
        try:
            futs = {pool.submit(fetch, cycle, f, client) if fetch is record else pool.submit(fetch, cycle, f): f
                    for f in hours}
            done, pending = cf.wait(futs, timeout=remaining)
            if pending:
                for x in pending:
                    x.cancel()
                return {}, "out of time"
            got = {}
            for fut in done:
                f = futs[fut]
                try:
                    r = fut.result()
                except Exception as e:  # noqa: BLE001 - a failed record ends this cycle's series
                    LEDGER["errors"] += 1
                    log.info("engine gfs: %s f%03d: %s", cycle, f, e)
                    return {}, f"error at f{f:03d}"
                if r is None:
                    return {}, f"f{f:03d} not published"
                got[f] = (_bilinear(r[0], lat, lon), r[1])
            return got, "ok"
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

    result = {"state": "no complete cycle", "series": None}
    for cycle in cycles_before(t)[:3]:
        need_f = int(np.ceil((until - cycle).total_seconds() / 3600))
        top = min(max(need_f, 6), 126)
        if top > 120:
            top = 120 + 3 * int(np.ceil((top - 120) / 3))
        hours = list(range(1, min(top, 120) + 1)) + list(range(123, top + 1, 3))
        got, why = acc_series(cycle, hours)
        if why != "ok":
            result = {"state": f"cycle {cycle:%Y-%m-%d %Hz}: {why}", "series": None}
            if why == "out of time":
                break
            continue
        published = max(v[1] for v in got.values())
        if published > t:
            result = {"state": f"cycle {cycle:%Y-%m-%d %Hz}: published after the issue", "series": None}
            continue
        idx, vals = [], []
        prev = np.zeros(len(points))
        for f in hours:
            a = got[f][0]
            step = 1 if f <= 120 else 3
            per = np.clip(a - prev, 0, None) / step
            for k in range(step - 1, -1, -1):
                idx.append(cycle + pd.Timedelta(hours=f - k))
                vals.append(per)
            prev = a
        # the hours before the cycle: f001 to f006 of each earlier cycle
        chain_pub = []
        for k in range(1, back_h // 6 + 1):
            c = cycle - pd.Timedelta(hours=6 * k)
            g, why2 = acc_series(c, range(1, 7))
            if why2 != "ok":
                break
            p6 = np.zeros(len(points))
            for f in range(1, 7):
                idx.append(c + pd.Timedelta(hours=f))
                vals.append(np.clip(g[f][0] - p6, 0, None))
                p6 = g[f][0]
            chain_pub.append(max(v[1] for v in g.values()))
        s = pd.DataFrame(np.vstack(vals), index=pd.DatetimeIndex(idx), columns=range(len(points))).sort_index()
        s = s[~s.index.duplicated(keep="last")]
        result = {"state": "ok", "series": s, "cycle": cycle, "published": max([published, *chain_pub]),
                  "chain_cycles": len(chain_pub)}
        break
    LEDGER["seconds"] = round(LEDGER["seconds"] + time.monotonic() - t0, 2)
    return result


def prune(now, keep_h: float = 96.0) -> int:
    """Delete cached records of cycles more than keep_h hours before now (the chain reaches 60 h back, the trial's
    retention rule). Each record is the box only, about 11 KB. Returns how many files went."""
    cut = pd.Timestamp(now).tz_convert("UTC") - pd.Timedelta(hours=keep_h)
    n = 0
    for p in cache_dir().glob("*_f*.*"):
        try:
            if pd.Timestamp(p.name[:10][:8] + "T" + p.name[8:10], tz="UTC") < cut:
                p.unlink()
                n += 1
        except (ValueError, OSError):
            continue
    return n
