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

Not filled yet, so the models that need them fall back to production and say so on every row: rain_obs_24h (the
radar shadow or the EA rain gauges would fill it), rain_fcst_day (a weather model run with its own issue time) and
flow_ratio (EA flood-monitoring flow). Each is a named next step in docs/FORECAST-ENGINE-2026-12.md.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd

from dipcast import config
from dipcast.engine.inputs import Snapshot, Value

log = logging.getLogger(__name__)

WINDOW_H = 3.0          # rows issued within this many hours before the build's time belong to this build
TZ = "Europe/London"


def enabled() -> bool:
    return bool(getattr(config, "ENGINE_SHADOW", False))


def read_rows(now, path: Path | None = None, window_h: float = WINDOW_H) -> pd.DataFrame:
    """The latest issue of each spot's E. coli lines within window_h hours before now."""
    from dipcast.forecast_log import _LOCK, _conn
    now = pd.Timestamp(now)
    with _LOCK:
        con = _conn(path)
        try:
            df = con.execute("""
                SELECT epoch_ms(issued_at) AS issued_ms, lat, lon, mode, target_day, lead, p_ecoli, rain_48h, version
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


def snapshots(df: pd.DataFrame, base_rates: dict | None = None, rain_times=rain_issue_time,
              issued_at=None) -> list[Snapshot]:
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
        out.append(Snapshot(when, str(locs.at[i]), float(r["lat"]), float(r["lon"]), str(r["mode"]),
                            pd.Timestamp(r["target_day"]).date().isoformat(), int(r["lead"]), vals))
    return out


def run_build(now) -> dict:
    """The build's call: off unless DIPCAST_ENGINE_SHADOW=1. Never raises; returns what happened for the health."""
    if not enabled():
        return {"on": False}
    from dipcast.engine import engine, models
    try:
        reg = models.load()
        # The build's `generated` is set before its forecasts are logged, so the rows are read up to the clock.
        clock = max(pd.Timestamp(now).tz_convert("UTC"), pd.Timestamp.now(tz="UTC"))
        snaps = snapshots(read_rows(clock), issued_at=clock)
        rows, sn, summary = engine.issue(snaps, reg, engine.last_issues(now=clock), ran_at=clock)
        summary["written"] = engine.write(rows, sn)
        from dipcast.engine import monitor
        summary["report"] = monitor.write_report(clock, reg)
        return {"on": True, **summary}
    except Exception as e:  # noqa: BLE001 - a shadow must never fail the build
        log.warning("engine shadow failed: %s", e)
        return {"on": True, "error": str(e) or type(e).__name__}
