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
