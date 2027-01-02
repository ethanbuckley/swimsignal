"""Rain at a place day by day, for the Rain tile on a place's page (docs/DESIGN.md, "Rain day by day on a place's
page", 19 December 2026): the last PAST_DAYS days and the forecast's days, split at the hour the rain was fetched.

All of it comes from the build's own Open-Meteo forecast cache (rainfall.fetch_forecast): the file for the place's
square, forecast_<cell>.parquet, which already holds 31 past days and the forecast days, hourly. No request is made.

What the numbers are. Hours before the fetch are the weather model's own record of the rain (Open-Meteo keeps the
first hours of each run), not a rain gauge: the page calls them estimated, never measured. Hours after the fetch are
the forecast. Open-Meteo gives each hour's rain as the total over the hour before its time stamp, so an hour belongs
to the UK day its first minute falls in, and to the past only if its time stamp is at or before the fetch.

A day's total needs at least COVER of its hours; with fewer it is None, which the page says as "no figure", never
as no rain. A file older than MAX_AGE_S at the build gives no timeline at all.

Where the place reads one of the river-level-ahead gauges (data/research/river_level_ahead.v1.json lists each
gauge's spots and catchment squares), the same days over that gauge's catchment as well, as the mean of its squares
(river_level_ahead.catchment_rain, the same rule: at least half its squares fresh). No other catchment mean exists in
the build, so no other place gets one.

At places whose square has the cached archive for all of 2023 to 2025, `week` classes the last 7 days against the
same weeks in those years (rain_week.py). Nothing says "usual": three years is not a norm. It sets no level, colour
or alert, and nothing is logged.
"""

from __future__ import annotations

import logging
import time
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import config, rain_week

log = logging.getLogger(__name__)

RULE = "rain-days-v1"
PAST_DAYS = 7
COVER = 0.9            # share of a day's hours a total needs (the beach gauges' cover rule, beach_gauges.py)
MAX_AGE_S = 24 * 3600  # rainfall.STALE_MAX_AGE_S: the oldest cached forecast the build itself still uses
LOCAL_TZ = "Europe/London"


def _cell_file(lat: float, lon: float, cache_dir: Path) -> Path:
    from dipcast.ingest.rainfall import cell_key, grid_cell
    cl, cn = grid_cell(lat, lon)
    return cache_dir / f"forecast_{cell_key(float(cl), float(cn))}.parquet"


def _hourly(df: pd.DataFrame) -> pd.Series:
    t = pd.to_datetime(df["time"], utc=True)
    return pd.Series(np.asarray(df["precip_mm"], dtype=float), index=t).sort_index()


def days(hourly: pd.Series, split: pd.Timestamp, today: pd.Timestamp, past_days: int = PAST_DAYS,
         ahead_days: int = config.FORECAST_DAYS) -> list[dict]:
    """[{date, fallen?, ahead?}] for the past_days UK days before `today`, today, and the ahead_days - 1 after it.
    `fallen` is the hours stamped at or before `split`, `ahead` those after it; a day has only the keys its hours give
    (today has both). A value is the total to 0.1 mm, or None where under COVER of that part's hours have a figure.
    A file fetched before today began (a build just after midnight on the evening's rain) splits an earlier day, so
    the list starts that many days sooner: there are always past_days whole days before the day the fetch fell in."""
    if hourly.empty:
        return []
    vals = hourly if hourly.index.tz is not None else hourly.tz_localize("UTC")
    vals = vals.tz_convert("UTC").groupby(level=0).last()
    t0 = pd.Timestamp(today).date()
    # The UK day of the first forecast hour: stamps run 01:00 to 24:00, so an hour belongs to the day it starts in.
    first_ahead = pd.Timestamp(split).tz_convert("UTC").floor("h") + pd.Timedelta(hours=1)
    fetch_day = (first_ahead.tz_convert(LOCAL_TZ) - pd.Timedelta(hours=1)).date()
    out = []
    for k in range(-past_days - max(0, (t0 - fetch_day).days), ahead_days):
        d = t0 + timedelta(days=k)
        start, end = pd.Timestamp(d.isoformat(), tz=LOCAL_TZ), pd.Timestamp((d + timedelta(days=1)).isoformat(), tz=LOCAL_TZ)
        # Every hour stamp the day should have (23 or 25 on a clock-change day), and the figure for each, if any.
        stamps = pd.date_range(start + pd.Timedelta(hours=1), end, freq="h").tz_convert("UTC")
        v = vals.reindex(stamps)
        row = {"date": d.isoformat()}
        for key, part in (("fallen", v[stamps <= split]), ("ahead", v[stamps > split])):
            if len(part) == 0:
                continue
            row[key] = round(float(np.nansum(part)), 1) if part.notna().sum() >= COVER * len(part) else None
        out.append(row)
    return out


def timeline(lat: float, lon: float, now: pd.Timestamp, cache_dir: Path | None = None,
             wall: float | None = None) -> dict | None:
    """The place's own square: {rule, fetched_at, days} or None (no file, an unreadable one, or one older than
    MAX_AGE_S). `wall` is the clock the file's age is read against (time.time() by default)."""
    cache_dir = cache_dir or config.CACHE / "rain"
    p = _cell_file(lat, lon, cache_dir)
    wall = time.time() if wall is None else wall
    try:
        mtime = p.stat().st_mtime
        if wall - mtime > MAX_AGE_S:
            return None
        hourly = _hourly(pd.read_parquet(p, columns=["time", "precip_mm"]))
    except (OSError, ValueError, KeyError) as e:
        log.debug("rain timeline: %s: %s", p.name, e)
        return None
    split = pd.Timestamp(mtime, unit="s", tz="UTC")
    today = pd.Timestamp(now).tz_convert(LOCAL_TZ).normalize()
    rows = days(hourly, split, today)
    if not rows:
        return None
    return {"rule": RULE, "fetched_at": split.tz_convert(LOCAL_TZ).floor("min").isoformat(), "days": rows}


def catchment(spot_id: str, split: pd.Timestamp, today: pd.Timestamp, cache_dir: Path | None = None,
              wall: float | None = None) -> dict | None:
    """The catchment above the river-level-ahead gauge this place reads, or None: {gauge, river, squares, used, days}."""
    from dipcast import river_level_ahead as rla
    cache_dir = cache_dir or config.CACHE / "rain"
    wall = time.time() if wall is None else wall
    try:
        gs = rla.gauges()
    except Exception as e:  # noqa: BLE001 - an optional line
        log.debug("rain timeline: no gauges: %s", e)
        return None
    g = next((g for g in gs.values() if spot_id in (g.get("spots") or [])), None)
    if not g or not g.get("cells"):
        return None
    rain, used = rla.catchment_rain(g["cells"], cache_dir, wall)
    if rain is None or rain.empty:
        return None
    rows = days(_hourly(rain.rename("precip_mm").rename_axis("time").reset_index()), split, today)
    if not rows:
        return None
    return {"gauge": g.get("label"), "river": g.get("river"), "squares": len(g["cells"]), "used": int(used), "days": rows}


def day_totals(results: list[dict]) -> None:
    """`rain_mm` on each weather day that rain_timeline covers: what had fallen by the fetch and what is still forecast,
    from the model. Plan's and Home's lighter file keeps `weather` and not the timeline."""
    for r in results:
        days_ = {d["date"]: d for d in (r.get("rain_timeline") or {}).get("days") or []}
        for x in (r.get("weather") or {}).get("days") or []:
            d = days_.get(x.get("date"))
            if d is None:
                continue
            parts = [d[k] for k in ("fallen", "ahead") if k in d]
            if parts and all(v is not None for v in parts):
                x["rain_mm"] = round(sum(parts), 1)


def attach(results: list[dict], now: pd.Timestamp, cache_dir: Path | None = None, wall: float | None = None) -> int:
    """`rain_timeline` on each listed place the forecast has, from the cache; returns how many got one. Never raises."""
    n = 0
    for r in results:
        if r.get("error") or r.get("lat") is None or r.get("lon") is None:
            continue
        try:
            t = timeline(float(r["lat"]), float(r["lon"]), now, cache_dir, wall)
            if t is None:
                continue
            split = pd.Timestamp(t["fetched_at"]).tz_convert("UTC")
            today = pd.Timestamp(now).tz_convert(LOCAL_TZ).normalize()
            c = catchment(str(r.get("id")), split, today, cache_dir, wall)
            if c is not None:
                t["catchment"] = c
            w = rain_week.compare(float(r["lat"]), float(r["lon"]), t["days"])
            if w is not None:
                t["week"] = w
            r["rain_timeline"] = t
            n += 1
        except Exception as e:  # noqa: BLE001 - one place's rain must not stop the build
            log.warning("rain timeline: %s: %s", r.get("id"), e)
    return n
