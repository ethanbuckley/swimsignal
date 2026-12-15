# The river winter word on the next four days: the statement

Written 14 December 2026 against main `5aa67d2e`. Pushed **before any forecast rain is fetched for these rows,
before any 2024-25 winter result at these points is read, and before anything is joined to a result**. Project ID:
RIVER-WINTER-DAYS. Owner: the research sessions. It is step 5 of the year-round plan (#961) and extends
[RIVER-WINTER-READ](RIVER-WINTER-READ-2026-11.md), whose rules, results and files it does not change.

Nothing above the results line changes after a result is seen. A change is a dated amendment with both versions kept.

**Nothing on the site changes from this test, whatever the result.** No frozen file, issued prediction, active window
or switch is touched. A pass leads to a build behind a switch that is off, and to Ethan's decision.

## Why now

- Since 25 November 2026 (`DIPCAST_RIVER_WINTER_LINE=1`) river places with overflows upstream carry the winter word
  ("higher than usual here for October to April", or lower, or about usual). On the live forecast of 14 December, 69
  of 93 river places carry it. It sits on today's day only (`forecast.py`: `days[j] == now.floor("D")`), because the
  winter read scored lead 0 with the day's measured rain. A swimmer who picks Saturday on a Thursday reads "Tested
  only for May to September".
- The question a reader is asking in winter is often about a later day. History can answer part of it: Open-Meteo's
  previous-runs archive keeps what the forecast said one to four days ahead, from early February 2024
  (`rainfall_leads.py`; the shared cache's lead files start between 3 and 6 February 2024 at 22:00 UTC).
- The same move was made for water temperature at river places (#902, DESIGN "Reversing 'today only' at river places,
  October to December"), where the days ahead were tested and held.

## The question

**At a river monitoring point with overflows upstream, does the frozen river estimate still put a point's winter days
in the right order when its rain and its upstream spills are what a build at 06:00 Europe/London on day D − k would
have held, for k = 1, 2, 3 and 4?**

## What kind of evidence this is

Development, for three reasons:

1. The rows are from 2024 and 2025. The river E. coli model was fitted on bathing-water samples from 2023 to 2026.
   RIVER-UNSEEN named these rows development before its read.
2. The spill model and its per-lead calibration were fitted on spills from 2023 to 2025.
3. This statement is written knowing the lead-0 winter result at the same points' even winters, 2012 to 2022.

No model has been scored on these rows and no result in them has been read. RIVER-UNSEEN set them aside unscored.
The inventory of 14 December (#960 and the counts below) read every column except the result.

There is no unseen archive set to confirm a pass. In the sealed table, routine river monitoring (purpose MU) falls
from about 60 rows a month to 4 after July 2025 and has no October to April row after April 2025. The winter of 2026
holds 212 river rows at 50 points, none with 15 rows at a point and none at the 59 kept points. So confirmation has to be prospective, at the river bathing waters the Environment Agency samples in
winter (three this winter: Friars Meadow, Sheep's Green and Salisbury; 23 rows to 3 December). The builds already log
an E. coli figure at every lead in `forecast_points`, but it is the soil-moisture figure, not the one the word is made
from. Logging the plain figure at every lead is part of what a pass leads to (below).

## The figure

Production's river chance of a sample over 900, **without soil moisture**: `data/processed/ecoli_model.json`, SHA-256
`7daf7c8e407a82ba1344ab1b925092953791c138d690d5dc18093221d49ca09c`. River form, lake terms zero, its day-of-year terms
included. This is the figure the winter word is made from (`p_plain` in `forecast.py`) and the one the winter read
scored. Nothing is fitted or chosen here.

The spill side, as on main at this commit:

- `data/processed/spill_model.pkl`, SHA-256 `faa7917e2be725a9441b277fc111091c5bdffe45c80ab4fd042682aa9de4210e`.
- `data/processed/lead_calibration.json`, SHA-256 `734202bc7f22af38fd72d65c4038bb51828b11f5436ed1de40ffa0f381ad0f09`.

The read refuses to run if any of the three differs.

## The inputs at issue time

For a sample on day D and lead k, the issue time T is 06:00 Europe/London on D − k.

- **Rain at the point.** The model's two windows are the 48 and 24 hours ending 12:00 Europe/London on D
  (`ecoli.SAMPLE_HOUR`). Each hour takes:
  - an hour ending at or before T: the archive's latest value (`precipitation`, lead 0 in the cache);
  - an hour ending after T: `precipitation_previous_dayN`, with N the hours from T to the hour's end divided by 24
    and rounded up, **capped at 4**. At lead 4 the last six hours of the window would need N = 5, which the cache
    does not hold; they take the four-day forecast. This flatters lead 4 slightly.
- **Upstream spills.** `scripts/replay_ecoli_leads.py`'s rule, unchanged: an overflow's spill chance on source day S
  uses daily rain at lead max(k − (D − S), 0) and the deployed calibration for that lead, then the transport step
  (`combine_daily_leads`). The 30-day total and the antecedent index use lead 0 throughout. Upstream overflows,
  weights and travel times are those RIVER-UNSEEN's row builder finds for the point (`build_rows.point_up`).
- **Coverage.** A row is scored at lead k when both rain windows have at least 90% of their hours and the share of
  transport weight with no rain (`missing_share_leads`) is at most production's `MAX_MISSING_SHARE`. Otherwise it is
  left out at that lead and counted.

Known differences from a real build, stated now: the archive stitches runs hour by hour, where a build holds one run;
the latest value for past hours is the archive's, which flatters them slightly; live spill feeds are not replayed,
as in the winter read; there is no soil moisture, as in the figure.

## Rows

From the sealed table (`swimsignal-private/river-unseen/samples.parquet`, SHA-256 `95ca8c9f…`), a row is in when all
of these hold. Each is decided without a result.

- Material "RIVER / RUNNING SURFACE WATER".
- Purpose MS, MP, MU, MN, PI or PN (RIVER-UNSEEN's kept purposes).
- Sample taken in October to April.
- Sample day from 10 February 2024 to 30 April 2026: the first day whose windows lie inside the archive's forecasts
  at every lead, to the end of the last winter in the table.
- At one of RIVER-UNSEEN's 59 kept points (`docs/river-unseen/points.csv`, `kept_point`). No new point rule.

Counted on 14 December 2026 from every column except the result:

| | Rows | Points |
|---|---|---|
| All | 364 | 12 |
| Winter 2024 (14 February to April 2024) | 102 | 11 |
| Winter 2025 (October 2024 to 23 April 2025) | 262 | 10 |
| Winter 2026 | 0 | 0 |

361 rows have purpose MU, 2 MN, 1 PI. Nine points have 40 rows each and decide the read: AN-DEB020 (Deben), AN-TUD070
(Tud), AN-ORE040 (Ore), NW-88003840, NW-88003867 and NW-88003872 (Wyre system), SW-81020105, SW-81020165 and
SW-81020802 (Yealm system). They sit in 5 river systems (S06, S12, S25, S30, S35): 3 Anglian, 3 North West, 3 South
West. Three points have 4, 2 and 1 rows and count only in the level figures.

Results are parsed as RIVER-UNSEEN parses them (`build_rows.parse_result`); the measure is the log10 count.

## Conditions, at each lead separately

Fixed before the read. Seed 20261214. The winter read's two conditions and bar, unchanged:

1. **Raw order.** The mean, over points with 15 or more covered rows, of the within-point Spearman correlation
   between the figure at lead k and the log10 count. Pass: the 95% interval lies wholly above **0.15**.
2. **Order beyond the calendar.** The same, after taking off, from both the figure's log-odds and the log10 count,
   the point's own mean for that calendar month (point-months with fewer than 3 rows are left out). Pass: the 95%
   interval lies wholly above **0.15**.

The interval: 2,000 resamples of river-system winters drawn with replacement, RIVER-UNSEEN's method. Month means are
recomputed inside each resample. There are 5 systems and 2 winters, so 10 system-winters. The interval rests on few
rivers, and the read reports each condition with each system left out in turn.

**Lead k passes** when both conditions pass at lead k and at every shorter lead. The word can then go on days 1 to k.

**Not run at lead k** if fewer than 7 points have 15 or more covered rows or fewer than 250 rows are covered.

## Reported, deciding nothing

- **Lead 0 on the same rows**, twice: with the archive's latest values (the same source as leads 1 to 4, so the
  drop by lead is the forecast's alone), and with ERA5-Land as the winter read had it (the link to that read).
- **Today's figure carried forward**: the lead-0 figure for day D − k scored against the sample on day D. This is
  what a reader has if they assume today's word holds. The read says whether lead k beats it, paired, same resamples.
- **Rain in the 48 hours alone at lead k**, both conditions. It is the input of the rain word at places with no
  overflow upstream.
- **Exposure alone at lead k**: the input of the winter level.
- **How far the figure moves before the day**: the within-point rank correlation of the lead-k figure with the lead-0
  figure on the same rows.
- Coverage by lead; each system left out; the share over 900 and the mean figure at each lead (no claim on size).

## What each outcome leads to

| Outcome | What follows |
|---|---|
| Leads 1 to k pass | A PR: the winter word on days 1 to k, behind a new switch that is off (`DIPCAST_RIVER_WINTER_DAYS`), with the method page saying it rests on forecast rain at 9 monitoring points in 2 winters. In the same PR, the plain figure logged at every lead in `forecast_points`, so the winter bathing-water samples can check it. Ethan decides on the switch. It would reverse "Today's day only" in DESIGN's "The same word in winter, built and switched off" (24 November 2026), for days 1 to k only. |
| Lead 1 fails | Days 1 to 4 keep "Tested only for May to September". The record says whether today's figure carried forward or rain alone did better. If one of them passes both conditions, it is the next candidate, under its own statement. If neither does, the reason the days ahead fail is the forecast rain, and the word stays on today. |
| Not run | Recorded as not run. Next: the same read on every EA river point's winter rows in 2024-26 (about 1,360 rows, 43 points with 15 or more, counted 14 December), with RIVER-UNSEEN's point rules run on the new points first, under an amendment pushed before any result. |

A pass supports an order word on a later day. It does not support a figure, a range, a colour, a level or "safe".

## The fetch

From this Mac, never from CI. Open-Meteo previous-runs, five variables (`precipitation` and
`precipitation_previous_day1` to `4`), `rainfall_leads.py`'s request shape.

- Cells: the point cells and upstream overflow cells of the 12 points, a subset of RIVER-UNSEEN's 85 cells
  (`docs/river-unseen/rain_cells.csv`). The shared cache holds lead files for 25, 29 and 25 of those 85 cells for
  2024, 2025 and 2026 (checked 14 December). A cell whose shared file covers its dates is copied into the study's
  scratch cache. **The shared cache is read, never written.**
- Dates: 1 January to 30 April 2024, 1 September 2024 to 30 April 2025 and 1 September 2025 to 30 April 2026, so each
  sample has its 30 days of antecedent rain and its travel days.
- Size, at most (all 85 cells missing): 604 days a cell, 21.6 weighted calls a cell by Open-Meteo's rule
  (0.5 × 604 / 14), 1,834 in all, in 51 requests of 5 cells. Cap 1,000 weighted calls a UTC day, as the C1 lead
  fetch: two days at most. Requests 5 s apart. A ledger line per request; a refusal stops the fetch.

## Fixed now and not changed later

The issue hour, the window ends, the lead rule for each hour and its cap at 4; the spill replay rule; the coverage
rule; the rows; the figure and the three files; the conditions, bar, seed and interval; the nesting of leads; the
not-run rule; a single read; the outcomes.

## How it is run

```
export DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache PYTHONPATH=src
python scripts/river_winter/days_fetch.py <scratch>/cache
python scripts/river_winter/days_read.py build <sealed samples.parquet> <private out dir>
python scripts/river_winter/days_read.py read <private out dir>
```

The scripts come in the read's PR. `read` refuses to run unless this file and the scripts are committed and the three
files match. It writes `docs/river-winter-days/result.json` and appends one line to
`docs/river-winter-days/reads.jsonl` whatever it shows; a second read is refused. Built rows hold results and stay out
of git.

**Next deliverable**: the fetch, the row build and the single read, in one PR. Owner: the research sessions. By 21
December 2026.

---

## Amendment 1, 14 December 2026: before any forecast rain is fetched

Pushed before the fetch, the build and the read. It changes no row, figure, condition, bar, seed or outcome.

- **A count, corrected.** "Nine points have 40 rows each" was wrong: the three Wyre-system points (NW-88003840,
  NW-88003867, NW-88003872) have 39 each, the other six 40. The total, 364 rows at 12 points, is unchanged
  (`days_read.py counts`, which reads no result).
- **Fewer dates fetched.** No row falls in the winter of 2026, so 1 September 2025 to 30 April 2026 is not
  fetched. The spans are 1 January to 30 April 2024 and 15 August 2024 to 30 April 2025; the second starts earlier
  than the 1 September stated so that a row on 1 October has its full 30 days of antecedent rain and its travel days.
- **The cells.** 27 cells (`docs/river-winter-days/cells.csv`, from `days_read.py cells`, no result read). The shared
  cache's lead files cover both spans at every lead for 8 of them, which are copied. 19 are requested: 8 requests,
  about 258 weighted calls, well under the stated cap.
- **ERA5-Land at lead 0** comes from the cell files already on disk (`~/dipcast-scratch/era5land`, 2024 and 2025,
  all 27 cells). No request.
- **Stated so the code can be checked against it.** Lead 0 is the archive's latest value for every hour, as in
  `replay_ecoli_leads.py`. Each window ends at the sample day's midnight plus 12 hours, and the day of year is the
  sample day's, both as `forecast.py` does it. Today's figure carried forward is the lead-0 figure made in full for
  day D − k (its own rain windows, exposure and day of year). A row's coverage is judged at each lead separately.

---

*Results go below this line.*

## Result, read once on 14 December 2026

Read at 18:40 UTC by `days_read.py read` at commit `9173261d`, logged in
[`docs/river-winter-days/reads.jsonl`](river-winter-days/reads.jsonl); the full output is
[`result.json`](river-winter-days/result.json). Rows file SHA-256 `8e8f61e4…`. The fetch made 8 requests, all
answered, 257.9 weighted calls. The shared rain cache, the sealed table, the river network, the overflow and lake
files and the three frozen model files have the same fingerprints before and after
([`shared_inputs_fingerprint.txt`](river-winter-days/shared_inputs_fingerprint.txt)).

**Outcome: leads 1 to 4 pass.** All 364 rows were covered at every lead. Nine points had 15 or more rows at every
lead.

| Lead | Condition 1, raw | Condition 2, month removed | Moves (rank corr. with lead 0) |
|---|---|---|---|
| 0 (archive's latest) | 0.596 (0.459 to 0.811) | 0.609 (0.291 to 0.746) | |
| **1** | **0.603 (0.452 to 0.820)** | **0.605 (0.231 to 0.765)** | 0.965 |
| **2** | **0.592 (0.453 to 0.820)** | **0.613 (0.292 to 0.802)** | 0.933 |
| **3** | **0.561 (0.473 to 0.779)** | **0.576 (0.329 to 0.757)** | 0.891 |
| **4** | **0.522 (0.449 to 0.782)** | **0.535 (0.287 to 0.765)** | 0.807 |
| 0 (ERA5-Land, the winter read's source) | 0.592 (0.472 to 0.800) | 0.592 (0.240 to 0.700) | |

Reported, deciding nothing (month removed, with intervals):

| Lead | Rain in 48 h alone | Exposure alone | Today's figure carried forward | Lead k less carried forward |
|---|---|---|---|---|
| 1 | 0.570 (0.224 to 0.732) | 0.563 (0.279 to 0.730) | 0.542 (0.340 to 0.750) | +0.063 (−0.125 to +0.175) |
| 2 | 0.569 (0.305 to 0.783) | 0.588 (0.358 to 0.713) | 0.390 (0.134 to 0.553) | +0.223 (+0.137 to +0.333) |
| 3 | 0.511 (0.309 to 0.734) | 0.570 (0.356 to 0.662) | 0.237 (−0.142 to 0.274) | +0.339 (+0.285 to +0.609) |
| 4 | 0.453 (0.205 to 0.702) | 0.525 (0.339 to 0.666) | 0.217 (−0.218 to 0.283) | +0.318 (+0.209 to +0.559) |

With each river system left out in turn, condition 2 stays between 0.50 (lead 4, S35 out) and 0.64. 45.9% of
results were over 900; the mean figure was 29.1% at lead 0 and 29.1% to 30.8% at leads 1 to 4 (no claim on size). 0.5% of results sat
at a lab limit.

### What this supports

Established, on these rows:

- The frozen river figure, built from the rain and spills a 06:00 build held one to four days before, put each
  point's winter days in order at every lead, both raw and with each point's month means removed. Both intervals sit
  wholly above 0.15 at every lead.
- The order fades with lead, as the forecast does: condition 1 falls from 0.60 at lead 1 to 0.52 at lead 4, and the
  lead-4 figure's rank agreement with lead 0 is 0.81.
- From lead 2, the forecast figure beats carrying today's figure forward: the paired difference is above zero at
  leads 2, 3 and 4. At lead 1 it is not shown to: +0.063, with an interval that includes zero.

Inferred, not shown:

- That this holds at swim places. These are 9 routine monitoring points in 5 river systems, not bathing waters.
- That it holds in other winters. The intervals rest on 10 system-winters, and the lower ends of condition 2
  (0.23 to 0.33) are much nearer the bar than the central values. The central values rest on 9 points.
- That the word adds much on day 1 beyond today's word. On these rows tomorrow's figure and today's carried forward
  were close.

This is development evidence (see "What kind of evidence this is"). It supports an order word on days 1 to 4. It
does not support a figure, a range, a colour, a level or "safe".

### What follows, as fixed above

A PR: the winter word on days 1 to 4 behind a new switch that is off (`DIPCAST_RIVER_WINTER_DAYS`), with the method
page saying it rests on forecast rain at 9 monitoring points in 2 winters, and in the same PR the plain figure logged
at every lead in `forecast_points`, so this winter's river bathing-water samples (Friars Meadow, Sheep's Green,
Salisbury) can check it after April 2027. Ethan decides on the switch. Switching it on reverses "Today's day only" in
DESIGN's "The same word in winter, built and switched off" (24 November 2026), for days 1 to 4 only.
