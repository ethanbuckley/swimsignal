"""Where the redesign is the site, the offline copy stores what its pages load on a first visit (sw.js PAGE_FILES)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402

PAGE = (build_site.PREVIEW / "index.html").read_text()


def stored(tmp_path) -> list[str]:
    build_site.copy_app_files(tmp_path, stamp="abc12345")
    return json.loads(re.search(r"const PAGE_FILES = (\[.*?\]);", (tmp_path / "sw.js").read_text()).group(1))


def test_every_script_and_stylesheet_is_stored(tmp_path, monkeypatch):
    monkeypatch.setenv(build_site.REDESIGN_ENV, "1")
    files = stored(tmp_path)
    named = re.findall(r'<script src="([^"]+)"', PAGE) + re.findall(r'<link rel="stylesheet" href="([^"]+)"', PAGE)
    assert "preview/app.js" in named and set(named) <= set(files)
    assert {"fonts/Figtree-latin.woff2", "plan/", "saved/"} <= set(files)


def test_every_stored_script_is_published(tmp_path, monkeypatch):
    monkeypatch.setenv(build_site.REDESIGN_ENV, "1")
    for f in stored(tmp_path):
        if f.endswith(".js") and not f.startswith("preview/"):
            assert (tmp_path / f).is_file(), f
        if f.startswith("preview/") and f.endswith((".js", ".css")):
            assert f.removeprefix("preview/") in build_site.PREVIEW_FILES, f


def test_nothing_extra_while_the_redesign_is_a_preview(tmp_path, monkeypatch):
    monkeypatch.delenv(build_site.REDESIGN_ENV, raising=False)
    assert stored(tmp_path) == []


def test_a_change_to_the_redesign_names_a_new_cache():
    for f in (build_site.PREVIEW, build_site.TEMPLATE.parent / "journal.js", build_site.TEMPLATE.parent / "levels.js"):
        assert f in build_site.SHELL_SOURCES
