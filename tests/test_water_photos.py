"""The real photo on a few beach pages (water_photos.py): the list is sound, and no page invites a swim with it."""
import sys
from pathlib import Path

from dipcast import coast_hours, water_photos

sys.path.insert(0, str(Path(__file__).parent))
from test_water_tiles import SITE, page  # noqa: E402


def test_every_listed_photo_has_its_file_credit_and_licence(tmp_path):
    table = water_photos.table()
    assert table
    for water, p in table.items():
        assert (water_photos.PICTURES / f"{water}.webp").is_file(), water
        assert p["licence"] in water_photos.LICENCES and p["source"].startswith("https://"), water
        assert p["credit"] and p["caption"] and len(p["caption"]) <= 160, water
    assert {f.stem for f in water_photos.PICTURES.glob("*.webp")} == set(table)
    assert water_photos.place(tmp_path) == len(table)


def test_the_photo_follows_the_advice_and_carries_its_credit():
    other = page({**SITE, "id": "ukk3105-31000", "name": "Porthminster"})
    assert 'src="water-photos/ukk3105-31000.webp"' in other and "Chris Morgan" in other and "CC BY-SA 2.0" in other
    assert other.index('class="official"') < other.index('class="wt-photo"')   # the advice comes first
    assert 'class="wt-photo"' not in page({**SITE, "id": "ukk0000-00000"})   # a water not on the list has none


def test_no_photo_where_the_rating_is_poor_or_the_risk_is_raised():
    site = {**SITE, "id": "ukk3105-31000", "name": "Porthminster"}
    for worse in ({"rating": {"value": "Poor", "year": 2026}}, {"advice": {"state": "increased"}}):
        assert 'class="wt-photo"' not in page({**site, **worse})


def test_with_a_waves_section_the_photo_follows_it(monkeypatch):
    monkeypatch.setattr(coast_hours, "section", lambda *a: '<section class="co" id="by-the-hour"><div class="co-top"></div></section>')
    html = page({**SITE, "id": "ukk3105-31000", "name": "Porthminster"})
    assert html.index('</section>', html.index('id="by-the-hour"')) < html.index('class="wt-photo"')
    assert html.count('class="wt-photo"') == 1
