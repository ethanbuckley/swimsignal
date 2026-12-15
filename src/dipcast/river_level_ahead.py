"""River level on the next days at the spot gauges (RIVER-LEVEL-AHEAD, docs/RIVER-LEVEL-AHEAD-2026-12.md).

The frozen models of the backtest (docs/river-level-ahead/frozen_models.pkl, copied byte for byte to data/research/ so
the build reads no page source; read once 15 Dec 2026: days 1 to 3 pass, day 4 fails) run on the live inputs at the 44 gauges the read scored (data/research/river_level_ahead.v1.json). Two
switches, both off by default:

- DIPCAST_RIVER_LEVEL_AHEAD_SHADOW=1: once a UTC day, at the first build at or after 06:00 UTC, one row a gauge and
  lead (1 to 4) in the state database's own table, with persistence (the level now) and climatology beside the
  forecast. A log: nothing reaches the site from it alone. It stops after LAST_ISSUE_DAY.
- DIPCAST_RIVER_LEVEL_AHEAD=a, b or c: the same rows also go on river places' pages for days 1 to 3, in the wording
  the letter picks (src/dipcast/site/dayplan.js, levelAhead). Ethan picks the letter; any other value is off.

Inputs, as the backtest's: the gauge's latest flood-monitoring reading (at most 24 h old), the readings 24 h and 72 h
before it, yesterday's (UTC) mean, the catchment's hourly rain from the build's own forecast cache (no request), and
the gauge's climatology. Known differences from the backtest: raw live readings, not quality-checked ones; today's
rain from the newest run, not the day before's; the catchment mean over the cells the build holds fresh (at least
half of the gauge's cells, or no forecast). The one request it adds is the gauge's last LIMIT readings, once a day.
Nothing here changes a pollution forecast or level, and nothing can stop a build.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import pickle
import time
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
GAUGES_FILE = ROOT / "data" / "research" / "river_level_ahead.v1.json"
MODELS_FILE = ROOT / "data" / "research" / "river_level_ahead_models.v1.pkl"   # docs/river-level-ahead/frozen_models.pkl, byte for byte
MODELS_SHA256 = "8c8a1f535ee8f4ad595bf623844214a289b90b8f4d9c00bab20138f75d23babf"
TABLE = "shadow_river_level_ahead_v1"
COLUMNS = ("issued_at", "issue_day", "gauge", "lead", "target_day", "now_m", "now_at", "pred_m", "pred_band",
           "now_band", "clim_m", "cells_used", "cells_total", "models", "version")
LEADS = (1, 2, 3, 4)          # logged
SHOWN = (1, 2, 3)             # passed the read; day 4 did not
WORDINGS = ("a", "b", "c")
FIRST_HOUR_UTC = 6
LAST_ISSUE_DAY = date(2027, 5, 31)
LIMIT = 500                   # about five days of 15-minute readings: enough for 72 h back and yesterday's mean
NOW_MAX_AGE_H = 24
MIN_READINGS_DAY = 80
MIN_RAIN_HOURS = 20
RAIN_MAX_AGE_S = 6 * 3600
BANDS = (0.15, 0.6, 1.0)
BAND_NAMES = ("low", "normal", "high", "very high")   # flows.RiverState.label
SAME_SHARE = 0.1              # a change under a tenth of the usual range is "about the same as today"


def feats(lead: int) -> list[str]:
    """The frozen models' inputs, in order (scripts/river_level_ahead/model.py, feats; a test keeps them equal)."""
    return (["now_idx", "d24_idx", "d72_idx", "yday_idx", "anom_idx", "clim_gap_idx", "r_past1", "r_past3", "r_past7",
             "doy_sin", "doy_cos", "range_m", "f_d0"] + [f"f_d{j}" for j in range(1, lead + 1)])


def band(idx: float) -> str:
    return BAND_NAMES[int(np.digitize([idx], BANDS)[0])]


def setting() -> str:
    v = os.environ.get("DIPCAST_RIVER_LEVEL_AHEAD", "").strip().lower()
    return v if v in WORDINGS else ""


def shadow_on() -> bool:
    return os.environ.get("DIPCAST_RIVER_LEVEL_AHEAD_SHADOW", "") == "1"


@lru_cache(maxsize=1)
def gauges() -> dict:
    return json.loads(GAUGES_FILE.read_text())["gauges"]


@lru_cache(maxsize=1)
def models() -> dict | None:
    """The frozen models, or None (and the feature off) if the file is not the one the read scored."""
    try:
        raw = MODELS_FILE.read_bytes()
    except OSError:
        return None
    if hashlib.sha256(raw).hexdigest() != MODELS_SHA256:
        log.warning("river level ahead: model file is not the frozen one; off")
        return None
    return pickle.loads(raw)   # noqa: S301 - the repository's own file, checked against its frozen hash


def ref_of(measure: str | None) -> str | None:
    """The station reference in a flood-monitoring level measure id ("F1903-level-stage-i-15_min-m" -> "F1903")."""
    if not measure or "-level" not in measure:
        return None
    return measure.split("-level", 1)[0]


# ------------------------------------------------------------------ inputs
def at_or_before(s: pd.Series, t: pd.Timestamp, max_age_h: float) -> float:
    s = s[s.index <= t]
    if s.empty or (t - s.index[-1]) > pd.Timedelta(hours=max_age_h):
        return float("nan")
    return float(s.iloc[-1])


def catchment_rain(cells: list[str], cache_dir: Path, now: float) -> tuple[pd.Series | None, int]:
    """Hourly catchment-mean rain from the build's forecast cache files (rainfall.fetch_forecast): past and forecast
    hours of the newest run. None when fewer than half the cells have a file no older than RAIN_MAX_AGE_S."""
    frames = []
    for c in cells:
        p = cache_dir / f"forecast_{c}.parquet"
        try:
            if now - p.stat().st_mtime > RAIN_MAX_AGE_S:
                continue
            d = pd.read_parquet(p, columns=["time", "precip_mm"])
        except (OSError, ValueError, KeyError):
            continue
        frames.append(d.set_index("time")["precip_mm"])
    if len(frames) * 2 < len(cells):
        return None, len(frames)
    return pd.concat(frames, axis=1).mean(axis=1, skipna=True).sort_index(), len(frames)


def features(g: dict, readings: list[tuple[str, float]], rain: pd.Series, issued: pd.Timestamp) -> dict | None:
    """One issue's inputs, as model.py's build makes them for issue day D0 = issued's UTC day. None without a level now."""
    lv = pd.Series({pd.Timestamp(t): v for t, v in readings}, dtype=float).sort_index()
    if lv.empty:
        return None
    if lv.index.tz is None:
        lv.index = lv.index.tz_localize("UTC")
    d0 = issued.tz_convert("UTC").normalize()
    now_t = lv.index[lv.index <= issued].max() if (lv.index <= issued).any() else None
    if now_t is None or issued - now_t > pd.Timedelta(hours=NOW_MAX_AGE_H):
        return None
    now = float(lv[now_t])
    low, high = g["low"], g["high"]
    rng = high - low
    clim = g["clim_m"]

    def c(day: pd.Timestamp) -> float:
        v = clim[day.day_of_year - 1]
        return float("nan") if v is None else v

    yday = lv[(lv.index >= d0 - pd.Timedelta(days=1)) & (lv.index < d0)]
    r = rain.copy()
    if r.index.tz is None:
        r.index = r.index.tz_localize("UTC")

    def window(h: int) -> float:
        w = r[(r.index >= d0 - pd.Timedelta(hours=h)) & (r.index < d0)]
        return float(w.sum()) if w.notna().sum() >= 0.8 * h else float("nan")

    def day(k: int) -> float:
        w = r[(r.index >= d0 + pd.Timedelta(days=k)) & (r.index < d0 + pd.Timedelta(days=k + 1))]
        return float(w.sum()) if w.notna().sum() >= MIN_RAIN_HOURS else float("nan")

    doy = d0.day_of_year
    out = {"now_m": now, "now_at": now_t, "range_m": rng, "low": low,
           "now_idx": (now - low) / rng,
           "d24_idx": (now - at_or_before(lv, now_t - pd.Timedelta(hours=24), 3)) / rng,
           "d72_idx": (now - at_or_before(lv, now_t - pd.Timedelta(hours=72), 3)) / rng,
           "yday_idx": (float(yday.mean()) - low) / rng if len(yday) >= MIN_READINGS_DAY else float("nan"),
           "anom_idx": (now - c(d0)) / rng,
           "r_past1": window(24), "r_past3": window(72), "r_past7": window(168),
           "doy_sin": float(np.sin(2 * np.pi * doy / 365.25)), "doy_cos": float(np.cos(2 * np.pi * doy / 365.25)),
           "f_d0": day(0)}
    for j in LEADS:
        out[f"f_d{j}"] = day(j)
    out["clim"] = {k: c(d0 + pd.Timedelta(days=k)) for k in LEADS}
    return out


def forecast(f: dict, mods: dict) -> dict[int, float]:
    """Each lead's predicted day-mean level in metres."""
    out = {}
    for k in LEADS:
        x = dict(f, clim_gap_idx=(f["clim"][k] - f["now_m"]) / f["range_m"])
        row = np.array([[x[n] for n in feats(k)]], dtype=float)
        out[k] = f["now_m"] + float(mods[k].predict(row)[0]) * f["range_m"]
    return out


# ------------------------------------------------------------------ the day's rows
def gauge_measures(results: list[dict]) -> dict[str, str]:
    """{gauge ref: flood-monitoring measure} for the scored gauges that this build's spots read."""
    gs, out = gauges(), {}
    for r in results:
        rs = r.get("river_state") or {}
        ref = ref_of(rs.get("measure"))
        if ref in gs and rs.get("measure"):
            out.setdefault(ref, rs["measure"])
    return out


def rows_for(results: list[dict], issued: pd.Timestamp, version: str | None, recent=None,
             cache_dir: Path | None = None, now: float | None = None) -> list[tuple]:
    from dipcast.ingest import flows
    recent = recent or (lambda m: flows.recent_levels(m, LIMIT))
    cache_dir = cache_dir or config.CACHE / "rain"
    now = time.time() if now is None else now
    mods, gs, rows = models(), gauges(), []
    if mods is None:
        return rows
    for ref, measure in sorted(gauge_measures(results).items()):
        g = gs[ref]
        try:
            readings = recent(measure)
        except Exception as e:  # noqa: BLE001 - one gauge's failure is that gauge's row missing
            log.info("river level ahead: %s readings failed: %s", ref, e)
            continue
        rain, used = catchment_rain(g["cells"], cache_dir, now)
        if rain is None:
            continue
        f = features(g, readings, rain, issued)
        if f is None:
            continue
        pred = forecast(f, mods)
        d0 = issued.tz_convert("UTC").normalize()
        for k in LEADS:
            rows.append((issued.to_pydatetime(), d0.date(), ref, k, (d0 + pd.Timedelta(days=k)).date(), f["now_m"],
                         f["now_at"].to_pydatetime(), round(pred[k], 3), band((pred[k] - g["low"]) / f["range_m"]),
                         band(f["now_idx"]), f["clim"][k], used, len(g["cells"]), MODELS_SHA256[:16], version))
    return rows


def log_day(results: list[dict], now, version: str | None = None, path=None, recent=None) -> dict:
    """Write today's rows if either switch is on, it is 06:00 UTC or later, and none are there yet. Returns the build's
    health entry. Never raises."""
    show, shadow = setting(), shadow_on()
    if not (show or shadow):
        return {"on": False}
    issued = pd.Timestamp(now).tz_convert("UTC")
    if issued.date() > LAST_ISSUE_DAY and not show:
        return {"on": True, "state": "ended", "rows": 0}
    if issued.hour < FIRST_HOUR_UTC:
        return {"on": True, "state": "before 06:00 UTC", "rows": 0}
    from dipcast.forecast_log import _LOCK, _conn, append_rows
    try:
        with _LOCK:
            con = _conn(path)
            try:
                con.execute(f"""CREATE TABLE IF NOT EXISTS {TABLE} (
                    issued_at TIMESTAMPTZ, issue_day DATE, gauge VARCHAR, lead INTEGER, target_day DATE, now_m DOUBLE,
                    now_at TIMESTAMPTZ, pred_m DOUBLE, pred_band VARCHAR, now_band VARCHAR, clim_m DOUBLE,
                    cells_used INTEGER, cells_total INTEGER, models VARCHAR, version VARCHAR)""")
                if con.execute(f"SELECT count(*) FROM {TABLE} WHERE issue_day = ?", [issued.date()]).fetchone()[0]:
                    return {"on": True, "state": "done today", "rows": 0}
                rows = rows_for(results, issued, version, recent=recent)
                append_rows(con, TABLE, COLUMNS, rows)
            finally:
                con.close()
        return {"on": True, "state": "ok", "rows": len(rows), "gauges": len({r[2] for r in rows})}
    except Exception as e:  # noqa: BLE001 - a log must never fail the build
        log.warning("river level ahead log failed: %s", e)
        return {"on": True, "state": "error", "rows": 0, "error": str(e) or type(e).__name__}


def attach(results: list[dict], now, path=None) -> int:
    """With DIPCAST_RIVER_LEVEL_AHEAD set to a wording letter, today's rows for days 1 to 3 go on each spot whose
    gauge has them, as river_state.ahead: [{day, band, change, level_m}], with river_state.ahead_wording. Returns how
    many spots got them. A forecast, never a reading: the page says so."""
    w = setting()
    if not w:
        return 0
    from dipcast.forecast_log import _LOCK, _conn
    day0 = pd.Timestamp(now).tz_convert("UTC").date()
    try:
        with _LOCK:
            con = _conn(path)
            try:
                got = con.execute(f"""SELECT gauge, lead, target_day, now_m, pred_m, pred_band FROM {TABLE}
                                      WHERE issue_day = ? AND lead <= ?""", [day0, max(SHOWN)]).fetchall()
            finally:
                con.close()
    except Exception as e:  # noqa: BLE001
        log.info("river level ahead: no rows to show: %s", e)
        return 0
    by = {}
    gs = gauges()
    for ref, lead, tday, now_m, pred_m, pb in got:
        rng = gs[ref]["high"] - gs[ref]["low"]
        ch = (pred_m - now_m) / rng
        change = "higher" if ch > SAME_SHARE else "lower" if ch < -SAME_SHARE else "same"
        by.setdefault(ref, []).append({"day": str(tday), "lead": int(lead), "band": pb, "change": change,
                                       "level_m": round(float(pred_m), 2)})
    n = 0
    for r in results:
        rs = r.get("river_state")
        ref = ref_of((rs or {}).get("measure"))
        if rs and not rs.get("stale") and ref in by:
            rs["ahead"] = sorted(by[ref], key=lambda x: x["lead"])
            rs["ahead_wording"] = w
            n += 1
    return n
