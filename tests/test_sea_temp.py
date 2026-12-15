"""The sea temperature line (src/dipcast/sea_temp.py): the day means, which waters get it, when the provisional line
stays, and the words."""

import html
import json
from datetime import UTC, datetime, timedelta

from dipcast import coastal, sea_temp

NOW = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
CHECKED = next(iter(sea_temp.waters()))          # one of the 368 coastal waters the check scored


def _doc(age_h=2.0, days=None, site=CHECKED):
    days = days or {"2026-12-07": 9.9, "2026-12-08": 10.49, "2026-12-09": 10.5, "2026-12-10": 11.2}
    return {"fetched_at": (NOW - timedelta(hours=age_h)).isoformat(), "sites": {site: days}}


def _attach(doc, sites):
    return sea_temp.attach(sites, NOW, source="https://example.invalid/sea_temp.json", fetch=lambda u: json.dumps(doc))


def test_368_checked_coastal_waters_and_no_estuary():
    w = sea_temp.waters()
    assert len(w) == 368 and all(x["km"] <= 3.0 for x in w.values())


def test_daily_means_need_every_uk_hour():
    t0 = datetime(2026, 6, 30, 23, tzinfo=UTC)          # 1 July 00:00 BST
    times = [t0 + timedelta(hours=h) for h in range(48)]
    vals = [14.0] * 24 + [12.0] * 23 + [None]
    assert sea_temp.daily_means(times, vals) == {"2026-07-01": 14.0}
    assert sea_temp.hours_in_day(datetime(2026, 3, 29).date()) == 23


def test_attach_from_today_rounded_half_up(monkeypatch):
    monkeypatch.delenv(sea_temp.AHEAD_ENV, raising=False)
    s = [{"id": CHECKED}, {"id": "not-checked"}]
    h = _attach(_doc(), s)
    assert h == {"state": "shown", "age_h": 2.0, "shown": 1, "days": 5, "checked_ahead": False,
                 "from": "release"}
    assert s[0]["sea_temp"]["days"] == [["2026-12-08", 10], ["2026-12-09", 11], ["2026-12-10", 11]]
    assert "sea_temp" not in s[1]


def test_old_missing_or_todayless_file_leaves_the_provisional_line():
    for doc in (_doc(age_h=49), _doc(days={"2026-12-07": 10.0})):
        s = [{"id": CHECKED}]
        _attach(doc, s)
        assert "sea_temp" not in s[0]
    s = [{"id": CHECKED}]
    assert sea_temp.attach(s, NOW, source="off")["state"] == "off" and "sea_temp" not in s[0]
    assert sea_temp.attach(s, NOW, source="/no/such/file.json")["state"] == "unavailable"


def test_the_build_reads_the_release_file_unless_told_otherwise(monkeypatch):
    asked = []

    def fetch(u):
        asked.append(u)
        return json.dumps(_doc())
    for value, want in ((None, sea_temp.DEFAULT_URL), ("", sea_temp.DEFAULT_URL), ("https://example.invalid/x.json", "https://example.invalid/x.json")):
        if value is None:
            monkeypatch.delenv(sea_temp.ENV, raising=False)
        else:
            monkeypatch.setenv(sea_temp.ENV, value)
        s = [{"id": CHECKED}]
        assert sea_temp.attach(s, NOW, fetch=fetch)["shown"] == 1 and asked[-1] == want
    monkeypatch.setenv(sea_temp.ENV, "off")
    s = [{"id": CHECKED}]
    assert sea_temp.attach(s, NOW, fetch=fetch) == {"state": "off", "shown": 0} and len(asked) == 3


def test_the_line_says_model_error_and_never_safe():
    s = {"id": CHECKED, "water_temp_est": {"temp_c": 12, "date": "2026-12-08", "route": "sea_air_curve"}}
    _attach(_doc(), [s])
    text = coastal.water_line(s)
    assert text.startswith("Sea about 10 °C on Tue 8 Dec (Copernicus sea model")
    assert "Next days: Wed 11 °C, Thu 11 °C." in text and "within 1.6 °C" in text and "not measured" in text
    for t in (text, sea_temp.NOTE_HTML):
        assert "safe" not in t.lower()
    assert "doi.org/10.48670/moi-00054" in sea_temp.NOTE_HTML


def test_the_line_carries_its_days_for_the_page_to_say_again_after_midnight():
    s = {"id": CHECKED, "water_temp_est": {"temp_c": 12, "date": "2026-12-08", "route": "sea_air_curve"}}
    _attach(_doc(), [s])
    data = json.loads(sea_temp.day_data(s["sea_temp"]))
    assert [d for d, _ in data["days"]] == ["2026-12-08", "2026-12-09", "2026-12-10"]
    # The script rebuilds the line from these parts, so they must make the build's own line.
    text = coastal.water_line(s)
    assert text.startswith(f"Sea about 10 °C on Tue 8 Dec {data['what']} Next days:") and text.endswith(data["note"])
    span = [x for x in coastal.card_lines({**s, "kind": "coast", "rating": None, "advice": {"state": "none"}}, {}, none=True)
            if "data-sea=" in x]
    assert len(span) == 1 and span[0].endswith(f"{html.escape(text)}</span>")


def test_without_the_file_the_provisional_line_is_unchanged():
    s = {"id": CHECKED, "water_temp_est": {"temp_c": 12, "date": "2026-12-08", "route": "sea_air_curve", "typical_c": None}}
    assert coastal.water_line(s).startswith("Water about 12 °C on 8 Dec: estimated from")


SIX = {"2026-12-08": 10.4, "2026-12-09": 10.6, "2026-12-10": 11.0, "2026-12-11": 11.0, "2026-12-12": 11.6,
       "2026-12-13": 12.0}


def test_switch_off_keeps_the_7_dec_line(monkeypatch):
    monkeypatch.delenv(sea_temp.AHEAD_ENV, raising=False)
    s = [{"id": CHECKED}]
    _attach(_doc(days=SIX), s)
    assert len(s[0]["sea_temp"]["days"]) == 5 and "checked_ahead" not in s[0]["sea_temp"]
    assert sea_temp.AHEAD_NOTE not in sea_temp.line(s[0]["sea_temp"])


def test_switch_on_gives_only_the_days_sea_leads_passed(monkeypatch):
    monkeypatch.setenv(sea_temp.AHEAD_ENV, "1")
    s = [{"id": CHECKED}]
    h = _attach(_doc(days=SIX), s)
    assert h["days"] == 3 and h["checked_ahead"] is True
    assert s[0]["sea_temp"]["days"] == [["2026-12-08", 10], ["2026-12-09", 11], ["2026-12-10", 11]]
    text = sea_temp.line(s[0]["sea_temp"])
    assert "Next days: Wed 11 °C, Thu 11 °C." in text and text.endswith(sea_temp.AHEAD_NOTE)
    assert "safe" not in text.lower() and "\u2014" not in text
    assert json.loads(sea_temp.day_data(s[0]["sea_temp"]))["note"].endswith(sea_temp.AHEAD_NOTE)
    only_today = {**s[0]["sea_temp"], "days": s[0]["sea_temp"]["days"][:1]}
    assert sea_temp.AHEAD_NOTE not in sea_temp.line(only_today)   # no forecast days, no forecast note


def test_checked_days_match_the_sea_leads_record():
    rec = json.loads((sea_temp.WATERS.parents[2] / "docs" / "sea-temp" / "leads.json").read_text())
    assert rec["days_ahead_shown"] == sea_temp.CHECKED_AHEAD
