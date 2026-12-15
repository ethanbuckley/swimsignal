"""The build's dated satellite reading at lake places (build_site.attach_lake_sat; docs/LAKE-SAT-READING-2026-12.md):
made-up readings and a fake of #964's harness, no network."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import box, mapping

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_site as b  # noqa: E402
from dipcast import config  # noqa: E402

TODAY = date(2026, 7, 20)


def test_the_line_needs_a_reading_at_most_14_days_old_and_rounds_half_up():
    rec = {"date": "2026-07-06", "reading": 16.5, "platform": "landsat-9"}
    assert b.lake_sat_line(rec, TODAY) == {"date": "2026-07-06", "temp_c": 17, "platform": "landsat-9"}
    assert b.lake_sat_line(rec | {"reading": 16.49}, TODAY)["temp_c"] == 16
    assert b.lake_sat_line(rec | {"date": "2026-07-05"}, TODAY) is None       # 15 days old
    assert b.lake_sat_line(rec | {"date": "2026-07-21"}, TODAY) is None       # after today
    assert b.lake_sat_line(rec | {"reading": None}, TODAY) is None            # a cloudy pass is not a reading
    assert b.lake_sat_line(None, TODAY) is None


def test_pairs_skip_full_cloud_no_grid_read_pairs_and_lakes_outside_the_footprint():
    outlines = {"A": box(-3.0, 54.0, -2.9, 54.1), "B": box(1.0, 52.0, 1.1, 52.1)}
    fp = mapping(box(-4, 53, -2, 55))
    it = {"id": "S1", "cc": 40.0, "epsg": 32630, "transform": [30, 0, 0, 0, -30, 0], "footprint": fp}
    items = [it, it | {"id": "S2", "cc": 100.0}, it | {"id": "S3", "epsg": None}, it | {"id": "S4"}]
    got = b.lake_sat_pairs(items, outlines, ["A", "B"], {"S4|A": {"date": "2026-07-01"}}, 100.0)
    assert got == [("S1", "A")]


def test_newest_takes_the_latest_image_then_more_pixels_and_skips_no_reading():
    cache = {"S1|A": {"date": "2026-07-01", "reading": 15.0, "n": 50}, "S2|A": {"date": "2026-07-09", "reading": 17.0, "n": 20},
             "S3|A": {"date": "2026-07-09", "reading": 17.4, "n": 90}, "S4|A": {"date": "2026-07-12", "reading": None, "n": 0},
             "S1|B": {"date": "2026-07-01", "reading": None}}
    got = b.lake_sat_newest(cache)
    assert list(got) == ["A"] and got["A"]["reading"] == 17.4 and got["A"]["scene"] == "S3"


class FakeNet:
    def __init__(self):
        self.calls = 0

    def summary(self):
        return {"requests": self.calls, "bytes": 0}


class FakeSat:
    FULL_CLOUD = 100.0

    def __init__(self):
        self.searches = 0
        self.read_pairs = []

    def outlines(self):
        return gpd.GeoDataFrame({"wb_id": ["A"]}, geometry=[box(330000, 515000, 334000, 519000)], crs=27700).set_index("wb_id")

    def spot_lakes(self, polys):
        return {"lake-spot": "A"}

    def lake_box(self, sub):
        return [-3.5, 54.0, -2.5, 54.5]

    def search(self, net, start, end, bbox):
        self.searches += 1
        net.calls += 1
        fp = mapping(box(-4, 53, -2, 55))
        return [{"id": "NEW", "date": "2026-07-12", "cc": 10.0, "epsg": 32630, "transform": [30, 0, 0, 0, -30, 0], "footprint": fp,
                 "platform": "landsat-9"},
                {"id": "OLD", "date": "2026-07-02", "cc": 10.0, "epsg": 32630, "transform": [30, 0, 0, 0, -30, 0], "footprint": fp,
                 "platform": "landsat-8"}]

    def run_reads(self, net, items, cands, polys, order):
        self.read_pairs += cands
        net.calls += len(cands)
        return [{"scene": s, "wb_id": wb, "date": items[s]["date"], "reading": 18.2, "n": 40, "n_in": 60,
                 "platform": items[s]["platform"]} for s, wb in cands], None


def test_read_once_a_day_keeps_every_pair_with_when_it_was_first_seen(tmp_path):
    folder = tmp_path / "lake_sat"
    folder.mkdir()
    (folder / "cache.json").write_text(json.dumps({"OLD|A": {"date": "2026-07-02", "reading": 16.0, "n": 30, "first_seen": "x"},
                                                   "GONE|A": {"date": "2026-04-01", "reading": 9.0}}))
    (folder / "ledger-2026-06-01.jsonl").write_text("")
    (folder / "ledger-2026-07-19.jsonl").write_text("")
    sat = FakeSat()
    d = b.lake_sat_read(TODAY, folder, sat=sat, net=FakeNet(), now_utc=None)
    assert d["read"] is True and sat.searches == 1
    assert sat.read_pairs == [("NEW", "A")]                     # OLD was read before: never twice
    cache = json.loads((folder / "cache.json").read_text())
    assert "GONE|A" not in cache                                # over 60 days: dropped
    assert cache["NEW|A"]["first_seen"] and cache["OLD|A"]["first_seen"] == "x"
    assert d["newest"]["A"]["date"] == "2026-07-12" and d["spots"] == {"lake-spot": "A"}
    assert not (folder / "ledger-2026-06-01.jsonl").exists() and (folder / "ledger-2026-07-19.jsonl").exists()
    again = b.lake_sat_read(TODAY, folder, sat=sat, net=FakeNet())
    assert again["read"] is False and sat.searches == 1         # a later build that day reads nothing
    tomorrow = b.lake_sat_read(date(2026, 7, 21), folder, sat=sat, net=FakeNet())
    assert tomorrow["read"] is True and sat.searches == 2 and sat.read_pairs == [("NEW", "A")]


def test_switch_off_reads_and_attaches_nothing(monkeypatch):
    monkeypatch.setattr(config, "LAKE_SAT", False)
    spots = [{"id": "lake-spot", "kind": "lake"}]

    def boom(*a):
        raise AssertionError("read with the switch off")
    assert b.attach_lake_sat(spots, read=boom) == {"on": False}
    assert "lake_sat" not in spots[0]


def test_switch_on_attaches_at_lake_places_only_and_never_fails_the_build(monkeypatch):
    import pandas as pd
    monkeypatch.setattr(config, "LAKE_SAT", True)
    now = pd.Timestamp("2026-07-20 09:00", tz="Europe/London")
    got = {"day": "2026-07-20", "read": True, "spots": {"lake-spot": "A", "old-spot": "B", "river-ish": "A"},
           "newest": {"A": {"date": "2026-07-12", "reading": 18.2, "platform": "landsat-9"}, "B": {"date": "2026-06-01", "reading": 15.0}}}
    spots = [{"id": "lake-spot", "kind": "lake"}, {"id": "old-spot", "kind": "lake"}, {"id": "river-ish", "kind": "river"},
             {"id": "no-outline", "kind": "lake"}]
    h = b.attach_lake_sat(spots, now=now, read=lambda t, f: got)
    assert spots[0]["lake_sat"] == {"date": "2026-07-12", "temp_c": 18, "platform": "landsat-9"}
    assert all("lake_sat" not in s for s in spots[1:])
    assert h["on"] is True and h["places"] == 1

    def fails(t, f):
        raise RuntimeError("429 from planetarycomputer")
    spots = [{"id": "lake-spot", "kind": "lake"}]
    h = b.attach_lake_sat(spots, now=now, read=fails)
    assert h["error"].startswith("429") and "lake_sat" not in spots[0]


def test_the_build_and_the_page_hold_the_same_age_limit():
    js = (Path(__file__).resolve().parents[1] / "src" / "dipcast" / "site" / "preview" / "model.js").read_text()
    assert f"const LAKE_SAT_MAX_AGE_DAYS = {b.LAKE_SAT_MAX_AGE_DAYS};" in js
    assert b.LAKE_SAT_MAX_AGE_DAYS == 14


@pytest.mark.parametrize("name", ["LAKE_SAT_MAX_REQUESTS", "LAKE_SAT_MAX_BYTES"])
def test_the_daily_caps_are_the_statement_s(name):
    assert {"LAKE_SAT_MAX_REQUESTS": 600, "LAKE_SAT_MAX_BYTES": 60 * 1024**2}[name] == getattr(b, name)
