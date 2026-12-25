"""The build's own read of the sea temperature (src/dipcast/sea_temp_store.py) and when it happens (sea_temp.attach)."""

import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from dipcast import sea_temp, sea_temp_store

NOW = datetime(2026, 12, 25, 9, 0, tzinfo=UTC)
WATERS = sea_temp.waters()
FIRST = next(iter(WATERS))


class Store:
    """Each hour's value is the hour of the UK winter day over 10, the same in every square."""

    def __init__(self, moved=0.0, until=datetime(2027, 1, 1, tzinfo=UTC)):
        self.lat = np.array(sorted({w["lat"] for w in WATERS.values()})) + moved
        self.lon = np.array(sorted({w["lon"] for w in WATERS.values()}))
        self.until = until

    def at(self, name, unix_s, rows, cols):
        t = datetime.fromtimestamp(unix_s, UTC)
        return np.full(len(rows), 10 + t.hour / 10 if name == "thetao" and t < self.until else np.nan)


def test_six_whole_uk_days_at_every_water():
    doc = sea_temp_store.read(NOW, Store())
    assert len(doc["sites"]) == 368 and list(doc["sites"][FIRST]) == [f"2026-12-{d}" for d in range(25, 31)]
    assert set(doc["sites"][FIRST].values()) == {11.15}     # the mean of 10.0 to 12.3
    assert sea_temp.issue_day(doc).isoformat() == "2026-12-25"


def test_the_25_hour_day_is_whole():
    doc = sea_temp_store.read(datetime(2026, 10, 25, 9, tzinfo=UTC), Store())
    assert list(doc["sites"][FIRST])[0] == "2026-10-25" and len(doc["sites"][FIRST]) == 6


def test_a_moved_grid_or_a_store_without_today_gives_no_file():
    for store in (Store(moved=30), Store(until=datetime(2026, 12, 25, 12, tzinfo=UTC))):
        with pytest.raises(ValueError, match="waters have today"):
            sea_temp_store.read(NOW, store)


def _build(tmp_path, now, release_age_h, make):
    """One build: the release's file is `release_age_h` old, or missing when None."""
    def fetch(url):
        if release_age_h is None:
            raise OSError("404")
        at = now - timedelta(hours=release_age_h)
        return json.dumps({"fetched_at": at.isoformat(), "sites": {FIRST: {(at.date() + timedelta(days=k)).isoformat(): 9.0 for k in range(6)}}})
    return sea_temp.attach([{"id": k} for k in WATERS], now, source="https://example.invalid/x", fetch=fetch,
                           keep=tmp_path / "kept.json", make=make)


def test_the_build_reads_the_store_once_a_day_and_only_without_a_file_from_today(tmp_path):
    reads = []

    def make(now):
        reads.append(now)
        return sea_temp_store.read(now, Store())

    assert _build(tmp_path, NOW, 2.5, make)["from"] == "release" and reads == []
    early = NOW.replace(day=26, hour=5)
    assert _build(tmp_path, early, 22.5, make)["issued"] == "2026-12-25" and reads == []     # before 07:00
    got = _build(tmp_path, early.replace(hour=8), 25.5, make)
    assert (got["state"], got["from"], got["shown"], got["age_h"]) == ("shown", "store", 368, 0.0) and "issued" not in got
    got = _build(tmp_path, early.replace(hour=14), None, make)
    assert (got["from"], got["shown"]) == ("kept", 368) and len(reads) == 1


def test_a_failed_read_leaves_the_older_file_and_says_why(tmp_path):
    def make(now):
        raise TimeoutError("the waves' time is up")

    got = _build(tmp_path, NOW, 27, make)
    assert got["state"] == "shown" and got["from"] == "release" and "TimeoutError" in got["store_error"]
    got = _build(tmp_path / "b", NOW, 82, make)
    assert got["state"] == "stale" and "TimeoutError" in got["store_error"]
