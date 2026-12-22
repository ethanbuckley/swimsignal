"""One frame (docs/DESIGN.md, "The frame fills the screen", 7 December 2026, at 1,600 px; "The app look", 8 December 2026, at 1,120 px) for
the redesign and the prose pages, the header's mark and links on its edges, the map filling the window, and beach
pages on the prose pages' wide frame with a rail built from their own headings."""

import re
from pathlib import Path

from dipcast import water_pages

ROOT = Path(__file__).resolve().parents[1]
PREVIEW = (ROOT / "src" / "dipcast" / "site" / "preview" / "preview.css").read_text()
PAGE = (ROOT / "src" / "dipcast" / "pages" / "page.css").read_text()
WATER = (ROOT / "src" / "dipcast" / "site" / "water.html").read_text()


def rules(css: str, selector: str) -> list[str]:
    """The bodies of every rule whose selector list is exactly `selector`."""
    return [m.group(1) for m in re.finditer(r"(?:^|[}\s])" + re.escape(selector) + r"\s*\{([^{}]*)\}", css)]


def test_the_two_stylesheets_name_one_frame():
    # 1,120 px since the app look (8 December 2026); 1,600 px the day before.
    frame = re.search(r"--frame:\s*(\d+)px", PREVIEW).group(1)
    assert frame == "1120"
    # page.css shares no custom properties with preview.css (tests/test_design_tokens.py compares it with index.html),
    # so it writes the number: every frame width in it is the same one.
    widths = set(re.findall(r"\(100% - (\d+)px\) / 2", PAGE)) | set(re.findall(r"calc\((\d+)px \+ 64px\)", PAGE))
    # Waterline (21 December 2026) lays every page out on 1,240 px (1,320 px until the polish of 22 December), over preview.css's own frame.
    wl = (ROOT / "src" / "dipcast" / "site" / "preview" / "waterline.css").read_text()
    assert widths == {re.search(r"--frame:\s*(\d+)px", wl).group(1)} == {"1240"}
    assert any("max-width: calc(1240px + 64px)" in r for r in rules(PAGE, "main.doc.wide, body.wide .site-foot"))
    # No page is held to the old 1,180 px or 1,184 px frame.
    assert not re.search(r"max-width:\s*11(80|84)px", PREVIEW + PAGE)


def test_the_header_sits_on_the_frame_s_edges():
    edge = "max(var(--gutter), calc((100% - var(--frame)) / 2))"
    bar = rules(PREVIEW, ".bar")
    assert any(f"padding-left: {edge}" in r and f"padding-right: {edge}" in r for r in bar)
    top = rules(PAGE, ".top")
    assert any("padding-left: max(32px, calc((100% - 1240px) / 2))" in r for r in top)
    # Over the map the header keeps the gutter, as the map runs edge to edge.
    assert any("padding-left: var(--gutter)" in r for r in rules(PREVIEW, ".bar:has(+ main.view-map)"))


def test_the_map_fills_the_window_on_a_wide_screen():
    body = " ".join(rules(PREVIEW, ".view-map .home-body"))
    assert "max-width: none" in body and "height: calc(100dvh - 52px)" in body and "minmax(480px, 1fr)" in body
    # The map's slot is 640 px at most elsewhere; in the map view it takes its row (the more specific rule).
    assert any("height: 100%" in r for r in rules(PREVIEW, ".view-map .mapbox, .view-map .map-slot"))
    assert any("align-self: stretch" in r for r in rules(PREVIEW, ".view-map .mapbox"))


PAGE_BODY = """<p class="kicker">Bathing water</p><h1>Ainsdale</h1><p>Lead.</p>
<h2>On record for this water</h2><p>One.</p>
<h2 id="tide">The tide's stream off this beach</h2><p>Two.</p>
<h2>Nearby &amp; around</h2><p>Three.</p>
<h2>Nearby &amp; around</h2><p>Four.</p>"""


def test_a_beach_page_gets_a_rail_from_its_own_headings():
    out = water_pages.framed(PAGE_BODY, "water/ukd5300-41300/")
    opening, rest = out.split('<div class="wide-body">')
    assert opening.startswith('<div class="opening"><div><p class="kicker">') and "<h1>Ainsdale</h1>" in opening
    rail = re.search(r'<nav class="rail" aria-label="On this page">(.*?)</nav>', rest, re.S).group(1)
    # The page has <base href="../../">, so each link carries the page's own path.
    links = re.findall(r'<a href="([^"]+)">([^<]*)</a>', rail)
    assert links == [("water/ukd5300-41300/#on-record-for-this-water", "On record for this water"),
                     ("water/ukd5300-41300/#tide", "The tide&#x27;s stream off this beach"),
                     ("water/ukd5300-41300/#nearby-around", "Nearby &amp; around"),
                     ("water/ukd5300-41300/#nearby-around-2", "Nearby &amp; around")]
    text = rest.split('<div class="wide-text">')[1]
    ids = re.findall(r'<h2 id="([^"]+)">', text)
    assert ids == [h.split("#")[1] for h, _ in links]   # every link has its heading, the tide's own id kept
    # Nothing is reordered or lost: the text reads as it did, less the ids.
    assert re.sub(r'<h2 id="[^"]+">', "<h2>", text).replace("\n", "").startswith(
        re.sub(r'<h2 id="[^"]+">', "<h2>", PAGE_BODY[PAGE_BODY.index("<h2"):]).replace("\n", ""))


def test_a_page_of_under_four_sections_has_no_rail():
    three = PAGE_BODY.rsplit("<h2>", 1)[0]
    out = water_pages.framed(three, "water/x/")
    assert 'class="rail"' not in out and out.count("<h2 id=") == 3 and '<div class="wide-text">' in out


def test_a_page_with_no_heading_is_left_as_it_is():
    assert water_pages.framed("<h1>X</h1><p>Only.</p>", "water/x/") == "<h1>X</h1><p>Only.</p>"


def test_the_beach_template_opts_in_to_the_wide_frame():
    assert '<body class="wide">' in WATER and '<main class="doc wide"' in WATER
