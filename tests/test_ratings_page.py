"""ratings.html: this year's bathing water ratings in England and Wales against last year's (dipcast.ratings_page)."""

import json
import re
import sys
from html import unescape
from pathlib import Path

from dipcast import coastal, ratings_page, wales

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
LEVEL_WORDS = re.compile(r"\b(low|moderate|high|very high) risk\b", re.I)


def _snaps():
    c = {"sites": [
        {"id": "a", "name": "Alpha Bay", "rating_history": [[2026, "Poor"], [2025, "Sufficient"], [2024, "Good"]]},
        {"id": "b", "name": "Beta Sands", "rating_history": [[2026, "Excellent"], [2025, "Good"]]},
        {"id": "c", "name": "Gamma <Cove>", "rating_history": [[2026, "Good"], [2024, "Good"]]},      # none in 2025
        {"id": "d", "name": "Delta", "rating_history": [[2025, "Good"]]},                              # none this year: left out
        {"id": "e", "name": "Epsilon"}]}
    w = {"sites": [{"id": "w1", "name": "Aber", "rating_history": [[2026, "Poor"], [2025, "Poor"]]}]}
    spots = [{"id": "bw-x", "name": "River Ex", "classification": {"history": [[2026, "good"], [2025, "poor"]]}},
             {"id": "plain", "name": "No rating"}]
    return c, w, spots


def test_rows_compare_the_newest_year_with_the_one_before():
    c, w, spots = _snaps()
    rows = ratings_page.rows(c, w, spots, {"a", "b", "w1"}, {"bw-x"})
    assert [(r["name"], r["now"], r["before"], r["href"]) for r in rows] == [
        ("Aber", "Poor", "Poor", "water/w1/"), ("Alpha Bay", "Poor", "Sufficient", "water/a/"),
        ("Beta Sands", "Excellent", "Good", "water/b/"), ("Gamma <Cove>", "Good", None, None),
        ("River Ex", "Good", "Poor", "spot/bw-x/")]
    assert ratings_page.rows(None, None, None) == [] and ratings_page.body([]) == ""


def test_the_page_lists_poor_lower_higher_and_unrated_last_year_with_no_level_of_its_own():
    rows = ratings_page.rows(*_snaps(), {"a", "b", "w1"}, {"bw-x"})
    body = ratings_page.body(rows)
    text = unescape(re.sub(r"<[^>]+>", " ", body))
    assert "<h1>Bathing water ratings, 2026: what changed</h1>" in body
    assert "5 waters in England and Wales have a 2026 rating. 2 are rated Poor, 1 were rated lower than in 2025 and 2 higher." in text
    assert "<h2>Rated Poor in 2026 (2)</h2>" in body and '<a href="water/a/">Alpha Bay</a>, Sufficient in 2025' in body
    assert '<a href="water/w1/">Aber</a>, also Poor in 2025' in body
    assert "<h2>Rated lower than in 2025 (1)</h2>" in body and "<h2>Rated higher than in 2025 (2)</h2>" in body
    assert '<a href="spot/bw-x/">River Ex</a>: Poor to Good' in body
    assert "<h2>No rating in 2025 (1)</h2>" in body and "Gamma &lt;Cove&gt;: Good" in body and "Delta" not in body
    assert "It is not a forecast and not a test of today's water." in text
    assert not LEVEL_WORDS.search(text) and not re.search(r"lv-|--(low|moderate|high|veryhigh)", body)
    assert "2026 bathing water ratings for England and Wales" in ratings_page.description(rows)


def test_the_build_writes_the_page_from_the_committed_ratings_and_lists_it_in_the_sitemap(tmp_path):
    import build_site as bs
    cat = json.loads(coastal.FALLBACK.read_text())
    c = {"sites": coastal.parse(cat["items"], [], coastal.instant(cat["fetched_at"]))}
    w = {"sites": wales.parse_sites(json.loads(wales.SNAPSHOT.read_text())["site_items"])}
    assert coastal.attach_rating_history(c) == 426 and coastal.attach_rating_history(w, coastal.WALES_RATINGS) == 114
    cls = json.loads(bs.CLASSIFICATIONS.read_text())["sites"]
    spots = [{"id": "bw-" + k, "name": v["name"]} for k, v in cls.items()]
    bs.attach_classifications(spots)
    n = bs.write_ratings(tmp_path, c, w, spots, "https://swimsignal.co.uk/", None, [s["id"] for s in c["sites"] + w["sites"]])
    html = (tmp_path / "ratings.html").read_text()
    assert n == 577 and "<title>Bathing water ratings, 2026: what changed · SwimSignal</title>" in html
    assert 'rel="canonical" href="https://swimsignal.co.uk/ratings.html"' in html and "{{" not in html
    assert "<h2>Rated Poor in 2026 (37)</h2>" in html
    assert ">Robin Hoods Bay</a>, Sufficient in 2025" in html and ">Cemaes</a>, Sufficient in 2025" in html
    # No rating held: no page, and an old one is removed.
    assert bs.write_ratings(tmp_path, {"sites": []}, None, [], "https://swimsignal.co.uk/") == 0
    assert not (tmp_path / "ratings.html").exists()
