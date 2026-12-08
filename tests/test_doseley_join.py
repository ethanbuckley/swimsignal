"""Doseley - Holywell Lane CSO (SVT00785) counts at River Severn at Ironbridge (docs/BATHING-WATER-TAGS-AUDIT-2026-12.md).

Its live and annual-return position, SJ 67840 05800, is 513 m from the nearest OS Open Rivers link: the downstream end of
an unnamed 1.3 km reach that has no outlet, so the trace never reached it and it was counted at no spot. The checked join
in data/raw/overflow_joins.csv puts it on the unnamed stream its brook runs into, which flows west through pools into
Loamhole Brook and meets the Severn at the head of the Ironbridge pin's link.

The eight links below are OS Open Rivers' own, simplified to 3 m and rounded to the metre, with their real ids (first
eight characters) and nodes. On the real network (8 Dec 2026) the join puts the overflow 3.2 km above the pin, weight
0.077 and travel time 4.5 h at 0.2 m/s, and no other listed spot within 80 km changes."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import LineString

from dipcast import config, overflows
from dipcast.model import transport
from dipcast.network.rivers import RiverNetwork

ROOT = Path(__file__).resolve().parents[1]
LIVE = (52.648973, -2.476787)          # SJ 67840 05800: live feed and annual return
IRONBRIDGE = (52.62933, -2.49179)      # the bathing water's sampling point (spots.json)

# (id, form, name, alternative name, start node, end node, points in flow direction)
LINKS = [
    ("2F5FD0AC", "inlandRiver", None, None, "336A4392", "C8DD3A81",          # the reach with no outlet
     [(366923, 307193), (367088, 307096), (367161, 307092), (367199, 307048), (367249, 307042), (367447, 306212),
      (367501, 306205), (367538, 306215)]),
    ("12C88620", "inlandRiver", None, None, "9AEAB4E0", "DDE789B8",          # the stream the brook runs into
     [(368416, 305229), (368391, 305173), (368374, 305165), (368333, 305165), (368251, 305136), (367978, 305115),
      (367959, 305129), (367931, 305105), (367874, 305112), (367779, 305047), (367759, 305015), (367432, 304955),
      (367317, 304900)]),
    ("1E486379", "lake", None, None, "DDE789B8", "44F7BE57", [(367317, 304900), (367256, 304943), (367168, 304957)]),
    ("4D5070DB", "inlandRiver", None, None, "44F7BE57", "B3C07A6F", [(367168, 304957), (367066, 304992), (366840, 304939)]),
    ("65432DC4", "lake", None, None, "B3C07A6F", "2DEE8745", [(366840, 304939), (366782, 304919)]),
    ("B315D2A5", "lake", "Loamhole Brook", None, "2DEE8745", "0AF7E858", [(366782, 304919), (366737, 304901)]),
    ("C7B0D00E", "inlandRiver", "Loamhole Brook", None, "0AF7E858", "C7F7E736",
     [(366737, 304901), (366713, 304745), (366733, 304604), (366869, 304276), (366858, 304228), (366918, 304166),
      (366881, 304083), (366849, 304090), (366726, 303932), (366705, 303871), (366712, 303839), (366685, 303767),
      (366650, 303764), (366597, 303689), (366585, 303627)]),
    ("4F9A546C", "inlandRiver", "Afon Hafren", "River Severn", "C7F7E736", "664D44CB",   # the pin's link
     [(366585, 303627), (366724, 303581), (366805, 303594), (366840, 303586), (366984, 303532), (367118, 303432),
      (367244, 303385), (367463, 303349), (367523, 303326), (367854, 303303), (367998, 303314), (368083, 303304),
      (368241, 303227), (368371, 303187), (368511, 303115), (368676, 303076), (368776, 303023), (368854, 302941),
      (368910, 302906), (369036, 302867), (369193, 302766), (369411, 302513)]),
]


@pytest.fixture
def gorge(monkeypatch) -> RiverNetwork:
    gdf = gpd.GeoDataFrame([{"id": i, "flow_direction": "in direction", "form": f, "fictitious": False,
                             "watercourse_name": n, "watercourse_name_alternative": alt, "start_node": s, "end_node": e,
                             "geometry": LineString(xy)} for i, f, n, alt, s, e, xy in LINKS], crs=27700)
    monkeypatch.setattr(transport, "_lakes", lambda: gpd.GeoDataFrame({"wb_id": [], "lake_name": [], "area_km2": []},
                                                                     geometry=[], crs=27700))
    monkeypatch.setattr(transport, "_lake_polygon_at", lambda x, y: None)
    return RiverNetwork.from_links(gdf)


def _placed(net: RiverNetwork, joins: Path | None) -> pd.DataFrame:
    """The build's own steps for the row: the joins file, then the snap (overflows.build_overflows)."""
    df = pd.DataFrame({"site_id": ["SVT00785"], "lat": [LIVE[0]], "lon": [LIVE[1]], "position_source": ["live"],
                       "has_live": [True], "status": [0]})
    if joins is not None:
        df = overflows.apply_joins(df, joins)
    snap = net.snap_many(df["lon"].to_numpy(), df["lat"].to_numpy(), max_m=config.SNAP_MAX_M)
    df["link_id"], df["frac"], df["snap_dist_m"] = snap["link_id"].to_numpy(), snap["frac"].to_numpy(), snap["dist_m"].to_numpy()
    df["start_node"] = net.links.loc[df["link_id"], "start_node"].to_numpy()
    df["link_length"] = net.links.loc[df["link_id"], "length"].to_numpy()
    return df


def _ironbridge(net: RiverNetwork):
    return transport.locate_pin(net, IRONBRIDGE[1], IRONBRIDGE[0], *transport.spot_hints("river", "River Severn"),
                                name="River Severn at Ironbridge")


def test_without_the_join_it_sits_on_the_dead_end_and_ironbridge_does_not_count_it(gorge):
    ov = _placed(gorge, None)
    assert ov.loc[0, "link_id"] == "2F5FD0AC" and 500 < ov.loc[0, "snap_dist_m"] < 530
    pin = _ironbridge(gorge)
    assert pin.trace_node == "C7F7E736"
    assert transport.upstream_overflows(gorge, pin, ov, velocity_ms=0.2).empty


def test_the_checked_join_puts_it_on_the_stream_and_ironbridge_counts_it(gorge):
    ov = _placed(gorge, ROOT / "data" / "raw" / "overflow_joins.csv")
    assert ov.loc[0, "position_source"] == "join"
    assert ov.loc[0, "link_id"] == "12C88620" and ov.loc[0, "snap_dist_m"] < 1
    up = transport.upstream_overflows(gorge, _ironbridge(gorge), ov, velocity_ms=0.2)
    assert list(up["site_id"]) == ["SVT00785"]
    assert 3000 < up.iloc[0]["distance_m"] < 3400   # 3.2 km on the real network
