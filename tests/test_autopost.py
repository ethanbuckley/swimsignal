"""Automatic Page posts (src/dipcast/autopost.py): the triggers, the log's limits, the never-repeated lines, the
words, the picture, and posting kept off."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from dipcast import autopost as ap

ROOT = Path(__file__).resolve().parents[1]
PHOTO = {"file": "x.jpg", "credit": "A Person", "licence_name": "CC BY-SA 2.0", "taken": "2020-01-01"}


def place(sid, area="Yorkshire", short=None, photo=None, river="River Wharfe"):
    return ap.Place(sid, short or sid, short or sid.title(), river, area, "river", river, photo)


def rec(levels, now=None, discharging=0, clears=None, upstream=5, by="sewage spills", start="2026-12-10", rain=12.0):
    d0 = date.fromisoformat(start)
    days = [{"date": (d0 + timedelta(days=i)).isoformat(), "level": lv, "by": by if lv else None, "score": 50,
             "rain": rain, "expect": 1.4} for i, lv in enumerate(levels)]
    return {"days": days, "nowLevel": now if now is not None else levels[0], "discharging": discharging,
            "clears": clears, "upstream": upstream, "official": None, "rating": None, "level": max(levels, key=str)}


def issue(records, at="2026-12-10T18:10:00+00:00"):
    return ap.Issue("abc-1", datetime.fromisoformat(at), records)


PLACES = {s: place(s, short=n) for s, n in [("a", "Burnsall"), ("b", "Appletreewick"), ("c", "Linton Falls"),
                                             ("d", "Bolton Abbey")]}


# ------------------------------------------------------------------------------ triggers
def test_rise_is_new_and_regional():
    now = issue({"a": rec(["low", "high", "high", "low", "low"]), "b": rec(["moderate", "low", "very high", "low", "low"]),
                 "c": rec(["low"] * 5), "d": rec(["low"] * 5)})
    before = issue({"a": rec(["low", "low", "moderate", "low", "low"], start="2026-12-09"),
                    "b": rec(["low", "low", "low", "low", "low"], start="2026-12-09")}, at="2026-12-09T18:00:00+00:00")
    got = [c for c in ap.candidates(now, before, PLACES) if c.kind == "rise"]
    assert len(got) == 1 and set(got[0].spots) == {"a", "b"}



def test_every_rise_wording_keeps_the_word_rules():
    """Each opener, detail and line of a rise post passes check_words: compose until the wording runs out."""
    now = issue({"a": rec(["low", "high", "high", "low", "low"]), "b": rec(["moderate", "low", "very high", "low", "low"]),
                 "c": rec(["low"] * 5), "d": rec(["low"] * 5)})
    rise = next(c for c in ap.candidates(now, None, PLACES) if c.kind == "rise")
    posts = []
    with pytest.raises(ap.Held):
        for _ in range(300):
            p = ap.compose(rise, now, PLACES, posts)   # a ValueError here is a wording that breaks the rules
            posts.append(ap.log_entry(p, "dry-run") | {"day": "2026-12-01"})
    assert len(posts) >= 3

def test_rise_already_forecast_the_day_before_is_not_news():
    now = issue({"a": rec(["low", "high", "low", "low", "low"]), "b": rec(["low", "high", "low", "low", "low"]),
                 "c": rec(["low"] * 5)})
    before = issue({s: rec(["low", "low", "high", "low", "low"], start="2026-12-09") for s in "ab"},
                   at="2026-12-09T18:00:00+00:00")
    assert not [c for c in ap.candidates(now, before, PLACES) if c.kind == "rise"]


def test_rated_poor_is_never_a_rise():
    r = rec(["low", "high", "high", "high", "high"])
    for x in r["days"][1:]:
        x["by"] = "rated poor"
    now = issue({"a": r, "b": dict(r), "c": rec(["low"] * 5)})
    assert not [c for c in ap.candidates(now, None, PLACES) if c.kind == "rise"]


def test_one_rise_is_not_enough_in_a_big_region():
    now = issue({"a": rec(["low", "high", "low", "low", "low"]), "b": rec(["low"] * 5), "c": rec(["low"] * 5),
                 "d": rec(["low"] * 5)})
    assert not [c for c in ap.candidates(now, None, PLACES) if c.kind == "rise"]


def test_storm_needs_several_places_and_a_real_count():
    many = issue({"a": rec(["high"] * 5, discharging=3), "b": rec(["high"] * 5, discharging=1),
                  "c": rec(["high"] * 5, discharging=1), "d": rec(["low"] * 5)})
    assert [c.spot for c in ap.candidates(many, None, PLACES) if c.kind == "storm"] == ["a"]
    ones = issue({"a": rec(["high"] * 5, discharging=1), "b": rec(["high"] * 5, discharging=1),
                  "c": rec(["high"] * 5, discharging=1), "d": rec(["low"] * 5)})
    assert not [c for c in ap.candidates(ones, None, PLACES) if c.kind == "storm"]


def test_clearing_needs_low_after():
    soon = "2026-12-11T02:00:00+00:00"
    ok = issue({"a": rec(["high", "low", "low", "low", "low"], now="high", clears=soon), "b": rec(["low"] * 5)})
    assert [c.kind for c in ap.candidates(ok, None, PLACES) if c.kind == "clearing"] == ["clearing"]
    back_up = issue({"a": rec(["high", "low", "high", "low", "low"], now="high", clears=soon), "b": rec(["low"] * 5)})
    assert not [c for c in ap.candidates(back_up, None, PLACES) if c.kind == "clearing"]


@pytest.mark.parametrize("day, want", [("2026-12-10", True), ("2026-12-11", True), ("2026-12-09", False)])
def test_weekend_only_thursday_and_friday(day, want):
    recs = {"a": rec(["low"] * 5, start=day), "b": rec(["low"] * 5, start=day), "c": rec(["low"] * 5, start=day)}
    got = [c for c in ap.candidates(issue(recs, at=f"{day}T18:00:00+00:00"), None, PLACES) if c.kind == "weekend"]
    assert bool(got) is want


def test_scotland_is_left_out():
    pl = {s: place(s, area="Scotland") for s in "abc"}
    now = issue({s: rec(["high"] * 5, discharging=4) for s in "abc"})
    assert ap.candidates(now, None, pl) == []


# ------------------------------------------------------------------------------ the log
def entry(day, region="Yorkshire", kind="storm", spot="z", status="dry-run"):
    return {"day": day, "region": region, "kind": kind, "spot": spot, "status": status, "lines": []}


def test_one_post_a_day_and_the_gaps():
    c = ap.Candidate("rise", "Yorkshire", ["a"], 40)
    today = date(2026, 12, 10)
    assert ap.blocked(c, [entry("2026-12-10", region="London")], today) == "a post already made today"
    assert "Yorkshire had a post" in ap.blocked(c, [entry("2026-12-09")], today)
    assert "a was pictured" in ap.blocked(c, [entry("2026-12-05", region="London", spot="a")], today)
    assert ap.blocked(c, [entry("2026-12-07", kind="storm")], today) == ""
    assert "a rise post" in ap.blocked(c, [entry("2026-12-07", kind="rise")], today)
    assert ap.blocked(c, [entry("2026-12-10", status="held")], today) == ""


def test_evening_issue_is_the_first_after_five():
    mk = lambda t: ap.Issue(t, datetime.fromisoformat(t), {})  # noqa: E731
    issues = [mk("2026-12-10T14:00:00+00:00"), mk("2026-12-10T17:30:00+00:00"), mk("2026-12-10T20:30:00+00:00")]
    assert ap.evening_issue(issues, date(2026, 12, 10)).issue_id == "2026-12-10T17:30:00+00:00"
    assert ap.issue_before(issues, issues[2], hours=6).issue_id == "2026-12-10T14:00:00+00:00"


# ------------------------------------------------------------------------------ the words
STORM = issue({"a": rec(["very high", "low", "low", "low", "low"], discharging=3, clears="2026-12-11T09:00:00+00:00"),
               "b": rec(["high"] * 5, discharging=2), "c": rec(["high"] * 5, discharging=1), "d": rec(["low"] * 5)})


def storm_candidate():
    return next(c for c in ap.candidates(STORM, None, PLACES) if c.kind == "storm")


def test_a_post_never_reuses_a_line():
    posts = []
    seen = set()
    for i in range(3):
        p = ap.compose(storm_candidate(), STORM, PLACES, posts)
        assert not seen & set(p.lines), "a sentence came back"
        seen |= set(p.lines)
        posts.append(ap.log_entry(p, "dry-run") | {"day": "2026-12-01"})


def test_held_when_the_wording_runs_out():
    posts = []
    with pytest.raises(ap.Held):
        for _ in range(300):
            p = ap.compose(storm_candidate(), STORM, PLACES, posts)
            posts.append(ap.log_entry(p, "dry-run") | {"day": "2026-12-01"})


def test_old_lines_come_back_after_the_memory():
    p = ap.compose(storm_candidate(), STORM, PLACES, [])
    old = ap.log_entry(p, "dry-run") | {"day": (date(2026, 12, 10) - timedelta(days=ap.LINE_MEMORY_DAYS)).isoformat()}
    assert ap.used_lines([old], date(2026, 12, 10)) == set()


def test_caption_shape():
    p = ap.compose(storm_candidate(), STORM, PLACES, [])
    assert "swimsignal.co.uk/spot/a/" in p.caption
    assert p.caption.rstrip().endswith("swimsignal.co.uk/spot/a/")   # the link last, on its own
    assert p.caption.rstrip().split("\n\n")[-2].endswith("?")
    assert all("swimsignal.co.uk" not in ln for ln in p.lines)
    assert len(p.caption.split()) <= ap.MAX_WORDS
    assert "Ethan" not in p.caption
    # the clear time is said: every day from then on is low
    assert "back to low risk" in p.caption


@pytest.mark.parametrize("bad", ["It's safe to swim.", "The river is clean.", "Burnsall is high tomorrow.",
                                 "Low on Saturday.", "a — dash"])
def test_words_refused(bad):
    with pytest.raises(ValueError):
        ap.check_words(bad)


@pytest.mark.parametrize("good", ["Burnsall is at high risk tomorrow.", "Low risk on Saturday.",
                                  "at least one day at high risk or above."])
def test_words_kept(good):
    ap.check_words(good)


@pytest.mark.parametrize("sid, name, river, want", [
    ("wharfe-burnsall", "River Wharfe, Burnsall", "River Wharfe", ("Burnsall", "River Wharfe")),
    ("x", "Windermere, Fellfoot", "", ("Windermere (Fellfoot)", "Fellfoot")),
    ("y", "Buttermere", "", ("Buttermere", "")),
    ("bw-uke4100-08901", "Wharfe at Cromwheel, Ilkley", "River Wharfe", ("Ilkley (Cromwheel)", "River Wharfe")),
])
def test_short_names(sid, name, river, want):
    assert ap.short_name(sid, name, river, {"Windermere"}) == want


def test_sentences_keep_a_link_whole():
    assert ap.sentences("Look: swimsignal.co.uk/spot/a/ It is a model.") == ["look: swimsignal.co.uk/spot/a/", "it is a model."]


# ------------------------------------------------------------------------------ the picture
def test_both_pictures_draw(tmp_path):
    from PIL import Image

    Image.new("RGB", (640, 480), "#456").save(tmp_path / "x.jpg")
    pl = dict(PLACES, a=place("a", short="Burnsall", photo=PHOTO))
    p = ap.compose(storm_candidate(), STORM, pl, [])
    assert ap.draw(p, photos_dir=tmp_path).size == (1080, 1350)
    p.photo = None
    assert ap.draw(p, photos_dir=tmp_path).size == (1080, 1350)


# ------------------------------------------------------------------------------ posting stays off
def test_posting_is_off_by_default(monkeypatch):
    monkeypatch.delenv("DIPCAST_AUTOPOST", raising=False)
    assert not ap.posting_on()
    with pytest.raises(RuntimeError):
        ap.post_photo(b"png", "hi", "1", "t", opener=lambda *a, **k: pytest.fail("network"))
    assert not ap.posting_on({"DIPCAST_AUTOPOST": "page", "FB_PAGE_ID": "1"})   # no token


def test_post_sends_the_token_in_the_body(monkeypatch):
    monkeypatch.setenv("DIPCAST_AUTOPOST", "page")
    monkeypatch.setenv("FB_PAGE_ID", "123")
    monkeypatch.setenv("FB_PAGE_TOKEN", "secret-token")
    sent = {}

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"id": "9", "post_id": "123_9"}).encode()

    def opener(req, timeout):
        sent["url"], sent["body"] = req.full_url, req.data
        return R()

    assert ap.post_photo(b"PNGDATA", "A caption", "123", "secret-token", opener=opener) == "123_9"
    assert sent["url"] == f"https://graph.facebook.com/{ap.GRAPH_VERSION}/123/photos"
    assert "secret-token" not in sent["url"]
    assert b"secret-token" in sent["body"] and b"PNGDATA" in sent["body"] and b'name="caption"' in sent["body"]


def test_nothing_in_the_repository_switches_posting_on():
    # A workflow may read the repository variable (docs/autopost-page-post.patch does), never set it itself.
    for f in [*(ROOT / ".github").rglob("*.yml"), *(ROOT / "scripts").rglob("*.sh")]:
        for line in f.read_text().splitlines():
            if "DIPCAST_AUTOPOST" in line:
                assert "vars.DIPCAST_AUTOPOST" in line and not re.search(r"DIPCAST_AUTOPOST\s*[:=]\s*['\"]?page", line), (f, line)


def test_the_page_post_patch_reads_the_variable_only():
    text = (ROOT / "docs" / "autopost-page-post.patch").read_text()
    added = [ln[1:] for ln in text.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    assert any("vars.DIPCAST_AUTOPOST == 'page'" in ln for ln in added)
    for ln in added:
        if "DIPCAST_AUTOPOST" in ln:
            assert "vars.DIPCAST_AUTOPOST" in ln, ln
        assert "FB_PAGE_TOKEN: ${{ secrets.FB_PAGE_TOKEN }}" in ln or "EAA" not in ln   # no token in the file


def test_an_unpublished_test_does_not_count():
    c = ap.Candidate("rise", "Yorkshire", ["a"], 40)
    assert ap.blocked(c, [entry("2026-12-10", status="unpublished-test")], date(2026, 12, 10)) == ""


def test_unpublished_is_sent_as_such(monkeypatch):
    for k, v in {"DIPCAST_AUTOPOST": "page", "FB_PAGE_ID": "1", "FB_PAGE_TOKEN": "t"}.items():
        monkeypatch.setenv(k, v)
    sent = {}

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"id": "5"}'

    def opener(req, timeout):
        sent["body"] = req.data
        return R()

    assert ap.post_photo(b"x", "c", "1", "t", opener=opener, published=False) == "5"
    assert b'name="published"\r\n\r\nfalse' in sent["body"]


# ------------------------------------------------------------------------------ the hand-made voice (15 Dec)
def test_sunset_is_about_right():
    t = ap.sunset(51.507, -0.128, date(2026, 12, 14))   # London: 15:51 by the Met Office's table
    assert ap.hm(t) in ("3:50pm", "3:51pm", "3:52pm", "3:53pm")


def test_caption_has_the_voice():
    pl = {s: ap.Place(s, s, n, "River Wharfe", "Yorkshire", "river", "River Wharfe", None, 54.05, -1.95)
          for s, n in [("a", "Burnsall"), ("b", "Appletreewick"), ("c", "Linton Falls"), ("d", "Bolton Abbey")]}
    p = ap.compose(next(c for c in ap.candidates(STORM, None, pl) if c.kind == "storm"), STORM, pl, [])
    prose = p.caption.rsplit("\n\n", 1)[0]
    assert ap.MIN_WORDS <= len(prose.split()) <= ap.MAX_WORDS
    assert prose.count("I've been building") == 1
    assert "swimsignal.co.uk" not in prose


def test_four_weeks_without_running_out():
    """A post a day for 28 days, the kinds and places in turn as the limits allow: none held, none repeats a line."""
    regions = ["Yorkshire", "Thames Valley", "South West", "Cumbria and the Lake District", "North East"]
    pl, recs = {}, {}
    for r, region in enumerate(regions):
        for i in range(6):
            sid = f"{r}-{i}"
            pl[sid] = ap.Place(sid, sid, f"Spot {chr(65 + r)}{i}", "River X", region, "river", "River X", None, 53.0, -1.5)
    posts, seen = [], set()
    day0 = date(2026, 12, 1)
    for n in range(28):
        day = day0 + timedelta(days=n)
        region = regions[n % 5]   # a storm in each region every 5 days, as KIND_GAP_DAYS allows
        ids = [s for s in pl if pl[s].area == region]
        lead = ids[(n // 5) % 6]
        recs = {s: rec(["high", "low", "low", "low", "low"], start=day.isoformat(), discharging=3 if s == lead else 1)
                for s in ids}
        recs.update({s: rec(["low"] * 5, start=day.isoformat()) for s in pl if s not in recs})
        now = issue(recs, at=f"{day.isoformat()}T18:00:00+00:00")
        post, why = ap.make_post(now, None, pl, posts)
        assert post, (day, why)
        assert not seen & set(post.lines), (day, seen & set(post.lines))
        seen |= set(post.lines)
        posts.append(ap.log_entry(post, "dry-run"))


def test_the_larger_photo_first(tmp_path):
    big, small = tmp_path / "big", tmp_path / "small"
    big.mkdir(), small.mkdir()
    (small / "x.jpg").write_bytes(b"s")
    assert ap.photo_file(PHOTO, small, big) == small / "x.jpg"
    (big / "x.jpg").write_bytes(b"b")
    assert ap.photo_file(PHOTO, small, big) == big / "x.jpg"


@pytest.mark.parametrize("days, want", [
    (["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17"], "Sewage spill risk this week"),
    (["2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21"], "Sewage spill risk, Friday to Monday"),
])
def test_picture_head(days, want):
    assert ap.picture_head(days) == want


def test_a_place_called_low_is_not_a_level():
    ap.check_words("Low Force is at high risk tomorrow.", ("Low Force",))
    with pytest.raises(ValueError):
        ap.check_words("Low Force is high tomorrow.", ("Low Force",))
