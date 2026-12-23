"""data/watch.json and the switch for Watch my swims (src/dipcast/watch.py; push/README.md, "Watch my swims")."""

import importlib.util
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import pytest

from dipcast import coast_hours, watch

ROOT = Path(__file__).resolve().parents[1]
AT = "2026-12-17T09:30:00+00:00"


def _build_site():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    coast_hours.use(None)
    monkeypatch.delenv(coast_hours.ENV, raising=False)
    yield
    coast_hours.use(None)


def waves(at: str, **rows):
    """The hourly heights as coast_hours holds them, from midnight UK time on the day of `at`."""
    coast_hours.use({"waves": {"run": at[:10], "start": coast_hours.midnight(datetime.fromisoformat(at)),
                               "waters": {k: {"h": v} for k, v in rows.items()}}})


def spot(sid="a", **kw):
    return {"id": sid, "name": sid.upper(), "flood_alerts": [], "flow_state": None, **kw}


def test_rivers_names_only_places_with_something_to_say():
    flood = {"severity_level": 3, "severity": "Flood alert", "area": "Upper River Wharfe", "url": "https://x"}
    got = watch.rivers([spot(), spot("b", flood_alerts=[flood, flood]), spot("c", flood_alerts=None),
                        spot("d", flood_alerts=[{"severity": "Flood alert", "area": None}])], levels=False)
    assert got == {"b": {"floods": ["Flood alert: Upper River Wharfe"]}, "c": {"unread": True}}


def test_the_rivers_level_words_need_the_switch_and_a_gauge_that_was_looked_at():
    state = {"rloi": "8106", "station": "Ilkley", "rise_6h_m": 0.42}
    rows = [spot("a", flow_state="rising fast", river_state=state), spot("b", flow_state="high", river_state=state),
            spot("tidal", flow_state="rising fast", river_state={**state, "rloi": "7269"}), spot("none", river_state=state)]
    assert watch.rivers(rows, levels=False) == {}
    assert watch.rivers(rows, levels=True) == {"a": {"word": "rising fast", "station": "Ilkley", "rise_m": 0.42},
                                              "b": {"word": "high", "station": "Ilkley"}}
    assert "7269" not in watch.GAUGES


@pytest.mark.parametrize("at", [AT, "2026-07-01T09:30:00+00:00"])   # winter, and summer time
def test_each_days_highest_wave_between_7_and_19_uk_time(at, monkeypatch):
    h = [9.0] * 7 + [0.2] * 11 + [0.7] + [9.0] * 5 + [9.0] * 7 + [0.4] * 12 + [9.0] * 7
    waves(at, sea=h, gap=[None if k == 40 else x for k, x in enumerate(h)], short=[0.3] * 24)
    names = {"sea": "Bay", "gap": "Gap", "short": "Short", "inland": "Lake"}
    assert watch.beaches(names, datetime.fromisoformat(at)) == {}   # the hourly waves are off
    monkeypatch.setenv(coast_hours.ENV, "1")
    got = watch.beaches(names, datetime.fromisoformat(at))
    assert got == {"sea": {"name": "Bay", "m": [0.7, 0.4]}, "gap": {"name": "Gap", "m": [0.7, None]}, "short": {"name": "Short", "m": [0.3, None]}}


def test_the_file_is_written_only_with_the_switch_and_a_failure_leaves_none(tmp_path, monkeypatch):
    bs = _build_site()
    (tmp_path / "data").mkdir()
    out = tmp_path / "data" / "watch.json"
    out.write_text("an old one")
    for push in (None, {"url": "x"}):
        assert bs.write_watch(tmp_path, [spot()], [], AT, push) == 0 and not out.exists()
    monkeypatch.setenv(coast_hours.ENV, "1")
    waves(AT, sea=[0.5] * 50)
    assert bs.write_watch(tmp_path, [spot()], [{"sites": [{"id": "sea", "name": "Bay"}]}, None], AT, {"watch": True}) == 1
    assert json.loads(out.read_text()) == {"generated_at": AT, "dates": ["2026-12-17", "2026-12-18"], "rivers": {}, "beaches": {"sea": {"name": "Bay", "m": [0.5, 0.5]}}}
    assert "watch.json" in bs.WRITTEN_AFTER_PAGES   # so the data page of a page-only build is as a full build's
    said = []
    monkeypatch.setattr(bs, "announce", said.append)
    assert bs.write_watch(tmp_path, [{"no": "id", "flood_alerts": None}], [], AT, {"watch": True}) == 0
    assert not out.exists() and "watch.json not written" in said[0]


def test_the_switch(monkeypatch):
    bs = _build_site()
    monkeypatch.setenv(bs.PUSH_URL_ENV, "https://push.example/")
    monkeypatch.setenv(bs.PUSH_KEY_ENV, "B" * 87)
    for value, want in (("1", (True, None)), ("true", (True, None)), ("river", (True, True)), ("", (None, None)), ("0", (None, None)), ("yes", (None, None))):
        monkeypatch.setenv(bs.PUSH_WATCH_ENV, value)
        got = bs.push_config()
        assert (got.get("watch"), got.get("watch_rivers")) == want, value


def test_the_privacy_notice_says_it_only_when_on():
    bs = _build_site()
    text = (bs.STATIC / "privacy.html").read_text()
    for before, _ in bs.PUSH_WATCH_SWAPS:   # there once, before and after every other swap
        for others in (False, True):
            assert bs.with_push(text, True, dates=others, advice=others, clears=others, suits=others).count(before) == 1, before
    for others in (False, True):
        kw = dict(dates=others, advice=others, clears=others, suits=others)
        off, on, rivers = bs.with_push(text, True, **kw), bs.with_push(text, True, **kw, watch=True), bs.with_push(text, True, **kw, watch=True, watch_rivers=True)
        assert "Watch my swims" not in off
        assert "with your choices for Watch my swims if you turn it on (described below), the " in on
        assert "the identifiers of your saved beaches" in on and "Watch my swims)." in on
        assert bs.WATCH_RIVERS not in on and bs.WATCH_RIVERS in rivers
    assert "Watch my swims" not in bs.with_push(text, False, email=True, watch=True)   # push alerts only


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_the_alerts_file_lets_the_worker_send_only_when_the_build_says(tmp_path):
    doc = json.loads((ROOT / "tests" / "fixtures" / "suits_spots.json").read_text())
    got = {}
    for name, push in (("off", {"url": "https://p.example/", "key": "k"}), ("on", {"url": "https://p.example/", "key": "k", "watch": True})):
        (tmp_path / "spots.json").write_text(json.dumps({**doc, "push": push}))
        subprocess.run(["node", str(ROOT / "scripts" / "alerts.js"), str(tmp_path / "spots.json"), str(tmp_path / f"{name}.json"), "https://example.org/"], check=True, timeout=60)
        got[name] = json.loads((tmp_path / f"{name}.json").read_text())
    assert got["on"].pop("watch_alerts") is True
    assert got["on"] == got["off"]
