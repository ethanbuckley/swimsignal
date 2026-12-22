"""The shapes behind the lake wind map (scripts/wind_exposure, docs/SWIM-WEATHER-2026-12.md) and the saved files of
the swimming-weather prototype. No request is made and no download is needed."""

import base64
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest
import shapely

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from wind_exposure import forecast  # noqa: E402
from wind_exposure import geometry as G  # noqa: E402

DATA = ROOT / "prototypes" / "swim-weather-2026-12" / "data"
N, E, S, W = (int(np.flatnonzero(d == G.DIRS)[0]) for d in (0, 90, 180, 270))


def rays(outline, *xy):
    return G.ray_fetch(G.water_grid(outline), [p[0] for p in xy], [p[1] for p in xy])


def test_direction_is_where_the_wind_comes_from():
    """A lake 4 km long, west to east. At its east end a west wind has crossed the whole lake; an east wind, none."""
    r = rays(shapely.box(0, 0, 4000, 1000), (3950, 500))[0]
    assert r[W] == pytest.approx(3950, abs=20)
    assert r[E] <= 50
    assert r[N] == pytest.approx(500, abs=20) and r[S] == pytest.approx(500, abs=20)


def test_an_island_ends_the_open_water():
    lake = shapely.box(0, 0, 4000, 1000).difference(shapely.box(2000, 400, 2200, 600))
    r = rays(lake, (3950, 500), (3950, 900))
    assert r[0][W] == pytest.approx(1750, abs=20)
    assert r[1][W] == pytest.approx(3950, abs=20)


def test_the_shown_distance_is_near_the_plain_one_on_a_long_lake():
    r = rays(shapely.box(0, 0, 8000, 1000), (7900, 500))
    assert 2000 < G.effective_fetch(r)[0][W] < 5000      # the engineers' fan is cut short by the sides
    assert G.water_upwind(r)[0][W] > G.effective_fetch(r)[0][W]


def test_the_fans_leave_a_round_lake_alone():
    r = np.full((1, len(G.DIRS)), 1000.0)
    assert G.water_upwind(r) == pytest.approx(r)
    assert np.ptp(G.effective_fetch(r)) == pytest.approx(0)


def test_a_wall_to_the_west_stands_above_the_horizon_only_from_the_west():
    z = np.zeros((130, 130), dtype=np.float32)
    z[:, :10] = 102.0                                     # 100 m above the eye, its near edge 1,000 m from the point
    angle = G.hill_angle(G.Grid(z, 0, 0, 50.0), [1500], [3250], 0.0)[0]
    assert angle[W] == pytest.approx(np.degrees(np.arctan(100 / 1000)), abs=0.4)
    assert angle[E] == 0


def test_land_below_the_lake_or_unknown_counts_as_none():
    z = np.full((130, 130), -50, dtype=np.float32)
    z[:, 100:] = np.nan
    assert not G.hill_angle(G.Grid(z, 0, 0, 50.0), [3250], [3250], 0.0).any()


def test_the_forecast_cell_is_the_one_the_place_is_in():
    x, y = forecast._LAEA.transform(-2.5, 54.9)
    assert (x, y) == pytest.approx((0, 0), abs=1e-6)
    assert forecast.grid_cell(54.9, -2.5) == (518, 579)
    r, c = forecast.grid_cell(54.386, -2.927)
    assert r < 518 and c < 579                            # Windermere lies south and west of the grid's centre
    with pytest.raises(ValueError):
        forecast.grid_cell(40.0, -2.5)


def test_wave_direction_is_turned_to_where_the_waves_come_from(monkeypatch):
    monkeypatch.setattr(forecast.tide_gauge, "pick", lambda at: None)
    monkeypatch.setattr(forecast.sea_temp, "attach", lambda rows, now: None)
    got = {f"w_{k}": np.array([[90.0, np.nan]]) for k in forecast.WAVE_VARS}
    out = forecast.marine({"id": "x", "lat": 51, "lon": -4}, got, 0, 10.0, None, None)
    assert out["waves"]["from"] == [270, None]
    assert got["w_from"][0][0] == 90


def test_all_figures_of_an_hour_come_from_one_model():
    nan, n = np.nan, 6
    near = {k: np.arange(n, dtype=float)[None] for k in (*forecast.NOW_VARS, *forecast.AFTER_VARS)}
    near["gust"] = np.array([[1, 1, 1, nan, 1, 1.0]])            # one figure missing at hour 3 sends every figure to the later model
    got = {**near, **{f"g_{k}": np.full((1, n), 9.0) for k in near if k != "uv"}}
    assert forecast.join(got) == 3
    assert got["wind"].tolist() == [[0, 1, 2, 9, 9, 9]] and got["rain"].tolist() == [[0, 1, 2, 9, 9, 9]]
    assert np.isnan(got["uv"][0, 3:]).all() and got["uv"][0, 2] == 2


def test_a_monitor_with_no_reading_is_counted_apart():
    row = {"site_id": "A", "site_name": "A", "distance_km": 1, "status": 0, "data_state": "live", "latest_event_end": "2026-12-21T10:00:00+00:00"}
    up = [row, {**row, "site_id": "B", "site_name": "B", "data_state": "offline", "status": 1}, {**row, "site_id": "C", "site_name": "C", "status": 1},
          {**row, "site_id": "D", "site_name": "D", "latest_event_end": "2026-12-18T10:00:00+00:00"}]
    r = forecast.reported(up, {"C": {"latest_event_start": "2026-12-21T09:00:00+00:00"}}, "2026-12-21T21:00:00+00:00")
    assert (r["overflows"], r["reading"]) == (4, 3)
    assert [(x["name"], x["end"] is None) for x in r["list"]] == [("C", True), ("A", False)]


def test_an_unread_official_list_is_never_said_to_be_empty():
    assert forecast.official({"classification": {"url": "https://x"}, "official": None}) == {"state": "unread", "link": "https://x"}
    assert forecast.official({}) is None


def lakes():
    return [json.loads((DATA / f"{x['id']}.json").read_text()) for x in json.loads((DATA / "lakes.json").read_text())]


@pytest.mark.parametrize("lake", lakes(), ids=lambda x: x["id"])
def test_a_saved_lake_has_a_figure_for_every_point_and_direction(lake):
    n = (len(lake["points"]) + len(lake["spots"])) * 360 // lake["every_deg"]
    assert len(base64.b64decode(lake["fetch"])) == len(base64.b64decode(lake["hill"])) == n
    assert (DATA / f"{lake['id']}.webp").stat().st_size < 60_000


def test_the_first_four_lakes_asked_for_are_there():
    assert {"windermere", "coniston", "ullswater"} <= {x["id"] for x in lakes()} and len(lakes()) >= 6


def test_every_hour_of_the_saved_forecast_is_a_figure_or_none():
    d = json.loads((DATA / "forecast.json").read_text())
    for p in d["places"]:
        for name, v in p["hourly"].items():
            assert len(v) == d["hours"], (p["id"], name)
        assert all(x is None or 0 <= x <= 360 for x in p["hourly"]["from"])
        assert all(g is None or w is None or g >= 0 <= w for g, w in zip(p["hourly"]["gust"], p["hourly"]["wind"], strict=True))
    assert 48 <= d["coarse_from"] < d["hours"]
    assert set(d["lakes"]) == {x["id"] for x in lakes()}


def test_no_part_of_the_prototype_gives_a_verdict_on_a_swim():
    """The only uses of these words are the lines that deny them."""
    denied = ["nothing here says a place is safe", "Little water upwind does not mean shelter or safety", "a shelter figure"]
    for f in ("index.html", "swim-hours.js", "lake-wind.js"):
        text = (DATA.parent / f).read_text()
        for d in denied:
            text = text.replace(d, "")
        found = re.findall(r"\b(?:safe\w*|shelter\w*|good to swim|ideal|perfect|calm\w*|rough|dangerous)\b", text, re.I)
        assert not found, (f, found)


SITE_LAKES = sorted((ROOT / "src/dipcast/site/preview/lakes").glob("*.json"))


@pytest.mark.parametrize("path", SITE_LAKES, ids=lambda p: p.stem)
def test_a_lake_on_the_site_is_whole_and_its_places_are_listed(path):
    """The site's own files (docs/LAKE-WIND-MAP-2026-12.md): a figure for every point and direction, every place in the spot lists."""
    from wind_exposure import build
    lake = json.loads(path.read_text())
    n = (len(lake["points"]) + len(lake["spots"])) * 360 // lake["every_deg"]
    assert len(base64.b64decode(lake["fetch"])) == len(base64.b64decode(lake["hill"])) == n
    assert path.with_suffix(".webp").stat().st_size < 60_000 and path.stat().st_size < 120_000
    listed = "".join((ROOT / f).read_text() for f in ("spots.csv", "spots-osm.csv"))
    assert lake["spots"] and all(f"\n{s['id']}," in listed for s in lake["spots"])
    assert lake["name"] == build.LAKES[path.stem][0] and "Environment Agency" in lake["credit"] and "OS data" in lake["credit"]


def test_every_lake_the_builder_knows_is_on_the_site():
    from wind_exposure import build
    assert {p.stem for p in SITE_LAKES} == set(build.LAKES)
