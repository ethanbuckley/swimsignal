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


class Site:
    """One round's downloads, each fetched once."""

    def __init__(self, get=fetch):
        self.get, self.seen = get, {}

    def text(self, path: str) -> str:
        if path not in self.seen:
            self.seen[path] = self.get(urllib.parse.urljoin(SITE, path)).decode("utf-8", "replace")
        return self.seen[path]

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
    h = age_h(feeds["polled_at"], at)
    if h > MAX_AGE_H:
        out.append(f"overflow feeds were last read {h:.1f} hours ago (limit {MAX_AGE_H})")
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
          "forecast age": check_forecast, "overflow feeds": check_feeds, "live status": check_live_status,
          "official warnings": check_warnings,
          "beach waves": check_beach, "visit counter": check_counter, "links and assets": check_links}


def run(names, site=None, at=None) -> dict:
    site, at = site or Site(), at or now()
    results = {}
    for n in names:
        try:
            results[n] = CHECKS[n](site, at)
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
