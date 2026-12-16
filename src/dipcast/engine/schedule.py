"""Which models are due at an issue time, and what an update cadence costs in GitHub Actions runner time.

A model is due when both hold:
  * its cadence has passed since its last issue for that place and lead (15 min, 1 h, or the first run on or after
    DAILY_HOUR local time on a new local day), and
  * its inputs changed since that issue (inputs_fingerprint), or MAX_QUIET has passed. Re-issuing the same inputs
    adds rows and no information, so an engine that can run every 15 minutes issues only when something arrived.

The engine runs inside whatever starts it (the site build today). A cadence is only as fast as those runs: the cadence
says the most often a model is re-issued, never that it will be. That gap is logged (issue_gap_min on every row).

cost() is the runner-time arithmetic in docs/FORECAST-ENGINE-2026-12.md, "How often can it run for £0".
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

TZ = "Europe/London"
DAILY_HOUR = 6                       # a daily model issues at the first run on or after 06:00 local time
CADENCE = {"15min": pd.Timedelta(minutes=15), "hourly": pd.Timedelta(hours=1)}
MAX_QUIET = pd.Timedelta(hours=6)    # re-issue unchanged inputs at least this often, so a silent engine is visible


@dataclass(frozen=True)
class Last:
    issued_at: pd.Timestamp
    inputs_fp: str


def due(cadence: str, issued_at: pd.Timestamp, last: Last | None, inputs_fp: str) -> tuple[bool, str]:
    if last is None:
        return True, "first issue"
    gap = issued_at - last.issued_at
    if gap <= pd.Timedelta(0):
        return False, "not after the last issue"
    if cadence == "daily":
        now_l, last_l = issued_at.tz_convert(TZ), last.issued_at.tz_convert(TZ)
        if now_l.hour < DAILY_HOUR:
            return False, f"daily: before {DAILY_HOUR:02d}:00"
        if last_l.date() == now_l.date() and last_l.hour >= DAILY_HOUR:
            return False, "daily: already issued today"
        return True, "daily"
    if gap < CADENCE[cadence]:
        return False, f"{cadence}: last issue {gap.total_seconds() / 60:.0f} min ago"
    if inputs_fp == last.inputs_fp and gap < MAX_QUIET:
        return False, "inputs unchanged"
    return True, "inputs changed" if inputs_fp != last.inputs_fp else "quiet limit"


# ------------------------------------------------------------------ runner time
FREE_PRIVATE_MIN = 2000              # GitHub Free: included minutes a month for private repositories (Linux 1x)


def cost(run_min: float, runs_per_day: float, private: bool, days: float = 30.0) -> dict:
    """Runner minutes a month for a job of run_min minutes run runs_per_day times. GitHub bills each job rounded up to
    the minute. Standard GitHub-hosted runners are free for public repositories; a private repository on GitHub Free
    has FREE_PRIVATE_MIN Linux minutes a month."""
    import math
    per_month = math.ceil(run_min) * runs_per_day * days
    out = {"run_min": run_min, "runs_per_day": runs_per_day, "minutes_per_month": round(per_month),
           "billed": private}
    if private:
        out["share_of_free_allowance"] = round(per_month / FREE_PRIVATE_MIN, 2)
    return out
