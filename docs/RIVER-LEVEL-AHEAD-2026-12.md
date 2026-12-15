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

### The read, 15 December 2026: days 1, 2 and 3 pass, day 4 fails

Run once at 00:56 UTC on 15 December 2026 (`scripts/river_level_ahead/model.py score`), after the statement
(`046ed2e3`) and the freeze (`02f2e3d1`, `0a85df54`) were pushed. Numbers from
[`docs/river-level-ahead/result.json`](river-level-ahead/result.json).

**Rows.** 29,880 held-out issue-gauge pairs a lead at 45 gauges; about 27,420 scored a lead at **44 gauges in 18 river
systems**. The rest had no level now, no day mean on Dk, or no climatology. Barcombe on the Ouse (E8371) has no
held-out rows: its Hydrology series is empty from 2025.

| Day after issue | Rows | Forecast error | Persistence | Climatology | Ratio to persistence (95% interval) | Ratio to climatology (95% interval) | Band right: forecast vs persistence | Band difference (95% interval) | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 27,437 | 0.060 m | 0.081 m | 0.167 m | 0.74 (0.66 to 0.84) | 0.36 (0.32 to 0.40) | 90.5% vs 87.8% | +2.6 (+1.2 to +4.0) | **pass** |
| 2 | 27,423 | 0.079 m | 0.104 m | 0.167 m | 0.77 (0.68 to 0.86) | 0.48 (0.44 to 0.51) | 86.5% vs 84.4% | +2.1 (+0.3 to +4.0) | **pass** |
| 3 | 27,411 | 0.094 m | 0.117 m | 0.166 m | 0.80 (0.73 to 0.88) | 0.56 (0.52 to 0.60) | 83.7% vs 82.3% | +1.5 (−0.4 to +3.3) | **pass** |
| 4 | 27,402 | 0.109 m | 0.126 m | 0.166 m | 0.86 (0.80 to 0.94) | 0.66 (0.61 to 0.69) | 80.5% vs 80.7% | −0.2 (−2.2 to +1.4) | fail (condition 3) |

Errors are mean absolute errors of the day's mean level. Band differences are percentage points.

**Verdict: days 1 to 3.** Day 4 meets conditions 1 and 2 but fails condition 3: the lower end of its band difference,
−2.2 points, is below the −1 point bar. Day 4 is not shown.

**Reported, deciding nothing.**
- In shares of the usual range: 0.041, 0.054, 0.064, 0.074 against persistence's 0.053, 0.067, 0.075, 0.081.
- **Seasons.** October to April carries the gain: day 1 0.073 against 0.109 m, bands 88.6% against 84.1%. May to
  September is close to persistence: day 1 0.045 against 0.049 m; days 2 and 3 bands level (90.1% against 90.2%,
  89.1% against 89.2%); day 4 bands worse (87.4% against 88.7%). Day 4's band failure sits in summer.
- **Rises** (the day mean more than a fifth of the usual range above level now): 980 to 1,644 rows a lead. Error
  0.37 m against persistence's 0.55 m on day 1; band right 57% against 33%. The forecast catches about half of the
  bands a rise reaches; persistence by definition misses most.
- **Direction.** Where the river moved by more than a tenth of its range from a low or usual level, the forecast's
  direction was right 90% to 92% of the time at every lead (3,046 to 5,138 rows).
- **Gauges worse than persistence on day 1:** 10 of 44. The clearest are on chalk or managed rivers: the Hampshire Avon
  at East Mills (ratio 1.27 on day 1, 2.12 on day 4) and Salisbury (1.46), the Tone at Taunton (1.17 to 1.47), the
  Teme at Ludlow (1.22), the Stour at Lamarsh (1.22), the Derwent below Ladybower at Yorkshire Bridge (1.03 to 1.08).
  The Thames at Farmoor and Sutton Courtenay is level with persistence on day 1 and better later. Per-gauge figures
  are in `result.json`.

### What this says

**Established:** on 22 months the model never saw, a pooled forecast from level now, recent rain and the issued rain
forecast has about a quarter less error than "the river stays where it is" on days 1 and 2, a fifth less on day 3,
and gets the site's band right more often on days 1 and 2. Persistence is a strong reference: on day 1 it is already
within 8 cm on average.

**Inferred, not tested:** the gauges where it loses are groundwater-fed or managed (sluices, reservoir releases,
locks). Their level moves little or is set by people, so a pooled response to catchment rain overshoots there. The
inference rests on which gauges lose, read after the fact. Choosing a fallback for them from these figures would be a
selection on held-out rows, so it is not done here; it is the next candidate below, chosen on development rows.

### What follows

- **Days shown: 1 to 3,** as a forecast against the gauge's usual range, behind a switch that is off by default.
  Built in the same PR (below); nothing on the site changes until Ethan sets a variable.
- **Day 4:** not shown. The record names the next candidate rather than moving the bar.

### Next candidate: RIVER-LEVEL-AHEAD-2, per-gauge fallback chosen on development rows

- **What:** the same frozen inputs, plus a per-gauge blend between the model and persistence (weight 0 to 1, in steps
  of 0.25) chosen on the development period's blocked folds only, and a static list of gauges marked managed from
  their EA station metadata or the river's own record (sluice, lock, reservoir release) before any score.
- **Why:** the losses are concentrated at a handful of gauges, and day 4's band failure is in summer, when the level
  barely moves and any rain response is noise.
- **Test:** a new statement before any fit; the same bar; scored on a prospective window (the shadow log from the
  build, 1 January to 31 May 2027), because 2025 and 2026 are now seen for this question. Read on or after
  1 June 2027.

### Built, switched off (15 December 2026)

- **`src/dipcast/river_level_ahead.py`.** The frozen models (a byte-for-byte copy at
  `data/research/river_level_ahead_models.v1.pkl`, so the build reads nothing under `docs/`; checked against the frozen
  hash, and a different file turns the feature off) on live inputs at the 44 scored gauges, listed with their usual range, catchment cells and climatology
  in `data/research/river_level_ahead.v1.json` (220 kB, made by `scripts/river_level_ahead/export_live.py` from the
  backtest's own readings, OGL). Once a UTC day, at the first build at or after 06:00 UTC: one flood-monitoring request a
  gauge for its last 500 readings (about 44 requests a day), and the catchment's rain from the build's own forecast
  cache (no Open-Meteo call; no forecast where under half the gauge's cells are fresh; 112 of the 139 cells are ones
  the build already fetches). Rows go to the state database table `shadow_river_level_ahead_v1`, leads 1 to 4, with
  the level now (persistence), the climatology and the cells used.
- **Parity with the backtest, checked before commit:** the live feature code fed the backtest's own readings and rain
  for 90 held-out issue-leads at 6 gauges gave every input equal to the backtest row (within 1e-4). Predictions agreed
  to within 1.5 cm; the one difference came from float rounding in a rain sum (0.30000000000000004 against
  0.29999999999972715) sitting on a tree split.
- **Known differences from the backtest:** live readings are raw, not quality-checked; today's rain is the newest
  run's, not the day before's; the catchment is the cells the build holds fresh; the Wye at Old Wye Bridge
  (`055807_TG 320`) has a space in its reference, which the reading request refuses, so it gets no forecast.
- **Switches, both off.** `DIPCAST_RIVER_LEVEL_AHEAD_SHADOW=1` logs only. `DIPCAST_RIVER_LEVEL_AHEAD=a`, `b` or `c`
  logs too and shows days 1 to 3 in Plan's River level cell and the boat planner's River level row, in the wording the
  letter picks (DESIGN.md, "River level on the next days"). The page line reads that day's rows, so it appears from
  the first build after 06:00 UTC.
- **The three wordings (none picked):**
  - a: "Forecast for Friday: high for this gauge"
  - b: "Forecast: likely higher than today, high for this gauge" (direction was reported, not part of the bar)
  - c: "River level forecast: high for this gauge, from today's reading and the rain forecast; not a reading"
- **Monitoring, not a gate.** Read on or after **1 June 2027** on the log's issues from switch-on to 31 May 2027 (the
  log stops itself after that day unless the page line is on): condition 1 at days 1 to 3, against the gauge's day
  mean from the Hydrology API, intervals resampling river systems. Rollback rule: a day whose point ratio to
  persistence is over 1.0 is dropped from the page. The same window is RIVER-LEVEL-AHEAD-2's test.

### Coverage fix after switch-on (15 December 2026)

Both switches went on in `switches.toml` (#1005). The first build with them, fd92d900 at 12:15 UTC, logged 72 rows at
18 gauges, though the spots read 42 of the 44 scored gauges (not Old Wye Bridge or Knaresborough `L2105`).

- **Cause, established.** The reading request used the live levels' 4 s timeout (`flows.EA_TIMEOUT_S`). Timed from
  this Mac the same afternoon, the EA answered a 500-reading request in 0.7 s to 34.9 s, and the size of the request
  made no difference. With the 4 s timeout, 33 of the 42 gauges failed from here; each of the 9 that answered had a
  level now and gave a row. The build reported none of this.
- **Not established:** how many gauges the build's own rain cache left short. My local cache (a stand-in) lacked
  cells for 8 gauges; at least 2 of those were logged by the build, which holds more cells than my copy. The new
  health fields say from the next build.
- **Changes (no model, band, input or wording changed):** the reading request waits up to 45 s, tries twice, runs 6
  at once, and stops after 300 s in all. Rain is checked before the request, so a gauge without rain costs none.
  Catchment cells no other build user has fresh are asked for from spare calls only, by the directories' rule (one
  call a cell; 11 cells for my cache). A later build the same day tries the gauges still missing; each row keeps
  its own `issued_at`. The health entry now gives `read_by_spots`, `logged_before`, `gauges_today`, `rain_fill`, and
  `skipped` counts by reason (`readings`, `no rain`, `no level now`) with the gauges' references.
- **Checked:** run in a scratch root on that afternoon's live readings (rain from a copy of my local cache): 42 of 42
  gauges, 168 rows, nothing skipped, 6 s, 11 Open-Meteo calls.
- **Known difference added:** a gauge filled in by a later build is issued later in the day than 06:00 UTC. The first
  build of a day already issues at whatever time it runs after 06:00 UTC.

### Ethan's steps

1. Add two lines to `.github/workflows/site.yml`, in the build step's `env`, under `DIPCAST_LIVE_STATUS`, indented 10
   spaces (this session's token cannot edit workflows):

   ```
             DIPCAST_RIVER_LEVEL_AHEAD: ${{ vars.DIPCAST_RIVER_LEVEL_AHEAD }}
             DIPCAST_RIVER_LEVEL_AHEAD_SHADOW: ${{ vars.DIPCAST_RIVER_LEVEL_AHEAD_SHADOW }}
   ```

2. To start the log only: set the repository variable `DIPCAST_RIVER_LEVEL_AHEAD_SHADOW` to `1`. After the next build
   at or after 06:00 UTC, `health.json` has `river_level_ahead` with `"state": "ok"` and a row count near 168
   (the 42 gauges the spots read × 4 leads), with `skipped` saying why any gauge is missing.
3. To show the line: set `DIPCAST_RIVER_LEVEL_AHEAD` to `a`, `b` or `c`. Rollback for either: delete the variable.

