"""A lake from space on lake places (scripts/lake_satview.py, build_site.attach_lake_satview;
docs/LAKE-SATVIEW-2026-12.md): the rules on made-up arrays and a fake read, no network."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as b  # noqa: E402
import lake_satview as v  # noqa: E402
from dipcast import config  # noqa: E402

TODAY = date(2026, 7, 19)
PIC = {"date": "2026-07-17", "img": "A-S2X.webp", "w": 200, "h": 300}


def test_the_cores_file_holds_the_frozen_candidate_and_23_places():
    doc = json.loads(v.CORES.read_text())
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    assert doc["candidate"]["code"] == sha(ROOT / "scripts" / "lake_algae_weekly_candidate.py")
    assert doc["candidate"]["params"] == sha(ROOT / "data" / "research" / "lake_algae_weekly_candidate.v1.json")
    cores = v.load_cores()
    assert len(cores) == 23
    for p in cores.values():
        for c in p["tiles"].values():
            assert c.dtype == bool and c.shape == (101, 101) and c.sum() >= 9   # #377: 1 km at 20 m, 9 core pixels


GREEN = {"name": "Frensham Great Pond", "clear_weeks": 11, "green_weeks": 7, "often": True, "season": 2026}


def test_the_block_keeps_a_picture_up_to_45_days_and_the_often_green_fact_all_year():
    got = b.lake_satview_block(PIC, GREEN, "2026-07-18", TODAY)
    assert got == {"date": "2026-07-17", "img": "satview/A-S2X.webp", "w": 200, "h": 300,
                   "often_green": {"season": 2026, "clear_weeks": 11, "green_weeks": 7}, "latest_clear": "2026-07-18"}
    assert b.lake_satview_block(PIC | {"date": "2026-06-03"}, None, None, TODAY) is None        # 46 days: gone
    assert b.lake_satview_block(PIC | {"date": "2026-07-20"}, None, None, TODAY) is None        # after today
    # no picture outline (Frensham): the fact with the core's date; the picture's date when it is newer
    assert b.lake_satview_block(None, GREEN, "2026-07-10", TODAY)["latest_clear"] == "2026-07-10"
    assert b.lake_satview_block(PIC, GREEN, "2026-07-10", TODAY)["latest_clear"] == "2026-07-17"
    # a missing or stale date is left out, never guessed; the fact stays
    winter = date(2026, 12, 15)
    assert b.lake_satview_block(None, GREEN, None, winter) == {"often_green": {"season": 2026, "clear_weeks": 11, "green_weeks": 7}}
    assert "latest_clear" not in b.lake_satview_block(None, GREEN, "2026-10-30", winter)
    # a lake not in the file gets no fact, and nothing at all without a picture
    assert "often_green" not in b.lake_satview_block(PIC, None, "2026-07-18", TODAY)
    assert b.lake_satview_block(None, None, "2026-07-18", TODAY) is None


def test_45_day_edge():
    assert b.lake_satview_block(PIC | {"date": "2026-06-04"}, None, None, TODAY)["date"] == "2026-06-04"


def test_often_green_file_is_the_lab_season_by_the_rule():
    doc = json.loads(v.OFTEN.read_text())
    assert doc["source_sha256"] == hashlib.sha256(v.LAB_SPACE.read_bytes()).hexdigest()
    assert doc["places"] == v.often_green_of(json.loads(v.LAB_SPACE.read_text()))
    assert sorted(v.load_often()) == ["bw-ukj2310-11945"]                       # Frensham Great Pond, 7 of 11
    space = {"places": [
        {"id": "a", "weeks": [{"likely": True}] * 2 + [{"likely": False}] * 4 + [{"likely": None}] * 9},   # 2 of 6
        {"id": "b", "weeks": [{"likely": True}] * 3 + [{"likely": False}] * 2},                            # 5 clear: too few
        {"id": "c", "weeks": [{"likely": True}] * 1 + [{"likely": False}] * 9}]}
    got = v.often_green_of(space)
    assert (got["a"]["often"], got["b"]["often"], got["c"]["often"]) == (True, False, False)
    assert got["a"]["clear_weeks"] == 6                                          # a week with no image counts for nothing


def test_latest_usable_is_the_newest_usable_scene_within_45_days():
    recs = [{"scene_date": "2026-12-09", "usable": False}, {"scene_date": "2026-12-01", "usable": True},
            {"scene_date": "2026-10-30", "usable": True}, None]
    assert v.latest_usable(recs, date(2026, 12, 15)) == "2026-12-01"
    assert v.latest_usable(recs[:1], date(2026, 12, 15)) is None
    assert v.latest_usable(recs[2:3], date(2026, 12, 15)) is None              # 46 days


def test_switch_off_reads_and_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "LAKE_SATVIEW", False)
    spots = [{"id": "lake-spot", "kind": "lake"}]

    def boom(*a):
        raise AssertionError("read with the switch off")
    assert b.attach_lake_satview(spots, site=tmp_path, read=boom) == {"on": False}
    assert "lake_satview" not in spots[0] and not (tmp_path / "satview").exists()


def test_switch_on_copies_only_shown_pictures_and_never_fails_the_build(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "LAKE_SATVIEW", True)
    monkeypatch.setattr(config, "STATE", tmp_path / "state")
    img = tmp_path / "state" / "lake_satview" / "img"
    img.mkdir(parents=True)
    (img / "A-S2X.webp").write_bytes(b"RIFF")
    (img / "B-OLD.webp").write_bytes(b"RIFF")
    site = tmp_path / "site"
    (site / "satview").mkdir(parents=True)
    (site / "satview" / "stale.webp").write_bytes(b"x")
    got = {"day": "2026-07-19", "read": True, "season": True,
           "spots": {"lake-spot": "A", "old-spot": "B", "river-ish": "A", "algae-only": "C"},
           "pictures": {"A": PIC, "B": PIC | {"img": "B-OLD.webp", "date": "2026-05-01"}},
           "algae": {"algae-only": {"week_to": "2026-07-19", "image": "2026-07-18", "likely": True}},
           "latest_usable": {"green-only": "2026-07-18"}}
    monkeypatch.setattr(v, "load_often", lambda: {"green-only": GREEN})
    spots = [{"id": "lake-spot", "kind": "lake"}, {"id": "old-spot", "kind": "lake"}, {"id": "river-ish", "kind": "river"},
             {"id": "algae-only", "kind": "lake"}, {"id": "no-outline", "kind": "lake"}, {"id": "green-only", "kind": "lake"}]
    now = pd.Timestamp("2026-07-19 09:00", tz="Europe/London")
    h = b.attach_lake_satview(spots, site=site, now=now, read=lambda t, f: got)
    assert spots[0]["lake_satview"]["img"] == "satview/A-S2X.webp"
    assert "lake_satview" not in spots[1] and "lake_satview" not in spots[2] and "lake_satview" not in spots[4]
    assert "lake_satview" not in spots[3]                     # the weekly call is no longer carried to the page
    assert spots[5]["lake_satview"] == {"often_green": {"season": 2026, "clear_weeks": 11, "green_weeks": 7},
                                        "latest_clear": "2026-07-18"}
    assert sorted(p.name for p in (site / "satview").iterdir()) == ["A-S2X.webp"]   # the stale and the unshown gone
    assert h["places"] == 2 and h["pictures"] == 1 and h["often_green"] == 1 and h["files"] == 1

    def fails(t, f):
        raise RuntimeError("HTTP 503 from earth-search")
    spots = [{"id": "lake-spot", "kind": "lake"}]
    h = b.attach_lake_satview(spots, site=site, now=now, read=fails)
    assert h["error"].startswith("HTTP 503") and "lake_satview" not in spots[0]


def test_crop_level_clear_share_and_gain():
    x0, y0, x1, y1 = v.crop_box((1000.0, 2000.0, 1300.0, 2200.0))        # a 300 m tarn: widened to 2 km
    assert (round(x1 - x0), round(y1 - y0)) == (2000, 2000)
    assert (x0 + x1) / 2 == 1150.0 and (y0 + y1) / 2 == 2100.0
    x0, y0, x1, y1 = v.crop_box((0.0, 0.0, 9700.0, 3200.0))                # a long lake: its box plus 150 m
    assert (round(x1 - x0), round(y1 - y0)) == (10000, 3500)
    assert v.picture_level(2000) == 0 and v.picture_level(6400) == 0 and v.picture_level(6401) == 1
    assert v.picture_level(10000) == 1 and v.picture_level(30000) == 3
    scl = np.array([[6, 6, 9, 3], [6, 2, 6, 8]], np.uint8)
    inside = np.array([[1, 1, 1, 0], [1, 1, 1, 1]], bool)
    share, n = v.clear_share(scl, inside)
    assert n == 7 and share == pytest.approx(5 / 7)                         # cloud (9, 8) is not clear; 3 is outside
    assert v.clear_share(scl, np.zeros_like(inside)) == (0.0, 0)
    dark = np.full((10, 10), 40, np.uint8)
    assert v.brighten_gain(dark) == 3.0                                      # at most three times
    assert v.brighten_gain(np.full((10, 10), 250, np.uint8)) == 1.0         # never darker
    assert v.brighten_gain(np.full((10, 10), 110, np.uint8)) == pytest.approx(2.0)


def test_box_window_and_inside_mask_on_a_grid():
    t = [20.0, 0.0, 1000.0, 0.0, -20.0, 5000.0]
    win = v.box_window(t, (1100.0, 4700.0, 1300.0, 4900.0))
    assert win == (5, 15, 5, 15)
    m = v.inside_mask(box(1100, 4700, 1300, 4900), t, win)
    assert m.shape == (10, 10) and m.all()
    win2 = v.box_window(t, (1100.0, 4700.0, 1300.0, 4900.0), 2)              # an overview twice as coarse
    assert win2 == (2, 8, 2, 8)


def test_the_week_call_is_the_frozen_candidate():
    params = v.cand.load()
    s = lambda d, r, **k: {"scene_date": d, "item_id": f"S{d}", "usable": True, "reading": r, "clear_core": 50,  # noqa: E731
                            "core_brightness": 0.05, "index_iqr": 0.02, "read": True, **k}
    hi = params["threshold_ndci"] + 0.01
    assert v.week_call([s("2026-07-17", hi)], TODAY, params)["likely"] is True
    assert v.week_call([s("2026-07-17", hi - 0.02)], TODAY, params)["likely"] is False
    got = v.week_call([s("2026-07-12", hi)], TODAY, params)                  # 7 days before: outside the week
    assert got == {"week_to": "2026-07-19", "image": None, "likely": None, "ndci": None, "scene": None}
    marked = v.week_call([s("2026-07-17", hi, core_brightness=0.001)], TODAY, params)   # low-signal: not used
    assert marked["likely"] is None
    assert v.in_season(date(2026, 5, 1)) and v.in_season(date(2026, 9, 30)) and not v.in_season(date(2026, 10, 1))


def test_an_overview_the_file_does_not_have_is_refused():
    import cog
    one = cog.write_tiff(np.zeros((16, 16), np.uint8), tile=16)
    assert cog.parse(one).width == 16
    with pytest.raises(cog.Unsupported):
        cog.parse(one, None, level=1)


def test_read_day_dates_an_often_green_place_out_of_season_newest_first(monkeypatch, tmp_path):
    import geopandas as gpd

    class Net:
        def summary(self):
            return {"requests": 0, "bytes": 0}
    def item(d, cloud=50.0):
        return {"id": f"S2X_{d}", "properties": {"datetime": f"{d}T11:00:00Z", "grid:code": "MGRS-30UXC",
                                                   "eo:cloud_cover": cloud},
                "geometry": {"type": "Polygon", "coordinates": [[[-2, 50], [1, 50], [1, 53], [-2, 53], [-2, 50]]]}}
    items = [item("2026-12-12"), item("2026-12-09"), item("2026-12-03"), item("2026-11-28"), item("2026-12-13", 99.0)]
    usable = {"2026-12-09": True}
    asked = []

    def scl(net, it, site):
        d = it["properties"]["datetime"][:10]
        asked.append(d)
        return {"item_id": it["id"], "scene_date": d, "usable": usable.get(d, False), "read": False}
    monkeypatch.setattr(v, "search", lambda net, a, b, g: items)
    monkeypatch.setattr(v, "read_algae_scl", scl)
    monkeypatch.setattr(v.cand, "load", lambda: {"window_days": 7})
    lakes = (gpd.GeoDataFrame(geometry=[], crs=27700), {})
    cores = {"green-only": {"lon": -0.79, "lat": 51.16, "tiles": {"MGRS-30UXC": np.ones((101, 101), bool)}},
             "other": {"lon": -0.6, "lat": 52.6, "tiles": {"MGRS-30UXC": np.ones((101, 101), bool)}}}
    got = v.read_day(date(2026, 12, 15), tmp_path, net=Net(), lakes=lakes, cores=cores, often={"green-only": GREEN})
    assert got["latest_usable"] == {"green-only": "2026-12-09"}
    assert asked == ["2026-12-12", "2026-12-09"]          # newest first, stops at the first usable, skips 99% cloud
    assert got["algae"] == {}                               # no weekly call out of season
