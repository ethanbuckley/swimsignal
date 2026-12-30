"""The sea temperature measured at the regional wave buoys: off by default, and what a beach page shows when on."""

import re
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from dipcast import buoy_temp as bt
from dipcast import water_tiles

pytest.importorskip("h5py")
FILES = Path(__file__).parent / "fixtures" / "regional_buoys"      # Perranporth and Penzance, 24 Dec 2026, as published
NOW = datetime(2026, 12, 25, 0, 40, tzinfo=UTC)
FISTRAL = ({"id": "ukk3106-32200"}, (50.4181, -5.1027))


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv(bt.ENV, raising=False)
    bt.use(None)
    yield
    bt.use(None)


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv(bt.ENV, str(FILES))
    return bt.load(now=NOW)


def test_off_by_default_reads_nothing_and_shows_nothing():
    def fetch(url):
        raise AssertionError("asked for " + url)
    assert bt.load(fetch=fetch, now=NOW)["state"] == "off"
    bt.use({"6201001": {"lat": 50.35, "lon": -5.17, "t": NOW, "temp": 11.0}})
    assert water_tiles.buoy_temp_tile(*FISTRAL, NOW) == ""


def test_the_tile_names_the_buoy_the_time_and_the_age(on):
    assert on["state"] == "shown" and on["buoys"] == 2 and on["product"]
    tile = water_tiles.buoy_temp_tile(*FISTRAL, NOW)
    assert '<span class="fig">11.8 °C</span>' in tile
    assert re.search(r"Measured at the Perranporth buoy, [^<]+, at 23:30 on Thursday\.", tile)
    assert 'data-aged="2026-12-24T23:30:00Z"' in tile and 'data-until="2026-12-25T05:30:00Z"' in tile
    assert bt.CREDIT in tile and "not at this beach" in tile
    assert "National Network" in " ".join(water_tiles.credits_seen(tile))


def test_shown_up_to_six_hours_and_no_longer(on):
    assert water_tiles.buoy_temp_tile(*FISTRAL, datetime(2026, 12, 25, 5, 30, tzinfo=UTC))
    assert water_tiles.buoy_temp_tile(*FISTRAL, datetime(2026, 12, 25, 5, 31, tzinfo=UTC)) == ""


def test_a_store_that_fails_or_drips_never_holds_the_build(monkeypatch, tmp_path):
    from dipcast import config
    monkeypatch.setattr(config, "CACHE", tmp_path)
    monkeypatch.setenv(bt.ENV, "on")
    asked = []

    def refuse(url):
        asked.append(url)
        raise OSError("429")
    got = bt.load(fetch=refuse, now=NOW)
    assert got["state"] == "unavailable" and len(asked) <= bt.GIVE_UP + bt.AT_ONCE
    gate = threading.Event()
    start = time.monotonic()
    got = bt.load(fetch=lambda url: gate.wait(20), now=NOW, collect_s=0.5)
    gate.set()
    assert got["state"] == "unavailable" and got["unread"] > 30 and time.monotonic() - start < 5
