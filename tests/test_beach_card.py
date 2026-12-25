"""beach-card/<id>.json, what a beach's card on another website shows (beach_card.py; embed-beach.js words it)."""

import json
from datetime import UTC, datetime

from dipcast import beach_card, coast_hours

NOW = datetime(2026, 12, 25, 10, 30, tzinfo=UTC)
SITE = {"id": "ukj2100-15000", "name": "Hove", "kind": "coast", "lat": 50.82, "lon": -0.17, "profile": "https://example.org/p",
        "advice": {"state": "unavailable"}, "rating": {"value": "Excellent", "year": 2026},
        "water_temp_est": {"date": "2026-12-25", "temp_c": 12, "route": "sea_air"},
        "spills_nearby": {"overflows": 0, "spilled": 0, "reporting": 0, "window_h": 48, "to": "2026-12-25T09:00:00+00:00", "running": 0}}
LAKE = {**SITE, "id": "lake-1", "name": "A lake", "kind": "lake"}


def test_only_sea_waters_get_a_card_and_it_gives_no_level(tmp_path):
    coast_hours.use(None)
    directories = {"england": {"sites": [SITE, LAKE], "fetched_at": "2026-12-25T09:00:00+00:00"}}
    assert beach_card.write(tmp_path, directories, {SITE["id"], LAKE["id"]}, {}, NOW) == 1
    card = json.loads((tmp_path / "beach-card" / f"{SITE['id']}.json").read_text())
    assert not (tmp_path / "beach-card" / "lake-1.json").exists()
    assert card["official"]["href"] == "https://example.org/p" and card["advice_unread"] is True
    assert card["temp"] == {"kind": "estimate", "days": {"2026-12-25": 12}} and card["rating"] == {"words": "Excellent", "year": 2026}
    # No monitor near the beach: nothing is said, never "none".
    assert "overflows" not in card and "level" not in card and "risk" not in card
    index = json.loads((tmp_path / "beach-card" / "index.json").read_text())
    assert index["groups"] == [{"area": "England: Sussex", "places": [{"id": SITE["id"], "name": "Hove"}]}]


def test_a_quiet_count_keeps_its_monitors():
    site = {**SITE, "spills_nearby": {**SITE["spills_nearby"], "overflows": 3, "reporting": 2}}
    assert "2 of 3 monitors reporting" in beach_card.overflow_line("england", site)
