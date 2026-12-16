# Forecast engine: the seven-day shadow trial (prepared, not started)

Written 16 December 2026, on Ethan's instruction of the same day (section 6 of his review): "prepare a seven-day
controlled hourly shadow trial. Before enabling it, confirm archive isolation, storage retention, quota accounting,
input timestamps and rollback. Report genuine candidate forecasts separately from production fallbacks. ... Ensure at
least one genuine candidate is operational before starting the trial."

Nothing here is switched on. The trial starts only when Ethan sets two repository variables (section 7). The engine
itself is described in [FORECAST-ENGINE-2026-12.md](FORECAST-ENGINE-2026-12.md); draft PR #1029.

**What a seven-day trial can show.** Whether the engine runs every hour inside the build, issues its own forecasts
rather than falling back, keeps exact input times, stays inside its time and storage limits and leaves production
untouched. It cannot show skill. December is outside the bathing season, the EA takes very few samples, and any
sample that is taken falls under the engine's mirror seals. Scoring belongs to the 2027 plan.

## 1. The genuine candidate

The replay of 15 December showed both earlier candidates (`rain48`, `issue_rain`) falling back on every row. They also
had hand-set parameters. They are now retired in the registry (kept, never deleted), and two new models use
production's own frozen E. coli model:

| Model | Role | What it is |
|---|---|---|
| `production@2` | reference | production's published chance, passed through (as before) |
| `climatology@2` | baseline | the stamped model's base rate (as before) |
| `recipe_om@1` | replica | production's plain E. coli model (`data/processed/ecoli_model.json`, run only if the file is at sha256 `7daf7c8e…`) with the build's own Open-Meteo rain windows |
| `recipe_gfs@1` | candidate | the same model and file with NOAA GFS rain windows over the same 48 h and 24 h to 12:00 local on the target day |

Nothing is fitted. The two recipe models differ only in the rain source, so:

- `recipe_om` should give back production's `p_ecoli_plain` on every line. Each build checks this
  (`build.replica_check`) and writes the result to the health and to `engine_report.json`. A mismatch means the engine
  is not reading production's inputs, and then no difference can be credited to the weather provider.
- `recipe_gfs` minus `recipe_om` is the weather provider's effect with the bacterial model held fixed. This is the
  split Ethan asked for in the weather section of his review.
- GFS is NOAA open data, usable commercially. Open-Meteo's free tier is not.

Production's published `p_ecoli` also applies the river soil-moisture model. So `recipe_gfs` is compared with
`p_ecoli_plain` (or `recipe_om`), not with the published figure. On the 15 December build the soil-moisture step
alone moved the chance by 0.13 on average.

## 2. Evidence so far

**Tests** (`tests/test_engine.py`, 37 tests, synthetic fixtures). These cover the following:

- a build-like run in a temporary state folder, where `recipe_om` gives production's plain figure back to 1e-12 on
  all 5 lines;
- `recipe_gfs` issuing its own forecast on every line, with exact GFS times;
- falling back with a reason when no GFS cycle was published in time;
- refusing to run when the model file is not at its stated hash;
- the automatic end date;
- the GFS hourly series and cache pruning.

**The recipe against real production lines.** The state copy of 15 December (read-only scratch copy) holds 13,900 E.
coli lines from 23 builds. For each line I solved production's model for the 24-hour rain that gives the logged
`p_ecoli_plain` from the logged 48-hour rain, exposure and date. It fell inside [0, 48-hour rain] on every line. On the
618 lines with a dry 48-hour window it came out as 0 to within 2e-15. Both are exact checks, not fits, so the engine's
recipe is production's model. The full replica check (with the 24-hour rain itself) needs the build's rain cache. That
cache is not in the state release, so the first trial build is the first full check.

**A real GFS dry run** on the last build of 15 December (21:56 UTC, 695 lines at 139 places, leads 0 to 4):

| | Result |
|---|---|
| GFS cycle used | 12z, published 16:12 UTC (NOAA Last-Modified), 9.7 h before the issue |
| Chain of earlier cycles | 10 (hours 1 to 6 of each, back 60 h) |
| Requests, data, time (empty cache) | 312 requests, 79 MB, 21 s |
| `recipe_gfs` own forecasts | 690 of 695 lines (the other 5 were a dry-run artefact: the issue time equalled one place's row time to the microsecond, so every model was "none"; issued 1 s later, 695 of 695) |
| `recipe_om` | fallback on all lines (no rain cache in the cloud), as expected |
| `recipe_gfs` minus production's plain figure | mean -0.003 (lead 0), 0.000, -0.012, -0.017, +0.005 (lead 4) |
| GFS vs Open-Meteo 48 h rain at the spots | median 2.1 vs 1.7 mm at lead 0; correlation 0.92 at lead 0, 0.37 to 0.80 at leads 1 to 4 |

This is one build and says nothing about which rain is better.

## 3. The five checks Ethan asked for

| Check | State | Evidence |
|---|---|---|
| Archive isolation | Confirmed in tests | The engine writes only `state/engine-*.parquet` and `state/engine_report.json`. The test compares the state database's table list and a checksum of `forecast_points` before and after a run (unchanged), and checks that no other file appears. The verification archive copies engine rows as forecast `ecoli_gt900_engine`, model by model, and four mirror seals keep sealed samples out (section 5 of the engine doc). No public page or file reads an engine file. |
| Storage retention | Set | Rows: monthly Parquet, kept. At about one issue an hour for 4 models and 695 lines, the estimate is at most about 5 MB a day and 35 MB for the week (the 15 Dec replay measured 1.9 MB a day at 17 builds). GFS cache: under `state/cache/engine_gfs`, about 11 KB a record (the UK and Ireland box only), deleted after 96 h by `gfs.prune`, so at most about 20 MB. |
| Quota accounting | Confirmed in tests | Open-Meteo: the engine makes no request. It reads the rain cache file production already fetched, and a test makes any Open-Meteo call fail. NOAA: no quota, and every request is counted in the health (`gfs.ledger`). GitHub Actions: swimsignal is public, so its standard runners are free. The 2,000-minute limit belongs to Galileo and is untouched. Added build time: about 21 s when a new GFS cycle arrives (4 a day), a few seconds otherwise, and at most 240 s (`gfs.MAX_SECONDS`). |
| Input timestamps | Set, one known limit | GFS: valid_at = cycle run time, available_at = NOAA's Last-Modified, both exact. Production lines: their own `issued_at`. Open-Meteo: the cache's fetch time, marked `fetch_stamp` on every row because Open-Meteo does not say which model run it served, so that rain's age is understated. A GFS cycle is used only if every record was published before the issue. |
| Rollback | Ready | Unset `DIPCAST_ENGINE_SHADOW`. The next build issues nothing and does not install pygrib. The engine files are self-contained and change nothing else, so they can stay. Deleting them (state release assets and the Actions cache) is a separate step that needs Ethan. |

**Publication timestamps.** Ethan asked for this to be resolved before prospective scoring. Engine forecasts are never
published, so the trial does not need it. Production's publication time (the Pages deploy, as against the build's
`issued_at`) is still open in the verification archive work and is not solved here. Any comparison of `recipe_gfs`
with production as published needs it first.

## 4. What the trial measures, each day

From `state/engine_report.json` and the build health (`engine_shadow`):

1. Row kinds per model: own, fallback and none, reported apart (as in the report's `models` block).
2. The replica check: lines compared, the largest difference, and lines over 1e-9.
3. GFS: state, cycle used, hours from cycle to issue, publication lag, requests, bytes, seconds and errors.
4. Build time with the engine on, against the 30 days before.
5. Log and cache size.
6. Input health alarms (an input not ok on more than 20% of the latest issue's lines).

No outcome is read.

## 5. Stop rules

Unset the switch and report if any of these happen:

- the replica check shows any line over tolerance in the first two builds (the engine is not reading production's
  inputs);
- `recipe_gfs` is its own forecast on fewer than 90% of lines over a whole day;
- a build fails, or its median time rises by more than 2 minutes;
- the log passes 50 MB in the week;
- anything outside the engine files changes.

## 6. What it adds to the build

The `uv sync` step adds `--extra engine` (pygrib 2.1.8, a manylinux wheel with ecCodes bundled) only when the switch is
on, as the radar shadow does with h5py. If PyPI could not serve the wheel, that install step would fail the build. The
radar extra already carries the same risk.

## 7. Starting and ending it (Ethan)

1. Repository variables (Settings > Secrets and variables > Actions > Variables):
   `DIPCAST_ENGINE_SHADOW=1` and `DIPCAST_ENGINE_SHADOW_UNTIL` = start time plus seven days, for example
   `2026-12-24T09:00:00Z`.
2. The PR must be merged to main first. The build runs main, and PR #1029 is still a draft.
3. From the end time, builds issue nothing even with the switch on. A value that does not parse ends the trial at
   once. Then unset both variables.

## Files

- `src/dipcast/engine/gfs.py`: NOAA GFS reader (byte ranges, exact times, time box, ledger, cache pruning)
- `src/dipcast/engine/models.py`: the `ecoli_recipe` family
- `src/dipcast/engine/features.py`: features f2
- `src/dipcast/engine/inputs.py`: new inputs and checks
- `src/dipcast/engine/build.py`: the inputs, the GFS call, the end date and the replica check
- `data/research/engine/models.v1.json`: registry 1.1.0
- `scripts/engine/registry_v2.py`: writes this change
- `.github/workflows/site.yml`: the extra and the end-date variable
- `tests/test_engine.py`
