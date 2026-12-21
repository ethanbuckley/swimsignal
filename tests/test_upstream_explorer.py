"""The upstream explorer's switch (scripts/build_site.py, write_upstream_explorer; docs/UPSTREAM-EXPLORER-2026-12.md)."""

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)


def test_off_unless_asked_for(tmp_path):
    assert bs.config.UPSTREAM_EXPLORER is False
    assert bs.write_upstream_explorer(tmp_path) == 0 and not (tmp_path / "upstream-explorer").exists()


def test_switching_it_off_takes_the_folder_away(tmp_path):
    assert bs.write_upstream_explorer(tmp_path, on=True) > 0
    bs.write_upstream_explorer(tmp_path, on=False)
    assert not (tmp_path / "upstream-explorer").exists()


def test_on_it_has_all_it_asks_for_and_asks_not_to_be_listed(tmp_path):
    bs.write_upstream_explorer(tmp_path, on=True)
    out = tmp_path / "upstream-explorer"
    page = (out / "index.html").read_text()
    assert 'name="robots" content="noindex, nofollow"' in page and "A trial, not a live page." in page
    for asked in re.findall(r'(?:src|href)="([a-z.]+\.(?:js|css))"', page):
        assert (out / asked).is_file(), asked
    places = [p for p in json.loads((out / "data" / "index.json").read_text())["places"] if "latest" in p["files"]]
    assert len(places) == 4
    for p in places:
        for k in ("latest", "replay"):
            assert (out / "data" / f"{p['id']}.{k}.json").is_file()


def test_no_live_page_links_to_it():
    for f in [*(ROOT / "src/dipcast/pages").glob("*.html"), *(ROOT / "src/dipcast/site").glob("*.html"), *(ROOT / "src/dipcast/site").glob("*.js"), *(ROOT / "src/dipcast/site/preview").iterdir()]:
        if f.suffix in (".html", ".js"):
            assert "upstream-explorer" not in f.read_text(), f.name
