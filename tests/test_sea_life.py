"""Sea life recorded offshore on a coastal bathing water's page (docs/DESIGN.md, "Sea life and jellyfish on a beach's
page", 20 December 2026): dated, regional, never placed, and jellyfish guidance whether or not any are recorded."""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from dipcast import sea_life, water_tiles  # noqa: E402

import make_sea_life as ms  # noqa: E402


def rec(sp, name, year, month, *, family="", classs="", lic="CC-BY"):
    return {"species": sp, "vernacularName": name, "year": year, "month": str(month), "license": lic, "family": family,
            "classs": classs, "dataResourceUid": "dr9", "dataResourceName": "Mammal records", "dataProviderName": "Mammal Society"}


RECS = [rec("Halichoerus grypus", "Grey Seal", 2025, 8, family="Phocidae"),
        rec("Halichoerus grypus", "Grey Seal", 2026, 8, family="Phocidae"),
        rec("Delphinus delphis", "Common Dolphin", 2024, 6, family="Delphinidae"),
        rec("Mola mola", "Sun-fish", 2018, 7),
        rec("Aurelia aurita", "Moon jelly", 2020, 6, classs="Scyphozoa"),
        rec("Tursiops truncatus", "Bottle-nosed Dolphin", 2024, 5, family="Delphinidae", lic="CC-BY-NC"),
        rec("Gadus morhua", "Cod", 2024, 5)]


def doc(rows=None):
    got, sets = ms.summarise(RECS)
    if rows is not None:
        got["species"] = rows
    got["fetched"] = "2026-12-20"
    return {"waters": {"ukk3": got}, "datasets": sets, "kinds": [[k, label] for k, label, _ in ms.KINDS],
            "nbn": {"first_year": 2017, "last_year": 2026, "radius_km": 25}}


def test_only_the_animals_asked_for_under_open_licences_and_no_position():
    got, sets = ms.summarise(RECS)
    names = [r[0] for r in got["species"]]
    assert names == ["Delphinus delphis", "Halichoerus grypus", "Mola mola", "Aurelia aurita"]
    assert "Tursiops truncatus" not in names and "Gadus morhua" not in names
    seal = got["species"][1]
    assert seal[3:7] == [2, 2, "2026-08", "000000020000"]
    assert "decimalLatitude" not in str(got) and set(sets) == {"dr9"}


def test_the_face_and_sheet_are_dated_regional_and_never_live():
    got = sea_life.near("ukk3", doc())
    label, value, line = sea_life.face(got)
    assert value == "4" and "Common Dolphin (Jun 2024)" in line and "not a live sighting" in line and "25 km" in line
    html = "\n".join(sea_life.sheet(got))
    for said in ("It is not where it is now", "may well be here", "blurs seal, whale and dolphin records to squares 10&nbsp;km",
                 "never places them more closely", "Grey Seal</b>: 2 records in 2 years, the latest Aug 2026; most often in August",
                 sea_life.NHS_STINGS, sea_life.MCS_JELLYFISH, "Do not touch a jellyfish", "but not checked by a recorder or passed on to one",
                 "Mammal records (Mammal Society)"):
        assert said in html, said
    assert "safe" not in html.lower()


def test_no_jellyfish_record_is_never_said_as_no_jellyfish():
    got = sea_life.near("ukk3", doc(rows=[]))
    assert sea_life.face(got)[1] == "None kept"
    html = "\n".join(sea_life.sheet(got))
    assert "No open jellyfish record" in html and "That does not mean there are none" in html
    assert sea_life.NHS_STINGS in html


def test_only_coast_and_estuary_pages_get_the_tile(monkeypatch):
    monkeypatch.setattr(sea_life, "_held", lambda: doc())
    assert "Sea life recorded offshore" in water_tiles.sea_life_tile({"id": "ukk3", "kind": "coast"})
    assert water_tiles.sea_life_tile({"id": "ukk3", "kind": "lake"}) == ""
    assert water_tiles.sea_life_tile({"id": "elsewhere", "kind": "coast"}) == ""
