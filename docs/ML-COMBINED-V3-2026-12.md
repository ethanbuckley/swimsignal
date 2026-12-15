# ml-combined-v3: telling one day from another at a river place, 15 December 2026

Ethan approved this in chat on 15 December 2026 ("Yes, build v3" to "Start ML v3 now, with the held-back results as
its one test?"). Nothing on the site changes. No forecast, issued prediction, frozen window or the 2027 primary
evaluation is touched.

**Status: read once, 15 December 2026. C1 and C2 pass; C3 and C3v fail. Nothing on the site changes; no shadow.**
The statement was pushed (`33f58390`) before any held-back row was built, and the build record (`9bc3d218`) before
the read. Nothing below "Result" existed when the statement was pushed. The development plan (variants and the choice rule) was pushed first, in `242c2346`, before
any development run.

## The question

ml-combined-v2 and v2-live know which river places run high. Both passed C1 (Brier) and C2 (level matched) twice on
river rows they had not seen. Both failed C3, the order of days within a place: on the v2-live half of the unseen set,
v2-live minus production was −0.013 (−0.062 to +0.009) ([record](ML-COMBINED-V2-LIVE-UNSEEN-2026-12.md)).

**Can a model aimed at the day, not the place, order a place's days better than production?**

## What v3 changes

`scripts/ml_combined/ml_combined_v3.py`. It reuses v2-live's frozen code (refused at any other hash) for the own
record, the wet weeks, the tree settings and the tree walk. Three things differ.

1. **The target.** The day's log10 E. coli count minus the place's usual level, predicted as a number. The usual
   level is v2's `own_meanlog`: the mean log10 count of the place's results at least 7 local days old, shrunk toward
   the fit's pooled mean with m = 10. The chance over 900 comes from the prediction and the spread of out-of-fold
   residuals, by how many earlier results the place has (none, 1 to 9, 10 to 29, 30 or more):
   chance = Φ((usual + prediction − log10 900) / σ). So C1 and C2 can still be scored.
2. **River level and its change** at the gauge the build picks for the place (below, "Live-ability"): the latest
   reading at least an hour before issue as the build's index ((level − typical low) / (typical high − typical
   low)), its change over 24 hours and over 48 hours, and the highest reading in those 48 hours.
3. **Sunshine and air temperature** at the place's 0.1 degree cell from Open-Meteo's archive with no model named
   (`best_match`, as v2-live's rain): shortwave radiation summed over the 24 and 48 hours before issue, and the mean
   air temperature over the 24 hours.

Settings are v1's and v2's: depth 3, 100 trees, at least 30 rows a leaf, learning rate 0.05, L2 1.0, 64 bins, seed
20261214, squared error. Monotone up in rain, exposure and wet weeks, as v2; the new inputs are left free.

## Live-ability, checked before anything is fitted

Every v3 input must be one a live build can get at issue time.

| Input | What the build holds at issue | Decision |
|---|---|---|
| Rain 24 and 48 h, exposure, date terms, wet weeks, upstream count, own record | As v2-live: the forecast request (31 past days), the forecast's overflow list, the carried own-record state | Kept |
| **River flow** | **None.** The build reads level only (`flows.latest_levels`, `station_pick`). The EA publishes live flow at 351 stations; [FLOW-DILUTION](FLOW-DILUTION-TEST-2026-10.md) found 8 of 17 bathing-water gauges on that feed, and the others' archive flow 315 hours late | **Replaced by river level**, below |
| **River level now** | Yes: each spot's gauge (`station_pick`: the closest station with a stage scale within 15 km, one on the spot's own river first), its latest reading and usual range (`attach_river_levels`, `reading_fields`) | Kept, as the build's index |
| **Level 24 and 48 h before** | Not in every build. `recent_levels(measure, n)` reads the last n readings of the same measure; RIVER-LEVEL-AHEAD already asks 500 a day at 44 gauges. 200 readings cover 50 hours | A live logger asks once a day per gauge |
| **Sunshine** (shortwave radiation) | Not in the forecast request (`FORECAST_VARIABLES` is precipitation and temperature_2m). The same Open-Meteo forecast endpoint serves it, with past hours | A live logger asks once a day for the bathing waters' cells: 20 cells, 1 weighted call each |
| **Air temperature** | Yes: `temperature_2m` is in the forecast request | Kept |

Checked on the live site's `data/spots.json` (15 December 2026, 15:25 UTC): the gauge rule here picks the same gauge
as the live build at 19 of the 20 river bathing waters. The twentieth (Nidd at Knaresborough) has no current reading
in the build.

Known differences from live: archive (quality-checked) level against the live feed's raw readings; archive
reanalysis weather against the forecast model's recent hours; the archive's level is the Hydrology API's 15-minute
series for the same station (a datum check is below, under "Freeze").

## Development, on rows already read

All of these were read before v3. Every figure from them is development, not a test.

| Rows | Read by |
|---|---|
| RIVER-UNSEEN's 59 points, 2012-22 (6,322) | RIVER-UNSEEN read 0, ML-COMBINED's river read, v2-live's fit |
| The same points, 2023-26 (1,492) | ml-combined-v2's read, v2-live's fit |
| The v2-live half of the unseen set (2,597 at 101 points) | the v2-live unseen read, 15 December 2026 |
| The bench's 20 river bathing waters (1,003) | the bench, v2-live's fit |

**The development run** (`scripts/ml_combined/v3.py dev`): five folds of whole river systems (systems in the order
of SHA-256 of their label, each to the fold with fewest rows). Each fold's model is fitted on the other four; a
held-out place's own record comes from its own earlier results, as a read gives it. v2-live's code is refitted in
the same folds as the fair v2-live reference here (the frozen v2-live was fitted on most of these rows).

Variants, fixed before the run:

| Variant | Groups |
|---|---|
| R0, the target only | v2-live's inputs: P, O, U, W |
| R1 | R0 + level |
| R2 | R0 + sunshine |
| R3 | R0 + level + sunshine |
| R4 | R3 + air temperature |
| R5 | R3 with the own record used only as the usual level (not inside the trees) |

**The choice rule, fixed before the run:** the variant with the largest development C3 difference against
production (mean over places with 15 or more rows of the within-place Spearman correlation of chance with log10
count). Among variants within 0.005 of that one, the one with the fewest input groups. No setting is tuned.

## Development result (seen rows; not a test)

11,414 rows at 180 places in 82 river systems (394 system-seasons), 46.8% over 900; 141 places with 15 or more rows.
Out-of-fold chances, five folds of whole systems ([`dev.json`](ml-combined/v3/dev.json)). Intervals here use 300
resamples of system-seasons for C3 (2,000 for C1 and C2); the read uses 2,000 for all three. "v2-live" here is
v2-live's code refitted in the same folds.

| Variant | Brier | Within-place order | C3 against production | C3 against v2-live |
|---|---|---|---|---|
| Production as deployed | 0.301 | 0.376 | | |
| v2-live's code, refitted | 0.167 | 0.367 | | |
| R0, the target only | 0.171 | 0.381 | +0.005 (−0.031 to +0.022) | +0.014 (+0.0005 to +0.025) |
| R1 + level | 0.168 | 0.394 | +0.018 (−0.011 to +0.040) | +0.028 (+0.015 to +0.047) |
| R2 + sunshine | 0.171 | 0.382 | +0.006 (−0.026 to +0.023) | +0.015 (+0.006 to +0.026) |
| R3 + level + sunshine | 0.168 | 0.395 | +0.019 (−0.010 to +0.041) | +0.028 (+0.017 to +0.049) |
| R4 + air temperature | 0.168 | 0.393 | +0.017 (−0.012 to +0.041) | +0.026 (+0.016 to +0.048) |
| **R5, R3 with the own record only as the usual level** | 0.173 | **0.408** | **+0.031 (+0.010 to +0.053)** | **+0.041 (+0.031 to +0.070)** |

**The rule picks R5** ([`choice.json`](ml-combined/v3/choice.json)): the largest C3 difference, and no other variant
within 0.005 of it. Its inputs: rain 24 and 48 h, exposure, the date terms, the upstream count, the wet weeks,
level (four figures) and sunshine (two). No air temperature, so a live logger needs none.

What the development rows say, deciding nothing ([`dev_inputs.json`](ml-combined/v3/dev_inputs.json), mean
within-place Spearman correlation with the log10 count over places with 15 or more rows):

- Rain and exposure carry most of a day's signal: 48-hour rain 0.35, exposure 0.34.
- Level carries some: the highest reading in 48 hours 0.22, the 48-hour change 0.22, the level now 0.19. Level adds
  about +0.013 to the order (R0 to R1).
- Sunshine on its own correlates −0.28, but it adds almost nothing once rain is in (R0 to R2, +0.001): sunny days
  are dry days.
- Air temperature: −0.01.
- Taking the own record out of the trees (R5) helps the order by +0.013 over R3 and costs 0.005 of Brier. Inferred,
  not tested: inside the trees, the slowly moving own-record figures compete with the day's inputs for splits.
- At the 20 bathing waters, production orders days better than every variant (0.436 against 0.351 for R5, 1,003
  rows). Production was fitted on bathing-water samples, so this is close to in-sample for production. The read is
  at monitoring points, where it is not.

## Freeze

`v3.py freeze` ran at 15:55:51 UTC on 15 December 2026, on all 11,414 development rows
([`freeze.json`](ml-combined/v3/freeze.json)).

| File | SHA-256 |
|---|---|
| `scripts/ml_combined/ml_combined_v3.py` | `7dd909f888768cf0bbc9330bd7e8319c58865cb302b2508d8342b15d2e82741d` |
| `data/processed/ml_combined_v3.model.json` | `aa38ba4a079c40931f884eb5f819448cdabce4deced76788d541588e85e620e9` |

- The exported trees give scikit-learn's prediction on every fit row (largest difference 0.0).
- Pooled figures: 46.8% over 900, mean log10 count 2.972.
- Residual spread σ (log10 units, out-of-fold): no earlier result 0.633, 1 to 9 0.538, 10 to 29 0.505, 30 or
  more 0.502.
- Level is missing on 19.6% of fit rows (no archive series or no usual range at the gauge, or a gap); the trees
  route a missing level as they learned.
- The file carries each of the 20 river bathing waters' own-record state (results to 6 September 2026), its gauge
  and its usual range, for a live logger.

**Datum check** ([`datum_check.json`](ml-combined/v3/datum_check.json)): at 8 bathing-water gauges, the archive's
15-minute level equals the live feed's reading at every one of 2,370 to 2,933 shared quarter-hours over the last 27
days (largest difference 0.0 m). So the index the model learned from the archive is the one a live build reads.

**Inputs fetched, sized first** ([`size.json`](ml-combined/v3/size.json), [`fetch_log.jsonl`](ml-combined/v3/fetch_log.jsonl)):

- EA flood-monitoring: a station list, 188 stage scales and 8 recent-reading requests for the datum check. EA
  Hydrology: a station list, 600 gauge-seasons of 15-minute level (27 April to 30 September; one request in flight,
  961 s) and 8 requests for the datum check. Every request answered 200.
- Open-Meteo archive (`best_match`): 651 cell-years of hourly shortwave radiation and air temperature, 71 requests
  (up to 10 cells, one year each), 1,458 weighted calls against 1,460.1 sized before the run, inside the day's spare
  calls.
- Both include the held-back half's gauges and cells. Neither is an outcome.

## The statement for the read

Written and pushed after the freeze above and before any held-back row was built. The held-back half's results
have not been opened.

**Rows.** The held-back half of the unseen set ([amendment 1 of the v2-live unseen record](ML-COMBINED-V2-LIVE-UNSEEN-2026-12.md#amendment-1-before-any-row-is-built-half-the-set-is-held-back),
`docs/ml-combined/v2-live-unseen/split.csv`): 2,545 kept summer rows at 125 EA river monitoring points in 44 river
systems, 2012-26, 59 points with 15 or more rows, the six swimming places among them (79 rows). Built by `v3.py build`
with `build_rows.py points` unchanged, both spans, in a scratch root and rain cache that rebuild the v2-live half's
rows to within 3e-14 ([`check_build.json`](ml-combined/v3/check_build.json)). A row whose rain window is incomplete is
dropped and counted, as before.

**Own record.** From the built held-back rows at the same point, at least 7 local days earlier, from 2012 on, as the
v2-live unseen read did. Results enter only as inputs; nothing is refitted.

**Models, all frozen:**

- **v3**: `data/processed/ml_combined_v3.model.json`, SHA-256 `aa38ba4a…`, through `scripts/ml_combined/v3.py read`
  (the numpy tree walk, the usual level and σ by band).
- **Production as deployed**: `data/processed/ecoli_model.json`, SHA-256 `7daf7c8e…`, rebuilt at lead 0 on the same
  rain by `scripts/river_unseen/read.py production_deployed`, as the v2-live unseen read.
- **v2-live**: `data/processed/ml_combined_v2_live.model.json`, SHA-256 `9e343339…`, as the v2-live unseen read.

**Conditions, defined exactly as in the v2-live unseen read so the results compare.** Each is v3 minus the reference.

| | Figure | Reference | Passes when |
|---|---|---|---|
| **C1** | Brier for over 900 | production | the 95% interval is wholly below 0 |
| **C2** | Brier with each model's chances moved by one logit constant until their mean equals the share over 900 in the scored rows | production | wholly below 0 |
| **C3** | Mean over points with 15 or more scored rows of the Spearman correlation between the chance and log10 E. coli | production | wholly above 0 |
| **C3v** | As C3 | v2-live | wholly above 0 |

Beside them, deciding nothing: C1 and C2 against v2-live.

**Interval.** 2,000 resamples of river-system seasons with replacement, seed 20261115, the code of the v2-live unseen
read (`river_read.block_draws` and the same `rho_interval`).

**Gate.** 300 or more scored rows at 10 or more points after drops, and 10 or more points with 15 or more rows. Below
it, the read reports counts only.

**One read.** `v3.py read` refuses unless this statement, the model, its freeze record, the scripts and the build
record are committed, unchanged and on origin, and the model files are at their hashes. It refuses a second run.
Nothing is refitted and nothing is read again.

**Reported, deciding nothing:** 2012-22 and 2023-26 apart; systems with and without a seen place; rows by
earlier-result band; rows with and without a level; the six swimming places; by region; each model's mean chance
against the share over 900.

## What each outcome means, fixed now

Public swimming guidance keeps its full evidence bar. This read is at monitoring points, not bathing waters. Nothing a
swimmer sees changes on any outcome.

- **C3 passes:** v3 orders the days of river places it never saw better than production. That is the kind of
  evidence the "higher or lower than usual here" sentence at river spots rests on ([decided 17 November
  2026](RIVER-ORDER-LINE-PROPOSAL-2026-11.md), built in #709 from production's chance). Next: a 2027 shadow of v3 beside v2-live at the 20 river bathing
  waters (off, behind `DIPCAST_ML_V3_SHADOW`), and a proposal for Ethan to make that sentence from v3 from 1 May 2027,
  with cut-points frozen before then. The chance shown, the level and the colour stay production's.
- **C3 fails, C3v passes:** v3 orders days better than v2-live but is not shown better than production. Next: the
  same shadow beside v2-live (the 2027 read can then compare the two at bathing waters); no proposal for the sentence.
- **C3 and C3v fail:** level and sunshine did not order unseen days better. The record says so and names where it
  failed. Next deliverable: a diagnosis of the within-place ceiling (how much of a day's spread is sampling and lab
  noise, from same-day repeat samples where the archive holds them), and an archive of v3 as a ranking model with
  what would reopen it (a better day signal at the point itself, such as turbidity or flow at the point).
- **C1 and C2**, whatever C3 does: as in the v2-live read, a pass says v3's chance beats production's at unseen
  monitoring points beyond the average level. It changes nothing on the site.

An interval that includes zero is not evidence that two models are equal.

## Limits, stated now

- Monitoring points, not swimming places; most rows are planned investigations, placed where pollution is
  suspected.
- 1,435 of the 2,545 rows (56%, 59 of the 125 points) share a river system with a place an earlier read saw
  (RIVER-UNSEEN's points or the 20 river bathing waters), the v2-live unseen read's "seen place". Some of those
  places are in v3's fit, so some days' weather and level were in the fit at another point.
- Level is the nearest gauge's, up to 15 km away and on another river at 44 of the 125 points; 16 of the 125 have no
  archive series or no usual range there, and their rows get a missing level.
- The usual range is today's stage scale applied to readings back to 2012; a gauge whose datum moved since then
  would give a shifted index. Not checked per gauge.
- Weather is reanalysis at a 0.1 degree cell; live it would be the forecast model's recent hours.
- The development choice used the v2-live half, whose systems neighbour some held-back ones. The choice rule was
  fixed before the run, and the held-back half was not opened.

## Steps

1. This statement, the frozen model and `freeze.json` are committed and pushed.
2. `v3.py build` (refuses unless step 1 is on origin): the held-back rows, counts and hashes only, into the sealed
   store; `build.json` is committed and pushed.
3. `v3.py read`, once: `result.json` and a line in `reads.jsonl`, whatever the result.

**Isolation.** Scratch `DIPCAST_ROOT` (a clone of the v2-live root), `DIPCAST_STATE` (empty before and after),
`DIPCAST_CACHE` (clones of the v2-live unseen rain cache, the 795 files that build used) and a separate clone of both
rain caches for the wet weeks. Shared inputs fingerprinted before any fetch
([`fingerprint_before.json`](ml-combined/v3/fingerprint_before.json)) and after.

## Result, 15 December 2026: C1 and C2 pass, C3 and C3v fail

Read once at 16:01 UTC on commit `9bc3d218` ([`result.json`](ml-combined/v3/result.json),
[`reads.jsonl`](ml-combined/v3/reads.jsonl)). Built rows: 2,518 at 125 points in 44 river systems (123
system-seasons). 27 rows dropped at the build: 24 for an incomplete rain window, 3 with no exposure figure; none
after it. 50.8% of results were over 900. The gate is met: 59 points with 15 or more rows. Fingerprints after the read match
those before, except the two held-back row files the build wrote
([`fingerprint_after.json`](ml-combined/v3/fingerprint_after.json)); the scratch state stayed empty.

| | v3 | Production | v2-live | v3 minus production (95% interval) | | v3 minus v2-live (95% interval) | |
|---|---|---|---|---|---|---|---|
| C1, Brier | 0.171 | 0.306 | 0.165 | −0.134 (−0.169 to −0.096) | **passes** | +0.006 (+0.001 to +0.012) | reported |
| C2, level matched | 0.171 | 0.250 | 0.164 | −0.079 (−0.098 to −0.064) | **passes** | +0.007 (+0.002 to +0.012) | reported |
| C3 and C3v, order within a point (59 points) | 0.413 | 0.383 | 0.396 | +0.029 (−0.016 to +0.067) | **fails** | +0.017 (−0.004 to +0.053) | **fails** |

Mean chance: v3 51.6%, production 24.5%, v2-live 49.3%, against 50.8% over 900.

**By the map: C3 and C3v fail. v3 is not shown to order a place's days better than production or v2-live. No
shadow. Nothing a swimmer sees changes.**

What is established:

- **The chance.** v3's chance beats production's at unseen monitoring points, beyond the average level (C1, C2).
  v2-live did the same on the other half. Both get it from the place's own record, which v3 uses as its usual level.
- **The order.** v3's mean within-place correlation is 0.029 above production's. That is the size development showed
  (+0.031), but with 44 river systems the interval runs from −0.016 to +0.067. This read cannot tell it from zero.
  It does not show the two equal either.
- **Against v2-live as a chance**, v3 is slightly worse: Brier +0.006 (+0.001 to +0.012). Development showed the same
  cost (+0.005) for taking the own record out of the trees.

Reported, deciding nothing. Order is the mean within-point correlation, v3 / production / v2-live; Brier is v3
minus production.

- **By years:** 2012-22, order 0.381 / 0.396 / 0.377 (30 points with 15 or more rows in those years), Brier −0.136;
  2023-26, order 0.411 / 0.376 / 0.399 (36 points), Brier −0.133. The order gain is in the recent years only.
- **With a level reading:** 2,158 rows, order 0.425 / 0.380 / 0.405 (47 points). With none: 360 rows, 0.472 /
  0.498 / 0.465 (12 points). Inferred, not tested: v3's gain in order comes where it has a level.
- **By system:** a system with no seen place, order 0.364 / 0.347 / 0.360, Brier −0.142 (1,110 rows); one shared
  with a seen place, 0.451 / 0.412 / 0.424, Brier −0.128 (1,408 rows).
- **By earlier results at the point** (Brier): none, +0.030 (148 rows, v3 worse); 1 to 9, −0.087 (714); 10 to 29,
  −0.137 (955); 30 or more, −0.215 (701).
- **The six swimming places** (79 rows, 20.3% over 900): v3's mean chance 43%, production 24%, v2-live 32%. Brier
  v3 minus production +0.072, minus v2-live +0.024: v3 is worse than both there. Order at the 2 places with 15 or
  more rows: 0.586 / 0.623 / 0.485. Few rows.
- **By region:** Brier better than production in all six regions (Midlands, 15 rows, by 0.001). Order better than
  production in the South West (0.431 against 0.360, 28 points) and North West (0.413 against 0.401, 17 points);
  worse in the North East (0.394 against 0.446, 9 points) and Anglian (0.161 against 0.177, 3 points).

What it means:

- **For the site: nothing changes.** Production keeps the chance, the level and the "higher or lower than usual
  here" sentence. v2-live's 2027 shadow carries on unchanged.
- **For the question.** Three reads now put every model's order of days within a river place at about 0.35 to 0.41.
  Level and sunshine moved v3's figure up by about 0.03, in development and in this read, which is too small to
  separate from chance with 44 river systems. Where swimmers are (the six swimming places here; the 20 bathing
  waters in development, 0.436 for production against 0.351), production orders days as well or better.
- **Why not a shadow.** The statement gives none on this outcome. There is also a reason in the data: a 2027 shadow
  would be read at bathing waters, where development already showed production ordering days better than v3.

**A first look after the read (development, seen rows, deciding nothing):** is the order limited by noise in the
samples themselves? On RIVER-UNSEEN's 2012-22 rows, 288 results fall in 59 same-day groups at 8 points (201 at one
point). Within a day they vary by 0.046 (log10 units squared), against 0.31 within a place. Those repeats are up to
23 hours apart, so the figure is an upper bound on sampling and lab noise. If it held generally, noise alone would
allow a within-place correlation far above 0.41. Eight points, mostly one, cannot show that.

**Next deliverable** (owner: Claude, research sessions; by 31 January 2027):

1. The ceiling diagnosis the statement named, on seen rows: how much of a place's day-to-day spread is noise. It
   needs same-day repeats at more points than the 8 above, so it starts with an inventory of repeats across the EA
   archive.
2. v3 is archived as a ranking model. It reopens with a day signal measured at the point itself, such as turbidity
   or a level gauge on the same reach. A read with roughly twice as many river systems as this one would be needed
   to separate a +0.03 difference from zero, if that is its true size (inferred from this interval's width, which
   shrinks about as one over the square root of the number of systems).

The frozen model, its code and both row hashes stay in the repository so the read can be checked.

