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

## Readout (19 December 2026)

Run from this branch with the shared rain cache read-only; gauge files and the live/archive answers went to a scratch
folder. Requests: 46 to the EA Hydrology API (one a gauge), and about 90 Open-Meteo calls for the second check
(45 squares, one forecast and one archive request per 50 squares).

**First check, passes every bar** (`RAIN-NORM-CHECK-2026-12-readout.json`, `scripts/rain_norm_check.py`):

| | Result | Bar |
|---|---|---|
| Places, weeks | 63 places (gauge 0.4 to 10 km away, median 3.9), 9,683 weeks, 2023 to 2025 | |
| Class agreement | 0.731 (95% 0.72 to 0.74); unrelated classes would give about 0.375 | at least 0.70, low end 0.65 |
| Estimate says wetter | gauge wetter 72.4%, gauge drier 2.0% (2,929 weeks) | 70%, at most 3% |
| Estimate says drier | gauge drier 78.1%, gauge wetter 1.5% (2,840 weeks) | (not a bar) |
| By year | 2023 0.715, 2024 0.744, 2025 0.733 | each at least 0.60 |

Left out: 41 places with under 3 cached years, 10 with no gauge, 5 whose gauge has no Hydrology daily series, 2 with no
common weeks, 1 failed fetch. Typical week: the estimate within 6 mm of the gauge (median), 1.07 times it.

**Second check, passes both bars** (`RAIN-NORM-CHECK-2026-12-live-readout.json`): 45 squares, 900 square-weeks (7-day
totals ending each midnight, 25 November to 14 December 2026). Live to archive ratio 0.977, correlation 0.942, median
difference 3.5 mm; live class equal to archive class in 0.836. Where they differ the live figure is more often the
drier (59 square-weeks against 15). The Oxford probe's 0.82 was one area. These windows overlap and cover one
season, so this is weaker evidence than the first check.

## What I would ship, and what I would not

- **A class word, not "usual"**: "Wetter than this week in 2023 to 2025", "About the same as …", "Drier than …",
  where the place's square has all three cached years (79 of 122 places, 63 of them checked against a gauge). Three
  years is too short to call "usual", so the words name the years. No figure for the norm, no percentile, whole mm.
- **Not yet**: "than usual". It needs a long norm in the live source's terms. The cheapest routes, with their costs:
  - Open-Meteo archive, 1991 to 2020, hourly, one variable: about 78 calls a square (`call_weight`, 10,958 days),
    about 8,400 for 108 squares; from this Mac at most 3,000 a day, so 3 days. Open-Meteo's free terms are
    non-commercial, as for all of the site's rain.
  - The CDS ERA5-Land bulk download (ERA5-LAND-BULK-RAIN-2026-11.md): no Open-Meteo calls, but it needs a free CDS
    account, which only Ethan can create, and its own match check.
  - EA gauge daily norms: 82 requests, OGL, decades of record, but a gauge norm against a modelled estimate mixes
    sources; the first check classed each against its own norm for that reason.
- Development evidence on seen years. A shipped word would be a new decision in DESIGN.md and would keep the tile's
  "estimated, not measured".

## The ensemble range (proposal only, no request made)

- **What exists:** MOGREPS-UK, 3 members (control and 2 perturbed), fetched for the overflows' squares only (332
  squares at the 18 October build, about 1 call each per 12-hour refresh, inside `ENSEMBLE_DAILY_CALLS` 1,000 and
  only from spare calls). Open-Meteo keeps members for 3 days only, so no past members can be fetched. The build has
  logged each overflow square's day rain per member (`rain_members` in `forecast_overflows`) since 18 October 2026.
- **Validated so far:** the members' mean against later rain (ENSEMBLE-RAIN-TEST read, 7 December): mean absolute
  error at day 5 2.7 mm against 3.4 mm for the single run. That validates a better central figure, not a range.
- **Why not a range yet:** with 3 members, even a perfect ensemble puts the outcome between its lowest and highest
  member only about half the time ((n - 1) / (n + 1) = 0.5). "4 to 9 mm" would read as a promise it cannot keep.
- **What a check would take:** the logged `rain_members` from the state release (a GitHub download, no Open-Meteo
  call) against EA gauge daily totals for October to December 2026 at the gauges near overflow squares (about 50 EA
  requests). Bar to set before reading: the share of days inside the members' range, by lead, close to its expected
  0.5, and the wording tested for that.
- **Cost to add the places' own squares:** up to 108 squares not already in the set, about 1 call each per refresh,
  about 216 a day, which fits under the 1,000 cap (332 + 108 = 440 a refresh) but competes for the same spare calls.

## The ensemble range check, stated before reading (19 December 2026)

Ethan's rule: uncertainty ranges only where validated and understandable. Written before the state release was
downloaded or any member compared with a gauge.

- **Members:** `rain_members` in `forecast_overflows` (state release `dipcast.duckdb`), each MOGREPS-UK member's
  rain for a forecast day at an overflow's 0.1° square. For each square, issue day (UTC, the first build that day
  with members) and target day, one row. Leads 1 to 4 (the page's days 2 to 5); lead 0 is part-observed.
- **Observed:** the EA Hydrology API's 15-minute rainfall (`rainfall-t-900-mm-qualified`) summed into UK days, at
  each gauge of the places' table (`place_rain_gauges.v1.json`) whose 0.1° square has logged members; a day needs 90%
  of its slots. One request a gauge, about 50 to 80. No Open-Meteo call.
- **Days:** target days 19 October to 15 December 2026.
- **Inside:** the gauge's day total within the members' lowest to highest, widened by 0.2 mm each way (one tip of
  a gauge's bucket).
- **Bars, fixed now.** A range is proposed for the page only if all hold:
  1. At each lead 1 to 4, the share inside is between 0.40 and 0.60 (a perfect 3-member ensemble: about 0.50), with
     the 95% interval (bootstrap by gauge) inside 0.30 to 0.70.
  2. On days the gauge measured 1 mm or more, the share inside is at least 0.35 at each lead (dry days must not carry
     the score).
  3. Spread means something: rank correlation between the range's width and the members' mean error is at least
     0.20 at each lead.
  Failing any, no range on the page; the record says which failed.
- **Limits:** about two months, one season; a point gauge against a 0.1° square; members logged for overflow squares
  only, so places are scored where a gauge's square has an overflow.

**Addendum, before any gauge value was read (19 December 2026).** Reading the state file's columns (no member compared
with anything yet) and the code: a member's day is the model day of `features.daily_rain_features`, the hours stamped
00:00 to 23:00 UTC, so the 24 hours ending 23:00 UTC. The gauge's day is aligned to that, not to the UK day written
above. UK days (00:00 to 00:00 local) are reported beside it, not deciding. The log holds leads 0 to 4, one row per
overflow; rows are reduced to one per square, issue day and lead, taking the first build of the issue day with
members. Overflow positions come from `overflows.parquet` (1,425 of the 1,548 overflows with members have one).
Target days end at 15 December as stated; the log's later days are not read.

### Ensemble range readout (19 December 2026): fails bar 1, no range on the page

`scripts/ensemble_range_check.py`, `RAIN-NORM-CHECK-2026-12-ensemble-readout.json`. Inputs: the state release's
`dipcast.duckdb` (asset updated 13:14 UTC 19 December, read only, in a scratch folder), 338 overflow squares with
members, 44 of the places' gauges inside one of them, 40 with a Hydrology 15-minute series, 39 with whole days. 40 EA
requests. No Open-Meteo call. Hydrology readings are marked "Unchecked" for these weeks.

| Lead | Gauge-days | Inside range | 95% interval | Wet days (1 mm+) inside | Width vs error (rank r) | Median width |
|---|---|---|---|---|---|---|
| 1 | 2,106 | 0.691 | 0.673 to 0.707 | 0.459 (884) | 0.84 | 1.3 mm |
| 2 | 2,067 | 0.680 | 0.657 to 0.702 | 0.479 (868) | 0.81 | 2.0 mm |
| 3 | 2,028 | 0.667 | 0.647 to 0.688 | 0.467 (836) | 0.78 | 2.6 mm |
| 4 | 1,608 | 0.678 | 0.659 to 0.697 | 0.488 (629) | 0.81 | 3.0 mm |

- **Bar 1 fails at every lead**: the gauge falls inside the range about two days in three, not about half. Dry days
  carry it: when all three members say nothing and the gauge measures under 0.2 mm, the day counts as inside.
- Bar 2 passes (0.46 to 0.49 on wet days). Bar 3 passes as written, but the width and the error both grow with the
  amount of rain, so a high rank correlation here does not show the spread adds anything beyond the amount. I did not
  check that.
- Outside the range, the gauge is more often above it (18% to 20% of days) than below (12% to 13%).
- UK days instead of model days give the same verdict (0.665 to 0.694 inside).
- Members' mean against the gauge's mean over the same days: 3.75 to 4.55 mm against 4.02 to 4.37 mm.

What this supports (development evidence, one season, seen once): a range drawn for every day would be right more
often than "half the time" suggests, because most dry days are easy. On wet days it holds the gauge about half the time,
as a 3-member ensemble should. Neither reading makes a range a swimmer can use without a stated meaning, and the
statement said no range if a bar failed. So no range, as Ethan decided. A next check, stated as new before reading:
wet-day-only coverage and a spread test that holds the amount fixed, once the log has a second season's months.
