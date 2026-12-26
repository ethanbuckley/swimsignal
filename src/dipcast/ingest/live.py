"""Pull the current status of every monitored storm overflow.

Each company feed is a snapshot: one row per overflow with its current status
and the start/end of its latest event. We keep the latest snapshot and append
every distinct (site, status, status_start) to a history file so that polling
over time accumulates an event log for companies that publish no history. A
feed that publishes no status start (South West Water's) keeps one row per
(site, status, local day polled) instead, so a discharge seen on one day is not
overwritten by the next day's.

A company whose feed fails, or returns no rows, keeps its last snapshot in
live_latest.parquet with status FEED_DOWN, the time of that snapshot in
`feed_down_since` and the status it had then in `last_status`, so the map says the
feed is down rather than that its overflows have no live feed, and a spill running
when it went down still counts. Only fresh rows reach the history, the coverage
file and the poll log.

A company whose read returns far fewer rows than its feed usually holds (a short
read: a layer read while it is being rewritten) is read again. Any overflows still
missing keep their last snapshot as FEED_DOWN in the same way, rather than reading
as "not in the company's live feed".

Each overflow also gets a data state (data_states): whether its status can be
taken as current, so that a frozen feed, or a record that has stopped updating in a
feed that has not (frozen_records), never reads as "not discharging".
"""

from __future__ import annotations

import logging
import time

import numpy as np
import pandas as pd

from dipcast import config
from dipcast.arcgis import count, fetch_all, layer_edit_time
from dipcast.ingest.common import to_utc, write_parquet

log = logging.getLogger(__name__)

COLS = [
    "site_id", "company", "status", "status_start", "latest_event_start",
    "latest_event_end", "lat", "lon", "receiving_watercourse", "last_updated", "fetched_at",
    "layer_edited_at",
]
# What the nine live layers carry, from each layer's own description (`<layer>?f=json`, read once
# each at 00:29 BST on 4 Oct 2026, no data query; the README's live-feed table has it company by
# company). Every one is the National Storm Overflow Hub's schema and nothing else: the ten fields
# below and an object id. Status is a coded value in all nine: 1 "Start" (discharging), 0 "Stop"
# (not discharging), -1 "Offline" (the monitor is not reporting). South West Water's layer spells
# every field but Id in camelCase (status, statusStart, lastUpdated, ...), which hub_names maps.
# No layer has a field for a record's validation or verification, a dry-weather spill or a high
# river: where a company shows such a flag, it is not in these feeds, so data_states cannot say it.
RENAME = {
    "Id": "site_id", "Company": "company", "Status": "status", "StatusStart": "status_start",
    "LatestEventStart": "latest_event_start", "LatestEventEnd": "latest_event_end",
    "Latitude": "lat", "Longitude": "lon", "ReceivingWaterCourse": "receiving_watercourse",
    "LastUpdated": "last_updated",
}


def hub_names(df: pd.DataFrame) -> pd.DataFrame:
    """Field names in the hub's spelling, whatever their case: South West Water spells statusStart,
    latestEventStart, latestEventEnd, lastUpdated, receivingWaterCourse, latitude and longitude so.
    A name already in the hub's spelling is left alone."""
    want = {k.lower(): k for k in RENAME}
    return df.rename(columns={c: want[c.lower()] for c in df.columns
                              if c.lower() in want and c != want[c.lower()] and want[c.lower()] not in df.columns})


def _layer_edited_at(company: str, url: str) -> pd.Timestamp:
    """The layer's last data edit (arcgis.layer_edit_time), or NaT if it cannot be read."""
    try:
        ms = layer_edit_time(url)
    except Exception as e:  # noqa: BLE001 - optional: without it the feed reads as stale, never as current
        log.warning("%s: layer edit time unavailable: %s", company, e)
        return pd.NaT
    return pd.NaT if ms is None else pd.Timestamp(int(ms), unit="ms", tz="UTC")


# A short read: a read with fewer than SHORT_READ_SHARE of the rows the company's feed usually
# holds (expected_rows). Yorkshire Water's layer is rewritten whole on each refresh, and a read
# during a rewrite can come back as one consistent but partial page: 1,000 of its 2,179 rows at
# 20:18 UTC on 16 Sep 2026, and 1,179 at 13:48 UTC on 6 Oct. That build marked 1,000 overflows as
# "not in the company's live feed", although every one was in the feed before and after. fetch_all's
# torn-read check cannot see this: there is no repeated id, and often only one page.
SHORT_READ_SHARE = 0.9
SHORT_READ_ATTEMPTS = 3      # reads in all, the first one included
SHORT_READ_WAIT_S = 10.0     # pause before the second read; twice as long before the third
SHORT_READ_PAGE = 1000       # rows a request in one last read, made only when the layer counts more rows than came
EXPECTED_FROM_POLLS = 10     # expected_rows: the median over this many recent polls that returned rows


def expected_rows(poll_log: pd.DataFrame | None = None) -> dict[str, float]:
    """Per company, how many rows its feed usually returns: the median over its last
    EXPECTED_FROM_POLLS polls that returned any (poll_log.parquet, read from the state when not
    given). It is a median, so one short read does not lower it, and a feed that really shrinks
    moves it within a few polls. Empty without a poll log."""
    if poll_log is None:
        p = config.state_read(POLL_LOG_FILE)
        if not p.exists():
            return {}
        poll_log = pd.read_parquet(p)
    pl = poll_log[poll_log["n_rows"] > 0].sort_values("fetched_at", kind="stable")
    return {str(c): float(g["n_rows"].tail(EXPECTED_FROM_POLLS).median()) for c, g in pl.groupby("company")}


def is_short(n_rows: int, company: str, expected: dict[str, float] | None) -> bool:
    """Whether `n_rows` (more than none) is a short read for `company` (SHORT_READ_SHARE)."""
    want = (expected or {}).get(company)
    return bool(want) and 0 < n_rows < SHORT_READ_SHARE * want


def _n_ids(rows: list[dict]) -> int:
    return len({r.get("Id") for r in rows})


def _read_feed(company: str, url: str, expected: dict[str, float] | None) -> list[dict]:
    """One company's rows (fetch_all, which re-reads a torn multi-page read). A short read is
    read again after a pause, up to SHORT_READ_ATTEMPTS reads in all, then once in smaller pages
    if the layer counts more rows than came, and the read with the most overflows is kept. Overflows still
    missing are carried as feed down (carry_forward)."""
    rows = fetch_all(url, geometry=True, key="Id")
    for attempt in range(2, SHORT_READ_ATTEMPTS + 1):
        if not is_short(_n_ids(rows), company, expected):
            return rows
        log.warning("%s: %d overflows where its feed usually has %d; a short read, reading again (read %d of %d)",
                    company, _n_ids(rows), expected[company], attempt, SHORT_READ_ATTEMPTS)
        time.sleep(SHORT_READ_WAIT_S * (attempt - 1))
        try:
            again = fetch_all(url, geometry=True, key="Id")
        except Exception as e:  # noqa: BLE001 - the short read is still better than none
            log.warning("%s: read %d failed: %s", company, attempt, e)
            continue
        if _n_ids(again) > _n_ids(rows):
            rows = again
    reads, more, said = SHORT_READ_ATTEMPTS, False, ""
    if is_short(_n_ids(rows), company, expected):
        more, said = _layer_count_says(url, len(rows))
    if more:
        # One more read in pages of SHORT_READ_PAGE, a different request. On 23 Dec 2026 South West Water's layer
        # answered 1,000 rows three times and counted 1,342 within the same second as the third, so asking the same
        # thing again did not help. Whether the answer was a stored copy or a page cut short without
        # exceededTransferLimit is not known; a smaller page should get past either.
        reads += 1
        try:
            paged = fetch_all(url, geometry=True, key="Id", page=SHORT_READ_PAGE)
        except Exception as e:  # noqa: BLE001 - the short read is still better than none
            log.warning("%s: the read in pages of %d failed: %s", company, SHORT_READ_PAGE, e)
            paged = []
        if _n_ids(paged) > _n_ids(rows):
            log.warning("%s: %d overflows in pages of %d, where one request gave %d. %s",
                        company, _n_ids(paged), SHORT_READ_PAGE, _n_ids(rows), said)
            rows = paged
    if is_short(_n_ids(rows), company, expected):
        log.warning("%s: still short after %d reads (%d of about %d); the missing overflows keep their last "
                    "snapshot, marked feed down. %s", company, reads, _n_ids(rows), expected[company],
                    said)
    return rows


def _layer_count_says(url: str, n_read: int) -> tuple[bool, str]:
    """For the still-short warning: the layer's own row count (arcgis.count, one small request) against
    the rows read. The same number means the layer itself held that few rows; more means the read
    missed rows or the layer filled up between the two requests. Without it a short read cannot be
    told apart afterwards: South West Water's read of 29 Nov 2026 21:50 UTC kept 1,000 of its usual
    1,342 rows, and 54 minutes later the layer counted 1,342 and one query returned them all
    (docs/LIVE-FEED-PAGING-2026-11.md). Whether it counts more comes first: then the feed
    is read once more in smaller pages (_read_feed)."""
    try:
        n = count(url)
    except Exception as e:  # noqa: BLE001 - a diagnostic only
        return False, f"The layer's own count could not be read ({e})."
    if n > n_read:
        return True, (f"Asked just after the last read, the layer counts {n} rows, {n - n_read} more than were read: "
                "the read missed rows, or the layer filled up in between.")
    return False, f"Asked just after the last read, the layer counts {n} rows itself: the feed held that few."


def fetch_live(companies: dict[str, str] | None = None, expected: dict[str, float] | None = None) -> pd.DataFrame:
    """This poll's rows from every company feed. `expected` (expected_rows) turns on the
    short-read check; without it each feed is read once."""
    feeds = companies or config.LIVE_FEEDS
    frames = []
    for company, url in feeds.items():
        try:
            rows = _read_feed(company, url, expected)
        except Exception as e:  # noqa: BLE001 - one dead feed must not kill the poll
            log.error("live feed failed for %s: %s", company, e)
            continue
        df = hub_names(pd.DataFrame(rows)).rename(columns=RENAME)
        df["company"] = company
        # A layer whose records carry no stamp at all: its own last edit is the only evidence the
        # feed is current, read for data_states (one more small request). The coverage file and the
        # scorer do not use it (coverage_rows says why).
        if "last_updated" not in df or df["last_updated"].isna().all():
            df["layer_edited_at"] = _layer_edited_at(company, url)
        # Some feeds (South West Water) carry location only as geometry.
        for col, geo in (("lat", "_y"), ("lon", "_x")):
            if col not in df:
                df[col] = np.nan
            if geo in df:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(df[geo])
        frames.append(df)
        log.info("%s: %d overflows", company, len(df))
    if not frames:
        return pd.DataFrame(columns=COLS)
    df = pd.concat(frames, ignore_index=True)
    for c in ["status_start", "latest_event_start", "latest_event_end", "last_updated"]:
        df[c] = to_utc(df[c]) if c in df else pd.NaT
    df["status"] = pd.to_numeric(df["status"], errors="coerce").fillna(-1).astype(int)
    df["fetched_at"] = pd.Timestamp.now(tz="UTC")
    df["layer_edited_at"] = (pd.to_datetime(df["layer_edited_at"], utc=True) if "layer_edited_at" in df
                             else pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]"))
    df = df.dropna(subset=["lat", "lon"])
    return one_row_per_site(df[COLS])


def one_row_per_site(df: pd.DataFrame) -> pd.DataFrame:
    """The snapshot with one row per site_id, the most recently updated. A feed can
    list an overflow twice (Anglian Water's AWS00528 on 3 Oct 2026, both rows the same),
    and a torn read that fetch_all could not repair repeats rows. Every reader treats
    site_id as a key: a repeated row is counted twice in coverage, and one upstream of a spot
    failed its forecast with "Index contains duplicate entries, cannot reshape"."""
    dup = df["site_id"].duplicated(keep=False)
    if not dup.any():
        return df
    for c, n in df.loc[dup, "company"].value_counts().items():
        log.warning("%s: %d rows share a site_id with another; keeping the most recently updated", c, n)
    order = df["last_updated"].sort_values(na_position="first", kind="stable").index if "last_updated" in df else df.index
    return df.loc[order].drop_duplicates("site_id", keep="last").sort_index()


LOCAL_TZ = "Europe/London"
COVERAGE_FILE = "live_coverage.parquet"
POLL_LOG_FILE = "poll_log.parquet"
SLOTS_PER_DAY = 48          # half-hour slots; the site polls every 30 min
FEED_CURRENT_H = 6.0        # a feed whose freshest LastUpdated is older than this, or that has none, is stale
FEED_DOWN = -3              # status of a carried-forward row: the company's feed failed this poll
COVERAGE_COLS = ["site_id", "day", "n_known", "n_unknown", "n_stale", "slots"]


def feed_age_hours(df: pd.DataFrame) -> pd.Series:
    """Per company, the age of the freshest `last_updated` in this poll. Six companies
    stamp every record on every refresh (age under an hour); Northumbrian and Southern
    stamp a record only when it changes; South West Water publishes no stamp (NaN).
    A successful HTTP response is not evidence the feed is current; this is, so a
    NaN age is treated as not current (see coverage_rows)."""
    if df.empty or "last_updated" not in df:
        return pd.Series(dtype=float)
    age = (pd.to_datetime(df["fetched_at"], utc=True) - pd.to_datetime(df["last_updated"], utc=True)).dt.total_seconds() / 3600
    return age.groupby(df["company"]).min()


# Records that stop updating in a feed that does. The company test above looks at a
# feed's freshest stamp, so one record can stop updating while the rest of its feed goes on, and it
# read as "not discharging" for months: Wessex Water's WSX10153 last stamped on 22 Jul 2025 and
# WXW00014 on 31 Mar 2026, both counted at spots and scored as dry days. A record's own stamp says
# whether it is current only where the company stamps every record on every refresh. Northumbrian
# and Southern stamp a record only when it changes, so there an old stamp is a quiet overflow, and
# their records keep the company test alone.
#
# The rule: a company stamps every record when at least EVERY_RECORD_SHARE of its records in the
# poll carry a stamp from the STAMPED_WITHIN_H before it. In the poll of 11 Oct 2026 18:16 UTC that
# share was 99.4-100% at Severn Trent, Thames, United Utilities, Wessex and Yorkshire, 98.5% at
# Anglian (22 records with no stamp), 97.9% at South West Water, 1.4% at Northumbrian and 0.3% at
# Southern. In such a company a record whose own stamp is missing or older than FEED_CURRENT_H is
# stale. The share is decided poll by poll from the poll's own rows. A company whose share falls
# between half and EVERY_RECORD_SHARE is logged: it may be either kind (many records frozen, or a
# stamp-on-change feed in a storm), and it is read as stamp-on-change.
STAMPED_WITHIN_H = 24.0
EVERY_RECORD_SHARE = 0.95


def _stamp_age_h(df: pd.DataFrame) -> pd.Series:
    """Hours from each record's own stamp to its poll; NaN where it has no stamp."""
    if "last_updated" not in df or "fetched_at" not in df:
        return pd.Series(np.nan, index=df.index)
    return (pd.to_datetime(df["fetched_at"], utc=True) - pd.to_datetime(df["last_updated"], utc=True)).dt.total_seconds() / 3600


def stamps_every_record(poll: pd.DataFrame) -> pd.Series:
    """Per company in `poll` (one poll's rows), whether it stamps every record (rule above)."""
    if poll.empty:
        return pd.Series(dtype=bool)
    share = _stamp_age_h(poll).le(STAMPED_WITHIN_H).groupby(poll["company"]).mean()
    for c, s in share[(share >= 0.5) & (share < EVERY_RECORD_SHARE)].items():
        log.warning("%s: %.1f%% of its records stamped within %g h of the poll; read as a feed that stamps a record "
                    "only when it changes", c, 100 * s, STAMPED_WITHIN_H)
    return share >= EVERY_RECORD_SHARE


def frozen_records(poll: pd.DataFrame, every: pd.Series | None = None) -> pd.Series:
    """True for each row of `poll` (one poll's rows) whose company stamps every record and whose own
    stamp is missing or older than FEED_CURRENT_H: the record has stopped updating, whatever its feed
    does. False elsewhere, and on every row of a table without stamps or poll times."""
    if poll.empty or "last_updated" not in poll or "fetched_at" not in poll:
        return pd.Series(False, index=poll.index, dtype=bool)
    every = poll["company"].map(stamps_every_record(poll) if every is None else every).eq(True)
    return every & ~_stamp_age_h(poll).le(FEED_CURRENT_H)


# An overflow's data state (data_states). Kept beside `status`, which keeps its numbers.
LIVE, STALE, OFFLINE, NO_FEED = "live", "stale", "offline", "no_feed"


def feed_updated_at(df: pd.DataFrame) -> pd.Series:
    """Per company, when its feed last updated as far as these rows (one poll that answered) show:
    the freshest record stamp, or, for a company whose records carry none, the layer's own last
    edit (`layer_edited_at`). NaT where neither is known."""
    if df.empty:
        return pd.Series(dtype="datetime64[ns, UTC]")
    stamp = pd.to_datetime(df["last_updated"], utc=True).groupby(df["company"]).max()
    if "layer_edited_at" in df:
        stamp = stamp.fillna(pd.to_datetime(df["layer_edited_at"], utc=True).groupby(df["company"]).max())
    return stamp


def data_states(ov: pd.DataFrame) -> pd.DataFrame:
    """`data_state` and `feed_updated_at` for each row of the overflow table (overflows.py):

      live      a status (1 or 0) from a feed that updated within FEED_CURRENT_H of the poll
      stale     a status from a feed that did not, or that gives no time at all: the reading may
                be frozen, so its "not discharging" says nothing about now
      offline   no status: the monitor is offline (-1), the company's feed did not answer the poll
                (-3, carry_forward), or the overflow is missing from the live feed of a company
                that has one (-2)
      no_feed   its company has no live feed SwimSignal reads (-2; Dwr Cymru Welsh Water's overflows)

    Current is the test coverage_rows applies, a company's freshest record stamp under
    FEED_CURRENT_H old, so a poll the scorer counts as stale is stale here too. One addition: a
    company whose records carry no stamp at all is current when its layer was last written within
    FEED_CURRENT_H (`layer_edited_at`). That is enough to say what the feed shows now; it is not
    enough to say a day had no spill, so the scorer does not take it. `feed_updated_at` is the
    company's feed time (feed_updated_at) on every row with a status from this poll (1, 0, -1).

    A record that has stopped updating in a feed that has not (frozen_records) is stale too, with
    `record_stale` True and its own stamp, or NaT, as `feed_updated_at`: the page then says when that
    record last updated, not when its feed did. A table without the poll's times (a test's) gets its
    states from the status alone.

    `feed_on_change`: the company stamps its records, but only when one changes: some of
    them, and under EVERY_RECORD_SHARE, stamped within the day. Its feed time is then its last change anywhere, and a
    quiet spell reads as a stale feed: Southern Water's was over six hours old at 20 of 173 polls from
    28 Sep to 11 Oct 2026. The layer's own last edit is the same time, and the services have no other
    layer or table, so nothing tells a quiet feed from a stopped one. The page says so (index.html, feedStale)."""
    out = pd.DataFrame(index=ov.index)
    if ov.empty:
        return out.assign(data_state=pd.Series(dtype=object), feed_updated_at=pd.Series(dtype="datetime64[ns, UTC]"),
                          record_stale=pd.Series(dtype=bool), feed_on_change=pd.Series(dtype=bool))
    status = ov["status"]
    known, polled = status.isin([0, 1]), status.isin([0, 1, -1])
    if {"fetched_at", "last_updated"} <= set(ov.columns):
        p = ov[polled]
        fetched = pd.to_datetime(p["fetched_at"], utc=True).groupby(p["company"]).max()
        updated = feed_updated_at(p)
        age_h = ((fetched - updated).dt.total_seconds() / 3600).reindex(fetched.index)
        feed_ok = ov["company"].map(age_h <= FEED_CURRENT_H).eq(True)   # a NaN age (no time) is not current
        every = stamps_every_record(p)
        # Some records stamped within the day, but not most: a feed that stamps on change. None at all is
        # not taken as one: an every-record feed that has frozen looks like that too (Wessex's records, say).
        share = _stamp_age_h(p).le(STAMPED_WITHIN_H).groupby(p["company"]).mean()
        on_change = ov["company"].map((share > 0) & (share < EVERY_RECORD_SHARE)).eq(True)
        frozen = known & feed_ok & frozen_records(p, every).reindex(ov.index, fill_value=False).astype(bool)
        current = feed_ok & ~frozen
        when = pd.to_datetime(ov["company"].map(updated), utc=True)
        when = when.where(~frozen, pd.to_datetime(ov["last_updated"], utc=True))
    else:
        current = pd.Series(True, index=ov.index)
        frozen = on_change = pd.Series(False, index=ov.index)
        when = pd.Series(pd.NaT, index=ov.index, dtype="datetime64[ns, UTC]")
    has_feed = ov["company"].isin(ov.loc[ov["has_live"].astype(bool), "company"]) if "has_live" in ov else status.ne(-2)
    out["data_state"] = np.select([known & current, known, status.ne(-2) | has_feed], [LIVE, STALE, OFFLINE], NO_FEED)
    out["feed_updated_at"] = when.where(polled)
    out["record_stale"] = frozen.astype(bool)
    out["feed_on_change"] = on_change.astype(bool)
    return out


def with_data_states(ov: pd.DataFrame) -> pd.DataFrame:
    """The table with `data_state` and `feed_updated_at`, worked out if it has none (a table cached
    before 4 Oct 2026, or a test's). One with no status at all is returned as it is."""
    if "data_state" in ov or "status" not in ov:
        return ov
    return pd.concat([ov.drop(columns=["feed_updated_at", "record_stale", "feed_on_change"], errors="ignore"), data_states(ov)], axis=1)


def coverage_rows(df: pd.DataFrame) -> pd.DataFrame:
    """One row per overflow for this poll: local day, whether the status was known
    (0 or 1) or unknown (offline, missing), whether the company's feed looked stale,
    and the half-hour slot as a bit in `slots`. OR-ing the slot bits over a day gives
    the distinct times the overflow was observed, from which the scorer derives the
    first and last observation and the longest gap; a repeated poll in the same slot
    adds nothing. A company with no `last_updated` at all (age NaN) gives no evidence
    that its feed is current, so its polls count as stale: South West Water's feed
    carries neither a record stamp nor event times, so a poll sees only what is
    discharging at that moment, and a day of such polls cannot support "no spill".
    The layer's own last edit (`layer_edited_at`) is not used here for the same reason:
    it says the snapshot is current, not what happened between polls. A record that has
    stopped updating in a feed that has not (frozen_records) is stale, as in data_states."""
    if df.empty:
        return pd.DataFrame(columns=COVERAGE_COLS)
    local = pd.to_datetime(df["fetched_at"], utc=True).dt.tz_convert(LOCAL_TZ)
    known = df["status"].isin([0, 1])
    age = df["company"].map(feed_age_hours(df))
    stale = known & (~(age <= FEED_CURRENT_H) | frozen_records(df))     # NaN (no stamp) is not current
    slot = (local.dt.hour * 2 + local.dt.minute // 30).astype(int)
    slots = np.where(known & ~stale, np.left_shift(np.int64(1), slot.to_numpy()), np.int64(0))
    return pd.DataFrame({"site_id": df["site_id"].astype(str).to_numpy(), "day": local.dt.date.to_numpy(),
                         "n_known": known.astype(int).to_numpy(), "n_unknown": (~known).astype(int).to_numpy(),
                         "n_stale": stale.astype(int).to_numpy(), "slots": slots})


def update_coverage(df: pd.DataFrame) -> pd.DataFrame:
    """Add this poll to live_coverage.parquet and return the merged table. Compact:
    one row per overflow per day, counts summed and slot bits OR-ed."""
    return merge_coverage(coverage_rows(df))


def merge_coverage(new: pd.DataFrame, name: str = COVERAGE_FILE) -> pd.DataFrame:
    """Add one poll's coverage rows (COVERAGE_COLS) to the state file `name` and return the merged
    table. Scottish Water's shadow poll keeps its own file this way (ingest.scottish_water)."""
    p = config.state_read(name)
    if p.exists():
        old = pd.read_parquet(p)
        old["day"] = pd.to_datetime(old["day"]).dt.date
        for c, dflt in (("n_stale", 0), ("slots", 0)):   # files from before 17 Sep 2026
            if c not in old:
                old[c] = dflt
        new = pd.concat([old[COVERAGE_COLS], new], ignore_index=True)
    new["slots"] = new["slots"].astype("int64")
    cov = new.groupby(["site_id", "day"], as_index=False).agg(
        n_known=("n_known", "sum"), n_unknown=("n_unknown", "sum"), n_stale=("n_stale", "sum"),
        slots=("slots", lambda s: int(np.bitwise_or.reduce(s.to_numpy(dtype="int64")))))
    cov["day"] = pd.to_datetime(cov["day"])
    write_parquet(cov, config.state_write(name))
    return cov


def log_poll(df: pd.DataFrame, feeds: dict[str, str] | None = None) -> None:
    """Append one row per company per poll: rows returned, how many had a known
    status, and the age of the freshest record. A company absent from a poll (feed
    failure) appears with zero rows, so feed outages are visible afterwards."""
    fetched = df["fetched_at"].iloc[0] if len(df) else pd.Timestamp.now(tz="UTC")
    companies = list((feeds or config.LIVE_FEEDS).keys())
    g = df.groupby("company") if len(df) else None
    ages = feed_age_hours(df)
    rows = []
    for c in companies:
        sub = g.get_group(c) if g is not None and c in g.groups else df.iloc[0:0]
        rows.append({"fetched_at": fetched, "company": c, "n_rows": len(sub),
                     "n_known": int(sub["status"].isin([0, 1]).sum()) if len(sub) else 0,
                     "feed_age_h": float(ages.get(c, np.nan))})
    new = pd.DataFrame(rows)
    p = config.state_read(POLL_LOG_FILE)
    if p.exists():
        new = pd.concat([pd.read_parquet(p), new], ignore_index=True)
    write_parquet(new, config.state_write(POLL_LOG_FILE))


def carry_forward(df: pd.DataFrame, previous: pd.DataFrame | None,
                  feeds: dict[str, str] | None = None, expected: dict[str, float] | None = None) -> pd.DataFrame:
    """This poll's rows plus, for each company that returned none, its rows from the
    previous snapshot with status FEED_DOWN and `feed_down_since` the time of the last
    poll that answered. Event times are kept: they were true at that poll. A company whose
    read was short (is_short against `expected`, expected_rows) gets the same for the rows of
    the previous snapshot that this poll is missing: those were not read, not dropped from
    the feed. Without `expected` only a company that returned nothing is carried.

    `last_status` is the status the last poll that read the overflow saw: its status on a fresh
    row, and on a carried row the status before it was carried (kept through every poll the feed
    stays down). Every discharging row has an empty event end, so without it a spill running when
    its company's feed failed would drop out of the right-now risk (transport.running counts it).
    NaN on a row carried before the column existed."""
    out = df.copy()
    out["feed_down_since"] = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns, UTC]")
    out["last_status"] = pd.to_numeric(out["status"], errors="coerce").astype(float)
    if previous is None or previous.empty:
        return out
    companies = list((feeds or config.LIVE_FEEDS).keys())
    counts = df.groupby("company")["site_id"].nunique() if len(df) else pd.Series(dtype=int)
    down = [c for c in companies if c not in counts.index]
    short = [c for c in companies if c in counts.index and is_short(int(counts[c]), c, expected)]
    missing = previous["company"].isin(short) & ~previous["site_id"].isin(set(df["site_id"]) if len(df) else set())
    for c in short:
        log.warning("%s: short read (%d of about %d rows); keeping the last snapshot of the %d missing as feed down",
                    c, int(counts[c]), expected[c], int((missing & (previous["company"] == c)).sum()))
    old = one_row_per_site(previous[previous["company"].isin(down) | missing]).copy()
    if old.empty:
        return out
    since = pd.to_datetime(old["fetched_at"], utc=True)
    if "feed_down_since" in old:
        since = pd.to_datetime(old["feed_down_since"], utc=True).fillna(since)
    old["feed_down_since"] = since
    before = pd.to_numeric(old["status"], errors="coerce").astype(float)
    carried = pd.to_numeric(old["last_status"], errors="coerce").astype(float) if "last_status" in old else np.nan
    old["last_status"] = before.where(before != FEED_DOWN, carried)
    old["status"] = FEED_DOWN
    for c in sorted(set(old["company"]) & set(down)):
        log.warning("%s: no rows this poll; keeping its last snapshot (%s) as feed down", c,
                    old.loc[old["company"] == c, "feed_down_since"].min())
    cols = list(out.columns)
    return pd.concat([out, old.reindex(columns=cols)], ignore_index=True)


def history_key(h: pd.DataFrame) -> pd.Series:
    """The local day polled where a row has no status start, else missing. Part of the
    history's de-duplication key: with a blank status start every poll of a site with
    the same status looks alike, so without the day each site would keep one row per
    status and a discharge seen on one day would be overwritten by the next."""
    day = pd.to_datetime(h["fetched_at"], utc=True).dt.tz_convert(LOCAL_TZ).dt.strftime("%Y-%m-%d")
    return day.where(pd.to_datetime(h["status_start"], utc=True).isna())


FIRST_SEEN = "first_fetched_at"


def merge_history(keep: pd.DataFrame) -> pd.DataFrame:
    """One row per distinct (site, status, status_start) from old rows followed by a poll's: an
    event log, not an observation log. Observation counts live in the coverage file. Rows with no
    status start are kept once per local day polled (history_key). The newest row of a key wins,
    so `fetched_at` is the last poll that saw the state.

    `first_fetched_at` is the first poll that saw it: the earliest over the key's rows. It is
    missing where any of them has none, which is every key first seen before the column was
    kept. A later sighting never fills it in, since the state was already there by then."""
    keep = keep.assign(_day=history_key(keep))
    key = ["site_id", "status", "status_start", "_day"]
    first = pd.to_datetime(keep[FIRST_SEEN], utc=True)
    g = keep.assign(_first=first, _unknown=first.isna()).groupby(key, dropna=False, sort=False)
    keep[FIRST_SEEN] = g["_first"].transform("min").where(~g["_unknown"].transform("any"))
    return keep.drop_duplicates(subset=key, keep="last").drop(columns="_day")


def last_seen_spilling(live: pd.DataFrame, history: pd.DataFrame) -> pd.Series:
    """For each row of `live`, the last poll that saw its latest spill discharging: the newest `fetched_at` among the
    site's status 1 rows in `history` (merge_history) at or after the row's event start. Missing where no poll did,
    or where the row has no event start. transport.spill_end reads it for a spill whose monitor went offline before
    the feed gave an end. Not `status_start`: United Utilities stamps a new one each time a monitor drops out or
    comes back, so a spill from months ago would look recent."""
    start = pd.to_datetime(live["latest_event_start"], utc=True)
    on = history.loc[pd.to_numeric(history["status"], errors="coerce").eq(1), ["site_id", "fetched_at"]]
    newest = pd.to_datetime(on["fetched_at"], utc=True).groupby(on["site_id"]).max()
    seen = pd.Series(newest.reindex(live["site_id"]).to_numpy(), index=live.index)
    seen = pd.to_datetime(seen, utc=True).astype("datetime64[ns, UTC]")
    return seen.where(seen >= start)


def save_live(df: pd.DataFrame, expected: dict[str, float] | None = None) -> None:
    """Store a poll (fetch_live). `expected` is expected_rows, worked out from the poll log
    before this poll is added to it when not given."""
    prev_path = config.state_read("live_latest.parquet")
    previous = pd.read_parquet(prev_path) if prev_path.exists() else None
    expected = expected_rows() if expected is None else expected
    latest = carry_forward(df, previous, expected=expected)
    hist_read = config.state_read("live_history.parquet")
    keep = df[["site_id", "company", "status", "status_start", "latest_event_start",
               "latest_event_end", "fetched_at"]].copy()
    keep[FIRST_SEEN] = pd.to_datetime(keep["fetched_at"], utc=True)
    if hist_read.exists():
        old = pd.read_parquet(hist_read)
        if FIRST_SEEN not in old:   # a file from before the column: when those rows were first seen is not known
            old[FIRST_SEEN] = pd.Series(pd.NaT, index=old.index, dtype="datetime64[ns, UTC]")
        keep = pd.concat([old, keep], ignore_index=True)
    history = merge_history(keep)
    latest["last_seen_spilling"] = last_seen_spilling(latest, history)
    write_parquet(latest, config.state_write("live_latest.parquet"))
    write_parquet(history, config.state_write("live_history.parquet"))
    update_coverage(df)
    log_poll(df)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    expected = expected_rows()
    save_live(fetch_live(expected=expected), expected)
