"""A polish pass on the prose pages and the Lab (docs/DESIGN.md, 11 December 2026): sentences that no longer matched
the site, said once each."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "src" / "dipcast" / "pages"
LAB = ROOT / "prototypes" / "research-lab"
sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402


def test_coverage_names_no_directory_or_list_it_no_longer_has():
    # The directories left the page on 8 December 2026; two sentences still sent readers to them.
    s = (PAGES / "coverage.html").read_text()
    assert "under a site in the directory" not in s
    assert "Opening the list below" not in s
    assert "SwimSignal does not yet issue Welsh forecasts.</p>" in s


def test_about_says_the_winter_test_of_the_e_coli_estimate():
    s = (PAGES / "about.html").read_text()
    assert "sampling season only" not in s
    assert "A winter test at river monitoring points found its chance there too low." in s


def test_organisations_says_the_scottish_trial_where_it_lists_the_activities():
    s = (PAGES / "clubs.html").read_text()
    assert "rowing on rivers and lakes in England, and some in Scotland as a trial." in s


def test_the_not_found_page_sits_on_the_headers_frame():
    s = build_site.not_found_page("https://example.org/")
    assert '<body class="wide">' in s
    assert '<main class="doc wide" id="main"><div class="opening"><div><h1>No page at this address</h1>' in s


def test_the_lab_counts_say_england_where_they_leave_out_scotland():
    # Exhibits 2 and 6 read spots.csv and spots-osm.csv: 121 English spots, not the 141 the home page counts.
    pollution = (LAB / "pollution" / "pollution.js").read_text()
    assert "Every listed swim spot in England (white)" in pollution
    assert "spots in England`;" in pollution
    assert "listed spots in England. `" in (LAB / "overflow-ledger" / "ledger.js").read_text()
