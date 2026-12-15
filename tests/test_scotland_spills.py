"""Scottish Water's overflow monitors near each Scottish bathing water (scotland_spills): which count, the window,
Scottish Water's "indicate, not confirm" wording, missing data, and where the line, tile, note and credit show."""

import copy
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from pyproj import Transformer

from dipcast import scotland, scotland_spills, water_pages

REPO = Path(__file__).resolve().parents[1]
TO_BNG = Transformer.from_crs("EPSG:4326", "EPSG:27700", always_xy=True)
TO_LL = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
SITE = (57.15547, -2.07766)   # Aberdeen, SEPA's point (the page fixture's water)
SX, SY = TO_BNG.transform(SITE[1], SITE[0])
FETCHED = pd.Timestamp("2026-12-10T21:00:00Z")
NOW = pd.Timestamp("2026-12-10T23:08:00Z")


def asset(site_id, dx, dy, **kw):
    lon, lat = TO_LL.transform(SX + dx, SY + dy)
    row = {"site_id": site_id, "site_name": f"{site_id} SPS CSO", "asset_type": "CSO", "emergency": False,
           "status": 0, "data_state": "live", "latest_event_start": None, "latest_event_end": None,
           "receiving_watercourse": "North Sea", "lat": lat, "lon": lon, "fetched_at": FETCHED.isoformat()}
    return row | kw


def snap(rows):
    return pd.DataFrame(rows)


def sites():
    return [{"id": "sepa-233616", "name": "Aberdeen", "lat": SITE[0], "lon": SITE[1]}, {"id": "sepa-1", "name": "No point",
                                                                                        "lat": None, "lon": None}]


def test_attach_counts_sea_outfalls_and_emergency_overflows_by_distance_and_ends_the_window_at_the_snapshot():
    s = sites()
    health = scotland_spills.attach(s, snap([
        asset("SEA", 1500, 0, status=1, latest_event_start="2026-12-10T19:00:00Z"),          # marine, running
        asset("EO", -800, 300, emergency=True, asset_type="EO",
              latest_event_start="2026-12-09T03:00:00Z", latest_event_end="2026-12-09T04:10:00Z"),
        asset("FAR", 3000, 0, status=1, latest_event_start="2026-12-10T19:00:00Z"),           # outside 2 km, no river
        asset("OLD", 500, 0, latest_event_start="2026-12-08T10:00:00Z", latest_event_end="2026-12-08T11:00:00Z"),
        asset("OFF", 0, 900, status=-1, data_state="offline"),
    ]), None, NOW)
    near = s[0]["spills_nearby"]
    assert health == {"sites": 1, "with_overflows": 1, "with_indication": 1, "no_point": 1,
                      "snapshot_fetched_at": FETCHED.isoformat()}
    assert near["nation"] == "scotland" and near["to"] == FETCHED.isoformat() and near["window_h"] == 48
    assert (near["overflows"], near["spilled"], near["running"], near["reporting"]) == (4, 2, 1, 3)
    assert near["spilled_ids"] == ["SEA", "EO"]
    assert "spills_nearby" not in s[1]


def test_no_snapshot_or_an_old_one_says_the_monitors_could_not_be_read_never_nothing():
    for snapshot in (None, snap([asset("A", 100, 0, fetched_at="2026-12-10T15:00:00Z")])):
        s = sites()
        health = scotland_spills.attach(s, snapshot, None, NOW)
        assert health["unavailable"] is True
        line = scotland_spills.line(s[0])
        assert line.startswith("Scottish Water's overflow monitors could not be read for this update")
        assert line.endswith("That does not mean none overflowed")


def test_line_keeps_scottish_waters_indicate_not_confirm_wording():
    base = {"nation": "scotland", "window_h": 48, "to": FETCHED.isoformat()}
    lines = [scotland_spills.line({"spills_nearby": {**base, **c}}) for c in (
        {"overflows": 0, "reporting": 0, "spilled": 0, "running": 0},
        {"overflows": 5, "reporting": 5, "spilled": 0, "running": 0},
        {"overflows": 7, "reporting": 5, "spilled": 3, "running": 1},
        {"overflows": 1, "reporting": 0, "spilled": 0, "running": 0},
        {"overflows": 1, "reporting": 1, "spilled": 1, "running": 1})]
    assert lines[0] == "No Scottish Water overflow monitor on our map near or upstream of this water"
    assert "none of 5 indicated an overflow in the 48 hours to <time" in lines[1] and "not reporting" not in lines[1]
    assert "3 of 7 indicated an overflow" in lines[2] and "(1 still indicating one at the last update)" in lines[2]
    assert lines[2].endswith(". 2 of them are not reporting live, so an overflow could have gone unseen")
    assert lines[3].endswith(", but it is not reporting live, so an overflow could have gone unseen")
    assert lines[4] == "One Scottish Water overflow monitor near or upstream of this water: it indicates an overflow at the last update"
    for x in lines:   # never England's words: a monitor indicates, it does not confirm a spill or a discharge
        assert not re.search(r"spill|discharg", x)
    assert "do not confirm overflow events, they only indicate them" in scotland_spills.NOTE
    assert "SEPA&#x27;s advice" not in scotland_spills.NOTE and "not a water test, a forecast or SEPA's advice" in scotland_spills.NOTE


def attached_site():
    d = json.loads((REPO / "tests" / "fixtures" / "water_pages.json").read_text())
    site = copy.deepcopy(d["scotland"]["sites"][0])
    scotland_spills.attach([site], snap([
        asset("SEA", 1500, 0, site_name="ABERDEEN NIGG SPS CSO", status=1, latest_event_start="2026-12-10T19:00:00Z"),
        asset("Q", 400, 0)]), None, NOW)
    return d, site


def test_the_scottish_list_shows_the_line_and_the_note_and_credit_once():
    d, site = attached_site()
    html = scotland.render({**d["scotland"], "sites": [site, site]})
    assert html.count("1 of 2 indicated an overflow in the 48 hours to <time") == 2
    assert html.count("do not confirm overflow events") == 1 and html.count("Overflow monitoring: Scottish Water") == 1
    plain = scotland.render(d["scotland"])
    assert "Scottish Water" not in plain


def test_the_waters_page_has_an_overflows_tile_and_credits_scottish_water_in_its_sources():
    d, site = attached_site()
    html = water_pages.page("scotland", site, d["scotland"], "", now=datetime(2026, 12, 10, 23, 8, tzinfo=UTC))
    tile = re.search(r'<section class="wt" id="overflows".*?</section>', html, re.S).group(0)
    assert '<span class="fig">1<small>of 2</small></span>' in tile and "1 still indicating one at the last update" in tile
    assert "Aberdeen Nigg pumping station overflow" in tile and "1.5 km from SEPA's point in a straight line" in tile
    rating = re.search(r'<section class="wt" id="rating".*?</section>', html, re.S).group(0)
    assert "indicated an overflow" not in rating   # the line has its own tile, not the rating's
    sources = html.split('<h2 id="sources">')[1] if '<h2 id="sources">' in html else html.split("<h2>Sources</h2>")[1]
    assert "Overflow monitoring: Scottish Water" in sources
    prose = water_pages.body("scotland", site, d["scotland"], None, None, datetime(2026, 12, 10, 23, 8, tzinfo=UTC), None)
    assert "<h2>Sewage overflows near this water</h2>" in prose and prose.count("1 of 2 indicated an overflow") == 1
