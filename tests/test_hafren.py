import json

from dipcast import hafren


def test_the_file_credits_its_source_and_names_each_overflow_once():
    d = json.loads(hafren.FILE.read_text())
    assert d["licence"] == "CC BY 4.0" and "Hafren Dyfrdwy" in d["credit"]
    ids = [s["site_id"] for s in d["sites"]]
    assert len(ids) == len(set(ids)) > 0
    assert all(s["spills"] >= 1 and s["hours"] >= 0 for s in d["sites"])
