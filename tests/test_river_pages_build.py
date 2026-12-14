"""River pages in the site build (build_site.write_river_pages, river_pages.build_pages): on a river network of a few
links built in memory, in British National Grid metres, so no network file is read. A river with a beck that joins
it, a river it meets, an overflow on each, a listed place on the river, one in the Scotland trial and one whose river
is not drawn."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from pyproj import Transformer
from shapely.geometry import LineString

from dipcast import river_pages as rp
from dipcast.network.rivers import RiverNetwork

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_site as bs

NOW = pd.Timestamp("2026-12-14T08:11:52Z")
TO_LL = Transformer.from_crs(27700, 4326, always_xy=True)
X = 400_000
# (id, name, form, start node, end node, [(x, y), ...]), drawn in the direction of flow: the Test runs 40 km south
# and meets the Big; Test Beck, 20 km, joins it 10 km from the top.
LINKS = [
    ("T1", "River Test", "inlandRiver", "t0", "t1", [(X, 500_000), (X, 490_000)]),
    ("T2", "River Test", "inlandRiver", "t1", "t2", [(X, 490_000), (X, 480_000)]),
    ("T3", "River Test", "inlandRiver", "t2", "t3", [(X, 480_000), (X, 470_000)]),
    ("T4", "River Test", "inlandRiver", "t3", "b1", [(X, 470_000), (X, 460_000)]),
    ("K1", "Test Beck", "inlandRiver", "k0", "t1", [(X + 20_000, 490_000), (X, 490_000)]),
    ("B0", "River Big", "inlandRiver", "b0", "b1", [(X - 30_000, 460_000), (X, 460_000)]),
    ("B1", "River Big", "inlandRiver", "b1", "b2", [(X, 460_000), (X + 30_000, 460_000)]),
]


def ll(x, y):
    lon, lat = TO_LL.transform(x, y)
    return {"lon": lon, "lat": lat}


def network() -> RiverNetwork:
    links = gpd.GeoDataFrame(
        [{"id": i, "flow_direction": "in direction", "form": f, "fictitious": False, "watercourse_name": n,
          "watercourse_name_alternative": None, "start_node": s, "end_node": e, "geometry": LineString(xy)}
         for i, n, f, s, e, xy in LINKS], crs=27700)
    return RiverNetwork(*RiverNetwork.oriented(links), repairs={})


def overflow_table() -> pd.DataFrame:
    """The overflow table as the forecast loads it: each overflow's link, where along it, and its company."""
    rows = [dict(site_id="TST001", link_id="T3", frac=0.5, company="Test Water", **ll(X, 475_000)),
            dict(site_id="TST002", link_id="K1", frac=0.5, company="Test Water", **ll(X + 10_000, 490_000)),
            dict(site_id="SCO001", link_id="T2", frac=0.5, company="Scottish Water", **ll(X, 485_000))]
    return pd.DataFrame(rows)


def overflows_geojson() -> dict:
    """The build's data/overflows.geojson: TST001 discharging since 06:00, TST002 quiet."""
    props = [dict(site_id="TST001", site_name="TEST/LOWER CSO", company="Test Water", status=1, data_state="live", has_live=True,
                  latest_event_start="2026-12-14T06:00:00Z", latest_event_end=None),
             dict(site_id="TST002", site_name="BECK SIDE", company="Test Water", status=0, data_state="live", has_live=True,
                  latest_event_start="2026-12-10T06:00:00Z", latest_event_end="2026-12-10T08:00:00Z"),
             dict(site_id="SCO001", site_name="NORTH", company="Scottish Water", status=1, data_state="live", has_live=True,
                  latest_event_start="2026-12-14T06:00:00Z", latest_event_end=None)]
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": None, "properties": p} for p in props]}


def levels() -> dict:
    """river_page_levels.cjs's output: the listed places and their levels."""
    day = lambda lv: [{"date": "2026-12-14", "day": "Mon", "level": lv}]
    return {"test-mill": dict(name="River Test at Mill Lane", river="River Test", kind="river", trial=None, level="moderate",
                              days=day("moderate"), **ll(X + 300, 482_000)),
            "test-scot": dict(name="River Test, North", river="River Test", kind="river", trial="scotland", level="low",
                              days=day("low"), **ll(X, 495_000)),
            "gone-river": dict(name="River Gone", river="River Gone", kind="river", trial=None, level="low", days=day("low"),
                               **ll(X + 50_000, 480_000)),
            "a-lake": dict(name="A Lake", river=None, kind="lake", trial=None, level="low", days=day("low"), **ll(X, 470_000))}


def test_build_pages_writes_a_page_for_each_river_with_a_listed_place(tmp_path):
    net = network()
    table = rp.with_live(overflow_table()[lambda d: d["company"] != "Scottish Water"], rp.live_table(overflows_geojson()))
    said: list[str] = []
    rows = rp.build_pages(tmp_path, net, table, levels(), NOW, {"TST001"}, "<footer class=\"site-foot\"></footer>",
                          wrap=lambda html, slug: html.replace("</title>", f"</title><!--{slug}-->"), say=said.append)
    assert [r["slug"] for r in rows] == ["river-test"]
    [r] = rows
    assert r["places"] == ["test-mill"], "the Scotland trial's place is left out"
    assert r["overflows"] == 2 and r["states"] == {"discharging": 1, "quiet": 1}
    assert r["into"] == "River Big" and r["km"] == pytest.approx(40.0)
    assert any("River Gone" in s and "not within" in s for s in said), "a place whose river is not drawn is said, not written"
    page = (tmp_path / "river" / "river-test" / "index.html").read_text()
    assert "<!--river-test-->" in page, "every page goes through the build's wrapper"
    assert 'href="overflow/TST001/"' in page and 'href="overflow/TST002/"' not in page, "only overflows with a page are linked"
    assert "Test Beck" in page and "Mill Lane" in page
    assert rp.index(rows) == {"places": {"test-mill": ["river-test", "River Test"]}}


def test_the_build_writes_river_pages_from_its_own_files(tmp_path, monkeypatch):
    """write_river_pages: from data/spots-lite.json (by levels.js, in Node) and data/overflows.geojson, the forecast's
    network and overflow table less Scottish Water's rows; the page has the site's head; river/index.json is written."""
    site = tmp_path / "site"
    (site / "data").mkdir(parents=True)
    lite = {"generated_at": NOW.isoformat(), "spots": [
        {"id": "test-mill", "name": "River Test at Mill Lane", "kind": "river", "river": "River Test", **ll(X + 300, 482_000), "days": []},
        {"id": "test-scot", "name": "River Test, North", "kind": "river", "river": "River Test", "trial": "scotland",
         **ll(X, 495_000), "days": []}]}
    (site / "data" / "spots-lite.json").write_text(json.dumps(lite))
    (site / "data" / "overflows.geojson").write_text(json.dumps(overflows_geojson()))
    (site / "river" / "old-river").mkdir(parents=True)   # left from an earlier build
    monkeypatch.setattr(bs, "_net", network)
    monkeypatch.setattr(bs, "_overflows", overflow_table)
    monkeypatch.setattr(bs.config, "state_read", lambda name: tmp_path / "no-state" / name)
    warned: list[str] = []
    monkeypatch.setattr(bs, "announce", warned.append)
    rows = bs.write_river_pages(site, "abcdef0123456789", "https://example.test/", NOW, {"TST001"})
    assert [r["slug"] for r in rows] == ["river-test"] and rows[0]["places"] == ["test-mill"]
    assert rows[0]["states"] == {"discharging": 1, "quiet": 1}, "Scottish Water's overflow is not on the page"
    assert not (site / "river" / "old-river").exists(), "a river with no listed place left loses its page"
    assert json.loads((site / "river" / "index.json").read_text()) == {"places": {"test-mill": ["river-test", "River Test"]}}
    page = (site / "river" / "river-test" / "index.html").read_text()
    assert page.count('<link rel="canonical" href="https://example.test/river/river-test/">') == 1
    assert '<meta property="og:url" content="https://example.test/river/river-test/">' in page
    assert "abcdef0123456789" in page, "the page-view counter"
    assert page.count('<header class="top">') == 1 and bs.site_header("", "") in page, "the site's one header, in place of the page's own"
    assert bs.phone_nav("", "") in page, "and the phone's bar"
    assert any("no poll history" in w for w in warned), "without the history only each overflow's latest spill is drawn, and said"


def test_a_failure_leaves_no_river_page_and_does_not_stop_the_build(tmp_path, monkeypatch):
    site = tmp_path / "site"
    (site / "data").mkdir(parents=True)
    (site / "data" / "spots-lite.json").write_text(json.dumps({"generated_at": NOW.isoformat(), "spots": []}))
    (site / "data" / "overflows.geojson").write_text(json.dumps(overflows_geojson()))
    monkeypatch.setattr(bs, "_overflows", lambda: (_ for _ in ()).throw(OSError("no network file")))
    warned: list[str] = []
    monkeypatch.setattr(bs, "announce", warned.append)
    assert bs.write_river_pages(site, None, "https://example.test/", NOW) == []
    assert not (site / "river").exists()
    assert warned == ["river pages not written: no network file"]


def test_without_an_overflow_table_no_network_is_read(tmp_path, monkeypatch):
    """A page-only build's tests stub the table out (the network is not in the repository)."""
    site = tmp_path / "site"
    (site / "data").mkdir(parents=True)
    (site / "data" / "spots-lite.json").write_text(json.dumps({"generated_at": NOW.isoformat(), "spots": []}))
    (site / "data" / "overflows.geojson").write_text(json.dumps(overflows_geojson()))
    monkeypatch.setattr(bs, "_overflows", lambda: None)
    monkeypatch.setattr(bs, "_net", lambda: pytest.fail("the network was read"))
    warned: list[str] = []
    monkeypatch.setattr(bs, "announce", warned.append)
    assert bs.write_river_pages(site, None, "https://example.test/", NOW) == []
    assert warned == ["river pages not written: no overflow table"]


def test_without_the_data_files_no_network_is_read(tmp_path, monkeypatch):
    monkeypatch.setattr(bs, "_net", lambda: pytest.fail("the network was read"))
    monkeypatch.setattr(bs, "announce", lambda _: None)
    assert bs.write_river_pages(tmp_path, None, "https://example.test/", NOW) == []


def test_the_sitemap_and_every_spot_list_the_river_pages():
    xml = bs.sitemap("https://example.test/", ["test-mill"], "2026-12-14", river_ids=["river-test"])
    assert "<loc>https://example.test/river/river-test/</loc>" in xml
    body = bs.every_spot_body([{"id": "test-mill", "name": "River Test at Mill Lane", "area": "Testshire"}],
                              [{"slug": "river-test", "title": "River Test"}])
    assert '<h2 id="rivers">Rivers</h2>' in body and '<a href="river/river-test/">River Test</a>' in body
    assert "Rivers" not in bs.every_spot_body([{"id": "test-mill", "name": "River Test at Mill Lane", "area": "Testshire"}])
