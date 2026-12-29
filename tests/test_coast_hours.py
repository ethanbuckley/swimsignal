"""Waves and wind by the hour on UK sea waters' pages (src/dipcast/coast_hours.py, docs/COAST-HOURS-2026-12.md)."""

import hashlib
import io
import json
import re
import shutil
import subprocess
import tarfile
from datetime import UTC, date, datetime
from html import unescape
from pathlib import Path

import numpy as np
import pytest

import test_water_tiles as beach
from dipcast import beach_pictures as pics
from dipcast import coast_hours as c
from dipcast import tide_gauge, tide_stream, water_tiles

NOW = beach.NOW                       # 10 Dec 2026, 23:08 UTC
WATER = beach.SITE["id"]
T0 = int(datetime(2026, 12, 8, tzinfo=UTC).timestamp())
LAT, LON = np.array([50.0, 50.1, 50.2]), np.array([-5.6, -5.5])
PLACES = {WATER: [50.1, -5.5, 0.4], "other": [50.2, -5.6, 2.2]}


def store(run: date = date(2026, 12, 10), missing: int | None = None, moved: float = 0.0):
    """A small copy of the wave model's store, one uncompressed file an hour: height is the hour of the run / 100 m."""
    n = ((run - date(2026, 12, 8)).days + 7) * 24
    time = (T0 + 3600 * np.arange(n)).astype("<i8")
    axis = {"latitude": LAT.astype("<f8"), "longitude": (LON + moved).astype("<f8"), "time": time}
    meta = {f"{k}/.zarray": {"shape": [len(v)], "chunks": [len(v)], "dtype": v.dtype.str, "compressor": None} for k, v in axis.items()}
    meta["time/.zattrs"] = {"units": "seconds since 1970-01-01"}
    for var, _ in c.WAVE.values():
        meta[f"{var}/.zarray"] = {"shape": [n, 3, 2], "chunks": [1, 3, 2], "dtype": "<i2", "compressor": None, "fill_value": -32767}
        meta[f"{var}/.zattrs"] = {"scale_factor": 0.01, "add_offset": 0.0}

    def get(url: str) -> bytes:
        if url.endswith(".zmetadata"):
            return json.dumps({"metadata": meta}).encode()
        var, block = url.split("/")[-2:]
        if var in axis:
            return axis[var].tobytes()
        k = int(block.split(".")[0])
        return np.full((1, 3, 2), -32767 if k == missing else k, "<i2").tobytes()
    return c.Store("x", get=get)


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    c.use(None)
    monkeypatch.delenv(c.ENV, raising=False)
    yield
    c.use(None)


def doc(run=date(2026, 12, 10), wind=True, **kw) -> dict:
    start = c.midnight(NOW)
    blow = {"made_at": NOW.isoformat(), "start": start, "coarse_from": 40,
            "waters": {k: {"w": [12] * c.HOURS, "f": [268] * c.HOURS, "g": [21] * c.HOURS} for k in PLACES}}
    return {"waves": c.read_waves(store(run, **kw), start, PLACES), "wind": blow if wind else None}


def shown(monkeypatch, d=None, nation="england", at=beach.AT, water=WATER) -> str:
    monkeypatch.setenv(c.ENV, "1")
    monkeypatch.setattr(c, "cells", lambda: PLACES)
    c.use(d or doc())
    return c.section(water, at, NOW, nation)


def data(html: str) -> dict:
    return json.loads(unescape(re.search(r'data-co="([^"]*)"', html).group(1)))


def words(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def test_each_hour_is_the_stores_own_hour_and_nothing_is_past_the_lead_that_passed():
    start = c.midnight(NOW)
    h = c.read_waves(store(), start, PLACES)["waters"][WATER]["h"]
    assert len(h) == c.HOURS and h[0] == 0.5 and h[23] == 0.7   # 10 Dec 00:00 is the 48th hour of the store
    assert None not in h
    late = c.read_waves(store(date(2026, 12, 8)), start, PLACES)["waters"][WATER]["h"]   # two days old: today only
    assert None not in late[:24] and set(late[24:]) == {None}


def test_a_moved_grid_or_an_empty_answer_is_refused():
    with pytest.raises(ValueError, match="grid has moved"):
        c.read_waves(store(moved=0.01), c.midnight(NOW), PLACES)
    with pytest.raises(ValueError, match="fewer than half"):
        c.read_waves(store(missing=50), c.midnight(NOW), PLACES)


def test_a_clock_change_gives_whole_local_days():
    for now, hours in ((datetime(2026, 10, 25, 9, tzinfo=UTC), [25, 49]), (datetime(2027, 3, 27, 9, tzinfo=UTC), [24, 47])):
        assert c.day_ends(c.midnight(now)) == hours and max(hours) <= c.HOURS


def test_off_and_without_waves_there_is_no_section_and_the_page_is_as_before(monkeypatch):
    before = beach.page()
    assert "by-the-hour" not in before and "co-kind" not in before
    monkeypatch.setenv(c.ENV, "1")
    assert beach.page() == before
    assert "SwimSignal makes no forecast for this water." in before


def test_the_page_names_which_forecast_is_missing_and_keeps_the_section_out_of_the_tiles(monkeypatch):
    shown(monkeypatch)
    html = beach.page()
    assert html.count('id="by-the-hour"') == 1 and html.index('id="by-the-hour"') < html.index('class="wt-grid"')
    said = words(html[html.index("<main"):html.index("</main>")])
    assert "SwimSignal makes no pollution forecast here." in said and "makes no forecast for this water" not in said
    assert "Check the Environment Agency's bathing water profile and the signs before you swim." in said
    assert html.count('class="official"') == 1   # the official page, linked once at the top
    assert c.DOI in html[html.index(">Sources</h2>"):] and "Crown copyright" in said and "https://open-meteo.com/" in html
    assert c.STYLE in html and c.SCRIPT in html and water_tiles.SCRIPT in html


def test_the_words_hold_without_the_script_and_say_what_the_figures_are(monkeypatch):
    html = shown(monkeypatch)
    said = words(html)
    assert "Predicted" in said and "Thu 10 Dec, 23:00" in said and "Waves, about 0.7 m" in said
    assert "Wind 12 mph from the west, gusts to 21" in said
    assert "Open water, less than 1 km from the beach. Waves can be higher or lower where you get in. Forecast made " in said and "do not say if it is safe to swim" in said
    assert "90 days in 100 for today and 86 for tomorrow" in said and "Weymouth Bay" in said
    credit = " ".join(c.credits(WATER))   # in the page's Sources, in view
    assert c.DOI in credit and "Crown copyright" in credit and "CC BY-SA 4.0" in credit and "https://open-meteo.com/" in credit
    assert not beach.LEVEL.search(html) and "safe to swim." not in said.replace("do not say if it is safe to swim.", "")
    elsewhere = words(shown(monkeypatch, nation="wales"))
    assert "All of those buoys are in England. We have not tested the waves here." in elsewhere and "Weymouth" not in elsewhere


def test_only_today_and_tomorrow_are_given(monkeypatch):
    assert data(shown(monkeypatch))["hours"] == 48
    assert data(shown(monkeypatch, doc(date(2026, 12, 8))))["hours"] == 24
    assert data(shown(monkeypatch, doc(missing=80)))["hours"] == 24   # an hour of tomorrow without waves
    gap = doc()
    gap["waves"]["waters"][WATER]["h"][10] = None
    assert shown(monkeypatch, gap) == ""   # an hour of today without waves


def test_no_wind_is_said_and_never_drawn_as_calm(monkeypatch):
    html = shown(monkeypatch, doc(wind=False))
    assert "We could not read the wind." in html and "w" not in data(html) and "CC BY-SA" not in html


def test_the_tide_agrees_with_the_high_water_tile(monkeypatch):
    chosen = tide_gauge.pick(beach.AT)
    t = data(shown(monkeypatch))["tide"]
    assert (t is None) == (chosen is None or WATER not in tide_stream.read()["sites"])
    tenby = next(i for i in tide_stream.read()["sites"] if i == "ukl1403-38100")
    at, begin = (51.673, -4.699), c.midnight(NOW)
    got, pick = c.tide(tenby, at, begin), tide_gauge.pick(at)
    want = [int(x.timestamp()) for _, d in tide_gauge.times(pick["gauge"], pick["items"], date(2026, 12, 10)) for x in d["high"]]
    high = [x for x, kind in got["times"] if kind == "high"]
    assert high and set(high) <= set(want)
    if "low" in pick["items"]:
        for x in high:   # the curve is near its top at the time named
            assert got["shape"][round((x - begin) / 1800)] >= max(got["shape"]) - 25
    assert c.tide("not a tidal water", at, begin) is None


def test_low_water_that_did_not_pass_has_no_curve(monkeypatch):
    real = tide_gauge.pick((51.673, -4.699))
    monkeypatch.setattr(tide_gauge, "pick", lambda at: {**real, "items": ("high",)})
    t = c.tide("ukl1403-38100", (51.673, -4.699), c.midnight(NOW))
    assert t["shape"] is None and {k for _, k in t["times"]} == {"high"}


def test_a_failed_read_keeps_the_last_figures_and_never_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "cells", lambda: PLACES)
    cache, wind = tmp_path / "x.json", doc()["wind"]

    def down(*a):
        raise OSError("down")
    first = c.current(cache, NOW, store=store, wind=lambda *a: wind)
    assert first["waves"]["run"] == "2026-12-10" and first["note"] == ""
    again = c.current(cache, NOW, store=down, wind=down)
    assert again["waves"] == first["waves"] and again["wind"] == first["wind"] and "waves: OSError" in again["note"]
    assert c.current(tmp_path / "none.json", NOW, store=down, wind=down)["waves"] is None


def test_the_squares_are_uk_and_irish_waters_within_three_km():
    got = c.cells()
    assert len(got) == 850 and all(0 <= km <= 3 and 49 < lat < 61.5 and -11 < lon < 2.5 for lat, lon, km, *_ in got.values())
    assert all(len(v) == 5 and abs(v[3] - v[0]) < 0.04 and abs(v[4] - v[1]) < 0.07 for v in got.values())   # the beach, beside its square


def test_the_script_parses():
    node = shutil.which("node")
    if node:
        js = c.SCRIPT.removeprefix("<script>").removesuffix("</script>")
        subprocess.run([node, "-e", f"new Function({json.dumps(js)})"], check=True)


def test_the_sites_lists_get_each_days_highest_wave_by_date_and_only_while_on(monkeypatch):
    monkeypatch.setattr(c, "cells", lambda: PLACES)
    c.use(doc())
    assert c.daily(NOW) is None                                    # off
    monkeypatch.setenv(c.ENV, "1")
    got = c.daily(NOW)
    assert got["days"] == ["2026-12-10", "2026-12-11"] and set(got["waters"]) == set(PLACES)
    # The store's height is the hour of the run / 100 m, from 8 December at 00:00: 19:00 today is hour 67, tomorrow 91.
    assert got["waters"][WATER] == [0.7, 0.9]
    c.use(None)
    assert c.daily(NOW) is None


def test_the_days_highest_is_from_seven_to_seven_and_a_day_with_a_gap_has_none():
    begin = c.midnight(NOW)
    h = [9.0] * 7 + [0.5] * 12 + [0.8] + [9.0] * 4 + [1.0] * 24
    assert c.day_highest(h, begin) == [0.8, 1.0]
    h[30] = None
    assert c.day_highest(h, begin) == [0.8, None]


def test_nearby_beaches_keep_their_order_and_one_without_waves_is_left_out(monkeypatch):
    monkeypatch.setenv(c.ENV, "1")
    monkeypatch.setattr(c, "cells", lambda: PLACES)
    c.use(doc())
    near = [{"name": "Dry & Co", "id": "none", "said": "1 mile east"}, {"name": "Other", "id": "other", "said": "2 miles east"}]
    f = data(c.section(WATER, beach.AT, NOW, "england", near))
    assert f["near"] == [["Other", "other", "2 miles east", [0.7, 0.9]]] and f["high"] == [0.7, 0.9]


def test_the_page_and_the_app_keep_saved_waters_in_the_same_place():
    from dipcast import water_pages
    assert water_pages.SAVED_KEY in water_pages.SAVE_SCRIPT
    app = (Path(__file__).parents[1] / "src/dipcast/site/preview/app.js").read_text()
    assert f"const WATERS_KEY = '{water_pages.SAVED_KEY}';" in app


# --- the picture and its arrows (beach_pictures.py)
PIC = {"date": "2025-07-12", "scene": "S2", "tilt": 3.0, "at": [450, 320], "spots": [[200, 200], [430, 200], [660, 200]]}


def pictured(monkeypatch, **kw) -> str:
    monkeypatch.setattr(pics, "of", lambda water: PIC if water == WATER else None)
    return shown(monkeypatch, **kw)


def test_the_picture_says_its_date_and_credit_and_a_water_without_one_is_as_before(monkeypatch):
    html = pictured(monkeypatch)
    said = words(html)
    assert f'src="water/pictures/{WATER}.webp"' in html and 'loading="lazy"' in html and "left:50.0%;top:50.0%" in html
    assert "Picture from 12 Jul 2025, not today's sea." in said
    assert "contains modified Copernicus Sentinel data 2025." in " ".join(c.credits(WATER)) and "do not show rip currents" in said
    monkeypatch.undo()
    bare = shown(monkeypatch)
    assert "co-pic" not in bare and "Arrows on the picture" not in bare and data(bare)["pic"] is None


def test_the_marks_point_the_way_things_move(monkeypatch, tmp_path):
    """Wind and waves are given by where they come from, so their marks are turned round; the stream's is not. All are
    less the picture's tilt. Run in node with the page's own script."""
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    f = data(pictured(monkeypatch))
    f.update(f=[270] * 48, d=[180] * 48, h=[1.0] * 48, c=[0.8] * 48, b=[45] * 48)
    code = re.search(r"  const stream = .*?(?=\n  const gap)", c.SCRIPT, re.S).group(0)
    js = tmp_path / "a.js"
    js.write_text(f"const f = {json.dumps(f)}, box = {{}}, $ = () => box; let hour = 3; const from = [];\n{code}\npaint(); console.log(box.innerHTML);")
    out = subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout
    assert re.findall(r"rotate\((-?\d+)\)", out) == ["357", "447", "42"]   # north; east; north-east
    assert re.findall(r'co-tag[^"]*"[^>]*>([^<]+)<span>([^<]+)', out) == [("Waves", "1.0 m"), ("Wind", "12 mph"), ("Tide's stream", "0.8 mph")]
    js.write_text(js.read_text().replace("let hour = 3;", "let hour = 3; f.h[3] = 0; f.b[3] = null; f.w[3] = null;"))
    assert "rotate" not in subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout   # nothing known, nothing drawn


def test_the_stream_is_the_tiles_own_and_absent_where_the_tile_gives_none():
    doc, begin = tide_stream.read(), c.midnight(NOW)
    good = next(k for k, v in doc["sites"].items() if v["r2"] >= tide_stream.MIN_R2 and v["p95"] >= tide_stream.QUIET)
    got, (ms, to) = c.stream(good, begin, 48), tide_stream.stream(doc, doc["sites"][good], datetime.fromtimestamp(begin + 5 * 3600, UTC))
    assert got["c"][5] == round(ms * tide_stream.MPH, 1) and got["b"][5] == (None if ms < tide_stream.STILL else round(to))
    assert all(c.stream(k, begin, 48) is None for k, v in doc["sites"].items() if v["r2"] < tide_stream.MIN_R2 or v["p95"] < tide_stream.QUIET)
    assert c.stream("nowhere", begin, 48) is None


def archive(path: Path, files: dict[str, bytes]) -> str:
    with tarfile.open(path, "w") as tar:
        for name, raw in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_only_the_named_archive_of_pictures_is_unpacked_and_placed(tmp_path, monkeypatch):
    tar, out = tmp_path / "a.tar", tmp_path / "held"
    sha = archive(tar, {"a.webp": b"x", "b.webp": b"y"})
    with pytest.raises(ValueError, match="not the one"):
        pics.unpack(tar, out, "0" * 64)
    assert not out.exists() and pics.unpack(tar, out, sha) == 2
    for bad in ("../a.webp", "/a.webp", "a.html"):
        with pytest.raises(ValueError, match="not a picture"):
            pics.unpack(tar, out, archive(tar, {bad: b"x"}))
    monkeypatch.setattr(pics, "held", lambda: out)
    monkeypatch.setattr(pics, "table", lambda: {"sha256": sha, "waters": {"a": PIC, "gone": PIC}})
    assert pics.place(tmp_path / "site") == 1 and pics.of("a") == PIC and pics.of("gone") is None
    assert (tmp_path / "site" / "water" / "pictures" / "a.webp").read_bytes() == b"x"
    monkeypatch.setattr(pics, "table", lambda: {"sha256": "newer", "waters": {"a": PIC}})
    assert pics.place(tmp_path / "site") == 0 and pics.of("a") is None


def test_every_picture_on_file_is_a_sea_waters_and_its_marks_are_inside_it():
    doc, squares = pics.table(), c.cells()
    assert len(doc["waters"]) > 800 and set(doc["waters"]) <= set(squares) and re.fullmatch("[0-9a-f]{64}", doc["sha256"])
    for k, p in doc["waters"].items():
        assert 1 <= len(p["spots"]) <= 3 and abs(p["tilt"]) < 6 and date.fromisoformat(p["date"]).month in range(4, 10), k
        assert all(0 <= x <= pics.W and 0 <= y <= pics.H for x, y in [p["at"], *p["spots"]]), k


# --- the weather by the hour, six days ahead
def weather_doc() -> dict:
    d, n = doc(), c.WEATHER_HOURS
    d["wind"]["run"] = "2026-12-10T18:00Z"
    for v in d["wind"]["waters"].values():
        v.update(w=[12] * n, f=[268] * n, g=[21] * n, a=[8.4] * n, c=[60] * n, u=[0.2] * 40 + [None] * (n - 40), r=[0.1] * n)
    return d


def test_the_weather_file_is_what_hours_js_reads_and_its_wind_is_the_sections(monkeypatch, tmp_path):
    assert c.weather(WATER) == "" and c.write_weather(tmp_path / "w", NOW) == 0   # off
    html = shown(monkeypatch, weather_doc())
    assert c.write_weather(tmp_path / "w", NOW) == 2
    f = json.loads((tmp_path / "w" / f"{WATER}.json").read_text())
    assert f["schema"] == "swimsignal.hourly-weather" and f["hours"] == 144 and f["start"] == "2026-12-10T00:00Z"
    assert round(f["hourly"]["wind"][5] * 0.621371) == data(html)["w"][5] == 12 and f["hourly"]["uv"][60] is None
    assert len(f["light"]) == 7 and "Crown copyright" in f["credit"]
    assert f'data-weather="{WATER}"' in c.weather(WATER) and c.weather("nowhere") == ""
    c.use(doc())   # a kept answer from before the weather was read
    assert c.weather(WATER) == "" and c.write_weather(tmp_path / "w", NOW) == 0 and not (tmp_path / "w").exists()


def test_the_wind_is_at_the_sea_and_the_air_at_the_beach(monkeypatch):
    asked = {}

    class Bucket:
        def meta(self, model):
            return {"chunk_time_length": 79, "last_run_initialisation_time": 0}

    def read(bucket, jobs, workers, hours):
        asked.update(jobs)
        out = {k: np.full((len(j[2]), hours), 5.0) for k, j in jobs.items()}
        for k in ("w", "f", "g", "a", "c", "u", "r"):
            out[k][:, 60:] = np.nan
        return out
    monkeypatch.setattr(c.hourly, "read", read)
    d = c.read_wind({"x": (50.0, -5.5, 50.2, -5.3)}, NOW, c.midnight(NOW), Bucket())
    assert asked["w"][2] == [c.hourly.grid_cell(50.0, -5.5)] and asked["a"][2] == [c.hourly.grid_cell(50.2, -5.3)]
    assert asked["r"][3] == asked["a"][3] + 1 and "g_u" not in asked   # rain is the hour after
    v = d["waters"]["x"]
    assert d["coarse_from"] == 60 and v["w"][0] == v["w"][100] == 11 and v["a"][100] == 5.0 and v["u"][59] == 5.0 and v["u"][60] is None


def test_the_weather_by_the_hour_follows_the_water_quality(monkeypatch):
    # It was below the wildlife, the last thing before the visitors' notes (docs/DESIGN.md, 29 December 2026).
    shown(monkeypatch)
    monkeypatch.setattr(c, "weather", lambda water: c.WEATHER.format(water=water))
    html = beach.page()
    at = [html.index(x) for x in ('id="quality"', 'id="weather"', 'id="in-the-water"', 'id="today-slot"', ">Sources</h2>", 'class="wt-credits"')]
    assert at == sorted(at) and html.count('id="weather"') == 1
