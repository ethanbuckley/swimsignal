# Which parts of a lake take the wind: the test, stated before the run

Written 21 December 2026, before any buoy wind was compared with anything. Results go below the line at the end.
Nothing above it changes after a result is seen.

## Why

A weather forecast gives one wind for a whole lake. A swimmer at the lee shore and one at the windward shore meet
different water. The site already says how much water lies upwind of each lake place, in eight directions
(`build_site.lake_fetch`, `levels.js` `shoreSaid`, 7 December 2026). It says nothing about the rest of the lake, or about
hills. This test asks whether shapes alone (the lake's outline and the height of the land) say anything true about wind.

This is a different question from `LAKE-WIND-TEST-2026-10.md`, which asked whether wind helps predict E. coli and found
no support. Nothing here touches pollution, a forecast model or a sealed evaluation.

## The estimate

For a point on the water and a direction the wind comes from (`scripts/wind_exposure/geometry.py`):

- **Fetch**, the open water upwind, averaged over 45 degrees either side (Shore Protection Manual, 1984).
- **Shelter angle**, how high the land upwind stands above the horizontal within 3 km (Winstral, Elder and Davis, 2002).

The combined estimate is `log(wind on the lake / regional wind) = a + b x ln(fetch in km) + c x shelter angle in degrees`.
`a` belongs to each lake, because anemometers differ in height and calibration. `b` and `c` are shared.

## The measurements

- **Buoys.** Hourly wind speed from UKCEH's buoys on Windermere's south basin (2008 to 2018), Bassenthwaite Lake (2008
  to 2015), Esthwaite Water (2008 to 2015) and Blelham Tarn (2008 to 2019). Open Government Licence. The files give no
  wind direction and no buoy position. Each buoy is taken to be at the point of its lake (its basin, on Windermere)
  furthest from any shore. That is an assumption: the buoys carry thermometers to near the greatest depth.
- **Regional wind.** ERA5's 10 m wind at the nearest 0.25 degree point, hourly, from Open-Meteo's open data bucket (CC
  BY 4.0). A buoy hour is the mean of the hour before its stamp, so ERA5 is the mean of the vectors at both ends.

**Hours used:** ERA5 speed of 4 m/s or more, and a buoy value. A run of 24 hours or more with the buoy at 0.1 m/s or
less is a stopped or frozen instrument and is dropped. Directions are 16 sectors of 22.5 degrees; a sector needs 100
hours. The observed figure for a sector is the median of buoy speed over ERA5 speed.

## What decides

`b` and `c` are fitted on three lakes and used on the fourth, for each lake in turn (least squares on the sectors' log
ratios, each lake's mean removed, sectors weighted equally).

1. **It explains direction.** The share of the variance between sectors, within lakes, that the held-out predictions
   explain is above 0, and so is the lower end of its 95% interval (500 resamples of calendar months, seed 20261221).
2. **It is the geometry.** 1,000 placebos turn each lake by its own random angle (at least 22.5 degrees). At most 5% do
   as well as the real one.
3. **The signs are right** with all four lakes: `b` above 0, `c` below 0.
4. **It is not one lake.** The held-out predictions explain more than nothing at three lakes or more.

All four: the page may colour a lake by the combined estimate, marked as an estimate checked against four buoys in the
middle of lakes and unchecked at the shore. Any fails: the page may show fetch and shelter angle as shapes, and must not
combine them into one figure or say how much the wind changes.

**Reported, deciding nothing:** fetch alone and shelter alone; each lake's sectors; the estimate averaged over all open
water in place of the assumed buoy point; the shore station at Esthwaite; and the hourly error with and without direction.

## Limits known now

Four lakes in one district, with `b` and `c` from three at a time, is a small test. A pass would not show that the
estimate holds at Rutland Water or Frensham, near a shore, or for gusts. Trees and buildings are not in Terrain 50. ERA5's
direction is the wind over the hills; in a valley the wind on the water can blow along the valley instead.
