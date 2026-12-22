"""Coverage, Testing, Feedback, Support, Terms and Privacy on About's wide frame (docs/DESIGN.md, "Six prose pages on
the wide frame", 5 December 2026)."""
import re
from pathlib import Path

PAGES = Path(__file__).resolve().parents[1] / "src" / "dipcast" / "pages"
SIX = ("coverage", "testing", "feedback", "support", "terms", "privacy")


def read(name: str) -> str:
    return (PAGES / f"{name}.html").read_text()


def test_the_six_pages_opt_in_to_the_wide_frame():
    for name in SIX:
        html = read(name)
        assert '<body class="wide">' in html, name
        assert html.count('<main class="doc wide" id="main">') == 1, name


def test_a_written_rail_points_at_sections_on_its_own_page():
    """Coverage, Testing and Support have four or more sections and a rail written in the page."""
    for name in ("coverage", "testing", "support"):
        html = read(name)
        rail = re.search(r'<nav class="rail" aria-label="On this page">(.*?)</nav>', html, re.DOTALL)
        assert rail, name
        targets = re.findall(r'href="#([^"]+)"', rail[1])
        assert len(targets) >= 4, name
        for t in targets:
            assert html.count(f'id="{t}"') == 1 and re.search(rf'<(h2|section)\b[^>]* id="{re.escape(t)}"', html), (name, t)


def test_coverage_has_no_folds():
    """The five lists folded on the coverage page went on 8 December 2026: each water is its own page."""
    assert "<details" not in read("coverage")


def test_terms_and_privacy_keep_the_headings_the_build_and_other_pages_rely_on():
    """The build adds sections before these headings (reviews.py, with_support, with_ask, with_actions, with_push), and
    other pages link to the ids, so the design pass left every heading as it was. Their rail is the script's."""
    terms, privacy = read("terms"), read("privacy")
    assert "<h2>Changes to these terms</h2>" in terms
    assert '<h2 id="data">' in terms and 'id="responsibility"' in terms
    assert "<h2>The server version</h2>" in privacy
    assert re.search(r"<h2>If alerts are added</h2>\s*<p>", privacy)
    for html in (terms, privacy):
        assert '<nav class="rail" aria-label="On this page" data-headings hidden><p>On this page</p><ul></ul></nav>' in html
        assert html.index('<div class="wide-text">') < html.index("<h2") < html.index("</main>")


def test_feedback_keeps_its_form():
    """The fields, their names and limits, and the address are as they were; ?type=fix came on 22 December 2026."""
    html = read("feedback")
    for field in ('<select id="kind">', '<input id="spot" maxlength="160"', '<select id="decision">',
                  '<textarea id="message" required maxlength="1500"', '<section id="prepared" class="panel" hidden',
                  '<textarea id="email-preview" readonly>', 'id="copy"', 'id="email-link"', 'id="copy-status"'):
        assert html.count(field) == 1, field
    assert re.findall(r'<option value="(\w+)">', html) == ["feedback", "spot", "problem", "guide", "fix"]
    assert "if (['feedback','spot','problem','guide','fix'].includes(params.get('type'))) $('kind').value = params.get('type');" in html
    assert "href:'mailto:hello@swimsignal.co.uk?subject=' + encodeURIComponent(subject)" in html
