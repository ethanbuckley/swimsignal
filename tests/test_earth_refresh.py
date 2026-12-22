"""The prototype map's data refresh: what it keeps, how far back it asks, and what stops it (scripts/earth)."""

import copy
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "scripts" / "earth"
NOW = datetime(2026, 12, 22, 2, 0, tzinfo=UTC)
Z = "%Y-%m-%dT%H:%M:%SZ"


@pytest.fixture
def earth(monkeypatch):
    """The scripts import each other by bare name. Their folder and names are taken away again afterwards."""
    names = ("regions", "readings", "recent", "check")
    held = {n: sys.modules.pop(n) for n in names if n in sys.modules}
    monkeypatch.syspath_prepend(str(FOLDER))
    import check
    import recent
    yield recent, check
    for n in names:
        sys.modules.pop(n, None)
    sys.modules.update(held)


def test_a_late_or_corrected_reading_joins_the_kept_ones(earth):
    recent, _ = earth
    old = [["2026-12-22T00:00:00Z", 1.0], ["2026-12-22T00:30:00Z", 3.0]]
    new = [["2026-12-22T00:15:00Z", 2.0], ["2026-12-22T00:30:00Z", 3.5]]
    assert recent.merge(old, new, "2026-12-22T00:10:00Z") == [["2026-12-22T00:15:00Z", 2.0], ["2026-12-22T00:30:00Z", 3.5]]


def agency(step_min: int, gauges: int, page: int):
    """A stand-in for the Agency's service: every gauge reads every step_min, newest first, one day a question."""
    asked = []

    def get(url, **q):
        asked.append((q["date"], q["_offset"]))
        rows, t = [], NOW
        while t > NOW - timedelta(days=5):
            if t.date().isoformat() == q["date"]:
                rows += [{"dateTime": t.strftime(Z), "measure": f"http://x/id/measures/g{g}", "value": 0.1} for g in range(gauges)]
            t -= timedelta(minutes=step_min)
        return {"items": rows[q["_offset"]:q["_offset"] + page]}
    return get, asked


def test_pages_cross_midnight_and_stop_at_what_is_known(earth, monkeypatch):
    recent, _ = earth
    monkeypatch.setattr(recent, "PAGE", 40)
    get, asked = agency(15, 4, 40)
    back = (NOW - timedelta(hours=5)).strftime(Z)
    got, reached, n = recent.pages("rainfall", back, NOW, get)
    times = {r[0] for r in got["g0"]}
    want = {(NOW - timedelta(minutes=15 * k)).strftime(Z) for k in range(21)}
    assert want <= times and reached <= back
    assert n == len(asked) <= 4 and {d for d, _ in asked} == {"2026-12-22", "2026-12-21"}


def test_a_long_absence_stops_at_the_page_limit_and_says_how_far_it_got(earth, monkeypatch):
    recent, _ = earth
    monkeypatch.setattr(recent, "PAGE", 40)
    monkeypatch.setattr(recent, "MOST_PAGES", 3)
    get, asked = agency(15, 4, 40)
    back = (NOW - timedelta(days=3)).strftime(Z)
    _, reached, n = recent.pages("rainfall", back, NOW, get)
    assert n == len(asked) == 3 and reached > back


@pytest.fixture
def region():
    return json.loads((ROOT / "prototypes" / "swimsignal-earth-2026-12" / "data" / "lakes.json").read_text())


def test_the_committed_reading_would_be_shown(earth, region):
    assert earth[1].problems(region, region) == []


def spoil(doc, how):
    d = copy.deepcopy(doc)
    how(d)
    return d


@pytest.mark.parametrize("how, said", [
    (lambda d: d.update(issued="2026-12-22T01:00Z"), "pollution forecast"),
    (lambda d: d.update(polled="2026-12-22T01:00Z"), "spill record"),
    (lambda d: d["field"].update(start="2026-12-22T09:00Z"), "weather does not start"),
    (lambda d: d["field"].update(hours=60), "weather reaches 60"),
    (lambda d: d["field"]["runs"].update(near="2026-12-20T09:00Z"), "weather model"),
    (lambda d: [g.update(last=["2026-12-21T20:00Z", 1.0]) for g in d["gauges"]], "river gauges"),
    (lambda d: [g.update(last=None) for g in d["rain"]], "0 of 0 working rain gauges"),
    (lambda d: d.update(overflows=d["overflows"][:50]), "overflows fell"),
    (lambda d: d.update(places=[]), "places fell"),
])
def test_old_or_missing_figures_stop_a_refresh(earth, region, how, said):
    assert any(said in p for p in earth[1].problems(spoil(region, how), region)), said


def test_an_older_reading_never_replaces_a_newer_one(earth, region):
    newer = spoil(region, lambda d: d.update(now="2026-12-22T12:00Z"))
    assert "it is older than the one shown" in earth[1].problems(region, newer)
