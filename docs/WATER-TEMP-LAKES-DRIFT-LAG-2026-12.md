# Lake water temperature: a drift term (L2) and a per-lake lag model (L3)

Written 14 December 2026 against main `ebec7c42`. Register row: 5 / LAKE-TEMP, and #936's LAKE-TEMP-OFFSET row (open
PR), whose "Next" is L2. **This is development evidence on seen data.** Every May-September lake year from 2000 to 2026
has already been scored for some lake model (#414, #419, #698, #902, #936), so nothing here is a held-out confirmation.
The first clean summer for lakes is May-September 2027.

**This statement is committed and pushed before the script exists and before any score is computed.** Results go below
the line at the end. Nothing above the line changes after a result is seen; any change is a dated amendment, with both
results kept. Nothing here changes a page, an issued estimate, a frozen window or the 2027 primary evaluation.
Offline: no network request of any kind.

Script: `scripts/water_temp_lake_drift_lag.py`. Tests: `tests/test_water_temp_lake_drift_lag.py`.

## Why this, now

Ethan asked whether the lake temperature test can be made to work, and what would fix it.

- **#931** (merged, `docs/WATER-TEMP-LAKES-DAYS-2026-12.md`): lake places cannot show water temperature days ahead
  in winter, because the lake estimate already misses at lead 0 and lead 1 (9 in 10 within 2.9 °C, upper end 3.3,
  against a 3.0 bar). Perfect air misses too, so the miss is the estimate's own error.
- **#902** (merged): summer lakes miss the same bar at every lead, upper end 3.4 to 3.5 (development).
- **#936** (open, `docs/WATER-TEMP-LAKES-OFFSET-2026-12.md` on its branch): each lake's own 2000-22 offset (L1) fails:
  −0.01 °C of RMSE [−0.06, +0.03] on 2023-26, 9 in 10 within 2.7 °C, upper end 3.1. Its diagnosis, exploratory and
  chosen after looking: the live estimate drifts from +0.28 °C (2000-05) to −0.27 (2026) at all lakes and from +0.77
  to −0.88 at the linked lakes, so an offset learned on 2000-22 carries old warm years forward. A lasting lake offset
  is 22% of lake error, against 63% at river points.

Two candidates follow from that. L2 tests the diagnosis directly: is the drift a usable correction? L3 tests a
different structure: does a lake's own thermal inertia, fitted on its own earlier seasons, explain more of the error
than a fixed offset can?

## Does the live estimate already have a lag term? No

Checked in `src/dipcast/model/water_temp.py` (`29306b88…`), `estimate_any`, May to September:

- lakes under 1 km² or of unknown size: the river-and-lake boosted model on the bridged air means of today (`a1`), the
  last 7 days (`a7`) and the last 30 days (`a30`), the day of the year, lake area and cell elevation;
- lakes of 1 km² and over: the lake Mohseni curve in `a7` alone.

No water temperature is carried from one day to the next, and nothing about the lag differs between lakes. The longest
air memory is a 30-day mean at small lakes and 7 days at large ones. Every lake responds to air the same way.

**What has been tried on memory before.** #419 (`docs/LAKE-TEMPERATURE-TEST-2026-10.md`) tested exponentially weighted
air means with time constants of 5 to 90 days (`e5` to `e90`, from 1 April), the season mean, and HydroLAKES depth,
**pooled across lakes and scored on lakes it never saw**. Inside training, the 5-day memory fitted best every fold, the
long ones worse, and depth did not fix the large lakes. That answers "one lag for every lake". It does not answer
"each lake's own lag, learned from that lake's past", which is what a lake with an EA record could use. L3 asks that.

## The rows (as #936)

#419's lake features file, `swimsignal-private/water-temperature/lake-test/work/features.parquet`, SHA-256
`fe42bd203ed50251909bab23220547843224177eccd6f03171cfd1befb436dc3`: EA determinand 0076 at lake points, May-September,
one row per point and local day. Kept as #698 and #936 kept them: HadUK air (`hk_ok`) for 2000-25, #419's bridged
Open-Meteo ERA5-Land air (`om_ok`, the `_om` columns) for 2026.

**A lake** is #419's water group (`group`). **The linked lakes** are the 15 lakes with a listed spot in
`data/research/lake_temperature_obs.v1.json`.

Counted before writing this (row counts only, no temperature read):
- **Scored rows, May-September 2013-26: 8,167 rows at 548 lakes.** By year: 2013 576, 2014 322, 2015 269, 2016 265,
  2017 288, 2018 317, 2019 871, 2020 8, 2021 583, 2022 359, 2023 525, 2024 1,121, 2025 1,327, 2026 1,336.
- At the linked lakes: 1,475 rows at all 15 (Crummock Water and Wast Water one row each).
- At lakes of 1 km² and over: 1,568 rows at 30 lakes.
- The share of each season's rows at a lake with 10 or more rows in earlier seasons: 0.85 to 0.94 in 2013-18 and
  2021-23, 0.63 in 2019, 0.45 to 0.51 in 2024-26 (2020: 8 rows).

**Daily air for L3**, cached and read only:
- 2000-25: the HadUK-Grid 5 km daily means for 1 April to 30 September each year at the row's HadUK cell,
  `swimsignal-private/water-temperature/work/haduk_series.npz` (the series #419's windows were built from; the row's
  `hk_cell` indexes it);
- 2026: Open-Meteo ERA5-Land daily means for 1 April to 30 September 2026 at the row's 0.1° cell,
  `swimsignal-private/water-temperature/open-meteo-2026/2026_*.json`, through the live bridge (HadUK = 0.5013 +
  0.9792 × Open-Meteo). These are the answers #419's 2026 `_om` columns were built from.

A row whose cell lacks a complete series from 1 April to its date keeps the live estimate in every arm (counted).

## The live estimate (frozen, not refitted)

`estimate_any`'s summer lake route as above, files at `water_temp.py` `29306b88…` and `water_temp_model.json`
`637674ae…` (checked by `water_temp_days.check_frozen`), fed the row's air as #698 and #936 did
(`llm_run.live_deployed`). Unrounded inside the fits; **scored as shown on a page: rounded to a whole degree, not below
0**. Residual = live estimate minus reading.

## Forward chaining

Season Y, for each Y from 2013 to 2026, is scored by arms fitted only on rows from seasons 2000 to Y − 1. No row of
season Y or later enters any fit for Y. The live estimate is the same in every season.

**The live model was fitted on 2000-22 rows**, so in 2013-22 the live estimate is in-sample and looks better than it
is, while every candidate is out of sample. That tilts 2013-22 against the candidates. 2023-26 is the fairer
comparison and carries its own guard below.

## The candidates

### L2, a pooled drift term (two arms)

- **L2a (drift only).** For season Y: an ordinary least squares line `residual = α + β × (year − Y)` over every lake
  row of seasons 2000 to Y − 1 (each row weight 1). The arm is `live − α`, the line carried to season Y, at every
  lake.
- **L2b (drift and a recent lake offset).** L2a, then each lake's offset from its rows in the last 10 calendar
  seasons (Y − 10 to Y − 1), on the residuals after the drift line is taken off (`residual − α − β × (year − Y)`):
  `offset = Σ / (n + k)`, with k by #916's C1 rule on those detrended residuals (within-lake variance over
  between-lake variance, lakes with 10 or more rows in the window). If fewer than 10 lakes have 10 rows in the
  window, k comes from all earlier seasons instead (said so). The arm is `live − α − offset`; a lake with no row in
  the window gets L2a.

### L3, a per-lake lag model (an air2water form)

A lake's surface temperature relaxes towards a target set by the air and the sun, at a rate set by the lake:

    W(d) = (1 − κ) × W(d − 1) + κ × E(d),     E(d) = c + b × A(d) + s × S(d)

- `A(d)` is day d's mean air (HadUK, or bridged Open-Meteo in 2026); `S(d) = cos(2π (day of year − 172) / 365.25)`,
  a sun term peaking at the June solstice;
- `κ = 1 − exp(−1/τ)`, τ the lake's lag in days, from the grid **1, 2, 3, 5, 7, 10, 14, 20, 30, 45, 60, 90**;
- the state starts on 31 March at `W0` and is updated each day from 1 April, so the estimate for day d uses the air of
  day d and before. The previous day's water is carried forward; no reading is ever fed in.

This is air2water's linear form (Piccolroaz et al., 2013) without its stratification term. For a fixed τ it is linear
in its four coefficients: `W(d) = W0 × D + c × (1 − D) + b × F_A + s × F_S`, with `D = (1 − κ)^n` (n days since 31
March) and `F_A`, `F_S` the same recursion run on A and S from zero. So each fit is least squares on four columns.

**Depth class.** HydroLAKES mean depth from the features file (`depth_m`): 10 m and over (18 lakes), 3 to 10 m (69),
under 3 m (46), no depth (561 lakes, none of them 1 km² or over). Volume is not used: area and depth together give
it, and depth is what sets how much heat a square metre of lake holds.

**Fit for season Y, on rows from seasons before Y:**
1. **Class model.** For each depth class and each τ: least squares of the reading on the four columns over the class's
   rows. The class τ is the one with the lowest training RMSE (a tie goes to the shorter τ).
2. **Lake model.** For each lake with **10 or more rows** before Y: the four coefficients shrunk towards its class
   model at the same τ, as if the class model were worth **m = 10 rows** of the lake's own:
   `β = (XᵀX + m M)⁻¹ (Xᵀy + m M β_class)`, with `M` the class rows' `XᵀX / N`.
   - A lake with **30 or more rows in 3 or more seasons** chooses its own τ: the one with the lowest training RMSE of
     its shrunk fit (a tie goes to the shorter τ).
   - Any other lake uses its class τ.
3. **Where L3 applies:** rows at a lake with 10 or more rows before Y. **Every other row keeps the live estimate.** The
   share of rows where L3 applies is reported.

m = 10, the 10-row and 30-row thresholds, the τ grid and the classes are fixed here, not tuned. Nothing about them was
chosen by looking at a residual of any season.

**Variants, named now, deciding nothing** (at the rows where L3 applies; the live estimate elsewhere):
- **L3-class:** the class model alone, without the lake's own part. Asks how much the lake's own fit adds.
- **L3-mean:** the mean of L3 and the live estimate (unrounded, then shown). Asks whether the two errors cancel.

### Known limits of L3, stated now

- **No March air on disk.** HadUK files start on 1 April. So the state on 31 March is a fitted lake constant (`W0`),
  the same every year, not that year's. After a cold or a mild winter, May starts from the wrong place, more at deep
  lakes whose τ is long.
- The air is the 5 km (or 0.1°) cell's, not the lake surface's. No wind, cloud or sun measured; the sun term is a fixed
  curve.
- A lake's model is fitted on readings at its EA points and scored at the same points. A swim spot is not an EA point,
  and #936's variant O found that a lake's offset does not carry to its other points.
- Running L3 live would need each lake's state from 1 April: about 180 days of air at the lake's cell, or a state the
  build keeps. The build fetches 30 days now. That is a build change, not part of this record.

## Conditions, written before scoring (#936's, with this population)

Error = shown estimate minus reading, °C. G90 = the 90th percentile of the absolute error ("9 in 10 within"). 95%
intervals by #902's two-way cluster bootstrap (lake group and ISO week, drawn independently, a row weighted by the
product of the counts), 2,000 draws, seed 20261214. Gate: 30 lake groups and 300 rows, else "too few to judge".

Each of **L2a, L2b and L3** is judged on all 8,167 scored rows of 2013-26:

1. **Better than the live estimate:** RMSE(arm) − RMSE(live), upper end of the interval **−0.05 °C or below**.
2. **Clears the 3 °C bar:** upper end of the arm's G90 interval **3.0 °C or less** on all rows, **and** on the rows at
   lakes of 1 km² and over (30 lakes, 1,568 rows; at the gate).
3. **Guard, new here:** on the 2023-26 rows, the years the live model never trained on, the interval of RMSE(arm) −
   RMSE(live) must not lie wholly above zero. It stops a pass built only on years where the live estimate is
   in-sample.

**An arm passes** when 1, 2 and 3 all hold. Three arms are judged, so one could pass by chance: a pass is development
evidence for a 2027 judgement, nothing more.

**At the linked lakes** (15 lakes, under the 30-group gate: shown with intervals and marked "few"): conditions 1 and 2
(all-rows part) are evaluated the same way and reported as "passes at the linked lakes (few)" or not.

**Reported, deciding nothing:**
- every arm and variant with intervals on: 2013-22 and 2023-26 apart; 2026 alone (bridged ERA5-Land air); lakes under
  1 km², 1 km² and over, unknown size; the four depth classes; the linked lakes;
- by year: each arm's RMSE and bias (plain statistics);
- unrounded RMSE for every arm;
- each linked lake: scored rows, live, L2a, L2b and L3 RMSE and bias, and the τ L3 chose for it in the 2026 fit;
- L3's class τ in each season's fit, and the spread of the lakes' own τ;
- the L2 line (α, β) in each season's fit;
- **the point-to-point floor:** on lake-days with readings at two or more points of the same lake, the spread of those
  readings about their lake-day mean (its RMS and 90th percentile, corrected for the number of points). No estimate
  made for a whole lake can be closer to its EA points than this. It says how much of the error any lake-level model
  can remove.

## Days ahead (the lake places question)

The site's lake places show today only because lead 0 already misses. A lag model carries its state forward, so its
error could grow little with lead. Scored for **L3 in any case**, and for an L2 arm only if it passes: L2's correction
is the same at every lead, so its days ahead are #902's live days ahead shifted, and #902 has already measured those.

- **Rows:** the 2026 rows of the features file at #902's 50 lake cells (`~/dipcast-scratch/water-temp-days/plan.json`,
  `lake_cells`), a row kept only if every lead 0 to 4 and every persistence value exists for every arm compared.
- **Air at issue time:** #902's cache of Open-Meteo previous-runs forecasts
  (`~/dipcast-scratch/water-temp-days/air/rain/2026/`), read only. Lead k means made at 06:00 London on day T − k,
  with `water_temp_days.issued`: the latest run for hours to the issue time, the forecast issued N days before for
  hours after it. Daily means by `water_temp.daily_air`, bridged. L3's state runs from 1 April on that same issued
  series. The live estimate at each lead is `estimate_any` on the same hourly air, exactly as #902 computed it.
- **References:** each arm's own persistence (its lead-0 figure made on T − k for T − k, compared with the reading on
  T), and each arm with the latest run's air for every hour ("perfect air"), reported.
- **Conditions per lead k = 1 to 4, #902's:** A, upper end of G_k's interval **3.0 °C or less**; B, RMSE(lead k) −
  RMSE(own persistence), upper end **+0.10 °C or less**. Gate 30 groups and 300 rows. Reported beside: L3 − live at
  each lead, with intervals.
- **What a pass would mean:** lake places could show days ahead only if L3 passes at lead 0 (conditions 1 to 3 above)
  **and** leads 1 to L hold here. Even then it is development evidence; the claim waits for the 2027 read.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| **An arm passes** | Supported as development evidence. Its rule refitted on 2000-26 (a new file with its own hash, `freeze2027`) and committed before 1 May 2027; judged on May-September 2027 EA lake rows after 31 October 2027, the first clean summer, by conditions 1 and 2 on all rows and at the linked lakes. For L3 the same read scores leads 1 to 4 with 2027's issued forecasts if a forecast log exists by then, else with archive air, said so. Next build step: a shadow log of L3 at the linked lakes from 1 May 2027 (issue-time air exists; the state needs about 180 days of air), only once its resource limits are written down. No page change before the 2027 read |
| An arm passes only at the linked lakes (few) | Frozen and judged on 2027 at the linked lakes only, as a limited candidate. No claim for other lakes |
| An arm passes 1 and 3 but not 2 | A better "today" figure, the 3 °C bar still out of reach: frozen for 2027 as a better today figure. No days ahead. The floor says whether any lake-level model could clear the bar |
| **All fail 1** | The record says which part fails, from the reported breakdowns: the drift does not carry one season ahead (L2a), the lake's own fit adds nothing over its class (L3-class against L3), or the floor leaves no room. Next: the input that part points to, as a new stated candidate. March air (HadUK March files, Ethan's CEDA download) if early-season error dominates at deep lakes; a lake's own readings within the season if the floor is small but lakes wander between seasons; a satellite surface temperature as an observation feature (scoped below) |
| Too few to judge | Said so, with the rows and lakes that would be needed |

A pass is about the estimate's past error at EA monitoring points. It says nothing of safety or cold-water risk, and
it does not by itself put anything on a page.

## Satellite lake surface temperature (scope only, no fetch)

Optional and scope only. Whether a satellite lake surface temperature product (for example the Copernicus Land
Monitoring Service LSWT, or ESA CCI Lakes) covers Windermere, Coniston Water and Bassenthwaite Lake at a usable
resolution and latency, as an observation feature. The scope reads the products' public documentation and lake lists
only. Any data download is sized in this record first (requests, bytes, time) and is not part of this run.

## Caps and isolation

No network request for L2 or L3. The features file, `haduk_series.npz`, `haduk_points.parquet`, the
`open-meteo-2026` answers, #902's air folder and plan, `lake_temperature_obs.v1.json`, the model file and
`water_temp.py` are read only and hashed before and after the run; the run stops if any changed. Scratch
`DIPCAST_ROOT` and `DIPCAST_STATE`; working files in this session's scratchpad; only the summary score JSON is copied
into `docs/`. `src/dipcast/water_temp*` is not edited.

---

## Run log

1. Statement pushed as `de473ae2` before the script existed.
2. **Script and tests** written after it, with two points the statement left open, settled before any score:
   - L2b: if C1's between-lake variance on the window is zero or below, every offset is zero (k infinite) instead of
     dividing by a negative k. Counted in the score file (`l2b_k`) if it happens.
   - Days ahead: the live estimate loads the W2 winter file as #902 did, so its persistence figure for an issue day in
     late April uses the winter curve, as a page would have. L3 runs on its own state for every day.
3. **Dry run on made-up readings** (each reading replaced by the live estimate plus random noise before anything else;
   50 draws; nothing copied to `docs/`): the whole pipeline ran. Row counts only, no result: 8,167 scored rows, every
   row with a complete air series from 1 April; L3 applies at 67% of scored rows; 441 days-ahead rows at 59 lakes with
   every lead, 278 of them at a lake with an L3 model. `dipcast` was imported from this worktree's `src`.
4. **Score:** one run, 14 December 2026, 13:58 UTC, from `92f63859` (script SHA-256 `5441b2e9…`, in the score file).
   Every input had the same SHA-256 before and after (the script asserts it; the hashes are in the score file). No
   request was sent. Output `docs/WATER-TEMP-LAKES-DRIFT-LAG-2026-12-score.json`. No L2b window fell back to all
   earlier seasons and none had a between-lake variance of zero or below.
5. **After reading the score:** an `explore` stage was added to the script (exploratory, chosen after the result;
   output `docs/WATER-TEMP-LAKES-DRIFT-LAG-2026-12-explore.json`), and for the satellite scope one download of the ESA
   CCI Lakes v3.0 lake list (`lakescci_v3.0_metadata.csv`, 223,512 bytes, SHA-256 `3f9b97c5…`), a documentation file
   the statement's scope allows. No lake data was downloaded.

## Results

**Development evidence on seen data, all of it.** Error is the shown estimate (whole degrees) minus the EA reading,
°C. G90 = 9 in 10 within. Intervals 95%, two-way (lake group and ISO week). 8,167 rows, 548 lakes, May-September
2013-26, each season scored by arms fitted on earlier seasons only.

### No arm passes

| Arm | RMSE | G90 | Bias | RMSE − live | G90, lakes of 1 km² and over | RMSE − live, 2023-26 |
|---|---|---|---|---|---|---|
| Live (reference) | 1.67 [1.55, 1.79] | 2.7 [2.5, 2.9] | −0.15 | | 2.8 [2.4, 3.2] | |
| **L2a** drift only | 1.67 [1.56, 1.79] | 2.7 [2.5, 3.0] | +0.10 | **+0.005** [−0.025, +0.035] | 2.8 [2.4, **3.3**] | +0.009 [−0.031, +0.051] |
| **L2b** drift and recent lake offset | 1.60 [1.49, 1.70] | 2.5 [2.4, 2.7] | +0.06 | **−0.070** [−0.137, **−0.015**] | 2.7 [2.3, **3.1**] | −0.062 [−0.121, −0.005] |
| **L3** per-lake lag model | 1.59 [1.48, 1.70] | 2.5 [2.3, 2.8] | −0.22 | **−0.081** [−0.156, **−0.018**] | 2.7 [2.1, **3.2**] | −0.060 [−0.124, −0.003] |

- **Condition 1 fails for all three.** L2a does nothing. L2b and L3 each make the estimate better, with intervals
  that stay below zero, but the upper ends (−0.015 and −0.018) are short of −0.05.
- **Condition 2 fails for all three, at the large lakes.** On all rows each arm clears 3.0 (L2b 2.7, L3 2.8 upper
  ends; the live estimate itself 2.9 on these years). At the 30 lakes of 1 km² and over the upper ends are 3.1 to
  3.3, as is the live estimate's (3.2).
- **Condition 3 holds for all three:** on 2023-26 L2b and L3 are better with intervals below zero, and L2a ties.
- Unrounded RMSE: live 1.65, L2a 1.64, L2b 1.57, L3 1.57.

**At the linked lakes (15 lakes, 1,475 rows; few):** no arm passes. RMSE − live: L2a −0.04 [−0.10, +0.03], L2b −0.06
[−0.13, +0.03], L3 −0.02 [−0.17, +0.16]. G90 upper ends 3.3 to 3.5 (live 2.9 [2.5, 3.3]).

**Variants (named before scoring, deciding nothing):**
- **L3-class**, the depth-class model without the lake's own part: −0.018 [−0.058, +0.022]. So L3's gain comes from
  each lake's own fit, not from the lag classes.
- **L3-mean**, the mean of L3 and the live estimate: −0.086 [−0.138, −0.045], G90 2.5 [2.3, 2.7], large lakes 2.6
  [2.1, 3.1]. Short of condition 1 by 0.005 and of condition 2 at the large lakes.

**Where the gains are (reported, deciding nothing):**
- L3 applies at 67% of rows (163 lakes with 10 or more earlier rows). There: L3 −0.126 [−0.248, −0.029], L2b −0.093
  [−0.197, −0.025].
- By size: unknown size L3 −0.140 [−0.288, −0.048], L2b −0.132 [−0.264, −0.035]; under 1 km² neither helps (L3
  +0.013, L2b +0.006); 1 km² and over L3 −0.119 [−0.247, +0.014], L2b −0.066 [−0.139, +0.006].
- By depth: no depth L3 −0.115 [−0.235, −0.039]; 3 to 10 m L3 +0.052 [−0.095, +0.227]; under 3 m −0.035 [−0.145,
  +0.062]; 10 m and over too few to judge (17 lakes).
- 2013-22 (live in-sample) L3 −0.106 [−0.229, −0.011]; 2026 alone L3 −0.038 [−0.152, +0.072], L2b −0.105 [−0.205,
  +0.001].
- By year, L3 has a lower RMSE than live in 13 of 14 seasons (not 2020: 8 rows, 2.58 against 2.56), the smallest
  gains in 2019 (1.46 against 1.48) and 2026 (1.81 against 1.84). L2b is lower in 13 of 14 (not 2019).

**The linked lakes one by one** (rows; L3's own lag in the 2026 fit; RMSE and bias for live, L2b, L3):

| Lake | Rows | L3 lag (days) | Live | L2b | L3 |
|---|---|---|---|---|---|
| Windermere (N Basin) | 274 | 7 | 1.71 (−0.62) | 1.64 (+0.01) | 1.53 (−0.58) |
| Windermere (S Basin) | 240 | 10 | 1.79 (−0.43) | 1.76 (+0.07) | 1.65 (−0.26) |
| Coniston Water | 237 | 10 | 2.21 (−0.93) | 2.09 (−0.60) | 2.22 (−1.06) |
| Rutland Water | 210 | 5 | 1.39 (+0.58) | 1.32 (+0.31) | 1.36 (−0.25) |
| Derwent Water | 123 | 5 | 1.33 (−0.18) | 1.32 (−0.10) | 1.14 (−0.21) |
| Frensham Great Pond | 100 | 3 | 1.83 (−0.22) | 1.98 (+0.40) | 1.90 (+0.47) |
| Loweswater | 85 | 7 | 1.46 (−0.49) | 1.41 (+0.13) | 1.29 (+0.00) |
| Grasmere | 57 | 3 | 1.75 (−0.61) | 1.61 (−0.13) | 2.69 (−2.08) |
| Bassenthwaite Lake | 48 | 7 | 1.38 (−0.54) | 1.34 (−0.06) | 1.60 (−0.98) |
| Elter Water | 47 | 2 | 2.60 (+0.47) | 2.70 (+0.09) | 2.55 (−0.14) |
| Rydal Water | 20 | 3 | 2.56 (−1.68) | 2.11 (−0.33) | 2.42 (−1.28) |
| Hatch Mere | 18 | 1 | 1.32 (−0.61) | 1.40 (−0.27) | 1.66 (−0.99) |
| Brothers Water | 14 | 3 | 2.58 (+1.24) | 2.30 (+0.81) | 2.30 (+0.81) |
| Crummock Water, Wast Water | 1 each | | | | |

L3 helps at Windermere's basins, Derwent Water and Loweswater, and does badly at Grasmere (2.08 °C too cold),
Bassenthwaite and Hatch Mere, where the lake's earlier seasons read warm.

### What the fits chose

- **Lags are short.** The class lag was 3 days for lakes under 10 m and with no depth, and 7 days for lakes of 10 m
  and over, in every season's fit. In the 2026 fit, 143 of the 218 lake models chose 3 days; 12 chose 7, 5 chose 10,
  and 7 chose 14 days or more. Windermere and Coniston chose 7 to 10 days. This matches #419's inner choice of a 5-day
  memory.
- **The drift line keeps falling, the residual does not.** α ran from −0.12 (2013 fit) to −0.32 (2019) and −0.24
  (2026), with a slope of −0.02 to −0.04 °C a year. So L2a raised the live estimate by 0.12 to 0.32 °C each season,
  and its bias over all rows is +0.10 against the live estimate's −0.15: the warm years of 2000-05 tilt the line, and
  it overshoots when carried a season ahead.
- L2b's k ran from 2.6 to 5.1 (115 lakes in the 2026 window).

### Days ahead (L3, 2026, issued forecasts; development)

441 rows at 59 lakes (47 of #902's 50 lake cells), every lead complete; 278 rows at a lake with an L3 model, the live
estimate elsewhere.

| Lead | L3 RMSE | L3 G90 | A | L3 − own persistence | B | Live RMSE | L3 − live |
|---|---|---|---|---|---|---|---|
| 0 | 1.53 | 2.5 [1.9, 3.4] | | | | 1.64 | −0.11 [−0.25, +0.03] |
| 1 | 1.54 | 2.5 [1.9, 3.4] | fails | −0.13 [−0.26, −0.02] | passes | 1.63 | −0.09 [−0.24, +0.04] |
| 2 | 1.55 | 2.5 [2.0, 3.3] | fails | −0.40 [−0.59, −0.22] | passes | 1.64 | −0.09 [−0.21, +0.02] |
| 3 | 1.57 | 2.6 [2.0, 3.4] | fails | −0.57 [−0.78, −0.37] | passes | 1.66 | −0.09 [−0.21, +0.02] |
| 4 | 1.62 | 2.7 [2.1, 3.5] | fails | −0.74 [−1.05, −0.47] | passes | 1.72 | −0.11 [−0.25, +0.03] |

- **No lead holds.** L3's error grows little with lead (1.53 to 1.62 °C by lead 4) and every lead beats carrying
  today's figure forward. But A fails at every lead, lead 0 included: the 9-in-10 spread is 2.5 °C, and its interval
  on one summer at 59 lakes reaches 3.3 to 3.5. The live estimate fails A the same way (as #902 found).
- With the latest run's air for every day ("perfect air"): L3 1.50, live 1.62. The forecast air costs L3 at most
  0.12 °C by lead 4.

### The point-to-point floor

On 771 lake-days with readings at two or more points of the same lake (2,018 rows, 27 lakes, mostly large), the
readings spread about their lake-day mean by **0.93 °C RMS** (0.97 once shown as a whole degree); 9 in 10 within
**1.25 °C**. No estimate for a whole lake gets closer than this to its EA points. The live estimate's RMSE is 1.67, so
there is room, at least at these lakes: the floor is about a third of its squared error.

### Diagnosis (exploratory: chosen after the tables above, on these seen rows; decides nothing)

- **May at deep lakes is L3's worst place.** May bias: live +0.48 at lakes of 10 m and over, L3 −0.70; at the linked
  lakes +0.09 and −0.74. L3's start state on 31 March is a lake constant, so it cannot know a cold or a mild spring.
  July is the live estimate's worst month (bias −0.49 at all lakes, −0.93 at deep lakes); at deep lakes L2b and L3
  bring it to −0.65 and −0.56. In August and September L3 is close to unbiased (−0.02, +0.02); L2b reads warm in
  September (+0.51).
- **A lake's error carries over within a season, weakly.** The live estimate's error at a reading correlates with
  its error at the same lake's previous reading day in the same season at 0.39 (1 to 7 days before), 0.30 (8 to 14),
  0.33 (15 to 28) and 0.33 (29 to 60). Split alternately within each lake-season (1,076 lake-seasons with 4 or more
  rows), a lake-season's own error is 30% of the residual variance, against 22% for a lasting lake offset (#936).
- **The 2026 cold reading is not the air source**, at least at the 441 days-ahead rows: there the ERA5-Land 7-day air
  is 0.03 °C colder than the forecast runs' own, and the live estimate's bias is −0.15 with one and −0.12 with the
  other.
- **Inferred, not tested:** about a third of the live estimate's squared error is the spread between EA points on
  the same lake and day, about a third is a lake-season offset (mostly lasting), and the rest is day-to-day lake
  weather and sampling (time of day, wind) that air alone does not carry. L2b and L3 take some of the middle third.

### Satellite lake surface temperature (scope)

- **ESA CCI Lakes v3.0** (daily, 1/120° grid, about 1 km; 1992-2023): its list of 2,024 lakes has no lake in England.
  The UK and Irish entries are Neagh, Erne (two), Lomond, Ness, Leven, Melvin, Macnean, Portmore, Mourne, Corrib, Derg
  and Sheelin. The project notes say the method works best on open water at least 2 km from land, and these lakes'
  `max_distance_to_land` runs from 0.2 to 6.6 km.
- **Copernicus Land LSWT** (near real time, 1 km, 10-daily, from 2016): a search summary of its 2023 user manual's
  revision notes says its lake list grew to the 2,024 CCI lakes. **Inferred, not checked:** the same list, so the same
  answer. Its product page did not open (HTTP 503 twice) and the manual was not opened.
- **So neither covers Windermere, Coniston Water or Bassenthwaite Lake** at 1 km; Windermere is about 1.5 km at its
  widest. A product that resolves them would need finer thermal pixels: Landsat 8 and 9 surface temperature (100 m
  thermal band, about 8 days between passes with both, cloud permitting). Not sized or checked here; latency unknown.
- The other lake-level source is UKCEH's four Cumbrian buoys (`docs/LAKE-TEMPERATURE-SENSORS-2026-10.md`), which
  wait on Ethan confirming reuse terms (register row 5).

### What it means

- **Established (development, seen data):** neither candidate passes. A pooled drift line carried one season ahead
  does nothing (+0.005 °C of RMSE). A recent lake offset on top of it (L2b, −0.07 [−0.14, −0.02]) and each lake's own
  lag model (L3, −0.08 [−0.16, −0.02]) make the estimate better, with intervals that exclude no gain, but by less than
  the stated margin. All three miss the 3 °C bar at the large lakes (upper ends 3.1 to 3.3). At the linked lakes none
  is shown better.
- **Established (development):** a lake's own fitted lag is short, days not weeks (3 days at most lakes, 7 to 10 at
  Windermere and Coniston). A longer air memory is not what the estimate lacks at EA sampling depth.
- **Established (development):** L3 carries its error forward well: 1.53 °C today to 1.62 at lead 4. But one summer
  at 59 lakes gives a 9-in-10 interval up to 3.3 to 3.5, so no days-ahead lead holds, for L3 or the live estimate.
- **For a swimmer:** nothing changes. Lake pages keep today's figure; no days ahead.
- **What would fix it, inferred:** not air memory and not a trend. What air and past readings can do, they now do: about
  1.6 °C RMSE at EA points. The parts left are the lake's state this season (May after a cold spring, a lake reading
  off its usual) and the spread between places on one lake. Both need an observation of the lake: a reading this
  season, a buoy, or a fine-resolution satellite surface temperature.

### Next

Per the outcome table ("All fail 1"), with the part that failed named:

- **L2a is archived:** the drift does not carry a season ahead. Reopen only with a dated cause for the drift (a change
  in EA sampling, a lake input).
- **L2b and L3 are not archived:** each improves the estimate with an interval clear of zero, on seen data. They stay
  development candidates.
- **Next deliverable (development, this research chat for LAKE-TEMP, by 31 January 2027): L4, stated before any
  score:** L3 plus a shrunken share of the lake's latest in-season residual at least 28 days old (the EA archive's
  usual delay, so a page could use it), scored forward-chained on 2013-26 as here. The carry-over above (0.33 at 29
  to 60 days) puts an inferred ceiling of about 0.1 °C more on it. If L4, or L3 and L2b as they are, are to be judged
  on May-September 2027, they are frozen by `freeze2027` (a new file and hash) before 1 May 2027; the stage refuses an
  arm that did not pass, so freezing a non-passing arm for a 2027 read is a decision to record first.
- **Observation route:** the linked lakes need a measurement of the lake. Landsat 8 and 9 surface temperature at
  Windermere, Coniston and Bassenthwaite is the one free source found at a resolution that fits; sizing a fetch
  (scenes, bytes, cloud share) comes before any download. UKCEH buoys wait on Ethan's reuse terms.
- **March air** would only touch May at deep lakes (221 of 8,167 rows); it stays a named input (HadUK March files,
  Ethan's CEDA download), not the next step.
