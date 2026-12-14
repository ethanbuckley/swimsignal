"""docs/COASTAL-C4-PLUME-STATEMENT-2026-12.md: spill water followed on the tide's stream, fading with T90."""

import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "coastal_c1"))
sys.path.insert(0, str(ROOT / "src"))
import sea_plume as sp  # noqa: E402


def sea(ny=60, nx=40, east=0.0, north=0.0, land_cols=()):
    """A field of squares from (50, -3) with a steady current; land columns have none."""
    cu = np.zeros((ny, nx, sp.NB), np.float32)
    cv = np.zeros_like(cu)
    cu[..., 0], cv[..., 0] = east, north
    wet = np.ones((ny, nx), bool)
    for j in land_cols:
        wet[:, j] = False
        cu[:, j], cv[:, j] = 0, 0
    return sp.Field(cu, cv, wet, 50.0, -3.0, sp.DLAT, sp.DLON)


def one(field, rel_hours, q_hour, q_lat, q_lon, **kw):
    rel = pd.DataFrame({"hour": rel_hours, "lat": 50.3, "lon": -2.7, "weight": 1.0, "src": 0})
    qry = pd.DataFrame({"hour": [q_hour], "lat": [q_lat], "lon": [q_lon], "srcs": [{0}]})
    kw.setdefault("diffusion", 0.0)
    return sp.simulate(field, rel, qry, **kw)[0]


def east_of(lat, lon, km_east):
    return lon + km_east / (111.2 * math.cos(math.radians(lat)))


def test_water_carried_to_the_beach_arrives_faded_by_t90():
    f = sea(east=0.5)                                # 1.8 km an hour east
    got = one(f, [0], 10, 50.3, east_of(50.3, -2.7, 18.0))
    assert got[0] == pytest.approx(10 ** (-10 / sp.T90_H), rel=1e-6)


def test_water_carried_away_does_not_arrive():
    f = sea(east=0.5)
    assert one(f, [0], 10, 50.3, east_of(50.3, -2.7, -18.0))[0] == 0
    assert one(f, [0], 10, 50.3, -2.7)[0] == 0, "18 km gone by the sample's hour"


def test_only_the_window_before_the_sample_counts():
    f = sea()                                        # still water at the release point
    assert one(f, [0], 0, 50.3, -2.7)[0] == 0, "a spill in the sample's own hour is after the sample"
    assert one(f, [0], sp.WINDOW_H, 50.3, -2.7)[0] == pytest.approx(10 ** (-sp.WINDOW_H / sp.T90_H))
    assert one(f, [0], sp.WINDOW_H + 1, 50.3, -2.7)[0] == 0
    two = one(f, [0, 5], 10, 50.3, -2.7, t90s=(sp.T90_H, 11.5))
    assert two[0] == pytest.approx(10 ** (-10 / 24) + 10 ** (-5 / 24))
    assert two[1] == pytest.approx(10 ** (-10 / 11.5) + 10 ** (-5 / 11.5))


def test_land_stops_the_water():
    f = sea(east=0.5, land_cols=(25,))               # a wall east of the release point
    rel = pd.DataFrame({"hour": [0], "lat": 50.3, "lon": -2.7, "weight": 1.0, "src": 0})
    beyond = -3.0 + 27 * sp.DLON
    qry = pd.DataFrame({"hour": [20], "lat": [50.3], "lon": [beyond], "srcs": [{0}]})
    assert sp.simulate(f, rel, qry, diffusion=0.0)[0, 0] == 0
    lat, lon = np.array([50.3]), np.array([-3.0 + 24.4 * sp.DLON])
    for _ in range(20):
        lat, lon = sp.step(f, lat, lon, 0.0, 900.0, 0.0, None)
    assert lon[0] < -3.0 + 24.5 * sp.DLON


def test_a_query_counts_only_its_own_outfalls():
    f = sea()
    rel = pd.DataFrame({"hour": [0, 0], "lat": 50.3, "lon": -2.7, "weight": [1.0, 0.5], "src": [0, 1]})
    qry = pd.DataFrame({"hour": [4, 4], "lat": [50.3, 50.3], "lon": [-2.7, -2.7], "srcs": [{0}, {1}]})
    got = sp.simulate(f, rel, qry, diffusion=0.0)[:, 0]
    assert got == pytest.approx([10 ** (-4 / 24), 0.5 * 10 ** (-4 / 24)])


def test_spilling_shares_by_hour():
    ev = pd.DataFrame({"id": ["a", "a"], "start": pd.to_datetime(["2024-01-01 10:30", "2024-01-01 12:00"], utc=True),
                       "end": pd.to_datetime(["2024-01-01 12:15", "2024-01-01 12:30"], utc=True)})
    s = sp.spilling_hours(ev)
    assert s["hour"].tolist() == [10, 11, 12]
    assert s["share"].tolist() == pytest.approx([0.5, 1.0, 0.5]), "overlapping events never make more than the hour"


def test_the_fit_recovers_a_known_tide():
    t = np.arange(np.datetime64("2025-05-01T00"), np.datetime64("2025-08-01T00"), np.timedelta64(1, "h"))
    h = (t - sp.T0).astype("timedelta64[s]").astype(float) / 3600
    w = np.deg2rad(sp.SPEEDS["M2"]) * h
    u = 0.02 + 0.6 * np.cos(w) - 0.2 * np.sin(w)
    a, _ = sp.fit_squares(t, u[:, None], u[:, None])
    assert a[:3, 0] == pytest.approx([0.02, 0.6, -0.2], abs=1e-6)


def test_the_basis_matches_the_shipped_tide_stream():
    """The same waves and phases as src/dipcast/tide_stream.py, so the beach pages and this model agree."""
    from dipcast import tide_stream
    doc = tide_stream.read()
    if not doc.get("sites"):
        pytest.skip("no tide_streams.json")
    assert doc["t0"] == "2024-01-01T00:00:00" and list(doc["waves"]) == list(sp.SPEEDS)
    fit = next(iter(doc["sites"].values()))
    at = datetime(2026, 7, 3, 14, 20, tzinfo=UTC)
    b = sp.basis(sp.hours_since_t0([at]))[0]
    speed, bearing = tide_stream.stream(doc, fit, at)
    u, v = b @ np.array(fit["u"]), b @ np.array(fit["v"])
    assert math.hypot(u, v) == pytest.approx(speed, abs=1e-9)


def test_nearest_sea_square_and_counted_outfalls():
    f = sea(land_cols=range(0, 20))                  # land west of column 20
    edge = -3.0 + 20 * sp.DLON
    got = f.nearest_wet(50.3, edge - 0.5 * sp.DLON, 3.0)
    assert got is not None and got[1] == pytest.approx(edge) and got[2] < 1.2
    assert f.nearest_wet(50.3, -3.0 + 5 * sp.DLON, 3.0) is None, "inland, no sea square within 3 km"
    pos = pd.DataFrame({"id": ["coast", "inland", "far"], "lat": [50.3, 50.3, 50.3],
                        "lon": [edge - 0.4 * sp.DLON, -3.0 + 5 * sp.DLON, edge + 0.6]})
    beaches = pd.DataFrame({"site_id": ["b"], "lat": [50.31], "lon": [edge]})
    assert sp.counted_outfalls(f, pos, beaches)["id"].tolist() == ["coast"]


def test_the_straight_line_comparator():
    spill = pd.DataFrame({"id": ["a", "a", "b"], "hour": [10, 30, 10], "share": [1.0, 0.5, 1.0]})
    outf = pd.DataFrame({"id": ["a", "b"], "lat": [50.0, 50.2], "lon": [-3.0, -3.0]})
    qry = pd.DataFrame({"hour": [40], "site_lat": [50.01], "site_lon": [-3.0]})
    assert sp.straight_line(spill, outf, qry)[0] == pytest.approx(10 ** (-30 / 24) + 0.5 * 10 ** (-10 / 24))
