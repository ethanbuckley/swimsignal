"""A water's share card (src/dipcast/water_cards.py; docs/DESIGN.md, "A share picture for each water's page",
11 December 2026): what the page's tiles say, drawn once for the same words, swapped in for the shared share.jpg."""

import copy
import re

import pytest

from dipcast import profile, water_cards, water_pages
from test_water_tiles import AT, NOW, SITE, SNAPSHOT, fixture

ROOT = "https://swimsignal.co.uk/"
LEVEL = re.compile(r"\b(low|moderate|high|very high) risk\b|\bsafe\b", re.I)


def page(site=SITE, root=""):
    snap = copy.deepcopy(SNAPSHOT)
    snap["sites"] = [site]
    return water_pages.page("england", site, snap, "", root=root, now=NOW, at=AT)


def test_a_beach_card_shows_the_sea_and_the_next_high_water_in_the_pages_own_words():
    shown = water_cards.facts(page())
    assert [t["name"] for t in shown] == ["Sea temperature", "High water"]
    # The sea is under 15 °C, so the face's cold-water sentence (#914) is on the card too: the card says what the page says.
    assert shown[0]["fig"] == "13 °C" and shown[0]["say"] == ("Thu 10 Dec. Modelled about 2 km off, typically within 1.6 °C. "
                                                              "Cold water, by the RNLI's measure.")
    assert re.fullmatch(r"\d\d:\d\d", shown[1]["fig"]) and shown[1]["small"] in ("Thu", "Fri")
    assert shown[1]["say"].endswith("Not this beach's time.")


def test_without_sea_or_tide_the_card_shows_the_rating():
    d = fixture()["scotland"]
    site = d["sites"][0]
    shown = water_cards.facts(water_pages.page("scotland", site, d, "", now=NOW))
    assert shown and shown[0]["name"] == "Bathing water rating" and len(shown) <= water_cards.SHOWN


def test_the_card_is_the_share_size_with_no_level_and_no_verdict():
    shown = water_cards.facts(page())
    img = water_cards.draw("Porthmeor", water_cards.where_said("england", SITE), shown)
    assert img.size == (1200, 630)
    said = water_cards.alt("Porthmeor", "Bathing water in England", shown)
    assert said.startswith("Porthmeor. Bathing water in England. Sea temperature: 13 °C.") and water_cards.FOOT in said
    assert not LEVEL.search(said) and "—" not in said
    # A long name steps down and still draws.
    water_cards.draw("Belmullet Tidal Pool & Shore Road Bathing Area, and a much longer name than any", "Bathing water", shown)


def test_a_card_is_drawn_once_for_the_same_words_and_again_when_they_change(tmp_path):
    site, cache, html = tmp_path / "site", tmp_path / "cache", page()
    src, alt, drawn = water_cards.write(site, "england", SITE, html, cache)
    assert drawn and (site / "cards" / "water" / f"{SITE['id']}.png").exists()
    assert re.fullmatch(rf"cards/water/{SITE['id']}\.png\?v=[0-9a-f]{{12}}", src)
    again = water_cards.write(tmp_path / "site2", "england", SITE, html, cache, may_draw=False)
    assert again == (src, alt, False) and (tmp_path / "site2" / "cards" / "water" / f"{SITE['id']}.png").exists()
    warmer = copy.deepcopy(SITE)
    warmer["sea_temp"]["days"][0][1] = 14
    assert water_cards.write(site, "england", warmer, page(warmer), cache, may_draw=False) is None   # past the budget
    new = water_cards.write(site, "england", warmer, page(warmer), cache)
    assert new[2] and new[0] != src
    assert len(list(cache.glob(f"{SITE['id']}-*.png"))) == 1   # one kept card a water


def test_the_page_names_its_own_card_in_place_of_the_shared_picture(tmp_path):
    html = page(root=ROOT)
    assert f'content="{ROOT}icons/share.jpg"' in html and water_cards.OG_ALT in profile.share_tags("t", "d", ROOT, ROOT)
    src, alt, _ = water_cards.write(tmp_path, "england", SITE, html, None)
    out = water_cards.with_card(html, ROOT, src, alt)
    assert f'<meta property="og:image" content="{ROOT}{src}">' in out and "icons/share.jpg" not in out
    assert 'og:image:alt" content="Porthmeor. Bathing water in England.' in out
    assert water_cards.with_card("<html></html>", ROOT, src, alt) == "<html></html>"


@pytest.mark.parametrize("nation", ["wales", "scotland", "ireland", "northern_ireland"])
def test_every_directorys_waters_get_a_card(nation, tmp_path):
    d = fixture()[nation]
    for site in d["sites"]:
        html = water_pages.page(nation, site, d, "", now=NOW)
        src, alt, _ = water_cards.write(tmp_path, nation, site, html, None)
        assert not LEVEL.search(alt), (site["id"], alt)
