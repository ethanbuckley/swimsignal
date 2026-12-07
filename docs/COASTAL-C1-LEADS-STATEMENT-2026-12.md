# C1 on forecast rain, by lead time: the statement

Written 4 December 2026 and pushed before any forecast rain for a beach is fetched or joined to a sample.
Nothing above the results line changes after a result is seen. A change is a dated amendment with both versions kept.

**Nothing on the site changes from this test, whatever the result.** No frozen file, issued prediction, active
window or shadow protocol is touched. `docs/COASTAL-C1-SHADOW-2027.md` stands as written and stays the confirming
test.

## Why now

C1 (`docs/COASTAL-C1-PROTOCOL-2026-11.md`) beat the same model without rain on ten unseen seasons, with reanalysis
rain known only days later. The 906 bathing waters now have pages (#811), search (#812) and a place on the map, and
none has anything forward-looking. The open question is the one the 2027 shadow asks: does C1 keep its gain when its
rain is a forecast? The shadow answers in October 2027. History can answer part of it now: Open-Meteo's previous-runs
archive holds what the forecast said one to five days ahead, back to 2024 (`rainfall_leads.py`).

## The question

**For a sample taken on day D at an English coastal bathing water, does C1 beat C0 when its rain is what a build at
06:00 Europe/London on day D − k would have held, for k = 0, 1, 2, 3 and 4?**

## What kind of evidence this is

Development evidence, not confirmation. The scored seasons (2024 to 2026) were three of the five years on which C1's
rain window was chosen. Its coefficients here are refitted without them, and the window was since supported on
2012-21, but those seasons are seen. The 2027 shadow, on issue-time logs and unseen samples, is the confirming test.

## The model

C1's form, unchanged: logit of the site rate, month, the last sample (`x1`, `x2`), `log1p` of rain over 24 and 72
hours. Nothing is chosen here.

- **Refit.** C0, C1 and R are fitted on 2012 to 2023 only (the 2012-21 backtest rows plus 2022-23 of the committed
  table), with ERA5-Land rain to the sample's hour, exactly as C1 was fitted. The site table counts those years.
- **Frozen first.** The refit is written to `data/research/coastal/c1_leads_refit.v1.json` and its SHA-256 recorded
  below the line before any previous-runs request is sent. Its inputs are files already on disk.
- **Line.** E. coli over 500, as C1. Over 250 is reported and decides nothing.

## The rain at issue time

For target day D and lead k: the issue time T is 06:00 Europe/London on D − k. The windows are the 24 and 72 hours
ending 12:00 Europe/London on D, as the shadow has them. Each hour in a window takes:

- **an hour ending at or before T:** the archive's latest value for that hour (`precipitation`). A build holds a
  recent run's value for past hours; the archive's latest run is the nearest thing kept. This flatters the past hours
  slightly, and the shadow will log the real ones.
- **an hour ending after T:** `precipitation_previous_dayN`, the forecast issued N days before that hour, with
  N = the hours from T to that hour, divided by 24 and rounded up (1 to 5).

A window with under 90% of its hours present is not covered, and its row is not scored at that lead. No rescaling.
Rain is not recalibrated to ERA5-Land: the scale difference between the two sources (ERA5-Land totals were 86% of
the forecast service's in the C1 record) is part of what is tested.

## Rows

EA statutory E. coli samples at mapped English coastal bathing waters, May to September 2024, 2025 and 2026, from
`data/research/coastal/samples.parquet`. The last-sample feature is the previous sample at the site in the same
year, as C1, with the same caveat: its result may not have been published by the next sampling day.

## How it is judged

For each lead k separately, on the rows covered at that lead:

- **Primary.** Brier score for over 500, C1 minus C0. Interval: 95% percentile, 2,000 bootstrap resamples of whole
  ISO weeks (year and week together), seed 20261204. The shadow's method.
- **Pass at lead k:** the interval lies wholly below 0, at least 2 of the 3 seasons have a difference below 0, and
  the covered rows hold at least 150 results over 500.
- **Reported, deciding nothing:** AUC of each; the within-beach rank correlation of C1 with the count; calibration
  (mean chance against observed, slope); coverage by lead; the same refit scored with ERA5-Land rain in the same
  issue-time windows (to separate the rain source from the model); forecast rain against ERA5-Land for the same
  windows; over 250.

Scored once. The read is logged in `docs/coastal-c1/leads_reads.jsonl` and a second read is refused.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| Pass at lead 0 only | A wording record for a today-only order word on English beach pages, for Ethan's decision, with the switch off until he decides. The 2027 shadow unchanged |
| Pass at leads 0 to k | The same, for the days that passed |
| Fail at lead 0 | Beach pages keep past samples by rain and today's rain. The record says whether the loss is the rain source (the ERA5-Land row passes) or the windows. Next candidate: rain already fallen only (radar or gauges), under its own statement |
| Under 150 exceedances covered | The archive could not judge it. The record says so; the shadow stays the only route |

A pass does not support a chance or a level. C1's skill over the base rate was 2.9% on unseen seasons, so any word
is an order word ("more likely than usual here"), as at rivers and lakes, and "No probability is shown" stands.

## The fetch

`scripts/coastal_c1/fetch_leads.py`, from this Mac, never from CI. It is `fetch_rain.py`'s run with another address
and other variables: the same ledger, cap, refusal rule, pacing and resume.

- 185 cells, seasons 2026, 2025, 2024, 24 April to 30 September (160 days), six variables.
- Weight by Open-Meteo's rule: 0.6 × 160 / 14 = 6.86 a cell-season, 3,806 weighted calls in all.
- Cap 1,000 a UTC day, as C1's fetch: four days. 5 cells a request (34.3 calls), 5 s apart.
- The build's own ration is counted on the runners' addresses, not this Mac's.

## Fixed now and not changed later

The refit years and form; the issue hour and the window end; the lead rule for each hour; the coverage rule; the
rows; the metric, interval, seed and pass rule; the single read.

---

*Results go below this line.*

**4 December 2026: refit frozen.** `data/research/coastal/c1_leads_refit.v1.json`, SHA-256
`5a43f78a83e36f02d906b91ef910dc1460bdd383d7b1f3521ccc0d2b41b6ed91`. 78,837 rows from 2012 to 2023 at 404 sites,
every rain window covered, 1,414 results over 500. Made by `scripts/coastal_c1/leads.py refit` from files already
on disk. No previous-runs request had been sent and no 2024-26 row read when it was written. The file's
`code_commit` is the commit the working tree sat on; the script itself is in this PR.

**7 December 2026: scored once. Verdict: not shown.** The fetch finished at 00:07 UTC (555 of 555 cell-seasons) and
`leads.py score` ran once on the frozen refit (hash above), commit `9933a1ed`. The read is in
`docs/coastal-c1/leads_reads.jsonl`; the numbers are `docs/coastal-c1/leads_result.json`. Every row was covered at
every lead: 19,381 samples from 2024 to 2026, 288 over 500.

| Lead (days) | Brier, C1 minus C0 | 95% interval | Seasons below 0 | AUC C1 (C0 0.729) | Pass |
|---|---|---|---|---|---|
| 0 | −0.000105 | −0.000284 to +0.000078 | 3 of 3 | 0.775 | no |
| 1 | −0.000140 | −0.000339 to +0.000038 | 3 of 3 | 0.778 | no |
| 2 | −0.000068 | −0.000282 to +0.000118 | 2 of 3 | 0.778 | no |
| 3 | −0.000127 | −0.000327 to +0.000055 | 2 of 3 | 0.763 | no |
| 4 | −0.000055 | −0.000259 to +0.000131 | 1 of 3 | 0.762 | no |

- **Established.** C1's Brier score is lower than C0's at every lead, and no interval lies wholly below 0. The pass
  rule fails at every lead on the interval alone; the season rule also fails at lead 4. An interval that includes 0
  does not show that C1 is no better, and it does not show that it is no worse.
- **Established: the rain source is not the cause.** The same refit with ERA5-Land rain in the same issue-time
  windows fails too: −0.000117, interval −0.000349 to +0.000093, 2 of 3 seasons. Forecast rain at leads 0 and 1
  scored as well as reanalysis rain in those windows.
- **Inferred, not tested here.** What is left is the window (rain to midday, not to the sample's hour) or the size
  of the effect against 288 exceedances. This read cannot tell the two apart.
- **Reported, deciding nothing.** Forecast rain against ERA5-Land for the 72 h window: r 0.80 at lead 0, 0.78 at
  lead 1, 0.75 at lead 2, 0.71 at lead 3, 0.63 at lead 4; totals within 8%. C1's mean chance against the observed
  rate at lead 0: 1.47% against 1.49%, slope 0.82. Within-beach rank correlation 0.17 at lead 0. Over 250 (639
  results): the difference is above 0 at leads 0, 1, 3 and 4, every interval includes 0.

**What follows, as the table above stated for "Fail at lead 0".** Beach pages keep past samples by rain and today's
rain; nothing on the site changes. No order word is drafted. The same read for C1e is not run: it was conditional
on this one supporting C1. `docs/COASTAL-C1-SHADOW-2027.md` stands unchanged and is still the confirming test. Next
candidate: rain that has already fallen by the build (radar or gauges), to the nearest hour before the sample's
day, under its own statement written before any fit. Owner: research sessions. Check by 21 December 2026: the
statement exists, or the reason it cannot be written.

