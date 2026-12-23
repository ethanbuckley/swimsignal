"""The forecast scorecard (dipcast/scorecard.py, scorecard.html): its counts are the published rows', misses are named, a day
that could not be checked is not called quiet, and a forecast with a read date still to come shows the date and no score."""

import json
import sys
from datetime import date
from pathlib import Path

from dipcast import scorecard

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
HEAD = "# note\nspot_id,day,lead,issued_at,forecast,observed,climatology,covered,reason,version\n"
SPOTS = [{"id": "tarn", "name": "The <Tarn>"}, {"id": "weir", "name": "Weir"}, {"id": "ford", "name": "Ford"}]


def _row(spot, day, forecast, observed, lead=1, clim=0.1):
    return f"{spot},{day},{lead},,{forecast},{observed},{clim},1,,\n"


def _site(tmp_path, rows, live=None):
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "verification_spots_live.csv").write_text(HEAD + "".join(rows))
    (tmp_path / "data" / "verification.json").write_text(json.dumps({"live": live or {}}))
    return tmp_path


def _page(tmp_path, today=date(2026, 12, 23)):
    import build_site
    build_site.write_scorecard(tmp_path, None, "https://example.org/", SPOTS, today)
    return (tmp_path / "scorecard.html").read_text()


ROWS = [_row("tarn", "2026-12-20", 0.10, 0.80), _row("weir", "2026-12-20", 0.50, 0.45), _row("ford", "2026-12-20", 0.72, 0.02),
        _row("tarn", "2026-12-20", 0.90, 0.80, lead=0),          # another lead: not counted
        _row("tarn", "2026-12-19", 0.10, ""),                    # not checked
        _row("tarn", "2026-12-18", 0.10, 0.05), _row("weir", "2026-12-18", 0.394, 0.394, clim=0.5)]


def test_counts_are_the_rows_at_the_day_before_and_the_sites_own_rounding(tmp_path):
    rows = scorecard.read_rows(_site(tmp_path, ROWS) / "data" / "verification_spots_live.csv")
    assert scorecard.counts(rows) == {"checked": 5, "hit": 1, "miss": 1, "false": 1, "quiet": 2}
    assert scorecard.simple_guess(rows) == {"hit": 0, "false": 1}
    # The page shows 0.396 as 40, which is High risk, so it counts as a warning; 0.394 is shown as 39 and does not.
    rows = scorecard.read_rows(_site(tmp_path, [_row("tarn", "2026-12-20", 0.396, 0.394)]) / "data" / "verification_spots_live.csv")
    assert scorecard.counts(rows) == {"checked": 1, "hit": 0, "miss": 0, "false": 1, "quiet": 0}


def test_the_page_names_misses_first_and_says_which_day_was_not_checked(tmp_path):
    html = _page(_site(tmp_path, ROWS))
    day = html[html.index("Sun 20 Dec"):html.index("Sat 19 Dec")]
    assert day.index("Missed") < day.index("False alarm") < day.index("Warned, and it happened")
    assert '<a href="spot/tarn/">The &lt;Tarn&gt;</a></th><td>Low</td><td>Very high</td>' in day
    assert "1 missed, 1 warned, 1 false alarm. 3 places checked." in day
    assert "<b>Sat 19 Dec</b><span>Not checked" in html
    assert "<b>Fri 18 Dec</b><span>No High risk, and no warnings. 2 places checked." in html
    assert "spills put a place at High risk 2 times. The forecast made the day before had warned of 1 and missed 1." in html
    assert "No summer is in it yet" in html and "kept back" not in html


def test_the_planned_test_season_is_left_out(tmp_path):
    html = _page(_site(tmp_path, [*ROWS, _row("ford", "2027-06-01", 0.9, 0.9)]), date(2027, 6, 2))
    assert "had warned of 1 and missed 1." in html and "1 Jun" not in html
    assert "May to September 2027 is left out" in html


def test_forecasts_not_yet_scored_give_a_date_and_an_overdue_one_says_so(tmp_path):
    site = _site(tmp_path, ROWS)
    html = _page(site)
    for d in ("10 Jun 2027", "1 Apr 2028", "1 Feb 2027", "16 Feb 2027"):
        assert f"Live score: due from {d}." in html, d
    late = _page(site, date(2027, 2, 1))
    assert "Live score: was due from 1 Feb 2027. It is not on this page yet." in late and "due from 16 Feb 2027." in late
    for o in scorecard.OTHERS:
        assert (ROOT / "docs" / o["record"]).is_file()


def test_the_live_scores_are_verification_jsons(tmp_path):
    lead = {"lead": 1, "hit_rate": 0.402, "warnings_true": None}
    live = {"warning_table": {"by_lead": [lead], "first_day": "2026-09-29", "last_day": "2026-12-22", "n_overflow_days": 1000, "n_spill_overflow_days": 60},
            "simple_refs": {"cells": [{"company": "All companies", "leads": "0", "verdict": {"persistence": "unclear"}}]},
            "ecoli_live": {"warning_table": {"n": 27, "hits": 0, "misses": 2, "false_alarms": 4, "too_few_to_judge": True}}}
    html = _page(_site(tmp_path, ROWS, live))
    assert '<th scope="row">The day before</th><td class="num">40%</td><td class="num">–</td>' in html
    assert "At single overflows it misses most spills." in html and "is not shown to do better or worse than a rule anyone could use" in html
    assert "warned of none of those 2 and gave 4 false alarms. That is too few to judge." in html
    lead["hit_rate"] = 0.6
    assert "misses most spills" not in _page(_site(tmp_path, ROWS, live))


def test_without_the_rows_the_page_says_so(tmp_path):
    html = _page(tmp_path)
    assert "The day-by-day record is not in this update of the site." in html and "River level, next 3 days" in html
    # An unreadable file is a missing one: the page says so and the build goes on.
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "verification.json").write_text("xxx")
    (tmp_path / "data" / "verification_spots_live.csv").write_text("")
    assert _page(tmp_path) == html
