# Lake water temperature from the weather (31 December 2026)

Off unless `DIPCAST_LAKE_WEATHER="1"`. Code: `src/dipcast/lake_weather.py`. Numbers:
`data/processed/lake_weather.v1.json`.

## What it does

At 25 listed places on 19 English lakes of 4.5 ha or more, with no thermometer, it replaces today's water figure. The
figure it replaces comes from the last 7 or 30 days' air. The new one comes from about 200 days of the Met Office 2 km
forecast at the middle of the lake (air, damp, sun, wind and cloud), a simple heat balance, and the lake's area, depth,
height and position. A straight-line fit and boosted trees are averaged. Both were fitted on Environment Agency samples
from before 2020, at lakes other than these and other than the test lakes.

The page shows the figure and a likely range. The range is the 10th to 90th percentile of the test's errors in that
season. Scottish lochs, ponds under 4.5 ha, rivers and lakes with a sensor are unchanged.

## Test

24 English lakes not used to fit it, 758 samples, May 2022 to December 2025, fed past forecasts as a live build would be.
Root mean square error in degrees C:

| | All year | 9 in 10 summer errors within | Within 2 °C |
|---|---|---|---|
| Air-curve formula, fed weather after the event | 1.49 | 2.3 | 84% |
| Air-curve formula, fed forecasts | 1.52 | 2.3 | 82% |
| This method, fed forecasts | 1.11 | 1.9 | 92% |

So: error 1.11 °C against the formula's 1.49 °C. The difference is 0.38 °C, 95% range 0.28 to 0.49 (resampling lakes).
The likely range held 78% of readings when each lake's range came from the other lakes.

**One lake did worse** than with the formula: Bomere Pool in Shropshire, by 0.06 °C on 11 samples. Against the formula
fed forecasts, two did worse: Slapton Ley by 0.16 °C (9 samples) and Bomere Pool by 0.12 °C. Neither is a listed place.

## Limits

- Eight of the 19 lakes were among the 24 test lakes. The other 11 have no test of their own.
- The test replayed stored forecasts. The method has not run live for any period. A private log scores it in 2027.
- Some choices (which weather to feed it, a height fix) were made after a first look at the test results.
- A deep lake, a warm still day or a cold inflow can put the water outside the range.
