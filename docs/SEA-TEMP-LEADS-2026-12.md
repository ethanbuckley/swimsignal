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

(Not yet run.)
