"""The dark colours and their switch (docs/DESIGN.md, "Dark, by a switch")."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402

from dipcast import river_pages  # noqa: E402

CSS = (ROOT / "src/dipcast/pages/dark.css").read_text()
APP = (ROOT / "src/dipcast/site/preview/app.js").read_text()
TOKENS = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-f]{6})\b", CSS))


def _lum(h: str) -> float:
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("ground", ["bank", "surf", "water1", "water2"])
@pytest.mark.parametrize("word", ["txt", "soft", "accent", "k-low", "k-moderate", "k-high", "k-veryhigh"])
def test_words_can_be_read_on_every_ground(word, ground):
    assert contrast(TOKENS[word], TOKENS[ground]) >= 4.5


def test_every_dark_rule_waits_for_the_switch_and_paper_stays_light():
    css = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S).strip()
    assert css.startswith("@media screen {")
    for selectors in re.findall(r"([^{}]+)\{", css.split("{", 1)[1]):
        if selectors.strip().startswith("@"):
            continue
        while "(" in selectors:   # an :is() or :not() may hold commas, and others inside it
            selectors = re.sub(r"\([^()]*\)", "", selectors)
        for one in selectors.split(","):
            assert "html.dk" in one, one


def test_the_levels_written_into_a_river_drawing_have_a_dark_shade():
    for colour in river_pages.LEVEL_COLOUR.values():
        assert f'[fill="{colour}"]' in CSS
    for colour in river_pages.LEVEL_WORD.values():
        assert f'[style*="fill:{colour}"]' in CSS
        assert f'[style*="color:{colour}"]' in CSS


PAGE = ('<html><head><link rel="stylesheet" href="{}page.css"></head><body><header class="top"><nav></nav></header>'
        '<p></header></p></body></html>')


def test_a_page_with_the_site_look_gets_the_switch_once():
    out = build_site.with_dark(PAGE.format("../"))
    assert "'../dark.css'" in out and "__DARK_CSS__" not in out
    assert out.index('id="theme"') < out.index("</head>")
    assert out.index('rel="preload"') < out.index('rel="stylesheet"')
    assert build_site.with_dark(out) == out


def test_a_page_without_the_look_is_left_alone():
    page = "<html><head><title>x</title></head><body></body></html>"
    assert build_site.with_dark(page) == page


def test_the_app_draws_the_same_button():
    icon = re.search(r'<path d="([^"]+)"', build_site.THEME_BUTTON)[1]
    assert icon in APP and "data-theme" in APP and "Dark colours" in APP
