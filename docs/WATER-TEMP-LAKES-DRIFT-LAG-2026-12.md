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
