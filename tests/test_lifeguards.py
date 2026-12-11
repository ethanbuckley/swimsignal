"""RNLI lifeguards on a beach's water page (src/dipcast/lifeguards.py): which unit, the words, the licence line."""

import json
from datetime import UTC, datetime
from pathlib import Path

from dipcast import lifeguards as lg
from dipcast import water_pages

REPO = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 11, 9, 0, tzinfo=UTC)


def _unit(name):
    return next(u for u in lg.read()["units"] if (u["Name"] or "").strip() == name)


def _at(u, north_km=0.0):
    return u["Latitude"] + north_km / 111.2, u["Longitude"]


def test_the_file_is_the_rnlis_list_unchanged_with_its_licence():
    doc = lg.read()
    assert len(doc["units"]) >= 200
    assert doc["credit"] == "Contains Open Data licensed under the GIS Open Data Licence"
    assert "not this repository's licence" in doc["licence"]
    for u in doc["units"]:      # the RNLI's own fields, as given
        assert {"OBJECTID", "Name", "Latitude", "Longitude", "Beach_URL"} <= set(u)


def test_a_unit_within_half_a_kilometre_is_this_beachs():
    u = _unit("Aberavon")
    got = lg.pick(_at(u, 0.3), "wales")
    assert got["here"] and got["unit"]["Name"] == "Aberavon"
    far = lg.pick(_at(u, 2.0), "wales")
    assert far and not far["here"]


def test_nothing_past_five_miles_nothing_in_ireland_nothing_without_a_position():
    assert lg.pick((53.27, -9.05), "ireland") is None          # Galway: the RNLI runs no lifeguards there
    assert lg.pick((52.20, -1.50), "england") is None          # Warwickshire, far from any beach
    assert lg.pick(None, "england") is None
    assert lg.pick((50.0, -5.0), "england", doc={"units": []}) is None


def test_the_words_here_and_near_and_never_a_water_test():
    u = _unit("Aberavon")
    here = "\n".join(lg.section(lg.pick(_at(u), "wales"), fetched="11 Dec 2026"))
    assert "RNLI lifeguards in season." in here and "a lifeguard unit at this beach: Aberavon" in here
    assert u["Beach_URL"] in here and "red and yellow flags" in here and "not on duty all year" in here
    assert "A lifeguard is not a water test." in here and "council or a club" in here
    assert "GIS Open Data Licence" in here and "read on 11 Dec 2026" in here
    near = "\n".join(lg.section(lg.pick(_at(u, 3.0), "wales"), "2 miles south"))
    assert "No RNLI lifeguards listed here." in near and "Aberavon, 2 miles south" in near
    for text in (here, near):
        assert "safe" not in text.lower() and "clean" not in text.lower() and "\u2014" not in text


def test_a_unit_without_its_own_page_links_the_rnlis_list():
    unit = {"Name": "Little Beach ", "Latitude": 51.5, "Longitude": -3.8, "Beach_URL": None}
    text = "\n".join(lg.section({"unit": unit, "km": 0.1, "here": True}))
    assert lg.ALL_BEACHES in text and "Little Beach." in text      # the RNLI's name, its spaces trimmed


def test_the_water_page_puts_it_after_the_record_and_before_the_tide():
    snapshot = json.loads((REPO / "tests" / "fixtures" / "water_pages.json").read_text())["coastal"]
    site = snapshot["sites"][0]
    u = _unit("Aberavon")
    page = water_pages.body("england", site, snapshot, at=_at(u), now=NOW)
    assert 'id="lifeguards"' in page
    assert page.index("On record for this water") < page.index('id="lifeguards"') < page.index("What these lines are")
    if 'id="tide-times"' in page:
        assert page.index('id="lifeguards"') < page.index('id="tide-times"')
    assert 'id="lifeguards"' not in water_pages.body("england", site, snapshot, now=NOW)   # no position
    assert 'id="lifeguards"' not in water_pages.body("england", site, snapshot, at=(52.2, -1.5), now=NOW)


def test_the_data_credits_name_the_rnli_licence():
    terms = (REPO / "src" / "dipcast" / "pages" / "terms.html").read_text()
    assert "Contains Open Data licensed under the GIS Open Data Licence" in terms
