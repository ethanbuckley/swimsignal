"""York on the river pages (src/dipcast/york_page.py): the Ouse's river view and the Foss's gauge card."""
from dipcast import york_page


def test_each_rivers_own_page_gets_its_view_and_no_other_river_does():
    ouse = york_page.river_section(york_page.OUSE)
    assert 'class="yk-now" data-station' in ouse and f'data-up-station="{york_page.UPSTREAM[0]}"' in ouse
    foss = york_page.river_section(york_page.FOSS)
    assert 'data-station="F2470"' in foss and "F2470" not in ouse
    assert all(f'<script src="{york_page.JS}" defer></script>' in h and york_page.CREDIT in h for h in (ouse, foss))
    assert york_page.river_section("river-wharfe") == ""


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
