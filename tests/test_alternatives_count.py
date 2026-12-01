"""scripts/alternatives_count.py: the count of raised place-days with nowhere lower-risk on the page."""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import alternatives_count as ac  # noqa: E402


def _issued(levels_by_issue: dict[str, dict[str, dict]]) -> pd.DataFrame:
    rows = []
    for at, recs in levels_by_issue.items():
        for spot, rec in recs.items():
            rows.append({"issue_id": f"x-{at}", "issued_at": pd.Timestamp(at, tz="UTC"), "commit": "x", "source": "issued",
                         "spot": spot, "record": json.dumps(rec)})
    return pd.DataFrame(rows)


SPOTS = [{"id": "a", "lat": 54.0, "lon": -2.0, "area": "N"}, {"id": "b", "lat": 54.1, "lon": -2.0, "area": "N"},   # 7 miles
         {"id": "c", "lat": 54.4, "lon": -2.0, "area": "N"}]                                                      # 28 miles


def test_the_decision_issue_is_the_last_before_eight_uk_time():
    d = _issued({"2026-11-10T06:00": {"a": {"level": "low"}}, "2026-11-10T07:59": {"a": {"level": "high"}},
                 "2026-11-10T09:00": {"a": {"level": "low"}}, "2026-11-11T10:00": {"a": {"level": "low"}}})
    days = ac.decision_issues(d)
    assert list(days["issue_id"]) == ["x-2026-11-10T07:59"], "a day with no issue before 08:00 is left out"


def test_lower_means_below_this_one_and_below_high_with_no_notice_or_poor_rating():
    assert ac.is_alternative({"level": "moderate"}, 3, count_clear=False)
    assert not ac.is_alternative({"level": "moderate"}, 1, count_clear=False), "moderate is not lower than moderate"
    assert not ac.is_alternative({"level": "high"}, 3, count_clear=False), "high is never offered"
    assert not ac.is_alternative({"level": "low", "rating": "poor 2025"}, 3, count_clear=False)
    assert not ac.is_alternative({"level": "low", "official": {"brief": "advice"}}, 3, count_clear=False)
    assert not ac.is_alternative({"level": "no overflows"}, 3, count_clear=False)
    assert ac.is_alternative({"level": "no overflows"}, 3, count_clear=True)


def test_the_page_widens_to_the_nearest_eight_where_fewer_than_three_are_within_twenty_miles():
    d = _issued({"2026-11-10T07:00": {"a": {"level": "high"}, "b": {"level": "high"}, "c": {"level": "low"}}})
    out = ac.count(d, SPOTS)
    rows = {p["id"]: p for p in out["place_rows"]}
    assert rows["a"]["raised_days"] == 1 and rows["a"]["no_lower_within_20_miles_days"] == 1
    assert rows["a"]["stranded_days"] == 0, "only b within 20 miles, so the page lists the nearest eight, c among them"
    assert out["raised_place_days"] == 2 and out["stranded_place_days"] == 0
