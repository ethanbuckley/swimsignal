"""River-testing groups' published results in the common format (src/dipcast/group_samples.py,
docs/GROUP-SAMPLES-CONTRACT-v1.md): the checks on a row, matching to a listed place by river and distance, unmatched
points kept by river, and what a place's page is given."""

import csv
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from dipcast import group_samples as gs

UK = ZoneInfo("Europe/London")
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UK)
ROOT = Path(__file__).resolve().parents[1]
GROUP = {"group": "Example River Group", "group_url": "https://example.org/results", "licence": "CC-BY-4.0",
         "attribution": "Example River Group, CC BY 4.0"}


def row(**kw) -> dict:
    r = GROUP | {"site_name": "Old Bridge", "site_id": "EX1", "river": "River Wharfe", "lat": "54.0472", "lon": "-1.9531",
                 "sampled_at": "2026-07-14 08:30", "determinand": "ecoli", "value": "1200", "unit": "mpn/100ml",
                 "method_kind": "kit", "method": "IDEXX Colilert-18 Quanti-Tray/2000", "lab": "", "link": ""}
    return r | kw


def write(folder: Path, rows: list[dict], name: str = "example-river-group.csv") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / name
    with p.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=gs.COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return p


PLACES = [{"id": "wharfe-burnsall", "name": "River Wharfe, Burnsall", "lat": 54.047, "lon": -1.953, "kind": "river",
           "river": "River Wharfe"},
          {"id": "wharfe-appletreewick", "name": "River Wharfe, Appletreewick", "lat": 54.0331, "lon": -1.9207,
           "kind": "river", "river": "River Wharfe"}]


def test_a_good_row_reads_with_its_time_basis_and_qualifier():
    r = gs.parse_row(row(value="<10", determinand="E. coli"), NOW)
    assert (r["value"], r["q"], r["basis"], r["determinand"], r["time_known"]) == (10, "<", "mpn", "ecoli", True)
    assert r["at"].isoformat() == "2026-07-14T08:30:00+01:00"


def test_a_day_alone_is_kept_as_a_day():
    r = gs.parse_row(row(sampled_at="2026-07-14"), NOW)
    assert r["time_known"] is False and gs._iso(r) == "2026-07-14"


@pytest.mark.parametrize("change, reason", [
    ({"licence": "all rights reserved"}, "licence must be one of"),
    ({"licence": ""}, "licence is missing"),
    ({"attribution": ""}, "needs an attribution"),
    ({"determinand": "total coliforms"}, "determinand must be"),
    ({"unit": "cfu/ml"}, "unit must be"),
    ({"method_kind": "app"}, "method_kind must be"),
    ({"lat": "1.95", "lon": "54.04"}, "outside Great Britain"),
    ({"value": "lots"}, "count per 100 ml"),
    ({"value": "20000000"}, "extra nought"),
    ({"sampled_at": "2027-07-14 08:30"}, "has not happened yet"),
    ({"sampled_at": "1999-07-14"}, "before 2000"),
    ({"sampled_at": "2026-03-29 01:30"}, "clocks went forward"),
    ({"group_url": "example.org"}, "web address"),
    ({"site_name": ""}, "site_name is missing"),
])
def test_a_bad_row_is_refused_with_its_reason(change, reason):
    with pytest.raises(gs.GroupSampleError, match=reason):
        gs.parse_row(row(**change), NOW)


def test_public_domain_needs_no_attribution():
    assert gs.parse_row(row(licence="public-domain", attribution=""), NOW)["attribution"] == ""


def test_load_keeps_good_rows_and_says_why_others_are_left_out(tmp_path):
    write(tmp_path, [row(), row(), row(determinand="enterococci", value="40"), row(value="x")])
    rows, warnings = gs.load(tmp_path, NOW)
    assert len(rows) == 2
    assert any("line 3 left out: the same point" in w for w in warnings)
    assert any("line 5 left out" in w for w in warnings)


def test_a_file_must_be_its_groups_own(tmp_path):
    write(tmp_path, [row()], name="another-group.csv")
    rows, warnings = gs.load(tmp_path, NOW)
    assert rows == [] and "is not this file's" in warnings[0]


def test_a_file_with_two_licences_is_left_out(tmp_path):
    write(tmp_path, [row(), row(sampled_at="2026-07-21 08:30", licence="OGL-3.0", attribution="x")])
    rows, warnings = gs.load(tmp_path, NOW)
    assert rows == [] and "more than one licence" in warnings[-1]


def test_json_takes_group_fields_once(tmp_path):
    doc = {"schema": gs.SCHEMA, "version": "1.0", **GROUP,
           "rows": [{k: v for k, v in row().items() if k not in gs.GROUP_LEVEL}]}
    (tmp_path / "example-river-group.json").write_text(json.dumps(doc))
    rows, warnings = gs.load(tmp_path, NOW)
    assert len(rows) == 1 and rows[0]["licence"] == "CC-BY-4.0" and not warnings


def test_river_names_compare_without_river_or_afon():
    assert gs.river_key("River Wharfe") == gs.river_key("wharfe") == gs.river_key("the river wharfe") == "wharfe"
    assert gs.river_key("Afon Teifi") == "teifi" and gs.river_key("") == ""


def placed(site="Old Bridge", lat=54.0472, lon=-1.9531, spot="wharfe-burnsall", linked=True, along=-20, group="Example River Group"):
    return {(group, site, lat, lon, spot): {"group": group, "site": site, "lat": lat, "lon": lon, "spot_id": spot,
                                            "straight_m": 22, "along_m": along, "direction": "upstream" if along < 0 else "downstream",
                                            "between": [] if linked else ["YWS0001"], "linked": linked}}


def test_candidates_are_places_on_the_same_river_within_a_kilometre_nearest_first():
    near = gs.candidates({"river": "Wharfe", "lat": 54.0472, "lon": -1.9531}, PLACES)
    assert [p["id"] for p, _ in near] == ["wharfe-burnsall"] and near[0][1] < 50
    assert gs.candidates({"river": "River Aire", "lat": 54.0472, "lon": -1.9531}, PLACES) == []
    assert gs.candidates({"river": "River Wharfe", "lat": 54.06, "lon": -1.953}, PLACES) == []   # about 1.4 km north
    assert gs.candidates({"river": "", "lat": 54.0472, "lon": -1.9531}, PLACES) == []


def test_a_candidate_is_matched_only_when_the_network_check_linked_it():
    site = {"group": "Example River Group", "site_name": "Old Bridge", "river": "Wharfe", "lat": 54.0472, "lon": -1.9531}
    assert gs.match(site, PLACES, {}) is None
    assert gs.match(site, PLACES, placed(linked=False)) is None
    place, x = gs.match(site, PLACES, placed())
    assert place["id"] == "wharfe-burnsall" and x["along_m"] == -20


def test_placements_read_only_their_own_schema(tmp_path):
    p = tmp_path / "placements.json"
    p.write_text(json.dumps({"schema": "something else", "points": [{}]}))
    assert gs.load_placements(p) == {} and gs.load_placements(tmp_path / "none.json") == {}
    x = next(iter(placed().values()))
    p.write_text(json.dumps({"schema": gs.PLACEMENTS_SCHEMA, "points": [x]}))
    assert gs.load_placements(p) == placed()


def test_attach_gives_the_place_its_entry_and_keeps_unmatched_points_by_river(tmp_path):
    write(tmp_path, [
        row(), row(determinand="enterococci", value="<10"),
        row(sampled_at="2026-08-02", value=">2419.6"), row(sampled_at="2026-08-20 09:00", value="350"),
        row(site_name="Far Weir", lat="54.20", lon="-2.00", sampled_at="2026-07-14 10:00"),
        row(site_name="A beck", river="Hebden Beck", lat="54.048", lon="-1.954", sampled_at="2026-07-14 11:00"),
    ])
    results = [dict(p) for p in PLACES]
    doc = gs.attach_group_samples(results, tmp_path, NOW, places=PLACES, placements=placed())
    e = results[0]["group_samples"][0]
    assert "group_samples" not in results[1]
    assert (e["group"], e["site"], e["samples"], e["first"], e["last"]) == ("Example River Group", "Old Bridge", 3, "2026-07-14", "2026-08-20")
    assert e["ecoli"] == {"n": 3, "over": 2, "unknown": 0}   # 1200 and >2419.6 over; 350 under
    assert [o["t"] for o in e["recent"]] == ["2026-08-20T09:00+01:00", "2026-08-02", "2026-07-14T08:30+01:00"]
    assert e["recent"][2] == {"t": "2026-07-14T08:30+01:00", "time": True, "ecoli": [1200, "", "mpn"], "enterococci": [10, "<", "mpn"]}
    assert e["recent"][1]["time"] is False and (e["m"], e["along_m"], e["direction"]) == (20, 20, "upstream")
    assert (e["licence_name"], e["credit"], e["method_kind"]) == ("CC BY 4.0", "Example River Group, CC BY 4.0", ["kit"])
    assert doc["matched"] == [{"spot_id": "wharfe-burnsall", "group": "Example River Group", "site": "Old Bridge", "m": 20, "along_m": -20}]
    assert sorted(doc["unmatched_by_river"]) == ["hebden beck", "wharfe"]
    assert doc["unmatched_by_river"]["wharfe"][0]["site"] == "Far Weir"
    assert doc["unmatched_by_river"]["wharfe"][0]["why"] == "no listed place on this river within 1 km"
    assert doc["groups"][0]["results"] == 6 and doc["results"] == 6 and doc["warnings"] == []


def test_over_line_says_unknown_where_a_limit_does_not_settle_it():
    assert gs.over_line([500, ">", "mpn"]) is None and gs.over_line([2000, "<", "mpn"]) is None
    assert gs.over_line([10, "<", "mpn"]) is False and gs.over_line([2419.6, ">", "mpn"]) is True
    assert gs.over_line([900, "", "cfu"]) is False and gs.over_line([901, "", "cfu"]) is True


def test_only_recent_occasions_go_on_the_page(tmp_path):
    write(tmp_path, [row(sampled_at=f"2026-06-{d:02d} 08:30") for d in range(1, 16)])
    results = [dict(PLACES[0])]
    gs.attach_group_samples(results, tmp_path, NOW, places=PLACES, placements=placed())
    e = results[0]["group_samples"][0]
    assert e["samples"] == 15 and len(e["recent"]) == gs.RECENT and e["recent"][0]["t"].startswith("2026-06-15")


def test_the_committed_group_files_all_read():
    """Every file in data/group-samples/ reads with no row left out: a bad row there is fixed, not shipped."""
    rows, warnings = gs.load(gs.FOLDER, NOW)
    assert warnings == []


def test_without_a_placement_nothing_is_matched_and_the_reason_is_kept(tmp_path):
    write(tmp_path, [row()])
    results = [dict(p) for p in PLACES]
    doc = gs.attach_group_samples(results, tmp_path, NOW, places=PLACES, placements={})
    assert not any("group_samples" in r for r in results)
    assert doc["unmatched_by_river"]["wharfe"][0]["why"] == "not checked on the network yet"
    doc = gs.attach_group_samples([dict(p) for p in PLACES], tmp_path, NOW, places=PLACES, placements=placed(linked=False))
    assert doc["unmatched_by_river"]["wharfe"][0]["why"] == "the network check did not link it to wharfe-burnsall"


def test_every_committed_point_with_a_candidate_has_been_checked():
    """A group file added without rerunning scripts/group_samples/place_points.py would show nothing at its places."""
    import csv as _csv
    rows, _ = gs.load(gs.FOLDER, NOW)
    placements = gs.load_placements()
    places = [r | {"lat": float(r["lat"]), "lon": float(r["lon"])} for f in ("spots.csv", "spots-osm.csv")
              for r in _csv.DictReader((ROOT / f).open()) if r["kind"] in ("river", "lake")]
    for s in gs.sites(rows):
        for p, _ in gs.candidates(s, places):
            assert (s["group"], s["site_name"], round(s["lat"], 6), round(s["lon"], 6), p["id"]) in placements, (s["site_name"], p["id"])


def test_the_template_has_the_columns():
    with (ROOT / "docs" / "group-samples-template-v1.csv").open() as f:
        assert tuple(next(csv.reader(f))) == gs.COLUMNS
