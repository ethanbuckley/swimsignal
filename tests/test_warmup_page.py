import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_site  # noqa: E402

from dipcast import warmup_page  # noqa: E402


def test_off_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("DIPCAST_WARMUP", raising=False)
    assert build_site.write_warmup(tmp_path, [], root="https://example.test/") == []
    assert not (tmp_path / "warm-up").exists()


def test_on_writes_the_page_with_ranges_for_rivers_only(tmp_path, monkeypatch):
    monkeypatch.setenv("DIPCAST_WARMUP", "1")
    results = [{"id": "x", "water_temp": {"temp_c": 7.8, "observed_at": "2026-12-29T09:00:00Z", "where": "</script>"}}]
    assert build_site.write_warmup(tmp_path, results, root="https://example.test/") == ["warm-up/"]
    page = (tmp_path / "warm-up" / "index.html").read_text()
    assert "When will my water warm up?" in page and "Beaches are not covered" in page
    assert "../spot/${p.id}/`" in page   # a place page is a folder: spot/<id>.html is not there
    assert '"where":"\\u003c/script>"' in page
    data = json.loads(warmup_page.DATA.read_text())
    assert data["allowed"]["lake"] == [] and data["allowed"]["river"]
    assert all(len(p[k]) == len(data["weeks"]) for p in data["places"] for k in ("mid", "low", "high"))
