"""The latest clear picture of a beach (scripts/beach_recent.py, build_site.attach_beach_recent;
docs/BEACH-RECENT-2026-12.md): the rules on made-up arrays and a fake read, no network."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import beach_recent as br  # noqa: E402
import build_site as b  # noqa: E402
from dipcast import beach_pictures, config  # noqa: E402


def test_every_frame_is_the_pictures_size_on_a_beach_that_has_one():
    got = br.frames()
    assert len(got) > 800
    for f in got.values():
        x0, y0, x1, y1 = f["box"]
        assert (x1 - x0, y1 - y0) == (10 * beach_pictures.W, 10 * beach_pictures.H)


def test_cloud_over_the_beach_is_refused_even_when_the_frame_is_nearly_clear():
    scl = np.full((320, 450), 4, np.uint8)
    assert br.judge(scl, [450, 320])
    scl[140:180, 200:250] = 9          # cloud on the ring only: 2,000 of 144,000 pixels
    assert not br.judge(scl, [450, 320])
    assert br.judge(scl, [60, 60])


def test_off_the_build_reads_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BEACH_RECENT", False)
    assert b.attach_beach_recent(tmp_path, read=None) == {"on": False}


def test_on_a_newer_picture_takes_the_place_of_the_summer_one(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BEACH_RECENT", True)
    monkeypatch.setattr(config, "STATE", tmp_path / "state")
    water, p = next(iter(beach_pictures.table()["waters"].items()))
    img = tmp_path / "state" / b.BEACH_RECENT_DIR / "img"
    img.mkdir(parents=True)
    (img / f"{water}.webp").write_bytes(b"new")
    placed = tmp_path / "site" / beach_pictures.FOLDER
    placed.mkdir(parents=True)
    (placed / f"{water}.webp").write_bytes(b"old")
    monkeypatch.setattr(beach_pictures, "_placed", {water})
    monkeypatch.setattr(beach_pictures, "_recent", {})

    def read(today, folder):
        return {"day": today.isoformat(), "waters": {water: {"date": "2026-11-12"}, "gone": {"date": "2026-11-12"}}}

    got = b.attach_beach_recent(tmp_path / "site", now=pd.Timestamp("2026-12-01 12:00", tz="UTC"), read=read)
    assert got["used"] == 1 and (placed / f"{water}.webp").read_bytes() == b"new"
    now = beach_pictures.of(water)
    assert now["date"] == "2026-11-12" and now["recent"] and now["at"] == p["at"] and now["spots"] == p["spots"]


def test_a_picture_too_old_is_dropped_and_a_day_is_read_once(tmp_path):
    class NoNet:
        def post_json(self, *a):
            raise RuntimeError("down")

        def summary(self):
            return {"requests": 1, "bytes": 0}

    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "w.webp").write_bytes(b"x")
    (tmp_path / "waters.json").write_text(json.dumps({"w": {"date": "2026-09-01"}}))
    frame = {"grid": "MGRS-30UVF", "epsg": 32630, "box": [500000, 6000000, 509000, 6006400], "at": [450, 320]}
    got = br.read_day(date(2026, 12, 27), tmp_path, net=NoNet(), waters={"w": frame})
    assert got["waters"] == {} and "down" in got["stopped"] and not (tmp_path / "img" / "w.webp").exists()
    assert br.read_day(date(2026, 12, 27), tmp_path, waters={"w": frame})["read"] is False


def test_england_fills_first():
    ids = ["BPNBF050000150001", "IEEABWC020_0000_0600", "daer1", "sepa1", "ukl1900-1", "ukc2102-1", "ukk3100-1"]
    ordered = sorted(ids, key=lambda w: (not br.in_england(w), w))
    assert ordered[:2] == ["ukc2102-1", "ukk3100-1"]
    assert "ukl1900-1" in ordered[2:]
