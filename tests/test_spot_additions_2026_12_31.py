"""The York spots listed on 31 Dec 2026 (docs/SPOT-ADDITIONS-2026-12-31.md): the Ouse at Blue Bridge and at Clifton
Ings. Their pins are on open-data water, and their pages say permission has not been confirmed. Network-free."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from dipcast.access import DEC31_CHECKED, DEC31_SPOTS, attach_access
from dipcast.network.rivers import lonlat_to_bng

ROOT = Path(__file__).resolve().parents[1]
SID = "ouse-york-blue-bridge"


def test_it_is_a_curated_river_spot_just_below_the_foss():
    spot = pd.read_csv(ROOT / "spots.csv").fillna("").set_index("id").loc[SID]
    assert tuple(spot[["kind", "river", "source", "area"]]) == ("river", "River Ouse", "curated", "Yorkshire")
    # The OS Open Rivers node where the Foss joins the Ouse: 53.951218, -1.078764.
    here, mouth = lonlat_to_bng(float(spot.lon), float(spot.lat)), lonlat_to_bng(-1.078764, 53.951218)
    assert math.dist(here, mouth) < 60 and spot.lat < 53.951218


def test_its_page_says_permission_has_not_been_confirmed():
    spots = [{"id": i, "source": "curated"} for i in sorted(DEC31_SPOTS)]
    assert attach_access(spots) == 2
    for spot in spots:
        a = spot["access"]
        assert a["status"] == "unconfirmed" and a["checked_at"] == DEC31_CHECKED
        assert "not been confirmed" in a["text"] and "oats" in a["text"]


def test_clifton_ings_is_on_the_ouse_above_clifton_bridge():
    spot = pd.read_csv(ROOT / "spots.csv").fillna("").set_index("id").loc["ouse-york-clifton-ings"]
    assert tuple(spot[["kind", "river", "area"]]) == ("river", "River Ouse", "Yorkshire")
    bridge = lonlat_to_bng(-1.10303, 53.96784)   # Clifton Bridge, geograph 6128608
    assert 100 < math.dist(lonlat_to_bng(float(spot.lon), float(spot.lat)), bridge) < 400 and spot.lat > 53.96784
