# Does a satellite's record of clear sky improve the lake temperature estimate? Statement and results

Written 20 December 2026, **before any satellite value was read and before any model was fitted or scored.** Owner:
Claude (satellite programme, SAT-OBSERVATORY row). Development evidence: every row below has been seen by earlier lake
temperature work, so no result here is a frozen or prospective test.

## 1. Question

The live lake estimate is driven by air temperature. A lake also warms with sunshine, and a run of clear days can
warm a lake more than its air temperature alone suggests. MODIS on Terra records, for every 1 km cell and every day of
an 8-day composite, whether the sky was clear enough to measure the land surface (`Clear_sky_days`, a bit per day).
That is a cheap, cloud-free-by-construction record of sunshine.

**Does adding the recent clear-sky fraction around a lake, from composites already published on the reading day,
lower the error of the lake-test model at lakes and in years it was not fitted on?**

This is a question about lake surface temperature only. Nothing here detects bacteria or algae or says whether water
is safe to swim in. A null result is a result: it would say the air-temperature model already carries what this
satellite record knows, in this form.

## 2. Rows, frozen

- Source: the LAKE-TEMPERATURE-TEST rows, `swimsignal-private/water-temperature/lake-test/work/features.parquet`
  (SHA-256 `fe42bd203ed50251909bab23220547843224177eccd6f03171cfd1befb436dc3`), with sampling points from
  `points.parquet` (SHA-256 `1c0f829813e5ef1a54297e73f6928c22fb7360f37d3657dcf5c0ccee70a83918`). EA lake temperature
  readings, May to September. Private folder: rows are never committed here; only aggregates are.
- Used: the 15,343 rows with HadUK-Grid air (`hk_ok`), 2000 to 2025. Not used: 2026 rows (Open-Meteo air only), and
  no 2027 row (LAKE-SAT-FRESH, #982, is not touched).
- **Split, both geographic and in time.** For each of the five existing lake folds k (a water is in one fold only):
  train on folds other than k in 2000 to 2012; test on fold k in 2013 to 2025. Pooled over k: 8,512 training rows at
  289 waters, 6,831 test rows at 463 waters (fold sizes 1,241 / 1,270 / 920 / 1,358 / 2,042). Counts come from the
  year and fold columns only; no temperature was summarised before this statement.
- Air inputs are HadUK-Grid, a gridded reconstruction published after the fact. Both arms use the same air, so the
  comparison isolates what the satellite adds; it is not a real-time replay of the air input.

## 3. The satellite feature, frozen

- Product: MODIS Terra MOD11A2 collection 6.1, `Clear_sky_days`, tiles h17v03 and h18v03, Microsoft Planetary
  Computer (anonymous token, NASA data with no restriction on reuse). Aqua is not used.
- Cell: the 1 km sinusoidal cell holding the sampling point; box: the 7 x 7 cells around it (about 6.5 km), so the
  value describes the sky over the lake's surroundings, not the water. A cell's value is the number of set bits
  divided by 8 (the share of the composite's days that were clear). A box value is the mean over its cells.
- **Availability.** A composite covers its start day and the 7 days after. It is usable on day d only if its last day
  plus 8 days is on or before d. Measured on 14 first-version composites, August to December 2026: production came 2
  to 6 days after the last day (median 2.5); Planetary Computer records no ingest time, so 2 days are added for the
  catalogue. The history on Planetary Computer is the 6.1 reprocessing, not the files available at the time; that is a
  stated limitation.
- Features: `sky8`, the box value of the latest usable composite; `sky16`, the mean of the latest two usable
  composites (missing if either is missing); `sky_age`, days from the latest usable composite's last day to d. A
  composite is looked for up to 40 days back; if none, all three are missing (the boosted model handles missing values).

## 4. Arms, frozen

All arms are fitted and scored on exactly the same rows.

- **B, baseline:** the LAKE-TEMPERATURE-TEST candidate (`scripts/lake_temperature_eval/lt_protocol.py`, `fit_fold`):
  a straight line on the air window chosen by inner folds, then a boosted model of the residual on the air windows,
  season, lake area, depth and elevation, with its settings unchanged. HadUK columns (`*_hk`) as its air.
- **S, satellite:** B with `sky8`, `sky16` and `sky_age` added to the boosted model's inputs. Nothing else changes.
- **P, placebo:** S with the three features taken from the same composite dates 13 years away (year y uses y + 13,
  wrapping within 2000 to 2025). It has S's extra inputs and the same season, but the wrong year's sky. If S beats B
  only by having more inputs, P will too.
- **X, exploratory only:** S with no wait: the composite holding day d and the one before it. It shows what the wait
  costs. It decides nothing.

## 5. Score and decision, frozen

- Metric: RMSE in °C over the pooled test rows. Differences S - B, S - P and X - S, with 95% intervals from 2,000
  bootstrap draws over waters, seed 20261222.
- **"Adds information"** if the S - B interval's upper end is below 0 **and** the S - P interval's upper end is below 0.
- **"Worth a product follow-up"** if, as well, S - B is -0.05 °C or lower. A follow-up would then first compare
  against reanalysis sunshine (not cached here, so not part of this test) and need its own frozen test before any
  page could change.
- Otherwise: a null for this form, recorded, and this feature archived.
- Reported apart, deciding nothing: by month, by lake size band, north and south of 53.5° N, reservoirs, rows with
  every satellite feature present, and the 90th percentile of absolute error.

## 6. Caps

At most 7,000 requests and 150 MB for the whole run, through an allow-listed client (Planetary Computer hosts only,
https, no credential header, the anonymous token stripped from the ledger, a stop on 429 or any 5xx). Only the
internal blocks of each composite that hold a box are read, and the header with one first request (16 KB after amendment A1; 4 KB at first). Estimated from
one composite (whole tile 116 KB, 512-pixel blocks): about 1,250 composites, about 5,000 requests and 90 MB.
No account, no paid service, no scheduled job.

## Run log

1. 20 December: one search and three header reads to size the product (4 requests, 61 KB); one search of recent
   composites for the delay (1 request). No `Clear_sky_days` value was decoded. This statement pushed before any read.
2. Catalogue: 52 requests, 2.0 MB, 1,272 composites (h17v03 and h18v03, start days 81 to 273, 2000 to 2025).
3. First read stopped at its request cap: 518 composites saved, 6,800 requests, 47.9 MB, 3 timeouts. The 4 KB first
   read was too short: the header's tags sit just past it, so each composite cost 13 requests instead of about 5. No
   saved value has been decoded or looked at.
4. **Amendment A1, before any value is read (operational only; nothing in sections 2 to 5 changes).** The first read
   goes back to the reader's 16 KB header, and the whole-run request cap rises from 7,000 to 10,500. The byte cap stays
   150 MB. Composites that timed out are tried once more by rerunning the stage; any still missing stay missing, and
   their rows' features are missing by the section 3 rule.
5. Second read: 1,271 composites, 2,497 requests, 46.6 MB; the three first-read timeouts read; one new timeout
   (2009-07-28, h18v03) read on its one retry (4 requests). All 1,272 composites present. Whole run 9,358 requests,
   96.7 MB, inside A1's caps.
6. Features offline (28 s). Checked before scoring, without temperature: `sky8` mean 0.30 (a summer day in three clear),
   2.2% exactly 0; the placebo's correlation with the real value 0.02.
7. **The one scoring run** (33 s). Results below, as computed.

## Results (20 December 2026), development on seen rows

| Arm | RMSE °C | 90th percentile of absolute error | Mean error |
|---|---:|---:|---:|
| B, baseline | 1.896 | 3.08 | -0.58 |
| S, satellite (with the wait) | 1.889 | 3.07 | -0.57 |
| P, placebo (wrong year's sky) | 1.902 | 3.11 | -0.57 |
| X, no wait (exploratory) | 1.789 | 2.93 | -0.42 |

6,831 test rows at 463 waters, 2013 to 2025, each at a water outside its fold's training set. `sky8` was present on
6,468 test rows (95%), `sky16` on 6,349; the latest usable composite was a median 12 days old on the reading day.
Every arm chose the same air window (e5) in every fold.

- **S - B: -0.007 °C (95% interval -0.027 to +0.010).** Includes zero.
- **S - P: -0.013 °C (-0.042 to +0.015).** Includes zero: S is not shown to beat a wrong year's sky.
- **Verdict by section 5: null for this form. Archived.** With the publication wait honoured, the clear-sky record adds
  nothing the air-temperature model does not already carry.
- Reported apart (no decision, chosen before scoring): S - B in May -0.033, June -0.015, July -0.004, August +0.007,
  September +0.011; lakes of 1 km² and over -0.045 (1,317 rows, 29 waters); north of 53.5° N -0.036 (1,549 rows, 103
  waters), south +0.002. These are subgroups of a null result and are not evidence on their own.
- **X - S, exploratory: -0.100 °C (-0.128 to -0.072).** The same features with no wait are much better. But X's
  composite holds the reading day and can run up to 7 days after it, so X knows some of the weather that followed the
  reading. It is an upper bound on what any sky record could add, not a usable estimate.

## Amendment A2: the sky before the reading, split by day (written after the result above, before it is computed)

**Label.** Written after S, P and X were scored. Post-hoc and exploratory: it decides nothing, it changes nothing above,
and the section 5 verdict stays a null. Its only job is to say whether X's gain came from sky that was knowable on the
reading day or from the weather after it, and so whether a faster sky source is worth testing properly.

- **Bit order, checked first** (18 requests, 0.24 MB, no temperature): bit i of `Clear_sky_days` is day i of the
  composite. On the 3 July 2024 composite (h17v03, one 512 x 512 block), little-endian bits matched MOD11A1's daily
  `QC_Day` (LST produced: bits 0-1 below 2) on all 8 days for every cell; big-endian matched 82%.
- **Arm Q, no wait, nothing after the reading:** `q3`, `q7`, `q14`, the box's clear share over the days d-3 to d-1,
  d-7 to d-1 and d-14 to d-1, from each day's own bit. Missing if any needed day's composite is missing. An upper bound
  for a sky source with no delay, without X's look at later days.
- **Arm L, a daily product's wait:** the same three windows ending at d-4 (d-6 to d-4, d-10 to d-4, d-17 to d-4). MODIS
  daily files were 86 hours behind on Planetary Computer at one check (SAT-OBSERVATORY), so these days would be there by
  d. One check is thin; that is a stated limit.
- **Arm PQ, placebo for Q:** Q's features from y + 13, as P.
- Same rows, same model, same folds as section 4. Differences Q - B, L - B, Q - PQ, with 2,000 bootstrap draws over
  waters, seed 20261223. Three comparisons on seen rows: read as a screen, not a test.
- **What follows.** If Q - B and Q - PQ both sit below zero, a faster sky source is worth a frozen test of its own:
  the next deliverable is that statement, with a source that is free, published within a few days, and licensed for
  reuse (candidates: MODIS daily on Planetary Computer for L-type delays; reanalysis or forecast sunshine, licence to
  check). If L - B also sits below zero, that test can start from the source already used here. If Q - B includes zero,
  X's gain came from later weather and this line of work stops.

### A2 result: post-hoc and exploratory

Same 6,831 test rows at 463 waters. Q's three features were all present on 6,055 test rows (89%), L's on 6,082; the
boosted model treats a missing value as missing, and every arm is scored on every row.

| Arm | RMSE °C | Difference, 95% interval over waters |
|---|---:|---|
| B, baseline | 1.896 | |
| Q, sky d-14 to d-1, no wait | 1.843 | Q - B -0.053 (-0.089 to -0.019) |
| PQ, Q from the wrong year | 1.893 | Q - PQ -0.050 (-0.073 to -0.025) |
| L, same windows ending d-4 | 1.906 | L - B +0.010 (-0.023 to +0.044) |

- The sky over the days just before a reading carries something the air-temperature model lacks: about 0.05 °C of
  RMSE, and a wrong year's sky does not give it. That is about half of X's 0.10. *Inferred, not shown:* the rest of
  X's gain comes from the days after the reading that X's composite can include (X and Q use different windows).
- **Four days of delay removes all of it.** L, using only days a daily MODIS file would reach the free catalogue by the
  reading day, is no better than the baseline.
- So no free satellite source used here helps the live estimate. A sky record would need to be no more than a day or
  two old. That rules out the MODIS copies on Planetary Computer (86 hours behind at one check). The near-real-time
  MODIS copies and geostationary cloud products need accounts, which this work does not apply for.
- Three comparisons on seen rows, chosen after X was seen: a screen, not a test.

## What this means

1. **Null for the frozen question.** MODIS clear-sky composites, used with their real publication delay, do not
   improve the lake temperature estimate (S - B -0.007, -0.027 to +0.010). This feature is archived. Nothing on the site
   changes.
2. **A sharper question for later.** Recent sunshine is worth about 0.05 °C when it is fresh. The honest next test
   is of *sunshine for the last few days from any source published in time*, and the obvious competitor is weather-model
   or reanalysis radiation, which is not a satellite product and may beat any satellite route. That needs a source and
   licence decision (Ethan's: an account for near-real-time satellite data, or a check of Open-Meteo's radiation terms
   for this use), then a statement frozen before scoring on rows not used here (2026, or prospectively 2027 outside the
   #982 rows).
3. **The size is small.** 0.05 °C against an RMSE of 1.9 °C would not change what a swimmer is told. It would matter
   only as one input among several in a better lake model.

## What is and is not measured

- Measured: whether the clear-sky share around the sampling point (7 x 7 km of 1 km cells, land and water) over
  recent days adds to an air-temperature model of EA lake surface readings, at waters and in years the model was not
  fitted on.
- Not measured: the lake's own surface temperature from space (Track C of SAT-OBSERVATORY found no 1 km pixel fits an
  English lake); radiation in W/m² (clear-sky days are a yes or no per day); any toxin, algae, bacteria or safety
  quantity; Aqua's afternoon pass; real-time file versions (the 6.1 reprocessing is what Planetary Computer holds).
- Rows: EA readings are spot samples at one point, at varying depths and times of day; the 2000 to 2012 training
  rows and 2013 to 2025 test rows have all been used by earlier lake temperature work (LAKE-TEMPERATURE-TEST and the
  LAKE-TEMP rows). The 2026 test year of that work is not used here; no 2027 row exists or was touched.

## Provenance, licences, costs

- MODIS MOD11A2 and MOD11A1 collection 6.1 (Wan, Hook and Hulley; NASA LP DAAC), via Microsoft Planetary Computer with
  its anonymous token: NASA data carry no restriction on reuse, including commercial; cite the product.
- EA water quality archive (lake temperature readings) and HadUK-Grid (Met Office): Open Government Licence. The row
  table stays in the private repository; this repository holds aggregates only (`data/research/sat_sky_lake.v1.json`).
- Network: 9,376 requests, 97 MB in all (catalogue 52 requests, composites 9,301 over three passes, sizing and bit-order
  checks 23). No account, no paid service, no scheduled job, no credential.
- Code: `scripts/sat_sky_lake/` (`sky.py` stages plan, search, read, features, score; `amend_a2.py`), tests
  `tests/test_sat_sky_lake.py`. To reproduce: scratch `--out`, the two private files at the SHA-256 values above.

## Known failed or weak results kept

- #964 (Landsat lake temperature, too few to judge), #971 (satellite-corrected estimate fails), Track C of #1070 (MODIS
  on the lake worse than the live estimate), and this test's S - B null. #982's 2027 test is unchanged and untouched.

## Licence check for a fresher sunshine source (20 December 2026)

Ethan asked for the licence to be checked before any new test is designed. Primary pages read on 20 December 2026
(quotes are the pages' own words; where a page was silent it says so). Not legal advice.

| Source | Licence of the data | Commercial use | Account to get it | Delay | History |
|---|---|---|---|---|---|
| **Open-Meteo Satellite Radiation API**, from EUMETSAT CM SAF SARAH-3 | CC BY 4.0 (Open-Meteo's API data); SARAH-3 itself CC BY 4.0 "by EUMETSAT" (CM SAF disclaimer page, April 2026) | Free API "only for non-commercial purposes"; satellite radiation needs "the Professional API Plan or higher" for commercial use | None for Open-Meteo's free API | 2 days | 1983 on |
| Same API, from EUMETSAT LSA SAF MSG (and MTG) | CC BY 4.0; LSA SAF allows sharing "even commercially" | As above | None via Open-Meteo; LSA SAF's own server needs registration | 2 hours (MSG), 20 minutes (MTG) | 2025 on (MSG), February 2026 on (MTG) |
| **Open-Meteo Historical Forecast API**, ECMWF IFS 9 km radiation | CC BY 4.0 (ECMWF via Open-Meteo) | As above (Professional for commercial) | None | none ("Every 6 hours with no delay") | 2017 on |
| ECMWF open data, direct or Planetary Computer `ecmwf-forecast` | CC BY 4.0; may be "used commercially, subject to appropriate attribution" | Yes | Not stated by ECMWF; Planetary Computer anonymous | Real time | ECMWF keeps the latest 12 runs (2 to 3 days); Planetary Computer's record gives no start date |
| ERA5 / ERA5T (Copernicus CDS; Open-Meteo Historical Weather) | CC BY (CDS page) | Not stated on the CDS page | CDS shows a login; not stated as required | about 5 days | 1940 on |
| MODIS near-real-time (LANCE), EUMETSAT Data Store | Not checked | | Accounts needed | hours | |

**SwimSignal's status under Open-Meteo's free terms.** The free API is for non-commercial use, which the terms page
illustrates with "Private or non-profit websites or apps that do not have subscriptions or advertising". The README
says the site is "free, with no adverts". On the terms as read today, research for it and a free site with no adverts
or subscriptions sit in the non-commercial examples. Paid pilots or subscriptions would move it to a paid plan (the
pricing page no longer shows prices; the project recorded Professional at €99 a month on 29 September 2026). The terms
page now also says "Voluntary donations, including contributions through a tip jar, are permitted"; the README's tips
step 3 still says the terms "say nothing about donations" and should be updated.

**Attribution each would need:** Open-Meteo: "Weather data by Open-Meteo.com" linked next to the data, plus the
upstream credit. SARAH-3: "Contains modified EUMETSAT CM SAF SARAH-3 [year]" with DOI 10.5676/EUM_SAF_CM/SARAH/V003.
LSA SAF: the product's own sentence ("provided by the EUMETSAT Satellite Application Facility on Land Surface
Analysis"). ECMWF: "based on data and products of the European Centre for Medium-Range Weather Forecasts (ECMWF)" with
the copyright line and CC BY 4.0 statement.

**Timing against this test's evidence.** ERA5's 5-day delay sits past arm L's 4 days, which added nothing, so ERA5
fails on timing whatever its licence. SARAH-3's 2 days sits between Q (no delay, helped) and L (4 days, did not); A3
below asks where the gain stops. The MSG and MTG feeds are fresh but have about one year of history, too little to
train on with this design; they could serve a prospective test with SARAH-3 as the history, which would mix two
products and needs its own check of their agreement.

## Amendment A3: where does the gain stop? (written before it is computed)

**Label.** Post-hoc and exploratory, on the same seen rows; decides nothing and changes no verdict above. It only
tells which delay a fresher source must beat.

- Arms D2 and D3: A2's three windows ending 2 and 3 days before the reading (D2: d-4 to d-2, d-8 to d-2, d-15 to
  d-2; D3: d-5 to d-3, d-9 to d-3, d-16 to d-3), from the MODIS day bits already saved. No request.
- Same rows, model and folds. D2 - B and D3 - B with 2,000 bootstrap draws over waters, seed 20261224.
- **What follows.** If D2 - B sits below zero, a SARAH-3 test (2-day delay, free and CC BY 4.0 for SwimSignal's
  current non-commercial use) is worth a frozen statement on rows not used here. If D2 - B includes zero, only a
  source with about a day's delay could help, and on today's evidence that means the ECMWF forecast route or the
  one-year MSG record, both weaker tests.

### A3 result: post-hoc and exploratory

| Delay before the reading (A2 and A3 windows) | RMSE difference against B, °C (95% interval) |
|---|---|
| None (Q, A2) | -0.053 (-0.089 to -0.019) |
| 2 days (D2) | -0.028 (-0.073 to +0.007) |
| 3 days (D3) | -0.005 (-0.042 to +0.027) |
| 4 days (L, A2) | +0.010 (-0.023 to +0.044) |

6,831 test rows at 463 waters; D2's and D3's features all present on 6,065 and 6,066 test rows.

- The gain halves by two days and is gone by three. D2's interval includes zero, so by the rule written above a
  SARAH-3 test (2-day delay) is not worth a frozen statement on this evidence.
- Only a sunshine figure about a day old or fresher could help. Of the licensed routes, that leaves the weather-model
  radiation already published for the reading day (ECMWF IFS via Open-Meteo's Historical Forecast API, history from
  2017, CC BY 4.0, free for SwimSignal's current non-commercial use), or the MSG and MTG satellite feeds with about a
  year of history. The first is not a satellite product.
- Four comparisons on seen rows, each chosen after the one before: a screen. The likely size of any gain, about
  0.03 to 0.05 °C on an RMSE of 1.9 °C, would not change what a swimmer is told.
