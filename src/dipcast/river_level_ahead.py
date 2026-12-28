"""River level on the next days at the spot gauges (RIVER-LEVEL-AHEAD, docs/RIVER-LEVEL-AHEAD-2026-12.md).

The frozen models of the backtest (docs/river-level-ahead/frozen_models.pkl, copied byte for byte to data/research/ so
the build reads no page source; read once 15 Dec 2026: days 1 to 3 pass, day 4 fails) run on the live inputs at the 44 gauges the read scored (data/research/river_level_ahead.v1.json). Two
switches, both off by default:

- DIPCAST_RIVER_LEVEL_AHEAD_SHADOW=1: once a UTC day for each gauge, at the first build at or after 06:00 UTC that
  gets its readings (later builds that day try only the gauges still missing), one row a gauge and
  lead (1 to 4) in the state database's own table, with persistence (the level now) and climatology beside the
  forecast. A log: nothing reaches the site from it alone. It stops after LAST_ISSUE_DAY.
- DIPCAST_RIVER_LEVEL_AHEAD=a, b or c: the same rows also go on river places' pages for days 1 to 3, in the wording
  the letter picks (src/dipcast/site/dayplan.js, levelAhead). Ethan picks the letter; any other value is off.

Inputs, as the backtest's: the gauge's latest flood-monitoring reading (at most 24 h old), the readings 24 h and 72 h
before it, yesterday's (UTC) mean, the catchment's hourly rain from the build's own forecast cache (no request), and
the gauge's climatology. Known differences from the backtest: raw live readings, not quality-checked ones; today's
rain from the newest run, not the day before's; the catchment mean over the cells the build holds fresh (at least
half of the gauge's cells, or no forecast). The one request it adds is the gauge's last LIMIT readings, once a day when it answers (tried again at a later
build when it does not), with a longer wait than the live levels' (READ_TIMEOUT_S).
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
# Gauges whose forecast is not shown (Ethan, 19 Dec 2026: a display choice pending investigation). Still logged.
WITHHELD_FILE = ROOT / "data" / "research" / "river_level_ahead_withheld.json"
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
# The EA answers a 500-reading request in anything from under a second to about 35 s (timed 15 Dec 2026, from 0.7 s
# to 34.9 s, the same request size). The 4 s the page's live levels use (flows.EA_TIMEOUT_S) dropped 24 of the 42
# gauges in the first build with the switch on. This fetch runs once a day, so it can wait: READ_TIMEOUT_S a request,
# READ_TRIES tries, READ_IN_FLIGHT at once, and all of it within READ_DEADLINE_S of wall time.
READ_TIMEOUT_S = 45.0
READ_TRIES = 2
READ_IN_FLIGHT = 6
READ_DEADLINE_S = 300.0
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
@lru_cache(maxsize=1)
def withheld() -> frozenset[str]:
    """The gauge refs whose rows attach() leaves off the page (WITHHELD_FILE). log_day does not read it: the shadow
    log stays complete. An unreadable file withholds nothing and says so in the log."""
    try:
        return frozenset(json.loads(WITHHELD_FILE.read_text())["gauges"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        log.warning("river level ahead: withheld list unreadable, none withheld: %s", e)
        return frozenset()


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
        if ref in gs and rs.get("measure") and not rs.get("kept"):   # kept: the EA did not answer this build
            out.setdefault(ref, rs["measure"])
    return out


SKIP_REASONS = ("readings", "no rain", "no level now")


def read_all(measures: dict[str, str], recent, deadline_s: float | None = None) -> dict[str, object]:
    """{gauge: its readings, or the exception that stopped them} for every gauge in `measures`. READ_IN_FLIGHT at
    once, READ_TRIES tries each; a gauge with no answer by the deadline gets a TimeoutError. Never raises."""
    from concurrent.futures import ThreadPoolExecutor, wait

    deadline_s = READ_DEADLINE_S if deadline_s is None else deadline_s

    def one(measure: str):
        err: BaseException = RuntimeError("no try")
        for _ in range(READ_TRIES):
            try:
                return recent(measure)
            except Exception as e:  # noqa: BLE001 - a failed try is tried again, then that gauge's row is missing
                err = e
        return err

    pool = ThreadPoolExecutor(max_workers=READ_IN_FLIGHT)
    try:
        futs = {ref: pool.submit(one, m) for ref, m in measures.items()}
        wait(futs.values(), timeout=deadline_s)
        return {ref: f.result() if f.done() else TimeoutError(f"no answer within {deadline_s:.0f} s")
                for ref, f in futs.items()}
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def rows_for(results: list[dict], issued: pd.Timestamp, version: str | None, recent=None,
             cache_dir: Path | None = None, now: float | None = None, skipped: dict | None = None,
             done: set[str] | frozenset = frozenset()) -> list[tuple]:
    """Today's rows for the gauges the spots read, less those in `done` (logged earlier today). A gauge that gets no
    rows is added to `skipped` under its reason: "no rain" (fewer than half its catchment cells fresh in the cache;
    checked first, so it costs no request), "readings" (the EA request failed) or "no level now" (no reading in the
    NOW_MAX_AGE_H hours before the issue time)."""
    from dipcast.ingest import flows
    skipped = {} if skipped is None else skipped
    recent = recent or (lambda m: flows.recent_levels(m, LIMIT, timeout=READ_TIMEOUT_S))
    cache_dir = cache_dir or config.CACHE / "rain"
    now = time.time() if now is None else now
    mods, gs, rows = models(), gauges(), []
    if mods is None:
        return rows
    rains, todo = {}, {}
    for ref, measure in sorted(gauge_measures(results).items()):
        if ref in done:
            continue
        rain, used = catchment_rain(gs[ref]["cells"], cache_dir, now)
        if rain is None:
            skipped.setdefault("no rain", []).append(ref)
            continue
        rains[ref], todo[ref] = (rain, used), measure
    got = read_all(todo, recent)
    d0 = issued.tz_convert("UTC").normalize()
    for ref in sorted(got):
        g, readings = gs[ref], got[ref]
        if isinstance(readings, BaseException):
            log.info("river level ahead: %s readings failed: %s", ref, readings)
            skipped.setdefault("readings", []).append(ref)
            continue
        rain, used = rains[ref]
        f = features(g, readings, rain, issued)
        if f is None:
            skipped.setdefault("no level now", []).append(ref)
            continue
        pred = forecast(f, mods)
        for k in LEADS:
            rows.append((issued.to_pydatetime(), d0.date(), ref, k, (d0 + pd.Timedelta(days=k)).date(), f["now_m"],
                         f["now_at"].to_pydatetime(), round(pred[k], 3), band((pred[k] - g["low"]) / f["range_m"]),
                         band(f["now_idx"]), f["clim"][k], used, len(g["cells"]), MODELS_SHA256[:16], version))
    return rows


def fill_rain(measures: dict[str, str], done: set[str] | frozenset = frozenset(), fetch=None, spare=None,
              cache_dir: Path | None = None, now: float | None = None) -> dict:
    """Ask Open-Meteo for the catchment cells the build's own users left without a fresh forecast, for the gauges
    that would otherwise have no rain: only the cells missing or older than RAIN_MAX_AGE_S, one call a cell
    (rainfall.forecast_weight), and only from spare calls, by the rule the directories' air uses (build_site.
    directory_air: spare after the planned users and the ensemble's unused day). Never raises."""
    from dipcast.ingest import rainfall
    cache_dir = cache_dir or config.CACHE / "rain"
    now = time.time() if now is None else now
    fetch = fetch or (lambda cells: rainfall.fetch_forecast(cells, attempts=2, what="river_level_ahead"))
    spare = spare or (lambda w: rainfall.spare_for(
        w + max(0.0, rainfall.ENSEMBLE_DAILY_CALLS - float(rainfall.calls_today()["by"].get("ensemble", 0.0)))))
    gs, need, short = gauges(), set(), 0
    for ref in measures:
        if ref in done or catchment_rain(gs[ref]["cells"], cache_dir, now)[0] is not None:
            continue
        short += 1
        for c in gs[ref]["cells"]:
            p = cache_dir / f"forecast_{c}.parquet"
            try:
                if now - p.stat().st_mtime <= RAIN_MAX_AGE_S:
                    continue
            except OSError:
                pass
            need.add(c)
    out = {"gauges_short": short, "cells": len(need), "calls": 0.0, "held": False}
    if not need:
        return out
    try:
        weight = rainfall.forecast_weight(len(need))
        if not spare(weight):
            return {**out, "held": True}
        fetch([tuple(float(x) for x in c.split("_")) for c in sorted(need)])
        out["calls"] = weight
    except Exception as e:  # noqa: BLE001 - missing rain is that gauge's row missing, never a failed build
        log.info("river level ahead: rain fill failed: %s", e)
        out["error"] = str(e) or type(e).__name__
    return out


def _logged_today(con, day: date) -> set[str]:
    return {r[0] for r in con.execute(f"SELECT DISTINCT gauge FROM {TABLE} WHERE issue_day = ?", [day]).fetchall()}


def log_day(results: list[dict], now, version: str | None = None, path=None, recent=None, fetch_rain=None,
            spare_rain=None) -> dict:
    """Write today's rows if either switch is on and it is 06:00 UTC or later: at the first such build for every gauge
    the spots read, and at each later build of the day for the gauges still without rows (an EA request that failed
    is tried again then; each row keeps its own issued_at). Returns the build's health entry, with how many gauges
    were skipped for each reason. The EA reads run outside the state database's lock. Never raises."""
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
                done = _logged_today(con, issued.date())
            finally:
                con.close()
        read = gauge_measures(results)
        base = {"on": True, "read_by_spots": len(read), "logged_before": len(done & set(read))}
        if not set(read) - done:
            return {**base, "state": "done today", "rows": 0}
        base["rain_fill"] = fill_rain(read, done, fetch=fetch_rain, spare=spare_rain)
        skipped: dict[str, list[str]] = {}
        rows = rows_for(results, issued, version, recent=recent, skipped=skipped, done=done)
        with _LOCK:
            con = _conn(path)
            try:
                again = _logged_today(con, issued.date())   # another build may have logged some meanwhile
                rows = [r for r in rows if r[2] not in again]
                append_rows(con, TABLE, COLUMNS, rows)
            finally:
                con.close()
        new = {r[2] for r in rows}
        return {**base, "state": "ok", "rows": len(rows), "gauges": len(new), "gauges_today": len((done & set(read)) | new),
                "skipped": {k: len(skipped.get(k, [])) for k in SKIP_REASONS},
                "skipped_gauges": {k: sorted(v) for k, v in skipped.items()}}
    except Exception as e:  # noqa: BLE001 - a log must never fail the build
        log.warning("river level ahead log failed: %s", e)
        return {"on": True, "state": "error", "rows": 0, "error": str(e) or type(e).__name__}


def attach(results: list[dict], now, path=None) -> int:
    """With DIPCAST_RIVER_LEVEL_AHEAD set to a wording letter, today's rows for days 1 to 3 go on each spot whose
    gauge has them, as river_state.ahead: [{day, lead, band, change, level_m, issued_at}], with
    river_state.ahead_wording. Returns how many spots got them. A forecast, never a reading: the page says so.

    Only rows issued on the build's own UTC day are shown, so a day whose issue failed shows none rather than
    yesterday's (superseded) rows; lead 1 to 3 is always after that day. Gauges in WITHHELD_FILE get none (their rows
    are still logged). The page drops rows that have expired since the build (outing.js, aheadCurrent)."""
    w = setting()
    if not w:
        return 0
    from dipcast.forecast_log import _LOCK, _conn
    day0 = pd.Timestamp(now).tz_convert("UTC").date()
    try:
        with _LOCK:
            con = _conn(path)
            try:
                got = con.execute(f"""SELECT gauge, lead, target_day, now_m, pred_m, pred_band,
                                      -- a string, made in the database: a TIMESTAMPTZ fetched into Python needs pytz
                                      strftime(timezone('UTC', issued_at), '%Y-%m-%dT%H:%M:%SZ') FROM {TABLE}
                                      WHERE issue_day = ? AND lead <= ?""", [day0, max(SHOWN)]).fetchall()
            finally:
                con.close()
    except Exception as e:  # noqa: BLE001
        log.info("river level ahead: no rows to show: %s", e)
        return 0
    by = {}
    gs, held = gauges(), withheld()
    for ref, lead, tday, now_m, pred_m, pb, issued in got:
        if ref in held:
            continue
        rng = gs[ref]["high"] - gs[ref]["low"]
        ch = (pred_m - now_m) / rng
        change = "higher" if ch > SAME_SHARE else "lower" if ch < -SAME_SHARE else "same"
        by.setdefault(ref, []).append({"day": str(tday), "lead": int(lead), "band": pb, "change": change,
                                       "level_m": round(float(pred_m), 2),
                                       # When the row was made: the page says a forecast made before the latest reading.
                                       "issued_at": issued})
    n = 0
    for r in results:
        rs = r.get("river_state")
        ref = ref_of((rs or {}).get("measure"))
        if rs and not rs.get("stale") and ref in by:
            rs["ahead"] = sorted(by[ref], key=lambda x: x["lead"])
            rs["ahead_wording"] = w
            n += 1
    return n
