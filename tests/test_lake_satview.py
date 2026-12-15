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


def test_the_block_keeps_a_picture_up_to_45_days_and_the_call_for_today_in_season_only():
    got = b.lake_satview_block(PIC, {"week_to": "2026-07-19", "image": "2026-07-17", "likely": True, "ndci": 0.2}, TODAY)
    assert got == {"date": "2026-07-17", "img": "satview/A-S2X.webp", "w": 200, "h": 300,
                   "algae": {"week_to": "2026-07-19", "image": "2026-07-17", "likely": True}}
    assert b.lake_satview_block(PIC | {"date": "2026-06-03"}, None, TODAY) is None        # 46 days: gone
    assert b.lake_satview_block(PIC | {"date": "2026-07-20"}, None, TODAY) is None        # after today
    old_week = {"week_to": "2026-07-18", "image": None, "likely": None}
    assert "algae" not in b.lake_satview_block(PIC, old_week, TODAY)
    october = date(2026, 10, 4)
    assert b.lake_satview_block(None, {"week_to": "2026-10-04", "image": "2026-10-02", "likely": True}, october) is None
    gap = b.lake_satview_block(None, {"week_to": "2026-07-19", "image": None, "likely": None}, TODAY)
    assert gap == {"algae": {"week_to": "2026-07-19", "image": None, "likely": None}}   # the gap is said, as a gap


def test_45_day_edge():
    assert b.lake_satview_block(PIC | {"date": "2026-06-04"}, None, TODAY)["date"] == "2026-06-04"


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
           "algae": {"algae-only": {"week_to": "2026-07-19", "image": None, "likely": None}}}
    spots = [{"id": "lake-spot", "kind": "lake"}, {"id": "old-spot", "kind": "lake"}, {"id": "river-ish", "kind": "river"},
             {"id": "algae-only", "kind": "lake"}, {"id": "no-outline", "kind": "lake"}]
    now = pd.Timestamp("2026-07-19 09:00", tz="Europe/London")
    h = b.attach_lake_satview(spots, site=site, now=now, read=lambda t, f: got)
    assert spots[0]["lake_satview"]["img"] == "satview/A-S2X.webp"
    assert "lake_satview" not in spots[1] and "lake_satview" not in spots[2] and "lake_satview" not in spots[4]
    assert spots[3]["lake_satview"] == {"algae": {"week_to": "2026-07-19", "image": None, "likely": None}}
    assert sorted(p.name for p in (site / "satview").iterdir()) == ["A-S2X.webp"]   # the stale and the unshown gone
    assert h["places"] == 2 and h["pictures"] == 1 and h["algae"] == 1 and h["files"] == 1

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
