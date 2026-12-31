"""Checks on the live site, in launch week and after it (docs/LAUNCH-MONITORING-2026-12.md). Standard library only.

Plain GET requests: no page script runs, so nothing is added to the action counter.

    python monitoring/launch_monitor.py --once            # one round, prints results, raises no alert
    python monitoring/launch_monitor.py --loop 330        # in GitHub Actions: a round every 15 minutes in launch
                                                          # week, one round at any other time
    python monitoring/launch_monitor.py --drill           # in GitHub Actions: a test alert and its recovery

An alert is a GitHub issue that names ALERT_USER. One open issue per failing check, so a fault that
lasts does not alert again. When the check passes, a comment says so and the issue is closed.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import gzip
import html
import http.client
import json
import os
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

SITE = os.environ.get("MONITOR_SITE", "https://swimsignal.co.uk/")
ALERT_USER = os.environ.get("ALERT_USER", "ethanbuckley")
PREFIX = "Launch monitor: "
BOT = "github-actions[bot]"
PLACES = ["bw-uke4100-08901", "rydal-water", "bw-ukj2310-11945", "scot-lomond-rowardennan"]
BEACH = "ukj2100-15000"  # Hove
MIN_LISTED = 140       # places with a forecast: 142 on 22 December
MAX_AGE_H = 6          # forecast, overflow poll and alerts file: builds normally run at least every 3 hours
# The overflow feeds are read when the site builds, at most about 3.25 hours apart from 5 to 31 December 2026. A gap over
# 8 hours stops the forecast using live readings for a week (model.live_status.MAX_GAP_H), so warn with time to act.
POLL_MAX_AGE_H = 4.5
MIN_STATUS_SHARE = 0.6  # live overflows whose readings the forecast can use: about 0.89 from 12 to 22 December
APPROVED = pathlib.Path(__file__).resolve().parents[1] / "data" / "advisories" / "approved.json"


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def fetch(url: str, tries: int = 3, headers: dict | None = None) -> bytes:
    """The body of a 200 answer. Raises with a short reason after the last try."""
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "launch-monitor", "Accept-Encoding": "gzip",
                                                       **(headers or {})})
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
                return gzip.decompress(body) if r.headers.get("Content-Encoding") == "gzip" else body
        except Exception as e:
            why = f"HTTP {e.code}" if isinstance(e, urllib.error.HTTPError) else type(e).__name__
            if i == tries - 1:
                raise RuntimeError(f"{url}: {why}") from None
            time.sleep(10)
    raise AssertionError("unreachable")


class Unreachable(RuntimeError):
    """A file that did not come, after its retries."""


class Site:
    """One round's downloads, each asked for once: a file that did not come is not asked for again until the next round."""

    def __init__(self, get=fetch):
        self.get, self.seen = get, {}

    def text(self, path: str) -> str:
        if path not in self.seen:
            try:
                self.seen[path] = self.get(urllib.parse.urljoin(SITE, path)).decode("utf-8", "replace")
            except Exception as e:
                self.seen[path] = Unreachable(str(e))
        if isinstance(self.seen[path], Unreachable):
            raise self.seen[path]
        return self.seen[path]

    def has(self, path: str) -> bool:
        try:
            return bool(self.text(path))
        except Unreachable:
            return False

    def json(self, path: str):
        return json.loads(self.text(path))


def age_h(stamp: str, at: dt.datetime) -> float:
    t = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    return (at - t).total_seconds() / 3600


# Each check returns the list of problems: empty is a pass, None is "not checked".

def check_home(site, at):
    page = site.text("")
    return [] if "SwimSignal" in page and len(page) > 10_000 else ["the homepage answers but looks empty or wrong"]


def check_search(site, at):
    """The files search reads: the places with a forecast, towns and postcode areas, rivers and lakes, and the list."""
    out = []
    lite = site.json("data/spots-lite.json")
    n = len(lite.get("spots", []))
    if n < MIN_LISTED:
        out.append(f"search has {n} places with a forecast, expected {MIN_LISTED} or more")
    if lite.get("waters_outside", 0) < 850:
        out.append(f"the site counts {lite.get('waters_outside', 0)} other official waters, expected 850 or more")
    for name in ("data/places.json", "data/waters.json"):
        site.json(name)
    listed = len(set(re.findall(r'href="spot/([^"/]+)/', site.text("spots.html"))))
    if listed < MIN_LISTED:
        out.append(f"the list of places (spots.html) has {listed}, expected {MIN_LISTED} or more")
    return out


def check_places(site, at):
    names = {s["id"]: s["name"] for s in site.json("data/spots.json")["spots"]}
    out = []
    for i in PLACES:
        try:
            page = html.unescape(site.text(f"spot/{i}/"))
        except Exception as e:
            out.append(str(e))
            continue
        if i not in names:
            out.append(f"{i} is missing from the forecast data")
        elif names[i] not in page:
            out.append(f"spot/{i}/ does not show the place's name")
    return out


def check_forecast(site, at):
    data = site.json("data/spots.json")
    out = []
    for name, stamp in (("forecast", data["generated_at"]), ("alerts file", site.json("data/alerts.json")["generated_at"])):
        h = age_h(stamp, at)
        if h > MAX_AGE_H:
            out.append(f"the {name} is {h:.1f} hours old (limit {MAX_AGE_H})")
    failed = data["build"].get("forecast_failed", 0)
    if failed > 5:
        out.append(f"{failed} places have no forecast because it failed")
    uk = at.astimezone(ZoneInfo("Europe/London"))
    first = sorted(s["days"][0]["date"] for s in data["spots"] if s.get("days"))
    if not first:
        out.append("no place has any forecast days")
    elif uk.hour >= 6 and first[0] < uk.date().isoformat():
        out.append(f"the first forecast day is {first[0]}, which is in the past")
    return out


def check_feeds(site, at):
    build = site.json("data/spots.json")["build"]
    feeds = build["live_feeds"]
    out = []
    down, short = feeds.get("down") or [], feeds.get("short") or {}
    if not in_launch_week(at):
        # About 1 build in 15 has one company's feed empty or short, and the next build is usually whole again.
        # The pages say so meanwhile, so outside launch week it is an alert only when the build before had it too.
        before = feeds.get("previous_rows") or {}
        down = [c for c in down if before.get(c) == 0]
        short = {c: v for c, v in short.items() if c in before and before[c] < 0.9 * v["usual"]}
    if down:
        out.append(f"overflow feeds down: {', '.join(map(str, down))}")
    if short:
        out.append(f"overflow feeds returned too few rows: {', '.join(short)}")
    if build.get("river_levels_stale", 0) > 20:
        out.append(f"{build['river_levels_stale']} river gauges are stale")
    return out


def check_polls(site, at):
    """An alert of its own, so that an open "overflow feeds" alert about one company cannot hide it."""
    h = age_h(site.json("data/spots.json")["build"]["live_feeds"]["polled_at"], at)
    if h <= POLL_MAX_AGE_H:
        return []
    return [f"overflow feeds were last read {h:.1f} hours ago (limit {POLL_MAX_AGE_H}). After 8 hours the forecast "
            "stops using live readings for a week. To act: Actions, \"Build and publish site\", Run workflow"]


def check_live_status(site, at):
    """The forecast uses an overflow's own readings only with no gap over 8 hours in seven days. After one pause in
    site builds it stops doing so at every overflow for a week, and the pages look the same."""
    data = site.json("data/spots.json")
    if not data.get("live_status"):      # the switch is off: nothing to watch
        return []
    got = data["build"].get("live_status")
    if got is None:
        return None
    if "error" in got:
        return [f"the build could not measure how many overflows' readings the forecast used: {got['error']}"]
    if got["known"] >= MIN_STATUS_SHARE * got["live"]:
        return []
    return [f"the forecast uses live readings at only {got['known']} of {got['live']} overflows that report them"]


# Each company's usual share of overflows with a live feed whose readings the forecast uses, measured on 31 December
# 2026 and on the forecast log of the week before. One company is a few per cent of the total, so check_live_status
# cannot see it lose all of them.
STATUS_NORMAL = {"Anglian Water": 0.95, "Northumbrian Water": 0.93, "Severn Trent Water": 0.98, "South West Water": 0.98,
                 "Southern Water": 0.97, "Thames Water": 0.95, "United Utilities": 0.95, "Wessex Water": 0.97,
                 "Yorkshire Water": 0.95}
STATUS_OF_NORMAL = 0.75   # alert under three quarters of the company's usual share
STALE_GRACE_H = 12        # a feed stale for under this has mostly caught up by the next build


def check_company_status(company):
    """One company's live readings have dropped out of the forecast, because its feed stopped or had a gap over 8
    hours. A check per company, so that one open alert cannot hide another company's."""
    def check(site, at):
        data = site.json("data/spots.json")
        if company not in (data.get("live_status") or {}).get("companies", []):
            return []
        got = ((data["build"].get("live_status") or {}).get("companies") or {}).get(company)
        if got is None or not got["total"]:
            return None
        share, age = got["known"] / got["total"], got.get("feed_age_h")
        if share >= STATUS_OF_NORMAL * STATUS_NORMAL[company]:
            return []
        if age is not None and 6 < age <= STALE_GRACE_H:
            return None     # neither a fault yet nor a recovery
        why = f": its feed last updated {age:.0f} hours ago" if age is not None and age > 6 else ""
        return [f"the forecast uses {company}'s live readings at only {got['known']} of {got['total']} overflows "
                f"(usually about {STATUS_NORMAL[company]:.0%}){why}"]
    return check


def check_warnings(site, at, approved=None):
    """Every approved official notice must be in the forecast data and on the place's page."""
    approved = approved if approved is not None else json.loads(APPROVED.read_text())["approvals"]
    spots = {s["id"]: s for s in site.json("data/spots.json")["spots"]}
    out = []
    for a in approved:
        if a.get("expiry") and age_h(a["expiry"] + ("T23:59:59Z" if len(a["expiry"]) == 10 else ""), at) > 0:
            continue
        i = a["spot_id"]
        shown = [o["line"] for o in spots.get(i, {}).get("official", [])]
        if a["line"] not in shown:
            out.append(f"{i}: the data has lost the notice \"{a['line']}\"")
        elif a["line"] not in html.unescape(site.text(f"spot/{i}/")):
            out.append(f"{i}: the page does not show the notice \"{a['line']}\"")
    return out


def check_beach(site, at):
    """The waves by the hour, on since 22 December, are on a beach's page and reach the present hour."""
    m = re.search(r'data-co="([^"]*)"', site.text(f"water/{BEACH}/"))
    if not m:
        return [f"water/{BEACH}/ has no waves by the hour"]
    f = json.loads(html.unescape(m[1]))
    return [] if f["start"] <= at.timestamp() < f["start"] + 3600 * f["hours"] else [
        f"water/{BEACH}/ has waves only until {dt.datetime.fromtimestamp(f['start'] + 3600 * f['hours'], dt.timezone.utc):%d %b %H:%M} UTC"]


# The sources that can stop while the site goes on building. The pages then fall back to a rougher figure or leave a
# line out, so nothing looks broken: from 14 December 2026 the Irish EPA refused the build, and from 24 December the sea
# temperature file was too old to use, and no check said so. Each source is a check of its own ("data: ..."), because
# an open issue hides later faults under the same name.
# Not here, because the answer is known and an alert would never close: the Environment Agency's and Natural Resources
# Wales's bathing water lists and advice, which refuse GitHub's runners (src/dipcast/coastal.py, wales.py). Official
# notices checked by hand are not here either: one can wait weeks for its next check.
SEA_TEMP_MAX_AGE_H = 30   # made daily at 06:30, dropped by the build at 48 hours. One missed run passes 30
SEA_TEMP_MIN_SHOWN = 330  # of 368 beaches
LIST_MAX_AGE_H = 30       # a nation's list: the Irish one is read once a day, the others every build
SAMPLES_MAX_AGE_H = 36    # read once a day, a few hours later each day
MAX_OLD_RAIN = 100        # weather squares on an older rain forecast: about 420 in all, and 30 to 50 when one request fails
WEATHER_MAX_AGE_H = 12    # read every 3 hours, dropped by the build at 24
IRISH_LIST_KEPT_DAYS = 168  # src/dipcast/ireland.py, LOCATIONS_KEEP_S


def _build(site) -> dict:
    return site.json("data/spots.json")["build"]


def check_sea_temperature(site, at):
    got = _build(site)["coastal"]["sea_temperature"]
    age = got.get("age_h")
    if got["state"] == "off":
        return []
    if got["state"] != "shown":
        return [f"the sea temperature file is {got['state']}" + (f" ({age} hours old)" if age else "")
                + ": English beaches show the rougher estimate from the air"]
    out = []
    if age is None or age > SEA_TEMP_MAX_AGE_H:
        out.append(f"the sea temperature file was {age} hours old at the last build; the site drops it at 48")
    if got["shown"] < SEA_TEMP_MIN_SHOWN:
        out.append(f"only {got['shown']} beaches show the sea temperature, expected {SEA_TEMP_MIN_SHOWN} or more")
    return out


def check_ireland(site, at):
    """The restrictions are read at every build and never kept, so one refusal takes them off the pages. The list of
    waters is read once a day and kept, so it is judged by its age."""
    snap = site.json("data/ireland.json")
    if not snap.get("sites"):
        return ["no bathing water in the Republic of Ireland is listed, so their pages are gone"]
    out, n, why = [], len(snap["sites"]), snap.get("error", "no reason given")
    if snap["alerts"]["state"] != "ok":
        out.append(f"the Irish EPA's restrictions could not be read ({why}): the pages of {n} waters say so and show none")
    read = snap["locations"]["fetched_at"]
    if age_h(read, at) > LIST_MAX_AGE_H:
        last = dt.datetime.fromisoformat(read) + dt.timedelta(days=IRISH_LIST_KEPT_DAYS)
        out.append(f"the Irish EPA's list of waters was last read on {read[:10]}: unless it is read again, the pages of "
                   f"all {n} will be removed on {last:%d %B %Y}")
    return out


def check_nation(name, label):
    def check(site, at):
        snap = site.json(f"data/{name}.json")
        if not snap.get("sites"):
            return [f"no bathing water in {label} is listed ({snap.get('error', 'no reason given')})"]
        h = age_h(snap["fetched_at"], at)
        return [f"the list for {label} is {h:.0f} hours old"] if h > LIST_MAX_AGE_H else []
    return check


def check_samples(site, at):
    out = []
    for label, stamp in (("river and lake", (_build(site).get("ecoli_samples") or {}).get("last_ok_at")),
                         ("beach", (site.json("data/coastal.json").get("samples") or {}).get("fetched_at"))):
        if not stamp:
            out.append(f"no {label} samples could be read")
        elif age_h(stamp, at) > SAMPLES_MAX_AGE_H:
            out.append(f"{label} samples were last read {age_h(stamp, at):.0f} hours ago")
    return out


def check_rain(site, at):
    build = _build(site)
    fallback, any_point = build.get("rain_fallback") or {}, build.get("anypoint") or {}
    out = []
    if build.get("today_rain_unavailable", 0) > 5:
        out.append(f"{build['today_rain_unavailable']} places have no rain forecast for today")
    if fallback.get("oldest_stale_h", 0) > MAX_AGE_H and fallback["stale"] > MAX_OLD_RAIN:
        out.append(f"{fallback['stale']} squares used an older rain forecast, the oldest {fallback['oldest_stale_h']} hours old")
    if any_point.get("rain_unavailable_share", 0) > 1 / 3:
        out.append(f"{any_point['rain_unavailable_share']:.0%} of the click-anywhere map has no rain forecast")
    return out


def check_soil(site, at):
    soil = _build(site).get("ecoli_soil") or {}
    if soil.get("fallback", 0) > 0.1 * soil.get("river_spots", 0):
        return [f"{soil['fallback']} of {soil['river_spots']} river places had no soil moisture for the E. coli estimate"]
    return []


def check_rivers(site, at):
    build = _build(site)
    out = []
    if build.get("river_levels", 0) < 70:
        out.append(f"only {build.get('river_levels', 0)} places have a river level, usually about 98")
    if build.get("flood_alerts_unchecked", 0) > build["spots"] / 2:
        out.append(f"flood alerts could not be checked for {build['flood_alerts_unchecked']} of {build['spots']} places")
    return out


def check_weather(site, at):
    out = []
    h = age_h(site.json(f"data/hourly/{PLACES[1]}.json")["made_at"], at)
    if h > WEATHER_MAX_AGE_H:
        out.append(f"the hourly weather is {h:.0f} hours old; the site drops it at 24")
    m = re.search(r'data-co="([^"]*)"', site.text(f"water/{BEACH}/"))
    run = json.loads(html.unescape(m[1])).get("run") if m else None    # none at all is the beach waves check's
    if run and dt.date.fromisoformat(run) < at.date() - dt.timedelta(days=1):
        out.append(f"the beach waves are from the forecast of {run}")
    return out


def check_archive(site, at):
    got = _build(site).get("verification_archive")
    if got is None:
        return None
    return [] if got.get("state") == "ok" else [f"the forecast archive did not save: {got.get('error') or got.get('state')}"]


# The `state` release holds the second copy of the forecast log, which every future test of the forecast reads
# (scripts/state_release.py puts it there about twice a day). A release file must be under 2 GiB.
STATE_COPY_MAX_AGE_H = 30          # published once over 12 h old, at a build; builds are at most about 10 h apart
STATE_FILE_MAX_BYTES = 1_600_000_000


def check_state_copy(site, at, api=None):
    if not (os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPOSITORY")):
        return None                # no way to ask GitHub from here
    api = api or github
    release = api("GET", "releases/tags/state")["id"]
    assets = {a["name"]: a for a in api("GET", f"releases/{release}/assets?per_page=100")}
    problems = []
    if "state-publish-failed.json" in assets:
        problems.append("the last copy of the state to the `state` release failed: see the step "
                        "'Publish state to the rolling release' in the build's log")
    copy = assets.get("dipcast.duckdb.manifest.json") or assets.get("dipcast.duckdb")
    if copy is None:
        problems.append("the `state` release has no copy of the forecast log")
    elif age_h(copy["updated_at"], at) > STATE_COPY_MAX_AGE_H:
        problems.append(f"the release's copy of the forecast log is {age_h(copy['updated_at'], at):.0f} hours old")
    problems += [f"{n} is {a['size'] / 1e9:.1f} GB; a release file must be under 2 GiB"
                 for n, a in sorted(assets.items()) if a["size"] > STATE_FILE_MAX_BYTES]
    return problems


def check_counter(site, at):
    url, token = os.environ.get("ACTIONS_URL"), os.environ.get("ACTIONS_READ_TOKEN")
    if not url or not token:
        return None
    day = at.date().isoformat()
    r = json.loads(fetch(f"{url.rstrip('/')}/?from={day}&to={day}", headers={"Authorization": f"Bearer {token}"}))
    today, cap = r["days"][0], r["write_cap"]
    if today["capped"]:
        return [f"the visit counter reached its limit of {cap} writes on {day}: that day's totals are a minimum"]
    if today["writes"] >= 0.8 * cap:
        return [f"the visit counter has used {today['writes']} of {cap} writes on {day}"]
    return []


def check_links(site, at):
    """Internal links and assets named by the main pages and the four example places.

    Not spots.html: it links every one of about 1,000 place pages, too many to fetch."""
    pages = ["", "about.html", "verification.html"] + [f"spot/{i}/" for i in PLACES]
    host = urllib.parse.urlparse(SITE).netloc
    found, out = {}, []
    for p in pages:
        base = urllib.parse.urljoin(SITE, p)
        try:
            body = site.text(p)
        except Exception as e:
            out.append(str(e))
            continue
        tag = re.search(r"""<base\b[^>]*?\shref=["']([^"']+)["']""", body)
        base = urllib.parse.urljoin(base, tag[1]) if tag else base
        body = re.sub(r"<base\b[^>]*>", "", body)
        body = re.sub(r"<script\b(?![^>]*\bsrc=)[^>]*>.*?</script>", "", body, flags=re.S)
        for ref in re.findall(r"""<[a-z]+\b[^>]*?\s(?:href|src)=["']([^"']+)["']""", body):
            url = urllib.parse.urldefrag(urllib.parse.urljoin(base, html.unescape(ref)))[0].split("?")[0]
            if urllib.parse.urlparse(url).netloc == host:
                found.setdefault(url, p or "the homepage")
    def one(item):
        try:
            site.get(item[0], tries=2)
        except Exception as e:
            return f"{e} (linked from {item[1]})"

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        out += [r for r in pool.map(one, sorted(found.items())[:800]) if r]
    return out


CHECKS = {"homepage": check_home, "search": check_search, "place pages": check_places,
          "forecast age": check_forecast, "overflow feeds": check_feeds, "overflow polls": check_polls, "live status": check_live_status,
          **{f"live status: {c}": check_company_status(c) for c in STATUS_NORMAL},
          "official warnings": check_warnings,
          "beach waves": check_beach,
          "data: sea temperature": check_sea_temperature, "data: Irish EPA": check_ireland,
          "data: Scottish bathing waters": check_nation("scotland", "Scotland"),
          "data: Northern Irish bathing waters": check_nation("northern_ireland", "Northern Ireland"),
          "data: water samples": check_samples, "data: rain forecast": check_rain,
          "data: soil moisture": check_soil, "data: river readings": check_rivers,
          "data: weather and waves": check_weather,
          "data: forecast archive": check_archive,
          "forecast log copy": check_state_copy,
          "visit counter": check_counter, "links and assets": check_links}


def run(names, site=None, at=None) -> dict:
    site, at = site or Site(), at or now()
    results = {}
    for n in names:
        try:
            results[n] = CHECKS[n](site, at)
        except Unreachable as e:
            # The site is down: "homepage" and "forecast age" say so, and the sources are not checked. A source's own
            # file missing from a site that is up is that source's fault.
            down = n.startswith("data:") and not (site.has("") and site.has("data/spots.json"))
            results[n] = None if down else [f"the check could not run: {e}"[:300]]
        except Exception as e:     # a check that cannot run is a problem, not a pass
            results[n] = [f"the check could not run: {e}"[:300]]
    return results


def github(method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}", method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json",
                 "User-Agent": "launch-monitor"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def open_alerts(api) -> dict:
    found = api("GET", f"issues?state=open&per_page=100&creator={urllib.parse.quote(BOT)}")
    return {i["title"][len(PREFIX):]: i["number"] for i in found if i["title"].startswith(PREFIX)}


def notify(results: dict, api=github, at=None) -> None:
    """Open an issue for a new fault, close it on recovery, say nothing otherwise."""
    stamp = (at or now()).astimezone(ZoneInfo("Europe/London")).strftime("%a %d %b %H:%M UK time")
    current = open_alerts(api)
    for name, problems in results.items():
        if problems is None:
            continue
        if problems and name not in current:
            body = (f"@{ALERT_USER} the `{name}` check failed, {stamp}.\n\n" +
                    "\n".join(f"- {p[:300]}" for p in problems[:15]) +
                    "\n\nWhat to do: docs/LAUNCH-MONITORING-2026-12.md. This issue closes itself when the check passes.")
            api("POST", "issues", {"title": PREFIX + name, "body": body, "assignees": [ALERT_USER]})
        elif not problems and name in current:
            api("POST", f"issues/{current[name]}/comments", {"body": f"@{ALERT_USER} recovered: `{name}` passed, {stamp}."})
            api("PATCH", f"issues/{current[name]}", {"state": "closed"})


def round_(names, api=github, wait=120) -> None:
    """One round. A result that would change an alert is checked again after `wait` seconds."""
    results = run(names)
    current = open_alerts(api)
    changed = [n for n, p in results.items() if p is not None and bool(p) != (n in current)]
    if changed:
        time.sleep(wait)
        again = run(changed)
        for n in changed:
            if again[n] is None or bool(again[n]) != bool(results[n]):
                results[n] = None      # not confirmed: leave the alert as it is
            else:
                results[n] = again[n]
    for n, p in results.items():
        print(f"{now():%d %b %H:%M}Z {n}: {'not checked' if p is None else 'ok' if not p else '; '.join(p)}", flush=True)
    notify(results, api)


def window() -> tuple[dt.datetime, dt.datetime]:
    """24 December (rehearsal) to the end of 28 December."""
    def read(key, default):
        return dt.datetime.fromisoformat(os.environ.get(key) or default).replace(tzinfo=dt.timezone.utc)
    return read("MONITOR_FROM", "2026-12-24T00:00"), read("MONITOR_UNTIL", "2026-12-29T00:00")


def in_launch_week(at: dt.datetime) -> bool:
    start, end = window()
    return start <= at < end


def try_round(names) -> None:
    """One round. A failure of GitHub's API waits for the next round: URLError is an OSError, and so are a read that
    times out and a dropped connection, which would otherwise end the job, and in launch week the chain of jobs."""
    try:
        round_(names)
    except (OSError, ValueError, http.client.HTTPException) as e:
        print(f"could not raise or read alerts: {type(e).__name__}: {e}", flush=True)


def loop(minutes: float, every: float = 15) -> bool:
    """In launch week, rounds until `minutes` have passed or the week ends: True if another run should follow.
    At any other time, one round of every check: the next site build or the schedule starts the next run."""
    end = window()[1]
    if not in_launch_week(now()):
        try_round(list(CHECKS))
        return False
    stop = time.monotonic() + minutes * 60
    linked_on = None
    while now() < end:
        began = time.monotonic()
        names = [n for n in CHECKS if n != "links and assets"]
        if linked_on != now().date() and now().hour >= 7:
            names.append("links and assets")
            linked_on = now().date()
        try_round(names)
        rest = every * 60 - (time.monotonic() - began)
        if time.monotonic() + max(rest, 0) >= stop:
            break
        time.sleep(max(rest, 0))
    return now() < end


def drill(api=github, wait=60) -> None:
    """A test alert, the same fault again (which must stay silent), then its recovery."""
    fault = {"test alert": ["This is a test. Nothing is wrong with the site."]}
    notify(fault, api)
    time.sleep(wait)
    notify(fault, api)
    notify({"test alert": []}, api)


def main() -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--once", action="store_true")
    g.add_argument("--loop", type=float, metavar="MINUTES")
    g.add_argument("--drill", action="store_true")
    g.add_argument("--only", choices=list(CHECKS), help="run one check and print it")
    a = ap.parse_args()
    if a.drill:
        drill()
    elif a.once or a.only:
        for n, p in run([a.only] if a.only else CHECKS).items():
            print(f"{n}: {'not checked' if p is None else 'ok' if not p else p}")
    else:
        more = loop(a.loop)
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"more={'true' if more else 'false'}\n")


if __name__ == "__main__":
    main()
