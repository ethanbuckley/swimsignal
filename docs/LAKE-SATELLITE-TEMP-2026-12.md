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
2. 14 December, 15:23 UTC: search, 17 requests, 7.6 MB, 7,939 scenes (estimate: about 20 requests, 6 MB, 6,600
   scenes). The first read then stopped before any image request: 133 scenes from 2026 give their projection as
   `proj:code`, not `proj:epsg`. Fixed in `scripts/lake_satellite_temp.py` (`epsg_of`, with a test; a scene with no
   known grid is never read), and the search run again: 17 requests, 7.6 MB, the same 7,939 scenes.
3. Read: 3,885 lake-days with an outline (not the 2,800 estimated), 682 lake-scene candidates in 441 scenes (not 340).
   1,318 requests, 25.0 MB, 8 seconds; no cap reached and nothing stopped. 103 candidates had no pixel left after the
   100 m shrink. One quality file could not be parsed (`LC08_L2SP_205022_20221026_02_T1`, Derwent Water): no reading
   from it. 102 readings.
4. Score, offline. Input hashes before and after: unchanged.
5. `latest`, once, to measure what keeping a line fresh costs (section 5); it changes nothing anywhere: 30 scenes in
   the last 30 days, 51 lake-scene reads, 94 requests, 1.6 MB.

All runs together: 1,446 requests and 41.8 MB (caps 6,000 and 400 MB), plus the 10 probes.

---

## Results (14 December 2026): too few to judge, so no line

**92 lake-days at 47 lakes**, under the gate of 100 at 15. By the statement, the verdict is "too few to judge" and no
line is built. Development evidence: the EA readings have been seen by earlier lake work, though nothing here was
fitted to them. Full output: `docs/LAKE-SATELLITE-TEMP-2026-12-score.json`.

| Lake-days | n | Mean gap, °C | SD | RMSE | 9 in 10 shown within |
|---|---|---|---|---|---|
| All | 92 | **+0.65** [+0.35, +0.94] | 1.74 | 1.84 | **3.1** [2.6, 3.7] |
| Summer, May to September 2013-26 | 79 | +0.85 | 1.74 | 1.93 | 3.1 |
| Winter, October to April 2020-23 | 13 | −0.59 | 1.12 | 1.22 | 2.4 |
| Linked lakes | 16 | +0.81 | 1.72 | 1.85 | 2.8 |
| Context: the live estimate on the same 92 days | 92 | −0.18 | 2.00 | 2.00 | 3.2 |

The gap is satellite minus EA. Had the gate passed, condition 1 would have failed (upper end 3.7, against 3.0) and
condition 2 would have passed (+0.35 to +0.94, inside ±1.0). Read plainly: the satellite reads **warmer than the EA
sample in summer, by about 0.9 °C**, and the spread around that is about 1.7 °C. That the summer gap is a sunlit
late-morning surface warming above the sampled water, and the winter one a cool skin, is inferred, not tested.

Per lake, the 10 with 3 or more lake-days (no lake with 5 or more is beyond ±2.0 °C):

| Lake | Linked | Lake-days | Mean gap | SD | Median |
|---|---|---|---|---|---|
| North Point Lake, Rye golf club | no | 6 | −0.10 | 2.35 | −0.31 |
| Ormesby Broad | no | 5 | +1.71 | 1.29 | +1.68 |
| Rollesby Broad | no | 5 | +1.28 | 0.75 | +1.30 |
| Ormesby Little Broad | no | 5 | +0.98 | 0.91 | +1.00 |
| Filby Broad | no | 5 | +1.01 | 0.81 | +1.45 |
| Wraysbury II Gravel Pit / Wellapool Lake | no | 5 | −0.32 | 2.02 | −0.14 |
| Derwent Water | yes | 4 | −0.32 | 2.20 | −0.66 |
| Hickling Broad | no | 3 | +0.35 | 2.20 | +0.58 |
| Horsey Mere | no | 3 | +0.34 | 1.82 | +0.02 |
| Manor, Fleet, Abbey, St Ann's Lakes at Thorpe Park | no | 3 | +0.03 | 2.21 | +0.10 |

26 of the 47 lakes have one lake-day. Ormesby, Rollesby, Ormesby Little and Filby are one joined water (the Trinity
Broads), sampled on the same days, so the lake bootstrap counts them as four when they are close to one; the
intervals above are a little narrow for that.

**Why so few.** 579 lake-scene reads had pixels after the shrink; 102 (18%) passed the cloud rule. A lake needs about
0.12 km² to keep 10 pixels 100 m from its shore (the smallest with a reading was 0.12 km²).

**Exploratory, chosen after looking:**

- Against the live estimate on the same days: RMSE difference (satellite minus live) −0.16 [−0.49, +0.19]; 9 in 10
  difference −0.12 [−1.2, +0.67]. A raw satellite figure is not shown to be closer to the EA readings than the
  estimate, nor further.
- **Their errors are unrelated** (correlation 0.0 between the satellite gap and the estimate's gap). The plain mean of
  the two on the same day: RMSE 1.34, 9 in 10 within 2.2 °C, bias +0.23; RMSE minus live −0.66 [−0.87, −0.43]. That
  uses the reading of the day itself. In use it reaches the catalogue a median 10 to 12 days later, so this is not
  yet a candidate result: it says where to look (Next).
- Summer with its own mean gap taken off (fitted on the same rows): 9 in 10 within 2.9 °C.
- By month, May to September: +0.68, +1.20, +1.05, +0.52 (SD 2.7), +0.63. By lake area: similar in every band.
  Landsat 8 (73 lake-days): +0.57, RMSE 1.67; Landsat 9 (19): +0.92, RMSE 2.39.
- A 200 m shrink keeps only 22 lake-days, no closer (9 in 10 within 3.0 °C).

**At the listed places today.** 25 of the 37 lake places map to 17 outlines; 12 have none (the Hampstead Heath ponds,
the Serpentine, Henleaze Lake, Colwick, Cotswold Country Park, Carding Mill Valley, Blea Tarn, Loughrigg Tarn, and
the Buttermere and Ullswater, Pooley Bridge pins, more than 300 m from an outline). The `latest` run of 14 December
found clear readings at 6 lakes in the last 30 days: Ullswater 6.7 °C, Brothers Water 4.6, Bassenthwaite Lake 4.3
and Loweswater 4.0 (23 November), Frensham Great Pond 5.7 (18 November), Semer Water 3.5 (16 November). All are over
14 days old, so with the rule no listed place would show a line today.

## What it needs to stay fresh (not set up)

Measured on the one `latest` run: from an empty cache, 94 requests and 1.6 MB in under a minute for every listed
lake. A daily run with the cache (each scene and lake read once) would read only scenes new since the day before:
inferred, 10 to 40 requests and under 1 MB a day. No account, no key and no charge: Planetary Computer serves the
token anonymously. Two ways, either Ethan's to choose:

- **The site build** (`site.yml`): one more step, under a minute, with the cache kept between builds the way the poll
  history is kept in the state release. No new scheduler.
- **A Mac launchd job** like `uk.swimsignal.sea-temp`, writing a release asset the build reads. Runs only while the
  Mac is on.

Either way the build would need a reader behind a switch, off by default, and the line wording approved first.

## What it means

- A satellite reading of a lake's surface is available, free and without an account, for lakes from about 0.12 km²,
  on clear days only: 18% of the reads here.
- Shown alone in whole degrees, it is no closer to the EA's readings than the estimate already on the page, and its
  summer reading is about 0.9 °C warmer than the sampled water. With 92 lake-days the observation line cannot be
  judged, and on these numbers it would most likely miss the 3.0 °C bar anyway. **No line is built.**
- Its errors and the estimate's are unrelated, so the reading is most useful as an input to the estimate, not as a
  line of its own.

## Next

- **Owner: the lake temperature work (Research chat, LAKE-TEMP). By 31 January 2027.** L4-sat: the lake estimate
  corrected by the newest clear satellite reading **available at issue time** (usable only from its catalogue date,
  which the search must then return), the offset shrunk with its age. Stated first, forward-chained on the EA
  lake-days 2013-26, against the live estimate, with #936's conditions; this is #959's L4 (an in-season reading) with
  a satellite reading in place of the EA one, which a lake without an EA sample can still have. Size before any
  fetch: it needs every clear scene of the scored lakes, where this run read the EA days alone.
- The observation line comes back only if a corrected reading passes, or if more lake-days (EA readings for the
  winters outside 2020-23) take the raw reading past the gate and the bar. A line would still need Ethan's wording
  and the switch.
