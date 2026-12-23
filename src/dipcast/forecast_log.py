"""Log every forecast and score it later against what the overflows actually did.

Three DuckDB tables in the state directory:

* forecast_overflows: one row per (issue, overflow, target day, lead) with the
  raw and calibrated spill probability. These are verifiable: the live feeds
  tell us afterwards whether the overflow discharged that day.
* forecast_points: one row per (issue, target day) with the point risk shown to
  the user. Not directly verifiable without water-quality samples; kept for
  the record and for the E. coli study.
* build_runs: one row per run of the site build (from 4 Oct 2026): how many spots
  got a forecast and which company feeds returned nothing. In the same file as the
  forecast log, so it survives between CI runs the same way (service_record).

`verify_live()` scores overflow-day forecasts whose target day has passed,
using the accumulated live history, and writes verification_live.json.
`verify_spots()` scores the level a spot's page shows, its logged exposure index,
against the same index built from the spills that happened, and writes
verification_spots_live.csv (docs/PREREGISTRATION-2027.md, amendment 1).

Scoring rules:

* Decision time. For each (overflow, issue day, target day) the forecast scored is
  the latest one issued by DECISION_HOUR local time on the issue day: what a
  swimmer planning the day would have seen. Issue days with no forecast by the
  cutoff are a missed deadline: counted and reported, not scored.
* Coverage. An overflow-day scores as "no spill" only if that overflow was
  observed with a known status (discharging or not) at least MIN_KNOWN_POLLS times
  that day, with no gap between observations (or between midnight and the first,
  or the last and midnight) longer than MAX_GAP_H, from a feed that looked current,
  and at least once the next day (live_coverage.parquet, written by
  ingest.live.save_live). A poll gap, an offline monitor, a stale or dead company
  feed is a missing observation, not a dry day. A feed that stamps no record is
  never current, so its overflows are not scored that day. Polls before 4 Oct 2026
  did not read South West Water's lastUpdated stamp (ingest.live.hub_names), so
  its overflows are scored from 5 Oct. Days from before the observation masks existed
  (observations_from) are not scored and are left out of the scoring window.
  Scores under a stricter gap rule are reported alongside.
* Spills. An overflow-day is a spill if a poll saw an event that touched that day
  (latest event start to end, or to the poll time while still discharging), or saw
  the overflow discharging with no event times, which counts on the local day of
  that poll.
* Versions. Every logged forecast carries a compact version stamp (spill model,
  calibration map, E. coli model, code, weather source); scores are broken down
  by stamp so successive changes are not mixed in one table.
* Rain. Overflow-days forecast without rainfall data (p logged as 0 with
  rain_available = false) are excluded.
* E. coli. A point forecast is compared with a sample only if it was issued
  before the sample was taken; lead 0 ("same day") is reported separately from
  leads 1-4 ("in advance").
* Warnings. Both forecasts are also counted as a warning system at
  the site's own high-risk line (SPILL_WARN_AT, ECOLI_WARN_AT): hits, misses, false
  alarms and correct quiet days, with the share a forecast of "no" every time would
  get right beside the share correct (warning_table).
"""

from __future__ import annotations

import json
import logging
import os
import threading
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow as pa
from sklearn.metrics import roc_auc_score

from dipcast import config
from dipcast.model.verify import reliability_table, scores

log = logging.getLogger(__name__)
_LOCK = threading.Lock()
LOCAL_TZ = "Europe/London"
DECISION_HOUR = 8         # local time: forecasts available by then count for that issue day
MIN_KNOWN_POLLS = 6       # known-status polls on the target day needed to score a non-event
# The longest unobserved stretch allowed on a scored day. The rule was written for a poller
# running every 30 minutes, but GitHub starts the schedule when it can: on 29 and 30 Sep 2026 it
# ran 4 and 5 times, with daytime gaps of 6.4-6.8 h, so at 6 h no overflow-day could pass and
# nothing was scored (0 of 80,753 candidates on 1 Oct). Over 17-30 Sep the longest gap was
# under 6 h on 10 days of 14 and under 8 h on all 14. At 8 h the rule still guards against a
# second event starting and ending unseen inside one stretch; the next-day rule catches a single
# late one. STRICT_GAP_H keeps 6 h alongside, so the effect of the wider gap stays visible.
MAX_GAP_H = 8.0
STRICT_GAP_H = 6.0        # the stricter rule reported alongside, for sensitivity
COVERAGE_FILE = "live_coverage.parquet"
SLOTS_PER_DAY = 48
RAIN_BANDS = [0.0, 1.0, 5.0, 10.0, np.inf]   # target-day rain at the overflow's cell, mm
RAIN_BAND_LABELS = ["under 1 mm", "1-5 mm", "5-10 mm", "10 mm or more"]
# What counts as a warning, from what the site itself warns at. The site's warning is "High risk":
# a saved spot that reaches it sends an alert (push/src/index.js, HIGH = 2), and its headline turns
# high. For the spill forecast that is an exposure index of 0.40 (transport.risk_label; SPILL_CUTS
# in site/levels.js). The scores here are per overflow, and a spot's exposure index is
# 1 - prod(1 - p_i * reach_i) over its overflows (transport.combine_daily), so 0.40 is the spill chance
# at which a spot right beside one overflow (reach 100%) would read High risk. A spot further down
# reads high only at a higher chance, or from several overflows at once, so this counts the warnings
# the forecast gave at the overflows themselves. Moderate (0.15) was not chosen: no alert is sent there.
SPILL_WARN_AT = 0.40
# The one company whose overflows the first spill model learned from (scripts/train.py, COMPANY): the pages set
# the warnings there apart from the rest. With DIPCAST_LIVE_STATUS on, a second model, fitted on all nine English
# companies (model/live_status.py), is used too, and warning_table.live_status says so to the pages' words.
TRAINED_ON = "United Utilities"
# The E. coli estimate's High risk line: a 25% chance a sample is over 900 per 100 ml (ECOLI_CUTS in
# site/levels.js), on rivers only, where the site shows the estimate and lets it set the level.
ECOLI_WARN_AT = 0.25
# Below these the E. coli warning counts are shown but called too few to judge: the same rule as the
# Accuracy page's comparison with the Environment Agency (100 samples, 10 of them over 900).
ECOLI_MIN_SAMPLES = 100
ECOLI_MIN_EXCEEDANCES = 10


@dataclass(frozen=True)
class LiveStore:
    """Another set of files for verify_live to score, beside England's: Scottish Water's shadow scores
    (scottish_shadow). `db` holds a forecast_overflows table; `history`,
    `coverage` and `overflows` have the columns of live_history.parquet, live_coverage.parquet and
    overflows.parquet that verify_live reads; the scores go to `out_json` and `out_csv`. A store has
    no poll log unless given one and no E. coli scores. verify_live(store=None) is England's."""
    db: Path
    history: Path
    coverage: Path
    overflows: Path
    out_json: Path
    out_csv: Path
    poll_log: Path | None = None


def _conn(path: Path | None = None) -> duckdb.DuckDBPyConnection:
    if path is None:
        config.STATE.mkdir(parents=True, exist_ok=True)
        path = config.DUCKDB_PATH
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute("""
        CREATE TABLE IF NOT EXISTS forecast_overflows (
            issued_at TIMESTAMPTZ, issue_day DATE, lat DOUBLE, lon DOUBLE,
            site_id VARCHAR, has_live BOOLEAN, target_day DATE, lead INTEGER,
            p_raw DOUBLE, p_cal DOUBLE, weight DOUBLE)""")
    con.execute("""
        CREATE TABLE IF NOT EXISTS forecast_points (
            issued_at TIMESTAMPTZ, lat DOUBLE, lon DOUBLE, mode VARCHAR, watercourse VARCHAR,
            now_risk DOUBLE, target_day DATE, lead INTEGER, risk DOUBLE)""")
    # The E. coli exceedance forecast and the rain it used (NULL before 15 Sep 2026).
    con.execute("ALTER TABLE forecast_points ADD COLUMN IF NOT EXISTS p_ecoli DOUBLE")
    con.execute("ALTER TABLE forecast_points ADD COLUMN IF NOT EXISTS rain_48h DOUBLE")
    # The same model's figure without soil moisture, the one the winter word is made from, at every lead (NULL before
    # this column; docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md: what this winter's river bathing-water samples check).
    con.execute("ALTER TABLE forecast_points ADD COLUMN IF NOT EXISTS p_ecoli_plain DOUBLE")
    # Whether the overflow's cell had rainfall data for the day (TRUE before 16 Sep 2026).
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS rain_available BOOLEAN DEFAULT TRUE")
    # Which models and code produced the forecast (NULL before 17 Sep 2026).
    con.execute("ALTER TABLE forecast_points ADD COLUMN IF NOT EXISTS version VARCHAR")
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS version VARCHAR")
    # The target day's rain (mm) at the overflow's cell that the forecast used (NULL before 28 Sep 2026).
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS rain_mm DOUBLE")
    # The overflow's travel time to the point, in hours (NULL before 12 Oct 2026), so the 2027 spot-level score
    # can shift each overflow's observed spill days as the forecast shifted its chances
    # (docs/PREREGISTRATION-2027.md, amendment 1; transport.shift_by_travel).
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS travel_h DOUBLE")
    # The ensemble rain's members (docs/ENSEMBLE-RAIN-TEST-2026-11.md; NULL before 18 Oct 2026), one value
    # a member: each overflow's calibrated spill chance and the day's rain at its cell, and the spot's
    # risk; when the members were fetched. NULL where the build had no members. 4-byte floats, to keep the
    # log small: the test's sanity check allows for it.
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS p_cal_members FLOAT[]")
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS rain_members FLOAT[]")
    con.execute("ALTER TABLE forecast_points ADD COLUMN IF NOT EXISTS risk_members FLOAT[]")
    con.execute("ALTER TABLE forecast_points ADD COLUMN IF NOT EXISTS ens_issued_at TIMESTAMPTZ")
    # The single forecast's calibrated chance, beside the headline p_cal, from the D4 switch on (PR for
    # docs/ENSEMBLE-RAIN-TEST-2026-11.md, "The read that decides"): at config.ENSEMBLE_HEADLINE_LEADS p_cal is the
    # members' mean where all three members have a value, and p_cal_single keeps what p_cal would have been, so the
    # monitoring read can compare the two. Equal to p_cal at other leads and where the row was not switched; NULL
    # where the single forecast had no rain, and in every row logged before the switch (p_cal is the single forecast).
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS p_cal_single DOUBLE")
    # The live-status shadow (docs/LIVE-STATUS-SHADOW-TEST-2026-10.md, model.live_status; NULL before 20 Oct
    # 2026). p_status is the forecast the shadow would publish: the candidate for the lead where the overflow's
    # own status was known, else the production p_cal (the fallback). status_known says which. The three
    # inputs are NULL where the status was not known. NULL throughout where the shadow was off. Never
    # published: no page, alert or published score reads these columns.
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS p_status DOUBLE")
    con.execute("ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS status_known BOOLEAN")
    for c in ("spilling_at_issue", "spill_hours_24h", "spill_days_7d"):
        con.execute(f"ALTER TABLE forecast_overflows ADD COLUMN IF NOT EXISTS {c} FLOAT")
    # The run log (log_build), from 4 Oct 2026. `failed` holds why a build did not publish, else NULL.
    con.execute("""
        CREATE TABLE IF NOT EXISTS build_runs (
            built_at TIMESTAMPTZ, event VARCHAR, run_id VARCHAR, spots INTEGER, forecast_ok INTEGER,
            forecast_failed INTEGER, no_forecast_possible INTEGER, today_rain_unavailable INTEGER,
            feeds INTEGER, feeds_down VARCHAR, failed VARCHAR, version VARCHAR)""")
    return con


POINT_COLUMNS = ("issued_at", "lat", "lon", "mode", "watercourse", "now_risk", "target_day", "lead", "risk", "p_ecoli",
                 "rain_48h", "version", "risk_members", "ens_issued_at", "p_ecoli_plain")
OVERFLOW_COLUMNS = ("issued_at", "issue_day", "lat", "lon", "site_id", "has_live", "target_day", "lead", "p_raw", "p_cal",
                    "weight", "rain_available", "version", "rain_mm", "travel_h", "p_cal_members", "rain_members",
                    "p_status", "status_known", "spilling_at_issue", "spill_hours_24h", "spill_days_7d", "p_cal_single")

# The Arrow type append_rows gives a value for each DuckDB column type: the type executemany bound the same Python
# value as, so DuckDB stores it exactly as before (a FLOAT column still gets a double and casts it itself).
_ARROW = {"TIMESTAMP WITH TIME ZONE": pa.timestamp("us", tz="UTC"), "DATE": pa.date32(), "DOUBLE": pa.float64(),
          "FLOAT": pa.float64(), "FLOAT[]": pa.list_(pa.float64()), "VARCHAR": pa.string(), "BOOLEAN": pa.bool_(),
          "INTEGER": pa.int64()}


def append_rows(con: duckdb.DuckDBPyConnection, table: str, columns: tuple[str, ...], rows: list[tuple]) -> None:
    """Insert `rows`, tuples in `columns` order, into `table` in one statement from an Arrow table. executemany
    took about half a millisecond a row, some 8 seconds a build. Columns are named, so a column added later never
    shifts the others."""
    if not rows:
        return
    types = {r[0]: r[1] for r in con.execute(f"DESCRIBE {table}").fetchall()}
    arrays = []
    for name, values in zip(columns, zip(*rows)):
        kind = _ARROW[types[name]]
        if pa.types.is_timestamp(kind):
            # To the microsecond by truncating, as executemany did; Arrow's own conversion would round.
            values = [None if v is None else pd.Timestamp(v).tz_convert("UTC").to_pydatetime(warn=False) for v in values]
        arrays.append(pa.array(values, type=kind))
    con.register("_append_rows", pa.Table.from_arrays(arrays, names=list(columns)))
    try:
        con.execute(f"INSERT INTO {table} ({', '.join(columns)}) SELECT {', '.join(columns)} FROM _append_rows")
    finally:
        con.unregister("_append_rows")


def log_forecast(issued_at: pd.Timestamp, lat: float, lon: float, mode: str, watercourse: str | None,
                 now_risk: float, days: pd.DatetimeIndex, risk: np.ndarray,
                 ov: pd.DataFrame, p_raw: np.ndarray, p_cal: np.ndarray,
                 p_ecoli: np.ndarray | None = None, rain_48h: np.ndarray | None = None,
                 p_ecoli_plain: np.ndarray | None = None, available: np.ndarray | None = None, version: str | None = None,
                 rain_mm: np.ndarray | None = None, members: dict | None = None, shadow: dict | None = None,
                 p_cal_single: np.ndarray | None = None) -> None:
    """Append one forecast. `days` may start before today (history for travel time);
    only leads >= 0 are logged. `p_ecoli`, `p_ecoli_plain` (the figure without soil moisture) and `rain_48h` are
    aligned with `days` (NaN where unavailable); `available` is the (n_overflows, n_days) rain-data mask and
    `rain_mm` the day's rain at each overflow's cell, same shape. `members` is
    forecast.ensemble_members' result: its "p" and "rain" are (members, n_overflows, n_days),
    its "risk" (members, n_days), NaN logged as NULL inside the list. `shadow` is
    live_status.shadow_forecast's result: "p" (n_overflows, n_days), "known" (n_overflows,) and "inputs"
    (n_overflows, 3); NaN logged as NULL, and every shadow column NULL without it. `p_cal` is the headline the
    page publishes; `p_cal_single` the single forecast's calibrated chance, same shape, NaN logged as NULL, and the
    column NULL without it."""
    issue_day = issued_at.tz_convert(LOCAL_TZ).date()
    pts, rows = [], []

    def _f(arr, j):
        if arr is None or j >= len(arr) or np.isnan(arr[j]):
            return None
        return float(arr[j])

    def _m(arr) -> list | None:   # one value per member, None for NaN; the list None without members
        return None if arr is None else [None if np.isnan(v) else round(float(v), 5) for v in arr]

    ens_at = None if members is None or pd.isna(members.get("issued_at")) else members["issued_at"]

    travel = ([None if pd.isna(t) else float(t) for t in ov["travel_h"]] if len(ov) and "travel_h" in ov
              else [None] * len(ov))

    def _s(i, j) -> tuple:   # p_status, status_known and the three inputs, for overflow i on day j
        if shadow is None:
            return (None,) * 5
        ins = shadow["inputs"][i]
        return (_f(shadow["p"][i], j), bool(shadow["known"][i]), *(None if np.isnan(v) else float(v) for v in ins))
    for j, d in enumerate(days):
        lead = (d.date() - issue_day).days
        if lead < 0:
            continue
        pts.append((issued_at, lat, lon, mode, watercourse, float(now_risk), d.date(), lead,
                    None if np.isnan(risk[j]) else float(risk[j]), _f(p_ecoli, j), _f(rain_48h, j), version,
                    _m(None if members is None else members["risk"][:, j]), ens_at, _f(p_ecoli_plain, j)))
        if len(ov):
            for i, sid in enumerate(ov["site_id"].to_numpy()):
                ok = True if available is None else bool(available[i, j])
                rain = None if rain_mm is None or np.isnan(rain_mm[i, j]) else float(rain_mm[i, j])
                rows.append((issued_at, issue_day, lat, lon, str(sid), bool(ov["has_live"].iloc[i]),
                             d.date(), lead, float(p_raw[i, j]), float(p_cal[i, j]), float(ov["weight"].iloc[i]), ok, version, rain,
                             travel[i], _m(None if members is None else members["p"][:, i, j]),
                             _m(None if members is None else members["rain"][:, i, j]), *_s(i, j),
                             None if p_cal_single is None else _f(p_cal_single[i], j)))
    with _LOCK:
        con = _conn()
        try:
            append_rows(con, "forecast_points", POINT_COLUMNS, pts)
            append_rows(con, "forecast_overflows", OVERFLOW_COLUMNS, rows)
        finally:
            con.close()


def observed_spill_days(history: pd.DataFrame) -> pd.DataFrame:
    """(site_id, day) pairs with a recorded discharge, from accumulated live polls.
    An overflow still discharging at poll time is open-ended, so its end is the poll time.
    An overflow discharging at poll time with no event start (all of South West Water's
    before 4 Oct 2026, when its camelCase event times were first read) discharged at least
    at that moment: a spill on the poll's local day."""
    h = history.copy()
    start = pd.to_datetime(h["latest_event_start"], utc=True)
    end = pd.to_datetime(h["latest_event_end"], utc=True)
    fetched = pd.to_datetime(h["fetched_at"], utc=True)
    discharging = h["status"] == 1
    start = start.where(~(discharging & start.isna()), fetched)
    end = end.where(~(discharging & end.isna()), fetched)
    end = end.fillna(start)
    ok = start.notna()
    if not ok.any():   # a fresh history with no recorded event at all
        return pd.DataFrame({"site_id": pd.Series(dtype=str), "day": pd.Series(dtype=object)})
    ev = pd.DataFrame({"site_id": h.loc[ok, "site_id"].to_numpy(),
                       "event_start": start[ok].dt.tz_convert(LOCAL_TZ).to_numpy(),
                       "event_end": end[ok].dt.tz_convert(LOCAL_TZ).to_numpy()})
    ev["event_start"] = pd.to_datetime(ev["event_start"]).dt.tz_localize(None) if ev["event_start"].dt.tz is None else ev["event_start"].dt.tz_localize(None)
    ev["event_end"] = pd.to_datetime(ev["event_end"]).dt.tz_localize(None) if ev["event_end"].dt.tz is None else ev["event_end"].dt.tz_localize(None)
    d0 = ev["event_start"].dt.floor("D")
    d1 = ev["event_end"].dt.floor("D")
    n = ((d1 - d0).dt.days.clip(lower=0, upper=60) + 1).to_numpy()
    site = np.repeat(ev["site_id"].to_numpy(), n)
    base = np.repeat(d0.to_numpy().astype("datetime64[D]"), n)
    offs = np.concatenate([np.arange(k) for k in n]) if len(n) else np.array([], dtype=int)
    out = pd.DataFrame({"site_id": site, "day": base + offs.astype("timedelta64[D]")})
    out["day"] = pd.to_datetime(out["day"]).dt.date
    return out.drop_duplicates()


def select_decision_forecasts(con: duckdb.DuckDBPyConnection, cutoff: date,
                              decision_hour: int = DECISION_HOUR) -> pd.DataFrame:
    """One row per (overflow, issue day, target day): the latest forecast issued by
    `decision_hour` local time on the issue day. Where none was issued by then the
    row carries the earliest issue of the day with `before_cutoff` False; those are
    missed deadlines, reported by the caller and excluded from the headline scores.
    Rows without rainfall data are dropped."""
    fc = con.execute(f"""
        WITH f AS (
            SELECT site_id, issue_day, target_day, lead, p_raw, p_cal, issued_at, version, rain_mm,
                   epoch_ms(issued_at) AS issued_ms,
                   (issued_at AT TIME ZONE '{LOCAL_TZ}') <= (issue_day::TIMESTAMP + INTERVAL {int(decision_hour)} HOUR) AS before_cutoff
            FROM forecast_overflows
            WHERE has_live AND target_day <= ? AND coalesce(rain_available, TRUE))
        SELECT site_id, issue_day, target_day, lead, p_raw, p_cal, issued_ms, before_cutoff, version, rain_mm FROM f
        QUALIFY row_number() OVER (PARTITION BY site_id, issue_day, target_day
            ORDER BY before_cutoff DESC, CASE WHEN before_cutoff THEN issued_at END DESC NULLS LAST, issued_at ASC) = 1
    """, [cutoff]).df()
    for c in ("target_day", "issue_day"):
        fc[c] = pd.to_datetime(fc[c]).dt.date
    fc["issued_at"] = pd.to_datetime(fc["issued_ms"], unit="ms", utc=True).dt.tz_convert(LOCAL_TZ)
    return fc.drop(columns=["issued_ms"])


def load_coverage(path: Path | None = None) -> pd.DataFrame:
    """(site_id, day, n_known, n_unknown, n_stale, slots) from the live poller; empty if none yet."""
    p = config.state_read(COVERAGE_FILE) if path is None else path
    if not p.exists():
        return pd.DataFrame(columns=["site_id", "day", "n_known", "n_unknown", "n_stale", "slots"])
    cov = pd.read_parquet(p)
    cov["day"] = pd.to_datetime(cov["day"]).dt.date
    for c in ("n_stale", "slots"):
        if c not in cov:
            cov[c] = 0
    return cov


def slot_stats(slots: np.ndarray, slots_per_day: int = SLOTS_PER_DAY) -> pd.DataFrame:
    """From a bitmask of observed half-hour slots: number of distinct slots, first and
    last observed hour, and the longest gap in hours, counting the stretch from
    midnight to the first observation and from the last to midnight. A mask of 0 is
    a whole day unobserved (gap 24 h)."""
    slots = np.asarray(slots, dtype="int64")
    step = 24.0 / slots_per_day
    bits = ((slots[:, None] >> np.arange(slots_per_day)) & 1).astype(bool)   # (n, slots)
    n = bits.sum(axis=1)
    idx = np.arange(slots_per_day)
    first = np.where(n > 0, np.where(bits, idx, slots_per_day).min(axis=1), slots_per_day)
    last = np.where(n > 0, np.where(bits, idx, -1).max(axis=1), -1)
    gap = np.full(len(slots), 24.0)
    for i in range(len(slots)):
        if n[i] == 0:
            continue
        obs = idx[bits[i]]
        inner = np.diff(obs).max() * step if len(obs) > 1 else 0.0
        gap[i] = max(first[i] * step, (slots_per_day - 1 - last[i]) * step, inner)
    return pd.DataFrame({"n_slots": n, "first_h": np.where(n > 0, first * step, np.nan),
                         "last_h": np.where(n > 0, (last + 1) * step, np.nan), "max_gap_h": gap})


def observations_from(cov: pd.DataFrame) -> str | None:
    """The first day on which any overflow carries a half-hour observation mask. The coverage
    rule needs the mask, so no earlier day can be scored. Rows written before the masks
    existed read as 0. In the live data the masks start on 28 Sep 2026, so the page must not
    imply scoring could have started earlier."""
    if cov.empty or "slots" not in cov:
        return None
    masked = cov.loc[cov["slots"].astype("int64") != 0, "day"]
    return str(masked.min()) if len(masked) else None


def coverage_checks(cov: pd.DataFrame, min_known: int = MIN_KNOWN_POLLS,
                    max_gap_h: float = MAX_GAP_H) -> pd.DataFrame:
    """Per observed (site_id, day): the stats and which of the coverage rules it
    passes (ok_gap, ok_polls, ok_next). covered_site_days keeps the rows passing all
    three; uncovered_reasons names the first rule each failing row breaks."""
    cols = ["site_id", "day", "n_known", "n_slots", "max_gap_h", "ok_gap", "ok_polls", "ok_next"]
    if cov.empty:
        return pd.DataFrame(columns=cols)
    c = cov.groupby(["site_id", "day"], as_index=False).agg(
        n_known=("n_known", "sum"), n_stale=("n_stale", "sum"),
        slots=("slots", lambda s: int(np.bitwise_or.reduce(s.to_numpy(dtype="int64")))))
    st = slot_stats(c["slots"].to_numpy())
    c = pd.concat([c, st], axis=1)
    nxt = c[["site_id", "day", "n_known"]].assign(day=pd.to_datetime(c["day"]) - pd.Timedelta(days=1))
    nxt["day"] = nxt["day"].dt.date
    nxt = nxt.rename(columns={"n_known": "n_known_next"})
    m = c.merge(nxt, on=["site_id", "day"], how="left")
    m["ok_gap"] = m["max_gap_h"] <= max_gap_h
    m["ok_polls"] = (m["n_known"] - m["n_stale"]) >= min_known
    m["ok_next"] = m["n_known_next"].fillna(0) >= 1
    return m[cols].reset_index(drop=True)


def covered_site_days(cov: pd.DataFrame, min_known: int = MIN_KNOWN_POLLS,
                      max_gap_h: float = MAX_GAP_H) -> pd.DataFrame:
    """(site_id, day) pairs whose observation supports a 'no spill' verdict: at
    least `min_known` known-status polls that day from a current feed, no
    unobserved stretch longer than `max_gap_h` (including the edges of the day),
    and one observation the day after (so an event that ended late is still visible
    in the feed's latest-event fields). Returns the stats too, for reporting."""
    m = coverage_checks(cov, min_known, max_gap_h)
    if m.empty:
        return m[["site_id", "day", "n_known", "n_slots", "max_gap_h"]]
    ok = m["ok_gap"] & m["ok_polls"] & m["ok_next"]
    return m.loc[ok, ["site_id", "day", "n_known", "n_slots", "max_gap_h"]].reset_index(drop=True)


POLL_LOG_FILE = "poll_log.parquet"
# Why an overflow-day was not scored, in the order the rules are checked; the first one
# a day breaks is the one it is counted under. They sum to n_uncovered.
UNCOVERED_REASONS = ["before_observations", "feed_not_current", "max_gap", "min_known_polls", "next_day_unobserved"]


def unstamped_feed_days(poll_log: pd.DataFrame | None) -> pd.DataFrame:
    """(company, day) pairs, local days, on which a company's feed returned rows but no
    poll carried a record stamp (feed_age_h NaN): nothing showed the feed was current.
    Polls before 4 Oct 2026 did not read South West Water's lastUpdated or its event
    times (its fields are camelCase), so they saw only what was discharging at that
    moment. The coverage file marks such polls stale from 2 Oct 2026; this applies the
    same rule to the days polled before then.

    Poll-log rows written before the log recorded feed ages (before 28 Sep 2026 16:51 UTC)
    have a NaN age for every company, which says nothing about the feed. Rows from before
    the first poll in which any company has an age are ignored, so only a company whose
    feed carried no stamp while ages were being recorded is flagged."""
    empty = pd.DataFrame({"company": pd.Series(dtype=str), "day": pd.Series(dtype=object)})
    if poll_log is None or poll_log.empty:
        return empty
    t = pd.to_datetime(poll_log["fetched_at"], utc=True)
    ages_from = t[poll_log["feed_age_h"].notna()].min()
    if pd.isna(ages_from):
        return empty
    pl = poll_log[(poll_log["n_rows"] > 0) & (t >= ages_from)].copy()
    if pl.empty:
        return empty
    pl["day"] = pd.to_datetime(pl["fetched_at"], utc=True).dt.tz_convert(LOCAL_TZ).dt.date
    stamped = pl.groupby(["company", "day"])["feed_age_h"].apply(lambda a: bool(a.notna().any())).reset_index(name="stamped")
    return stamped.loc[~stamped["stamped"], ["company", "day"]].reset_index(drop=True)


def load_poll_log(path: Path | None = None) -> pd.DataFrame | None:
    p = config.state_read(POLL_LOG_FILE) if path is None else path
    return pd.read_parquet(p) if p.exists() else None


def uncovered_reasons(keys: pd.DataFrame, checks: pd.DataFrame, not_current: pd.DataFrame,
                      observations_from: str | None) -> pd.Series:
    """For each (site_id, day) in `keys`, the first coverage rule it breaks (one of
    UNCOVERED_REASONS), or None if it can be scored. `checks` is coverage_checks();
    `not_current` the (site_id, day) pairs whose feed was not current that day."""
    k = keys[["site_id", "day"]].reset_index(drop=True)
    m = k.merge(checks, on=["site_id", "day"], how="left")
    m = m.merge(not_current[["site_id", "day"]].drop_duplicates().assign(nc=True), on=["site_id", "day"], how="left")
    first = pd.Timestamp(observations_from).date() if observations_from else None
    before = m["day"].map(lambda d: first is None or d < first).astype(bool)

    def flag(c):   # a day with no coverage row was never observed: it fails the gap rule
        return m[c].astype("boolean").fillna(False).astype(bool)
    reason = np.select([before, flag("nc"), ~flag("ok_gap"), ~flag("ok_polls"), ~flag("ok_next")], UNCOVERED_REASONS, default="")
    return pd.Series(np.where(reason == "", None, reason), index=keys.index, dtype=object)


def _brier_block(g: pd.DataFrame) -> dict:
    yy = g["y"].to_numpy()
    return {"n": len(g), "base_rate": float(yy.mean()),
            "brier_cal": float(np.mean((g["p_cal"].to_numpy() - yy) ** 2)),
            "climatology_brier": float(np.mean((g["p_clim"].to_numpy() - yy) ** 2))}


def verify_live(as_of: date | None = None, store: LiveStore | None = None) -> dict:
    """Score logged overflow-day forecasts whose target day is complete. With `store`, the forecasts,
    polls and overflows are that store's and so are the files written (LiveStore)."""
    as_of = as_of or pd.Timestamp.now(tz=LOCAL_TZ).date()
    cutoff = as_of - timedelta(days=1)
    with _LOCK:
        con = _conn(None if store is None else store.db)
        try:
            fc = select_decision_forecasts(con, cutoff)
            first_issue = con.execute("SELECT min(issue_day) FROM forecast_overflows").fetchall()[0][0]
            first_stamped = con.execute("SELECT min(issue_day) FROM forecast_overflows WHERE version IS NOT NULL").fetchall()[0][0]
            n_points = con.execute("SELECT count(*) FROM forecast_points").fetchall()[0][0]
        finally:
            con.close()
    out = {"generated_at": pd.Timestamp.now(tz=LOCAL_TZ).isoformat(), "first_forecast_day": str(first_issue) if first_issue else None,
           "n_point_forecasts": int(n_points), "n_scored": 0,
           "rules": {"decision_hour_local": DECISION_HOUR, "min_known_polls": MIN_KNOWN_POLLS, "max_gap_h": MAX_GAP_H,
                     "strict_gap_h": STRICT_GAP_H, "feed_current_h": 6.0,
                     "unstamped_feed": "a feed with no record stamp is never current: its overflows are not scored that day. South West Water's lastUpdated stamp was read only from 4 Oct 2026, so its overflows are scored from 5 Oct",
                     "frozen_record": "in a feed that stamps every record on every refresh (95% of a poll's records stamped within the day before it), a record whose own stamp is missing or over 6 h old is not current that poll, from 11 Oct 2026 (ingest.live.frozen_records)",
                     "discharging_without_event_times": "a spill on the local day of the poll that saw it",
                     "baseline": "annual spill count / 365, an approximation (spill-days per counted spill = "
                                 f"{_spill_days_per_spill():.2f} pooled over United Utilities 2023-25; not checked per overflow or company)"},
           # A scored row is one forecast: one overflow, one target day, one lead (issue day). An overflow-day
           # is scored once per lead, up to five times, so the forecasts outnumber the overflow-days about five
           # to one: warning_table.n_overflow_days counts those.
           "units": {"n_point_forecasts": "rows in the spot forecast log: one per spot, issue and target day (not overflow-days)",
                     "n_candidates": "forecasts: one monitored overflow, one past target day and one lead, with rainfall data",
                     "n_scored": "forecasts (one per overflow, target day and lead); warning_table.n_overflow_days is the overflow-days"}}
    hist_path = config.state_read("live_history.parquet") if store is None else store.history
    ov_path = None if store is None else store.overflows
    if fc.empty or not hist_path.exists():
        return _finish(out, as_of, store=store)
    hist = pd.read_parquet(hist_path)
    out["n_candidates"] = len(fc)
    # Missed deadlines: issue days with no forecast by the decision hour. Reported,
    # not scored: the headline is what was available at 08:00.
    missed = fc[~fc["before_cutoff"]]
    out["missed_deadline"] = {"n": len(missed), "issue_days": sorted(str(d) for d in missed["issue_day"].unique())[-14:],
                              "share_of_candidates": float(len(missed) / len(fc))}
    fc = fc[fc["before_cutoff"]]
    # Score only overflow-days whose observation supports a verdict either way.
    cov_all = load_coverage(None if store is None else store.coverage)
    obs_from = observations_from(cov_all)
    out["observations_from"] = obs_from
    # Feeds that stamp no record are never current (see unstamped_feed_days).
    poll_log = load_poll_log() if store is None else (load_poll_log(store.poll_log) if store.poll_log else None)
    not_current = not_current_days(hist, poll_log)
    keys = fc[["site_id", "target_day"]].rename(columns={"target_day": "day"})
    fc["reason"] = uncovered_reasons(keys, coverage_checks(cov_all), not_current, obs_from).to_numpy()
    cov = covered_site_days(cov_all).merge(not_current.assign(nc=True), on=["site_id", "day"], how="left")
    cov = cov[cov["nc"].isna()].drop(columns="nc")
    out["coverage_from"] = str(cov["day"].min()) if len(cov) else None
    if len(cov):
        out["coverage_stats"] = {"covered_site_days": len(cov), "median_known_polls": float(cov["n_known"].median()),
                                 "median_max_gap_h": float(cov["max_gap_h"].median())}
    strict = covered_site_days(cov_all, max_gap_h=STRICT_GAP_H)[["site_id", "day"]].assign(strict=True)
    uncovered = fc[fc["reason"].notna()]
    fc = fc[fc["reason"].isna()].drop(columns="reason")
    fc = fc.merge(strict, left_on=["site_id", "target_day"], right_on=["site_id", "day"], how="left").drop(columns=["day"])
    fc["strict"] = fc["strict"].astype("boolean").fillna(False).astype(bool)
    out["n_uncovered"] = int(out["n_candidates"] - out["missed_deadline"]["n"] - len(fc))
    # n_uncovered by the first rule each overflow-day breaks; the parts sum to n_uncovered.
    out["uncovered_by_reason"] = {r: int((uncovered["reason"] == r).sum()) for r in UNCOVERED_REASONS}
    out["scoring_window"] = _scoring_window(obs_from, cutoff, missed, uncovered, fc)
    if fc.empty:
        return _finish(out, as_of, store=store)
    obs = observed_spill_days(hist)
    obs["y"] = 1
    fc = fc.merge(obs, left_on=["site_id", "target_day"], right_on=["site_id", "day"], how="left")
    fc["y"] = fc["y"].fillna(0).astype(int)
    y = fc["y"].to_numpy()
    out["n_scored"] = len(fc)
    # Baseline: each overflow's long-run daily spill rate from the annual returns, as in
    # the offline tests. The in-period mean would be an in-sample, hindsight baseline
    # and over a few dry days it makes any forecast look bad.
    fc["p_clim"] = _site_climatology(fc["site_id"], ov_path)
    out["overall"] = {"raw": scores(y, fc["p_raw"].to_numpy()), "calibrated": scores(y, fc["p_cal"].to_numpy())}
    out["overall"]["climatology_brier"] = float(np.mean((fc["p_clim"].to_numpy() - y) ** 2))
    # Climatology ranks too: an overflow that spills more often in a year gets a higher rate, so its AUC
    # is not 0.5. Its mean against the spill rate says how
    # high the long-run rates sit for the period, which the skill against it depends on.
    out["overall"]["climatology_auc"] = float(roc_auc_score(y, fc["p_clim"])) if 0 < y.mean() < 1 else None
    out["overall"]["climatology_mean"] = float(fc["p_clim"].mean())
    # A flat forecast at the period's own spill rate uses hindsight, so it is not a rival
    # forecast; a real forecast that loses to it is miscalibrated for the period.
    out["overall"]["period_base_rate_brier"] = float(np.mean((y.mean() - y) ** 2))
    out["overall"]["mean_forecast"] = float(fc["p_cal"].mean())
    # The same forecasts as warnings, for the plain figures at the top of the Accuracy page.
    out["warning_table"] = spill_warning_table(fc)
    by_lead = []
    for k, g in fc.groupby("lead"):
        yy = g["y"].to_numpy()
        by_lead.append({"lead": int(k), "n": len(g), "base_rate": float(yy.mean()),
                        "brier_raw": float(np.mean((g["p_raw"].to_numpy() - yy) ** 2)),
                        "brier_cal": float(np.mean((g["p_cal"].to_numpy() - yy) ** 2)),
                        "climatology_brier": float(np.mean((g["p_clim"].to_numpy() - yy) ** 2)),
                        "same_day": bool(k == 0)})
    out["by_lead"] = by_lead
    adv = fc[fc["lead"] >= 1]
    if len(adv):
        ya = adv["y"].to_numpy()
        out["in_advance"] = {"n": len(adv), "brier_cal": float(np.mean((adv["p_cal"].to_numpy() - ya) ** 2)),
                             "climatology_brier": float(np.mean((adv["p_clim"].to_numpy() - ya) ** 2)),
                             "auc": float(roc_auc_score(ya, adv["p_cal"])) if 0 < ya.mean() < 1 else None}
    # Sensitivity to the coverage rule: the same scores on days that also pass the stricter gap rule.
    st = fc[fc["strict"]]
    out["coverage_sensitivity"] = {"default": {"max_gap_h": MAX_GAP_H, **_brier_block(fc)},
                                   "strict": {"max_gap_h": STRICT_GAP_H, **_brier_block(st)} if len(st) else None}
    # By version stamp, so forecasts from before and after a model or code change are not averaged together.
    fc["version"] = fc["version"].fillna(unstamped_label(first_stamped))
    out["by_version"] = [{"version": v, **_brier_block(g), "first_day": str(g["issue_day"].min()), "last_day": str(g["issue_day"].max())}
                         for v, g in fc.groupby("version")]
    # By water company: the spill model was trained on United Utilities only, so this is
    # the geographic-transfer check. Companies with too few scored days are pooled as "other".
    comp = _site_companies(ov_path)
    if comp is not None:
        fc["company"] = fc["site_id"].map(comp).fillna("unknown")
        by_company = []
        for c, g in fc.groupby("company"):
            yy = g["y"].to_numpy(); pc = g["p_cal"].to_numpy()
            cb = float(np.mean((g["p_clim"].to_numpy() - yy) ** 2))
            by_company.append({"company": c, "n": len(g), "sites": int(g["site_id"].nunique()), "base_rate": float(yy.mean()),
                               "n_spill_days": int(yy.sum()), "mean_forecast": float(pc.mean()),
                               "brier_cal": float(np.mean((pc - yy) ** 2)), "climatology_brier": cb,
                               "flat_brier": float(np.mean((yy.mean() - yy) ** 2)),
                               "skill": float(1 - np.mean((pc - yy) ** 2) / cb) if cb > 0 else None,
                               "auc": float(roc_auc_score(yy, pc)) if 0 < yy.mean() < 1 and len(g) >= 30 else None})
        out["by_company"] = sorted(by_company, key=lambda r: -r["n"])
        # The warnings by company: the spill model was trained on one company's overflows, and the
        # warnings that came true were mostly there (11 Oct 2026: 208 of 223 at United Utilities).
        out["warning_table"]["trained_on"] = TRAINED_ON
        from dipcast.model import live_status   # late: live_status imports this module
        if live_status.switch_doc():
            out["warning_table"]["live_status"] = True
        out["warning_table"]["by_company"] = sorted(
            ({"company": c, **warning_counts(g["y"], g["p_cal"], SPILL_WARN_AT)} for c, g in fc.groupby("company")),
            key=lambda r: (-(r["hits"] + r["misses"]), r["company"]))
    fc["week"] = pd.to_datetime(fc["target_day"]).dt.to_period("W").dt.start_time.dt.date.astype(str)
    out["by_week"] = [{"week": w, "n": len(g), "base_rate": float(g["y"].mean()),
                       "brier_cal": float(np.mean((g["p_cal"].to_numpy() - g["y"].to_numpy()) ** 2))}
                      for w, g in fc.groupby("week")]
    # By the rain the forecast assumed for the target day (logged from 28 Sep 2026). If the
    # excess sits on forecast-dry days the model's floor is too high; if on wet ones, the
    # rain forecast or the model's rain response is.
    r = fc.dropna(subset=["rain_mm"]) if "rain_mm" in fc else fc.iloc[0:0]
    out["n_rain_unlogged"] = int(len(fc) - len(r))
    if len(r):
        band = pd.cut(r["rain_mm"], RAIN_BANDS, right=False, labels=RAIN_BAND_LABELS)
        out["by_rain"] = [{"band": str(b), "n": len(g), "base_rate": float(g["y"].mean()), "mean_forecast": float(g["p_cal"].mean()),
                           "brier_cal": float(np.mean((g["p_cal"].to_numpy() - g["y"].to_numpy()) ** 2))}
                          for b, g in r.groupby(band, observed=True)]
    if len(fc) >= 200:
        out["reliability"] = reliability_table(y, fc["p_cal"].to_numpy()).round(4).to_dict("records")
    # Two simple rules on the same rows, with intervals (docs/SIMPLE-REFERENCES-LIVE-2026-11.md). England only: a store
    # has no poll log. A failure leaves the rest of the scores in place.
    if store is None and poll_log is not None:
        try:
            out["simple_refs"] = _simple_refs(fc, hist, cov_all, poll_log, cutoff)
        except Exception as e:  # noqa: BLE001 - beside the scores, never in their way
            log.warning("simple reference scoring failed: %s", e)
    return _finish(out, as_of, fc, store=store)


def _simple_refs(fc: pd.DataFrame, hist: pd.DataFrame, cov: pd.DataFrame, poll_log: pd.DataFrame, cutoff: date) -> dict:
    from dipcast import simple_references as sr
    first = sr.FIRST_DAY
    with _LOCK:
        con = _conn()
        try:
            rain = sr.rain_log_rows(con, first, cutoff, sr.epoch_ms(fc["issued_at"]))
        finally:
            con.close()
    return sr.score(fc, rain, hist, cov, poll_log)


def warning_counts(y, p, warn_at: float) -> dict:
    """A forecast read as a warning when p >= warn_at, against what happened (y, 1 or 0): hits
    (warned, and it happened), misses, false alarms and correct quiet days, then the share of
    events warned of (hit_rate), the share of warnings that came true (warnings_true) and the
    share of all forecasts that were right (share_correct). Events are rare, so share_correct
    alone flatters any forecast: always_no_correct is what saying "no" every time gets right,
    and the page never shows one without the other. warning_lift is how many times likelier
    the event was after a warning than across all forecasts (warnings_true / base_rate): whether
    a warning tells a swimmer anything. A share with nothing to divide is None."""
    yy = np.asarray(y).astype(bool)
    w = np.asarray(p, dtype=float) >= warn_at
    hits, misses = int((w & yy).sum()), int((~w & yy).sum())
    false_alarms, quiet = int((w & ~yy).sum()), int((~w & ~yy).sum())
    n = len(yy)
    share = lambda a, b: a / b if b else None
    base, true = share(hits + misses, n), share(hits, hits + false_alarms)
    return {"n": n, "hits": hits, "misses": misses, "false_alarms": false_alarms, "quiet_correct": quiet,
            "hit_rate": share(hits, hits + misses), "warnings_true": true,
            "share_correct": share(hits + quiet, n), "always_no_correct": share(false_alarms + quiet, n),
            "base_rate": base, "warning_lift": true / base if true is not None and base else None}


def spill_warning_table(fc: pd.DataFrame) -> dict:
    """The scored overflow-day forecasts (verify_live's rows: y, p_cal, lead, site_id, target_day)
    as warnings at SPILL_WARN_AT. Each overflow-day is scored once per lead, so the counts are of
    forecasts; the distinct overflow-days and spill days are given too, and the counts by lead."""
    days = fc[["site_id", "target_day"]].drop_duplicates()
    spills = fc.loc[fc["y"] == 1, ["site_id", "target_day"]].drop_duplicates()
    return {"warn_at": SPILL_WARN_AT, "level": "high", "unit": "overflow-day forecast",
            **warning_counts(fc["y"], fc["p_cal"], SPILL_WARN_AT),
            "n_overflow_days": len(days), "n_spill_overflow_days": len(spills),
            "n_days": int(fc["target_day"].nunique()),
            "first_day": str(fc["target_day"].min()), "last_day": str(fc["target_day"].max()),
            "by_lead": [{"lead": int(k), **warning_counts(g["y"], g["p_cal"], SPILL_WARN_AT)} for k, g in fc.groupby("lead")]}


def ecoli_warning_table(m: pd.DataFrame) -> dict:
    """The scored E. coli pairs (verify_ecoli's rows: one per sample and lead) as warnings at
    ECOLI_WARN_AT, one row per sample: the latest estimate issued before the sample was taken,
    whatever its lead, as a swimmer would have seen it. Rivers only: on lakes the site neither
    shows the estimate nor lets it set the level, so a lake sample tested no warning."""
    latest = m.sort_values("issued_at").groupby(["bw_id", "sample_time"], as_index=False).last()
    rivers = latest[latest["kind"] == "river"]
    t = {"warn_at": ECOLI_WARN_AT, "level": "high", "unit": "sample", "kind": "river",
         **warning_counts(rivers["y"], rivers["p_ecoli"], ECOLI_WARN_AT),
         "n_sites": int(rivers["bw_id"].nunique()), "n_lake_samples_left_out": int((latest["kind"] == "lake").sum()),
         "leads": {str(k): int(v) for k, v in rivers["lead"].value_counts().sort_index().items()},
         "first_day": str(rivers["day"].min()) if len(rivers) else None,
         "last_day": str(rivers["day"].max()) if len(rivers) else None}
    t["too_few_to_judge"] = bool(t["n"] < ECOLI_MIN_SAMPLES or t["hits"] + t["misses"] < ECOLI_MIN_EXCEEDANCES)
    return t


def unstamped_label(first_stamped) -> str:
    """The version label for forecasts logged without a stamp, from the first stamped issue
    day in the log. In the live log, stamps begin on 28 Sep 2026."""
    return f"unstamped (stamps begin {first_stamped})" if first_stamped else "unstamped"


def _scoring_window(obs_from: str | None, cutoff: date, missed: pd.DataFrame, uncovered: pd.DataFrame,
                    scored: pd.DataFrame) -> dict:
    """The overflow-days that could be scored: target days from the first day with observation
    masks to yesterday. Days before it cannot be scored under the coverage rule, so they are
    counted apart (n_before_window) and left out of n_candidates here, which is
    n_missed_deadline + n_uncovered + n_scored."""
    first = pd.Timestamp(obs_from).date() if obs_from else None
    m_in = int(sum(first is not None and d >= first for d in missed["target_day"]))
    u_in = uncovered[uncovered["reason"] != "before_observations"]
    n_before = int(len(missed) - m_in + (uncovered["reason"] == "before_observations").sum())
    # Target days from the first scored one to yesterday on which nothing could be scored, each with the
    # rule most of its forecasts broke: 8 and 9 Oct 2026 had four runs each, under the six polls a day
    # the rule needs, so a span of days is not a count of them.
    not_scored = []
    if len(scored):
        have = set(scored["target_day"])
        for d in pd.date_range(scored["target_day"].min(), cutoff, freq="D").date:
            if d in have:
                continue
            why = u_in.loc[u_in["target_day"] == d, "reason"]
            n_missed = int((missed["target_day"] == d).sum())
            not_scored.append({"day": str(d), "n_candidates": int(len(why)) + n_missed,
                               "reason": str(why.value_counts().idxmax()) if len(why) else "missed_deadline" if n_missed else "no_forecast"})
    return {"unit": "forecast", "from_day": obs_from, "to_day": str(cutoff),
            "n_candidates": m_in + len(u_in) + len(scored), "n_missed_deadline": m_in, "n_uncovered": len(u_in),
            "uncovered_by_reason": {r: int((u_in["reason"] == r).sum()) for r in UNCOVERED_REASONS[1:]},
            "n_scored": len(scored), "n_before_window": n_before,
            "first_scored_day": str(scored["target_day"].min()) if len(scored) else None,
            "last_scored_day": str(scored["target_day"].max()) if len(scored) else None,
            "n_scored_days": int(scored["target_day"].nunique()) if len(scored) else 0,
            "days_not_scored": not_scored}


def _finish(out: dict, as_of: date, scored: pd.DataFrame | None = None, store: LiveStore | None = None) -> dict:
    """Attach the E. coli scores (independent of the spill scores) and write the file, after the
    scored rows (SCORED_CSV), so the two always come from the same run: a failed CSV write leaves
    the previous pair in place. A LiveStore has no E. coli scores and its own two files."""
    if store is None:
        try:
            out["ecoli_live"] = verify_ecoli(as_of)
        except Exception as e:  # noqa: BLE001 - an optional layer must not block the spill scores
            log.warning("E. coli live scoring failed: %s", e)
        try:
            out["spots_live"] = verify_spots(as_of)
        except Exception as e:  # noqa: BLE001 - the spot level is scored beside the spill scores, never in their way
            log.warning("spot-level scoring failed: %s", e)
    rows = scored_rows(scored, None if store is None else store.overflows)
    if store is None:
        rows.to_csv(config.state_write(SCORED_CSV), index=False, float_format="%.4f")
        out["scored_csv"] = {"file": SCORED_CSV, "rows": len(rows), "columns": SCORED_COLUMNS}
        _write(out)
    else:
        store.out_csv.parent.mkdir(parents=True, exist_ok=True)
        rows.to_csv(store.out_csv, index=False, float_format="%.4f")
        out["scored_csv"] = {"file": store.out_csv.name, "rows": len(rows), "columns": SCORED_COLUMNS}
        store.out_json.write_text(json.dumps(out, indent=1, default=str))
    return out


# One row per scored forecast (overflow, day and lead), so anyone can recompute the live scores. The build publishes it
# as data/verification_live.csv with the credits in a header comment (build_site.publish_scored_csv).
SCORED_CSV = "verification_live.csv"
SCORED_COLUMNS = ["overflow_id", "company", "day", "lead", "issued_at", "forecast_raw", "forecast_calibrated",
                  "climatology", "observed"]


def scored_rows(fc: pd.DataFrame | None, overflows_path: Path | None = None) -> pd.DataFrame:
    """The scored overflow-days as published: overflow id, its company, the target day, the lead,
    when the scored forecast was issued, the spill probability before and after lead calibration,
    the climatology baseline and what happened (1 a spill, 0 none). Sorted, so a rerun on the same
    log writes the same file. Empty (header only) when nothing was scored."""
    if fc is None or fc.empty:
        return pd.DataFrame(columns=SCORED_COLUMNS)
    comp = _site_companies(overflows_path)
    out = pd.DataFrame({
        "overflow_id": fc["site_id"].astype(str).to_numpy(),
        "company": fc["site_id"].map(comp).to_numpy() if comp is not None else None,
        "day": pd.to_datetime(fc["target_day"]).dt.strftime("%Y-%m-%d").to_numpy(),
        "lead": fc["lead"].astype(int).to_numpy(),
        "issued_at": pd.to_datetime(fc["issued_at"]).dt.strftime("%Y-%m-%dT%H:%M%:z").to_numpy(),
        "forecast_raw": fc["p_raw"].astype(float).to_numpy(),
        "forecast_calibrated": fc["p_cal"].astype(float).to_numpy(),
        "climatology": fc["p_clim"].astype(float).to_numpy(),
        "observed": fc["y"].astype(int).to_numpy()})
    return out.sort_values(["day", "overflow_id", "lead"], kind="stable").reset_index(drop=True)


# --- The spot level: the exposure index a swimmer sees, against the spills that happened -------
#
# docs/PREREGISTRATION-2027.md, amendment 1, score S1. The forecast is the spot's logged risk (forecast_points),
# the latest issued by DECISION_HOUR on the issue day. The observation is the same index with what happened in
# place of what was forecast: o = 1 - prod(1 - w_i * e_i), with each overflow's weight from that logged forecast
# and its observed spill days (1 or 0, under verify_live's rules) moved later by its logged travel time, as
# transport.shift_by_travel moves a chance. So both sides share the forecast's transport.

SPOTS_CSV = "verification_spots_live.csv"
# docs/PREREGISTRATION-2027.md, amendment 1 (file D), with amendment 2's climatology column after observed.
SPOT_COLUMNS = ["spot_id", "day", "lead", "issued_at", "forecast", "observed", "climatology", "covered", "reason", "version"]
SPOT_LEADS = (0, 1, 2, 3, 4)
# A spot-day is observed only when the overflows carrying at least this share of its summed weight each have an
# observation on every source day that reaches it.
SPOT_OBSERVED_SHARE = 0.95
# A level is the one the site shows for a value (transport.risk_label, from the 0-100 score on the page), so the score
# is of the level an alert fires on. The event: the spills that happened would have put the spot at High risk or
# above. A warning: the forecast was there (amendment 2, item 3).
SPOT_BANDS = ("low", "moderate", "high", "very high")
SPOT_HIGH = SPOT_BANDS.index("high")
# Published values carry this many decimal places, and every figure is computed from them as written, so the site
# and the 2027 evaluation read the same numbers (amendment 2, item 11).
SPOT_DECIMALS = 6
# Why a spot-day has no observation, in the order checked: no forecast that issue day; none by the decision hour;
# a forecast from before travel times were logged (12 Oct 2026); none of its overflows carries weight; overflows
# with no live feed over 5% of its weight (never observable); else the coverage rule that leaves out the most
# weight (UNCOVERED_REASONS, as verify_live names them).
SPOT_REASONS = ["no_forecast", "missed_deadline", "no_travel_time", "no_overflows", "no_live_feed", *UNCOVERED_REASONS]
SPOT_FILES = ("spots.csv", "spots-osm.csv")
# The spill model's month factors (United Utilities 2023-25), for the S1 reference: the climatology index.
EVAL_CLIMATOLOGY = Path("data") / "eval2027" / "climatology.json"


def spot_list() -> pd.DataFrame:
    """id, name, lat, lon and kind of every spot in spots.csv and spots-osm.csv, as build_site.load_spots reads
    them: the first row with an id wins."""
    frames = [pd.read_csv(config.ROOT / f, usecols=["id", "name", "lat", "lon", "kind"])
              for f in SPOT_FILES if (config.ROOT / f).exists()]
    if not frames:
        return pd.DataFrame(columns=["id", "name", "lat", "lon", "kind"])
    return pd.concat(frames, ignore_index=True).drop_duplicates("id").reset_index(drop=True)


def spot_levels(values) -> np.ndarray:
    """The level index (0 low to 3 very high) the site gives each value, by transport.risk_label; -1 for a missing one."""
    from dipcast.model.transport import risk_label
    return np.array([-1 if pd.isna(v) else SPOT_BANDS.index(risk_label(float(v))) for v in values], dtype=int)


def as_published(values: pd.Series) -> pd.Series:
    """Each value as the CSV gives it back: the nearest double to its SPOT_DECIMALS-place text, which is what Python's
    float() and pandas' float_precision="round_trip" read."""
    return values.map(lambda v: float(f"{v:.{SPOT_DECIMALS}f}") if pd.notna(v) else np.nan).astype(float)


def not_current_days(hist: pd.DataFrame, poll_log: pd.DataFrame | None) -> pd.DataFrame:
    """(site_id, day) pairs whose company's feed stamped no record that day (unstamped_feed_days), for the
    overflows in the live history."""
    site_company = hist.drop_duplicates("site_id", keep="last").set_index("site_id")["company"]
    sites = pd.DataFrame({"site_id": site_company.index.astype(str), "company": site_company.to_numpy()})
    return sites.merge(unstamped_feed_days(poll_log), on="company")[["site_id", "day"]]


def source_days(travel_h: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For each travel time, the days back to its two source days and the share each carries, exactly as
    transport.shift_by_travel splits a day: k = floor(t / 24) days back with share 1 - a, and k + 1 with share a.
    A whole number of days has a = 0, so its second source day carries nothing and is not a source day."""
    shift = np.asarray(travel_h, dtype=float) / 24.0
    k = np.floor(shift).astype(int)
    return k, shift - k


def spot_exposure(cells: pd.DataFrame, links: pd.DataFrame, status: pd.DataFrame) -> pd.DataFrame:
    """The observed exposure of each spot-day.

    cells: one row per spot-day forecast, with `cell` (any key) and `day` (the target day, a date).
    links: the overflows in each cell's logged forecast: cell, site_id, weight, travel_h, has_live.
    status: (site_id, day, e, reason) for overflow-days: e is 1 for a spill and 0 for none; reason is None where
    the day has an observation and else why not (UNCOVERED_REASONS). An overflow-day missing from it is
    unobserved, under the gap rule, as verify_live counts a day with no coverage row.

    Returns one row per cell: weight (the summed weight), covered (the share of it whose overflows have an
    observation on every source day), no_live (the share of it on overflows without a live feed), observed (o, or
    NaN when the cell is not observed) and reason (None when observed). An overflow without a live feed is never observed. Unobserved overflows are left out of o, as if
    they had not spilled: o is computed only when they carry under 5% of the weight."""
    out = cells[["cell"]].copy()
    if links.empty:
        return out.assign(weight=0.0, covered=np.nan, no_live=np.nan, observed=np.nan, reason="no_overflows")
    lk = links.merge(cells[["cell", "day"]], on="cell")
    lk["weight"] = lk["weight"].astype(float)
    no_travel = lk.groupby("cell")["travel_h"].apply(lambda t: bool(t.isna().any()))
    lk = lk[lk["travel_h"].notna()].reset_index(drop=True)
    k, a = source_days(lk["travel_h"].to_numpy(dtype=float))
    lk["link"] = np.arange(len(lk))
    day = pd.to_datetime(lk["day"])
    first = lk.assign(src=(day - pd.to_timedelta(k, unit="D")).dt.date, share=1 - a)
    second = lk.assign(src=(day - pd.to_timedelta(k + 1, unit="D")).dt.date, share=a)[a > 0]
    src = pd.concat([first, second], ignore_index=True)
    st = status.rename(columns={"day": "src"})[["site_id", "src", "e", "reason"]]
    src = src.merge(st, on=["site_id", "src"], how="left", indicator=True)
    # An overflow-day with no status row was never observed: the gap rule, as uncovered_reasons counts it.
    src["reason"] = src["reason"].where(src["_merge"] == "both", "max_gap")
    src["reason"] = src["reason"].where(src["has_live"].astype(bool), "no_live_feed")
    rank = {r: i for i, r in enumerate(SPOT_REASONS)}
    seen_rank = len(SPOT_REASONS)   # an observed source day: above every reason, so min() finds the first rule broken
    src["rank"] = src["reason"].map(rank).fillna(seen_rank).astype(int)
    src["x"] = src["share"] * src["e"].fillna(0).astype(float)
    per = src.groupby("link").agg(rank=("rank", "min"), x=("x", "sum"))
    lk["ok"] = per["rank"].reindex(lk["link"]).to_numpy() == seen_rank
    lk["why"] = [SPOT_REASONS[r] if r < seen_rank else None for r in per["rank"].reindex(lk["link"]).to_numpy()]
    lk["x"] = np.clip(per["x"].reindex(lk["link"]).to_numpy(), 0, 1)
    lk["log_keep"] = np.where(lk["ok"], np.log1p(-np.minimum(lk["weight"] * lk["x"], 1 - 1e-15)), 0.0)
    total = links.assign(weight=links["weight"].astype(float)).groupby("cell")["weight"].sum()
    no_live = links.assign(w=links["weight"].astype(float) * ~links["has_live"].astype(bool)).groupby("cell")["w"].sum()
    seen = lk[lk["ok"]].groupby("cell")["weight"].sum()
    keep = lk.groupby("cell")["log_keep"].sum()
    missing = lk[~lk["ok"]].groupby(["cell", "why"])["weight"].sum().reset_index()
    # The reason that leaves out the most weight; on a tie, the earlier in SPOT_REASONS.
    missing["rank"] = missing["why"].map(rank)
    top = missing.sort_values(["cell", "weight", "rank"], ascending=[True, False, True]).drop_duplicates("cell").set_index("cell")["why"]
    out["weight"] = out["cell"].map(total).fillna(0.0).to_numpy()
    w = out["weight"].to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        out["covered"] = np.where(w > 0, out["cell"].map(seen).fillna(0.0).to_numpy() / w, np.nan)
        share_no_live = np.where(w > 0, out["cell"].map(no_live).fillna(0.0).to_numpy() / w, np.nan)
    o = 1 - np.exp(out["cell"].map(keep).fillna(0.0).to_numpy())
    travel_missing = out["cell"].map(no_travel).fillna(False).astype(bool).to_numpy()
    # Float sums of the same weights can land a hair under the share: a cell observed at exactly 95% stays observed.
    observed = (w > 0) & ~travel_missing & (out["covered"].to_numpy() + 1e-12 >= SPOT_OBSERVED_SHARE)
    reason = np.select([w <= 0, travel_missing, share_no_live > 1 - SPOT_OBSERVED_SHARE + 1e-12, ~observed],
                       ["no_overflows", "no_travel_time", "no_live_feed", out["cell"].map(top).fillna("max_gap").to_numpy()],
                       default="")
    out["covered"] = np.where(travel_missing, np.nan, out["covered"])
    out["no_live"] = share_no_live
    out["observed"] = np.where(observed, o, np.nan)
    out["reason"] = np.where(reason == "", None, reason)
    return out


def _overflow_day_status(site_ids: pd.Series, first: date, last: date, hist: pd.DataFrame, cov_all: pd.DataFrame,
                         poll_log: pd.DataFrame | None) -> pd.DataFrame:
    """(site_id, day, e, reason) for every overflow in `site_ids` on every day first..last, under verify_live's
    rules: reason is None where the day can be scored (uncovered_reasons), and e is 1 where a poll saw a spill
    touch the day (observed_spill_days), else 0."""
    days = pd.date_range(first, last, freq="D").date
    ids = pd.Series(sorted(set(site_ids.astype(str))), dtype=object)
    keys = pd.DataFrame({"site_id": np.repeat(ids.to_numpy(), len(days)), "day": np.tile(days, len(ids))})
    if keys.empty:
        return keys.assign(e=pd.Series(dtype=int), reason=pd.Series(dtype=object))
    keys["reason"] = uncovered_reasons(keys, coverage_checks(cov_all), not_current_days(hist, poll_log),
                                       observations_from(cov_all)).to_numpy()
    spills = observed_spill_days(hist).assign(e=1)
    spills["site_id"] = spills["site_id"].astype(str)
    keys = keys.merge(spills, on=["site_id", "day"], how="left")
    keys["e"] = keys["e"].fillna(0).astype(int)
    return keys


def _month_factors() -> dict[int, float] | None:
    p = config.ROOT / EVAL_CLIMATOLOGY
    try:
        return {int(k): float(v) for k, v in json.loads(p.read_text())["spill_month"]["factor"].items()}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def climatology_index(cells: pd.DataFrame, links: pd.DataFrame, overflows_path: Path | None = None) -> pd.Series:
    """S1's reference, by cell: the same combination with each overflow's season/site climatology,
    clip(c x f, 0.001, 0.95), in place of its chance (the 2027 protocol's primary reference, section 7; c is
    _site_climatology, f the month factor of the source day). Every overflow in the forecast counts, as in the
    forecast itself. NaN without the month factors or a travel time."""
    f = _month_factors()
    if f is None or links.empty:
        return pd.Series(np.nan, index=cells["cell"])
    lk = links.merge(cells[["cell", "day"]], on="cell")
    lk["c"] = _site_climatology(lk["site_id"].astype(str), overflows_path)
    ok = lk["travel_h"].notna().to_numpy()
    k, a = source_days(lk["travel_h"].fillna(0).to_numpy(dtype=float))
    day = pd.to_datetime(lk["day"])

    def ref(back):
        m = (day - pd.to_timedelta(back, unit="D")).dt.month.map(f).to_numpy(dtype=float)
        return np.clip(lk["c"].to_numpy() * m, 0.001, 0.95)
    x = np.clip((1 - a) * ref(k) + a * ref(k + 1), 0, 1)
    lk["log_keep"] = np.log1p(-np.minimum(lk["weight"].astype(float).to_numpy() * x, 1 - 1e-15))
    lk["bad"] = ~ok
    g = lk.groupby("cell").agg(log_keep=("log_keep", "sum"), bad=("bad", "any"))
    r = (1 - np.exp(g["log_keep"])).where(~g["bad"])
    return r.reindex(cells["cell"])


def _decision_points(con: duckdb.DuckDBPyConnection, first: date, last: date) -> pd.DataFrame:
    """Every logged spot forecast for target days first..last at leads 0-4, with its issue day and whether it was
    issued by DECISION_HOUR local time on that day."""
    pts = con.execute(f"""
        SELECT epoch_ms(issued_at) AS issued_ms, lat, lon, target_day, lead, risk, version,
               (issued_at AT TIME ZONE '{LOCAL_TZ}') <= (CAST(issued_at AT TIME ZONE '{LOCAL_TZ}' AS DATE)::TIMESTAMP
                                                        + INTERVAL {int(DECISION_HOUR)} HOUR) AS before_cutoff
        FROM forecast_points WHERE target_day BETWEEN ? AND ? AND lead BETWEEN ? AND ?
    """, [first, last, min(SPOT_LEADS), max(SPOT_LEADS)]).df()
    pts["target_day"] = pd.to_datetime(pts["target_day"]).dt.date
    return pts


def verify_spots(as_of: date | None = None, spots: pd.DataFrame | None = None, overflows_path: Path | None = None) -> dict:
    """Score each spot's logged exposure index against the observed one (amendment 1, S1), and write SPOTS_CSV:
    one row per spot with an overflow upstream, target day and lead 0-4, from the first day with travel times
    logged to yesterday. `spots` has id, lat, lon and kind (spot_list() by default); a logged forecast belongs to a
    spot when its coordinates round to the spot's at 4 decimal places. Returns the summary the Accuracy page reads."""
    as_of = as_of or pd.Timestamp.now(tz=LOCAL_TZ).date()
    cutoff = as_of - timedelta(days=1)
    spots = spot_list() if spots is None else spots
    empty = {"n_cells": 0, "n_scored": 0, "event": "observed level High risk or above (transport.risk_label)",
             "observed_share": SPOT_OBSERVED_SHARE, "decimals": SPOT_DECIMALS,
             "unit": "spot-day forecast: one spot, one target day, one lead"}

    def write(rows: pd.DataFrame) -> dict:
        rows.to_csv(config.state_write(SPOTS_CSV), index=False, float_format=f"%.{SPOT_DECIMALS}f")
        return {"file": SPOTS_CSV, "rows": len(rows), "columns": SPOT_COLUMNS}
    with _LOCK:
        con = _conn()
        try:
            first = con.execute("SELECT min(issue_day) FROM forecast_overflows WHERE travel_h IS NOT NULL").fetchone()[0]
            pts = _decision_points(con, first, cutoff) if first is not None and first <= cutoff else None
            if pts is not None and len(pts):
                key = (pts["lat"].round(4).astype(str) + "," + pts["lon"].round(4).astype(str))
                sk = spots.assign(k=spots["lat"].round(4).astype(str) + "," + spots["lon"].round(4).astype(str))
                pts["spot_id"] = key.map(sk.drop_duplicates("k").set_index("k")["id"])
                pts = pts.dropna(subset=["spot_id"])
            if pts is not None and len(pts):
                # The latest forecast by 08:00 as one whole row: groupby().last() takes each column's last non-null
                # value apart, so a later forecast with no logged risk would carry an earlier one's. A missing risk
                # stays missing (section 9: never imputed); the row is then neither a forecast nor scored.
                chosen = (pts[pts["before_cutoff"]].sort_values("issued_ms", kind="mergesort")
                          .drop_duplicates(["spot_id", "target_day", "lead"], keep="last").reset_index(drop=True))
                issues = chosen[["issued_ms", "lat", "lon"]].drop_duplicates()
                con.register("issues", issues)
                links = con.execute("""
                    SELECT k.issued_ms, k.lat, k.lon, o.site_id, any_value(o.weight) AS weight,
                           CASE WHEN bool_and(o.travel_h IS NOT NULL) THEN max(o.travel_h) END AS travel_h,
                           bool_or(o.has_live) AS has_live
                    FROM issues k JOIN forecast_overflows o
                      ON epoch_ms(o.issued_at) = k.issued_ms AND o.lat = k.lat AND o.lon = k.lon
                    GROUP BY ALL""").df()
                con.unregister("issues")
        finally:
            con.close()
    if pts is None or pts.empty:
        return {**empty, "csv": write(pd.DataFrame(columns=SPOT_COLUMNS))}
    # Eligible: the spots with an overflow upstream in a logged forecast that carries travel times. Before travel
    # times were logged no cell can be observed, and a spot's overflows can change between builds.
    timed = links[links["travel_h"].notna()]
    chosen = chosen.merge(timed.groupby(["issued_ms", "lat", "lon"]).size().rename("n_links").reset_index(),
                          on=["issued_ms", "lat", "lon"], how="left")
    eligible = sorted(set(chosen.loc[chosen["n_links"].fillna(0) > 0, "spot_id"]))
    left_out = sorted(set(pts["spot_id"]) - set(eligible))
    if not eligible:
        return {**empty, "spots_without_overflows": len(left_out), "csv": write(pd.DataFrame(columns=SPOT_COLUMNS))}
    days = pd.date_range(first, cutoff, freq="D").date
    grid = pd.DataFrame([(s, d, ld) for s in eligible for d in days for ld in SPOT_LEADS], columns=["spot_id", "day", "lead"])
    g = grid.merge(chosen.rename(columns={"target_day": "day"}), on=["spot_id", "day", "lead"], how="left")
    late = pts[~pts["before_cutoff"]][["spot_id", "target_day", "lead"]].drop_duplicates().rename(columns={"target_day": "day"})
    g = g.merge(late.assign(late=True), on=["spot_id", "day", "lead"], how="left")
    g["cell"] = np.arange(len(g))
    has = g["issued_ms"].notna()
    cl = g.loc[has, ["cell", "day", "issued_ms", "lat", "lon"]].merge(links, on=["issued_ms", "lat", "lon"])
    lk = cl[["cell", "site_id", "weight", "travel_h", "has_live"]]
    hist_path = config.state_read("live_history.parquet")
    if hist_path.exists() and len(lk):
        k, a = source_days(lk["travel_h"].fillna(0).to_numpy(dtype=float))
        hist = pd.read_parquet(hist_path)
        status = _overflow_day_status(lk["site_id"], first - timedelta(days=int(k.max()) + 1), cutoff, hist,
                                      load_coverage(), load_poll_log())
    else:
        status = pd.DataFrame(columns=["site_id", "day", "e", "reason"])
    obs = spot_exposure(g.loc[has, ["cell", "day"]], lk, status).set_index("cell")
    g = g.join(obs[["covered", "no_live", "observed", "reason"]], on="cell")
    g["reason"] = np.where(has, g["reason"], np.where(g["late"].fillna(False).astype(bool), "missed_deadline", "no_forecast"))
    g["climatology"] = climatology_index(g.loc[has, ["cell", "day"]], lk, overflows_path).reindex(g["cell"]).to_numpy()
    # The values as the file gives them back: the summary below is computed from those, not the unrounded ones.
    for c in ("risk", "observed", "climatology", "covered"):
        g[c] = as_published(g[c].astype(float))
    issued = pd.to_datetime(g["issued_ms"], unit="ms", utc=True).dt.tz_convert(LOCAL_TZ)
    rows = pd.DataFrame({
        "spot_id": g["spot_id"].astype(str), "day": pd.to_datetime(g["day"]).dt.strftime("%Y-%m-%d"),
        "lead": g["lead"].astype(int), "issued_at": issued.dt.strftime("%Y-%m-%dT%H:%M%:z").where(has, None),
        "forecast": g["risk"], "observed": g["observed"], "climatology": g["climatology"], "covered": g["covered"],
        "reason": g["reason"], "version": g["version"].where(has, None)})
    rows = rows.sort_values(["day", "spot_id", "lead"], kind="stable").reset_index(drop=True)
    out = {**empty, **spot_summary(g, spots, links_by_cell=lk, overflows_path=overflows_path),
           "first_day": str(first), "last_day": str(cutoff), "n_spots": len(eligible),
           "spots_without_overflows": len(left_out)}
    out["csv"] = write(rows)
    return out


def _auc(y, p) -> float | None:
    y = np.asarray(y).astype(int)
    return float(roc_auc_score(y, p)) if len(y) and 0 < y.mean() < 1 else None


def spot_summary(g: pd.DataFrame, spots: pd.DataFrame, links_by_cell: pd.DataFrame,
                 overflows_path: Path | None = None) -> dict:
    """The figures the Accuracy page shows for the level, from verify_spots' cells as published (forecast as `risk`,
    observed, climatology, reason, lead, day, spot_id, cell, no_live): the cells and why each without an observation
    has none; on cells with both a forecast and an observation, the alert's record at the High line (warning_counts
    on the levels of spot_levels, the event the observed level at High risk or above), the AUC, the four-by-four table of forecast level against observed level, and
    the mean forecast against the mean observed by week. By lead, same day and in advance, river and lake spots,
    and the company of the overflow with the largest weight. The climatology index's record and AUC beside."""
    n_cells = len(g)
    scored = g[g["risk"].notna() & g["observed"].notna()].copy()
    out: dict = {"n_cells": n_cells, "n_forecast": int(g["risk"].notna().sum()), "n_observed": int(g["observed"].notna().sum()),
                 "n_scored": len(scored), "not_observed": {r: int((g["reason"] == r).sum()) for r in SPOT_REASONS if (g["reason"] == r).any()}}
    # Spots never observed: every cell with a forecast and travel times is left out for the overflows without a
    # live feed.
    fc = g[g["issued_ms"].notna() & (g["reason"] != "no_travel_time")]
    nl = fc.groupby("spot_id")["reason"].apply(lambda r: bool((r == "no_live_feed").all())) if len(fc) else pd.Series(dtype=bool)
    names = spots.drop_duplicates("id").set_index("id")
    share = fc.groupby("spot_id")["no_live"].max() if "no_live" in fc else pd.Series(dtype=float)
    out["never_observed"] = [{"spot_id": s, "name": str(names["name"].get(s, s)) if "name" in names else s,
                              "share_no_live": None if pd.isna(share.get(s)) else round(float(share.get(s)), 4)}
                             for s in nl.index[nl]]
    if scored.empty:
        return out
    scored["fl"], scored["ol"] = spot_levels(scored["risk"]), spot_levels(scored["observed"])
    scored["cl"] = spot_levels(scored["climatology"])
    scored["y"] = (scored["ol"] >= SPOT_HIGH).astype(int)
    kind = names["kind"] if "kind" in names else pd.Series(dtype=object)
    scored["water"] = scored["spot_id"].map(kind).fillna("unknown")
    comp = _site_companies(overflows_path)
    top = links_by_cell.sort_values(["cell", "weight"], ascending=[True, False]).drop_duplicates("cell").set_index("cell")["site_id"]
    scored["company"] = scored["cell"].map(top).map(comp).fillna("unknown") if comp is not None else "unknown"

    def record(s: pd.DataFrame) -> dict:
        r = {**warning_counts(s["y"], s["fl"], SPOT_HIGH), "auc": _auc(s["y"], s["risk"]),
             "mean_forecast": float(s["risk"].mean()), "mean_observed": float(s["observed"].mean()),
             "n_spots": int(s["spot_id"].nunique())}
        c = s.dropna(subset=["climatology"])
        if len(c):
            r["climatology"] = {**warning_counts(c["y"], c["cl"], SPOT_HIGH), "auc": _auc(c["y"], c["climatology"]),
                                "mean": float(c["climatology"].mean())}
        return r
    out["overall"] = record(scored)
    out["n_spot_days"] = int(scored[["spot_id", "day"]].drop_duplicates().shape[0])
    out["n_event_spot_days"] = int(scored.loc[scored["y"] == 1, ["spot_id", "day"]].drop_duplicates().shape[0])
    out["n_days"] = int(scored["day"].nunique())
    out["first_scored_day"], out["last_scored_day"] = str(scored["day"].min()), str(scored["day"].max())
    out["same_day"] = record(scored[scored["lead"] == 0]) if (scored["lead"] == 0).any() else None
    adv = scored[scored["lead"] >= 1]
    out["in_advance"] = record(adv) if len(adv) else None
    out["by_lead"] = [{"lead": int(k), **record(s)} for k, s in scored.groupby("lead")]
    out["by_water"] = [{"water": str(k), **record(s)} for k, s in scored.groupby("water")]
    out["by_company"] = sorted(({"company": str(k), **record(s)} for k, s in scored.groupby("company")),
                               key=lambda r: (-r["n"], r["company"]))
    from dipcast.model.transport import SCORE_CUTS
    fb, ob = scored["fl"].to_numpy(), scored["ol"].to_numpy()
    out["levels"] = {"bands": list(SPOT_BANDS), "score_cuts": list(SCORE_CUTS), "rows": "forecast level", "columns": "observed level",
                     "counts": [[int(((fb == i) & (ob == j)).sum()) for j in range(len(SPOT_BANDS))] for i in range(len(SPOT_BANDS))]}
    scored["week"] = pd.to_datetime(scored["day"]).dt.to_period("W").dt.start_time.dt.date.astype(str)
    out["by_week"] = [{"week": w, "n": len(s), "mean_forecast": float(s["risk"].mean()), "mean_observed": float(s["observed"].mean())}
                      for w, s in scored.groupby("week")]
    return out


# --- E. coli: score the map's exceedance forecast against new EA lab samples ----------------

ECOLI_SAMPLES = "ecoli_samples.parquet"
ECOLI_STATUS = "ecoli_samples_status.json"   # the last fetch attempt, for build health and the page
ECOLI_REFRESH_H = 24


def _bathing_sites() -> pd.DataFrame:
    cols = ["bw_id", "name", "kind", "lat", "lon", "wqa_point"]
    p = config.RAW / "bathing_waters_inland.json"
    if not p.exists():
        return pd.DataFrame(columns=cols)
    d = pd.DataFrame(json.loads(p.read_text()))
    return d.rename(columns={"id": "bw_id"}).reindex(columns=cols)


def _fetch_error(e: Exception) -> str:
    """A short, countable label for a failed request: 'HTTP 403', 'ConnectTimeout'."""
    code = getattr(getattr(e, "response", None), "status_code", None)
    return f"HTTP {code}" if code else type(e).__name__


def _local_times(s: pd.Series) -> pd.Series:
    """Sample times as published (local, no offset) to Europe/London; converted if an offset is given."""
    t = pd.to_datetime(s)
    return t.dt.tz_convert(LOCAL_TZ) if t.dt.tz is not None else t.dt.tz_localize(
        LOCAL_TZ, ambiguous="NaT", nonexistent="shift_forward")


def _from_bathing_water_service(sites: pd.DataFrame, since: str) -> tuple[pd.DataFrame, set, dict]:
    """One request per site: (samples, sites that answered, errors by kind). Stops at the
    first HTTP 403, which is the service's gateway refusing this machine (GitHub's runners,
    from 28 Sep 2026); the other sites would be refused too."""
    from dipcast.ingest.bwq import fetch_point
    frames, answered, errors = [], set(), {}
    for s in sites.itertuples(index=False):
        try:
            rows = fetch_point(s.bw_id.split("-")[-1], since)
        except Exception as e:  # noqa: BLE001 - one site's outage must not lose the rest
            k = _fetch_error(e)
            errors[k] = errors.get(k, 0) + 1
            if k == "HTTP 403":
                log.warning("EA bathing-water service refused the request for %s (%s); not asking for the other %d sites",
                            s.name, k, len(sites) - len(answered) - sum(errors.values()))
                break
            log.warning("EA samples %s: %s", s.name, e)
            continue
        answered.add(s.bw_id)
        if rows:
            frames.append(pd.DataFrame(rows).assign(bw_id=s.bw_id, name=s.name, kind=s.kind, source="bathing water"))
    return (pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()), answered, errors


def _from_archive(sites: pd.DataFrame, since: str) -> tuple[pd.DataFrame | None, str | None]:
    """One request for every mapped site: (samples, or None if the request failed; error)."""
    from dipcast.ingest.wqa import fetch_ecoli
    mapped = sites.dropna(subset=["wqa_point"]).set_index("wqa_point")[["bw_id", "name", "kind"]]
    if mapped.empty:
        return None, "no site mapped"
    try:
        rows = fetch_ecoli(list(mapped.index), since)
    except Exception as e:  # noqa: BLE001 - the other source may still have answered
        log.warning("EA Water Quality Archive: %s", e)
        return None, _fetch_error(e)
    a = pd.DataFrame(rows, columns=["wqa_point", "sample_time", "ecoli", "ecoli_qual"])
    a = a[a["wqa_point"].isin(mapped.index)].join(mapped, on="wqa_point")
    return a.drop(columns=["wqa_point"]).assign(source="archive").reset_index(drop=True), None


def describe_fetch(status: dict) -> str:
    """'bathing-water service: HTTP 403 x1; archive: HTTP 502', for logs and warnings."""
    src = status.get("sources") or {}
    bw, ar = src.get("bathing_water") or {}, src.get("archive") or {}
    b = ", ".join(f"{k} x{v}" for k, v in (bw.get("errors") or {}).items())
    return f"bathing-water service: {b or 'answered'}; archive: {ar.get('error') or 'answered'}"


def refresh_ecoli_samples(force: bool = False) -> pd.DataFrame:
    """This season's EA samples at the inland bathing waters, refreshed at most once a day
    and kept in the state directory. Two sources: the bathing-water service (a request per
    site, first to publish) and the Water Quality Archive (one request; the same results
    days later, and it answers GitHub's runners, which the other refuses). A sample in both
    is taken from the bathing-water service; a site that service did not answer for keeps
    the samples it had, merged with the archive's. Each attempt is recorded in ECOLI_STATUS
    (see samples_status). When no source answers nothing is written, so the next build retries."""
    p = config.state_read(ECOLI_SAMPLES)
    if p.exists() and not force:
        age_h = (pd.Timestamp.now(tz="UTC") - pd.Timestamp(p.stat().st_mtime, unit="s", tz="UTC")).total_seconds() / 3600
        if age_h < ECOLI_REFRESH_H:
            return pd.read_parquet(p)
    old = pd.read_parquet(p) if p.exists() else pd.DataFrame()
    sites = _bathing_sites()
    since = f"{pd.Timestamp.now(tz=LOCAL_TZ).year}-05-01T00:00:00"
    bw, bw_answered, bw_errors = _from_bathing_water_service(sites, since)
    archive, archive_error = _from_archive(sites, since)
    # A site counts as answered when the bathing-water service answered for it or the archive
    # returned rows for it; the archive's one request succeeding says nothing about each site.
    archive_sites = set(archive["bw_id"]) if archive is not None and len(archive) else set()
    answered = bw_answered | archive_sites
    reached = bool(bw_answered) or archive is not None   # some source answered at all

    def clean(part: pd.DataFrame | None) -> pd.DataFrame | None:
        if part is None or not len(part):
            return None
        part = part.assign(sample_time=_local_times(part["sample_time"]), ecoli=pd.to_numeric(part["ecoli"], errors="coerce"))
        return part.dropna(subset=["sample_time", "ecoli"])
    # Sites the bathing-water service did not answer for keep this season's earlier samples.
    kept = old[~old["bw_id"].isin(bw_answered) & (old["sample_time"] >= pd.Timestamp(since, tz=LOCAL_TZ))] if len(old) else None
    # In order of preference, so a sample found twice is kept from the first.
    parts = [x for x in (clean(bw), kept, clean(archive)) if x is not None and len(x)]
    df = pd.concat(parts, ignore_index=True).drop_duplicates(["bw_id", "sample_time"], keep="first") if parts else pd.DataFrame()
    now = pd.Timestamp.now(tz=LOCAL_TZ).isoformat(timespec="seconds")
    if reached:
        last_ok = now
    else:   # carried over; before the status file existed, the samples file's age says when a fetch last worked
        last_ok = (samples_status() or {}).get("last_ok_at")
        if last_ok is None and p.exists():
            last_ok = pd.Timestamp(p.stat().st_mtime, unit="s", tz="UTC").tz_convert(LOCAL_TZ).isoformat(timespec="seconds")
    use = df if reached and len(df) else old
    status = {"checked_at": now, "n_sites": len(sites), "n_failed": len(sites) - len(answered),
              "all_failed": bool(len(sites)) and not reached, "last_ok_at": last_ok, "n_samples": len(use),
              "sources": {"bathing_water": {"answered": len(bw_answered), "errors": bw_errors, "refused": "HTTP 403" in bw_errors},
                          "archive": {"answered": len(archive_sites), "error": archive_error,
                                      "n_samples": 0 if archive is None else len(archive)}}}
    config.state_write(ECOLI_STATUS).write_text(json.dumps(status, indent=1))
    if status["all_failed"]:
        log.error("EA samples: no source answered (%s); E. coli scoring gets no new samples. Last good fetch: %s",
                  describe_fetch(status), last_ok or "never")
    if not (reached and len(df)):
        return old
    df.to_parquet(config.state_write(ECOLI_SAMPLES), index=False)
    log.info("EA samples refreshed: %d this season at %d sites (%s)", len(df), df.bw_id.nunique(), describe_fetch(status))
    return df


def samples_status() -> dict | None:
    """The last EA sample-fetch attempt: when, how many sites failed and why, when a fetch
    last worked. None before the first attempt."""
    p = config.state_read(ECOLI_STATUS)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except ValueError:
        return None


def latest_samples() -> dict[str, dict] | None:
    """bw_id -> the latest E. coli lab sample held, for a spot's page: when it was taken (local time,
    with its offset), the count per 100 ml, and the qualifier when the count is a limit ('<' or '>',
    as '<10'). Read from the samples file refresh_ecoli_samples keeps, never fetched: refresh_all runs
    that once a day before the forecasts, so the build makes no request of its own for this. None when
    there is no readable file, which the page says differently from a site with no sample in it."""
    p = config.state_read(ECOLI_SAMPLES)
    if not p.exists():
        return None
    try:
        df = pd.read_parquet(p)
    except Exception as e:  # noqa: BLE001 - a record beside the forecast must not sink the build
        log.warning("EA samples file unreadable: %s", e)
        return None
    if df.empty or not {"bw_id", "sample_time", "ecoli"} <= set(df.columns):
        return {}
    df = df.dropna(subset=["bw_id", "sample_time", "ecoli"]).sort_values("sample_time")
    out = {}
    for bw_id, r in df.groupby("bw_id").tail(1).set_index("bw_id").iterrows():
        q = str(r.get("ecoli_qual") or "").strip()
        out[str(bw_id)] = {"taken_at": pd.Timestamp(r["sample_time"]).isoformat(timespec="minutes"),
                           "ecoli": int(round(float(r["ecoli"]))), **({"qualifier": q} if q in ("<", ">") else {})}
    return out


def match_points_to_sites(points: pd.DataFrame, sites: pd.DataFrame) -> pd.Series:
    """bw_id for each logged point whose coordinates round to a bathing water's (4 dp ~ 10 m)."""
    key = sites.assign(k=sites["lat"].round(4).astype(str) + "," + sites["lon"].round(4).astype(str)).set_index("k")["bw_id"]
    pk = points["lat"].round(4).astype(str) + "," + points["lon"].round(4).astype(str)
    return pk.map(key)


def verify_ecoli(as_of: date | None = None) -> dict:
    """Score logged P(E. coli > 900) against EA samples taken on the target day.
    For each sample and lead the forecast used is the latest one issued *before the
    sample was taken*; a forecast issued after the sample is not a forecast of it."""
    as_of = as_of or pd.Timestamp.now(tz=LOCAL_TZ).date()
    with _LOCK:
        con = _conn()
        try:
            pts = con.execute("""
                SELECT epoch_ms(issued_at) AS issued_ms, lat, lon, target_day, lead, p_ecoli, rain_48h, risk, version
                FROM forecast_points WHERE p_ecoli IS NOT NULL AND target_day <= ?
            """, [as_of]).df()
            ms = con.execute("SELECT min(epoch_ms(issued_at)) FROM forecast_points WHERE version IS NOT NULL").fetchall()[0][0]
        finally:
            con.close()
    first_stamped = pd.Timestamp(ms, unit="ms", tz="UTC").tz_convert(LOCAL_TZ).date() if ms is not None else None
    out = {"n_forecasts": int(pts[["lat", "lon", "target_day", "lead"]].drop_duplicates().shape[0]) if len(pts) else 0,
           "n_scored": 0, "rule": "latest forecast issued before the sample time, per lead"}
    if pts.empty:
        return out
    pts["issued_at"] = pd.to_datetime(pts["issued_ms"], unit="ms", utc=True).dt.tz_convert(LOCAL_TZ)
    pts["target_day"] = pd.to_datetime(pts["target_day"]).dt.date
    sites = _bathing_sites()
    pts["bw_id"] = match_points_to_sites(pts, sites)
    pts = pts.dropna(subset=["bw_id"])
    samples = refresh_ecoli_samples()
    out["samples"] = samples_status()   # a fetch that failed everywhere must not read as "nothing to score yet"
    if pts.empty or samples.empty:
        return out
    samples = samples.assign(day=samples["sample_time"].dt.date)
    m = pts.merge(samples[["bw_id", "day", "sample_time", "ecoli", "name", "kind"]], left_on=["bw_id", "target_day"],
                  right_on=["bw_id", "day"], how="inner")
    n_pairs = len(m)
    m = m[m["issued_at"] < m["sample_time"]]
    out["n_issued_after_sample"] = int(n_pairs - len(m))
    m = (m.sort_values("issued_at").groupby(["bw_id", "sample_time", "lead"], as_index=False).last())
    if m.empty:
        return out
    m["y"] = (m["ecoli"] > 900).astype(int)
    out["n_scored"] = len(m); out["n_samples"] = int(m[["bw_id", "sample_time"]].drop_duplicates().shape[0])
    out["n_sites"] = int(m["bw_id"].nunique())
    from dipcast.model.ecoli import load as load_ecoli
    em = load_ecoli()
    base = (em.meta.get("base_rate_by_type") if em else None) or {}
    m["p_clim"] = m["kind"].map(base).astype(float).fillna(float(m["y"].mean()))
    y, p = m["y"].to_numpy(), m["p_ecoli"].to_numpy()
    out["overall"] = {"brier": float(np.mean((p - y) ** 2)), "base_rate": float(y.mean()),
                      "climatology_brier": float(np.mean((m["p_clim"].to_numpy() - y) ** 2)),
                      "auc": float(roc_auc_score(y, p)) if 0 < y.mean() < 1 and len(m) >= 30 else None}
    out["warning_table"] = ecoli_warning_table(m)
    out["by_lead"] = [{"lead": int(k), "n": len(g), "base_rate": float(g["y"].mean()), "same_day": bool(k == 0),
                       "brier": float(np.mean((g["p_ecoli"].to_numpy() - g["y"].to_numpy()) ** 2)),
                       "climatology_brier": float(np.mean((g["p_clim"].to_numpy() - g["y"].to_numpy()) ** 2))}
                      for k, g in m.groupby("lead")]
    adv = m[m["lead"] >= 1]
    if len(adv):
        ya, pa = adv["y"].to_numpy(), adv["p_ecoli"].to_numpy()
        out["in_advance"] = {"n": len(adv), "brier": float(np.mean((pa - ya) ** 2)), "base_rate": float(ya.mean()),
                             "climatology_brier": float(np.mean((adv["p_clim"].to_numpy() - ya) ** 2)),
                             "auc": float(roc_auc_score(ya, pa)) if 0 < ya.mean() < 1 and len(adv) >= 30 else None}
    m["version"] = m["version"].fillna(unstamped_label(first_stamped))
    out["by_version"] = [{"version": v, "n": len(g), "base_rate": float(g["y"].mean()),
                          "brier": float(np.mean((g["p_ecoli"].to_numpy() - g["y"].to_numpy()) ** 2))}
                         for v, g in m.groupby("version")]
    recent = (m[m["lead"].isin([0, 1])].sort_values(["sample_time", "lead"]).groupby(["bw_id", "day"]).first()
              .reset_index().sort_values("sample_time", ascending=False).head(30))
    out["recent"] = [{"site": r["name"], "kind": r["kind"], "day": str(r["day"]), "lead": int(r["lead"]),
                      "forecast": round(float(r["p_ecoli"]), 3), "rain_48h": None if pd.isna(r["rain_48h"]) else round(float(r["rain_48h"]), 1),
                      "ecoli": int(r["ecoli"])} for _, r in recent.iterrows()]
    return out


def _spill_days_per_spill() -> float:
    """Spill-days per counted spill, measured on United Utilities event history against
    the annual returns (scripts/spill_day_ratio.py). The returns count spills by the
    12/24-hour block method, so a count is not a day count; on 5,886 site-years the
    pooled ratio is 1.00, so count/365 is the spill-day rate to within 1%."""
    p = config.PROCESSED / "spill_day_ratio.json"
    if p.exists():
        try:
            return float(json.loads(p.read_text()).get("spill_days_per_spill", 1.0))
        except (ValueError, TypeError):
            return 1.0
    return 1.0


def _site_climatology(site_ids: pd.Series, path: Path | None = None) -> np.ndarray:
    """Long-run daily spill-day probability per overflow: the annual-return spill
    count times the measured spill-days-per-spill ratio, over 365. The same baseline
    as the offline tests. `path`: another overflow table with site_id and lta_spills.
    An overflow with no count of its own takes the count the forecast was given for it
    (`lta_spills_filled`, features.fill_covariates), so forecast and baseline fill a gap
    alike. An id not in the table takes 20."""
    p = config.state_read("overflows.parquet") if path is None else path
    default = 20.0 / 365.0
    ratio = _spill_days_per_spill()
    if not p.exists():
        return np.full(len(site_ids), default)
    import pyarrow.parquet as pq

    from dipcast.model.features import FILLED
    col = FILLED.format("lta_spills")
    col = col if col in pq.read_schema(p).names else "lta_spills"
    ov = pd.read_parquet(p, columns=["site_id", col]).drop_duplicates("site_id").set_index("site_id")[col]
    clim = site_ids.map(ov).astype(float).fillna(default * 365.0).to_numpy() * ratio / 365.0
    return np.clip(clim, 0.001, 0.95)


def _site_companies(path: Path | None = None) -> pd.Series | None:
    p = config.state_read("overflows.parquet") if path is None else path
    if not p.exists():
        return None
    ov = pd.read_parquet(p, columns=["site_id", "company"]).drop_duplicates("site_id")
    return ov.set_index("site_id")["company"]


# --- Service record: did the pipeline run, and did every spot get a forecast? ---------------

# site.yml's schedule, cron "*/30 * * * *": a run every 30 minutes (tests/test_service_record.py
# checks that the two agree).
SCHEDULED_RUNS_PER_DAY = 48


def log_build(health: dict | None, built_at: pd.Timestamp, failed: str | None = None) -> None:
    """Append one row to the run log (build_runs): when, what started the run (GitHub's event
    name: schedule, push or workflow_dispatch; "local" off GitHub), the spot counts from
    build_site.build_health and the company feeds that returned no rows. A build that stopped
    before publishing (BuildUnhealthy) is logged with `failed` and no counts, so the record never
    holds only the runs that worked. Never raises: a run log must not stop a build."""
    h = health or {}
    feeds = h.get("live_feeds")

    def num(k):
        return int(h[k]) if h.get(k) is not None else None
    try:
        from dipcast import __version__
        row = (built_at, os.environ.get("GITHUB_EVENT_NAME") or "local", os.environ.get("GITHUB_RUN_ID"),
               num("spots"), num("forecast_ok"), num("forecast_failed"), num("no_forecast_possible"),
               num("today_rain_unavailable"), len(feeds.get("rows") or {}) if feeds else None,
               ",".join(feeds.get("down") or []) if feeds else None, failed, __version__)
        with _LOCK:
            con = _conn()
            try:
                con.execute("INSERT INTO build_runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", row)
            finally:
                con.close()
    except Exception as e:  # noqa: BLE001 - the run log must never stop a build
        log.warning("run log not written: %s", e)


def _local_minute(ms) -> str:
    return pd.Timestamp(int(ms), unit="ms", tz="UTC").tz_convert(LOCAL_TZ).isoformat(timespec="minutes")


def _runs_and_feeds(pl: pd.DataFrame, first: date, last: date) -> tuple[dict, dict]:
    """From the poll log, the runs and the feed outages on whole local days first..last."""
    t = pd.to_datetime(pl["fetched_at"], utc=True)
    polls = pd.DatetimeIndex(sorted(t.unique()))
    pday = np.array(polls.tz_convert(LOCAL_TZ).date)
    inw = (pday >= first) & (pday <= last)
    days = pd.date_range(first, last, freq="D").date
    per_day = pd.Series(pday[inw]).value_counts().reindex(days, fill_value=0)
    # The wait before each run in the window, from the run before it (which may fall before the window).
    idx = [i for i in np.flatnonzero(inw) if i > 0]
    gaps = np.array([(polls[i] - polls[i - 1]).total_seconds() / 3600 for i in idx])
    n = int(inw.sum())
    runs = {"from_day": str(first), "to_day": str(last), "n_days": len(days), "n": n,
            "scheduled_per_day": SCHEDULED_RUNS_PER_DAY, "scheduled": SCHEDULED_RUNS_PER_DAY * len(days),
            "share_of_scheduled": n / (SCHEDULED_RUNS_PER_DAY * len(days)),
            "per_day_median": float(per_day.median()), "per_day_min": int(per_day.min()), "per_day_max": int(per_day.max()),
            "days_without_run": [str(d) for d in per_day.index[per_day == 0]],
            "median_gap_h": round(float(np.median(gaps)), 2) if len(gaps) else None,
            "max_gap_h": round(float(gaps.max()), 2) if len(gaps) else None,
            "max_gap_ended": polls[idx[int(gaps.argmax())]].tz_convert(LOCAL_TZ).isoformat(timespec="minutes") if len(gaps) else None}
    w = pl[(t.dt.tz_convert(LOCAL_TZ).dt.date >= first) & (t.dt.tz_convert(LOCAL_TZ).dt.date <= last)]
    down = w[w["n_rows"] == 0]
    feeds = {"from_day": str(first), "to_day": str(last), "n_polls": n, "n_down": len(down),
             "companies": [{"company": str(c), "polls": len(g), "down": int((g["n_rows"] == 0).sum())}
                           for c, g in w.groupby("company")],
             "down_at": [{"company": str(r.company), "at": pd.Timestamp(r.fetched_at).tz_convert(LOCAL_TZ).isoformat(timespec="minutes")}
                         for r in down.sort_values("fetched_at").tail(20).itertuples(index=False)]}
    return runs, feeds


def _builds(b: pd.DataFrame) -> dict:
    """The run log summed: runs, how many published, what started them, and the spots forecast."""
    ok = b[b["failed"].isna()]
    share = (ok["forecast_ok"] / ok["spots"]).where(ok["spots"] > 0)
    worst = ok.loc[share.idxmin()] if share.notna().any() else None
    return {"since": _local_minute(b["ms"].min()), "n": len(b), "n_published": len(ok),
            "by_event": {str(k): int(v) for k, v in b["event"].value_counts().items()},
            "not_published": [{"at": _local_minute(r.ms), "why": str(r.failed)} for r in b[b["failed"].notna()].tail(10).itertuples(index=False)],
            "spots_attempted": int(ok["spots"].sum()), "spots_forecast": int(ok["forecast_ok"].sum()),
            "share_forecast": float(ok["forecast_ok"].sum() / ok["spots"].sum()) if ok["spots"].sum() else None,
            "runs_every_spot": int((ok["forecast_failed"] == 0).sum()),
            "worst": None if worst is None else {"at": _local_minute(worst["ms"]), "forecast_ok": int(worst["forecast_ok"]),
                                                 "spots": int(worst["spots"])}}


def service_record(as_of: date | None = None) -> dict | None:
    """Whether the pipeline ran, from its own logs, for the Accuracy page. On whole local days from
    the day after the poll log's first poll (16 Sep 2026) to yesterday:

    * runs: the runs in the poll log, which every run writes once (ingest.live.log_poll), against
      SCHEDULED_RUNS_PER_DAY, and the longest wait between runs. GitHub starts scheduled runs when
      it has capacity, and a push to main starts one too, so this is how many runs there were, not
      the share of schedule slots GitHub kept. A run that polled and then failed counts; the run
      log tells those apart from 4 Oct 2026.
    * feeds: per company, the runs in which its feed returned no rows (live_feed_health's "down").
    * morning: the days with a spot forecast issued by DECISION_HOUR, the forecast the live scores use.

    And from the run log (build_runs, since its first row): runs that published, those that did not
    and why, and the share of spots that got a forecast. None when there is nothing to report."""
    as_of = as_of or pd.Timestamp.now(tz=LOCAL_TZ).date()
    last = as_of - timedelta(days=1)
    out: dict = {"scheduled_per_day": SCHEDULED_RUNS_PER_DAY, "decision_hour_local": DECISION_HOUR}
    pl = load_poll_log()
    first = None
    if pl is not None and len(pl):
        first = pd.to_datetime(pl["fetched_at"], utc=True).min().tz_convert(LOCAL_TZ).date() + timedelta(days=1)
        if first <= last:
            out["runs"], out["feeds"] = _runs_and_feeds(pl, first, last)
    if config.DUCKDB_PATH.exists():   # never create a forecast log just to read it
        with _LOCK:
            con = _conn()
            try:
                morning = {r[0] for r in con.execute(f"""
                    SELECT DISTINCT strftime(issued_at AT TIME ZONE '{LOCAL_TZ}', '%Y-%m-%d') FROM forecast_points
                    WHERE (issued_at AT TIME ZONE '{LOCAL_TZ}')
                          <= CAST(issued_at AT TIME ZONE '{LOCAL_TZ}' AS DATE)::TIMESTAMP + INTERVAL {int(DECISION_HOUR)} HOUR
                """).fetchall()}
                logged = con.execute(f"SELECT min(strftime(issued_at AT TIME ZONE '{LOCAL_TZ}', '%Y-%m-%d')) FROM forecast_points").fetchall()[0][0]
                builds = con.execute("""SELECT epoch_ms(built_at) AS ms, event, spots, forecast_ok, forecast_failed, failed
                                        FROM build_runs ORDER BY built_at""").df()
            finally:
                con.close()
        # Without a poll log, from the first whole day of the forecast log.
        m_first = first or (date.fromisoformat(logged) + timedelta(days=1) if logged else None)
        if m_first and m_first <= last:
            days = [str(d) for d in pd.date_range(m_first, last, freq="D").date]
            out["morning"] = {"from_day": days[0], "to_day": days[-1], "n_days": len(days),
                              "n_with_forecast": sum(d in morning for d in days),
                              "days_without": [d for d in days if d not in morning]}
        if len(builds):
            out["builds"] = _builds(builds)
    return out if {"runs", "morning", "builds"} & out.keys() else None


def _write(out: dict) -> None:
    config.state_write("verification_live.json").write_text(json.dumps(out, indent=1, default=str))


def load_verification() -> dict:
    """Everything the public verification page needs: offline tables plus live scores."""
    res: dict = {"live": None, "holdout": None, "leads": None, "reliability": None, "lead_calibration": None}
    p = config.state_read("verification_live.json")
    if p.exists():
        res["live"] = json.loads(p.read_text())
    for key, name in [("holdout", "verification_2025.csv"), ("leads", "verification_leads_2025.csv"),
                      ("reliability", "reliability_2025.csv")]:
        q = config.PROCESSED / name
        if q.exists():
            res[key] = pd.read_csv(q).round(4).to_dict("records")
    q = config.PROCESSED / "lead_calibration.json"
    if q.exists():
        res["lead_calibration"] = json.loads(q.read_text())
    for key, name in [("ecoli", "ecoli_validation.json"), ("ecoli_combined", "ecoli_validation_combined.json"),
                      ("ecoli_model", "ecoli_model_eval.json"), ("sampling_plan", "sampling_plan_test.json"),
                      ("prf", "prf_comparison.json")]:
        q = config.PROCESSED / name
        res[key] = json.loads(q.read_text()) if q.exists() else None
    # Computed here rather than with the live scores, so a build's own run is in it (log_build runs first).
    try:
        res["service"] = service_record()
    except Exception as e:  # noqa: BLE001 - the page must still get its scores
        log.warning("service record failed: %s", e)
        res["service"] = None
    return res
