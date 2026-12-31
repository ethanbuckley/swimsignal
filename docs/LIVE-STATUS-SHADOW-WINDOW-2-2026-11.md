# Live-status shadow: a second window, stated before its data

Written 28 November 2026 and pushed before any row of the new window exists. It follows
`LIVE-STATUS-SHADOW-TEST-2026-10.md` (the shadow), whose first window cannot get enough known-status rows: since issue
day 27 October no decision forecast has had a known status, because builds came more than 8 hours apart and the
statement's staleness rule (unchanged here) then marks every status unknown. Ethan's decision of 16 November was
"poll more often, leave the rule", by setting the repository variable `SELF_PACE` to 1. It was not set by 23 November.
On 28 November Ethan accepted the recommendation to poll more often again.

## What stays exactly as stated

The candidate, its inputs and fallback, the 8-hour staleness rule, the four conditions lead by lead, the sanity
checks, the minimum data (200 spill rows with a known status at each lead), the one 14-day extension, what follows
from each outcome, and everything under "Reported, not deciding": all as in `LIVE-STATUS-SHADOW-TEST-2026-10.md`.
The first window's read (on or after 7 December 2026, after its extension) is made as that statement says.

## What is new: the window

- **Opens** on the first target day on or after 6 December 2026 (after the first window's last target day, 5
  December, so the two never share a day) whose issue day's 08:00 decision forecasts have a known status on at least
  80% of rows, by `scripts/live_status_shadow_readiness.py` (counts only). With polling every 30 minutes from about
  29 November, the seven-day rule clears about 6 December (inferred).
- **Runs** 28 target days. Read on or after the second day after the last.
- **Not enough data:** the one 14-day extension, then inconclusive, as stated.
- **If polling stops again** (any stretch over 8 hours with no current reading at any overflow after the window opens),
  the days it touches are scored as the statement's rules say: their statuses are unknown and they fall back to
  production. The window does not restart for it.

## Seen before writing

Counts only, from the record's 16 and 23 November checks: no known status since issue day 27 October, and known-status
spill rows of 0, 0, 0, 130 and 180 at leads 0 to 4 in the first window. No shadow value has been compared with an
outcome in any window.

## What it needs

`SELF_PACE` set to 1 (Ethan's step; one command: `gh variable set SELF_PACE --body 1`). Until it is set, the window
cannot open.

## Set

`SELF_PACE` was set to 1 on 28 November 2026 at 21:36 UTC, on Ethan's yes ("Yes, set it"), with `gh variable set SELF_PACE --body 1`.

## Amendment 1 (14 December 2026): the fallback at leads 2 to 4, before the window opens

Written and pushed before the window has opened (the readiness check of 14 December, below, shows 78.5% known against
80%), so before any of its target days is fixed. Nothing in "What stays exactly as stated" changes. The statement's
fallback is the production forecast as published; this restores it.

**What went wrong.** From 7 December the page's chance at leads 2 to 4 is the ensemble members' mean (the D4 switch,
#863), logged as `p_cal`. The shadow was computed before that switch, so where a status was unknown it logged the
single forecast (`p_cal_single`) as `p_status`, not the published figure. On target days 8 to 13 December the read's
sanity check ("every fallback row's `p_status` equals its `p_cal`") fails: mean difference 0.011, every mismatched row
(11,779, all at leads 2 to 4) exactly its `p_cal_single`, none other. The read as written would stop. `check()` was run
on those days for its sanity flags only; no score or condition was printed or read.

**The fix.** From PR #953's merge the shadow is computed after the ensemble switch
(`docs/LIVE-FORECAST-2026-12.md`), so new rows fall back to `p_cal`. For rows logged before the merge, the read applies
`published_fallback` (`scripts/live_status_shadow_check.py`) before `check()`: an unknown row whose `p_status` is
exactly its `p_cal_single` takes its `p_cal`. Any other mismatch is left, and the sanity check stops the read as
before. The output records how many rows were set, by lead.

**What this means for the comparison.** At leads 2 to 4 a known row compares the candidate, built on the single
forecast's rain, with the published members' mean. That is the comparison the switch would make, since with
`DIPCAST_LIVE_STATUS` on a known row publishes the candidate in place of the mean. It is a harder comparator than the
one the backtests used (production on single-forecast rain). Leads 0 and 1 are unchanged.

### Readiness, 14 December 2026

`scripts/live_status_shadow_readiness.py` on the `state` release of 14 Dec 11:19 UTC, target days 6 to 20 Dec: 0% known
on issue days 6 to 11 Dec, then 78.4%, 78.5% and 78.5% on 12, 13 and 14 Dec. Under 80%, so the window has not opened.
Southern Water is 0 of 118 known: its feed was not updated for about 11 hours on the night of 8 to 9 December (feed age
3.5 h at the 02:31 UTC poll, 9.0 h at 08:01, 0.0 h at 11:01), so its last current reading before 11:01 was at 02:31,
8.5 hours earlier. The 127 Scottish Water overflows in the count have no coverage readings at all, so they are never
known. If no feed stalls again, Southern is known from issue day 17 Dec (its 8.5-hour stretch leaves the seven-day
window) and the share is about 86.5% (inferred); the window would then open on target day 17 Dec, run to 13 Jan 2027,
and be read on or after 15 Jan 2027.

## Closed as superseded (31 December 2026)

This window will not be read. No shadow value in it has been compared with an outcome.

**Why.** `DIPCAST_LIVE_STATUS` has been on since 15 December. Where a status is known, the published `p_cal` is the
candidate's own figure, so the window compares the candidate with itself. In the log the two are identical from
16 December. A result of "no difference" would say nothing about live status, so it must not be reported as a fail.

**What replaces it.** The question, whether live status holds up on the site's own forecasts, gets a new test that
rebuilds the forecast without status from the log. Its rules were written on 31 December, before any outcome of its
window, and it is read after 21 March 2027.
