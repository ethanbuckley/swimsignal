"""The build adapter: one build's own E. coli forecast rows, read back from the state database, as engine snapshots;
and run_build(), the single call build_site.py makes.

The engine's issue time is the clock when it runs, after production has logged this build's rows; each input says
when it was held, so nothing logged later than that can enter.

Inputs this adapter fills, all from what the build already holds (no request of its own):

  production_p  forecast_points.p_ecoli for the line; valid_at and available_at = the row's own issued_at, which is
                also logged on every engine row as production_issued_at
  rain_48h      forecast_points.rain_48h; valid_at = the time the rain cache fetched the spot's cell from Open-Meteo,
                time_basis "fetch_stamp": Open-Meteo's forecast API does not say which model run it served, so the
                rain is at least this old and its age is understated (every row lists it in fetch_stamp_inputs).
                Production's figure is over the overflows' cells, so the spot's cell is the nearest stamp the build
                keeps. available_at = the row's issued_at. No cache file: valid_at unknown, so the check calls the
                input inconsistent and the models that need it fall back
  base_rate     the base rate by water type of the E. coli model the row is stamped with (as the archive's
                baseline); none for an unknown stamp
  exposure_risk forecast_points.risk for the line: production's sewage exposure for the target day, same times as
                production_p
  om_rain_48h,  production's own E. coli rain windows (ecoli.rain_windows, 48 h and 24 h to 12:00 local on the
  om_rain_24h   target day) recomputed from the build's Open-Meteo cache file for the spot's cell, the file production
                read a few minutes earlier. Reading the file makes no request. valid_at = the file's fetch stamp,
                time_basis "fetch_stamp" as rain_48h
  gfs_rain_48h, the same windows from NOAA GFS at the same cell centre (gfs.py): valid_at = the cycle's run time,
  gfs_rain_24h  available_at = NOAA's Last-Modified for the newest record used, both exact. Fetched once per build
                for all cells, time-boxed (gfs.MAX_SECONDS); not installed or not in time = missing, so recipe_gfs
                falls back to production and says why

Not filled yet, so the models that need them would fall back to production and say so on every row: rain_obs_24h (the
radar shadow or the EA rain gauges would fill it), rain_fcst_day (a weather model run with its own issue time) and
flow_ratio (EA flood-monitoring flow). Each is a named next step in docs/FORECAST-ENGINE-2026-12.md.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import config
from dipcast.engine.inputs import Snapshot, Value

log = logging.getLogger(__name__)

WINDOW_H = 3.0          # rows issued within this many hours before the build's time belong to this build
TZ = "Europe/London"


def enabled() -> bool:
    return bool(getattr(config, "ENGINE_SHADOW", False))


def trial_end() -> pd.Timestamp | None:
    """DIPCAST_ENGINE_SHADOW_UNTIL (an ISO time, UTC if no zone): the trial's automatic end. Unset = no end. A value
    that does not parse ends the trial at once, so a typo cannot leave it running."""
    v = getattr(config, "ENGINE_SHADOW_UNTIL", "")
    if not v:
        return None
    try:
        t = pd.Timestamp(v)
        return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    except (ValueError, TypeError):
        return pd.Timestamp("1970-01-01", tz="UTC")


REPLICA_TOL = 1e-9


def replica_check(rows: pd.DataFrame, df: pd.DataFrame) -> dict:
    """recipe_om against production's own p_ecoli_plain on the same lines: it is the same model with the same rain, so
    they should agree. A disagreement means the engine does not reproduce production's inputs, and then recipe_gfs's
    difference from production cannot be read as the weather provider's."""
    if rows is None or rows.empty or "p_ecoli_plain" not in df:
        return {"n": 0}
    own = rows[(rows["model"] == "recipe_om") & (rows["row_kind"] == "own")]
    if own.empty:
        return {"n": 0}
    ref = df.assign(target_day=pd.to_datetime(df["target_day"]).dt.date.astype(str))
    m = own.assign(target_day=own["target_day"].astype(str)).merge(
        ref[["lat", "lon", "target_day", "p_ecoli_plain"]], on=["lat", "lon", "target_day"])
    m = m[m["p_ecoli_plain"].notna()]
    if m.empty:
        return {"n": 0}
    d = (m["p_model"] - m["p_ecoli_plain"]).abs()
    return {"n": int(len(m)), "max_abs_diff": float(d.max()), "n_over_tol": int((d > REPLICA_TOL).sum()),
            "tol": REPLICA_TOL}


def read_rows(now, path: Path | None = None, window_h: float = WINDOW_H) -> pd.DataFrame:
    """The latest issue of each spot's E. coli lines within window_h hours before now."""
    from dipcast.forecast_log import _LOCK, _conn
    now = pd.Timestamp(now)
    with _LOCK:
        con = _conn(path)
        try:
            df = con.execute("""
                SELECT epoch_ms(issued_at) AS issued_ms, lat, lon, mode, target_day, lead, p_ecoli, rain_48h, version,
                       risk, p_ecoli_plain
                FROM forecast_points
                WHERE issued_at > ? AND issued_at <= ? AND (p_ecoli IS NOT NULL OR rain_48h IS NOT NULL)
                QUALIFY issued_at = max(issued_at) OVER (PARTITION BY lat, lon)""",
                             [(now - pd.Timedelta(hours=window_h)).to_pydatetime(), now.to_pydatetime()]).df()
        finally:
            con.close()
    df["issued_at"] = pd.to_datetime(df["issued_ms"], unit="ms", utc=True)
    return df.drop(columns="issued_ms")


def rain_issue_time(lat: float, lon: float, cache: Path | None = None) -> pd.Timestamp | None:
    from dipcast.ingest import rainfall
    try:
        cl, cn = rainfall.grid_cell(lat, lon)
        p = Path(cache or rainfall.CACHE) / f"forecast_{rainfall.cell_key(float(cl), float(cn))}.parquet"
        if not p.exists():
            return None
        t = pd.read_parquet(p, columns=["issued_at"])["issued_at"]
        return pd.Timestamp(pd.to_datetime(t, utc=True).min()) if len(t) else None
    except Exception as e:  # noqa: BLE001 - an unreadable cache leaves the time unknown
        log.info("engine: no rain issue time for %.3f,%.3f: %s", lat, lon, e)
        return None


def _cell(lat: float, lon: float) -> tuple[float, float]:
    from dipcast.ingest import rainfall
    cl, cn = rainfall.grid_cell(lat, lon)
    return float(cl), float(cn)


def _ends(target_days) -> pd.DatetimeIndex:
    """The window ends: 12:00 Europe/London wall-clock time on each target day (features.window_end), in local time.
    Production intends the same, but adds 12 h to local midnight (model/forecast.py), which slips an hour on the two
    clock-change days; see docs/ENGINE-SHADOW-TRIAL-2026-12.md section 8."""
    from dipcast.engine.features import window_end
    return pd.DatetimeIndex([window_end(d).tz_convert(TZ) for d in pd.to_datetime(list(target_days))])


def om_windows(lat: float, lon: float, target_days, cache: Path | None = None):
    """{target_day iso: (r48, r24)} and the file's fetch stamp, from the spot cell's Open-Meteo cache file, by
    production's own rule. Reads the file only: no request. ({}, None) with no file."""
    from dipcast.ingest import rainfall
    from dipcast.model import ecoli
    try:
        p = Path(cache or rainfall.CACHE) / f"forecast_{rainfall.cell_key(*_cell(lat, lon))}.parquet"
        if not p.exists():
            return {}, None
        f = pd.read_parquet(p, columns=["time", "precip_mm", "issued_at"])
        if f.empty:
            return {}, None
        hourly = f.assign(time=pd.to_datetime(f["time"], utc=True).dt.tz_convert(TZ)).set_index("time")["precip_mm"]
        days = sorted({pd.Timestamp(d).date().isoformat() for d in target_days})
        r48, r24 = ecoli.rain_windows(hourly.sort_index(), _ends(days))
        stamp = pd.Timestamp(pd.to_datetime(f["issued_at"], utc=True).min())
        return {d: (a, b) for d, a, b in zip(days, r48, r24, strict=True)}, stamp
    except Exception as e:  # noqa: BLE001 - an unreadable file leaves the input missing
        log.info("engine: no Open-Meteo windows for %.3f,%.3f: %s", lat, lon, e)
        return {}, None


def _fetchers(fetch) -> dict | None:
    """Test doubles: one callable stands for every provider; a dict maps provider names to callables."""
    if fetch is None:
        return None
    return fetch if isinstance(fetch, dict) else {n: fetch for n in ("gfs", "gefs", "ifs", "aifs")}


def arm_windows(df: pd.DataFrame, issued_at, fetch=None) -> tuple[dict, dict]:
    """For each weather arm (wx.ARMS): {(cell, target_day iso): (r48, r24)} for every line's cell and day, and what
    happened ({arm: state, cycle, published, ...}, plus the ledger and each provider's state). One fetch per build,
    shared with the overflow runs (wx.for_build). Missing when pygrib is not installed or a provider fails."""
    from dipcast.engine import gfs, wx
    from dipcast.model import ecoli
    info: dict = {"state": "not run"}
    if df.empty:
        return {}, info
    cells = sorted({_cell(float(a), float(b)) for a, b in zip(df["lat"], df["lon"], strict=True)})
    days = sorted({pd.Timestamp(d).date().isoformat() for d in df["target_day"]})
    ends = _ends(days)
    try:
        if fetch is None:
            import pygrib  # noqa: F401 - the optional `engine` extra; without it the weather arms are missing
        arms = wx.for_build(issued_at, ends.max(), fetch=_fetchers(fetch))
    except Exception as e:  # noqa: BLE001
        return {}, {"state": f"error: {e}" if str(e) else type(e).__name__, "ledger": dict(gfs.LEDGER)}
    out: dict = {}
    info = {"ledger": dict(gfs.LEDGER), "providers": arms.get("_providers", {})}
    for arm in wx.ARMS:
        res = arms.get(arm) or {}
        info[arm] = {"state": res.get("state"), "cycle": str(res.get("cycle")), "published": str(res.get("published")),
                     **({"cycles": res["cycles"]} if "cycles" in res else {}),
                     "_ts": (res.get("cycle"), res.get("published"), res.get("ingested_at"))}
        series = gfs.sample(res, cells) if res.get("grid") is not None else None
        if series is None:
            continue
        win = {}
        for k, c in enumerate(cells):
            hourly = series[k].copy()
            hourly.index = hourly.index.tz_convert(TZ)
            r48, r24 = ecoli.rain_windows(hourly, ends)
            for d, a, b in zip(days, r48, r24, strict=True):
                win[(c, d)] = (a, b)
        out[arm] = win
    return out, info


def public_info(info: dict) -> dict:
    return {k: ({kk: vv for kk, vv in v.items() if kk != "_ts"} if isinstance(v, dict) else v) for k, v in info.items()}


ARM_NAMES = {"gfs": "NOAA GFS", "aifs": "ECMWF AIFS-single", "mm4": "equal mean of GFS, GEFS mean, IFS, AIFS"}


def snapshots(df: pd.DataFrame, base_rates: dict | None = None, rain_times=rain_issue_time,
              issued_at=None, om=om_windows, arm_win: dict | None = None, arm_info: dict | None = None,
              exposures=None) -> list[Snapshot]:
    """One snapshot per line. issued_at: the engine's issue time (default: each row's own issued_at)."""
    from dipcast import verification_archive as va
    if df.empty:
        return []
    if base_rates is None:
        try:
            base_rates = va.ecoli_base_rates()
        except Exception as e:  # noqa: BLE001
            log.info("engine: no base rates: %s", e)
            base_rates = {}
    locs = va._point_locations(df)
    cells: dict = {}
    out = []
    for i, r in df.iterrows():
        t = pd.Timestamp(r["issued_at"])
        when = t if issued_at is None else pd.Timestamp(issued_at).tz_convert("UTC")
        vals = {}
        if pd.notna(r["p_ecoli"]):
            vals["production_p"] = Value("production_p", float(r["p_ecoli"]), t, t, "forecast_points.p_ecoli")
        if pd.notna(r["rain_48h"]):
            key = (round(float(r["lat"]), 3), round(float(r["lon"]), 3))
            if key not in cells:
                cells[key] = rain_times(float(r["lat"]), float(r["lon"]))
            vals["rain_48h"] = Value("rain_48h", float(r["rain_48h"]), cells[key], t, "forecast_points.rain_48h",
                                     "fetch_stamp")
        stamp = re.search(r"ecoli=([0-9a-f]{8})", str(r.get("version") or ""))
        rate = (base_rates.get(stamp.group(1), {}) if stamp else {}).get(r["mode"])
        if rate is not None:
            vals["base_rate"] = Value("base_rate", float(rate), t, t, f"E. coli model {stamp.group(1)} base rate")
        day = pd.Timestamp(r["target_day"]).date().isoformat()
        if "risk" in r and pd.notna(r["risk"]):
            vals["exposure_risk"] = Value("exposure_risk", float(r["risk"]), t, t, "forecast_points.risk")
        if om is not None:
            ck = _cell(float(r["lat"]), float(r["lon"]))
            if ("om", ck) not in cells:
                cells[("om", ck)] = om(float(r["lat"]), float(r["lon"]), df["target_day"])
            win, stamp = cells[("om", ck)]
            if day in win and np.isfinite(win[day][0]) and np.isfinite(win[day][1]):
                for h, v in (("48h", win[day][0]), ("24h", win[day][1])):
                    vals[f"om_rain_{h}"] = Value(f"om_rain_{h}", float(v), stamp, t,
                                                 "Open-Meteo cache, ecoli.rain_windows", "fetch_stamp", ingested_at=stamp)
        ck = _cell(float(r["lat"]), float(r["lon"]))
        for arm, win in (arm_win or {}).items():
            g = win.get((ck, day))
            if g is not None and np.isfinite(g[0]) and np.isfinite(g[1]):
                cyc, pub, ing = arm_info[arm]["_ts"]
                for h, v in (("48h", g[0]), ("24h", g[1])):
                    vals[f"{arm}_rain_{h}"] = Value(f"{arm}_rain_{h}", float(v), cyc, pub,
                                                    f"{ARM_NAMES[arm]} {cyc}", ingested_at=ing)
        if exposures is not None:
            e = exposures(float(r["lat"]), float(r["lon"]), day)
            if e is not None:
                if np.isfinite(e["om"]):
                    vals["exposure_om"] = Value("exposure_om", e["om"], e.get("om_stamp"), e["issued_at"],
                                                "engine/exposure.py, Open-Meteo single forecast", "fetch_stamp")
                for arm, a in e.get("arms", {}).items():
                    if not np.isfinite(a["value"]):
                        continue
                    if a["cycle"] is None:   # no overflow upstream: no weather in it
                        vals[f"exposure_{arm}"] = Value(f"exposure_{arm}", a["value"], e["issued_at"], e["issued_at"],
                                                        "engine/exposure.py, no overflow upstream")
                    else:
                        vals[f"exposure_{arm}"] = Value(
                            f"exposure_{arm}", a["value"], a["cycle"],
                            max(pd.Timestamp(a["published"]), pd.Timestamp(e["issued_at"])),
                            f"engine/exposure.py, {ARM_NAMES[arm]} {a['cycle']}")
        out.append(Snapshot(when, str(locs.at[i]), float(r["lat"]), float(r["lon"]), str(r["mode"]),
                            pd.Timestamp(r["target_day"]).date().isoformat(), int(r["lead"]), vals))
    return out


def run_build(now, gfs_fetch=None) -> dict:
    """The build's call: off unless DIPCAST_ENGINE_SHADOW=1 and before DIPCAST_ENGINE_SHADOW_UNTIL. Never raises;
    returns what happened for the health."""
    if not enabled():
        return {"on": False}
    until = trial_end()
    if until is not None and pd.Timestamp(now).tz_convert("UTC") >= until:
        return {"on": False, "ended": str(until)}
    from dipcast.engine import engine, gfs, models
    try:
        reg = models.load()
        # The build's `generated` is set before its forecasts are logged, so the rows are read up to the clock.
        clock = max(pd.Timestamp(now).tz_convert("UTC"), pd.Timestamp.now(tz="UTC"))
        df = read_rows(clock)
        gwin, ginfo = arm_windows(df, clock, fetch=gfs_fetch)
        from dipcast.engine import exposure
        snaps = snapshots(df, issued_at=clock, arm_win=gwin, arm_info=ginfo, exposures=exposure.lookup)
        rows, sn, summary = engine.issue(snaps, reg, engine.last_issues(now=clock), ran_at=clock)
        summary["written"] = engine.write(rows, sn)
        summary["replica"] = replica_check(rows, df)
        summary["exposure_replica"] = exposure.replica()
        summary["weather"] = public_info(ginfo)
        try:
            from dipcast.engine import wx
            summary["weather"]["pruned"] = gfs.prune(clock) + wx.prune(clock)
        except Exception as e:  # noqa: BLE001
            log.info("engine: gfs prune: %s", e)
        from dipcast.engine import monitor
        summary["report"] = monitor.write_report(clock, reg, extra={"weather": summary["weather"], "replica": summary["replica"],
                                                                    "exposure_replica": summary["exposure_replica"]})
        exposure.reset()
        from dipcast.engine import wx
        wx.clear_build()
        return {"on": True, **summary}
    except Exception as e:  # noqa: BLE001 - a shadow must never fail the build
        log.warning("engine shadow failed: %s", e)
        return {"on": True, "error": str(e) or type(e).__name__}
