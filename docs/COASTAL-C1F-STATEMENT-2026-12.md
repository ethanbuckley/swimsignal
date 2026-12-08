# C1 on rain already fallen by the build: the statement

Written 7 December 2026, before any rain window ending at the build's hour is computed for a beach, before any rain
gauge reading is requested, and before anything is fitted. Nothing above the results line changes after a result is
seen. A change is a dated amendment with both versions kept.

**Nothing on the site changes from this test, whatever the result.** No frozen file, issued prediction, active
window or shadow protocol is touched. `docs/COASTAL-C1-SHADOW-2027.md` stands as written and stays the confirming
test.

## Why now

C1 on forecast rain was scored on 7 December and not shown at any lead (`docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md`).
Its own table said what a fail leads to: "rain already fallen only (radar or gauges), under its own statement".

That read left one thing open. Reanalysis rain in the same windows failed too, so the forecast was not the cause. It
could be the window, or it could be the count: three seasons held 288 results over 500, and every interval took in
zero. The ten seasons from 2012 to 2021 hold 1,203. They can tell the two apart.

## What was known when this was written

- C1 (`docs/COASTAL-C1-PROTOCOL-2026-11.md`), fitted on 2022 to 2026 with ERA5-Land rain to the sample's hour, beat
  C0 on 2012 to 2021: Brier −0.00041 (−0.00084 to −0.00012), 9 of 10 seasons, 65,350 rows at 403 sites.
- The leads read on 2024 to 2026, all five leads and its ERA5-Land row.
- The Environment Agency's rainfall station list, read on 7 December 2026 (one request, positions and opening dates
  only): 995 stations. Of the 404 beaches with samples, 361 have a station within 10 km, 122 stations in all; 349
  have one that opened by 1 May 2012 (114 stations). The middle beach's nearest gauge is 4.6 km away. An opening date
  does not show that the archive holds readings from that date. That is not known.
- No rain gauge reading has been requested for this work. No window ending at 06:00 has been computed for any beach.
- The Met Office radar is not used. It is kept from 21 November 2024, so it covers two seasons, fewer than the leads
  read had.

## The questions

**A. For a sample on day D, does C1's form beat C0 when its rain stops at 06:00 Europe/London on D, the hour a
build would run?** Asked with ERA5-Land rain, which is on disk for 2012 to 2026. No request.

**B. Does it still beat C0 when that rain is a rain gauge's, the kind of rain a build could hold at 06:00?**

A is a stand-in. ERA5-Land arrives days late and could never feed a build. A says whether rain before 06:00 holds
the signal at all, on four times the exceedances the leads read had. B is the candidate that could run.

## What kind of evidence this is

A frozen-model backtest on seasons that played no part in choosing C1's form or these windows. It is not a first
look at those seasons: they judged C1 once, and that result is known. So a pass here is development evidence that a
shadow is worth building. The 2027 shadow, on issue-time logs and unseen samples, is still the confirming test.

## The model

C1's form, unchanged: logit of the site rate, month, the last sample (`x1`, `x2`), `log1p` of rain over 24 and 72
hours. Nothing is chosen here. The only change is where the windows end and, in B, where the rain comes from.

- **Windows.** The 24 and 72 hours ending 06:00 Europe/London on the sample's day. Hours are hour-ending, UTC. A
  window with under 90% of its hours present is not covered. No rescaling, no fill from a second source.
- **Comparator.** C0 as frozen in `data/research/coastal/c1_frozen.v1.json`, not refitted.
- **Line.** E. coli over 500. Over 250 is reported and decides nothing.
- **Fit years.** 2022 to 2026, the committed table (`data/research/coastal/samples.parquet`), as C1.
- **Score years.** 2012 to 2021, the C1 backtest's rows, May to September.

### A: ERA5-Land to 06:00

Fitted with ERA5-Land rain at the beach's cell (C1's own cells and files). Frozen to
`data/research/coastal/c1f_frozen.v1.json` with its SHA-256 below the line, and pushed, before any 06:00 window is
computed for a 2012 to 2021 row.

### B: the nearest rain gauge to 06:00

- **Gauge.** For each beach, the nearest station in the list of 7 December 2026, if within 10 km of the position in
  `data/research/coastal/sites.csv`. The table of beach and gauge is committed as
  `data/research/coastal/c1f_gauges.v1.csv` before any reading is requested. One gauge a beach, never swapped.
- **Readings.** The Hydrology API's 15-minute totals (`-rainfall-t-900-mm-qualified`, Open Government Licence).
  Readings flagged Suspect or Missing are dropped. An hour counts only with all four quarter-hours.
- **Order.** Fetch 2022 to 2026, fit, freeze to `data/research/coastal/c1f_gauge_frozen.v1.json`, push. Only then
  fetch 2012 to 2021.
- **Runs only if A is Supported or Mixed.** If A is Not supported, B is not fetched.

B's rules are fixed here, before A is run, so A's result cannot shape them.

## How each is judged

The C1 protocol's rule, on the covered 2012 to 2021 rows:

- **Metric.** Brier score for over 500, the candidate minus C0. Below zero favours rain.
- **Interval.** 95% percentile, 2,000 bootstrap resamples drawing whole sites and whole seasons independently, the
  difference paired inside each. Seed 20261207.

| Verdict | Rule |
|---|---|
| Supported | The interval is wholly below zero, and the difference is below zero in at least 6 of the 10 seasons |
| Mixed | The point estimate is below zero, but the interval includes zero or fewer than 6 seasons agree |
| Not supported | The point estimate is at or above zero |
| Too few | Fewer than 300 results over 500 in the covered rows |

An interval that includes zero shows neither gain nor harm.

**Reported, deciding nothing:** the frozen C1 (rain to the sample's hour) on the same rows, and the candidate minus
C1, to say how much stopping at 06:00 costs; AUC of each; calibration (mean chance against observed, slope); each
season's difference; 2015 to 2021 alone; over 250. For B also: A's model on B's rows, to separate the rain source
from the window; gauge rain against ERA5-Land for the same windows; the count of beaches and rows covered.

Each is scored once. Reads are logged in `docs/coastal-c1f/reads.jsonl` and a second read of either is refused.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| A Supported, B Supported | A shadow protocol for C1 on gauge rain, logging from 1 May 2027 beside the existing C1 shadow, written only after the live feed's delay at 06:00 is measured. A wording record for a today-only order word on English beach pages, for Ethan's decision, switch off until he decides |
| A Supported, B Mixed or Not supported | Rain before 06:00 holds the signal; a gauge up to 10 km away does not carry it. Next: radar at the beach cells as the fallen-rain source, logged in a 2027 shadow, since its history is too short to backtest |
| A Supported, B Too few | The archive could not judge gauges. The record gives the counts. Next as the row above |
| A Mixed | B is fetched and judged by its own rule. The record says which seasons carry A |
| A Not supported | Rain to 06:00 does not help in this form. The signal sits in the hours between the build and the sample, which only a forecast can supply, and the forecast read did not show it. B is not fetched. The 2027 shadow stays the only open route for C1; no further rain window is tried without a new mechanism |

A pass does not support a chance or a level. C1's skill over the base rate was 2.9% on unseen seasons, so any word
is an order word ("more likely than usual here"), as at rivers and lakes, and "No probability is shown" stands.

## The fetch, for B only

From this Mac, never from CI. No account, no key.

- 122 gauges, 15 seasons, one request a gauge-season: 28 April to 30 September, at most 15,000 readings each.
- 1,830 requests at most, 2 seconds apart: about 61 minutes of waiting, plus transfer. 2022 to 2026 first (610).
- The radar check fetched the same API in 907 requests with none failed (`docs/RADAR-RAIN-CHECK-2026-10.md`). The
  API's limits are not published as far as I have found. Three refusals or server errors in a row stop the run.
- Every request and its result goes in a ledger. A gauge-season with no readings is recorded, not retried elsewhere.

## Limits known now

- The archive's readings are the qualified series. A build at 06:00 would hold telemetry before it is checked, and
  the delay of that feed is not measured. This flatters B. A shadow would log the real values.
- A gauge is a point. Rain 10 km away can miss the catchment that drains to the beach.
- No sample in the committed 2022 to 2026 table was taken before 06:00 (0 of 32,868; the middle one at 11:55). Whether
  that holds for 2012 to 2021 is not checked. A sample taken earlier would see rain after its own hour in the
  window. Rows are not dropped for this.
- So the window stops about six hours short of the middle sample. That gap is what A measures.
- Gauges catch less than falls in wind (stated in the radar check, not tested).
- 2012 to 2021 judged C1 once already. See "What kind of evidence this is".

## Order of work, owner, check dates

Owner: research sessions.

1. A: the window code, the freeze, the push, one read. Check by 14 December 2026.
2. B, if A allows it: the gauge table, the 2022 to 2026 fetch, the freeze, the push, the 2012 to 2021 fetch, one
   read. Check by 11 January 2027.
3. The register row after each read.

## Fixed now and not changed later

The form; the 06:00 hour; the two windows; the coverage rule; the fit and score years; C0 as frozen; the gauge rule
and the 10 km limit; the readings rule; the metric, interval, seed and verdicts; that B waits for A; one read each.

---

*Results go below this line.*

**7 December 2026: stage A frozen.** `data/research/coastal/c1f_frozen.v1.json`, SHA-256
`5efa86b447f416151a708b8fd91559ac8457fab84a5c2f22aa2e9ebca1f18067`. Fitted by `scripts/coastal_c1/fallen.py fit` on
the committed 2022 to 2026 table: 32,868 rows at 404 sites, every 06:00 window covered, 499 results over 500. The
comparator file is `c1_frozen.v1.json`, hash `90b390ba…`, unchanged. No 2012 to 2021 row had been read by this work
and no 06:00 window computed for one when the file was written and pushed.

**7 December 2026: stage A scored once. Verdict: supported.** `fallen.py score` at 23:33 UTC on the frozen file
(hash above), commit `4e7234b3`. The read is in `docs/coastal-c1f/reads.jsonl`; every figure is in
`docs/coastal-c1f/result_a.json`. A second stage A read is refused.

**Rows.** 65,350 statutory samples, May to September 2012 to 2021, at 403 sites; 1,203 over 500. Every 06:00
window was covered. No sample was taken before 06:00; the middle sample came 6.1 hours after it.

| Check | Result | Rule | |
|---|---|---|---|
| C1F minus C0, Brier, two-way interval (sites and seasons) | −0.00033 (−0.00074 to −0.00007) | wholly below 0 | pass |
| Seasons with the difference below zero | 7 of 10 (2016 +0.00006, 2017 +0.00001, 2021 +0.00005) | 6 or more | pass |
| Exceedances | 1,203 | 300 or more | enough |

- **Established.** Rain that had fallen by 06:00 on the sample's day, at the beach's ERA5-Land cell, improves on
  the model without rain on ten seasons that played no part in fitting it.
- **Established: stopping at 06:00 costs a little.** The frozen C1, with rain to the sample's hour, scores −0.00041
  against C0 on the same rows (its November figure, reproduced). C1F minus C1 is +0.00008 (+0.00001 to +0.00015).
  C1F keeps about four fifths of C1's gain (0.00033 of 0.00041).
- **So the leads read's fail was the count, not the window (inferred).** Reanalysis rain in a window that ended
  at midday failed on 288 exceedances; rain ending six hours earlier passes on 1,203. The two reads differ in
  seasons as well as count, so this is a reading of the pair, not a test of it.

**Reported, deciding nothing.**

| | C0 | C1F, rain to 06:00 | C1, rain to the sample |
|---|---|---|---|
| Brier | 0.01796 | 0.01762 | 0.01755 |
| AUC (two-way interval) | 0.665 (0.626 to 0.701) | 0.770 (0.727 to 0.804) | 0.786 (0.743 to 0.819) |

- The gain is uneven. 2012 (−0.00144) and 2020 (−0.00162, a year of 1,320 rows) carry much of it.
- 2015 to 2021 alone: −0.00019 (−0.00047 to +0.00002), 4 of 7 seasons below zero. On those seven seasons the
  interval takes in zero.
- Site-only interval: −0.00043 to −0.00024.
- Calibration of C1F: mean chance 1.58% against 1.84% observed, slope 0.90.
- Over 250 (2,599 results): −0.00086 (−0.00163 to −0.00029), 10 of 10 seasons, AUC 0.749 against C0's 0.679.
- Rain to 06:00 against rain to the sample's hour, `log1p`: r 0.87 over 24 hours, 0.97 over 72.
- Inputs: no file in the rain or sample folders has changed since 25 November 2026 (checked by change time after
  the read). A size-and-time fingerprint taken before the fit did not match one taken after the read, and three
  takes gave three values before two matched; I could not explain that, so the change times are what I rely on.

**What follows, as the table above stated.** A is Supported, so B is next: the gauge table, the 2022 to 2026 gauge
fetch, the freeze, then the 2012 to 2021 fetch and one read. A is a stand-in and changes nothing on the site:
ERA5-Land could not feed a build. Check for B: 11 January 2027. Owner: research sessions.


**8 December 2026: stage B's gauge table committed, before any reading is requested.**
`data/research/coastal/c1f_gauges.v1.csv`, SHA-256
`15fc50ec2d44fc320c3cd8521c6975a14c9dc0340bfb95810d864e38c139ab2c`, made by `fallen.py table` from the station
list saved on 7 December. 363 of the 407 mapped beaches have a gauge within 10 km, 123 gauges. The statement's 361
and 122 counted only the 404 beaches with samples; the table also holds the mapped beaches without any. So the fetch
is at most 1,845 requests (123 gauges, 15 seasons), 615 of them for 2022 to 2026, not 1,830 and 610.

**8 December 2026: the fetch's end date corrected, before any reading was used.** The first requests asked for
`max-date` 30 September. The API leaves that day out: each file ended at 23:45 on 29 September. The statement's
season runs to 30 September, so the fetch now asks for `max-date` 1 October. The short files were set aside unread
(only their first and last times and their count were looked at) and fetched again. Nothing else changed.

**8 December 2026: stage B frozen.** `data/research/coastal/c1f_gauge_frozen.v1.json`, SHA-256
`644f4b0205cd72092b9b567d560849487fc4630d4249e92e2dab51a85dac2a68`. Fitted by `fallen.py fit-b` on the committed
2022 to 2026 table with gauge rain to 06:00. The 2022 to 2026 fetch made 615 requests, all answered, 13
gauge-seasons with no readings. 29,652 of 32,868 rows sit at a beach with a gauge; 26,742 have both windows covered
(360 beaches, 458 results over 500). No 2012 to 2021 gauge reading had been requested when the file was written and
pushed.

**8 December 2026: stage B scored once. Verdict: supported.** `fallen.py score-b` at 01:02 UTC on the frozen file
(hash above), commit `9f05ecef`. The read is in `docs/coastal-c1f/reads.jsonl`; every figure is in
`docs/coastal-c1f/result_b.json`. A second stage B read is refused.

**The fetch.** 1,230 requests for 2012 to 2021, all answered, 89 gauge-seasons with no readings. With the first
fetch: 1,845 requests (and 7 set aside, see above), none refused.

**Rows.** 58,871 of the 65,350 samples sit at a beach with a gauge. 45,636 have both windows covered, at 337
beaches; 880 are over 500. 2020 has 973 rows.

| Check | Result | Rule | |
|---|---|---|---|
| C1G minus C0, Brier, two-way interval (sites and seasons) | −0.00043 (−0.00091 to −0.00012) | wholly below 0 | pass |
| Seasons with the difference below zero | 9 of 10 (2016 +0.00001) | 6 or more | pass |
| Exceedances | 880 | 300 or more | enough |

- **Established.** Rain measured by the nearest gauge within 10 km, up to 06:00 on the sample's day, improves on
  the model without rain on ten seasons that played no part in fitting it.
- **Not shown: that the gauge beats reanalysis rain.** On the same rows, C1G minus A's model is −0.00009
  (−0.00024 to +0.00002). The interval takes in zero.
- **Not shown: any loss against rain to the sample's hour.** C1G minus the frozen C1 is −0.00002 (−0.00016 to
  +0.00010). That interval does not show the two are equal either.

**Reported, deciding nothing.**

| | C0 | C1G, gauge to 06:00 | C1F, ERA5-Land to 06:00 | C1, ERA5-Land to the sample |
|---|---|---|---|---|
| Brier | 0.01879 | 0.01836 | 0.01846 | 0.01838 |
| AUC (two-way interval) | 0.671 (0.628 to 0.710) | 0.782 (0.742 to 0.817) | 0.771 (0.725 to 0.809) | 0.786 (0.742 to 0.820) |

- Still uneven: 2012 (−0.00178) and 2020 (−0.00219, 973 rows) carry much of it.
- 2015 to 2021 alone: −0.00027 (−0.00062 to −0.00001), 6 of 7 seasons below zero.
- Site-only interval: −0.00061 to −0.00026.
- Calibration of C1G: mean chance 1.78% against 1.93% observed, slope 0.94.
- Over 250 (1,883 results): −0.00095 (−0.00186 to −0.00028), 9 of 10 seasons, AUC 0.758 against C0's 0.688.
- Gauge rain against ERA5-Land in the same windows, `log1p`: r 0.79 over 24 hours, 0.84 over 72. Gauge totals are
  89% and 88% of ERA5-Land's.
- A's model on these rows: −0.00034 (−0.00071 to −0.00008), as on all rows.

**Limits that still stand.** The readings are the qualified archive, not what a build would hold at 06:00, and the
live feed's delay is not measured. 30% of rows had no covered gauge window (no gauge within 10 km, or gaps), so a
live version would need a fallback for those beaches and days. 2012 to 2021 judged C1 before. Skill over the base
rate is still small: no chance and no level is supported.

**What follows, as the table above stated for "A Supported, B Supported".** Nothing on the site changes.

1. Measure the live gauge feed's delay at 06:00 for the 123 gauges (the flood-monitoring API's rainfall readings),
   over at least 14 days. Owner: research sessions. Check by 11 January 2027.
2. Then a shadow protocol for C1 on gauge rain, logging from 1 May 2027 beside the existing C1 shadow, with C0 as
   comparator and fallback. Check by 1 March 2027.
3. A wording record for a today-only order word on English beach pages, for Ethan's decision, with the switch off
   until he decides. Written with the shadow protocol, not before the delay is known.

**8 December 2026: the live feed's delay is being logged (step 1 above).** `src/dipcast/gauge_feed_delay.py`, called by
the site's builds. Once a local day, the first build at or after 06:00 Europe/London makes one request to the
flood-monitoring API (every rainfall measure's latest reading) and writes one row for each of the 123 gauges to
`log_gauge_feed_delay_v1` in the state database: the build's time, the gauge's latest reading time, the minutes
between, or why there is none. It stops by itself after 30 September 2027. Nothing reaches the site.

- The builds already ask this API for river levels from the runners, so no new access is needed.
- One probe from the Mac at 01:29 UTC on 8 December, not a measurement of 06:00: 108 gauges in the feed, median
  29 minutes behind, nine in ten within 44 minutes, one 7.7 days stale. 8 of the 123 have no telemetry reference in
  the Hydrology API's list and 7 more were not in the feed. So about 15 of 123 gauges may have no live reading at
  all. That is one probe; the log will say.
- Not logged yet: whether the live feed keeps every quarter-hour of the last 72 hours. The latest reading says how
  late the feed is, not how complete. That needs one request a gauge and belongs in the shadow protocol.

The read: after 14 logged days, the share of gauges whose latest reading is at or after 05:00 local at the build,
and the spread of the build's own time. Check by 11 January 2027. Owner: research sessions.

