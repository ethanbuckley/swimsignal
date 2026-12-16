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
| `e2e_om@1` | replica | production end to end on its single Open-Meteo forecast: overflow exposure and bathing-water rain (section 9) |
| `gfs_e2e@1` | candidate | the whole pipeline on NOAA GFS: the spill model at every upstream overflow and the E. coli model at the bathing water (section 9) |
| `aifs_e2e@1` | candidate (C1) | the same pipeline on ECMWF AIFS-single (section 11) |
| `mm4_e2e@1` | candidate (C2) | the same pipeline on the equal hourly mean of GFS, GEFS mean, IFS and AIFS (section 11) |

Nothing is fitted. The two recipe models differ only in the rain source, so:

(A caveat from the independent audit, 16 Dec. `recipe_gfs` swaps only the rain at the bathing water. Its exposure
term is still production's, built from Open-Meteo rain at every upstream overflow. That exposure carries the model's
largest standardised coefficient: 0.79 on logit exposure, against 0.64 on 48-hour rain. `recipe_gfs` is therefore
not an independent GFS forecast. `gfs_e2e` (section 9) is.)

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
| Storage retention | Set | Rows: monthly Parquet, kept. At about one issue an hour for 9 models and 695 lines, the estimate is at most about 12 MB a day and 85 MB for the week (the 15 Dec replay measured 1.9 MB a day for 4 models at 17 builds). GFS cache: under `state/cache/engine_gfs`, about 11 KB a record (the UK and Ireland box only). `gfs.prune` keeps the 6-hour chain records 34 days (the spill model's month) and the rest 96 h: 14 MB measured for a full month's chain plus one cycle. |
| Quota accounting | Confirmed in tests | Open-Meteo: the engine makes no request. It reads the rain cache file production already fetched, and a test makes any Open-Meteo call fail. NOAA: no quota, and every request is counted in the health (`gfs.ledger`). GitHub Actions: swimsignal is public, so its standard runners are free. The 2,000-minute limit belongs to Galileo and is untouched. Added build time: the GFS fetch took 146 s from an empty cache (1,740 requests, 335 MB, measured 16 Dec), then about 20 s when a new cycle arrives (4 a day), and never more than 240 s (`gfs.MAX_SECONDS`; records fetched before the limit stay cached, so the next build finishes the job). The overflow runs (section 9) add about 0.5 s a spot, capped at 180 s a build (`exposure.BUDGET_S`). |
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
- any of `recipe_gfs`, `gfs_e2e`, `aifs_e2e` or `mm4_e2e` is its own forecast on fewer than 90% of lines over a whole
  day;
- a build fails, or its median time rises by more than 5 minutes after the first build (the first fetches a month
  of GFS history; expected about 3 to 4 minutes after that: about 40 s of new weather runs at most, and up to 300 s
  of overflow runs for three arms);
- the overflow replica (`exposure_replica` in the health) shows any difference over 1e-9;
- the log passes 100 MB in the week;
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

## 8. The rain window across clock changes

Ethan found that the engine's window end (local midnight plus 12 hours) lands at 13:00 on 28 March 2027 and 11:00 on
31 October 2027. I confirmed this in the engine and in production: `model/forecast.py` line 630 builds the window the
same way. Several research scripts do too (`scripts/build_any_point.py`, `lake_order.py`, `river_usual.py`).

**Convention (agreed with the Galileo phase 2 thread on 16 Dec):** the E. coli rain window ends at 12:00 Europe/London
wall-clock time on the target day. That is 11:00 UTC in summer time and 12:00 UTC in winter. Build it from the calendar
date plus 12:00, localised to Europe/London, never as midnight plus a Timedelta. The decision time for the 2027 read
stays 08:00 Europe/London.

**Fixed in both, on this PR (not merged).** Ethan's message of 16 Dec asked for the discrepancy to be resolved "in
the research and production pipelines". Production and the engine now share one rule, `ecoli.window_ends`:

- `model/forecast.py` line 630 and `scripts/build_any_point.py` (the click-anywhere data) use it;
- the engine's `features.window_end` calls it, so the two cannot drift apart;
- every engine row logs its `window_end`.

The effect on production is one hour of the rain window on two days a year, both outside the May to September season
the model was fitted on, so the fit is unchanged. It reaches the public page only when Ethan merges the PR.

**Tests:** `tests/test_ecoli_window_ends.py` covers 27 to 29 March, 1 July, 30 October to 1 November and two winter
days. It also checks a forecast's whole day grid across both changes, where every window must still hold exactly 48
and 24 hourly values. The engine tests cover the same days.

**Left as they are:** the finished research scripts that use the old rule (`lake_order.py`, `lake_order_overflow.py`,
`river_usual.py`, `river_usual_winter.py`, `river_winter/days_read.py`). Their recorded results stand as run, and
their windows only differ on the two clock-change days, outside the season.

## 9. End to end on GFS: overflows and bacteria

Ethan noted that `recipe_gfs` still takes production's exposure (`forecast_points.risk`), which comes from Open-Meteo
rain at every upstream overflow. I confirmed this. `gfs_e2e` removes it:

1. Inside `forecast_point`, behind the engine switch, `engine/exposure.py` takes the same upstream overflows, weights
   and travel times production has just used. It runs them through production's own steps (`spill_probabilities`,
   `calibrate_by_lead`, `scotland_trial.calibrate`, `combine_daily`, the missing-weight rule) on GFS rain at every
   overflow cell. This is one guarded call that returns nothing to production.
2. The GFS rain is one whole-box fetch per build (`gfs.for_build`). It covers 31 days of past hours from the 6-hour
   chain, for the spill model's 30-day features, then the cycle's forecast to the end of the last local day. No
   Open-Meteo value enters.
3. The engine then runs production's frozen E. coli model on GFS rain at the bathing water with the GFS exposure.

The like-for-like base is `e2e_om`: production's single-forecast exposure (before the ensemble headline) with its
Open-Meteo rain. For the weather provider's effect:

- `gfs_e2e` minus `e2e_om` is the whole effect;
- `recipe_gfs` minus `recipe_om` is the part that comes through the bathing water's own rain;
- the difference between the two is the part through the overflows.

**Check.** At the first 10 spots of each build, the module reruns its steps on production's own rain. The result must
equal production's own exposure to 1e-9 (`exposure_replica` in the health). It passes in tests with the real spill
model, but synthetic overflows. The real overflow table needs the build's river network, which is not in the cloud
container, so the first trial build is the first real run. The spill model was fitted on Open-Meteo-type rain, and the
GFS past is a chain of 6-hour forecasts rather than observed rain. Any difference therefore measures the pipeline as a
whole, not GFS's skill alone.

## 10. Four comparable pipelines

All four use the same decision times (every hourly engine issue), places, target days and leads, the same window end,
and the same frozen models. Each engine row carries the times Ethan listed:

- the weather run time (`weather_run_at`);
- its publication (`weather_published_at`);
- SwimSignal's ingestion (`weather_ingested_at`, the first read from the provider);
- the generation time (`ran_at`);
- a publication time (`published_at`, always empty because engine rows are never published).

Each row also says whether it is the model's own forecast or production's fallback. Section 11 defines the weather arms.

## 11. One weather candidate definition (WX-CANDIDATES v1)

Ethan's review of 13:34 found three different candidate sets: the engine had GFS and AIFS, the 2027 plan had GFS, IFS
and AIFS, and the multi-model thread recommended a four-provider mean or AIFS. This definition was agreed on 16 Dec
with the Galileo phase 2 thread, which owns the 2027 plan and the 2025 benchmark, and the multi-model thread. It
applies to all three.

1. **Target.** The E. coli rain window ends at 12:00 Europe/London wall-clock time (section 8).
2. **Arms.** REF is production as published (Open-Meteo). B0 is GFS 0.25 alone, the free commercial baseline. C1 is
   ECMWF AIFS-single 0.25 alone. C2 is the equal-weight hourly mean of GFS 0.25, the GEFS ensemble mean (geavg
   0.25), ECMWF IFS HRES 0.25 and AIFS-single.
   - Each provider uses its own latest available run.
   - All four must be present, otherwise C2's row is a logged fallback, never a three-provider mean.
   - There is no weighting by region, season, intensity or disagreement, because the multi-model thread found none
     helps.
3. **Runs.** Live, each provider's newest run whose records all have Last-Modified at or before the issue. In
   backtests, the latency rule (GFS 4 h, GEFS 6 h, IFS and AIFS 8 h) or the archived Last-Modified.
4. **Hourly shape.** ECMWF and GEFS 3-hour and 6-hour totals are spread evenly over their hours.
5. **Before each run.** In the engine, B0, C1 and C2 take the hours before their run, and the spill model's 31 days
   of history, from the same GFS 6-hour chain, so they differ only in forecast hours. The multi-model thread's
   backtests used ERA5-Land there instead. Its test of swapping the pre-issue rain changed C3 by under 0.01.
6. **Downstream.** Production's frozen spill and E. coli models, end to end, with exposure recomputed per arm and per
   lead. Nothing same-day is held across leads.
7. **Leads.** Leads 0, 1 and 2 to 3 are reported apart. The multi-model thread's 42 h and 66 h horizons are evening
   issues for leads 2 and 3; the engine's morning issues fall between its points.

**In the engine** (`engine/wx.py`): B0 is `gfs_e2e`, C1 is `aifs_e2e` and C2 is `mm4_e2e`. Each is a whole-box
hourly grid like GFS's, so the overflow runs and spot windows take them unchanged.

**A real fetch from the cloud on 16 Dec**, issue 13:39 UTC, with the GFS month already cached:

- all four providers had a complete 06z run;
- publication was GFS 10:14, GEFS 10:36, AIFS 11:23 and IFS 12:30;
- the fetch made 304 requests, moved 40 MB and took 36 s.

Over the next 72 h at the Wharfe, GFS gave 8.8 mm, AIFS 15.1 mm and the four-provider mean 11.6 mm. That is one run
at one place and says nothing about skill.

**Cost.** The overflow runs grow to three arms, about 1.5 s a spot. They are capped at 300 s a build
(`exposure.BUDGET_S`), and any spot past the cap falls back and says so. The stop rule on build time (section 5) allows for it. If the trial shows the cap is reached, the next step is to share the daily rain features across spots
rather than recompute them per spot.

**Licences.** NOAA (GFS, GEFS) is public domain. ECMWF open data (IFS, AIFS) is CC BY 4.0, so commercial use needs
attribution.

## Files

- `src/dipcast/engine/gfs.py`: NOAA GFS reader (byte ranges, exact times, time box, ledger, cache pruning, whole-box grid)
- `src/dipcast/engine/exposure.py`: the overflow half of the end-to-end pipelines
- `src/dipcast/engine/wx.py`: the WX-CANDIDATES v1 arms (ECMWF IFS and AIFS, GEFS mean, the four-provider mean)
- `src/dipcast/model/forecast.py`: one guarded call to it, off unless the switch is on
- `src/dipcast/engine/models.py`: the `ecoli_recipe` family
- `src/dipcast/engine/features.py`: features f2
- `src/dipcast/engine/inputs.py`: new inputs and checks
- `src/dipcast/engine/build.py`: the inputs, the GFS call, the end date and the replica check
- `data/research/engine/models.v1.json`: registry 1.1.0
- `scripts/engine/registry_v2.py`: writes this change
- `.github/workflows/site.yml`: the extra and the end-date variable
- `tests/test_engine.py`


## 12. Offline replay of the arms (16 Dec 2026)

The three candidate arms were replayed at production's real decision issue times from 29 Sep to 14 Dec 2026, against production as published, on spill forecasts per overflow-day: [ENGINE-ARM-REPLAY-2026-12.md](ENGINE-ARM-REPLAY-2026-12.md). This was a development result on seen data, and it does not start or change the trial.
