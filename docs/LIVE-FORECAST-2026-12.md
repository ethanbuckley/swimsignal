# A forecast refreshed often enough for live status (14 December 2026)

Measured on 14 December 2026 from GitHub's run records, the `state` release of 14 Dec 11:19 UTC and the published
`verification_live.csv`. Development and operations only: no window, threshold or issued forecast changes, nothing is
switched on, no secret is set and no Worker is deployed.

## The answer

- **The build pace is fixed, and has been since 5 December.** The push Worker's dispatch (#800) has asked for a build
  about every 3 hours since 06:00 UTC on 5 December. Every UK day from 5 to 13 December passes the scoring rule (at
  least 6 builds, no gap over 8 hours), against 2 of the 11 days from 20 to 30 November. The token and deploy that
  #800 waited on are done: the dispatched runs are started as `ethanbuckley`, which is what a fine-grained token of
  his gives.
- **Statuses are known again, but window 2 has not opened.** From issue day 12 December, 78.5% of decision forecasts
  have a known status, against the 80% window 2 needs. Southern Water's own feed stopped updating for about 11 hours
  on the night of 8 to 9 December, which leaves all 118 of its overflows unknown until issue day 17 December. If no
  feed stalls before then, the window opens on target day 17 December and is read on or after 15 January 2027
  (inferred).
- **A bug would have hit the switch.** Since the ensemble headline switch of 7 December, the live-status shadow fell
  back to the single forecast where a status was unknown, not to the published members' mean. Switched on, it would
  have quietly undone the D4 switch at every English overflow with an unknown status, and window 2's read would have
  stopped at its own sanity check. Fixed in this PR, with a stated amendment to window 2 for the rows already logged.
- **Turning the forecast on stays one variable.** `DIPCAST_LIVE_STATUS` already takes `1` or company names (#701,
  #809). This PR adds what a swimmer reads when it is on, shown only while it is on.

## 1. Build cadence since 1 December

From `scripts/build_cadence.py 2026-12-01 2026-12-13` (new in this PR; successful `site.yml` runs, by start time, UK
days; a day's longest gap includes the stretches over its two midnights).

| Day | Builds | Longest gap, h | Passes 6 and 8 h | Dispatched | Schedule | Push |
|---|---:|---:|---|---:|---:|---:|
| 1 Dec | 10 | 14.4 | no | 0 | 1 | 9 |
| 2 Dec | 1 | 23.6 | no | 0 | 1 | 0 |
| 3 Dec | 1 | 35.0 | no | 0 | 1 | 0 |
| 4 Dec | 22 | 35.0 | no | 0 | 2 | 20 |
| 5 Dec | 23 | 3.1 | yes | 5 | 3 | 15 |
| 6 Dec | 8 | 3.1 | yes | 5 | 3 | 0 |
| 7 Dec | 13 | 3.0 | yes | 7 | 3 | 3 |
| 8 Dec | 19 | 3.0 | yes | 5 | 2 | 12 |
| 9 Dec | 9 | 3.0 | yes | 6 | 2 | 1 |
| 10 Dec | 9 | 3.0 | yes | 8 | 1 | 0 |
| 11 Dec | 40 | 3.2 | yes | 4 | 2 | 34 |
| 12 Dec | 14 | 3.1 | yes | 7 | 1 | 6 |
| 13 Dec | 10 | 3.0 | yes | 8 | 2 | 0 |

**Established.** The longest gap since 4 December 13:45 UTC is 3.2 hours. GitHub's own half-hourly schedule gave 1 to
3 runs a day; without the dispatch, a day with no pushes still fails (2 and 3 December). The dispatched runs come
every 3 hours, at times like 02:00, 05:00, 08:00 and 11:00 UTC: the Worker asks when the forecast is 150 minutes old,
on a 30-minute cron, and a build takes about 12 to 15 minutes.

**What it means for the live scores.** `forecast_log.py` scores a target day only where each overflow was polled at
least 6 times (`MIN_KNOWN_POLLS`) with no gap over 8 hours (`MAX_GAP_H`). `verification_live.csv` has scored rows on
every target day from 5 to 13 December (9 of 9), and on 2 of the 11 days from 20 to 30 November (25 and 29 Nov).

## 2. The live-status readiness check

`scripts/live_status_shadow_readiness.py` on the `state` release of 14 Dec 11:19 UTC (downloaded read-only to a
scratch folder; SHA-256 of `dipcast.duckdb` 81139bb2…, unchanged after the run), target days 6 to 20 December. Counts
only: no shadow figure was compared with an outcome.

| Issue day | Decision forecasts | Status known |
|---|---:|---:|
| 2, 3, 5 to 11 Dec | 1,466 to 7,335 a day | 0% |
| 12 Dec | 7,335 | 78.4% |
| 13 Dec | 7,335 | 78.5% |
| 14 Dec | 7,335 | 78.5% |

Known-status spill rows on scored target days so far (6 to 13 Dec), against 200 needed at each lead: 102, 23, 0, 0 and 0
at leads 0 to 4. These are before the window opens and do not count toward it. The last stretch over 8 hours with no
current reading at any overflow ended 4 Dec 13:45 UTC, so issue day 12 December was the first with statuses known, as
#859 inferred.

**Why 78.5%, not more.** Lead-0 decision forecasts on issue day 14 December, by company:

| Company | Overflows | Known | Why the rest are not |
|---|---:|---:|---|
| South West Water | 33 | 100% | |
| Thames Water | 192 | 96.9% | single overflows: a stretch over 8 h, or no recent reading |
| Severn Trent Water | 256 | 96.5% | the same |
| Wessex Water | 271 | 96.3% | the same |
| Anglian Water | 176 | 96.0% | the same |
| Yorkshire Water | 120 | 90.0% | the same |
| Northumbrian Water | 26 | 84.6% | the same |
| United Utilities | 148 | 84.5% | 21 with a stretch over 8 h, several of 24 to 56 h (single monitors, not the feed) |
| Southern Water | 118 | 0% | the whole feed: an 8.5 h stretch ending 9 Dec 11:01 UTC |
| Scottish Water | 127 | 0% | no coverage readings at all: never known |

**Southern's feed, established from `poll_log.parquet`.** Feed age at each poll on 9 December: 3.5 h at 02:31 UTC,
6.2 h at 05:13, 9.0 h at 08:01, 0.0 h at 11:01. A reading counts as current only from a feed updated in the last 6
hours, so the 05:13 and 08:01 polls did not count, and the stretch between current readings was 02:31 to 11:01. Every
other company's feed was current at all 127 polls since 5 December.

**Would polling faster have helped? Partly (inferred).** At a poll every 30 minutes the last current reading would
have been near 05:00, so the stretch would have been about 6 hours and Southern would have stayed known. But Southern's
feed stalls far more often than the others. From the poll log since 16 September, reading each poll's feed age back to
the feed's update time: Southern shows 19 gaps over 13.5 hours between updates, where every other company shows 4 or
5, which match the days the builds themselves stopped. A gap that long trips the 8-hour rule at any poll pace. So
faster polling would rescue some of Southern's stalls, not most.

**Scottish Water in the denominator.** The readiness count, and so window 2's 80% rule, includes the 127 Scottish
Water overflows, which have `has_live` but never a coverage reading. They cap the known share at about 91.3%. With
Southern also out, the share is 78.5%, under 80%. The rule is the statement's and stays; this is why one company's
stall can hold the window shut.

**Projection (inferred).** If no feed stalls over 8 hours before then, Southern is known from issue day 17 December,
the first whose seven-day window starts after 9 December, and the share is about 86.5%. Window 2 then opens on target
day 17 December, runs 28 target days to 13 January 2027, and is read on or after 15 January 2027.

## 3. A bug between the two switches, found and fixed

**Established, from the log of issue days 8 to 14 December.** Where a status was unknown, the shadow's `p_status` equals
`p_cal` at leads 0 and 1, but at leads 2 to 4 it equals `p_cal_single` (mean difference 0 over 492,519 rows), not the
published `p_cal` (mean differences 0.028, 0.037 and 0.053). The cause: `forecast_point` computed the shadow before
the ensemble headline switch, so its fallback was the single forecast.

**What it would have done.** `live_status.adopted` publishes the shadow's figure wherever it is finite, and a fallback
is finite. With `DIPCAST_LIVE_STATUS` on, every English overflow with an unknown status would have published the single
forecast at leads 2 to 4, undoing the D4 switch there. And window 2's read stops when a fallback row differs from
`p_cal`: on target days 8 to 13 December its check fails (difference 0.011).

**The fix.** The shadow is now computed after the ensemble switch, so its fallback is the forecast as published
(`src/dipcast/model/forecast.py`). `tests/test_ensemble_headline.py` checks that an unknown status falls back to the
members' mean in the log, and that the switch then leaves days 3 to 5 as the mean; it fails on the old code. For rows
logged before the merge, window 2 has a stated amendment (`docs/LIVE-STATUS-SHADOW-WINDOW-2-2026-11.md`, "Amendment
1"), and `published_fallback` in `scripts/live_status_shadow_check.py` applies it. On target days 8 to 13 December it
sets 11,779 rows (all leads 2 to 4, each exactly its `p_cal_single`) and leaves no other mismatch; the sanity check
then passes. Only the sanity flags were looked at.

**What remains a choice.** With both switches on, a known status at leads 2 to 4 publishes the live-status candidate,
which runs on the single forecast's rain, in place of the members' mean. Nothing has compared those two. Window 2 does,
at leads 2 to 4, since its comparator is the published `p_cal`.

## 4. D4 and A8

- **Ensemble rain D4.** Decided on 7 December (#861): every condition passed, the headline switched at leads 2 to 4
  (#863). Its monitoring check (`scripts/ensemble_rain_check.py`, target days 7 Dec to 4 Jan, read on or after
  6 January 2027) can now use every day: all target days from 5 December have been scored. Faster builds are not the
  limit any more.
- **Company calibration A8.** The extended read (target days to 6 December, due on or after 9 December) has not been
  made; no PR exists. Its minimum is 50 Northumbrian spill rows. From `verification_live.csv` (raw rows, so slightly
  more than the read's own selection, which gave 46 where this gives 52 for the first window): Northumbrian has 52
  spill rows to 22 November and 62 to 6 December, on 15 scored days, the new ones on 25 and 29 November and 5 and 6
  December. So the read is probably decidable (inferred: about 55 by its own count). It costs two downloads and no
  Open-Meteo call. It is left for its owner and listed as a follow-up.

## 5. Why `SELF_PACE` was deleted on 29 November

The repository has no record of the reason. A session transcript on this Mac (28 November) has it:

- `SELF_PACE` was set at 21:36 UTC on 28 November. At 21:52 the GitHub account, the repository, its API and the Pages
  site all returned "Not Found", and the Mac's GitHub token stopped working.
- Ethan quoted GitHub's message: "You've run out of your included usage with the free plan. Limit resets on Dec 1."
  His billing page (screenshot, 28 Nov) showed $43.25 of gross metered usage for November, $43.13 of it the swimsignal
  repository, all of it covered by "included usage discounts", and no payment due. The page's breakdown by product
  was not on screen.
- The session advised deleting `SELF_PACE` because 48 builds a day would use up December's allowance, and it was
  deleted on the evening of 29 November.

**What the run records add (established).** Site builds resumed at 00:43 UTC on 29 November, three hours after the
outage began, and `SELF_PACE` then dispatched a build every 30 minutes until 21:49 that evening, with no further stop.
Since 5 December there have been 8 to 40 builds a day. December's first 13 days took 4,881 minutes of run time across
all workflows (948 runs, each from start to finish), more per day than November (5,167 minutes in the 1,000 runs the
API lists, of 1,240), with no stop.

**What GitHub's documentation says** (docs.github.com, "GitHub Actions billing", read 14 Dec 2026): standard
GitHub-hosted runners in public repositories are free and do not reduce the included compute usage; the free plan's
included compute ($12 a month) is for private repositories. The repository is public.

**Inferred, not known.** The $43.13 is probably the gross price of public-repository Actions minutes (about 7,200
minutes at $0.006, the same order as November's run time), shown and then discounted to zero. If so, it was not the cause of
the 28 November outage, and the build count does not draw on any allowance. What caused the 404s for three hours is
not known. Only Ethan can settle it (checklist item 3).

## 6. What 8 to 10 builds a day cost

| What scales with builds | At the current pace (since 5 Dec) | Limit | Holds? |
|---|---|---|---|
| Open-Meteo calls (the build's ledger, last build of each UTC day) | 6,883 to 8,598 a day (5, 6, 8, 9, 10, 12, 13 Dec) | the build's ration 9,000 a day; Open-Meteo's free tier 10,000 a day, 300,000 a month | yes: about 248,000 a month at 8,000 a day; nothing held back on any of those days |
| GitHub Actions minutes | 4,881 minutes of run time in 13 days, about 375 a day; site builds 2,083 of them, Python tests 2,497 | free for a public repository | yes (documentation above) |
| Actions cache | 31 caches, 10.47 GB; each build saves a 340 to 360 MB state cache | 10 GB per repository, older caches evicted; charged only if the limit is raised | yes |
| Cloudflare Worker | 48 cron runs a day for the dispatch, at most 2 requests each | 100,000 requests a day | yes |

Open-Meteo is held by the ledger, not by the build count. Each user of the forecast API asks for a cell only when its
cached copy is older than a floor (2 hours for the spots), and a request that would take the UTC day over 9,000 is not
made. At the 30-minute pace on 29 November the day reached 8,995 and 758 calls were held back. At the current pace the
day ends with 400 to 2,100 to spare. The spots are the largest user (2,900 to 3,800 a day), then click-anywhere (1,700
to 2,100).

## 7. Ethan's checklist for #800

Items 1 and 2 are done, by the run record: the token is set and the Worker deployed.

1. **Done: the token.** Fine-grained, resource owner `ethanbuckley`, only the repository `ethanbuckley/swimsignal`,
   permission **Actions: Read and write** (Metadata: Read comes with it), nothing else. Set with
   `npx wrangler secret put GITHUB_DISPATCH_TOKEN` from `push/` ("Setting it up", `push/README.md`, steps 1 to 6).
2. **Done: the deploy.** `npx wrangler deploy` from `push/` of an up-to-date main, with `DISPATCH_FRESH_MIN = "150"`
   in `wrangler.toml`. You know it works because `workflow_dispatch` runs appear about every 3 hours, started by
   `ethanbuckley`:

   ```bash
   gh run list -R ethanbuckley/swimsignal -w site.yml -e workflow_dispatch -L 5
   ```

3. **To do: the token's expiry.** Open https://github.com/settings/personal-access-tokens, find the token, and put its
   expiry date in your calendar a week early (step 8 of "Setting it up"). Nothing here can read that date. The most
   likely mistake is assuming the 366 days the setup link fills in: the form can be changed before the token is made,
   so read the date GitHub shows. When it expires the dispatch stops without a sign on the site, and builds fall back
   to 1 to 3 a day.
4. **To do, once: what the $43 was.** On github.com, Settings, Billing and licensing, Usage, filter to `swimsignal` and
   look at which product is non-zero and whether its discount equals its gross. If it is Actions on this public
   repository with an equal discount, the build count costs nothing and `SELF_PACE`'s deletion reason no longer holds.
5. **Each week, or when a live figure looks thin:**

   ```bash
   PYTHONPATH=src python scripts/build_cadence.py 2026-12-05
   ```

   Every day should say `passes`, and the last line should say the last dispatched build was under 4 hours ago. Over
   4 hours means the dispatch has stopped: check the token (item 3), then `npx wrangler tail` from `push/` for a
   `dispatch: HTTP 401` or `403`.
6. **Optional: a faster pace.** Setting `DISPATCH_FRESH_MIN = "90"` and running `npx wrangler deploy` gives a build
   about every 2 hours. It would have kept Southern known through 9 December's stall, but not through its longer ones
   (section 2), and Open-Meteo would sit nearer its ration. Not recommended now: the current pace passes every day.
   Note `wrangler` writes `.wrangler/cache` with the account's email: never `git add -A` after it.

No change to `site.yml` is needed.

## 8. The switch: what a swimmer would read, and the decision

**What turning it on does** (unchanged by this PR; `docs/LIVE-STATUS-BACKTEST-2026-11.md`, "The switch"). At leads 0 to
4, for the companies the variable covers, each overflow's chance is the live-status candidate where its polled status
is known, and the published forecast (now including the members' mean at leads 2 to 4) where it is not. The model
stamp gains `;status=live-status-v1`, so the live scores split at that date. Rollback: delete the variable.

```bash
gh variable set DIPCAST_LIVE_STATUS --body "Northumbrian Water,Wessex Water"
gh variable delete DIPCAST_LIVE_STATUS
```

**What a swimmer would read when it is on (new in this PR, shown only while it is on).**

- On a place's page, a later day's "Live readings upstream" row. Off, as now: "These are readings from now. Saturday's
  level comes from the rain forecast and each overflow's past spills." On, where every company upstream is covered:
  "These are readings from now. Saturday's level comes from the rain forecast, each overflow's past spills and, where
  an overflow's readings have been current all week, these readings too. A spill running now can raise Saturday as
  well as today." Where only some are: "…and, for Yorkshire Water's overflows whose readings have been current all
  week, these readings too." Today's view is unchanged: "Right now" already counts running spills.
- On the method page, under the spill model's inputs, a paragraph naming the companies covered, the three readings,
  the 8-hour rule and the fallback, what the 2026 and 2022 backtests showed, that they used the EA's complete records
  and not polls, and, only where United Utilities is covered, that it was no better there after today.
- The data (`spots.json`, `spots-lite.json`) gains `live_status: {"model": "live-status-v1", "companies": [...]}`, read
  by the place page. Off, the key is absent and every page is as before.

**The decision, Ethan's.** The evidence so far:

| Companies | Evidence | What it supports |
|---|---|---|
| Northumbrian, Wessex | Frozen-model backtest on 2022, unseen, leads 1 and 2: better than production, persistence and the rain rule, every interval below zero (#807) | The "Limited forecast" route, leads 1 and 2, on the EA's complete records |
| Seven others but United Utilities | 2026 backtest, all five conditions at every lead (#639); development, since 2026 was seen when choosing what to test | Development evidence only |
| United Utilities | 2026: not better than production beyond lead 0, worse on forecast rain at lead 4 (#639); combined-v1 fails there (#666) | Keep production |

What none of it tests: status read from SwimSignal's own polls, which miss short spills and go stale. That is window 2.
Southern's feed means Southern will often fall back to production whatever is decided.

The options:

1. **Wait for window 2** (read on or after 15 January 2027, if it opens on 17 December), then decide by company. Cost:
   a month of a forecast the backtests say is better. Nothing breaks.
2. **Switch on Northumbrian and Wessex now** (`"Northumbrian Water,Wessex Water"`), where an unseen backtest passed,
   with window 2 as monitoring. Under the workflow's "Backtest instead of waiting", that is enough for a limited
   release. Cost: from that day, at those two companies, `p_cal` is the switched figure, so window 2's comparison there
   is the candidate against itself; window 2 would decide only the other seven companies. Leads 0, 3 and 4 at those
   two have only the 2026 development evidence.
3. **Switch on every company but United Utilities.** Goes beyond the unseen evidence; not recommended before window 2.

**Recommendation:** option 1, because window 2 is the only test of polled status and option 2 would remove two of its
companies. If Ethan prefers getting it to swimmers sooner, option 2 is defensible, and the switch and wording here are
ready for it. United Utilities stays on production in every option.

## What changed in this PR

- `src/dipcast/model/forecast.py`: the live-status shadow is computed after the ensemble headline switch (section 3).
- `scripts/live_status_shadow_check.py`: `published_fallback`, window 2's amendment 1, applied before `check()`.
- `src/dipcast/model/live_status.py`: `switch_doc()`. `scripts/build_site.py`: the data's `live_status` key and the
  method page's paragraph, both only while the switch covers a company. `src/dipcast/pages/methods.html`: the marker.
- `src/dipcast/site/preview/model.js`: a later day's live-readings line, by the switch (section 8).
- `scripts/build_cadence.py`: section 1's table and the dispatch check.
- Tests: `tests/test_build_cadence.py`, `tests/test_live_status_words.py`, one each added to
  `tests/test_ensemble_headline.py`, `tests/test_live_status_shadow.py` and `tests/site_preview.test.cjs`.

## Not done

- The A8 extended read (section 4).
- Window 2's opening date is projected, not observed. Next check: the readiness script on the first `state` release of
  17 December or later.
- The classic page (`/classic/`) is not given the switch's wording. Its later days do not carry the line this changes.
- What caused the 28 November outage (checklist item 4).
