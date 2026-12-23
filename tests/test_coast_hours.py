"""Waves and wind by the hour on UK sea waters' pages (src/dipcast/coast_hours.py, docs/COAST-HOURS-2026-12.md)."""

import json
import re
import shutil
import subprocess
from datetime import UTC, date, datetime
from html import unescape
from pathlib import Path

import numpy as np
import pytest

import test_water_tiles as beach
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
    assert "SwimSignal makes no pollution forecast for this water." in said and "makes no forecast for this water" not in said
    assert "check the official page and the signs at the water before you swim" in said
    assert c.STYLE in html and c.SCRIPT in html and water_tiles.SCRIPT in html


def test_the_words_hold_without_the_script_and_say_what_the_figures_are(monkeypatch):
    html = shown(monkeypatch)
    said = words(html)
    assert "Predicted" in said and "Thu 10 Dec, 23:00" in said and "Waves about 0.7 m" in said
    assert "Wind 12 mph from the west, gusts to 21 mph." in said
    assert "In open water, less than 1 km from the beach." in said and "do not say if it is safe to swim" in said
    assert "90 days in 100 for today and 86 for tomorrow" in said and "Weymouth Bay" in said
    assert c.DOI in html and "Crown copyright" in said and "CC BY-SA 4.0" in said and "https://open-meteo.com/" in html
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
    assert len(got) == 850 and all(0 <= km <= 3 and 49 < lat < 61.5 and -11 < lon < 2.5 for lat, lon, km in got.values())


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
