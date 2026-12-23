"""monitoring/launch_monitor.py: one alert per fault, one recovery notice, and no network."""

import datetime as dt
import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location(
    "launch_monitor", pathlib.Path(__file__).resolve().parents[1] / "monitoring" / "launch_monitor.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

AT = dt.datetime(2026, 12, 25, 12, tzinfo=dt.timezone.utc)


class Issues:
    def __init__(self):
        self.open, self.calls = {}, []

    def __call__(self, method, path, body=None):
        if method == "GET":
            return [{"title": t, "number": n} for t, n in self.open.items()]
        self.calls.append((method, path))
        if path == "issues":
            self.open[body["title"]] = len(self.calls)
        elif method == "PATCH":
            self.open = {t: n for t, n in self.open.items() if n != int(path.split("/")[1])}


def test_a_lasting_fault_alerts_once_then_reports_recovery():
    api = Issues()
    for _ in range(3):
        m.notify({"homepage": ["down"]}, api, AT)
    assert api.calls == [("POST", "issues")]
    m.notify({"homepage": []}, api, AT)
    m.notify({"homepage": []}, api, AT)
    assert api.calls[1:] == [("POST", "issues/1/comments"), ("PATCH", "issues/1")]


def test_not_checked_leaves_an_alert_open():
    api = Issues()
    m.notify({"homepage": ["down"]}, api, AT)
    m.notify({"homepage": None}, api, AT)
    assert api.open


def test_links_follow_base_href():
    pages = {"spot/a/": '<base href="../../"><a href="about.html">x</a>'}
    asked = []

    def get(url, tries=3, headers=None):
        asked.append(url)
        return pages.get(url.removeprefix(m.SITE), "").encode()

    m.check_links(m.Site(get), AT)
    assert m.SITE + "about.html" in asked and m.SITE + "spot/a/about.html" not in asked


def test_a_lost_notice_is_a_problem():
    approval = {"spot_id": "a", "line": "Advice against bathing"}

    def get(url, tries=3, headers=None):
        return b'{"spots": [{"id": "a"}]}'

    assert "lost the notice" in m.check_warnings(m.Site(get), AT, [approval])[0]


def test_a_check_that_cannot_run_is_a_problem():
    def get(url, tries=3, headers=None):
        raise RuntimeError("HTTP 500")

    assert "could not run" in m.run(["homepage"], m.Site(get), AT)["homepage"][0]


def test_a_beach_page_without_current_waves_is_a_problem():
    def page(attr):
        return m.Site(lambda url, tries=3, headers=None: f"<section {attr}></section>".encode())

    begin = int(dt.datetime(2026, 12, 25, tzinfo=dt.timezone.utc).timestamp())
    data = 'data-co="{&quot;start&quot;:%d,&quot;hours&quot;:%d}"'
    assert m.check_beach(page(data % (begin, 48)), AT) == []
    assert "only until 25 Dec 00:00" in m.check_beach(page(data % (begin - 172800, 48)), AT)[0]
    assert "no waves by the hour" in m.check_beach(page(""), AT)[0]


FEEDS = {"polled_at": "2026-12-25T11:00:00+00:00", "previous_rows": {"A": 100, "B": 0, "C": 1000, "D": 1342},
         "down": ["A", "B"], "short": {"C": {"rows": 1000, "usual": 1342}, "D": {"rows": 1000, "usual": 1342}}}


def test_after_launch_week_a_feed_must_fail_twice_running():
    def feeds(at):
        polled = {**FEEDS, "polled_at": at.isoformat()}
        site = m.Site(lambda url, tries=3, headers=None: m.json.dumps({"build": {"live_feeds": polled}}).encode())
        return m.check_feeds(site, at)

    assert feeds(AT) == ["overflow feeds down: A, B", "overflow feeds returned too few rows: C, D"]
    assert feeds(AT + dt.timedelta(days=30)) == ["overflow feeds down: B", "overflow feeds returned too few rows: C"]


def test_outside_launch_week_a_run_is_one_round_of_every_check(monkeypatch):
    rounds = []
    monkeypatch.setattr(m, "round_", rounds.append)
    for at in (dt.datetime(2026, 12, 23, 12, tzinfo=dt.timezone.utc), dt.datetime(2026, 12, 29, tzinfo=dt.timezone.utc)):
        monkeypatch.setattr(m, "now", lambda at=at: at)
        assert m.loop(330) is False
    assert rounds == [list(m.CHECKS)] * 2


def test_a_failed_call_to_github_does_not_end_the_loop(monkeypatch):
    """A read that times out or a dropped connection is not a URLError; it ended the job until 23 December."""
    errors = [TimeoutError("read"), ConnectionResetError(), m.http.client.IncompleteRead(b""), ValueError("not JSON")]
    clock, rounds = [0.0], []

    def one_round(names):
        rounds.append(names)
        raise errors[len(rounds) - 1]

    monkeypatch.setattr(m, "round_", one_round)
    monkeypatch.setattr(m, "now", lambda: AT)
    monkeypatch.setattr(m.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(m.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    assert m.loop(60) is True and len(rounds) == 4


def test_live_status_switching_itself_off_is_a_problem():
    def got(doc):
        return m.check_live_status(m.Site(lambda url, tries=3, headers=None: m.json.dumps(doc).encode()), AT)

    on = {"live_status": {"model": "live-status-v1"}}
    assert got({"build": {}}) == []                                  # switch off
    assert got({**on, "build": {}}) is None                          # a build from before the figure
    assert got({**on, "build": {"live_status": {"live": 13000, "known": 11500}}}) == []
    assert got({**on, "build": {"live_status": {"live": 13000, "known": 0}}}) == [
        "the forecast uses live readings at only 0 of 13000 overflows that report them"]
    assert "could not measure" in got({**on, "build": {"live_status": {"error": "boom"}}})[0]
