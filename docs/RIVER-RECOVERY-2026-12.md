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
