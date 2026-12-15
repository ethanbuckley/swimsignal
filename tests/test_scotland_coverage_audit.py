"""The Scotland coverage audit's river systems and counting helpers (scripts/scotland_coverage_audit.py)."""

from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import LineString

from dipcast.network.rivers import RiverNetwork

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import scotland_coverage_audit as sca  # noqa: E402


def _net(links: list[tuple]) -> RiverNetwork:
    """links: (id, name, form, start node, end node, [(x, y), ...]), all in flow direction."""
    gdf = gpd.GeoDataFrame(
        [{"id": i, "flow_direction": "in direction", "form": f, "fictitious": f == "lake",
          "watercourse_name": n, "watercourse_name_alternative": None, "start_node": s, "end_node": e,
          "geometry": LineString(xy)} for i, n, f, s, e, xy in links], crs=27700)
    return RiverNetwork.from_links(gdf, fix=False)


# Two rivers, each to its own sea mouth, with a canal between them; and a tributary on the first.
LINKS = [
    ("a1", "River Alpha", "inlandRiver", "A0", "A1", [(0, 0), (0, 5000)]),
    ("a2", "River Alpha", "inlandRiver", "A1", "A2", [(0, 5000), (0, 10000)]),
    ("a3", "Alpha Estuary", "tidalRiver", "A2", "A3", [(0, 10000), (0, 10500)]),
    ("t1", "Small Burn", "inlandRiver", "T0", "A1", [(2000, 4000), (0, 5000)]),
    ("b1", "River Beta", "inlandRiver", "B0", "B1", [(50000, 0), (50000, 8000)]),
    ("c1", "Union Canal", "canal", "A1", "B0", [(0, 5000), (50000, 0)]),
]


def test_a_canal_does_not_join_two_rivers_into_one_system():
    net = _net(LINKS)
    node_sys, names = sca.river_systems(net)
    assert node_sys["A0"] == node_sys["T0"] == node_sys["A3"]
    assert node_sys["B1"] == node_sys["B0"] != node_sys["A0"]
    assert len(set(node_sys.values())) == 2


def test_a_system_is_named_after_its_longest_watercourse_not_its_estuary_link():
    net = _net(LINKS)
    node_sys, names = sca.river_systems(net)
    assert names[node_sys["A0"]] == "River Alpha"
    assert names[node_sys["B0"]] == "River Beta"
    assert round(net._system_km[node_sys["A0"]], 2) == round((5000 + 5000 + 500 + (2000**2 + 1000**2) ** 0.5) / 1000, 2)


def test_link_system_maps_links_and_leaves_missing_ones_empty():
    net = _net(LINKS)
    node_sys, _ = sca.river_systems(net)
    out = sca.link_system(net, node_sys, pd.Series(["t1", "b1", None, "nope"]))
    assert out.iloc[0] == node_sys["A0"] and out.iloc[1] == node_sys["B0"]
    assert pd.isna(out.iloc[2]) and pd.isna(out.iloc[3])


def test_spill_days_count_one_day_per_overflow_and_split_by_season():
    ev = pd.DataFrame({"site_id": ["x", "x", "x", "y"],
                       "event_start": pd.to_datetime(["2024-06-01 01:00", "2024-06-01 20:00", "2024-11-02 03:00",
                                                      "2024-06-01 05:00"], utc=True)})
    d = sca.spill_days(ev)
    assert len(d) == 3
    assert d.groupby("season").size().to_dict() == {"may_sep": 2, "oct_apr": 1}


def test_history_counts_years_with_events_or_none_but_not_missing_data():
    y = pd.DataFrame({"site_id": ["x", "x", "x", "y"], "year": [2023, 2024, 2025, 2025],
                      "status": ["events", "no events", "no data", "no data"]})
    h = sca.overflow_history(y).set_index("site_id")
    assert h.loc["x", "record_years"] == 2 and h.loc["x", "last_year"] == 2024
    assert "y" not in h.index


def test_the_committed_sepa_snapshots_parse_with_the_counts_the_report_gives():
    root = Path(__file__).resolve().parents[1] / "data" / "raw" / "scotland_audit"
    bw = sca.sepa_bathing_waters(root / "sepa_bathing_waters_2026-12-15.psv")
    assert len(bw) == 90 and bw["location"].is_unique
    assert bw["rating"].value_counts().to_dict() == {"Excellent": 44, "Good": 30, "Sufficient": 12, "Poor": 4}
    lv = sca.sepa_level_stations(root / "sepa_level_15min_2026-12-15.psv", "2026-12-15")
    assert len(lv) == 394 and lv["station_no"].is_unique and int(lv["current"].sum()) == 349
    assert set(sca.ANCHORS.values()) <= set(lv["station_no"])
