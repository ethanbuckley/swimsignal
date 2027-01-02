"""The drawn map under "Around here" (src/dipcast/around_map.py)."""

import json
import sys
from pathlib import Path

from dipcast import around_map

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def test_the_committed_file_names_its_licence_and_each_map_can_be_drawn():
    doc = json.loads(around_map.FILE.read_text())
    assert "Open Database Licence" in doc["licence"] and "OpenStreetMap" in doc["credit"]
    assert doc["maps"]
    for m in doc["maps"].values():
        assert len(m["at"]) == 2 and m["s"] > 0 and {"lat", "lon"} <= set(m["here"]) and {"w", "r"} <= set(m["n"])


def test_a_place_gets_its_map_unless_its_mark_has_moved(tmp_path):
    f = tmp_path / "maps.json"
    f.write_text(json.dumps({"maps": {"a": {"here": {"lat": 54.0, "lon": -2.0}}, "b": {"here": {"lat": 54.0, "lon": -2.0}}}}))
    results = [{"id": "a", "lat": 54.0001, "lon": -2.0}, {"id": "b", "lat": 54.001, "lon": -2.0}, {"id": "c", "lat": 1, "lon": 1}]
    assert around_map.attach(results, f) == {"placed": 1, "moved": ["b"]}
    assert "around_map" in results[0] and "around_map" not in results[1] and "around_map" not in results[2]


def test_a_missing_file_leaves_the_rings(tmp_path):
    results = [{"id": "a", "lat": 54.0, "lon": -2.0}]
    assert around_map.attach(results, tmp_path / "none.json") == {"placed": 0, "moved": []}
    assert "around_map" not in results[0]


def test_the_map_goes_in_the_places_own_file():
    import build_site

    assert "around_map" in build_site.DETAIL_FIELDS
