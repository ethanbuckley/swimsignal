"""The engine's weather arms (WX-CANDIDATES v1, agreed 16 Dec 2026 with the Galileo phase 2 and multi-model threads;
docs/ENGINE-SHADOW-TRIAL-2026-12.md section 11).

  gfs    B0: NOAA GFS 0.25 alone (gfs.py), the free commercial baseline
  aifs   C1: ECMWF AIFS-single 0.25 alone
  mm4    C2: the equal-weight hourly mean of GFS 0.25, GEFS ensemble mean (geavg 0.25), ECMWF IFS HRES 0.25 and
         AIFS-single. All four must be there; otherwise the arm is missing and its rows fall back, never a mean of
         three. No weighting by region, season, intensity or disagreement (the multi-model thread found none helps)

Every arm takes the hours up to its own run, and the spill model's 31 days of history, from the same GFS 6-hour chain
(gfs.hourly_grid), so the arms differ only in forecast hours. A provider's run is the newest whose records were all
published (object Last-Modified) at or before the issue time. ECMWF and GEFS 3- and 6-hour totals are spread evenly
over their hours. Each arm is a whole-box hourly grid in gfs.hourly_grid's shape, so gfs.sample and gfs.rain_frame
serve it, and the spill and E. coli models run on it unchanged.

Routes (all free and open; checked from the cloud 16 Dec 2026): ECMWF open data on storage.googleapis.com/ecmwf-open-data
(an .index JSON per step, then the tp message by byte range; IFS tp in metres, AIFS in kg m-2 = mm), GEFS on
noaa-gefs-pds (.idx, then the APCP message, 6-hour buckets). ECMWF open data is CC BY 4.0, so commercial use needs the
attribution; NOAA data is public domain.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from email.utils import parsedate_to_datetime
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import config
from dipcast.engine import gfs

log = logging.getLogger(__name__)

ECMWF = "https://storage.googleapis.com/ecmwf-open-data"
GEFS = "https://noaa-gefs-pds.s3.amazonaws.com"
ARMS = ("gfs", "aifs", "mm4")
MM4 = ("gfs", "gefs", "ifs", "aifs")
MAX_SECONDS = 120.0          # each provider other than GFS; GFS has gfs.MAX_SECONDS
# No provider has published a run sooner than this after its run time (16 Dec 2026, live and archived objects:
# GFS 00z f024 03:58, GEFS 03:57, AIFS 05:23, IFS 07:34). A run younger than this at the issue is skipped without a
# request; it could not have passed the publication check anyway, so this saves requests and changes no choice.
EARLIEST = pd.Timedelta(hours=3)
FETCHED: dict = {}


def cache_dir(name: str) -> Path:
    d = config.CACHE / "engine_wx" / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def steps(name: str, top: int) -> list[int]:
    """The provider's output steps (hours) up to the first at or past `top`."""
    if name == "aifs":
        w = [6]
    elif name == "ifs":
        w = [3] * 48 + [6] * 100                   # 3-hourly to 144 h, then 6-hourly
    else:                                          # gefs
        w = [3] * 80 + [6] * 100                   # 3-hourly to 240 h
    out, s = [], 0
    for x in (w if len(w) > 1 else w * 100):
        s += x
        out.append(s)
        if s >= top:
            break
    return out


def _lm(r) -> pd.Timestamp | None:
    v = r.headers.get("Last-Modified")
    return pd.Timestamp(parsedate_to_datetime(v)).tz_convert("UTC") if v else None


def _decode(b: bytes) -> tuple[np.ndarray, str]:
    import pygrib
    m = pygrib.fromstring(b)
    lats = m.distinctLatitudes
    lons = m.distinctLongitudes
    vals = np.asarray(m.values, dtype="float32")
    # ECMWF open data runs 90 to -90 and -180 to 180 (or 0 to 360); pick the box's rows and columns by value
    ri = [int(np.argmin(np.abs(lats - a))) for a in gfs.LAT]
    lon360 = np.mod(lons, 360)
    ci = [int(np.argmin(np.abs(lon360 - np.mod(b, 360)))) for b in gfs.LON]
    return vals[np.ix_(ri, ci)], str(getattr(m, "units", ""))


def _cached(name, cycle, f):
    key = cache_dir(name) / f"{cycle:%Y%m%d%H}_f{f:03d}"
    npy, meta = key.with_suffix(".npy"), key.with_suffix(".json")
    if npy.exists() and meta.exists():
        gfs.LEDGER["cache_hits"] += 1
        m = json.loads(meta.read_text())
        FETCHED[(name, cycle, f)] = pd.Timestamp(m["fetched_at"])
        return np.load(npy), pd.Timestamp(m["last_modified"])
    return None


def _store(name, cycle, f, grid, lm, url):
    key = cache_dir(name) / f"{cycle:%Y%m%d%H}_f{f:03d}"
    now = pd.Timestamp.now(tz="UTC")
    gfs.write_record(key, grid, {"last_modified": lm.isoformat(), "url": url, "fetched_at": now.isoformat()})
    FETCHED[(name, cycle, f)] = now


def record_ecmwf(name: str, cycle: pd.Timestamp, f: int, client=None):
    """tp accumulated from the run start (mm) over the box at step f, and its Last-Modified. None if not published."""
    hit = _cached(name, cycle, f)
    if hit is not None:
        return hit
    res = "ifs/0p25" if name == "ifs" else "aifs-single/0p25"
    url = f"{ECMWF}/{cycle:%Y%m%d}/{cycle:%H}z/{res}/oper/{cycle:%Y%m%d%H}0000-{f}h-oper-fc"
    idx = gfs._get(url + ".index", client=client)
    if idx is None:
        return None
    recs = [json.loads(x) for x in idx.text.strip().split("\n") if x.strip()]
    recs = [r for r in recs if r.get("param") == "tp" and r.get("type", "fc") == "fc"]
    if not recs:
        return None
    r0 = recs[0]
    r = gfs._get(url + ".grib2", (r0["_offset"], r0["_offset"] + r0["_length"] - 1), client=client)
    if r is None or _lm(r) is None:
        return None
    grid, units = _decode(r.content)
    grid = grid * (1000.0 if units == "m" else 1.0)
    _store(name, cycle, f, grid, _lm(r), url)
    return grid, _lm(r)


def _gefs_bucket(cycle, f, client=None):
    hit = _cached("gefs_bucket", cycle, f)
    if hit is not None:
        return hit
    url = f"{GEFS}/gefs.{cycle:%Y%m%d}/{cycle:%H}/atmos/pgrb2sp25/geavg.t{cycle:%H}z.pgrb2s.0p25.f{f:03d}"
    idx = gfs._get(url + ".idx", client=client)
    if idx is None:
        return None
    lines = idx.text.strip().split("\n")
    k = (f - 1) // 6 * 6
    want = f":APCP:surface:{k}-{f} hour acc fcst:ens mean"
    for i, ln in enumerate(lines):
        if want in ln:
            start = int(ln.split(":")[1])
            end = int(lines[i + 1].split(":")[1]) - 1 if i + 1 < len(lines) else ""
            r = gfs._get(url, (start, end), client=client)
            if r is None or _lm(r) is None:
                return None
            grid = _decode(r.content)[0]
            _store("gefs_bucket", cycle, f, grid, _lm(r), url)
            return grid, _lm(r)
    return None


def record_gefs(cycle, f, client=None):
    """GEFS mean APCP accumulated from the run start (mm): the 6-hour buckets added up."""
    b = _gefs_bucket(cycle, f, client)
    if b is None:
        return None
    k = (f - 1) // 6 * 6
    if k == 0:
        return b
    prev = record_gefs(cycle, k, client)
    if prev is None:
        return None
    return prev[0] + b[0], max(prev[1], b[1])


RECORD = {"gefs": record_gefs, "ifs": lambda c, f, client=None: record_ecmwf("ifs", c, f, client),
          "aifs": lambda c, f, client=None: record_ecmwf("aifs", c, f, client)}


def forecast_hours(name: str, issued_at, until, max_seconds: float = MAX_SECONDS, fetch=None) -> dict:
    """Hourly rain over the box after the provider's newest run published by the issue, to `until`:
    {"state", "times", "grid", "cycle", "published", "ingested_at"}; "grid" None when no run was complete in time."""
    import concurrent.futures as cf
    t0 = time.monotonic()
    t = pd.Timestamp(issued_at).tz_convert("UTC")
    until = pd.Timestamp(until).tz_convert("UTC")
    get = fetch or RECORD[name]
    out = {"state": "no complete run", "grid": None, "times": None}
    for k in range(5):
        cycle = (t - EARLIEST).floor("6h") - pd.Timedelta(hours=6 * k)
        need = int(np.ceil((until - cycle).total_seconds() / 3600))
        st = steps(name, need)
        remaining = max_seconds - (time.monotonic() - t0)
        if remaining <= 0:
            out = {"state": "out of time", "grid": None, "times": None}
            break
        pool = cf.ThreadPoolExecutor(max_workers=8)
        try:
            futs = {pool.submit(get, cycle, f): f for f in st}
            done, pending = cf.wait(futs, timeout=remaining)
            if pending:
                out = {"state": f"{name} {cycle:%Y-%m-%d %Hz}: out of time", "grid": None, "times": None}
                break
            got, why = {}, None
            for fut in done:
                try:
                    r = fut.result()
                except Exception as e:  # noqa: BLE001
                    gfs.LEDGER["errors"] += 1
                    r, why = None, f"error ({e})"
                if r is None:
                    why = why or f"step {futs[fut]} not published"
                    break
                got[futs[fut]] = r
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        if why:
            out = {"state": f"{name} {cycle:%Y-%m-%d %Hz}: {why}", "grid": None, "times": None}
            continue
        published = max(v[1] for v in got.values())
        if published > t:
            out = {"state": f"{name} {cycle:%Y-%m-%d %Hz}: published after the issue", "grid": None, "times": None}
            continue
        idx, vals, prev, ps = [], [], np.zeros((len(gfs.LAT), len(gfs.LON)), dtype="float32"), 0
        for f in st:
            a = np.asarray(got[f][0], dtype="float32")
            per = np.clip(a - prev, 0, None) / (f - ps)
            for h in range(ps + 1, f + 1):
                idx.append(cycle + pd.Timedelta(hours=h))
                vals.append(per)
            prev, ps = a, f
        ing = [FETCHED[(name if name != "gefs" else "gefs_bucket", cycle, f)] for f in st
               if (name if name != "gefs" else "gefs_bucket", cycle, f) in FETCHED]
        out = {"state": "ok", "times": pd.DatetimeIndex(idx), "grid": np.stack(vals), "cycle": cycle,
               "published": published, "ingested_at": max(ing) if ing else pd.Timestamp.now(tz="UTC")}
        break
    return out


def splice(chain: dict, fc: dict) -> dict:
    """The GFS chain's hours up to the provider's run, the provider's forecast after it."""
    if chain.get("grid") is None or fc.get("grid") is None:
        return {"state": chain.get("state") if chain.get("grid") is None else fc.get("state"), "grid": None,
                "times": None}
    keep = chain["times"] <= fc["cycle"]
    times = chain["times"][keep].append(fc["times"])
    grid = np.concatenate([chain["grid"][keep], fc["grid"]])
    return {"state": "ok", "times": times, "grid": grid, "cycle": fc["cycle"],
            "published": max(chain["published"], fc["published"]),
            "ingested_at": max(chain.get("ingested_at") or fc["ingested_at"], fc["ingested_at"])}


def mean_of(arms: dict[str, dict]) -> dict:
    """The equal-weight hourly mean of the arms, over the hours all of them cover. Missing if any arm is."""
    bad = [k for k, a in arms.items() if a.get("grid") is None]
    if bad:
        return {"state": "missing " + ", ".join(bad), "grid": None, "times": None}
    common = None
    for a in arms.values():
        common = a["times"] if common is None else common.intersection(a["times"])
    common = common.sort_values()
    stack = [a["grid"][a["times"].get_indexer(common)] for a in arms.values()]
    return {"state": "ok", "times": common, "grid": np.mean(stack, axis=0).astype("float32"),
            "cycle": min(a["cycle"] for a in arms.values()),
            "cycles": {k: str(a["cycle"]) for k, a in arms.items()},
            "published": max(a["published"] for a in arms.values()),
            "ingested_at": max(a["ingested_at"] for a in arms.values())}


_BUILD: dict = {}
_LOCK = threading.Lock()


def arms_at(issued_at, until, fetch: dict | None = None, back_h: int = gfs.BUILD_BACK_H,
            max_seconds: float | None = None) -> dict[str, dict]:
    """Every arm's whole-box hourly grid as it could have been built at `issued_at`: the GFS chain and run, and each
    other provider's newest run published by then, spliced and averaged. No memo: for_build keeps one per build, and
    the offline arm replay (arm_replay.py) calls this once per past issue time."""
    fetch = fetch or {}
    t = pd.Timestamp(issued_at).tz_convert("UTC")
    kw = {"fetch": fetch["gfs"]} if fetch.get("gfs") is not None else {}
    chain = gfs.hourly_grid(t, until, back_h=back_h, max_seconds=max_seconds or gfs.MAX_SECONDS, **kw)
    fc = {n: forecast_hours(n, t, until, max_seconds=max_seconds or MAX_SECONDS, fetch=fetch.get(n))
          for n in ("gefs", "ifs", "aifs")}
    return _assemble(chain, fc)


def _assemble(chain: dict, fc: dict) -> dict[str, dict]:
    gfs_fc = chain if chain.get("grid") is not None else {"grid": None, "state": chain.get("state")}
    spliced = {"gfs": gfs_fc, **{n: splice(chain, fc[n]) for n in fc}}
    arms = {"gfs": gfs_fc, "aifs": spliced["aifs"], "mm4": mean_of({n: spliced[n] for n in MM4})}
    arms["_providers"] = {n: {"state": v.get("state"), "cycle": str(v.get("cycle")), "published": str(v.get("published"))}
                          for n, v in {"gfs": chain, **fc}.items()}
    return arms


def for_build(issued_at, until, fetch: dict | None = None) -> dict[str, dict]:
    """Every arm's whole-box hourly grid, once per build (shared by the overflow runs and the spot windows).
    `fetch` maps provider names (gfs, gefs, ifs, aifs) to test doubles."""
    fetch = fetch or {}
    t = pd.Timestamp(issued_at).tz_convert("UTC")
    with _LOCK:
        if _BUILD.get("arms") is not None and pd.Timestamp(until) <= _BUILD["until"] \
                and t - _BUILD["at"] <= pd.Timedelta(hours=1):
            return _BUILD["arms"]
    chain = gfs.for_build(t, until, fetch=fetch.get("gfs"))
    fc = {n: forecast_hours(n, t, until, fetch=fetch.get(n)) for n in ("gefs", "ifs", "aifs")}
    arms = _assemble(chain, fc)
    with _LOCK:
        _BUILD.update(arms=arms, at=t, until=pd.Timestamp(until))
    return arms


def clear_build() -> None:
    with _LOCK:
        _BUILD.clear()
    gfs.clear_build()


def prune(now, keep_h: float = 96.0) -> int:
    """Delete cached ECMWF and GEFS records of runs more than keep_h hours before now."""
    cut = pd.Timestamp(now).tz_convert("UTC") - pd.Timedelta(hours=keep_h)
    n = 0
    root = config.CACHE / "engine_wx"
    if not root.exists():
        return 0
    for p in root.glob("*/*_f*.*"):
        try:
            if pd.Timestamp(p.name[:8] + "T" + p.name[8:10], tz="UTC") < cut:
                p.unlink()
                n += 1
        except (ValueError, OSError):
            continue
    return n
