"""SEPA river and loch levels for the Scottish trial spots (scripts/fetch_sepa_levels.py), read from SEPA's own answers
of 11 Dec 2026 (tests/fixtures/sepa_levels/manifest.json names each address). No network."""

import csv
import json
import sys
import urllib.parse
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_sepa_levels as sl

FIX = ROOT / "tests" / "fixtures" / "sepa_levels"
NOW = datetime(2026, 12, 11, 23, 5, 8, tzinfo=UTC)   # when the Peebles values were fetched


def load(name):
    return json.loads((FIX / name).read_text())


@pytest.fixture(scope="module")
def stations():
    return sl.parse_stations(load("stations.json"))


@pytest.fixture(scope="module")
def spots():
    return {s["id"]: s for s in sl.read_spots(ROOT / "spots-scotland.csv")}


def test_station_list(stations):
    assert len(stations) == 181
    peebles = next(s for s in stations if s["no"] == "14979")
    assert (peebles["name"], peebles["river"], peebles["catchment"]) == ("Peebles", "Tweed", "Tweed")
    assert any(s["river"] is None for s in stations)   # rain gauges: listed, never picked


@pytest.mark.parametrize("spot, station, same", [
    ("scot-tweed-neidpath", "Peebles", True),
    ("scot-tweed-kelso-cobby", "Sprouston", True),
    ("scot-garry-soldiers-leap", "Killiecrankie", True),
    ("scot-almond-almondell", "Almondell", True),
    # Aboyne's own station is on the Tarland Burn, 1.2 km away: the Dee's gauge at Woodend is taken instead.
    ("scot-dee-aboyne", "Woodend", True),
    # Linnbrane is on "Leven (Loch Lomond)", the river out of the loch: the loch takes Ross Priory, on the loch.
    ("scot-lomond-duck-bay", "Ross Priory", True),
    ("scot-maree-tollie-bay", "Loch Maree", True),
])
def test_pick(stations, spots, spot, station, same):
    s = spots[spot]
    p = sl.pick_station(s["lat"], s["lon"], s["kind"], s["river"], stations)
    assert (p["station"]["name"], p["same_river"]) == (station, same)
    assert p["distance_km"] <= sl.REACH_KM


@pytest.mark.parametrize("spot", ["sepa-200305", "sepa-366986", "scot-lubnaig-strathyre"])
def test_a_loch_with_no_gauge_on_it_gets_none(stations, spots, spot):
    # Dores takes no River Ness gauge, Loch Lubnaig no River Leny gauge: a river's level is not the loch's.
    s = spots[spot]
    assert sl.pick_station(s["lat"], s["lon"], s["kind"], s["river"], stations) is None


def test_a_river_with_no_own_gauge_takes_the_nearest_and_says_so(stations, spots):
    s = spots["scot-tweed-neidpath"]
    p = sl.pick_station(s["lat"], s["lon"], "river", "River Nowhere", stations)
    assert p["same_river"] is False and p["station"]["river"] and not sl.is_loch(p["station"]["river"])


def test_qualifier_in_brackets_is_dropped():
    assert sl.words("Leven (Loch Lomond)") == frozenset({"leven"})
    assert sl.words("Loch Lomond") == frozenset({"lomond"})
    assert not sl.is_loch("Leven (Loch Lomond)") and sl.is_loch("Loch Maree")


def test_level_series():
    assert sl.level_series(load("series_14979.json")) == {"recent": "55822010", "daily": "55827010"}
    assert sl.level_series(load("series_133124.json")) == {"recent": "53457010", "daily": "53462010"}
    assert sl.level_series([["ts_id", "ts_name"]]) == {"recent": None, "daily": None}


def test_values_and_usual_range():
    recent = sl.values(load("values_55822010_PT6H.json"))
    assert len(recent) == 24 and recent[-1] == ("2026-12-11T23:00:00.000Z", 0.432)
    daily = sl.values(load("values_55827010_P5Y.json"))
    assert len(daily) == 1825
    assert sl.usual_range(daily) == (0.149, 1.019)
    assert sl.usual_range(daily[:300]) is None   # under a year: no range, so no word
    assert sl.values([{"data": [["2026-12-11T23:00:00.000Z", None]]}]) == []


def peebles_state(now=NOW, usual=None):
    stations = sl.parse_stations(load("stations.json"))
    s = next(x for x in stations if x["no"] == "14979")
    pick = {"station": s, "distance_km": 2.3, "same_river": True}
    daily = sl.values(load("values_55827010_P5Y.json"))
    return sl.river_state(pick, sl.values(load("values_55822010_PT6H.json")),
                          usual if usual is not None else sl.usual_range(daily), "river", now)


def test_reading_in_the_sites_shape():
    rs = peebles_state()
    assert rs["level_m"] == 0.432 and rs["label"] == "normal" and rs["index"] == 0.33 and not rs["stale"]
    assert rs["observed_at"] == "2026-12-11T23:00:00Z" and rs["rise_6h_m"] == -0.013 and rs["word"] is None
    assert (rs["source"], rs["water"], rs["river"]) == ("SEPA", "river", "Tweed")
    assert sl.conditions_row(rs) == "River level: Usual level, steady. 0.43 m at Peebles (SEPA)"


def test_a_stale_reading_draws_no_row():
    rs = peebles_state(now=NOW + timedelta(days=2))
    assert rs["stale"] and rs["level_m"] is None and rs["rise_6h_m"] is None
    assert sl.conditions_row(rs) is None


def test_high_and_rising_words():
    rs = peebles_state(usual=(0.10, 0.40))
    assert rs["label"] == "very high" and rs["word"] == "high"
    assert sl.conditions_row(rs).startswith("River level: Very high, steady.")
    other = {**peebles_state(), "same_river": False, "rise_6h_m": 0.08}
    assert sl.conditions_row(other) == "River level: Usual level, rising. 0.43 m at Peebles, a different watercourse (SEPA)"


def test_run_with_saved_answers(spots):
    answers = {"getStationList": load("stations.json"), "getTimeseriesList": load("series_14979.json"),
               ("55822010", "PT6H"): load("values_55822010_PT6H.json"),
               ("55827010", "P5Y"): load("values_55827010_P5Y.json")}
    asked = []

    def get(u):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query))
        asked.append(q["request"])
        assert u.startswith(sl.KIWIS) and q["format"] == "json"
        if q["request"] == "getTimeseriesValues":
            return answers[(q["ts_id"], q["period"])]
        return answers[q["request"]]

    got = sl.run([spots["scot-tweed-neidpath"]], get=get, now=NOW)
    assert asked == ["getStationList", "getTimeseriesList", "getTimeseriesValues", "getTimeseriesValues"]
    assert got[0]["row"] == "River level: Usual level, steady. 0.43 m at Peebles (SEPA)"


def test_not_written_under_data(tmp_path):
    with pytest.raises(SystemExit):
        sl.main(["--out", str(ROOT / "data" / "raw" / "sepa.json")])


def test_spot_file_is_the_trials():
    with (ROOT / "spots-scotland.csv").open(newline="") as f:
        assert len(list(csv.DictReader(f))) == 20
