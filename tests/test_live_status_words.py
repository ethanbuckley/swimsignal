"""What a swimmer reads about the live-status switch (docs/LIVE-FORECAST-2026-12.md): nothing new while it is off; with
it on, the published data names the companies it covers and the method page says what the forecast then uses, with the
United Utilities caveat only where United Utilities is covered."""

import importlib
from pathlib import Path

import pytest

from dipcast import config
from dipcast.model import live_status as ls

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "src" / "dipcast" / "pages" / "methods.html").read_text()


@pytest.fixture
def switch(monkeypatch):
    def set_to(value: str | None):
        if value is None:
            monkeypatch.delenv("DIPCAST_LIVE_STATUS", raising=False)
        else:
            monkeypatch.setenv("DIPCAST_LIVE_STATUS", value)
        importlib.reload(config)
    yield set_to
    monkeypatch.delenv("DIPCAST_LIVE_STATUS", raising=False)
    importlib.reload(config)


def test_off_the_data_and_the_method_page_are_as_before(switch):
    import build_site as bs
    switch(None)
    assert ls.switch_doc() is None
    assert PAGE.count(bs.LIVE_STATUS_MARK) == 1
    assert bs.with_live_status(PAGE) == PAGE.replace(bs.LIVE_STATUS_MARK, "")
    switch("Northumbrain")   # a typo covers no company, so it says nothing either
    assert ls.switch_doc() is None and "live-status-inputs" not in bs.with_live_status(PAGE)
    with pytest.raises(ValueError):
        bs.with_live_status(bs.with_live_status(PAGE))   # the marker is gone: a second pass cannot place it


def test_on_for_two_companies_the_page_names_them_and_leaves_out_united_utilities_caveat(switch):
    import build_site as bs
    switch("wessex, northumbrian")
    assert ls.switch_doc() == {"model": "live-status-v1", "companies": ["Northumbrian Water", "Wessex Water"]}
    on = bs.with_live_status(PAGE)
    assert on.count('id="live-status-inputs"') == 1 and bs.LIVE_STATUS_MARK not in on
    para = on[on.index('id="live-status-inputs"'):].split("</p>")[0]
    assert "For Northumbrian Water and Wessex Water's overflows" in para
    assert "no more than 8 hours apart" in para and "worked out as above" in para
    assert "United Utilities" not in para
    assert "not polls" in para, "the tests used the EA's complete record, which the page must say"


def test_on_for_all_nine_the_page_carries_the_united_utilities_caveat(switch):
    import build_site as bs
    switch("1")
    assert ls.switch_doc()["companies"] == list(ls.ENGLISH_NINE)
    para = bs.live_status_method(ls.switch_doc()["companies"])
    assert para.startswith('<p id="live-status-inputs">For the nine English water companies\' overflows')
    assert "except at United Utilities after today, where it was no better" in para


def test_the_words_avoid_what_the_site_never_says():
    import build_site as bs
    para = bs.live_status_method(list(ls.ENGLISH_NINE)).lower()
    for word in ("safe", "clean", "—"):
        assert word not in para
