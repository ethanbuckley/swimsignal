"""discover/ and its links: nothing with the switch off, no dead link with it on."""

import re
import sys
from pathlib import Path

from dipcast import discover_page

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_site  # noqa: E402


def test_off_writes_nothing_and_changes_no_bar(tmp_path, monkeypatch):
    monkeypatch.delenv("DIPCAST_DISCOVER", raising=False)
    assert not build_site.write_discover(tmp_path, [], None, "https://example.test/")
    assert not (tmp_path / "discover").exists()
    assert "Discover" not in build_site.phone_nav() + build_site.site_header("")
    assert "About" not in build_site.phone_nav() and "About</a></nav>" in build_site.site_header("")   # About is in the header at every width


def test_on_links_only_the_pages_there_are(tmp_path, monkeypatch):
    monkeypatch.setenv("DIPCAST_DISCOVER", "1")
    for f in ("spots.html", "beaches/index.html"):
        (tmp_path / f).parent.mkdir(exist_ok=True)
        (tmp_path / f).write_text("x")
    assert build_site.write_discover(tmp_path, [], None, "https://example.test/")
    html = (tmp_path / "discover" / "index.html").read_text()
    main = html.split("<main")[1].split("</main>")[0]
    assert re.findall(r'href="\.\./([^"]*)"', main) == ["beaches/", "spots.html"]
    nav = build_site.phone_nav("../", "discover/")
    assert nav.count("<a ") == 5 and "About" not in nav and 'aria-current="page"' in nav
    assert 'href="../discover/"' in html


def test_guide_cards_put_the_lake_district_first(tmp_path):
    for slug, stem in (("lake-district", "crummock"), ("scotland", "morlich")):
        (tmp_path / "guide" / slug).mkdir(parents=True)
        (tmp_path / "guide" / slug / f"{stem}.webp").write_bytes(b"x")
    cards = discover_page.guide_cards(tmp_path, [("scotland", "Scottish lochs and rivers"), ("lake-district", "The Lake District")])
    assert [c["slug"] for c in cards] == ["lake-district", "scotland"]
