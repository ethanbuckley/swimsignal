# Sea temperature at beaches from the Copernicus sea model: the check, stated before any measured value

Written 7 December 2026, against main `a642863a`. Owner: the Claude session "sea temperature", started from the
beaches session. Project ID **SEA-TEMP**.

This statement is committed and pushed before any measured temperature is downloaded or read for it. Nothing above
the line "Result" changes after the read. If something must change, both versions are kept and the change is stated.

## What is being decided

Whether SwimSignal can say "Sea about 11 °C on 7 Dec" on an English beach's page and its row on the coverage page,
from the Copernicus Marine sea model, instead of today's provisional estimate from air temperature.

Today's line (#541, `coastal.water_line`) reads "Water about N °C on D Mon: estimated from the last 7 days' air
temperature at ..., not measured. Provisional: ...". Its figure is the sea curve of the October water temperature
test in the 7-day air of the nearest forecast cell. In that test's held-out May to September sea rows its typical
error was 1.63 °C (exploratory; the air there was HadUK's at the beach). October to April and estuaries were not
checked. It costs Open-Meteo calls from the shared ration.

A temperature is not a swimming verdict. Neither line is advice about whether to swim.

## The source

- **Model:** Copernicus Marine `NWSHELF_ANALYSISFORECAST_PHY_004_013`, dataset
  `cmems_mod_nws_phy-sst_anfc_1.5km-2D_PT1H-i`, variable `thetao` (sea water potential temperature at the surface,
  °C), hourly, on squares of 0.0135° latitude by 0.0303° longitude (about 1.5 by 2 km).
- **Its archive starts on 4 August 2024 at 01:00 UTC** and runs to about six days ahead (14 Dec 2026 when read on
  7 Dec). Checked today with `copernicusmarine describe`. The expansion doc of 5 December says 29 September 2023:
  that is wrong for this dataset, and the register is corrected with this record.
- **Licence:** Copernicus Marine Service, free of charge. A product shown on a page must carry "Generated using E.U.
  Copernicus Marine Service Information" and the DOI, here https://doi.org/10.48670/moi-00054 (the DOI in the
  dataset's own metadata, the same product as the tide's stream). Read today on
  marine.copernicus.eu/user-corner/service-commitments-and-licence.
- No Open-Meteo call is made by this check or by the feature.

## The route, frozen here

The route has no fitted number. Every choice is made here, before any measured value is read, so every measured row
below is unseen by it.

1. **Which square.** For each English coastal or estuary bathing water (the 426 of `data/raw/coastal_catalogue.json`),
   its sampling point from `data/raw/bathing_water_points.json`. The model square whose centre is nearest that point,
   among squares with a value at every hour fetched (a square dry at any hour is not sea). A water with no such
   square within **3 km** gets no value. This is the tide's stream rule (`make_tide_streams.MAX_KM`).
2. **Which hours.** The hourly values whose time falls on that UK calendar day (Europe/London): 24 hours, 23 or 25 at a
   clock change. A day missing any of its hours has no value.
3. **Which daily value.** The mean of those hours, rounded to a whole degree (half up), as the page would show it.
4. **Kind.** Coastal and estuary (transitional) waters are scored apart. Estuaries decide only whether estuaries get
   the line.

Shipped, the build would take today's UK day from the latest run's file. The check uses the archive's past days, which
are the model's best estimate for those days (analysis), not the forecast as it was issued. On the day itself the
page would show a forecast of the day. That difference is not measured here (stated limit).

## The measured values

- **Source:** the EA Water Quality Archive, determinand `0076` "Temperature of Water", sample materials `2IZZ`,
  `2IAZ`, `2IBZ`, `2ICZ` (sea water, any tide), England. Open Government Licence v3.0 (the archive's footer; the same
  source and licence as the October water temperature test). Attribution: "Contains public sector information
  licensed under the Open Government Licence v3.0."
- **Fetch:** one query a calendar month from August 2024 to November 2026, 2,500 rows a page until a short page, as
  `scripts/water_temperature_model_eval/wt_fetch.EAClient` does (POST, cached, logged). Caps: at most 150 requests,
  at most 12 pages a month, one in flight 1.5 s apart, https to environment.data.gov.uk only, stop at the first 403,
  429, 5xx or redirect. Downloads under `~/dipcast-scratch/sea-temp/ea`.
- **Cleaning:** `wt_protocol.clean_rows` rules, every month kept: duplicate ids dropped; unit CELSIUS; numeric results
  from −1 to 35 °C; `phenomenonTime` read as UK clock time; one row per sampling point and day (the mean of its
  readings).
- **Matching:** a measured point within **500 m** of a bathing water's sampling point belongs to that water (the
  nearest, if more than one). Rows at other points are not used. One row per water and day: the mean of its points'
  rows. Days from 4 August 2024 (the first whole UK day the model has: 5 August) to the last day the archive returns.
- **Why not buoys.** Copernicus In Situ TAC moorings (`INSITU_NWS_PHYBGCWAV_DISCRETE_MYNRT_013_036`, same licence) are
  offshore, and the sea model takes in measured sea temperature as it runs, so a buoy is not an independent check
  (inferred from the product type, not read in its manual). The CCO / National Network buoys measure sea temperature
  at 0.5 m but need an API key by form, which is Ethan's step: recorded as a blocker, not applied for. The EA's
  samples are taken at the beach, where the swimmer is, and are not fed to the model (inferred: they are not on the
  real-time exchange the model reads).

## The check and the bar

Error is the route's rounded daily value minus the measured value, °C. Intervals: 2,000 resamples of whole bathing
waters, seed 20261207, 2.5th and 97.5th centiles.

**Gate (can the read decide?):** at least 30 coastal waters and 300 coastal rows. Short of either, the verdict is "too
few to judge", nothing ships, and the next step is the fallback population: every English sea point within 3 km of a
model square, the route applied at the point's own position, reported as development evidence for the CCO buoy route.

**Coastal waters pass only if all three hold:**
1. typical error (root mean square) at most **1.5 °C**, and its interval's upper end at most **2.0 °C**;
2. mean error between **−1.0 and +1.0 °C**;
3. at least **75%** of rows within 2 °C.

Why these numbers: a swimmer uses the figure to choose a wetsuit or how long to stay in, where a degree or two
matters; 1.5 °C is the bar the October test set for lakes, and it is below the 1.63 °C the provisional sea curve
claims in summer. The bar is absolute, not a gain over the provisional line, because that line's air comes from
Open-Meteo, which this check may not call, and its past cell air is not on disk. The provisional line's 1.63 °C is
reported beside the result for reference; it was measured on other rows and decides nothing.

**Seasons.** May to September and October to April are each reported. A half with at least 100 rows whose typical
error is over 2.0 °C gets no line in its months (the provisional line stays). A half with fewer than 100 rows is
"not checked in these months" in the line's own words.

**Estuaries.** The same three conditions, on estuary waters alone, with a gate of 10 waters and 100 rows. Below the
gate or failing, estuaries keep the provisional line.

**Reported, deciding nothing:** the value at the sample's own hour instead of the day's mean; unrounded error; error by
month and by distance from point to square; the share of waters with no square within 3 km.

## What ships

- **On a pass:** a line on English coastal (and, if they pass, estuary) beach pages and their coverage-page rows, in
  place of the provisional line, behind a switch that is **off** by default, reading a small daily file of today's
  value for each water. It says the figure is the sea model's, about 1.5 km squares, not measured at the beach, with
  the measured typical error and the Copernicus credit and DOI. Wales, Scotland and Ireland are not in the EA archive,
  so they are not covered by this check and keep their present line. Where the daily fetch runs is Ethan's decision:
  two repository secrets and a `site.yml` step, or a daily job on the Mac that uploads the file. No workflow file is
  edited by this work.
- **On a fail:** no page code. The record keeps the result. The next deliverable is a diagnosis (bias by season, by
  distance, by sample hour) and, if the error is mostly a steady offset, a corrected development candidate scored on
  the 2027 bathing season before it is shown.
- **Waves** (`cmems_mod_nws_wav_anfc_1.5km_PT1H-i`) follow this pattern as a second step, after temperature is done.

The read is run once. The script refuses a second read.

---

## Result

### The read, 7 December 2026: fails as stated

Run once on 7 December 2026 (`scripts/sea_temp_check/check.py score`), after the statement was pushed in `e00a7007`.
Numbers from [`docs/sea-temp/result.json`](sea-temp/result.json).

**What was read.** The model: 47 boxes of 0.5°, 20,376 hourly values a square from 4 Aug 2024 01:00 to 1 Dec 2026
00:00 UTC, no hour missing. 414 of the 426 waters have a sea square within 3 km (370 coastal, 44 estuary); 12 have none.
The EA archive: 28 requests (one a month, none needed a second page), 21,365 readings, none dropped by the cleaning
rules, at 676 points. 430 of those points are within 500 m of a bathing water's sampling point. That gives 16,612
water-days, 16,353 at waters with a square, of which 174 fall on 1 to 4 August 2024, before the model's first whole day, and
are not scored. Scored days run from 5 Aug 2024 to 26 Nov 2026.

**Coastal waters (368 waters, 14,576 water-days).**

| Condition | Bar | Result | Holds |
|---|---|---|---|
| 1. Typical error (RMSE) | at most 1.5 °C, upper end at most 2.0 °C | **1.60 °C** (1.55 to 1.66) | **no** |
| 2. Mean error, model minus measured | −1.0 to +1.0 °C | −0.72 °C | yes |
| 3. Rows within 2 °C | at least 75% | 83.4% | yes |

Verdict: **fails as stated**. The interval lies wholly above the bar, so this is not a near miss on noise. Nothing
ships, as the statement says.

**Estuaries (40 waters, 1,603 water-days):** 1.76 °C (1.62 to 1.91), mean error −0.48 °C, 79.6% within 2 °C. Fails
on condition 1. Estuaries keep the provisional line.

**Seasons, coastal.** May to September: 14,402 rows, 1.61 °C, mean error −0.74 °C. October to April: 174 rows at 32
waters, 1.49 °C, mean error +0.53 °C. The archive holds almost no winter samples at beaches, so winter is barely
measured here.

**Reported, deciding nothing (coastal):**
- Unrounded daily mean: 1.58 °C. The value at the sample's own hour instead of the day's mean: 1.56 °C. Neither
  changes the verdict.
- By month (rows, RMSE, mean error): May 2,015, 2.14, −1.50; June 2,794, 1.98, −1.27; July 2,776, 1.69, −0.85;
  August 3,689, 1.27, −0.45; September 3,128, 1.00, −0.03. October and November (146 rows) 1.12 to 1.61, with the model
  slightly warm.
- By distance from the sampling point to its square: under 1 km 1.62, 1 to 2 km 1.59, 2 to 3 km 1.60. Distance does
  not explain the error.
- By the sample's hour: before 10:00, 178 rows, 1.20 °C, +0.26; 10:00 to 12:59, 10,693 rows, 1.46, −0.56; 13:00 to
  15:59, 3,554 rows, 1.97, −1.25; 16:00 on, 151 rows, 2.11, −1.38.
- By year (same route): Aug to Sep 2024 1.07 °C; 2025 1.50 °C; 2026 1.84 °C, mean error −1.05 °C. Same months
  compared: May 2025 −1.14 against May 2026 −1.96; the measured May mean was 14.8 °C in 2025 and 15.4 °C in 2026.

**What this says.** The model's sea at 1.5 km is colder than the water where the EA samples, by most in spring and
early summer and in the afternoon, and by almost nothing in September. That fits shallow water by the shore warming
faster in sun than the open sea square (inferred, not measured here). The figure is close enough in late summer and
autumn (about 1.0 to 1.3 °C) and not in May and June (about 2 °C). The provisional air-curve line claims 1.63 °C in
May to September on other rows (2023 to 2025, HadUK air), so this read does not show the sea model to be better than
what the page shows now, nor worse: the two were not scored on the same rows.

### Next deliverable: a frozen month offset, checked on the 2027 season

The error is mostly a seasonal offset, so the statement's fail branch applies: a corrected candidate, scored before it
is shown.

- **Frozen now:** [`data/research/sea_temp/offset_candidate.v1.json`](../data/research/sea_temp/offset_candidate.v1.json)
  (`sea-temp-offset-v1`). Add to the route's unrounded day mean, before rounding: May +1.49, June +1.28, July +0.85,
  August +0.46, September +0.03 °C; October to April −0.51 °C. Fitted on every coastal row above, so its in-sample
  figure (1.32 °C, mean error 0.00, 89.5% within 2 °C) is development, not evidence. The squares the route picked are
  frozen beside it ([`squares.v1.json`](../data/research/sea_temp/squares.v1.json)).
- **A development warning.** Fitted on 2024 to 2025 rows alone, the same kind of offset gave 1.49 °C on 2026 rows, mean
  error −0.47 °C (raw route on those rows 1.84 °C). It helped, but a warmer year left half the bias in place. Seen
  data, development only.
- **Why wait for 2027.** No unseen past remains: the model's archive starts on 4 Aug 2024 and every measured beach row
  since then was used in this read. A frozen-model backtest on held-out years is therefore not possible, and the 2027
  bathing season is the first data that can answer.
- **The 2027 check:** coastal water-days from 1 May to 30 September 2027, fetched as above, read once on or after
  **1 November 2027**. The same three conditions and gate, applied to `sea-temp-offset-v1`, which must also have a
  lower RMSE than the raw route on the same rows. A pass ships the line behind the switch (off by default). A fail
  archives the offset and leaves the provisional line.
- **Not built:** the page line, the daily fetch script and the switch. The statement allows page code only on a pass.
  When a version passes, the decision for Ethan is unchanged: two repository secrets and a `site.yml` step, or a daily
  job on the Mac that uploads the file.
- **Still open:** CCO / National Network buoys (sea temperature at 0.5 m) need an API key by form, which is Ethan's
  step. They would add winter rows, which the EA archive barely has.
- **Waves** (`cmems_mod_nws_wav_anfc_1.5km_PT1H-i`) can now start on this pattern. Their measured check needs the CCO
  buoys, because the EA does not sample waves, so they wait on the same key.

### Shipped by Ethan's decision, 7 December 2026, though condition 1 failed

Ethan, 7 Dec 2026, after reading the result: "i want to add the sea temp/ even if error is a tiny bit above our
arbiturary cut off value". So the raw route is shown, though condition 1 failed (1.60 °C against 1.5). The verdict
above stays "fails as stated" and the bar is not changed. This reverses the statement's fail branch ("no page code") by
the owner's decision. It is not a pass.

- **What is shown.** At the 368 English coastal waters this read scored (`data/raw/sea_temp_waters.json`, each with
  the square the route picked): "Sea about N °C on Tue 8 Dec (Copernicus sea model, its day average under 1 km off this
  beach; not measured at the beach). Next days: ...", with the measured error in the same line. It takes the place of
  the provisional air-curve line on the beach's coverage row and its page. The page's notes give the check's numbers,
  that it missed the bar, and the Copernicus credit with its DOI.
- **Not shown:** estuaries (1.76 °C) and waters outside England keep the provisional line. The month offset
  `sea-temp-offset-v1` is not used; it stays frozen for its 2027 read.
- **Data path.** `scripts/make_sea_temp.py` makes one small daily file. The build reads it from `DIPCAST_SEA_TEMP`, a
  path or an https URL. Unset, missing, over 48 hours old or without today: the provisional line shows. Where the daily
  fetch runs is Ethan's choice (see the PR).
- **The 2027 read is unchanged.** If `sea-temp-offset-v1` passes on the 2027 season, it can replace the raw figure.
  If it fails, the raw figure stays as Ethan decided, with its error said.
