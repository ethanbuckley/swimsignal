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
    for name in ("clubs.html", "partners.html", "about.html"):
        page = (PAGES / name).read_text()
        assert '<body class="wide">' in page and '<main class="doc wide" id="main">' in page, name
        assert page.count('<div class="wide-body">') == 1 and page.count('<div class="wide-text">') == 1, name
        rail = re.search(r'<nav class="rail" aria-label="On this page">(.*?)</nav>', page, flags=re.S).group(1)
        ids = set(re.findall(r'\bid="([^"]+)"', page))
        targets = re.findall(r'href="#([^"]+)"', rail)
        assert len(targets) >= 5 and set(targets) <= ids, (name, set(targets) - ids)


def test_each_page_s_photo_is_copied_with_its_credit_without_a_published_guide(tmp_path):
    # One spot with no guide: copy_photos would copy nothing, so the photos come from copy_page_photos alone.
    bs.write_pages(tmp_path, [{"id": "tarn", "name": "Tarn", "kind": "lake", "days": [], "location": {}}],
                   root="https://example.org/", day="2026-12-05")
    for name, photo, credit in (("clubs.html", "geograph-8242017.jpg", "Anthony Parkes"),
                                ("partners.html", "geograph-4697219.jpg", "Malc McDonald")):
        page = (tmp_path / name).read_text()
        assert f'<img src="guides/photos/{photo}"' in page, name
        assert (tmp_path / "guides" / "photos" / photo).read_bytes() == (ROOT / "guides" / "photos" / photo).read_bytes()
        caption = re.search(r"<figcaption>(.*?)</figcaption>", page, flags=re.S).group(1)
        assert credit in caption and ">CC BY-SA 2.0</a>" in caption and ">Geograph</a>" in caption, name
    # The worked example, linked once, now under the opening's photo.
    clubs = (tmp_path / "clubs.html").read_text()
    assert clubs.count('href="demo.html"') == 1 and "four bathing waters on Windermere" in clubs.split("<figcaption>")[1]
