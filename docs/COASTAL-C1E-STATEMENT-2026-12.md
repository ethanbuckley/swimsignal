# C1 for intestinal enterococci: the statement

Written 4 December 2026 and pushed before anything is fitted to an enterococci result.
Nothing above the results line changes after a result is seen. A change is a dated amendment with both versions kept.

**Nothing on the site changes from this test, whatever the result.** No frozen file, issued prediction, active
window or shadow protocol is touched. `data/research/coastal/c1_frozen.v1.json` and
`docs/COASTAL-C1-SHADOW-2027.md` stand as written.

## Why now

C1 (`docs/COASTAL-C1-PROTOCOL-2026-11.md`) predicts E. coli over 500 at English beaches and beat the same model
without rain on ten unseen seasons. A bathing water's rating counts two bacteria, and beaches fall short on intestinal
enterococci more often: in the 2012 to 2026 samples, 3.9% are over 185 enterococci (3,852 of 98,161) and 1.7% over 500 E. coli
(1,702 of 98,218). A beach forecast that speaks only for E. coli would miss most of what fails a beach. The 2012 to 2021
enterococci counts were fetched on 4 December 2026 for the sample page (#823). No model has been fitted to them.

## The question

**At English coastal bathing waters, does rain in the hours before a statutory sample raise the chance that its
intestinal enterococci count is over 185 cfu per 100 ml, once the site, the month and the last sample are known, in
seasons that played no part in building the model?**

185 is the coastal "sufficient" standard's enterococci line (a 90th percentile in the rating; here a line for one
sample, as 500 is for E. coli in C1).

## What kind of evidence this is, and what has been seen

A frozen-model backtest: the model is fitted on 2022 to 2026 and scored on 2012 to 2021. Seen before this was
written, and so not blind:

- The pooled share of samples over 185 after 10 mm of rain in 2 days and after 2 dry days, 2012 to 2026 together
  (10.0% against 2.1%), and each beach's own counts in those two groups (`docs/INLAND-RAIN-HISTORY-2026-11.md`, #824).
  That is a look at rain and enterococci in the scored seasons, pooled with the fit seasons. It suggests the answer.
- Each beach's 2012 to 2021 enterococci samples as dots on its page (#824).

Not done: no model, coefficient or window was fitted to or chosen on any enterococci result in any year. Nothing
below is chosen with the scored seasons: the form and the window are C1's, fixed before C1's own backtest.

Because of the first point this is strong development evidence, not a blind confirmation. A blind one needs samples
nobody has looked at with rain: the 2027 season.

## The candidate, C1e

C1's form with enterococci in place of E. coli. Nothing is chosen here.

- **Target.** Enterococci over 185. A `<` result never exceeds. A `>` result exceeds when its value is 185 or more.
- **Features.** The logit of the site's shrunk exceedance rate (C1's rule, the site table counted on enterococci over
  185), month indicators, the last sample (`x1 = log10(previous enterococci result) − 1`, 0 when none; `x2 = 1` when
  none; previous statutory sample at the site in the same year), and `log1p` of rain over 24 and 72 hours (C1's
  window, W1). No other window is tried.
- **Rain.** ERA5-Land at the beach's cell, C1's files and cell rule. A window under 90% covered leaves the row out.
- **Fit rows.** Statutory samples with an enterococci count, May to September 2022 to 2026, from
  `data/research/coastal/samples.parquet`.
- **Twins.** C0e is C1e without rain. Re is site and month. B0e is the pooled 2022 to 2026 rate.
- **Frozen first.** The fit is written to `data/research/coastal/c1e_frozen.v1.json` and its SHA-256 recorded below
  the line, and pushed, before the 2012 to 2021 rows are joined to rain for scoring.

## The backtest

- **Rows.** The 2012 to 2021 statutory samples C1 was scored on, each with its enterococci count joined by the
  archive's sample id (65,350 joined; `docs/SAMPLE-HISTORY-CONTRACT-v1.md`). A sample with no enterococci count is
  left out and counted.
- **Main metric.** Brier score difference, C1e minus C0e, on rows covered by rain. Below zero favours rain.
- **Interval.** 95% percentile interval from 2,000 resamples drawing whole sites and whole seasons independently,
  seed 20261204, the difference paired inside each resample. C1's code (`scripts/coastal_c1/backtest.py`, `compare`).
- **Scored once.** `scripts/coastal_c1/enterococci.py backtest` refuses a second read; the read is logged in
  `docs/coastal-c1e/reads.jsonl`.

| Verdict | Rule |
|---|---|
| **Supported on unseen seasons** | The two-way interval is wholly below zero, and the difference is below zero in at least 6 of the 10 seasons |
| **Mixed** | Point estimate below zero, but the interval includes zero or fewer than 6 seasons agree |
| **Not supported** | Point estimate at or above zero |
| **Too few** | Fewer than 300 exceedances in the covered backtest rows |

These are C1's rules, unchanged. An interval that includes zero shows neither gain nor harm.

**Also reported, deciding nothing:** each model against B0e and Re; AUC with intervals; calibration in the large and
slope; each season's difference; 2015 to 2021 alone; the over-100 target (the "excellent" standard's line).

## What each verdict leads to

- **Supported.** Rain counts as a supported input for enterococci too. Next: C1e joins the 2027 shadow as its own
  versioned log beside C1's (a separate statement, written before May 2027), so the 2027 season can confirm both.
  The page's enterococci-by-rain line may then say what was tested, in the E. coli note's words.
- **Mixed or not supported.** The enterococci-by-rain line keeps saying it is untested. Next: a diagnosis by season
  and region, and whether the last-sample feature carries more for enterococci than rain does.
- **Too few.** Say so with the count.

Owner: research sessions. Next check: the day this is scored.

## Limits known now

- One cell of reanalysis rain per beach, known days later. A forecast would use forecast rain; the lead-time test
  (`docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md`) asked that for E. coli and was scored on 7 December 2026: not shown at any lead.
- The last sample may not have been published by the next sampling day.
- Before 2015 the rating used other rules; sampling may differ. 2015 to 2021 is reported apart.
- No tide, wind, sunlight or sea state. Enterococci survive longer in sea water than E. coli, so a 72 hour window
  chosen for E. coli may be short. It is kept, because choosing another on these rows would spend them.

---

Results below this line.

## Freeze, 4 December 2026

Fitted by `scripts/coastal_c1/enterococci.py fit` at commit `b31b5a50`, after the statement was pushed.

- File: `data/research/coastal/c1e_frozen.v1.json`
- SHA-256: `2a350fab5c789e0504e21355e47460726f8b4b0567bac184209cd0a2ad7a417c`
- Fit rows: 32,811 samples with an enterococci count at 404 sites, 2022 to 2026, all covered by rain; 1,295 over 185
  (3.9%). 57 samples had no enterococci count and are left out.
- C1e's rain coefficients, over 185: 0.574 on `log1p` of 24 hour rain, 0.099 on 72 hours. C1's for E. coli over 500
  were 0.420 and 0.385.

No 2012 to 2021 row has been joined to rain for scoring at this commit.

## The backtest, 4 December 2026: supported on unseen seasons

Scored once at 20:44 UTC by `scripts/coastal_c1/enterococci.py backtest` at commit `bcad02b9`, the frozen file's hash
checked first. The read is logged in `docs/coastal-c1e/reads.jsonl`; every figure is in `docs/coastal-c1e/result.json`.

**Rows.** 65,350 statutory samples, May to September 2012 to 2021, at 403 sites, every one with an enterococci count
and a covered rain window; 2,557 over 185 (3.9%). 2020 has 1,320 rows.

| Check | Result | Rule | |
|---|---|---|---|
| C1e minus C0e, Brier, two-way interval (sites and seasons) | −0.00093 (−0.00158 to −0.00042) | wholly below 0 | pass |
| Seasons with the difference below zero | 9 of 10 (2016: +0.00009) | 6 or more | pass |
| Exceedances | 2,557 | 300 or more | enough |

**Verdict: supported on unseen seasons.** Rain at the beach's ERA5-Land cell, over 24 and 72 hours, improves the
chance of an enterococci result over 185 on seasons that played no part in fitting the model. Read with the
statement's own caveat: the pooled after-rain shares for these seasons had been seen first, so this is strong
development evidence, not a blind confirmation.

**Reported, deciding nothing.**

| | B0e pooled | Re site and month | C0e + last sample | C1e + rain |
|---|---|---|---|---|
| Brier | 0.03760 | 0.03708 | 0.03710 | 0.03618 |
| AUC (two-way interval) | | 0.670 (0.646 to 0.695) | 0.674 (0.652 to 0.700) | **0.750 (0.726 to 0.770)** |

- Brier skill of C1e against the pooled rate: 3.8%. Small, as C1's was (2.9%). **No probability is shown.**
- Calibration of C1e: mean chance 4.03% against 3.91% observed (in the large +0.0011), slope 0.92. C0e's slope 0.77.
- Site-only interval: −0.00115 to −0.00072.
- 2015 to 2021 alone: −0.00076 (−0.00141 to −0.00027), 6 of 7 seasons below zero, 1,628 exceedances.
- Over 100: −0.00204 (−0.00339 to −0.00098), 9 of 10 seasons, 4,533 exceedances.
- The season that went the other way, 2016, is the one that did for C1 too.
- The last sample adds nothing for enterococci on these rows: C0e's Brier is no better than Re's.

**What follows** (the statement's "Supported" row):

1. C1e joins the 2027 shadow as its own versioned log beside C1's. That needs its own statement before May 2027.
   Owner: research sessions. Check by 1 April 2027.
2. The page's enterococci-by-rain note now says what was tested and how it differs from the E. coli test (this PR).
3. The lead-time test (`docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md`) is for E. coli. If it supports C1 on forecast
   rain, the same read for C1e is the next step, on the same fetched rain: no new request.
   **7 December 2026:** it did not (not shown at any lead, intervals include 0), so the read for C1e is not run.

Nothing on the site's forecasts changes. No beach has a forecast.

## Correction, 26 December 2026: 172 rows carried another beach's count

The join described above used the archive's sample id alone. An id is unique only within its sampling point, so 172 of
the 65,350 rows (at 107 beaches) took the enterococci count of a sample somewhere else. 28 of them read over 185 where
their own count is not; none went the other way. The join now uses the sampling point and the id. The results above are
left as logged on 4 December.

Rerun on the corrected rows with the same frozen file, seeds and code. This is a check on rows already read, not a
second read, and it is not logged in `reads.jsonl`. The old join, rerun the same way, gives the logged difference and
interval again.

| | Logged, 4 December | Corrected |
|---|---|---|
| Over 185 | 2,557 | 2,529 |
| C1e minus C0e, Brier | -0.00093 (-0.00158 to -0.00042) | -0.00093 (-0.00157 to -0.00043) |
| Seasons with the difference below zero | 9 of 10 | 9 of 10 |
| AUC of C1e | 0.750 | 0.752 |
| Over 100, difference | -0.00204 (-0.00339 to -0.00098) | -0.00204 (-0.00338 to -0.00099) |

The verdict does not change. The frozen model was fitted on the 2022 to 2026 rows, which join on site and minute, so
its coefficients are not affected.
