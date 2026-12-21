# Swimming weather and lake wind: what can be shown, and how (December 2026)

Two components for a place's page, working on saved, real records from 21 December 2026. Nothing is on the live site.
Screenshots are in `prototypes/swim-weather-2026-12/screenshots/`.

- **The next two days, hour by hour** puts rain, wind, gusts, air temperature, cloud, UV, daylight, waves and tide times on
  one clock. Water temperature and river or lake level sit beside them. Each figure says if it is a forecast, a
  measurement or an estimate.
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
| Rain | Hourly, from Open-Meteo's API | Same hours, on the shared clock |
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
| Water upwind of a lake place | Eight directions, one sentence (`lake_fetch`, `shoreSaid`) | The whole lake, 24 directions, and the land as well |

## The forecast source, its limits and its cost

The site may make 9,000 of Open-Meteo's 10,000 free calls a day and is close to that. The free API is also for non-commercial use
only. So this uses neither. Open-Meteo publishes the same database as files in a public bucket
([AWS Open Data](https://registry.opendata.aws/open-meteo/)), and one place can be read out of a file without the rest.

| | Measured on 21 December |
|---|---|
| API calls used | none |
| 14 points, 8 variables, 48 hours, and waves at one point | 23 seconds |
| 60 points, 1 variable, 48 hours | 6 seconds, six at a time |
| All 142 listed places, 8 variables | about 2 minutes, scaled up from the line above, not run |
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
| Wind, gust, air, cloud, UV, rain | forecast | Met Office 2 km model | One figure for each 2 km square. Not compared with stations here |
| "None of 3 other forecast runs have rain" | forecast | Met Office ensemble | Three runs can only say 0, 1, 2 or 3. It is not shown as a percentage, because 33% would look more exact than it is |
| Waves | forecast | Météo-France and Copernicus, about 8 km | The nearest sea point to Combe Martin is 10 km out. **Not checked at any beach** |
| Sea temperature | forecast | Copernicus | The day's average, about 1 km off the beach |
| Tide times | estimate | The site's own | 9 times in 10 within 14 minutes at Ilfracombe |
| Lake and river temperature | estimate | The site's own | Typically within 2 °C |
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

## A line on the live site to look at again

At a lake place the site can say "The north shore is sheltered" or "Sheltered shore here" (`levels.js`, `shoreSaid`, 7 December).
It rests on open water alone. The buoy test is about hills and mid-lake wind, so it does not show that line to be wrong. But it does show
that "sheltered" can be the wrong word when wind comes over high land. "Sheltered" may also be read as "safer", though wind off
the land carries a float or a board away from the shore. The suggested wording gives the fact only:

- now: "Forecast wind from the north, across 5.2 km of water to here. The north shore is sheltered."
- suggested: "Forecast wind from the north, across 5.2 km of water to here."
- now: "Sheltered shore here". Suggested: "Wind off the land here".

This would reverse a decided line, so it needs Ethan's yes. No live file is changed.

## Fitting it to the redesign

For the owner of the shared frontend files. Each step stands on its own.

1. **The hourly part, all places.** Load `swim-hours.js` and `swim-weather.css`, give the script an empty element, and call
   `SwimHours.mount(element, forecast, place)`. It replaces the wind, air, UV and sunset cells, so take those out or the page
   says them twice. It has its own card with a white ground, made to sit on the Waterline page.
2. **The data step.** Run `forecast.py`'s reading in the site build once for each Met Office run (four a day), into one small file a place:
   about 3 kB each, or 5 kB compressed for the six here together. Build it beside the current figures for two weeks and compare
   them before showing it. Keep the last good file, and say its age when it is over 12 hours old.
3. **The lake map, for lakes with a listed place.** `LakeWind.mount(element, lake, { image, spot, wind })`, loaded when a reader
   opens it. The shapes never change, so they are built once and stored. Pass `setWind` the hour picked in the timeline.
4. **Not yet:** waves at beaches, until they are compared with buoys as `WAVES-AHEAD` did for the finer model.
   Any wind figure for part of a lake.

Colours come from the site's variables. The `--sw-` names on `.sw` restyle all the parts. No colour kept for risk is used.

| Size, compressed | |
|---|---|
| `swim-hours.js`, `lake-wind.js`, `swim-weather.css` | 7, 6 and 3 kB |
| One lake: shapes and picture | 53 and 41 kB for Windermere, the largest |

Design marks (docs/DESIGN.md's rule). **New:** the shared hourly clock, the lake map, the two upwind shapes, rain said as runs out of three.
**Already decided:** no score or verdict on a swim, tide times with their error, no lake wave height, UK clock times,
each figure's kind said. **Reversing:** UV below "high" is shown here because the hours need a figure (the site leaves it out);
`shoreSaid`'s "sheltered", only if Ethan agrees. DESIGN.md itself is unchanged, because another branch is editing it.

## Checked

- 20 Python tests and 12 Node tests on the shapes, the forecast grid, missing figures, the words and every saved file.
- Headless Chrome at 320, 390, 768, 1,280 and 1,440 px on five places and six lakes: no sideways scroll and no script error.
- axe-core 4 found no failure at 320, 390 and 1,280 px, with the tables open.
- The hour and wind sliders by keyboard. With reduced motion set, the wind does not move until the reader presses Play.
- Millerground's hourly wind, gusts and high temperature agreed with the site's own daily figures for 22 and 23 December.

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
| Lake outlines, levels | Environment Agency | OGL v3.0 |
| Height of the land | OS Terrain 50 | OGL v3.0 |
| Lake buoys | UK Centre for Ecology & Hydrology | OGL v3.0 |
| Regional wind in the test | ERA5, Copernicus Climate Change Service | CC BY 4.0 |
