"""The bathing-water tags audit's name mapping (scripts/bathing_water_tags/tags.py, docs/BATHING-WATER-TAGS-AUDIT-2026-12.md):
exact names after normalising, several names in one field, the three listed rewrites, and nothing matched by likeness."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "bathing_water_tags"))
import tags

NAMES = {"ukd1203-45650": "Windermere, Millerground Landing", "ukd1203-45675": "Windermere, Rayrigg Meadow",
         "ukd1203-45625": "Windermere, Lakeside YMCA", "uke4100-08901": "Wharfe at Cromwheel, Ilkley",
         "ukk4304-30600": "Budleigh Salterton", "uke1100-03700": "Scarborough North Bay",
         "ukj2100-17800": "Southsea East", "ukj3307-17700": "Stokes Bay", "ukk4307-30100": "Dartmouth Castle and Sugary Cove"}
REG = {tags.norm(v): (k, v) for k, v in NAMES.items()}


def test_one_name_written_either_way():
    assert tags.split("Windermere, Millerground Landing", REG) == (["ukd1203-45650"], [])
    assert tags.split("Windermere; Millerground Landing", REG) == (["ukd1203-45650"], [])
    assert tags.split("Wharfe at Cromwheel, Ilkley", REG) == (["uke4100-08901"], [])


def test_several_names_in_one_field():
    ids, left = tags.split("Windermere; Rayrigg Meadow; Windermere; Millerground Landing", REG)
    assert ids == ["ukd1203-45675", "ukd1203-45650"] and left == []
    assert tags.split("Southsea East, Stokes Bay", REG) == (["ukj2100-17800", "ukj3307-17700"], [])
    assert tags.split("Southsea East; Stokes Bay", REG) == (["ukj2100-17800", "ukj3307-17700"], [])


def test_and_inside_a_name_is_kept():
    assert tags.split("Dartmouth Castle and Sugary Cove", REG) == (["ukk4307-30100"], [])
    assert tags.split("DARTMOUTH CASTLE & SUGARY COVE", REG) == (["ukk4307-30100"], [])


def test_the_three_rewrites_and_no_others():
    assert tags.split("BUDLEIGH SALTERTON BEACH", REG) == (["ukk4304-30600"], [])
    assert tags.split("Indirectly via Scalby Beck to Scarborough North Bay", REG) == (["uke1100-03700"], [])
    assert tags.split("Budleigh Salterton**", REG) == (["ukk4304-30600"], [])
    # misspellings and partial names are reported, not guessed
    assert tags.split("Windermere Millerground", REG) == ([], ["Windermere Millerground"])
    assert tags.split("Budleigh", REG) == ([], ["Budleigh"])
    ids, left = tags.split("Windermere; Lakeside YMCA; Fellfoot", REG)
    assert ids == ["ukd1203-45625"] and left == ["Fellfoot"]


def test_placeholders_are_not_tags():
    for x in ("Not Applicable", "N/A", "N/a", "n/a", "0", None, float("nan")):
        assert not tags.is_tag(x)
    assert tags.is_tag("Windermere; Lakeside YMCA")
