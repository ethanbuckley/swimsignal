"""The app's data says when tips are on, so the app's own foot and Home can link the support page
(tests/site_support.test.cjs). Without it the link add_support_links writes into the prerender was
drawn over once app.js ran, and no swimmer page linked the tip page (found 20 December 2026)."""
import re
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "scripts" / "build_site.py").read_text()


def test_spots_doc_carries_support_only_with_tips_on():
    doc = SRC[SRC.index('doc = {"generated_at": generated.isoformat()'):]
    doc = doc[:doc.index('"spots": results}')]
    assert re.search(r'\*\*\(\{"support": "support\.html"\} if support_url\(\) else \{\}\)', doc)


def test_support_url_accepts_only_a_ko_fi_page(monkeypatch):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import build_site
    monkeypatch.setenv("DIPCAST_KOFI_URL", "https://ko-fi.com/ethanbuckley")
    assert build_site.support_url() == "https://ko-fi.com/ethanbuckley"
    monkeypatch.setenv("DIPCAST_KOFI_URL", "https://evil.example/ko-fi.com/x")
    assert build_site.support_url() is None
    monkeypatch.delenv("DIPCAST_KOFI_URL")
    assert build_site.support_url() is None
