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


def test_a_beach_card_says_what_the_page_has_and_no_verdict():
    html = page()
    said = water_cards.line(html)
    assert "Sea temperature and tides" in said and not LEVEL.search(said)
    img = water_cards.draw("Porthmeor", water_cards.where_said("england", SITE), said)
    assert img.size == (1200, 630)
    alt = water_cards.alt("Porthmeor", "Bathing water in England", said)
    assert alt.startswith("Porthmeor. Bathing water in England.") and water_cards.FOOT in alt
    # A long name steps down, then keeps its first part, and still draws.
    water_cards.draw("Belmullet Tidal Pool & Shore Road Bathing Area, and a much longer name than any", "Bathing water", said)


def test_a_poor_rating_or_official_advice_takes_the_band():
    rating = ('<section class="wt" id="rating"><h2 class="wt-name">Bathing water rating</h2><p class="wt-face">'
              '<span class="fig words">Poor</span></p>')
    assert water_cards.warning(rating)[:2] == ("advice", water_cards.POOR)
    assert water_cards.warning('<p class="wt-advice"><b>Advice against bathing.</b></p>')[0] == "advice"
    assert water_cards.warning('<p class="wt-advice">At snapshot: none.</p>') is None
    assert water_cards.warning("", advice_raised=True)[0] == "danger"
    assert "Rated" not in water_cards.line(rating)


def test_a_card_is_drawn_once_for_the_same_words_and_again_when_they_change(tmp_path):
    site, cache, html = tmp_path / "site", tmp_path / "cache", page()
    src, alt, drawn = water_cards.write(site, "england", SITE, html, cache)
    assert drawn and (site / "cards" / "water" / f"{SITE['id']}.jpg").exists()
    assert re.fullmatch(rf"cards/water/{SITE['id']}\.jpg\?v=[0-9a-f]{{12}}", src)
    again = water_cards.write(tmp_path / "site2", "england", SITE, html, cache, may_draw=False)
    assert again == (src, alt, False) and (tmp_path / "site2" / "cards" / "water" / f"{SITE['id']}.jpg").exists()
    warmer = copy.deepcopy(SITE)
    warmer["rating"]["value"] = "Good"   # the card says the rating; a day's sea temperature does not redraw it
    assert water_cards.write(site, "england", warmer, page(warmer), cache, may_draw=False) is None   # past the budget
    new = water_cards.write(site, "england", warmer, page(warmer), cache)
    assert new[2] and new[0] != src
    assert len(list(cache.glob(f"{SITE['id']}-*.jpg"))) == 1   # one kept card a water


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
