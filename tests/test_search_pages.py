"""Pages for search (docs/SEARCH-2026-12.md): the lake pilot, the bathing-waters index, the river descriptions'
length, and scripts/check_seo.py."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_site as bs  # noqa: E402
import check_seo  # noqa: E402

from dipcast import lake_pages, river_pages, water_pages  # noqa: E402

SITE = "https://swimsignal.co.uk/"


def place(pid, name, counted=1, far=0, wb="Windermere (N Basin)", wb_id="GB1"):
    return {"id": pid, "name": name, "kind": "lake", "water_body": {"id": wb_id, "name": wb},
            "upstream_summary": {"overflows": counted, "too_far": far}}


def spots():
    return [place("a", "Windermere, Waterhead"),
            place("b", "Windermere, Fellfoot", wb="Windermere (S Basin)", wb_id="GB2"),
            place("c", "Grasmere", wb="Grasmere", wb_id="GB3")]


ROW = {"site_id": "UUP1", "site_name": "AMBLESIDE WwTW", "company": "United Utilities", "distance_km": 1.0,
       "lake_distance_km": 0.5}


def upstream(site, ids=("a", "b")):
    (site / "data" / "upstream").mkdir(parents=True)
    for i in ids:
        (site / "data" / "upstream" / f"{i}.json").write_text(json.dumps({"overflows": [ROW]}))


def returns(path, spills=55.0):
    pd.DataFrame([{"site_id": "UUP1", "year": 2025, "company": "United Utilities", "site_name": "AMBLESIDE WwTW",
                   "asset_type": "x", "spills": spills, "spill_hours": 983.0, "edm_operational_pct": 99.0,
                   "receiving_water": "x", "wfd_waterbody_name": "x", "bathing_water": None}]).to_parquet(path)
    return path


def build(tmp_path, monkeypatch, spills=55.0, ids=("a", "b")):
    monkeypatch.setenv("DIPCAST_LAKE_PAGES", "1")
    upstream(tmp_path / "site", ids)
    return bs.write_lake_pages(tmp_path / "site", spots(), root=SITE, returns=returns(tmp_path / "r.parquet", spills),
                               temps=tmp_path / "none.json", now=pd.Timestamp("2026-12-21 12:00", tz="UTC"))


def test_the_switch_is_off_unless_set(tmp_path, monkeypatch):
    monkeypatch.delenv("DIPCAST_LAKE_PAGES", raising=False)
    assert bs.write_lake_pages(tmp_path, spots(), root=SITE) == []
    assert not (tmp_path / "lake").exists()


def test_two_basins_are_one_lake_and_a_lake_with_one_place_has_no_page():
    assert [(x["slug"], len(x["places"])) for x in lake_pages.plan(spots())] == [("windermere", 2)]


def test_a_lake_page_lists_places_and_each_overflow_once(tmp_path, monkeypatch):
    assert build(tmp_path, monkeypatch) == ["windermere"]
    page = (tmp_path / "site" / "lake" / "windermere" / "index.html").read_text()
    assert page.count("55 spills in 2025, 983 hours") == 1
    assert 'href="spot/a/"' in page and 'href="spot/b/"' in page
    got = check_seo.read(f"{SITE}lake/windermere/", page)
    assert got["canonical"] == f"{SITE}lake/windermere/" and got["h1"] == 1 and not got["noindex"]
    assert len(got["description"]) <= 155 and "Not a water test" in got["description"]
    assert not check_seo.CLAIM.search(page)
    assert (tmp_path / "site" / "lake" / "index.html").is_file()


def test_a_return_with_no_count_is_not_read_as_no_spills(tmp_path, monkeypatch):
    build(tmp_path, monkeypatch, spills=float("nan"))
    page = (tmp_path / "site" / "lake" / "windermere" / "index.html").read_text()
    assert "No count in the 2025 return" in page and "0 spills" not in page


def test_a_missing_upstream_file_writes_no_page_rather_than_none_found(tmp_path, monkeypatch):
    assert build(tmp_path, monkeypatch, ids=("a",)) == []
    assert not (tmp_path / "site" / "lake").exists()


def test_the_water_index_links_every_water_written_and_no_other():
    d = {"england": {"sites": [{"id": "x1", "name": "Beer"}, {"id": "x2", "name": "Not written"}]},
         "ireland": {"sites": [{"id": "y1", "name": "Seapoint", "county": "Louth"}]}}
    page = water_pages.hub_page(d, {"x1", "y1"}, "", SITE)
    got = check_seo.read(f"{SITE}water/", page)
    assert got["links"] >= {f"{SITE}water/x1/", f"{SITE}water/y1/"} and f"{SITE}water/x2/" not in got["links"]
    assert got["canonical"] == f"{SITE}water/" and "Louth" in page


@pytest.mark.parametrize("name", ["River Ure", "River Wharfe", "River Derwent (near Broughton in Furness)"])
@pytest.mark.parametrize("along", [True, False])
def test_a_river_description_keeps_its_caveat_inside_a_search_result(name, along):
    text = river_pages.description(SimpleNamespace(name=name), [0] * 275, 33, 120,
                                   "21:39 on Wednesday 30 September", along)
    assert len(text) <= river_pages.DESCRIPTION_MAX
    assert text.endswith("A forecast, not a water test.") and name in text and "275 storm overflows" in text


def test_the_check_reports_what_is_wrong_on_a_page():
    html = ('<html><head><title>Is it safe to swim</title><meta name="description" content="The water is clean.">'
            '<meta name="robots" content="noindex"></head><body><h1>x</h1></body></html>')
    errors, warnings = check_seo.check([check_seo.read(f"{SITE}a/", html)], [f"{SITE}gone/"])
    said = "\n".join(errors)
    assert "not found" in said and "canonical" in said and "noindex" in said and said.count("safe or clean") == 2
    assert any("no other listed page" in w for w in warnings)


def test_the_check_reads_a_built_folder(tmp_path):
    page = (f'<html><head><title>T</title><meta name="description" content="D"><link rel="canonical" href="{SITE}">'
            '</head><body><h1>x</h1></body></html>')
    (tmp_path / "index.html").write_text(page)
    (tmp_path / "sitemap.xml").write_text(f"<urlset><url><loc>{SITE}</loc></url></urlset>")
    pages, missing = check_seo.load(str(tmp_path))
    assert not missing and check_seo.check(pages, missing)[0] == []
