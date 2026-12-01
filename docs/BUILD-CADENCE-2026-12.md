# Build cadence and the live scores (1 December 2026)

A diagnosis, from public run records and the published scores. It changes no rule, threshold or window.

## The finding

A target day is scored only if each overflow was seen at least 6 times that day with no gap over 8 hours, midnight
to midnight (`forecast_log.py`, `MIN_KNOWN_POLLS` and `MAX_GAP_H`). The live feeds are polled when the site builds. So
a day with fewer than 6 builds, or a gap over 8 hours between them, cannot be scored.

**Established.** For the target days of 23 October to 19 November, "6 or more successful builds and no gap over 8
hours" (from `gh run list --workflow site.yml`, start times, UK days) matches whether the published
`verification_live.csv` has scored rows on 27 of 28 days. The one miss is 10 November (10 builds, longest gap 8.7 h,
yet scored), probably because a build polls some minutes after it starts. The list of days with no scored rows is the
ensemble rain D4 read's (PR #797). The company calibration A8 read (PR #798) found 13 of its 28 days scored.

**Established.** From 20 to 30 November two days pass the rule: 25 November and 29 November, the day `SELF_PACE` ran
until it was deleted that evening. On 30 November there were 2 builds and an 11.5-hour gap.

**Inferred.** GitHub's own half-hourly schedule gave 2 to 5 runs a day all November. At that pace no day is scored
unless pushes to `main` add builds. Unless the pace changes before the windows end:
- D4's extension (to target day 3 December, read on or after 5 December) and A8's (to 6 December, read on or after
  9 December) gain at most two scorable days each, so both will probably end "inconclusive" as their protocols
  define it;
- the live-status shadow's second window cannot open (it needs statuses no more than 8 hours stale);
- the Accuracy page's live figures stop growing.

## Days, 23 October to 30 November 2026

"Scored rows" is from the D4 read's list and stops at its window's end, 19 November.

| Day (UK) | Builds | Longest gap, h | Passes 6 and 8 h | Scored rows |
|---|---:|---:|---|---|
| 2026-10-23 | 8 | 5.0 | yes | yes |
| 2026-10-24 | 13 | 4.4 | yes | yes |
| 2026-10-25 | 10 | 14.1 | no | none |
| 2026-10-26 | 15 | 11.1 | no | none |
| 2026-10-27 | 18 | 5.5 | yes | yes |
| 2026-10-28 | 8 | 5.8 | yes | yes |
| 2026-10-29 | 17 | 7.0 | yes | yes |
| 2026-10-30 | 12 | 7.0 | yes | yes |
| 2026-10-31 | 32 | 6.5 | yes | yes |
| 2026-11-01 | 13 | 7.8 | yes | yes |
| 2026-11-02 | 10 | 10.1 | no | none |
| 2026-11-03 | 4 | 7.5 | no | none |
| 2026-11-04 | 4 | 7.9 | no | none |
| 2026-11-05 | 12 | 8.2 | no | none |
| 2026-11-06 | 11 | 7.7 | yes | yes |
| 2026-11-07 | 7 | 6.9 | yes | yes |
| 2026-11-08 | 9 | 6.7 | yes | yes |
| 2026-11-09 | 3 | 10.6 | no | none |
| 2026-11-10 | 10 | 8.7 | no | yes |
| 2026-11-11 | 5 | 7.8 | no | none |
| 2026-11-12 | 7 | 7.9 | yes | yes |
| 2026-11-13 | 11 | 8.2 | no | none |
| 2026-11-14 | 6 | 7.2 | yes | yes |
| 2026-11-15 | 4 | 7.3 | no | none |
| 2026-11-16 | 3 | 10.3 | no | none |
| 2026-11-17 | 7 | 8.7 | no | none |
| 2026-11-18 | 7 | 7.7 | yes | yes |
| 2026-11-19 | 8 | 9.3 | no | none |
| 2026-11-20 | 4 | 7.8 | no |  |
| 2026-11-21 | 4 | 7.6 | no |  |
| 2026-11-22 | 5 | 7.8 | no |  |
| 2026-11-23 | 2 | 10.7 | no |  |
| 2026-11-24 | 16 | 10.4 | no |  |
| 2026-11-25 | 10 | 7.5 | yes |  |
| 2026-11-26 | 7 | 10.2 | no |  |
| 2026-11-27 | 5 | 8.8 | no |  |
| 2026-11-28 | 14 | 8.3 | no |  |
| 2026-11-29 | 47 | 0.9 | yes |  |
| 2026-11-30 | 2 | 11.5 | no |  |

## What this PR does, and what only Ethan can do

The push Worker already has a cron that asks GitHub for a build every 30 minutes, off until the secret
`GITHUB_DISPATCH_TOKEN` is set (`push/README.md`, "Starting the site's build"). This PR sets its pace,
`DISPATCH_FRESH_MIN = "150"`: a build is asked for only when the last forecast is at least 150 minutes old. With the
cron every 30 minutes that is a build about every 2.5 to 3 hours, 8 to 10 a day with GitHub's own, against 48 at the
30-minute pace that `SELF_PACE` used. That passes the scoring rule with room: 8 or more polls, gaps near 3 hours.

Nothing changes until Ethan does `push/README.md`'s "Setting it up" steps 1 to 8: a fine-grained token with Actions
read and write on this repository only, `npx wrangler secret put GITHUB_DISPATCH_TOKEN`, `npx wrangler deploy`.

**Not known.** Why `SELF_PACE` was deleted on 29 November is not recorded in the repository. The memory of that night
records the deletion and that it had dispatched a build every 30 minutes. If the reason was the load on GitHub, a
build every 3 hours is a fifth of it. If it was something else, this pace may not answer it.

**Open-Meteo.** Each build's calls stay inside the enforced daily ration (PR #243: 9,000 a day, held by a ledger
before every request). On 31 October, 32 builds used 6,827 calls.

## If nothing changes

Read D4 on 5 December and A8 on 9 December as their protocols say. Each will likely be called inconclusive, and each
protocol then leaves a second window to Ethan. A second window run at the current pace would fail the same way.
