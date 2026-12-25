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
        assert p["id"].startswith("swim-") and p["kind"] in ("Tidal pool", "Beach") and p["url"].startswith("https://") and p["checked"]
        assert 49 < p["lat"] < 61 and -8.5 < p["lon"] < 2
        assert "Lifeguards" in [t[0] for t in p["tiles"]], p["name"]


def test_page_gives_no_forecast_no_price_and_no_word_that_it_is_safe():
    for p in PLACES:
        html = swim_places.page(p, "", root="https://example.test/")
        assert "SwimSignal has no test or forecast for this place" in html and "£" not in html and "{{" not in html
        assert not re.search(r"\b(safe|sheltered)\b", swim_places.body(p, None), re.I), p["name"]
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
