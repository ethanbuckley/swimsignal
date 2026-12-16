# Galileo forecast engine: shadow prototype, 16 December 2026

Ethan's brief of 16 December, workstream 3: a modular engine that issues updated environmental forecasts through the
day as observations and weather forecasts arrive, with strict issue-time data, versioned models and features, input
checks, probabilistic output, reproducible replay, competing models in parallel, prospective monitoring, drift
detection and fallback to the existing model. Shadow only: nothing here changes a public forecast. Cost: £0.

**Status: built and tested, switched off.** The build runs it only with the repository variable
`DIPCAST_ENGINE_SHADOW=1`, which Ethan sets. The review of 16 December asked for three changes before any switch:
monthly storage, exact build and input times, and candidate rows reported apart from production fallbacks. All three
are in (section 8). The switch stays off until Ethan decides.

## 1. What already exists (audit)

The engine is built on these, not beside them.

| Part | Where | What it gives the engine |
|---|---|---|
| The build | `.github/workflows/site.yml`, `scripts/build_site.py` | The only scheduler. Asks for every 30 minutes; see section 4 for what it delivers |
| Issue-time forecast log | `forecast_points` in `state/dipcast.duckdb` (`forecast_log.py`) | Production's E. coli chance per place, target day and lead, with its own `issued_at` and model stamp. 139 places (94 river, 45 lake) x 5 leads = 695 lines a build on 15 Dec |
| Shadow logs | `shadow_ml_v2.py`, `shadow_radar.py`, `coastal_c1_shadow.py` and others | The pattern followed here: off by default, a guard that never stops the build, own versioned table, logged comparator and fallback |
| Verification archive | `verification_archive.py`, `state/verification_archive.duckdb`, PR #1011 | One record per issued forecast, paired with EA samples, sealed outcomes kept out. The engine's log is one more source table, not a second archive |
| Seals | `data/research/verification/seals.v1.json` | Preregistered reads whose outcomes nothing may score early. Four mirror seals added (section 5) |
| Issued history | `issue_history.py`, `state/issued-YYYY-MM.parquet` | The rule that a reconstruction never goes into an issued log; monthly Parquet files as the storage pattern |
| State persistence | Actions cache plus the `state` release | `dipcast.duckdb` is already 723 MB (15 Dec), so log size matters (section 6) |
| Rain | `ingest/rainfall.py` | Open-Meteo free API: 10,000 calls a day, spot cells refreshed at most every 2 hours. The cache stamps each cell with its fetch time, not the weather model's run time |
| Feed delays | `spill_feed_delay.py`, `gauge_feed_delay.py` | Measured delays for spill feeds (United Utilities median seen delay 84 min, 20 Nov to 15 Dec) and EA rain gauges: the max_age limits below should come from these |

Galileo's best issue-time result (archived GFS forecasts, evening-before issue, +0.066 C3 over the strict baseline,
Galileo PR 14) is not frozen as a model file yet and its Stage C preregistration is not approved, so it is not in the
registry. Section 7 says how it goes in.

## 2. Design

```
inputs (value, valid_at, available_at)
   -> checks: missing / inconsistent / not yet available at issue / stale, plus cross-input checks
   -> features (versioned pipeline, code-hashed)
   -> every due model in the registry (versioned, hash-checked), or production's figure with the reason
   -> state/engine-YYYY-MM.parquet + engine-inputs-YYYY-MM.parquet (monthly, append only; storage.py)
   -> verification archive (record per model) -> EA samples, seals respected -> monitor
```

| Requirement | How the prototype meets it | Code |
|---|---|---|
| Strict issue-time availability | Every value carries `valid_at` (the time it describes) and `available_at` (when SwimSignal held it). At issue T a value with `available_at > T` is refused ("not_yet_available"); a value without `available_at` is "inconsistent", never trusted. Replays select values with `as_of`, which applies the same rule to series that now hold late or revised data | `engine/inputs.py` |
| Stale, missing, inconsistent inputs | Per-input specs: physical range and maximum age. States: missing, inconsistent (no availability time, a reading stamped after it was fetched, out of range, or a cross-input conflict), not_yet_available, stale, ok. Every row logs every input's state and reason | `engine/inputs.py` |
| Versioned models and features | Registry `data/research/engine/models.v1.json`: each entry has a sha256 over its whole content; an entry that does not match is not run. Features carry `FEATURES_VERSION` and a hash of the pipeline's code. Every row stamps model, version, model sha, features version, features sha, engine version | `engine/models.py`, `engine/features.py` |
| Probabilistic output | Each model gives the chance over 900 and the 10th, 50th and 90th percentiles of log10 E. coli from one log-normal, so chance and interval cannot disagree. Production passes through with no interval, as it logs none | `engine/models.py` |
| Fallback | A model whose required inputs fail, or whose registry entry fails its hash, serves production's figure for the same line with `used = production` and the reasons. If production failed too, nothing is served (`used = none`). Fallback rows are logged, so how often each model falls back is itself measured | `engine/engine.py` |
| Competing models in parallel | All active models run on the same snapshot. Four now: production (reference), climatology (baseline), two placeholder candidates (`rain48`, `issue_rain`) whose parameters are hand-set to exercise the plumbing and are not evidence of anything | `engine/models.py` |
| Update cadence | Per model: 15 min, hourly, or daily (first run from 06:00 local). A model re-issues only when its cadence has passed and its inputs changed, or 6 hours passed. Each row logs why it was due and minutes since its last issue | `engine/schedule.py` |
| Reproducible replay | Each snapshot is stored as JSON under its sha256. `replay.verify` re-issues logged rows and must match exactly; a row whose model or feature code changed is "not replayable", never silently re-scored. `replay.backfill` builds past issues from timed series into its own table, never the shadow log | `engine/replay.py` |
| Prospective monitoring | The archive pairs each model's records with EA samples (latest issue before the sample, model by model) and reports `by_model`. `monitor.scores` adds a paired comparison with production on the same samples, a place-clustered bootstrap interval for the Brier difference, and 80% interval coverage | `verification_archive.py`, `engine/monitor.py` |
| Drift detection | Input health (share of each state in the latest issue; alarm above 20% not ok for a required input); PSI of each model's forecasts, recent 7 days against the 28 before; one-sided CUSUM on the per-sample Brier difference against production. Thresholds are development settings, not tests | `engine/monitor.py` |
| Shadow only | Off unless `DIPCAST_ENGINE_SHADOW=1`; runs after production's rows are logged, reads them, never writes them; no page reads its tables; wrapped so a failure is a health line, not a failed build | `engine/build.py`, `scripts/build_site.py` |

## 3. Tests and dry runs

- `tests/test_engine.py`, 27 tests at first (32 after section 8), synthetic fixtures only: every input state, as-of selection with late and revised
  values, registry hashes, coherent intervals, each fallback path, a tampered registry entry, the cadence rules, the
  runner-time arithmetic, idempotent writes, exact replay, backfill kept out of the shadow log, archive records per
  model, the mirror seals, model-by-model pairing and the `by_model` report, monitoring, and the build adapter.
  With `tests/test_verification_archive.py`: 58 passed, 63 after section 8.
- **Synthetic day** (`scripts/engine/synthetic_day.py`, summary in `docs/engine/synthetic_day_summary.json`): 120
  places x 5 leads, an issue every 15 minutes for 24 hours, with an observed-rain outage 10:00 to 13:00, one gauge
  whose readings are stamped 20 minutes after they were fetched, the 12z weather run arriving 4 hours late, and
  production missing 14:00 to 15:00. 87,600 rows. The failures appear as the fallbacks they should: 7,200 "rain_obs_24h
  missing", 4,165 "rain_fcst_day stale", 385 "rain_obs_24h inconsistent", 600 "production_p missing"; during the
  production gap the 15-minute model still issued from its own inputs, and 20 lines had nothing to serve. A median
  issue took 0.7 s on one core (2.1 s at most). 2,000 sampled rows replayed to identical figures.
- **One real build** (scratch copy of the `state` release's `dipcast.duckdb`, downloaded read-only 16 Dec; the real
  file was not written): the adapter read the 21:55 UTC build of 15 December, 695 lines. All 2,780 rows replayed
  exactly. In the cloud container there is no rain cache, so `rain48` fell back on every line ("rain_48h
  inconsistent": no forecast time) and `issue_rain` on every line (no observed rain or weather-run input is wired
  yet); the health alarms fired for both. Copied into a scratch archive, 2,460 records were open, 60 fell under
  `engine-lake-winter-2026-27` and 260 under `engine-lake-2026-27`. No outcome was read: nothing was paired.

## 4. How often can it run for £0

**The constraint is not runner minutes.** swimsignal is a public repository, and GitHub's billing documentation says
standard GitHub-hosted runners are free for public repositories
([About billing for GitHub Actions](https://docs.github.com/en/actions/concepts/billing-and-usage)). The 2,000-minute
limit that ran tight last night is ProjectGalileo's, which is private. So the engine runs in swimsignal's build, not in a
Galileo workflow: a 2-minute job every 15 minutes in a private repository would bill 8,640 minutes a month, 4.3 times
the free allowance (`schedule.cost`).

**The constraint is how often anything runs, and how often inputs change.**

Measured from the site workflow's runs on main, 16 November to 16 December 2026 (GitHub API):

| Measure | Value |
|---|---|
| Successful builds | 364 (184 from pushes, 109 chained `next-build` runs, 71 scheduled) |
| Gap between builds | median 0.51 h, 90th percentile 4.8 h, longest 35 h |
| Scheduled runs alone | median gap 8.6 h, though the cron asks for every 30 minutes |
| Share of time the newest build was more than 1 h / 2 h / 6 h old | 69% / 49% / 18% |
| Build wall time | median 12.8 min, 90th percentile 30 min |

Pushes during development supply half the builds, so that rate is not a schedule. GitHub documents that scheduled
runs can be delayed under load and some may be dropped. The repository's own fix is the `next-build` chain
(`SELF_PACE=1`), which asks for the next run 30 minutes after a build starts; it is free here and needs no token.

What each cadence would need:

| Cadence | Feasible now for £0? | Why |
|---|---|---|
| Daily | Yes | Any build after 06:00 serves it |
| Hourly | Yes, if `SELF_PACE` stays on | The chain gives a build about every 30 minutes. Without it, half the time the newest build is over 2 hours old |
| 15 minutes | Not in the build | One build takes about 13 minutes and the `site` concurrency group holds one at a time. A separate light workflow (fetch only the 15-minute inputs, run the engine, append) is possible in a public repository at no cost, but it would need its own state file to avoid racing the build's state, and GitHub may still delay it. Recommended only after the hourly shadow shows a 15-minute model gains anything |

Inputs set a ceiling too. Open-Meteo's spot rain refreshes at most every 2 hours under the free 10,000-call budget.
GFS runs every 6 hours and arrives several hours after its run time. Spill feeds are polled once a build. EA river
flow is published at 15-minute steps, but its delay as a build sees it has not been measured; the archive copy lags a
median of 19 days (Galileo phase 2 inventory), which is a different service. Re-issuing faster than inputs change
only adds rows: the engine skips an issue when the inputs are unchanged.

**Recommendation:** hourly for every model, re-issued only on changed inputs, inside the existing build with the
chain on. Revisit 15 minutes for lead 0 and 1 at bathing waters once observed rain or flow is wired in and the
hourly log shows those inputs move between builds.

## 5. Seals

The engine forecasts the same places and days as production, so scoring it would open the samples the existing seals
keep closed. Four seals were added, each mirroring one or two existing seals' windows and read dates for forecast
`ecoli_gt900_engine` (mode external: the archive never pairs these records):

| New seal | Mirrors | Places | Window | Read on or after |
|---|---|---|---|---|
| `engine-lake-winter-2026-27` | lake-winter-2026-27 | Rayrigg Meadow, Crow Park, Frensham | 1 Nov 2026 to 30 Apr 2027 | 1 Jun 2027 |
| `engine-lake-2026-27` | lake-range-published-2026-27, lake-range-2027 | every inland lake bathing water | 1 Nov 2026 to 30 Sep 2027 | 15 Oct 2027 |
| `engine-primary-2027` | primary-2027 | everywhere | 1 May to 30 Sep 2027 | 31 Oct 2027 |
| `engine-ml-v2-live-2027` | ml-v2-live-2027 | every inland river bathing water | 1 May 2027 to 30 Sep 2028 | 1 Nov 2027 |

`lake-range-published-2026-27` covers "everywhere", but its forecast exists only at lake places, so its mirror covers
lake bathing waters. A lake spot that is not a bathing water has no EA samples to pair. No existing seal was changed.
A test fails if a seal on any E. coli forecast is added later without an engine mirror. The engine reads no sealed
Galileo holdout data: its inputs are a build's own rows.

## 6. Before switching on

1. **Log size: done (section 8).** The first version wrote to `dipcast.duckdb`: 41 MB for the synthetic day. The log is
   now monthly zstd Parquet outside the database.
2. **Rain time: recorded, not solved.** Open-Meteo's forecast API does not say which model run it served, so the
   adapter can only use the rain cache's fetch time. That time is later than the run, so the rain's age is understated.
   Every row now says so (`fetch_stamp_inputs`, and `time_basis` in `input_times`). The fix is an input with its own
   run time (GFS, next steps item 2).
3. Switch on with `DIPCAST_ENGINE_SHADOW=1` (repository variable; `site.yml` passes it), Ethan's decision.

## 7. Next steps, in order

1. Wire real issue-time inputs: observed rain (the radar shadow's accumulations or the EA rain gauges already logged
   by `gauge_feed_delay.py`), a weather run with its own run time (GFS, as Galileo's issue-time result used), and EA
   flood-monitoring flow, each with measured delays setting its `max_age_h`.
2. Add Galileo's issue-time rain model as a registry candidate once it is frozen to a file with a hash (the
   `shadow_ml_v2` tree format is one option). Its prospective log starts the day it is registered; no back-dating.
3. Add pairing-based scores (`monitor.scores`, own and served apart) to `engine_report.json` beside the archive's.
4. A separate 15-minute workflow only if the hourly log shows inputs that move between builds and a model that uses
   them.

## 8. Changes after the review of 16 December

The overnight review passed the 58 tests and asked, with the switch kept off, for monthly storage, exact build and
input timestamps, and clear reporting of candidate against production fallback rows.

**Monthly storage** (`engine/storage.py`). Rows go to `state/engine-YYYY-MM.parquet` by issue month; inputs go to
`state/engine-inputs-YYYY-MM.parquet`, each distinct set once a month, keyed by the snapshot's hash without its issue
time. Replay rebuilds a snapshot from its kept inputs and the row's issue time and checks it hashes to the row's
`snapshot_sha`. Files are rewritten whole on each write (atomic replace), and a past month is never touched again.
`site.yml` uploads `engine-*.parquet` and `engine_report.json` with the rest of the state once they exist. The
archive reads the files from its watermark (`storage.read_since`), whole issue times only. A test caught a unit error
here before it shipped: Parquet hands back microsecond times, so the watermark now converts explicitly to
milliseconds.

Sizes, measured:

| Run | Rows | Log files | Per year |
|---|---|---|---|
| Synthetic day, 120 places x 5 leads, every 15 min | 87,600 | 7.9 MB (rows 5.1, inputs 2.7) | about 2.9 GB, so 15 minutes for every line is not recommended |
| Replay of 15 December's 17 real builds, 695 lines, scratch copy, schedule applied | 26,410 | 1.9 MB (rows 1.1, inputs 0.75) | about 0.7 GB |

The real day had 17 builds, so this is close to what the shadow would write now. With the self-paced chain (about 48
builds a day) and hourly gating, expect roughly twice that, about 1.4 GB a year, in monthly files of about 120 MB.

**Exact build and input times.** Every row now carries `ran_at` (when the engine ran), `build_id` (the Actions run and
attempt, or "local"), `commit`, `production_issued_at` (the production row's own issue time), `input_times` (for each
input, minutes from its valid_at and from its available_at to the issue, and whether the time is exact or only a fetch
stamp) and `fetch_stamp_inputs`. The build adapter now issues at the engine's own run time, after production's rows
are logged, rather than at each production row's time. Each input's own times still decide what it may be used for.

**Candidate against fallback rows.** Every row has `row_kind`: `own` (the model's own forecast), `fallback`
(production's figure served in its place) or `none`. The archive's development report now gives, for the engine,
`records_by_model` (records per model by input state), `by_model` (scores of what would have been served) and
`by_model_own` (scores of the model's own forecasts only). A candidate is judged on `by_model_own`. Each build writes
`state/engine_report.json`: per model, rows by kind and the fallback reasons, every input's age at issue with its time
basis, input health alarms and forecast drift, over the last 7 days. It reads no outcome.

On the replay of 15 December: production 6,950 own rows; climatology 1,390 own; `rain48` 6,950 fallback ("rain_48h
inconsistent": no rain cache in the cloud container); `issue_rain` 11,120 fallback (observed rain and weather run
not wired yet). 26,410 of 26,410 rows replayed exactly.

Tests: `tests/test_engine.py` 32, with `tests/test_verification_archive.py` 63 in all.

## 9. The seven-day trial (prepared 16 December, not started)

Ethan asked for a seven-day hourly shadow trial with at least one genuine candidate. It is prepared in
[ENGINE-SHADOW-TRIAL-2026-12.md](ENGINE-SHADOW-TRIAL-2026-12.md). The placeholder candidates are retired. The new
candidate `recipe_gfs` is production's own frozen E. coli model fed NOAA GFS rain with exact run and publication times.
It runs beside a replica (`recipe_om`) fed production's own Open-Meteo rain, so the two separate the weather provider
from the model. On the last build of 15 December the candidate issued its own forecast on 690 of 695 lines. The
switch and an automatic end date (`DIPCAST_ENGINE_SHADOW_UNTIL`) are Ethan's to set.

Later on 16 December, after Ethan's next review:

- `gfs_e2e` runs the whole pipeline on GFS, with the spill model at every upstream overflow, so it no longer inherits
  production's exposure. `e2e_om` is its like-for-like base.
- The rain window's end is fixed to 12:00 Europe/London wall-clock time in the engine and in production (one shared
  rule, `ecoli.window_ends`).
- Each row carries the weather run, publication, ingestion and generation times.

See sections 8 to 10 of the trial document.

## Files

`src/dipcast/engine/` (inputs, features, models, schedule, engine, storage, replay, monitor, build), `data/research/engine/
models.v1.json`, `tests/test_engine.py`, `scripts/engine/synthetic_day.py`, `docs/engine/synthetic_day_summary.json`.
Changed: `verification_archive.py` (engine source, model-by-model pairing, `by_model` in the report),
`forecasts.v1.json` (register entry), `seals.v1.json` (four seals added), `config.py` and `site.yml` (the switch, off),
`build_site.py` (one guarded call before the archive runs).
