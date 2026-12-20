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
                          wrap=lambda html, path: html.replace("</title>", f"</title><!--{path}-->"), say=said.append)
    assert [r["slug"] for r in rows] == ["river-test"]
    [r] = rows
    assert r["places"] == ["test-mill"], "the Scotland trial's place is left out"
    assert r["overflows"] == 2 and r["states"] == {"discharging": 1, "quiet": 1}
    assert r["into"] == "River Big" and r["km"] == pytest.approx(40.0)
    assert any("River Gone" in s and "not within" in s for s in said), "a place whose river is not drawn is said, not written"
    page = (tmp_path / "river" / "river-test" / "index.html").read_text()
    # Every page says how an overflow is placed, and that a few may be missing (RIVER-MOUTH-AUDIT-2026-12.md).
    assert rp.PLACED_NOTE in page and "missing from this page" in rp.PLACED_NOTE
    assert "<!--river/river-test/-->" in page, "every page goes through the build's wrapper"
    assert "<!--river/-->" in (tmp_path / "river" / "index.html").read_text(), "and so does the index of rivers"
    assert (tmp_path / "riverplay.js").read_bytes() == rp.PLAY_JS.read_bytes(), "the time control, beside page.css"
    assert 'id="rp-data"' in page and 'src="riverplay.js?v=' in page, "TST001 is discharging: the page has the time control"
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
    monkeypatch.setattr(rp, "FIRST_SLUGS", {"river-test-first": "test-mill"})   # a first page's address, since renamed
    warned: list[str] = []
    monkeypatch.setattr(bs, "announce", warned.append)
    rows = bs.write_river_pages(site, "abcdef0123456789", "https://example.test/", NOW, {"TST001"})
    first = (site / "river" / "river-test-first" / "index.html").read_text()
    assert '<link rel="canonical" href="https://example.test/river/river-test/">' in first and 'content="noindex"' in first
    index = (site / "river" / "index.html").read_text()
    assert index.count('<link rel="canonical" href="https://example.test/river/">') == 1 and "abcdef0123456789" in index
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
    assert "<loc>https://example.test/river/</loc>" in xml, "the index of rivers"
    body = bs.every_spot_body([{"id": "test-mill", "name": "River Test at Mill Lane", "area": "Testshire"}],
                              [{"slug": "river-test", "title": "River Test", "places": ["test-mill"]},
                               {"slug": "river-big", "title": "River Big", "places": []}])
    assert '<h2 id="rivers">Rivers</h2>' in body and '<a href="river/river-test/">River Test</a>' in body
    assert '<a href="river/">Every river: 2 rivers, by region</a>' in body
    assert 'href="river/river-big/"' not in body, "a river with no listed place is on the index of rivers, not here"
    assert "Rivers" not in bs.every_spot_body([{"id": "test-mill", "name": "River Test at Mill Lane", "area": "Testshire"}])


def big_overflows(n: int) -> pd.DataFrame:
    """n overflows on the River Big's lower link, B1, which has no listed place."""
    return pd.DataFrame([dict(site_id=f"BIG{i:03d}", link_id="B1", frac=(i + 1) / (n + 1), company="Test Water",
                              **ll(X + 30_000 * (i + 1) / (n + 1), 460_000)) for i in range(n)])


@pytest.mark.parametrize("n,pages", [(4, ["river-test"]), (5, ["river-big", "river-test"])])
def test_a_river_with_no_listed_place_has_a_page_from_five_overflows_on_it(tmp_path, n, pages):
    net = network()
    ov = pd.concat([overflow_table()[lambda d: d["company"] != "Scottish Water"], big_overflows(n)], ignore_index=True)
    table = rp.with_live(ov, rp.live_table(overflows_geojson()) if n == 0 else
                         pd.concat([rp.live_table(overflows_geojson()), rp.live_table({"features": [
                             {"properties": dict(site_id=f"BIG{i:03d}", site_name=f"BIG {i}", company="Test Water", status=0,
                                                 data_state="live", has_live=True)} for i in range(n)]})]))
    rows = rp.build_pages(tmp_path, net, table, levels(), NOW, set(), "", wrap=lambda html, path: html)
    assert sorted(r["slug"] for r in rows) == pages
    big = [r for r in rows if r["slug"] == "river-big"]
    if big:
        assert big[0]["places"] == [] and big[0]["on_links"] == 5
        assert big[0]["overflows"] == 5 + 2, "the Test's two overflows reach the Big too"
        index = (tmp_path / "river" / "index.html").read_text()
        assert '<a href="river/river-big/">River Big</a>' in index and '<a href="river/river-test/">River Test</a>' in index


def test_the_forecast_along_the_river_is_drawn_from_the_builds_anypoint_files(tmp_path, monkeypatch):
    """build_pages asks run_along (anypoint.js in Node) for each point on the stem and draws the five days."""
    site = tmp_path / "site"
    (site / "data" / "anypoint").mkdir(parents=True)
    (site / "data" / "anypoint" / "overflow_days.json").write_text("{}")
    asked = {}

    def fake(where, points, today, now):
        asked.update(where=where, today=today, n={k: len(v) for k, v in points.items()})
        dates = ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]
        got = lambda p: ({"days": [{"date": d, "level": "no overflows"} for d in dates], "why": "no overflows"} if p[0] < 10
                         else {"days": [{"date": d, "level": "very high" if p[0] < 20 else "low"} for d in dates]})
        return {k: [got(p) for p in v] for k, v in points.items()}
    monkeypatch.setattr(rp, "run_along", fake)
    table = rp.with_live(overflow_table()[lambda d: d["company"] != "Scottish Water"], rp.live_table(overflows_geojson()))
    rows = rp.build_pages(tmp_path / "out", network(), table, levels(), NOW, set(), "", wrap=lambda html, path: html, anypoint=site)
    assert asked["where"] == site and asked["today"] == "2026-12-14"
    assert asked["n"] == {"river-test": 20}, "a 40 km river: a point every 2 km"
    [r] = rows
    assert r["along"] == {"no overflows": 10.0, "very high": 10.0, "low": 20.0}
    page = (tmp_path / "out" / "river" / "river-test" / "index.html").read_text()
    assert "<b>Monday 14 December:</b> 20 km low risk, 10 km with no monitored overflow found upstream and 10 km very high risk." in page
    assert page.count('class="fa fa-') == 2, "a wide drawing and a phone's"
    assert "Top to 10 km" in page and "No overflow upstream" in page and "Very high risk" in page
    assert '"@type":"RiverBodyOfWater"' in page and "very high" not in page.split("application/ld+json")[1].split("</script>")[0]


def test_without_anypoint_files_the_pages_have_no_forecast_along_the_river(tmp_path):
    said: list[str] = []
    table = rp.with_live(overflow_table()[lambda d: d["company"] != "Scottish Water"], rp.live_table(overflows_geojson()))
    rows = rp.build_pages(tmp_path, network(), table, levels(), NOW, set(), "", wrap=lambda html, path: html,
                          anypoint=tmp_path / "nothing", say=said.append)
    assert rows[0]["along"] is None
    assert 'id="along"' not in (tmp_path / "river" / "river-test" / "index.html").read_text()
    assert any("no forecast along the rivers" in s for s in said)


def test_a_first_page_whose_river_is_renamed_sends_the_reader_on(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "FIRST_SLUGS", {"river-test": "test-mill", "gone": "nowhere"})
    rows = [{"slug": "river-test", "places": ["test-mill"]}, {"slug": "river-test-2", "places": []}]
    assert rp.moved(rows) == {}, "a page still written, or a place no longer on any river, moves nowhere"
    monkeypatch.setattr(rp, "FIRST_SLUGS", {"river-test-old": "test-mill"})
    assert rp.moved(rows) == {"river-test-old": "river-test"}


def test_a_later_page_whose_address_changed_sends_the_reader_on_by_its_stems_first_link(monkeypatch):
    monkeypatch.setattr(rp, "FIRST_SLUGS", {})
    monkeypatch.setattr(rp, "LATER_SLUGS", {"river-don": "T1", "some-navigation": "Y1", "gone": "Z9"})
    rows = [{"slug": "river-don-jarrow", "places": [], "top": "T1"}, {"slug": "river-don-doncaster", "places": [], "top": "Y1"}]
    assert rp.moved(rows) == {"river-don": "river-don-jarrow", "some-navigation": "river-don-doncaster"}
    rows.append({"slug": "river-don", "places": [], "top": "T9"})
    assert rp.moved(rows) == {"some-navigation": "river-don-doncaster"}, "an address still written moves nowhere"


def test_a_link_of_another_name_inside_a_river_does_not_join_a_piece_of_that_name_to_it():
    """The Yorkshire Don (20 December 2026): two of its links are named Sheffield and South Yorkshire Navigation, and a
    Navigation piece upstream whose water reaches them was joined to the Don, which took the Navigation's name."""
    net = net_of([("N0", "Long Navigation", "inlandRiver", "n0", "a0", [(X, 520_000), (X, 510_000)]),
                  ("A1", "River Long", "inlandRiver", "a0", "a1", [(X, 510_000), (X, 500_000)]),
                  ("N1", "Long Navigation", "inlandRiver", "a1", "a2", [(X, 500_000), (X, 499_000)]),
                  ("A2", "River Long", "inlandRiver", "a2", "a3", [(X, 499_000), (X, 480_000)])])
    eidx, names = rp.edge_index(net), rp._names(net)
    parts = [("Long Navigation", {"N0"}), ("River Long", {"A1", "N1", "A2"})]
    out = sorted(rp.join_pieces(net, eidx, names, parts))
    assert out == [("Long Navigation", {"N0"}), ("River Long", {"A1", "N1", "A2"})]


def net_of(links) -> RiverNetwork:
    frame = gpd.GeoDataFrame(
        [{"id": i, "flow_direction": "in direction", "form": f, "fictitious": False, "watercourse_name": n,
          "watercourse_name_alternative": None, "start_node": s, "end_node": e, "geometry": LineString(xy)}
         for i, n, f, s, e, xy in links], crs=27700)
    return RiverNetwork(*RiverNetwork.oriented(frame), repairs={})


@pytest.mark.parametrize("between,joined", [("Weir Reach", True), ("Long Canal", False)])
def test_pieces_of_one_river_are_joined_across_a_reach_named_otherwise_but_never_by_a_canal(between, joined):
    """The Thames below Woolwich Reach: a river named otherwise for 10 km (more than grow_river's 6 km) then the name
    again. Through a canal it stays two rivers (the Kennet and Avon would join the two Avons)."""
    net = net_of([("A1", "River Long", "inlandRiver", "a0", "a1", [(X, 500_000), (X, 480_000)]),
                  ("W1", between, "canal" if "Canal" in between else "inlandRiver", "a1", "a2", [(X, 480_000), (X, 470_000)]),
                  ("A2", "River Long", "tidalRiver", "a2", "a3", [(X, 470_000), (X, 465_000)])])
    eidx, names = rp.edge_index(net), rp._names(net)
    parts = [("River Long", rp.grow_river(net, eidx, names, rp.river_component(net, eidx, names, lid))) for lid in ("A1", "A2")]
    assert all(len(c) == 1 for _, c in parts), "beyond grow_river's reach"
    out = rp.join_pieces(net, eidx, names, parts)
    assert len(out) == (1 if joined else 2)
    if joined:
        stem = rp.main_stem(net, eidx, names, out[0][1], "River Long")
        assert stem.links == ["A1", "W1", "A2"] and stem.length_km == pytest.approx(35.0) and stem.tidal_from_km == pytest.approx(30.0)


def test_the_main_stem_follows_the_river_not_the_most_network():
    """At a fork the stem takes the arm with most of the river itself above it: here a big other river (the Wye into the
    Severn's estuary) carries more network than the river's own arm, and is not followed."""
    net = net_of([("S1", "River Long", "inlandRiver", "s0", "s1", [(X, 500_000), (X, 470_000)]),
                  ("E1", "River Long", "tidalRiver", "s1", "s2", [(X, 470_000), (X, 460_000)]),
                  ("Y0", "River Wide", "inlandRiver", "y0", "y1", [(X + 90_000, 470_000), (X + 1000, 470_000)]),
                  ("Y1", "River Long", "inlandRiver", "y1", "s1", [(X + 1000, 470_000), (X, 470_000)])])
    eidx, names = rp.edge_index(net), rp._names(net)
    comp = rp.river_component(net, eidx, names, "E1")
    assert comp == {"S1", "E1", "Y1"}
    stem = rp.main_stem(net, eidx, names, comp, "River Long")
    assert stem.links == ["S1", "E1"], "30 km of its own above, not 1 km of its own and 89 km of another river"


def test_two_rivers_of_one_name_are_told_apart_by_the_city_or_town_on_them():
    cities = [["Bristol", 51.45, -2.6], ["Bath", 51.38, -2.36], ["Salisbury", 51.07, -1.8]]
    towns = [["Chippenham", 51.46, -2.12], ["Cas-Gwent", 51.64, -2.68], ["Chepstow", 51.64, -2.68], ["Ringwood", 50.85, -1.79]]
    bristol_avon = [(-2.1, 51.46), (-2.36, 51.38), (-2.6, 51.45), (-2.69, 51.49)]
    assert rp.place_name((cities, towns), bristol_avon) == "Bristol", "of two cities on it, the one nearest its end"
    assert rp.place_name((cities, towns), [(-1.8, 51.2), (-1.79, 50.85), (-1.78, 50.75)]) == "Ringwood", (
        "no city within 3 km: the town on it nearest its middle")
    assert rp.place_name((cities, towns), [(-2.7, 51.7), (-2.68, 51.64), (-2.67, 51.6)]) == "Chepstow", "the English of a Welsh pair"
    assert rp.place_name((cities, towns), [(-3.3, 54.4), (-3.3, 54.38)]) == "near Chepstow", "none on it: near the nearest"
    a, b = rp.Stem("River Avon", [], {}, 1.0, set(), None, near="Bristol"), rp.Stem("River Avon", [], {}, 1.0, set(), None, near="Salisbury")
    c = rp.Stem("River Lark", [], {}, 1.0, set(), None)
    rp.qualify([a, b, c])
    assert [s.title for s in (a, b, c)] == ["River Avon (Bristol)", "River Avon (Salisbury)", "River Lark"]


def test_page_titles_carry_what_a_swimmer_searches_for():
    assert rp.page_title("River Wharfe") == "River Wharfe: sewage spill risk for swimming"
    long = rp.page_title("River Great Ouse (King's Lynn and the Long Name)")
    assert long == "River Great Ouse (King's Lynn and the Long Name): sewage spills"


def _net(links) -> RiverNetwork:
    gdf = gpd.GeoDataFrame(
        [{"id": i, "flow_direction": "in direction", "form": f, "fictitious": False, "watercourse_name": n,
          "watercourse_name_alternative": None, "start_node": s, "end_node": e, "geometry": LineString(xy)}
         for i, n, f, s, e, xy in links], crs=27700)
    return RiverNetwork(*RiverNetwork.oriented(gdf), repairs={})


@pytest.mark.parametrize("extra,shore,kind", [
    ([], (), "unknown"),                                                                   # an inland dead end (the Medlock)
    ([], ((X + 1_800, 480_000),), "sea"),          # a beach's sampling point 1.8 km away, no tidal link (the Sid)
    ([], ((X + 2_200, 480_000),), "unknown"),      # 2.2 km: too far
    ([("S1", "River Inland", "tidalRiver", "i2", "i3", [(X, 480_000), (X, 478_000)])], (), "sea"),   # its last link is tidal
    ([("E1", "Estuary", "tidalRiver", "q0", "q1", [(X + 1_500, 482_000), (X + 1_500, 478_000)])], (), "sea"),   # tidal 1.5 km away
    ([("E1", "Estuary", "tidalRiver", "q0", "q1", [(X + 2_500, 482_000), (X + 2_500, 478_000)])], (), "unknown"),   # 2.5 km
])
def test_a_river_ends_at_the_sea_only_by_the_networks_coast_rule(extra, shore, kind, monkeypatch):
    """A river whose last node has no link out reaches the sea only where a tidal link flows in or is within 2 km
    (network/fixes.sea_ends), or a coastal bathing water's sampling point is within 2 km; otherwise the map data simply
    stops, and the page says so."""
    monkeypatch.setattr(rp, "shore_points", lambda: shore)
    base = [("I1", "River Inland", "inlandRiver", "i0", "i1", [(X, 500_000), (X, 490_000)]),
            ("I2", "River Inland", "inlandRiver", "i1", "i2", [(X, 490_000), (X, 480_000)])]
    net = _net(base + extra)
    end = "i3" if any(x[0] == "S1" for x in extra) else "i2"
    assert (end in rp.at_sea(net, {end})) == (kind == "sea")
    assert (end in rp.at_sea(net, {end}, shore)) == (kind == "sea")
    eidx = rp.edge_index(net)
    names = {lid: n for lid, n, *_ in base + extra}
    comp = {lid for lid, n, *_ in base + extra if n == "River Inland"}
    st = rp.main_stem(net, eidx, names, comp, "River Inland")
    assert st.end_kind == kind
    said = rp.end_said(st)
    assert (said == "Reaches the sea") == (kind == "sea")
    if kind == "unknown":
        assert said == "Where it flows next is not in the map data"
        page = rp.page(st, [], [], [], [], NOW, set())
        assert "Reaches the sea" not in page and " to the sea" not in page


def test_the_shore_points_are_the_coastal_bathing_waters_only():
    rp.shore_points.cache_clear()
    pts = rp.shore_points()
    inland = json.loads(rp.INLAND_BATHING.read_text())
    every = json.loads(rp.BATHING_POINTS.read_text())["england"]
    assert len(pts) == len(every) - len({w["id"] for w in inland} & set(every)) and len(pts) > 300
    # All in England's grid: eastings 80 to 660 km, northings 0 to 660 km.
    assert all(80_000 < x < 660_000 and 0 < y < 660_000 for x, y in pts)


# The six "probable false negatives" of the river-mouth audit (rp.POSSIBLY_CONNECTED): Ethan, 20 December 2026, "only
# in a distinctly labelled 'possibly connected; placement unverified' section with source and uncertainty, separate
# from confirmed counts and forecasts, and never assert a verified join".
AUDIT = Path(__file__).resolve().parents[1] / "docs" / "river-mouth-audit-2026-12"


def _with_big(table: pd.DataFrame) -> pd.DataFrame:
    """The test table plus BIG001, an overflow on the River Big, which has no page of its own."""
    big = pd.DataFrame([dict(site_id="BIG001", link_id="B1", frac=0.5, company="Test Water", **ll(X + 15_000, 460_000))])
    return pd.concat([table, big], ignore_index=True)


def _big_live(geo: dict) -> dict:
    p = dict(site_id="BIG001", site_name="BIG LANE/CSO", company="Test Water", status=0, data_state="live", has_live=True,
             latest_event_start="2026-12-13T01:00:00Z", latest_event_end="2026-12-13T03:30:00Z")
    return {**geo, "features": geo["features"] + [{"type": "Feature", "geometry": None, "properties": p}]}


def _build(tmp_path, possible, monkeypatch):
    monkeypatch.setattr(rp, "POSSIBLY_CONNECTED", possible)
    table = rp.with_live(_with_big(overflow_table())[lambda d: d["company"] != "Scottish Water"],
                         rp.live_table(_big_live(overflows_geojson())))
    rows = rp.build_pages(tmp_path, network(), table, levels(), NOW, {"TST001", "BIG001"}, "<footer></footer>",
                          wrap=lambda html, path: html)
    return rows, (tmp_path / "river" / "river-test" / "index.html").read_text()


def test_a_possibly_connected_overflow_is_shown_apart_and_changes_nothing_else_on_the_page(tmp_path, monkeypatch):
    listed = {"river-test": (rp.Possible("BIG001", "RIVER TEST", "RIVER TEST in each year, 2021 to 2025",
                                         "300 m from the River Big, so the map puts it there"),
                             rp.Possible("GONE01", "River Test", "River Test in 2025", "40 m from the River Big"))}
    rows0, page0 = _build(tmp_path / "a", {}, monkeypatch)
    rows1, page1 = _build(tmp_path / "b", listed, monkeypatch)
    assert rows1 == rows0, "no summary row, count, state, spill or water changes"
    assert rows1[0]["overflows"] == 2 and rows1[0]["states"] == {"discharging": 1, "quiet": 1}
    import re
    sec = re.search(r'<section class="rv" id="possible">.*?</section>', page1, re.S)
    assert sec and 'id="possible"' not in page0
    assert page1.replace(sec.group(0), "") == page0, "everything outside the section is the same, byte for byte"
    import html
    s = html.unescape(sec.group(0))
    assert "<h2>Possibly connected; placement unverified</h2>" in s
    assert "not counted on this page" in s and "may not reach the River Test" in s
    assert "read on 20 December 2026" in s and "annual returns" in s and "RIVER TEST in each year, 2021 to 2025" in s
    assert "300 m from the River Big" in s
    assert 'href="overflow/BIG001/"' in s
    assert "live feed from Test Water gave this overflow as not discharging" in s and "last reported spill ended 03:30 on Sunday" in s
    assert "GONE01" in s and "Not in this update's list of overflows with a live feed." in s
    assert "on the river" not in s.lower() and "dot" not in s, "never placed on the river, never a coloured mark"
    assert "BIG001" not in page0 and "BIG001" not in page1.replace(sec.group(0), ""), "not in the river line, the drawing, the list or the play data"


@pytest.mark.parametrize("row, said", [
    (dict(company="Test Water", has_live=True, data_state="live", status=0, latest_event_end=None),
     "At this page's update, the live feed from Test Water gave this overflow as not discharging."),
    (dict(company="Test Water", has_live=True, data_state="live", status=1, latest_event_end="2026-12-12T00:00:00Z"),
     "At this page's update, the live feed from Test Water gave this overflow as discharging. Where its water goes is not confirmed."),
    (dict(company="Test Water", has_live=True, data_state="stale", status=0, latest_event_end=None),
     "No current reading from the live feed from Test Water at this page's update."),
    (dict(company="Test Water", has_live=True, data_state="offline", status=-2, latest_event_end=None),
     "No current reading from the live feed from Test Water at this page's update."),
    (dict(company="Test Water", has_live=False, data_state="live", status=0, latest_event_end=None),
     "No current reading from the live feed from Test Water at this page's update."),
    (dict(company="Test Water", has_live=True, data_state="live", status=None, latest_event_end=None),
     "No current reading from the live feed from Test Water at this page's update."),
    (dict(company="Test Water", has_live=True, data_state="live", status=0, latest_event_end="2099-01-01T00:00:00Z"),
     "At this page's update, the live feed from Test Water gave this overflow as not discharging."),
    (None, "Not in this update's list of overflows with a live feed."),
])
def test_a_possibly_connected_overflows_status_fails_closed(row, said):
    """'Not discharging' only on a live reading (the feed updated within 6 hours of the poll); a discharge is the
    company's status for that overflow, never said to reach the river; no spill end after the update."""
    assert rp.possible_status(row, NOW) == said


def test_the_possibly_connected_list_is_the_audits_six_and_no_other():
    import csv
    recheck = list(csv.DictReader((AUDIT / "uncertain_exclusions_recheck.csv").open()))
    six = {(r["page"], r["site_id"]) for r in recheck if r["assessment"] == "probable false negative"}
    listed = {(slug, p.site_id) for slug, ps in rp.POSSIBLY_CONNECTED.items() for p in ps}
    assert listed == six and len(six) == 6
    uncertain = {(r["page"], r["site_id"]) for r in csv.DictReader((AUDIT / "conflict_resolution.csv").open())
                 if r["resolution"] == "uncertain"}
    assert len(uncertain) == 46 and six <= uncertain, "the other 40 uncertain placements are not listed"
    ev = {r["site_id"]: r for r in csv.DictReader((AUDIT / "conflict_evidence.csv").open())}
    for slug, ps in rp.POSSIBLY_CONNECTED.items():
        for p in ps:
            r = ev[p.site_id]
            assert r["slug"] == slug and r["kind"] == "excluded"
            assert p.feed.upper() in r["feed_receiving"].upper(), "the feed's water, as the feed gives it"
            assert f"{int(r['snap_m']):,} m" in p.map, "the distance to the stream the map puts it on"
            assert (r["snapped_link_name"] or "an unnamed stream") in p.map


def test_listing_an_overflow_as_possibly_connected_changes_no_join(monkeypatch):
    """The list is read only by the section: a river's joins are the same with every audit overflow listed for it."""
    net = network()
    eidx, names = rp.edge_index(net), rp._names(net)
    table = rp.with_bng(rp.with_live(_with_big(overflow_table()), rp.live_table(_big_live(overflows_geojson()))))
    stem = rp.main_stem(net, eidx, names, rp.river_component(net, eidx, names, "T1"), "River Test")
    before = [(j.site_id, j.km, j.via) for j in rp.overflow_joins(net, eidx, names, stem, table)]
    monkeypatch.setattr(rp, "POSSIBLY_CONNECTED", {stem.slug: (rp.Possible("BIG001", "", "", ""),),
                                                   **rp.POSSIBLY_CONNECTED})
    assert [(j.site_id, j.km, j.via) for j in rp.overflow_joins(net, eidx, names, stem, table)] == before
    assert "BIG001" not in {s for s, _, _ in before}


def test_the_live_table_reads_a_time_with_a_fraction_of_a_second():
    """Mixed formats in one feed: each time is read as ISO 8601, not by a format guessed from the first."""
    geo = {"features": [{"properties": dict(site_id=i, latest_event_end=t, latest_event_start=t)} for i, t in
                        [("A", "2026-12-19T05:46:28+00:00"), ("B", "2026-12-19T00:38:00.400000+00:00"), ("C", "soon"), ("D", None)]]}
    got = rp.live_table(geo)["latest_event_end"]
    assert got["A"] == pd.Timestamp("2026-12-19T05:46:28Z") and got["B"] == pd.Timestamp("2026-12-19T00:38:00.4Z")
    assert pd.isna(got["C"]) and pd.isna(got["D"])
