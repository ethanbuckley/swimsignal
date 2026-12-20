# River recovery clock: when is a high river back inside its usual range? (RECOVERY-1)

Project ID **RECOVERY-1**. Owner: this session (20 December 2026), for Ethan's brief of 20 December 2026. Stage:
**bounded exploration with a frozen-model backtest**. This file is committed **before** any gauge data is fetched or
any outcome is scored. The sections "Result" and "What happened" are added afterwards and say so.

## The question and why it matters

After rain or a high-flow event, a swimmer wants to know when the river will be back to its usual height. The site
now shows what a gauge has measured since its highest reading (docs/DESIGN.md, "Since the peak"). This asks whether a
simple model can say, at the first falling day after a high spell, how many days until the river is back inside its
usual range, better than simple references, with honest intervals.

A river back inside its usual range says nothing about bacteria. Whatever this finds, no page will say or imply that
water is cleaner or safer because a level fell.

## Definitions (fixed before any data is read)

- **Gauges.** The 44 gauges of RIVER-LEVEL-AHEAD (`data/research/river_level_ahead.v1.json`, `gauges`), each with
  the usual range used there (`low`, `high`, metres) and its river system (`system`, 18 systems: the clusters). A
  gauge whose EA Hydrology daily-maximum level series (`<station>-level-max-86400-m-qualified`, OGL v3) cannot be
  found or read is out of scope; the count is reported.
- **Series.** Daily maximum level per UTC day, as the Hydrology API gives it. A day with no value, or a value whose
  quality is Rejected, is missing. Nothing is filled in.
- **Top.** `high` for the gauge: the same usual range the river level work uses (5% exceedance-based typical high).
  The current value is applied to every past year (known difference: the EA may have revised it).
- **A high spell** is a run of days with daily max above the top. A **falling day** is a day D with daily max above
  the top and below the day before's daily max, where D-1 was also above the top; the **issue** is the first falling
  day of each spell (one issue per spell), at the end of day D (inputs: daily max up to and including D).
- **Target K.** The number of days after D until the first day whose daily max is at or below the top (K = 1 means
  the next day). Searched up to 14 days; a spell not back within 14 days gets K = 15 ("more than 14 days"). An issue
  with any missing day between D+1 and the outcome day (or in D+1..D+14 when censored) is left out for every model.
- **Horizon.** 1 to 14 days.

## Models (fixed now; parameters fitted on training years only)

- **R1, "tomorrow":** K = 1.
- **B0, climatology (the baseline):** the gauge's median K over its training issues (rounded half up); with fewer
  than 5 training issues, the median over all gauges' training issues.
- **C1, recession (the candidate):** base level B = the gauge's median daily max over its training days. Recession
  factor r = the median, over training pairs of consecutive days (d, d+1) with both daily maxima above the top and
  falling (x(d+1) < x(d)), of (x(d+1) - B) / (x(d) - B); fewer than 10 such pairs: the median over all gauges' pairs.
  Prediction: the smallest n in 1..14 with B + (x(D) - B) r^n <= top, else 15.
- **C1 interval (80%):** K_pred + the 10th and 90th percentiles of (K_obs - K_pred) over the gauge's training issues
  (pooled over all gauges with fewer than 10), floored at 1 and capped at 15.

## Data split

- **Training:** every day before **1 October 2021**.
- **Held out (test):** **1 October 2021 to 30 September 2025**, four water years. No figure from these years is looked
  at before the models' parameters are written to `data/research/river_recovery_frozen.v1.json` and that file's
  SHA-256 is committed. These years were the test of no model of this question. RIVER-LEVEL-AHEAD's test (Feb 2025 to
  Nov 2026, daily means, a different target) overlaps the last months; nothing here was chosen from it.

## Metric, comparisons and thresholds (fixed now)

- **Primary:** mean absolute error of K in days (K capped at 15) on the held-out issues, C1 against B0.
- **Uncertainty:** 95% interval of MAE(B0) - MAE(C1) by bootstrap over the 18 river systems (resampling systems with
  their issues), 2,000 resamples, seed 20261220.
- **C1 passes** only if all hold:
  1. MAE(C1) <= 0.90 x MAE(B0) and the interval's lower end is above 0;
  2. MAE(C1) < MAE(R1);
  3. the 80% interval holds K_obs on 70% to 90% of held-out issues;
  4. at least 100 held-out issues from at least 8 river systems (else **inconclusive**, not a fail).
- Reported besides, not deciding: MAE by system and gauge, the share of exact days, bias, coverage by gauge, how often
  a spell rose again before returning (a rise after D), and every gauge left out with its reason.

## What each outcome leads to (fixed now)

- **Pass:** a labelled research prototype in the Research Lab: "Back inside the usual range in about N days (80%: A to
  B)", at the 44 gauges only, never on a place page, plus a prospective log from the live build if Ethan wants one. A
  place-page line needs Ethan's wording decision and still says the level is not water quality.
- **Fail on accuracy (condition 1 or 2):** a diagnosis by system and by whether rain came after the issue (re-rises),
  and the next candidate it points to (for example adding the rain forecast); the observed "since the highest
  reading" stays as the product.
- **Fail on intervals only (3):** report; a recalibrated interval is a new candidate on new years, not a retune here.
- **Inconclusive (4):** extend the training years or move to 15-minute data, as a new statement.

## Known differences from live

Hydrology daily maxima are quality-checked; the live feed is raw 15-minute readings. Daily resolution: a return late
on a day counts as that day. The model knows no rain after the issue, so a new storm makes a late return; that is part
of the target, not removed. The top is today's typical high.

## Budget

One Hydrology request per gauge for the station lookup and one for its whole daily-max series: under 100 requests,
a few MB, sequential with a pause. No other source.

## Result (added after the held-out read, 20 December 2026)

Run order, each step pushed before the next: statement `af2e8fb`; script, tests and frozen file `7cacbce`
(`data/research/river_recovery_frozen.v1.json`, SHA-256 `273e8a7b…`, fitted on days before 1 October 2021); held-out
read once, `docs/RIVER-RECOVERY-2026-12-heldout.json`. Inputs hashed in the frozen file and checked before the read.

**Coverage.** 31 of 44 gauges have an EA Hydrology daily-maximum series; 13 do not (listed in the frozen file's
`fetch_log`) and are out of scope, as stated. Of the 31, 22 gauges on 10 river systems had a scorable held-out issue.

**Held-out, 1 October 2021 to 30 September 2025: fails on accuracy, as stated.**

| | R1 "tomorrow" | B0 climatology (baseline) | C1 recession (candidate) |
|---|---|---|---|
| Mean absolute error, days | 0.90 | **0.87** | 1.39 |
| Exact day | 60% | 57% | 36% |
| Mean error (late +) | −0.90 | −0.51 | +1.07 |

- MAE(B0) − MAE(C1) = −0.51 days, 95% interval −0.90 to −0.05 (river systems resampled): C1 is worse.
- Conditions: 1 (C1 at least 10% better than B0) no; 2 (C1 better than R1) no; 3 (80% interval holds 70% to 90%)
  yes, 82%; 4 (at least 100 issues on 8 systems) yes, 134 on 10.
- 134 issues: 81 were back inside the usual range the next day, 40 in 2 or 3 days, 13 in 4 to 7 days; none took
  more than 7. Half the issues are at four gauges (Hug Bridge, Izaak Walton, Buildwas, Hannington Bridge).

**Diagnosis (exploratory, on the read's rows).** C1 is late by about a day on average. Its recession factor is the
median over all falling days above the top in training, which long, slow spells dominate, so a large event at a fast
gauge is given a slow fall. It is better than B0 at two gauges with the most varied spells (Izaak Walton 0.83 against
1.11; Hannington Bridge 1.23 against 1.46) and much worse on the Severn and at Farmoor (Buildwas 2.43 against 1.14;
Farmoor 4.00 against 1.14). Climatology itself is mostly "1 day": at daily resolution most high spells at these gauges
are short.

## What happened next (20 December 2026)

As stated for a fail on accuracy: the observed "Since the highest reading" stays the product (place pages and river
pages, PR #1067), and no return time is forecast anywhere. No model here is retuned on these years.

**Next deliverable: candidate B1, conditional climatology.** Each gauge's past K split by how far above the top the
issue day was (training terciles), with the 80% range from the same past spells. It answers the diagnosis directly
(how high decides how long) and stays simple. Its statement, fitted on every year to 30 September 2025, is frozen
before any day from 1 October 2025 is joined; it is read once on the water from 1 October 2025 when that holds at
least 100 issues on 8 systems (count checked on or after **1 April 2027**; if short, the read moves to 1 October
2027). The years read here are now development data for B1 and are labelled so.
