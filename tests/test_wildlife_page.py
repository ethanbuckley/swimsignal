"""Wildlife near swim spots (docs/DESIGN.md, "Wildlife near swim spots", 20 December 2026): a place matches only on an
open record, says why, and a place not read is counted apart, never as having none."""

from __future__ import annotations

from dipcast import water_pages, wildlife_page as wp

DOC = {"spots": {"wharfe": {"experience": {"dragonflies": [9, 40, "2025-07"], "fish": [8, 30, "2023-08"]}},
                 "old": {"experience": {"dragonflies": [1, 1, "2004-06"]}}},
       "waters": {}}
SEA = {"waters": {"ukk3": {"species": [["Delphinus delphis", "Common Dolphin", "cetaceans", 11, 4, "2024-06", "1" * 12]]}}}
PLACES = [{"id": "wharfe", "name": "Wharfe", "kind": "river", "href": "spot/wharfe/", "lat": 54.0, "lon": -1.8, "group": "spots"},
          {"id": "old", "name": "Old pond", "kind": "lake", "href": "spot/old/", "lat": 52.0, "lon": -1.0, "group": "spots"},
          {"id": "none", "name": "Not read", "kind": "river", "href": "spot/none/", "lat": 51.0, "lon": -1.0, "group": "spots"},
          {"id": "ukk3", "name": "St Ives", "kind": "coast", "href": "water/ukk3/", "lat": 50.2, "lon": -5.5, "group": "waters"}]


def test_matching_is_by_open_records_newest_first_with_the_time_control():
    rows, unchecked = wp.rows(PLACES, DOC, SEA)
    assert unchecked == 1 and {r["id"] for r in rows} == {"wharfe", "old", "ukk3"}
    assert [r["id"] for r, _ in wp.matches(rows, "dragonflies")] == ["wharfe", "old"]
    assert [r["id"] for r, _ in wp.matches(rows, "dragonflies", since=2016)] == ["wharfe"]
    assert [r["id"] for r, _ in wp.matches(rows, "cetaceans")] == ["ukk3"]


def test_each_result_says_why_and_the_area_its_records_come_from():
    rows, _ = wp.rows(PLACES, DOC, SEA)
    html = wp.list_html(rows, "dragonflies")
    assert "Dragonflies and damselflies: 9 species, 40 records within about 2&nbsp;km, the latest Jul 2025." in html
    assert "within about 25&nbsp;km offshore, the latest Jun 2024" in wp.list_html(rows, "cetaceans")


def test_the_page_counts_places_not_read_apart_and_offers_no_blurred_species():
    rows, unchecked = wp.rows(PLACES, DOC, SEA)
    page = wp.page(water_pages.TEMPLATE.read_text(), rows, unchecked, "20 Dec 2026", "")
    assert '<base href="../">' in page and "{{" not in page
    assert "1 places have no records read yet" in page or "1 place" in page
    assert "Records are never shown as points" in page
    assert "Otters and beavers are not offered" in page and '<option value="otter"' not in page
    assert "safe to swim" in page and "says nothing about water quality" in page
    assert "</script><" not in page.split('id="wl-data">')[1].split("</script>")[0]


def test_the_list_is_shown_forty_places_at_a_time():
    # All 671 matches at once made a page 88,900 px tall on a phone. The count and the map still take every match.
    assert "STEP = 40" in wp.SCRIPT and "p.out.slice(0, shown)" in wp.SCRIPT
    assert "plural(p.out.length, 'place')" in wp.SCRIPT and "p.out.forEach" in wp.SCRIPT
    page = wp.body([], 0, "20 Dec 2026")
    assert '<button type="button" class="btn" id="wl-more" hidden></button>' in page   # without the script, the whole list
