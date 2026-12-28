"""A link to a live webcam on a place's page (src/dipcast/webcams.py, docs/WEBCAMS-2026-12.md)."""

import json
import re
from datetime import UTC, date, datetime

import pytest

from dipcast import water_tiles, webcams

T = date(2027, 1, 10)
NOW = datetime(2027, 1, 10, 9, tzinfo=UTC)
LISTED = json.loads(webcams.FILE.read_text())["cameras"]


@pytest.fixture
def shown(monkeypatch):
    monkeypatch.setenv(webcams.ENV, "1")


def cam(*checks, **more):
    return {"place_id": "p", "page": "https://example.org/a?b=1&c=2", "site": "Example", "host": "the Gylly Cafe",
            "host_short": "Gylly Cafe", "shows": "The beach and the sea.", "check_by": "script",
            "checks": [{"day": d, "picture": p} for d, p in checks], **more}


def test_off_there_is_no_row_and_no_field(monkeypatch):
    monkeypatch.delenv(webcams.ENV, raising=False)
    now = datetime(2026, 12, 27, 9, tzinfo=UTC)
    spots = [{"id": c["place_id"]} for c in LISTED]
    assert webcams.attach(spots, now) == 0 and all(set(s) == {"id"} for s in spots)
    assert all(water_tiles.webcam_tile(c["place_id"], now) == "" for c in LISTED)


def test_states():
    assert webcams.state(cam(("2027-01-08", True)), T) == "works"
    assert webcams.state(cam(("2027-01-01", True), ("2027-01-08", False)), T) == "stopped"
    assert webcams.state(cam(("2027-01-08", False)), T) == "stopped"
    assert webcams.state(cam(("2027-01-01", False), ("2027-01-08", False)), T) == "gone"
    assert webcams.state(cam(("2026-12-25", False), ("2027-01-01", False), ("2027-01-08", True)), T) == "works"
    assert webcams.state(cam(("2027-01-08", True), retired=True), T) == "gone"
    assert webcams.state(cam(), T) == "gone"


def test_an_old_check_is_no_claim_that_it_works():
    assert webcams.state(cam(("2026-12-20", True)), T) == "works"   # 21 days
    assert webcams.state(cam(("2026-12-19", True)), T) == "gone"
    assert webcams.state(cam(("2026-12-19", True), check_by="hand"), T) == "works"


def test_a_working_camera_comes_first(shown):
    off, good = cam(("2027-01-08", False)), cam(("2027-01-08", True), host_short="On")
    assert webcams.said("p", NOW, {"p": [off, good]})["value"] == "On"
    assert webcams.said("p", NOW, {"p": [off]})["button"] == "Try the webcam"
    assert webcams.said("q", NOW, {"p": [good]}) is None


def test_the_tile_is_a_link_and_words_only(shown, monkeypatch):
    monkeypatch.setattr(webcams, "read", lambda: {"p": [cam(("2027-01-08", True))]})
    html = water_tiles.webcam_tile("p", NOW)
    assert 'href="https://example.org/a?b=1&amp;c=2" target="_blank" rel="noopener noreferrer"' in html
    assert not re.search(r"<(img|iframe|video|script|link)\b|\bsrc=", html)
    assert "Working when we checked on Fri 8 Jan" in html and "cannot show pollution" in html


def test_every_listed_camera_draws_its_row(shown):
    now = datetime(2026, 12, 27, 9, tzinfo=UTC)
    beaches, spots = [c for c in LISTED if c["kind"] == "water"], [{"id": c["place_id"]} for c in LISTED if c["kind"] == "spot"]
    assert len({c["place_id"] for c in LISTED}) == len(LISTED) == 24
    assert all('id="webcam"' in water_tiles.webcam_tile(c["place_id"], now) for c in beaches)
    assert webcams.attach(spots, now) == len(spots) == 3
    assert all(c["page"].startswith("https://") and c["shows"].endswith(".") for c in LISTED)


def test_a_missing_file_stops_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(webcams, "FILE", tmp_path / "none.json")
    webcams.read.cache_clear()
    try:
        assert webcams.read() == {}
    finally:
        webcams.read.cache_clear()
