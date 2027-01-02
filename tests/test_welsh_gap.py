from dipcast import welsh_gap


def test_a_listed_place_loses_its_level_and_keeps_the_water_facts():
    f = {"days": [{"label": "low"}], "now": {"label": "low"}, "upstream_summary": {"overflows": 14},
         "location": {"mode": "river"}, "river_state": {"label": "high"}}
    out = welsh_gap.withhold("wye-hereford", f)
    assert set(out) == {"error", "days", "location", "river_state"} and out["days"] == []
    assert not out["error"].startswith(("forecast failed", "An isolated lake"))


def test_other_places_are_unchanged():
    f = {"days": []}
    assert welsh_gap.withhold("wye-symonds-yat", f) is f
