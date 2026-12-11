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
    assert list(t) == ["sea", "tide-times", "tide", "rain", "overflows", "lifeguards", "rating", "samples"]
    for key, html in t.items():
        face = re.search(r'<p class="wt-face">(.*?)</p>', html, re.S).group(1)
        assert face.startswith('<span class="fig'), key
        assert face.count('class="say"') == 1, key
    face = lambda k: text(re.search(r'<p class="wt-face">(.*?)</p>', t[k], re.S).group(1)).strip()   # noqa: E731
    assert face("sea") == "13 °C Thu 10 Dec. Modelled about 2 km off, typically within 1.6 °C."
    assert re.fullmatch(r"\d\d:\d\d (Thu|Fri) About then at the Newlyn gauge, 8 miles south\. Not this beach's time\.",
                        face("tide-times")), face("tide-times")
    assert re.fullmatch(r"(\d\.\d mph Moving [a-z-]+ at 23:00 on Thursday, \d\.\d knots, about 2 km off\.|Hardly moving .*)",
                        face("tide")), face("tide")
    assert face("rain") == "1.3 mm In the 2 days to midday on 10 Dec."
    assert face("overflows") == ("15 of 289 Reported a spill in the 48 hours to 23:08 on 10 Dec. 1 still spilling at the "
                                 "last update. 22 not reporting live.")
    assert face("rating") == "Excellent 2026, by the Environment Agency."
    assert face("samples") == "<10 E. coli Per 100 ml, 22 Sep 2026. Enterococci 45."
    assert face("lifeguards").startswith(("Seasonal The RNLI lists", "Nearest: "))
    assert "In season" not in face("lifeguards")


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
    opening, grid = main.split('<div class="wt-grid">')
    assert "Advice against bathing applies here while the rating is Poor" in opening
    assert "At snapshot: EA: increased pollution risk" in opening and "data-advice-expires=" in opening
    assert "Advice against bathing" not in grid and "At snapshot" not in grid
    assert text(re.search(r'<p class="wt-face">(.*?)</p>', tiles_of(main)["rating"], re.S).group(1)).strip() == "Poor 2026, by the Environment Agency."
    assert "This EA advice has expired" in page(site)   # the expiry script still runs on a tiled page


def test_no_level_word_and_no_level_colour_in_the_tiles():
    grid = main_of(page()).split('<div class="wt-grid">')[1].split('<div class="wide-body">')[0]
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


def test_the_other_directories_keep_the_prose_page():
    d = json.loads((REPO / "tests" / "fixtures" / "water_pages.json").read_text())
    for nation, key in (("wales", "wales"), ("scotland", "scotland"), ("ireland", "ireland"), ("northern_ireland", "northern_ireland")):
        html = water_pages.page(nation, d[key]["sites"][0], d[key], "", now=NOW)
        assert "wt-grid" not in main_of(html) and water_tiles.HEAD not in html and "<h2>On record for this water</h2>" in main_of(html).replace(' id="on-record-for-this-water"', "")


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
