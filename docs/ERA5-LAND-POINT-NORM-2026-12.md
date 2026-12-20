# A long rain norm from ERA5-Land points: importer and validation plan

Written 19 December 2026, before a CDS account exists and before any ERA5-Land value is downloaded or compared. Main
was at `89fefb7b`. Code: `scripts/era5land/points.py`; tests: `tests/test_era5land_points.py` (made-up files only).

**Nothing on the site changes.** No request was sent: no CDS call, no Open-Meteo call. No frozen file, active window or
the 2027 primary evaluation is touched.

## Why

Ethan (19 December 2026) chose the CDS ERA5-Land route for a 1991 to 2020 norm behind any "wetter than usual" line,
in place of about 8,400 Open-Meteo archive calls. The 7-day check in [RAIN-NORM-CHECK-2026-12.md](RAIN-NORM-CHECK-2026-12.md)
passed on 2023 to 2025, but three years is not "usual". Until this plan's bars pass, the site may only say a week was
wetter or drier than the same weeks in 2023 to 2025, naming those years.

## What Ethan has to do first (not done here)

1. Create a free account at cds.climate.copernicus.eu.
2. Open the dataset "ERA5-Land hourly time-series data from 1950 to present", Download tab, and accept its licence
   (the catalogue page says CC-BY).
3. Put the Personal Access Token from the CDS profile page in `~/.cdsapirc`:

       url: https://cds.climate.copernicus.eu/api
       key: <token>

   Or set `CDSAPI_URL` and `CDSAPI_KEY`. Without them the importer stops before any request and prints these lines.
   The key is never printed or logged.

## The importer: `scripts/era5land/points.py`

| | |
|---|---|
| Dataset, variable | `reanalysis-era5-land-timeseries`, `total_precipitation`, hourly |
| Where | The 0.1° square of each listed place (`spots.csv`, `spots-osm.csv`), snapped as `rainfall.grid_cell` does: 95 squares for 122 places. The CDS takes the nearest grid point |
| When | 1 January 1991 to 6 days before the run (the product runs about 5 days behind). The years after 2020 are for the checks below, not the norm |
| Requests | One a square, CSV: 95 |
| Size, time | Not measured. Assumed 3 to 15 MB and 1 to 10 minutes a square, so 0.3 to 1.4 GB and 2 to 16 hours one at a time. `--status` measures the real figure from the ledger |
| Cost | £0. No Open-Meteo call |

The run follows `fetch.py`'s rules: `--dry-run` and `--status` send nothing; a square on disk is never asked for again;
the first failure stops the run (a missing licence fails every square alike); ceilings on requests, GB, hours and free
disk; one ledger line a request; `--out` may not be inside a `data/cache` folder.

`--convert` writes `archive_<lat>_<lon>_<year>.parquet` under `<out>/cache/rain`, the cached files' four columns
(`cell_lat`, `cell_lon`, `time` as the hour's end in UTC, `precip_mm` rounded to 0.1 mm), and `POINTS_MANIFEST.json`
(grid point used where the file says, missing hours, hours a year, each file's SHA-256).

Facts used, from the product user guide on ECMWF's Confluence (read 19 December 2026): accumulated variables are
"de-accumulated" to hourly values; total precipitation is in metres; 0.1° grid, nearest point; CSV or NetCDF; data
from 1950, about 5 days behind. **Not confirmed:** the exact request keys (`location`, `date`, `data_format`) and the
CSV's column names. The guide gives no time-series request. The keys follow the sibling ERA5 time-series products.
The first real request settles them: a refusal stops the run with the CDS's message, and the reader accepts
`valid_time` or `time`, and `tp` or `total_precipitation`. The converter also refuses a series that falls almost only
at 01 UTC (a running total), rather than guess.

## Validation, bars fixed now

Development evidence. A norm is used on the site only if every bar holds. Failing any, the dated 2023 to 2025 line
stays and the record says which bar failed.

**Norm and classes (the same rule as the 2023 to 2025 check).** For a 7-day window ending on day D, the norm is every
7-day total ending within 15 calendar days either side of D's date, in 1991 to 2020. Below the 25th percentile is
"drier", above the 75th "wetter", else "about the same". A square needs at least 28 of the 30 years with 95% of their
hours to get a norm.

**N1. Against the live estimate (the tile's own source).** At every square, the forecast API's past 31 days
(`past_days=31`, as the build asks; about one Open-Meteo call per 50 squares, so 2) against the ERA5-Land points for
the same days. 7-day totals ending each midnight.
- Pooled ratio of live to ERA5-Land 7-day totals between 0.90 and 1.10.
- The live week's class against the ERA5-Land norm equals the ERA5-Land week's class against the same norm in at
  least 0.80 of square-weeks.
- If the ratio fails, a correction fitted on one half of the squares may be checked on the other half, as a new,
  separately stated check.

**N2. Against independent EA gauges.** At places with an EA gauge within 10 km (`place_rain_gauges.v1.json`) and a
Hydrology daily series of at least 10 whole years. Days 09:00 to 09:00 UTC on both sides. Weeks scored: non-overlapping
7-day windows ending in 2021 to 2025, years outside the norm, so no scored week is part of its own norm.
ERA5-Land's week is classed against the ERA5-Land 1991 to 2020 norm. The gauge's week is classed against the gauge's
own norm from its other years (leave one year out, at least 10 years).
1. Class agreement, pooled, at least 0.70; 95% interval (2,000 bootstrap resamples of places) low end at least 0.65.
2. When ERA5-Land says "wetter", the gauge says "wetter" at least 70% of the time and "drier" at most 3%. The same for
   "drier".
3. Agreement at least 0.60 in each year, 2021 to 2025.

**N3. Against the cached archive.** Reported, not deciding: the ERA5-Land points against the cached Open-Meteo
archive files for 2023 to 2025 at the same squares (`match_check.py --kind best_match`), to show how the two products
differ day by day.

**Cost of the checks.** N1 about 2 Open-Meteo calls. N2 one EA Hydrology request a gauge, about 82 (the 46 fetched for
the first check are in a scratch folder and may be reused if still there). N3 none.

## Wording if the bars pass (proposal, Ethan decides)

- Tile: "Wetter than usual for mid-December", "About usual", "Drier than usual". Whole words, no figure.
- Sheet, naming the statistic: "Compared with the middle half (25th to 75th percentile) of 7-day totals for this time
  of year, 1991 to 2020 (ERA5-Land, Copernicus)."
- Credit: "Contains modified Copernicus Climate Change Service information [year]", as the CC-BY licence asks.
- The tile keeps "estimated, not measured".

## Known limits

- ERA5-Land's rain is ERA5's forcing at 0.25°, interpolated to 0.1° (ERA5-LAND-BULK-RAIN-2026-11.md). Small, sharp
  showers are smoothed. N2 tests whether that matters for weekly classes.
- The live tile's source is Open-Meteo's forecast API, a different product. N1 tests that.
- A 30-year norm built on a reanalysis is a model's climate, not a gauge's.

## Result, 20 December 2026: N2 passes, N1 fails, so no "usual" wording

Development evidence. Readout: `ERA5-LAND-POINT-NORM-2026-12-readout.json`. Code: `scripts/era5land/validate_norm.py`,
committed (bf66668d) before any norm or comparison was computed; tests `tests/test_era5land_validate.py`.

**Access and the download.** Ethan's CDS account and `~/.cdsapirc` worked with the official `cdsapi` client (0.7.7 or
later, run in a throwaway `uv` environment). The time-series dataset's licence was already accepted: the first request
went through. The key was never printed, copied or logged. One test request (one square, January 2020), then all 95
squares, 1 January 1991 to 13 December 2026: 95 requests, 213 MB, about 2 MB and 35 s a square, no failure. Raw CSVs
are in a scratch folder on Ethan's Mac (`~/dipcast-scratch/era5land-points/`), not in the repo. £0.

**The file, confirmed on the first request.** Columns `valid_time`, `tp`, `latitude`, `longitude`. `tp` is metres per
hour, already de-accumulated (it rises and falls, not a running total). `valid_time` labels the end of the hour: against
the November grid download, converted on the hour-ending rule, the point series matches with correlation 0.998 at no
shift and 0.78 at one hour either way. So the request keys and column names this plan could not confirm are now
confirmed.

**One choice, stated before scoring.** The norm uses unrounded hourly values. Rounding each hour to 0.1 mm, as
`--convert` does to match the cache, dropped 6% of January 2020 at the test square (77.5 mm to 72.6 mm; 569 of 744
hours were under 0.05 mm).

**Norm.** All 95 squares have at least 28 good years in 1991 to 2020.

**N2, against EA gauges: passes every bar.** 93 places, 68 gauges, 19,641 place-weeks ending in 2021 to 2025 (19 places
skipped: 11 gauges with under 10 other years, 8 with no Hydrology daily series). 75 EA requests.

| Bar | Result | Needed |
|---|---|---|
| Class agreement | 0.736 (95%: 0.727 to 0.744) | 0.70, low end 0.65 |
| ERA5-Land "wetter", gauge "wetter" | 0.735 | 0.70 |
| ERA5-Land "wetter", gauge "drier" | 0.012 | 0.03 or less |
| ERA5-Land "drier", gauge "drier" | 0.766 | 0.70 |
| ERA5-Land "drier", gauge "wetter" | 0.004 | 0.03 or less |
| Each year | 0.692 (2024) to 0.787 (2023) | 0.60 |

The median ratio of ERA5-Land's week to the gauge's is 1.01. So the 1991-2020 ERA5-Land norm, applied to ERA5-Land's
own weeks, classes weeks much as a nearby rain gauge does against its own history.

**N1, against the live estimate: fails both bars.** 95 squares, 7-day windows ending 25 November to 12 December 2026
(1,710 square-weeks from the forecast API's past 31 days; 2 Open-Meteo calls).

| Bar | Result | Needed |
|---|---|---|
| Pooled ratio, live to ERA5-Land | 1.352 | 0.90 to 1.10 |
| Live week's class equals ERA5-Land week's class, both against the ERA5-Land norm | 0.735 | 0.80 |

Not a labelling slip: daily totals correlate 0.91 (median over squares). The ratio varies by square: median 1.08, middle
half 0.87 to 1.48, range 0.57 to 2.82. The live model is much wetter than ERA5-Land at some squares and drier at others,
so one scale factor would not fix it. The window is one stretch of one season, about 2.5 weeks of ends.

**What this means for the site.** The tile's figure is the live estimate. Classing it against the ERA5-Land norm would
put about a quarter of weeks in a different class from ERA5-Land's own view, so "usual" wording stays off. The dated
"2023 to 2025" line (#1060, live since 20 Dec) stays as it is.

**Next useful deliverables (not run; each needs its own statement first):**
1. Class ERA5-Land's own week, not the live one. It passed N2, but the product runs about 5 days behind, so the line
   could only speak of the week ending about 6 days ago. A wording choice for Ethan.
2. The plan's allowed follow-up: a per-square correction fitted on half the squares, checked on the other half. With
   2.5 weeks of one season it would be weak; worth it only after more weeks of the live past-31-days log.
3. Re-read N1 after a full winter of live weeks, as a new, separately stated check.

**Chosen 20 December 2026 (Ethan): option 3.** Stated before any later data in `ERA5-LAND-N1-WINTER-2027.md`
(N1-W: windows ending 3 January to 28 February 2027, same thresholds, read once in March 2027). Option 1 stays off.
