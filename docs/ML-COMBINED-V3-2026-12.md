# ml-combined-v3: telling one day from another at a river place, 15 December 2026

Ethan approved this in chat on 15 December 2026 ("Yes, build v3" to "Start ML v3 now, with the held-back results as
its one test?"). Nothing on the site changes. No forecast, issued prediction, frozen window or the 2027 primary
evaluation is touched.

**Status: development plan, written before any development run.** The statement for the one read (model hash, gate,
conditions, comparators, interval, outcomes) is added below before any held-back row is built, and pushed. The
held-back half's results have not been opened.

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

<!-- development result, choice, freeze and the statement follow -->
