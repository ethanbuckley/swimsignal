"""Wildlife recorded nearby (docs/DESIGN.md, "Wildlife recorded nearby", 20 Dec 2026; docs/WILDLIFE-SOURCES-2026-12.md):
only open-licence records are kept, protected species are counted and never named, places are squares never points,
and the words say what a record is and is not."""

from __future__ import annotations

import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

from dipcast import water_tiles, wildlife  # noqa: E402

import make_wildlife as mw  # noqa: E402

LAT, LON = 54.0, -1.8


def rec(species, name, group, year, month, *, lic="CC-BY", lat=LAT, lon=LON, ok=False, order="", classs="", phylum="",
        family="", uid="dr1"):
    return {"species": species, "vernacularName": name, "speciesGroups": [group], "year": year, "month": str(month),
            "license": lic, "dataResourceUid": uid, "dataResourceName": "Test records", "dataProviderName": "Test society",
            "decimalLatitude": lat, "decimalLongitude": lon, "order": order, "classs": classs, "phylum": phylum, "family": family,
            "identificationVerificationStatus": "Accepted - correct" if ok else "Unconfirmed"}


RECORDS = [
    rec("Motacilla cinerea", "Grey Wagtail", "Birds", 2024, 8, ok=True),
    rec("Motacilla cinerea", "Grey Wagtail", "Birds", 2025, 8),
    rec("Motacilla cinerea", "Grey Wagtail", "Birds", 2026, 5),
    rec("Salmo trutta", "Brown Trout", "Fishes", 2023, 8, classs="Actinopterygii"),
    rec("Ephemera danica", "Green Drake Mayfly", "Insects", 2022, 6, order="Ephemeroptera"),
    rec("Pandion haliaetus", "Osprey", "Birds", 2025, 8),                       # Schedule 1: counted, not named
    rec("Margaritifera margaritifera", "Freshwater Pearl Mussel", "Molluscs", 2021, 7),
    rec("Lutra lutra", "Otter", "Mammals", 2020, 8, lic="CC-BY-NC"),            # never trusted past the filter
    rec("Phoca vitulina", "Harbour Seal", "Mammals", 2024, 8, lat=LAT + 0.03, family="Phocidae"),  # about 3 km north: another square
]


def summary():
    got, sets = mw.summarise(RECORDS, LAT, LON, capped=False, hab={"Salmo trutta": "fm", "Phoca vitulina": "m"})
    got["fetched"] = "2026-12-20"
    return got, sets


def doc():
    got, sets = summary()
    raw = {"spots": {"wharfe": got}, "waters": {"ukk3": {**got, "fish": []}}, "datasets": sets,
           "groups": [[k, label] for k, label, _ in mw.GROUPS], "band_years": mw.BAND,
           "nbn": {"radius_km": 2.0, "first_year": 2000}}
    return raw


def test_only_open_licences_are_kept_and_protected_species_are_counted_not_named():
    got, sets = summary()
    names = {r[0] for r in got["species"]}
    assert "Lutra lutra" not in names, "a CC BY-NC record is never kept"
    assert not names & {"Pandion haliaetus", "Margaritifera margaritifera"}
    assert got["withheld"] == 2
    assert set(got["licences"]) <= {"CC0", "CC-BY", "OGL"}
    assert sets == {"dr1": ["Test records", "Test society", "CC-BY"]}


def test_a_row_says_records_years_latest_month_and_years_per_month():
    got, _ = summary()
    wag = next(r for r in got["species"] if r[0] == "Motacilla cinerea")
    assert wag[3] == 3 and wag[4] == 3 and wag[5] == 2024 and wag[6] == "2026-05"
    assert wag[7][7] == "2" and wag[7][4] == "1", "two different years in August, one in May"
    assert wag[8] == 1, "one accepted record is enough to count as verified"
    assert {r[0]: r[10] for r in got["species"]}["Salmo trutta"] == 1
    assert {r[0]: r[10] for r in got["species"]}["Ephemera danica"] == 1
    assert {r[0]: r[10] for r in got["species"]}["Motacilla cinerea"] == 0


def test_month_counts_and_what_to_look_for_cover_every_kept_species_but_never_a_withheld_one():
    got, _ = summary()
    assert got["by_month"][7] == 3, "wagtail, trout and seal in August; not the osprey, not the CC BY-NC otter"
    assert got["by_month"][4] == 1 and got["by_month"][0] == 0
    assert got["experience"]["seals"] == [1, 1, "2024-08"]
    assert got["experience"]["fish"] == [1, 1, "2023-08"]
    assert "otter" not in got["experience"]


def test_places_are_kept_as_squares_with_counts_never_as_points():
    got, _ = summary()
    text = json.dumps(got)
    assert str(LAT + 0.03) not in text and "decimalLatitude" not in text
    assert sorted((c[0], c[1]) for c in got["cells"]) == [(0, 0), (0, 2)]


def test_the_file_form_round_trips():
    raw = doc()
    back = mw.expand(mw.compact(raw))
    assert back["spots"]["wharfe"]["species"] == raw["spots"]["wharfe"]["species"]
    small = mw.compact(raw)
    assert all(isinstance(r[0], int) for r in small["spots"]["wharfe"]["species"])


def test_paging_reads_every_year_slice_when_a_place_has_more_than_the_search_serves(monkeypatch):
    """The NBN search serves nothing past the 5,000th record, so a busy place is read in year slices."""
    totals = {y: 3000 for y in range(2000, 2027)}
    calls = []

    def fake(url, params=None, tries=4):
        y0, y1 = map(int, re.findall(r"\d{4}", next(f for f in params["fq"] if f.startswith("year:")))[:2])
        total = sum(totals.get(y, 0) for y in range(y0, y1 + 1))
        if params["pageSize"] == 0:
            return {"totalRecords": total}
        calls.append((y0, y1, params["startIndex"]))
        left = max(0, min(total, mw.SERVED) - params["startIndex"])
        return {"totalRecords": total, "occurrences": [{}] * min(mw.PAGE, left)}

    monkeypatch.setattr(mw, "get_json", fake)
    monkeypatch.setattr(mw, "PACE", 0)
    monkeypatch.setattr(mw, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: datetime(2026, 12, 20, tzinfo=UTC))}))
    got, capped = mw.nbn_records(LAT, LON)
    assert len(got) == 27 * 3000 and capped is False
    totals[2024] = 7000
    got, capped = mw.nbn_records(LAT, LON)
    assert capped is True, "a single year past the limit is said to be capped"


def test_the_face_and_sheet_say_what_a_record_is_and_name_no_protected_species():
    raw = doc()
    got = wildlife.near("spots", "wharfe", raw)
    label, value, line = wildlife.face(got, 8)
    assert label == "Species recorded nearby" and value == "4"
    assert "not a live count" in line and "3 species recorded here in August in past years" in line
    html = "\n".join(wildlife.sheet(got, 8, at=(LAT, LON), inland=True, key="wharfe"))
    for said in ("It is not a count of what lives here", "a species missing from the list may well be here",
                 "2 species recorded near here are not named", "Schedule 1", "but not checked by a recorder or passed on to one",
                 "records under CC BY-NC are not used", "Test records (Test society)", "about 2&nbsp;km across"):
        assert said in html, said
    assert "Osprey" not in html and "Pearl" not in html and "Otter" not in html
    assert "Grey Wagtail (in 2 years)" in html and "3 species have been recorded near here in August" in html
    assert "safe" not in html.lower().replace("safely", "")


def test_beneath_the_surface_keeps_sea_life_on_the_coast_and_river_life_inland():
    got = wildlife.near("spots", "wharfe", doc())
    inland = "\n".join(wildlife.sheet(got, 8, at=None, inland=True, key="wharfe"))
    coast = "\n".join(wildlife.sheet(got, 8, at=None, inland=False, key="wharfe"))
    below = lambda h: h.split("<h3>Beneath the surface</h3>")[1].split("<h3>")[0] if "Beneath" in h else ""  # noqa: E731
    assert "Green Drake Mayfly" in below(inland) and "Brown Trout" in below(inland)
    assert "Green Drake Mayfly" not in below(coast) and "Brown Trout" in below(coast)


def test_the_powan_note_has_its_source_and_only_on_loch_lomond():
    note = wildlife.note_for("sepa-125079")
    assert note and "powan" in note["text"] and note["link"].startswith("https://") and note["read"]
    assert wildlife.note_for("bw-uke4100-08901") is None


def test_a_place_with_nothing_kept_says_so_without_claiming_absence():
    label, value, line = wildlife.face({"n_species": 0}, 8)
    assert value == "None kept" and "not a sign that nothing lives here" in line


def test_attach_and_the_water_tile(tmp_path, monkeypatch):
    f = tmp_path / "w.json"
    f.write_text(json.dumps(mw.compact(doc())))
    results = [{"id": "wharfe", "lat": LAT, "lon": LON}, {"id": "elsewhere"}]
    assert wildlife.attach(results, datetime(2026, 8, 1, tzinfo=UTC), f) == {"placed": 1}
    w = results[0]["wildlife"]
    assert w["html"].startswith('<section class="theplace wildlife"') and 'class="fig">4<' in w["face"]
    assert "wildlife" not in results[1]
    monkeypatch.setattr(wildlife, "_held", lambda: wildlife.read(f))
    tile = water_tiles.wildlife_tile({"id": "ukk3", "kind": "coast"}, (LAT, LON), datetime(2026, 8, 1, tzinfo=UTC))
    assert "Wildlife recorded nearby" in tile and "NBN Atlas" in tile
    assert water_tiles.wildlife_tile({"id": "nowhere"}, None, datetime(2026, 8, 1, tzinfo=UTC)) == ""


def test_a_missing_file_leaves_every_place_without_the_tile(tmp_path):
    results = [{"id": "wharfe"}]
    assert wildlife.attach(results, datetime(2026, 8, 1, tzinfo=UTC), tmp_path / "none.json") == {"placed": 0}
    assert "wildlife" not in results[0]
