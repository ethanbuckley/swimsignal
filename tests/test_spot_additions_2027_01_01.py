"""Five places that had a page and no forecast became forecast spots on 1 January 2027
(docs/SPOT-ADDITIONS-2027-01-01.md). Network-free."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from dipcast import swim_places
from dipcast.access import JAN1_CHECKED, JAN1_SPOTS, JAN2_SPOTS, attach_access
from dipcast.local_advice import attach_local_advice

ROOT = Path(__file__).resolve().parents[1]


def test_each_is_a_spot_at_its_places_own_position():
    spots = pd.read_csv(ROOT / "spots.csv").set_index("id")
    places = {p["id"]: p for p in swim_places.read()}
    assert {p["spot"] for p in places.values() if p.get("spot")} == JAN1_SPOTS | JAN2_SPOTS
    for sid in JAN1_SPOTS | JAN2_SPOTS:
        p = places[f"swim-{sid}"]
        assert p["spot"] == sid and (spots.lat[sid], spots.lon[sid]) == (p["lat"], p["lon"])
        assert (ROOT / "guides" / f"{sid}.toml").exists()


def test_each_page_says_permission_is_not_settled():
    spots = [{"id": i, "source": "curated"} for i in sorted(JAN1_SPOTS)]
    assert attach_access(spots) == len(JAN1_SPOTS)
    for spot in spots:
        a = spot["access"]
        assert a["status"] == "unconfirmed" and a["checked_at"] == JAN1_CHECKED
    text = {s["id"]: s["access"]["text"] for s in spots}
    assert "ask at the visitor centre" in text["ladyburn-lake"]


def test_ladyburn_says_ask_first_above_the_forecast():
    spots = [{"id": "ladyburn-lake"}]
    assert attach_local_advice(spots) == 1
    a = spots[0]["local_advice"]
    assert a["kind"] == "ask" and a["line"].startswith("We suggest you ask at the visitor centre before you swim.")


def test_the_old_address_opens_the_spot_page():
    place = {p["id"]: p for p in swim_places.read()}["swim-kailpot-crag"]
    html = swim_places.moved_page(place, "https://example.test/")
    assert 'url=../../spot/kailpot-crag/' in html and 'href="https://example.test/spot/kailpot-crag/"' in html
