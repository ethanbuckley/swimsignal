"""guide/scotland/: the access right is not a promise about the water, and some places stay out."""

from test_region_guide import made


def test_the_scottish_page_says_the_right_has_limits_and_leaves_two_rivers_out(tmp_path):
    made(tmp_path)
    html = (tmp_path / "guide" / "scotland" / "index.html").read_text()
    assert "Where to swim in Scottish lochs and rivers" in html and 'id="when"' not in html and "Environment Agency" not in html
    assert "tells you nothing about the water on the day" in html and "never to go close to water intakes" in html
    for left_out in ("scot-tummel-linn", "scot-garry-soldiers-leap", "scot-lubnaig-strathyre", "scot-lomond-balloch", "scot-tweed-kelso-cobby"):
        assert f"spot/{left_out}/" not in html   # a death in the water at the spot itself, or released water
