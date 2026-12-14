"""Rain at the EA gauges nearest an English beach (src/dipcast/beach_gauges.py) and its tile on the water page
(water_tiles.gauges_tile). No request: the fetch is a stand-in."""

import json
import re
import sys
from datetime import UTC, datetime, timedelta
from html import unescape
from pathlib import Path

import pytest

from dipcast import beach_gauges as bg
from dipcast import config, water_pages, water_tiles

REPO = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 14, 21, 0, tzinfo=UTC)
LEVEL = re.compile(r"\b(low|moderate|high|very high) risk\b|\blv-|--(low|moderate|high|veryhigh)\b", re.I)
HARTLEPOOL = "ukc1202-06700"   # a beach with two named gauges within 10 km in the committed table (4.6 and 7.6 km)


@pytest.fixture(autouse=True)
def cache(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE", tmp_path)
    monkeypatch.delenv(bg.ENV, raising=False)   # tests/conftest.py turns the gauges off for every other test
    bg.use({})
    yield tmp_path
    bg.use({})


def slots(end: datetime, hours: float, mm: float = 0.2) -> dict:
    """15-minute readings of mm each for `hours` up to end."""
    return {end - timedelta(minutes=15 * i): mm for i in range(int(hours * 4))}


def text(html: str) -> str:
    return unescape(re.sub(r"<[^>]+>", " ", html))


def test_the_committed_table_holds_two_gauges_at_most_within_10_km():
    t = json.loads(bg.FILE.read_text())
    assert t["schema"] == bg.SCHEMA and t["rule"] == {"reach_km": 10.0, "per_beach": 2}
    points = json.loads((REPO / "data" / "raw" / "bathing_water_points.json").read_text())["england"]
    assert set(t["beaches"]) <= set(points) and len(t["beaches"]) >= 400
    for sid, near in t["beaches"].items():
        assert 1 <= len(near) <= 2 and all(k <= 10 for _, k in near) and [k for _, k in near] == sorted(k for _, k in near)
        assert all(ref in t["gauges"] for ref, _ in near)
    assert all(g["measure"].endswith("-t-15_min-mm") for g in t["gauges"].values())
    assert len(t["gauges"]) <= 220   # the request count the record sized


def test_the_table_script_names_a_gauge_only_from_a_station_at_the_same_place():
    sys.path.insert(0, str(REPO / "scripts"))
    import beach_rain_gauges as s
    fm = [{"stationReference": "0", "lat": 50.8, "long": -4.5, "label": "Rainfall station",
           "measures": [{"@id": "x/0-rainfall-tipping_bucket_raingauge-t-15_min-mm", "parameter": "rainfall"}]},
          {"stationReference": "E1", "lat": 52.0, "long": -1.0, "label": "Rainfall station",
           "measures": [{"@id": "x/E1-rainfall-t-15_min-mm", "parameter": "rainfall"}]}]
    hyd = [{"stationReference": "0", "lat": 54.0, "long": -2.0, "label": "Far Away"},
           {"stationReference": "E1", "lat": 52.001, "long": -1.0, "label": "HIGH  STREET"}]
    g = s.gauges(fm, hyd)
    assert g["0"]["name"] is None and g["E1"]["name"] == "High Street"
    assert s.nearest({"a": [52.05, -1.0], "b": [40.0, 0.0]}, g) == {"a": [["E1", 5.56]]}


def network(now: datetime, hours: float, mm: float = 0.2) -> list[dict]:
    """The whole network's readings newest first, as the API pages them: every table gauge and one gauge not in it."""
    measures = [g["measure"] for g in bg.table()["gauges"].values()] + ["X-rainfall-t-15_min-mm"]
    return [{"dateTime": (now - timedelta(minutes=15 * i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "measure": f"http://environment.data.gov.uk/flood-monitoring/id/measures/{m}", "value": mm}
            for i in range(int(hours * 4)) for m in measures]


def pager(rows: list[dict], asked: list, today: datetime = NOW):
    """The API's pages: `today` or `date`; newest first with `_sorted`, else by gauge then time; PAGE rows from `_offset`."""
    def fetch(params):
        asked.append(params)
        day = params.get("date") or today.date().isoformat()
        mine = [r for r in rows if r["dateTime"][:10] == day]
        mine = mine if "_sorted" in params else sorted(mine, key=lambda r: (r["measure"], r["dateTime"]))
        off = params.get("_offset", 0)
        return mine[off:off + bg.PAGE]
    return fetch


def test_a_cold_cache_fills_from_unsorted_pages_then_tops_up_newest_first(monkeypatch):
    monkeypatch.setattr(bg, "PAGE", 2000)
    asked = []
    h = bg.load(NOW, fetch=pager(network(NOW, 30), asked), source="")
    assert h["mode"] == "fill" and h["state"] == "shown"
    assert asked[0] == {"today": ""} and asked[1] == {"today": "", "_offset": 2000}
    assert {"date": "2026-12-13"} in asked and not any("_sorted" in a for a in asked)
    held = json.loads((config.CACHE / "beach_gauges" / "readings.json").read_text())
    assert "X-rainfall-t-15_min-mm" not in held["readings"] and len(held["readings"]) == len(bg.table()["gauges"])
    assert held["since"] == "2026-12-13T00:00:00+00:00"
    ref = next(iter(bg.table()["gauges"]))
    assert bg.summary(ref, NOW)["mm"] == {3: 2.4, 24: 19.2}
    asked.clear()
    monkeypatch.setattr(bg, "PAGE", 10_000)
    later = NOW + timedelta(hours=2)
    h = bg.load(later, fetch=pager(network(later, 30), asked, later), source="")
    assert h["mode"] == "top-up" and asked == [{"today": "", "_sorted": ""}] and h["state"] == "shown"


def test_a_top_up_that_cannot_reach_the_cache_leaves_a_gap_the_next_build_fills(monkeypatch):
    bg.load(NOW, fetch=pager(network(NOW, 30), []), source="")
    monkeypatch.setattr(bg, "PAGE", 300)
    later = NOW + timedelta(hours=10)
    h = bg.load(later, fetch=pager(network(later, 30), [], later), source="")
    assert h["mode"] == "top-up" and h["state"] == "partial" and h["pages"] == bg.MAX_PAGES
    assert bg.read_since() > later - timedelta(hours=bg.COLD_H)
    assert bg.load(later + timedelta(hours=3), fetch=pager(network(later, 30), [], later), source="")["mode"] == "fill"


def test_before_midnight_utc_a_top_up_pages_the_day_before_too():
    late = datetime(2026, 12, 14, 23, 0, tzinfo=UTC)
    bg.load(late, fetch=pager(network(late, 30), [], late), source="")
    early = datetime(2026, 12, 15, 1, 0, tzinfo=UTC)
    asked = []
    bg.load(early, fetch=pager(network(early, 30), asked, early), source="")
    assert asked[0] == {"today": "", "_sorted": ""} and {"date": "2026-12-14", "_sorted": ""} in asked


def test_off_and_a_feed_that_is_down():
    assert bg.load(NOW, fetch=lambda *a: 1 / 0, source="off") == {"state": "off", "gauges": 0}
    h = bg.load(NOW, fetch=lambda *a: (_ for _ in ()).throw(OSError("down")), source="")
    assert h["state"] == "unavailable" and h["pages"] == 0
    assert all(bg.summary(r, NOW)["state"] == "no reading" for r in bg.table()["gauges"])


def test_the_thread_gives_the_cache_while_the_api_is_slow():
    import threading
    bg.reset()
    bg.write_cache({g["measure"]: slots(NOW, 24) for g in bg.table()["gauges"].values()})
    gate = threading.Event()

    def slow(params):
        gate.wait(5)
        return []
    bg.start(NOW, fetch=slow, source="")
    assert bg.collect(0.05)["state"] == "late, cache used"
    assert bg.summary(next(iter(bg.table()["gauges"])), NOW)["mm"][24] == 19.2
    gate.set()
    assert bg.collect(5)["state"] == "shown"
    bg.reset()


def test_a_total_needs_nine_tenths_of_its_slots_and_bad_values_are_missing_slots():
    held = slots(NOW, 24)
    assert bg.total(held, NOW, 24) == 19.2 and bg.total(held, NOW, 3) == 2.4
    gap = {t: v for i, (t, v) in enumerate(sorted(held.items())) if i % 8}   # one slot in eight missing
    assert bg.total(gap, NOW, 24) is None
    m = "http://x/measures/A-rainfall-t-15_min-mm"
    assert bg.parse([{"dateTime": "2026-12-14T20:45:00Z", "measure": m, "value": -1},
                     {"dateTime": "2026-12-14T20:30:00Z", "measure": m, "value": 999},
                     {"dateTime": "2026-12-14T20:15:00Z", "measure": m, "value": "x"},
                     {"dateTime": "2026-12-14T20:00:00Z", "measure": m, "value": 0.4}]) \
        == {"A-rainfall-t-15_min-mm": {datetime(2026, 12, 14, 20, 0, tzinfo=UTC): 0.4}}


def test_an_old_reading_is_no_recent_reading_never_dry():
    ref = bg.near(HARTLEPOOL)[0]["ref"]
    bg.use({ref: slots(NOW - timedelta(hours=4), 24)})
    s = bg.summary(ref, NOW)
    assert s["state"] == "no recent reading" and s["mm"] == {}


def page(site_id: str = HARTLEPOOL, now: datetime = NOW) -> str:
    at = tuple(json.loads((REPO / "data" / "raw" / "bathing_water_points.json").read_text())["england"][site_id])
    return water_tiles.gauges_tile(site_id, at, now)


def test_the_tile_leads_with_the_nearest_gauge_s_day_and_says_when_it_read():
    g = bg.near(HARTLEPOOL)
    assert len(g) == 2
    bg.use({g[0]["ref"]: slots(NOW - timedelta(minutes=30), 24, 0.1), g[1]["ref"]: slots(NOW, 24, 0.3)})
    t = page()
    assert re.search(r'<section class="wt" id="gauges" data-until="2026-12-15T02:30:00Z">', t)
    assert '<span class="fig">9.6<small>mm</small></span>' in t
    face = text(re.search(r'<p class="wt-face">(.*?)</p>', t).group(1))
    assert f"In the 24 hours to 20:30 on Mon 14 Dec, at {bg.said_name(g[0])}" in face and "1.2\xa0mm in the last 3 hours." in face
    assert "not at this beach" in text(t) and "never as a dry spell" in text(t) and "Open Government Licence" in t
    assert "document.getElementById('gauges')" in t
    assert not LEVEL.search(t) and "safe" not in text(t).lower().split() and "clean" not in text(t).lower()
    assert "—" not in t


def test_a_gauge_without_a_full_day_hands_the_face_to_the_next_and_says_so():
    g = bg.near(HARTLEPOOL)
    bg.use({g[0]["ref"]: slots(NOW, 2), g[1]["ref"]: slots(NOW, 24)})
    t = page()
    assert f"at {bg.said_name(g[1])}" in text(t) and "The nearer gauge has no full day." in text(t)
    assert "readings missing, so no total" in text(t)
    bg.use({g[0]["ref"]: slots(NOW, 3), g[1]["ref"]: slots(NOW, 2)})   # 3 hours, no full day anywhere: the 3 hours lead
    t = page()
    assert '<span class="fig">2.4<small>mm</small></span>' in t and "In the 3 hours to 21:00" in text(t)
    assert "No full day of readings yet." in text(t)
    bg.use({g[0]["ref"]: slots(NOW, 3), g[1]["ref"]: slots(NOW, 24)})   # a full 3 hours, not a full day
    assert "Readings are missing in the last 24 hours, so no total for them." in text(page())


def test_no_reading_anywhere_says_no_reading_and_shows_no_figure():
    g = bg.near(HARTLEPOOL)
    bg.use({g[0]["ref"]: {}, g[1]["ref"]: slots(NOW - timedelta(hours=5), 24)})
    t = page()
    assert '<span class="fig words">No reading</span>' in t and "No recent readings" in text(t) and "not a reading of no rain" in text(t)
    assert "data-until" not in t and "<script>" not in t
    assert "no reading in the last 4 days" in text(t) and "no reading since 16:00 on Mon 14 Dec" in text(t)
    assert not re.search(r"\b0(\.0)?&nbsp;mm", t)


def test_no_tile_when_the_feed_is_off_or_the_beach_has_no_gauge():
    assert page() == ""
    bg.use({"x": slots(NOW, 24)})
    far = next(s for s in json.loads((REPO / "data" / "raw" / "bathing_water_points.json").read_text())["england"]
               if s not in bg.table()["beaches"])
    assert page(far) == ""


def test_the_english_page_puts_the_gauges_after_the_rain_and_credits_them():
    g = bg.near(HARTLEPOOL)
    bg.use({g[0]["ref"]: slots(NOW, 24)})
    site = {"id": HARTLEPOOL, "name": "Seaton Carew North", "kind": "coast", "rain_now": {"mm": 1.3, "date": "2026-12-14"},
            "rating": {"value": "Good", "year": 2026}, "advice": {"state": "unavailable"},
            "profile": "https://environment.data.gov.uk/bwq/profiles/profile.html?site=" + HARTLEPOOL}
    at = tuple(json.loads((REPO / "data" / "raw" / "bathing_water_points.json").read_text())["england"][HARTLEPOOL])
    html = water_pages.page("england", site, {"sites": [site], "fetched_at": "2026-12-14T20:00:00+00:00"}, "", now=NOW, at=at)
    assert html.index('id="rain"') < html.index('id="gauges"')
    assert "this uses Environment Agency rainfall data from the real-time data API" in html.split('id="sources"')[1]


def test_a_page_that_fails_once_is_asked_again():
    tries = []

    def flaky(params):
        tries.append(params)
        if len(tries) == 1:
            raise OSError("dropped")
        return network(NOW, 30)[: bg.PAGE // 4]
    h = bg.load(NOW, fetch=flaky, source="")
    assert tries[0] == tries[1] == {"today": ""} and h["pages"] >= 1 and h["state"] != "unavailable"
