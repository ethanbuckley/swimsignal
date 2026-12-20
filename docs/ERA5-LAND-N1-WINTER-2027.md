# N1-W: the live rain estimate against the ERA5-Land norm, winter 2027 (prospective)

Written and committed 20 December 2026, before any live or ERA5-Land rain after 20 December 2026 has been looked
at. Ethan chose this route on 20 December: wait and re-read N1 as a new check, keep the dated 2023 to 2025 line, and
leave a line about ERA5-Land's own week off. Research only. Nothing on the site changes, whatever the result.

## Why a new check

N1 (`ERA5-LAND-POINT-NORM-2026-12.md`) failed on 7-day windows ending 25 November to 12 December 2026: live 1.352
times ERA5-Land pooled, class agreement 0.735. That result stands and is not rescored. N1-W asks the same question
on weeks that no one has seen. It does not replace N1; both are reported.

## Fixed before any data

**Thresholds (unchanged from N1).** Both must hold:
- pooled ratio, live 7-day total to ERA5-Land 7-day total, summed over every scored square-week: 0.90 to 1.10;
- class agreement (live week's class equals ERA5-Land week's class, both against the same norm): 0.80 or more.

Point estimates decide, as in N1. A 95% interval from resampling squares (2,000 draws, seed 20270301) is reported
alongside and does not change the verdict.

**Norm (unchanged).** ERA5-Land 1991-2020, unrounded hourly values, 7-day totals ending within 15 days of the date
in the year, 25th and 75th percentiles, one set a 0.1° square, from the 95 squares downloaded on 20 December 2026
(`~/dipcast-scratch/era5land-points/raw/`). Below the 25th "drier", above the 75th "wetter", else "same". The
norm files are not downloaded again.

**Code.** `scripts/era5land/validate_norm.py`, sha256 `74452e8174b38df641e534be706de0cf2370e4569cd05ec1e4c3b5c530f4d551`, and `scripts/era5land/points.py`, sha256
`01434029210d037c490290afca5f68b78b4e18144e18ee66d616dd79284c77fe` (functions `hourly`, `days`, `weeks`, `cut_points`, `klass`, `n1`). The only change allowed before the
read is a window argument that filters `n1`'s rows to the dates below, committed with a test before any fetch.

**Squares.** The same 95. A square is scored only if it has a norm (all 95 do today).

**Dates.** 7-day windows ending each day from 3 January to 28 February 2027 (57 end dates; the first window runs
28 December 2026 to 3 January 2027, entirely after the data already fetched for N1). All of it is in GMT, so a UK
day and a UTC day are the same 24 hours.

**Week boundaries.** A day is 01:00 to 24:00 UTC by hour-ending stamp, for both series: ERA5-Land's `valid_time`
and Open-Meteo's `time` both label the hour by its end (confirmed for ERA5-Land on 20 December: correlation 0.998
at no shift against the hour-ending grid files). A window is 7 such days. This matches the tile, which adds the 7
whole UK days before today (`rain_timeline.days`, `rain_week.past7`), in winter.

**Missing data.** A day with any hour missing has no total; a window with any day missing is not scored, for
either series. Negative ERA5-Land values (stored precision) count as 0, as in `to_hourly_mm`.

**Coverage.** Possible square-weeks: 95 × 57 = 5,415. The check is read only if at least 85 squares and at least
80% of possible square-weeks (4,332) are scored in both series. Below that it is reported as "not readable", with
the counts, and not as a pass or a fail.

## Inputs, and whether the archive has them

**Not today.** What the site showed is not kept anywhere with its issue time:
- the issued-forecast history (`state/issued-YYYY-MM.parquet`, in the rolling `state` release) keeps each place's
  record per issue, but the record (`site/since.js`, `seenRecord`) has the 48-hour rain forecast, not the past
  7 days or the week word;
- the rain cache in `state/cache` is overwritten at each fetch and is not uploaded to the release;
- `data/spots.json`, which carries `rain_timeline.week`, is replaced on every Pages deploy and not kept.

**So N1-W uses the same live source N1 used:** the Open-Meteo forecast API's `precipitation` for past hours,
fetched once after the window, 50 squares a call. Two calls on or after 1 March 2027, `past_days` 62 (any day up
to 30 March: raise `past_days` to cover 28 December, at most 92), well inside the free daily allowance; no key.
They go to a new scratch folder: `live_hourly` reuses any `live_past31.json` it finds, and the N1 file must not be read
for N1-W. The window argument above also sets `past_days`.
This is the live estimate's stored past, not the figure at each issue; the two can differ for the latest day or so
when later runs overwrite it. N1-W is a check of the source, as N1 was.

**ERA5-Land for the window.** One request a square for 27 December 2026 to 28 February 2027 only (95 small
requests, under 5 MB in all), with the official client and Ethan's `~/.cdsapirc`, no sooner than 8 March 2027
(ERA5-Land runs about 5 days behind). The download date is recorded: early ERA5-Land values can be revised.
No bulk download and no scheduled job: both fetches are one-off runs by a session, recorded in the register row.

**Smallest fix for an issue-time version (documented, not made).** Add the tile's week to the issued record:
in `seenRecord` (`src/dipcast/site/since.js`), `week: x.rain_timeline && x.rain_timeline.week` (rule, word, mm, from,
to) and the cell's `rain_issued_at`. That puts the week, as issued, into `issued-YYYY-MM.parquet` with
`issued_at`, which already travels with the state release twice a day. No new job or file. It changes what the
history stores, so it needs Ethan's yes and its own PR, and it would only serve a later check: N1-W's verdict
does not depend on it.

## Reporting

Pooled ratio and class agreement with their intervals, scored squares and square-weeks, the cross-table of classes,
the ratio's spread across squares, and N1's December numbers beside them for context (not pooled). Read once.

- **Passes:** evidence that a 1991-2020 classification of the live figure could be considered. Wording that says
  "usual" still needs Ethan's approval and its own PR.
- **Fails or not readable:** the dated 2023 to 2025 line stays as it is, and "usual" wording is archived with both
  N1 results.
