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

None yet.
