"""A page for each bathing water outside the forecast, water/<id>/ (src/dipcast/water_pages.py,
build_site.write_water_pages). The fixture is nine real rows of the five directories as the site published them on
4 Dec 2026 (tests/fixtures/water_pages.json), so the lines are the sources' own."""
import copy
import json
import re
import sys
from html import unescape
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as bs

from dipcast import coastal, ireland, northern_ireland, scotland, wales, water_pages

SITE = "https://example.test/"
RENDER = {"coastal": coastal.render, "wales": wales.render, "scotland": scotland.render, "ireland": ireland.render,
          "northern_ireland": northern_ireland.render}
# SwimSignal's level words (levels.js): a page with no forecast must print none. "increased pollution risk" is the
# EA's own advice, a different phrase.
LEVEL_WORDS = re.compile(r"\b(low|moderate|high|very high|higher|lower) risk\b|\bRight now\b", re.I)


@pytest.fixture
def directories():
    d = json.loads((ROOT / "tests" / "fixtures" / "water_pages.json").read_text())
    return {"england": d["coastal"], "wales": d["wales"], "scotland": d["scotland"], "ireland": d["ireland"],
            "northern_ireland": d["northern_ireland"]}


def main_of(html: str) -> str:
    return re.search(r"<main[^>]*>(.*?)</main>", html, re.S).group(1)


def test_every_row_gets_a_page_with_the_rows_own_lines(tmp_path, directories):
    ids = bs.write_water_pages(tmp_path, directories, root=SITE)
    waters = water_pages.waters(directories)
    assert len(ids) == len(waters) == 9 and len(set(ids)) == 9
    for nation, site, snapshot in waters:
        html = (tmp_path / "water" / site["id"] / "index.html").read_text()
        row = RENDER["coastal" if nation == "england" else nation](snapshot)
        for line in water_pages.lines(nation, site, snapshot):
            assert line in html and line in row, (site["id"], line)   # the page and the coverage row print the same line
        assert f'href="water/{site["id"]}/"' in row                   # and the row links the page
        assert f'<link rel="canonical" href="{SITE}water/{site["id"]}/">' in html
        assert '<base href="../../">' in html and html.count("<h1>") == 1


def test_no_page_reads_as_a_forecast(tmp_path, directories):
    bs.write_water_pages(tmp_path, directories, root=SITE)
    for nation, site, _ in water_pages.waters(directories):
        html = (tmp_path / "water" / site["id"] / "index.html").read_text()
        main = main_of(html)
        assert "SwimSignal makes no forecast for this water" in main
        assert "not forecast by SwimSignal" in main
        assert not LEVEL_WORDS.search(re.sub(r"<[^>]+>", " ", main)), site["id"]
        assert not re.search(r'class="[^"]*\b(lv|level|risk)[-\w]*"', main), site["id"]   # no level colour either
        assert "does not endorse SwimSignal" in main                                    # the source's credit
        if nation == "ireland" and not site["designated"]:   # a water with no rating is not called a bathing water
            assert "Monitored water in" in main and "<title>" + site["name"].replace("&", "&amp;") + ": water samples" in html
        assert water_pages.NATIONS[nation]["place"] in main


def test_the_rain_lines_keep_their_labels(tmp_path, directories):
    bs.write_water_pages(tmp_path, directories, root=SITE)
    read = lambda i: main_of((tmp_path / "water" / i / "index.html").read_text())   # noqa: E731
    beach = read("ukd5300-41300")   # Ainsdale: past samples by rain, and overflows nearby
    assert "Past samples here by rain" in beach and "Not a forecast" in beach
    assert "it is not a chance for today" in beach and "Sewage overflows near or upstream" in beach
    lake = read("ukl2201-36040")   # Llanishen Reservoir, a Welsh lake: the inland lines were not tested
    assert "they were not tested: the test was on the coast" in lake
    assert "by rain" not in read("ukh3304-11906")   # Canvey Island has no rain line, so no note about one
    loch = read("sepa-233616")
    assert "Signs, samples and current advice" in loch and "sample " not in loch.split("What these lines are")[0].lower().replace("samples and current advice", "")


def test_expired_official_advice_is_marked_only_where_there_is_some(tmp_path, directories):
    d = copy.deepcopy(directories)
    d["england"]["sites"][0]["advice"] = {"state": "increased", "published_at": "2026-06-01T08:00:00+01:00",
                                          "expires_at": "2026-06-02T08:00:00+01:00"}
    d["england"]["sites"][1]["advice"] = {"state": "no_current_advice"}
    bs.write_water_pages(tmp_path, d, root=SITE)
    with_advice = (tmp_path / "water" / "ukd5300-41300" / "index.html").read_text()
    assert 'data-advice-expires="2026-06-02T08:00:00+01:00"' in with_advice and "EA: increased pollution risk" in with_advice
    assert water_pages.EXPIRY_SCRIPT in with_advice
    for other in ("ukh3304-11906", "sepa-233616", "daera-30061"):
        assert "<script" not in main_of((tmp_path / "water" / other / "index.html").read_text())
        assert water_pages.EXPIRY_SCRIPT not in (tmp_path / "water" / other / "index.html").read_text()


def test_an_id_that_cannot_be_a_folder_gets_no_page_and_no_link(tmp_path, directories):
    d = copy.deepcopy(directories)
    d["scotland"]["sites"][0]["id"] = "../etc"
    d["wales"] = None   # a directory that could not be loaded
    ids = bs.write_water_pages(tmp_path, d, root=SITE)
    assert len(ids) == 6 and "../etc" not in ids
    assert "own-page" not in scotland.render(d["scotland"])
    assert sorted(p.name for p in (tmp_path / "water").iterdir() if p.is_dir()) == sorted(ids)


def test_a_dropped_water_loses_its_page_and_the_sitemap_lists_the_rest(tmp_path, directories):
    bs.write_water_pages(tmp_path, directories, root=SITE)
    d = copy.deepcopy(directories)
    gone = d["northern_ireland"]["sites"].pop()["id"]
    ids = bs.write_water_pages(tmp_path, d, root=SITE)
    assert not (tmp_path / "water" / gone).exists()
    xml = bs.sitemap(SITE, [], "2026-12-04", water_ids=ids)
    assert all(f"<loc>{SITE}water/{i}/</loc>" in xml for i in ids) and gone not in xml


def test_the_head_names_the_water_for_a_search_and_gives_no_level(tmp_path, directories):
    bs.write_water_pages(tmp_path, directories, root=SITE)
    for nation, site, _ in water_pages.waters(directories):
        head = (tmp_path / "water" / site["id"] / "index.html").read_text().split("</head>")[0]
        desc = unescape(re.search(r'<meta name="description" content="([^"]*)"', head).group(1))
        assert desc.startswith(site["name"]) and desc.endswith("Not a forecast and not a water test.")
        assert not LEVEL_WORDS.search(desc)
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', head, re.S).group(1))
        assert ld["@type"] == "Place" and ld["name"] == site["name"] and ld["url"] == f"{SITE}water/{site['id']}/"
        assert ld["sameAs"].startswith("https://") and ("geo" in ld) == ("lat" in site)
        assert not re.search(r"rating|risk|excellent|good|poor", json.dumps(ld), re.I)   # the Place holds no rating and no level
    aberdeen = (tmp_path / "water" / "sepa-233616" / "index.html").read_text()
    assert "<title>Aberdeen bathing water: rating · SwimSignal</title>" in aberdeen


def test_the_names_file_for_the_search_lists_the_pages_written(tmp_path, directories):
    ids = bs.write_water_pages(tmp_path, directories, root=SITE)
    doc = json.loads((tmp_path / "water" / "index.json").read_text())
    assert [w[1] for w in doc["waters"]] == ids and all(len(w) in (3, 5) for w in doc["waters"])
    aberdeen = next(w for w in doc["waters"] if w[1] == "sepa-233616")
    assert aberdeen[:3] == ["Aberdeen", "sepa-233616", "Scotland"]
    # A position where one is known: the site's own in Scotland, the sampling point's in England and Wales.
    assert len(aberdeen) == 5 and 56 < aberdeen[3] < 58 and -3 < aberdeen[4] < -1
    points = json.loads(bs.BATHING_WATER_POINTS.read_text())
    for w in doc["waters"]:
        if w[2] in ("England", "Wales") and w[1] in points[w[2].lower()]:
            assert w[3:] == [round(x, 4) for x in points[w[2].lower()][w[1]]]
    assert {w[2] for w in doc["waters"]} == {"England", "Wales", "Scotland", "Republic of Ireland", "Northern Ireland"}
    for name, i, *_ in doc["waters"]:
        assert (tmp_path / "water" / i / "index.html").is_file() and name
