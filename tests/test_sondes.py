"""EA sonde readings beside the forecast (ingest/sondes.py, build_site.attach_sondes; docs/SONDE-READINGS-CONTRACT-v1.md).
Network-free: readings and stations are shaped as the Hydrology API returned them on 13 Nov 2026, and the river
relation is a stub that answers as water_temperature.river_relation does."""

from __future__ import annotations

import importlib.util
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from dipcast.ingest import sondes as sd

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 11, 13, 15, 20, tzinfo=UTC)
HYD = "http://environment.data.gov.uk/hydrology/id/"


def _build_site():
    spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _station(sid: str, label: str, lat: float, lon: float, props=("amm", "do", "turb")) -> dict:
    suffix = {"amm": "amm-i-subdaily-mgL", "do": "do-i-subdaily-pct", "domg": "do-i-subdaily-mgL",
              "turb": "turb-i-subdaily-ntu", "temp": "temp-i-subdaily-C"}
    return {"@id": HYD + "stations/" + sid, "notation": sid, "label": label, "lat": lat, "long": lon,
            "measures": [{"@id": HYD + f"measures/{sid}-{suffix[p]}", "period": 900} for p in props]}


def _reading(sid: str, suffix: str, hours_ago: float, value, quality="Unchecked") -> dict:
    t = NOW - timedelta(hours=hours_ago)
    return {"measure": {"@id": HYD + f"measures/{sid}-{suffix}"}, "date": t.date().isoformat(),
            "dateTime": t.strftime("%Y-%m-%dT%H:%M:%S"), "value": value, "quality": quality}


BOXTED = _station("E06651A", "STOUR_BOXTEDMILL_E_202604", 51.9561, 0.8879)
BURES = _station("E02254A", "STOUR_BURES MILL_E_201704", 51.9707, 0.7700)
TURB_ONLY = _station("E99999A", "STOUR_SOMEWHERE_E_202601", 51.95, 0.9, props=("turb",))


def test_parse_takes_each_property_latest_usable_reading_and_the_day_of_ammonium():
    readings = [
        _reading("E06651A", "amm-i-subdaily-mgL", 3.0, 1.95), _reading("E06651A", "amm-i-subdaily-mgL", 1.0, 2.00),
        _reading("E06651A", "amm-i-subdaily-mgL", 0.25, 1.89),
        _reading("E06651A", "amm-i-subdaily-mgL", 0.1, 1.5, quality="Suspect"),   # the EA's own word: not used
        _reading("E06651A", "do-i-subdaily-pct", 0.25, 86.0), _reading("E06651A", "do-i-subdaily-mgL", 0.25, 9.5),
        _reading("E06651A", "turb-i-subdaily-ntu", 0.25, -1.2),                     # a fault, not the water
        _reading("E06651A", "turb-i-subdaily-ntu", 2.0, 4.38),
        _reading("E06651A", "amm-i-subdaily-mgL", 30.0, 9.0),                       # over a day old
    ]
    got, dropped = sd.parse(readings, [BOXTED, BURES, TURB_ONLY], NOW)
    by = {s.station_id: s for s in got}
    assert set(by) == {"E06651A", "E02254A", "E99999A"}   # a turbidity-only station is listed (v1.1), for the cloudiness
    b = by["E06651A"]
    assert (b.river, b.place, b.where) == ("Stour", "Boxtedmill", "at Boxtedmill")
    assert b.readings["ammonium"].value == 1.89 and b.readings["ammonium"].quality == "Unchecked"
    assert b.readings["ammonium"].observed_at == "2026-11-13T15:05:00Z"
    assert b.readings["dissolved-oxygen"].value == 86.0       # % saturation; mg/L is not read
    assert b.readings["turbidity"].value == 4.38              # the negative one is dropped, the older good one kept
    assert [v for _, v in b.series] == [1.95, 2.00, 1.89]     # oldest first, the suspect and the old one out
    assert by["E02254A"].readings == {}                       # listed, quiet: the page says so
    assert "ammonium" not in by["E99999A"].measures            # and never the tile's: sondes.nearest_on_river(need=...)
    assert dropped == {"unknown measure": 1, "out of range": 1, "flagged by the EA": 1, "too old": 1}
    assert b.url == "https://environment.data.gov.uk/hydrology/station/E06651A"


def test_fetch_is_two_requests_for_the_whole_build_with_the_three_properties_in_one_list():
    calls = []

    def get(url, params):
        calls.append((url, params))
        return [_reading("E06651A", "amm-i-subdaily-mgL", 0.25, 1.89)] if "readings" in url else [BOXTED]

    got = sd.fetch_sondes(NOW, get=get)
    assert got.requests == 2 and len(calls) == 2
    (u1, p1), (u2, p2) = calls
    assert u1 == "https://environment.data.gov.uk/hydrology/data/readings.json"
    assert u2 == "https://environment.data.gov.uk/hydrology/id/stations.json"
    for p in (p1, p2):
        assert [v for k, v in p if k == "observedProperty"] == ["ammonium", "dissolved-oxygen", "turbidity"]
    assert ("mineq-date", "2026-11-12") in p1 and ("status", "statusActive") in p2
    assert got.sondes[0].readings["ammonium"].value == 1.89


def test_a_refusal_is_tried_once_more_and_counted(monkeypatch):
    answers = iter([503, 200, 200])

    def fake_get(url, params=None, headers=None, timeout=None):
        code = next(answers)
        return httpx.Response(code, json={"items": []}, request=httpx.Request("GET", url))

    monkeypatch.setattr(sd.httpx, "get", fake_get)
    monkeypatch.setattr(sd.time, "sleep", lambda s: None)
    assert sd.fetch_sondes(NOW).requests == 3   # 503 then 200 for readings, 200 for stations


def _sonde(sid, river="Stour", lat=51.95, lon=0.89, readings=None):
    return sd.Sonde(station_id=sid, label=sid, river=river, place=sid, where=f"at {sid}", lat=lat, lon=lon,
                    readings=readings or {})


def test_only_upstream_or_at_the_spot_on_the_same_river_nearest_along_the_river():
    near_down, far_up, up, at, other, tidal, broken = (
        _sonde("DOWN", lat=51.951), _sonde("FARUP", lat=51.96), _sonde("UP", lat=51.97), _sonde("AT", lat=51.9502),
        _sonde("OTHER", river="Colne"), _sonde("TIDAL"), _sonde("BROKEN"))
    rel = {"DOWN": ("downstream", 1.3), "FARUP": ("upstream", 21.1), "UP": ("upstream", 7.4), "AT": ("downstream", 0.2),
           "OTHER": ("upstream", 1.0), "TIDAL": None}

    def relate(s):
        if s.station_id == "BROKEN":
            raise ValueError("no snap")
        return rel[s.station_id]

    pick = lambda xs: sd.nearest_on_river(xs, 51.95, 0.89, "River Stour", relate)
    assert pick([near_down, far_up, other, tidal, broken]) is None   # downstream, past the cap, another river, tidal
    s, way, km = pick([near_down, far_up, up, other])
    assert (s.station_id, way, km) == ("UP", "upstream", 7.4)
    s, way, km = pick([up, at])
    assert (s.station_id, way, km) == ("AT", "at", 0.2)               # within AT_KM either way is at the spot
    assert sd.nearest_on_river([up], 51.95, 0.89, None, relate) is None   # no river name: no sonde


def test_attach_never_asks_per_spot_and_lakes_get_none():
    bs = _build_site()
    asked = []
    s = _sonde("E06651A", readings={"ammonium": sd.Reading(1.89, "2026-11-13T15:05:00Z", 0.25, "Unchecked")})

    def fetch(now):
        asked.append(now)
        return sd.Fetched(sondes=[s], requests=2, readings=1, since="2026-11-12")

    spots = [{"id": f"r{i}", "name": f"River {i}", "kind": "river", "river": "River Stour", "lat": 51.95, "lon": 0.89}
             for i in range(40)]
    spots.append({"id": "lake", "name": "A lake", "kind": "lake", "river": "Stour", "lat": 51.95, "lon": 0.89})
    doc = bs.attach_sondes(spots, fetch=fetch, relate=lambda r, x: ("upstream", 7.4), now=NOW)
    assert len(asked) == 1 and doc["fetch"]["requests"] == 2
    assert doc["status"] == "ok" and doc["coverage"]["with_sonde"] == 40 and doc["coverage"]["river_spots"] == 40
    assert "sonde" not in spots[-1]
    b = spots[0]["sonde"]
    assert (b["station_id"], b["direction"], b["river_km"]) == ("E06651A", "upstream", 7.4)
    assert b["readings"]["ammonium"] == {"value": 1.89, "unit": "mg/L", "observed_at": "2026-11-13T15:05:00Z",
                                         "age_hours": 0.25, "quality": "Unchecked"}
    assert "not a count of bacteria" in doc["claim"]["public_wording"]
    assert "No reading does not mean clean water" in doc["claim"]["public_wording"]


def test_an_ea_that_does_not_answer_leaves_the_build_standing():
    bs = _build_site()

    def fetch(now):
        raise httpx.ConnectError("refused")

    spots = [{"id": "r", "name": "River", "kind": "river", "river": "River Stour", "lat": 51.95, "lon": 0.89}]
    doc = bs.attach_sondes(spots, fetch=fetch, now=NOW)
    assert doc["status"] == "unavailable" and "refused" in doc["fetch"]["error"]
    assert doc["spots"] == [] and "sonde" not in spots[0]


@pytest.mark.parametrize("prop", sd.PROPS)
def test_each_property_is_its_fifteen_minute_measure(prop):
    assert prop.suffix.split("-")[1:3] == ["i", "subdaily"] and prop.lo < prop.hi


# ------------------------------------------------------------------------------------------- river cloudiness (v1.1)
# docs/SONDE-READINGS-CONTRACT-v1.md, version 1.1; docs/BROWN-WATER-2026-12.md's observation after its forecast failed.

def test_a_turbidity_only_station_is_listed_with_its_measures_and_its_day_of_turbidity():
    readings = [_reading("E99999A", "turb-i-subdaily-ntu", h, v) for h, v in ((4.0, 3.0), (2.5, 40.0), (1.5, 5.0),
                                                                                (0.5, 6.0))]
    got, _ = sd.parse(readings, [BOXTED, TURB_ONLY], NOW)
    by = {s.station_id: s for s in got}
    assert by["E99999A"].measures == {"turbidity"} and by["E06651A"].measures == {"ammonium", "dissolved-oxygen",
                                                                                  "turbidity"}
    assert [v for _, v in by["E99999A"].turbidity] == [3.0, 40.0, 5.0, 6.0]
    # now: the median of the readings in the 3 h to the latest (40, 5, 6), so one fouled reading does not decide it
    now = sd.turbidity_now(by["E99999A"])
    assert now.value == 6.0 and now.observed_at == "2026-11-13T14:50:00Z" and now.quality == "Unchecked"


def test_the_tile_takes_only_ammonium_stations_and_the_cloudiness_any_turbidity_station():
    amm = sd.Sonde("A", "A", "Stour", "A", "at A", 51.95, 0.89, measures=frozenset({"ammonium", "turbidity"}))
    turb = sd.Sonde("T", "T", "Stour", "T", "at T", 51.95, 0.89, measures=frozenset({"turbidity"}))
    rel = {"A": ("upstream", 9.0), "T": ("upstream", 3.0)}
    pick = lambda need: sd.nearest_on_river([amm, turb], 51.95, 0.89, "River Stour", lambda s: rel[s.station_id],
                                            need=need)
    assert pick("ammonium")[0].station_id == "A"
    assert pick("turbidity")[0].station_id == "T"
    rel["T"] = ("downstream", 1.3)       # the tile's rule: never further downstream than at the spot
    assert pick("turbidity")[0].station_id == "A"


def test_a_makers_name_in_the_label_is_not_the_river():
    ludlow = _station("E06567A", "TEME_LUDLOW_FLUIDION_K_202502", 52.37, -2.72)
    got, _ = sd.parse([], [ludlow], NOW)
    assert (got[0].river, got[0].place) == ("Teme", "Ludlow")


def test_usual_is_one_request_of_daily_medians_before_the_readings_window():
    calls = []

    def day(d, vals, sid="E06141A", quality="Unchecked"):
        return [{"measure": {"@id": HYD + f"measures/{sid}-turb-i-subdaily-ntu"}, "dateTime": f"2026-11-{d:02d}T{h:02d}:00:00",
                 "value": v, "quality": quality} for h, v in enumerate(vals)]

    items = [x for d in range(1, 13) for x in day(d, [2.0, 3.0, 100.0] if d == 1 else [3.0, 4.0, 5.0])]
    items += day(13, [900.0, 900.0, 900.0], quality="Suspect")            # the EA's own word: not used
    items += day(14, [-5.0])                                              # a fault, not the water
    items += [x for d in range(1, 10) for x in day(d, [1.0], sid="E00001A")]   # nine days: too few for a usual

    def get(url, params):
        calls.append((url, params))
        return items

    usual, n = sd.fetch_usual(["E06141A", "E00001A", "E06141A"], "2026-12-06", get=get)
    assert n == 1 and len(calls) == 1
    url, params = calls[0]
    assert url == sd.READINGS
    assert [v for k, v in params if k == "measure"] == ["E00001A-turb-i-subdaily-ntu", "E06141A-turb-i-subdaily-ntu"]
    assert ("mineq-date", "2026-11-06") in params and ("max-date", "2026-12-06") in params
    assert usual == {"E06141A": (4.0, 12)}     # daily medians 3.0 once and 4.0 eleven times; E00001A has 9 days


def test_usual_asks_once_per_thirty_sondes():
    calls = []
    sd.fetch_usual([f"S{i:03d}" for i in range(61)], "2026-12-06", get=lambda u, p: calls.append(p) or [])
    assert [sum(1 for k, _ in p if k == "measure") for p in calls] == [30, 30, 1]


@pytest.mark.parametrize("now,usual,word", [
    (24.0, 4.0, "cloudier"),     # 6 times usual and 20 NTU above
    (13.9, 4.0, "usual"),        # over twice usual but under 10 NTU above: small rivers swing in single figures
    (14.0, 4.0, "cloudier"),
    (60.0, 55.0, "usual"),       # 5 NTU above a cloudy river's usual is not twice it
    (1.0, 4.0, "clearer"),
    (1.5, 3.0, "usual"),         # half of usual but only 1.5 NTU below
    (4.0, 4.0, "usual"),
])
def test_the_word_against_the_sensors_own_usual(now, usual, word):
    assert sd.clarity_word(now, usual) == word


def test_attach_gives_each_river_spot_its_turbidity_sonde_and_one_more_request():
    bs = _build_site()
    t = sd.Sonde("E99999A", "STOUR_SOMEWHERE_E_202601", "Stour", "Somewhere", "at Somewhere", 51.95, 0.89,
                 readings={"turbidity": sd.Reading(30.0, "2026-11-13T15:00:00Z", 0.33, "Unchecked")},
                 measures=frozenset({"turbidity"}), turbidity=(("2026-11-13T15:00:00Z", 30.0),))
    quiet = sd.Sonde("E88888A", "COLNE_QUIET_E_202601", "Colne", "Quiet", "at Quiet", 51.95, 0.89,
                     measures=frozenset({"turbidity"}))
    asked = []

    def usual(ids, since):
        asked.append((ids, since))
        return {"E99999A": (4.0, 30), "E88888A": (2.0, 12)}, 1

    spots = [{"id": f"r{i}", "name": f"River {i}", "kind": "river", "river": "River Stour", "lat": 51.95, "lon": 0.89}
             for i in range(5)]
    spots += [{"id": "colne", "name": "Colne", "kind": "river", "river": "River Colne", "lat": 51.95, "lon": 0.89},
              {"id": "lake", "name": "A lake", "kind": "lake", "river": "Stour", "lat": 51.95, "lon": 0.89}]
    doc = bs.attach_sondes(spots, fetch=lambda now: sd.Fetched([t, quiet], 2, 1, "2026-11-12"),
                           relate=lambda r, x: ("upstream", 3.04), now=NOW, usual=usual)
    assert asked == [(["E88888A", "E99999A"], "2026-11-12")]            # one call for every sonde that serves a spot
    assert doc["fetch"]["requests"] == 3 and doc["fetch"]["usual_requests"] == 1
    assert "sonde" not in spots[0]                                      # no ammonium: no tile
    c = spots[0]["clarity"]
    assert c == {"station_id": "E99999A", "station": "Somewhere", "river": "Stour",
                 "url": "https://environment.data.gov.uk/hydrology/station/E99999A", "direction": "upstream",
                 "river_km": 3.0, "ntu": 30.0, "observed_at": "2026-11-13T15:00:00Z", "age_hours": 0.33,
                 "quality": "Unchecked", "usual_ntu": 4.0, "usual_days": 30, "word": "cloudier"}
    q = spots[5]["clarity"]
    assert q["word"] is None and q["ntu"] is None and q["usual_ntu"] == 2.0   # quiet today: the page says so
    assert "clarity" not in spots[-1]
    assert doc["coverage"]["with_turbidity_sonde"] == 6 and doc["coverage"]["with_clarity_word"] == 5
    assert doc["coverage"]["turbidity_only_sondes"] == 2
    assert "not a bacteria test" in doc["claim"]["clarity_wording"] and "safe" not in doc["claim"]["clarity_wording"]
    assert doc["version"] == "1.1.0" and doc["rules"]["clarity"]["usual_days"] == 30


def test_no_usual_means_no_word_and_the_build_stands():
    bs = _build_site()
    t = sd.Sonde("E99999A", "X", "Stour", "Somewhere", "at Somewhere", 51.95, 0.89,
                 readings={"turbidity": sd.Reading(30.0, "2026-11-13T15:00:00Z", 0.33, "Unchecked")},
                 measures=frozenset({"turbidity"}))

    def usual(ids, since):
        raise httpx.ConnectError("refused")

    spots = [{"id": "r", "name": "River", "kind": "river", "river": "River Stour", "lat": 51.95, "lon": 0.89}]
    doc = bs.attach_sondes(spots, fetch=lambda now: sd.Fetched([t], 2, 1, "2026-11-12"),
                           relate=lambda r, x: ("upstream", 3.0), now=NOW, usual=usual)
    assert doc["status"] == "ok" and "refused" in doc["fetch"]["usual_error"]
    assert spots[0]["clarity"]["word"] is None and spots[0]["clarity"]["ntu"] == 30.0


def test_no_turbidity_sonde_no_extra_request():
    bs = _build_site()
    spots = [{"id": "r", "name": "River", "kind": "river", "river": "River Stour", "lat": 51.95, "lon": 0.89}]

    def usual(ids, since):
        raise AssertionError("asked with nothing to ask for")

    doc = bs.attach_sondes(spots, fetch=lambda now: sd.Fetched([], 2, 0, "2026-11-12"), now=NOW, usual=usual)
    assert doc["fetch"]["requests"] == 2 and doc["clarity"] == []
