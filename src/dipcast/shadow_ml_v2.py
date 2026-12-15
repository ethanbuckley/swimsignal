"""The ml-combined-v2-live shadow (docs/ML-COMBINED-V2-LIVE-2026-12.md, stated before any line was logged): at each
listed river spot that is a bathing water in the frozen file, once a build, for today only, the chance over 900 the
frozen model gives from what the build holds at issue, beside production's chance for the same spot and day from the
same build, in its own table, `shadow_ml_v2_live`, in the state database.

Inputs, all read at issue:
  P   production's own E. coli day row for today (48 and 24-hour rain from the forecast request, today's exposure,
      the date terms)
  O   the own record: the bathing water's results to the end of the 2026 season, carried in the frozen file as
      counts, sums and the last ten, plus this season's EA results in the build's sample file whose local day is at
      least seven days before today
  U   log1p of the overflows upstream as the forecast lists them
  W   rain over local days D-13 to D-7 and D-30 to D-7 from the same forecast request's past days (31 of them);
      missing under 90% hourly cover
Fallback: any missing input logs no model chance and `used = production`, with the reason.

Nothing here changes a forecast: it reads its inputs, never alters them, and is called only inside a guard that
logs and carries on if it fails. No page, alert, level or published score reads the table, and it is not the 2027
primary evaluation. Off unless DIPCAST_ML_V2_SHADOW=1 (config.ML_V2_SHADOW) and the frozen file is present at its
stated hash.
"""

from __future__ import annotations

import hashlib
import json
import logging
from functools import lru_cache

import numpy as np
import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

RULE = "ml-combined-v2-live"
TABLE = "shadow_ml_v2_live"
MODEL_PATH = config.PROCESSED / "ml_combined_v2_live.model.json"
SHA256 = "9e343339a88e26e8ca3939a9a6a785e463f0cbded78a862d7458eb49addfd86f"   # amendment 1
TZ = "Europe/London"
SITE_RADIUS_M = 100          # as lake_range: a spot this close to a bathing water's position is that bathing water
MONTHS = (5, 6, 7, 8, 9)     # logged May to September; the read scores 15 May to 30 September
LAST_ISSUE_DAY = pd.Timestamp("2028-09-30").date()   # the 2027 season, and 2028 if the row gate is not met
SAMPLES = "ecoli_samples.parquet"   # forecast_log.ECOLI_SAMPLES: this season's EA results at inland bathing waters
COLUMNS = ("issued_at", "issue_day", "bw_id", "p_model", "p_production", "p_published", "used", "fallback_reason",
           "lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos", "own_meanlog", "own_recent", "own_rate900",
           "own_n", "season_results_used", "season_results_newest", "upstream", "upstream_fit", "wet7", "wet24",
           "wet7_cover", "wet24_cover", "rule", "model_sha256", "version")

_build: dict = {"logged": set()}


# ------------------------------------------------------------------ the frozen file
@lru_cache(maxsize=1)
def model() -> dict | None:
    """The frozen model, or None when it is missing or not at its stated hash."""
    if not MODEL_PATH.exists():
        return None
    b = MODEL_PATH.read_bytes()
    if hashlib.sha256(b).hexdigest() != SHA256:
        log.warning("ml-combined-v2-live shadow off: %s is not at its stated hash", MODEL_PATH.name)
        return None
    return json.loads(b)


def clear_cache() -> None:
    model.cache_clear()
    season_results.cache_clear()


def enabled() -> bool:
    return bool(config.ML_V2_SHADOW) and model() is not None


def logs(issued_at: pd.Timestamp) -> bool:
    d = issued_at.tz_convert(TZ)
    return d.month in MONTHS and d.date() <= LAST_ISSUE_DAY


def site_for(m: dict, lat: float, lon: float) -> str | None:
    best, best_d = None, SITE_RADIUS_M
    for bw, s in m["sites"].items():
        dy = (s["lat"] - lat) * 111_195.0
        dx = (s["lon"] - lon) * 111_195.0 * np.cos(np.radians(lat))
        d = float(np.hypot(dx, dy))
        if d <= best_d:
            best, best_d = bw, d
    return best


# ------------------------------------------------------------------ inputs
def local_day(t) -> int:
    d = pd.Timestamp(t)
    d = d.tz_localize("UTC") if d.tzinfo is None else d
    return int((d.tz_convert(TZ).tz_localize(None).normalize().to_datetime64().astype("datetime64[D]")).astype(np.int64))


@lru_cache(maxsize=1)
def season_results() -> dict[str, list[tuple[int, float]]]:
    """{bw_id: [(local day, E. coli)]} from the build's sample file, read once a build; empty when absent."""
    p = config.state_read(SAMPLES)
    if not p.exists():
        return {}
    d = pd.read_parquet(p, columns=["bw_id", "sample_time", "ecoli"]).dropna(subset=["sample_time", "ecoli"])
    out: dict[str, list[tuple[int, float]]] = {}
    for b, t, e in zip(d["bw_id"].astype(str), d["sample_time"], pd.to_numeric(d["ecoli"], errors="coerce"),
                       strict=True):
        if np.isfinite(e):
            out.setdefault(b, []).append((local_day(t), float(e)))
    return out


def own_from_state(state: dict | None, newer: list[tuple[int, float]], day: int, pooled, lag_days: int,
                   shrink_m: float, recent: int) -> tuple[dict[str, float], int, int | None]:
    """(features, season results used, newest used day): ml_combined_v2_live.own_from_state, repeated here so the
    build needs no research script (tests/test_ml_combined_v2_live.py checks they agree). Results from the carried
    state that fall inside the lag are not expected and raise."""
    p0, mu0 = pooled
    n, s, k = (state["n"], state["sum_log"], state["n_over"]) if state else (0, 0.0, 0)
    last = [(d, a) for d, a, _ in state["last"]] if state else []
    if state and state["last_day"] > day - lag_days:
        raise ValueError("the carried state holds results inside the lag")
    used, newest = 0, None
    for d, e in sorted(newer, key=lambda x: x[0]):
        if d > day - lag_days or (state and d <= state["last_day"]):
            continue   # inside the lag, or already in the carried state
        a = float(np.log10(max(float(e), 1.0)))
        n, s, k = n + 1, s + a, k + (float(e) > 900)
        last.append((d, a))
        used, newest = used + 1, d
    tail = [a for _, a in last[-recent:]]
    return ({"own_meanlog": (s + shrink_m * mu0) / (n + shrink_m),
             "own_recent": (sum(tail) + shrink_m * mu0) / (len(tail) + shrink_m),
             "own_rate900": (k + shrink_m * p0) / (n + shrink_m), "own_n": float(np.log1p(n))}, used, newest)


def wet(hourly: pd.Series, today: pd.Timestamp, days: int, lag: int, min_cover: float) -> tuple[float, float]:
    """(log1p mm or nan, cover) over the `days` whole local days ending `lag` days before today, from an hourly
    series labelled at the end of each hour (as ml_combined_v1.window_bounds and window_sums)."""
    day = pd.Timestamp(today).tz_convert(TZ).tz_localize(None).normalize()
    end = (day - pd.Timedelta(days=lag - 1)).tz_localize(TZ).tz_convert("UTC")
    start = (day - pd.Timedelta(days=lag - 1 + days)).tz_localize(TZ).tz_convert("UTC")
    s = hourly.copy()
    s.index = pd.DatetimeIndex(s.index).tz_convert("UTC")
    s = s.sort_index()
    s = s[~s.index.duplicated(keep="first")]
    w = s[(s.index > start) & (s.index <= end)]
    hours = (end - start) / pd.Timedelta(hours=1)
    cover = float(w.notna().sum() / hours)
    tot = float(np.nansum(w.to_numpy(dtype=float)))
    return (float(np.log1p(tot)) if cover >= min_cover else float("nan")), cover


def raw(m: dict, X: np.ndarray) -> np.ndarray:
    """Baseline plus each tree's leaf value: left when x <= threshold, a missing value as the tree learned."""
    out = np.full(len(X), m["baseline"], dtype=float)
    for t in m["trees"]:
        node = np.zeros(len(X), dtype=int)
        feat, thr = np.asarray(t["feature"]), np.asarray(t["threshold"], dtype=float)
        miss, left, right = np.asarray(t["missing_left"], bool), np.asarray(t["left"]), np.asarray(t["right"])
        leaf, value = np.asarray(t["leaf"], bool), np.asarray(t["value"], dtype=float)
        for _ in range(64):
            live = ~leaf[node]
            if not live.any():
                break
            i = np.flatnonzero(live)
            x = X[i, feat[node[i]]]
            go_left = np.where(np.isnan(x), miss[node[i]], x <= thr[node[i]])
            node[i] = np.where(go_left, left[node[i]], right[node[i]])
        out += value[node]
    return out


def inputs(m: dict, bw: str, issued_at: pd.Timestamp, x_today: pd.Series, hourly: pd.Series, upstream: int,
           results: dict[str, list[tuple[int, float]]]) -> dict:
    """Every model input for today at bathing water `bw`, with what was used to make it."""
    day = local_day(issued_at)
    own, used, newest = own_from_state(m["own_state"].get(bw), results.get(bw, []), day, m["pooled"], m["lag_days"],
                                       m["shrink_m"], m["recent"])
    w = m["wet"]
    (w7, c7), (w24, c24) = (wet(hourly, issued_at, n, w["lag_days"], w["min_cover"]) for n in w["days"])
    x = {c: float(x_today[c]) if c in x_today and pd.notna(x_today[c]) else float("nan")
         for c in ("lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos")}
    return {**x, **own, "lupstream": float(np.log1p(upstream)), "wet7": w7, "wet24": w24, "wet7_cover": c7,
            "wet24_cover": c24, "upstream": int(upstream), "season_results_used": used,
            "season_results_newest": newest}


def chance(m: dict, v: dict) -> float:
    X = np.array([[v[c] for c in m["columns"]]], dtype=float)
    return float(1.0 / (1.0 + np.exp(-raw(m, X)[0])))


# ------------------------------------------------------------------ the log
def log_today(issued_at: pd.Timestamp, lat: float, lon: float, x_today: pd.Series, hourly: pd.Series, upstream: int,
              p_production: float, p_published: float | None, version: str | None, path=None) -> int:
    """Append today's line for the spot at (lat, lon) if it is a bathing water in the frozen file and not yet logged
    this build. Returns the rows written (0 or 1)."""
    m = model()
    if m is None or not logs(issued_at):
        return 0
    bw = site_for(m, lat, lon)
    if bw is None or bw in _build["logged"]:
        return 0
    _build["logged"].add(bw)
    v = inputs(m, bw, issued_at, x_today, hourly, upstream, season_results())
    missing = [c for c in m["columns"] if not np.isfinite(v[c])]
    p = None if missing else chance(m, v)

    def _f(x):
        return None if x is None or not np.isfinite(x) else float(x)
    row = (issued_at, issued_at.tz_convert(TZ).date(), bw, p, _f(p_production), _f(p_published),
           "production" if missing else "model", ",".join(missing) or None,
           *(_f(v[c]) for c in ("lrain48", "lrain24", "logit_risk", "doy_sin", "doy_cos", "own_meanlog",
                                "own_recent", "own_rate900", "own_n")),
           int(v["season_results_used"]), v["season_results_newest"], int(v["upstream"]),
           _f(m["upstream_fit"].get(bw)), _f(v["wet7"]), _f(v["wet24"]), _f(v["wet7_cover"]), _f(v["wet24_cover"]),
           RULE, SHA256, version)
    from dipcast.forecast_log import _LOCK, _conn, append_rows
    with _LOCK:
        con = _conn(path)
        try:
            con.execute(f"""
                CREATE TABLE IF NOT EXISTS {TABLE} (
                    issued_at TIMESTAMPTZ, issue_day DATE, bw_id VARCHAR, p_model DOUBLE, p_production DOUBLE,
                    p_published DOUBLE, used VARCHAR, fallback_reason VARCHAR, lrain48 DOUBLE, lrain24 DOUBLE,
                    logit_risk DOUBLE, doy_sin DOUBLE, doy_cos DOUBLE, own_meanlog DOUBLE, own_recent DOUBLE,
                    own_rate900 DOUBLE, own_n DOUBLE, season_results_used INTEGER, season_results_newest INTEGER,
                    upstream INTEGER, upstream_fit DOUBLE, wet7 DOUBLE, wet24 DOUBLE, wet7_cover DOUBLE,
                    wet24_cover DOUBLE, rule VARCHAR, model_sha256 VARCHAR, version VARCHAR)""")
            append_rows(con, TABLE, COLUMNS, [row])
        finally:
            con.close()
    return 1
