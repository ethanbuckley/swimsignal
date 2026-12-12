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


# ------------------------------------------------------------------------------------------------ in the build
# SEPA's bulk answers of 11 Dec 2026, 23:34 UTC (manifest.json): one series list for the ten picked stations and one
# answer of their last six hours. The five-year daily means are Peebles's only (values_55827010_P5Y.json), so the
# other gauges have no usual range here and draw no word.
BULK_NOW = datetime(2026, 12, 11, 23, 34, 41, tzinfo=UTC)
PEEBLES_NO, ROSS_NO = "14979", "133124"


def test_bulk_series_and_values():
    series = sl.series_by_station(load("series_multi.json"))
    assert len(series) == 10 and series[PEEBLES_NO] == {"recent": "55822010", "daily": "55827010"}
    assert series[ROSS_NO] == {"recent": "53457010", "daily": "53462010"}
    got = sl.values_by_ts(load("values_multi_PT6H.json"))
    assert len(got) == 10 and got["55822010"][-1] == ("2026-12-11T23:30:00.000Z", 0.43)
    assert sl.values_by_ts(None) == {} and sl.values_by_ts({"error": "x"}) == {}


def _answers(asked, fail=()):
    """A `get` serving the saved answers, recording each request's kind and failing those named in `fail`."""
    daily = load("values_55827010_P5Y.json")

    def get(u):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query))
        kind = q["request"] + (f":{q['period']}" if "period" in q else "")
        asked.append(kind)
        assert u.startswith(sl.KIWIS) and q["format"] == "json"
        if kind in fail:
            raise OSError(f"{kind} refused")
        if kind == "getStationList":
            return load("stations.json")
        if kind == "getTimeseriesList":
            assert set(q["station_no"].split(",")) <= {r[0] for r in load("series_multi.json")[1:]}
            return load("series_multi.json")
        if kind == "getTimeseriesValues:P5Y":
            return daily
        return load("values_multi_PT6H.json")
    return get


@pytest.fixture
def three(spots):
    return [spots["scot-tweed-neidpath"], spots["scot-lomond-duck-bay"], spots["sepa-200305"]]   # river, loch, no gauge


def test_build_levels_asks_four_times_a_week_and_once_a_build(tmp_path, three):
    path, asked = tmp_path / "sepa.json", []
    got = sl.build_levels(three, path, get=_answers(asked), now=BULK_NOW)
    assert asked == ["getStationList", "getTimeseriesList", "getTimeseriesValues:P5Y", "getTimeseriesValues:PT6H"]
    assert (got["state"], got["requests"], got["refreshed"]) == ("ok", 4, True) and path.exists()
    peebles, lomond = got["states"]["scot-tweed-neidpath"], got["states"]["scot-lomond-duck-bay"]
    assert "sepa-200305" not in got["states"]   # Dores: no gauge on Loch Ness, so no row
    assert (peebles["station"], peebles["level_m"], peebles["label"], peebles["source"]) == ("Peebles", 0.43, "normal", "SEPA")
    assert (peebles["typical_low_m"], peebles["typical_high_m"]) == (0.149, 1.019) and "word" not in peebles
    # Its own river, in its usual range: the rise is kept, as the EA path keeps it, and the row says it.
    assert peebles["rise_6h_m"] == -0.013 and peebles["rise_to"] == "2026-12-11T23:30:00Z"
    assert sl.conditions_row(peebles) == "River level: Usual level, steady. 0.43 m at Peebles (SEPA)"
    # A loch's gauge: no rise (the EA path asks none for a lake); here no usual range either, so no word and no row.
    assert lomond["water"] == "lake" and lomond["level_m"] == 8.236 and "rise_6h_m" not in lomond
    assert lomond["label"] == "unknown" and sl.conditions_row(lomond) is None

    asked.clear()   # the next build, half an hour on: the kept picks, one request
    later = BULK_NOW + timedelta(minutes=30)
    got = sl.build_levels(three, path, get=_answers(asked), now=later)
    assert asked == ["getTimeseriesValues:PT6H"] and (got["requests"], got["refreshed"]) == (1, False)
    assert got["states"]["scot-tweed-neidpath"]["typical_high_m"] == 1.019

    asked.clear()   # a week and a day on: asked again
    got = sl.build_levels(three, path, get=_answers(asked), now=BULK_NOW + timedelta(days=8))
    assert got["requests"] == 4 and got["refreshed"]


def test_a_new_spot_is_picked_without_waiting_a_week(tmp_path, three):
    path, asked = tmp_path / "sepa.json", []
    sl.build_levels(three[:1], path, get=_answers(asked), now=BULK_NOW)
    asked.clear()
    sl.build_levels(three, path, get=_answers(asked), now=BULK_NOW + timedelta(hours=1))
    assert asked[0] == "getStationList" and len(asked) == 4


def test_a_failed_refresh_keeps_last_weeks_picks_for_a_month_then_gives_up(tmp_path, three):
    path = tmp_path / "sepa.json"
    sl.build_levels(three, path, get=_answers([]), now=BULK_NOW)
    got = sl.build_levels(three, path, get=_answers([], fail={"getStationList"}), now=BULK_NOW + timedelta(days=8))
    assert got["state"] == "ok" and got["requests"] == 2 and "station refresh failed" in got["note"]
    assert got["states"]["scot-tweed-neidpath"]["typical_high_m"] == 1.019   # last week's gauge and range
    got = sl.build_levels(three, path, get=_answers([], fail={"getStationList"}), now=BULK_NOW + timedelta(days=31))
    assert (got["state"], got["states"]) == ("error", {}) and "station refresh" in got["error"]


def test_a_failed_reading_request_leaves_no_level_never_a_guess(tmp_path, three):
    path = tmp_path / "sepa.json"
    sl.build_levels(three, path, get=_answers([]), now=BULK_NOW)
    got = sl.build_levels(three, path, get=_answers([], fail={"getTimeseriesValues:PT6H"}), now=BULK_NOW)
    assert (got["state"], got["states"], got["requests"]) == ("error", {}, 1) and "latest levels" in got["error"]
    got = sl.build_levels(three, tmp_path / "cold.json", get=_answers([], fail={"getStationList"}), now=BULK_NOW)
    assert (got["state"], got["states"], got["requests"]) == ("error", {}, 1)


def test_a_reading_over_a_day_old_is_no_level(tmp_path, three):
    got = sl.build_levels(three, tmp_path / "sepa.json", get=_answers([]), now=BULK_NOW + timedelta(days=2))
    rs = got["states"]["scot-tweed-neidpath"]
    assert rs["stale"] and rs["level_m"] is None and "rise_6h_m" not in rs and sl.conditions_row(rs) is None


def _build_site():
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_attach_sepa_levels_fills_scottish_spots_and_keeps_an_ea_gauge(tmp_path, spots):
    bs = _build_site()
    neid, kelso = spots["scot-tweed-neidpath"], spots["scot-tweed-kelso-cobby"]
    ea_kelso = {"station": "Sprouston", "river": "River Tweed", "level_m": 0.721, "typical_low_m": 0.38, "typical_high_m": 1.63,
                "index": 0.27, "label": "normal", "observed_at": "2026-12-11T23:15:00Z", "stale": False, "same_river": True}
    results = [{"id": neid["id"], "name": neid["name"], "lat": neid["lat"], "lon": neid["lon"], "kind": "river",
                "river": "River Tweed", "trial": "scotland", "river_state": None},
               {"id": kelso["id"], "name": kelso["name"], "lat": kelso["lat"], "lon": kelso["lon"], "kind": "river",
                "river": "River Tweed", "trial": "scotland", "river_state": dict(ea_kelso)},
               {"id": "bw-x", "name": "An English spot", "lat": 53.9, "lon": -1.8, "kind": "river", "river_state": None}]
    health = bs.attach_sepa_levels(results, get=_answers([]), path=tmp_path / "sepa.json", now=BULK_NOW)
    assert health == {"state": "ok", "spots": 1, "requests": 4, "refreshed": True}
    assert results[0]["river_state"]["source"] == "SEPA" and results[0]["river_state"]["station"] == "Peebles"
    assert results[1]["river_state"] == ea_kelso   # the EA's own gauge, with the EA's usual range, is kept
    assert results[2]["river_state"] is None       # England is the EA's
    # The flow words read a SEPA reading as an EA one, with no request for its rise.
    bs.attach_flow_state(results, trend=lambda m: pytest.fail("no EA trend for a SEPA gauge"), alerts=lambda lat, lon: [],
                         any_alerts=lambda: False, workers=1, now=BULK_NOW)
    assert results[0]["flow_state"] is None and results[0]["river_state"]["rise_6h_m"] == -0.013
    # A failed request: no SEPA reading, the EA's kept, and the build health says why.
    for r in results:
        r["river_state"] = dict(ea_kelso) if r["id"] == kelso["id"] else None
    health = bs.attach_sepa_levels(results, get=_answers([], fail={"getTimeseriesValues:PT6H"}), path=tmp_path / "sepa.json",
                                   now=BULK_NOW)
    assert health["state"] == "error" and health["spots"] == 0 and health["requests"] == 1
    assert results[0]["river_state"] is None and results[1]["river_state"] == ea_kelso
    assert bs.attach_sepa_levels(results[2:], get=lambda u: pytest.fail("no request")) == {"state": "none", "spots": 0, "requests": 0}


def test_sepa_rising_fast_through_the_flow_words(spots):
    bs = _build_site()
    neid = spots["scot-tweed-neidpath"]
    rs = sl.build_state({"no": PEEBLES_NO, "distance_km": 2.3, "same_river": True},
                        {"name": "Peebles", "river": "Tweed", "lat": 55.65, "lon": -3.19, "no": PEEBLES_NO, "usual": [0.149, 1.019]},
                        [("2026-12-11T18:00:00.000Z", 0.30), ("2026-12-11T23:30:00.000Z", 0.60)], "river", BULK_NOW)
    assert rs["rise_6h_m"] == 0.3 and rs["label"] == "normal"
    results = [{"id": neid["id"], "name": neid["name"], "lat": neid["lat"], "lon": neid["lon"], "kind": "river", "river_state": rs}]
    counts = bs.attach_flow_state(results, trend=lambda m: pytest.fail("no EA trend"), alerts=lambda lat, lon: [],
                                  any_alerts=lambda: False, workers=1, now=BULK_NOW)
    assert results[0]["flow_state"] == "rising fast" and counts["river_rising_fast"] == 1   # 0.30 m is over a fifth of 0.87 m
    assert (results[0]["river_state"]["rise_from"], results[0]["river_state"]["rise_to"]) == ("2026-12-11T18:00:00Z", "2026-12-11T23:30:00Z")
