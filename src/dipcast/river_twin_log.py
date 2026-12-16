"""Prospective log of the Wharfe river twin's level forecasts (docs/RIVER-TWIN-PHASE2-2026-12.md, section 8).

Off unless DIPCAST_RIVER_TWIN_LOG=1. Twice a UTC day, at the first build in the six hours after 00:00 and 12:00 UTC,
one row per gauge and lead (3, 6, 12, 24, 48, 72, 120 h) for the ten Wharfe gauges in the frozen models file
(data/research/river_twin_models.v3.json): the level at issue (PERS), the 15 Dec 2026 models (PH0, HY0), the
calibration-period refit (PH1, HY1, frozen 16 Dec 2026 by the backtest), and the hybrids' 10 to 90% intervals. Its own table in the state database.
It changes no page, no forecast and nothing a swimmer sees, and nothing here can stop a build.

Inputs, as the backtest's apart from the rain's age: the latest flood-monitoring readings of each gauge (the issue
hour is the last complete UTC hour; its level is that hour's mean of at least two readings), and Open-Meteo's
best_match hourly rain at the model's 65 grid points, 60 past days and 6 forecast days in one request (65 calls by
Open-Meteo's rule: one variable over at most 140 days is one call a location), asked only when they fit what
is left of the day's hard ration (rainfall.may_spend). Not the build's pacing rule (rainfall.spare_for): that keeps
almost the whole ration for the forecasts, so from 15 to 16 Dec 2026 it left this log no slot; its 2 x 65 calls a
day (at most 4 x 65 with retries) are under 3% of the ration (Ethan's choice, 16 Dec 2026). The backtest used runs at least a day older for each forecast day (Previous Runs API), so
the live rain is fresher than the backtest's: a known difference, said in the read.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from functools import lru_cache
from pathlib import Path

import pandas as pd

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
MODELS_FILE = ROOT / "data" / "research" / "river_twin_models.v3.json"
MODELS_SHA256 = "32719b4da75582e78bb3255df562c8d11c8cfd0c3988d94f8244a9e5d545f396"
TABLE = "river_twin_log_v1"
# One row per rain request a slot made, written before the request, so a slot that spent its calls and saved no rows
# (every gauge unreadable, a failed request) is not retried without end: at most MAX_ATTEMPTS requests a slot.
ATTEMPTS_TABLE = "river_twin_log_attempts_v1"
MAX_ATTEMPTS = 2
LEADS = (3, 6, 12, 24, 48, 72, 120)
HORIZON = 120
PAST_DAYS = 60
FORECAST_DAYS = 6
WINDOW_H = 6                 # a 00Z or 12Z slot is logged by the first build within this many hours
MIN_READINGS_HOUR = 2
READINGS = 200               # about two days of 15-minute readings
# The 12Z slot of 16 Dec 2026 lost both attempts (130 rain calls, 0 rows): every gauge's 200-reading request timed
# out at flows' 4 s limit while other EA reads in the same builds worked. So this log waits longer for its readings,
# and reads them before it asks for rain: a slot whose gauges cannot be read spends no rain calls and no attempt.
READ_TIMEOUT_S = 15.0
# Read the 10 gauges a few at a time. From the Mac on 16 Dec 2026 (17:10 UTC), uncached 200-reading requests took
# 1.4-9.9 s each; all 10 at once took 9.9 s in total against about 36 s one after another. Five at a time keeps the
# load on EA small and bounds the worst case at two rounds of READ_TIMEOUT_S.
READ_WORKERS = 5
KW = 72
# Three times per row (Ethan's review of PR 1022, 15 Dec 2026). ref_hour: the model's reference hour, the last complete
# UTC hour, whose level is the mean of its readings (the backtest's convention). generated_at: when the row was made,
# after every input was read, so nothing in the row is later than it. target_hour: ref_hour + lead, the hour whose mean
# level the forecast is for. lead is the nominal horizon; effective_lead_h = target_hour - generated_at is the horizon
# a reader actually had (a 3 h forecast made at 14:45 from the 13:00 hour has 1.25 h). obs_latest_at: the newest
# reading inside the reference hour.
COLUMNS = ("slot", "ref_hour", "generated_at", "obs_latest_at", "gauge", "lead", "effective_lead_h", "target_hour", "now_m", "pers_m", "ph0_m", "hy0_m", "ph1_m", "hy1_m",
           "hy0_lo_m", "hy0_hi_m", "hy1_lo_m", "hy1_hi_m", "rain_24h_mm", "rain_120h_mm", "models", "version")


def enabled() -> bool:
    return os.environ.get("DIPCAST_RIVER_TWIN_LOG", "") == "1"


@lru_cache(maxsize=1)
def models() -> dict | None:
    """The frozen models file, or None (and the log off) if it is not the one the rules name."""
    try:
        raw = MODELS_FILE.read_bytes()
    except OSError:
        return None
    if hashlib.sha256(raw).hexdigest() != MODELS_SHA256:
        log.warning("river twin log: models file is not the frozen one; off")
        return None
    return json.loads(raw)


# ------------------------------------------------------------------ the model (prototypes/river-twin/backtest.js)
def physics(P: list[float], m: dict) -> list[float]:
    """The level the physics part gives at every hour of P (rain, mm): two linear stores after a delay, rain on wet
    ground counting for more when wet is 1. The same arithmetic as backtest.js `states` and `level`; the start term
    (ad x exp(-t / ks)) uses hours from P's start, as there."""
    p, b, w_mean = m["params"], m["line"], m["wMean"]
    d, dq, ds = math.exp(-1 / KW), math.exp(-1 / p["kq"]), math.exp(-1 / p["ks"])
    n, W, w = len(P), [], 0.0
    for v in P:
        w = w * d + (v or 0.0)
        W.append(w)
    out, q, s = [], 0.0, 0.0
    for t in range(n):
        src = t - p["lag"]
        e = (P[src] or 0.0) if src >= 0 else 0.0
        if p["wet"] and src >= 0:
            e *= W[src] / w_mean
        q, s = q * dq + e, s * ds + e
        out.append(b[0] + b[1] * q + b[2] * s + b[3] * math.exp(-t / p["ks"]))
    return out


def interp(pairs: list[list[float]], lead: float) -> float:
    if lead <= pairs[0][0]:
        return pairs[0][1]
    for (a, va), (b, vb) in zip(pairs, pairs[1:]):
        if lead <= b:
            return va + (vb - va) * (lead - a) / (b - a)
    return pairs[-1][1]


def gauge_rain(grid: list, rain: list[list[float | None]], gauge: str) -> list[float]:
    """Hourly mean over the grid points that drain to `gauge` (missing values left out; an hour with none is 0)."""
    pts = [i for i, g in enumerate(grid) if gauge in g[2]]
    out = []
    for t in range(len(rain[0])):
        vals = [rain[i][t] for i in pts if rain[i][t] is not None]
        out.append(sum(vals) / len(vals) if vals else 0.0)
    return out


def forecasts(P: list[float], t: int, now_m: float, gauge: str, mods: dict) -> dict[int, dict]:
    """{lead: values} for one gauge issued at hour index t of P, with the level now_m at t. The HY1 values are None
    while the models file has no HY1."""
    m0, m1 = mods["models"]["HY0"][gauge], (mods["models"].get("HY1") or {}).get(gauge)
    f0 = physics(P, m0)
    f1 = physics(P, m1) if m1 else None
    r0 = now_m - f0[t]
    out = {}
    for lead in LEADS:
        u = t + lead
        if u >= len(P):
            continue
        hy0 = f0[u] + interp(m0["beta"], lead) * r0
        v = {"pers_m": now_m, "ph0_m": f0[u], "hy0_m": hy0,
             # as the prototype's page: its band never excludes the middle estimate
             "hy0_lo_m": hy0 + min(0.0, interp(m0["q10"], lead)), "hy0_hi_m": hy0 + max(0.0, interp(m0["q90"], lead)),
             "ph1_m": None, "hy1_m": None, "hy1_lo_m": None, "hy1_hi_m": None}
        if f1 is not None:
            hy1 = f1[u] + interp(m1["beta"], lead) * (now_m - f1[t])
            v.update(ph1_m=f1[u], hy1_m=hy1, hy1_lo_m=hy1 + interp(m1["q10"], lead), hy1_hi_m=hy1 + interp(m1["q90"], lead))
        out[lead] = v
    return out


# ------------------------------------------------------------------ inputs
def hour_level(readings: list[tuple[str, float]], hour: pd.Timestamp) -> float | None:
    """Mean of the readings in [hour, hour + 1 h), or None with fewer than MIN_READINGS_HOUR."""
    got = hour_readings(readings, hour)
    return sum(v for _, v in got) / len(got) if len(got) >= MIN_READINGS_HOUR else None


def hour_readings(readings: list[tuple[str, float]], hour: pd.Timestamp) -> list[tuple[pd.Timestamp, float]]:
    """The (time, value) readings in [hour, hour + 1 h)."""
    vals = []
    for s, v in readings:
        try:
            ts = pd.Timestamp(s)
        except ValueError:
            continue
        ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
        if hour <= ts < hour + pd.Timedelta(hours=1):
            vals.append((ts, v))
    return vals


def fetch_rain(grid: list) -> tuple[list[str], list[list[float | None]]]:
    """(hour keys, [point][hour] mm) from Open-Meteo, one request for all points. Raises on failure."""
    from dipcast import config
    from dipcast.ingest import rainfall
    res = rainfall._request(config.OPEN_METEO_FORECAST, {
        "latitude": ",".join(str(g[0]) for g in grid), "longitude": ",".join(str(g[1]) for g in grid),
        "hourly": "precipitation", "past_days": PAST_DAYS, "forecast_days": FORECAST_DAYS, "timezone": "UTC"})
    res = res if isinstance(res, list) else [res]
    if len(res) != len(grid):
        raise ValueError(f"{len(res)} locations for {len(grid)} points")
    times = [s[:13] for s in res[0]["hourly"]["time"]]
    return times, [r["hourly"]["precipitation"] for r in res]


def rain_weight(n_points: int) -> float:
    from dipcast.ingest import rainfall
    return rainfall.call_weight(n_points, PAST_DAYS + FORECAST_DAYS + 1)


# ------------------------------------------------------------------ the log
def slot_of(now: pd.Timestamp) -> pd.Timestamp:
    return now.floor("12h")


def rows_for(now: pd.Timestamp, mods: dict, version: str | None, rain=None, recent=None,
             skipped: dict | None = None, clock=None) -> list[tuple]:
    """The rows for the slot `now` falls in. `rain`: (hour keys, [point][hour]); `recent`: measure -> readings."""
    from dipcast.ingest import flows
    skipped = {} if skipped is None else skipped
    recent = recent or (lambda m: flows.recent_levels(m, READINGS))
    clock = clock or (lambda: pd.Timestamp.now(tz="UTC"))
    issued = now.floor("h") - pd.Timedelta(hours=1)        # the reference hour: the last complete hour
    times, pts = rain if rain is not None else fetch_rain(mods["grid"])
    key = issued.strftime("%Y-%m-%dT%H")
    if key not in times:
        skipped.setdefault("rain hours", []).append(key)
        return []
    t = times.index(key)
    got = {}
    for gauge, measure in mods["measures"].items():
        try:
            got[gauge] = hour_readings(recent(measure), issued)
        except Exception as e:  # noqa: BLE001 - one gauge's failed read drops that gauge's rows only
            log.info("river twin log: %s readings failed: %s", gauge, e)
            skipped.setdefault("readings", []).append(gauge)
    generated = clock()                                     # every input has been read by now
    rows = []
    for gauge, hr in got.items():
        lv = sum(v for _, v in hr) / len(hr) if len(hr) >= MIN_READINGS_HOUR else None
        if lv is None:
            skipped.setdefault("no level", []).append(gauge)
            continue
        P = gauge_rain(mods["grid"], pts, gauge)
        r24, r120 = sum(P[t + 1:t + 25]), sum(P[t + 1:t + 1 + HORIZON])
        for lead, v in forecasts(P, t, lv, gauge, mods).items():
            target = issued + pd.Timedelta(hours=lead)
            rows.append((slot_of(now).to_pydatetime(), issued.to_pydatetime(), generated.to_pydatetime(),
                         max(t for t, _ in hr).to_pydatetime(), gauge, lead,
                         round((target - generated).total_seconds() / 3600, 3), target.to_pydatetime(), lv,
                         *(None if v[c] is None else round(v[c], 4) for c in COLUMNS[9:18]), round(r24, 2), round(r120, 2),
                         MODELS_SHA256[:16], version))
    return rows


def read_levels(mods: dict, now: pd.Timestamp, recent=None) -> tuple[dict, list[str]]:
    """Each gauge's recent readings (measure -> readings) and the gauges whose read failed."""
    from dipcast.ingest import flows
    recent = recent or (lambda m: flows.recent_levels(m, READINGS, timeout=READ_TIMEOUT_S))
    from concurrent.futures import ThreadPoolExecutor

    def one(item):
        gauge, measure = item
        try:
            return gauge, measure, recent(measure), None
        except Exception as e:  # noqa: BLE001 - one gauge's failed read drops that gauge's rows only
            return gauge, measure, None, e
    read, failed = {}, []
    with ThreadPoolExecutor(max_workers=READ_WORKERS) as pool:   # results come back in the models file's order
        for gauge, measure, got, err in pool.map(one, mods["measures"].items()):
            if err is None:
                read[measure] = got
            else:
                log.info("river twin log: %s readings failed: %s", gauge, err)
                failed.append(gauge)
    return read, failed


def _cached(read: dict):
    def recent(measure):
        if measure not in read:
            raise RuntimeError("read failed before the rain request")
        return read[measure]
    return recent


def log_issue(now, version: str | None = None, path=None, rain_fetch=None, recent=None, spare=None, clock=None) -> dict:
    """Write the slot's rows if the switch is on, the slot has none yet and it is within WINDOW_H of its start.
    The gauges are read first; with no usable level at the reference hour it stops there, before any rain request.
    A slot makes at most MAX_ATTEMPTS rain requests, counted in ATTEMPTS_TABLE before each request, whether or not
    it saved rows. Returns the build's health entry. Never raises."""
    if not enabled():
        return {"on": False}
    mods = models()
    if mods is None:
        return {"on": True, "state": "models file not frozen one", "rows": 0}
    now = pd.Timestamp(now).tz_convert("UTC")
    slot = slot_of(now)
    if now - slot > pd.Timedelta(hours=WINDOW_H):
        return {"on": True, "state": "outside the slot window", "rows": 0}
    from dipcast.forecast_log import _LOCK, _conn, append_rows
    from dipcast.ingest import rainfall
    try:
        with _LOCK:
            con = _conn(path)
            try:
                con.execute(f"""CREATE TABLE IF NOT EXISTS {TABLE} (
                    slot TIMESTAMPTZ, ref_hour TIMESTAMPTZ, generated_at TIMESTAMPTZ, obs_latest_at TIMESTAMPTZ,
                    gauge VARCHAR, lead INTEGER, effective_lead_h DOUBLE, target_hour TIMESTAMPTZ, now_m DOUBLE, pers_m DOUBLE, ph0_m DOUBLE, hy0_m DOUBLE, ph1_m DOUBLE, hy1_m DOUBLE,
                    hy0_lo_m DOUBLE, hy0_hi_m DOUBLE, hy1_lo_m DOUBLE, hy1_hi_m DOUBLE, rain_24h_mm DOUBLE,
                    rain_120h_mm DOUBLE, models VARCHAR, version VARCHAR)""")
                con.execute(f"""CREATE TABLE IF NOT EXISTS {ATTEMPTS_TABLE} (
                    slot TIMESTAMPTZ, attempt INTEGER, started_at TIMESTAMPTZ, rain_calls DOUBLE, rows INTEGER,
                    state VARCHAR)""")
                done = con.execute(f"SELECT count(*) FROM {TABLE} WHERE slot = ?", [slot.to_pydatetime()]).fetchall()[0][0]
                tried = con.execute(f"SELECT count(*) FROM {ATTEMPTS_TABLE} WHERE slot = ?",
                                    [slot.to_pydatetime()]).fetchall()[0][0]
            finally:
                con.close()
        if done:
            return {"on": True, "state": "slot done", "rows": 0}
        if tried >= MAX_ATTEMPTS:
            return {"on": True, "state": "slot attempts used", "rows": 0, "attempts": int(tried)}
        read, failed = read_levels(mods, now, recent)
        if not any(len(hour_readings(r, now.floor("h") - pd.Timedelta(hours=1))) >= MIN_READINGS_HOUR
                   for r in read.values()):
            return {"on": True, "state": "no levels", "rows": 0, "rain_calls": 0,
                    "skipped": {"readings": sorted(failed)} if failed else {}}
        recent = _cached(read)
        weight = rain_weight(len(mods["grid"]))
        spare = spare or (lambda w: rainfall.may_spend(w, "river_twin"))
        if rain_fetch is None and not spare(weight):
            return {"on": True, "state": "daily rain ration spent", "rows": 0}
        attempt = int(tried) + 1
        calls = weight if rain_fetch is None else 0.0
        with _LOCK:                      # counted before the request, so a request that fails still counts
            con = _conn(path)
            try:
                con.execute(f"INSERT INTO {ATTEMPTS_TABLE} VALUES (?, ?, ?, ?, NULL, 'started')",
                            [slot.to_pydatetime(), attempt, now.to_pydatetime(), calls])
            finally:
                con.close()
        rain = (rain_fetch or fetch_rain)(mods["grid"])
        if rain_fetch is None:
            rainfall.spend(weight, "river_twin")
        skipped: dict[str, list[str]] = {}
        rows = rows_for(now, mods, version, rain=rain, recent=recent, skipped=skipped, clock=clock)
        with _LOCK:
            con = _conn(path)
            try:
                append_rows(con, TABLE, COLUMNS, rows)
                con.execute(f"UPDATE {ATTEMPTS_TABLE} SET rows = ?, state = ? WHERE slot = ? AND attempt = ?",
                            [len(rows), "ok" if rows else "no rows", slot.to_pydatetime(), attempt])
            finally:
                con.close()
        return {"on": True, "state": "ok" if rows else "no rows", "rows": len(rows), "attempt": attempt,
                "gauges": len({r[4] for r in rows}),
                "rain_calls": weight if rain_fetch is None else 0, "skipped": {k: sorted(v) for k, v in skipped.items()}}
    except Exception as e:  # noqa: BLE001 - a log must never fail the build
        log.warning("river twin log failed: %s", e)
        return {"on": True, "state": "error", "rows": 0, "error": str(e) or type(e).__name__}


def horizon_report(path=None) -> dict[int, dict]:
    """For the verification read: per nominal lead, the rows and their effective horizons (hours from generation to
    the target hour), so a read never reports a nominal 3 h score as if 3 h of warning were available."""
    from dipcast.forecast_log import _LOCK, _conn
    with _LOCK:
        con = _conn(path)
        try:
            got = con.execute(f"""SELECT lead, count(*), min(effective_lead_h), median(effective_lead_h),
                                  max(effective_lead_h) FROM {TABLE} GROUP BY lead ORDER BY lead""").fetchall()
        finally:
            con.close()
    return {int(lead): {"rows": int(n), "effective_min_h": lo, "effective_median_h": med, "effective_max_h": hi}
            for lead, n, lo, med, hi in got}
