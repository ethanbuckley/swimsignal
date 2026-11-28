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
