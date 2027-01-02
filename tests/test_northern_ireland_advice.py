"""Season-long advice against bathing stays on a Northern Irish water's lines after the year it was given for."""

from datetime import date

from dipcast import northern_ireland as ni

SITE = {"id": "daera-30203", "code": 30203, "name": "Rea's Wood", "kind": "inland", "candidate": False, "inactive": False,
        "profile": "https://www.daera-ni.gov.uk/x", "indicator": {}, "sampled_at": None}


def _advice(day: date, site: dict = SITE) -> list[str]:
    return [x for x in ni.card_lines(site, {"fetched_at": f"{day}T09:00:00+00:00"}, day) if "against bathing" in x]


def test_the_warning_does_not_leave_the_page_at_new_year():
    during, after, summer = (_advice(d) for d in (date(2026, 12, 31), date(2027, 1, 1), date(2027, 7, 1)))
    assert len(during) == len(after) == len(summer) == 1
    assert during[0].startswith("DAERA advises against bathing here for the 2026 bathing season")
    # Once the year has turned it says what was advised and when, and that later advice has not been read.
    assert after == summer and after[0].startswith("DAERA advised against bathing here for the whole 2026 bathing season")
    assert "has not been read here" in after[0] and ni.ABOUT in after[0]
    assert _advice(date(2027, 1, 1), {**SITE, "code": 1}) == []
