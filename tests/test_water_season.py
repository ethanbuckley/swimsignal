"""The water temperature against the same weeks in past years (docs/DESIGN.md, 20 December 2026): a measurement against
the same sensor's earlier readings, naming the years and the days, never "usual", never safety."""

from __future__ import annotations

import json
from datetime import date

from dipcast import water_season as ws

ENTRY = [3.8, 6.5, 8.4, 276, [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025]]
DOC = {"schema": "swimsignal.water-temp-usual", "stations": {"E02254A": {"days": [ENTRY] * 366}}}
WT = {"station_id": "E02254A", "temp_c": 9.1, "observed_at": "2026-12-20T11:01:12Z", "where": "at Bures Mill",
      "direction": "upstream", "river_km": 4.2}


def test_day_index_keeps_29_february_apart():
    assert ws.day_index(date(2025, 1, 1)) == 0
    assert ws.day_index(date(2024, 2, 29)) == 59
    assert ws.day_index(date(2025, 3, 1)) == ws.day_index(date(2024, 3, 1)) == 60
    assert ws.day_index(date(2025, 12, 31)) == 365


def test_the_three_words_and_the_baseline_said_in_full():
    got = ws.block(WT, DOC)
    assert got["word"] == "warmer" and "Warmer than 9 in 10 readings there in the same weeks of 2017 to 2025." in got["face"]
    assert ws.block({**WT, "temp_c": 3.0}, DOC)["word"] == "colder"
    assert ws.block({**WT, "temp_c": 6.0}, DOC)["word"] == "middle"
    h = got["html"]
    for said in ("276 days in 9 years", "below 3.8&nbsp;°C", "4.2 km upstream along the river", "not yet checked",
                 "not an estimate or a forecast", "Open Government Licence v3.0"):
        assert said in h, said
    assert "usual" not in (h + got["face"]).lower()


def test_no_block_without_a_baseline_for_the_sensor_or_the_day():
    assert ws.block({**WT, "station_id": "other"}, DOC) is None
    gap = {"schema": DOC["schema"], "stations": {"E02254A": {"days": [None] * 366}}}
    assert ws.block(WT, gap) is None
    assert ws.years_said([2021, 2023, 2024]) == "2021, 2023 and 2024"


def test_attach_reads_the_committed_file(tmp_path):
    f = tmp_path / "u.json"
    f.write_text(json.dumps(DOC))
    rs = [{"id": "a", "water_temp": WT}, {"id": "b"}]
    assert ws.attach(rs, f) == {"placed": 1} and "water_season" not in rs[1]
    assert ws.read(ws.FILE) is not None, "the frozen file is committed"


# The lake level against the same weeks in past years (docs/DESIGN.md, 20 December 2026): a lake's own gauge, a current
# reading only, the gauge's own baseline.
LAKE_ENTRY = [0.329, 0.489, 1.079, 210, list(range(2006, 2026))]
LAKE_DOC = {"schema": "swimsignal.lake-level-usual", "stations": {"735225": {"label": "Far Sawrey", "days": [LAKE_ENTRY] * 366}}}
RS = {"station": "Windermere Far Sawrey", "measure": "735225-level-stage-i-15_min-m", "level_m": 0.98, "stale": False,
      "observed_at": "2026-12-20T16:30:00Z", "water": "lake", "distance_km": 1.3}


def test_lake_words_and_baseline_said_in_full():
    got = ws.lake_block(RS, LAKE_DOC)
    assert got["word"] == "middle" and "Within the middle 8 in 10 of days in the same weeks of 2006 to 2025." in got["face"]
    assert ws.lake_block({**RS, "level_m": 1.2}, LAKE_DOC)["word"] == "higher"
    assert ws.lake_block({**RS, "level_m": 0.3}, LAKE_DOC)["word"] == "lower"
    h = got["html"]
    for said in ("gauge at Far Sawrey read 0.98&nbsp;m at 16:30 on 20 December", "210 days in 20 years", "below 0.33&nbsp;m",
                 "not the depth of the water", "The gauge is 1.3 km from here.", "not a forecast", "whether it is safe", "SEPA",
                 "Open Government Licence v3.0"):
        assert said in h, said
    assert "usual" not in (h + got["face"]).lower()
    assert h.startswith('<section class="theplace wseason lseason"')
    gaps = {**LAKE_DOC, "stations": {"735225": {"label": "Far Sawrey", "days": [[0.3, 0.5, 1.0, 200, [2006, 2009, 2022]]] * 366}}}
    assert "same weeks of 3 years between 2006 and 2022." in ws.lake_block(RS, gaps)["face"]


def test_no_lake_block_for_a_river_gauge_a_stale_reading_or_an_unknown_gauge():
    assert ws.lake_block({**RS, "water": None}, LAKE_DOC) is None
    assert ws.lake_block({**RS, "stale": True, "level_m": None}, LAKE_DOC) is None
    assert ws.lake_block({**RS, "measure": "999999-level-stage-i-15_min-m"}, LAKE_DOC) is None


def test_attach_lake_reads_the_committed_file(tmp_path):
    f = tmp_path / "l.json"
    f.write_text(json.dumps(LAKE_DOC))
    rs = [{"id": "a", "river_state": RS}, {"id": "b", "river_state": {**RS, "water": None}}, {"id": "c"}]
    assert ws.attach_lake(rs, f) == {"placed": 1} and "lake_season" not in rs[1]
    doc = ws.read_lake(ws.LAKE_FILE)
    assert doc is not None, "the frozen file is committed"
    assert set(doc["stations"]) == {"735225", "737536", "761514", "761595", "751020"}
    assert doc["rules"]["last_year"] == 2025, "no day compared is in its own baseline"
    assert all(len(s["days"]) == 366 for s in doc["stations"].values())
