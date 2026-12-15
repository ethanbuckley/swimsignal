# NOISE-CEILING: how much of a river place's day-to-day spread is noise, 15 December 2026

Section 3 of Ethan's plan of 15 December 2026 ("Estimating the noise ceiling"), and the next deliverable that
[ML-COMBINED-V3](ML-COMBINED-V3-2026-12.md) named. Ethan approved reading the six already-read river row files for it
in this project thread on 15 December 2026 ("Yes, read the six seen files").

**Status: development, exploratory, on rows every earlier read had seen. Not a test. Nothing on the site changes.**
No forecast, issued prediction, frozen window, shadow log or the 2027 primary evaluation is touched. The sealed
RIVER-UNSEEN sample table (`samples.parquet`, which holds the odd-winter reserve) was not opened: one copy reached
this session's container and was deleted unread. The winter reserve stays sealed.

## The question

Three reads put every model's order of days within a river place (the mean within-place Spearman correlation, C3) at
about 0.35 to 0.41. **Is that because the samples are too noisy for any forecast to do much better, or because the
models are missing information?**

A measured log10 count is the day's true value plus noise: `Y = Z + e`. Even a forecast that knew `Z` exactly would
not match `Y` perfectly. How far it falls short depends on the share of a place's spread that is noise. If that share
is large, the ceiling is low and 0.41 may be near it. If it is small, there is room left.

## Answer in brief

- **Noise is a small part of the spread.** Results taken at the same point on the same day vary about their day's
  mean by 0.043 (log10 units squared; 95% interval over points 0.024 to 0.058). A place's results vary about its own
  mean by 0.30. Noise is about 14% of the spread (6% to 27% across the weightings and intervals below).
- **The ceiling is high.** By simulation, a forecast that knew each day's true value would reach a mean
  within-place Spearman of about **0.83 to 0.86**. Across every weighting, interval end and latent shape tried it
  stays between **0.70 and 0.94**. Production orders the same rows at 0.37.
- **Hindsight weather and level do not close the gap.** v3's development models were given the river level at the
  sample's own hour and rain, sunshine and temperature up to the sample's own hour, all things a morning forecast
  cannot know. They reach 0.40, +0.035 (+0.010 to +0.057) over production on the same rows.
- **The day is partly shared along the river.** Adding the same-day results at other monitoring points in the same
  river system, which no forecast can know, raises the order to 0.46, +0.094 (+0.067 to +0.115) over production.
- So the limit today is **missing information about what the river is doing that day, not noise in the samples**.
  This is the case the plan's table calls "missing environmental information or model design may be the larger
  constraint". Eight points could not show it; twenty points and two labs now support it, with the limits below.

## Data

All rows were read by earlier tests. None is held back for any future test.

| Rows | Read by | Hash (start) |
|---|---|---|
| RIVER-UNSEEN's 59 points, 2012-22 (6,322; the 288 repeats of the first look) | RIVER-UNSEEN, ML-COMBINED, v2-live, v3 | `9c532d1c` |
| The same points, 2023-26 (1,492) | ml-combined-v2, v2-live, v3 | `3fc62c45` |
| The v2-live half of the unseen set, 2012-22 and 2023-26 (561 and 2,036) | v2-live unseen read, v3 | `dc4de676`, `4205dde1` |
| The held-back half, 2012-22 and 2023-26 (2,518 in all) | v3's one read, 15 Dec 2026 | `6906dce8`, `48212932` |
| Wessex Water's river samples at three points (594), [contract](WESSEX-RIVER-SAMPLES-CONTRACT-v1.md) | [Wessex check](WESSEX-RIVER-SAMPLES-CHECK-2026-11.md) | `ff93ef2f` |

Every hash was checked against the one the earlier read recorded (`scripts/ml_combined/v3.py`,
`docs/ml-combined/v3/build.json`) before use. 12,929 EA results in all, May to September, plus Wessex Water's 594.

Two things about these rows matter for the noise figure.

1. **No EA same-minute duplicates.** When the RIVER-UNSEEN rows were built, two results at one point and one minute
   were reduced to one, the higher (`scripts/river_unseen/build_rows.py`, `one_per_point_and_time`). So the EA rows
   cannot show a pure laboratory replicate. They do not need to for the total noise: every result carries its own lab
   error, so the spread of results about their day's mean includes it. Wessex Water's file keeps its same-minute
   pairs (12), which give a separate view.
2. **The repeats lean to reactive sampling.** 59% of results in EA same-day groups are purpose `MU` (unplanned
   monitoring), against 28% of all rows. Unplanned visits are more likely on unusual days, when the river may change
   within hours. If so, the noise figure here is too high, and the ceiling too low.

## Step 1: noise from repeats

A same-day group is two or more results at one point on one local (UK) day. Everything in log10 counts per 100 ml; a
count of 0 is read as below 1.

**The first look reproduced.** On the 2012-22 file alone: 288 results in 59 groups at 8 points, 201 at one point
(`NW-88003872`), as ML-COMBINED-V3 reported. Their within-day variance, pooled over groups (sum of squared deviations
from each group's mean, divided by results minus groups) is 0.053 (0.048 to 0.076 over points). The first look's
0.046 did not state its method; 0.042 is the same sum divided by results alone, so the two agree within that choice.

**All six files.** 410 results in 81 groups at 20 points. One point still holds 201 (49%).

| Within-day variance (log10²) | Results | Points | Estimate | 95% interval, resampling points | 95% interval, resampling days |
|---|---:|---:|---:|---|---|
| All results | 410 | 20 | **0.043** | 0.024 to 0.058 | 0.030 to 0.060 |
| Each point weighted equally | 410 | 20 | 0.045 | 0.018 to 0.081 | 0.030 to 0.067 |
| Without the largest point | 209 | 19 | 0.038 | 0.018 to 0.068 | 0.024 to 0.061 |
| Wessex Water, Warleigh Weir | 53 | 1 | 0.057 | (one point) | 0.021 to 0.104 |

Resampling points is the honest interval with so few points; resampling days is narrower and shown for comparison.
1,000 draws, seed 20261215.

**Reporting limits.** No result in any EA or Wessex same-day group was censored ("<" or ">"), so the limit cannot move
these figures. The code still treats limits three ways (the limit taken as the value, censored pairs dropped, and
censored maximum likelihood, where a censored difference counts as an interval); all three give the same numbers
here. Across all 180 places, 1.0% of results are below a lower limit and 0.3% above an upper one; the simulation
reproduces those shares.

### Repeat types

The plan asked to separate lab replicates, near-simultaneous samples and samples hours apart. Here each pair is two
consecutive results in a group, typed by the time between them. For a pair around one true value, half the mean
squared difference estimates the noise variance.

| Type | Source | Pairs | Points | All | Equal by point | Without the largest point |
|---|---|---:|---:|---:|---:|---:|
| Same minute (lab or field duplicate) | Wessex | 12 | 1 | 0.071 (0.008 to 0.180, days) | | |
| 1 to 60 minutes | EA | 101 | 12 | 0.010 (0.005 to 0.029) | 0.022 (0.008 to 0.035) | 0.015 (0.006 to 0.036) |
| 1 to 60 minutes | Wessex | 7 | 1 | 0.085 (0.014 to 0.162, days) | | |
| 1 to 6 hours | EA | 227 | 9 | 0.031 (0.026 to 0.062) | 0.048 (0.018 to 0.075) | 0.041 (0.023 to 0.084) |
| 1 to 6 hours | Wessex | 10 | 1 | 0.015 (0.005 to 0.025, days) | | |
| Over 6 hours | EA | 1 | 1 | too few | | |

Intervals resample points for EA and days for Wessex (one point). What this shows:

- EA results within the hour agree closely (about 0.01 to 0.02); results hours apart differ more (about 0.03 to
  0.05). Consecutive pairs (0.026 over all EA pairs) give less than the group spread (0.043), which also means later
  results in a day drift from earlier ones. Part of the within-day spread is the river changing within the day.
- Wessex's same-minute and within-hour pairs vary more than EA's (0.07 to 0.09), on few pairs with wide intervals.
- **For a forecast of the day, the within-day spread is the noise that matters.** A forecast names one figure for a
  day; changes within the day, sampling and lab error all move a result away from it and none can be forecast at
  that resolution. So the simulation below uses the within-day variance from the table above, not the smaller
  within-hour figure.

## Step 2: the spread within a place

At the 180 EA places with 15 or more results (12,422 results), each place's variance about its own mean, by censored
maximum likelihood: weighted by rows 0.30, median 0.24. The first look's "0.31 within a place" was on the 2012-22 file
(0.33 here).

## Step 3: the Spearman ceiling, by simulation

For each of the 180 places, with its own number of rows and its own spread:

1. draw true values `Z` with variance (the place's variance minus the noise variance);
2. add noise, `Y = Z + e`;
3. censor `Y` at the place's own shares below and above the limits;
4. take the Spearman correlation of `Z` with `Y`, as a perfect forecast would score;
5. average over places, as C3 does.

Two shapes for `Z`: Normal, and each place's own standardised results resampled and rescaled ("own shape", which keeps
skew and outliers). 400 simulations each; the simulation spread is about ±0.01 and is not the uncertainty that matters.
The uncertainty that matters is in the noise estimate, so the table runs the simulation at each interval end.

| Noise variance used | Noise share | Ceiling, Normal | Ceiling, own shape |
|---|---:|---:|---:|
| EA within-day, all results: **0.043** | 14% | **0.86** | **0.83** |
| lower and upper 95% over points: 0.024, 0.058 | 8%, 19% | 0.92, 0.81 | 0.89, 0.78 |
| EA, each point weighted equally: 0.045 | 15% | 0.86 | 0.82 |
| lower and upper 95% over points: 0.018, 0.081 | 6%, 27% | 0.94, 0.73 | 0.91, **0.70** |
| EA, without the largest point: 0.038 | 13% | 0.88 | 0.84 |
| Wessex within-day: 0.057 (applied to the EA places) | 19% | 0.82 | 0.78 |

The plan's closed-form Pearson ceiling, √(1 − noise share), gives 0.93 at the main estimate. The simulated Spearman
ceiling is lower because places differ in spread (noise is a larger share where a place varies little), most places
have 15 to 60 rows, and Spearman is computed per place.

For reading other figures against this ceiling (`docs/noise-ceiling/implied.json`): with the main noise, a forecast
whose correlation with the true day value is r scores about this Spearman.

| r with the true value | 0.40 | 0.45 | 0.50 | 0.55 | 0.60 | 0.70 | 0.80 | 1.00 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Mean within-place Spearman (Normal / own shape) | 0.33 / 0.31 | 0.37 / 0.35 | 0.42 / 0.39 | 0.46 / 0.43 | 0.50 / 0.47 | 0.59 / 0.55 | 0.68 / 0.63 | 0.86 / 0.83 |

So production's 0.37 corresponds to a correlation of about 0.44 to 0.47 with the true day value, and +0.05 in C3 is
roughly +0.06 in that correlation. Most of the true day-to-day variation is still unexplained.

## Step 4: an operational ceiling, with hindsight

The plan asked for a development-only model given information a forecast cannot have. v3's development run
(`scripts/ml_combined/v3.py dev`, out-of-fold, five folds of whole river systems) already was one: its level is the
archive (quality-checked) reading at the sample's own hour, and its rain, sunshine and temperature run to the sample's
own hour from reanalysis. A morning forecast has none of these. `scripts/noise_ceiling/hindsight.py` reuses those
out-of-fold figures and adds one input no forecast can know: **the same-day results at other monitoring points in
the same river system**, each taken as its deviation from that point's mean on other days. It is combined with the
model in the same kind of system folds (three coefficients, fitted within place).

10,411 river rows at 121 places with 15 or more rows. The bench's 1,003 bathing-water rows are left out: their row file
was not in this session. Intervals: 1,000 resamples of river-system seasons, seed 20261215.

| Model | Mean within-place Spearman, all rows | Rows with a same-day neighbour (5,889; 89 places) |
|---|---:|---:|
| Production as deployed | 0.366 | 0.361 |
| v2-live | 0.366 | 0.339 |
| R0: v2-live's inputs, deviation target | 0.381 | 0.353 |
| R1: + level at the sample's hour | 0.402 | 0.375 |
| R4: + level, sunshine, air temperature (all hindsight) | 0.402 | 0.374 |
| R5: v3 as frozen | 0.417 | 0.395 |
| Same-day results elsewhere on the river, alone | 0.410 | 0.441 |
| **R4 + same-day results elsewhere on the river** | **0.460** | **0.459** |

- R4 minus production: +0.035 (+0.010 to +0.057), all rows; +0.013 (−0.014 to +0.047) where a neighbour exists.
- R4 with neighbours minus production: +0.094 (+0.067 to +0.115), all rows; +0.098 (+0.070 to +0.130).

These are development figures on rows seen many times, and the neighbour input is an outcome, so the 0.46 is an upper
reference, not a model anyone could run.

## What it means

| Plan's outcome | Here |
|---|---|
| Ceiling around 0.55: production may be near the limit | Not supported: the lowest ceiling in any sensitivity is 0.70 |
| Ceiling around 0.70: meaningful headroom | The pessimistic end |
| Ceiling above 0.85: missing information or model design is the larger constraint | **The central estimate (0.83 to 0.86)** |
| Too uncertain to estimate | Wide, but every version leaves at least 0.33 between production and the ceiling |

1. **We are not fighting an inherently noisy measurement.** A perfect day forecast would order a place's days at
   about 0.85. Production is at 0.37 and the best hindsight model here at 0.46.
2. **Better weather forecasts alone will not reach +0.05.** With the rain, level, sunshine and temperature that were
   actually observed up to the sample's hour, the order rose by +0.035 (+0.010 to +0.057). A forecast can only have
   less than that.
3. **There is a river-wide day signal the inputs miss.** Knowing what other points on the river measured that day
   adds about +0.06 on top of all the hindsight weather and level. Rain and level do not capture it; something that
   moves along the river does. Pollution transport and observed discharge timing are candidates for it.
4. **Most of the gap is local and still unexplained.** Even with neighbours, the order is 0.46 against a ceiling near
   0.85. Something at or near each point changes from day to day and is not measured by any input here.

### Reassessing the +0.05 target

Ethan now targets +0.05 or more in within-place order. The noise ceiling leaves plenty of room for it: +0.05 asks the
forecast's correlation with the true day value to rise by about 0.06 (from 0.44 to 0.50, or 0.47 to 0.53, by shape). But the hindsight read says
where it cannot come from: inputs of the kind already used (rain, level, sunshine, temperature), even observed exactly,
gave +0.035. A +0.05 gain needs new information about the river on the day. The same-day-neighbour reference shows
that such information exists and is worth up to about +0.06 beyond R4 on these rows.

Detecting +0.05 also needs enough systems. v3's read had 44 river systems and an interval of ±0.04 around its
difference. At that width a true +0.05 would exclude zero only about 60% of the time; about 65 systems would give an
80% chance (inferred from that interval, assuming it shrinks as one over the square root of the number of systems).

### Recommended next experiment

**Observed discharge timing, scored against the same-day-neighbour reference.** In development, on these seen rows
and folds, add to R4 the upstream discharge features of the transport plan (Ethan's list: predicted spill history,
observed spill history, travel-time-adjusted observed history, the same with flow-dependent dilution, regime
interactions), for 2020-23 where discharge records exist. Report each one's gain over R4 **as a share of the
neighbour gain** (0.402 to 0.460 on all rows here; recompute on the 2020-23 rows). A feature that recovers a large
share of that is a candidate for a frozen test; one that recovers none tells us the shared signal is not discharge.
Then repeat with only what a forecast could know at issue, as the plan's step "identify discharge-arrival days
prospectively" requires.

Second, cheaper and parallel: **which points' days move together.** The neighbour gain is not equal across rivers.
Splitting it by distance and direction along the river (upstream against downstream neighbour, by travel time) is a
direct, outcome-only test of the transport hypothesis before any model is built. It uses rows already read.

Lower priority than the plan expected: **new repeat sampling.** The noise is not the binding constraint, so a paid or
partnership repeat-sampling study (plan section 5, item 8) would refine a figure that does not change the decision. Its
main use would be to firm up the pessimistic end (one point holds half the EA repeats, and they lean to reactive days).

## Limits

- 20 EA points and one Wessex point have same-day repeats; one EA point holds 49% of them. These are monitoring
  points, not swimming places.
- The repeats lean to unplanned visits (59% against 28%), which probably makes the noise figure too high.
- Noise is taken as the same at every place and every level of count. A place with more noise than average has a lower
  ceiling than shown.
- The latent shapes (Normal and each place's own) are assumptions; they move the ceiling by about 0.03.
- All figures are development on seen rows. Nothing here is a test, and nothing here may be reported as one.
- Wessex Water's lab method is not stated in the layer.

## Reproduce

```
# the six row files from swimsignal-private/river-unseen (hashes checked by the scripts), never samples.parquet
python scripts/noise_ceiling/noise_ceiling.py run docs/noise-ceiling/noise.json <the six row files>
python scripts/noise_ceiling/implied.py docs/noise-ceiling/noise.json docs/noise-ceiling/implied.json <the six row files>
python scripts/noise_ceiling/hindsight.py <ml-v3 scratch>/dev_oof.parquet <swimsignal-private/river-unseen> docs/noise-ceiling/hindsight.json
```

`noise.json` holds every estimate and simulation above, including the plan's sensitivity table on these places
(noise share 10% to 80%), and per-place spread, row counts and limit shares (no individual result). `hindsight.json`
records the SHA-256 of `dev_oof.parquet` (`v3.py dev`'s output of 15 December 2026). Run on 15 December 2026 in a
cloud session from copies of the files; nothing was written to the main checkout, the private folder or any cache.

Contains Environment Agency information © Environment Agency and database right, Open Government Licence v3.0.
Contains Wessex Water data, CC BY 4.0.
