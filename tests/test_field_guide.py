"""field-guide/ (build_site.write_field_guide): nothing of it while the switch is off, a page of the site when on."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as bs  # noqa: E402

PAGES = ["field-guide/", "field-guide/why-rivers-rise-after-rain/", "field-guide/what-is-a-storm-overflow/",
         "field-guide/why-lakes-are-cold-below/"]


def test_off_there_is_no_folder(tmp_path, monkeypatch):
    monkeypatch.delenv(bs.FIELD_GUIDE_ENV, raising=False)
    (tmp_path / "field-guide").mkdir()   # one left from when it was on
    assert bs.write_field_guide(tmp_path) == [] and not (tmp_path / "field-guide").exists()
    assert re.search(r'^DIPCAST_FIELD_GUIDE = ', (ROOT / "switches.toml").read_text(), re.M)


def test_on_its_pages_are_pages_of_the_site(tmp_path, monkeypatch):
    monkeypatch.setenv(bs.FIELD_GUIDE_ENV, "1")
    assert bs.write_field_guide(tmp_path, root="https://example.org/") == PAGES
    for url in PAGES:
        page = (tmp_path / url / "index.html").read_text()
        assert f'<link rel="canonical" href="https://example.org/{url}">' in page
        assert "noindex" not in page and "{site}" not in page and "<!--sources-->" not in page
        assert page.count('<header class="top">') == 1 and 'class="phone-nav"' in page
        for ref in re.findall(r'(?:src|href)="((?:\.\./)*[\w-]+(?:/[\w-]+)*\.(?:js|webp|css))', page):
            target = (tmp_path / url / ref).resolve()
            if target.is_relative_to(tmp_path / "field-guide"):   # page.css and fonts are the site's own
                assert target.is_file(), f"{url}: {ref}"


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_sums_and_the_figures_in_words():
    subprocess.run(["node", "--test", str(ROOT / "tests" / "field_guide_models.test.mjs")], check=True, timeout=120)
