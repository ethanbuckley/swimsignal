"""The Overflow history page's SPILL-CHANGE research preview (src/dipcast/spill_change_line.py): off by default."""

import hashlib
import json

import pandas as pd

from dipcast import profile, spill_change_line as scl

ILKLEY = "bw-uke4100-08901"


def test_the_switch_is_off_unless_it_is_exactly_1(monkeypatch):
    for v in ("", "0", "true", "yes", "on"):
        monkeypatch.setenv(scl.ENV, v)
        assert not scl.on()
        assert scl.section(ILKLEY) == ""
    monkeypatch.delenv(scl.ENV, raising=False)
    assert scl.section(ILKLEY) == ""


def test_the_committed_file_is_the_reviewed_copy():
    assert hashlib.sha256(scl.FILE.read_bytes()).hexdigest() == scl.SHA256


def test_ilkley_numbers_come_from_the_file_and_say_no_verdict(monkeypatch):
    monkeypatch.setenv(scl.ENV, "1")
    html = scl.section(ILKLEY)
    assert "In 2025, the 14 overflows upstream" in html
    assert "<b>461</b> spills" in html and "averaged 658 a year" in html and "about <b>455</b>" in html
    assert "2 of the 16 monitored overflows" in html and "from 2023 and 2024 to 2025" in html
    for word in ("safe", "more than expected", "fewer than expected", "because", "breach", "range", "% fewer", "% more"):
        assert word not in html.lower()


def test_a_changed_file_shows_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv(scl.ENV, "1")
    f = tmp_path / "spill_change.v1.json"
    f.write_bytes(scl.FILE.read_bytes() + b" ")
    assert scl.section(ILKLEY, path=f) == ""


def test_a_ranged_or_other_model_file_shows_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv(scl.ENV, "1")
    d = json.loads(scl.FILE.read_text())
    d["model"] = "C"
    f = tmp_path / "c.json"
    f.write_text(json.dumps(d))
    assert scl.section(ILKLEY, path=f, sha=hashlib.sha256(f.read_bytes()).hexdigest()) == ""


def test_a_place_with_no_figure_shows_nothing(monkeypatch):
    monkeypatch.setenv(scl.ENV, "1")
    assert scl.section("no-such-place") == ""


def _page(monkeypatch, on):
    if on:
        monkeypatch.setenv(scl.ENV, "1")
    else:
        monkeypatch.delenv(scl.ENV, raising=False)
    t = pd.DataFrame({"site_id": ["YWS01340"], "site_name": ["BEAMSLEY/STW"], "company": ["Yorkshire Water"],
                      "weight": [0.1], "travel_h": [3.0], "has_live": [True], "distance_km": [12.0],
                      "lake_distance_km": [0.0]})
    t = profile.with_returns(t, wide=profile.yearly(pd.DataFrame(columns=profile.RETURN_FIELDS)))
    return profile.body({"id": ILKLEY, "name": "Wharfe at Cromwheel, Ilkley"}, t)


def test_the_history_page_is_unchanged_with_the_switch_off(monkeypatch):
    assert "spill-change" not in _page(monkeypatch, on=False)


def test_the_history_page_carries_it_with_the_switch_on(monkeypatch):
    html = _page(monkeypatch, on=True)
    assert 'id="spill-change"' in html and "Research preview" in html
    assert html.index('id="spill-change"') < html.index("The overflows, by model weight")
