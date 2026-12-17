"""Toilets and car parks from OpenStreetMap (docs/DESIGN.md, "Toilets and car parks from OpenStreetMap", 11 Dec 2026):
the file's ODbL header, what the fetch keeps, a place's field, a water page's tile and the credits."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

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
    for kind in ("street_side", "lane", "garage_boxes", "layby"):   # a lay-by is not a car park (DESIGN.md)
        assert ma.usable(el("parking", parking=kind)) is None, kind
    assert ma.tagged({"amenity": "parking", "parking": "layby"}) is None
    assert ma.tagged({"amenity": "parking", "parking": "surface"})["kind"] == "parking"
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


def test_the_fetch_keeps_disabled_bays_and_tagged_beaches_and_slipways_only():
    bay = {"type": "node", "id": 3, "lat": 50.0, "lon": -5.0, "tags": {"amenity": "parking_space", "parking_space": "disabled"}}
    assert ma.usable(bay)["kind"] == "bay"
    assert ma.usable({**bay, "tags": {**bay["tags"], "access": "private"}}) is None
    beach = {"type": "way", "id": 4, "center": {"lat": 50.1, "lon": -5.1}, "tags": {"natural": "beach", "wheelchair": "yes"}}
    assert ma.usable(beach) == {"kind": "edge", "lat": 50.1, "lon": -5.1, "what": "beach", "wheelchair": "yes"}
    assert ma.usable({**beach, "tags": {"natural": "beach"}}) is None   # no tag says nothing either way
    slip = {"type": "node", "id": 5, "lat": 50.0, "lon": -5.0, "tags": {"leisure": "slipway", "wheelchair": "limited"}}
    assert ma.usable(slip)["what"] == "slipway"
    assert ma.usable(el("parking", **{"capacity:disabled": "4"}))["capacity:disabled"] == "4"
    assert (ma.spaces({"capacity:disabled": "4"}), ma.spaces({"capacity:disabled": "yes"}),
            ma.spaces({"capacity:disabled": "0"}), ma.spaces({})) == (4, True, 0, 0)


def test_getting_in_keeps_the_nearest_accessible_toilet_and_disabled_parking_beyond_the_nearest_three():
    items = {"t1": {"kind": "toilets", "lat": 50.0, "lon": -5.0},
             "t2": {"kind": "toilets", "lat": 50.003, "lon": -5.0, "wheelchair": "no"},
             "t3": {"kind": "toilets", "lat": 50.006, "lon": -5.0, "wheelchair": "designated"},
             "p1": {"kind": "parking", "lat": 50.001, "lon": -5.0, "capacity:disabled": "0"},
             "p2": {"kind": "parking", "lat": 50.004, "lon": -5.0, "capacity:disabled": "3"},
             "b1": {"kind": "bay", "lat": 50.008, "lon": -5.0},
             "e1": {"kind": "edge", "what": "slipway", "lat": 50.002, "lon": -5.0, "wheelchair": "yes"},
             "e2": {"kind": "edge", "what": "beach", "lat": 50.01, "lon": -5.0, "wheelchair": "yes"}}
    got = ma.found((50.0, -5.0), items)
    assert [k for k, _ in got["wc"]] == ["t3"] and [k for k, _ in got["badge"]] == ["p2"]
    assert [k for k, _ in got["edge"]] == ["e1"]   # the beach is 1.1 km off, past EDGE_M


def test_access_only_adds_the_keys_and_leaves_the_toilets_and_car_parks_alone():
    doc = json.loads(json.dumps(DOC))
    items = {"n1": {"kind": "toilets", "lat": 50.21, "lon": -5.48, "fee": "no", "wheelchair": "yes"},
             "w9": {"kind": "parking", "lat": 50.2101, "lon": -5.4801, "capacity:disabled": "2"}}
    got = ma.merge_access(doc, {"spots": {"wharfe": (50.21, -5.48)}, "waters": {"new": (50.21, -5.48)}}, items)
    assert got["spots"]["wharfe"]["toilets"] == [["n1", 204]] and got["spots"]["wharfe"]["parking"] == [["w2", 347]]
    assert got["spots"]["wharfe"]["wc"] == [["n1", 0]] and got["spots"]["wharfe"]["badge"] == [["w9", 13]]
    assert got["waters"]["new"]["toilets"] == [] and got["waters"]["new"]["wc"] == [["n1", 0]]
    assert got["items"]["n1"]["wheelchair"] == "yes" and got["items"]["w9"]["capacity:disabled"] == "2"
    assert got["items"]["w2"]["name"] == "Porthmeor"
    assert 'nwr[amenity=toilets][wheelchair]' in ma.query(
        [(50.0, -5.0)], True) and 'nwr[amenity~"^(toilets|parking)$"]' not in ma.query([(50.0, -5.0)], True)


ACC = {**DOC, "items": {**DOC["items"],
                        "n5": {"kind": "toilets", "lat": 50.211, "lon": -5.482, "name": "Harbour", "wheelchair": "yes"},
                        "n6": {"kind": "bay", "lat": 50.2105, "lon": -5.4805}},
       "waters": {"ukk3": {**DOC["waters"]["ukk3"], "wc": [["n5", 431]], "badge": [["n6", 118]]},
                  "only": {"toilets": [], "parking": [], "badge": [["n6", 90]]}}}


def test_the_access_face_leads_with_the_accessible_toilet_and_never_says_not_accessible():
    got = amenities.near("waters", "ukk3", ACC)
    assert amenities.access_face(got) == ("Accessible toilet", "430 m",
                                          "Disabled parking 120 m: a disabled bay. As mapped, not checked.")
    only = amenities.near("waters", "only", ACC)
    assert amenities.access_face(only) == ("Disabled parking", "90 m", "A disabled bay. No accessible toilet mapped "
                                           "within 1 km. As mapped, not checked.")
    assert amenities.access_face(amenities.near("waters", "ukk3", DOC)) is None
    assert "not accessible" not in " ".join(amenities.access_sheet(got)).replace("not wheelchair accessible", "")


def test_a_water_page_gets_the_access_tile_only_where_mapped(monkeypatch):
    monkeypatch.setattr(amenities, "_held", lambda: ACC)
    html = water_tiles.access_tile("ukk3")
    assert '<section class="wt" id="access"' in html and "Accessible toilet and parking" in html
    assert "Harbour, 430 m, mapped wheelchair accessible." in html and "Disabled parking: 120 m, a disabled bay." in html
    assert "step-free" in html and "© OpenStreetMap contributors" in html
    assert water_tiles.access_tile("only").count('id="access"') == 1
    assert water_tiles.amenities_tile("only") == ""   # no toilets or car park: no toilets tile
    monkeypatch.setattr(amenities, "_held", lambda: DOC)
    assert water_tiles.access_tile("ukk3") == ""


def test_the_cells_round_a_point_hold_everything_in_reach_as_far_north_as_shetland():
    for at in ((49.9, -6.3), (54.0, -1.0), (54.69, -5.9999), (60.8, -0.8), (55.0, -8.0)):
        items = {f"{i}.{j}": {"kind": "toilets", "lat": at[0] + i * 0.001, "lon": at[1] + j * 0.002}
                 for i in range(-12, 13) for j in range(-12, 13)}
        near = ma.around(at, ma.grid(items))
        assert {k for k, x in items.items() if ma.metres(at, (x["lat"], x["lon"])) <= ma.REACH_M} <= set(near), at
        assert ma.found(at, near) == ma.found(at, items)
    items = {"a": {"kind": "toilets", "lat": 50.0, "lon": -5.0}, "b": {"kind": "toilets", "lat": 50.02, "lon": -5.0}}
    assert set(ma.in_reach([(50.0, -5.009), (53.0, -1.0)], items)) == {"a"}


def test_an_extract_is_read_in_passes_with_a_way_or_relation_at_the_middle_of_its_box(tmp_path):
    osmium = pytest.importorskip("osmium")
    from osmium.osm.mutable import Node, Relation, Way
    f = tmp_path / "tiny.osm.pbf"
    w = osmium.SimpleWriter(str(f))
    w.add_node(Node(id=1, location=(-5.0, 50.0), tags={"amenity": "toilets", "wheelchair": "yes"}))
    w.add_node(Node(id=2, location=(-5.0, 50.001), tags={"amenity": "parking", "access": "private"}))
    for i, (lo, la) in enumerate([(-5.002, 50.002), (-5.0, 50.002), (-5.0, 50.004), (-5.002, 50.004)]):
        w.add_node(Node(id=11 + i, location=(lo, la)))
    for i, (lo, la) in enumerate([(-5.004, 49.998), (-5.003, 49.998), (-5.003, 49.996)]):
        w.add_node(Node(id=21 + i, location=(lo, la)))
    for i, (lo, la) in enumerate([(-4.9, 50.0), (-4.89, 50.0), (-5.001, 50.0), (-5.001, 50.001)]):
        w.add_node(Node(id=31 + i, location=(lo, la)))
    w.add_way(Way(id=100, nodes=[11, 12, 13, 14, 11], tags={"amenity": "parking", "name": "Quay"}))
    w.add_way(Way(id=101, nodes=[21, 22, 23, 21]))
    w.add_way(Way(id=102, nodes=[31, 32], tags={"amenity": "parking"}))   # 7 km off
    w.add_way(Way(id=103, nodes=[33, 34], tags={"natural": "beach", "wheelchair": "limited"}))
    w.add_way(Way(id=104, nodes=[33, 34], tags={"leisure": "slipway"}))   # no wheelchair tag
    w.add_relation(Relation(id=200, members=[("w", 101, "outer")],
                            tags={"type": "multipolygon", "amenity": "parking", "capacity:disabled": "3"}))
    w.close()
    items, facts = ma.read_extract(f, [(50.0, -5.0)], log=lambda s: None)
    assert items == {"n1": {"kind": "toilets", "lat": 50.0, "lon": -5.0, "wheelchair": "yes"},
                     "w100": {"kind": "parking", "lat": 50.003, "lon": -5.001, "name": "Quay"},
                     "w103": {"kind": "edge", "lat": 50.0005, "lon": -5.001, "what": "beach", "wheelchair": "limited"},
                     "r200": {"kind": "parking", "lat": 49.997, "lon": -5.0035, "capacity:disabled": "3"}}
    assert facts["file"] == "tiny.osm.pbf"
    got = ma.found((50.0, -5.0), items)
    assert got["wc"] == [["n1", 0]] and got["badge"][0][0] == "r200" and got["edge"][0][0] == "w103"


def test_terms_and_the_data_licence_credit_openstreetmap():
    terms = (REPO / "src" / "dipcast" / "pages" / "terms.html").read_text()
    assert "<b>Public toilets and car parks near a place or a beach.</b>" in terms
    assert "© OpenStreetMap contributors</a>, <a href=\"https://opendatacommons.org/licenses/odbl/1-0/\">ODbL</a>" in terms
    assert "data/raw/amenities.json is under the Open Database Licence" in (REPO / "LICENSE-DATA.md").read_text()


def test_the_fetch_keeps_named_pubs_ice_cream_and_baths_unless_closed_to_the_public():
    # DESIGN.md, "Pubs, ice cream, baths, parks and nature near a place" (17 Dec 2026).
    pub = ma.tagged({"amenity": "pub", "name": "The Red Lion", "access": "customers"})
    assert pub == {"kind": "pub", "name": "The Red Lion"}, "a pub is for its customers: kept"
    assert ma.tagged({"shop": "ice_cream", "name": "Ices", "seasonal": "summer"})["kind"] == "icecream"
    assert ma.tagged({"amenity": "ice_cream", "name": "Ices"})["kind"] == "icecream"
    assert ma.tagged({"amenity": "public_bath", "name": "Tooting Lido"})["kind"] == "bath"
    assert ma.tagged({"leisure": "sauna", "name": "Lake Sauna"})["kind"] == "bath"
    assert ma.tagged({"leisure": "sauna", "name": "Gym Sauna", "access": "private"}) is None
    assert ma.tagged({"amenity": "pub"}) is None, "no name on the map: nothing to find it by"
    items = {"n1": {"kind": "pub", "lat": 50.0, "lon": -5.0, "name": "A"}, "n2": {"kind": "bath", "lat": 50.001, "lon": -5.0, "name": "B"}}
    got = ma.found((50.0, -5.0), items)
    assert got["pub"] == [["n1", 0]] and got["bath"] == [["n2", 111]] and got["icecream"] == []


def test_after_a_swim_reaches_a_place_and_a_water_page_only_where_mapped(monkeypatch):
    doc = {**DOC, "items": {**DOC["items"], "n3": {"kind": "pub", "lat": 50.2, "lon": -5.4, "name": "The Sloop"},
                            "n4": {"kind": "icecream", "lat": 50.2, "lon": -5.4, "name": "Moomaid"}},
           "waters": {"ukk3": {"toilets": [], "parking": [], "pub": [["n3", 90]], "icecream": [["n4", 40]]}}}
    got = amenities.near("waters", "ukk3", doc)
    assert [x["name"] for x in got["pub"]] == ["The Sloop"] and "bath" not in got
    assert amenities.after_face(got) == ("Ice cream", "40 m", "Moomaid. Also pub 90 m. As mapped, not checked.")
    assert amenities.after_face({"toilets": []}) is None
    monkeypatch.setattr(amenities, "_held", lambda: doc)
    tile = water_tiles.after_tile("ukk3")
    assert "After a swim" in tile and "The Sloop" in tile and "ODbL" in tile and "may have closed" in tile
    assert water_tiles.after_tile("nowhere") == ""
