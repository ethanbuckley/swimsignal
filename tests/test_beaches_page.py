"""beaches/: every sea water once, under its country and coast, with no order or word that ranks them (docs/DESIGN.md)."""

import re

from dipcast import beaches_page as b


def site(i, name, kind="coast", **more):
    return {"id": i, "name": name, "kind": kind, **more}


DIRS = {"england": {"sites": [site("ukk3106-1", "Zennor <Cove>"), site("ukk3106-2", "Bude"), site("ukxx-1", "Nowhere"), site("ukj1-1", "A Lake", "lake")]},
        "wales": {"sites": [site("ukl14-1", "Aberporth"), site("ukl14-2", "Tenby"), site("ukl14-3", "Pendine")]},
        "scotland": {"sites": [site("s1", "Gullane"), site("s2", "Kinghorn"), site("s3", "Thurso"), site("s4", "Ayr")]},
        "northern_ireland": {"sites": [site("n1", "Tyrella"), site("n2", "Castlerock")]},
        "ireland": {"sites": [site("i1", "Inch", county="Kerry"), site("i2", "Left out", county="Kerry")]}}
AT = {"ukl14-1": (52.13, -4.55), "ukl14-2": (51.67, -4.7), "ukl14-3": (51.74, -4.55), "s1": (56.04, -2.84), "s2": (56.07, -3.17),
      "s3": (58.6, -3.52), "s4": (55.46, -4.64), "n1": (54.25, -5.74), "n2": (55.17, -6.78)}


def page():
    written = {s["id"] for d in DIRS.values() for s in d["sites"]} - {"i2"}
    return b.page(DIRS, written, AT, "", "https://example.org/")


def test_every_sea_water_with_a_page_is_listed_once_under_its_coast():
    h = page()
    ids = re.findall(r'<li data-id="([^"]+)"', h)
    assert len(ids) == len(set(ids)) == 13 and "ukj1-1" not in ids and "i2" not in ids
    got = {a: re.findall(r"<b>([^<]*)</b>", rest) for a, rest in re.findall(r"<summary><b>([^<]*)</b>.*?</summary>(.*?)</details>", h)}
    assert got["Cornwall"] == ["Bude", "Zennor &lt;Cove&gt;"]   # A to Z, and a name is never read as markup
    assert got["Ceredigion"] == ["Aberporth"] and got["Pembrokeshire"] == ["Tenby"] and got["Carmarthenshire"] == ["Pendine"]
    assert got["Borders, East Lothian and Edinburgh"] == ["Gullane"] and got["Fife"] == ["Kinghorn"]
    assert got["Moray and the Highlands"] == ["Thurso"] and got["Argyll, Ayrshire and the Clyde"] == ["Ayr"]
    assert got["County Down"] == ["Tyrella"] and got["County Antrim and the north coast"] == ["Castlerock"]
    assert got["Kerry"] == ["Inch"] and got[b.OTHER] == ["Nowhere"]


def test_each_country_is_linked_and_the_words_claim_no_pollution_forecast():
    h = page()
    for hid in ("england", "wales", "scotland", "northern-ireland", "ireland"):
        assert f'href="beaches/#{hid}"' in h and f'<h2 id="{hid}">' in h
    assert "SwimSignal makes no pollution forecast for them." in h and "not advice on whether to swim" in h


def test_a_position_that_is_not_known_still_has_a_coast():
    assert b.coast("scotland", site("x", "X"), None) == b.OTHER
    assert all(b.OTHER in b.order(n) for n in b.ORDER)


def test_every_coast_homes_search_links_to_is_a_part_of_the_page():
    # preview/model.js, COASTS: "Cornwall" typed on Home opens beaches/#cornwall.
    import json
    import subprocess
    from pathlib import Path
    from dipcast import beaches_page as bp
    model = Path(bp.__file__).parent / "site/preview/model.js"
    out = subprocess.run(["node", "-e", f"console.log(JSON.stringify(require({json.dumps(str(model))}).COASTS))"], capture_output=True, text=True, check=True).stdout
    parts = {bp.slug(a) for k in bp.ORDER for a in bp.order(k)} | {k.replace("_", "-") for k in bp.ORDER}
    assert {c["id"] for c in json.loads(out)} <= parts
    assert "el.open = true" in bp.SCRIPT


def test_a_beach_rated_poor_says_so_before_its_waves():
    h = page()
    assert "poor(d.poor || {})" in h and "`Rated Poor in ${p[r.id]}`" in h and "querySelector('.be-w').before(s)" in h
