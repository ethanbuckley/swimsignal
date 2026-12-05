"""One header and one phone bar for every page (docs/DESIGN.md, "One header and one bar", 1 December 2026).

The prose pages' header and bar come from build_site (SITE_LINKS, MORE_LINKS, site_header, phone_nav); the redesign
draws its own in preview/app.js. These tests hold the two to the same links, labels, heights and width."""
import re
from pathlib import Path

import build_site as bs

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "src/dipcast/site/preview/app.js").read_text()
PREVIEW_CSS = (ROOT / "src/dipcast/site/preview/preview.css").read_text()
PAGE_CSS = (ROOT / "src/dipcast/pages/page.css").read_text()


def _js_pairs(name: str) -> list[list[str]]:
    """A JS constant written as an array of string arrays, read as lists of its strings."""
    body = re.search(rf"^const {name} = \[(.*?)\];$", APP, re.M).group(1)
    return [re.findall(r"'([^']*)'", row) for row in re.findall(r"\[([^\[\]]*)\]", body)]


def test_the_redesign_and_the_prose_pages_carry_one_set_of_links():
    more = _js_pairs("SITE_MORE")
    assert [tuple(r) for r in more] == list(bs.MORE_LINKS)
    nav = _js_pairs("NAV")
    assert [r[1] for r in nav] == ["Today", "Map", "Plan", "Saved"]                  # the phone bar's four places
    header = [r[3] for r in nav[1:]] + [t for _, t in more[:3]]                      # the header, from 960 px
    assert header == [t for _, t in bs.SITE_LINKS]
    assert "Earlier version" not in APP.split("const bar =")[1].split("const tabbar")[0]   # the foot links it
    bar = bs.phone_nav()
    assert re.findall(r"</svg>([A-Za-z]+)</(?:a|button)>", bar) == ["Today", "Map", "Plan", "Saved", "More"]
    assert 'aria-label="Saved places"' in bar and 'aria-label="Saved spots"' not in bar
    assert "<span>More</span>" in APP and 'popovertarget="more-menu"' in APP and "MORE_FALLBACK" in APP


def test_a_page_s_own_header_is_replaced_and_keeps_the_page_it_marked():
    page = ('<html><head></head><body><header class="top"><a class="brand" href="/">x</a><nav aria-label="Site">'
            '<a href="/plan/">Plan a swim</a><a aria-current="page" href="/about">About</a></nav></header><main></main></body></html>')
    out = bs.with_phone_nav(page)
    assert out.count('<header class="top">') == 1 and bs.site_header("", "about.html") in out
    assert '<a aria-current="page" href="about.html">About</a>' in out and 'href="/about"' not in out
    assert '<a class="brand" href="./">' in out                                      # the root, not this page
    deep = bs.with_phone_nav(page.replace('href="/about"', 'href="../../about.html"'), "../../")
    assert '<a aria-current="page" href="../../about.html">About</a>' in deep and '<a class="brand" href="../../">' in deep
    assert bs.with_phone_nav("<body></body>").count("<header") == 0                  # a page with no header gets none


def test_every_prose_page_gets_the_one_header():
    for f in sorted((ROOT / "src/dipcast/pages").glob("*.html")):
        page = f.read_text()
        if '<header class="top">' not in page:
            continue
        out = bs.with_phone_nav(page)
        header = bs.TOP_HEADER.search(out).group(0)
        assert header == bs.site_header("", bs.header_current(header)), f.name
        assert out.count('<header class="top">') == 1 and out.count('<nav class="phone-nav"') == 1, f.name


def test_the_header_and_the_bar_are_drawn_the_same_on_both():
    assert "min-height: 52px" in PREVIEW_CSS.split(".bar {")[1].split("}")[0]
    assert "min-height: 52px" in PAGE_CSS.split(".top {")[1].split("}")[0]
    # The bar below 960 px on both, five across, 56 px tall, its icons 22 px.
    assert "@media screen and (max-width:959px)" in PAGE_CSS and "max-width:800px) {\n  .top nav" not in PAGE_CSS
    assert any(".tabbar { display: none; }" in part.split("\n}")[0] for part in PREVIEW_CSS.split("@media (min-width: 960px) {")[1:])
    assert "repeat(5, minmax(0, 1fr))" in PREVIEW_CSS.split(".tabbar {")[1].split("}")[0]
    assert "repeat(5, minmax(0, 1fr))" in PAGE_CSS.split(".phone-nav { position:fixed")[1].split("}")[0]
    assert "min-height:56px" in PAGE_CSS and "min-height: 56px" in PREVIEW_CSS.split(".tabbar > a, .tabbar > button {")[1].split("}")[0]
    assert "width:22px; height:22px" in PAGE_CSS and ".tabbar .ic { width: 22px; height: 22px; }" in PREVIEW_CSS


def test_on_one_of_more_s_pages_the_bar_marks_more_and_the_page():
    # Below 960 px the header is the mark alone, so the bar is what says which page this is.
    bar = bs.phone_nav("", "about.html")
    assert '<button type="button" class="on" popovertarget="more-menu"' in bar
    assert '<li><a href="about.html" aria-current="page">About</a></li>' in bar and bar.count("aria-current") == 1
    assert 'class="on"' not in bs.phone_nav() and "aria-current" not in bs.phone_nav()
    assert 'class="on"' not in bs.phone_nav("", "methods.html")                        # not one of More's pages
    for name in ("about", "verification", "clubs", "feedback"):
        out = bs.with_phone_nav((ROOT / f"src/dipcast/pages/{name}.html").read_text())
        assert f'<li><a href="{name}.html" aria-current="page">' in out, name
    assert ".phone-nav > button.on { color:var(--brand); box-shadow:inset 0 3px 0 var(--brand); }" in (ROOT / "src/dipcast/pages/page.css").read_text()


def test_method_and_accuracy_get_the_script_that_folds_their_sections_on_a_phone():
    """4 December 2026: Method was 29,540 px tall at 390 px. A page whose <main> says data-sections="fold" gets
    sections.js after the phone's bar; no other page does, so nothing else folds."""
    pages = ROOT / "src/dipcast/pages"
    script = (pages / "sections.js").read_text()
    for name in ("methods", "verification"):
        out = bs.with_phone_nav((pages / f"{name}.html").read_text())
        # On the narrow frame or the wide one (Accuracy from 5 December 2026): the fold is the attribute's.
        assert re.search(r'<main class="doc(?: wide)?" id="main" data-sections="fold">', out), name
        assert out.count('<script id="sections">') == 1 and script in out, name
        assert out.index('class="phone-nav"') < out.index('<script id="sections">') < out.index("</body>"), name
    for name in ("about", "clubs", "privacy", "terms", "research", "coverage"):
        assert '<script id="sections">' not in bs.with_phone_nav((pages / f"{name}.html").read_text()), name
