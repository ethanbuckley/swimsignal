"""The Environment Agency's River Thames stream warnings at the listed Thames spots (thames_stream.py,
docs/THAMES-STREAM-WARNINGS-2026-11.md): parsing the page, placing spots in lock reaches, stale and failed readings, the
log, and that nothing else about any spot changes. No network: the page is a fixture, trimmed from the 29 November 2026
copy (tests/fixtures/thames_stream/)."""

from __future__ import annotations

import copy
import csv
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import duckdb
import pytest

from dipcast import config, thames_stream as T

ROOT = Path(__file__).resolve().parents[1]
FEED = json.loads((ROOT / "tests/fixtures/thames_stream/feed-2026-11-29.json").read_text())
UPDATED = datetime(2026, 11, 29, 10, 32, 50, tzinfo=UTC)
NOW = datetime(2026, 11, 29, 22, 44, tzinfo=UTC)


def warned(*reaches: str, words: str = "Yellow caution: stream increasing") -> dict:
    """The fixture with these reaches under a warning."""
    doc = copy.deepcopy(FEED)
    body = doc["details"]["body"]
    for r in reaches:
        cell = f"<td>{r}</td>\n      <td>No stream warnings</td>"
        assert cell in body, r
        body = body.replace(cell, f"<td>{r}</td>\n      <td>{words}</td>")
    doc["details"]["body"] = body
    return doc


def feed(doc=FEED, fetched=NOW) -> dict:
    return {"state": "ok", "fetched_at": fetched.isoformat(), "requests": 1, **T.parse(doc)}


def spots() -> list[dict]:
    rows = []
    for f in ("spots.csv", "spots-osm.csv"):
        with open(ROOT / f, newline="", encoding="utf-8") as fh:
            rows += [{**r, "lat": float(r["lat"]), "lon": float(r["lon"])} for r in csv.DictReader(fh)]
    return rows


# What each listed Thames spot maps to, worked out by hand against the lock table and the line (the doc's table).
EXPECTED = {
    "thames-lechlade": ["Upstream of St John’s Lock"],
    "thames-buscot-weir": ["Buscot Lock to Grafton Lock"],
    "bw-ukj1402-11946": ["Kings Lock to Godstow Lock", "Godstow Lock to Osney Lock"],   # Wolvercote Mill Stream, by Godstow Lock
    "thames-port-meadow": ["Godstow Lock to Osney Lock"],
    "osm-thames-long-bridges": ["Osney Lock to Iffley Lock"],
    "thames-clifton-hampden": ["Clifton Lock to Days Lock"],
    "bw-ukj1403-11947": ["Benson Lock to Cleeve Lock"],   # Wallingford
    "bw-ukj1102-11941": ["Whitchurch Lock to Mapledurham Lock"],   # Pangbourne Meadow
    "thames-henley": ["Marsh Lock to Hambleden Lock"],
    "thames-hurley": ["Hambleden Lock to Hurley Lock", "Hurley Lock to Temple Lock"],
    "bw-uki2203-11942": ["Molesey Lock to Teddington Lock"],   # Ham and Kingston
}


# ------------------------------------------------------------------------------------------------ the page
def test_the_page_parses_to_45_reaches_with_its_own_time():
    f = T.parse(FEED)
    assert len(f["reaches"]) == 45
    assert f["updated_at"] == "2026-11-29T10:32:50+00:00"
    assert f["heading_date"] == "2026-11-29"
    assert [x["section"] for x in f["reaches"]].count("Lechlade to Oxford") == 13
    assert {x["section"] for x in f["reaches"]} == {"Lechlade to Oxford", "Oxford to Henley", "Henley to Teddington"}
    assert f["reaches"][0] == {"reach": "Upstream of St John’s Lock", "section": "Lechlade to Oxford",
                               "status": "No stream warnings", "warning": False}
    assert f["reaches"][-1]["reach"] == "Molesey Lock to Teddington Lock"
    assert not any(x["warning"] for x in f["reaches"])


def test_a_warning_keeps_the_agencys_words():
    f = T.parse(warned("Buscot Lock to Grafton Lock"))
    got = next(x for x in f["reaches"] if x["reach"] == "Buscot Lock to Grafton Lock")
    assert got["status"] == "Yellow caution: stream increasing" and got["warning"] is True
    red = T.parse(warned("Sonning Lock to Shiplake Lock", words="Red caution: strong stream &amp; rising"))
    got = next(x for x in red["reaches"] if x["reach"] == "Sonning Lock to Shiplake Lock")
    assert got["status"] == "Red caution: strong stream & rising" and got["warning"] is True
    # Only "No stream warnings" is none; words the code has never seen are a warning, said as the Agency wrote them.
    assert T.NONE_WORDS.match("No stream warnings") and T.NONE_WORDS.match(" no stream warning. ")
    assert not T.NONE_WORDS.match("Stream decreasing") and not T.NONE_WORDS.match("No stream warnings until noon")


def test_a_page_without_its_table_or_its_time_is_an_error():
    with pytest.raises(ValueError):
        T.parse({"details": {}})
    with pytest.raises(ValueError):
        T.parse({"public_updated_at": "2026-11-29T10:32:50+00:00", "details": {"body": "<p>Nothing</p>"}})
    no_time = copy.deepcopy(FEED)
    del no_time["public_updated_at"]
    assert T.parse(no_time)["updated_at"] == "2026-11-29T10:32:50+00:00"   # the change history's newest entry
    no_time["details"]["change_history"] = []
    with pytest.raises(ValueError):
        T.parse(no_time)


def test_one_request_with_the_project_user_agent_and_a_failure_never_raises():
    calls = []

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return FEED

    def get(url, **kw):
        calls.append((url, kw))
        return R()
    f = T.fetch(get=get, now=NOW)
    assert f["state"] == "ok" and len(f["reaches"]) == 45 and f["fetched_at"] == NOW.isoformat()
    assert len(calls) == 1 and calls[0][0] == T.FEED_URL
    assert calls[0][1]["headers"]["User-Agent"] == config.USER_AGENT

    def down(url, **kw):
        raise OSError("connection refused")
    f = T.fetch(get=down, now=NOW)
    assert f == {"fetched_at": NOW.isoformat(), "requests": 1, "state": "failed", "error": "connection refused"}


def test_stale_from_30_hours_after_the_pages_own_time():
    f = feed()
    assert T.state_at(f, UPDATED + timedelta(hours=29.9)) == "ok"
    assert T.state_at(f, UPDATED + timedelta(hours=30.1)) == "stale"
    assert T.state_at({"state": "failed"}, NOW) == "failed"
    assert T.state_at(None, NOW) == "failed"
    assert T.state_at({**f, "updated_at": "not a time"}, NOW) == "failed"


# ------------------------------------------------------------------------------------------------ where a spot is
def test_reach_names_give_their_locks():
    assert T.reach_locks("Buscot Lock to Grafton Lock") == ("Buscot Lock", "Grafton Lock")
    assert T.reach_locks("Upstream of St John’s Lock") == (None, "St John’s Lock")
    assert T.reach_locks("General enquiries") == (None, None)
    assert T.key("St John’s Lock") == T.key("St.John's Lock") == "stjohnslock"


def test_the_lock_table_matches_the_page_and_runs_downstream_along_the_line():
    rows = T.read_locks()
    names = []
    for x in T.parse(FEED)["reaches"]:
        names += [n for n in T.reach_locks(x["reach"]) if n and n not in names]
    assert [r["name"] for r in rows] == names and len(rows) == 45
    assert [r["name"] for r in rows if r["river"] != "River Thames"] == ["Blakes Lock"]   # the Kennet's
    line = T._line(str(T.LINE))
    locks = T.thames_locks(rows, line)
    assert len(locks) == 44 and all(lk.off_m < 200 for lk in locks)
    with pytest.raises(ValueError):
        T.thames_locks([rows[1], rows[0]], line)


def test_each_listed_thames_spot_maps_to_its_reach():
    line = T._line(str(T.LINE))
    locks = T.thames_locks(T.read_locks(), line)
    got = {r["id"]: T.reaches_at(r["lat"], r["lon"], locks, line) for r in spots() if T.is_thames_spot(r)}
    assert {k: v.get("reaches") for k, v in got.items()} == EXPECTED
    assert got["thames-hurley"]["lock"] == "Hurley Lock" and got["thames-henley"]["lock"] is None


def test_a_point_off_the_navigation_gets_no_reach():
    line = T._line(str(T.LINE))
    locks = T.thames_locks(T.read_locks(), line)
    assert "below Teddington Lock" in T.reaches_at(51.4455, -0.3245, locks, line)["reason"]   # Eel Pie Island, tidal
    assert "head of navigation" in T.reaches_at(51.6440, -1.8500, locks, line)["reason"]   # Cricklade
    assert "main line" in T.reaches_at(51.7500, -1.4000, locks, line)["reason"]   # fields west of Oxford
    assert not T.is_thames_spot({"river": "River Thames", "kind": "lake"})
    assert not T.is_thames_spot({"river": "River Windrush", "kind": "river"})


# ------------------------------------------------------------------------------------------------ the build
def test_attach_gives_the_reading_and_logs_which_spot_is_where():
    rs = spots()
    h = T.attach(rs, feed(warned("Hurley Lock to Temple Lock")), NOW)
    assert h["state"] == "ok" and h["spots"] == 11 and h["unmapped"] == {} and h["warnings"] == 1
    assert h["mapped"] == EXPECTED
    by = {r["id"]: r for r in rs}
    assert by["thames-hurley"]["thames_stream"] == {
        "reaches": [{"reach": "Hambleden Lock to Hurley Lock", "status": "No stream warnings", "warning": False},
                    {"reach": "Hurley Lock to Temple Lock", "status": "Yellow caution: stream increasing", "warning": True}],
        "lock": "Hurley Lock", "state": "ok", "updated_at": "2026-11-29T10:32:50+00:00", "fetched_at": NOW.isoformat()}
    assert "thames_stream" not in by["windrush-minster-lovell"] and "thames_stream" not in by["bw-ukk1302-11760"]


def test_a_failed_stale_or_missing_reading_is_unavailable_never_none():
    rs = spots()
    T.attach(rs, {"state": "failed", "error": "HTTP 503", "fetched_at": NOW.isoformat()}, NOW)
    t = next(r for r in rs if r["id"] == "thames-henley")["thames_stream"]
    assert t == {"reaches": [{"reach": "Marsh Lock to Hambleden Lock", "status": None, "warning": None}], "lock": None,
                 "state": "failed", "updated_at": None, "fetched_at": NOW.isoformat()}
    rs = spots()
    h = T.attach(rs, feed(), UPDATED + timedelta(hours=31))
    assert h["state"] == "stale"
    assert {r["thames_stream"]["state"] for r in rs if "thames_stream" in r} == {"stale"}
    # A reach the page no longer lists has no status, so the page says the reading is unavailable.
    gone = copy.deepcopy(FEED)
    gone["details"]["body"] = gone["details"]["body"].replace("<td>Marsh Lock to Hambleden Lock</td>", "<td>Marsh Lock to Hambleden Weir Lock</td>")
    rs = spots()
    T.attach(rs, feed(gone), NOW)
    assert next(r for r in rs if r["id"] == "thames-henley")["thames_stream"]["reaches"][0]["status"] is None


@pytest.mark.parametrize("reading", ["ok", "warning", "failed", "stale"])
def test_every_other_field_of_every_spot_is_byte_identical_with_and_without_the_feed(reading):
    base = spots()
    for r in base:   # forecast-shaped fields, so the comparison covers them too
        r["days"] = [{"date": "2026-11-29", "risk": 0.12, "label": "moderate", "rain_48h_mm": 4.2}]
        r["now"] = {"label": "low", "risk": 0.02}
        r["upstream_summary"] = {"overflows": 7}
    before = json.dumps(base, sort_keys=True, default=str)
    rs = copy.deepcopy(base)
    f = {"ok": feed(), "warning": feed(warned("Buscot Lock to Grafton Lock", "Marsh Lock to Hambleden Lock")),
         "failed": {"state": "failed", "error": "timeout", "fetched_at": NOW.isoformat()}, "stale": feed()}[reading]
    T.attach(rs, f, NOW if reading != "stale" else UPDATED + timedelta(days=2))
    assert sum("thames_stream" in r for r in rs) == 11
    after = json.dumps([{k: v for k, v in r.items() if k != "thames_stream"} for r in rs], sort_keys=True, default=str)
    assert after == before


def test_the_log_appends_one_row_a_reach_or_one_failed_row(tmp_path):
    db = tmp_path / "state.duckdb"
    rs = spots()
    f = feed(warned("Hurley Lock to Temple Lock"))
    h = T.attach(rs, f, NOW)
    assert T.log_reading(f, h, NOW, "test", path=db) == 45
    bad = {"state": "failed", "error": "HTTP 503", "fetched_at": (NOW + timedelta(hours=4)).isoformat()}
    assert T.log_reading(bad, T.attach(spots(), bad, NOW), NOW + timedelta(hours=4), "test", path=db) == 1
    con = duckdb.connect(str(db), read_only=True)
    try:
        assert con.execute(f"SELECT count(*) FROM {T.TABLE}").fetchone()[0] == 46
        row = con.execute(f"SELECT state, status, warning, spot_ids, epoch(feed_updated_at), issue_day, heading_date FROM {T.TABLE} "
                          "WHERE reach = 'Hurley Lock to Temple Lock'").fetchone()
        assert row[:4] == ("ok", "Yellow caution: stream increasing", True, "thames-hurley")
        assert row[4] == UPDATED.timestamp() and str(row[5]) == "2026-11-29" and str(row[6]) == "2026-11-29"
        assert con.execute(f"SELECT spot_ids FROM {T.TABLE} WHERE reach = 'Godstow Lock to Osney Lock'").fetchone()[0] == "bw-ukj1402-11946,thames-port-meadow"
        failed = con.execute(f"SELECT state, reach, error FROM {T.TABLE} WHERE state = 'failed'").fetchall()
        assert failed == [("failed", None, "HTTP 503")]
    finally:
        con.close()


def test_the_build_step_reads_once_logs_and_can_be_switched_off(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_site
    calls = []

    def fetch(now):
        calls.append(now)
        return feed()
    rs = spots()
    h = build_site.attach_thames_stream(rs, fetch=fetch, now=NOW, log_path=tmp_path / "s.duckdb")
    assert len(calls) == 1 and h["state"] == "ok" and h["spots"] == 11 and h["logged"] == 45 and h["requests"] == 1
    assert build_site.thames_warnings(h) == []
    failed = build_site.attach_thames_stream(spots(), fetch=lambda now: {"state": "failed", "error": "HTTP 503",
                                                                         "fetched_at": NOW.isoformat()}, now=NOW,
                                             log_path=tmp_path / "s.duckdb")
    assert build_site.thames_warnings(failed) == ["Thames stream warnings failed this update (HTTP 503): "
                                                  "the 11 Thames spots say the reading is unavailable"]
    monkeypatch.setattr(config, "THAMES_STREAM", False)
    rs = spots()
    assert build_site.attach_thames_stream(rs, fetch=fetch, now=NOW, log_path=tmp_path / "s.duckdb") == {"state": "off"}
    assert len(calls) == 1 and not any("thames_stream" in r for r in rs)
