"""discover/ and its links: nothing with the switch off, no dead link with it on."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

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
    assert re.findall(r'href="\.\./([^"]*)"', main) == ["spots.html", "beaches/"]
    nav = build_site.phone_nav("../", "discover/")
    assert nav.count("<a ") == 5 and "About" not in nav and 'aria-current="page"' in nav
    assert 'href="../discover/"' in html


def test_guide_cards_put_the_lake_district_first(tmp_path):
    for slug, stem in (("lake-district", "crummock"), ("scotland", "morlich")):
        (tmp_path / "guide" / slug).mkdir(parents=True)
        (tmp_path / "guide" / slug / f"{stem}.webp").write_bytes(b"x")
    cards = discover_page.guide_cards(tmp_path, [("scotland", "Scottish lochs and rivers"), ("lake-district", "The Lake District")])
    assert [c["slug"] for c in cards] == ["lake-district", "scotland"]


def test_finder_lists_only_places_with_a_page_and_says_what_is_not_known(tmp_path):
    from PIL import Image
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "spots.json").write_text(json.dumps({"spots": [
        {"id": "a", "name": "A", "kind": "river", "area": "Yorkshire", "lat": 53.9, "lon": -1.8, "classification": {"class": "poor", "year": 2026}},
        {"id": "gone", "name": "No page", "kind": "river", "lat": 53, "lon": -1}]}))
    (tmp_path / "water").mkdir()
    (tmp_path / "water" / "index.json").write_text(json.dumps({"waters": [["Llyn", "swim-llyn", "Wales", 52, -3, "place", 0]]}))
    for f in ("spot/a/index.html", "water/swim-llyn/index.html"):
        (tmp_path / f).parent.mkdir(parents=True)
        (tmp_path / f).write_text("x")
    Image.new("RGB", (400, 300)).save(tmp_path / "water" / "swim-llyn" / "photo.jpg")
    place = {"id": "swim-llyn", "kind": "Lake", "town": "Gwynedd", "tiles": [["Access", "Not confirmed", ""]],
             "photo": {"credit": "C", "licence": "CC BY-SA 2.0", "source": "https://example.test/p"}}
    rows, credits = discover_page.finder_rows(tmp_path, venues=[], places=[place])
    assert [(r["name"], r["type"], r["forecast"], r["note"]) for r in rows] == [
        ("A", "river", 1, "Water rated poor"), ("Llyn", "lake", 0, "Access not confirmed")]
    assert rows[1]["img"] == "discover/thumbs/swim-llyn.webp" and (tmp_path / rows[1]["img"]).exists()
    assert [c["name"] for c in credits] == ["Llyn"]
    assert discover_page.first_cards(rows) == []   # nothing poor or unconfirmed is put forward
    discover_page.write_finder(tmp_path, rows, credits)
    assert len(json.loads((tmp_path / "discover" / "places.json").read_text())["places"]) == 2


def test_the_town_box_knows_the_same_irish_cities_as_the_wider_search():
    js = (Path(__file__).resolve().parents[1] / "src" / "dipcast" / "site" / "placesearch.js").read_text()
    block = js.split("const CITIES = ")[1].split("];")[0]
    got = [[n, float(a), float(b)] for n, a, b in re.findall(r"\['(\w+)', ([\d.-]+), ([\d.-]+)\]", block)]
    assert got == discover_page.CITIES


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node")
def test_a_town_is_found_however_its_name_is_written():
    line = next(x for x in discover_page.SCRIPT.splitlines() if x.strip().startswith("const norm"))
    names = ["Y Bala", "Betws-y-coed", "King's Lynn", "St. Ives", "The Mumbles", "Ynys", "Tŷ-croes"]
    run = subprocess.run(["node", "-e", f"{line}\nconsole.log(JSON.stringify({json.dumps(names)}.map(norm)))"],
                         capture_output=True, text=True, check=True)
    assert json.loads(run.stdout) == ["bala", "betws y coed", "kings lynn", "st ives", "mumbles", "ynys", "ty croes"]
