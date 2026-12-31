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
    assert all(f'data-station="{g[0]}"' in html for g in (york_page.CITY,) + york_page.GAUGES[york_page.FOSS])
    assert 'class="yk-now" data-station' in html and f'data-up-station="{york_page.UPSTREAM[0]}"' in html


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


def test_only_the_lowest_days_are_marked_and_none_when_all_are_alike():
    days = [{"day": "Fri", "level": "very high"}, {"day": "Sat", "level": "high"}, {"day": "Sun", "level": "high"}]
    row = york_page.tiles(days, lambda lv: "#000", str)
    assert "Lowest" not in row and row.count('class="vh"') == 1   # no day below high: none is picked out
    low = days + [{"day": "Mon", "level": "moderate"}]
    assert york_page.tiles(low, lambda lv: "#000", str).count("Lowest") == 1


def test_the_ouses_page_opens_with_the_river_and_keeps_the_warnings_in_view():
    html = york_page.river_section(york_page.OUSE, {"days": [{"day": "Fri", "level": "high"}]}, lambda lv: "#000", str)
    before_tap = html.split("<details>")[0]
    assert york_page.DANGER in before_tap and "not a safety check" in before_tap and "yk-tiles" in before_tap
    assert html.count("<h1>") == 1


def test_blue_bridge_reads_the_same_gauge_as_yorks_pages():
    """The build looks for Blue Bridge's gauge from beside the Viking Recorder, not from the Foss Barrier by the place."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import build_site

    asked = []
    rows = [{"id": york_page.SPOT, "name": "Blue Bridge", "lat": 53.95095, "lon": -1.07887, "river": "River Ouse"}]
    build_site.attach_river_levels(rows, lookup=lambda lat, lon, km, river: asked.append((lat, lon)))
    assert asked == [build_site.GAUGE_FROM[york_page.SPOT]]
