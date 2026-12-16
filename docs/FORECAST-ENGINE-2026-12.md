# Galileo forecast engine: shadow prototype, 16 December 2026

Ethan's brief of 16 December, workstream 3: a modular engine that issues updated environmental forecasts through the
day as observations and weather forecasts arrive, with strict issue-time data, versioned models and features, input
checks, probabilistic output, reproducible replay, competing models in parallel, prospective monitoring, drift
detection and fallback to the existing model. Shadow only: nothing here changes a public forecast. Cost: £0.

**Status: built and tested, switched off.** The build runs it only with the repository variable
`DIPCAST_ENGINE_SHADOW=1`, which Ethan sets. Before switching it on, read "Before switching on" below: at full scale
the log grows faster than the state release should carry.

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
   -> shadow_engine_v1 + shadow_engine_inputs_v1 (state database, append only)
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

- `tests/test_engine.py`, 27 tests, synthetic fixtures only: every input state, as-of selection with late and revised
  values, registry hashes, coherent intervals, each fallback path, a tampered registry entry, the cadence rules, the
  runner-time arithmetic, idempotent writes, exact replay, backfill kept out of the shadow log, archive records per
  model, the mirror seals, model-by-model pairing and the `by_model` report, monitoring, and the build adapter.
  With `tests/test_verification_archive.py`: 58 pass.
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

1. **Log size.** The synthetic day wrote 41 MB to DuckDB (23 MB when written in one go; 7.7 MB as zstd Parquet) for 600
   lines at 15 minutes. At the recommended hourly cadence and the real 695 lines that is roughly 4 MB a day as Parquet,
   1.3 to 1.5 GB a year, or three to five times that inside `dipcast.duckdb`, which already travels as a 723 MB release
   asset. Move the engine's tables to monthly Parquet files (`engine-YYYY-MM.parquet`, as `issue_history.py` does) and
   store each snapshot once per changed inputs, then point the archive's source at them. This is the one blocker.
2. **Rain time.** The build adapter takes the rain forecast's time from the rain cache's fetch stamp, which is later
   than the weather model's run. Use the run time Open-Meteo reports, or the age checks will be generous.
3. Switch on with `DIPCAST_ENGINE_SHADOW=1` (repository variable; `site.yml` passes it), Ethan's decision.

## 7. Next steps, in order

1. Monthly Parquet storage and snapshot de-duplication (section 6, item 1).
2. Wire real issue-time inputs: observed rain (the radar shadow's accumulations or the EA rain gauges already logged
   by `gauge_feed_delay.py`), a weather run with its own run time (GFS, as Galileo's issue-time result used), and EA
   flood-monitoring flow, each with measured delays setting its `max_age_h`.
3. Add Galileo's issue-time rain model as a registry candidate once it is frozen to a file with a hash (the
   `shadow_ml_v2` tree format is one option). Its prospective log starts the day it is registered; no back-dating.
4. Put `monitor.health` and `monitor.drift` in the build's health and the archive's development report.
5. A separate 15-minute workflow only if step 4 shows inputs that move between builds and a model that uses them.

## Files

`src/dipcast/engine/` (inputs, features, models, schedule, engine, replay, monitor, build), `data/research/engine/
models.v1.json`, `tests/test_engine.py`, `scripts/engine/synthetic_day.py`, `docs/engine/synthetic_day_summary.json`.
Changed: `verification_archive.py` (engine source, model-by-model pairing, `by_model` in the report),
`forecasts.v1.json` (register entry), `seals.v1.json` (four seals added), `config.py` and `site.yml` (the switch, off),
`build_site.py` (one guarded call before the archive runs).
