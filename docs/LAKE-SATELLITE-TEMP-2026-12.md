# Satellite lake surface temperature: a dated reading for lake pages

Written 14 December 2026 against main `5aa67d2e`. Asked by Ethan through the overnight session ("satellite readings
would be super cool as well if we can"). This is an **observation feature**: a dated reading of the lake's surface on
the day a satellite saw it clear, never a forecast and never part of an issued estimate or a level.

**This statement is committed and pushed before the fetch script exists and before any image is read.** Results go
below the line at the end. Nothing above the line changes after a result is seen; any change is a dated amendment,
with both results kept. Nothing here changes a page, an issued estimate, a frozen window or the 2027 primary
evaluation. The comparison uses Environment Agency lake readings that earlier lake work has already seen (#414, #419,
#698, #902, #936, #959), so it is **development evidence**. No model is fitted to them here: the satellite reading
is compared as it comes.

Script: `scripts/lake_satellite_temp.py`. Tests: `tests/test_lake_satellite_temp.py`.

## 1. Which source

Checked on 14 December 2026. "Checked" means read from the source named; "inferred" means not checked.

| Source | Pixel | Delay to use | History | Licence | UK lakes |
|---|---|---|---|---|---|
| C3S lake surface water temperature (CDS `satellite-lake-water-temperature`) | 1 km class sensors (ATSR, AVHRR, MODIS, SLSTR), on a regular grid | About a year: the newest version (4.5.2) runs to December 2025 in the CDS form's constraints (checked) | From June 1995 (checked) | CC-BY-4.0 (checked, catalogue) | Built on the GloboLakes and ESA CCI lake lists (checked, catalogue). The CCI Lakes v3.0 list of 2,024 lakes has no English lake (checked in #959). That C3S uses the same lakes is inferred |
| Copernicus Land LSWT (Sentinel-3 SLSTR) | 1 km, 10-day composites | Near real time | From 2016 | Copernicus free and open | Inferred to use the same lake list, from a search summary of its manual; the manual page returned HTTP 503 twice. A 1 km cell holds only water at very few listed places (Windermere, Ullswater, Rutland Water, by area) |
| Landsat 8 and 9 Collection 2 Level-2 surface temperature (USGS), read through Microsoft Planetary Computer | 100 m thermal sensor, delivered on a 30 m grid (checked, item metadata) | Catalogue date minus image date, England, 15 Aug to 14 Dec 2026, 429 scenes: median 12 days (Tier 1) and 10 days (Tier 2); 1 in 10 within 2 to 3 days; 9 in 10 within 21 to 27 days (checked) | Landsat 8 from April 2013; Landsat 9 launched September 2021 | US public domain; USGS asks for the credit "Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey" (USGS Level-2 and data citation pages). Planetary Computer serves it with an anonymous token: no account, no key | Any lake big enough to hold pixels 100 m from its shore. Each place is imaged about every 8 days with both satellites, more often where neighbouring paths overlap; cloud decides the rest |

**Choice: Landsat 8 and 9.** It is the only one of the three that is recent enough for a dated line and fine enough
for the listed lakes. C3S cannot give a recent reading (a year late) and probably has no English lake. Copernicus Land
LSWT, if it covers any listed lake, sees only the three largest in whole 1 km cells. The CDS key in `~/.cdsapirc` is
not used: nothing from the CDS is needed. ECOSTRESS (70 m) needs a NASA Earthdata account, so it is not used.

Access, checked on 14 December with 7 probe requests to Planetary Computer (about 580 KB) and 3 to the CDS catalogue
(about 51 KB): the Planetary Computer STAC search
(`planetarycomputer.microsoft.com/api/stac/v1/search`, collection `landsat-c2-l2`) returns each scene's footprint,
cloud cover, projection and the links to its surface temperature (`lwir11`, `ST_B10`) and pixel quality (`qa_pixel`)
files; its `fields` option cuts a summer of England scenes to 224 KB. The files are tiled GeoTIFFs (deflate, 256 px
tiles, uint16) that the zlib-only reader `scripts/lake_algae_sat_eval/cog.py` already reads; their headers fit in the
first 16 KB. A surface temperature tile is about 57 KB, a quality tile about 4 KB. The token comes from
`planetarycomputer.microsoft.com/api/sas/v1/token/landsateuwest/landsat-c2`, lasts about an hour, and goes in the
query string; the request ledger never records it.

## 2. What is compared

**Environment Agency lake readings, same day.** From the cached readings, read only:

- summer: `lake-test/work/features.parquet` (May to September, 2000 to 2026), rows from 11 April 2013 on;
- winter: `winter-2026-11/score-lakes/rows.parquet` (October to April, 21 October 2020 to 28 April 2023).

Only rows whose lake has a WFD outline in `data/processed/lakes.parquet` count: the satellite reading needs the
outline. The unit is a **lake-day**: the mean of that day's EA readings at the lake. The cache has no time of day and
no sampling depth. Landsat passes over England at about 11:00 UTC. The satellite reads the surface skin (the top
fraction of a millimetre); the EA reading is a sample of the water, so a gap is expected and is what is measured.

**The satellite reading of a lake on a day**, rules fixed here:

1. The scenes taken that day whose footprint holds the whole outline. A scene whose cloud cover is 100.00% is not
   read (no clear pixel anywhere).
2. The outline, moved into the scene's UTM grid and shrunk by **100 m** (one thermal pixel), so a counted pixel is
   not mixed with the shore. Pixels whose centre is inside count.
3. A pixel counts if its quality bits say not fill, not dilated cloud, not cirrus, not cloud, not cloud shadow, not
   snow, clear, and **water**; and its surface temperature is not the fill value 0.
4. A reading exists only with at least **10** such pixels and at least **half** of the shrunk outline's pixels.
5. The reading is the **median** of those pixels, in °C: `DN × 0.00341802 + 149 − 273.15`.
6. Two scenes of one day (neighbouring rows of one path): the one with more counted pixels.

The quality file is read first; the temperature file only where step 4 can pass. The 15 lakes linked to listed
places in `data/research/lake_temperature_obs.v1.json` are read first, then the rest.

## 3. Conditions, fixed before any image is read

`gap = satellite reading − EA lake-day mean`. The shown figure is the reading in whole degrees, as the site shows
water temperature; the **shown gap** is `round(reading) − EA`. Intervals are 90%, from a bootstrap over lakes (whole
lakes resampled), 2,000 draws, seed 20261214.

- **Gate:** at least **100 lake-days at 15 lakes**. Under that, the verdict is "too few to judge" and no line is built.
- **Condition 1, close enough to show:** 9 in 10 shown gaps within X °C, with the upper end of X's interval
  **≤ 3.0 °C**. This is the bar the lake estimate is held to (#936, #959, condition 2).
- **Condition 2, no large bias:** the mean gap's interval lies **inside −1.0 to +1.0 °C**.

Both pass: the line is built, **behind a switch that is off by default**, because this is development evidence on
seen readings. Turning it on is Ethan's decision. Either fails: no line; the result is recorded and the next step
named.

Reported whatever the verdict: per lake with 3 or more lake-days, the count, mean gap, its standard deviation and the
median; pooled mean, standard deviation, RMSE, mean absolute gap, the share within 1 °C and within 2 °C; summer and
winter apart. **A lake with 5 or more lake-days whose own mean gap is beyond ±2.0 °C gets no line**, whatever the
pooled result. Context, not a condition: the live lake estimate's 9 in 10 on the same lake-days, where the cached
inputs give one. Exploratory, chosen after looking and labelled so: gap by month, by lake area, Landsat 8 against 9,
and a 200 m shrink.

## 4. The line, if it is built

Wording to start from (Ethan's brief): "Satellite reading, Tuesday 9 December: 7 °C at the surface". Rules:

- No line without a reading from the last **14 days** (image date to the page's build). Missing imagery is not a
  reading, and the line never says the lake is cold, warm or anything else when there is none.
- Never on a forecast day, never in an issued estimate, a level, an alert or a comparison.
- Each layout and wording choice is marked new, already decided or reversing, after reading `docs/DESIGN.md`.

## 5. Size, before any download

**Search.** 14 summer searches (May to September 2013 to 2026, England and Wales box) and one winter search
(October 2020 to April 2023), with `fields`: about 6,600 scenes, about **20 requests and 6 MB**, one request a second,
under a minute.

**Reads.** Expected lake-days with an outline: about 2,500 summer and 300 winter. Landsat sees a given lake on about 1
day in 8 (from 2022, both satellites) to 1 in 16 (Landsat 8 alone), more where paths overlap: about **340 lake-day
candidates**, about 240 after dropping 100% cloudy scenes. A quality read is a 16 KB header (once per scene) plus one
or two tile reads, about 2.5 requests and 30 KB. A temperature read, for the roughly 35% that may pass step 4, is a
16 KB header plus 1 to 3 tiles of about 57 KB, about 2.5 requests and 130 KB. Together about **800 requests and
20 MB**. Reads from the file store run 8 at a time with no pause; wall time a few minutes.

**Caps,** in the script before its first request, enforced on every request, kept in a ledger (one line per request,
URL without the token): **3,000 requests and 200 MB a run; 6,000 requests and 400 MB over all runs.** Hosts allowed:
`planetarycomputer.microsoft.com` and `landsateuwest.blob.core.windows.net` only. Stop at once on HTTP 429, any 5xx
or any status other than 200 and 206; nothing is retried. No header carries a credential.

**Keeping it fresh, if built** (written here, not set up): one search of the last 30 days over the listed lakes and
the reads for scenes not read before (a cache keyed by scene and lake), about 20 to 60 requests and 2 to 5 MB a day.

## Run log

1. 14 December: sources checked with 10 probe requests (above). Statement written before the script.
