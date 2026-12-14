"""scripts/lake_satellite_temp.py on made-up inputs: no network, no private files."""

from __future__ import annotations

import importlib.util
import json
import sys
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("lake_satellite_temp", ROOT / "scripts" / "lake_satellite_temp.py")
lst = importlib.util.module_from_spec(spec)
sys.modules["lake_satellite_temp"] = lst
spec.loader.exec_module(lst)


def test_shown_rounds_half_up_like_the_page():
    assert lst.shown([1.5, 2.5, -0.5, 7.49]).tolist() == [2.0, 3.0, 0.0, 7.0]


def test_clear_water_needs_clear_and_water_and_no_bad_bit():
    clear, water = 1 << 6, 1 << 7
    qa = np.array([clear | water, clear, water, clear | water | (1 << 3), clear | water | (1 << 1), clear | water | (1 << 8)],
                  dtype=np.uint16)
    assert lst.clear_water(qa).tolist() == [True, False, False, False, False, True]


def test_pixel_window_counts_centres_inside_the_shrunk_outline():
    from shapely.geometry import box
    transform = [30.0, 0.0, 0.0, 0.0, -30.0, 3000.0]
    lake = box(600, 600, 1500, 1500)            # 900 m square
    r0, r1, c0, c1, inside = lst.pixel_window(lake, transform, 100.0)
    # shrunk to 700..1400: centres at 15 + 30k inside (700, 1400) -> k = 23..46 (705..1395): 24 per side
    assert inside.sum() == 24 * 24
    assert c0 == 23 and r0 == (3000 - 1400) // 30
    assert lst.pixel_window(box(0, 0, 150, 150), transform, 100.0) is None


def test_judge_needs_ten_pixels_and_half_the_lake():
    inside = np.ones(30, dtype=bool)
    ok = np.zeros(30, dtype=bool)
    ok[:14] = True
    assert lst.judge(ok, inside) == (False, 14, 30)
    ok[:15] = True
    assert lst.judge(ok, inside)[0]
    small = np.ones(12, dtype=bool)
    assert not lst.judge(np.r_[np.ones(9, bool), np.zeros(3, bool)], small)[0]


def test_reading_is_the_median_in_celsius_and_skips_fill():
    inside = np.ones((4, 5), dtype=bool)
    ok = np.ones((4, 5), dtype=bool)
    dn = np.full((4, 5), round((288.15 - 149.0) / 0.00341802), dtype=np.uint16)   # about 15 degrees C
    dn[0, 0] = 0
    val, n, n_in = lst.reading_c(dn, ok, inside)
    assert n == 19 and n_in == 20 and val == pytest.approx(15.0, abs=0.01)
    dn[:3] = 0
    assert lst.reading_c(dn, ok, inside)[0] is None


def _item(sid, day, cc=10.0, fp=(-3.5, 54.0, -2.5, 55.0)):
    x0, y0, x1, y1 = fp
    return {"id": sid, "date": day, "cc": cc, "epsg": 32630, "transform": [30, 0, 0, 0, -30, 0], "st": "s", "qa": "q",
            "platform": "landsat-8", "footprint": {"type": "Polygon", "coordinates": [[[x0, y0], [x1, y0], [x1, y1],
                                                                                      [x0, y1], [x0, y0]]]}}


def test_candidates_need_the_day_the_whole_outline_and_some_clear_sky():
    from shapely.geometry import box
    outl = {"A": box(-3.0, 54.3, -2.9, 54.4), "B": box(-2.6, 54.3, -2.4, 54.4)}   # B runs off the footprint
    days = pd.DataFrame({"wb_id": ["A", "B", "A"], "date": ["2020-06-01", "2020-06-01", "2020-06-09"]})
    items = [_item("s1", "2020-06-01"), _item("s2", "2020-06-09", cc=100.0), _item("s3", "2020-06-05")]
    assert lst.candidates(items, days, outl) == [("s1", "A")]


def test_best_per_day_takes_the_scene_with_most_pixels():
    r = pd.DataFrame({"wb_id": ["A", "A", "A"], "date": ["d", "d", "e"], "scene": ["x", "y", "z"],
                      "n": [20, 50, 30], "reading": [10.0, 11.0, None]})
    b = lst.best_per_day(r)
    assert b["scene"].tolist() == ["y"]


def test_boot_and_verdict():
    rng = np.random.default_rng(1)
    rows = []
    for k in range(20):
        for _ in range(8):
            g = rng.normal(0.3, 0.8)
            rows.append({"wb_id": f"L{k}", "gap": g, "shown_gap": g + rng.uniform(-0.5, 0.5)})
    df = pd.DataFrame(rows)
    ci = lst.boot(df, draws=300)
    assert ci == lst.boot(df, draws=300)
    assert ci["g90"][0] <= lst.g90(df["shown_gap"].to_numpy()) <= ci["g90"][1]
    assert lst.verdict(160, 20, ci)["verdict"] == "pass"
    assert lst.verdict(99, 20, ci)["verdict"] == "too few to judge"
    assert lst.verdict(160, 14, ci)["verdict"] == "too few to judge"
    assert lst.verdict(160, 20, {"g90": [2.0, 3.1], "mean_gap": [0, 0.5]})["c1"] is False
    assert lst.verdict(160, 20, {"g90": [2.0, 2.9], "mean_gap": [-1.2, 0.5]})["c2"] is False


def test_a_biased_lake_gets_no_line():
    per = {"A": {"n": 6, "mean_gap": -2.4}, "B": {"n": 4, "mean_gap": 3.0}, "C": {"n": 9, "mean_gap": 1.9}}
    assert lst.lakes_without_line(per) == ["A"]


def test_latest_line_is_dated_and_shows_nothing_when_old_or_missing():
    today = date(2026, 12, 14)
    rec = {"date": "2026-12-01", "reading": 6.6, "platform": "landsat-9"}
    assert lst.latest_line(rec, today) == {"date": "2026-12-01", "temp_c": 7, "platform": "landsat-9"}
    assert lst.latest_line({**rec, "date": "2026-11-29"}, today) is None
    assert lst.latest_line({**rec, "reading": None}, today) is None
    assert lst.latest_line(None, today) is None


class _Resp:
    def __init__(self, status, body):
        self.status_code, self.body = status, body

    def iter_bytes(self, n):
        for i in range(0, len(self.body), n):
            yield self.body[i:i + n]


class _Client:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []

    @contextmanager
    def stream(self, method, url, headers=None, json=None):
        self.calls.append((method, url, headers, json))
        yield _Resp(*self.answers.pop(0))


def test_net_hosts_credentials_ledger_and_caps(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    net = lst.Net(ledger, client=_Client([(206, b"abc"), (200, b"{}")]), sleep=lambda s: None, max_requests=2)
    with pytest.raises(lst.CapReached):
        net.request("GET", "https://example.com/x")
    with pytest.raises(lst.CapReached):
        net.request("GET", "https://landsateuwest.blob.core.windows.net/a.tif", headers={"Authorization": "x"})
    assert net.get_range("https://landsateuwest.blob.core.windows.net/a.tif?sv=secret&sig=zzz", 0, 2) == b"abc"
    assert net.get_json("https://planetarycomputer.microsoft.com/api/stac/v1/x") == {}
    with pytest.raises(lst.CapReached):
        net.get_json("https://planetarycomputer.microsoft.com/api/stac/v1/x")
    text = ledger.read_text()
    assert "secret" not in text and "sig=" not in text and len(text.splitlines()) == 2
    again = lst.Net(ledger, client=_Client([]), max_requests_total=2)
    with pytest.raises(lst.CapReached):
        again.get_json("https://planetarycomputer.microsoft.com/api/stac/v1/x")


def test_net_stops_on_server_errors(tmp_path):
    net = lst.Net(tmp_path / "l.jsonl", client=_Client([(503, b"")]), sleep=lambda s: None)
    with pytest.raises(lst.Stop):
        net.get_json("https://planetarycomputer.microsoft.com/api/stac/v1/x")


def _feature(i):
    return {"id": f"LC09_L2SP_204022_2026110{i}_02_T1", "geometry": {"type": "Polygon", "coordinates": []},
            "properties": {"datetime": f"2026-11-0{i}T11:00:00Z", "eo:cloud_cover": 5.0, "proj:epsg": 32630,
                           "proj:transform": [30, 0, 0, 0, -30, 0]},
            "assets": {"lwir11": {"href": "st"}, "qa_pixel": {"href": "qa"}}}


def test_search_follows_post_pages():
    pages = [{"features": [_feature(1)], "links": [{"rel": "next", "method": "POST", "href": lst.STAC,
                                                    "body": {"token": "next:abc"}, "merge": True}]},
             {"features": [_feature(2)], "links": []}]
    client = _Client([(200, json.dumps(p).encode()) for p in pages])
    net = lst.Net(None, client=client, sleep=lambda s: None)
    got = lst.search(net, "2026-11-01", "2026-11-30", [-3, 54, -2, 55])
    assert [g["date"] for g in got] == ["2026-11-01", "2026-11-02"]
    assert got[0]["platform"] == "landsat-9"
    assert client.calls[1][3]["token"] == "next:abc" and client.calls[1][3]["collections"] == ["landsat-c2-l2"]


def test_token_is_fetched_again_near_expiry():
    now = [datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)]

    class FakeNet:
        n = 0

        def get_json(self, url):
            FakeNet.n += 1
            return {"token": f"t{FakeNet.n}", "msft:expiry": (now[0] + timedelta(minutes=45)).isoformat()}

    tok = lst.Token(FakeNet(), now=lambda: now[0])
    assert tok.get() == "t1" and tok.get() == "t1"
    now[0] += timedelta(minutes=41)
    assert tok.get() == "t2"


def test_projection_from_either_field():
    assert lst.epsg_of({"proj:epsg": 32630}) == 32630
    assert lst.epsg_of({"proj:code": "EPSG:32631"}) == 32631
    assert lst.epsg_of({}) is None
