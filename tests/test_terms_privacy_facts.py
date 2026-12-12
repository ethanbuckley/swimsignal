"""Terms and Privacy, corrected of fact on 12 December 2026 (docs/DESIGN.md, "Terms and Privacy corrected of fact").
The Coverage page lost its lists on 8 December, so no sentence may send a reader there for a water's data, and the
Scotland trial is named where the forecast's reach is said."""
from pathlib import Path

PAGES = Path(__file__).resolve().parents[1] / "src" / "dipcast" / "pages"
TERMS = (PAGES / "terms.html").read_text()
PRIVACY = (PAGES / "privacy.html").read_text()


def _credit(name: str) -> str:
    """The data credit line that opens with this body's name."""
    start = TERMS.index(f"<li><b>{name}</b>")
    return TERMS[start:TERMS.index("</li>", start)]


def test_terms_say_the_scottish_trial_where_they_say_what_swimsignal_is():
    assert ("affects a spot on a river or lake in England, and some in Scotland as a trial, now and over the next "
            "few days.") in TERMS


def test_no_credit_sends_a_reader_to_the_coverage_page_for_a_waters_data():
    assert "Coverage page" not in TERMS
    shown = "shown on each water's own page as official information, never in a SwimSignal forecast"
    for body in ("Natural Resources Wales", "SEPA", "Environmental Protection Agency (Ireland)", "DAERA"):
        assert shown in _credit(body), body


def test_the_nrw_credit_claims_no_forecast_the_snapshot_never_holds():
    line = _credit("Natural Resources Wales")
    assert "Welsh bathing waters, their ratings and latest in-season samples, shown on each water's own page" in line
    assert "pollution-risk forecasts" not in line


def test_the_epa_credit_says_its_data_is_on_each_irish_waters_page():
    line = _credit("Environmental Protection Agency (Ireland)")
    assert ("bathing waters in the Republic of Ireland, their ratings, latest samples and the restrictions in force, "
            "shown on each water's own page as official information") in line
    assert 'href="samples.html#ireland"' in line


def test_the_country_boundaries_credit_says_the_clicked_point_forecast_not_the_overflow_data():
    line = _credit("Country boundaries.")
    assert ("where a point clicked on the map is in Wales, Scotland or Northern Ireland, which the forecast for a "
            "clicked point does not cover.") in line
    assert "overflow data" not in line


def test_privacy_says_only_a_waters_page_asks_the_ea_data_service():
    assert "Coverage page" not in PRIVACY
    assert ("One more service is asked only when you choose to, on a bathing water's page: "
            "<b>the data service at environment.data.gov.uk</b>. Opening \"Today's EA advice\" on a bathing water's "
            "page loads the Environment Agency's own panel for that site from it;") in PRIVACY
    assert "Welsh bathing waters" not in PRIVACY and "naturalresources.wales/footer-links/privacy-notice" not in PRIVACY
    assert ('The <a href="https://www.gov.uk/government/organisations/environment-agency/about/personal-information-'
            'charter">Environment Agency\'s personal information charter</a> applies.') in PRIVACY
