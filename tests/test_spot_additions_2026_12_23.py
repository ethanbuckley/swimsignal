"""The two Lake District spots listed on 23 Dec 2026 (docs/SPOT-ADDITIONS-2026-12-23.md): Beech Hill on Windermere and
High Dam above Finsthwaite. Their pins are on open-data water, not OpenStreetMap positions, they are not beside a
listed spot, and their pages say permission has not been confirmed. Network-free."""

from __future__ import annotations

import math
from pathlib import Path

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from dipcast.access import DEC23_CHECKED, DEC23_SPOTS, attach_access
from dipcast.network.rivers import lonlat_to_bng

ROOT = Path(__file__).resolve().parents[1]


def _spots() -> pd.DataFrame:
    return pd.read_csv(ROOT / "spots.csv").fillna("").set_index("id")


def _at(spots: pd.DataFrame, sid: str) -> tuple[float, float]:
    return lonlat_to_bng(float(spots.loc[sid, "lon"]), float(spots.loc[sid, "lat"]))


def test_both_are_curated_lake_spots_and_not_in_the_openstreetmap_file():
    spots = _spots()
    for sid in DEC23_SPOTS:
        assert tuple(spots.loc[sid, ["kind", "source", "area"]]) == ("lake", "curated", "Cumbria and the Lake District")
    assert not set(pd.read_csv(ROOT / "spots-osm.csv")["id"]) & DEC23_SPOTS


def test_beech_hill_is_in_windermeres_south_basin_and_over_1_km_from_the_listed_spots():
    spots = _spots()
    here = _at(spots, "windermere-beech-hill")
    lakes = gpd.read_parquet(ROOT / "data" / "processed" / "lakes.parquet").set_index("wb_id")
    basin = lakes.loc["GB31247008", "geometry"]
    assert basin.contains(Point(*here)) and basin.boundary.distance(Point(*here)) < 30
    others = [i for i in spots.index if i.startswith("bw-ukd1203-")]
    assert len(others) == 4 and min(math.dist(here, _at(spots, i)) for i in others) > 1000


def test_high_dam_is_on_its_os_open_rivers_lake_link():
    # OS Open Rivers link F9F9E5B4-614D-4B97-A724-799FACD72911, form "lake": its point 336250, 488651.
    assert math.dist(_at(_spots(), "high-dam"), (336250, 488651)) < 5


def test_their_pages_say_permission_has_not_been_confirmed():
    spots = [{"id": i, "source": "curated"} for i in sorted(DEC23_SPOTS)]
    assert attach_access(spots) == 2
    for s in spots:
        a = s["access"]
        assert a["status"] == "unconfirmed" and a["checked_at"] == DEC23_CHECKED
        assert "not been confirmed" in a["text"] and "lakedistrict.gov.uk" in a["url"]
    notes = {s["id"]: s["access"]["text"] for s in spots}
    assert "does not cover bathing" in notes["high-dam"] and "check the depth" in notes["windermere-beech-hill"]
