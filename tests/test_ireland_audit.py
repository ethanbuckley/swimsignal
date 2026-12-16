import copy
import json

from ireland_audit import count_samples as cs


def _history():
    return {"fetched_at": "2026-11-13T00:00:00+00:00", "sites": [
        {"id": "IESHBWL25_191a_0300", "name": "Lough Derg", "county": "Clare", "kind": "lake", "designated": True,
         "in": [["2024-06-01", "10", "1", "E"], ["2024-06-04", "<10", "1", "E"], ["2024-06-20", "30", "2", "E"]],
         "out": [["2024-10-01", "5", "1", "E"]]},
        {"id": "IEWEBWC010_0000_0040", "name": "Silverhill", "county": "Galway", "kind": "coast", "designated": True,
         "in": [["2025-06-01", "1", "1", "E"]], "out": []},
        {"id": "BPNBF240000040001", "name": "Halton's River", "county": "Monaghan", "kind": "river",
         "designated": False, "in": [], "out": []},
    ]}


def test_counts():
    r = cs.count(_history())
    assert r["waters"] == 3 and r["waters_with_samples"] == 2
    assert r["samples"] == {"in_season": 4, "out_of_season": 1}
    assert r["samples_by_year"] == {"2024": {"in": 3, "out": 1}, "2025": {"in": 1}}
    assert r["in_season_gap_days"]["pairs"] == 2 and r["in_season_gap_days"]["under_7_days"] == 1
    assert r["inland_hydrometric_areas"] == [25]
    assert r["river_basin_districts"]["Shannon"] == 1


def test_reads_only_dates():
    """Changing every column but the date changes nothing: no value is read."""
    h = _history()
    h2 = copy.deepcopy(h)
    for s in h2["sites"]:
        for part in ("in", "out"):
            s[part] = [[r[0], "99999", "99999", "P"] for r in s[part]]
    assert json.dumps(cs.count(h)) == json.dumps(cs.count(h2))


def test_code_parts():
    assert cs.code_parts("IEEABWL07_274_0100") == {"district": "Eastern", "kind_letter": "L", "hydrometric_area": 7}
    assert cs.code_parts("BPNBF240000060001")["district"] is None
