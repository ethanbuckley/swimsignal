# Water temperature for the next days: a frozen-method backtest at leads 1 to 4

Statement written 11 December 2026 against main `6d113928`, under the workflow's "Backtest instead of waiting".
**It is pushed before any Open-Meteo request is sent and before any water reading from these rows is read.**
Results go below the line at the end. Nothing above the line changes after a result is seen. Any change is a dated
amendment, with both results kept. Register row: the river temperature row ("River temperature model", issue #492).
Nothing here changes a page, an issued estimate, a frozen window or the 2027 primary evaluation.

## Question

A place page shows one provisional water temperature, for today. Could it show the next four days too? Two parts:

1. Run as it would run for days ahead, is the estimate's error small enough to give a swimmer a usable "give or
   take"?
2. Is it better than carrying today's estimate forward?

## The frozen method

Nothing is refitted. The run reads these files at these hashes and refuses to score if any differs:

| File | SHA-256 |
|---|---|
| `src/dipcast/model/water_temp.py` | `29306b88330f064e478fd8fda224ef4f53a14d50943d74cbc11acd35133cd139` |
| `data/processed/water_temp_model.json` | `637674ae2b60631d0589a9eceec1ef4fd7fc9ed21d344c397dff7820e0e2087d` |
| `data/processed/water_temp_winter.json` | `4444fa139d1d36b7644f462177ada0c187fba12e92c275b8caeb2ff0c1f8764d` |

Each estimate is `water_temp.estimate_any(model, hourly, day, kind, upstream, elevation, lake_area)`, called as the
build calls it. So the route is chosen as on the page:
- rivers May to September: the tested river model;
- lakes May to September: the lake model under 1 km² or of unknown size, the lake curve at 1 km² and over;
- October to April: the W2 winter curves.

The shown value is its `temp_c`, whole degrees. Only `day` and the air in `hourly` change with the lead.

**Lead k** means: the estimate for day T, made at 06:00 Europe/London on day T − k (k = 0 to 4). Lead 1 is
tomorrow on the page.

## The air at issue time

**Issued forecasts, not archive weather.** Open-Meteo's previous-runs API keeps the forecast by lead. Each hour of
the hourly series takes:
- **at or before the issue time:** `temperature_2m`, the latest run for that hour (what the build's past days hold);
- **after the issue time:** `temperature_2m_previous_dayN`, the forecast issued N days before that hour, with N the
  hours from the issue time to that hour divided by 24 and rounded up (1 to 5).

This is the coastal C1 and BROWN-LEADS rule (`docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md`), applied to air
temperature.

Known differences from the live build:
1. At 06:00 the build would hold that morning's run. Here the rest of day T − k comes from the run a day older,
   so every lead is slightly penalised, never flattered.
2. The default forecast model mix may have changed during 2026. The archive keeps what was issued.

**Archive weather would cost the whole question.** If every day's air were the later analysis, the lead-k estimate
for day T would equal the lead-0 estimate for T. Its error would be the error already measured for today, at every
lead. The only thing that changes with lead is the air forecast's own error. So I use issued forecasts. The
archive-air version is reported beside, deciding nothing, as "perfect air forecast". The gap between the two is
what forecast air costs.

## Held-out rows

The measured water temperatures are EA Water Quality Archive readings, determinand 0076, fresh water (`2AZZ,2GZZ`).
They are the readings the model and the lake observations file were built from. Cleaning follows
`water_temp_winter_backtest.winter_rows`, so each row is one point and local day, the mean of that day's readings:
- the result is a number, in Celsius, from −1 to 35 °C;
- the point is typed river or lake in the water-temperature tests' point tables (model test first, then lake
  test), which also give its cell, water group, upstream length and lake area;
- sea points are left out.

| Set | Target days | Readings | Seen before? | Status |
|---|---|---|---|---|
| **Summer rivers** | 1 May to 30 Sep 2026 | `swimsignal-private/water-temperature/ea-2026/`, fetched 27 Oct 2026 for the lake test and not fetched again | The river model was fitted on 2000-22 and tested on 2023-25. No 2026 river reading has been scored, summarised or plotted for it in the model test, the lake test (which counted these rows by month and read no value), the winter backtest or the sensor replay | **Held out: the primary result** |
| Summer lakes | 1 May to 30 Sep 2026 | the same files | 2026 lake rows were the lake test's held-out set (#419). The register says no clean lake summer is left | **Development**, reported |
| **Winter, rivers and lakes** | 1 Oct to 10 Dec 2026 | a new fetch, below | W2 was fitted on October 2023 to April 2026 and tested on 2020-23. Nothing has read October-December 2026 | **Held out**, if it clears the gate |

**Cells.** Air is asked for at the 0.1° cell of each point, as the build does. The cells are chosen before any air is
fetched and without reading any result. From the cells with a 2026 row (summer or winter), they are taken in a fixed
hash order (`sha256("water-temp-days:" + cell)`):
- lake cells first, up to **50**;
- then river cells, up to **200 cells in all**.

Rows at other cells are not scored.

**Rows scored.** A point-day is scored only if all of these exist: the estimate at every lead 0 to 4, and the
persistence reference at every lead 1 to 4. So every lead is judged on the same rows. The share of rows lost to this
rule is reported.

## References

- **Persistence (the comparator):** today's estimate carried forward. For lead k it is the lead-0 estimate issued on
  T − k for day T − k (its "today"), compared with the reading on day T. That is what a page that shows only today
  tells a swimmer about day T.
- **Perfect air forecast**, reported only: the estimate for day T with archive air for every hour.

## Conditions, written before scoring

They apply to each season (summer: target May to September; winter: October to December) and each type, at each lead
k = 1 to 4. The error is shown estimate minus reading. Each interval is 95%, from a two-way cluster bootstrap: water
groups and ISO weeks of the target day, drawn with replacement independently, a row weighted by the product of its
group's and its week's counts. 2,000 draws, seed 20261211.

- **Gate:** at least 30 water groups and 300 rows. Below it: "too few to judge".
- **A, a usable error bar.** G_k is the 90th percentile of the absolute error, so 9 in 10 readings fell within ±G_k.
  The upper end of G_k's interval must be **3.0 °C or less**. The page's figure for that lead would then be
  N_k = the upper end rounded up to a whole degree: "give or take N_k".
- **B, no worse than persistence.** RMSE at lead k minus persistence's RMSE at lead k (same rows, same draws). The
  upper end of the interval must be **+0.10 °C or less**. That is a non-inferiority margin, stated now. An interval
  that merely includes zero does not pass.
- **A lead holds** when A and B both pass. A season and type can show days ahead up to the last lead L such that
  leads 1 to L all hold.

**Why 3.0 °C and not 2.** The river model's own test (2023-25, today's estimate) put 90% of errors within 2.51 °C
(`docs/WATER-TEMPERATURE-MODEL-TEST-2026-10.md`). So "9 in 10 within 2 °C" fails even for today, before any forecast
is involved. A 3 °C bar asks the days ahead to keep roughly today's spread. It still places a reading inside the
cold-water bands the lake test quoted (each about 5 °C wide).

**Reported, deciding nothing:**
- RMSE, bias, mean absolute error, and the share within 2 °C and 3 °C, at each lead, with lead 0;
- the same for persistence and for the perfect air forecast;
- the forecast air's daily-mean error against the archive, by lead;
- everything by type, by month, and for lakes by size (under 1 km², 1 km² and over, unknown).

## What each outcome leads to

| Outcome | What follows |
|---|---|
| **Summer rivers: leads 1 to L hold** | The record says what a river spot page could show from May: "about 14 °C on Saturday, give or take N" for leads 1 to L, N per lead from this read. The page change is a separate PR, with Ethan's wording decision. From then on the build logs each issued lead-k estimate (its own versioned log, never the page) for a monitoring read after 30 Sep 2027. Rollback: if a lead's 90th-percentile error there is more than 0.5 °C above the figure shown, that lead comes off the page |
| Summer rivers: lead 1 fails A | The days ahead carry the model's own error plus the forecast's, and that is too wide. No days-ahead figure. The record says whether the perfect air forecast would have passed: if so, the forecast air is the cost; if not, the model's own error is |
| Summer rivers: lead 1 passes A but fails B | The page has nothing better to say about the next days than today's estimate. No days-ahead figure |
| Winter clears the gate and holds | Same as summer rivers, for October to December, worded as tested on one autumn only |
| Winter is too few to judge | No winter claim. The record says when the EA archive would hold enough (it adds samples late) |
| Summer lakes (development) | No claim. If A and B hold, a stated read on May-September 2027 lake rows is the confirmation. Lakes keep today's provisional figure in the meantime |

A pass is about the estimate's past error. It is not a forecast of swimming conditions, a safety statement or any part
of a pollution level.

## Caps and isolation

- **EA:** at most 40 requests and 200 MB, `environment.data.gov.uk` only, 1.5 s apart, through the model test's
  client (`wt_fetch.EAClient`). Fresh water, October, November and 1 to 10 December 2026. Stop at the first 403,
  429, 5xx or redirect.
- **Open-Meteo:** `previous-runs-api.open-meteo.com` only. Six variables, hourly, UTC, 28 March to 10 December 2026
  (258 days), 5 cells a request. By Open-Meteo's weight rule, 0.6 × 258 / 14 = 11.06 a cell, so 200 cells is about
  2,211 weighted calls. **Cap: 2,300 weighted calls in a UTC day**, 10 s between requests.
  - It uses the coastal fetch's ledger, refusal rule, retries and resume (`scripts/coastal_c1/fetch_rain.py`).
  - The first 429, 401 or 403 stops it for the day.
  - It sends nothing unless this statement is committed and pushed.
  - No Open-Meteo use is in this Mac's `dipcast-scratch` ledgers for 8 to 11 December. Free limits: 600 a minute, 5,000 an hour,
    10,000 a day.
- **Caches** go to `~/dipcast-scratch/water-temp-days/{ea,air}`. The point tables and `ea-2026` are read only, hashed
  before and after.
- The run uses scratch `DIPCAST_ROOT` and `DIPCAST_STATE`. It reads no state release and writes no live file.

## Limits, stated now

- EA monitoring points are not swim spots. A reading is one moment, mostly in the working day; the estimate is for
  the day.
- One summer and one autumn. A hot spell or a cold one could move the figure; the read reports by month.
- September 2026 may be thin: the archive adds samples late, and the summer files are as they stood on 27 October.

---

## Results

### Run log (11 December 2026)

1. Statement `48a6d4ce`, then the script and tests `586afe50`, both pushed before any request.
2. **EA:** 01:25 UTC, 5 requests, all HTTP 200, 3.5 MB, 9,010 rows for 1 October to 10 December 2026 (cap 40).
3. **Plan** (no result read): 173 lake and 1,423 river candidate cells. The rule took 50 lake and 150 river cells.
   They hold 2,953 summer river rows, 446 summer lake rows, 1,094 winter river rows and 120 winter lake rows.
4. **Open-Meteo:** 40 requests to the previous-runs API, all HTTP 200, no refusal, 2,211.4 weighted calls (cap 2,300).
   Every hour of every variable was present at every cell.
5. **Build** (no result read): an estimate at every lead and a persistence value for all 4,613 rows, so no row was
   lost to the complete-rows rule.
   - The cell elevations from these answers equal the model test's at all 200 cells.
   - The frozen hashes checked out.
   - The point tables hash as in the winter backtest (`d532f140…`, `1c0f8298…`) before and after; `ea-2026`, the
     new EA pages and the air were unchanged across the build and the score.
6. **Score:** one run. Outputs: `docs/WATER-TEMP-DAYS-2026-12-{plan,build,score}.json`.

### Result

Error is shown estimate minus EA reading, °C. G is the 90th percentile of the absolute error. Intervals are 95%, two-way
(water group and ISO week).

**Summer rivers, May to September 2026 (held out): no lead holds.** 2,953 rows, 459 water groups, 23 weeks.

| Lead | RMSE | G (9 in 10 within) | A: upper ≤ 3.0 | RMSE − persistence | B: upper ≤ +0.10 |
|---|---|---|---|---|---|
| 0 (today) | 1.82 [1.59, 2.08] | 2.9 [2.5, 3.3] | | | |
| 1 | 1.84 [1.60, 2.11] | 2.9 [2.5, 3.2] | fails | −0.10 [−0.16, −0.04] | passes |
| 2 | 1.87 [1.62, 2.15] | 2.9 [2.6, 3.3] | fails | −0.31 [−0.41, −0.20] | passes |
| 3 | 1.87 [1.64, 2.14] | 2.9 [2.6, 3.3] | fails | −0.46 [−0.61, −0.31] | passes |
| 4 | 1.88 [1.64, 2.13] | 3.0 [2.6, 3.4] | fails | −0.58 [−0.82, −0.38] | passes |

**Winter rivers, 1 October to 10 December 2026 (held out): leads 1 to 4 hold.** 1,094 rows, 351 water groups, 10 weeks.

| Lead | RMSE | G (9 in 10 within) | A | RMSE − persistence | B | Give or take |
|---|---|---|---|---|---|---|
| 0 (today) | 1.45 [1.28, 1.68] | 2.3 [2.0, 2.7] | | | | |
| 1 | 1.46 [1.27, 1.71] | 2.3 [2.0, 2.7] | passes | −0.15 [−0.22, −0.07] | passes | 3 |
| 2 | 1.47 [1.28, 1.71] | 2.3 [2.1, 2.7] | passes | −0.30 [−0.47, −0.16] | passes | 3 |
| 3 | 1.48 [1.28, 1.74] | 2.3 [2.1, 2.8] | passes | −0.39 [−0.58, −0.22] | passes | 3 |
| 4 | 1.53 [1.32, 1.81] | 2.4 [2.1, 2.9] | passes | −0.43 [−0.69, −0.18] | passes | 3 |

**Summer lakes (development): no lead holds.** 446 rows, 61 water groups. A fails at every lead: G's upper end is 3.4
to 3.5. B passes at every lead, at lead 1 only just (−0.12, interval −0.25 to +0.00).

**Winter lakes: too few to judge.** 120 rows at 54 water groups, under the 300-row gate. Reported only: RMSE 1.45 °C at
lead 1 and 1.53 at lead 4.

**Reported, deciding nothing:**
- **The forecast air costs little.** With archive air for every day ("perfect air forecast"), summer river RMSE is
  1.82 and winter 1.47. The issued forecast adds at most 0.06 °C, at lead 4. The forecast's daily-mean air error grows
  from 0.8 °C at lead 1 to 1.4 °C at lead 4 in summer (it reads 0.3 °C cold), and from 0.65 to 1.8 °C in winter. The
  7-day mean the estimate leans on dilutes it.
- **Carrying today forward gets worse fast.** Summer river RMSE 1.94 at lead 1 and 2.46 at lead 4; G 3.1 and 4.0.
- **Biases are small:** summer rivers +0.02 to −0.01 °C at leads 1 to 4, winter rivers −0.05 to −0.08.
- **Within 2 °C:** summer rivers 78% at lead 1 and 77% at lead 4; winter rivers 86% and 85%. **Within 3 °C:** 92% and
  91% in summer, 96% at every lead in winter.
- **By month, rivers, lead 0 then lead 4:** May 1.70 and 1.72; June 1.71 and 1.74; July 2.22 and 2.33; August 1.89 and
  1.93; September 1.46 and 1.52; October 1.35 and 1.37; November 1.51 and 1.58; December (49 rows) 2.01 and 2.51.
- **Lakes by size, summer, lead 0 then lead 4:** 1 km² and over 1.60 and 1.64 (134 rows); under 1 km² 1.66 and 1.80
  (93); unknown 1.66 and 1.72 (219).
- **Today's summer river estimate did worse in 2026 than in its test.** RMSE 1.82 against 1.56 on 2023-25, worst in
  July (2.22). By the old wording rule (RMSE rounded up to a whole degree) the page's "typically within 2 °C" still
  holds. This is a lead-0 figure on held-out rows, not part of this test's conditions.

### Read against the statement

**Summer rivers: lead 1 fails A, at every lead.** The days ahead are no worse than today: RMSE rises by 0.02 to 0.06 °C,
and every lead beats carrying today's figure forward by an interval that excludes zero. But the bar was a 9-in-10
spread whose interval stays inside 3 °C, and today's estimate itself misses it (upper end 3.3). The perfect air forecast
misses it too (upper end 3.2). So, as stated, the cost is the model's own error, not the forecast air. No days-ahead
figure for summer.

**Winter rivers: leads 1 to 4 hold.** For October to December, a river spot page could show each of the next four
days as **"about 8 °C on Saturday, give or take 3"**, worded as tested on one autumn (October to December 2026).
Nine in ten readings fell within 2.3 to 2.4 °C, and the upper ends (2.7 to 2.9) round up to 3. December carried only
49 rows, and its lead-4 RMSE was 2.51, so the claim is mostly October and November.

**Lakes:** no claim. Summer lakes are development and fail A. Winter lakes are too few to judge.

### What it means

- **Established (held out):** in October to December 2026, the river estimate for each of the next four days was as
  good as today's (within 0.08 °C of RMSE) and better than repeating today's figure. Nine times in ten it was within
  2.4 °C of the EA's reading.
- **Established (held out):** in summer 2026 the same was true of the days ahead, compared with today. But today's own
  spread, about 3 °C for 9 in 10 readings, was too wide for the bar set here.
- **Inferred, not checked:** the summer miss is in July's heat (2.22 °C RMSE at lead 0). That fits a model fitted on
  2000-22 summers meeting a hotter one, but this run did not test it.
- **For a swimmer:** from October, a river spot's page could say what the water will be like on the next four days,
  give or take 3 °C. In summer it should keep showing today's figure only. If it did show the days ahead, they would
  not be worse than today's figure; the bar is what they miss, not the forecast. Nothing on the site changes from this
  record.

### Next

- **Winter, release (Ethan decides the wording):** the page change is a separate PR. It shows leads 1 to 4 at river
  spots from October to December only, as "about N °C on <day>, give or take 3", and logs every issued lead-k figure to
  its own versioned file.
  - **Monitoring:** the same script, run on October to December 2027 after 31 March 2028 (the EA archive fills late).
  - **Rollback:** a lead comes off if its G there is more than 0.5 °C above 3.
- **January to April:** not tested. The same script can read January to April 2027 once the EA archive holds them,
  about mid-May 2027 (October and November 2026 were in it by 11 December). Until then the days ahead stop at 31
  December.
- **Summer:** no figure for 2027. What would reopen it is a summer model whose own 9-in-10 spread clears 3 °C on a
  held-out summer, not a better forecast. The July miss is the place to start.
- **Lakes:** a stated read on May to September 2027 lake rows. In winter, more lake rows: they reach the gate only
  with more months.

## Release (11 December 2026, #PRNUM)

Added after the results above; nothing in them changed.

- **What shows:** at river spots, each of the next four days in October to December, the same estimate the page gives
  for today, as "About 7 °C" with "give or take 3 °C, 9 times in 10" (docs/DESIGN.md, "The water temperature on the
  next four days"; the wording waits on Ethan). `src/dipcast/water_temp_ahead.py` holds the gate: river spots, leads
  1 to 4, a day in October to December, a forecast fetched that day, the winter curve, and the three files at the
  hashes above.
- **Log:** every issued figure at a river spot, lead 0 to 4, with issue time, forecast time, spot, lead, day and value,
  in the table `water_temp_days_v1` of the state database (`state/dipcast.duckdb`). The site build already uploads that
  file to the `state` release, so no new Worker, schedule, secret or variable.
- **Monitoring and rollback:** as in Next. `leads_kept` in the same file applies the rule; a lead comes off by setting
  `LEADS` to what it returns.
- **Known weaknesses, kept as such:** December had 49 rows, with the largest errors (lead-4 RMSE 2.51), so the claim
  rests mostly on October and November. This is one autumn. This test issued at 06:00; a build issues when it runs,
  so a lead counted from a build just after midnight runs up to about 6 hours longer than tested (inferred from the
  issue rule, not measured). None of these is a separate cut of the pooled result.
