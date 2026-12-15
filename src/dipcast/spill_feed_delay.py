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

An event is new only if its time, to the minute, is later than the latest event time SwimSignal has seen for that
overflow at any poll (status start, latest event start, latest event end). That time is kept in the state table
KNOWN_TABLE across polls, not only in the previous snapshot: a feed that rolls back to an old event and then restores
the newer one would otherwise log the newer one twice (Ethan's review of PR 1021: 21:04 seen at 21:05, 28 November at
21:30, 21:04 again at 22:00). Two kinds of feed change are therefore not events and
are counted in the poll's health instead (`not_new`):

* "precision": the same time re-published with different sub-second digits. United Utilities, South West Water,
  Wessex Water, Northumbrian Water and Yorkshire Water switch between whole seconds and milliseconds from poll to
  poll (UUP00116 started 21:06:22.879 at the 21:31 poll and 21:06:22.000 at the 21:52 poll on 15 Dec 2026). replay.py
  already keys events by the minute for the same reason.
* "older": a time no later than the latest one already seen: the feed rolled its latest event back to an
  earlier one, restored one it had rolled back, (WXW00906 on 15 Dec 2026: 21:04 that day, then 28 November) or exposed an old event (UUP00085: an end on
  1 January 2025). That is a revision of history, not a late report.

The first poll of version 1 (table log_spill_feed_delay_v1, 15 Dec 2026 21:52 UTC) logged 539 rows; 480 were these
two kinds, which put United Utilities' median at 12.5 days. Version 2 starts a new table rather than rewrite that one.
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from dipcast import config

log = logging.getLogger(__name__)

TABLE = "log_spill_feed_delay_v2"
PREVIOUS_TABLE = "log_spill_feed_delay_v1"
KNOWN_TABLE = "spill_feed_known_v2"   # site_id, known_at: the latest event time seen at any poll, to the minute
FUTURE_SLACK = pd.Timedelta(hours=1)  # a time this far past its poll is a feed error: it never raises the known time   # superseded 15 Dec 2026: counted re-published times as events
COLUMNS = ("fetched_at", "prev_fetched_at", "site_id", "company", "change", "event_at", "last_updated", "seen_lag_min",
           "stamp_lag_min", "prev_lag_min", "missed_by_prev_poll")


def _t(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, utc=True, errors="coerce")


def _event_times(df: pd.DataFrame) -> list[pd.Series]:
    return [_t(df[c]) if c in df else pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
            for c in ("status_start", "latest_event_start", "latest_event_end")]


def latest_known(poll: pd.DataFrame, previous: pd.DataFrame | None, known: pd.Series | None) -> pd.Series:
    """Each overflow's latest event time seen at any poll, to the minute: `known` (site_id to time) raised by what
    `previous` and `poll` read. Carried rows (status -3) read nothing new, and a time over FUTURE_SLACK past its own
    poll is ignored, so one bad future time cannot hide every later event."""
    parts = [known.dropna()] if known is not None and len(known) else []
    for df in (previous, poll):
        if df is None or df.empty:
            continue
        df = df[pd.to_numeric(df["status"], errors="coerce").isin([0, 1])]
        fetched = _t(df["fetched_at"])
        t = pd.concat([x.where(x <= fetched + FUTURE_SLACK) for x in _event_times(df)], axis=1).max(axis=1)
        parts.append(pd.Series(_t(t).dt.floor("min").to_numpy(), index=df["site_id"].to_numpy()).dropna())
    if not parts:
        return pd.Series(dtype="datetime64[ns, UTC]")
    return _t(pd.concat(parts)).groupby(level=0).max()


def changes(poll: pd.DataFrame, previous: pd.DataFrame | None, known: pd.Series | None = None) -> pd.DataFrame:
    """The events new in `poll` (fetch_live's rows) against `previous` (the last snapshot), one row each. `known`
    (site_id to time, from KNOWN_TABLE) holds the latest event time seen at earlier polls."""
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
    p_event = _t(sid.map(prev["latest_event_start"])) if "latest_event_start" in prev else pd.Series(pd.NaT, index=sid.index)
    k_prev = known.reindex(sid.to_numpy()).set_axis(sid.index) if known is not None and len(known) else \
        pd.Series(pd.NaT, index=sid.index)
    p_known = _t(pd.concat([p_start, _t(p_event), p_end, _t(k_prev)], axis=1).max(axis=1)).dt.floor("min")
    status = pd.to_numeric(cur["status"], errors="coerce")
    start = _t(cur["status_start"]).fillna(_t(cur["latest_event_start"]))
    end = _t(cur["latest_event_end"])
    was = sid.map(prev_status)
    later = lambda t: t.notna() & (p_known.isna() | (t.dt.floor("min") > p_known))   # noqa: E731
    changed = lambda t, p: t.notna() & (t != p.fillna(pd.Timestamp(0, tz="UTC")))   # noqa: E731
    new_start = (status == 1) & later(start)
    new_stop = later(end)
    d_start, d_end = (status == 1) & changed(start, p_start), changed(end, p_end)
    raw = ((status == 1) & (was != 1) & start.notna()) | d_start | d_end
    same_min = lambda t, p: t.notna() & p.notna() & (t.dt.floor("min") == p.dt.floor("min"))   # noqa: E731
    precision = raw & ~new_start & ~new_stop & (d_start | d_end) & (~d_start | same_min(start, p_start)) & \
        (~d_end | same_min(end, p_end))
    not_new = {"precision": int(precision.sum()), "older": int((raw & ~new_start & ~new_stop & ~precision).sum())}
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
        out = pd.DataFrame(columns=COLUMNS)
        out.attrs["not_new"] = not_new
        return out
    out = pd.concat(frames, ignore_index=True)
    mins = lambda a, b: (a - b).dt.total_seconds() / 60   # noqa: E731
    out["seen_lag_min"] = mins(out["fetched_at"], out["event_at"]).round(1)
    out["stamp_lag_min"] = mins(out["last_updated"], out["event_at"]).round(1)
    missed = out["prev_fetched_at"].notna() & (out["event_at"] <= out["prev_fetched_at"])
    out["prev_lag_min"] = mins(out["prev_fetched_at"], out["event_at"]).where(missed).round(1)
    out["missed_by_prev_poll"] = missed
    out = out[list(COLUMNS)]
    out.attrs["not_new"] = not_new
    return out


def log_poll(poll: pd.DataFrame, previous: pd.DataFrame | None, path=None) -> dict:
    """Append this poll's new events to TABLE in the state database and raise each overflow's latest known event
    time in KNOWN_TABLE. Never raises."""
    try:
        from dipcast.forecast_log import _LOCK, _conn, append_rows
        with _LOCK:
            con = _conn(path)
            try:
                con.execute(f"CREATE TABLE IF NOT EXISTS {KNOWN_TABLE} (site_id VARCHAR, known_at TIMESTAMPTZ)")
                k = con.execute(f"SELECT site_id, epoch_ms(known_at) FROM {KNOWN_TABLE}").fetchall()
                known = pd.Series(pd.to_datetime([r[1] for r in k], unit="ms", utc=True), index=[r[0] for r in k],
                                  dtype="datetime64[ns, UTC]")
                rows = changes(poll, previous, known)
                not_new = rows.attrs.get("not_new", {"precision": 0, "older": 0})
                if len(rows):
                    con.execute(f"""CREATE TABLE IF NOT EXISTS {TABLE} (
                        fetched_at TIMESTAMPTZ, prev_fetched_at TIMESTAMPTZ, site_id VARCHAR, company VARCHAR,
                        change VARCHAR, event_at TIMESTAMPTZ, last_updated TIMESTAMPTZ, seen_lag_min DOUBLE,
                        stamp_lag_min DOUBLE, prev_lag_min DOUBLE, missed_by_prev_poll BOOLEAN)""")
                    vals = [tuple(None if (not isinstance(v, bool | np.bool_) and pd.isna(v)) else
                                  (bool(v) if isinstance(v, bool | np.bool_) else v) for v in r)
                            for r in rows.itertuples(index=False)]
                    append_rows(con, TABLE, COLUMNS, vals)
                kn = latest_known(poll, previous, known)
                if len(kn):
                    df = pd.DataFrame({"site_id": kn.index.astype(str), "known_at": kn.to_numpy()})
                    con.register("known_df", df)
                    con.execute("BEGIN")
                    con.execute(f"DELETE FROM {KNOWN_TABLE}")
                    con.execute(f"INSERT INTO {KNOWN_TABLE} SELECT site_id, known_at FROM known_df")
                    con.execute("COMMIT")
                    con.unregister("known_df")
            finally:
                con.close()
        out = {"state": "ok", "rows": len(rows), "not_new": not_new, "known_overflows": int(len(kn))}
        if len(rows):
            out["median_seen_lag_min"] = float(rows["seen_lag_min"].median())
        return out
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
