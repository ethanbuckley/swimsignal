"""York's page, york/ (src/dipcast/york_page.py): both rivers' gauges, the script that fills them, and the spill count."""
from types import SimpleNamespace

import pandas as pd

from dipcast import york_page

NOW = pd.Timestamp("2026-12-31T12:00:00Z")


def _page(level=None):
    return york_page.page([], level, NOW, "", "", lambda lv: "#000", str)


def test_the_page_has_every_gauge_and_loads_the_script_that_reads_them():
    html = _page()
    assert f'<script src="{york_page.JS}" defer></script>' in html and york_page.CREDIT in html
    for gauges in york_page.GAUGES.values():
        assert all(f'data-station="{g[0]}"' in html for g in gauges)


def test_each_rivers_own_page_gets_its_cards_and_no_other_river_does():
    assert 'data-station="F2470"' in york_page.river_section(york_page.FOSS)
    assert "F2470" not in york_page.river_section(york_page.OUSE)
    assert york_page.river_section("river-wharfe") == ""


def test_the_count_is_of_overflows_above_blue_bridge():
    joins = [SimpleNamespace(km=1, s="discharging"), SimpleNamespace(km=2, s="recent"), SimpleNamespace(km=9, s="discharging")]
    places = [{"id": york_page.SPOT, "km": 5}]
    assert york_page.upstream(joins, places, lambda j: j.s) == {"total": 2, "discharging": 1, "recent": 1}
    assert york_page.upstream(joins, [], lambda j: j.s) is None


def test_the_blue_bridge_days_are_shown_and_their_absence_is_said():
    with_days = _page({"days": [{"day": "Today", "level": "high"}]})
    assert "Today" in with_days and "No forecast for this place" not in with_days
    assert "No forecast for this place at this update." in _page({"days": []})
