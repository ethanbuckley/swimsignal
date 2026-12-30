"""ALGAE-WEATHER's 2027 shadow log and scorer (docs/LAKE-ALGAE-WEATHER-2027.md).

With DIPCAST_ALGAE_WEATHER_SHADOW=1, once a UK day from May to September, at the first build at or after 06:00:

1. One Open-Meteo forecast request for the 12 grid cells of the 18 lake bathing waters: hourly air temperature,
   10 m wind and sunshine for the last PAST_DAYS days, as Open-Meteo serves them then (best_match, the build's
   default model). Booked in the build's Open-Meteo ledger as `algae_weather_shadow`, and made only when the calls
   are spare (rainfall.spare_for).
2. At each bathing water: the seven UTC days before today, by the record's rules (mean daily maximum temperature,
   mean wind, mean daily sunshine); the latest EA visual check of this season the build holds, taken before now;
   the frozen R1, R2, W1 and W chances from docs/lake-algae-weather/frozen.json.
3. One row per bathing water (algae_weather_shadow_v1), and one row for each day's attempt (algae_weather_days_v1).

Both tables are in the state database, which the build keeps already. Rows are only added. Logging publishes nothing by itself.
With DIPCAST_ALGAE_OUTLOOK=1 as well, the place pages show the day's logged W chance (attach_outlook,
docs/LAKE-ALGAE-OUTLOOK-2026-12.md). Nothing here can stop a build."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
for _p in (HERE, REPO / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

log = logging.getLogger(__name__)

FROZEN = REPO / "docs" / "lake-algae-weather" / "frozen.json"
FROZEN_SHA256 = "ad14b6bee6d04c75d34a8ba8dc18aa27699f49f2352593af121069ece15408e1"
SITES = REPO / "docs" / "lake-algae-weather" / "shadow-sites.v1.json"
SITES_SHA256 = "7cc38f43603e01ef613eea518b750be36f359fb984889e5be8220ba69716c61f"
RULE = "algae-weather-shadow-2027"
TZ = "Europe/London"
MONTHS = (5, 6, 7, 8, 9)
FIRST_HOUR = 6            # the first build at or after 06:00 UK time does the day's step
WINDOW_DAYS = 7           # the seven UTC days before the issue day, as the record
MIN_HOURS = 20            # a day's temperature and wind need 20 hours, as the record
SUN_HOURS = 24            # a day's sunshine is a total: all 24 hours
PAST_DAYS = 8             # the window and one day spare
FORECAST_DAYS = 1         # today: the API's past_days counts back from today
TRIES_A_DAY = 3           # a day whose weather request failed is tried again, at most this many times
GRID_DEG = 0.1            # rainfall.grid_cell's grid (config.RAIN_GRID_DEG); a test keeps the two equal
HOURLY = "temperature_2m,wind_speed_10m,shortwave_radiation"
OM_MODEL = "best_match"
WHAT = "algae_weather_shadow"   # the Open-Meteo ledger's name for this request
LAST = ("0", "1", "2", "3", "none")
LEVELS = {"No material present": 0, "Trace present - 1 or 2 items": 1, "Some at intervals - 3 to 6 items": 2,
          "Sufficient to be objectionable >6 items": 3}
ARMS = ("R1", "R2", "W1", "W")

LOG, DAYS = "algae_weather_shadow_v1", "algae_weather_days_v1"
SCHEMA = {
    LOG: (("issued_at", "TIMESTAMPTZ"), ("issue_day", "DATE"), ("wqa_point", "VARCHAR"), ("bw_id", "VARCHAR"),
          ("water_body", "VARCHAR"), ("month", "INTEGER"), ("own_rate", "DOUBLE"), ("last", "VARCHAR"),
          ("last_time", "TIMESTAMPTZ"), ("checks_file_time", "TIMESTAMPTZ"), ("tmax", "DOUBLE"), ("wind", "DOUBLE"),
          ("sun", "DOUBLE"), ("p_r1", "DOUBLE"), ("p_r2", "DOUBLE"), ("p_w1", "DOUBLE"), ("p_w", "DOUBLE"),
          ("cell_lat", "DOUBLE"), ("cell_lon", "DOUBLE"), ("weather_fetched_at", "TIMESTAMPTZ"),
          ("om_model", "VARCHAR"), ("frozen_sha", "VARCHAR"), ("sites_sha", "VARCHAR"), ("rule", "VARCHAR"),
          ("version", "VARCHAR")),
    DAYS: (("issue_day", "DATE"), ("started_at", "TIMESTAMPTZ"), ("issued_at", "TIMESTAMPTZ"), ("status", "VARCHAR"),
           ("cells", "INTEGER"), ("calls", "DOUBLE"), ("rows", "INTEGER"), ("rows_with_weather", "INTEGER"),
           ("checks_held", "INTEGER"), ("error", "VARCHAR")),
}


def columns(table: str) -> tuple[str, ...]:
    return tuple(c for c, _ in SCHEMA[table])


def ensure_tables(con) -> None:
    for t, cols in SCHEMA.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS {t} ({', '.join(f'{c} {k}' for c, k in cols)})")


def read_table(con, table: str, where: str = "", params=()) -> pd.DataFrame:
    """A table as a frame, its times read as epoch milliseconds and made UTC (as lake_sat_shadow reads them)."""
    kinds = dict(SCHEMA[table])
    sel = ", ".join(f"epoch_ms({c}) AS {c}" if k == "TIMESTAMPTZ" else c for c, k in kinds.items())
    df = con.execute(f"SELECT {sel} FROM {table} {where}", list(params)).df()
    for c, k in kinds.items():
        if k == "TIMESTAMPTZ":
            df[c] = pd.to_datetime(df[c], unit="ms", utc=True)
    return df


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def frozen() -> tuple[dict, list[dict]] | None:
    """The frozen models and the site list, or None (with a warning) if either is missing or not the frozen file."""
    try:
        f, s = FROZEN.read_bytes(), SITES.read_bytes()
    except OSError:
        return None
    if _sha(f) != FROZEN_SHA256 or _sha(s) != SITES_SHA256:
        log.warning("%s off: the frozen models or site list are not the frozen files", RULE)
        return None
    return json.loads(f), json.loads(s)["sites"]


def cell(lat: float, lon: float) -> tuple[float, float]:
    """The centre of the GRID_DEG cell a point is in, as rainfall.grid_cell gives it."""
    return (float(np.round(np.round(lat / GRID_DEG) * GRID_DEG, 3) + 0.0),
            float(np.round(np.round(lon / GRID_DEG) * GRID_DEG, 3) + 0.0))


# ------------------------------------------------------------------ the record's inputs from Open-Meteo's hours
def daily(hourly: dict) -> pd.DataFrame:
    """UTC days from one cell's hourly answer (wind in m/s): `tmax`, the highest hourly temperature, and `wind`, the
    mean hourly wind, over the hours stamped 00 to 23 (20 of them needed); `sun`, MJ/m2, the total of the hourly
    sunshine over the hours ending 01 to 24 (Open-Meteo stamps each hour's mean at its end, as ERA5-Land's running
    total at 00 UTC holds the day before; all 24 needed)."""
    t = pd.to_datetime(pd.Series(hourly["time"]), utc=True)
    h = pd.DataFrame({"t2m": pd.to_numeric(pd.Series(hourly["temperature_2m"]), errors="coerce").to_numpy(float),
                      "ws": pd.to_numeric(pd.Series(hourly["wind_speed_10m"]), errors="coerce").to_numpy(float),
                      "sw": pd.to_numeric(pd.Series(hourly["shortwave_radiation"]), errors="coerce").to_numpy(float)},
                     index=t)
    g = h.groupby(h.index.floor("D"))
    d = pd.DataFrame({"tmax": g["t2m"].max(), "wind": g["ws"].mean(), "hours": g["t2m"].count(),
                      "wind_hours": g["ws"].count()})
    d.loc[d["hours"] < MIN_HOURS, "tmax"] = np.nan
    d.loc[d["wind_hours"] < MIN_HOURS, "wind"] = np.nan
    s = h["sw"].copy()
    s.index = s.index - pd.Timedelta(hours=1)
    gs = s.groupby(s.index.floor("D"))
    sun = (gs.sum(min_count=1) * 3600 / 1e6).where(gs.count() >= SUN_HOURS)
    d["sun"] = sun.reindex(d.index)
    d = d.reset_index(names="day")
    d["day_utc"] = d["day"].dt.tz_convert(None).dt.date
    return d[["day_utc", "tmax", "wind", "sun"]]


def window(d: pd.DataFrame, issue_day) -> dict:
    """The means over the WINDOW_DAYS UTC days before the issue day; an input with any day missing is None."""
    want = [issue_day - timedelta(days=k) for k in range(1, WINDOW_DAYS + 1)]
    sub = d.set_index("day_utc").reindex(want)
    out = {}
    for k in ("tmax", "wind", "sun"):
        x = sub[k].to_numpy(float)
        out[k] = float(x.mean()) if len(x) == WINDOW_DAYS and np.isfinite(x).all() else None
    return out


# ------------------------------------------------------------------ the frozen models
def chance(spec: dict, month: int, own_rate: float, last: str, w: dict) -> float | None:
    """One frozen model's chance for one row, by model.py's design (month one-hot, own-rate logit, last one-hot,
    the three means), standardised with the frozen scaling. None when the model needs weather that is missing."""
    x = []
    for name in spec["names"]:
        if name.startswith("month_"):
            x.append(float(month == int(name.split("_")[1])))
        elif name == "own_rate_logit":
            x.append(float(np.log(own_rate / (1 - own_rate))))
        elif name.startswith("last_"):
            x.append(float(last == name.split("_", 1)[1]))
        else:
            if w.get(name) is None:
                return None
            x.append(float(w[name]))
    z = ((np.array(x) - np.array(spec["mean"])) / np.array(spec["scale"])) @ np.array(spec["coef"]) + spec["intercept"]
    return float(1 / (1 + np.exp(-z)))


def last_check(checks: pd.DataFrame, wqa_point: str, before: pd.Timestamp) -> tuple[str, pd.Timestamp | None]:
    """The latest check of this season at the point, taken before `before`, as "0" to "3", or "none"."""
    if checks is None or checks.empty:
        return "none", None
    t = pd.to_datetime(checks["sample_time"], utc=True)
    local = before.tz_convert(TZ)
    start = pd.Timestamp(f"{local.year}-05-01", tz=TZ).tz_convert("UTC")
    lv = checks["result"].map(lambda r: LEVELS.get(str(r).strip()))
    m = (checks["wqa_point"] == wqa_point) & (t >= start) & (t < before) & lv.notna()
    if not m.any():
        return "none", None
    i = t[m].idxmax()
    return str(int(lv[i])), t[i]


# ------------------------------------------------------------------ the day's step
def fetch_weather(cells: list[tuple[float, float]], request=None) -> dict:
    """Hourly weather for each cell, PAST_DAYS back and today, booked in the build's Open-Meteo ledger under WHAT.
    Raises when the calls are not spare or the request fails."""
    from dipcast import config
    from dipcast.ingest import rainfall as rf
    weight = rf.call_weight(len(cells), PAST_DAYS + FORECAST_DAYS, variables=len(HOURLY.split(",")))
    if not rf.spare_for(weight):
        raise HeldError(f"{weight:.0f} calls are not spare now")
    params = {"latitude": ",".join(f"{c[0]:.3f}" for c in cells), "longitude": ",".join(f"{c[1]:.3f}" for c in cells),
              "hourly": HOURLY, "wind_speed_unit": "ms", "past_days": PAST_DAYS, "forecast_days": FORECAST_DAYS,
              "timezone": "UTC"}
    res = (request or rf._request)(config.OPEN_METEO_FORECAST, params, timeout=30, attempts=3)
    rf.spend(weight, WHAT)
    res = res if isinstance(res, list) else [res]
    return {c: r["hourly"] for c, r in zip(cells, res, strict=True)} | {"_calls": weight}


class HeldError(RuntimeError):
    """The calls were not spare: no request was made, and the day is tried again at a later build."""


def _now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def _db(path):
    from dipcast.forecast_log import _LOCK, _conn
    return _LOCK, _conn(path)


def _checks() -> tuple[pd.DataFrame, pd.Timestamp | None]:
    """The season's EA checks the build holds (algae.refresh_algae, read only), and when that file was written."""
    from dipcast import config
    p = config.state_read("algae_checks.parquet")
    if not p.exists():
        return pd.DataFrame(columns=["wqa_point", "sample_time", "result"]), None
    return pd.read_parquet(p), pd.Timestamp(p.stat().st_mtime, unit="s", tz="UTC")


def run_day(now, *, path=None, fetch=None, checks=None, clock=_now, version=None) -> dict:
    """The day's step (module docstring). Returns the build's health entry; raises only on a fault in this code."""
    from dipcast.forecast_log import append_rows
    doc = frozen()
    if doc is None:
        return {"state": "off", "why": "the frozen files changed"}
    spec, sites = doc
    now = pd.Timestamp(now).tz_convert("UTC")
    local = now.tz_convert(TZ)
    today = local.date()
    if local.month not in MONTHS:
        return {"state": "out of season"}
    if local.hour < FIRST_HOUR:
        return {"state": "before 06:00"}
    lock, con = _db(path)
    with lock:
        try:
            ensure_tables(con)
            tried = con.execute(f"SELECT status FROM {DAYS} WHERE issue_day = ?", [today]).fetchall()
        finally:
            con.close()
    if any(s == "ok" for (s,) in tried) or len(tried) >= TRIES_A_DAY:
        return {"state": "done today", "tries": len(tried)}

    started = clock()
    cells = sorted({cell(s["lat"], s["lon"]) for s in sites})
    try:
        got = (fetch or fetch_weather)(cells)
        error = None
    except HeldError as e:
        return {"state": "held", "why": str(e)}
    except Exception as e:  # noqa: BLE001 - recorded; the day is tried again at a later build
        got, error = {}, (str(e) or type(e).__name__)[:300]
    fetched = clock()
    if checks is None:
        checks, checks_time = _checks()
    else:
        checks, checks_time = checks
    rows = []
    if error is None:
        days = {c: daily(got[c]) for c in cells}
        issued_at = clock()
        for s in sites:
            c = cell(s["lat"], s["lon"])
            w = window(days[c], today)
            last, last_t = last_check(checks, s["wqa_point"], issued_at)
            own = float(spec["own_rates"].get(s["wqa_point"], spec["pooled_rate"]))
            p = {k: chance(spec["models"][k], today.month, own, last, w) for k in ARMS}
            rows.append((issued_at, today, s["wqa_point"], s["bw_id"], s["water_body"], today.month, own, last, last_t,
                         checks_time, w["tmax"], w["wind"], w["sun"], p["R1"], p["R2"], p["W1"], p["W"], c[0], c[1],
                         fetched, OM_MODEL, FROZEN_SHA256, SITES_SHA256, RULE, version))
    else:
        issued_at = clock()
    status = "weather failed" if error else "ok"
    n_w = sum(r[16] is not None for r in rows)
    day_row = (today, started, issued_at, status, len(cells), got.get("_calls") if got else None, len(rows), n_w,
               int(len(checks)), error)
    lock, con = _db(path)
    with lock:
        try:
            ensure_tables(con)
            append_rows(con, LOG, columns(LOG), rows)
            append_rows(con, DAYS, columns(DAYS), [day_row])
        finally:
            con.close()
    return {"state": status, "day": today.isoformat(), "rows": len(rows), "rows_with_weather": n_w,
            "cells": len(cells), "error": error}


def log_day(now, *, version=None, **kw) -> dict:
    """The build's call: run_day with the switch on, never raising. Returns the health entry."""
    from dipcast import config
    if not config.ALGAE_WEATHER_SHADOW:
        return {"on": False}
    try:
        return {"on": True, **run_day(now, version=version, **kw)}
    except Exception as e:  # noqa: BLE001 - a shadow must never fail the build
        log.warning("%s: %s", RULE, e)
        return {"on": True, "state": "error", "error": (str(e) or type(e).__name__)[:300]}


# ------------------------------------------------------------------ what the place pages show
def today_chances(now, path=None) -> dict:
    """bw_id -> {} for each of the 18 lakes, with `date` and `chance` (the logged W chance) where today's row is in
    the log. The number on the page is the number that is scored; nothing is worked out a second time. Out of season,
    or before the day's step, every lake's entry is empty. {} if the frozen files changed."""
    doc = frozen()
    if doc is None:
        return {}
    out = {s["bw_id"]: {} for s in doc[1]}
    today = pd.Timestamp(now).tz_convert(TZ).date()
    if today.month not in MONTHS:
        return out
    lock, con = _db(path)
    with lock:
        try:
            ensure_tables(con)
            rows = con.execute(f"SELECT bw_id, p_w FROM {LOG} WHERE issue_day = ? AND p_w IS NOT NULL "
                               "ORDER BY issued_at", [today]).fetchall()
        finally:
            con.close()
    for bw_id, p in rows:
        if bw_id in out and not out[bw_id]:   # the day's first row, as the read takes it
            out[bw_id] = {"date": today.isoformat(), "chance": round(float(p), 3)}
    return out


def attach_outlook(results: list[dict], now, path=None) -> int:
    """Set r["algae_outlook"] on the 18 lakes when DIPCAST_ALGAE_OUTLOOK=1. Never raises. Returns the number of
    lakes given a chance today."""
    from dipcast import config
    if not config.ALGAE_OUTLOOK:
        return 0
    try:
        got = today_chances(now, path)
    except Exception as e:  # noqa: BLE001 - an outlook beside the forecast must not stop a build
        log.warning("algae outlook: %s", e)
        return 0
    n = 0
    for r in results:
        if r.get("id") is not None and str(r["id"]).removeprefix("bw-") in got:
            r["algae_outlook"] = got[str(r["id"]).removeprefix("bw-")]
            n += "chance" in r["algae_outlook"]
    return n


# ------------------------------------------------------------------ the read (31 January 2028 and after)
GATE_ROWS, GATE_EVENTS, GATE_WATER_BODIES = 200, 60, 5
CAL_LO, CAL_HI = 0.75, 1.33
SEED, DRAWS = 20261215, 2000
EARLY, LATE = (5, 6, 7), (8, 9)


def judged_rows(checks: pd.DataFrame, shadow: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Each check (wqa_point, sample_time, result) May to September with a known level, joined to the shadow row at
    the same point issued that UK day before the sample was taken, the day's first. Rows whose W chance is missing
    are not judged. Returns the rows and the counts of checks left out, by reason."""
    c = checks.assign(sample_time=pd.to_datetime(checks["sample_time"], utc=True))
    c = c.assign(level=c["result"].map(lambda r: LEVELS.get(str(r).strip())))
    c = c[c["level"].notna() & c["sample_time"].dt.tz_convert(TZ).dt.month.isin(MONTHS)]
    c = c.assign(issue_day=c["sample_time"].dt.tz_convert(TZ).dt.date, y=(c["level"] >= 1).astype(int))
    lg = shadow.assign(issued_at=pd.to_datetime(shadow["issued_at"], utc=True),
                       issue_day=pd.to_datetime(shadow["issue_day"]).dt.date)
    lg = lg.sort_values("issued_at").drop_duplicates(["wqa_point", "issue_day"])
    m = c.merge(lg, on=["wqa_point", "issue_day"], how="left", suffixes=("", "_log"))
    no_row = m["issued_at"].isna()
    late = ~no_row & (m["issued_at"] >= m["sample_time"])
    no_w = ~no_row & ~late & m["p_w"].isna()
    ok = ~(no_row | late | no_w)
    left = {"checks": int(len(m)), "no_row_that_day": int(no_row.sum()), "issued_after_sample": int(late.sum()),
            "no_weather": int(no_w.sum())}
    return m[ok].reset_index(drop=True), left


def _brier(p, y) -> float:
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def judge(checks: pd.DataFrame, shadow: pd.DataFrame, b: float | None = None, draws: int = DRAWS) -> dict:
    """The statement's rule. Gate: GATE_ROWS judged rows, GATE_EVENTS with algae seen, at GATE_WATER_BODIES water bodies
    with one. C1: Brier(R2) - Brier(W) at least B (frozen.json) and the 2.5th percentile of 2,000 draws resampling
    whole water bodies above 0. C2: the gain above 0 in May to July and in August to September. C3: mean W chance over
    the observed rate, 0.75 to 1.33."""
    if b is None:
        b = json.loads(FROZEN.read_text())["B"]
    m, left = judged_rows(checks, shadow)
    y = m["y"].to_numpy()
    ev = m.groupby("water_body")["y"].sum() if len(m) else pd.Series(dtype=float)
    out = {"rule": RULE, "rows": int(len(m)), "events": int(y.sum()), "water_bodies_with_event": int((ev > 0).sum()),
           "left_out": left, "B": b}
    if len(m) < GATE_ROWS or y.sum() < GATE_EVENTS or (ev > 0).sum() < GATE_WATER_BODIES:
        out["verdict"] = "too few to judge"
        return out
    p = {k: m[f"p_{k.lower()}"].to_numpy(float) for k in ARMS}
    gain = _brier(p["R2"], y) - _brier(p["W"], y)
    wbs = sorted(m["water_body"].unique())
    idx = {w: np.flatnonzero(m["water_body"].to_numpy() == w) for w in wbs}
    rng = np.random.default_rng(SEED)
    bs = np.empty(draws)
    for d in range(draws):
        pick = np.concatenate([idx[w] for w in rng.choice(wbs, size=len(wbs), replace=True)])
        bs[d] = _brier(p["R2"][pick], y[pick]) - _brier(p["W"][pick], y[pick])
    month = m["issue_day"].map(lambda d: d.month).to_numpy()
    halves = {}
    for name, ms in (("may_to_july", EARLY), ("august_september", LATE)):
        k = np.isin(month, ms)
        halves[name] = None if not k.any() else _brier(p["R2"][k], y[k]) - _brier(p["W"][k], y[k])
    ratio = float(p["W"].mean() / y.mean()) if y.mean() > 0 else None
    lo, hi = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
    cond = {"C1": bool(gain >= b and lo > 0), "C2": bool(all(v is not None and v > 0 for v in halves.values())),
            "C3": bool(ratio is not None and CAL_LO <= ratio <= CAL_HI)}
    out |= {"rate": float(y.mean()), "brier": {k: _brier(v, y) for k, v in p.items()}, "gain_W_vs_R2": gain,
            "ci95": [lo, hi], "gain_by_half": halves, "calibration_ratio": ratio,
            "gain_W1_vs_R1": _brier(p["R1"], y) - _brier(p["W1"], y),
            "gain_by_water_body": {w: _brier(p["R2"][i], y[i]) - _brier(p["W"][i], y[i]) for w, i in idx.items()},
            "conditions": cond, "verdict": "passes" if all(cond.values()) else "fails as stated"}
    return out


def counts(con) -> dict:
    """Rows, bathing waters, days run and days ok, for the season's checks on the log."""
    have = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    if not set(SCHEMA) <= have:
        return {"rows": 0, "points": 0, "days": 0, "days_ok": 0, "tables": "not yet made"}
    lg = con.execute(f"SELECT issue_day, wqa_point, p_w FROM {LOG}").df()
    dy = con.execute(f"SELECT status FROM {DAYS}").df()
    return {"rows": int(len(lg)), "rows_with_weather": int(lg["p_w"].notna().sum()) if len(lg) else 0,
            "points": int(lg["wqa_point"].nunique()) if len(lg) else 0,
            "issue_days": int(lg["issue_day"].nunique()) if len(lg) else 0,
            "days": int(len(dy)), "days_ok": int((dy["status"] == "ok").sum()) if len(dy) else 0}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("counts",))
    ap.add_argument("--db", type=Path, default=None, help="the state database (default: config.DUCKDB_PATH)")
    a = ap.parse_args(argv)
    import duckdb

    from dipcast import config
    con = duckdb.connect(str(a.db or config.DUCKDB_PATH), read_only=True)
    try:
        print(json.dumps(counts(con), indent=1))
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
