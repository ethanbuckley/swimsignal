"""The tide's stream on an English beach's page (src/dipcast/tide_stream.py, data/raw/tide_streams.json)."""
import json
import math
import re
import shutil
import subprocess
from datetime import UTC, datetime, timedelta

import pytest

from dipcast import tide_stream as ts

NOW = datetime(2026, 12, 5, 4, 3, tzinfo=UTC)


def one_wave(u=(0.0, 0.0), v=(0.5, 0.0), **more):
    """A file with one water, "x", whose stream is the M2 wave alone: u and v are its (cosine, sine) parts, m/s."""
    return {"t0": "2024-01-01T00:00:00", "waves": {"M2": 28.9841042},
            "sites": {"x": {"km": 0.6, "r2": 0.9, "p95": 0.5, "u": [0, *u], "v": [0, *v], **more}}}


@pytest.fixture
def doc(monkeypatch):
    def use(d):
        monkeypatch.setattr(ts, "_doc", d)
        return d
    return use


def test_the_stream_is_the_sum_of_the_waves_and_points_the_way_the_water_goes():
    d = one_wave()
    t0 = datetime(2024, 1, 1, tzinfo=UTC)
    assert ts.stream(d, d["sites"]["x"], t0) == pytest.approx((0.5, 0.0))            # all northward at hour 0
    half = t0 + timedelta(hours=180 / 28.9841042)                                     # half a wave on: southward
    speed, bearing = ts.stream(d, d["sites"]["x"], half)
    assert speed == pytest.approx(0.5) and bearing == pytest.approx(180)
    east = one_wave(u=(0.3, 0.0), v=(0.0, 0.0))
    assert ts.stream(east, east["sites"]["x"], t0) == pytest.approx((0.3, 90.0))


def test_turns_are_the_slowest_and_fastest_moments_in_order():
    d = one_wave()
    rows = ts.series(d, d["sites"]["x"], NOW)
    kinds = [k for k, *_ in ts.turns(rows)]
    assert len(rows) == ts.HOURS * 60 // ts.STEP + 1
    assert set(kinds) == {"slowest", "fastest"} and all(a != b for a, b in zip(kinds, kinds[1:], strict=False))
    gaps = [(b[1] - a[1]).total_seconds() / 3600 for a, b in zip(ts.turns(rows), ts.turns(rows)[1:], strict=False)]
    assert all(g == pytest.approx(12.42 / 4, abs=0.2) for g in gaps)                 # a quarter of the wave apart


def test_words_for_the_way_and_the_speed():
    assert [ts.towards(b) for b in (0, 44, 90, 200, 359)] == ["north", "north-east", "east", "south", "north"]
    assert ts.speed_said(0.5) == "1.1 mph (1.0 knots)"
    assert ts.said(0.05, 10) == "Hardly moving" and ts.said(0.5, 270) == "Moving west at 1.1 mph (1.0 knots)"


def test_the_section_draws_the_stream_and_says_what_it_is_not(doc):
    doc(one_wave())
    html = "\n".join(ts.section("x", NOW))
    assert '<h2 id="tide">The tide\'s stream off this beach</h2>' in html
    data = json.loads(re.search(r"data-ts='([^']+)'", html).group(1))
    assert data["t0"] == int(datetime(2026, 12, 5, 4, 0, tzinfo=UTC).timestamp()) and data["step"] == 600
    assert len(data["s"]) == len(data["b"]) == 181 and max(data["s"]) == pytest.approx(0.5, abs=0.01)
    assert "at 04:00 on Saturday" in html and "under 1 km off this beach" in html
    assert html.count("<li><b>") == 4 and "<b>Fastest</b>" in html and "hardly moving" in html
    assert "Tide only" in html and "rip currents" in html and "says nothing about whether to swim" in html
    assert "safe" not in html.lower()   # 8 Dec 2026: worded as the sea temperature note on the same page
    assert "Generated using E.U. Copernicus Marine Service Information" in html and "10.48670/moi-00054" in html
    assert not re.search(r"\b(low|moderate|high) risk\b|\bsafe to\b", html, re.I)


def test_a_quiet_beach_gets_a_line_and_a_weak_fit_gets_nothing(doc):
    doc(one_wave(v=(0.03, 0.0), p95=0.03))
    quiet = "\n".join(ts.section("x", NOW))
    assert "Hardly any" in quiet and "data-ts" not in quiet and "Copernicus" in quiet
    doc(one_wave(r2=0.5))
    assert ts.section("x", NOW) == [] and ts.section("not-on-file", NOW) == []


def test_the_script_and_the_build_agree(doc):
    """The page's script repeats three things the build draws: the stillness line, the units and the strip's edges."""
    assert f"s < {ts.STILL}" in ts.SCRIPT and "2.2369" in ts.SCRIPT and "1.9438" in ts.SCRIPT
    doc(one_wave())
    html = "\n".join(ts.section("x", NOW))
    assert 'viewBox="0 0 340 ' in html and "6 + 328 * i" in ts.SCRIPT                # left 6, right 6 of 340
    assert ".ts-say" in ts.SCRIPT and 'class="ts-say"' in html and 'class="ts-mark"' in html


def test_the_file_on_disk_is_whole(monkeypatch):
    monkeypatch.setattr(ts, "_doc", None)
    d = ts.read()
    n = 1 + 2 * len(d["waves"])
    assert len(d["sites"]) > 300 and "Copernicus Marine" in d["credit"]
    for sid, s in d["sites"].items():
        assert len(s["u"]) == len(s["v"]) == n and s["km"] <= 3.0, sid
        speed, bearing = ts.stream(d, s, NOW)
        assert math.isfinite(speed) and speed < 4 and 0 <= bearing < 360, sid
    monkeypatch.setattr(ts, "_doc", None)


def test_a_page_carries_it_only_when_its_water_is_on_file(doc):
    from dipcast import water_pages
    fixture = json.loads((ts.FILE.parents[2] / "tests" / "fixtures" / "water_pages.json").read_text())
    site = fixture["coastal"]["sites"][0]
    d = one_wave()
    d["sites"][site["id"]] = d["sites"].pop("x")
    doc(d)
    page = water_pages.page("england", site, fixture["coastal"], "", now=NOW)
    # An English beach's page is tiles (water_tiles.py): the picture is in the tide's stream tile's sheet.
    assert '<section class="wt" id="tide"' in page and "figure.ts[data-ts]" in page
    assert page.index('id="tide"') < page.index('<figure class="ts"') < page.index('<h2 id="sources">')
    wales = fixture["wales"]["sites"][0]
    d["sites"][wales["id"]] = d["sites"][site["id"]]
    # Every directory's page is tiles since 11 December 2026: the stream is the tile #tide, its picture in the sheet.
    tiled = '<section class="wt" id="tide"'
    assert tiled in water_pages.page("wales", wales, fixture["wales"], "", now=NOW)
    for nation in ("scotland", "ireland", "northern_ireland"):
        other = fixture[nation]["sites"][0]
        assert tiled not in water_pages.page(nation, other, fixture[nation], "", now=NOW)
        d["sites"][other["id"]] = d["sites"][site["id"]]
        assert tiled in water_pages.page(nation, other, fixture[nation], "", now=NOW)


def test_a_row_on_the_coverage_page_gets_the_tide_line_its_page_can_back(doc):
    from dipcast import water_pages
    doc(one_wave())
    (line,) = ts.row_line("x", "water/x/")
    assert 'data-tide="x"' in line and 'href="water/x/#tide"' in line and "the next 30 hours" in line
    assert '<h2 id="tide">' in "\n".join(ts.section("x", NOW))                        # the link has somewhere to land
    assert not re.search(r"\b(low|moderate|high) risk\b|\bsafe\b", line, re.I)
    row = water_pages.row_link({"id": "x"})
    assert row[0] == line and "This water's own page" in row[1] and len(row) == 2
    assert ts.rows_file() == {"t0": "2024-01-01T00:00:00", "waves": [28.9841042], "sites": {"x": [[0, 0.0, 0.0], [0, 0.5, 0.0]]}}
    doc(one_wave(v=(0.03, 0.0), p95=0.03))
    assert ts.row_line("x", "water/x/") == ["Tide: hardly any stream off this beach"] and ts.rows_file()["sites"] == {}
    doc(one_wave(r2=0.5))
    assert ts.row_line("x", "water/x/") == [] and ts.row_line("not-on-file", "water/n/") == []
    assert ts.rows_file()["sites"] == {} and len(water_pages.row_link({"id": "x"})) == 1
    assert water_pages.row_link({"id": "no/folder"}) == []


@pytest.mark.skipif(shutil.which("node") is None, reason="runs the coverage page's script in Node")
def test_the_rows_script_says_what_the_build_would(doc):
    d = doc(one_wave(u=(0.2, -0.3), v=(0.5, 0.1)))
    d["sites"]["still"] = {**d["sites"]["x"], "u": [0, 0.01, 0], "v": [0, 0, 0.01]}
    file = ts.rows_file()
    js = """
const rows = ['x', 'still'].map(id => ({dataset: {tide: id}, say: {textContent: ''}, querySelector() { return this.say; }}));
const fold = {open: true, querySelector: () => rows[0], addEventListener() {}};
globalThis.document = {querySelectorAll: sel => sel === 'details.fold' ? [fold] : rows};
globalThis.fetch = async () => ({ok: true, json: async () => JSON.parse(process.argv[1])});
Date.now = () => Number(process.argv[2]); globalThis.setInterval = () => {};
""" + ts.ROW_SCRIPT.removeprefix("<script>").removesuffix("</script>") + """
setTimeout(() => console.log(JSON.stringify(rows.map(r => r.say.textContent))), 20);
"""
    out = subprocess.run(["node", "-e", js, json.dumps(file), str(int(NOW.timestamp() * 1000))],
                         capture_output=True, text=True, check=True).stdout
    said = "Tide now: " + ts.said(*ts.stream(d, d["sites"]["x"], NOW)).lower()
    assert json.loads(out) == [said, "Tide now: hardly moving"] and "moving" in said and "mph" in said
