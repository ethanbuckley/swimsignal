"""Tide gauges fitted to their own past readings (data/raw/tide_gauges_own.json): off unless switched on."""

import json
import re
from datetime import UTC, datetime

import pytest

from dipcast import tide_gauge as tg
from dipcast import water_tiles

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=UTC)
POLZEATH = (50.5763, -4.9180)


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv(tg.OWN_ENV, raising=False)
    monkeypatch.setattr(tg, "_doc", None)


def test_off_unless_switched_on():
    assert not any(g.get("own") for g in tg.read()["gauges"].values()) and tg.pick(POLZEATH) is None


def test_on_a_beach_near_a_new_gauge_gets_its_times_named_and_credited(monkeypatch):
    monkeypatch.setenv(tg.OWN_ENV, "on")
    c = tg.pick(POLZEATH)
    assert c["gauge"]["name"] == "Port Isaac" and c["gauge"]["high"]["pass"]
    html = "".join(tg.section(c, "4 miles north-east", "england", NOW))
    assert "gauge's own readings" in html and "sea model" not in html and "10 km" not in html
    assert "Open Government Licence" in html and re.search(r"high water about \\d\\d:\\d\\d", html)
    tile = water_tiles.high_water_tile(c, "4 miles north-east", "england", NOW)
    seen = " ".join(water_tiles.credits_seen(tile))
    assert "Regional Coastal Monitoring" in seen and "Copernicus" not in seen
    names = {f[2] for f in tg.read()["failing"]["high"]}
    assert {"Swanage Pier", "Lymington", "Kinvara", "Castletownbere"} <= names


def test_the_file_holds_only_gauges_that_met_the_bar():
    doc = json.loads(tg.OWN_FILE.read_text())
    assert len(doc["gauges"]) == 12 and {g["network"] for g in doc["gauges"].values()} == {"regional", "ie_own"}
    assert all(g["high"]["median_min"] <= 15 and g["high"]["p90_min"] <= 30 for g in doc["gauges"].values())
