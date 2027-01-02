"""The swim map's switch (scripts/build_site.py, write_swim_map): off, nothing differs; on, it has all it asks for."""

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)


def test_off_unless_asked_for(tmp_path):
    assert bs.config.SWIM_MAP == ""
    assert bs.write_swim_map(tmp_path) == 0 and not (tmp_path / "swims").exists()


def test_switching_it_off_takes_the_folder_away(tmp_path):
    assert bs.write_swim_map(tmp_path, on="1") > 0
    bs.write_swim_map(tmp_path, on="")
    assert not (tmp_path / "swims").exists()


def test_on_it_has_every_file_its_page_asks_for(tmp_path):
    bs.write_swim_map(tmp_path, on="1")
    out, site = tmp_path / "swims", ROOT / "src/dipcast/site"
    page = (out / "index.html").read_text()
    for asked in re.findall(r'(?:src|href)="([^"#]+\.(?:js|css|svg))"', page):
        assert (site / asked[3:] if asked.startswith("../") else out / asked).is_file(), asked
    for f in ("app.js", "picture.js", "app.css"):
        for asked in re.findall(r"""img/[a-z]+(?:-[a-z]+)?\.webp""", (out / f).read_text()):
            assert (out / asked).is_file(), asked


def test_the_year_and_the_print_only_with_all(tmp_path):
    bs.write_swim_map(tmp_path, on="1")
    assert 'data-parts="map lakes picture"' in (tmp_path / "swims" / "index.html").read_text()
    bs.write_swim_map(tmp_path, on="all")
    assert 'data-parts="map lakes year picture print"' in (tmp_path / "swims" / "index.html").read_text()


def test_the_saved_page_links_to_it_only_when_it_is_on():
    app = (ROOT / "src/dipcast/site/preview/app.js").read_text()
    assert app.count('href=\\"swims/\\"') + app.count('href="swims/"') == 1 and "DATA.swim_map ? " in app


def test_the_privacy_notice_says_what_it_keeps():
    page = (ROOT / "src/dipcast/pages/privacy.html").read_text()
    said = bs.with_swim_map(page)
    assert "The swim map, linked from the Saved page" in said and "(swim map)." in said
