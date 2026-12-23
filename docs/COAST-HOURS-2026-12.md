# Waves and wind by the hour on beach pages (December 2026)

A section above the tiles on a UK sea water's page: wave height, the gap between waves, long swell, wind and gusts for each
hour of today and tomorrow, and the tide's shape. On since 22 December 2026 (`DIPCAST_COAST_HOURS`; "" turns it off).

Code: `src/dipcast/coast_hours.py`. Tests: `tests/test_coast_hours.py`. The squares: `data/raw/coast_cells.json`.

## Where the figures come from

| Figure | Source | Limits |
|---|---|---|
| Waves | The Met Office's 1.5 km shelf model, from Copernicus Marine's open store. No login, no charge | One square of open water, not the beach |
| Wind and gusts | The Met Office's 2 km model, then its 10 km one, from Open-Meteo's public files | Not tested at beaches |
| Tide | The High water tile's own gauge and times | No heights. No curve where low water's times did not pass |

Measured on 22 December 2026 in a cloud container: 637 waters in 49 seconds, waves and wind together, and 850 with Ireland's in 56 seconds on 23 December. Later builds of the
same run took 2.5 seconds, plus the wind every six hours. A day's waves are about 200 MB. The read runs beside the forecast in a
thread, and a failure never stops the build. The page grows by about 4.8 kB before compression.

**Which square.** The nearest along the water, not across land, and within 3 km. Of 655 UK waters 637 have one, and so do 213 in the Republic of Ireland. The table was
made in SwimSignal's private research repository. If the model's grid moves, the build refuses it and says so.

**Gusts** are the hour's own, with the wind of the same hour.

## Which days, and why

Past runs were compared with 36 wave buoys near English beaches, from March 2025 to November 2026, on the day's highest height
between 07:00 and 19:00. "Close" is within 0.3 m or 25%, whichever is larger.

| Day | Close | Five marks set beforehand |
|---|---|---|
| Today | 90.0% | All met |
| Tomorrow | 86.1% | All met |
| The day after | 81.4% | One missed, by 0.2 points |

So today and tomorrow are shown. A run two days old gives only today. The forecast read too low in Weymouth Bay (about two thirds
of the measured height), off Chesil Beach and in Start Bay (about four fifths). The page says so on English beaches.

What the check does not cover, and the page says: waves breaking on the beach, rip currents, and beaches outside England.
Wave gap and direction were tested only at open-sea buoys: the gap was 0.6 to 0.8 seconds short, and the direction was within 30
degrees on 89 days in 100. Neither has a claim on the page.

## The picture (23 December 2026)

Above the hour's words, a satellite picture of the beach with a mark for the waves, the wind and the tide's stream. Each points
the way that thing moves at the hour on the slider. Code: `src/dipcast/beach_pictures.py`. Made by hand with
`scripts/make_beach_pictures.py`, about once a year.

- **Source:** Sentinel-2 L2A true colour, from the open `sentinel-cogs` bucket. The data are free for any use, with the credit
  "Contains modified Copernicus Sentinel data [year]", which is under every picture with its date.
- **Choice:** the frame is 9 by 6.4 km. Of the clearest nine scenes from April to September, 2024 to 2026, the one with the least
  cloud in the frame, then the darkest and most even sea. 847 of 850 waters have one. All were looked at. One or two have thin cloud.
- **Storage:** one 27 MB archive in the `beach-pictures` release. The build checks it against the checksum in
  `data/raw/beach_pictures.json`. Without it the pages have no picture and nothing else changes.
- **The ring** is the water's edge nearest the official sampling point, on the picture's day. The tide moves that edge.
- **The angle** of a mark is the true bearing less the picture's own tilt from true north. A test covers it.
- **The stream** is the stream tile's own figure, for the same waters: the tide alone, from a model. No mark is drawn where the
  tile has none, or where it moves at under 0.2 mph. We have no measurements to test it.

## Weather, six days ahead (23 December 2026)

`water/hours/<id>.json`, drawn below the tiles by the same script as a place's own page (`preview/hours.js`): wind, gusts, rain,
air temperature, cloud and UV. The wind is over the sea, at the waves' square, so it agrees with the section above. The rest is
at the beach. Nothing here was tested at beaches, and the page says so. The chance of rain is not read.

Waves stay at two days. Measured in a cloud container: waves and all the weather in 126 seconds for 850 waters, in the thread
beside the forecast, and again every six hours.

## What river and lake pages have that these do not

| Missing | Why |
|---|---|
| A pollution level for five days | Rain ahead did not pass at any lead (COASTAL-C1-LEADS-STATEMENT-2026-12). Spills, currents and plumes failed too. The next test is the 2027 bathing season |
| Water temperature for five days | The sea temperature tile gives the days its own check allows |
| Alerts | Nothing tested to alert on |

## What the page leaves out

- Whether to swim. No score, no level and no colour that says good or bad.
- Currents by the hour. No measurements were found to test them. The tide's stream tile is unchanged.
- Whether the wind blows off the land here. Nobody has measured which way each beach faces, so the page explains it in general.
- Water temperature. It stays in its own tile.

## Licences

- Copernicus Marine: free reuse with a visible credit. No share-alike condition.
- Met Office data through Open-Meteo: CC BY-SA 4.0. The credit says the wind figures stay under it, as on places' hourly weather.
- Settle the share-alike condition before any paid product uses the wind.

## Beaches through the site (23 December 2026)

`water/index.json`, the file the app reads for waters outside the forecast, now has `waves`: the two days by date, and each
water's highest predicted wave from 07:00 to 19:00, in metres (`coast_hours.daily`). That is the same figure the check of past
forecasts scored. The app shows it by date, so an old copy never passes for today's. It adds about 20 kB before compression.

- **Ireland** uses the same forecasts and the same rule for the square. No Irish buoy was in the check, and each page says so.
- **Lists stay nearest first.** No list is ordered by waves, and none calls a beach better, calmer or safer.
- **Saved beaches** are in the browser under `swimsignal.waters`, apart from `dipcast.saved`. The alert service is sent the
  second list, and these waters have no forecast to alert on.
- **Not tested:** Safari, a real phone and a screen reader.
