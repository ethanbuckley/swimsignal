# River level on the next four days: statement, written before any held-out score

Written 15 December 2026, against main `c8cdff73`. Owner: the Claude session "river level ahead", started from the
ambition session. Project ID **RIVER-LEVEL-AHEAD**. A new candidate, not one of the steps in
[AMBITION-APP-2026-12.md](AMBITION-APP-2026-12.md).

This statement is committed and pushed before any held-out row is scored. The bar below was written before any
model was fitted. The frozen model's hash is added in a second commit, also pushed before the read. Nothing above the
line "Result" changes after the read. If something must change, both versions are kept and the change is stated.

Nothing on the site changes with this statement. No forecast, frozen file, active window or the 2027 primary
evaluation is touched. **This is not a swimming-safety forecast.** It forecasts a gauge's river level, not whether a
river is fit to swim in.

## What is being decided

Whether a river place's page can say something about the river level on each of the next four days (leads 1 to 4
after the issue day), from the Environment Agency gauge the site already reads for its River level tile.

**What is there now** (checked by grep on 15 Dec 2026, `src/`, `scripts/`, `docs/`): nothing forecasts a river level
at any lead. The site reads the latest reading of every EA level measure in one flood-monitoring request each build
(`flows.latest_levels`) and each spot's nearest gauge on its own river within 15 km (`flows.station_pick`, kept a week
in `ea_level_stations.json`), and labels it against the gauge's EA usual range (`typicalRangeLow` to
`typicalRangeHigh`): low under 0.15 of the range, usual to 0.6, high to 1.0, very high above
(`flows.RiverState.label`). The planner says "a reading now, not a forecast" on later days (`dayplan.js`). The
"River level" work of November 2026 (RIVER-LEVEL-CANDIDATE, PLACE-LEVEL) is about E. coli levels, not water height.
River rises (#627, C3) forecast a rise within 3 hours, not a daily level.

## The gauges and places

The 45 spot gauges of the river-rises C3 run (`docs/RIVER-RISES-C3-2026-11-frozen.json`): the gauges the site picked
for its river places on 26 October 2026 that have an EA Hydrology 15-minute level series, with the usual range from
that file. They serve the places in `docs/RIVER-RISES-SCOPE-2026-10-gauges.csv` (column `spots`). Ten more spot
gauges have no Hydrology series and cannot be backtested; they are out of scope and get no forecast. River systems
(the C3 file's `system`) are the clusters.

## Inputs, as they would have been at issue time

The forecast is issued at **06:00 UTC on day D0**, for the UTC days D1 to D4.

- **Level now:** the gauge's last Hydrology reading at or before **05:00 UTC** on D0 (one hour allowed for
  publication; the one measured snapshot, #627 scope, had a median age of 0.5 h). None in the 24 hours before 05:00:
  no forecast for that issue, and the row is left out for every model alike.
- **Recent level:** the readings 24 and 72 hours before that (within 3 hours of those times), and the mean of D-1.
- **Recent rain:** catchment-mean hourly rain over the 24, 72 and 168 hours to 00:00 UTC on D0, from the Open-Meteo
  previous-runs API's `precipitation` (the latest run for each past hour, close to what the live forecast API's
  `past_days` gives). Catchment: the 0.1° cell at the gauge and the C3 run's radar cells for that gauge, averaged.
- **Forecast rain:** the catchment-mean daily rain for D0 from `precipitation_previous_day1` (issued on D-1, the
  newest issue certainly out by 06:00 on D0), and for each Dj (j = 1 to the lead) from
  `precipitation_previous_day{j}` (issued on D0). A day's rain needs 20 of 24 hours.
- **Season:** day-of-year sine and cosine; the gauge's usual range in metres; the gauge's climatology for D0 and Dk.

**Known differences from live.** Hydrology readings are quality-checked; the live flood-monitoring reading is raw and
can be edited later. Publication delay was measured on one evening only. The previous-runs `previous_dayN` hour is
the run of N days before at about 00 UTC; a live build at 06:00 would have that run too.

## The target

The **mean level of UTC day Dk** at the gauge, in metres, from its Hydrology 15-minute readings (Missing or Rejected
readings dropped; a day needs 80 of 96 readings). Its band is the site's: the day mean's position in the gauge's usual
range, low, usual, high or very high, with the cuts above.

## The comparators

- **Persistence:** level now, carried to every day.
- **Climatology:** the gauge's median day-mean for that day of the year, ±15 days, over 1 January 2021 to 31 January
  2025 (no day after the development period), needing 60 values.

## The candidate, fixed before fitting

One gradient-boosted regression per lead (scikit-learn `HistGradientBoostingRegressor`, absolute-error loss, seed
20261215), pooled over gauges, predicting the change from level now to the day-Dk mean as a share of the gauge's usual
range. The prediction in metres is level now plus that change times the range. Inputs: level now, its 24 h and 72 h
changes, D-1's mean, its departure from climatology, the climatology's change from D0 to Dk (all as shares of the
range), the three recent rain sums, the forecast rain for D0 to Dk, season, and the range in metres. A missing input
is passed as missing (the model handles it); a missing level now gives no forecast.

**Tuning on the development period only.** Eight settings (learning rate 0.05 or 0.1, 15 or 31 leaves, 200 or 400
trees, 40 rows a leaf): four contiguous blocks of development issue days, each held out in turn with 5 days of
embargo either side; the setting with the lowest mean ratio of its error to persistence's across leads is chosen and
refitted on all development rows. That fit is frozen: the pickled models' SHA-256, the script's SHA-256 and the
library versions go into `docs/river-level-ahead/frozen.json`, committed and pushed before the read.

## The split

- **Development (fit and tune):** issue days **5 February 2024 to 27 January 2025** (D4 of the last is 31 January 2025).
  Previous-runs rain by lead starts in early February 2024.
- **Held out (the one read):** issue days **1 February 2025 to 26 November 2026** (D4 of the last is 30 November 2026).
- **Seen, said plainly:** the C3 run read these gauges' 15-minute levels from 21 November 2024 to 24 October 2026
  for a different question (a rise within 3 hours). No daily level, no lead of 1 to 4 days and no rain-forecast input
  was scored on them by anyone (grep, 15 Dec). Nothing about this candidate was chosen from that run's results; the
  gauge list is the run's because it is the list of spot gauges with a series. The held-out period has not been
  looked at for this question. Figures from development rows are labelled development.

## The bar, per lead k (1 to 4), set before any fit

Rows: held-out gauge-days where level now, the day-Dk mean and the climatology all exist. All three models are scored
on the same rows.

**Primary metric: mean absolute error of the day-Dk mean level, in metres.** A swimmer reads a level as "how high is
the river"; metres are what the gauge and the tile show. Bands are the second condition because the page words them.

Lead k **passes** only if all three hold:

1. **Better than persistence by at least 5%:** the upper end of the 95% interval of (candidate MAE ÷ persistence MAE)
   is at most **0.95**.
2. **Better than climatology by at least 5%:** the upper end of the 95% interval of (candidate MAE ÷ climatology MAE)
   is at most **0.95**.
3. **Bands not worse than persistence's:** the lower end of the 95% interval of (candidate's band accuracy minus
   persistence's) is at least **−1 percentage point**.

**Interval:** 2,000 resamples of whole river systems (all of a system's gauges and days together), seed 20261215,
2.5th and 97.5th centiles. A system's days are serially correlated; resampling whole systems keeps that.

**Too few to judge:** fewer than 5,000 scored rows, fewer than 30 gauges, or fewer than 10 river systems at a lead.
That lead is neither a pass nor a fail and nothing ships for it.

**Days shown:** leads 1 to K, where K is the largest lead with every lead from 1 to K passing. A gap is never shown.

**Why these numbers.** Persistence is the hard reference: a river's level a day later is mostly today's. A forecast
that does not beat it by a twentieth adds words without adding knowledge. Climatology is the reference for later days,
where today's level fades. One percentage point on bands allows the rounding noise of a band edge, not a real loss.

**Reported, deciding nothing:** MAE in shares of the usual range; May to September and October to April; days when
the river rose by more than a fifth of its usual range (where a forecast would matter most); how often the forecast's
direction (up or down from now) is right when the river moved by more than a tenth of its range from a low or usual
level; each gauge's figures.

## What follows each outcome

- **Leads 1 to K pass:** a page line on river places' later days, behind a switch that is off by default
  (`DIPCAST_RIVER_LEVEL_AHEAD`), worded as a forecast and against the gauge's usual range; two or three wordings drafted
  for Ethan, none picked. A shadow log for prospective monitoring, written by the build to its own versioned file,
  with persistence logged beside it, read on or after 1 June 2027 against the same condition 1, with a stated
  rollback (a lead whose ratio to persistence is over 1.0 is dropped).
- **A lead fails:** it and later leads are not shown. The record gives a concrete diagnosis (which gauges, seasons or
  inputs drive it) and names the next candidate.
- **Too few to judge:** say which count failed; the next step is more gauges (the ten without a series, from the
  flood-monitoring archive) or a longer period.

## Downloads, sized before any run

- **EA Hydrology API** (OGL v3): the 45 gauges' 15-minute qualified level readings, one calendar year a request
  (about 35,000 rows, under the documented soft limit of 100,000), 2021 to 14 Dec 2026: **270 requests, about
  1.5 GB of CSV**, one request in flight as the EA asks, about 2 seconds each. Kept as parquet in this session's
  scratch folder, not the shared cache.
- **Open-Meteo previous-runs API:** 139 catchment cells. 2024 and 2025 cells already in the shared rain cache
  (`data/cache/rain/leads_*`, read-only, fingerprinted before and after) are not asked again. 2026 is asked from
  1 September for the cached cells (the shared files stop on 13 September 2026) and from 1 January for the rest.
  **243 requests, weight 2,400 calls** by Open-Meteo's rule (5 variables, 0.5 × days ÷ 14 a cell), from this Mac,
  4 in flight (about 50 calls a minute, under the free 600 a minute and 5,000 an hour). No key.
- The EA consents register is not used.

The read is run once. `scripts/river_level_ahead/model.py score` refuses a second read.

## The freeze, 15 December 2026, before the read

Added in a second commit, pushed before any held-out row was scored. The fetches ran as sized: EA Hydrology 271
requests (270 gauge-years and one connection retry), 1,607 MB; Open-Meteo previous-runs 245 answered requests,
weight 2,428 (32 connection resets retried, no 429), 72 MB. The 253 shared rain-cache files read and the two C3 files
have the same SHA-256 after the runs as before. All 45 gauges have rows.

**Tuning, development evidence (seen rows, blocked by time):** 60,214 scorable development rows (about 15,050 a lead).
The chosen setting, learning rate 0.05, 15 leaves, 200 trees, had a mean error of 0.099, 0.121, 0.139 and 0.152 m at
leads 1 to 4, against persistence's 0.127, 0.165, 0.186 and 0.201 m (ratios 0.78, 0.73, 0.74, 0.76) and
climatology's about 0.19 m. Every setting tried is in `docs/river-level-ahead/tune_dev.json`. These figures are on
the rows the setting was chosen from; they confirm nothing.

**Frozen:** `docs/river-level-ahead/frozen_models.pkl`, SHA-256 `8c8a1f535ee8f4ad595bf623844214a289b90b8f4d9c00bab20138f75d23babf`;
`scripts/river_level_ahead/model.py` SHA-256 `2d0c5cc3a925036f4c4d4eea43390a5e71fcd787915d5a100550d9b920b3819f`;
scikit-learn 1.9.1. `docs/river-level-ahead/frozen.json` holds the rest. The score step refuses to run if either
hash differs.

---

## Result

Not yet read.
