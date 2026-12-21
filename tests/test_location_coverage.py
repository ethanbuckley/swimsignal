import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def script(name):
    sys.path.insert(0, str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cov = script("location_coverage")
fac = script("make_facilities")


def empty():
    return {n: {} for n in ("amenities", "facilities", "getting_there", "designations", "wildlife")}


def place(**kw):
    return {"group": "spots", "id": "nowhere", "name": "Nowhere", "area": "Yorkshire", "kind": "river", "lat": 54.0,
            "lon": -2.0, "source": "curated", **kw}


def test_nothing_held_is_unknown_never_no():
    r = cov.record(place(), empty())
    assert {a["value"] for a in r["attributes"].values()} == {"unknown"}
    assert r["access"]["status"] == "not_assessed"


def test_a_mapped_item_carries_its_source_and_licence():
    data = empty()
    data["amenities"] = {"made_at": "2026-12-17T00:00:00", "items": {"n5": {"kind": "toilets", "lat": 54, "lon": -2}},
                         "spots": {"nowhere": {"toilets": [["n5", 120]]}}}
    item = cov.record(place(), data)["attributes"]["toilets"]["items"][0]
    assert item["source"] == "https://www.openstreetmap.org/node/5"
    assert item["licence"].startswith("ODbL") and item["read"] == "2026-12-17" and item["evidence"] == "mapped"


def test_designation_is_not_called_permission():
    r = cov.record(place(source="designated"), empty())
    assert r["access"]["status"] == "designated_bathing_water" and "landowner" in r["access"]["text"]


def test_facility_rules():
    assert fac.tagged({"amenity": "cafe"}) is None                                    # a café with no name
    assert fac.tagged({"amenity": "cafe", "name": "A", "access": "customers"})["kind"] == "cafe"
    assert fac.tagged({"amenity": "shower", "access": "customers"}) is None
    assert fac.tagged({"club": "sport", "sport": "swimming", "name": "B"})["kind"] == "swimming_club"
    assert fac.tagged({"amenity": "bench"}) is None


def test_facility_document_keeps_only_what_is_in_reach():
    items = {"n1": {"kind": "cafe", "lat": 54.001, "lon": -2.0, "name": "Near"},
             "n2": {"kind": "cafe", "lat": 55.0, "lon": -2.0, "name": "Far"}}
    doc = fac.document({"spots": {"nowhere": (54.0, -2.0)}}, items, "test")
    assert doc["spots"]["nowhere"] == {"cafe": [["n1", 111]]}
    assert list(doc["items"]) == ["n1"]
