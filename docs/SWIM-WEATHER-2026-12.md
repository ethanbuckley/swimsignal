# Swimming weather and lake wind: what can be shown, and how (December 2026)

Two components for a place's page, working on saved, real records from 21 December 2026. Nothing is on the live site.
Screenshots are in `prototypes/swim-weather-2026-12/screenshots/`.

- **Pick a day and an hour** is one strip of six days that scrolls sideways, so it always reaches a weekend. Choose Saturday
  and 08:00, and the figures for that hour stand above it. They come in three groups that are never mixed:
  - **The hour:** wind, gusts, direction, rain, air temperature, cloud, UV, and at a beach waves and the next tide.
  - **The whole day:** the sewage spill forecast, water temperature and daylight.
  - **The latest reports:** reported spills, flood alerts, bathing advice and the river or lake level. The heading says they
    are not a forecast for the hour picked.
- **What the wind crosses to reach you** is a map of a lake. It shows how much open water, and how much high land, lies
  upwind of each part, for the hour picked or any direction the reader turns the wind to.

**The main finding is a negative one.** We joined the lake's shape and the hills into one shelter estimate and tested it against
four buoys. It failed ([the test](LAKE-WIND-EXPOSURE-2026-12.md)). So the map shows the two shapes on their own. It gives no
wind speed for a part of a lake, no wave height on a lake and no shelter or safety score.

Code: `prototypes/swim-weather-2026-12/` (components and page), `scripts/wind_exposure/` (data and the test). Tests:
`tests/site_swim_weather.test.cjs`, `tests/test_wind_exposure.py`.

## What was there already

| Asked for | On the site today | What this does |
|---|---|---|
| Rain | Hourly, from Open-Meteo's API | How much in each hour, on the shared clock |
| Chance of rain | Not shown | How many of the Met Office's 3 other forecast runs have rain |
| Wind and gusts | The day's strongest, with one direction | Each hour |
| Air temperature | The day's high | Each hour |
| Water temperature | A sensor where there is one, else the site's estimate; a sea model at beaches | Copied, never worked out again |
| Sunrise and sunset | Yes (`daylight.py`) | Reused, with the dark hours shaded |
| UV | The day's highest, from high upwards | Each hour, at any level |
| Cloud | Not shown | Each hour |
| Tide times | Yes (`tide_gauge.py`) | Reused, with their measured error |
| Waves and swell | Written but off (`waves_ahead.py`) | Height, time between waves and direction, from a coarser model |
| River and lake level | Yes | Reused: the last 48 hours |
| Daily spill forecast | Five days, one level a day | Reused. Shown for the day, never for an hour, with the likeliest overflow and its chance |
| Reported spills | Yes | Reused: discharging now, and stopped in the 48 hours before |
| Flood alerts, bathing notices | Yes | Reused. A notice goes above everything else |
| Water upwind of a lake place | Eight directions, one sentence (`lake_fetch`, `shoreSaid`) | The whole lake, 24 directions, and the land as well |

## The forecast source, its limits and its cost

The site may make 9,000 of Open-Meteo's 10,000 free calls a day and is close to that. The free API is also for non-commercial use
only. So this uses neither. Open-Meteo publishes the same database as files in a public bucket
([AWS Open Data](https://registry.opendata.aws/open-meteo/)), and one place can be read out of a file without the rest.

| | Measured on 21 December |
|---|---|
| API calls used | none |
| 15 points, six days from both models, waves at one point, and the site's own files | under 35 seconds |
| 60 points, 1 variable, 48 hours | 6 seconds, six at a time |
| All 142 listed places, 8 variables | about 2 minutes for 48 hours from the 2 km model, scaled up from the line above, not run |
| Cost | £0 |

It needs two Python packages the site does not have (`omfiles`, `s3fs`). They are not added to `pyproject.toml` here.

**It would also free some of the daily ration.** The site's daily weather figures cost one call a place, refreshed every three
hours: up to about 1,100 calls a day for 142 places (worked out, not measured). They could come from the same files.

**Two questions to settle before a commercial release.**

1. The bucket's registry entry gives CC BY 4.0 and states no non-commercial rule. That rule is on the API. This is our
   reading of the page, not an answer from Open-Meteo.
2. The Met Office publishes these forecasts as CC BY-SA 4.0. Its share-alike term may reach the values Open-Meteo passes on. If it
   does, the forecast file the site publishes may have to carry the same licence. The files say nothing on this.

The Met Office calls its own free bucket unsupported and advises against critical business use. Open-Meteo's bucket
promises no uptime either. A build that cannot read it must keep the figures it has now.

## What each figure is

| Figure | Kind | From | Known limit |
|---|---|---|---|
| Wind, gust, air, cloud, rain, UV: about the first two days | forecast | Met Office 2 km model | One figure for each 2 km square. Not compared with stations here |
| The same without UV: the days after | forecast | Met Office 10 km model | A 10 km square can hold a lake and a fell. Its rain at this range is one figure for three hours, and the card says so |
| UV after the first two days | forecast | The site's daily highest, five days | One figure a day. After that it is not known |
| Sewage spills | forecast | The site's own | One level for a whole day, five days. None for beaches. The chance shown is for the single likeliest overflow, not for any spill at all |
| Reported spills | reported | Water companies' monitors | A monitor with no reading is counted as not known. A report says a discharge happened, not what is in the water |
| Flood alerts | official | Environment Agency | Not read for beaches here |
| Bathing advice | official | Environment Agency | The build cannot read the current list, so the card says "Not read" and links to it. It never says there is none |
| "None of 3 other forecast runs have rain" | forecast | Met Office ensemble | Three runs can only say 0, 1, 2 or 3. It is not shown as a percentage, because 33% would look more exact than it is |
| Waves | forecast | Météo-France and Copernicus, about 8 km | The nearest sea point to Combe Martin is 10 km out. **Not checked at any beach** |
| Sea temperature | forecast | Copernicus | The day's average, about 1 km off the beach. Three days |
| Tide times | estimate | The site's own | 9 times in 10 within 14 minutes at Ilfracombe |
| Lake and river temperature | estimate | The site's own | Typically within 2 °C. Rivers have four days ahead. Lakes have today only, so a later day says not known |
| River and lake level | measured | Environment Agency | The gauge can be some way off, and the page says how far |
| Sunrise and sunset | worked out | The sun's position | Hills are ignored |
| Water upwind, land upwind | shape on a map | Environment Agency outlines, OS Terrain 50 | Unvalidated as a guide to wind |

The saved wave directions in the file were the way waves travel, not the way they come from. We compared five points with
the European Centre's model: heights and periods agreed and directions stood 173 to 180 degrees apart. The data step now turns
them round, and a test holds it. If the bucket's convention ever changes, this would silently be wrong, so the build should
repeat that comparison.

## The lake wind idea, tested

The question was whether the shape of a lake and its hills can say where the wind is weaker. The measure of success was fixed and
pushed before any buoy was compared.

| | Result |
|---|---|
| Direction matters | Yes. The same regional wind reached a buoy at between a fifth and one and a half times its strength |
| The joined estimate, on lakes it had not seen | Did worse than ignoring direction: -0.11 of the variance explained (95% interval -0.16 to -0.02) |
| Windermere, south basin | Worked well (0.63) |
| Blelham Tarn, Esthwaite Water | Worked a little (0.27, 0.09) |
| Bassenthwaite Lake | The wrong way round (-1.79) |

At Bassenthwaite an east wind comes over Skiddaw, and land stands 11.6 degrees above the water. The estimate said the wind
would be weaker. The buoy read 1.41 times the regional wind. Wind can speed up as it comes down a hill. The regional
wind may also be wrong there. This test cannot tell which.

It would be easy to show Windermere alone, where it worked. That would be choosing the lake after seeing the answer.

**Four limits of the test itself.** The buoys' positions and wind directions are not in the files, so we assumed each buoy sat at the
point furthest from any shore. Averaging over all open water instead gave 0.34, so that assumption matters. All four lakes are in
one district. No buoy is near a shore, where people swim. The one shore station we had came out at -0.54.

**What would move it forward.** The buoys' positions and any record of wind direction, both held by UKCEH. Then a new
test, stated first and scored on lakes not used here. A cheap wind meter at two shores of one lake for a month would answer the
swimmer's question more directly than any model. Neither has been started.

## The "sheltered" line on the live site

Lake pages could say "The north shore is sheltered" or "Sheltered shore here" (`levels.js`, `shoreSaid`). That rested on open water
alone. The buoy test does not show the line to be wrong, but it does show that the word can be wrong when wind comes over high
land. It may also be read as "safer", though wind off the land carries a float or a board away from the shore. Ethan agreed on
21 December 2026 to state the wind and the distance across the water only. Pull request 1109 makes that change.

## Fitting it to the redesign

For the owner of the shared frontend files. Each step stands on its own.

1. **The hourly part, all places.** Load `swim-hours.js` and `swim-weather.css`, give the script an empty element, and call
   `SwimHours.mount(element, forecast, place, { nameOf, within: true })`. It replaces the wind, air, UV and sunset cells, so take those out or
   the page says them twice. The page's own answer for the day stays the main one: this shows the spill forecast alone, and the
   page's level also counts a poor rating, a sample or algae. If the two differ, pass the page's level in.
   Its place on the Waterline page is agreed with that design's owner: first in "Above the water" (`.w-above`), under the
   heading. It stands in for `${above}` in `pnPlaceHtml`, which stays as the fallback when a place has no hourly data.
   `rainDaysTile` and the "since yesterday" slot stay after it, and the five days at the top keep their one line of weather.
   The hour and day picked are filled in ink. It lands as its own change on `claude/design-overhaul`, once Ethan has seen the redesign.
   Settle then: water temperature and spill reports also stand elsewhere on that page, so one of the two should go.
2. **The data step.** Run `forecast.py`'s reading in the site build once for each Met Office run (four a day), into one small file a place:
   about 7 kB each, or 2 kB compressed. Build it beside the current figures for two weeks and compare
   them before showing it. Keep the last good file, and say its age when it is over 12 hours old.
3. **The lake map, for lakes with a listed place.** `LakeWind.mount(element, lake, { image, spot, wind })`, loaded when a reader
   opens it. The shapes never change, so they are built once and stored. Pass `setWind` the hour picked in the timeline.
4. **Fill the two gaps at the weekend.** On a Monday, Saturday is day six: past the five-day spill forecast, and past any lake
   temperature. The page says so. Carrying the spill forecast to a sixth day needs its own check first.
5. **Not yet:** waves at beaches, until they are compared with buoys as `WAVES-AHEAD` did for the finer model.
   Any wind figure for part of a lake.

Colours come from the site's variables. The `--sw-` names on `.sw` restyle all the parts. No colour kept for risk is used.

| Size, compressed | |
|---|---|
| `swim-hours.js`, `lake-wind.js`, `swim-weather.css` | 9, 6 and 3 kB |
| One lake: shapes and picture | 53 and 41 kB for Windermere, the largest |

Design marks (docs/DESIGN.md's rule). **New:** the six-day strip and its three groups, UV by the hour, the lake map, the two upwind shapes, rain said as runs out of three.
**Already decided:** no score or verdict on a swim, tide times with their error, no lake wave height, UK clock times,
each figure's kind said. **Reversing:** UV below "high" is shown here because the hours need a figure (the site leaves it out);
`shoreSaid`'s "sheltered", in pull request 1109. DESIGN.md is unchanged by this branch.

## Checked

- 23 Python tests and 16 Node tests on the shapes, the join of the two models, missing figures, the words and every saved file,
  at every hour of the six days.
- Headless Chrome at 320, 390, 768, 1,280 and 1,440 px on six places and six lakes: no sideways scroll and no script error.
- axe-core 4 found no failure at 320, 390 and 1,280 px, with the tables open.
- The hour and wind sliders by keyboard. With reduced motion set, the wind does not move until the reader presses Play.
- In the first build, Millerground's hourly wind, gusts and high temperature agreed with the site's own daily figures for 22 and 23 December.

**Not checked.** Safari and Firefox, a real phone, a screen reader, whether swimmers understand it, the forecasts against
weather stations, and a summer day. "Water upwind" is a new idea for most readers. Test with a few swimmers whether they read "little water upwind"
as "safe", which it does not say.

## Making it again

```
uv run --with omfiles --with s3fs python scripts/wind_exposure/forecast.py <the site's spots-lite.json> OUT.json
uv run python scripts/wind_exposure/build.py <OS Terrain 50 zip> <folder>
```

## Sources and licences

| Data | From | Licence |
|---|---|---|
| Hourly weather | Met Office, through the Open-Meteo Weather API Database | CC BY-SA 4.0; CC BY 4.0. See the question above |
| Waves | Météo-France and Copernicus Marine, through the same | CC BY 4.0; Copernicus Marine terms |
| Sea temperature, tide times | Copernicus Marine Service Information | Copernicus Marine terms |
| Reported spills | Water companies, National Storm Overflow Hub | CC BY 4.0 |
| Lake outlines, levels, flood alerts, bathing notices | Environment Agency | OGL v3.0 |
| Height of the land | OS Terrain 50 | OGL v3.0 |
| Lake buoys | UK Centre for Ecology & Hydrology | OGL v3.0 |
| Regional wind in the test | ERA5, Copernicus Climate Change Service | CC BY 4.0 |
