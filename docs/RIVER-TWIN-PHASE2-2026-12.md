# River twin, phase 2: evaluation rules (written 15 Dec 2026, before any score)

Status: **rules frozen in this commit, before the levels of the test period are fetched or any forecast is scored.**
Ethan asked on 15 Dec 2026 for phase 2 of the Wharfe twin (`prototypes/river-twin/`, PR #1018): compare persistence,
the physics model, the hybrid correction and Galileo on the same observations at 3, 6, 12, 24, 48, 72 and 120 hours,
using rain forecasts as they were known at issue time. He also asked for interval calibration measured on data the
intervals were not built from, rising water, peaks and recessions scored separately, an experimental flow-dependent
pollution layer, and prospective logging. The twin stays outside public swimming guidance, and PR #1018 stays a
draft. Compute: free only (Open-Meteo and EA open APIs; the run happens in a browser or Node).

Everything below is development evidence in the sense of `AGENTS.md`, apart from the prospective log (section 8).

## 1. Gauges and observations

The ten EA level gauges of the prototype: L1907 Kettlewell, F1906 Netherside Hall, F1903 Addingham, F1902 Ilkley,
L2009 Otley, L2008 Pool Bridge, L2007 Arthington, L2005 Collingham, F2004 Flint Mill, F2002 Tadcaster.

Levels come from the EA Hydrology API, measure `<station guid>-level-i-900-m-qualified` for each station (found
through `hydrology/id/stations.json?wiskiID=<id>`). Each hour's level is the mean of that hour's 15-minute readings
(hour ending at hh:59, labelled hh:00). Readings marked `Missing` or with no numeric value are dropped. An hour needs
at least 2 readings, otherwise it is missing. No other cleaning. Licence: Open Government Licence v3.0.

## 2. Rain, as known at issue time

Open-Meteo Previous Runs API (`previous-runs-api.open-meteo.com`), model `best_match`, hourly `precipitation` and
`precipitation_previous_day1` to `_previous_day5`, at the 65 points of `prototypes/river-twin/data/rain-grid.json`.
Each gauge's rain is the mean over the points that drain to it (as in the prototype).

For an issue time t:
- hours up to and including t: `precipitation` (the newest run for that hour, called day0 below);
- hour t + h, for h = 1 to 120: `precipitation_previous_dayN` with N = ceil(h / 24). The documented meaning of
  `_previous_dayN` is the value the model gave N x 24 hours before the valid time, so every forecast hour comes
  from a run started before t.

Known small leak: day0 values for the last few hours before t may come from a run published a few hours after t.
It touches only the stores' state at t, not the forecast rain. If the API has no value for a needed series at a
needed hour, that issue time is dropped for that gauge (counted and reported).

## 3. Periods

- Spin-up: 1 to 31 Dec 2023 (stores only, nothing scored or fitted).
- Calibration: issue times from 1 Feb 2024 00Z to 31 Jan 2025 12Z (fits, corrections and intervals of HY1;
  storm-peak thresholds). Hours from 1 Jan 2024 are usable for HY1's physics fit.
- Test: issue times from 1 Feb 2025 00Z to 14 Nov 2026 12Z, with targets up to 14 Nov 2026 23Z. The prototype's
  fits used 15 Nov to 15 Dec 2026, so the test touches no hour that chose HY0.

Issue times: 00Z and 12Z each day. An issue needs the level at t (else dropped); a target needs the level at t + l.

## 4. Candidates

- **PERS**: the level at t, held.
- **PH0 / HY0**: the prototype's frozen 15 Dec 2026 models (`data/research/river_twin_models.v1.json`, sha256
  `59abfccd71ca055bf358561c168ef1100ed834f2964d5469bed90efc164fa215`), unchanged: parameters, line, wetness scale,
  and correction factors beta at leads 1, 3, 6, 12, 24, 48, 72, 96, 120 (linear in between). HY0 = PH0 + beta_l x
  (level at t - PH0 at t).
- **PH1 / HY1**: refitted on the calibration period only, by the prototype's own code (`twin_model.js`):
  the physics grid search on hourly day0 rain and levels from 1 Jan 2024 to 31 Jan 2025 (wetness scale from that
  span's rain; `ks` limited to 36 to 240 hours so that a 45-day history is enough to start the stores in the
  live log). Then beta_l for every lead 1 to 120 by least squares on the calibration issues, **using the issue-time
  forecast physics** (not analysed rain), clipped to [0, 1.2], then made non-increasing in lead by
  pool-adjacent-violators (equal weights). The prototype's betas jump between 0 and 0.6 from lead to lead, which
  is noise, so this smoothing is set now, before any score.
- **Galileo**: if the river-network work provides forecasts for these gauges, issue times and leads from a model
  frozen without the test period's levels, it is scored the same way, with the frozen file's hash recorded first.
  If not, the arm is reported as pending, with what blocks it.

Model states: stores run continuously from 1 Dec 2023 on day0 rain; at each issue the forecast continues them with
the issue-time rain of section 2 (wetness index included). The prototype's start-of-record term
(ad x exp(-t / ks)) is kept as fitted and has decayed to nothing after the spin-up.

## 5. Intervals

- HY1: 10% and 90% quantiles of HY1's calibration errors (observed minus forecast), per gauge and lead. The
  interval is HY1 + those quantiles.
- HY0: the prototype's own q10 and q90 (from its 10 held-out days) added to HY0. The page also widens by the
  ECMWF ensemble; historical ensembles are not in this archive, so the ensemble part is not tested here (said
  plainly in the results).
- Scored on the test period only: share of targets inside (aim 80%), share below and above, and mean width,
  per lead, pooled over gauges and per gauge.

## 6. Regimes and peaks

Per gauge, with thresholds from the calibration period only:
- **Storm peak**: an hour whose level is the highest within 24 hours either side and above the gauge's 95th
  percentile of calibration hourly levels. Targets within 3 hours of a storm peak are the **peak** regime.
- Otherwise **rising** if level(target) - level(target - 3 h) > +0.02 m, **falling** if < -0.02 m, else
  **steady**.

Peak forecasts: for each storm peak in the test period and each lead in 6, 12, 24, 48 h, the latest issue at least
that long before the peak; error = the forecast's highest level within 6 hours of the peak minus the observed peak.
Reported: median error and mean absolute error per lead and candidate, and the count of peaks.

## 7. Scores and uncertainty

Per lead (3, 6, 12, 24, 48, 72, 120 h), per regime, pooled over gauges and per gauge: RMSE and MAE in m, number of
targets. Skill = 1 - RMSE(candidate) / RMSE(PERS). Main comparisons, each with a 95% interval from a block bootstrap
over calendar weeks of the issue time (1,000 resamples, seed 20261215), pooled over gauges:

1. HY1 against PERS, 2. HY1 against PH1, 3. HY1 against HY0, 4. Galileo against HY1 (when available).

No pass mark is set: nothing here reaches swimmers. A comparison is called "better" only when its interval excludes
zero. Results are reported for every lead and regime, including those where the hybrid loses.

## 8. Prospective log

Separate from the backtest: from the first site build after the logger is merged and switched on, at the first
build at or after 00Z and 12Z, one row per gauge and lead with PERS, PH0, HY0, PH1, HY1 and HY1's interval, the
issue-time rain, the level at issue, and the models' file hash, in its own table in the state database. It changes
no page. It is read after 6 months (or after the first 10 storm peaks, whichever is later) by the script that
scores the backtest, with the same definitions.

## 9. Flow-dependent pollution spread (experimental)

The prototype's spread layer uses a fixed 0.3 to 1.0 m/s. Phase 2 measures how fast **flood peaks** travel
between neighbouring gauges in the calibration period, against the level at the upper gauge, and uses that
relation to time the layer. A flood peak's speed is not the speed of water or bacteria (water usually moves more
slowly than the peak), so the layer stays labelled unvalidated and off by default, and #1012's finding stands.
Nothing in this layer is scored against E. coli.

## 10. What would change these rules

Nothing after this commit, apart from fixing a bug that makes code differ from this text; any such fix is listed in
the results with its effect.
