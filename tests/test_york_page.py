"""York on the river pages (src/dipcast/york_page.py): the Ouse's river view and the Foss's gauge card."""
import os
from datetime import UTC, datetime, timedelta

from dipcast import york_page


def test_each_rivers_own_page_gets_its_view_and_no_other_river_does():
    ouse = york_page.river_section(york_page.OUSE)
    assert 'class="yk-now yk-strip" data-station' in ouse and f'data-up-station="{york_page.UPSTREAM[0]}"' in ouse
    foss = york_page.river_section(york_page.FOSS)
    assert 'data-station="F2470"' in foss and "F2470" not in ouse
    assert all(f'<script src="{york_page.JS}" defer></script>' in h and york_page.CREDIT in h for h in (ouse, foss))
    assert york_page.river_section("river-wharfe") == ""


def test_only_the_lowest_days_are_marked_and_none_when_all_are_alike():
    days = [{"day": "Fri", "level": "very high"}, {"day": "Sat", "level": "high"}, {"day": "Sun", "level": "high"}]
    row = york_page.tiles(days, lambda lv: "#000", str)
    assert "owest" not in row and row.count('class="vh"') == 1   # no day below high: none is picked out
    low = days + [{"day": "Mon", "level": "moderate"}]
    assert york_page.tiles(low, lambda lv: "#000", str).count("Outlined: the lowest risk") == 1


def test_the_ouses_page_opens_with_its_swim_spots_and_keeps_the_warnings_in_view():
    places = [{"id": spot, "days": [{"day": "Fri", "level": "high"}]} for spot, _ in york_page.SPOTS]
    html = york_page.river_section(york_page.OUSE, places, lambda lv: "#000", str)
    assert all(f'href="spot/{spot}/"' in html for spot, _ in york_page.SPOTS)
    assert html.index("yk-spots") < html.index('class="yk-now')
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


def test_both_ouse_spots_get_the_saved_reading_when_the_build_finds_no_gauge(tmp_path):
    rows = [{"id": spot} for spot, _ in york_page.SPOTS]
    saved = york_page.read_saved(tmp_path / "york.json", now=NOW, ask=_ask)
    york_page.fill_level(rows, tmp_path / "york.json", read=lambda path: saved, now=NOW)
    assert [r["river_state"]["level_m"] for r in rows] == [1.79, 1.79]
    assert rows[0]["river_state"]["distance_km"] == 1.7


def test_a_level_without_its_usual_range_gets_the_range(tmp_path):
    bare = {"station": "Viking Recorder", "rloi": "8208", "level_m": 1.78, "observed_at": "2026-12-31T15:15:00Z",
            "typical_high_m": None, "label": "unknown", "history": "levels/x.json"}
    rows = [{"id": york_page.SPOT, "river_state": bare}]
    york_page.fill_level(rows, tmp_path / "none.json", read=lambda path: {}, now=NOW)
    got = rows[0]["river_state"]
    assert got["level_m"] == 1.78 and got["typical_high_m"] == 1.9 and got["label"] != "unknown"
    assert got["history"] == "levels/x.json"


def _ask(path, **params):
    if "readings" in path:
        return [{"dateTime": "2026-12-31T15:00:00Z", "value": 1.79}, {"dateTime": "2026-12-31T14:45:00Z", "value": 1.8}]
    return {"stageScale": {"typicalRangeLow": 0.045, "typicalRangeHigh": 1.9, "maxOnRecord": {}}}


def _down(path, **params):
    raise TimeoutError("slow")


NOW = datetime(2026, 12, 31, 15, 30, tzinfo=UTC)


def test_the_last_readings_are_saved_and_kept_while_the_agency_does_not_answer(tmp_path):
    path = tmp_path / "york.json"
    got = york_page.read_saved(path, now=NOW, ask=_ask)
    assert got["L2406"]["readings"][-1] == ["2026-12-31T15:00:00Z", 1.79] and got["L2406"]["scale"]["typicalRangeHigh"] == 1.9
    os.utime(path, (0, 0))
    assert york_page.read_saved(path, now=NOW, ask=_down) == got
    os.utime(path, (0, 0))
    assert york_page.read_saved(path, now=NOW + timedelta(days=3), ask=_down) == {}   # too old to keep


def test_the_saved_readings_are_in_both_pages(tmp_path):
    saved = york_page.read_saved(tmp_path / "y.json", now=NOW, ask=_ask)
    for slug in (york_page.OUSE, york_page.FOSS):
        html = york_page.river_section(slug, saved=saved)
        assert 'id="yk-saved"' in html and "2026-12-31T15:00:00Z" in html
    assert 'id="yk-saved"' not in york_page.river_section(york_page.OUSE)


def test_blue_bridge_gets_a_level_when_the_builds_lookup_gave_none(tmp_path):
    saved = lambda path: york_page.read_saved(path, now=NOW, ask=_ask)
    rows = [{"id": york_page.SPOT, "river_state": None}, {"id": "other", "river_state": None}]
    york_page.fill_level(rows, tmp_path / "y.json", read=saved, now=NOW)
    st = rows[0]["river_state"]
    assert (st["level_m"], st["label"], st["rloi"], st["observed_at"]) == (1.79, "high", "8208", "2026-12-31T15:00:00Z")
    assert rows[1]["river_state"] is None
    kept = [{"id": york_page.SPOT, "river_state": {"level_m": 1.0}}]
    york_page.fill_level(kept, tmp_path / "y.json", read=saved, now=NOW)
    assert kept[0]["river_state"] == {"level_m": 1.0}

