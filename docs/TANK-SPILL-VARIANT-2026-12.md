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

## Results (run 11 December 2026)

Order of work, each step pushed before the next: statement `d67f8cc2`; script, tests and frozen file `f4bd9a52`
(before the alert stream's labels were opened); then the read. Offline, nothing fetched. Every shared input (the nine
EA event files, the annual returns, the model and calibration, 1,212 rain files, the alert stream and its offline
alerts) was hashed before and after each stage: unchanged. Scratch `DIPCAST_ROOT` and `DIPCAST_STATE` outside both checkouts. Outputs: `docs/TANK-SPILL-VARIANT-2026-12-{prepare,develop,read}.json`.

**Verdict: fails as stated.** tank-v1 is better at Thames's tanks in 2026 by the overflow-resampled interval, but the
week-resampled interval reaches above zero (condition 2), and in 2023 it is worse with an interval wholly above zero.
Archived as stated. Nothing live changes.

### Rows

| Season | Overflows (tanks) | Rows | Notes |
|---|---|---|---|
| 2024, training | 1,414 (344 tanks by the 2023 return) | 196,546 | EA labels; non-UU usable rows used |
| 2025, training | 1,414 (344 by the 2024 return) | 196,546 | the same |
| 2026, held out | 198 Thames (123) | 27,522 | scored: 180 overflows, 117 tanks, 19,389 rows, 231 offline rows dropped |
| 2023, held out | 196 Thames (127; 2 overflows in cells with no 2023 rain) | 27,244 | scored: 141 overflows, 113 tanks, 19,220 rows, 379 offline rows dropped |

Frozen on 312,194 training rows, of which 84,234 tank rows at 312 tanks with 3,707 spill days: a = −0.611,
b = +0.693, m = 3.967, s = 0.529 (`data/research/tank_spill_frozen.v1.json`). tank-v0's flat shift: −0.156.

### Development read (seen, reported, decides nothing)

Leave one company out, pooled over the nine non-UU companies, tank overflow-days:

| Fit on, scored on | Tanks | Spill days | Production | tank-v1 | tank-v0 | Recorded ÷ expected (production → tank-v1) | tank-v1 − production (overflow interval) |
|---|---|---|---|---|---|---|---|
| 2024 → 2025 | 306 | 634 | 0.01497 | 0.01593 | 0.01747 | 0.40 → 0.39 | +0.00097 (+0.00060 to +0.00147) |
| 2025 → 2024 | 300 | 3,073 | 0.04806 | 0.05212 | 0.05373 | 1.20 → 2.07 | +0.00406 (+0.00292 to +0.00496) |

Worse in both directions. Fitted on 2024 alone, b is positive (about +0.57): within a wet season, tanks respond to the
last 30 days' rain more steeply than production assumes. That does not carry across years. In dry 2025 the tanks spilled
less than production expected even on its wet days, which carry most of the expected total, so the term raised those
chances and the dry-year shortfall stayed (0.40 → 0.39). The year-to-year difference is not a 30-day rain effect.

### Held-out read: Thames Water's alert stream

| Figure | 2026 (15 May to 31 Aug), primary | 2023 (15 May to 30 Sep), secondary |
|---|---|---|
| Tanks scored, recorded tank spill days | 117, 85 | 113, 511 |
| Brier at tanks: production, tank-v1, tank-v0 | 0.00932, 0.00819, 0.00860 | 0.02810, 0.02930, 0.02782 |
| tank-v1 − production, overflows resampled | −0.00113 (−0.00149 to −0.00077), gain 12.1% | +0.00120 (+0.00067 to +0.00173), gain −4.3% |
| tank-v1 − production, weeks resampled | −0.00113 (−0.00300 to +0.00010), 17 weeks | +0.00120 (−0.00079 to +0.00374), 20 weeks |
| Placebo at non-tanks, gain | −2.9% (63 overflows) | −1.4% (28 overflows) |
| Recorded ÷ expected at tanks: production → tank-v1 | 0.26 → 0.39 | 0.86 → 1.05 |
| Log score at tanks: production, tank-v1 | 0.0470, 0.0428 | 0.1143, 0.1227 |

Conditions on 2026: 1 holds, **2 fails** (the week interval's upper end is +0.00010), 3 holds, 4 holds. Minimum data
met (117 tanks, 85 tank spill days). 2023's overflow interval lies wholly above zero, which would have downgraded a pass
anyway. The miss on condition 2 is narrow, but 2023 shows the same model worse in a wet summer, so the verdict does not
rest on a decimal.

Reported beside, deciding nothing: **tank-v0, the flat tank shift, was better than production at Thames's tanks in
both held-out seasons** by the overflow-resampled interval: 2026 −0.00072 (−0.00088 to −0.00056), 7.7%; 2023 −0.00029
(−0.00051 to −0.00006), 1.0%. It was frozen in the same file before the read, but it was a reference, not the
candidate, and no condition was stated for it. Picking it now would be a choice made after seeing Thames 2023 and 2026,
so those seasons are seen for it.

### What this means

- **Established:** a storm-tank term scaled by 30-day rain, fitted on the EA's 2024-25 records, does not give better
  daily spill chances at tanks across seasons. Its within-season slope is real in 2024 but is not what made 2025's
  tanks quiet.
- **Established:** in 2026 production expected about four times the tank spill days Thames's own stream recorded
  (0.26), against 0.71 at Thames's other overflows. The 2025 tank shortfall recurred in 2026.
- **Inferred, not checked:** what separates tank years is slower than 30 days (a dry spring, groundwater, the works'
  spare capacity) or a change at the works (the enlargement alternative in the gap record).
- For swimmers: nothing changes. The spill chance at tanks upstream of Thames spots stays too high in dry summers;
  this record does not fix it.

### Next deliverable

Stated in "What follows" for a fail on condition 2: archive tank-v1 and diagnose the tanks. Two concrete steps, both
on data on disk:

1. **tank-v0 on seasons it has not seen (stated below, before its labels are opened):** the frozen flat shift on
   Wessex Water's 2022 and 2023 seasons (company stream, `stream_events_wessex_water.parquet`, rain on disk for all 36
   Wessex ledger cells) and Northumbrian's where rain allows. No tank figure exists for either.
2. **Diagnosis:** whether a slower dryness measure (60 or 90-day rain, or rain since 1 March) separates the 2024 and
   2025 tank years on the training rows, where 30-day rain does not. Seen data, development only; it would shape a
   tank-v2 statement.

## Stage 2 statement: tank-v0 on Wessex and Northumbrian 2022-23

Written 11 December 2026 after the Thames read above and **before any Wessex or Northumbrian label for 2022 or 2023 is
joined to a chance from either tank model**. The model is the flat shift already frozen in
`data/research/tank_spill_frozen.v1.json` at `f4bd9a52`: logit(q) = logit(p) − 0.156 at storm tanks at works, nothing
else. It is not refitted.

**Why this and why these seasons.** tank-v0 beat production at Thames's tanks in both held-out seasons, but it was a
reference there, so Thames 2023 and 2026 are now seen for it. Wessex Water's and Northumbrian Water's own event streams
(`stream_events_wessex_water.parquet` 2020-23, `stream_events_northumbrian_water.parquet` 2020-24, imported by #258) give
seasons tank-v0 has never been scored on. Both were scored before for other models (#259, #807); no record splits them
by asset type. Summer 2022 was a drought summer in southern England, the kind of season where production over-expected
tank spills in 2025.

**Rows.** Ledger overflows of the two companies whose id appears in the company's stream file, in cells with that
year's archive rain on disk, with EDM operational 90% or more in the return of the year before and in that year's
return; seasons 15 May to 30 September 2022 and 2023; days with a finite production chance. Tank flag and covariates
from the return of the year before. Label: a spill day from the stream's events (`features.spill_days`), local day of
the same date. Counted before any label was read: Wessex 285 ledger overflows, 216 in its stream, 31 tanks by the 2021
return and 39 by the 2022 return; Northumbrian 26, 23 in its stream, 2 tanks.

**Conditions (pooled over both companies and both seasons, tank overflow-days):**

1. Brier(tank-v0) − Brier(production) below zero, with its 95% interval (overflows resampled, 2,000 draws, seed
   20261211) wholly below zero, and a gain of at least 1% of production's Brier at the tanks. The margin is lower than
   tank-v1's 5% because tank-v0 is one small shift (odds × 0.86), a calibration nudge rather than a new response.
2. The interval with season-weeks resampled wholly below zero.
3. No company-season with at least 10 tanks has its own overflow-resampled interval wholly above zero.
4. |log(recorded ÷ expected)| at the tanks smaller for tank-v0 than for production, pooled.

Minimum data: at least 30 tanks and 50 recorded tank spill days pooled, else **inconclusive**. tank-v1's figures on
the same rows are reported beside and decide nothing (it is archived).

**What follows.** Pass: tank-v0 is supported at tanks on two seasons and one company it never saw, plus Thames (seen
for it). Next: its effect at the swimmer's level, Thames and Wessex river spots' exposure on the backtest bench's frozen
rows under their own statement, then a switch PR, off by default, for Ethan. Fail on 1 or 2: archive tank-v0; the tank
work goes to the slower-dryness diagnosis and a tank-v2 statement. Inconclusive: the EA's 2026 files for all nine
companies (spring 2027), under a statement pushed before that import.

## Stage 2 result (run 11 December 2026)

Run after the stage 2 statement was pushed (`b36cd0ff`), from the same frozen file, unchanged. Inputs (the two
streams, the annual returns, the frozen file, 129 rain files) hashed before and after: unchanged. Outputs:
`docs/TANK-SPILL-VARIANT-2026-12-{prepare2,read2}.json`.

**Verdict: fails as stated** (conditions 1, 2 and 4 fail; minimum data met). Archived as stated. Nothing live changes.

| Figure | Pooled, Wessex and Northumbrian 2022-23 |
|---|---|
| Tanks scored, recorded tank spill days | 34, 263 (7,367 tank overflow-days) |
| Brier at tanks: production, tank-v0, tank-v1 | 0.03100, 0.03087, 0.03176 |
| tank-v0 − production, overflows resampled | −0.00012 (−0.00044 to +0.00022), gain 0.4% against a 1% margin |
| tank-v0 − production, season-weeks resampled | −0.00012 (−0.00046 to +0.00029), 41 weeks |
| Recorded ÷ expected at tanks: production, tank-v0, tank-v1 | 1.06, 1.20, 1.14 |
| tank-v1 − production (reported beside) | +0.00076 (−0.00013 to +0.00205) |

| Company and season | Tanks, tank spill days | Brier at tanks: production, tank-v0, tank-v1 | Recorded ÷ expected at tanks, production | At the other overflows |
|---|---|---|---|---|
| Wessex 2022 | 21, 30 | 0.01201, 0.01160, 0.01136 | 0.58 | 1.79 (106 overflows) |
| Wessex 2023 | 30, 214 | 0.04217, 0.04222, 0.04406 | 1.12 | 1.24 (131) |
| Northumbrian 2022 | 1, 14 | 0.0964, 0.0969, 0.0960 | (one tank) | 2.79 (7) |
| Northumbrian 2023 | 1, 5 | 0.0292, 0.0294, 0.0269 | (one tank) | 1.68 (6) |

Wessex 2022's own interval for tank-v0 lies below zero (−0.00041, −0.00057 to −0.00025); Wessex 2023's spans zero. No
company-season is against (condition 3 holds). A small fixed shift helps in a dry summer and not in a wet one, and it
makes the tanks' level worse overall because Wessex's tanks were not over-expected in 2023.

## Diagnosis across every season read (development: all of these are now seen)

The two reads, the development rows and the gap record show the same pattern six times. Production's recorded ÷
expected at tanks, divided by the same at the other overflows of the same company and season, against the median
30-day rain on the season's days (15 May to 31 August, the model's own feature):

| Season and set | Median 30-day rain (mm) | Tanks | Other overflows | Tanks ÷ others |
|---|---|---|---|---|
| Thames 2026 (alert stream) | 31 | 0.26 | 0.71 | 0.37 |
| Nine non-UU 2025 (EA) | 44 | 0.40 | 1.21 | 0.33 |
| Wessex 2022 (stream) | 47 | 0.58 | 1.79 | 0.32 |
| Nine non-UU 2024 (EA) | 68 | 1.20 | 1.41 | 0.85 |
| Thames 2023 (alert stream) | 70 | 0.86 | 1.41 | 0.61 |
| Wessex 2023 (stream) | 80 | 1.12 | 1.24 | 0.90 |

- **Established on these rows:** in the three driest seasons the tanks spilled on about a third as many days, relative
  to production's expectation, as the other overflows did. In the three wetter seasons the share was 0.61 to 0.90.
  The split by season wetness is clean, but it is six points, picked after seeing them, and two sets overlap (Thames
  sits in the nine-company rows).
- **Why tank-v1 did not use it:** tank-v1 put the term on each day's 30-day rain, so it also reshuffled days within a
  season. On the training rows the within-season slope (b ≈ +0.57 in 2024) and the year-to-year level point the same
  way but by different amounts, and one parameter could not fit both. In Thames 2023 it got the level right (0.86 →
  1.05) and the order worse.
- **Inferred, not checked:** a season-scale dryness term (for example rain since 1 March, or the 90-day mean), on the
  tank's level only, would separate these seasons without disturbing the order within one.

## Next deliverable and what it waits on

**tank-v2, built and frozen now, read when unseen data exists.** The tank shift on a season-scale dryness measure, on
the tank's level only, fitted on the 2024-25 EA rows with Thames 2023 and 2026 and Wessex 2022-23 as development
checks (all seen). Statement first, then the frozen file, by **31 January 2027**. Owner: research sessions.

Why the read waits: every tank season on disk is now seen for this question. Checked: Thames 2022 is not usable,
because the alert stream keeps only a snapshot before its go-live on 30 December 2022 (#258, as recorded in
`docs/UNSEEN-2020-22-BACKTEST-PROTOCOL.md`); Wessex 2020-21 has no annual return for 2020 to give covariates;
Northumbrian has two tanks. The data that can answer it are **the EA's 2026 EDM files for the nine companies**
(published about March 2027): tank-v2 is read on them under a statement pushed before that import. Southern 2020-23
and Yorkshire 2021-23 would also serve if the SPILL-UNSEEN permissions come (Ethan's drafts, 31 January 2027).

Until then nothing on the site changes: the spill chance at tanks upstream of Thames and Wessex spots stays too high
in dry summers.
