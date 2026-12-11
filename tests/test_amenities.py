"""Toilets and car parks from OpenStreetMap (docs/DESIGN.md, "Toilets and car parks from OpenStreetMap", 11 Dec 2026):
the file's ODbL header, what the fetch keeps, a place's field, a water page's tile and the credits."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from dipcast import amenities, water_tiles  # noqa: E402

import make_amenities as ma  # noqa: E402

DOC = {"reach_m": 1000, "credit": "© OpenStreetMap contributors", "licence": "Open Database Licence 1.0",
       "items": {"n1": {"kind": "toilets", "lat": 50.21, "lon": -5.48, "fee": "no"},
                 "w2": {"kind": "parking", "lat": 50.212, "lon": -5.481, "name": "Porthmeor", "fee": "yes"}},
       "spots": {"wharfe": {"toilets": [["n1", 204]], "parking": [["w2", 347]]}, "bare": {"toilets": [], "parking": []}},
       "waters": {"ukk3": {"toilets": [["n1", 204]], "parking": [["w2", 347]]}}}


def el(kind: str, **tags) -> dict:
    return {"type": "node", "id": 1, "lat": 50.0, "lon": -5.0, "tags": {"amenity": kind, **tags}}


def test_the_fetch_keeps_public_toilets_and_car_parks_only():
    assert ma.usable(el("toilets"))["kind"] == "toilets"
    assert ma.usable(el("parking", access="yes", fee="yes"))["fee"] == "yes"
    for access in ("private", "no", "customers", "permit", "residents"):
        assert ma.usable(el("toilets", access=access)) is None, access
    for kind in ("street_side", "lane", "garage_boxes"):
        assert ma.usable(el("parking", parking=kind)) is None, kind
    assert ma.usable(el("cafe")) is None
    way = {"type": "way", "id": 2, "center": {"lat": 50.1, "lon": -5.1}, "tags": {"amenity": "parking"}}
    assert (ma.usable(way)["lat"], ma.usable(way)["lon"]) == (50.1, -5.1)


def test_the_nearest_are_kept_within_reach_and_a_car_park_drawn_in_parts_counts_once():
    items = {"a": {"kind": "parking", "lat": 50.0, "lon": -5.0}, "b": {"kind": "parking", "lat": 50.0002, "lon": -5.0},
             "c": {"kind": "parking", "lat": 50.005, "lon": -5.0}, "d": {"kind": "parking", "lat": 50.02, "lon": -5.0}}
    got = ma.nearest((50.0, -5.0), items, "parking")
    assert [k for k, _ in got] == ["a", "c"]   # b is 22 m from a; d is 2.2 km off
    assert got[1][1] == 556


def test_the_committed_file_carries_its_licence_if_present():
    doc = amenities.read()
    if doc is None:   # not fetched yet
        return
    assert "Open Database Licence" in doc["licence"] and doc["credit"] == "© OpenStreetMap contributors"
    assert "OpenStreetMap" in doc["note"] and "ODbL" in doc["note"]
    used = {k for g in ("spots", "waters") for v in doc[g].values() for kind in v.values() for k, _ in kind}
    assert used <= set(doc["items"])


def test_a_place_gets_its_toilets_and_car_parks_with_the_credit(tmp_path):
    f = tmp_path / "amenities.json"
    f.write_text(json.dumps(DOC))
    results = [{"id": "wharfe"}, {"id": "bare"}, {"id": "new"}]
    got = amenities.attach(results, f)
    assert got == {"placed": 1, "missing": ["new"]}
    a = results[0]["amenities"]
    assert a["toilets"][0]["m"] == 204 and a["parking"][0]["name"] == "Porthmeor"
    assert a["credit"] == "© OpenStreetMap contributors" and a["licence"] == "ODbL 1.0"
    assert "amenities" not in results[1]


def test_the_face_leads_with_toilets_then_the_car_park():
    got = amenities.near("spots", "wharfe", DOC)
    assert amenities.face(got) == ("Toilets", "200 m", "Car park 350 m: Porthmeor. As mapped, not checked.")
    assert amenities.face({**got, "toilets": []})[:2] == ("Car park", "350 m")


def test_a_water_page_tile_has_the_list_the_caveat_and_the_credit(monkeypatch):
    monkeypatch.setattr(amenities, "_held", lambda: DOC)
    html = water_tiles.amenities_tile("ukk3")
    assert '<section class="wt" id="toilets"' in html and "Toilets and parking" in html
    assert '<span class="fig words">Toilets 200&nbsp;m</span>' in html
    assert "Porthmeor, 350 m, pay." in html and "openstreetmap.org/?mlat=50.21" in html
    assert "may be closed in winter, or gone" in html and "check before you rely" in html
    assert "© OpenStreetMap contributors" in html and "odbl" in html
    assert water_tiles.amenities_tile("none") == ""
    assert any("OpenStreetMap" in x for x in water_tiles.credits_seen(html))


def test_terms_and_the_data_licence_credit_openstreetmap():
    terms = (REPO / "src" / "dipcast" / "pages" / "terms.html").read_text()
    assert "<b>Public toilets and car parks near a place or a beach.</b>" in terms
    assert "© OpenStreetMap contributors</a>, <a href=\"https://opendatacommons.org/licenses/odbl/1-0/\">ODbL</a>" in terms
    assert "data/raw/amenities.json is under the Open Database Licence" in (REPO / "LICENSE-DATA.md").read_text()
