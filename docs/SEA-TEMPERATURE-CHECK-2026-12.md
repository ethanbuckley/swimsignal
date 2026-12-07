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

Not yet read.
