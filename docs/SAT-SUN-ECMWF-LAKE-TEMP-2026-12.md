# SAT-SUN: does recent weather-model sunshine improve the lake temperature estimate?

Written 20 December 2026, **before any radiation value for a lake point is fetched and before any model in it is
fitted**. Register row SAT-SKY (follow-up). Ethan asked for this test on 20 December 2026 ("Run the ECMWF test") after
reading the licence check in `docs/SAT-SKY-LAKE-TEMP-2026-12.md`. Nothing on the site changes.

## Why this test, and what it can and cannot show

SAT-SKY's frozen test was null. Its exploratory amendments A2 and A3 found that cloud over the 14 days before a reading
helps the lake model by about 0.05 °C when used with no delay, and that the gain is gone by a 3-day delay. No free
satellite record is that fresh. ECMWF's 9 km forecast model (IFS HRES) issues surface solar radiation for each day before
that day ends, and Open-Meteo's Historical Forecast API keeps it from 2017, free for non-commercial use, CC BY 4.0.

**Label: development on seen rows.** Every lake row from 2017 to 2025 was a test row in SAT-SKY, and A2 and A3, which
suggested this test, were computed on them. The 2026 rows were the sealed primary set of the lake test (#419) and are not
used. A result here is not independent evidence. Only a frozen model scored on rows that did not exist when it was
frozen (May to September 2027) would be.

**Not a satellite product.** The radiation is a weather model's output. It says nothing about algae, bacteria or whether
water is safe.

## Rows and split

- Rows: SAT-SKY's `load_rows()` unchanged (the lake-test table, HadUK air present; SHA-256 checked), years **2017 to
  2025**. Counted before writing (counts only, no value): **5,399 rows at 478 points, 403 waters**; 2,067 in 2017-21,
  3,332 in 2022-25. 272 distinct 0.1° cells.
- For each lake fold k (the table's 5 folds, by water):
  - **Stage 1, baseline B:** SAT-SKY's arm B model for fold k, refitted exactly as there (other folds, 2000-2012).
  - **Stage 2, residual models:** fitted on the other folds' rows in **2017-2021**, on the residual (reading minus B).
  - **Test:** fold k's rows in **2022-2025**. Out of water for both stages, out of time for both stages.
- A row missing any radiation day in its windows is dropped from every arm (matched rows), and counted.

## Feature

Daily `shortwave_radiation_sum` (MJ/m²), `models=ecmwf_ifs`, `timezone=Europe/London`, at the centre of the row's 0.1°
cell. Divided by the day's top-of-atmosphere insolation at that latitude (standard formula, solar constant 1,367 W/m²)
to give a clearness index, which removes season and latitude. Three windows ending the day before the reading, the same
as A2's arm Q: **k3** (d-3 to d-1), **k7** (d-7 to d-1), **k14** (d-14 to d-1), each the window's mean clearness.

**Timing.** *Inferred from Open-Meteo's description, not checked run by run:* the Historical Forecast API stitches each
day from the first hours of the forecast runs that covered it, so the value for d-1 existed by the end of d-1. A
reading on day d uses only d-1 and earlier.

## Arms (stage 2, ordinary least squares)

| arm | residual model | role |
|---|---|---|
| B | none | context |
| C0 | intercept only | the comparator: corrects any shift between 2000-12 and recent years |
| R | intercept + k3 + k7 + k14 | the candidate |
| P | intercept + the same three from the **wrong year** (same point and day of year, year + 4 wrapping within 2017-2025) | placebo |

## Decision rule (one scoring run)

RMSE differences on the pooled test rows of all five folds, 2,000 bootstrap draws over waters, seed 20261225.

- **Supported (development):** R - C0 has its whole 95% interval below zero **and** R - P has its whole interval below
  zero. Next: refit R's stage 2 on all 2017-2025 rows, freeze it with this record's SHA, and score it on May-September
  2027 EA rows when they are published, with radiation from the same archive. That needs no scheduled job: the archive
  keeps the issued values.
- **Otherwise:** sunshine is archived as an input to the lake temperature estimate, with this record and SAT-SKY.
- Size: if supported but R - C0 is above -0.05 °C, the record says the gain is too small to change any shown range.
- Subgroups, reported and deciding nothing: lakes of 1 km² and over; May; north of 53.5°N (SAT-SKY's three).

## Caps

Open-Meteo free API (non-commercial; SwimSignal has no adverts or subscriptions; limits 600 calls a minute, 5,000 an
hour, 10,000 a day, where a call is weighted by variables and days). One request per year per batch of 25 cells,
15 April to 30 September: about 9 x 11 = 99 requests, weight about 1.2 per cell-year, **about 2,960 weighted calls**.
Caps: **130 HTTP requests, 3,600 weighted calls, 20 MB**, 6 seconds between requests, one retry per failed request. The
probe before this statement (4 requests, one Lake District cell, 1 to 3 May 2017 and 1 to 2 May 2024) checked the model
name and that 2017 has values; it touched no lake row. Raw daily values stay in scratch; the repo gets aggregates.

## Run log

1. 20 December 2026: this statement, before any lake radiation fetch or fit.
2. `760b1d20`: `scripts/sat_sky_lake/sun.py` and three tests, before any lake radiation fetch. The tests cover the
   top-of-atmosphere formula, the windows (the reading day is never used, a missing day gives no value), the cell, the
   call weight and the placebo year.
3. Plan stage (counts only): 5,399 rows, 478 points, 403 waters; 2,067 stage-2 rows, 3,332 test-year rows. **259
   cells, not the statement's 272:** the statement counted by rounding to 0.1°, the code uses the 0.1° cell each point
   falls in, as the statement's feature section says. 99 requests, weight 2,814.
4. Fetch: 99 requests, all answered 200, weight 2,814, 8.2 MB, no retry. 393,939 cell-days, **none missing**, so no
   row was dropped.
5. The one scoring run, then the freeze stage the decision rule names (`cmd_freeze`, added after the score, changing
   nothing in it).

## Results (development on seen rows)

Test rows: fold k's rows in 2022-2025, all five folds pooled: **3,332 rows at 362 points, 322 waters.** Stage 2 was fitted
on 1,456 to 1,769 rows per fold.

| arm | RMSE (°C) |
|---|---|
| B, baseline from 2000-12 | 1.889 |
| C0, plus the recent-years shift | 1.774 |
| **R, plus recent sunshine** | **1.733** |
| P, plus the wrong year's sunshine | 1.783 |

- **R - C0: -0.040 °C (95% interval -0.070 to -0.010).**
- **R - P: -0.049 °C (-0.085 to -0.014).**
- **Verdict by the rule: supported (development).** The gain is under 0.05 °C, so by the statement it is **too small
  to change any shown range**.
- C0 - B: -0.115 (-0.163 to -0.060). A plain shift learned from 2017-21 does three times as much as sunshine. It
  says the 2000-12 model runs cold for recent years. It was the comparator, not a candidate, and is reported only.
- Subgroups, deciding nothing (R - C0): May -0.118 (-0.174 to -0.058), 584 rows; north of 53.5°N -0.078 (-0.127 to
  -0.026), 890 rows; lakes of 1 km² and over -0.021 (-0.118 to +0.103), 751 rows.
- Direction is physical and steady: in every fold the three clearness coefficients sum to +5.5 to +6.9 °C per unit of
  clearness, so a fortnight 0.1 clearer throughout reads about 0.6 to 0.7 °C warmer. In the wrong-year placebo they
  sum to -1.7 to -3.1. *Inferred:* the placebo's negative sign is the wrong year's weather anti-correlating by chance
  with the residual; it fits worse than no sunshine at all (P 1.783 against C0 1.774).
- Clearness on the test rows: mean 0.49; standard deviation 0.10 over 3 days, 0.07 over 7, 0.06 over 14.

**What this adds to SAT-SKY.** Recent sunshine carries a small piece of information the air-temperature model lacks,
and a source that is published on time delivers it: about 0.04 °C on an error of 1.8 °C. It is close to A2's
satellite result with no delay (-0.053). It is not independent: the idea came from these rows.

## Frozen for 2027

`data/research/sat_sun_frozen.v1.json` (SHA-256 in `sat_sun_frozen.v1.json.sha256`, f8933acc…): stage 2 refitted on
all 5,399 rows of 2017-2025 (403 waters), on top of the baseline refitted on all 2000-12 rows by the same deterministic
recipe (air window e5; the boosted model itself is rebuilt from the recipe, not stored). C0 = +0.583 °C; R = -1.780 +
2.800 k3 + 3.276 k7 - 1.110 k14 (the three windows overlap, so single coefficients swing; their sum, +4.97, is the
stable quantity).

**The 2027 test, to be stated in its own record before any 2027 row is read:** R against C0 on May-September 2027 EA
lake rows, radiation from the same archive fetched after the season (no scheduled job), RMSE difference with a bootstrap
over waters. Open question for that statement: the baseline uses HadUK air, which arrives months late; #419 bridged
Open-Meteo air for 2026 and that route is the likely choice. Not to be confused with `docs/LAKE-SAT-FRESH-2027.md`,
which tests a different candidate.

## What is and is not measured

- Measured: a weather model's daily solar radiation at a 0.1° cell, as issued, divided by the sunshine possible above
  the atmosphere. Lake temperature readings by the EA.
- Not measured: sunshine at the lake itself, the lake's heat budget, or anything about water quality. No algae,
  bacteria, toxin or safety meaning.
- *Inferred, not verified:* that each stitched day matches what was available at the time (see Timing).

## Provenance, licence, cost

- Radiation: ECMWF IFS HRES via Open-Meteo's Historical Forecast API, CC BY 4.0. Credit: "Weather data by
  Open-Meteo.com"; "based on data and products of the European Centre for Medium-Range Weather Forecasts (ECMWF)".
  Free API, used as non-commercial research for a site with no adverts or subscriptions.
- Lake readings: EA Water Quality Archive (OGL v3), via the private lake-test table; only aggregates here.
- Cost: £0. 103 requests in all (4 probe, 99 fetch), weight about 2,818. No account, key or scheduled job.

## Review decisions (20 December 2026)

Ethan's review: keep this as development research; keep the null and the 0.040 °C seen-data result and the frozen
2027 boundary as they stand; do not promote it to a live temperature forecast; verify issue-time availability; and
pre-specify the air bridge before any 2027 outcome. Nothing above this section is changed.

## Issue-time availability: what was checked (20 December 2026)

Probe, 3 requests, one Lake District cell, 1 June 2024 (no lake row):

- The Historical Forecast daily sum for `ecmwf_ifs` (23.51 MJ/m²) equals Open-Meteo's Previous Runs **lead-0** series
  for `ecmwf_ifs` summed over the same local day (23.508). **Established:** the series used here is the lead-0 stitch,
  each hour taken from the newest run that covered it.
- Previous Runs holds **no** earlier-issued values for `ecmwf_ifs` (its `previous_day1` and `previous_day2` came back
  empty, 24 of 24 hours). So whether each 2017-2025 value was really available at the time **cannot be verified from
  this archive**. *Inferred, not verified:* under the lead-0 rule, the last hours of day d-1 come from the 18 UTC run of
  d-1, which ECMWF publishes some hours later, so d-1's sum would be complete in the early hours of day d. Whether the
  9 km values for 2017-2023 were archived as they ran or filled in later is not stated on the pages read.
- The 0.25° ECMWF open-data model (`ecmwf_ifs025`) **does** keep earlier-issued values in Previous Runs from 2024:
  `previous_day1` and `previous_day2` were present for all 24 hours. A `previous_day1` value for an hour of d-1 comes
  from a run started a day before the lead-0 run, so it existed before day d began.

So the timing claim in "Feature" above stays **inferred**. A1 measures what the stricter, verifiable series does.

## Amendment A1: strict-lead check (written before any value is fetched)

**Label.** Post-hoc and exploratory, on seen rows (2024-25). It decides nothing and changes no verdict above. It
measures how much of the gain survives with values that verifiably existed before the reading day.

- Rows: the SAT-SUN test rows in **2024 and 2025** (each row's own held-out fold), with radiation present in both
  series (matched rows; drops counted).
- Strict feature: `ecmwf_ifs025` hourly `shortwave_radiation_previous_day1` from Previous Runs, summed over each local
  day (`timezone=Europe/London`; a day with any hour missing is missing), then the same clearness and k3, k7, k14.
- Model: the five folds' stage-2 fits exactly as in the scoring run (fitted on the 9 km lead-0 features, 2017-21).
  Only the test rows' features are swapped. No refit.
- Reported: R - C0 with the original features and with the strict features on the same matched rows (2,000 draws over
  waters, seed 20261226); the correlation and mean difference of each clearness window between the two series.
- Caps: 40 requests, weight 800, 40 MB; 6 s between requests. Raw values stay in scratch.

## The 2027 test (stated now, before any 2027 row exists)

This fixes the design ahead of the 2027 season. A short run log will be added when the rows are fetched; no part of
the design below may change after any 2027 lake reading is read.

- **Rows.** EA Water Quality Archive, determinand 0076, fresh water, May to September 2027, fetched once after
  31 October 2027 with `lt_fetch.py`'s 2026 query changed only in its year, and cleaned by the lake test's own rules
  (`wt_protocol.clean_rows`, its point types and water bodies) as `lt_score.py` did for 2026. Every lake water counts;
  the waters with no 2000-2026 row are also reported alone.
- **Gate.** At least 30 waters and 300 rows after every rule; otherwise "too few to judge" and nothing passes.
- **Air (the bridge).** ERA5-Land daily mean `temperature_2m_mean` (`models=era5_land`, `timezone=Europe/London`)
  through Open-Meteo's archive API, 1 April to 30 September 2027, for each row's 0.1° cell. Each daily value passes
  through `lt_protocol.bridge` (HadUK = 0.5012729716522162 + 0.9791684691913549 × Open-Meteo, from the first test's
  2018 air) **before** any window, then `lt_protocol`'s windows (a1, a7, a14, a30, a_apr, e-windows), exactly the
  `_om` route `lt_score.py` used for 2026. A row missing any air day its windows need is dropped and counted. The air is
  the same in every arm, so its own delay does not favour one.
- **Baseline.** The frozen file's recipe: `sky.fit_arm` on all lake-test rows 2000-2012 (HadUK air, no extra inputs,
  random_state 0), checked against the frozen air window (e5) and line (4.14592, 0.9035); a mismatch stops the test.
- **Arms.** C0 = baseline + 0.583154. R = baseline + the frozen R (-1.780227 + 2.799642 k3 + 3.276162 k7 -
  1.109511 k14). No refit of anything.
- **Sunshine, primary: the strict series.** `ecmwf_ifs025` `shortwave_radiation_previous_day1` from Previous Runs,
  summed per local day, then clearness and k3, k7, k14 over d-n to d-1. Chosen because only this series is verifiably
  issued before the reading day. **Sensitivity:** the frozen definition (`ecmwf_ifs` from the Historical Forecast
  API). Both fetched after the season, which needs no scheduled job.
- **Score.** RMSE(R) - RMSE(C0) on the gated rows, 2,000 bootstrap draws over waters, seed 20271101.
- **Rule.** "Supported prospectively" only if the whole 95% interval is below zero. Even then nothing reaches the site
  without a separate wording decision by Ethan; a gain under 0.05 °C is reported as too small to change any range.
  Otherwise sunshine is archived as an input to the lake temperature estimate.
- **Not reused.** No 2026 or earlier row is scored in this test. It is separate from `docs/LAKE-SAT-FRESH-2027.md`.

### A1 result: post-hoc and exploratory

`5226773c` (script and test) was pushed before the fetch. Fetch: 19 requests (18 batches, one timeout retried once),
weight 532, 40.8 MB, 208 cells, 70,304 cell-days, none missing. All 2,448 test rows of 2024-25 (285 waters) had both
series, so none was dropped.

| on the 2,448 rows of 2024-25 | RMSE (°C) | minus C0 (95% interval) |
|---|---|---|
| C0 | 1.764 | |
| R, original 9 km lead-0 features | 1.719 | -0.045 (-0.072 to -0.019) |
| **R, strict features (0.25°, issued a day earlier)** | **1.713** | **-0.050 (-0.077 to -0.022)** |

- Strict minus original: -0.006 (-0.025 to +0.012). No loss from using values that verifiably existed before the
  reading day.
- The two series agree closely: correlation 0.95 to 0.96 for each window; the strict clearness runs 0.007 to 0.008
  higher on average.
- So the timing doubt does not explain the gain on these rows. The 9 km series' availability for 2017-2023 stays
  unverified, as stated above. The 2027 primary (the strict series, fixed before A1 ran) is the verifiable one.
- Still seen rows and still development. It does not change the verdict, the size judgement or the 2027 design.

## Status after review (20 December 2026)

Development research only. Not a live temperature forecast, and nothing on the site changes. Kept as they stand: the
SAT-SKY null, this record's 0.040 °C seen-data result, and the frozen 2027 file and design. The next check is the 2027
run log, after 31 October 2027.

## The recent-years shift (C0): already tested elsewhere (20 December 2026)

C0's -0.115 °C looked like a lead: the 2000-12 model runs cold for recent years. It is not a new one.
- The live estimate is not this model. It was fitted on May-September **2000-2022** (`water_temp_model.json`,
  `trained_on`), and own-record offsets (C1) have corrected each place's bias since 12 December 2026.
- #936 diagnosed the same drift in the live estimate: +0.28 °C at all lakes in 2000-05, -0.27 in 2026.
- #959 tested it as a correction (`docs/WATER-TEMP-LAKES-DRIFT-LAG-2026-12.md`): a pooled drift line (L2a) gained
  nothing, +0.005 [-0.025, +0.035]; a recent lake offset (L2b) helped but failed the large-lake condition.
So C0 is the same drift, seen through an older training window. No new test is warranted, and nothing here changes
the lake estimate.

## Notes after the second review (20 December 2026)

- **Which series the frozen file was fitted on.** `sat_sun_frozen.v1.json` (f8933acc, not edited) holds coefficients
  fitted on the 9 km lead-0 series (`ecmwf_ifs`). The 2027 primary applies them unchanged to the strict 0.25° series
  (`ecmwf_ifs025`, previous_day1). That was decided before A1 was scored, and A1 found the two series' clearness
  windows correlate at 0.95 to 0.96. No refit for 2027.
- **"To be stated in its own record" is superseded.** The section "The 2027 test (stated now, before any 2027 row
  exists)" above is that statement. There is no separate record.
- **The air in both arms is same-day reanalysis.** So a supported 2027 result would hold given that day's actual air,
  not at a forecast's issue time with forecast air. Any live use needs its own check with forecast air first. Nothing
  here is adopted on the site.
