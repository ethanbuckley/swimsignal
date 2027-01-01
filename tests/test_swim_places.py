import importlib.util
import json
import re
from pathlib import Path

from dipcast import swim_places

PLACES = swim_places.read()


def _build_site():
    spec = importlib.util.spec_from_file_location("build_site", Path(__file__).parent.parent / "scripts" / "build_site.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_every_place_has_what_its_page_needs():
    assert PLACES and len({p["id"] for p in PLACES}) == len(PLACES)
    for p in PLACES:
        assert p["id"].startswith("swim-") and p["kind"] in swim_places.THIS and p["url"].startswith("https://") and p["checked"]
        assert 49 < p["lat"] < 61 and -8.5 < p["lon"] < 2
        assert "Lifeguards" in [t[0] for t in p["tiles"]], p["name"]


def test_page_gives_no_forecast_no_price_and_no_word_that_it_is_safe():
    for p in PLACES:
        html = swim_places.page(p, "", root="https://example.test/")
        assert "SwimSignal has no test or forecast for this place" in html and "£" not in html and "{{" not in html
        words = re.sub(r'href="[^"]*"', "", swim_places.body(p, None))  # an official page's address may say "stay-safe"
        assert not re.search(r"\b(safe|sheltered)\b", words, re.I), p["name"]
        assert ("openstreetmap.org/copyright" in html) == p["position"].startswith("osm:")


def test_a_near_water_is_never_this_places_result():
    near = {"spots": [], "waters": [{"id": "x1", "name": "Next <Bay>", "said": "under a mile west"}]}
    assert "Next &lt;Bay&gt;</a>" in swim_places.body(PLACES[0], near) and "Its results are not for this pool" in swim_places.body(PLACES[0], near)


def test_the_build_lists_places_beside_the_waters(tmp_path):
    bs = _build_site()
    bs.write_water_pages(tmp_path, {}, root="https://example.test/", places=PLACES[:2])
    index = json.loads((tmp_path / "water" / "index.json").read_text())
    assert [(w[1], w[5]) for w in index["waters"]] == [(p["id"], "place") for p in PLACES[:2]]
    assert all((tmp_path / "water" / p["id"] / "index.html").exists() for p in PLACES[:2])
    assert PLACES[0]["id"] in (tmp_path / "water" / "index.html").read_text()


def test_inland_places_speak_of_rivers_not_tides():
    inland = [p for p in PLACES if p["kind"] not in swim_places.SEA]
    assert inland
    for p in inland:
        body = swim_places.body(p, None)
        assert "the tide" not in body and "not a way in" in body and p["tiles"][0][0] == "Access", p["name"]
    assert 'id="places"' in swim_places.index_html(PLACES) and 'id="inland-places"' in swim_places.index_html(PLACES)
    assert 'id="places"' not in swim_places.index_html(inland)


def test_an_id_is_never_used_by_a_venue():
    from dipcast import venue_pages
    assert not {p["id"] for p in PLACES} & {v["id"] for v in venue_pages.read()}


def test_no_place_mentions_a_death():
    """Ethan, 26 December 2026: name the danger, never a death (docs/DESIGN.md)."""
    for p in PLACES:
        words = swim_places.body(p, None)   # the links too: a page must not send a reader to a report of one
        assert not re.search(r"\b(died|dies|dead(?![ -]end)|deaths?|drowned|fatal)\b|man-dies|body-", words, re.I), p["name"]


def test_every_inland_warning_names_an_official_page():
    # A page warns only of what a council, park, landowner, rescue service or agency says (Ethan, 26 December 2026).
    for p in swim_places.read(swim_places.INLAND):
        for w in (p.get("care"), p["advice"]):
            assert w is None or (len(w) == 4 and w[2].startswith("https://")), p["id"]
        assert "not about this place" in p["advice"][1]


def test_no_beach_page_repeats_an_official_scottish_water():
    # Kingsbarns Beach once had its own page 260 m from the official Kingsbarns water.
    rows = (Path(__file__).resolve().parents[1] / "data/raw/scotland_audit/sepa_bathing_waters_2026-12-15.psv").read_text()
    official = [(f[1], float(f[4]), float(f[5])) for f in (r.split("|") for r in rows.splitlines()) if f[0].isdigit()]
    for p in PLACES:
        for name, lat, lon in official:
            if p["name"] in (name, f"{name} Beach"):
                assert abs(p["lat"] - lat) > 0.01 or abs(p["lon"] - lon) > 0.02, p["id"]
