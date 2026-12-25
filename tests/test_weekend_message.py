"""The switch, the file and the privacy words for Your weekend on the water (push/README.md, "Your weekend on the water")."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from test_watch import _build_site

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "suits_spots.json"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")


def test_the_switch(monkeypatch):
    bs = _build_site()
    monkeypatch.setenv(bs.PUSH_URL_ENV, "https://push.example/")
    monkeypatch.setenv(bs.PUSH_KEY_ENV, "B" * 87)
    for value, want in (("1", True), ("true", True), ("", None), ("0", None), ("yes", None)):
        monkeypatch.setenv(bs.PUSH_WEEKEND_ENV, value)
        assert bs.push_config().get("weekend") is want, value


def test_it_is_off_in_the_repository():
    import tomllib
    assert tomllib.loads((ROOT / "switches.toml").read_text())["DIPCAST_PUSH_WEEKEND"] == ""


def test_the_privacy_notice_says_it_only_when_on():
    bs = _build_site()
    text = (bs.STATIC / "privacy.html").read_text()
    for others in (False, True):
        kw = dict(dates=others, advice=others, clears=others, suits=others, watch=others)
        off, on = bs.with_push(text, True, **kw), bs.with_push(text, True, **kw, weekend=True)
        for before, _ in bs.PUSH_WEEKEND_SWAPS:
            assert off.count(before) == 1, before
        assert "Your weekend on the water" not in off
        assert "the record also holds your limits" in on and "until that Sunday night" in on and "Your weekend on the water)." in on
        assert on.count("An alert can be late or not come at all") == off.count("An alert can be late or not come at all")
    assert "Your weekend on the water" not in bs.with_push(text, False, email=True, weekend=True)   # push alerts only


@needs_node
def test_the_file_is_written_only_with_the_switch_and_a_failure_leaves_none(tmp_path, monkeypatch):
    bs = _build_site()
    (tmp_path / "data" / "hourly").mkdir(parents=True)
    out = tmp_path / "data" / "weekend.json"
    out.write_text("an old one")
    for push in (None, {"url": "x"}):
        assert bs.write_weekend(tmp_path, "https://example.org/", push) is False and not out.exists()
    said = []
    monkeypatch.setattr(bs, "announce", said.append)
    assert bs.write_weekend(tmp_path, "https://example.org/", {"weekend": True}) is False   # no spots.json
    assert not out.exists() and "weekend.json not written" in said[0]
    shutil.copy(FIXTURE, tmp_path / "data" / "spots.json")
    assert bs.write_weekend(tmp_path, "https://example.org/", {"weekend": True}) is True
    doc = json.loads(out.read_text())
    assert doc["places"] and all("h" not in p for p in doc["places"].values())   # no weather read: the Worker then says nothing
    assert "weekend.json" in bs.WRITTEN_AFTER_PAGES


@needs_node
def test_the_alerts_file_lets_the_worker_send_only_when_the_build_says(tmp_path):
    doc, got = json.loads(FIXTURE.read_text()), {}
    for name, push in (("off", {"url": "https://p.example/", "key": "k"}), ("on", {"url": "https://p.example/", "key": "k", "weekend": True})):
        (tmp_path / "spots.json").write_text(json.dumps({**doc, "push": push}))
        subprocess.run(["node", str(ROOT / "scripts" / "alerts.js"), str(tmp_path / "spots.json"), str(tmp_path / f"{name}.json"), "https://example.org/"], check=True, timeout=60)
        got[name] = json.loads((tmp_path / f"{name}.json").read_text())
    assert got["on"].pop("weekend_alerts") is True
    assert got["on"] == got["off"]
