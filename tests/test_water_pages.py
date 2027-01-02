"""A page for each bathing water outside the forecast, water/<id>/ (src/dipcast/water_pages.py,
build_site.write_water_pages). The fixture is nine real rows of the five directories as the site published them on
4 Dec 2026 (tests/fixtures/water_pages.json), so the lines are the sources' own."""
import copy
import json
import re
import sys
from datetime import UTC, datetime
from html import unescape
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as bs

from dipcast import coastal, ireland, northern_ireland, scotland, wales, water_pages, water_tiles

SITE = "https://example.test/"
RENDER = {"coastal": coastal.render, "wales": wales.render, "scotland": scotland.render, "ireland": ireland.render,
          "northern_ireland": northern_ireland.render}
# SwimSignal's level words (levels.js): a page with no forecast must print none. "increased pollution risk" is the
# EA's own advice, a different phrase.
LEVEL_WORDS = re.compile(r"\b(low|moderate|high|very high|higher|lower) risk\b|\bRight now\b", re.I)


@pytest.fixture(autouse=True)
def no_buoy_feed(monkeypatch, tmp_path_factory):
    # write_water_pages reads the wave buoy feed once (wavenet.load): never over the network in a test.
    monkeypatch.setenv("DIPCAST_WAVENET", "off")
    monkeypatch.setenv("DIPCAST_BEACH_GAUGES", "off")   # and the beach rain gauges (beach_gauges.load)
    # Its share cards are kept in the cache (water_cards.py): a test's, never the checkout's.
    monkeypatch.setattr(bs.config, "CACHE", tmp_path_factory.mktemp("cache"))


def test_each_page_names_its_own_share_card_and_the_card_exists(tmp_path, directories):
    ids = bs.write_water_pages(tmp_path, directories, root=SITE)
    for i in ids:
        html = (tmp_path / "water" / i / "index.html").read_text()
        src = re.search(rf'<meta property="og:image" content="{SITE}(cards/water/[^"?]+\.jpg)\?v=[0-9a-f]+">', html)
        assert src and (tmp_path / src.group(1)).exists(), i
        assert "icons/share.jpg" not in html, i


@pytest.fixture
def directories():
    d = json.loads((ROOT / "tests" / "fixtures" / "water_pages.json").read_text())
    return {"england": d["coastal"], "wales": d["wales"], "scotland": d["scotland"], "ireland": d["ireland"],
            "northern_ireland": d["northern_ireland"]}


def main_of(html: str) -> str:
    # The page's headings carry ids for its rail (water_pages.framed); these tests find a heading by its words.
    return re.sub(r'<h2 id="[^"]*">', "<h2>", re.search(r"<main[^>]*>(.*?)</main>", html, re.S).group(1))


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
            assert "Monitored water in" in main and "<title>" + site["name"].replace("&", "&amp;") + ": water quality samples" in html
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
        title = unescape(re.search(r"<title>(.*?)</title>", head).group(1))
        desc = unescape(re.search(r'<meta name="description" content="([^"]*)"', head).group(1))
        assert title.startswith(f'{site["name"]}: ') and "water quality" in title
        assert desc.startswith(f'{site["name"]}: ') and len(desc) <= water_pages.DESCRIPTION_MAX
        assert desc.endswith(" Not a forecast.")   # every one (4 December 2026)
        assert not LEVEL_WORDS.search(title + desc) and not re.search(r"\bsafe", title + desc, re.I)
        ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', head, re.S).group(1))
        place, page = ld["@graph"]
        assert place["@type"] == water_pages.place_type(site) and place["name"] == site["name"]
        assert place["url"] == page["url"] == page["@id"] == f"{SITE}water/{site['id']}/"
        assert place["sameAs"].startswith("https://") and ("lat" not in site or "geo" in place)
        assert page["@type"] == "WebPage" and page["about"] == {"@id": place["@id"]} and page["dateModified"]
        # No rating, no level and no figure: nothing a reader could take for a measurement of today's water.
        assert not re.search(r"rating|risk|excellent|good|poor|°C|safe", json.dumps(ld, ensure_ascii=False), re.I)
    aberdeen = (tmp_path / "water" / "sepa-233616" / "index.html").read_text()
    assert "<title>Aberdeen: bathing water quality · SwimSignal</title>" in aberdeen
    assert '"@type":"Beach"' in aberdeen
    assert '"@type":"LakeBodyOfWater"' in (tmp_path / "water" / "ukl2201-36040" / "index.html").read_text()


NOW = datetime(2026, 12, 11, 20, 0, tzinfo=UTC)


def test_the_description_leads_with_the_figures_a_searcher_wants(directories):
    # Each fact with its date and whose it is, most wanted first, within 155 characters.
    by_id = {s["id"]: (n, s, snap) for n, s, snap in water_pages.waters(directories)}
    n, ainsdale, snap = by_id["ukd5300-41300"]
    site = {**ainsdale, "sea_temp": {"days": [["2026-12-11", 9], ["2026-12-12", 8]]},
            "water_temp_est": {"temp_c": 11, "date": "2026-12-11"}}
    d = water_pages.description(n, site, snap, NOW)
    assert d.startswith("Ainsdale: bathing water in England. 2025 rating: Sufficient (EA). Last sample ")
    assert "Sea about 9 °C on 11 Dec (model)." in d and "11 °C" not in d   # the sea model before the air's estimate
    assert water_pages.title(n, site) == "Ainsdale: bathing water quality and sea temperature"
    # A figure for another day is left out: the build's own day only.
    assert "°C" not in water_pages.description(n, site, snap, NOW.replace(day=20))
    # Without a sea model, the estimate says it is one.
    est = {**ainsdale, "water_temp_est": {"temp_c": 11, "date": "2026-12-11"}}
    assert "Water about 11 °C on 11 Dec (estimated)." in water_pages.description(n, est, snap, NOW)
    assert water_pages.title(n, est) == "Ainsdale: bathing water quality and water temperature"
    # A long name keeps the title short. The description keeps "Not a forecast." and drops the temperature first,
    # then the sample's day, then the nation, never the rating or the name.
    long = {**site, "name": "Weston-super-Mare Uphill Slipway and the Long Beach"}
    assert water_pages.title(n, long) == f'{long["name"]}: bathing water quality'
    d = water_pages.description(n, long, snap, NOW)
    assert len(d) <= 155 and d.endswith(" Not a forecast.") and "°C" not in d and "Last sample" in d
    longer = {**site, "name": "Weston-super-Mare Uphill Slipway and the Long Sands Beach by the Grand Pier Hotel Car Park"}
    d = water_pages.description(n, longer, snap, NOW)
    assert d == f'{longer["name"]}: bathing water. 2025 rating: Sufficient (EA). Not a forecast.'
    # The Republic names the county, and a restriction in force comes first.
    n, aille, snap = by_id["IEWEBWC010_0000_0040"]
    d = water_pages.description(n, {**aille, "season_restriction": True}, snap, NOW)
    assert d.startswith("Aillebrack/Silverhill Beach: bathing water in Galway, Ireland. Bathing restricted for the whole "
                        "season (EPA). 2025 rating: Excellent (EPA).")
    n, tra, snap = by_id["BPNBF120000180001"]
    assert water_pages.description(n, tra, snap, NOW).startswith("An Trá Mór, Gorumna Island: water the council monitors")
    assert water_pages.title(n, tra).startswith("An Trá Mór, Gorumna Island: water quality samples")
    # DAERA: its own words; SEPA: its rating, and no sample, as its list holds none.
    n, rea, snap = by_id["daera-30203"]
    assert "DAERA: " in water_pages.description(n, rea, snap, NOW)
    n, abd, snap = by_id["sepa-233616"]
    assert water_pages.description(n, abd, snap, NOW) == (
        "Aberdeen: bathing water in Scotland. 2026 rating: Excellent (SEPA). Not a forecast.")


def test_the_structured_data_places_england_and_wales_from_the_sampling_points(directories):
    # England's and Wales's sites carry no position: the page's `at` (position(), from the sampling points) gives it.
    n, site, _ = water_pages.waters(directories)[0]
    url = f"{SITE}water/{site['id']}/"
    script = water_pages.structured_data(n, site, url, (53.6, -3.05), "T", NOW, SITE)
    place, page = json.loads(re.search(r">(.*)</script>", script).group(1))["@graph"]
    assert place["geo"] == {"@type": "GeoCoordinates", "latitude": 53.6, "longitude": -3.05}
    assert page["dateModified"] == "2026-12-11T20:00+00:00" and page["isPartOf"]["url"] == SITE


def test_the_names_file_for_the_search_lists_the_pages_written(tmp_path, directories):
    ids = bs.write_water_pages(tmp_path, directories, root=SITE)
    doc = json.loads((tmp_path / "water" / "index.json").read_text())
    assert [w[1] for w in doc["waters"]] == ids and all(len(w) in (3, 7) for w in doc["waters"])
    aberdeen = next(w for w in doc["waters"] if w[1] == "sepa-233616")
    assert aberdeen[:3] == ["Aberdeen", "sepa-233616", "Scotland"]
    # A position where one is known: the site's own in Scotland, the sampling point's in England and Wales.
    assert len(aberdeen) == 7 and 56 < aberdeen[3] < 58 and -3 < aberdeen[4] < -1
    points = json.loads(bs.BATHING_WATER_POINTS.read_text())
    for w in doc["waters"]:
        if w[2] in ("England", "Wales") and w[1] in points[w[2].lower()]:
            assert w[3:5] == [round(x, 4) for x in points[w[2].lower()][w[1]]]
    assert {w[2] for w in doc["waters"]} == {"England", "Wales", "Scotland", "Republic of Ireland", "Northern Ireland"}
    for name, i, *_ in doc["waters"]:
        assert (tmp_path / "water" / i / "index.html").is_file() and name


def test_a_page_lists_what_is_near_with_no_level(tmp_path, directories):
    # Two forecast places: one 3 km from Aberdeen's beach, one in Cornwall, far outside the 25 miles.
    spots = [{"id": "dee-near", "name": "River Dee, Somewhere", "lat": 57.17, "lon": -2.11, "days": [{"label": "high"}]},
             {"id": "far", "name": "River Fowey, Golitha Falls", "lat": 50.49, "lon": -4.5}]
    bs.write_water_pages(tmp_path, directories, root=SITE, spots=spots)
    html = main_of((tmp_path / "water" / "sepa-233616" / "index.html").read_text())
    near = html.split("<h2>Nearby</h2>")[1].split("Every bathing water on the map")[0]
    assert '<a href="spot/dee-near/">River Dee, Somewhere</a>, ' in near and "far" not in near
    assert re.search(r"River Dee, Somewhere</a>, (under a mile|\d+ miles?) (north|south|east|west)", near)
    # A level changes by the day and the page is written once a build: none is given, in words or in colour.
    assert not re.search(r"high|low risk|moderate|lv-", near, re.I)
    # A link opens the map on this water's own position (model.js parseAddress reads "#at=").
    assert re.search(r'<a href="\?view=map#at=57\.\d{4},-2\.\d{4}">See this water on the map</a>', near)
    # With no forecast place and no other water in reach the section holds the map link alone, with no line about miles.
    alone = {"scotland": {**directories["scotland"], "sites": [s for s in directories["scotland"]["sites"] if s["id"] == "sepa-233616"]}}
    bs.write_water_pages(tmp_path, alone, root=SITE, spots=[spots[1]])
    only = main_of((tmp_path / "water" / "sepa-233616" / "index.html").read_text()).split("<h2>Nearby</h2>")[1].split("Every bathing water on the map")[0]
    assert "See this water on the map" in only and "Miles in a straight line" not in only and "<ul" not in only
    # A water with no known position has no Nearby section.
    assert water_pages.near_html(water_pages.nearby(None, "x", spots, [])) == []


def test_a_water_that_is_a_trial_place_links_its_forecast_and_no_level(tmp_path, directories):
    # Dores, Loch Morlich and Luss Bay are Scotland trial places under SEPA's own ids (spots-scotland.csv): their pages
    # said "SwimSignal makes no forecast for this water". The fixture's Scottish water stands in for one.
    from dipcast import water_cards
    sid = "sepa-233616"
    spots = [{"id": sid, "name": "Aberdeen, the trial place", "lat": 57.1555, "lon": -2.0777, "trial": "scotland",
              "days": [{"label": "high"}]},
             {"id": "dee-near", "name": "River Dee, Somewhere", "lat": 57.17, "lon": -2.11}]
    bs.write_water_pages(tmp_path, directories, root=SITE, spots=spots)
    html = (tmp_path / "water" / sid / "index.html").read_text()
    main = main_of(html)
    head = main.split("<h2")[0]
    assert "· trial forecast by SwimSignal</p>" in head and "makes no forecast" not in main and "not forecast by" not in main
    assert f'<a href="spot/{sid}/">Aberdeen, the trial place</a>' in head
    text = unescape(re.sub(r"<[^>]+>", " ", head))
    assert water_pages.TRIAL_WORDS in text and "A forecast, not a water test." in text
    assert "None of it is a forecast or a test of today's water" in text   # the lines below are still the source's
    # No level, in words or colour: the place's page has it, and this page is written once a build.
    assert not LEVEL_WORDS.search(re.sub(r"<[^>]+>", " ", main)) and not re.search(r"\bsafe\b", text, re.I)
    assert not re.search(r'class="[^"]*\b(lv|level|risk)[-\w]*"', main)
    # Nearby leaves out the place that is this water (the opening links it) and keeps the others.
    near = main.split("<h2>Nearby</h2>")[1].split("Every bathing water on the map")[0]
    assert f"spot/{sid}/" not in near and 'href="spot/dee-near/"' in near
    # The share picture's foot says the same.
    assert water_cards.foot(html) == water_cards.TRIAL_FOOT
    alt = re.search(r'og:image:alt" content="([^"]*)"', html).group(1)
    assert alt.endswith(water_cards.TRIAL_FOOT) and water_cards.FOOT not in html
    # Every other water keeps the opening it had.
    for nation, site, _ in water_pages.waters(directories):
        if site["id"] != sid:
            other = (tmp_path / "water" / site["id"] / "index.html").read_text()
            assert "SwimSignal makes no forecast for this water" in main_of(other) and water_cards.FOOT in other, site["id"]


def test_a_place_with_no_overflow_upstream_is_never_promised_a_forecast(tmp_path, directories):
    # Loch Morlich, 25 December 2026: listed, no monitored overflow upstream, and its official page promised five days.
    from dipcast import water_cards
    sid, none = "sepa-233616", {"overflows": 0}
    spots = [{"id": sid, "name": "Aberdeen, the trial place", "lat": 57.1555, "lon": -2.0777, "trial": "scotland", "upstream_summary": none},
             {"id": "dee-near", "name": "River Dee, Somewhere", "lat": 57.17, "lon": -2.11, "upstream_summary": none},
             {"id": "dee-far", "name": "River Dee, Elsewhere", "lat": 57.18, "lon": -2.12, "upstream_summary": {"overflows": 3}}]
    bs.write_water_pages(tmp_path, directories, root=SITE, spots=spots)
    html = (tmp_path / "water" / sid / "index.html").read_text()
    head = main_of(html).split("<h2")[0]
    assert "five days" not in head and water_pages.NOT_FORECAST in head and "Other risks apply" in head
    assert f'<a href="spot/{sid}/">' in head and water_cards.foot(html) == water_cards.FOOT
    near = main_of(html).split("<h2>Nearby</h2>")[1].split("Every bathing water on the map")[0]
    assert "does forecast" not in near and near.count("(no forecast)") == 1
    assert re.search(r"Somewhere</a>, [^<]*\(no forecast\)", near)


def test_a_forecast_place_is_matched_by_the_waters_own_id_only():
    dores = {"id": "sepa-200305", "name": "Dores"}
    place = {"id": "sepa-200305", "name": "Dores, Loch Ness", "trial": "scotland", "lat": 57.38, "lon": -4.34}
    near = {"id": "scot-near", "name": "Somewhere on Loch Ness", "lat": 57.38, "lon": -4.34, "trial": "scotland"}
    assert water_pages.forecast_place(dores, [near, place]) is place
    assert water_pages.forecast_place(dores, [near]) is None          # at the same point, but another place
    assert water_pages.forecast_place(dores, None) is None
    beach = {"id": "ukk4305-24640", "name": "Steamer Quay"}
    assert water_pages.forecast_place(beach, [{"id": "bw-ukk4305-24640", "name": "Steamer Quay"}])["id"] == "bw-ukk4305-24640"
    # England has no trial: a match there says SwimSignal forecasts it, without the trial's words.
    said = water_pages.opening("england", beach, {"id": "bw-ukk4305-24640", "name": "Steamer Quay"})
    assert said[0].endswith("· forecast by SwimSignal</p>") and water_pages.TRIAL_WORDS not in " ".join(said)
    # The three trial places that carry SEPA's ids, in the committed list.
    import csv
    rows = list(csv.DictReader((ROOT / "spots-scotland.csv").open()))
    assert sorted(r["id"] for r in rows if r["id"].startswith("sepa-")) == ["sepa-125079", "sepa-200305", "sepa-366986"]


def test_the_distance_words_match_the_home_pages():
    from dipcast import water_pages as wp
    bude, summerleaze = (50.83, -4.54), (50.8305, -4.5537)
    assert wp.miles_said(bude, summerleaze) == "under a mile west"
    assert wp.miles_said((53.0, -1.0), (53.0 + 4 * 1.609344 / 111.19, -1.0)) == "4 miles north"
    assert wp.miles_said((53.0, -1.0), (53.0 - 1.609344 / 111.19, -1.0)) == "1 mile south"
    assert wp.position("england", {"id": "x"}, {"england": {"x": [50.1, -5.2]}}) == (50.1, -5.2)
    assert wp.position("england", {"id": "x", "lat": True, "lon": 1}, {}) is None


def test_the_long_notes_fold_and_the_dated_ones_stay_in_view(tmp_path, directories):
    bs.write_water_pages(tmp_path, directories, root=SITE)
    for nation, site, snapshot in water_pages.waters(directories):
        main = main_of((tmp_path / "water" / site["id"] / "index.html").read_text())
        notes, printed = water_pages.notes(nation, site, snapshot), water_pages.notes_html(nation, site, snapshot)
        assert all(n in main for n in notes), site["id"]   # every sentence is kept, in view or under the fold
        long = [n for n in notes if n not in printed]
        if nation in water_tiles.TILED:   # a water's tiles (water_tiles.py): each note in a sheet, or above the tiles
            sheets = "".join(re.findall(r'<div class="wt-body".*?</section>', main, re.S))
            opening = main.split('<div class="wt-grid">')[0]
            assert "<details" not in main and all(n in sheets or n in opening for n in notes), site["id"]
            continue
        if not long:
            assert "<details" not in "".join(printed)
            continue
        fold = re.search(r'<details class="fold"><summary>How the ([a-z, -]+) lines? (?:is|are) worked out</summary>(.*?)</details>', main, re.S)
        assert fold and all(n in fold.group(2) for n in long) and notes[0] not in fold.group(2), site["id"]
        # The fold is named for the lines it covers, and comes after the dated notes and before Nearby and More waters.
        assert ("past-sample" in fold.group(1)) == bool(site.get("typical"))
        assert main.index(notes[0]) < fold.start() < main.index("<h2>More waters</h2>")
    assert any("<details" in "".join(water_pages.notes_html(n, s, snap)) for n, s, snap in water_pages.waters(directories))


def test_the_samples_figure_draws_the_last_five_seasons_in_brand_ink_with_no_level():
    rows = [{"t": f"{y}-0{m}-1{d}T10:00", "ecoli": v, "q": q} for y in range(2019, 2027) for m, d, v, q in
            ((5, 1, 10, "<"), (6, 2, 120, None), (7, 3, 600, None), (8, 4, 10000, ">"))]
    rows.append({"t": "2026-11-02T10:00", "ecoli": 9000, "q": None})   # out of season: not drawn
    h2, fig = water_pages.samples_figure(rows, 500, "samples.html#coast=x", "Every lab sample, 2012 to 2026 (33)")
    assert h2 == "<h2>Samples, 2022 to 2026</h2>"
    assert fig.count("<circle") == 20 and fig.count('class="wf-lim"') == 10 and fig.count('class="wf-band"') == 5
    assert 'aria-label="E. coli samples, 2022 to 2026: 20 samples, 10 over 500 per 100 ml, 10 given only as a limit."' in fig
    assert 'class="wf-line"' in fig and ">500</text>" in fig and "the line of the coastal" in fig
    assert '<a href="samples.html#coast=x">Every lab sample, 2012 to 2026 (33)</a>' in fig and "not today's water" in fig
    assert not LEVEL_WORDS.search(unescape(re.sub(r"<[^>]+>", " ", fig))) and not re.search(r"lv-|--(low|moderate|high|veryhigh)", fig)
    # An inland water's line is 900; a water of unsettled kind has no line; no in-season sample, no figure.
    assert "the line of the inland" in water_pages.samples_figure(rows, 900)[1]
    none = water_pages.samples_figure(rows, None)[1]
    assert "wf-line" not in none and "dashed" not in none and "over" not in re.search(r'aria-label="([^"]*)"', none).group(1)
    assert water_pages.samples_figure([rows[-1]], 500) == [] and water_pages.samples_figure(None, 500) == []
    assert water_pages.samples_figure(rows[:4], 500)[0] == "<h2>Samples, 2019</h2>"


def test_a_page_with_a_history_has_the_figure_and_one_without_has_none(tmp_path, directories):
    bs.write_water_pages(tmp_path, directories, root=SITE)
    from dipcast import sample_history
    held = {n: {x["id"] for x in sample_history.read(k)[0]["sites"]} for n, (k, _) in water_pages.HISTORY_KEYS.items()}
    seen = 0
    for nation, site, _ in water_pages.waters(directories):
        main = main_of((tmp_path / "water" / site["id"] / "index.html").read_text())
        has = site["id"] in held.get(nation, set())
        assert ('<figure class="wf">' in main) == has, site["id"]
        if has:
            seen += 1
            if nation in water_tiles.TILED:   # in the last sample's sheet (water_tiles.py)
                assert main.index('<section class="wt" id="samples"') < main.index('<figure class="wf">') < main.index('Every bathing water on the map')
            else:
                assert main.index("<h2>On record for this water</h2>") < main.index('<figure class="wf">') < main.index("<h2>What these lines are</h2>")
            assert not LEVEL_WORDS.search(unescape(re.sub(r"<[^>]+>", " ", main.split('<figure class="wf">')[1].split("</figure>")[0])))
    assert seen >= 3   # the fixture has English, Welsh and Irish waters with a history


def test_a_water_with_enterococci_counts_gets_a_second_chart_on_the_same_seasons():
    rows = [{"t": f"{y}-0{m}-1{d}T10:00", "ecoli": v, "q": None, "ie": i, "ie_q": iq} for y in range(2023, 2027) for m, d, v, i, iq in
            ((5, 1, 20, 10, "<"), (6, 2, 120, 190, None), (7, 3, 600, 40, None))]
    rows.append({"t": "2026-08-02T10:00", "ecoli": 30, "q": None, "ie": None, "ie_q": None})   # E. coli only: one chart's dot
    h2, fig = water_pages.samples_figure(rows, 500)
    assert h2 == "<h2>Samples, 2023 to 2026</h2>" and fig.count("<svg") == 2 and fig.count("<circle") == 13 + 12
    assert 'aria-label="E. coli samples, 2023 to 2026: 13 samples, 4 over 500 per 100 ml."' in fig
    assert 'aria-label="Intestinal enterococci samples, 2023 to 2026: 12 samples, 4 over 185 per 100 ml, 4 given only as a limit."' in fig
    assert fig.index("E.&nbsp;coli</p>") < fig.index("Intestinal enterococci</p>") < fig.index("<figcaption>")
    assert 'The dashed lines are 500 and 185, the lines of the coastal "sufficient" standard.' in fig and ">185</text>" in fig
    assert "500 and" not in water_pages.samples_figure(rows, None)[1]
    assert "900 and 330, the lines of the inland" in water_pages.samples_figure(rows, 900)[1]
    assert not LEVEL_WORDS.search(unescape(re.sub(r"<[^>]+>", " ", fig)))
    # Without an enterococci count the figure is the one chart it was.
    one = water_pages.samples_figure([{k: v for k, v in r.items() if k[:2] != "ie"} for r in rows], 500)[1]
    assert one.count("<svg") == 1 and "wf-name" not in one and "The dashed line is 500" in one


def test_the_index_gives_each_placed_water_its_kind_and_whether_the_rnli_lists_lifeguards_there(directories):
    # Plan a swim's beaches and sea (preview/app.js, planSeaHtml) read these from water/index.json: the kind as
    # INDEX_KINDS words it, and 1 only for a unit within lifeguards.HERE_KM of the water (none in Ireland).
    points = {"england": {"ukd5300-41300": [53.5826, -3.0632]}, "wales": {"ukl2201-36040": [51.5340, -3.1940]}}
    guards = {"units": [{"Name": "Ainsdale", "Latitude": 53.5840, "Longitude": -3.0640},       # about 0.17 km away
                        {"Name": "Aberdeen", "Latitude": 57.2000, "Longitude": -2.0777},       # about 5 km away
                        {"Name": "Aillebrack", "Latitude": 53.41991, "Longitude": -10.14887}]}  # Ireland: never
    rows = {r[1]: r for r in water_pages.index(directories, points=points, guards=guards)["waters"]}
    assert rows["ukd5300-41300"][3:] == [53.5826, -3.0632, "sea", 1]
    assert rows["ukl2201-36040"][5:] == ["lake", 0]
    assert rows["sepa-233616"][5:] == ["sea", 0], "a unit 5 km away is another beach's"
    assert rows["IEWEBWC010_0000_0040"][5:] == ["sea", 0], "the RNLI runs no lifeguards in the Republic"
    assert rows["daera-30203"][5] == "inland" and rows["daera-30061"][5] == "sea"
    assert rows["ukh3304-11906"] == ["Canvey Island Foreshore", "ukh3304-11906", "England"], "no position, nothing more"


def test_the_index_names_each_water_whose_latest_rating_is_poor(directories):
    # Search and the Beaches page listed a beach rated Poor with its waves alone (25 December 2026).
    import copy
    d = copy.deepcopy(directories)
    site = next(s for s in d["england"]["sites"] if s["id"] == "ukd5300-41300")
    assert "ukd5300-41300" not in water_pages.index(d).get("poor", {})
    site["rating"] = {"value": "Poor", "year": 2026}
    assert water_pages.index(d)["poor"]["ukd5300-41300"] == 2026


def test_the_warren_says_designation_is_not_permission():
    warren = {"id": "ukl2400-38620", "name": "The Warren, Hay On Wye"}
    said = "".join(water_pages.opening("wales", warren))
    assert "does not give permission to swim" in said and "did not support" in said
    assert "permission" not in "".join(water_pages.opening("wales", {"id": "ukl0000-00000", "name": "Elsewhere"}))
