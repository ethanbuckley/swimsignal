# NOAA GFS rain in a frozen-model backtest on 2025: the test, stated before any score

Written 16 December 2026, before any GFS-based 2025 forecast was scored. Ethan approved it on 16 Dec 2026 (the
review's section 6: "Complete the frozen 2025 backtest and investigate refitting the production models without
commercially restricted inputs"). Production is not changed by this work.

**Label: development.** The model scored here was not fitted on 2025, but 2025's outcomes were examined before
(`scripts/verify_leads.py`, the lead calibration, the nine-company test). This is a frozen-model backtest on a
year the model did not see, not a confirmatory test.

## Why

The live-period benchmark ([GFS-RAIN-BENCHMARK-2026-12](GFS-RAIN-BENCHMARK-2026-12.md)) found the frozen spill
model no worse on GFS rain than production over one autumn (48 scored days). One autumn could flatter GFS by
chance. 2025 gives a whole year with every season, the archived Open-Meteo forecasts by lead that production
uses, and the EA start/stop records as outcomes.

## Seen before writing

- The files copied read-only from Ethan's Mac: the nine companies' EA start/stop files, `edm_events.parquet`,
  `overflows.parquet`, and the rain cache for the 677 cells with archived Open-Meteo forecasts by lead in 2025
  (`leads_*_2025.parquet`) with their archive files. Listed and copied only; not read for outcomes.
- `data/processed/verification_leads_2025.csv` (committed): the production model's 2025 Brier by lead on
  828,550 rows, from an earlier run. That model was trained on United Utilities' 2025, so it is not the model
  used here.
- GFS fetch format, from the live-period benchmark.

## The model and the rows (fixed now)

- **Model:** `spill_model_holdout_2025.pkl`, trained on United Utilities 2023 to 2024, frozen. Nothing is refitted.
- **Rows:** exactly `scripts/verify_leads.py`'s for 2025: the nine companies' overflows from
  `training.site_years(…, 2025)` in a cell with archived lead forecasts, every UTC day of 2025 with reanalysis
  rain, labels from `features.spill_days` on the EA files. A row enters only if every arm has its rain for it.

## The arms (fixed now)

Each arm builds features as `verify_leads.with_lead(k)` does: the target day's rain and hourly peaks from the
lead-k forecast, the day before from lead k−1 and two days before from lead k−2 (floored at 0), the 3-day sum
from those, and the 7-day, 30-day and antecedent index from reanalysis.

| Arm | Rain for the target day and the two before |
|---|---|
| O | Open-Meteo's archived forecasts by lead (previous-runs API): the production weather feed |
| G | NOAA GFS 0.25, the 00z run of the day k days before the target day (complete about 04:00 UTC that day), hours 24k+1 to 24k+24, bilinear to the 0.1° cell centre; lead 0 is the 00z run of the target day |
| E | Reanalysis for every day (Open-Meteo archive `best_match`): the weather as it was, a reference only |

GFS lead 0 is a genuine forecast made at 00z; Open-Meteo's lead 0 is the latest run for each hour, close to an
analysis. Lead 0 is therefore not a fair comparison and is reported only.

## The comparisons

- **Primary:** Brier score of the raw model chance, leads 1 to 4 together, G against O on identical rows. Raw,
  because production's lead calibration was fitted on 2025 for this very model and would be in-sample for O.
- **Interval:** 2,000 bootstrap draws of target days (all rows of a day together), seed 20261216, on the paired
  difference.
- **Margin:** "no worse" needs the upper end of the 95% interval of Brier(G) − Brier(O) at or below 5% of
  Brier(O). An interval that includes zero does not show "no worse".
- **Secondary, reported only:** each lead; both arms recalibrated per lead by isotonic regression cross-fitted on
  odd and even months (as `verify_leads` does); AUC; skill over the overflow climatology (each overflow's 2024
  spill-day share, as `verify_leads`); United Utilities (the training company) against the other eight; by season
  (December to February, March to May, June to August, September to November); daily rain of G and O against
  reanalysis (mean absolute error, bias, correlation) by lead.

## Amendment 1, 16 Dec 2026: the licence-clean refit (added before any score of this file was computed)

Ethan's review also asked to "investigate refitting the production models without commercially restricted
inputs". The arms above still use a model trained on rain fetched through Open-Meteo's free API. One more arm
tests a model whose every rain input is GFS from NOAA's open bucket:

- **Training rain:** the GFS short-range chain (hours f001 to f006 of each 00z, 06z, 12z and 18z run), the same
  construction as the live-period benchmark's past rain, December 2022 to December 2024, bilinear to each 0.1°
  cell centre.
- **Refit:** `scripts/train.py`'s held-out recipe unchanged except for the rain: United Utilities, labels from
  `edm_events.parquet`, train 2023 and 2024, covariates from the previous year's return, `NEG_FRAC` 0.25,
  `RECENCY` 0.25, the same pooled model and site offsets. No tuning; one fit.
- **Arm GR:** that model, with the target day and the two before from GFS at lead k (as arm G) and the 7-day,
  30-day and antecedent index from the GFS chain, so no input passed through Open-Meteo.
- **Comparison:** GR against O on the plan's rows, leads 1 to 4, raw chance, the same interval and 5% margin.
  Reported beside the primary, not replacing it. Also GR against G (what the refit adds on GFS inputs).
- **If GR is no worse than O,** the whole pipeline (training and live) can run on open NOAA data at £0 with no
  loss on 2025; a shadow log and the 2027 prospective comparison come next, and production stays as it is until
  Ethan decides. If not, the gap is reported and ERA5 from Copernicus (the public ARCO copy, or the CDS key on the
  Mac) is the next training-rain candidate.

## What follows

- **G no worse than O:** with the live-period result, GFS is a usable £0 live input for the current model. Next:
  the licence-clean refit (training rain not fetched through Open-Meteo's free API), backtested the same way, then
  a separate shadow log. Switching production stays Ethan's decision.
- **G worse:** report the gap by lead and season; the live-period gain was then the autumn's. Next: check whether
  the cross-fitted recalibration closes it, then ECMWF open data or AIFS as the open input (the multi-model work).

One run. No rerun with other margins, cycles or rows after seeing a score.
