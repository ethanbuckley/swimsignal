from dipcast import swim_places as S

PLACE = {"id": "swim-x", "name": "X", "kind": "Lake", "country": "Wales"}


def tiles(record, **place):
    return "".join(S.pollution_tiles({**PLACE, **place}, record))


def test_welsh_place_is_unknown_not_zero():
    html = tiles({"state": "welsh", "method": "area", "nation": "Wales"})
    assert "Not shown" in html and "None found" not in html and "0 overflow" not in html


def test_none_found_never_reads_as_clean():
    html = tiles({"state": "none", "method": "area", "nation": "Scotland"}, country="Scotland")
    assert "does not mean the water is clean" in html and "only some of its overflows" in html


def test_partial_says_it_is_not_the_full_count():
    r = {"state": "partial", "method": "river", "nation": "England", "count": 2, "with_record": 1, "spills": 3, "hours": 4,
         "low_monitor": 0, "nearest": [{"name": "A", "km": 1.0, "spills": 3}, {"name": "B", "km": 2.0, "spills": None}]}
    html = tiles(r, kind="River", country="England")
    assert "At least 2 overflows" in html and "not the full count" in html and "no 2025 figure" in html


def test_no_record_adds_nothing():
    assert S.pollution_tiles(PLACE, None) == []


def test_with_a_record_the_water_comes_before_the_facts():
    p = {**PLACE, "town": "T", "lat": 53.0, "lon": -3.0, "url": "https://example.test/a", "position": "page", "checked": "2027-01-01",
         "tiles": [["Parking", "Free", "By the lake."]]}
    html = S.body(p, None, {"state": "welsh", "method": "area", "nation": "Wales"})
    assert html.index("Sewage overflows") < html.index("Water quality") < html.index("Parking")
