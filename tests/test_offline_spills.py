"""A spill whose monitor went offline before the feed gave an end (transport.lost_spill, docs/OFFLINE-SPILLS-2026-12.md):
it counts from when it was last known to be running, leaves the count like any other, and is said for what it is."""

import numpy as np
import pandas as pd
import pytest

from dipcast import overflow_record, river_pages
from dipcast.ingest import live
from dipcast.model import forecast, transport

NOW = pd.Timestamp("2026-12-25 22:40", tz="UTC")
NONE = pd.NaT


def at(h):
    return NONE if h is None else NOW - pd.Timedelta(hours=h)


def ov(*rows):
    """(status, started h ago, ended h ago, last seen spilling h ago, weight, travel h) per overflow."""
    d = pd.DataFrame(rows, columns=["status", "s", "e", "seen", "weight", "travel_h"])
    for c, k in (("latest_event_start", "s"), ("latest_event_end", "e"), ("last_seen_spilling", "seen")):
        d[c] = pd.to_datetime([at(None if v is None or pd.isna(v) else v) for v in d[k]], utc=True)
    d["last_status"] = d["status"].astype(float)
    return d.drop(columns=["s", "e", "seen"])


def risk(o, later=0.0):
    return transport.live_now_risk(o, NOW + pd.Timedelta(hours=later))[0]


def test_devils_bridge_on_christmas_day():
    """Galloper Pool: began 00:26 on 25 Dec, offline two minutes later, no end. Its water, 47 h upstream, is still coming."""
    o = ov((-1, 22.2, None, None, 0.1110, 47.2), (0, 60, 1.0, 1.0, 0.324, 10.0))
    without = risk(o.iloc[[1]])
    assert transport.risk_label(without) == "moderate"
    assert risk(o) == pytest.approx(1 - (1 - 0.324) * (1 - 0.111))
    assert transport.risk_label(risk(o)) == "high"


@pytest.mark.parametrize("status", [-1, 0])
def test_it_counts_from_when_it_was_last_seen_spilling(status):
    seen = ov((status, 30, None, 10, 0.5, 0.0))
    assert risk(seen) == pytest.approx(risk(ov((0, 30, 10, 10, 0.5, 0.0))))
    never = ov((status, 30, None, None, 0.5, 0.0))          # no poll saw it running: from its start
    assert risk(never) == pytest.approx(risk(ov((0, 31, 30, None, 0.5, 0.0))))
    earlier = ov((status, 30, None, 200, 0.5, 0.0))         # the last sight was of an earlier spill
    assert risk(earlier) == pytest.approx(risk(never))
    assert risk(never.drop(columns="last_seen_spilling")) == pytest.approx(risk(never))   # a file from before the column


def test_an_end_from_an_earlier_spill_is_not_this_ones():
    assert risk(ov((-1, 5, 300, None, 0.5, 0.0))) == pytest.approx(risk(ov((0, 6, 5, None, 0.5, 0.0))))


def test_it_cannot_stay_stuck():
    """Whatever the monitor does next, the level only falls, and the spill is gone 48 h after its water has passed."""
    o = ov((-1, 30, None, 20, 0.9, 12.0))
    r = [risk(o, h) for h in np.arange(0, 60, 0.5)]
    assert all(a >= b for a, b in zip(r, r[1:], strict=False))
    gone = 12 + 48 - 20
    assert risk(o, gone - 0.1) > 0 and risk(o, gone + 0.1) == 0
    assert transport.clear_time(o, NOW)[0] <= NOW + pd.Timedelta(hours=gone)
    # Offline for months: the start is what ages it, not when the monitor's status was last stamped.
    assert risk(ov((-1, 24 * 300, None, None, 0.9, 12.0)).assign(status_start=NOW)) == 0
    assert risk(ov((-1, 24 * 90, None, 24 * 89, 0.9, 12.0))) == 0


def test_what_did_not_change():
    running = ov((1, 100, None, 0, 0.5, 0.0))
    assert risk(running) == pytest.approx(0.5) and not transport.lost_spill(running).any()
    down = ov((live.FEED_DOWN, 100, None, 90, 0.5, 0.0)).assign(last_status=1.0)   # running when its feed failed: held
    assert risk(down) == pytest.approx(0.5) and not transport.lost_spill(down).any()
    assert risk(ov((-1, None, None, None, 0.5, 0.0))) == 0      # offline with no spill given
    assert risk(ov((-1, -3, None, None, 0.5, 0.0))) == 0        # a start after now
    ended = ov((0, 12, 10, 10, 0.5, 0.0), (-1, 12, 10, 10, 0.4, 0.0))
    assert not transport.lost_spill(ended).any()
    assert list(transport.spill_end(ended)) == [at(10), at(10)]


def test_last_seen_spilling_reads_the_history():
    t = lambda s: pd.Timestamp(s, tz="UTC")
    rows = pd.DataFrame({"site_id": ["A", "B", "C", "D"], "latest_event_start": [t("2026-12-20 01:00"), t("2026-12-20 01:00"), NONE, t("2026-12-20 01:00")]})
    hist = pd.DataFrame({"site_id": ["A", "A", "A", "B", "C"], "status": [1, 1, -1, 1, 1],
                         "fetched_at": [t("2026-12-20 02:00"), t("2026-12-20 04:00"), t("2026-12-21 04:00"), t("2026-12-01 00:00"), t("2026-12-20 02:00")]})
    got = live.last_seen_spilling(rows, hist)
    assert got[0] == t("2026-12-20 04:00") and got[1:].isna().all()


def test_a_poll_saves_it(tmp_path, monkeypatch):
    """Seen spilling at one poll, offline with no end at the next: the snapshot says when it was last seen, and still does
    when the company's feed is down at the poll after."""
    monkeypatch.setattr(live.config, "state_read", lambda n: tmp_path / n)
    monkeypatch.setattr(live.config, "state_write", lambda n: tmp_path / n)
    monkeypatch.setattr(live, "update_coverage", lambda d: None)
    monkeypatch.setattr(live, "log_poll", lambda d: None)

    def poll(h, status, company="United Utilities", site="UUP1"):
        return pd.DataFrame([{"site_id": site, "company": company, "status": status, "status_start": at(h), "latest_event_start": at(30),
                              "latest_event_end": NONE, "last_updated": at(h), "fetched_at": at(h)}]).assign(
            latest_event_end=lambda d: pd.to_datetime(d["latest_event_end"], utc=True))
    for d in (poll(28, 1), poll(20, -1), poll(10, 0, "Wessex Water", "W1")):
        live.save_live(d, {})
        got = pd.read_parquet(tmp_path / "live_latest.parquet").set_index("site_id")
        assert pd.Timestamp(got.loc["UUP1", "last_seen_spilling"]) == at(28)
    assert got.loc["UUP1", "status"] == live.FEED_DOWN


def test_the_counts_and_fields_say_it_has_no_end():
    o = ov((-1, 22, None, None, 0.2, 5.0), (0, 12, 10, 10, 0.3, 0.0), (1, 2, None, 0, 0.1, 0.0), (-1, 900, None, None, 0.3, 0.0))
    o = o.assign(company="United Utilities", has_live=True, data_state=["offline", "live", "live", "offline"], feed_updated_at=NOW)
    _, c = transport.live_now_risk(o, NOW)
    n = forecast.live_counts(o, c)
    assert (n["discharging_upstream"], n["recent_upstream"], n["lost_upstream"], n["monitored_upstream"]) == (1, 1, 1, 2)
    since = forecast.lost_since(o, NOW)
    assert since[0] == at(22) and since[1:].isna().all()
    assert forecast.lost_fields(o.assign(no_end_since=since).iloc[0]) == {"no_end_since": at(22).isoformat()}
    assert forecast.lost_fields(o.assign(no_end_since=since).iloc[1]) == {}


def river_join(**row):
    return river_pages.Join("UUP1", 3.0, 0.0, None, {"site_id": "UUP1", "site_name": "Galloper Pool PS", "company": "United Utilities",
                                                   "has_live": True, "status": -1, "data_state": "offline", **row})


def test_a_river_page_lists_it():
    lost = river_join(latest_event_start=at(22), latest_event_end=None)
    ended = river_join(latest_event_start=at(22), latest_event_end=at(20))
    old = river_join(latest_event_start=at(900), latest_event_end=None)
    river_pages.mark_recent([lost, ended, old], NOW)
    assert [river_pages.live_state(j) for j in (lost, ended, old)] == ["recent", "recent", "offline"]
    said = river_pages.overflow_said(lost, NOW)[1]
    assert "the feed did not say when it stopped. Its monitor went offline during that spill." in said
    assert "Its monitor is offline now." in river_pages.overflow_said(ended, NOW)[1]


def test_an_overflow_page_says_so():
    row = {"has_live": True, "status": -1, "data_state": "offline", "no_end_since": "2026-12-25T00:26:52+00:00", "latest_event_end": None}
    assert overflow_record.live_said(row, "now").endswith(
        "It went offline during a spill that began on 25 December 2026, so when that spill ended is not known.")
