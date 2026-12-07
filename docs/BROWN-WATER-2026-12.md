# Brown water after rain: can rain tell a swimmer when a river will run muddy?

Statement written 5 December 2026 against main `23e5be44`, and pushed **before any turbidity reading was downloaded
for the study**. Project ID: BROWN-WATER. Owner: the Claude session "research expansion" (the same session wrote
[RESEARCH-EXPANSION-2026-12.md](RESEARCH-EXPANSION-2026-12.md)). New project; it changes no other record, model,
window or the 2027 primary evaluation.

Nothing on the site changes because of this read. A pass leads to a built candidate and a proposal for Ethan.

## Why this

- Swimmers and paddlers can see when a river is brown. It is what the water is doing, and it is the first thing a
  swimmer notices after rain. Nothing on the site says it today. The site's rain word and level say rain fell; they
  do not say how long the river stays muddy afterwards.
- The Environment Agency has measured it. Its Hydrology API lists 1,737 turbidity sonde deployments in England, 1,592
  of them closed (counted 5 Dec 2026). 259 ran for a year or more, about 870 station-years at 15 or 30 minutes. Only
  the ammonium tile (#687) uses any of these sondes, and it shows turbidity only beside ammonium.
- Turbidity is not bacteria. Clear water can carry sewage bacteria; muddy water is not proof of sewage. This study
  asks about clarity alone. Any wording that follows must say so (see "Wording" below).

## What was known when this was written

- The station and measure lists (two requests, `scripts/brown_water/stage.py`, hashes in `docs/brown-water/stage.json`).
- One year of one sonde: Wharfe at Ilkley (`E05343A`), 2022, 10,579 readings, all quality "Unchecked". Daily
  medians: half the days at or under 2.0 NTU, 95% at or under 5.9; daily maxima over 25 NTU on 8 of 229 days. This
  sonde's block (13_14) is a development block, so this look touches no test row.
- No other reading, and no rain joined to any turbidity value.

## Rows

- **Deployments.** `docs/brown-water/stations.csv`, made by `stage.py` before this statement was pushed: 237
  deployments that overlap 1 Jan 2013 to 30 Sep 2026 (the ERA5-Land rain on disk) by at least 365 days, have a
  position, and whose label names no tidal place (PIER, ESTUAR, BARRIER, CLIFF REACH).
- **Split.** Each deployment's 30 km British National Grid block is "test" when the first byte of
  SHA-256("brown-water-v1:" + block) is divisible by 3. 60 development blocks (166 deployments), 25 test blocks (71).
  - Development rows: development blocks, days to 31 Dec 2022 (113,264 calendar station-days in the window).
  - Test rows: test blocks, days from 1 Jan 2023 to 30 Sep 2026 (29,664). Unseen in both place and time.
  - Development blocks after 2022 and test blocks before 2023: used by nothing here.
- **A station-day.** A UTC calendar day. Readings from the sonde's `turb-i-subdaily-ntu` measure between 07:00 and
  18:59 UTC (daylight swimming hours in both GMT and BST), values from 0 to 4,000 NTU (the sonde contract's range),
  quality not "Suspect" or "Missing". The day counts if it has at least 8 such readings and they are not all equal
  (a stuck sensor).
- **Outcome.** Brown day: the daytime median is 15 NTU or more. Reported, not deciding: 40 NTU.
- **Rain.** ERA5-Land hourly rain at the sonde's 0.1° cell (`scripts/era5land/to_cells.py --points`, from the
  monthly files already on disk; no new download, no Open-Meteo call). Windows end at 19:00 UTC on the day:
  r1 the 24 hours before, r2 the 24 hours before that, r3 the three days before that (48 to 120 hours). A row needs
  all 120 hours.

## The model, fixed now

`brown-v1`: logistic regression on log(1 + r1), log(1 + r2), log(1 + r3), sin and cos of the day of the year.
Pooled, with no term for the station, so it can be used at a river with no sonde. Fitted by maximum likelihood
(scikit-learn `LogisticRegression`, `C=1e6`, `lbfgs`, `max_iter=2000`) on every development row.

References, fitted the same way on the same rows:

- **R0, season only:** sin and cos of the day of the year.
- **R1, one day's rain:** log(1 + r1) and the season terms.

Development is allowed to check that the code runs and to report leave-one-block-out scores on development rows. It
is not allowed to change the form, the windows, the threshold or the conditions. If the code cannot be made to run
as stated, the change and why go in an amendment pushed before the freeze.

## Freeze and the read

1. `scripts/brown_water/model.py freeze` fits `brown-v1`, R0 and R1 on development rows and writes
   `docs/brown-water/frozen.json` with coefficients and the SHA-256 of the development rows. That file is committed
   and pushed before step 2.
2. `model.py read` builds the test rows, refuses to run if `docs/brown-water/read.json` exists, scores once and
   writes `read.json`.

## Conditions

Intervals: 2,000 bootstrap draws over test blocks (resampling whole blocks), seed 20261205, 2.5th and 97.5th
percentiles.

- **C1, rain helps at rivers never used in fitting.** Brier skill of `brown-v1` against R0 on test rows: lower end of
  the interval 0.05 or more.
- **C2, earlier days matter (what a "muddy until" line needs).** Brier of `brown-v1` minus Brier of R1: upper end of
  the interval below 0.
- **C3, the chance is about right.** Mean predicted chance divided by the observed share of brown days on test rows,
  between 0.75 and 1.33.

Reported, not deciding: AUC; mean AUC within each station (does it order one river's days); the 40 NTU outcome; each
condition by block; reliability by tenths of the chance; the chance of a brown day for each of the five days after a
day with 10 mm or more of rain, against what was observed.

## What follows each outcome

- **C1, C2 and C3 pass:** build `brown-v1` into a river clarity candidate on forecast rain, shown first in the Lab
  with the sonde reading beside it where there is one, and put a page line to Ethan. Then a shadow log of the issued
  chance against live sondes. The read used archive rain as if the forecast were perfect; the line needs that said.
- **C1 passes, C2 fails:** the same candidate for today and tomorrow only, with no "muddy until" day.
- **C1 and C2 pass, C3 fails:** use the chance only to order days ("muddier than most days here"), never as a
  percentage.
- **C1 fails:** a diagnosis in the same PR (which blocks, which sonde makes, whether a threshold relative to each
  river's own clear-weather level does better on development rows, labelled exploratory). Then the observation
  feature that needs no model: today's turbidity at the active sondes near river spots, dated, in the conditions.
  `brown-v1` is archived with what would reopen it.
- **Too few rows** (under 3,000 test rows or under 150 brown test days): no verdict. Extend the test window when
  ERA5-Land reaches 2026-12, once, then call it inconclusive.

## Wording, if anything ships

- Clarity is not a bacteria test. "Muddy" never means "polluted", and "clear" never means "safe" or "low risk".
- The line names its basis: rain, and the Environment Agency's turbidity sensors on other rivers.
- The sewage level stays the headline. A clarity line sits in the conditions, as the river level does.

## Budget and isolation

- EA Hydrology API: one request in flight; at most 800 requests and 2 GB; stop after 3 failures in a row. Readings
  are reduced to daily figures as they arrive; raw files are not kept. No key, no account. Licence: Open Government
  Licence v3, attribution to the Environment Agency.
- No Open-Meteo call. ERA5-Land monthly files in `~/dipcast-scratch/era5land/raw` are read only; converted cells go
  to `~/dipcast-scratch/brown-water/rain`. No dipcast module is imported; no shared cache is written.

## Amendment 1, 5 December 2026, before any development or test outcome was read

The label rule missed the tidal Thames. Six kept sondes sit below Teddington Lock, the tidal limit, and their labels
do not say PIER: Brentford, Kew, Hammersmith and Putney (development blocks), Erith and Purfleet (test blocks).
Turbidity there follows the tide and the estuary, not the rain at the sonde, and nobody swims there. They are
dropped: a sonde is left out when its label starts `THAMES_` and it lies east of 0.33° W (`tidal_thames` in
`model.py`). Found by reading the station list while the download ran; no turbidity value from any of them, or from
any other sonde except the Ilkley year above, had been read. Nothing else changes.

## Results

### What ran

- Fetch, 5 Dec 2026: 490 requests, no failure, none truncated, 738 MB read and reduced to daily figures (91 years
  returned no readings). Ledger in `~/dipcast-scratch/brown-water/ledger.jsonl`.
- Rain: `to_cells.py --points` made 155 cells (151 at the centre, 4 at the nearest cell with data), 2012 to Sep 2026,
  from the monthly files on disk. The raw folder's listing hashed the same before and after.
- Development, leave one block out on development rows (69,416 station-days, 99 sondes, 46 blocks, 15.9% brown):
  Brier skill of `brown-v1` against R0 **−0.007**, AUC 0.550, mean AUC within a station 0.662 (83 stations). The
  pooled form did not transfer even inside development. As stated, nothing was changed.
- Frozen: `docs/brown-water/frozen.json`, SHA-256 `94ce81bf…`, commit `8befa5b0`, pushed before the read.

### The read, 5 December 2026: fails as stated

On 19,252 test station-days at 39 sondes in 19 blocks, never used for fitting, 2023 to Sep 2026, 14.0% brown:

| Condition | Result | Bar | |
|---|---|---|---|
| C1, rain helps at unseen rivers | Brier skill against season alone **0.032** (0.018 to 0.044) | lower end 0.05 | Fails |
| C2, earlier days add to the last day's rain | Brier difference against R1 **−0.00051** (−0.00092 to +0.00004) | upper end below 0 | Fails, narrowly |
| C3, the chance is about right | Mean chance over observed **1.08** (0.77 to 1.73) | 0.75 to 1.33 | Passes |

Reported, not deciding:

- AUC 0.643 (season alone 0.591, one day's rain 0.635). At 40 NTU: skill 0.016, AUC 0.659, 933 days.
- **Within one river, rain orders the days:** mean AUC within a station 0.721 at 34 sondes (lowest 0.09, highest
  0.98). Across rivers it does not, because rivers differ in how cloudy they run on a dry day: on development rows
  the dry-weather level runs from 0.8 NTU (10th percentile of sondes) to 10.8 NTU (90th), and 6 of 92 sondes sit
  over 15 NTU even when dry.
- **After a day with 10 mm or more**, the share of brown days on test rows: 38.5% that day, 25.7% the next, 20.1%
  the day after, then 14.2%, 14.3% and 14.2%, the same as any day. The model's chance for those days: 22.0%, 19.3%,
  16.9%, 16.7%, 16.6%, 16.0%. It sees the shape and underplays the peak.
- Reliability by tenths of the chance: the top tenth (mean chance 25.7%) was brown 40.2% of the time; the four tenths
  with mean chances from 12% to 17% were brown 8 to 11% of the time, in no order.
- Skill by block ranged from −0.025 to 0.074; 15 of 19 blocks above zero.

### Diagnosis, development rows only (exploratory)

- A threshold relative to each river's own level, tried on development rows after the development result above
  (muddy when the daytime median is at least twice the median of the 30 days before and 10 NTU above it): Brier
  skill against season 0.003, AUC 0.607; variants with three times or 5 NTU did no better (skill 0.010 to 0.013).
  A line relative to each river's own level is also weak, so the fixed 15 NTU line is not the main cause.
- Muddy days are common on dry days too: 9 to 12% of station-days met those relative definitions. Turbidity sondes
  foul, are cleaned and moved; works upstream and cattle in the channel stir silt without rain [inferred, not
  measured here]. Rain at one 10 km cell cannot see any of that, nor rain far upstream on a large river.

### What follows (as stated for C1 failing)

1. `brown-v1` as a chance across rivers is archived (its use as an order within a river is follow-up 1). Reopen when an input that sees the catchment, not one cell,
   is available at issue time (upstream-area rain, or the river's own level at a nearby gauge), or when sonde
   quality flags arrive with the readings.
2. The within-river order and the two-day pattern were not deciding and were seen on test rows. They get their own
   test on rows nothing here has used: follow-up 1 below.
3. The observation feature that needs no model, "muddy now" from the active sondes near river spots, is proposed
   in [RESEARCH-EXPANSION-2026-12.md](RESEARCH-EXPANSION-2026-12.md) (rank 9).

## Follow-up 1: BROWN-ORDER, stated 5 December 2026 before its rows were downloaded

**Question.** Does `brown-v1`, frozen and unchanged (`frozen.json` `94ce81bf…`), put one river's days in the right
order of muddiness, in years no fit or read has used?

**Why it is a fair test.** The within-river figure (0.721) was seen on test rows, so it cannot confirm itself. These
rows are development-block sondes from 1 Jan 2023 to 30 Sep 2026. The first fetch did not download them, and no step
has read them. The places were used for fitting (to 2022); the years were not. So this tests a sonde river's later
years, which is what a line at a known river would rely on.

**Rows.** As above (daytime median, at least 8 readings not all equal, 15 NTU, amendment 1 applies). A river is
scored if it has at least 5 brown and 5 other days. Fetch: `fetch.py --forward`, 286 requests, which keeps the
project inside its 800-request cap (490 + 286 = 776).

**Condition O1.** The mean, over rivers, of the AUC of `brown-v1`'s chance within each river: the lower end of its
interval 0.65 or more (2,000 draws over blocks, seed 20261206). 0.65 means a muddy day ranks above a clear day at
the same river about two times in three.

**Reported, not deciding.** The same for R1 (one day's rain); the share of rivers above 0.5; the quartiles; the share
of brown days for each of the five days after a 10 mm day.

**What follows.** O1 passes: a word candidate built on forecast rain, "likely muddier than usual" at river spots,
worded as an order and never as a chance or about bacteria, shown first in the Lab beside the sonde reading where one
is near; then a page line put to Ethan. O1 fails: the rain-only clarity prediction is archived in every form tried
here, and only the "muddy now" observation goes forward.

`model.py order` runs it once and refuses if `docs/brown-water/order.json` exists. `model.py`'s code hash changed
after the freeze (the `order` command and a window argument were added); the frozen coefficients did not.

### The follow-up read, 5 December 2026: O1 passes, narrowly

Fetch: 286 requests, no failure, none truncated (776 in the project, under the cap of 800; 1,078 MB read in all).
Code `7ab37103`, pushed before the download. Result in `docs/brown-water/order.json`.

On 63,522 station-days at 92 development-block sondes, 1 Jan 2023 to 30 Sep 2026, 12.9% brown; 82 rivers scored in
38 blocks:

| Condition | Result | Bar | |
|---|---|---|---|
| O1, the chance orders one river's days | Mean within-river AUC **0.705** (0.651 to 0.764) | lower end 0.65 | Passes, by 0.001 |

Reported, not deciding:

- One day's rain alone (R1): 0.683. 82% of rivers above 0.5; quartiles 0.611, 0.756, 0.840.
- After a 10 mm day: 21.0% brown that day, 18.7% the next, 15.8%, 14.0%, 12.5%, 12.2%. The same shape as the test
  rows, flatter (those ran 38.5% to 14%).

**What it supports.** At a river with a sonde, in later years, a higher `brown-v1` chance picks out the muddier days
about seven times in ten. The same figure at rivers the fit never saw (0.721 at 34 sondes, test rows) was reported in
the first read and seen before this test, so for a river with no sonde it is development evidence only. It does not
support a chance, a count of muddy days, or anything about bacteria. The pass is by 0.001 at the lower end: a pass
as stated, not a margin.

**Next, as stated for a pass:** a word candidate on forecast rain, "likely muddier than usual", ordered against each
river's own run of chances, shown first in the Lab beside the sonde reading where one is near; then a page line put
to Ethan with the wording rules above. Before that, the candidate's own issue-time check: forecast rain in place of
archive rain on the same rows, from archived forecasts, so the Lab says how much the order loses. Archived forecasts come from
Open-Meteo's historical forecast API and cost calls, so the request count is sized against the ration first.

## Follow-up 2: BROWN-LEADS, stated 5 December 2026 before any forecast rain was fetched

**Question.** A page would run `brown-v1` on forecast rain, not on rain already measured. When its rain is what a
build at 06:00 Europe/London on day D − k would have held, for k = 0 to 4, does `brown-v1` still put a sonde river's
days in order of muddiness? And does the rain add order beyond the time of year?

**What kind of evidence this is.** Development, not confirmation. The rows are BROWN-ORDER's from 8 February 2024,
and their outcomes were read once in that read, with archive rain. The model is frozen and unchanged (`frozen.json`
`94ce81bf…`); only its rain changes. The within-river order of the season-only model (R0) has not been read on these
rows. The confirming check is a log kept from the day a word shows in the Lab.

**Rows.** BROWN-ORDER's rows (development-block sondes, amendment 1 applies) from 8 February 2024, the first day the
previous-runs archive holds forecasts five days back, to 30 September 2026: 48,501 sonde-days at 80 sondes in 57 rain
cells (`docs/brown-water/lead_cells.csv`). A row is scored only if every hour of its three windows is present at all
five leads, so every lead is judged on the same days. The archive rows already need every hour. A river is scored if
it has at least 5 brown and 5 other days on those rows. With fewer than 40 rivers scored, nothing is judged.

**The rain at issue time.** The windows stay as frozen: r1 the 24 hours ending 19:00 UTC on D, r2 the 24 hours
before that, r3 the 72 hours before that. The issue time T is 06:00 Europe/London on D − k. Each hour takes:

- an hour ending at or before T: `precipitation`, the archive's latest run for that hour;
- an hour ending after T: `precipitation_previous_dayN`, the forecast issued N days before that hour, with N the
  hours from T to the hour's end divided by 24 and rounded up (1 to 5).

This is the coastal C1 leads rule (`docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md`) on this model's windows. Even at
lead 0, 13 or 14 hours of r1 are forecast (06:00 to 19:00 UTC on D). The forecast is not rescaled to ERA5-Land: the
difference between the two sources is part of what is tested. The archive is Open-Meteo's previous-runs API, which
keeps forecasts by lead; the historical forecast API named above keeps only the first hours of each run.

**Conditions, at each lead k on its own:**

- **L1.** The mean over rivers of `brown-v1`'s within-river AUC on issue-time rain: the lower end of its interval 0.65
  or more (O1's bar).
- **L2.** That mean minus the same mean for R0 (season only, frozen): the interval wholly above 0. The rain has to
  add order to the time of year.

Intervals: 95% percentile, 2,000 draws of 30 km blocks, seed 20261207. A lead passes when L1 and L2 both pass.

**Reported, deciding nothing.** The same rows scored with archive rain, and the loss (issue-time minus archive) with
its interval; R1 (one day's rain) on issue-time rain; the share of archive rows covered at each lead; forecast r1
against archive r1 (ratio of means, rank correlation).

**What follows.**

| Outcome | What follows |
|---|---|
| Lead 0 passes | A Lab word, "likely muddier than usual", at river spots on a sonde river, for today and each later day up to the first lead that fails. Ordered against that river's own run of chances, shown beside the sonde reading, logged from the day it shows. Then a page line put to Ethan |
| Lead 0 fails | No forecast word. The record says whether the loss is the rain source (archive rain on the same rows still passes) or the order itself. "Muddy now" at the sondes (rank 9 in [the research expansion](RESEARCH-EXPANSION-2026-12.md)) goes forward with no forecast |
| Fewer than 40 rivers scored | The archive could not judge it, and the record says so |

**The fetch.** `scripts/brown_water/fetch_forecast_rain.py`, from this Mac, never from CI. It is the coastal leads
fetch with other cells and dates: the same address, six variables, ledger, refusal rule, retries and resume.

- 57 cells, 28 January 2024 to 30 September 2026 (977 days), one request a year for each 5 cells: 36 requests.
- Weight by Open-Meteo's rule: 0.6 × 977 / 14 = 41.9 a cell, 2,386.7 weighted calls in all.
- Cap 2,500 a UTC day, so one day. 10 s between requests, so at most about 470 calls a minute. Open-Meteo's free
  limits are 600 a minute, 5,000 an hour and 10,000 a day (quoted in `docs/GLOFAS-CHECK-2026-11.md`).
- The coastal leads fetch on this Mac counted 994 calls on 5 December (UTC); with this one, about 3,400. The build's
  own ration is counted on the runners' addresses, not this Mac's.
- It sends nothing until this statement is committed and pushed.

**The read.** `model.py leads` runs once, refuses if `docs/brown-water/leads.json` exists, and records the fetch's
file hash. `model.py`'s code hash changes with this follow-up; the frozen coefficients do not.

**Fixed now and not changed later:** the issue hour, the windows, the lead rule, the coverage rule, the rows, the
conditions, the intervals, the seed and the single read.

*Results for follow-up 2 go below this line.*

### The read, 5 December 2026: fails as stated, by 0.0004 at lead 0

The fetch: 36 requests on 5 December, all answered, 2,386.7 weighted calls, no refusal (`complete.json` files hash
`84cb6cd2…`). The read: `docs/brown-water/leads.json`, run once at 13:31 UTC on code `29c04e78…`. Every one of the
48,501 rows was covered at all five leads. 63 rivers were scored, in 33 blocks; 12.7% of their days were brown.

| Lead k | Mean within-river AUC (interval) | L1 | Minus season only (interval) | L2 | Minus archive rain (interval) |
|---|---|---|---|---|---|
| 0 | 0.706 (0.6497 to 0.765) | fails | +0.056 (+0.034 to +0.076) | passes | +0.001 (−0.001 to +0.004) |
| 1 | 0.704 (0.6496 to 0.763) | fails | +0.054 (+0.032 to +0.076) | passes | +0.000 (−0.004 to +0.006) |
| 2 | 0.703 (0.6492 to 0.761) | fails | +0.053 (+0.032 to +0.073) | passes | −0.001 (−0.006 to +0.003) |
| 3 | 0.696 (0.641 to 0.755) | fails | +0.046 (+0.026 to +0.066) | passes | −0.008 (−0.014 to −0.002) |
| 4 | 0.682 (0.629 to 0.741) | fails | +0.032 (+0.013 to +0.051) | passes | −0.022 (−0.032 to −0.013) |

No lead passes, because L1 fails at every lead.

**Reported, deciding nothing.**

- Archive rain on the same rows: 0.704 (0.648 to 0.764). It would miss L1 too.
- Season only (R0): 0.650 (0.599 to 0.706).
- One day's rain (R1) on issue-time rain, leads 0 to 4: 0.691, 0.688, 0.686, 0.681, 0.669.
- Forecast r1 over archive r1, mean: 1.14, 1.16, 1.18, 1.20, 1.16. Rank correlation: 0.84, 0.81, 0.78, 0.71, 0.63.

**What it shows.**

- The forecast is not what fails. Up to two days ahead, forecast rain orders a river's days as well as rain measured
  afterwards: the differences are within ±0.006. Days 3 and 4 lose a little (0.008 and 0.022).
- Rain adds order beyond the time of year at every lead, by 0.03 to 0.06 of AUC.
- What misses is the order itself on these years. About 0.70, with the lower end of its interval on the bar. These
  rows are a subset of BROWN-ORDER's (from February 2024, 63 of its 82 rivers), and that read passed at 0.651. The
  two reads are one finding: an order near 0.70 whose interval reaches down to 0.65, with no margin either way.

**What follows, as stated for a lead-0 fail.** No forecast word. "Muddy now" at the sondes goes forward with no
forecast: today's reading at the sonde, dated, as river levels are. Today the site shows turbidity only at stations
that also measure ammonium (`docs/SONDE-READINGS-CONTRACT-v1.md`); turbidity-only stations (11 active on 13 November)
are not shown.

The rain-only order is not retried with a new threshold or a new subset of rivers. A forecast of muddiness at a
sonde river would come back only as a new candidate under its own statement: for example, the sonde's own latest
reading carried forward with forecast rain, which first needs the live feed's delay measured.

## The observation, built 7 December 2026

"Muddy now" is built as a dated line in the conditions, with no forecast: version 1.1 of
[the sonde contract](SONDE-READINGS-CONTRACT-v1.md) and "River cloudiness in the conditions" in `docs/DESIGN.md`.
It compares each sensor's reading now with its own usual over 30 days, and uses the relative line from the diagnosis
above (twice usual and 10 NTU above it) only to name a reading, never as a forecast. Nothing in this record changes.
