import importlib.util
import json
from pathlib import Path

from dipcast import swim_places, venue_pages

VENUES = venue_pages.read()


def _build_site():
    spec = importlib.util.spec_from_file_location("build_site", Path(__file__).parent.parent / "scripts" / "build_site.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_every_venue_has_what_its_page_needs():
    assert VENUES and len({v["id"] for v in VENUES}) == len(VENUES)
    for v in VENUES:
        assert v["id"].startswith("venue-") and v["tiles"] and v["url"].startswith("http") and v["checked"]
        assert 49 < v["lat"] < 61 and -8.5 < v["lon"] < 2


def test_page_gives_no_forecast_and_no_price():
    for v in VENUES:
        html = venue_pages.page(v, "", root="https://example.test/")
        assert "SwimSignal has no forecast or test here" in html and "£" not in html
        assert "{{" not in html


def test_index_rows_are_venues():
    assert all(r[5] == "venue" and len(r) == 7 for r in venue_pages.rows(VENUES))


def test_the_build_lists_venues_beside_the_waters(tmp_path):
    bs = _build_site()
    bs.write_water_pages(tmp_path, {}, root="https://example.test/", venues=VENUES[:2])
    index = json.loads((tmp_path / "water" / "index.json").read_text())
    assert [w[1] for w in index["waters"]] == [v["id"] for v in VENUES[:2]]
    assert all((tmp_path / "water" / v["id"] / "index.html").exists() for v in VENUES[:2])
    assert VENUES[0]["id"] in (tmp_path / "water" / "index.html").read_text()


def test_a_photo_is_held_credited_and_copied_beside_its_page(tmp_path):
    with_photo = [x for x in VENUES + swim_places.read() if x.get("photo")]
    assert with_photo
    for x in with_photo:
        p = x["photo"]
        assert (venue_pages.PHOTOS / p["file"]).is_file() and p["credit"] and (p["licence"].startswith("CC ") or p["licence"] == "CC0")   # CC0: Creative Commons public domain
        assert p["source"].startswith("https://commons.wikimedia.org/") and p["licence_url"].startswith("https://creativecommons.org/")
        assert p["licence_url"] in venue_pages.figure(x)
    v = next(x for x in VENUES if x.get("photo"))
    _build_site().write_water_pages(tmp_path, {}, root="https://example.test/", venues=[v])
    assert (tmp_path / "water" / v["id"] / "photo.jpg").is_file()
