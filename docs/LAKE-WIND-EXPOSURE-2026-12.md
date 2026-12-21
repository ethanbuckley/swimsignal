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

---

## Results

Added 21 December 2026, after the run. Everything above the line is as committed in 43bc2c8, before ERA5 was fetched.
`validate.py`'s fetch was changed after that commit to read the same bucket another way; the scoring code was not. Later
the score file gained one more list, `held_out_ratio`, to draw the picture from; every figure below stayed the same. The full output is `LAKE-WIND-EXPOSURE-2026-12-score.json`.

**Verdict: the test fails. The page may not combine hills and water into one shelter figure.** Conditions 1 and 2 fail.
Conditions 3 and 4 hold.

| | condition | figure | holds |
|---|---|---|---|
| 1 | Held-out variance explained, four lakes together | -0.107 [-0.163, -0.024] | no |
| 2 | Placebo turns that do as well | 0.396 (limit 0.05) | no |
| 3 | `b` above 0 and `c` below 0 | +0.358 and -0.039 | yes |
| 4 | Lakes where it explains more than nothing | Windermere 0.63, Blelham 0.27, Esthwaite 0.09, Bassenthwaite -1.79 | yes, 3 |

A negative figure means the estimate did worse than giving every direction the same wind.

**What the buoys show.** Direction matters a great deal, and shapes alone do not say how. The table gives the buoy's wind as
a share of the regional wind, for the direction the wind came from.

| buoy | hours | lowest | highest |
|---|---|---|---|
| Windermere, south basin | 42,685 | 0.36 (south east) | 1.02 (north north east) |
| Bassenthwaite Lake | 20,879 | 0.56 (west south west) | 1.47 (south east) |
| Esthwaite Water | 28,378 | 0.21 (east) | 0.85 (north north west) |
| Blelham Tarn | 35,570 | 0.21 (south south east) | 0.78 (east north east) |

- **At Windermere the estimate worked.** Wind from the north reached the buoy at full strength, and wind across the lake at a
  third to a half. Using direction cut the hourly error from 1.45 to 1.16 m/s.
- **At Bassenthwaite it was the wrong way round.** With wind from the east, high land stands 11.6 degrees above the water
  and the estimate says sheltered. The buoy read 1.41 times the regional wind. Using direction raised the hourly error from
  1.77 to 2.46 m/s. Wind speeding up as it comes down off Skiddaw would do this, and so would ERA5 reading easterlies too
  low there. This test cannot separate them.

**Reported, deciding nothing.** Fetch alone explained 0.22, hills alone -0.17. Averaged over all open water in place of the
assumed buoy point, both together explained 0.34, so the unknown buoy position matters. The Esthwaite shore station, read
with the coefficients from the buoys, came out at -0.54: a mid-lake pattern did not carry to the shore. These came from the
same run, so choosing one of them now would be choosing after seeing the answer.

## What follows

- The page shows **water upwind** and **land upwind** as two separate shapes, each named as geometry. It gives no wind speed
  for a part of a lake, no wave height, and no combined exposure or shelter score.
- The words "sheltered by hills" are not used anywhere. At one lake in four that would have been the wrong way round.
- **Next useful step:** the buoys' positions and any wind-direction record, both from UKCEH (an outside contact, so Ethan's to
  decide). With them, a new statement can test fetch with a term for wind blowing along a valley, scored on lakes not used here.
- **What would reopen the combined figure:** a pass on at least two lakes outside this set.
