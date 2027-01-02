"""choose/, "Choose where to swim" (build_site.write_choose_map): nothing of it while the switch is off, no page without
the rules for places it must not offer."""
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as bs  # noqa: E402


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def a_site(tmp_path):
    for f, d in {"data/spots-lite.json": {"generated_at": "2026-12-27T08:00:00Z", "spots": []},
                 "water/index.json": {"waters": [["Ainsdale", "ukd5300-41300", "England", 53.6, -3.06, "sea", 1]]}}.items():
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text(json.dumps(d))
    return tmp_path


def test_off_by_default_with_no_page_and_no_link(tmp_path, monkeypatch):
    monkeypatch.delenv(bs.CHOOSE_ENV, raising=False)
    site = a_site(tmp_path)
    (site / "choose").mkdir()   # one left from when it was on
    assert bs.write_choose_map(site) is False and not (site / "choose").exists()
    assert "data-choose" not in bs.redesign_shell((bs.PREVIEW / "index.html").read_text(), "./", live=True)
    assert re.search(r'^DIPCAST_CHOOSE_MAP = ', (ROOT / "switches.toml").read_text(), re.M)


@needs_node
def test_on_it_is_a_page_of_the_site(tmp_path, monkeypatch):
    monkeypatch.setenv(bs.CHOOSE_ENV, "1")
    site = a_site(tmp_path)
    assert bs.write_choose_map(site, root="https://example.org/") is True
    page = (site / "choose" / "index.html").read_text()
    assert "noindex" not in page and '<link rel="canonical" href="https://example.org/choose/">' in page and page.count("<title>") == 1
    for name in bs.CHOOSE_FILES:
        assert re.search(rf'"choose/{re.escape(name)}\?v=[0-9a-f]{{8}}"', page) and (site / "choose" / name).is_file()
    assert [p["name"] for p in json.loads((site / "choose" / "places.json").read_text())["places"]] == ["Ainsdale"]
    assert 'data-home="" data-choose="1"' in bs.redesign_shell((bs.PREVIEW / "index.html").read_text(), "./", live=True)


@needs_node
def test_if_its_places_cannot_be_made_the_address_opens_the_map(tmp_path, monkeypatch):
    monkeypatch.setenv(bs.CHOOSE_ENV, "1")
    assert bs.write_choose_map(tmp_path) is False   # nothing built to read
    assert "../?view=map" in (tmp_path / "choose" / "index.html").read_text()
    assert not (tmp_path / "choose" / "places.json").exists()


@needs_node
def test_swim_hours_are_written_only_while_their_switch_is_on(tmp_path, monkeypatch):
    monkeypatch.setenv(bs.CHOOSE_ENV, "1")
    monkeypatch.delenv("DIPCAST_SWIM_WINDOW", raising=False)
    site = a_site(tmp_path)
    hours = {"start": "2026-12-27T08:00:00Z", "hours": 4, "light": [{"date": "2026-12-27", "sunrise": "08:10", "sunset": "16:00"}],
             "hourly": {"wind": [5, 6, 7, 8], "gust": [9, 9, 9, 9], "rain": [0, 0, 0, 0]}}
    (site / "water" / "hours").mkdir(parents=True)
    (site / "water" / "hours" / "ukd5300-41300.json").write_text(json.dumps(hours))
    bs.write_choose_map(site)
    assert not (site / "choose" / "hours.json").exists() and "hours" not in json.loads((site / "choose" / "places.json").read_text())
    monkeypatch.setenv("DIPCAST_SWIM_WINDOW", "1")
    bs.write_choose_map(site, actions="https://actions.example.org/")
    assert json.loads((site / "choose" / "places.json").read_text())["hours"] == 1
    assert list(json.loads((site / "choose" / "hours.json").read_text())["places"]) == ["ukd5300-41300"]
    page = (site / "choose" / "index.html").read_text()
    assert re.search(r'"choose/swimwindow\.js\?v=[0-9a-f]{8}"', page) and (site / "choose" / "swimwindow.js").is_file()
    assert '<meta name="swimsignal-actions" content="https://actions.example.org/">' in page
