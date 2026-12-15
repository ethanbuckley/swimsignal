"""The winter beach rain word (src/dipcast/beach_winter_word.py), switched off by default, and its tile."""

import hashlib
import json
import re
from datetime import UTC, datetime
from html import unescape
from pathlib import Path

import pytest

from dipcast import beach_rain_word, rain_history, water_tiles
from dipcast import beach_winter_word as w

REPO = Path(__file__).resolve().parents[1]
DEC = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)
SID = "ukc2203-04900"   # Tynemouth Cullercoats, one of the ten tested beaches: square 55.000_-1.400
LEVEL = re.compile(r"\b(low|moderate|high|very high) risk\b|\blv-|--(low|moderate|high|veryhigh)\b", re.I)


@pytest.fixture(autouse=True)
def off(monkeypatch):
    monkeypatch.delenv(w.ENV, raising=False)


def at() -> tuple[float, float]:
    return tuple(json.loads((REPO / "data" / "raw" / "bathing_water_points.json").read_text())["england"][SID])


def site(mm: float, day: str = "2026-12-15", **extra) -> dict:
    return {"id": SID, "kind": "coast", "rain_now": {"mm": mm, "date": day, **extra}}


def text(html: str) -> str:
    return unescape(re.sub(r"<[^>]+>", " ", html))


def test_the_file_is_the_frozen_one_and_holds_the_read_s_cut_points():
    assert hashlib.sha256(w.FILE.read_bytes()).hexdigest() == w.SHA256
    squares = w.rules()["squares"]
    assert len(squares) >= 190
    assert all(c["lower"] <= c["upper"] and c["days"] == 3061 for c in squares.values())
    frozen = json.loads((REPO / "docs" / "beach-winter" / "cutpoints.json").read_text())
    assert all(squares[k] == v for k, v in frozen.items())   # the ten tested squares, made the same way


def test_every_english_beach_square_has_cut_points():
    pts = json.loads((REPO / "data" / "raw" / "bathing_water_points.json").read_text())["england"]
    held = set(w.rules()["squares"]) | set(w.rules()["squares_without_rain_files"])
    assert {w.square(*p) for p in pts.values()} == held
    # The module's square is the one rain_history gives the page's rain.
    for p in pts.values():
        assert tuple(float(x) for x in w.square(*p).split("_")) == tuple(float(x) for x in rain_history._cell(*p).split(","))


def test_off_by_default():
    assert w.today(site(9.0), at(), DEC) is None
    assert water_tiles.winter_word_tile(site(9.0), at(), DEC) == ""


def test_on_it_gives_the_three_words_by_the_square_s_thirds(monkeypatch):
    monkeypatch.setenv(w.ENV, "1")
    c = w.rules()["squares"][w.square(*at())]
    assert (c["lower"], c["upper"]) == (0.8, 4.3)
    assert w.today(site(5.0), at(), DEC)["word"] == "more"
    assert w.today(site(4.3), at(), DEC)["word"] == "about"      # on the cut-point is about
    assert w.today(site(2.0), at(), DEC)["word"] == "about"
    assert w.today(site(0.5), at(), DEC)["word"] == "less"
    assert w.today(site(0.0), at(), DEC)["said"] == "Less rain than usual"


def test_no_word_outside_the_test(monkeypatch):
    monkeypatch.setenv(w.ENV, "1")
    june = datetime(2026, 6, 15, 10, 0, tzinfo=UTC)
    assert w.today(site(9.0, "2026-06-15"), at(), june) is None          # May to September: the summer word's months
    assert w.today(site(9.0, km=6), at(), DEC) is None                    # a neighbouring square's rain
    assert w.today(site(9.0, "2026-12-14"), at(), DEC) is None            # yesterday's figure
    assert w.today({**site(9.0), "kind": "lake"}, at(), DEC) is None      # not a sea water
    assert w.today({"id": SID, "kind": "coast"}, at(), DEC) is None       # no rain figure
    assert w.today(site(9.0), (49.0, -9.0), DEC) is None                  # a square with no cut-points
    assert w.today(site(9.0), None, DEC) is None
    assert w.today({**site(9.0), "kind": "estuary"}, at(), DEC)["word"] == "more"


def test_the_two_words_never_share_a_month():
    assert not set(w.MONTHS) & set(beach_rain_word.MONTHS)
    assert sorted(set(w.MONTHS) | set(beach_rain_word.MONTHS)) == list(range(1, 13))


def test_the_tile_leads_with_the_word_and_says_what_it_rests_on(monkeypatch):
    monkeypatch.setenv(w.ENV, "1")
    t = water_tiles.winter_word_tile(site(5.0), at(), DEC)
    assert '<span class="fig words">More rain than usual</span>' in t
    said = text(t)
    assert "In the 2 days to midday today, against October to April here." in said
    assert "5 mm in the 2 days to midday today" in said.replace("\xa0", " ")
    assert "over 4.3 mm" in said.replace("\xa0", " ") and "under 0.8 mm" in said.replace("\xa0", " ")
    assert "not a test of the water" in said and "ten English beaches" in said
    assert re.search(r'id="rain-word" data-until="2026-12-16T00:00:00Z"', t)   # midnight UK time
    assert t.count('<section class="wt"') == 1 and "<script>" in t
    assert not LEVEL.search(t) and "safe" not in said.lower().split() and "clean" not in said.lower()
    assert "—" not in t and "48 hours" not in said and "48 h" not in said


def test_the_tile_says_nothing_when_there_is_no_word(monkeypatch):
    monkeypatch.setenv(w.ENV, "1")
    assert water_tiles.winter_word_tile(site(5.0, km=4), at(), DEC) == ""
