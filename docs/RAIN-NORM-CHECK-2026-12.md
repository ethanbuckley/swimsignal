# A 7-day "usual for the time of year" rain norm: the check, stated before scoring

Written 19 December 2026, before any gauge history was fetched or any class compared. Main was at `89fefb7b`.
Development evidence on seen years: nothing on the site changes from this record.

## Question

Ethan (19 December 2026): include historical rainfall norms where sufficiently supported. The Rain day by day tile
(PR #1045) shows the rain estimated at a place in the last 7 days. Would a line such as "Wetter than usual for the time
of year" put each week in the same class as a rain gauge would?

## What is compared

- **Places:** listed places (spots.csv, spots-osm.csv) with an Environment Agency rain gauge within 10 km
  (`place_rain_gauges.v1.json`, PR #1045) and at least 3 whole calendar years of cached archive rain for the
  place's 0.1° square (`data/cache/rain`, `rain_multi`, `rain_nine`; Open-Meteo's default model, see
  ERA5-LAND-BULK-RAIN-2026-11.md). Read-only.
- **Estimate:** the cached hourly rain summed into 09:00 to 09:00 UTC days, to match the gauge's day, then 7-day
  totals.
- **Gauge:** the EA Hydrology API's daily total (`rainfall-t-86400-mm-qualified`), the same years. One request a
  gauge, free, Open Government Licence. A 7-day window with any day missing is left out.
- **Norm and classes:** for a 7-day window ending on day D, the norm is every 7-day total ending within 15 calendar
  days either side of D's date, in the *other* years held (leave one year out, so a week is never part of its own
  norm). Below the 25th percentile is "drier", above the 75th "wetter", else "usual". The estimate is classed against
  the estimate's own norm, the gauge against the gauge's own: each source is compared with itself.
- **Weeks scored:** windows ending every 7th day (no overlap) in the years both sources hold, from 2023 to 2025.

## Bars, fixed now

1. Exact class agreement, pooled over places and weeks, at least 0.70. If the classes were unrelated it would be
   about 0.375 (25/50/25).
2. Its 95% interval, from 2,000 bootstrap resamples of places, has a lower end of at least 0.65.
3. When the estimate says "wetter", the gauge says "wetter" at least 70% of the time and "drier" at most 3%.
4. Agreement is at least 0.60 in each year separately.

All four must hold for a "wetter / drier than usual" line to be proposed. Failing any, no line.

## Known limits, stated before scoring

- The live tile's past 7 days come from Open-Meteo's forecast API (the first hours of each run), not from the archive
  used here. This check scores the archive's agreement only.
- 3 to 6 years per place is a short norm. Passing would show the classes agree; it would not make 3 years "usual". A
  line on the site would need a longer norm (see the costs in the readout).
- The gauge is up to 10 km from the place and is a point; the square is 0.1°.

## Addendum, before a second check (19 December 2026, after the first readout)

The first readout passed every bar (`RAIN-NORM-CHECK-2026-12-readout.json`). A probe of 9 squares around Oxford,
26 days, then showed the live tile's source (the forecast API's past days) at 0.82 of the archive's 7-day totals
(correlation 0.905). A live figure classed against an archive norm would lean towards "drier". So, before any line:

- **Second check:** at the squares of the places the first check scored, the forecast API's last 31 days
  (`past_days=31`, as the build asks) against the archive for the same days (to 6 days ago). One request each way in
  batches, about one Open-Meteo call a square each way, so about 120 calls, from this Mac, into a scratch folder.
- **Bars, fixed now:** pooled ratio of the live 7-day totals to the archive's between 0.90 and 1.10; and the live
  week's class (against the archive norm of 2023 to 2025, same window rule) equal to the archive week's class in at
  least 0.80 of square-weeks. Failing either, a line needs its norm built from the live source, or a correction
  fitted and checked; it does not ship on the archive norm.
