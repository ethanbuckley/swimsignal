"""National parks, National Landscapes, open access land and protected nature sites from Natural England (docs/DESIGN.md,
"Pubs, ice cream, baths, parks and nature near a place", 17 Dec 2026): names as a page shows them, a place's field, a
water page's tile with its caveat and credit, and nothing said where nothing is found."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from dipcast import designations, water_tiles  # noqa: E402

import make_designations as md  # noqa: E402

DOC = {"spots": {"wharfe": {"park": "Yorkshire Dales", "access_m": 0, "nature": [["River Wharfe", "sssi", 0, "1003000"],
                                                                                    ["Grass Wood", "nnr", 640, ""]]},
                 "town": {"nature": [["Hollow Wood", "lnr", 300, "12"]]}},
       "waters": {"ukk3": {"landscape": "Cornwall", "access_m": 120}}}


def test_names_are_made_readable_and_lose_their_designation_letters():
    assert md.tidy("LAKE DISTRICT", "park") == "Lake District"
    assert md.tidy("NORTH YORK MOORS", "park") == "North York Moors"
    assert md.tidy("Derwent Water SSSI", "sssi") == "Derwent Water"
    assert md.tidy("Borrowdale Rainforest (NNR)", "nnr") == "Borrowdale Rainforest"
    assert md.tidy("ISLE OF WIGHT", "landscape") == "Isle of Wight"


def test_a_place_gets_what_is_found_with_the_credit_and_a_link_for_an_sssi(tmp_path):
    f = tmp_path / "d.json"
    f.write_text(__import__("json").dumps(DOC))
    results = [{"id": "wharfe"}, {"id": "elsewhere"}]
    assert designations.attach(results, f) == {"placed": 1}
    got = results[0]["outdoors"]
    assert got["park"] == "Yorkshire Dales" and got["access_m"] == 0 and "Natural England" in got["credit"]
    assert got["nature"][0]["link"].endswith("SiteCode=S1003000") and "link" not in got["nature"][1]
    assert "outdoors" not in results[1], "nothing found: nothing said"


def test_the_face_leads_with_the_park_then_the_landscape_then_a_site():
    assert designations.face(designations.near("spots", "wharfe", DOC)) == (
        "National park", "Yorkshire Dales", "River Wharfe here. Open access land here.")
    assert designations.face(designations.near("waters", "ukk3", DOC))[:2] == ("National Landscape", "Cornwall")
    assert designations.face(designations.near("spots", "town", DOC)) == ("Local Nature Reserve", "Hollow Wood", "300 m away.")
    assert designations.park_said("The Broads") == "The Broads"
    assert designations.park_said("Peak District") == "the Peak District National Park"


def test_a_water_page_gets_the_tile_with_the_caveat_and_the_ogl_credit_only_where_found(monkeypatch):
    monkeypatch.setattr(designations, "_held", lambda: DOC)
    tile = water_tiles.outdoors_tile("ukk3")
    assert "Parks, access and nature" in tile and "Cornwall National Landscape" in tile
    assert "does not give a right to swim" in tile and "Open Government Licence v3.0" in tile
    assert water_tiles.outdoors_tile("nowhere") == ""
    assert "not in a national park" not in tile.lower()


def test_tidy_names_read_as_written():
    """Natural England's names come in capitals or with "Of" and "Sssi"; a page shows them as people write them."""
    from make_designations import tidy

    assert tidy("FOREST OF BOWLAND", "landscape") == "Forest of Bowland"
    assert tidy("Isle Of Wight", "landscape") == "Isle of Wight"
    assert tidy("Seaton Dunes and Common Sssi", "lnr") == "Seaton Dunes and Common"
    assert tidy("WHITEHAWK/RACE HILL", "lnr") == "Whitehawk/Race Hill"
    assert tidy("Lee-on-the Solent to Itchen Estuary", "sssi") == "Lee-on-the Solent to Itchen Estuary"
