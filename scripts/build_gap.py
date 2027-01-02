"""Waits until the last full build of the site is GAP_MIN minutes past, so two builds do not ask the providers at once.

    python3 scripts/build_gap.py        # in site.yml, just before the build step

An urgent correction never waits: URGENT is "true" (a manual run with "urgent" ticked) or MESSAGE, the pushed commit's,
holds [urgent]. While a build waits it looks for an urgent run queued behind it, and if there is one it stops waiting,
so an urgent run is never held up by another build's gap for longer than one look (LOOK_S). GAP_MIN is empty for the
usual gap and 0 for none; MAX_GAP_MIN is the most it can be, inside the step's limit in site.yml.

It fails open: whatever cannot be read means no wait. It imports nothing from dipcast.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import time
from datetime import datetime

GAP_MIN = 6.0
MAX_GAP_MIN = 7.0
LOOK_S = 20
REPLACED_S = 30 * 60
URGENT_MARK = "[urgent]"
URGENT_NAME = "Urgent site build"   # site.yml's run-name for a manual run with "urgent" ticked
BUILD_STEP = "Build forecasts and site"
SAVE_STEP = "Save mutable state"    # skipped after a page-only build, which asks the providers for nothing
WAITING = ("queued", "pending", "waiting", "requested")


def gh(path: str) -> dict:
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=15, check=True)
    return json.loads(out.stdout)


def seconds(stamp: str) -> float:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def gap_minutes(text: str | None) -> float:
    """The gap asked for: the usual one where nothing, or nothing readable, is set."""
    try:
        gap = float(text or GAP_MIN)
    except ValueError:
        return GAP_MIN
    return min(max(gap, 0.0), MAX_GAP_MIN) if math.isfinite(gap) else GAP_MIN


def marked(message: str | None) -> bool:
    return URGENT_MARK in (message or "").lower()


def urgent(run: dict) -> bool:
    if run["event"] == "workflow_dispatch":
        return run.get("display_title") == URGENT_NAME
    return run["event"] == "push" and marked((run.get("head_commit") or {}).get("message"))


def urgent_waiting(runs: list[dict], this_run: str, at: float) -> bool:
    """Whether an urgent run is queued behind this one, or was lately replaced in the queue: GitHub keeps one waiting
    run, so a later push cancels a waiting urgent one, and the later run carries its correction."""
    return any(str(r["id"]) != this_run and urgent(r)
               and (r["status"] in WAITING or (r.get("conclusion") == "cancelled" and seconds(r["updated_at"]) > at - REPLACED_S))
               for r in runs)


def full_build_ended(jobs: list[dict]) -> float | None:
    """When a run's build step ended, or None if it built nothing or only the pages."""
    for job in jobs:
        steps = {s["name"]: s for s in job.get("steps") or []}
        build, save = steps.get(BUILD_STEP), steps.get(SAVE_STEP)
        if build and save and "skipped" not in (build["conclusion"], save["conclusion"]) and build.get("completed_at"):
            return seconds(build["completed_at"])
    return None


def last_full_build(runs: list[dict], this_run: str, since: float, jobs_of) -> float | None:
    """The latest end of a full build after `since`. A run last touched before then cannot hold one."""
    recent = [r for r in runs if str(r["id"]) != this_run and r["status"] == "completed" and seconds(r["updated_at"]) > since]
    return max((e for r in recent if (e := full_build_ended(jobs_of(r["id"]))) is not None), default=None)


def wait(env: dict, get=gh, now=time.time, sleep=time.sleep, say=print) -> float:
    """Waits if it should, and returns the seconds waited."""
    gap = gap_minutes(env.get("GAP_MIN")) * 60
    if env.get("URGENT") == "true" or marked(env.get("MESSAGE")):
        say("Urgent: not waiting.")
        return 0.0
    if not gap:
        say("BUILD_GAP_MIN is 0: not waiting.")
        return 0.0
    repo, this_run, start = env["GITHUB_REPOSITORY"], env["GITHUB_RUN_ID"], now()
    listing = f"repos/{repo}/actions/workflows/site.yml/runs?per_page=20"
    try:
        ended = last_full_build(get(listing)["workflow_runs"], this_run, start - gap,
                                lambda i: get(f"repos/{repo}/actions/runs/{i}/jobs")["jobs"])
        if ended is None or ended + gap <= start:
            say(f"No full build ended in the last {gap / 60:g} minutes: not waiting.")
            return 0.0
        until = min(ended + gap, start + gap)   # a clock that disagrees cannot make the wait longer than the gap
        say(f"The last full build ended {(start - ended) / 60:.1f} minutes ago: waiting {(until - start) / 60:.1f} minutes. "
            "To skip a wait, see scripts/build_gap.py.")
        while (left := until - now()) > 0:
            if urgent_waiting(get(listing)["workflow_runs"], this_run, now()):
                say("An urgent run is queued behind this one, or was replaced by it: not waiting any longer.")
                break
            sleep(min(LOOK_S, left))
    except Exception as e:  # noqa: BLE001 - a gap is a courtesy: nothing here may hold up or fail a build
        say(f"Could not work out the gap ({type(e).__name__}: {e}): not waiting any longer.")
    return now() - start


if __name__ == "__main__":
    wait(dict(os.environ))
