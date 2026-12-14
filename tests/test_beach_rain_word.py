"""The beach rain word (src/dipcast/beach_rain_word.py), switched off by default, and its tile."""

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from html import unescape
from pathlib import Path

import pytest

from dipcast import beach_gauges as bg
from dipcast import beach_rain_word as w
from dipcast import water_tiles

REPO = Path(__file__).resolve().parents[1]
JUNE = datetime(2026, 6, 15, 9, 0, tzinfo=UTC)   # 10:00 UK time
LEVEL = re.compile(r"\b(low|moderate|high|very high) risk\b|\blv-|--(low|moderate|high|veryhigh)\b", re.I)


@pytest.fixture(autouse=True)
def readings(monkeypatch):
    monkeypatch.delenv(w.ENV, raising=False)
    bg.use({})
    yield
    bg.use({})


def text(html: str) -> str:
    return unescape(re.sub(r"<[^>]+>", " ", html))


def a_beach() -> tuple[str, dict]:
    sid, b = next(iter(w.rules()["beaches"].items()))
    return sid, b


def hold(measure: str, end: datetime, hours: float, mm: float) -> None:
    bg._by_measure[measure] = {end - timedelta(minutes=15 * i): mm for i in range(int(hours * 4))}


def test_the_file_is_the_frozen_one_and_rests_on_c1g_s_weights():
    assert hashlib.sha256(w.FILE.read_bytes()).hexdigest() == w.SHA256
    doc = w.rules()
    frozen = json.loads((REPO / "data" / "research" / "coastal" / "c1f_gauge_frozen.v1.json").read_bytes())
    assert [doc["weights"]["b24"], doc["weights"]["b72"]] == frozen["models"]["over_500"]["C1G"][-2:]
    assert doc["months"] == [5, 6, 7, 8, 9] and len(doc["beaches"]) >= 300
    assert all(b["low"] <= b["high"] and b["measure"].endswith("-t-15_min-mm") for b in doc["beaches"].values())


def test_off_by_default():
    sid, b = a_beach()
    hold(b["measure"], JUNE, 80, 1.0)
    assert w.today(sid, JUNE) is None and w.measures() == set()


def test_on_it_gives_the_three_words_by_the_frozen_cuts(monkeypatch):
    monkeypatch.setenv(w.ENV, "1")
    sid, b = a_beach()
    hold(b["measure"], JUNE, 80, 1.0)
    got = w.today(sid, JUNE)
    assert got["word"] == "more" and got["said"] == "More rain than usual" and got["mm24"] == 96.0 and got["mm72"] == 288.0
    hold(b["measure"], JUNE, 80, 0.0)
    assert w.today(sid, JUNE)["word"] in ("about", "less")   # a dry spell is never "more"
    assert w.word(0.5, 0.1, 0.4) == "more" and w.word(0.05, 0.1, 0.4) == "less" and w.word(0.2, 0.1, 0.4) == "about"
    assert b["measure"] in w.measures()


def test_no_word_outside_the_test_s_months_hours_and_cover(monkeypatch):
    monkeypatch.setenv(w.ENV, "1")
    sid, b = a_beach()
    dec = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)
    hold(b["measure"], dec, 80, 1.0)
    assert w.today(sid, dec) is None                                   # December: C1G covers May to September
    hold(b["measure"], JUNE, 80, 1.0)
    assert w.today(sid, JUNE.replace(hour=4)) is None                  # before 06:00 UK time
    hold(b["measure"], JUNE.replace(hour=4), 80, 1.0)
    assert w.today(sid, JUNE) is None                                  # readings stop before 06:00
    hold(b["measure"], JUNE, 30, 1.0)
    assert w.today(sid, JUNE) is None                                  # the 72 hours not covered
    assert w.today("not-a-beach", JUNE) is None


def test_the_tile_leads_with_the_word_and_says_what_it_rests_on(monkeypatch):
    monkeypatch.setenv(w.ENV, "1")
    sid, b = a_beach()
    hold(b["measure"], JUNE, 80, 1.0)
    points = json.loads((REPO / "data" / "raw" / "bathing_water_points.json").read_text())["england"]
    t = water_tiles.word_tile(sid, tuple(points[sid]), JUNE)
    assert '<span class="fig words">More rain than usual</span>' in t
    assert "Hartlepool" in text(t) or "gauge" in text(t)
    assert "in the 3 days to 6am today" in text(t) and "not a test of the water" in text(t)
    assert re.search(r'id="rain-word" data-until="2026-06-15T23:00:00Z"', t)   # midnight UK time
    assert not LEVEL.search(t) and "safe" not in text(t).lower().split() and "clean" not in text(t).lower()
    assert "—" not in t
    monkeypatch.delenv(w.ENV)
    assert water_tiles.word_tile(sid, tuple(points[sid]), JUNE) == ""


def test_the_gauge_fetch_keeps_the_word_s_gauges_only_when_on(monkeypatch, tmp_path):
    monkeypatch.setattr(bg.config, "CACHE", tmp_path)
    sid, b = a_beach()
    full = bg.table()
    gone = {r: g for r, g in full["gauges"].items() if g["measure"] != b["measure"]}
    monkeypatch.setattr(bg, "table", lambda: full | {"gauges": gone})   # the C1G gauge is not among the page's two
    extra = [b["measure"]]
    rows = [{"measure": f"http://x/id/measures/{extra[0]}", "dateTime": "2026-06-15T08:45:00Z", "value": 0.4}]
    bg.load(JUNE, fetch=lambda p: rows, source="")
    assert bg.held(extra[0]) == {}
    monkeypatch.setenv(w.ENV, "1")
    bg.load(JUNE, fetch=lambda p: rows, source="")
    assert bg.held(extra[0]) == {datetime(2026, 6, 15, 8, 45, tzinfo=UTC): 0.4}


def test_the_tile_is_one_section_with_its_script_in_season_only(monkeypatch):
    monkeypatch.setenv(w.ENV, "1")
    sid, b = a_beach()
    hold(b["measure"], JUNE, 80, 1.0)
    points = json.loads((REPO / "data" / "raw" / "bathing_water_points.json").read_text())["england"]
    at = tuple(points[sid])
    html = water_tiles.word_tile(sid, at, JUNE)
    assert html.startswith('<section class="wt" id="rain-word"') and html.endswith("</script></section>")
    assert water_tiles.word_tile(sid, at, JUNE.replace(month=12)) == ""
