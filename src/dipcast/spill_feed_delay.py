"""How late the live spill feeds report a spill starting or stopping (docs/VERIFICATION-ARCHIVE-2026-12.md, "Spill feed
delays"). A log, not a forecast: nothing here reaches the site.

Any model that uses observed discharge history at issue time (the plan's "actual discharge history" features) has to
use it with the delay a build really sees. The feeds give an event's own time (StatusStart, LatestEventEnd) and some
give a record's LastUpdated stamp; SwimSignal sees an event at the first poll whose snapshot holds it. Each poll,
log_poll() compares the poll with the previous snapshot (live_latest.parquet, read before save_live replaces it) and
writes one row for each event that is new in this poll:

* change: "start" (the overflow is discharging with a status start the previous snapshot did not have) or "stop" (a
  latest event end the previous snapshot did not have).
* event_at: the event's own time from the feed. last_updated: the record's stamp, where the company gives one.
* fetched_at: this poll, when SwimSignal first saw the event. prev_fetched_at: the poll before it for that overflow.
* seen_lag_min: fetched_at minus event_at, the delay a build had. It includes the wait for the next poll, so it is
  an upper bound on the feed's own delay.
* missed_by_prev_poll: the event had already happened at the previous poll but was not in the feed then, so the
  feed itself was at least prev_fetched_at minus event_at late (prev_lag_min).

An overflow not in the previous snapshot (its first poll, or a feed that came back) gives no row: nothing says when it
changed. Rows for a carried-forward overflow (its company's feed down) are not written, as nothing new was read.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

TABLE = "log_spill_feed_delay_v1"
COLUMNS = ("fetched_at", "prev_fetched_at", "site_id", "company", "change", "event_at", "last_updated", "seen_lag_min",
           "stamp_lag_min", "prev_lag_min", "missed_by_prev_poll")


def _t(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, utc=True, errors="coerce")


def changes(poll: pd.DataFrame, previous: pd.DataFrame | None) -> pd.DataFrame:
    """The events new in `poll` (fetch_live's rows) against `previous` (the last snapshot), one row each."""
    if previous is None or previous.empty or poll.empty:
        return pd.DataFrame(columns=COLUMNS)
    prev = previous.drop_duplicates("site_id", keep="last").set_index("site_id")
    prev_status = pd.to_numeric(prev["status"], errors="coerce")
    if "last_status" in prev:   # a carried row (feed down) keeps what the last poll that read it saw
        prev_status = prev_status.where(prev_status != -3, pd.to_numeric(prev["last_status"], errors="coerce"))
    cur = poll[poll["site_id"].isin(prev.index) & pd.to_numeric(poll["status"], errors="coerce").isin([0, 1])].copy()
    if cur.empty:
        return pd.DataFrame(columns=COLUMNS)
    sid = cur["site_id"]
    p_start, p_end = _t(sid.map(prev["status_start"])), _t(sid.map(prev["latest_event_end"]))
    p_fetched = _t(sid.map(prev["fetched_at"]))
    status = pd.to_numeric(cur["status"], errors="coerce")
    start = _t(cur["status_start"]).fillna(_t(cur["latest_event_start"]))
    end = _t(cur["latest_event_end"])
    was = sid.map(prev_status)
    new_start = (status == 1) & start.notna() & ((was != 1) | (start != p_start.fillna(pd.Timestamp(0, tz="UTC"))))
    new_stop = end.notna() & (end != p_end.fillna(pd.Timestamp(0, tz="UTC")))
    fetched = _t(cur["fetched_at"])
    stamp = _t(cur["last_updated"]) if "last_updated" in cur else pd.Series(pd.NaT, index=cur.index, dtype="datetime64[ns, UTC]")
    frames = []
    for kind, mask, at in (("start", new_start, start), ("stop", new_stop, end)):
        if not mask.any():
            continue
        f = pd.DataFrame({"fetched_at": fetched[mask], "prev_fetched_at": p_fetched[mask], "site_id": sid[mask],
                          "company": cur.loc[mask, "company"], "change": kind, "event_at": at[mask],
                          "last_updated": stamp[mask]})
        frames.append(f)
    if not frames:
        return pd.DataFrame(columns=COLUMNS)
    out = pd.concat(frames, ignore_index=True)
    mins = lambda a, b: (a - b).dt.total_seconds() / 60   # noqa: E731
    out["seen_lag_min"] = mins(out["fetched_at"], out["event_at"]).round(1)
    out["stamp_lag_min"] = mins(out["last_updated"], out["event_at"]).round(1)
    missed = out["prev_fetched_at"].notna() & (out["event_at"] <= out["prev_fetched_at"])
    out["prev_lag_min"] = mins(out["prev_fetched_at"], out["event_at"]).where(missed).round(1)
    out["missed_by_prev_poll"] = missed
    return out[list(COLUMNS)]


def log_poll(poll: pd.DataFrame, previous: pd.DataFrame | None, path=None) -> dict:
    """Append this poll's new events to TABLE in the state database. Never raises."""
    try:
        rows = changes(poll, previous)
        if rows.empty:
            return {"state": "ok", "rows": 0}
        from dipcast.forecast_log import _LOCK, _conn, append_rows
        with _LOCK:
            con = _conn(path)
            try:
                con.execute(f"""CREATE TABLE IF NOT EXISTS {TABLE} (
                    fetched_at TIMESTAMPTZ, prev_fetched_at TIMESTAMPTZ, site_id VARCHAR, company VARCHAR, change VARCHAR,
                    event_at TIMESTAMPTZ, last_updated TIMESTAMPTZ, seen_lag_min DOUBLE, stamp_lag_min DOUBLE,
                    prev_lag_min DOUBLE, missed_by_prev_poll BOOLEAN)""")
                vals = [tuple(None if (not isinstance(v, bool | np.bool_) and pd.isna(v)) else
                              (bool(v) if isinstance(v, bool | np.bool_) else v) for v in r)
                        for r in rows.itertuples(index=False)]
                append_rows(con, TABLE, COLUMNS, vals)
            finally:
                con.close()
        return {"state": "ok", "rows": len(rows), "median_seen_lag_min": float(rows["seen_lag_min"].median())}
    except Exception as e:  # noqa: BLE001 - a log must never stop the poll
        log.warning("spill feed delay log failed: %s", e)
        return {"state": "error", "rows": 0, "error": str(e) or type(e).__name__}


def previous_snapshot() -> pd.DataFrame | None:
    """The snapshot save_live is about to replace, or None."""
    p = config.state_read("live_latest.parquet")
    return pd.read_parquet(p) if p.exists() else None


def summary(path=None) -> dict:
    """By company and change: events, the median and 90th percentile delay a build saw, and how often the previous
    poll missed an event that had already happened. For the verification report; reads the log only."""
    from dipcast.forecast_log import _LOCK, _conn
    with _LOCK:
        con = _conn(path)
        try:
            if not con.execute("SELECT count(*) FROM information_schema.tables WHERE table_name = ?", [TABLE]).fetchall()[0][0]:
                return {"rows": 0}
            df = con.execute(f"SELECT company, change, seen_lag_min, stamp_lag_min, prev_lag_min, missed_by_prev_poll "
                             f"FROM {TABLE}").df()
        finally:
            con.close()
    out = {"rows": len(df), "rule": "seen lag = poll that first held the event minus the event's own time", "by": []}
    for (c, k), g in df.groupby(["company", "change"]):
        out["by"].append({"company": c, "change": k, "n": len(g),
                          "seen_lag_median_min": float(g["seen_lag_min"].median()),
                          "seen_lag_p90_min": float(g["seen_lag_min"].quantile(0.9)),
                          "stamp_lag_median_min": None if g["stamp_lag_min"].isna().all() else float(g["stamp_lag_min"].median()),
                          "missed_by_prev_poll_share": float(g["missed_by_prev_poll"].mean())})
    return out
