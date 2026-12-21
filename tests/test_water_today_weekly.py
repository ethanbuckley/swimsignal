"""Water Today's fixed weekly page: what stops it being made, what it may name, and that feed text stays text."""

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.water_today import build, weekly

NOW = pd.Timestamp("2026-12-21 21:30", tz="UTC")
A, B = weekly.week_of(NOW)
WEEK = weekly.OUT / "2026-12-20"
NASTY = "<img src=x onerror=\"alert(1)\">'&</script>"


def feeds(n=10):
    """Nine healthy companies with ten overflows each, read every three hours for sixteen days."""
    co = [f"Company {k}" for k in range(9)]
    at = pd.date_range(end=NOW - pd.Timedelta(minutes=20), periods=8 * 17, freq="3h")
    polls = pd.DataFrame([{"fetched_at": t, "company": c, "n_rows": n, "n_known": n, "feed_age_h": 0.1} for t in at for c in co])
    ids = [(c, f"{c}/{i}") for c in co for i in range(n)]
    latest = pd.DataFrame([{"site_id": s, "company": c, "status": 0, "latest_event_start": NOW - pd.Timedelta(days=2), "latest_event_end": NOW - pd.Timedelta(days=1.9), "lat": 52.0, "lon": -1.0,
                            "receiving_watercourse": "River Test", "last_updated": at[-1] - pd.Timedelta(minutes=5), "fetched_at": at[-1]} for c, s in ids])
    cov = pd.DataFrame([{"site_id": s, "day": d, "n_known": 8, "n_unknown": 0, "n_stale": 0} for _, s in ids for d in pd.date_range("2026-12-05", "2026-12-21")])
    hist = latest[["site_id", "status", "latest_event_start", "latest_event_end", "fetched_at"]].assign(first_fetched_at=NOW - pd.Timedelta(days=1.8))
    return latest, cov, polls, hist


def why(latest, cov, polls, hist, now=NOW):
    return weekly.problems(latest, cov, polls, hist, A, B, now)


def test_the_week_is_monday_to_sunday_in_uk_days():
    assert [str(x) for x in (A, B)] == ["2026-12-14 00:00:00+00:00", "2026-12-21 00:00:00+00:00"]
    a, b = weekly.week_of(pd.Timestamp("2026-10-27 12:00", tz="UTC"))       # the clocks go back on the Sunday
    assert (b - a) == pd.Timedelta(hours=7 * 24 + 1)
    assert weekly.week_of(pd.Timestamp("2026-12-20 23:00", tz="UTC"))[1] == pd.Timestamp("2026-12-14", tz="UTC")     # Sunday is not over
    with pytest.raises(ValueError):
        weekly.week_of(NOW, "2026-12-19")


def test_healthy_feeds_make_a_page():
    assert why(*feeds()) == []


def test_old_data_makes_no_page():
    f = feeds()
    assert any("last read 8 hours ago" in x for x in why(*f, now=NOW + pd.Timedelta(hours=7.7)))
    assert any("more than 7 days ago" in x for x in why(*f, now=B + pd.Timedelta(days=7, hours=1)))


def test_one_company_stopping_is_enough():
    latest, cov, polls, hist = feeds()
    late = polls["company"].eq("Company 3") & (polls["fetched_at"] > NOW - pd.Timedelta(hours=15))
    got = why(latest, cov, polls.assign(n_rows=polls["n_rows"].where(~late, 0)), hist)
    assert got and all(x.startswith("Company 3") for x in got)
    assert any("not read again 12 hours after" in x for x in got) and any("hours ago" in x for x in got)


def test_a_feed_that_answers_but_has_frozen_makes_no_page():
    latest, cov, polls, hist = feeds()
    frozen = latest.assign(last_updated=latest["last_updated"].where(latest["company"].ne("Company 3"), NOW - pd.Timedelta(days=2)))
    assert why(frozen, cov, polls, hist) == ["Company 3: only 0% of its overflows have a current reading."]


def test_a_gap_a_thin_day_and_a_missing_company_make_no_page():
    latest, cov, polls, hist = feeds()
    hole = polls["fetched_at"].between(A + pd.Timedelta(hours=20), A + pd.Timedelta(hours=30)) & polls["company"].eq("Company 1")
    assert [x for x in why(latest, cov, polls[~hole], hist) if "Company 1: a gap of" in x]
    thin = cov["day"].eq("2026-12-16") & cov["site_id"].isin(["Company 2/0", "Company 2/1"])
    assert why(latest, cov.assign(n_stale=np.where(thin, 8, 0)), polls, hist) == ["Company 2: under 90% of its overflows had a current reading on 16 December."]
    assert any("8 company feeds" in x for x in why(latest, cov, polls[polls["company"].ne("Company 8")], hist))
    gone = cov[~(cov["day"].eq("2026-12-16") & cov["site_id"].str.startswith("Company 2/"))]
    assert any("Company 2: under 90%" in x for x in why(latest, gone, polls, hist))


def test_times_in_the_future_make_no_page():
    latest, cov, polls, hist = feeds()
    assert "A discharge is dated later than now." in why(latest, cov, polls, hist.assign(latest_event_start=NOW + pd.Timedelta(days=1)))
    assert any("a clock is wrong" in x for x in why(latest, cov, polls, hist, now=NOW - pd.Timedelta(hours=2)))


def test_a_refusal_writes_nothing(tmp_path):
    latest, cov, polls, hist = feeds()
    for name, t in zip(weekly.FILES, (latest, hist, cov, polls)):
        t.to_parquet(tmp_path / name)
    out = tmp_path / "out"
    run = lambda now, *more: weekly.main([str(tmp_path), "--out", str(out), "--now", str(now), *more])
    assert run(NOW + pd.Timedelta(hours=9)) == 1 and not out.exists()
    assert run(NOW, "--week", "2026-12-27") == 1 and not out.exists()
    assert run(NOW) == 0 and (out / "2026-12-20" / "index.html").exists()


@pytest.fixture(scope="module")
def nasty():
    latest, cov, polls, hist = feeds()
    latest = latest.assign(receiving_watercourse=[NASTY if i % 2 else f"=HYPERLINK(1) {i}" for i in range(len(latest))])
    places = build.Places(json.loads((build.PROTO / "data" / "catchments.json").read_text()))
    return weekly.figures(latest, hist, cov, polls, places, A, B)


def test_feed_text_is_only_ever_text(nasty):
    page = weekly.page(nasty)
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&#x27;&amp;&lt;/script&gt;" in page
    assert "<img" not in page and page.count("</script>") == 1
    assert "\n=" not in weekly.rivers_csv(nasty) and "\n'=Hyperlink" in weekly.rivers_csv(nasty)


def test_a_written_week_changes_only_with_a_correction(tmp_path, nasty):
    f = weekly.write(nasty, tmp_path)
    before = (f / "index.html").read_bytes()
    weekly.write(nasty, tmp_path)
    assert (f / "index.html").read_bytes() == before
    changed = {**nasty, "unnamed": 5}
    with pytest.raises(FileExistsError):
        weekly.write(changed, tmp_path)
    assert (f / "index.html").read_bytes() == before
    weekly.write(changed, tmp_path, "A company sent late times.", "2026-12-23")
    assert "Corrected 23 December 2026.</b> A company sent late times." in (f / "index.html").read_text()


@pytest.mark.parametrize("raw, want", [
    ("RIVER FAL", "River Fal"), ("Batley Beck (Via Public Sewer)", "Batley Beck"), ("Denton Brook via a surface water sewer", "Denton Brook"),
    ("Dart Estuary(E)", "Dart Estuary"), ("F/E-River Avon, Cso-River Biss", ""), ("Newtown STW outlet", ""), ("Hogwell Sewer", "Hogwell Sewer"), ("Viaduct Brook", "Viaduct Brook"), (None, "")])
def test_a_water_is_named_without_its_works(raw, want):
    assert build.water(raw) == want


# ---- the committed week --------------------------------------------------------------------------------------------

def test_the_committed_week_agrees_with_its_data_and_names_no_one():
    d = json.loads((WEEK / "data.json").read_text())
    page = (WEEK / "index.html").read_text()
    assert weekly.page(d) == page
    assert weekly.rivers_csv(d) == (WEEK / "rivers.csv").read_bytes().decode()
    companies = [f["company"] for f in json.loads((build.PROTO / "data" / "water-today.json").read_text())["health"]["feeds"]]
    text = json.dumps(d) + page
    assert not [c for c in companies if c in text]
    assert not re.search(r"\b(AWS|SBB|TWL|UUG|YWS|NWL|SWW)\d{4,}", text)
    assert {k for r in d["rivers"] for k in r} == {"water", "catchment", "district", "began", "ended", "state"}
    assert not [r["water"] for r in d["rivers"] if build.PLANT.search(r["water"]) or not r["water"]]
    first, after = (pd.Timestamp(x, tz="Europe/London") for x in ("2026-12-14", "2026-12-21"))
    assert all(first <= pd.Timestamp(r["began"]) < after for r in d["rivers"])
    assert sum(r["week"] for r in d["districts"]) <= d["nation"]["week"] <= d["nation"]["steady"] <= d["nation"]["overflows"]


def test_the_list_is_hidden_until_the_page_has_checked_its_age():
    page = (WEEK / "index.html").read_text()
    assert re.search(r'<section[^>]*id="list"[^>]*\bhidden>', page)
    assert 'data-until="2026-12-30T' in page and 'content="noindex' in page
    assert not re.search(r"<(?:script|img|iframe|link)[^>]+(?:src|href)=", page)
