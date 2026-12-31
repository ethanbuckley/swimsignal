"""Today's surface temperature at English lakes with no thermometer, from the weather
(docs/LAKE-TEMPERATURE-WEATHER-2026-12.md). It replaces the air-curve figure at the listed lake places only.

The method is a straight-line fit and boosted trees, averaged, read from data/processed/lake_weather.v1.json: no model
library is needed. Its inputs are daily means of the Met Office 2 km forecast series at the middle of each lake, read
from the same public files as the hourly weather (hourly.py), and kept between builds. The first build reads
SPIN_DAYS of them; later builds read the last few days only.

Undo: DIPCAST_LAKE_WEATHER="" in switches.toml. Any failure leaves the air-curve figure standing."""

from __future__ import annotations

import json
import logging
import math
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np

from dipcast import config, hourly

log = logging.getLogger(__name__)

MODEL = config.PROCESSED / "lake_weather.v1.json"
CACHE_NAME = "lake_weather_days.json"
ROUTE = "lake_weather"
VARS = ("temperature_2m", "relative_humidity_2m", "cloud_cover", "shortwave_radiation", "wind_speed_10m")
SPIN_DAYS = 200     # read back this far the first time
MIN_DAYS = 150      # fewer unbroken days than this and there is no figure: the heat balance has not settled
REFRESH_H = 3.0
BUDGET_S = 120.0
BLOCK_DAYS = 40     # kept after each block, so a build that runs out of time carries on next time
LAPSE = 0.0065
SIGMA = 5.670374e-8


def load(path: Path = MODEL) -> dict | None:
    try:
        doc = json.loads(Path(path).read_text())
        return doc if doc["lakes"] and doc["trees"] and doc["line"] else None
    except (OSError, ValueError, KeyError) as e:
        log.warning("lake weather method not loaded (%s)", e)
        return None


# ---------------------------------------------------------------- daily inputs
def daily(lake: dict, hours: dict[str, np.ndarray], first: date) -> dict[str, list[float]]:
    """{day: [air, dew, sun, wind, cloud]} at the lake from hourly forecast values starting at midnight UTC on `first`.
    A day needs 20 hours with every value. Air and dew point are moved from the weather square's height to the lake's."""
    t, rh = hours["temperature_2m"], np.clip(hours["relative_humidity_2m"], 1, 100)
    a = np.log(rh / 100) + 17.62 * t / (243.12 + t)
    lift = LAPSE * (lake["square_height_m"] - lake["height_m"])
    cols = [t + lift + lake["air_shift"], 243.12 * a / (17.62 - a) + lift, hours["shortwave_radiation"] * lake["sun_ratio"],
            hours["wind_speed_10m"] * lake["wind_ratio"], hours["cloud_cover"]]
    m = np.stack(cols, 1)
    out = {}
    for d in range(len(m) // 24):
        x = m[d * 24:(d + 1) * 24]
        x = x[np.isfinite(x).all(1)]
        if len(x) >= 20:
            out[(first + timedelta(days=d)).isoformat()] = [round(float(v), 3) for v in x.mean(0)]
    return out


def _run(kept: dict, day: date) -> np.ndarray | None:
    """The unbroken run of days ending on `day`, oldest first, or None under MIN_DAYS."""
    rows, d = [], day
    while (r := kept.get(d.isoformat())) is not None:
        rows.append(r)
        d -= timedelta(days=1)
    return np.array(rows[::-1], float) if len(rows) >= MIN_DAYS else None


def _vapour(t):
    return 6.112 * math.exp(17.67 * t / (t + 243.5))


def mixed_temperature(days: np.ndarray, depth: float) -> float:
    """The water a simple heat balance gives today for a mixed layer of `depth` metres, run over `days`."""
    water = max(days[0][0], 4.0)
    for air, dew, sun, wind, cloud in days.tolist():
        dew = min(dew, air)
        ea, tk = _vapour(dew), air + 273.15
        sky = 0.97 * SIGMA * tk ** 4 * min(0.642 * (ea / tk * 100) ** (1 / 7) * (1 + 0.22 * cloud ** 2 / 1e4), 1.0)
        f = 4.0 + 2.0 * wind
        for _ in range(4):
            q = (0.93 * sun + sky - 0.97 * SIGMA * (water + 273.15) ** 4
                 - f * (_vapour(water) - ea) - 0.61 * f * (water - air))
            water = min(max(water + 21600 * q / (4.186e6 * depth), 0.0), 35.0)
    return water


def inputs(lake: dict, days: np.ndarray, day: date) -> dict[str, float]:
    air, dew, sun, wind = days[:, 0], np.minimum(days[:, 1], days[:, 0]), days[:, 2], days[:, 3]
    x = {f"air_{n}": air[-n:].mean() for n in (1, 3, 7, 14, 30, 60)}
    x |= {f"sun_{n}": sun[-n:].mean() for n in (3, 7, 14, 30)}
    x |= {f"wind_{n}": wind[-n:].mean() for n in (3, 7, 14, 30)}
    x["dew_7"] = dew[-7:].mean()
    x |= {f"mix_{m:g}": mixed_temperature(days, m) for m in (1.5, 3.0, 6.0, 12.0, 25.0)}
    a = 2 * math.pi * day.timetuple().tm_yday / 365.25
    x |= {"sin1": math.sin(a), "cos1": math.cos(a), "sin2": math.sin(2 * a), "cos2": math.cos(2 * a)}
    nan = float("nan")
    x |= {"log_area": math.log10(lake["area_km2"]), "log_depth": math.log10(lake["depth_m"]) if lake.get("depth_m") else nan,
          "height": lake["facts_height_m"], "lat": lake["lat"], "lon": lake["lon"], "reservoir": float(lake["reservoir"])}
    return {k: float(v) for k, v in x.items()}


# ---------------------------------------------------------------- the two fits
def _line(line: dict, names: list[str], x: dict) -> float:
    d = [x[c] for c in names if c not in ("log_area", "log_depth")]
    area = min(max(x["log_area"], -3), 1.3) if math.isfinite(x["log_area"]) else math.nan
    depth = min(max(x["log_depth"], 0), 1.8) if math.isfinite(x["log_depth"]) else math.nan
    d += [float(not math.isfinite(area)), float(not math.isfinite(depth))]
    area = -1.5 if not math.isfinite(area) else area
    depth = 0.4 if not math.isfinite(depth) else depth
    d += [area, depth]
    for m in ("mix_1.5", "mix_12", "mix_25"):
        gap = x[m] - x["mix_3"]
        d += [gap * area, gap * depth]
    d += [x["height"] * x["mix_3"], area * x["mix_3"], depth * x["mix_3"]]
    z = (np.array(d) - line["mean"]) / line["scale"]
    return float(line["b0"] + (z - line["shift"]) @ np.array(line["b"]))


def _trees(model: dict, row: list[float]) -> float:
    total = model["base"]
    for t in model["trees"]:
        i = 0
        while t["f"][i] >= 0:
            v = row[t["f"][i]]
            left = bool(t["m"][i]) if math.isnan(v) else v <= t["t"][i]
            i = t["l"][i] if left else t["r"][i]
        total += t["v"][i]
    return total


def predict(doc: dict, x: dict) -> float:
    row = [x[c] for c in doc["inputs"]]
    trees = sum(_trees(m, row) for m in doc["trees"]) / len(doc["trees"])
    return (_line(doc["line"], doc["inputs"], x) + trees) / 2


def season(day: date) -> str:
    return ("winter", "spring", "summer", "autumn")[day.month % 12 // 3]


def estimate(doc: dict, lake: dict, kept: dict, day: date) -> dict | None:
    days = _run(kept, day)
    if days is None:
        return None
    t = predict(doc, inputs(lake, days, day))
    lo, hi = doc["errors"][season(day)]   # 10th and 90th percentile of (estimate - reading) at lakes not fitted on
    shown = lambda v: int(math.floor(max(v, 0.0) + 0.5))
    return {"temp_c": shown(t), "low_c": shown(t - hi), "high_c": shown(t - lo)}


# ---------------------------------------------------------------- weather kept between builds
def read_days(doc: dict, first: date, last: date, bucket) -> dict[str, dict]:
    """{lake key: {day: inputs}} from the public files, first to last day."""
    lakes = doc["lakes"]
    cells = [hourly.grid_cell(k["lat"], k["lon"]) for k in lakes.values()]
    size = int(bucket.meta(hourly.UKV)["chunk_time_length"])
    start = int(datetime(first.year, first.month, first.day, tzinfo=UTC).timestamp()) // 3600
    n = ((last - first).days + 1) * 24
    got = hourly.read(bucket, {v: (hourly.UKV, v, cells, start, size) for v in VARS}, hours=n)
    return {key: daily(lake, {v: got[v][i] for v in VARS}, first) for i, (key, lake) in enumerate(lakes.items())}


def current_days(doc: dict, cache: Path, now: datetime, bucket=None, ask=read_days) -> dict[str, dict]:
    """The kept days, brought up to today. Never raises: what was kept stands if the read fails."""
    today = now.astimezone(UTC).date()
    try:
        kept = json.loads(cache.read_text())
        assert kept["version"] == doc["version"]
    except (OSError, ValueError, KeyError, AssertionError):
        kept = {"version": doc["version"], "made_at": None, "lakes": {}}
    have = kept["lakes"]
    missing = [today - timedelta(days=i) for i in range(SPIN_DAYS, -1, -1)
               if any((today - timedelta(days=i)).isoformat() not in have.get(k, {}) for k in doc["lakes"])]
    fresh = kept["made_at"] and (now - datetime.fromisoformat(kept["made_at"])).total_seconds() < REFRESH_H * 3600
    if fresh and not missing:
        return have
    first = min([*missing, today - timedelta(days=2)])   # the last days are forecasts and are read again
    bucket = bucket or hourly.Bucket(time.monotonic() + BUDGET_S)
    try:
        while first <= today:
            last = min(first + timedelta(days=BLOCK_DAYS - 1), today)
            for key, days in ask(doc, first, last, bucket).items():
                have.setdefault(key, {}).update(days)
            floor = (today - timedelta(days=SPIN_DAYS)).isoformat()
            kept["lakes"] = have = {k: {d: v for d, v in days.items() if d >= floor} for k, days in have.items()}
            kept["made_at"] = now.isoformat() if last == today else None
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(kept, separators=(",", ":")))
            first = last + timedelta(days=1)
    except Exception as e:  # noqa: BLE001 - the air-curve figure stands
        log.warning("lake weather not read (%s: %s)", type(e).__name__, e)
    return have


def apply(results: list[dict], cache: Path, now: datetime, doc: dict | None = None, ask=read_days) -> dict:
    """Replace today's air-curve figure with this one at the listed lake places. Returns the build's health entry.
    A place keeps its figure where there is none to replace, where the weather is missing, or where a sensor reports.
    No river is touched, so the river corrections (water_temp_c1) can never be applied to the same figure."""
    doc = load() if doc is None else doc
    out = {"listed": 0, "replaced": 0}
    if doc is None:
        return out
    today = now.astimezone(hourly_uk()).date()
    wanted = [r for r in results if r.get("kind") == "lake" and r.get("id") in doc["spots"] and r.get("water_temp_est")
              and not r.get("water_temp") and r["water_temp_est"].get("date") == today.isoformat()]
    out["listed"] = len(wanted)
    if not wanted:
        return out
    kept = current_days(doc, cache, now, ask=ask)
    done: dict[str, dict | None] = {}
    for r in wanted:
        key = doc["spots"][r["id"]]
        try:
            if key not in done:
                done[key] = estimate(doc, doc["lakes"][key], kept.get(key, {}), today)
            e = done[key]
        except Exception as ex:  # noqa: BLE001 - one lake failing leaves its figure
            log.warning("lake weather estimate at %s: %s", r.get("name"), ex)
            continue
        if e:
            old = r["water_temp_est"]
            r["water_temp_est"] = {**e, "date": old["date"], "route": ROUTE, "tested": True, "typical_c": doc["typical_c"],
                                   "formula_temp_c": old["temp_c"], "air_7d_c": old.get("air_7d_c")}
            out["replaced"] += 1
    return out


def hourly_uk():
    from zoneinfo import ZoneInfo
    return ZoneInfo("Europe/London")
