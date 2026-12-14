# Sea temperature on the next five days: the check, stated before any lead is scored

Written 14 December 2026, against main `3a180a93`. Owner: the Claude session "sea temperature days ahead", started
from the ambition session. Project ID **SEA-LEADS**.

This statement is committed and pushed before any lead is scored. Nothing above the line "Result" changes after
the read. If something must change, both versions are kept and the change is stated.

## What is being decided

Whether an English beach's page can give the sea temperature for each of the next five days (leads 1 to 5 from the
page's today) at the 368 coastal waters where today's figure is shown.

**What is there now** (checked by grep on 14 Dec): `src/dipcast/sea_temp.py` already shows today and up to four next
days ("Next days: Wed 11 °C, Thu 11 °C ...", `DAYS = 5`), from the daily file the Mac job writes. That shipped on
7 December by Ethan's decision about today's figure. No lead after today has been checked. Nothing in the repository
scores a sea temperature forecast at any lead. The daily file already holds six UK days (today and five more).

## Why a true forecast backtest is not possible, and what is done instead

- **Copernicus keeps no past forecast runs.** `copernicusmarine describe` (14 Dec) lists one version (`202511`) with
  one part (`default`). The original-files list for December 2026 holds one file per past day, named
  `..._b<bulletin>_hi<day>.nc`, with the bulletin two days after the day (the best estimate), and only today's
  bulletin for future days. A forecast issued on a past day is overwritten by the analysis.
- **The product's own document has no forecast-by-lead skill.** The QUID (CMEMS-NWS-QUID-004-013, issue 3.0, 28 May
  2025) gives SST against observations, bias about −0.05 °C and RMSD about 0.5 °C, "coastal areas may have a warm
  bias", and no section on skill by lead day (an earlier issue had one, IV.9; it is not in 3.0). The PUM says the
  daily data update "Daily at 12 pm (noon) UTC" and the forecast runs 7 days ahead (10 days for some files).
- **So the live page's lead k is bulletin lead k + 1.** The job runs at 06:30 UK time, before that day's bulletin, so
  page today comes from yesterday's bulletin. Page lead 5 is bulletin day 6, inside the 7-day forecast.
- **Held issued forecasts:** one. `~/dipcast-scratch/sea-temp/daily-probe/probe.nc`, fetched 8 Dec 2026 00:00 UTC
  (the 7 Dec bulletin), hourly, 8 to 13 Dec, over England. The site's build artifacts go back one day and hold only
  whole degrees. The live file on the `sea-temp` release is replaced each day.

The check therefore has two parts.

**Part A, backtest on the past (decides the bar).** For each measured beach row on day t, the figure a page would show
for day t if it had been read k days earlier and the sea had not changed since: the analysis day mean of day t − k at
the water's square, rounded to a whole degree. Call it the k-day-old figure. If a k-day-old figure is close enough to
the measured sea, a forecast that tracks the sea at least as well as "no change" is close enough too.

**Part B, the link (one held issue).** Whether the model's own forecast for lead k is at least as close to the later
best estimate as the forecast's today figure carried forward. This is the assumption Part A needs. One issue is one
weather situation in one month; it cannot give an interval, and that is a stated limit, not a pass on its own.

## The route, frozen here

No fitted number. Everything below is fixed before any lead is scored.

1. **Waters and squares.** The 368 coastal waters scored on 7 December, each with the square that check picked
   (`~/dipcast-scratch/sea-temp/model/squares.json`, the same as `data/raw/sea_temp_waters.json`).
2. **Day means.** As SEA-TEMP: the mean of a UK day's hourly values (23, 24 or 25), a day missing any hour has none.
3. **Rows.** The 7 December coastal rows (`~/dipcast-scratch/sea-temp/scored_rows.csv`, kind `coast`, 14,576
   water-days, 5 Aug 2024 to 26 Nov 2026), the measured value as there. A row is used only if the day means for t
   and every t − k, k = 1 to 5, exist, so every lead is scored on the same rows. Rows lost to this are counted.
4. **Figures.** Today's figure P0 = round half up of the day mean on t. The k-day-old figure Pk = round half up of the
   day mean on t − k. Error = figure minus measured, °C.

## The bar, per lead k (1 to 5), set before scoring

Lead k passes only if all four hold:

1. **Within 2 °C:** at least **75%** of rows have |Pk − measured| ≤ 2 °C. (SEA-TEMP's condition 3, which today's
   figure met at 83.4%.)
2. **Mean error** between **−1.0 and +1.0 °C**. (SEA-TEMP's condition 2.)
3. **Not worse than today's figure by more than a quarter degree:** the difference in typical error (RMSE of Pk minus
   RMSE of P0, on the same rows) has the upper end of its 95% interval at most **0.25 °C**. Interval: 2,000 resamples
   of whole waters, seed 20261214, 2.5th and 97.5th centiles of the paired difference.
4. **The link (Part B):** on the held issue, over the 368 squares, the root mean square of (forecast lead k − later
   best estimate) is at most the root mean square of (forecast today figure − later best estimate) plus **0.10 °C**.
   Unrounded day means. "Later best estimate" is the day mean of the archive as fetched for this check.

**Why these numbers.** The page shows whole degrees, and rounding alone adds about 0.29 °C RMS, so a quarter degree
on a typical error of 1.6 °C is smaller than the step a reader sees. Today's figure is already shown, with its error
said beside it, by Ethan's decision of 7 December; the question for a later day is whether it adds error a reader
would notice, not whether it clears the 1.5 °C bar today's figure missed. 0.10 °C in the link is a third of the
rounding error.

**Days shown.** Leads 1 to K, where K is the largest lead with every lead from 1 to K passing. A gap is never shown.

**Seasons.** Per lead, May to September and October to April are reported. A half with at least 100 rows and RMSE over
2.0 °C gets no day-ahead figure in its months (as SEA-TEMP's seasons rule). A half under 100 rows is "not checked in
these months" and the line says so.

**Reported, deciding nothing:** unrounded errors; the share of rows where Pk equals P0; errors by month; the same
figures at estuary waters (not shown on pages).

**Seen data, said plainly.** These rows and this archive were read on 7 December for today's figure, whose result is
known (1.60 °C, model cold in spring). No lead after today has been computed on them by anyone (grep, 14 Dec). The
route has no fitted part. The margins are relative to today's figure and were chosen knowing its result. This is a
backtest on seen rows with nothing fitted, not an unseen-years test; the record says so.

## Downloads, sized before any run

- **Part A:** none. The analysis (47 boxes, 2.5 GB, from 7 Dec) and the EA rows (28 monthly files) are on disk and
  read only.
- **Part B:** the held issue is on disk (36 MB). One Copernicus request for the best estimate of 8 to 13 Dec over the
  same box as `scripts/make_sea_temp.py`: 144 hours × 451 × 277 squares × 4 bytes, about 72 MB raw, about 36 MB as
  compressed netCDF (the daily job's 6-day file is 36 MB). One request, no retry loop, no Open-Meteo call.
  Saved under the scratch folder of this session, not the shared one.

## What ships

- **If leads 1 to K pass:** a switch, `DIPCAST_SEA_TEMP_AHEAD`, **off** by default. On, the page gives today and the
  next K days, with one sentence saying what this check found. Off, the page is as now. No workflow file is edited.
- **Keeping it fresh:** nothing new. The Mac job's file already holds six days. For monitoring, the job keeps a dated
  copy of each day's file on the Mac (about 48 kB a day), so issued forecasts exist to score later.
- **Monitoring, not a gate:** on or after **1 February 2027**, condition 4 again on every dated issue kept by then
  (at least 30), against the archive's later best estimate, with the interval resampling whole issues. Rollback: a
  lead whose point difference is over 0.10 °C is dropped.
- **If a lead fails:** it and later leads are not added. Today's page already shows leads 1 to 4 without a check; if
  any of those fail, the PR recommends removing them, as a reversal of the 7 December line for Ethan to decide. The
  next deliverable is then the dated-issue archive above and its read.
- **Outside England:** not covered. The EA archive is England only, and today's figure is not shown elsewhere.

The read is run once. The script refuses a second read.

---

## Result

### The read, 14 December 2026: days 1 and 2 pass, days 3 to 5 fail

Run once on 14 December 2026 (`scripts/sea_temp_check/leads.py score`), after this statement was pushed in
`c9e56bcd`. Numbers from [`docs/sea-temp/leads.json`](sea-temp/leads.json). One download: the best estimate for 8 to
13 Dec, 36 MB, one request.

**Rows.** 14,576 coastal water-days in, 265 lost because the day 1 to 5 days earlier is before the archive's first
whole day, **14,311 scored** at all 368 waters. Today's figure on these rows equals the 7 Dec check's in every row.
On them today's figure has typical error 1.61 °C, mean error −0.73 °C, 83.3% within 2 °C.

| Day after today | Typical error (RMSE) | Extra over today's figure (95% interval) | Mean error | Within 2 °C | Link: forecast vs today carried | Verdict |
|---|---|---|---|---|---|---|
| 1 | 1.73 °C | +0.12 (0.11 to 0.13) | −0.75 | 80.6% | 0.10 vs 0.52 °C | **pass** |
| 2 | 1.84 °C | +0.23 (0.21 to 0.24) | −0.77 | 78.1% | 0.13 vs 0.68 °C | **pass** |
| 3 | 1.93 °C | +0.32 (0.31 to 0.34) | −0.78 | 76.2% | 0.24 vs 0.68 °C | fail (condition 3) |
| 4 | 2.01 °C | +0.40 (0.38 to 0.43) | −0.79 | 75.0% | 0.36 vs 0.72 °C | fail (condition 3) |
| 5 | 2.08 °C | +0.47 (0.45 to 0.50) | −0.81 | 73.7% | 0.23 vs 0.66 °C | fail (conditions 1 and 3) |

The "extra" column and the first four columns are the k-day-old figure (Part A). The link column is Part B: on the
one held issue (7 Dec bulletin, page today 8 Dec, 368 squares), the root mean square distance of the model's forecast
from the later best estimate, against its today figure carried forward. Condition 4 holds at every day.

**Verdict: today and the next 2 days.** Days 3, 4 and 5 fail condition 3: a figure read 3 or more days early adds more
than a quarter degree of error. The intervals lie wholly on one side of the bar at every day, so no day is a near
miss.

**Seasons.** May to September (14,137 rows) is 1.73 and 1.84 °C on days 1 and 2, under the 2.0 °C season rule.
October to April has 174 rows (1.64 and 1.68 °C), "not checked in these months" in the line's sense: winter is barely
measured at beaches.

**Reported, deciding nothing.**
- By month, day 2: May 2.43 °C (mean −1.70), June 2.26 (−1.45), July 1.92, August 1.41, September 1.20. Today's
  figure in May is 2.14 (−1.50). The extra error is mostly spring warming, which "no change" misses.
- The share of rows where the k-day-old figure equals today's: 79%, 67%, 59%, 54%, 49% for days 1 to 5.
- Unrounded: today 1.58 °C; days 1 to 5: 1.70, 1.81, 1.91, 1.99, 2.06 °C.

**What this says.** Part A scores a figure that assumes the sea does not change, and it fails from day 3 mostly in
spring. Part B, on one December issue, found the model's own forecast 2 to 5 times closer to the later best estimate
than "no change". So the model's days 3 to 5 may well be good enough, but this check cannot show it: one winter issue
says nothing about spring, which is where Part A fails. That is inferred, not shown.

### What ships

- **`DIPCAST_SEA_TEMP_AHEAD`, off by default** (`src/dipcast/sea_temp.py`). On: the line gives today and the next 2
  days and ends "The days after today are the model's forecast; a check found figures read 1 or 2 days early
  typically within 1.7 to 1.8 °C." Off: the line as shipped on 7 December (today and up to four more days).
- **Turning it on removes days 3 and 4** that the page shows now without a check. That reverses part of the
  7 December line; the recommendation is to turn it on. Ethan decides (see DESIGN.md, "Sea temperature on the next
  days").
- **Keeping it fresh needs nothing new.** The Mac job's file already holds six days. The job's script now keeps a
  dated copy each day (`~/swimsignal-jobs/sea-temp-issues/`, about 48 kB) and retries the upload three times: on
  14 Dec the upload's delete of the old file went through, the connection then reset, and the site had no file until
  the next run. The Mac's sparse clone picks this up with `git -C ~/swimsignal-jobs/sea-temp pull` after merge.

### Next deliverable: days 3 to 5 on issued forecasts (SEA-LEADS-2), frozen here

The question Part A could not answer is whether the model's own day 3 to 5 forecasts are close enough in spring.
Only issued forecasts against beach samples can answer it, and Copernicus keeps none, so the dated copies are the
data.

- **Data:** the job's dated daily files from 15 Dec 2026 on, and EA beach samples from 15 May to 15 July 2027 at the
  368 waters, fetched as in SEA-TEMP.
- **Read once on or after 1 August 2027.** For each measured row on day t and each day k = 0 to 5, the whole-degree
  figure the page showed for t in the file dated t − k (k = 0 is today's figure from the file dated t).
- **Bar, per day 3 to 5:** this statement's conditions 1 to 3, with the issued figure in place of the k-day-old one,
  intervals resampling whole waters. A day passes only with every earlier day passing. A pass adds that day to the
  switch's days; a fail leaves two.
- **Monitoring of days 1 and 2 meanwhile:** on or after **1 February 2027**, condition 4 on every dated issue kept by
  then (at least 30), intervals resampling whole issues. Rollback: a day whose point difference is over 0.10 °C goes.
