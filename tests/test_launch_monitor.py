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


def _live(build=None, **files):
    """A site whose data files are these: _live({...}) is spots.json's build entry, ireland={...} is data/ireland.json."""
    files = {**files, "spots": {"build": build or {}}}
    return m.Site(lambda url, tries=3, headers=None: m.json.dumps(files[url.rsplit("/", 1)[1].removesuffix(".json")]).encode())


def _sea(**got):
    return m.check_sea_temperature(_live({"coastal": {"sea_temperature": got}}), AT)


def test_a_missed_day_of_sea_temperature_alerts_before_the_site_drops_it():
    assert _sea(state="shown", age_h=27.4, shown=368) == [] and _sea(state="off", shown=0) == []
    assert "40.7 hours old" in _sea(state="shown", age_h=40.7, shown=368)[0]
    assert "stale (82.3 hours old)" in _sea(state="stale", age_h=82.3, shown=0)[0]
    assert "unavailable" in _sea(state="unavailable", shown=0)[0]
    assert "only 200 beaches" in _sea(state="shown", age_h=3, shown=200)[0]


def test_the_irish_epa_alerts_on_lost_restrictions_and_on_an_old_list():
    def ireland(read, alerts="ok", sites=({"id": "a"},)):
        return m.check_ireland(_live(ireland={"sites": list(sites), "error": "HTTP 403", "alerts": {"state": alerts},
                                              "locations": {"fetched_at": read}}), AT)

    new, old = "2026-12-25T02:00:00+00:00", "2026-12-14T02:17:30+00:00"
    assert ireland(new) == []
    said = ireland(new, "unavailable")      # the list still answers, the restrictions do not
    assert len(said) == 1 and "restrictions could not be read (HTTP 403)" in said[0]
    said = ireland(old, "unavailable")
    assert len(said) == 2 and "last read on 2026-12-14" in said[1] and "will be removed on 31 May 2027" in said[1]
    assert "pages are gone" in ireland(None, "unavailable", ())[0]


def test_a_nations_list_that_is_old_or_empty_is_a_problem():
    def scotland(**snap):
        return m.CHECKS["data: Scottish bathing waters"](_live(scotland=snap), AT)

    assert scotland(sites=[1], fetched_at="2026-12-25T03:00:00+00:00") == []
    assert "36 hours old" in scotland(sites=[1], fetched_at="2026-12-24T00:00:00+00:00")[0]
    assert "ReadTimeout" in scotland(sites=[], error="ReadTimeout")[0]


def test_samples_rain_soil_and_rivers():
    new, old = "2026-12-25T01:00:00+00:00", "2026-12-23T00:00:00+00:00"
    assert m.check_samples(_live({"ecoli_samples": {"last_ok_at": new}}, coastal={"samples": {"fetched_at": new}}), AT) == []
    assert len(m.check_samples(_live({"ecoli_samples": {"last_ok_at": old}}, coastal={}), AT)) == 2

    assert m.check_rain(_live({"rain_fallback": {"stale": 5, "oldest_stale_h": 3.9}, "anypoint": {"rain_unavailable_share": 0.1}}), AT) == []
    assert m.check_rain(_live({"rain_fallback": {"stale": 47, "oldest_stale_h": 10.1}, "today_rain_unavailable": 3}), AT) == []
    assert len(m.check_rain(_live({"rain_fallback": {"stale": 389, "oldest_stale_h": 10.5}, "today_rain_unavailable": 9,
                                   "anypoint": {"rain_unavailable_share": 0.44}}), AT)) == 3

    assert m.check_soil(_live({"ecoli_soil": {"river_spots": 85, "fallback": 2}}), AT) == []
    assert "72 of 72" in m.check_soil(_live({"ecoli_soil": {"river_spots": 72, "fallback": 72}}), AT)[0]

    assert m.check_rivers(_live({"spots": 144, "river_levels": 98, "flood_alerts_unchecked": 14}), AT) == []
    assert len(m.check_rivers(_live({"spots": 144, "river_levels": 0, "flood_alerts_unchecked": 100}), AT)) == 2


def test_old_weather_and_an_old_wave_run_are_problems():
    def got(made_at, run):
        page = f"<section data-co='x' data-co=\"{m.html.escape(m.json.dumps({'run': run}))}\">"
        return m.check_weather(m.Site(lambda url, tries=3, headers=None: (
            m.json.dumps({"made_at": made_at}) if url.endswith(".json") else page).encode()), AT)

    assert got("2026-12-25T09:00:00+00:00", "2026-12-24") == []
    assert len(got("2026-12-24T12:00:00+00:00", "2026-12-23")) == 2


def test_an_archive_that_did_not_save_is_a_problem():
    assert m.check_archive(_live({"verification_archive": {"state": "ok"}}), AT) == []
    assert "seals unresolved" in m.check_archive(_live({"verification_archive": {"state": "seals unresolved"}}), AT)[0]
    assert m.check_archive(_live({}), AT) is None


def test_a_second_source_alerts_while_the_first_is_still_open(monkeypatch):
    """Each source is a check of its own, so an open issue for one hides nothing about another."""
    api, bad = Issues(), {"data: sea temperature"}
    names = ["data: sea temperature", "data: Irish EPA"]
    for n in names:
        monkeypatch.setitem(m.CHECKS, n, lambda site, at, n=n: ["stopped"] if n in bad else [])

    def titles():
        m.round_(names, api, wait=0)
        return {t.removeprefix(m.PREFIX) for t in api.open}

    assert titles() == {"data: sea temperature"}
    bad.add("data: Irish EPA")
    assert titles() == set(names)
    bad.remove("data: sea temperature")
    assert titles() == {"data: Irish EPA"}


def _outage(broken):
    """run() on every check with the paths in `broken` failing (None: all of them), and how often each path was asked for."""
    asked = []

    def get(url, tries=3, headers=None):
        path = url.removeprefix(m.SITE)
        asked.append(path)
        if broken is None or path in broken:
            raise RuntimeError(f"{url}: TimeoutError")
        return b"{}"

    return m.run([n for n in m.CHECKS if n not in ("visit counter", "links and assets")], m.Site(get), AT), asked


def test_an_outage_raises_no_alert_for_the_sources_and_asks_for_each_file_once():
    for broken in (None, {"data/spots.json"}, {""}):
        got, asked = _outage(broken)
        assert "could not run" in got["homepage" if broken != {"data/spots.json"} else "forecast age"][0]
        assert len(asked) == len(set(asked))
    got, _ = _outage(None)
    assert all(p is None for n, p in got.items() if n.startswith("data:"))
    got, _ = _outage({"data/spots.json"})
    assert got["data: sea temperature"] is None and got["data: rain forecast"] is None


def test_a_sources_own_file_missing_from_a_site_that_is_up_is_a_problem():
    got, _ = _outage({"data/ireland.json"})
    assert "could not run" in got["data: Irish EPA"][0]


def test_one_company_losing_live_status_is_its_own_problem():
    def got(company, row, companies=("South West Water", "Southern Water")):
        doc = {"live_status": {"companies": list(companies)}, "build": {"live_status": {"companies": {company: row}}}}
        return m.check_company_status(company)(m.Site(lambda url, tries=3, headers=None: m.json.dumps(doc).encode()), AT)
    assert got("South West Water", {"total": 1342, "known": 1330, "feed_age_h": 0.1}) == []
    assert got("South West Water", {"total": 1342, "known": 0, "feed_age_h": 37.2}) == [
        "the forecast uses South West Water's live readings at only 0 of 1342 overflows (usually about 98%): "
        "its feed last updated 37 hours ago"]
    assert got("South West Water", {"total": 1342, "known": 0, "feed_age_h": 8.0}) is None   # may catch up
    assert "Southern Water" in got("Southern Water", {"total": 1007, "known": 0, "feed_age_h": 0.2})[0]  # after a gap
    assert got("Southern Water", {"total": 1007, "known": 900, "feed_age_h": 0.2}) == []
    assert got("Thames Water", {"total": 573, "known": 0, "feed_age_h": 0.2}) == []   # not under the switch
    assert "live status: South West Water" in m.CHECKS


def test_polls_warn_before_the_eight_hour_gap_and_not_at_the_usual_pace():
    def polls(age_h):
        stamp = (AT - dt.timedelta(hours=age_h)).isoformat()
        body = m.json.dumps({"build": {"live_feeds": {"polled_at": stamp}}}).encode()
        return m.check_polls(m.Site(lambda url, tries=3, headers=None: body), AT)

    assert polls(3.5) == []          # a build every 2.5 to 3 hours, plus its own run time
    assert polls(4.5) == []
    assert "4.6 hours ago" in polls(4.6)[0]
    assert m.CHECKS["overflow polls"] is m.check_polls
