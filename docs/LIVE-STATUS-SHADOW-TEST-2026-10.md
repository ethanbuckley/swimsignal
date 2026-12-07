# The live-status input in shadow: the test, stated before any shadow forecast is read

Written 20 October 2026. It is committed and pushed before any shadow forecast is logged by a build whose rows
count, and before any shadow row is read, a local build's included. Results go below the line at the end.
Nothing above that line changes after a result is seen, except the window's dates, which are written under
the line when the code goes live. **Ethan approves this statement by merging the PR that carries it.** Nothing
is logged on the live site before that merge.

## Why

PR #254 (`docs/LIVE-STATUS-FEATURE-TEST-2026-10.md`) added each overflow's own recent spill status to the
spill model as three inputs, one candidate per lead 0 to 4, fitted on the EA's 2024 start/stop files. On 2025
it passed all five of its conditions at every lead. It deployed nothing, and named two blocks:
1. **No confirmation on 2026 data with the status read from SwimSignal's own polls.** The candidates were
   trained on EA events; production would read the live feeds.
2. **No rule for a missing status.** With every status input missing, a candidate scored 0.0537 to 0.0653 on
   2025, worse than no status at all. It reads "missing" as "wet spell".

This test is the confirmation #254 asked for. The fallback rule is part of the candidate.

### What #254 compared with, and what this compares with

#254's baseline was D2's model (`spill_model_nine_2024.pkl`, Brier 0.0362 on 2025), not production. D2 was not
adopted (PR #251). Production is `spill_model.pkl`, fitted on United Utilities 2023-25, then the lead
calibration map (`lead_calibration.json`). On 2025 it scored 0.0356 for the nine companies, in-sample at
United Utilities (`docs/NINE-COMPANY-MODEL-TEST-2026-10.md`). So #254 showed the status inputs help D2's
model. It did not show the candidates beat what the site shows. **This test compares the candidates with what
the site shows**: the calibrated chance `p_cal` in the forecast log.

## Seen before writing

All from the `state` release of 20 Oct 2026 05:44 UTC, downloaded read-only.
- **The poller's cadence** (`poll_log.parquet`). The poll runs inside the site build. 339 polls from 16 Sep;
  over 28 Sep to 20 Oct, 266 gaps between polls: median 1.05 h, 95th percentile 6.43 h, 99th 7.30 h, longest
  7.71 h. 58 gaps over 4 h, 20 over 6 h, none over 8 h. From 6 Oct the median gap was 2.11 h. Polls per day
  ranged from 4 (8 and 9 Oct) to 31 (3 Oct).
- **How many overflows would have a known status** under the rule below, at the poll of 20 Oct 05:35 UTC,
  computed by the code in this PR on that state. 88.7% of the 14,199 overflows in the live feeds.

  | Company | In the feed | Data state "live" | Status known (the rule below) |
  |---|---|---|---|
  | Anglian | 1,438 | 95.8% | 91.9% |
  | Northumbrian | 1,575 | 98.0% | 94.3% |
  | Severn Trent | 2,416 | 99.4% | 97.6% |
  | South West | 1,342 | 96.9% | 94.6% |
  | Southern | 996 | 99.9% | **0.0%** |
  | Thames | 573 | 94.9% | 90.6% |
  | United Utilities | 2,255 | 98.8% | 97.3% |
  | Wessex | 1,427 | 98.6% | 94.0% |
  | Yorkshire | 2,177 | 98.4% | 96.6% |

  Southern Water stamps a record only when it changes (`ingest.live`, `feed_on_change`). In a quiet spell its
  freshest stamp is over 6 hours old, so the coverage file counts its polls as stale, and every Southern
  overflow had a stretch over 8 hours without a current reading in its week. So Southern falls back to
  production throughout, and the test says nothing about Southern. Of the 12,593 known, 8 were spilling at
  the poll. The distribution of the inputs was looked at (mean spill-days in the week 0.29, the most 7);
  nothing was compared with any outcome.
- **The published live scores** (`verification_live.json`, production only): 19 scored target days, 29 Sep
  to 19 Oct, 18,786 to 19,275 scored rows and 492 to 506 spills at each lead. Spill rows by company over all
  leads: United Utilities 1,107, Yorkshire 450, Anglian 278, Severn Trent 199, Wessex 128, South West 88,
  Thames 85, Northumbrian 53, Southern 51.
- **The forecast log**: 2,934,555 overflow rows from 12 Sep, about 17,700 a build.

No shadow forecast had been computed for a scored day, and no shadow row had been read.

## The candidate (fixed now)

**The five models.** PR #254's candidates, unchanged, SHA-256 beginning `deb5e1e5ee64`, `e0756b1e9748`,
`ed5bb2b9a39e`, `5180de7086c6` and `ecc835c96d70` (leads 0 to 4). They move from `swimsignal-private` into
`data/processed/live_status/`. The code runs them only if each file's hash matches. No lead calibration map:
#254 scored them without one.

**The three inputs, from the polls**, as #254's "How production would compute the three inputs" said, for a
forecast issued on local day *D* (`model/live_status.py`):
- `spilling_at_issue`: 1 if the build's own poll reads the overflow as discharging (status 1), else 0.
- `spill_days_7d`: spill-days among local days *D*−7 to *D*−1, by `forecast_log.observed_spill_days`, the rule
  the live labels use.
- `spill_hours_24h`: hours spilled on local day *D*−1, at most 24. The intervals are the ones
  `observed_spill_days` uses (each poll's latest event, a running spill ending at the poll that saw it),
  with overlapping intervals merged. *Why the day before and not the 24 hours before the build:* in training
  the two were the same, and every training row with hours above 0 had at least one spill-day in its week.
  The last 24 hours would include this morning, which `spill_days_7d` leaves out.
- Lead *k*'s candidate gives the chance for the local day *k* days after *D*. Rain, season and covariates
  are production's own for that day, from the same site-day table (`forecast.spill_probabilities`).

**When the status is known, and when it is stale.** An overflow's status is known only if all three hold:
1. The build's poll gives it a current status: data state `live` (status 0 or 1, from a feed that updated
   within 6 hours, the record not frozen; `ingest.live.data_states`).
2. Its latest current reading is at most **8 hours** before the forecast is issued.
3. Over its seven-day window, from 00:00 on *D*−7 to its latest reading, there is no stretch longer than
   **8 hours** without a current reading. The stretch running over *D*−7's first midnight counts whole.
   Readings are the half-hour slots in `live_coverage.parquet`.

**Why 8 hours.** It is the poller's cadence above: every gap between polls since 28 Sep was under 7.71 hours,
and 8 is the first whole hour above all of them. So the poller's timetable alone never makes a status stale.
A feed that stops, a frozen record, an offline monitor, or a run of polls that missed the overflow does. It is
also the scorer's `MAX_GAP_H`, set on 1 Oct from the same cadence. So the inputs trust the same polls the
labels are scored on. If GitHub runs the build less often than every 8 hours, statuses go stale and fall back.
That is counted, not prevented.

Slots are local half-hours, so on 25 Oct, when the clocks go back, a stretch that day can read up to an
hour short.

**The fallback.** Where the status is not known, the shadow forecast for that overflow, at every lead, is
production's `p_cal`, the figure the site shows. Where the day has no rain at the overflow's cell, the shadow
is NaN, as production is.

**Cost.** The shadow runs on the site-day table production has already built, so it makes **no Open-Meteo
request** (`tests/test_live_status_shadow.py` checks the request count is the same with it on and off). The
status table is read once per issue day per build, from files the build already holds.

## What is logged, and what is not published

`forecast_overflows` gains five columns, one value per overflow, target day and lead:
- `p_status`: the shadow forecast, with the fallback applied. NULL where there was no rain, and NULL in every
  build before this code.
- `status_known`: whether the overflow's status was known.
- `spilling_at_issue`, `spill_hours_24h`, `spill_days_7d`: the inputs. NULL where the status was not known.

**Nothing reads them but the check below.** The headline, the bar, the five days, alerts, cards,
`spots.json`, `verification_live.json` and `data/verification_live.csv` are unchanged.
`tests/test_live_status_shadow.py` checks that `forecast_point` returns the same result with the shadow on and
off. The forecast log is in the `state` release, which is public, as the ensemble members already are.

## The rows, the labels and the score

**Rows.** The scored live rows the build publishes (`data/verification_live.csv`), as
`forecast_log.verify_live` selects them: the latest forecast issued by 08:00 local on the issue day, overflows
with a live feed, the coverage rules, rain present. Each is joined to its `forecast_overflows` row by the same
selection (`scripts/live_status_shadow_check.py`). Both forecasts are scored on the same rows.

**Labels.** The poll-based live labels, PR #253's method: an overflow-day is a spill if a poll saw an event
touching that day; it is a dry day only if the coverage rules hold (at least 6 known polls, no gap over 8 hours,
seen again the next day). PR #253 measured that this method finds 99.7% of EDM spill-days over 2025 and adds
none. These are the labels `verify_live` already gives.

**Score.** The Brier score at each lead, 0 to 4, all nine companies together, shadow and production. The
difference is shadow minus production, row by row. Its 95% interval is **#254's bootstrap**: the ISO week of
the target day as the cluster, every row of a week drawn together, 2,000 draws from
`numpy.random.default_rng(0)`, one set of draws for every lead, company and subset, the 2.5th and 97.5th
percentiles.

*A caution, stated now.* A 28-day window holds 4 or 5 ISO weeks. A bootstrap over 4 or 5 clusters is crude:
roughly, the interval lies below zero only when the shadow wins in nearly every week. The same interval with
the target day as the cluster is reported beside it, not deciding. This is a choice for Ethan to confirm
before merging.

## Conditions, lead by lead

At lead *k* the shadow **is better** if all four hold, on the window's rows at lead *k*:

1. **A gain.** All nine together, the shadow's Brier is lower than production's, and the 95% interval of
   the difference lies wholly below zero.
2. **No company clearly worse.** At no company with at least 50 spill rows at that lead does the interval lie
   wholly above zero.
3. **Reliability.** At each such company, the shadow's ECE (`training.ece`, 10 equal bins, D2's definition)
   is no higher than production's, or it is at most 0.02.
4. **Not worse at a dry start.** On rows with a known status, not spilling at issue and no spill-day in the
   seven days before, the interval does not lie wholly above zero.

These are #254's conditions 1, 3, 4 and 5, with forecast rain only (the live window has no ERA5-Land
version) and production as the baseline.

## What follows

- **All four pass at lead *k*.** The shadow is eligible to become the default at lead *k*: the candidate where
  the status is known, production where it is not. The switch is its own PR, Ethan's call, and changes the
  model stamp, so the live scores split at it. Before it, the page's wording for the source of a day's risk
  needs a look: a spill already running would now raise the next days' levels too.
- **Any fails at lead *k*.** Production stays at lead *k*. The columns keep logging until a PR removes them.
- **Not enough data** (below). The window extends by 14 days, once. Then it is called inconclusive and nothing
  changes.

## The window

- **Opens** on the first target day whose 08:00 forecasts carried the shadow at every lead 0 to 4: four days
  after the first issue day with a shadow by 08:00 local. That is about four days after the merge. The date is
  written under the line once the code is live.
- **Runs** 28 target days. Read on or after the second day after the last, so the next-day coverage rule has
  run.
- **Minimum data.** At least 200 spill rows with a known status at each lead. The 19 scored days to 19 Oct had
  about 500 spill rows at each lead.
- **Sanity checks, run first** (the check stops on any failure): at least 99% of the window's scored rows have
  a logged `p_status`; the logged `p_cal` matches the published `forecast_calibrated` (mean absolute
  difference under 0.0001, the CSV's rounding); every fallback row's `p_status` equals its `p_cal`.

**The other windows.** The shadow changes no published figure, no `p_cal` and no member, so it does not disturb
the lead-calibration B window (`docs/LEAD-CALIBRATION-B-TEST-2026-10.md`, 18 Oct to 14 Nov) or the
ensemble-rain window (`docs/ENSEMBLE-RAIN-TEST-2026-11.md`). If the B map is adopted inside this window,
production's `p_cal` changes on that date. The comparison stays paired, since each row's shadow and production
come from the same build, and fallback rows take the new map too. The date is written under the line, and the
results are also given before and after it.

**If the candidates, the inputs or the fallback rule change** inside the window, the window ends the day
before. If that leaves fewer than 14 days, it restarts.

## Reported, not deciding

- The day-cluster interval beside the week-cluster one.
- Rows with a known status only, beside all rows.
- Rows spilling at issue and rows not spilling at issue. At lead 0 a spill still running at 00:00 makes the
  day a spill-day, so part of a lead-0 gain is the label's definition, as in #254. Here the status is the
  build's poll, later than 00:00, so that share is larger.
- The share of scored rows with a known status, by company and lead, and how many builds had no shadow.
- Per company at every lead: Brier, difference, both intervals, ECE.

## Expected, stated now (inferred, not conditions)

- **Lead 0 passes.** Most of #254's lead-0 gain came from rows spilling at issue, whose label is all but
  certain. The page's "right now" level already shows those spills, so a lead-0 pass says less about the page
  than about the overflow-day chance.
- **Leads 1 to 4 are open.** #254 gained 8% to 13% over D2 there. Production differs from D2: it is in-sample
  at United Utilities, the largest company in the live rows, and it carries a lead map. Poll-based hours
  under-count short events (Wessex's median event is 2 minutes). And the autumn window over-forecast in both
  2025 and 2026 (PR #253), which a candidate without a map may do more of.

## Not chosen, and why

- **Refitting the candidates on poll-shaped inputs.** There is no year of polls to fit on. #254's candidates
  are what was judged.
- **A lead map for the candidates.** It would be fitted on 2025, which has now judged three candidates.
- **Shadow only where the status is known, NULL elsewhere.** The forecast that would ship has a fallback, so
  the logged figure includes it. `status_known` gives the known-only rows.
- **Status at 00:00 instead of the build's poll.** #254 named the build's poll as what production would use.

---

## Results

Not yet run.

### The window's dates (written 21 Oct 2026, before any shadow row was read)

Read from the forecast log in the `state` release of 21 Oct 2026 10:33 UTC (`forecast_overflows`, opened
read-only). Only whether `p_status` was present in each build was counted. No shadow value was looked at.
- **Live.** PR #262 merged 20 Oct 2026 12:20 UTC (`9a5f13b`). The first build to log the shadow was issued
  at 12:24 UTC (13:24 BST), after that day's 08:00 forecast. Every build from then to 21 Oct 10:26 UTC logged
  `p_status` on every overflow row. The builds earlier on 20 Oct logged none.
- **First issue day with the shadow by 08:00 local.** 21 Oct: builds issued at 01:13 and 06:14 UTC (02:13
  and 07:14 BST).
- **Opens** on target day 25 Oct 2026, whose lead-4 forecast is the 08:00 forecast of 21 Oct. This holds if
  the 08:00 forecasts of 22 to 25 Oct carry the shadow at leads 0 to 3, as every build since the merge has.
  The check confirms it from the log before it scores anything.
- **Runs** 28 target days, 25 Oct to 21 Nov 2026. **Read** on or after 23 Nov 2026.
- **If the minimum data falls short**, the 14-day extension runs to 5 Dec 2026, read on or after 7 Dec.
- 25 Oct is the day the clocks go back, so that day's stretches can read up to an hour short (see "When the
  status is known, and when it is stale").

### Readiness check, 16 November 2026 (counts only; no score, no shadow value compared with an outcome)

Run one week before the read, with `scripts/live_status_shadow_readiness.py` on the `state` release of 16 Nov 2026
01:44 UTC and the published scored file. It counts rows. It computes no score.

**As things stand the read on 23 November cannot be made, and the 14-day extension will not rescue it.**

- **The shadow has had a known status on no decision forecast since issue day 27 October.** On issue days 21 to 24
  October, 87% to 89% of decision forecasts had a known status. From 27 October to 16 November: none. Every one of
  those rows fell back, so its `p_status` is production's own figure.
- **Why.** The rule above calls a status stale if any stretch in the seven-day window ran longer than 8 hours
  without a current reading. Since 25 October there have been six stretches over 8 hours with no current reading
  at any overflow: 16.0 h ending 25 Oct 14:15 UTC, 12.5 h ending 26 Oct 11:15, 10.0 h ending 2 Nov 20:15, 8.5 h
  ending 5 Nov 12:45, 10.5 h ending 9 Nov 21:15 and 8.5 h ending 13 Nov 12:45. One such stretch makes every
  overflow's status unknown for the next seven days, and they have come often enough that a clear week has not
  occurred. The 8 hours was set from the poller's gaps in the 30 days to 20 October, when the longest was 7.71 h.
  The longest gap in a day has since risen from about 5 h to 7 to 8.5 h on most days.
- **Minimum data.** The test needs 200 spill rows with a known status at each lead. In the 12 scored days of the
  window so far (to 14 November): 0 at lead 0, 0 at lead 1, 0 at lead 2, 130 at lead 3, 180 at lead 4. Only target
  days 27 and 28 October hold any. No later day can add one unless polling changes.
- **Sanity checks that do hold:** every scored row in the window has a logged `p_status`, and every fallback row's
  `p_status` equals its `p_cal`.

Rebuilt from the state files to confirm the cause: on issue day 24 October, 12,692 of 14,174 overflows had a window
gap of 8 h or less; on 28 October 27 of 14,173; on 16 November 5 of 14,178.

**What this means beyond the read.** Setting `DIPCAST_LIVE_STATUS=1` today would change no forecast, for the same
reason: the adopted figure uses the same fallback. The gain measured on EA records (#254, #639) cannot reach the site
until the status is known at issue time.

**Nothing is changed by this note.** The rule, the candidates, the window and the read stand as written. The
statement says a change to the inputs or the fallback rule ends the window, so the choice is Ethan's:

1. **Poll more often, leave the rule.** Status needs a current reading at least every 8 hours for seven days. A
   poll that does not depend on a full site build would give that. The window would restart once a clear week
   exists.
2. **Change the rule under a new statement,** for example judging staleness by the latest reading only. That is a
   different candidate and needs its own window.
3. **Let it read as "not enough data".** The 2026 backtest (#639) then remains the only evidence, and the switch
   still does nothing until polling improves.

**Decision, 16 November 2026 (Ethan): poll more often, leave the rule.**

How, with no new code. A status is polled by each site build. GitHub's own schedule has been starting a build every
4 to 7 hours (for example 01:29 and then 08:26 UTC on 16 November), which is what breaks the 8-hour rule. The
workflow already has a way to pace itself: with the repository variable `SELF_PACE` set to 1, each build asks for the
next one 30 minutes after it started (`.github/workflows/site.yml`, job `next-build`; tested 6 November on a
throwaway branch). It is off today.

When. Not before the ensemble-rain window's last target day, 19 November, and its read on 21 November: the
workflow's own note says that at 48 builds a day the ensemble gets no spare Open-Meteo calls. So: **set `SELF_PACE`
to 1 on or after 21 November 2026**, after that read.

```
gh variable set SELF_PACE --body 1
```

What it does to this test. The rule, the candidates and the fallback are unchanged, so the window does not end. It
reads "not enough data" on 23 November and takes its one 14-day extension, to target day 5 December, read on or
after 7 December. A status becomes known again once seven days pass with no stretch over 8 hours: about 28
November if the pacing starts on 21 November. That leaves about 8 target days with a known status. At the roughly
26 spill rows a day seen before the window, that is near the 200 needed at each lead and may fall short. If it
does, the test is inconclusive as stated, and a new window needs a new statement.

Not checked: whether a build every 30 minutes changes anything for the other open windows (regional routing to 27
November, company calibration to 22 November, the combined shadow). Each scores the latest forecast issued by 08:00,
which would then be a fresher one. Their owners should say before the variable is set.

Readiness re-check: run `scripts/live_status_shadow_readiness.py` again on 28 November. It should show a known
status on most decision forecasts from that issue day.

### The read, 23 November 2026: stopped at the coverage check (no score computed)

Run by a scheduled session from `cffdf2f5` (origin/main, 22 Nov 01:57 UTC), on the `state` release of 22 Nov 2026
23:51 UTC (`dipcast.duckdb`, `live_coverage.parquet`, opened read-only) and the published
`data/verification_live.csv` fetched 23 Nov. `scripts/live_status_shadow_check.py` was **not** run. No shadow value
was compared with an outcome.

**Dates.** Re-derived from the log, they match the ones above. The first build with `p_status` was issued 20 Oct
12:24 UTC; the two builds before it (12:13 and 12:14 UTC) logged none, and every build since, to 22 Nov 23:45 UTC,
logged it on every row. The first issue day with the shadow by 08:00 local was 21 Oct. Where a decision forecast
exists for target days 25 Oct to 21 Nov, it carries the shadow at every lead. Some target days have no decision
forecast at some leads because no build ran by 08:00 on issue days 25 and 26 Oct (missed deadlines). The window
stays 25 Oct to 21 Nov.

**Change rules.** `git log origin/main --since=2026-10-20` on `data/processed/live_status` and
`src/dipcast/model/live_status.py` printed nothing, because `--since` stops walking at the first older commit. The
full log lists four commits after be75d83 (20 Oct, the PR itself): 5ac15db1 and 46d3572c (23 Oct) and da8ed379
(24 Oct) change comments, docstrings and one log message only; a5921053 (6 Nov) adds `adopted()`, the switch, off
by default, and leaves `shadow_forecast()` as it was. None changes the candidates, the inputs or the fallback, so
the window does not end early. The full log on `spill_model.pkl` and `lead_calibration.json` ends on 16 Sep: the B
map was not adopted inside the window.

**Coverage fails, and waiting will not fix it.** The published file's last target day is 18 Nov. Target days 19, 20
and 21 Nov are absent. The log has the lead-0 decision forecast for 21 Nov. From `live_coverage.parquet`, by the
scorer's own `coverage_checks`:

| Target day | Median known polls | Share with 6 or more | Share with no gap over 8 h |
|---|---|---|---|
| 18 Nov | 7 | 97.1% | 96.8% |
| 19 Nov | 8 | 97.8% | 0.0% |
| 20 Nov | 4 | 0.0% | 97.4% |
| 21 Nov | 4 | 0.0% | 97.6% |

Builds on 21 Nov were issued at 02:58, 10:33, 17:47 and 22:41 UTC, so no overflow reached 6 known polls. 21 Nov
can never be scored under the coverage rules. Of the 28 target days, 13 are scored (27 Oct to 1 Nov, 6, 7, 8, 10,
12, 14 and 18 Nov).

**Counts (`scripts/live_status_shadow_readiness.py`, counts only).** Unchanged since 16 November. No decision
forecast has had a known status since issue day 27 Oct (21 to 24 Oct: 84% to 86%). Known-status spill rows in the
scored window: 0, 0, 0, 130 and 180 at leads 0 to 4, against the minimum of 200. Three more stretches over 8 hours
with no current reading at any overflow came after the 16 November note: 10.5 h ending 16 Nov 18:45 UTC, 8.5 h
ending 17 Nov 10:45 and 9.0 h ending 19 Nov 17:15. The sanity checks the readiness script makes hold: every scored
row has a logged `p_status`.

**`SELF_PACE` is not set.** `gh variable list` on 23 Nov shows no `SELF_PACE`. The decision of 16 November was to set
it on or after 21 November. Until it is set, no status can become known, and the 14-day extension cannot add a
known-status row.

**What this means (inferred from the counts above, not a scored result).** The minimum data falls short at every
lead whether or not 21 Nov is ever scored, since no day after 28 Oct can add a known-status row. Under "The window",
that takes the one 14-day extension: target days to 5 Dec 2026, read on or after 7 Dec. The read on 7 Dec needs 5 Dec
scored, which needs at least 6 builds that day. If `SELF_PACE` is set by 24 Nov and a clear week follows, about
8 target days could carry a known status, which may still fall short of 200 at each lead. If it falls short on
7 Dec, the test is inconclusive as stated.

No condition was evaluated. No lead is eligible. Nothing is switched.

### 28 November 2026: `SELF_PACE` set, and a second window

`SELF_PACE` set to 1 at 21:36 UTC on Ethan's yes. The first window's read on or after 7 December goes ahead as written. A second window, stated before its data, opens from 6 December once statuses are known again: `LIVE-STATUS-SHADOW-WINDOW-2-2026-11.md`.

### The read, 7 December 2026: inconclusive (minimum data not met after the extension)

Run by a scheduled session from `2195863c` (origin/main, 7 Dec), on the `state` release of 7 Dec 2026 06:38 UTC
(`dipcast.duckdb`, `live_coverage.parquet`) and the published `data/verification_live.csv` fetched 7 Dec. All three
files were opened read-only; their SHA-256 matched before and after the run (`dipcast.duckdb` begins `6c258a5d`,
`live_coverage.parquet` `d632d6db`, the CSV `d155b256`). No Open-Meteo call was made.

**Window.** Target days 25 Oct to 5 Dec 2026: the 28 days and the one 14-day extension. 16 of the 42 days are scored.
The change rules still hold. Since be75d83 (the shadow's own PR) the commits on `src/dipcast/model/live_status.py` change
comments (5ac15db1, 46d3572c, da8ed379) or add the switch, off by default (a5921053, 6 Nov; e13e628e, 1 Dec, lets it
name companies). None changes the candidates, the inputs or the fallback. `spill_model.pkl` and `lead_calibration.json`
last changed on 16 Sep. `DIPCAST_LIVE_STATUS` is not set.

**Sanity checks pass.** `scripts/live_status_shadow_check.py`, run as stated:
- 81,353 scored rows in the window; every one has a logged `p_status` (share 1.0, needs 0.99).
- Logged `p_cal` against published `forecast_calibrated`: mean absolute difference 0.000024 (needs under 0.0001).
- Every fallback row's `p_status` equals its `p_cal` (mean absolute difference 0).

**Minimum data is not met at any lead.** Spill rows with a known status, against 200 needed at each lead:

| Lead | Scored rows | Spill rows | Spill rows, status known |
|---|---:|---:|---:|
| 0 | 18,341 | 770 | 0 |
| 1 | 15,766 | 580 | 0 |
| 2 | 15,819 | 568 | 0 |
| 3 | 15,733 | 687 | 131 |
| 4 | 15,694 | 716 | 181 |

All the known-status rows come from issue days 21 to 24 Oct (84% to 86% known). No decision forecast from issue day
27 Oct to 7 Dec had a known status. Between 25 Oct and 5 Dec there were 23 stretches over 8 hours with no current reading
at any overflow, the longest 25.0 h ending 4 Dec 03:45 UTC. Each one makes every status unknown for seven days.

**Result.** The extension has been used, so under "What follows" the test is **inconclusive**. No condition decides
anything and no lead is eligible. Production stays at every lead. The columns keep logging.

The script still printed its four condition flags per lead (in its JSON). They are not a result. At leads 0 to 2 every
row fell back, so the shadow is production's own figure. The flags there only reflect that the check compares the logged
`p_status` at full precision with the CSV's figure rounded to 4 decimals: differences near 0.0000001, with intervals that
can sit wholly above or below zero. At leads 3 and 4 the known rows fall in one ISO week and two target days, so their
intervals are degenerate.

**Window 2 has not opened.** `scripts/live_status_shadow_readiness.py` from target day 6 Dec: 0% of decision forecasts
had a known status on issue days 6 and 7 Dec, against the 80% the second statement needs. The last stretch over 8 hours
ended 4 Dec 13:45 UTC (10.0 h).

**Build pace.** The push Worker's dispatch is running. `gh run list --workflow site.yml` shows `workflow_dispatch` builds
every 3 hours from 5 Dec 06:00 UTC (PR #800's pace), with GitHub's own schedule between them. Since then no gap between
builds has exceeded 3.1 hours. The pace is no longer the blocker. The seven-day rule is. If no stretch over 8 hours
comes, statuses should be known from issue day 12 Dec, the first whose seven-day window starts after 4 Dec (inferred, not
yet observed). Window 2 would then open on that day's target days.

**Next.** Run the readiness script on the first `state` release of 12 or 13 Dec. If it shows at least 80% known, window
2's opening date goes under its statement's line. If a new stretch over 8 hours appears, record its cause.
