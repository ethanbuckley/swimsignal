"""A lake's year from space (scripts/lake_year.py, build_site.attach_lake_space; docs/LAKE-SPACE-2026-12.md): the
rules on made-up arrays and a fake read, no network."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as b  # noqa: E402
import lake_year as y  # noqa: E402
from dipcast import config  # noqa: E402

FRAME = {"grid": "MGRS-30UVF", "epsg": 32630, "box": [500000.0, 6000000.0, 506000.0, 6004000.0]}


def test_twelve_months_back_crosses_the_year():
    got = y.months_back(date(2026, 3, 5))
    assert got[:4] == ["2026-03", "2026-02", "2026-01", "2025-12"] and len(got) == 12 and got[-1] == "2025-04"


def test_the_frame_is_landscape_and_holds_the_lake():
    for lake in ((0, 0, 300, 400), (0, 0, 3200, 9700), (0, 0, 9000, 2000)):
        x0, y0, x1, y1 = y.frame_box(lake)
        assert x0 < lake[0] and y0 < lake[1] and x1 > lake[2] and y1 > lake[3]
        assert (x1 - x0) / (y1 - y0) >= 1.49 and y1 - y0 >= y.FRAME_MIN_H_M


def test_the_brightening_keeps_each_pixels_colour():
    rgb = np.array([[[40, 20, 10], [200, 180, 160]], [[0, 0, 0], [30, 60, 45]]], np.uint8)
    out = y.tone(rgb, np.ones((2, 2), bool)).astype(float)
    assert out.max() <= 255 and (out[1, 0] == 0).all()
    np.testing.assert_allclose(out[0, 0] / out[0, 0].max(), rgb[0, 0] / 40, atol=0.02)
    np.testing.assert_allclose(out[1, 1] / out[1, 1].max(), rgb[1, 1] / 60, atol=0.02)


def test_one_picture_a_date_oldest_first_with_the_newest():
    a, c = {"date": "2026-11-12"}, {"date": "2026-11-16"}
    assert y.frames_of({"months": {"2026-11": a}, "latest": c}) == [a, c]
    assert y.frames_of({"months": {"2026-11": a}, "latest": a}) == [a]
    assert y.frames_of({}) == []


def test_a_place_outside_the_frame_has_no_ring():
    from pyproj import Transformer
    back = Transformer.from_crs(32630, 4326, always_xy=True)
    assert y.marker(*back.transform(503000, 6002000), FRAME) == [0.5, 0.5]
    assert y.marker(*back.transform(499000, 6002000), FRAME) is None


def test_off_the_build_reads_and_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LAKE_SPACE", False)
    spots = [{"id": "p", "kind": "lake", "lat": 54.0, "lon": -3.0}]
    assert b.attach_lake_space(spots, tmp_path, read=None) == {"on": False}
    assert "lake_space" not in spots[0] and not (tmp_path / "satyear").exists()


def test_on_it_writes_the_lakes_file_and_pictures(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LAKE_SPACE", True)
    monkeypatch.setattr(config, "STATE", tmp_path / "state")
    img = tmp_path / "state" / b.LAKE_SPACE_DIR / "img"
    img.mkdir(parents=True)
    for name in ("A.webp", "A-s.webp"):
        (img / name).write_bytes(b"x")
    frame = {"date": "2026-07-17", "img": "A.webp", "thumb": "A-s.webp", "w": 300, "h": 200}
    gone = frame | {"date": "2026-08-01", "img": "gone.webp"}

    def read(today, folder):
        return {"day": today.isoformat(), "spots": {"p": "W1", "r": "W1"},
                "lakes": {"W1": {"frames": [frame, gone], "frame": FRAME, "passes_since": 3}}}

    spots = [{"id": "p", "kind": "lake", "lat": 54.16, "lon": -3.0},
             {"id": "r", "kind": "river", "lat": 54.16, "lon": -3.0}]
    got = b.attach_lake_space(spots, tmp_path / "site", now=pd.Timestamp("2026-07-19 12:00", tz="UTC"), read=read)
    assert got["places"] == 1 and got["pictures"] == 1
    assert spots[0]["lake_space"] == "satyear/W1.json" and "lake_space" not in spots[1]
    doc = json.loads((tmp_path / "site" / "satyear" / "W1.json").read_text())
    assert doc["frames"] == [frame] and doc["passes_since"] == 3 and set(doc["spots"]) == {"p"}
    assert sorted(f.name for f in (tmp_path / "site" / "satyear").iterdir()) == ["A-s.webp", "A.webp", "W1.json"]


def test_a_failed_read_does_not_stop_the_build(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LAKE_SPACE", True)

    def read(today, folder):
        raise OSError("no network")

    got = b.attach_lake_space([], tmp_path, read=read)
    assert got["on"] and "no network" in got["error"]


def test_a_half_read_lake_is_not_shown_and_keeps_its_pictures(tmp_path, monkeypatch):
    import geopandas as gpd
    from shapely.geometry import box

    class Net:
        def summary(self):
            return {}

    def half(cogs, lake, items, outline, today, img_dir, wb, until=None):
        img_dir.mkdir(parents=True, exist_ok=True)
        for n in ("A.webp", "A-s.webp"):
            (img_dir / n).write_bytes(b"x")
        lake["months"] = {"2026-12": {"date": "2026-12-19", "img": "A.webp", "thumb": "A-s.webp"}}
        raise OSError("connection dropped")

    monkeypatch.setattr(y.sv, "search", lambda *a: [])
    monkeypatch.setattr(y, "read_lake", half)
    polys = gpd.GeoDataFrame(geometry=[box(330000, 490000, 331000, 491000)], index=["W1"], crs=27700)
    got = y.read_day(date(2026, 12, 26), tmp_path, net=Net(), lakes=(polys, {"p": "W1"}))
    assert got["lakes"] == {} and "connection dropped" in got["stopped"]
    assert (tmp_path / "img" / "A.webp").is_file() and (tmp_path / "lakes.json").is_file()


def test_haze_counts_bright_blue_and_not_dark_water():
    rgb = np.zeros((1, 4, 3), np.uint8)
    rgb[0] = [[120, 140, 170], [20, 25, 60], [90, 120, 60], [200, 200, 200]]   # haze, deep water, field, white
    assert y.haze(rgb) == 0.25


def test_a_hazy_picture_held_is_let_go_and_not_read_again(tmp_path):
    from PIL import Image
    Image.new("RGB", (30, 20), (130, 150, 180)).save(tmp_path / "hazy.webp")
    Image.new("RGB", (30, 20), (90, 120, 60)).save(tmp_path / "fine.webp")
    hazy, fine = {"img": "hazy.webp", "date": "2026-12-02", "clear": 1.0}, {"img": "fine.webp", "date": "2026-10-18", "clear": 1.0}
    assert not y.clear_enough(hazy, tmp_path) and y.clear_enough(fine, tmp_path)
    assert hazy["clear"] == 0.0 and fine["clear"] == 1.0
    lake = {"frame": {"grid": "G"}, "months": {"2026-10": fine, "2026-12": hazy}, "latest": hazy,
            "tried": {"S": {"date": "2026-12-02", "lake": 1.0, "frame": 1.0, "pic": dict(hazy)}}}
    y.read_lake(None, lake, [], None, date(2026, 12, 27), tmp_path, "W")
    assert list(lake["months"]) == ["2026-10"] and "latest" not in lake
    assert lake["tried"]["S"]["refused"] and "pic" not in lake["tried"]["S"]


def test_the_added_waters_join_the_wfd_lakes():
    doc = json.loads(y.OUTLINES.read_text())
    assert "OpenStreetMap" in doc["licence"]
    polys, spots = y.lakes_to_read()
    assert spots["buttermere"] == "GB31229052" and spots["ullswater-pooley-bridge"] == "GB30228955"
    assert set(doc["waters"]) <= set(polys.index) and set(spots.values()) <= set(polys.index)
    assert spots["scot-lomond-balmaha"] == spots["scot-lomond-milarrochy"] and "carding-mill-reservoir" not in spots
