"""For organisations and Sampling partners on About's wide frame (docs/DESIGN.md, "For organisations and Sampling
partners on the wide frame", 5 December 2026): each opts in as About does, every rail link has its section, and each
page's photo is in the built site with its credit, whether or not its place's guide is published."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as bs  # noqa: E402

PAGES = ROOT / "src" / "dipcast" / "pages"


def test_both_pages_opt_in_to_the_wide_frame_and_every_rail_link_has_its_section():
    for name in ("clubs.html", "partners.html"):
        page = (PAGES / name).read_text()
        assert '<body class="wide">' in page and '<main class="doc wide" id="main">' in page, name
        assert page.count('<div class="wide-body">') == 1 and page.count('<div class="wide-text">') == 1, name
        rail = re.search(r'<nav class="rail" aria-label="On this page">(.*?)</nav>', page, flags=re.S).group(1)
        ids = set(re.findall(r'\bid="([^"]+)"', page))
        targets = re.findall(r'href="#([^"]+)"', rail)
        assert len(targets) >= 5 and set(targets) <= ids, (name, set(targets) - ids)


def test_about_keeps_the_places_other_pages_link_to():
    """About has no contents rail since 22 December 2026 (docs/DESIGN.md, "About, redrawn"); links from elsewhere still land."""
    page = (PAGES / "about.html").read_text()
    assert '<body class="wide">' in page and '<main class="doc wide" id="main">' in page
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    assert {"how", "ecoli", "cannot-see", "how-good", "who", "help", "data", "embed"} <= set(ids)
    assert set(re.findall(r'href="#([^"]+)"', page)) <= set(ids)
    assert "Low does not mean clean, or safe to swim." in page


def test_each_page_s_photo_is_copied_with_its_credit_without_a_published_guide(tmp_path):
    # One spot with no guide: copy_photos would copy nothing, so the photos come from copy_page_photos alone.
    bs.write_pages(tmp_path, [{"id": "tarn", "name": "Tarn", "kind": "lake", "days": [], "location": {}}],
                   root="https://example.org/", day="2026-12-05")
    for name, photo, credit in (("clubs.html", "geograph-8375716.jpg", "DS Pugh"),
                                ("partners.html", "geograph-4697219.jpg", "Malc McDonald")):
        page = (tmp_path / name).read_text()
        assert f'<img src="guides/photos/{photo}"' in page, name
        assert (tmp_path / "guides" / "photos" / photo).read_bytes() == (ROOT / "guides" / "photos" / photo).read_bytes()
        caption = re.search(r"<figcaption>(.*?)</figcaption>", page, flags=re.S).group(1)
        assert credit in caption and ">CC BY-SA 2.0</a>" in caption and ">Geograph</a>" in caption, name
    # The worked example went on 8 December 2026 (its address opens For organisations): no link to it is left.
    clubs = (tmp_path / "clubs.html").read_text()
    assert 'href="demo.html"' not in clubs
