"""The spot listed on 1 Dec 2026 (docs/SPOT-ADDITIONS-2026-12.md): the River Lark by Jubilee Fields, Mildenhall, a
lower-risk alternative for the Cam and the Great Ouse. Its pin is on the OS Open Rivers line beside an OS Open Names
point (never an OpenStreetMap position), and its page carries the unconfirmed-access note. Network-free."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from dipcast.access import DEC_CHECKED, DEC_SPOTS, attach_access
from dipcast.network.rivers import lonlat_to_bng

ROOT = Path(__file__).resolve().parents[1]
MILE_M = 1609.344

# OS Open Names osgb4000000028058949, Recreation Way, Mildenhall: the road to Jubilee Fields and the town council's
# pavilion. The pin is the nearest point of the River Lark's OS Open Rivers link to it, 256 m away.
REFERENCE = ("River Lark", 571297, 274617, 300)


def _spots() -> pd.DataFrame:
    return pd.read_csv(ROOT / "spots.csv").fillna("").set_index("id")


def test_the_lark_spot_is_a_curated_river_spot_at_its_reference_point():
    s = _spots().loc["lark-mildenhall"]
    river, e, n, most = REFERENCE
    assert (s["kind"], s["river"], s["source"], s["area"]) == ("river", river, "curated", "East of England")
    x, y = lonlat_to_bng(float(s["lon"]), float(s["lat"]))
    assert math.hypot(x - e, y - n) <= most


def test_it_is_within_20_miles_of_sheeps_green_and_just_over_from_grantchester():
    # The record's distances: the reason for listing it is the Cam's and the Great Ouse's stranded days.
    spots = _spots()
    here = lonlat_to_bng(float(spots.loc["lark-mildenhall", "lon"]), float(spots.loc["lark-mildenhall", "lat"]))
    miles = {}
    for sid in ("bw-ukh1201-09801", "cam-grantchester"):
        there = lonlat_to_bng(float(spots.loc[sid, "lon"]), float(spots.loc[sid, "lat"]))
        miles[sid] = math.dist(here, there) / MILE_M
    assert miles["bw-ukh1201-09801"] < 20 < miles["cam-grantchester"] < 21


def test_it_is_not_in_the_openstreetmap_file():
    osm = pd.read_csv(ROOT / "spots-osm.csv")
    assert not set(osm["id"]) & DEC_SPOTS


def test_its_page_says_permission_has_not_been_confirmed():
    spots = [{"id": i, "source": "curated"} for i in sorted(DEC_SPOTS)]
    assert attach_access(spots) == 1
    a = spots[0]["access"]
    assert a["status"] == "unconfirmed" and a["checked_at"] == DEC_CHECKED
    assert "not been confirmed" in a["text"] and "Suffolk County Council" in a["text"]
    assert a["url"].startswith("https://brecks.org/")


def test_places_left_out_on_1_dec_are_not_listed():
    # Langport (Parrett): 118 monitored overflows upstream, against French Weir's 38. Sandy Hole Pass (East Dart): no
    # monitored overflow, so no daily level, and Shilley Pool already fills that role on Dartmoor. The doc gives both.
    ids = set(_spots().index) | set(pd.read_csv(ROOT / "spots-osm.csv")["id"])
    assert not ids & {"parrett-langport", "east-dart-sandy-hole-pass"}
