# A size for winter river E. coli: the statement

Written 14 December 2026 against main `3a180a93`. Pushed **before the refit is fitted, before any reserve row is built and before any
reserve result is loaded**. Project ID: RIVER-WINTER-SIZE. Owner: the research sessions. It is step 7 of the
year-round plan (#961). Ethan approved the test on 14 December 2026 ("go with all your recommendations", relayed),
with two conditions: a pass at points with overflows upstream, and a stated check of how a band would read at
bathing waters. It uses the reserve that [RIVER-WINTER-READ](RIVER-WINTER-READ-2026-11.md) kept sealed for "a frozen
change to the winter figure", and changes none of that record's rules, results or files.

Nothing above the results line changes after a result is seen. A change is a dated amendment with both versions kept.
**Nothing on the site changes from this test, whatever the result.** Whether a winter band is ever shown is Ethan's
decision, after the result.

## Why

- From October to April a river place shows one E. coli word for today: higher, lower or about usual for the time
  of year (`DIPCAST_RIVER_WINTER_LINE`, on since 25 November). It gives an order, not a size. The summer band (low,
  moderate, high, very high: a chance under 10%, 10 to 25%, 25 to 50%, 50% or more of a sample over 900 per 100 ml,
  `levels.js` `ECOLI_CUTS`) is hidden out of season.
- The winter read found the order holds in winter but the size does not: at the read half's monitoring points,
  production's mean chance was 35.5% where 48.3% of results were over 900. A band made from production would read
  too low there.
- A refit on winter rows could fix the size. It needs testing on winters it was not fitted on. The reserve holds
  six such winters.

## The question

**At river monitoring points with overflows upstream, does a refit of the river E. coli chance, fitted on the even
winters only, give a chance of a sample over 900 that matches the share of odd-winter samples over 900, well enough
for the summer band's four words to mean what they say?**

## What kind of evidence this is

Confirmation for the size at these points, if the conditions pass: the refit is frozen before any reserve row is
built, and no script has loaded a reserve result. `scripts/river_winter/winter_read.py` refuses the reserve
(`load_half`). The counts below read every column except the result.

Its limits, stated now:

- **These are monitoring points, not swim spots.** EA monitoring points read higher than bathing waters (the winter
  read's figures above; the summer gap is measured below). A size that holds here may read high at a swim spot. The
  bathing-water check below is there for this.
- **The same places, other winters.** 37 of the reserve's 41 points also have read-half rows. A pass shows the size
  holds across winters at these places. It says little about other rivers.
- **Few independent rivers.** 20 river systems; four of them hold 2,191 of the 2,561 rows. Winters 2013 and 2015
  hold 1,857.
- **Lead 0 and reanalysis rain** (ERA5-Land), as in the winter read. The site's rain is a forecast.
- **Written knowing** the read half's results, including the level figures above.
- **The reserve is spent** for this question by this read. Its rows at points with no overflow upstream (1,028 rows at
  13 points) are not loaded and stay sealed, for a rain-only word.

## Rows

From the sealed table `swimsignal-private/river-unseen/samples.parquet`, SHA-256
`95ca8c9f5e371ff0dd99defaa542a2a1a869b75910fa7900f4293054669cae9b`, the winter read's mask unchanged: river water,
purposes MS, MP, MU, MN, PI or PN, October to April, calendar years 2012 to 2022, at RIVER-UNSEEN's kept points
(`docs/river-unseen/points.csv`, `kept_point`: all have a monitored overflow upstream). Winter W is the year of its
January.

| Half | Winters | Rows | Points | With 15 or more rows | River systems | System-winters |
|---|---|---|---|---|---|---|
| Read: fits the refit | 2012, 2014, 2016, 2018, 2020, 2022 | 2,855 (2,754 built) | 39 | 28 | 18 | 50 |
| Reserve: scores it once | 2013, 2015, 2017, 2019, 2021, 2023 | 2,561 | 41 | 27 | 20 | 50 |

Reserve rows by winter: 2013 910, 2015 947, 2017 262, 2019 256, 2021 90, 2023 96 (October to December 2022 only). By
region: South West 1,215, Anglian 667, North West 649, Southern 30. Every month from October to April has 319 to 411
rows.

**Correction to the plan (#961, step 7).** The plan said "about 1,540 rows". That was wrong: I took the 1,028 rows at
points with no overflow upstream away from 2,561, but they were never in it. The reserve at points with overflows
upstream is 2,561 rows at 41 points.

Both halves are built with the winter read's builder, unchanged (`winter_read.build_set`: calendar-day steps, ERA5-Land
rain at the point's cell, the lead-0 hindcast through the committed spill model). The reserve has no row before
2012-10-01, so the winter read's `FIRST_DAY` rule removes none.

The read half's rows are rebuilt first. **They must match the winter read's file byte for byte**
(`winter_rows_kept.parquet`, SHA-256 `6b8e0af34fc5e94f67e7742698edc5c6430a1ef25d62f53a6c6de98519eafae4`). If they do
not, nothing is fitted and the difference is recorded as an amendment before anything else.

## The refit, frozen before the reserve is built

- **Form:** production's river form. A logistic regression of "result over 900" on the log rain in the last 48 hours
  and 24 hours, the upstream exposure's log-odds and the two day-of-year terms (`lrain48`, `lrain24`, `logit_risk`,
  `doy_sin`, `doy_cos`). No lake terms, no soil moisture.
- **Fit:** `dipcast.model.ecoli.fit` with `C = 1.0`, the routine and setting that made `ecoli_model.json`, on all
  2,754 read-half rows. Nothing is tuned, selected or compared on the read half to choose it.
- **The usual rates** the conditions compare it with, from the same rows: the read half's share over 900 (1,330 of
  2,754, 0.4829, from the winter read's record), and its share over 900 in each calendar month.
- **Saved** as `docs/river-winter-size/winter_refit.json` with the usual rates inside it. Its SHA-256 is written into
  this statement in the commit that adds it, which is pushed before `build-reserve` runs. The script refuses to build
  the reserve unless that file, this statement and the scripts are committed and the hash matches.
- **Frozen, 14 December 2026:** `docs/river-winter-size/winter_refit.json`, SHA-256
  `464df783e07e6b375deccd01d66c3d4ba3a62b9a17932edf552d7326feae0c78`, fitted on the rebuilt read half `b2d76141…`
  (amendment 1). Pushed before `build-reserve` ran.

## Conditions, all four needed for a pass

On the reserve rows built at points with overflows upstream, every row counted. Seed 20261214. Intervals: 2,000
resamples of river-system winters drawn with replacement, the winter read's method; a drawn system-winter brings
every row of that system in that winter.

1. **Better than the usual rate.** The refit's Brier score minus the Brier score of the read half's share over 900
   (0.4829 on every row). Pass: the 95% interval lies wholly below zero.
2. **Better than the usual rate for the month.** The refit's Brier score minus that of the read half's share over 900
   for the row's calendar month. Pass: the 95% interval lies wholly below zero. Without this, a band could be telling
   a reader only what month it is.
3. **The right size on average.** The refit's mean chance minus the share of reserve results over 900. Pass: the 95%
   interval lies wholly between −0.075 and +0.075. The margin is half the width of the moderate band (10% to 25%).
4. **Each band means what it says.** The reserve rows are put in the summer bands by the refit's chance. In each band
   holding 100 rows or more, the share of results over 900 lies inside the band's range widened by 5 points each
   side: low 0 to 15%, moderate 5 to 30%, high 20 to 55%, very high 45 to 100%. This condition is on the shares
   themselves; their intervals are reported. A band with fewer than 100 rows is reported and not judged.

**Not run** if fewer than 1,500 reserve rows are built or they sit in fewer than 10 river systems. The reserve is not
opened again to make up numbers.

## Reported, deciding nothing

- Production as deployed (`ecoli_model.json`, SHA-256 `7daf7c8e…`) on the same rows: Brier score, mean chance, rows
  and share over 900 in each band.
- The refit's calibration slope and intercept (a logistic regression of the result on the refit's log-odds), with
  intervals.
- Order: the mean within-point Spearman correlation at points with 15 or more rows, raw and with month means removed,
  for the refit and production, and the refit less production. The winter read's metric.
- The four conditions by month group (October and November; December to February; March and April), by era (winters
  2013 and 2015; 2017 to 2023), and with each river system left out in turn.
- The refit's coefficients beside production's.

## The bathing-water check

Stated now and reported with the result. It decides no pass. Any proposal to show a winter band must carry it.

1. **What a swimmer would read.** The frozen refit on every October to April day from 1 February 2023 to 11 November
   2026 at the 69 river places with winter cut-points (`data/processed/river_usual_winter.v1.json`). The inputs are
   the site's: `scripts/river_usual_winter.py hindcast` with the Open-Meteo archive rain already on disk
   (`dipcast-scratch/river-usual/cache`), no request. For each place and overall: the share of days in each band,
   and the same for production. No result is read. The refit is fitted on ERA5-Land rain and this runs on Open-Meteo
   rain; the difference is reported as a limit, not corrected.
2. **The monitoring-point gap, in summer.** From rows already read (RIVER-UNSEEN's held-out summer rows,
   `swimsignal-private/river-unseen/heldout_rows_era5land.parquet`, read 16 November): production's mean chance
   against the share over 900. Production was fitted on bathing-water samples, and a logistic fit's mean chance equals
   the share over 900 in the rows it was fitted on. So in summer the gap at monitoring points is a measure of how much
   higher they read than bathing waters. Then item 1 is repeated with the refit's log-odds lowered by that gap
   (the log-odds of the share less the log-odds of the mean chance). This assumes winter keeps the summer gap. It is
   an assumption, and the report says so.
3. **Bathing waters sampled this winter.** The Environment Agency samples three river bathing waters this winter
   (Friars Meadow, Sheep's Green and Salisbury; 23 rows to 3 December). By 31 May 2027 the refit's chance is set
   against their October to April results, with the inputs the builds logged. Too few rows to test anything; it is
   reported as counts. Owner: the research sessions.

## What each outcome leads to

- **All four pass.** The refit gives a size at monitoring points with overflows upstream. A proposal goes to Ethan
  with the bathing-water check beside it: per place, how many winter days would read each band, with and without the
  summer gap. If the two disagree by a band or more on most days at most places, the proposal says so plainly: a band
  sized at monitoring points would read high at swim spots, and showing one waits for check 3 or other winter samples
  at swim spots. Nothing is shown until Ethan decides.
- **Conditions 1 and 2 pass, 3 or 4 fails.** The refit beats the usual rates but its size does not hold from one set
  of winters to the other. No band is proposed. The winter word stays as it is. Next: check 3 at the end of this
  winter, as a description, and the record says what a size would need (winter samples at swim spots).
- **Condition 1 or 2 fails.** A winter size from rain and spills is not supported at these points. No band. The size
  question is archived with its reason and reopens with winter samples at swim spots.
- **Not run.** Recorded with the counts. No band.

In every case the register (`docs/RESEARCH-RECOVERY-2026-10.md`, row RIVER-WINTER-SIZE) and the catalogue entry
`river-winter-size` are updated in the same PR.

## How to run

```
export DIPCAST_ROOT=<scratch copy of data/> DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch clone of the ERA5-Land cells>
export PYTHONPATH=src
python scripts/river_winter/winter_read.py build <sealed samples.parquet> <rows dir>    # read half, must match 6b8e0af3…
python scripts/river_winter/winter_size.py fit <rows dir>                               # writes docs/river-winter-size/winter_refit.json
python scripts/river_winter/winter_size.py build-reserve <sealed samples.parquet> <rows dir>
python scripts/river_winter/winter_size.py read <rows dir>
python scripts/river_winter/winter_size.py swim <winter hindcast dir> <summer held-out rows>
```

`build-reserve` refuses unless this statement, the scripts and the refit are committed and the refit's hash is named
here. `read` writes `docs/river-winter-size/result.json` and appends one line to `docs/river-winter-size/reads.jsonl`
whatever it shows; a second read is refused. `swim` reads no result from the reserve. Built rows hold results and stay
out of git, in the session's scratch folder. Shared inputs are fingerprinted before and after
(`docs/river-winter-size/shared_inputs_fingerprint.txt`).

## Amendment 1, 14 December 2026: the read half rebuilds to the same figures, not the same bytes

Written before the refit is fitted and before any reserve row is built. The rule above ("must match the winter read's
file byte for byte") stays as written; this amendment says what was found and what the test does instead.

**Found.** The read half rebuilt at 22:11 UTC gives 2,754 rows with no drops, SHA-256
`b2d7614139f871cb202a029d2e3658e3de480e4113eb0d1dbdd0791f6876951e`, not `6b8e0af3…`. The same run's rows at points
with no overflow upstream match the winter read's file byte for byte (`b340a642…`). The rebuilt rows reproduce every
figure the winter read recorded, to the fourth decimal: 1,330 results over 900 (48.29%), production's mean chance
0.3549, its Brier score 0.2187, the median count 838, and all ten within-point correlations (production 0.4853 raw and
0.4840 with month means removed; rain 0.4561 and 0.4726; exposure 0.4727 and 0.4713; the candidate and production
without season terms likewise).

**Ruled out:** the scripts (no change since the read's commit `89ba609d` except a lint commit), the spill, transport,
feature, calibration and E. coli modules (no change since), the numeric libraries (installed 13 November), the parquet
writer (the no-overflow file matches) and the frozen files (same hashes). A rebuild with RIVER-UNSEEN's own 85-cell rain
list matched neither file, so the rain cache used here (93 cells: every kept and no-overflow point's cell and every
upstream overflow's cell, 2012 to 2022, cloned from the shared cache) is the closer one.

**Not found:** the cause. Inferred: a difference in the exposure below the fourth decimal of every derived figure, from
an input in the scratch root that the winter read did not fingerprint.

**What the test does instead.** The refit is fitted on the rebuilt rows, `b2d76141…`, and `fit` refuses unless they
reproduce the winter read's recorded level figures and correlations to the fourth decimal. The reserve is built with
the same root, code and rain cache, so the fit and the score use one builder. Nothing else changes.

---

Results go below this line.

## Result, read once on 14 December 2026

Read at 22:14:56 UTC at commit `de8b834a`, logged in `docs/river-winter-size/reads.jsonl`; every figure is in
`docs/river-winter-size/result.json`. The builder took 2,561 reserve rows and built 2,560 (one sample time could not be
placed; `reserve_rows.audit.json`), at 41 points in 20 river systems, 50 system-winters. 1,232 results (48.1%) were
over 900. Reserve rows SHA-256 `c75b9ff6…`, in the session's scratch folder. The shared inputs had the same fingerprints
before and after (`shared_inputs_fingerprint.txt`).

| Condition | Result | Pass rule | Verdict |
|---|---|---|---|
| 1. Brier score, refit less the usual rate (0.4829) | −0.0483 (−0.0636 to −0.0296) | interval wholly below zero | pass |
| 2. Brier score, refit less the usual rate for the month | −0.0462 (−0.0602 to −0.0276) | interval wholly below zero | pass |
| 3. Mean chance less the share over 900 | −0.0355 (−0.1225 to +0.0412) | interval wholly within ±0.075 | **fail** |
| 4. Share over 900 in each band with 100 rows or more | moderate 25.5% (652 rows), high 38.2% (947), very high 73.3% (961); no row low | 5 to 30%, 20 to 55%, 45 to 100% | pass |

**Outcome, by the statement: conditions 1 and 2 pass and condition 3 fails. The refit beats the usual rates, but its
size is not shown to hold from one set of winters to the other. No band is proposed. The winter word stays as it is.**

**What is supported** (at these monitoring points, lead 0, reanalysis rain):

- The refit tells winter days apart better than a fixed rate and better than the rate for the month. Brier score 0.201,
  against 0.250 and 0.248. Production as deployed scored 0.229.
- Where it puts a day in a band, the share of results over 900 falls inside that band's range for moderate, high and
  very high. Its calibration slope is 0.98 (0.81 to 1.15): the spread of its chances is about right.
- On average it is 3.6 points low (44.6% against 48.1%), but the interval runs from 12.3 points low to 4.1 points high.

**What is not supported:**

- A size that holds wherever and whenever it is used. In winters 2013 and 2015 (1,856 rows, 39 points) the mean chance
  was 0.3 points below the share over 900. In 2017 to 2023 (704 rows, 12 points) it was 12.1 points below (37.8%
  against 49.9%). With each river system left out in turn the gap runs from 9.8 points low to 2.0 points high.
- A low band. No reserve row got a chance under 10%. At these points, in winter, a band would read moderate, high or
  very high every day.
- Anything at a swim spot.

### Reported, deciding nothing

- **Order.** The refit's within-point correlation is 0.491 raw (0.414 to 0.521) and 0.398 with month means removed
  (0.357 to 0.505). Production scores 0.517 and 0.404. Refit less production, month means removed: −0.007 (−0.026 to
  +0.034). The refit neither loses nor adds order.
- **By month.** October and November: 57.2% over 900, mean chance 53.2%. December to February: 50.9% and 46.2%. March
  and April: 33.1% and 32.0%. The Brier differences of conditions 1 and 2 are below zero in each group (point
  values; no intervals were drawn for groups).
- **Production as deployed** on the same rows: mean chance 31.2% against 48.1%. In its bands the share over 900 was
  25.9% in low (733 rows), 35.0% in moderate (651), 53.5% in high (531) and 82.2% in very high (645). A band made from
  production would understate in winter at these points.
- **The refit's weights** (standardised) against production's: 48-hour rain 0.11 (production 0.64), 24-hour rain 0.48
  (−0.09), exposure 0.62 (0.79), day-of-year terms −0.50 and −0.43 (−0.10 and 0.09). In winter the last day's rain and
  the calendar carry more of it.

### The bathing-water check (stated in advance, reported, deciding nothing)

`docs/river-winter-size/swim_check.json`. No reserve row and no winter result was read for it.

1. **What a swimmer would read.** The frozen refit at the 69 river places with winter cut-points, on 52,642 October to
   April place-days from 1 February 2023 to 11 November 2026, from the site's inputs (Open-Meteo archive rain, lead-0
   hindcast). Mean chance 45.7%. No day low; 18.6% of days moderate, 42.0% high, 39.3% very high. The band most days
   would show: high at 38 places, very high at 27, moderate at 4. Production on the same days: mean 33.4%.
2. **The summer gap at monitoring points**, from 6,322 May to September rows at 59 points read on 16 November: 48.3%
   over 900 against production's mean chance of 20.3%, a gap of 1.30 in log-odds. Production was fitted at bathing
   waters, where its mean chance equals the share it was fitted on. So in summer the monitoring points read far higher
   than the bathing waters. With the refit lowered by that gap: mean 22.2%; 27.8% of days low, 39.0% moderate, 25.2%
   high, 8.0% very high; the most common band moderate at 51 places, low at 12, high at 6.
3. **This winter's bathing-water samples:** by 31 May 2027, as the statement says.

The two versions disagree by at least one band on 92% of days, at every one of the 69 places (by two bands at most). By
the statement's rule this would have been said plainly in any proposal: a band sized at monitoring points would read
high at swim spots, if winter keeps the summer gap. With condition 3 failed there is no proposal, and this stands as the
second reason a winter band is not supported now.

### Diagnosis, after the read (development: rows now read)

The miss is a place effect, not a drift over time.

- At the 10 points sampled in both 2013 to 2015 and 2017 to 2023, the refit is 12 points low in both (−0.124 and
  −0.123).
- Each point keeps its own gap. At the 27 points with 15 or more rows in both halves, a point's gap in the reserve
  correlates 0.95 with its gap in the read half. The gaps spread widely (standard deviation 0.24 across points), and 16
  of the 27 points are off by more than 10 points.
- The average looked right in 2013 and 2015 because places the refit reads high (system S07: 11 points, 16 points high)
  balanced places it reads low (system S25: 16 to 27 points low). The later winters sample fewer places, mostly ones
  it reads low.

So a winter size from rain and spills alone is off by place, by amounts that persist. A place's own record would fix
much of it where there is one. Swim spots mostly have none in winter.

### What follows

1. **No band.** Nothing on the site changes. The winter word (on since 25 November) is unaffected: it uses the order,
   which this read does not question.
2. **The reserve's rows at points with overflows upstream are spent** for this question. The 1,028 rows at points with
   no overflow upstream stay sealed.
3. **Next deliverable** (owner: the research sessions): check 3, by 31 May 2027. It sets the refit's chance against this
   winter's results at the three river bathing waters the Environment Agency samples (Friars Meadow, Sheep's Green,
   Salisbury). It is a description of whether a swim spot reads like the points the refit reads high or the ones it
   reads low, and of whether winter keeps the summer gap between monitoring points and bathing waters. A size at a swim spot needs that place's own winter samples. A per-place winter offset could be tried on
   the 2024 and 2025 winter rows at monitoring points (development; those rows' order was read in #966).
4. The record is not archived. Three of four conditions pass. What failed is specific (the level by place), and it
   says what would settle it.
