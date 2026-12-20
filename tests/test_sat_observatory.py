"""SAT-OBSERVATORY (docs/SAT-OBSERVATORY-2026-12.md): the pure pieces, offline."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "scripts" / "sat_observatory", ROOT / "scripts" / "lake_algae_sat_eval", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

shapely = pytest.importorskip("shapely")
from shapely.geometry import box  # noqa: E402

import catalogue  # noqa: E402
import geometry  # noqa: E402
import reads  # noqa: E402
import satnet  # noqa: E402
import tempcheck  # noqa: E402


# --- geometry ---------------------------------------------------------------------------------------------------------

def test_pure_counts_square_lake():
    lake = box(0, 0, 1000, 1000)
    # 100 m pixels on a grid never exactly aligned with the edges (the shifts are off the 100 m lines): 9 x 9 fit.
    assert geometry.pure_counts(lake, 100) == 81
    # a 1 km pixel fits only when the grid lines up exactly; the mean over shifts is small
    assert geometry.pure_counts(lake, 1000) <= 1
    assert geometry.pure_counts(lake, 1000, margin_px=1) == 0


def test_pure_counts_narrow_lake_has_no_margin_pixels():
    lake = box(0, 0, 20000, 700)          # Coniston-like: long and 700 m wide
    assert geometry.pure_counts(lake, 300) > 0
    assert geometry.pure_counts(lake, 300, margin_px=1) == 0


def test_widest_inscribed():
    assert geometry.widest_inscribed_m(box(0, 0, 4000, 1000)) == pytest.approx(1000, rel=0.02)


# --- catalogue --------------------------------------------------------------------------------------------------------

def test_delay_hours_created_then_published():
    it = {"datetime": "2026-12-15T10:56:44.728338Z", "created": "2026-12-15T12:58:39.706000Z"}
    assert catalogue.delay_hours(it) == pytest.approx(2.03, abs=0.01)
    it = {"datetime": "2026-12-15T10:00:00Z", "published": "2026-12-15T11:30:00Z"}
    assert catalogue.delay_hours(it) == pytest.approx(1.5)
    assert catalogue.delay_hours({"datetime": "2026-12-15T10:00:00Z"}) is None


def test_parse_t_nanoseconds_and_offsets():
    t = catalogue.parse_t("2026-12-15T10:57:29.991140123+00:00")
    assert t.microsecond == 991140


def test_holds_and_days_seen():
    outline = box(0.2, 0.2, 0.4, 0.4)
    inside = {"datetime": "2026-01-02T11:00:00Z", "geometry": box(0, 0, 1, 1).__geo_interface__}
    partial = {"datetime": "2026-01-03T11:00:00Z", "geometry": box(0.3, 0, 1, 1).__geo_interface__}
    assert catalogue.holds(inside, outline) and not catalogue.holds(partial, outline)
    assert catalogue.days_seen([inside, partial], outline, "2026-01-01", "2026-01-31") == {"2026-01-02"}


def test_pct():
    r = catalogue.pct([1.0, 2.0, 3.0, None, float("nan")])
    assert r["n"] == 3 and r["median_h"] == 2.0


# --- quality rules ----------------------------------------------------------------------------------------------------

def test_s2_usable_rule():
    ins = np.ones((10, 10), bool)
    scl = np.full((10, 10), 6)
    assert reads.s2_usable(scl, ins)["usable"]
    scl[:2] = 9                      # 20% high cloud
    assert not reads.s2_usable(scl, ins)["usable"]
    small = np.zeros((10, 10), bool)
    small[:4, :5] = True             # 20 pixels inside: under 25
    assert not reads.s2_usable(np.full((10, 10), 6), small)["usable"]


def test_landsat_clear_water_and_aerosol():
    ins = np.ones((6, 6), bool)
    qa = np.full((6, 6), 1 << 7 | 1 << 6, np.uint16)   # water + clear
    aer = np.full((6, 6), (1 << 6) | (1 << 5), np.uint8)   # level 1 (low), interpolated
    r = reads.ls_judge(qa, aer, ins)
    assert r["qa_clear"] and r["colour_usable"] and r["aer_interp_share"] == 1.0 and r["aer_valid_share"] == 0.0
    aer_high = np.full((6, 6), 3 << 6, np.uint8)
    assert not reads.ls_judge(qa, aer_high, ins)["colour_usable"]
    cloudy = qa | (1 << 3)
    assert not reads.ls_judge(cloudy, aer, ins)["qa_clear"]


def test_landsat_adds_needs_a_gap_of_two_days():
    s2 = {"2026-03-02", "2026-06-10"}
    ls = {"2026-03-03", "2026-03-05", "2026-06-08"}
    assert reads.landsat_adds(s2, ls) == {"2026-03-05", "2026-06-08"}


def test_best_per_day_prefers_usable():
    rows = [{"wb_id": "a", "date": "d", "usable": False, "clear_share": 0.8},
            {"wb_id": "a", "date": "d", "usable": True, "clear_share": 0.95}]
    assert reads.best_per_day(rows, "usable")[("a", "d")]["usable"]


def test_longest_gap():
    assert reads.longest_gap({"2026-01-05"}, "2026-01-01", "2026-01-10") == 5


def test_window_and_inside():
    t = [20.0, 0.0, 1000.0, 0.0, -20.0, 2000.0]
    win = reads.window(t, (1100, 1500, 1300, 1900))
    assert win == (5, 25, 5, 15)
    m = reads.inside(box(1100, 1500, 1300, 1900), t, win)
    assert m.shape == (20, 10) and m.all()


# --- boundaries of what a state establishes (Ethan, 20 Dec 2026: the legend must not overstate the rule) ---------------

def test_s2_rule_boundaries():
    ins = np.ones((10, 10), bool)
    scl = np.full((10, 10), 6)
    scl.flat[:10] = 9                                   # exactly 9 in 10 clear: passes, so 1 in 10 cloud is allowed
    assert reads.s2_usable(scl, ins)["usable"]
    scl.flat[10] = 3                                    # 89 in 100: fails
    assert not reads.s2_usable(scl, ins)["usable"]
    assert reads.s2_usable(np.full((10, 10), 7), ins)["usable"]      # "unclassified" counts as clear
    assert not reads.s2_usable(np.zeros((10, 10), int), ins)["usable"]   # no data is never clear
    edge = np.zeros((10, 10), bool)
    edge.flat[:25] = True                               # exactly 25 cells inside: enough
    assert reads.s2_usable(np.full((10, 10), 6), edge)["usable"]
    edge.flat[24] = False                               # 24: too few
    assert not reads.s2_usable(np.full((10, 10), 6), edge)["usable"]
    outside_cloud = np.full((10, 10), 9)
    outside_cloud[edge] = 6                             # cloud only on cells outside the outline is ignored
    edge.flat[24] = True
    outside_cloud[edge] = 6
    assert reads.s2_usable(outside_cloud, edge)["usable"]


def test_landsat_rule_boundaries():
    ins = np.ones((10, 10), bool)
    water = np.full((10, 10), 1 << 7 | 1 << 6, np.uint16)
    land = np.full((10, 10), 1 << 6, np.uint16)          # clear but not water: not counted
    assert not reads.ls_judge(land, None, ins)["qa_clear"]
    qa = water.copy()
    qa.flat[:10] |= 1 << 3                               # 90 of 100 clear water: passes
    assert reads.ls_judge(qa, None, ins)["qa_clear"]
    qa.flat[10] |= 1 << 4                                # 89: fails
    assert not reads.ls_judge(qa, None, ins)["qa_clear"]
    aer = np.full((10, 10), 3 << 6, np.uint8)
    aer.flat[:50] = 1 << 6                               # exactly half not high: colour usable
    assert reads.ls_judge(water, aer, ins)["colour_usable"]
    aer.flat[49] = 3 << 6                                # 49 in 100: not
    assert not reads.ls_judge(water, aer, ins)["colour_usable"]
    assert not reads.ls_judge(water, None, ins)["colour_usable"]   # aerosol not read: never colour usable


def test_inside_counts_cell_centres_not_whole_cells():
    t = [20.0, 0.0, 0.0, 0.0, -20.0, 100.0]
    win = (0, 5, 0, 5)
    shore = box(15, 0, 100, 100)                         # column 0 centre x=10 outside; column 1 centre x=30 inside
    m = reads.inside(shore, t, win)
    assert not m[:, 0].any() and m[:, 1].all()
    on_edge = box(10, 0, 100, 100)                       # a centre exactly on the outline is not inside
    assert not reads.inside(on_edge, t, win)[:, 0].any()
    half = box(25, 0, 100, 100)                          # column 1 is a quarter land but its centre is inside: counted
    assert reads.inside(half, t, win)[:, 1].all()


def test_partial_footprint_days():
    outline = box(0.2, 0.2, 0.4, 0.4)
    whole = {"datetime": "2026-01-02T11:00:00Z", "geometry": box(0, 0, 1, 1).__geo_interface__}
    cross = {"datetime": "2026-01-03T11:00:00Z", "geometry": box(0.3, 0, 1, 1).__geo_interface__}
    touch = {"datetime": "2026-01-04T11:00:00Z", "geometry": box(0.4, 0, 1, 1).__geo_interface__}
    same_day = {"datetime": "2026-01-02T11:05:00Z", "geometry": box(0.3, 0, 1, 1).__geo_interface__}
    late = {"datetime": "2026-02-03T11:00:00Z", "geometry": box(0.3, 0, 1, 1).__geo_interface__}
    items = [whole, cross, touch, same_day, late]
    assert catalogue.days_partial(items, outline, "2026-01-01", "2026-01-31") == {"2026-01-03"}
    assert catalogue.days_seen(items, outline, "2026-01-01", "2026-01-31") == {"2026-01-02"}


def _days():
    f = ROOT / "data" / "research" / "sat_observatory_days.v1.json"
    if not f.exists():
        pytest.skip("day file not written yet")
    return json.loads(f.read_text())


def test_day_states_are_consistent():
    d = _days()
    src = {"sentinel-2": "s2", "landsat": "landsat"}
    for lake, seen in d["seen"].items():
        part = d["partial"][lake]
        for k in ("s2", "landsat", "s1"):
            assert not set(seen[k]) & set(part[k]), (lake, k)          # part-only never overlaps a whole cover
        for r in (r for r in d["days"] if r["lake"] == lake):
            assert r["date"] in seen[src[r["source"]]], r                # a read day always had a whole cover
            assert d["period"][0] <= r["date"] <= d["period"][1]
    for k in ("date", "clear_by_rule", "checked_rule_not_met", "covered_not_checked", "part_only",
              "no_catalogued_scene", "radar", "not_inferred"):
        assert d["states"][k]


def test_legend_says_no_more_than_the_rule():
    page = (ROOT / "prototypes" / "research-lab" / "lake-from-space" / "index.html").read_text()
    sky = page[page.index('id="s-sky"'):page.index('id="s-next"')]
    for claim in ("whole lake", "no pass over", "clear view of"):
        assert claim not in sky, claim
    for must in ("9 in 10", "Up to 1 in 10 can still be cloud", "not checked", "only part of the lake",
                 "no picture of the lake was in the catalogue", "none of its pictures were opened",
                 "not a reading of algae", "safe to swim", "the date it was taken"):
        assert must in sky, must
    js = (ROOT / "prototypes" / "research-lab" / "lake-from-space" / "exhibit.js").read_text()
    assert "in the fortnight" not in js       # the pass list spans every weekly run, not one fortnight


# --- network guard ----------------------------------------------------------------------------------------------------

def test_capped_refuses_hosts_and_credentials(tmp_path):
    n = satnet.Capped(tmp_path / "l.jsonl", opener=lambda *a, **k: pytest.fail("no request"))
    with pytest.raises(satnet.CapReached):
        n.request("https://example.com/x")
    with pytest.raises(satnet.CapReached):
        n.request("https://planetarycomputer.microsoft.com/x", headers={"Authorization": "x"})


def test_ledger_drops_sas_token():
    u = satnet._clean("https://landsateuwest.blob.core.windows.net/a.tif?st=1&se=2&sp=r&sv=3&sr=c&skoid=4&sig=SECRET")
    assert "SECRET" not in u and "sig" not in u


# --- track C ----------------------------------------------------------------------------------------------------------

def test_best_cell_picks_the_wettest_cell():
    t = [1000.0, 0.0, 0.0, 0.0, -1000.0, 3000.0]
    lake = box(1100, 1100, 1900, 1900)                 # 80% of cell row 1, col 1
    r, c, share = tempcheck.best_cell(lake, t)
    assert (r, c) == (1, 1) and share == pytest.approx(0.64)


def test_lst_and_qc():
    assert tempcheck.lst_c(0, 0) is None
    assert tempcheck.lst_c(14500, 0) == pytest.approx(16.85)
    assert tempcheck.lst_c(14500, 1) is not None and tempcheck.lst_c(14500, 1, good_only=True) is None
    assert tempcheck.lst_c(14500, 2) is None


def test_persistence_uses_previous_reading_within_30_days():
    d = pd.DataFrame({"date": ["2024-06-01", "2024-06-10", "2024-08-01"], "ea": [14.0, 16.0, 18.0]})
    p = tempcheck.persistence(d)
    assert np.isnan(p[0]) and p[1] == 14.0 and np.isnan(p[2])


def test_rmse_diff_ci_sign():
    a = np.array([2.0, 2.0, 2.0, 2.0])
    b = np.array([1.0, 1.0, 1.0, 1.0])
    r = tempcheck.rmse_diff_ci(a, b, np.array(["x", "x", "y", "y"]), draws=50)
    assert r["diff"] == 1.0 and r["lo"] == 1.0


def test_results_file_matches_record():
    f = ROOT / "data" / "research" / "sat_observatory.v1.json"
    if not f.exists():
        pytest.skip("results file not written yet")
    d = json.loads(f.read_text())
    assert d["schema"] == "sat-observatory/1"
    for lake in d["track_a"]["lakes"].values():
        assert lake["s2_days_usable"] <= lake["s2_days_read"]
        assert lake["landsat_days_colour_usable"] <= lake["landsat_days_qa_clear"] <= lake["landsat_days_read"]


OBS_JS = ROOT / "prototypes" / "research-lab" / "lake-from-space" / "observatory.js"


def test_olci_row_states_margin_rule():
    """Review 20 Dec: OLCI is not shown because fewer than 4 whole-water pixels survive the one-pixel margin,
    not because every pixel mixes shore and water."""
    js = OBS_JS.read_text()
    assert "every pixel mixes" not in js
    assert "one-pixel margin" in js and "S3 OLCI 300 m (colour) | pure+margin" in js
    geo = json.loads((ROOT / "data" / "research" / "sat_observatory.v1.json").read_text())["geometry"]["lakes"]
    pure = [x["S3 OLCI 300 m (colour) | pure"] for x in geo]
    margin = [x["S3 OLCI 300 m (colour) | pure+margin"] for x in geo]
    assert len(geo) == 4 and min(pure) >= 4 and max(margin) < 4    # some whole pixels; none pass the rule
    assert max(x["MODIS / S3 SLSTR 1 km (temperature) | pure"] for x in geo) < 1
    rec = (ROOT / "docs" / "SAT-OBSERVATORY-2026-12.md").read_text()
    assert "Every one of its readings would be mixed with shore light" not in rec


def test_table_separates_source_and_free_copy():
    """Copernicus publication delays sit in the source column; the free copy is measured only where it was."""
    js = OBS_JS.read_text()
    table = js[js.index("obs-table"):js.index("</tbody></table>")]
    assert "Typical wait" not in table and "(free copy)" not in table
    assert "Published at source" in table and "Free anonymous copy" in table
    for row in table.split("<tr>")[2:]:
        cells = row.split("</td><td>")
        free = cells[3]
        assert "src." not in free and "cdse" not in free, row[:60]   # no source delay in the free-copy cell
        if "Planetary Computer:" in free:
            assert "ingest delay not recorded" in js
    d = json.loads((ROOT / "data" / "research" / "sat_observatory.v1.json").read_text())["track_a"]
    for k in ("cdse_olci", "cdse_olci_ntc", "cdse_slstr_nrt", "cdse_slstr_ntc", "cdse_s1_grd"):
        assert d["delay_at_source_published_h"][k]["median_h"] > 0
    for k in ("s1", "olci", "slstr", "modis"):
        assert "age_h_at_search" in d["freshness_at_search"][k]


def test_england_geometry_file_backs_the_record():
    """Review 2: the England-wide counts the record cites come from a committed file, and the record quotes them right."""
    import json as _j
    g = _j.loads((ROOT / "data" / "research" / "sat_observatory_geometry_england.v1.json").read_text())
    by = {r["lake"]: r for r in g["lakes"]}
    olci, viirs, km = "S3 OLCI 300 m (colour) | pure+margin", "VIIRS I5 375 m (temperature) | pure+margin", "MODIS / S3 SLSTR 1 km (temperature) | pure"
    four = sorted(r["lake"] for r in g["lakes"] if r[olci] >= 4)
    assert four == ["Chew Valley lake", "Grafham Water", "Hanningfield Reservoir", "Kielder Water", "Rutland Water"]
    assert by["Rutland Water"][olci] == 7.1 and by["Grafham Water"][viirs] == 4.4
    assert by["Grafham Water"][km] == 1.0 and by["Windermere (N Basin)"][km] == 0.3
    assert [r["lake"] for r in g["lakes"] if r[viirs] >= 4] == ["Grafham Water"]
    rec = (ROOT / "docs" / "SAT-OBSERVATORY-2026-12.md").read_text()
    assert "Chew Valley lake 5.2" in rec and "Grafham 1.0 and Windermere north 0.3" in rec
