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
