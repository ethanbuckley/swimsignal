# The sea temperature against the same weeks in past years: check protocol (20 December 2026)

Idea 9 of the wildlife brief, for the sea. This protocol was written and committed before any value below was read.
Its thresholds do not change after the run. A failed check ships nothing, and the result is recorded here as it came.

## The question

A beach page shows the Copernicus North West Shelf forecast model's sea temperature for today (`src/dipcast/sea_temp.py`,
dataset `cmems_mod_nws_phy-sst_anfc_1.5km-2D_PT1H-i`, the UK-day mean of its hourly values at the water's frozen square).
That model's archive starts on 2 August 2024, which is two winters: too few years for a same-weeks baseline (the river and
lake tiles need at least 3 and 5 years).

The same Met Office model family has a reanalysis back to 1993 (`NWSHELF_MULTIYEAR_PHY_004_009`, 7 km grid). The question
is narrow: **does the reanalysis give past values close enough to today's forecast-model figure that "warmer than 9 in 10
days in the same weeks of 2006 to 2025" is a fair comparison?** This is not a check of whether either model is right
about the real sea. That was checked separately (docs/SEA-TEMPERATURE-CHECK-2026-12.md: RMSE 1.6 °C against measured
sea temperatures, bias −0.72 °C), and the page already says the figure is a model's, not a measurement.

## Data

All read from Copernicus Marine's open ARCO store (`s3.waw3-1.cloudferro.com`, the geo-chunked Zarr copies the
Copernicus Marine Toolbox itself reads), with no login. Use is under the Copernicus Marine Service licence and credit,
as the site's existing sea temperature line uses them. Ethan holds a Copernicus Marine account. About 100 MB is read
once. Nothing is stored except the result file.

- Past: `cmems_mod_nws_phy-t_my_7km-3D_P1D-m_202012`, daily means, the surface level (elevation 0).
- Forecast model, daily: `cmems_mod_nws_phy-tem_anfc_1.5km-3D_P1D-m_202511`, the surface level, valid from 2 August 2024.
- Forecast model, hourly (the figure on the page): `cmems_mod_nws_phy-sst_anfc_1.5km-2D_PT1H-i_202511`.

## Method, fixed

1. **Each water's square.** The forecast model's square is the frozen one in `data/raw/sea_temp_waters.json` (368 waters).
   Its reanalysis square is the nearest 7 km square to that centre that has values (is sea), within 10 km. None within
   10 km: no baseline for that water.
2. **Baseline.** Reanalysis days from 1 January 2006 to 31 December 2025. For each day of the year, every day within 15
   days either side; a year counts with at least 10 such days; at least 5 years or no baseline. The 10th, 50th and 90th
   percentiles, the number of days and the years. The same rules as the lake level baseline
   (`scripts/make_lake_level_usual.py`). 2025 and before, so no 2026 day is in its own baseline.
3. **Same figure.** The daily forecast-model dataset must match the page's figure, the UK-day mean of the hourly one.
   This uses one hourly time chunk (3,720 hours, the first chunk of valid hours, which starts at 01:00 UTC on 4 August
   2024; corrected before the run from "from 2 August") at the waters in 3 spatial chunks, chosen as the first 3 in
   sorted order of chunk index. Only whole UK days count. Pass if the median absolute difference is at most 0.05 °C and the 95th
   percentile at most 0.2 °C. Fail: stop, and ship nothing.
4. **Agreement, per water.** For each day from 2 August 2024 to 30 September 2026 that both have, d = forecast-model
   daily value at its square minus reanalysis daily value at the water's reanalysis square. A water passes if it has at
   least 365 such days, |median d| is at most 0.3 °C and the 90th percentile of |d| is at most 1.0 °C.
5. **Release rule.** If at least half of the 368 waters pass step 4 (and step 3 passed), the baseline ships for the
   waters that pass, and only those. Otherwise nothing ships and this file records the failure.

Why these numbers: the river and lake tiles' middle range is the 10th to 90th percentile. For the sea in a 31-day window
over 20 years that range is expected to be a few degrees wide, so a steady offset of 0.3 °C moves the word only for a
figure within 0.3 °C of a line. 1.0 °C for 9 in 10 days allows the day-to-day differences of a 7 km and a 1.5 km grid
near a coast without allowing a different sea.

## What the page would say

The same three words as the river tile, "Colder", "Warmer" or "Middle range", against the reanalysis's days in the same
weeks, naming the years and the days counted. The page says both are model values, not measurements; that the past
values come from an older run of the same model family on a coarser grid; that 20 years carry a warming trend, so the
early years were cooler; and nothing about safety, jellyfish, water quality or cold-water shock.

## Result

Not yet run.
