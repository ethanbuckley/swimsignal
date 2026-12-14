"""LAKE-SAT-FRESH's shadow log and scorer (docs/LAKE-SAT-FRESH-2027.md).

With DIPCAST_LAKE_SAT_SHADOW=1, once a UK day from May to September, at the first build at or after 06:00:

1. The Landsat 8 and 9 Level-2 scenes of the last SEARCH_DAYS days over the 150 lakes. Each new one is kept with
   the time it was first seen (lake_sat_scenes_v1). Those times are the summer catalogue delays.
2. Each scene and lake pair not yet read whose image is at most MAX_AGE days old, read once with #964's reading code
   (lake_sat_reads_v1, with the time of the read).
3. At each lake with a clear reading 0 to MAX_AGE days old that was read before now: the live lake estimate today
   and on the image day, before rounding, from Open-Meteo air fetched now; the frozen candidate; both shown
   (shadow_lake_sat_fresh_v1).
4. One row for each day's attempt (lake_sat_days_v1).

The four tables are in the state database, which the build keeps and publishes already. Rows are only added. It's a
shadow: nothing here reaches the site, and nothing here can stop a build."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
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

from dipcast import config  # noqa: E402

log = logging.getLogger(__name__)

CANDIDATE = REPO / "docs" / "lake-sat-fresh" / "candidate.v1.json"
CANDIDATE_SHA256 = "420a0cb3a1fa34f091de60c1cd1566567179852159b2605ba686cf880c28b0af"
LAKES = REPO / "docs" / "lake-sat-fresh" / "lakes.v1.json"
LAKES_SHA256 = "f8cc010f4ae0a65cb79ab6013d18da647fcaf088df8d3825cb9daf4714e03be9"
RULE = "lake-sat-fresh-2027"
TZ = "Europe/London"
MONTHS = (5, 6, 7, 8, 9)
FIRST_HOUR = 6            # the first build at or after 06:00 UK time does the day's step
FIRST_MONTH_DAY = (5, 1)  # readings from 1 May, as the candidate was fitted (#971's newest_available)
SEARCH_DAYS = 30
PAST_DAYS = 40            # the 30 days of air to an image day up to 5 days back, and some spare
FORECAST_DAYS = 2         # today, and the UTC day that ends it in summer time
TRIES_A_DAY = 3           # a day whose air request failed is tried again, at most this many times
MAX_REQUESTS, MAX_BYTES = 2000, 100 * 1024**2   # a day's caps on Planetary Computer
LEDGER_DAYS = 14
FOLDER = "lake_sat_shadow"   # in the state folder: a request ledger a day
LARGE_KM2 = 1.0
BAR_GAIN, BAR_G90 = -0.05, 3.0
WHAT = "lake_sat_shadow"     # the Open-Meteo ledger's name for these requests

SCENES, READS, LOG, DAYS = "lake_sat_scenes_v1", "lake_sat_reads_v1", "shadow_lake_sat_fresh_v1", "lake_sat_days_v1"
SCHEMA = {
    SCENES: (("scene", "VARCHAR"), ("platform", "VARCHAR"), ("image_time", "TIMESTAMPTZ"), ("image_date", "DATE"),
             ("first_seen", "TIMESTAMPTZ"), ("cloud", "DOUBLE"), ("epsg", "INTEGER")),
    READS: (("scene", "VARCHAR"), ("wb_id", "VARCHAR"), ("image_date", "DATE"), ("reading_c", "DOUBLE"),
            ("n", "INTEGER"), ("n_in", "INTEGER"), ("why", "VARCHAR"), ("read_at", "TIMESTAMPTZ")),
    LOG: (("issued_at", "TIMESTAMPTZ"), ("issue_day", "DATE"), ("wb_id", "VARCHAR"), ("linked", "BOOLEAN"),
          ("area_km2", "DOUBLE"), ("scene", "VARCHAR"), ("image_date", "DATE"), ("age_days", "INTEGER"),
          ("reading_c", "DOUBLE"), ("read_at", "TIMESTAMPTZ"), ("scene_first_seen", "TIMESTAMPTZ"),
          ("live_d", "DOUBLE"), ("live_a", "DOUBLE"), ("x", "DOUBLE"), ("candidate", "DOUBLE"),
          ("live_shown", "DOUBLE"), ("candidate_shown", "DOUBLE"), ("route", "VARCHAR"), ("air_cell_lat", "DOUBLE"),
          ("air_cell_lon", "DOUBLE"), ("elevation_m", "DOUBLE"), ("air_fetched_at", "TIMESTAMPTZ"),
          ("candidate_sha", "VARCHAR"), ("model_sha", "VARCHAR"), ("rule", "VARCHAR"), ("version", "VARCHAR")),
    DAYS: (("issue_day", "DATE"), ("started_at", "TIMESTAMPTZ"), ("issued_at", "TIMESTAMPTZ"), ("status", "VARCHAR"),
           ("scenes", "INTEGER"), ("new_scenes", "INTEGER"), ("pairs", "INTEGER"), ("read_pairs", "INTEGER"),
           ("readings", "INTEGER"), ("fresh_lakes", "INTEGER"), ("rows", "INTEGER"), ("stopped", "VARCHAR"),
           ("air_error", "VARCHAR"), ("requests", "INTEGER"), ("bytes", "INTEGER"), ("model_sha", "VARCHAR")),
}


def columns(table: str) -> tuple[str, ...]:
    return tuple(c for c, _ in SCHEMA[table])


def ensure_tables(con) -> None:
    for t, cols in SCHEMA.items():
        con.execute(f"CREATE TABLE IF NOT EXISTS {t} ({', '.join(f'{c} {k}' for c, k in cols)})")


def read_table(con, table: str, where: str = "", params=()) -> pd.DataFrame:
    """A table as a frame, its times read as epoch milliseconds (as forecast_log reads them: DuckDB wants pytz to hand
    back zoned times, and the project doesn't install it), then made UTC."""
    kinds = dict(SCHEMA[table])
    sel = ", ".join(f"epoch_ms({c}) AS {c}" if k == "TIMESTAMPTZ" else c for c, k in kinds.items())
    df = con.execute(f"SELECT {sel} FROM {table} {where}", list(params)).df()
    for c, k in kinds.items():
        if k == "TIMESTAMPTZ":
            df[c] = pd.to_datetime(df[c], unit="ms", utc=True)
    return df


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def frozen() -> tuple[dict, dict] | None:
    """The frozen candidate and lake list, or None (with a warning) if either is missing or not the frozen file."""
    try:
        c, lk = CANDIDATE.read_bytes(), LAKES.read_bytes()
    except OSError:
        return None
    if _sha(c) != CANDIDATE_SHA256 or _sha(lk) != LAKES_SHA256:
        log.warning("%s off: the candidate or lake file is not the frozen one", RULE)
        return None
    return json.loads(c), json.loads(lk)


def shown(x) -> np.ndarray:
    """A whole degree, half up, not below 0: the statement's rule for both arms."""
    return np.floor(np.maximum(np.asarray(x, float), 0.0) + 0.5)


def candidate(live_d: float, live_a: float | None, s: float | None, age: float | None, cand: dict) -> float:
    """The frozen rule: live(d) + exp(-age / tau) x (w x (s - live(a)) + c) with a reading 0 to max_age days old,
    else live(d)."""
    if (age is None or s is None or live_a is None or not np.isfinite([age, s, live_a]).all()
            or not 0 <= age <= cand["max_age_days"]):
        return float(live_d)
    return float(live_d + math.exp(-age / cand["tau_days"]) * (cand["w"] * (s - live_a) + cand["c"]))


def live_raw(model, hourly: pd.DataFrame, day, area_km2: float | None, elevation: float | None) -> tuple[float, str] | None:
    """The live lake estimate on `day` before rounding, and its route: water_temp.estimate_any's lake branch for May to
    September, step for step (tests/test_lake_sat_shadow.py checks the two agree once rounded). None without a model,
    without all 30 days of air, or outside the model's months."""
    from dipcast.model import water_temp as wt
    if model is None or "lake" not in model.curves:
        return None
    day = pd.Timestamp(pd.Timestamp(day).date())
    if day.month not in model.months:
        return None
    air = wt.air_features(model, hourly, day)
    if air is None:
        return None
    if area_km2 is not None and area_km2 >= wt.LARGE_LAKE_KM2:
        route, t = "lake_curve", float(wt.mohseni(air["a7"], *model.curves["lake"]))
    else:
        route = "lake_model"
        ang = 2 * np.pi * day.day_of_year / 365.25
        feats = {**air, "doy_sin": np.sin(ang), "doy_cos": np.cos(ang), "type_code": model.type_code["lake"],
                 "log_lake_area": np.log10(area_km2) if area_km2 and area_km2 > 0 else np.nan,
                 "log_upstream_km": np.nan, "elevation": np.nan if elevation is None else float(elevation)}
        t = float(model.predict_rows(pd.DataFrame([{**feats, "type": "lake"}]))[0])
    return (t, route) if np.isfinite(t) else None


def fresh(reads: pd.DataFrame, day, issued_at, max_age: int) -> pd.DataFrame:
    """Each lake's newest clear reading for `day`: image date 0 to max_age days before it, from 1 May of the same year,
    read at or before `issued_at`. A later image wins, then more pixels."""
    if reads.empty:
        return reads
    day = pd.Timestamp(day).normalize()
    img = pd.to_datetime(reads["image_date"])
    first = pd.Timestamp(day.year, *FIRST_MONTH_DAY)
    ok = (reads["reading_c"].notna() & (img <= day) & (img >= day - pd.Timedelta(days=max_age)) & (img >= first)
          & (pd.to_datetime(reads["read_at"], utc=True) <= pd.Timestamp(issued_at)))
    sub = reads[ok].assign(_img=img[ok], _n=reads.loc[ok, "n"].fillna(0))
    sub = sub.sort_values(["wb_id", "_img", "_n", "scene"]).groupby("wb_id").tail(1)
    return sub.drop(columns=["_img", "_n"]).reset_index(drop=True)


def pairs_to_read(items: list[dict], outlines_ll, wbs: list[str], done: set, today, max_age: int,
                  full_cloud: float) -> list[tuple[str, str]]:
    """(scene, wb_id) not yet read whose image is 0 to max_age days before `today`, from a scene with a grid and cloud
    cover under full_cloud whose footprint holds the whole outline (#964's rule)."""
    from shapely.geometry import shape
    out = []
    for it in items:
        age = (pd.Timestamp(today) - pd.Timestamp(it["date"])).days
        if not 0 <= age <= max_age:
            continue
        if (it.get("cc") is not None and float(it["cc"]) >= full_cloud) or it.get("epsg") is None or not it.get("transform"):
            continue
        fp = shape(it["footprint"])
        out += [(it["id"], wb) for wb in wbs if (it["id"], wb) not in done and fp.contains(outlines_ll[wb])]
    return out


def fetch_air(cells: list[tuple[float, float]], request=None) -> dict:
    """Hourly air for each cell, PAST_DAYS back and FORECAST_DAYS on, as the build's forecast request asks it (same
    endpoint and variables), booked in the build's Open-Meteo ledger under WHAT. Raises when the ration has no room or
    the request fails."""
    from dipcast.ingest import rainfall as rf
    out = {}
    for i in range(0, len(cells), rf.FORECAST_BATCH):
        chunk = cells[i:i + rf.FORECAST_BATCH]
        weight = rf.call_weight(len(chunk), PAST_DAYS + FORECAST_DAYS, variables=len(rf.FORECAST_VARIABLES.split(",")))
        if not rf.may_spend(weight, WHAT):
            raise RuntimeError("the day's Open-Meteo ration is spent")
        params = {"latitude": ",".join(f"{c[0]:.3f}" for c in chunk), "longitude": ",".join(f"{c[1]:.3f}" for c in chunk),
                  "hourly": rf.FORECAST_VARIABLES, "past_days": PAST_DAYS, "forecast_days": FORECAST_DAYS, "timezone": "UTC"}
        res = (request or rf._request)(config.OPEN_METEO_FORECAST, params, timeout=30, attempts=3)
        rf.spend(weight, WHAT)
        res = res if isinstance(res, list) else [res]
        out |= {c: rf._to_frame(r, *c) for c, r in zip(chunk, res, strict=True)}
    return out


def _now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def _model_sha() -> str | None:
    from dipcast.model import water_temp as wt
    try:
        return _sha(Path(wt.MODEL_PATH).read_bytes())
    except OSError:
        return None


def _db(path):
    from dipcast.forecast_log import _LOCK, _conn
    return _LOCK, _conn(path)


def run_day(now, *, path=None, sat=None, net=None, fetch=None, model=None, clock=_now, version=None,
            folder: Path | None = None) -> dict:
    """The day's step (module docstring). Returns the build's health entry; raises only on a fault in this code."""
    from dipcast.forecast_log import append_rows
    doc = frozen()
    if doc is None:
        return {"state": "off", "why": "the frozen files changed"}
    cand, lakes_doc = doc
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
            sc = read_table(con, SCENES)
            known = dict(zip(sc["scene"], sc["first_seen"], strict=True))
            reads = read_table(con, READS, "WHERE image_date >= ?", [today - timedelta(days=SEARCH_DAYS + 5)])
        finally:
            con.close()
    if any(s == "ok" for (s,) in tried) or len(tried) >= TRIES_A_DAY:
        return {"state": "done today", "tries": len(tried)}

    if sat is None:
        import lake_satellite_temp as sat   # scripts/, beside this file
    lakes = {x["wb_id"]: x for x in lakes_doc["lakes"]}
    wbs = sorted(lakes)
    polys = sat.outlines().loc[wbs]
    folder = folder or (config.STATE / FOLDER)
    folder.mkdir(parents=True, exist_ok=True)
    for f in folder.glob("ledger-*.jsonl"):
        if f.stem.removeprefix("ledger-") < (today - timedelta(days=LEDGER_DAYS)).isoformat():
            f.unlink()
    net = net or sat.Net(folder / f"ledger-{today.isoformat()}.jsonl", max_requests=MAX_REQUESTS, max_bytes=MAX_BYTES,
                         max_requests_total=MAX_REQUESTS, max_bytes_total=MAX_BYTES)
    out = {"state": "ok", "day": today.isoformat()}
    started = clock()
    items = sat.search(net, (today - timedelta(days=SEARCH_DAYS)).isoformat(), today.isoformat(), sat.lake_box(polys))
    new = [it for it in items if it["id"] not in known]
    scene_rows = [(it["id"], it.get("platform"), pd.Timestamp(it["datetime"]).tz_convert("UTC"),
                   pd.Timestamp(it["date"]).date(), started, None if it.get("cc") is None else float(it["cc"]),
                   it.get("epsg")) for it in new]
    done = set(zip(reads["scene"], reads["wb_id"], strict=True)) if len(reads) else set()
    order = [w for w in wbs if lakes[w]["linked"]] + [w for w in wbs if not lakes[w]["linked"]]
    pairs = pairs_to_read(items, polys.to_crs(4326).geometry, order, done, today, cand["max_age_days"], sat.FULL_CLOUD)
    got, stopped = sat.run_reads(net, {x["id"]: x for x in items}, pairs, polys, order) if pairs else ([], None)
    read_at = clock()
    read_rows = [(r["scene"], r["wb_id"], pd.Timestamp(r["date"]).date(),
                  None if r.get("reading") is None else float(r["reading"]),
                  None if r.get("n") is None else int(r["n"]), None if r.get("n_in") is None else int(r["n_in"]),
                  r.get("why"), read_at) for r in got]
    new_reads = pd.DataFrame(read_rows, columns=list(columns(READS)))
    all_reads = pd.concat([x for x in (reads, new_reads) if len(x)], ignore_index=True) if len(reads) or len(new_reads) \
        else new_reads
    issued_at = clock()
    fr = fresh(all_reads, today, issued_at, cand["max_age_days"]) if len(all_reads) else all_reads
    seen = known | {r[0]: r[4] for r in scene_rows}
    model_sha = _model_sha()
    log_rows, air_error = [], None
    if len(fr):
        from dipcast.ingest.rainfall import grid_cell
        cell = {w: tuple(float(v) for v in grid_cell(lakes[w]["lat"], lakes[w]["lon"])) for w in fr["wb_id"]}
        try:
            if model is None:
                from dipcast.model import water_temp as wt
                model = wt.load()
            air = (fetch or fetch_air)(sorted(set(cell.values())))
        except Exception as e:  # noqa: BLE001 - recorded; the day is tried again at a later build
            air_error, air = (str(e) or type(e).__name__)[:300], {}
        fetched = clock()
        for r in fr.itertuples():
            lk, hourly = lakes[r.wb_id], air.get(cell[r.wb_id])
            if hourly is None or hourly.empty:
                continue
            elev = hourly["elevation_m"].dropna() if "elevation_m" in hourly else pd.Series(dtype=float)
            elev = float(elev.iloc[0]) if len(elev) else None
            d = live_raw(model, hourly, today, lk["area_km2"], elev)
            a = live_raw(model, hourly, r.image_date, lk["area_km2"], elev)
            if d is None or a is None:
                continue
            age = (pd.Timestamp(today) - pd.Timestamp(r.image_date)).days
            c = candidate(d[0], a[0], r.reading_c, age, cand)
            log_rows.append((issued_at, today, r.wb_id, bool(lk["linked"]), float(lk["area_km2"]), r.scene,
                             pd.Timestamp(r.image_date).date(), int(age), float(r.reading_c), r.read_at,
                             seen.get(r.scene), d[0], a[0], float(r.reading_c - a[0]), c, float(shown(d[0])),
                             float(shown(c)), d[1], cell[r.wb_id][0], cell[r.wb_id][1], elev, fetched,
                             CANDIDATE_SHA256, model_sha, RULE, version))
    status = "air failed" if air_error else "ok"
    summ = net.summary()
    day_row = (today, started, issued_at, status, len(items), len(new), len(pairs), len(got),
               sum(r[3] is not None for r in read_rows), len(fr), len(log_rows), stopped, air_error,
               summ.get("requests"), summ.get("bytes"), model_sha)
    lock, con = _db(path)
    with lock:
        try:
            ensure_tables(con)
            append_rows(con, SCENES, columns(SCENES), scene_rows)
            append_rows(con, READS, columns(READS), read_rows)
            append_rows(con, LOG, columns(LOG), log_rows)
            append_rows(con, DAYS, columns(DAYS), [day_row])
        finally:
            con.close()
    pinned = cand.get("live_model_sha256")
    return out | {"state": status, "scenes": len(items), "new_scenes": len(new), "read_pairs": len(got),
                  "readings": day_row[8], "fresh_lakes": len(fr), "rows": len(log_rows), "stopped": stopped,
                  "air_error": air_error, "model_is_pinned": None if model_sha is None else model_sha == pinned, **summ}


def log_day(now, *, version=None, **kw) -> dict:
    """The build's call: run_day with the switch on, never raising. Returns the health entry."""
    if not config.LAKE_SAT_SHADOW:
        return {"on": False}
    try:
        return {"on": True, **run_day(now, version=version, **kw)}
    except Exception as e:  # noqa: BLE001 - a shadow must never fail the build
        log.warning("%s: %s", RULE, e)
        return {"on": True, "state": "error", "error": (str(e) or type(e).__name__)[:300]}


# ------------------------------------------------------------------ the read (31 January 2028 and after)
def judged_rows(ea: pd.DataFrame, shadow: pd.DataFrame) -> pd.DataFrame:
    """EA rows (wb_id, date, temp; #959's rows, one a sampling point and day) joined to the day's shadow row at the
    same lake. Rows without one are not judged: the candidate is the comparator there."""
    lg = shadow.sort_values("issued_at").drop_duplicates(["wb_id", "issue_day"])
    e = ea.assign(date=pd.to_datetime(ea["date"]).dt.normalize(), wb_id=ea["wb_id"].astype(str))
    lg = lg.assign(issue_day=pd.to_datetime(lg["issue_day"]).dt.normalize())
    m = e.merge(lg, left_on=["wb_id", "date"], right_on=["wb_id", "issue_day"], how="inner")
    return m.assign(group="lake:" + m["wb_id"])


def judge(ea: pd.DataFrame, shadow: pd.DataFrame, draws: int = 2000) -> dict:
    """The statement's pass rule: gate 300 rows at 30 lakes; condition 1, the upper end of RMSE(candidate) -
    RMSE(comparator) at -0.05 or below; condition 2, the candidate's 9-in-10 upper end at 3.0 or below on all rows and,
    with 30 or more such lakes, on lakes of 1 km2 and over. Two-way bootstrap by lake and ISO week, #959's seed. The
    linked lakes are reported apart, with no gate."""
    import water_temp_lake_drift_lag as dl
    m = judged_rows(ea, shadow)
    t = m["temp"].to_numpy(float)
    errs = {"live": m["live_shown"].to_numpy(float) - t, "cand": m["candidate_shown"].to_numpy(float) - t}
    refs = {"cand": "live"}

    def part(mask, gate):
        b = dl.block(m[mask], {k: v[mask] for k, v in errs.items()}, refs, gate, draws)
        return b, (None if "stats" not in b else {"arm": b["stats"]["cand"], "diff": b["stats"]["cand-live"],
                                                    "live": b["stats"]["live"]})

    every = np.ones(len(m), bool)
    out = {"rows": int(len(m)), "lakes": int(m["group"].nunique()), "rule": RULE}
    b_all, v_all = part(every, True)
    out["all"] = b_all
    if v_all is None:
        out["verdict"] = "too few to judge"
    else:
        large = (m["area_km2"] >= LARGE_KM2).to_numpy()
        b_large, v_large = part(large, True)
        out["large"] = b_large
        c1 = bool(v_all["diff"]["hi"] <= BAR_GAIN)
        c2_all = bool(v_all["arm"]["g90_hi"] <= BAR_G90)
        c2_large = None if v_large is None else bool(v_large["arm"]["g90_hi"] <= BAR_G90)
        out["verdict"] = {"condition_1": c1, "condition_2_all": c2_all, "condition_2_large": c2_large,
                          "passes": c1 and c2_all and c2_large is not False}
    linked = m["linked"].to_numpy(bool)
    if linked.sum() >= 2:
        b_l, v_l = part(linked, False)
        out["linked"] = b_l | ({"view": dl.linked_verdict(v_l)} if v_l else {})
    else:
        out["linked"] = {"rows": int(linked.sum()), "verdict": "too few to judge"}
    return out


def counts(con) -> dict:
    """The yearly report's counts: rows, lakes and linked rows in the log, days run, and the catalogue delays (days from
    image to first seen) of the scenes imaged after the log's first search. A scene found by that first search was in
    the catalogue before the log began, so its first-seen time says nothing about its delay."""
    have = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
    if not set(SCHEMA) <= have:
        return {"log_rows": 0, "lakes": 0, "linked_rows": 0, "days": 0, "days_ok": 0, "scenes": 0, "delay_days": {},
                "tables": "not yet made"}
    lg = con.execute(f"SELECT issue_day, wb_id, linked FROM {LOG}").df()
    sc = read_table(con, SCENES)
    dy = read_table(con, DAYS)
    if len(dy) and len(sc):
        sc = sc[pd.to_datetime(sc["image_time"], utc=True) >= dy["started_at"].min()]
    delay = ((pd.to_datetime(sc["first_seen"], utc=True) - pd.to_datetime(sc["image_time"], utc=True))
             .dt.total_seconds() / 86400) if len(sc) else pd.Series(dtype=float)
    q = {f"p{int(p)}": round(float(np.percentile(delay, p)), 2) for p in (10, 25, 50, 75, 90)} if len(delay) else {}
    within = {f"within_{n}": round(float((delay <= n).mean()), 3) for n in (3, 5, 10)} if len(delay) else {}
    return {"log_rows": int(len(lg)), "lakes": int(lg["wb_id"].nunique()) if len(lg) else 0,
            "linked_rows": int(lg["linked"].sum()) if len(lg) else 0, "days": int(len(dy)),
            "days_ok": int((dy["status"] == "ok").sum()) if len(dy) else 0, "scenes_timed": int(len(sc)),
            "delay_days": q | within}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("counts",))
    ap.add_argument("--db", type=Path, default=None, help="the state database (default: config.DUCKDB_PATH)")
    a = ap.parse_args(argv)
    import duckdb
    con = duckdb.connect(str(a.db or config.DUCKDB_PATH), read_only=True)
    try:
        print(json.dumps(counts(con), indent=1))
    finally:
        con.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
