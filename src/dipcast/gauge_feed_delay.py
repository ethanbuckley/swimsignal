"""How late the Environment Agency's live rain gauge feed is when a build runs (docs/COASTAL-C1F-STATEMENT-2026-12.md,
"What follows", step 1). A log, not a forecast: nothing here reaches the site.

C1 on gauge rain to 06:00 was supported on the checked archive. A build would hold the live feed instead, and how far
behind that feed runs is not known. Once a local day, the first build at or after 06:00 Europe/London asks the
flood-monitoring API for every rainfall measure's latest reading (one request) and writes one row for each of the
123 gauges in data/research/coastal/c1f_gauge_refs.v1.csv: the build's time, the gauge's latest reading time, the
minutes between, or why there is none. The log stops by itself after UNTIL.
"""

from __future__ import annotations

import csv
import logging
from datetime import date
from pathlib import Path

import httpx
import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

TABLE = "log_gauge_feed_delay_v1"
REFS = Path(__file__).resolve().parents[2] / "data" / "research" / "coastal" / "c1f_gauge_refs.v1.csv"
TZ = "Europe/London"
FIRST_HOUR = 6
UNTIL = date(2027, 9, 30)
TIMEOUT_S = 20.0
COLUMNS = ("issued_at", "issue_day", "station", "ref", "latest_at", "lag_min", "state", "version")


def gauges() -> list[tuple[str, str]]:
    """(station, ref) for each gauge; ref is '' where the Hydrology API's list gave no telemetry reference."""
    with REFS.open() as f:
        return [(r["station"], r["ref"]) for r in csv.DictReader(f)]


def latest(timeout: float = TIMEOUT_S) -> dict[str, pd.Timestamp]:
    """Each rainfall station's latest 15-minute total's time, by station reference. One request."""
    r = httpx.get(f"{config.EA_FLOOD_MONITORING}/data/readings", params={"latest": "", "parameter": "rainfall", "_limit": 5000},
                  headers=config.EA_HEADERS, timeout=timeout)
    r.raise_for_status()
    return parse(r.json().get("items") or [])


def parse(items: list[dict]) -> dict[str, pd.Timestamp]:
    out: dict[str, pd.Timestamp] = {}
    for x in items:
        measure = str(x.get("measure") or "").rsplit("/", 1)[-1]
        if "-rainfall-" not in measure or not measure.endswith("-t-15_min-mm") or not x.get("dateTime"):
            continue
        ref, t = measure.split("-rainfall-")[0], pd.Timestamp(x["dateTime"]).tz_convert("UTC")
        if ref not in out or t > out[ref]:
            out[ref] = t
    return out


def rows_for(now: pd.Timestamp, feed: dict[str, pd.Timestamp], version: str | None) -> list[tuple]:
    now = pd.Timestamp(now).tz_convert(TZ)
    rows = []
    for station, ref in gauges():
        t = feed.get(ref) if ref else None
        state = "no reference" if not ref else "not in feed" if t is None else "ok"
        lag = None if t is None else round((now - t).total_seconds() / 60, 1)
        rows.append((now, now.date(), station, ref or None, t, lag, state, version))
    return rows


def log_day(now, version: str | None = None, path=None, fetch=latest) -> dict:
    """Append today's rows to the state database if none are there yet. Returns the build's health entry. Never
    raises, and asks the API nothing before 06:00, after UNTIL, or once the day is logged."""
    from dipcast.forecast_log import _LOCK, _conn, append_rows
    local = pd.Timestamp(now).tz_convert(TZ)
    if local.date() > UNTIL:
        return {"state": "ended", "rows": 0}
    if local.hour < FIRST_HOUR:
        return {"state": "before 06:00", "rows": 0}
    try:
        with _LOCK:
            con = _conn(path)
            try:
                con.execute(f"""
                    CREATE TABLE IF NOT EXISTS {TABLE} (
                        issued_at TIMESTAMPTZ, issue_day DATE, station VARCHAR, ref VARCHAR, latest_at TIMESTAMPTZ,
                        lag_min DOUBLE, state VARCHAR, version VARCHAR)""")
                if con.execute(f"SELECT count(*) FROM {TABLE} WHERE issue_day = ?", [local.date()]).fetchone()[0]:
                    return {"state": "done today", "rows": 0}
                rows = rows_for(local, fetch(), version)
                append_rows(con, TABLE, COLUMNS, rows)
            finally:
                con.close()
        ok = [r[5] for r in rows if r[6] == "ok"]
        return {"state": "ok", "rows": len(rows), "in_feed": len(ok),
                "median_lag_min": None if not ok else float(pd.Series(ok).median())}
    except Exception as e:  # noqa: BLE001 - a log must never fail the build
        log.warning("gauge feed delay log failed: %s", e)
        return {"state": "error", "rows": 0, "error": str(e) or type(e).__name__}
