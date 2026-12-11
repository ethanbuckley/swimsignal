"""The nearest bus stops and stations to each place (scripts/make_getting_there.py, src/dipcast/getting_there.py)."""

import importlib.util
import json
from pathlib import Path

import build_site as bs
from dipcast import getting_there as gt
from dipcast import scotland_trial

REPO = Path(__file__).resolve().parents[1]


def _maker():
    spec = importlib.util.spec_from_file_location("make_getting_there", REPO / "scripts" / "make_getting_there.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    return mk


HEAD = ("ATCOCode,CommonName,Indicator,LocalityName,Easting,Northing,Longitude,Latitude,StopType,BusStopType,Status\n")


def test_the_committed_file_covers_every_place_within_its_reach():
    doc = gt.read()
    assert doc["licence"] == "Open Government Licence v3.0" and "Crown copyright" in doc["credit"]
    assert doc["bus_km"] == 3.0 and doc["rail_km"] == 25.0
    spots = bs.load_spots(bs.SPOT_FILES + [bs.ROOT / scotland_trial.SPOTS_FILE])
    assert set(spots["id"]) <= set(doc["spots"]), "rerun scripts/make_getting_there.py for new places"
    for v in doc["spots"].values():
        assert len(v["bus"]) <= 3 and len(v["rail"]) <= 2
        assert all(s["m"] <= 3000 for s in v["bus"]) and all(s["m"] <= 25000 for s in v["rail"])
        assert [s["m"] for s in v["bus"]] == sorted(s["m"] for s in v["bus"])
        assert len({s["name"].lower() for s in v["bus"]}) == len(v["bus"])


def test_known_places():
    spots = gt.read()["spots"]
    burnsall = spots["wharfe-burnsall"]
    assert burnsall["bus"][0]["locality"] == "Burnsall" and burnsall["bus"][0]["m"] < 200
    assert burnsall["rail"][0]["name"] == "Skipton"
    assert spots["thames-port-meadow"]["rail"][0]["name"] == "Oxford"
    assert spots["sepa-200305"]["rail"][0]["name"] == "Inverness"


def test_only_active_stops_no_zones_and_a_grid_position_when_there_is_no_latitude(tmp_path):
    mk = _maker()
    f = tmp_path / "stops.csv"
    f.write_text(HEAD
                 + "1,Red Lion,S-bound,Burnsall,,,-1.95,54.05,BCT,MKD,active\n"
                 + "2,Old Stop,,Burnsall,,,-1.95,54.05,BCT,MKD,inactive\n"
                 + "3,Zone,,Burnsall,,,-1.95,54.05,BCT,FLX,active\n"
                 + "4,Hail,,Burnsall,,,-1.95,54.05,BCT,HAR,active\n"
                 + "5,Keswick Bus Station,Stand A,Keswick,326700,523300,,,BCS,,active\n"
                 + "6,Skipton Rail Station,,Skipton,,,-2.0257,53.9585,RLY,,active\n"
                 + "7,Ferry,,Keswick,,,-3.14,54.59,FER,,active\n", encoding="utf-8")
    bus, rail = mk.read_stops(f)
    assert [b["name"] for b in bus] == ["Red Lion", "Keswick Bus Station"]
    assert [r["name"] for r in rail] == ["Skipton"]
    kes = bus[1]
    assert abs(kes["lat"] - 54.60) < 0.01 and abs(kes["lon"] + 3.135) < 0.01   # placed from the grid reference


def test_nearest_keeps_one_per_name_within_reach():
    import numpy as np
    mk = _maker()
    stops = [{"name": "A", "lat": 54.0, "lon": -2.0}, {"name": "a", "lat": 54.0001, "lon": -2.0},
             {"name": "B", "lat": 54.01, "lon": -2.0}, {"name": "C", "lat": 54.05, "lon": -2.0}]
    arr = (np.radians([s["lat"] for s in stops]), np.radians([s["lon"] for s in stops]))
    got = mk.nearest((54.0, -2.0), stops, arr, 3.0, 3)
    assert [s["name"] for s in got] == ["A", "B"] and got[1]["m"] == 1112


def test_attach_puts_it_in_the_places_own_file(tmp_path):
    results = [{"id": "wharfe-burnsall"}, {"id": "not-in-file"}]
    got = gt.attach(results)
    assert got == {"placed": 1, "missing": ["not-in-file"]}
    assert set(results[0]["getting_there"]) == {"bus", "rail", "bus_km", "rail_km"}
    assert set(results[0]["getting_there"]["bus"][0]) == set(gt.KEEP)
    assert "getting_there" in bs.DETAIL_FIELDS   # a place's own file, not the list every view loads
    assert gt.attach([{"id": "x"}], tmp_path / "none.json") == {"placed": 0, "missing": ["x"]}


def test_the_data_credits_name_naptan():
    terms = (REPO / "src" / "dipcast" / "pages" / "terms.html").read_text()
    assert "NaPTAN" in terms and "Department for Transport" in terms
    assert json.loads((REPO / "data" / "raw" / "getting_there.json").read_text())["page"] in terms
