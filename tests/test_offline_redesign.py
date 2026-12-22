"""Where the redesign is the site, the offline copy stores what its pages load on a first visit (sw.js PAGE_FILES)."""
import json
import re
import subprocess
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


def test_a_first_visit_stores_nothing_the_redesign_never_asks_for(tmp_path, monkeypatch):
    """The worker fetches its list while the first page is still loading, so the earlier app's scripts and typefaces,
    about 1 MB, stay off it (22 December 2026)."""
    monkeypatch.setenv(build_site.REDESIGN_ENV, "1")
    build_site.copy_app_files(tmp_path, stamp="abc12345")
    read = ("const vm=require('vm'),c=vm.createContext({self:{addEventListener(){}},URL});"
            "vm.runInContext(require('fs').readFileSync(process.argv[1],'utf8'),c);"
            "process.stdout.write(vm.runInContext('JSON.stringify(SHELL)',c))")
    shell = json.loads(subprocess.run(["node", "-e", read, str(tmp_path / "sw.js")], capture_output=True, text=True, check=True).stdout)
    assert set(stored(tmp_path)) <= set(shell) and len(shell) == len(set(shell))
    assert {"./", "data/spots-lite.json", "vendor/leaflet/leaflet.js", "page.css"} <= set(shell)
    assert not [f for f in shell if "?v=" in f or f.startswith("fonts/SourceS")]
