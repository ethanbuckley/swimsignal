"""Waves at the nearest Cefas WaveNet buoy on a beach's water page (src/dipcast/wavenet.py). The fixture is the last two
half hours of three buoys from the live feed of 11 Dec 2026 (Poole Bay, Scarweather, Tyne Tees), as Cefas gave them."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from dipcast import wavenet as wn
from dipcast import water_pages

REPO = Path(__file__).resolve().parents[1]
SAMPLE = REPO / "tests" / "fixtures" / "wavenet_sample.csv"
NOW = datetime(2026, 12, 11, 1, 10, tzinfo=UTC)
BOURNEMOUTH_PIER = (50.7155, -1.8746)       # about 14 km from the Poole Bay buoy
SUNDERLAND = (54.92, -1.37)                 # about 40 km from the Tyne Tees buoy


@pytest.fixture(autouse=True)
def readings():
    wn.load(str(SAMPLE), now=NOW)
    yield
    wn.use(None)


def test_each_buoys_latest_half_hour_with_period_and_temperature_from_the_same_one():
    latest = wn.parse(SAMPLE.read_text(encoding="utf-8"))
    poole = latest["POOLEBAYWN"]
    assert poole["t"] == datetime(2026, 12, 11, 0, 30, tzinfo=UTC)
    assert round(poole["Hm0"], 2) == 1.30 and round(poole["Tpeak"], 1) == 7.4 and poole["TEMP"] == 11.5
    assert set(latest) == {"POOLEBAYWN", "SCARWTHRWN", "TYNETEESWN"}


def test_the_nearest_named_buoy_within_25_km_in_england_and_wales_only():
    got = wn.pick(BOURNEMOUTH_PIER, "england", now=NOW)
    assert got["name"] == "Poole Bay" and 10 < got["km"] < 20
    assert wn.pick(SUNDERLAND, "england", now=NOW) is None          # Tyne Tees is offshore, past 25 km
    assert wn.pick(BOURNEMOUTH_PIER, "scotland", now=NOW) is None
    assert wn.pick(None, "england", now=NOW) is None


def test_nothing_from_a_reading_over_three_hours_old_and_no_further_buoy_instead():
    assert wn.pick(BOURNEMOUTH_PIER, "england", now=datetime(2026, 12, 11, 3, 30, tzinfo=UTC))
    assert wn.pick(BOURNEMOUTH_PIER, "england", now=datetime(2026, 12, 11, 3, 31, tzinfo=UTC)) is None


def test_a_feed_that_is_down_or_off_shows_nothing_and_does_not_stop_the_build(tmp_path, monkeypatch):
    def down(url):
        raise OSError("refused")
    from dipcast import config
    monkeypatch.setattr(config, "CACHE", tmp_path)
    assert wn.load("https://data-api.cefas.co.uk/x", fetch=down, now=NOW)["state"] == "unavailable"
    assert wn.pick(BOURNEMOUTH_PIER, "england", now=NOW) is None
    assert wn.load("off")["state"] == "off" and wn.pick(BOURNEMOUTH_PIER, "england", now=NOW) is None
    assert wn.load(str(tmp_path / "missing.csv"))["state"] == "unavailable"


def test_one_request_then_the_cache_for_25_minutes(tmp_path, monkeypatch):
    from dipcast import config
    monkeypatch.setattr(config, "CACHE", tmp_path)
    asked = []

    def fetch(url):
        asked.append(url)
        return SAMPLE.read_text(encoding="utf-8")
    now = datetime.now(UTC)
    assert wn.load(wn.URL, fetch=fetch, now=now)["buoys"] == 3
    assert wn.load(wn.URL, fetch=fetch, now=now)["buoys"] == 3
    assert len(asked) == 1


def test_the_words_name_the_buoy_not_the_beach():
    chosen = wn.pick(BOURNEMOUTH_PIER, "england", now=NOW)
    text = "\n".join(wn.section(chosen, "9 miles south-east"))
    assert "<strong>Waves about 1.3&nbsp;m, every 7 seconds; sea 11.5&nbsp;°C.</strong>" in text
    assert "Measured at the Poole Bay wave buoy, 9 miles south-east of this beach, 00:30 to 01:00 on Fri 11 Dec." in text
    assert "not at this beach" in text and "says nothing about whether to swim" in text
    assert "Open Government Licence v3.0" in text and "© Crown copyright 2026" in text and wn.HOLDING in text
    assert 'data-until="2026-12-11T03:30:00Z"' in text and ".remove()" in text
    assert "safe" not in text.lower() and "—" not in text
    assert text.startswith('<section id="waves"') and text.count("</section>") == 1


def test_the_water_page_puts_it_after_the_lifeguards_and_before_the_tide(monkeypatch):
    snapshot = json.loads((REPO / "tests" / "fixtures" / "water_pages.json").read_text())["coastal"]
    site = snapshot["sites"][0]
    monkeypatch.setattr(wn, "datetime", type("D", (datetime,), {"now": staticmethod(lambda tz=None: NOW)}))
    page = water_pages.body("england", site, snapshot, at=BOURNEMOUTH_PIER, now=NOW)
    assert 'id="waves"' in page
    assert page.index("On record for this water") < page.index('id="waves"') < page.index("What these lines are")
    if 'id="lifeguards"' in page:
        assert page.index('id="lifeguards"') < page.index('id="waves"')
    if 'id="tide-times"' in page:
        assert page.index('id="waves"') < page.index('id="tide-times"')
    assert 'id="waves"' not in water_pages.body("wales", site, snapshot, now=NOW)       # no position


def test_the_data_credits_name_cefas():
    terms = (REPO / "src" / "dipcast" / "pages" / "terms.html").read_text()
    assert "Cefas WaveNet" in terms and wn.HOLDING in terms
