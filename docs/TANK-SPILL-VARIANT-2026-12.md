# TANK: a spill model that knows a storm tank at a works fills before it spills

Statement written 11 December 2026 against main `a1df29be`, **before any chance from the candidate was computed and
before any held-out label was joined**. Register row **LEDGER** (`docs/RESEARCH-RECOVERY-2026-10.md`), the next
deliverable the gap diagnosis named ([OVERFLOW-LEDGER-GAP-2026-11.md](OVERFLOW-LEDGER-GAP-2026-11.md), "Next useful
step": a statement for a tank-aware spill model variant by 15 December 2026). Route: a tested candidate, with a
frozen-model backtest on held-out seasons. Nothing here changes a forecast, an issued prediction, a frozen window, a
page or what a swimmer is told.

## Question

The production spill model gives a storm tank at a treatment works the same rain response as any other overflow with
the same history. In the dry 2025 season the EA's records showed 335 such tanks spilling on 0.55 of the days the model
expected, against 1.14 at the other 942 overflows; Thames Water's 122 tanks were at 0.10. In wet 2024 the tanks were at
1.13. The diagnosis inferred, without checking, that tanks absorb summer storms when the weeks before have been dry.

Does one extra term, "this overflow is a storm tank at a works", scaled by how wet the last 30 days were, give better
daily spill chances at tanks than production on seasons that played no part in choosing or fitting it?

## Candidate and references

All chances are lead 0 on ERA5-Land archive rain, as the season run and CATCH-SIM compute them: production's committed
`spill_model.pkl` (md5 `808da63d`) and `lead_calibration.json` (md5 `9b3cc24c`), covariates from the annual return of
the year before (`scripts/export_overflow_ledger_season.py`, class `Season`, called and not copied).

- **Production** (comparator): p, the calibrated chance.
- **tank-v1** (the candidate): logit(q) = logit(p) + T × (a + b × z). T is 1 when the return of the year before gives
  the overflow's `asset_type` as a storm tank at a treatment works (starts "storm tank at wwtw", any case, with or
  without treatment), else 0. z = (log(1 + rain_30d) − m) / s, clipped to ±3, where rain_30d is the model's own 30-day
  rain feature on that day and m, s are its mean and standard deviation over the training tank rows. p is clipped to
  [0.0001, 0.9999] before the logit. Non-tank overflows keep production's chance exactly. Two parameters, a and b,
  fitted by maximum likelihood (logistic regression with logit(p) as offset, ridge 0.001 on a and b).
- **tank-v0** (a reference, to show what the rain term adds): the same with b = 0.
- **Placebo** (a control, below): tank-v1's frozen adjustment applied to the non-tank overflows instead.

Every input exists at issue time: the asset type is in the return of the year before, and rain_30d is already a model
feature. No new call or source is needed to run it live.

## Data

- **Training rows (seen):** the ledger's 1,414 overflows (`data/research/overflow_ledger.v1.json`) at the nine
  companies other than United Utilities (production was fitted on United Utilities), seasons 15 May to 30 September
  2024 and 2025, overflows with a usable EA record by the season statement's rule, days with known rain. Labels: the
  EA start/stop files (`features.spill_days`, the model's training label), as in the season run.
- **Held-out seasons, Thames Water only:** Thames Water's own alert stream (`api_events_thames_water.parquet`,
  imported by #258, to 19 October 2026) at the ledger's Thames overflows.
  - **2026, the primary read:** 15 May to 31 August 2026 (the cached 2026 archive rain ends on 31 August at some
    cells). Covariates and the tank flag from the 2025 return.
  - **2023, the secondary read:** 15 May to 30 September 2023. Covariates and tank flag from the 2022 return. Rain
    from `rain`, `rain_nine` or `rain_multi` (the same Open-Meteo ERA5-Land archive); overflows in a cell with no 2023
    file are left out.
  - **Rows scored:** Thames ledger overflows whose id appears in the alert stream, with EDM operational 90% or more in
    the return of the year before (and, for 2023, in the 2023 return too), on days with known rain and a finite
    production chance, leaving out any overflow-day whose UTC date overlaps an "Offline start" to "Offline stop"
    interval in `thames_alerts.parquet` at that overflow. Label: a spill day from the alert stream's events
    (`features.spill_days`), placed on the local day of the same date as in the season run.

**Is the held-out data unseen for this model?** Neither Thames season was used to choose the form, to fit a or b, or
to set any number here. Both have been scored before for other models: Thames 2023 and January to August 2026 in
`docs/UNSEEN-2020-22-BACKTEST-PROTOCOL.md` (#807) and January to August 2026 in the regional and live-status records.
From those I know production over-warned at Thames in 2026 as a whole (Brier 0.0489 against regional-v1's 0.0375). No
record I can find splits either season by asset type. Because a general downward shift at Thames could look like a
tank effect, the read includes the placebo control (condition 3).

## Development read (seen data, reported, decides nothing)

1. Leave one company out, 2024 to 2025: for each of the nine non-UU companies, fit a and b on the other eight
   companies' 2024 rows and score that company's 2025 rows. Pooled over companies: Brier at tank overflow-days for
   production, tank-v0 and tank-v1, and recorded ÷ expected spill days at tanks.
2. The reverse, 2025 to 2024, the same way.

The candidate's form is fixed here and is not changed by the development read. Freezing and the held-out read go ahead
whatever it shows.

## Freeze

a, b, m and s refitted on all training rows (2024 and 2025, nine non-UU companies), written with the code hash, input
hashes and row counts to `data/research/tank_spill_frozen.v1.json`, committed and pushed **before** the alert stream's
labels are joined to any chance.

## Held-out read and conditions (fixed now)

Primary: **Thames 2026**, tank overflow-days. Brier difference = Brier(tank-v1) − Brier(production). Intervals: 95%
percentile bootstrap, 2,000 draws, seed 20261211, resampling overflows (the main interval) and, as a check, ISO weeks.

1. **Better at tanks:** the difference is below zero with its overflow-resampled interval wholly below zero, and the
   gain is at least 5% of production's Brier at the tanks.
2. **Not one storm week:** the week-resampled interval is wholly below zero too.
3. **Tank-specific (placebo control):** the same frozen adjustment applied to Thames's non-tank overflows gains less,
   as a share of production's Brier there, than it gains at the tanks. If production over-warned at all Thames
   overflows alike, the placebo gains as much and this fails.
4. **Calibration:** at the tanks, |log(recorded ÷ expected)| is smaller for tank-v1 than for production.

Minimum data: at least 50 tanks scored and at least 30 recorded tank spill days in the 2026 window. Below either, the
read is **inconclusive**.

Secondary: **Thames 2023**, the same figures, reported. If 2023's overflow-resampled interval lies wholly above zero
(tank-v1 worse), a 2026 pass is downgraded to inconclusive.

Reported beside, deciding nothing: tank-v0's figures; all Thames overflow-days together (tank-v1 changes only the
tanks); the log score.

## What follows each outcome

- **Pass (1 to 4, minimum data met, 2023 not against):** tank-v1 is supported as a better spill chance at storm tanks
  on a season it never saw. Next deliverable: the effect at the swimmer's level. Rebuild Thames river spots' exposure
  with tank-v1 on the backtest bench's frozen rows and check, under its own statement, whether the levels order the EA
  samples at least as well; then a switch PR, off by default, for Ethan. The EA's full 2026 file (expected spring
  2027) gives all nine companies' 2026 as a further unseen check.
- **Fail on 1 or 2:** the tank term with 30-day rain does not help on unseen seasons. Archive tank-v1. Next
  deliverable: a diagnosis of the 2026 tanks (do they track a longer dry spell, 60 or 90 days, or the works' own
  record earlier in the year), and the enlargement alternative (inferred in the gap record) once completion dates
  exist.
- **Pass on 1 and 2, fail on 3:** the gain is a Thames-wide or dry-year shift, not a tank effect. Next deliverable: a
  company-and-dryness recalibration candidate under its own statement, compared with regional-v1, which already
  offsets Thames.
- **Fail on 4 only:** order improves but the level does not. Report it; the next candidate refits the level.
- **Inconclusive:** read the same frozen file on the EA's 2026 records for all nine companies when they are
  published (spring 2027), under a statement pushed before that import.

Nothing in any outcome changes a forecast before a separate PR and Ethan's decision.

## Code and run

`scripts/tank_spill_variant.py` (tests: `tests/test_tank_spill_variant.py`). Stages: `prepare` (chances and features,
EA labels for 2024-25 only), `develop`, `freeze`, `read` (the only stage that opens the alert stream's events).
Offline, nothing fetched, scratch `DIPCAST_ROOT` and `DIPCAST_STATE`; every shared input hashed before and after each
stage.

## Results

Not yet run.
