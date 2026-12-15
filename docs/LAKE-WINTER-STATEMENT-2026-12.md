# Lake E. coli in winter: the statement

Written 14 December 2026 against main `70c83524`, and pushed **before any result from this winter's lake samples is
read**. The rows counted by #960 sit sealed in `swimsignal-private/winter-samples/`; the count read every column except
the result. Project ID: LAKE-WINTER. Owner: the research sessions. It is step 6 of the year-round plan (#961).

Nothing above the results line changes after a result is seen. A change is a dated amendment with both versions kept.

**Nothing on the site changes from this test, whatever the result.** No frozen file, issued prediction, active window
or switch is touched, and the 2027 summer read of `shadow_lake_range_v1` (on or after 15 October 2027,
`docs/LAKE-RANGE-WORDING-2026-11.md`) is not changed by it. A pass leads to a build behind a switch that is off and to
Ethan's decision.

## Why now

- From October to April a lake place shows no E. coli figure. The likely reading and 8-in-10 range are worked out on
  every build and hidden: the row reads "Out of season" (`LAKE_RANGE_OFF` in `levels.js`; DESIGN, "The E. coli
  estimate out of season" of 20 October 2026, and "Ported, and at 5 more lakes: the lake range as a row", 28
  November). The reason was that the range had only been tested on May to September samples.
- History cannot test it. In winters 2012 to 2026 the EA archive holds 126 lake rows at 35 points, none with 10, and
  none at a listed lake place (#960).
- This winter the EA samples six listed lake bathing waters about once a week (53 rows from 5 October to 2 December,
  purpose "planned investigation (local monitoring)"). For three of them each build already logs lake-range-v1's
  issued range in its own table. So the test can score the figures the builds issued before each sample was taken.

## Which lakes, and why three

Established from the code and the live forecast file of 14 December, 13:30 UTC:

- `shadow_lake_range_v1` holds lakes with a monitored overflow upstream only (`forecast.py`: `ranges is not None and
  not ov.empty`), at every lead, in and out of season (`in_season` false in winter).
- Of the six lakes sampled this winter, three have overflows upstream and a logged range: **Windermere at Rayrigg
  Meadow** (`ukd1203-45675`, 3 overflows, in #584's test), **Derwent Water at Crow Park** (`ukd1101-45800`, 3
  overflows) and **Frensham Great Pond** (`ukj2310-11945`, 1 overflow, in #584's test).
- The Serpentine and Colwick's West Lake have no overflow upstream. Their pages show a range from their own level
  (`lake_range_levels.v1.json`), but no table logs it, and the issued-forecast history (`issued-YYYY-MM.parquet`)
  does not keep it. They are reported below, rebuilt, and decide nothing.
- Keynes Country Park lake 32 (Cotswold) has no range on its page. It is left out.

Not checked: the table itself (the state database is a 692 MB download). The read checks first that it holds rows for
the three lakes on the sample days, and a readiness check is set below.

## The question

**At these three lakes, from November 2026 to April 2027, does the range the builds issued hold the share of samples
it says it holds, and does its likely reading put each lake's winter days in order?**

## What kind of evidence this is

Confirmation, prospective. Every figure scored was issued before its sample was taken, by the frozen file
`data/processed/ecoli_lake_range.json` (rule `lake-range-v1`, SHA-256
`5566b12e5fc6acc1686f2aeb201ec2b9f8cd7e38a39f4352de314c5e32c3fcca`), which was fitted on 2023-26 May to September
samples and has never seen a winter sample. The limits are the size (three lakes, one winter) and that the rows exist
only because the EA chose to sample this winter.

## Rows

- **Samples.** EA E. coli results (determinand 2348) at the three lakes' bathing-water sampling points: Rayrigg
  Meadow ("WINDERMERE RAYRIGG MEADOW (45675)"), Crow Park ("DERWENTWATER CROW PARK"), Frensham ("FRENSHAM GREAT POND,
  BEACH (11945)"). Sampled from 1 November 2026 to 30 April 2027, any purpose, material "POND / LAKE / RESERVOIR WATER". Fetched after
  the archive publishes April 2027 by `scripts/winter_samples/fetch.py`, unchanged.
- **Start date.** The table's first rows are from 1 November 2026 (the 6 November readiness check counted 4,180 rows
  since then). October samples have no logged issue and are left out.
- **The issued figure.** For a sample on day D at a lake: the `shadow_lake_range_v1` row for that `bw_id` with
  `target_day` D and lead 0 from the first issue at or after 06:00 Europe/London on D and before the sample time. If
  no issue falls in that window, the last issue on D before the sample time. If none, the row is not covered and is
  counted.
- **Results at a lab limit.** "<L" is inside the range when the issued low is at or below L, otherwise below it.
  ">L" is above the range when the issued high is below L, otherwise inside.

## Conditions

Fixed now. The first two are #584's conditions 1 and 3, the conditions the range passed in summer:

1. **The range is honest.** The share of covered results inside the issued 8-in-10 range (low to high) is between
   **70% and 90%**.
2. **No lake is badly off.** At each lake with 15 or more covered rows, at least **60%** inside.
3. **The order, for a word only.** The mean, over lakes with 15 or more covered rows, of the within-lake Spearman
   correlation between the issued likely reading (`median`) and the log10 count. Pass: the 95% interval lies wholly
   above **0.15**, the river winter word's bar. The interval: 2,000 resamples of whole ISO weeks (year and week
   together), seed 20261214.

**Not run** if fewer than 45 rows are covered or fewer than 2 lakes have 15 or more covered rows.

## Reported, deciding nothing

- The shares below and above the range, pooled and by lake; by month group (November; December to February; March
  and April).
- The order of production's lake chance over 900 as logged in `forecast_points` (`p_ecoli`, lead 0, same issue), the
  logged comparator, beside condition 3; and the paired difference.
- Leads 1 to 4: conditions 1 and 3 on the rows issued for day D from the first issue at or after 06:00 on D − k.
- The Serpentine and Colwick: their own-level range rebuilt from the frozen files with rain at the spot from
  Open-Meteo's previous-runs archive as a 06:00 build on D would have held it (2 cells, the RIVER-WINTER-DAYS rule),
  conditions 1 and 3. Rebuilt, not issued, so it decides nothing.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| 1 and 2 pass | A PR: the likely reading and range shown from October to April at these three lakes (and the spots that take their level), behind a switch that is off, worded as in summer with what it rests on. It reverses part of DESIGN's 20 October rule for lakes. Ethan decides; the first winter it could show is October 2027. |
| 1, 2 and 3 pass | The same, and a proposal for the winter "higher / lower than usual for this lake" word, with a winter usual made the way `lake_range_usual.py` made the summer one. |
| 1 or 2 fails | The range stays hidden in winter. The record says whether it was too narrow or too wide and where (lake, month group). Next candidate: a winter level or spread for lake-range-v1, fitted on this winter's rows, frozen, then scored once on winter 2027-28 under its own statement. |
| Not run | Recorded as not run. The recount of 15 January 2027 (#960) will already have said whether the sampling stopped. |

A pass supports a range and, with condition 3, an order word. It does not support "safe", a level, a colour or the
over-900 chance at lakes.

## Fixed now and not changed later

The lakes, the start date, the issue rule, the lab-limit rule, the three conditions and their bars, the interval, the
seed, the not-run rule, a single read, and the outcomes.

## Checks before the read

- **By 15 January 2027:** `shadow_lake_range_v1` holds rows for the three `bw_id`s on November and December days
  (owner: research sessions; a download of the state database, no result read).
- **Read:** on or after 1 June 2027, once the archive holds April 2027; by 30 June 2027. One read, logged in
  `docs/lake-winter/reads.jsonl`; a second read is refused.

**Next deliverable after this statement**: a logger for the own-level lakes (the Serpentine, Colwick and the other
lakes `lake_range_levels.v1.json` covers), in its own versioned table, so that a later winter can score what those
pages issued. Owner: research sessions. By 31 January 2027.

---

*Results go below this line.*
