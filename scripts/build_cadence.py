"""Whether the site builds often enough for the live scores and the live-status shadow (docs/LIVE-FORECAST-2026-12.md).

A target day is scored only if each overflow was polled at least MIN_KNOWN_POLLS times that day with no gap over
MAX_GAP_H (forecast_log), and the polls run inside the site build. This reads site.yml's successful runs from GitHub
and prints, per UK day: builds, the longest gap between build starts (the stretch from the last build before
midnight and to the first after the next midnight included), whether the day passes the scoring rule, and the
builds by trigger. It also prints how long ago the push Worker last dispatched a build: over DISPATCH_STALE_H means
the Worker's dispatch has stopped (its token expired or was revoked, or the Worker is down).

    python scripts/build_cadence.py 2026-12-01            # from that day to yesterday
    python scripts/build_cadence.py 2026-12-01 --json out.json

Read-only: it lists runs through `gh api` and writes nothing but the optional JSON. A start time is when the run
started, not when it polled, which is some minutes later; on a day near the rule's edge that can differ (#800 found
one such day in 28)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from dipcast.forecast_log import MAX_GAP_H, MIN_KNOWN_POLLS

UK = ZoneInfo("Europe/London")
REPO = "ethanbuckley/swimsignal"
DISPATCH_STALE_H = 4.0   # the Worker asks when the forecast is 150 min old, on a 30-minute cron: about every 3 h


def day_rows(starts: list[datetime], first: date, last: date, events: list[str] | None = None) -> list[dict]:
    """One row per UK day from `first` to `last`: builds started that day, the longest gap in hours, whether the day
    passes (at least MIN_KNOWN_POLLS builds and no gap over MAX_GAP_H) and, given `events`, the builds by trigger."""
    order = sorted(range(len(starts)), key=lambda i: starts[i])
    t = [starts[i] for i in order]
    ev = [events[i] for i in order] if events else None
    rows, d = [], first
    while d <= last:
        a = datetime(d.year, d.month, d.day, tzinfo=UK)
        b = a + timedelta(days=1)
        inside = [i for i, x in enumerate(t) if a <= x < b]
        before = [x for x in t if x < a]
        after = [x for x in t if x >= b]
        pts = ([before[-1]] if before else [a]) + [t[i] for i in inside] + ([after[0]] if after else [b])
        gap = max((y - x).total_seconds() / 3600 for x, y in zip(pts, pts[1:]))
        row = {"day": d.isoformat(), "builds": len(inside), "longest_gap_h": round(gap, 1),
               "passes": len(inside) >= MIN_KNOWN_POLLS and gap <= MAX_GAP_H}
        if ev is not None:
            by: dict[str, int] = {}
            for i in inside:
                by[ev[i]] = by.get(ev[i], 0) + 1
            row["by_trigger"] = by
        rows.append(row)
        d += timedelta(days=1)
    return rows


def _runs(since: date) -> list[dict]:
    """site.yml's runs created since `since` (UTC), every page; a page that fails is tried three times."""
    out, page = [], 1
    while True:
        url = (f"repos/{REPO}/actions/workflows/site.yml/runs?per_page=100&page={page}"
               f"&created=>={since.isoformat()}")
        for attempt in range(3):
            r = subprocess.run(["gh", "api", url], capture_output=True, text=True)
            if r.returncode == 0:
                break
            time.sleep(5 * (attempt + 1))   # GitHub's API answers 504 now and then
        else:
            raise SystemExit(f"gh api failed three times on page {page}: {r.stderr.strip()}")
        got = json.loads(r.stdout).get("workflow_runs", [])
        out += got
        if len(got) < 100:
            return out
        page += 1


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("first", help="first UK day, YYYY-MM-DD")
    ap.add_argument("last", nargs="?", help="last UK day (default yesterday)")
    ap.add_argument("--json", help="also write the rows here")
    a = ap.parse_args(argv)
    first = date.fromisoformat(a.first)
    last = date.fromisoformat(a.last) if a.last else datetime.now(UK).date() - timedelta(days=1)
    runs = [r for r in _runs(first - timedelta(days=2)) if r.get("conclusion") == "success" and r.get("run_started_at")]
    starts = [datetime.fromisoformat(r["run_started_at"].replace("Z", "+00:00")) for r in runs]
    rows = day_rows(starts, first, last, [r["event"] for r in runs])
    for r in rows:
        print(f"{r['day']}  builds {r['builds']:3d}  longest gap {r['longest_gap_h']:5.1f} h  "
              f"{'passes' if r['passes'] else 'fails '}  {r['by_trigger']}")
    passed = sum(r["passes"] for r in rows)
    print(f"\n{passed} of {len(rows)} days pass (at least {MIN_KNOWN_POLLS} builds, no gap over {MAX_GAP_H:g} h)")
    disp = [s for s, r in zip(starts, runs) if r["event"] == "workflow_dispatch"]
    if disp:
        age = (datetime.now(timezone.utc) - max(disp)).total_seconds() / 3600
        print(f"Last dispatched build {max(disp):%Y-%m-%d %H:%M} UTC, {age:.1f} h ago"
              + (f": over {DISPATCH_STALE_H:g} h, so the push Worker's dispatch has probably stopped" if age > DISPATCH_STALE_H else ""))
    else:
        print("No dispatched build in the period: the push Worker's dispatch is not running")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(rows, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1:])
