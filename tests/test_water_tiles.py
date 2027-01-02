"""An English beach's water page as tiles (src/dipcast/water_tiles.py; docs/DESIGN.md, "A beach's page as tiles",
11 December 2026). The beach is Porthmeor as the live build of 10 Dec 2026, 23:08 UTC held it, at its sampling point,
with the committed tide, gauge and lifeguard files."""

import copy
import json
import re
import shutil
import subprocess
from datetime import UTC, datetime
from html import unescape
from pathlib import Path

import pytest

from dipcast import wavenet, water_pages, water_tiles

REPO = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 10, 23, 8, tzinfo=UTC)
AT = (50.21528, -5.48342)   # Porthmeor's sampling point (data/raw/bathing_water_points.json)
LEVEL = re.compile(r"\b(low|moderate|high|very high) risk\b|\blv-|--(low|moderate|high|veryhigh)\b", re.I)
SITE = {
    "id": "ukk3105-30800", "name": "Porthmeor", "kind": "coast",
    "rating": {"value": "Excellent", "year": 2026}, "advice": {"state": "unavailable"},
    "profile": "https://environment.data.gov.uk/bwq/profiles/profile.html?site=ukk3105-30800",
    "sample": {"state": "ok", "taken_at": "2026-09-22T12:46:00+01:00", "ecoli": {"value": 10.0, "qualifier": "<"},
               "enterococci": {"value": 45.0, "qualifier": "="}},
    "rating_history": [[2026, "Excellent"], [2025, "Excellent"], [2024, "Good"]],
    "history": {"samples": 188, "first": "2012-05-04", "last": "2026-09-22"},
    "typical": {"samples": 55, "first_year": 2023, "last_year": 2026, "low": "<10", "median": "<10", "high": "<10",
                "line": 500, "over_line": 0, "months": "May–September"},
    "rain_history": {"after_rain": {"ie": {"median": "<10", "over_185": 0, "samples": 17}, "median": "<10", "over_500": 0,
                                    "samples": 17},
                     "dry": {"ie": {"median": "<10", "over_185": 0, "samples": 79}, "median": "<10", "over_500": 0,
                             "samples": 79},
                     "first_year": 2012, "last_year": 2026, "nation": "england", "samples": 188},
    "rain_now": {"mm": 1.3, "date": "2026-12-10"},
    "sea_temp": {"days": [["2026-12-10", 13], ["2026-12-11", 12], ["2026-12-12", 13]], "fetched_at": "2026-12-10T06:30:02+00:00",
                 "km": 1.61},
    "spills_nearby": {"window_h": 48, "to": "2026-12-10T23:08:47+00:00", "overflows": 289, "reporting": 267, "spilled": 15,
                      "running": 1, "spilled_ids": ["A"],
                      "spilled_list": [{"name": "Howdon sewage works overflow", "km": 5.1, "running": True,
                                        "start": "2026-12-10T16:19:16+00:00", "end": None}]},
}
SNAPSHOT = {"fetched_at": "2026-12-10T23:10:00+00:00", "catalogue_state": "live", "sites": [SITE],
            "samples": {"since": "2026-05-15", "checked_at": "2026-12-10T23:10:00+00:00"},
            "typical": {"line": 500}, "rain_history": {"rule": {"after_rain_mm": 10, "dry_mm": 1}}}


@pytest.fixture(autouse=True)
def no_buoys():
    wavenet.use(None)
    yield
    wavenet.use(None)


def page(site=SITE, snapshot=SNAPSHOT, at=AT):
    snap = copy.deepcopy(snapshot)
    snap["sites"] = [site]
    return water_pages.page("england", site, snap, "", now=NOW, at=at)


def main_of(html: str) -> str:
    return re.search(r"<main[^>]*>(.*?)</main>", html, re.S).group(1)


def tiles_of(html: str) -> dict[str, str]:
    return dict(re.findall(r'<section class="wt" id="([^"]+)"[^>]*>(.*?)</section>', html, re.S))


def text(html: str) -> str:
    out = unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>|<svg.*?</svg>", " ", html, flags=re.S)))
    return re.sub(r"\s+([.,;:])", r"\1", re.sub(r"\s+", " ", out))


def pieces(html: str) -> list[str]:
    """Each row, paragraph or heading's words, cut into sentences."""
    blocks = re.split(r"</(?:li|p|h[1-3]|figcaption|summary)>|<br>", re.sub(r"<script.*?</script>|<svg.*?</svg>", " ", html, flags=re.S))
    return [x for b in blocks for x in re.split(r"(?<=[.;])\s+", text(b).strip()) if len(x) > 3]


def test_each_tile_leads_with_its_figure_and_one_line():
    t = tiles_of(main_of(page()))
    # "access": the getting-in keys reach every water since the extract cut of 12 Dec 2026 (DESIGN.md).
    # "outdoors": Natural England's protected sites, parks and access land (DESIGN.md, "Pubs, ice cream, baths, parks
    # and nature near a place"). "rain-word" comes and goes with the rain forecast.
    assert [k for k in t if k != "rain-word"] == ["rating", "samples", "lab", "overflows", "rain", "forecast",
                                                  "sea", "tide-times", "tide", "daylight", "cold", "stings", "lifeguards",
                                                  "toilets", "access", "after", "outdoors", "wildlife", "sealife"]
    for key, html in t.items():
        face = re.search(r'<p class="wt-face">(.*?)</p>', html, re.S).group(1)
        assert face.startswith('<span class="fig'), key
        assert face.count('class="say"') == 1 or key in ("rain", "overflows"), key   # those two add the days ahead and the year
    face = lambda k: text(re.search(r'<p class="wt-face">(.*?)</p>', t[k], re.S).group(1)).strip()   # noqa: E731
    assert face("sea") == ("13 °C Thu 10 Dec. Modelled about 2 km off, typically within 1.6 °C. "
                           "Cold water, by the RNLI's measure.")
    assert re.fullmatch(r"\d\d:\d\d (Thu|Fri) About then at the Newlyn gauge, 8 miles south\. Not this beach's time\.",
                        face("tide-times")), face("tide-times")
    assert re.fullmatch(r"(\d\.\d mph Moving [a-z-]+ at 23:00 on Thursday, about 2 km off\. In knots: \d\.\d\.|Hardly moving .*)",
                        face("tide")), face("tide")
    assert face("rain") == "1.3 mm In the 2 days to midday on 10 Dec."
    assert face("overflows").startswith("15 of 289 Reported a spill in the 48 hours to 23:08 on 10 Dec. 1 still spilling at the "
                                        "last update. 267 of 289 monitors reporting.")
    assert face("rating") == "Excellent 2026, by the Environment Agency. Poor Sufficient Good Excellent"
    assert face("samples") == "<10 E. coli Per 100 ml, 22 Sep 2026, 79 days ago. Enterococci 45."
    assert face("lifeguards").startswith(("Seasonal The RNLI lists", "Nearest: "))
    assert "In season" not in face("lifeguards")
    assert face("access") == "Accessible toilet 140 m Disabled parking 130 m: 2 disabled spaces. As mapped, not checked."


def test_the_next_high_water_is_the_first_after_the_build_and_the_script_has_every_one():
    t = tiles_of(main_of(page()))["tide-times"]
    times = json.loads(re.search(r"data-hw='([^']+)'", page()).group(1))
    assert times == sorted(times) and len(times) >= 3
    nxt = next(x for x in times if x > NOW.timestamp())
    shown = datetime.fromtimestamp(nxt, UTC).astimezone(water_tiles.UK)
    assert f'<span class="fig">{shown:%H:%M}<small data-when>{shown:%a}</small></span>' in t


def test_every_line_and_note_of_the_prose_page_is_kept():
    snap = copy.deepcopy(SNAPSHOT)
    new = text(main_of(page()))
    # The headings that the tiles' names replace, and the fold that a sheet does not need.
    gone = {"On record for this water", "What these lines are", "Tide times at the nearest gauge", "Lifeguards",
            "The tide's stream off this beach", "Sewage overflows near this water",
            "How the past-sample, rain and overflow lines are worked out"}
    for piece in pieces(water_pages.body("england", SITE, snap, None, None, NOW, AT)):
        assert piece in gone or piece in new, piece


def test_official_advice_and_a_poor_rating_stay_in_view_not_in_a_sheet():
    site = copy.deepcopy(SITE)
    site["rating"] = {"value": "Poor", "year": 2026}
    site["rating_history"] = [[2026, "Poor"], [2025, "Sufficient"]]
    site["advice"] = {"state": "increased", "published_at": "2026-07-01T09:00:00+01:00", "expires_at": "2026-07-02T09:00:00+01:00"}
    main = main_of(page(site))
    opening, grid = main.split('<div class="wt-grid">', 1)
    assert "Advice against bathing applies here while the rating is Poor" in opening
    assert "At snapshot: EA: increased pollution risk" in opening and "data-advice-expires=" in opening
    assert "Advice against bathing" not in grid and "At snapshot" not in grid
    assert text(re.search(r'<p class="wt-face">(.*?)</p>', tiles_of(main)["rating"], re.S).group(1)).strip() == "Poor 2026, by the Environment Agency. Poor Sufficient Good Excellent"
    assert "This EA advice has expired" in page(site)   # the expiry script still runs on a tiled page


def test_no_level_word_and_no_level_colour_in_the_tiles():
    grid = main_of(page()).split('<div class="wt-grid">', 1)[1].split('<div class="wide-body">')[0]
    assert not LEVEL.search(text(grid)) and not LEVEL.search(grid)
    assert "safe" not in text(grid).lower().split()


def test_the_licences_credits_are_seen_without_opening_a_sheet():
    sources = main_of(page()).split('<h2 id="sources">')[1]
    assert "Sea temperature, tide times and the tide&#x27;s stream: generated using E.U. Copernicus Marine" in sources \
        or "Sea temperature, tide times and the tide's stream: generated using E.U. Copernicus Marine" in sources
    assert "GIS Open Data Licence" in sources


def test_waves_at_a_buoy_are_a_tile_led_by_the_wave_height():
    wavenet.load(str(REPO / "tests" / "fixtures" / "wavenet_sample.csv"), now=datetime(2026, 12, 11, 1, 10, tzinfo=UTC))
    pier = (50.7155, -1.8746)   # Bournemouth Pier, about 14 km from the Poole Bay buoy
    site = {k: v for k, v in SITE.items() if k not in ("sea_temp",)} | {"id": "ukj2101-00000", "name": "Bournemouth Pier"}
    html = water_pages.page("england", site, {**SNAPSHOT, "sites": [site]}, "", now=datetime(2026, 12, 11, 1, 10, tzinfo=UTC), at=pier)
    t = tiles_of(main_of(html))
    assert "waves" in t and re.search(r'<section class="wt" id="waves" data-until="2026-12-1\dT', html)
    assert re.match(r'<h2 class="wt-name">Waves at the nearest buoy</h2><p class="wt-face"><span class="fig">\d\.\d<small>m</small>',
                    t["waves"])
    assert re.search(r"<span class=\"say\">Every \d+ seconds; sea \d+\.\d&nbsp;°C\. At the Poole Bay buoy, \d+ miles [a-z-]+, at \d\d:\d\d on Friday\.</span>", t["waves"])
    assert "not at this beach" in text(t["waves"])
    assert "document.getElementById('waves')" in html   # its own script still takes it off once the reading is old
    assert "Wave buoy readings: Cefas WaveNet" in main_of(html).split('<h2 id="sources">')[1]


OTHERS = ("wales", "scotland", "ireland", "northern_ireland")


def fixture() -> dict:
    return json.loads((REPO / "tests" / "fixtures" / "water_pages.json").read_text())


def face(html: str, key: str) -> str:
    return text(re.search(r'<p class="wt-face">(.*?)</p>', tiles_of(main_of(html))[key], re.S).group(1)).strip()


def test_every_directorys_page_is_tiles_with_its_own_opening_and_every_line_kept():
    d = fixture()
    for nation in OTHERS:
        for site in d[nation]["sites"]:
            html = water_pages.page(nation, site, d[nation], "", now=NOW)
            main, prose = main_of(html), water_pages.body(nation, site, d[nation], None, None, NOW, None)
            assert water_tiles.HEAD in html and '<div class="wt-grid">' in main, site["id"]
            # The opening is the prose page's, word for word: each directory's framing as official information stays.
            # A beach has one row over it: the way back to the list of beaches, and Save.
            top = re.sub(r'^<div class="wt-top">.*?</div>\n', "", main.split('<div class="opening"><div>')[1], flags=re.S)
            assert prose.split("\n<h2>")[0].split("\n")[:4] == top.split("</div></div>")[0].split("\n")[:4]
            new = text(main)
            for piece in pieces(prose):
                heading = piece in {"On record for this water", "What these lines are", "Lifeguards",
                                    "Tide times at the nearest gauge", "The tide's stream off this beach"}
                assert heading or (piece.startswith("How the ") and piece.endswith("worked out")) or piece in new, (site["id"], piece)
            grid = main.split('<div class="wt-grid">', 1)[1].split('<div class="wide-body">')[0]
            assert not LEVEL.search(text(grid)) and not LEVEL.search(grid) and "<details" not in main, site["id"]


def test_each_directorys_record_leads_with_its_own_figure():
    d = fixture()
    page_of = lambda n, i: water_pages.page(n, d[n]["sites"][i], d[n], "", now=NOW)   # noqa: E731
    wales = page_of("wales", 1)
    assert face(wales, "rating") == "Excellent 2025, by Natural Resources Wales. Poor Sufficient Good Excellent"
    assert face(wales, "samples") == "64 E. coli Per 100 ml, 10 Sep 2026, 91 days ago. Enterococci 36."
    assert face(page_of("scotland", 0), "rating") == "Excellent 2026, by SEPA. Poor Sufficient Good Excellent"
    assert "samples" not in tiles_of(main_of(page_of("scotland", 0)))   # SEPA lists no samples
    assert face(page_of("ireland", 1), "rating") == "Excellent 2025, by the EPA. Poor Sufficient Good Excellent"
    assert face(page_of("ireland", 0), "rating") == "Not rated Not a designated bathing water."
    assert face(page_of("ireland", 0), "samples") == "41 E. coli Per 100 ml, 7 Sep 2026, 94 days ago. Enterococci 12."
    ni = page_of("northern_ireland", 1)
    assert "rating" not in tiles_of(main_of(ni))   # DAERA lists an indicator, not a rating
    assert face(ni, "samples") == "Excellent Sampled 2 Nov 2026, by DAERA, 38 days ago."
    assert '<h2 class="wt-name">Water quality</h2>' in ni


def test_each_directorys_official_advice_stays_in_view():
    d = fixture()

    def opening(nation, site, snap=None):
        return main_of(water_pages.page(nation, site, snap or d[nation], "", now=NOW)).split('<div class="wt-grid">')[0]

    wales = copy.deepcopy(d["wales"]["sites"][0]) | {"rating": {"value": "Poor", "year": 2026},
                                                     "rating_history": [[2026, "Poor"], [2025, "Good"]]}
    w = opening("wales", wales)
    assert "Advice against bathing applies here while the rating is Poor" in w and "Current NRW forecast: open the profile" in w
    assert "Signs, samples and current advice: on SEPA&#x27;s page" in opening("scotland", d["scotland"]["sites"][0]) \
        or "Signs, samples and current advice: on SEPA's page" in opening("scotland", d["scotland"]["sites"][0])
    ni = opening("northern_ireland", d["northern_ireland"]["sites"][0])
    assert "<strong>DAERA: Temporary advice against bathing</strong>" in ni and "DAERA advises against bathing here" in ni
    ie = copy.deepcopy(d["ireland"]["sites"][1]) | {"season_restriction": True}
    o = opening("ireland", ie)
    assert "<strong>Bathing restricted for the whole season</strong> (EPA)." in o
    assert "The EPA&#x27;s list of restrictions" in o or "The EPA's list of restrictions" in o or "Restrictions in force are as the EPA listed them" in o


def test_a_scottish_waters_pointer_temperature_and_rain_are_rows_of_their_own():
    from dipcast import scotland
    site = copy.deepcopy(fixture()["scotland"]["sites"][0])
    site.pop("water_temp_est_missing", None)
    site["water_temp_est"] = {"temp_c": 9, "date": "2026-12-10", "route": "sea_air_curve", "typical_c": None, "air_km": 0}
    site["rain_now"] = {"mm": 3.5, "date": "2026-12-10"}
    rows = scotland.card_lines(site)
    assert rows[1] == "Signs, samples and current advice: on SEPA&#x27;s page" or rows[1] == "Signs, samples and current advice: on SEPA's page"
    assert rows[2].startswith("Water about 9 °C on 10 Dec") and rows[3].startswith("Rain here in the 2 days to midday on 10 Dec")
    tiles = tiles_of(main_of(water_pages.page("scotland", site, fixture()["scotland"], "", now=NOW)))
    assert face(water_pages.page("scotland", site, fixture()["scotland"], "", now=NOW), "rain") == "3.5 mm In the 2 days to midday on 10 Dec."
    assert "Water temperature" in tiles["sea"]


def test_a_welsh_waters_sample_and_water_temperature_are_two_rows():
    from dipcast import wales
    d = json.loads((REPO / "tests" / "fixtures" / "water_pages.json").read_text())["wales"]
    site = copy.deepcopy(d["sites"][0])
    site.pop("water_temp_est_missing", None)
    site["water_temp_est"] = {"temp_c": 11, "date": "2026-12-10", "route": "sea_air_curve", "typical_c": None, "air_km": 0}
    rows = wales.card_lines(site, d)
    sample = next(i for i, x in enumerate(rows) if 'class="wales-sample"' in x)
    assert "<br>" not in rows[sample] and rows[sample + 1].startswith("Water about 11 °C on 10 Dec")


def test_the_rain_line_gives_its_day_as_every_other_line_does():
    assert "midday on 10 Dec:" in page() and "midday on 2026-" not in page()


def test_focus_that_leaves_an_open_sheet_shuts_it():
    # 11 December 2026: Tab past a sheet's last control went on to tiles and links under the sheet and its dimmed page.
    js = water_tiles.SCRIPT
    assert "document.addEventListener('focusin'" in js
    assert "if (t === own ? t.matches(':focus-visible') : !open.contains(t)) shut();" in js


def test_the_tiles_sizes_are_the_swimmer_pages_tokens_and_the_script_parses():
    css = re.search(r"<style>(.*?)</style>", (REPO / "src" / "dipcast" / "site" / "water.html").read_text(), re.S).group(1)
    preview = (REPO / "src" / "dipcast" / "site" / "preview" / "preview.css").read_text()
    grid = re.search(r"\.wt-grid \{([^}]*)\}", css).group(1)
    for name in ("--radius-tile", "--radius-big", "--fs-fig", "--fs-cond", "--fs-sheet"):
        mine = re.search(rf"{name}:\s*([^;]+);", grid).group(1).strip()
        theirs = re.search(rf"{name}:\s*([^;]+);", preview).group(1).strip()
        assert mine == theirs, name
    tiles = css[css.index(".wt-grid {"):css.index("@media print {\n    body")]
    assert not re.search(r"font-size\s*:\s*[\d.]+(px|rem|em)", tiles)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", tiles) and not re.search(r"box-shadow|gradient|uppercase", tiles)
    node = shutil.which("node")
    if node:
        js = water_tiles.SCRIPT.removeprefix("<script>").removesuffix("</script>")
        subprocess.run([node, "-e", f"new Function({json.dumps(js)})"], check=True)
    # The head sets the class before the page is drawn, so a shut tile never shows its sheet first.
    assert water_tiles.HEAD in page() and page().index(water_tiles.HEAD) < page().index("<style>")


def test_a_figures_small_word_moves_whole_and_a_lone_last_tile_takes_its_row():
    # 11 December 2026, the tiles checked together at 375 px: inline, "tomorrow" beside the next high water broke as
    # "tomor" / "row" on every high water tile each evening (762 faces of 4,683 over the 906 pages). An inline block
    # gives a break before it and none inside. Porthmeor's Research Lab tile sat alone in half a row.
    css = re.search(r"<style>(.*?)</style>", (REPO / "src" / "dipcast" / "site" / "water.html").read_text(), re.S).group(1)
    small = re.search(r"\.wt-face \.fig small \{([^}]*)\}", css).group(1)
    assert "display:inline-block" in small
    phone = re.search(r"@media \(max-width: 619px\) \{([^\n]*)\}", css).group(1)
    assert ".wt-grid > section.wt:last-child:nth-child(odd) { grid-column:1 / -1; }" in phone
    tablet = re.search(r"@media \(min-width: 620px\) and \(max-width: 959px\) \{([^\n]*)\}", css).group(1)
    assert ".wt-grid > section.wt:last-child:nth-child(3n+1) { grid-column:1 / -1; }" in tablet
    # The rule counts tiles, so the grid holds nothing but tiles.
    grids = re.findall(r'<div class="wt-grid">\n(.*?</section>)\n</div>', page(), re.S)
    assert len(grids) == 5
    for grid in grids:
        assert re.sub(r'<section class="wt" id="[^"]+".*?</section>', "", grid, flags=re.S).strip() == ""


def test_an_air_estimate_keeps_its_provisional_clause_on_the_tiles_face():
    # A December figure from the air curve that no test has checked must not stand as a bare headline.
    site = copy.deepcopy(fixture()["scotland"]["sites"][0])
    site.pop("water_temp_est_missing", None)
    site["water_temp_est"] = {"temp_c": 9, "date": "2026-12-10", "route": "sea_air_curve", "typical_c": None, "air_km": 0}
    f = face(water_pages.page("scotland", site, fixture()["scotland"], "", now=NOW), "sea")
    assert f.startswith("9 °C") and "Estimated from the air, not measured. Provisional: not yet checked in these months." in f
    site["water_temp_est"].update(typical_c=1.4, test="winter")
    f = face(water_pages.page("scotland", site, fixture()["scotland"], "", now=NOW), "sea")
    assert "Provisional: typical error 1.4 °C at sea points in a test on past winters." in f


def test_a_sea_under_15_c_gets_the_rnli_cold_water_line_and_one_at_15_does_not():
    # Idea 7 (docs/DESIGN.md, "A cold-water line beside the water temperature", wording for Ethan). The RNLI defines
    # water below 15 °C as cold.
    sea = tiles_of(main_of(page()))["sea"]
    assert water_tiles.COLD_URL in sea and "Cold water." in sea
    assert text(sea).index("Below 15 °C is cold water") < text(sea).index("Sea about")   # first in the sheet
    assert "safe" not in text(sea).lower() and not LEVEL.search(sea)
    warm = copy.deepcopy(SITE)
    warm["sea_temp"]["days"] = [["2026-12-10", 15], ["2026-12-11", 16]]
    t = tiles_of(main_of(page(site=warm)))["sea"]
    assert "Cold water" not in t and water_tiles.COLD_URL not in t
    # One cold day among warm ones: the line is in the sheet, the face's pointer hidden on the warm day shown.
    mixed = copy.deepcopy(SITE)
    mixed["sea_temp"]["days"] = [["2026-12-10", 15], ["2026-12-11", 14]]
    t = tiles_of(main_of(page(site=mixed)))["sea"]
    assert "<span data-cold hidden>" in t and water_tiles.COLD_URL in t


def test_an_air_estimate_under_15_c_gets_the_line_too():
    site = copy.deepcopy(fixture()["scotland"]["sites"][0])
    site.pop("water_temp_est_missing", None)
    site["water_temp_est"] = {"temp_c": 9, "date": "2026-12-10", "route": "sea_air_curve", "typical_c": None, "air_km": 0}
    html = water_pages.page("scotland", site, fixture()["scotland"], "", now=NOW)
    assert face(html, "sea").endswith("Cold water, by the RNLI's measure.")
    assert water_tiles.COLD_URL in tiles_of(main_of(html))["sea"]


def test_the_cold_water_line_is_the_same_on_place_pages():
    js = (REPO / "src" / "dipcast" / "site" / "preview" / "model.js").read_text()
    assert re.search(r'const COLD_LINE = "([^"]+)";', js).group(1) == water_tiles.COLD_LINE
    assert f"const COLD_URL = '{water_tiles.COLD_URL}';" in js and "const COLD_C = 15;" in js
    assert "—" not in water_tiles.COLD_LINE and "safe" not in water_tiles.COLD_LINE.lower()


def test_a_beachs_research_lab_tile_leads_with_its_own_samples_after_rain():
    """11 December 2026: exhibit 10 (rain at the beach) on a beach's page, led by that beach's own after-rain count. The
    full past-samples-by-rain line stays in the rain tile, beside today's rain, so it is on the page once; the Lab tile
    names where it is. Past samples, never a chance or a level."""
    site = copy.deepcopy(SITE)
    site["rain_history"]["after_rain"].update(over_500=3, samples=32)
    site["rain_history"]["dry"].update(over_500=2, samples=96)
    site["rain_now"] = {"mm": 14.2, "date": "2026-12-10"}
    html = main_of(page(site))
    t = tiles_of(html)
    assert face(page(site), "lab") == ("3 of 32 over 500 Past E. coli samples here after 10 mm or more of rain in the 2 days "
                                        "before, 2012 to 2026. After 10 mm or more 3 of 32 After 2 dry days 2 of 96")
    assert 'href="lab/beach-rain/#bw=ukk3105-30800"' in t["lab"] and "in the Research Lab" in t["lab"]
    by_rain = "Past samples here by rain, 2012–2026"
    assert text(html).count(by_rain) == 1 and by_rain in text(t["rain"])
    assert "Of 32 past samples here taken after 10 mm or more of rain in the 2 days before, 3 were over 500" in text(t["lab"])
    assert "is in the Rain tile." in text(t["lab"]) and "not a chance for today" in text(t["lab"])
    assert not LEVEL.search(text(t["lab"])) and " safe" not in text(t["lab"]).lower()
    # Without today's rain the line is in the last sample's sheet, and the Lab tile says so.
    site.pop("rain_now")
    t = tiles_of(main_of(page(site)))
    assert "rain" not in t and by_rain in text(t["samples"]) and "is in the Last sample tile." in text(t["lab"])


def test_no_lab_tile_without_samples_after_rain_or_on_an_inland_line():
    site = copy.deepcopy(SITE)
    site["rain_history"].pop("after_rain")
    assert "lab" not in tiles_of(main_of(page(site)))
    site = copy.deepcopy(SITE)
    site["rain_history"]["line"] = 900   # an inland water's lines count over 900 and were not tested
    assert "lab" not in tiles_of(main_of(page(site)))
    assert not water_tiles.lab_has({"id": "x"})


def test_another_directorys_beach_has_its_lab_tile_and_the_rain_lines_once():
    d, seen = fixture(), 0
    for nation in OTHERS:
        for site in d[nation]["sites"]:
            html = water_pages.page(nation, site, d[nation], "", now=NOW)
            t = tiles_of(main_of(html))
            assert ("lab" in t) == water_tiles.lab_has(site), site["id"]
            if "lab" in t:
                seen += 1
                assert text(main_of(html)).count("Past samples here by rain") == 1, site["id"]
    assert seen   # the fixture holds at least one beach outside England with samples after rain


def test_daylight_is_a_tile_led_by_sunset_with_five_days_in_its_sheet():
    # Worked out from Porthmeor's point and the date, with no request (daylight.py; docs/DESIGN.md, "Daylight on a
    # water's page", 11 December 2026).
    html = page()
    t = tiles_of(main_of(html))["daylight"]
    assert face(html, "daylight") == "16:19 Sunset, Thu 10 Dec. Sunrise 08:10. Light until about 16:57."
    rows = re.findall(r'<li data-day="([\d-]+)"( hidden)?>([^<]*)</li>', t)
    assert [r[0] for r in rows] == [f"2026-12-{d}" for d in range(10, 16)]
    assert [bool(r[1]) for r in rows] == [False] * 5 + [True]   # the sixth shows after midnight (DAY_SCRIPT)
    assert rows[0][2] == ("Thu 10 Dec: sunrise 08:10, sunset 16:19, 8&nbsp;h 09&nbsp;min of daylight. First light 07:31, "
                          "last light 16:57.")
    light = json.loads(re.search(r"id=\"daylight\" data-light='([^']+)'", html).group(1))
    assert light[0] == ["2026-12-10", "08:10", "16:19", "16:57"] and len(light) == 6
    assert water_pages.DAY_SCRIPT in html   # its rows follow the reader's day after midnight
    assert "safe" not in text(t).lower() and not LEVEL.search(t)


def test_no_position_no_daylight_tile():
    assert "daylight" not in tiles_of(main_of(page(at=None)))
    assert water_tiles.daylight_tile(None, NOW) == ""


def test_a_beach_has_places_for_swimmers_notes_and_knows_when_not_to_ask_for_good_news():
    html = page()
    assert html.count('id="today-line"') == html.count('id="today-slot"') == 1
    assert html.count('id="rate-line"') == html.count('id="reviews-slot"') == 1
    assert html.index('id="rate-line"') < html.index('id="today-line"') and html.index('id="today-slot"') < html.index('id="reviews-slot"')   # reviews.js: the score after the advice
    assert html.index("wt-advice" if '<p class="wt-advice">' in html else "on the Environment") < html.index('id="today-line"') < html.index('class="wt-grid"') < html.index('id="today-slot"')
    assert f'data-spot="{SITE["id"]}" data-by-sea></div>' in html and " data-sea>" not in html   # data-sea is the sea temperature's
    raised = {**SITE, "advice": {"state": "increased", "published_at": "2026-12-10T08:00:00+00:00", "expires_at": "2026-12-11T08:00:00+00:00"}}
    assert "data-advised></div>" in page(raised)
    place = {"id": "bw-" + SITE["id"], "name": "Porthmeor"}
    assert f'data-spot="{place["id"]}"' in water_tiles.today_slot(SITE, [], place)   # one water, one list
    assert "data-advised" in water_tiles.today_slot(SITE, ['<p class="wt-advice"><b>Rated Poor</b></p>'], None)


def test_the_build_names_every_beach_page_it_wrote_so_its_notes_are_kept(tmp_path):
    import sys
    sys.path.insert(0, str(REPO / "scripts"))
    import build_site
    for name in ("b-2", "a-1"):
        (tmp_path / water_pages.FOLDER / name).mkdir(parents=True)
        (tmp_path / water_pages.FOLDER / name / "index.html").write_text("x")
    (tmp_path / water_pages.FOLDER / "index.html").write_text("the list of them")
    assert build_site.water_page_ids(tmp_path) == ["a-1", "b-2"]


@pytest.mark.parametrize(("nation", "nearby", "said"), [
    ("england", {"spilled": 1, "running": 1}, "A sewage overflow near here or upstream was still spilling</b> at the last update"),
    ("england", {"spilled": 3, "running": 0}, "3 sewage overflows near here or upstream reported a spill</b> in the 48 hours"),
    ("scotland", {"spilled": 2, "running": 0}, "2 monitors near here or upstream indicated a sewage overflow</b> in the 48 hours"),
    ("england", {"spilled": 0, "running": 0}, ""),
    ("wales", {"spilled": 1, "running": 1}, ""),
    ("scotland", {"unavailable": True}, ""),
])
def test_spill_now_is_said_only_where_one_was_reported(nation, nearby, said):
    from dipcast import water_tiles

    site = {"id": "x-1", "spills_nearby": {"window_h": 48, "to": "2026-12-31T19:31:00+00:00", **nearby}}
    html = water_tiles.spill_now(nation, site)
    assert (said in html and 'water/x-1/#overflows' in html) if said else html == ""


def test_spill_now_leaves_out_a_monitor_that_has_read_as_spilling_for_weeks():
    from dipcast import water_tiles

    base = {"window_h": 48, "to": "2026-12-31T19:31:00+00:00"}
    stuck = {"id": "x-1", "spills_nearby": {**base, "spilled": 1, "running": 1, "long": 1}}
    assert water_tiles.spill_now("england", stuck) == ""
    both = {"id": "x-1", "spills_nearby": {**base, "spilled": 2, "running": 1, "long": 1}}
    assert "A sewage overflow near here or upstream reported a spill</b>" in water_tiles.spill_now("england", both)
    assert "may be faulty" in water_tiles._stuck(stuck["spills_nearby"])


@pytest.mark.parametrize(("start", "faulty"), [("2026-09-28T10:15:00+00:00", True), ("2026-12-20T10:15:00+00:00", False)])
def test_a_long_running_spill_is_still_named_with_the_doubt_said(start, faulty):
    from dipcast import coastal_spills

    site = {"spills_nearby": {"to": "2026-12-31T19:31:00+00:00",
                              "spilled_list": [{"name": "X", "km": 0.6, "running": True, "start": start}]}}
    said = coastal_spills.facts(site)[0]
    assert "<b>X</b>" in said and ("may be faulty" in said) is faulty

