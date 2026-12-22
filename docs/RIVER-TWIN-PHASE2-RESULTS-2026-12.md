# River twin, phase 2: backtest results (run 16 Dec 2026)

Rules: `docs/RIVER-TWIN-PHASE2-2026-12.md`, committed before any score. This is development evidence. Nothing here
reaches swimmers, and the twin stays outside public swimming guidance.

Scores: `data/research/river_twin_backtest_2026-12.json`
(sha256 `b1e4c4afdcb739eedf639491ad3feb5a3c295b82e43271337d24e4d675b555fa`).
Frozen HY1: `data/research/river_twin_models.v3.json`
(sha256 `32719b4da75582e78bb3255df562c8d11c8cfd0c3988d94f8244a9e5d545f396`).

## Short answer

- The refitted hybrid (HY1) has a smaller error than persistence (the level now, held) from 6 to 120 hours ahead,
  pooled over the ten gauges. At 3 hours the two cannot be told apart.
- The advantage comes from rising water, peaks and recessions. In steady water persistence is better up to 24 hours
  ahead, because a steady river hardly moves in a day.
- HY1's 10 to 90% intervals hold 78 to 83% of test levels (aim 80%), measured on 21 months the intervals were not
  built from. Misses are lopsided: at 24 hours and beyond about 16% of levels fall below the interval and 5 to 6% above.
- HY1 under-forecasts storm peaks: the median peak error is -0.27 to -0.43 m (persistence: -0.69 to -0.85 m).
- The prototype's frozen 15 Dec models (PH0, HY0) do badly on the test period: worse than persistence at every lead,
  and their intervals hold only 27 to 36% of levels. The prototype's 10-day check had flattered them.
- The frozen Galileo arm (scored 22 Dec 2026, section 8) beats HY1 at 3 and 6 hours, ties at 12 hours, and is worse
  than HY1 from 24 to 72 hours. It under-forecasts storm peaks more than HY1 does (median -0.37 to -0.61 m).

## 1. What ran

The rules' code, `prototypes/river-twin/backtest.js` at commit `38baeec0`, in a browser page on the EA site on the
Mac (the cloud session cannot reach the EA or Open-Meteo hosts). Inputs:

- Levels: EA Hydrology API, ten gauges, hourly means, 1 Dec 2023 to 14 Nov 2026 (fetched 15 Dec 2026).
- Rain: Open-Meteo Previous Runs, `best_match`, 65 points, `precipitation` and `_previous_day1` to `_5`
  (fetched 15 and 16 Dec 2026; finished 01:08 UTC 16 Dec). Open-Meteo's per-minute limit stopped one call, so the
  fetch was resumed in steps of 4 points with pauses. That changes when values were read, not which values.

Audit (per gauge): no missing day0 rain hours; 1,294 test issue times at 9 gauges and 1,287 at Arthington (L2007);
10 issues dropped at every gauge because a forecast rain value was missing; 93 calendar weeks in the bootstrap.
Storm peaks in the test period: 345 in all (21 at Tadcaster to 47 at Kettlewell).

The run took about 10 seconds of computing.

## 2. Pooled errors (RMSE in metres, all regimes)

Skill = 1 - RMSE(HY1) / RMSE(PERS). The last two columns are differences in RMSE with 95% week-block bootstrap
intervals; a negative value means HY1 has the smaller error. "Better" means the interval excludes zero.

| Lead (h) | Targets | PERS | PH0 | HY0 | PH1 | HY1 | Skill | HY1 - PERS | HY1 - PH1 |
|---|---|---|---|---|---|---|---|---|---|
| 3 | 12,833 | 0.083 | 0.776 | 0.434 | 0.164 | 0.080 | +0.05 | -0.004 (-0.010 to +0.002) | -0.084 (-0.097 to -0.072) |
| 6 | 12,833 | 0.134 | 0.766 | 0.598 | 0.164 | 0.113 | +0.16 | -0.021 (-0.033 to -0.008) | -0.051 (-0.062 to -0.042) |
| 12 | 12,781 | 0.194 | 0.755 | 0.710 | 0.171 | 0.142 | +0.27 | -0.051 (-0.074 to -0.028) | -0.029 (-0.036 to -0.021) |
| 24 | 12,729 | 0.258 | 0.687 | 0.643 | 0.187 | 0.170 | +0.34 | -0.088 (-0.122 to -0.053) | -0.017 (-0.021 to -0.012) |
| 48 | 12,726 | 0.307 | 0.660 | 0.636 | 0.205 | 0.198 | +0.36 | -0.109 (-0.142 to -0.074) | -0.007 (-0.011 to -0.003) |
| 72 | 12,726 | 0.322 | 0.619 | 0.505 | 0.210 | 0.205 | +0.36 | -0.117 (-0.152 to -0.079) | -0.005 (-0.009 to -0.001) |
| 120 | 12,726 | 0.331 | 0.633 | 0.574 | 0.255 | 0.252 | +0.24 | -0.078 (-0.122 to -0.032) | -0.002 (-0.006 to +0.001) |

Per gauge, HY1's RMSE is below persistence's at 7 of 10 gauges at 3 hours (Otley ties; Flint Mill and Tadcaster
lose) and at all 10 gauges from 6 hours on. HY1 against HY0: HY1 is better at every lead (all intervals exclude
zero). The correction step (HY1 against PH1) helps most at short leads; by 120 hours it adds nothing measurable.

## 3. By regime (RMSE in metres; HY1 - PERS with 95% interval)

| Lead (h) | Rising: n, PERS, HY1, diff | Peak: n, PERS, HY1, diff | Falling: n, PERS, HY1, diff | Steady: n, PERS, HY1, diff |
|---|---|---|---|---|
| 3 | 926, 0.208, 0.195, -0.013 (-0.028 to -0.000) | 216, 0.391, 0.320, -0.071 (-0.102 to -0.038) | 2,195, 0.084, 0.058, -0.026 (-0.035 to -0.016) | 9,496, 0.007, 0.041, +0.034 (+0.029 to +0.039) |
| 6 | 866, 0.295, 0.233, -0.062 (-0.096 to -0.029) | 199, 0.654, 0.472, -0.182 (-0.251 to -0.115) | 2,234, 0.168, 0.105, -0.062 (-0.077 to -0.048) | 9,534, 0.026, 0.071, +0.044 (+0.036 to +0.053) |
| 12 | 967, 0.349, 0.226, -0.123 (-0.178 to -0.074) | 193, 0.863, 0.483, -0.380 (-0.505 to -0.280) | 2,145, 0.304, 0.174, -0.131 (-0.157 to -0.105) | 9,476, 0.046, 0.103, +0.057 (+0.045 to +0.069) |
| 24 | 967, 0.396, 0.253, -0.143 (-0.189 to -0.096) | 193, 1.035, 0.531, -0.504 (-0.644 to -0.387) | 2,136, 0.442, 0.194, -0.248 (-0.296 to -0.198) | 9,433, 0.088, 0.135, +0.047 (+0.028 to +0.066) |
| 48 | 967, 0.436, 0.303, -0.133 (-0.172 to -0.090) | 199, 1.027, 0.651, -0.376 (-0.490 to -0.262) | 2,125, 0.491, 0.235, -0.256 (-0.308 to -0.203) | 9,390, 0.175, 0.148, -0.027 (-0.063 to +0.006) |
| 72 | 963, 0.447, 0.285, -0.163 (-0.207 to -0.116) | 197, 1.029, 0.651, -0.378 (-0.506 to -0.256) | 2,125, 0.458, 0.245, -0.213 (-0.260 to -0.162) | 9,395, 0.223, 0.161, -0.062 (-0.107 to -0.014) |
| 120 | 952, 0.457, 0.354, -0.104 (-0.164 to -0.036) | 199, 1.023, 0.854, -0.169 (-0.302 to -0.020) | 2,125, 0.465, 0.296, -0.169 (-0.208 to -0.128) | 9,404, 0.236, 0.196, -0.040 (-0.106 to +0.030) |

What this shows:

- Rising water, peaks and recessions: HY1 is better than persistence at every lead.
- Steady water (three quarters of all targets): HY1 is worse than persistence up to 24 hours, by 3 to 6 cm. It cannot
  be told apart at 48 and 120 hours and is better at 72 hours. A forecast that blends HY1 with persistence when no
  rain is forecast might remove this loss; that would be a new model and needs its own frozen test.
- Near peaks, the correction step hurts slightly at long leads: HY1 - PH1 is +0.016 to +0.019 m at 48, 72 and
  120 hours, with intervals that exclude zero. The correction carries the error at issue time forward, and before a
  peak that error says little about the peak.

## 4. Storm peaks

For each storm peak and lead, the latest issue at least that long before; error = highest forecast within 6 hours of
the peak minus the observed peak (metres). Median error and mean absolute error.

| Lead (h) | Peaks | PERS | PH0 | HY0 | PH1 | HY1 |
|---|---|---|---|---|---|---|
| 6 | 337 | -0.69, 0.79 | +0.89, 1.53 | +0.85, 1.46 | -0.28, 0.36 | -0.27, 0.39 |
| 12 | 335 | -0.79, 0.90 | +0.82, 1.37 | +0.81, 1.32 | -0.30, 0.37 | -0.30, 0.39 |
| 24 | 340 | -0.85, 0.95 | +0.74, 1.23 | +0.71, 1.20 | -0.33, 0.41 | -0.30, 0.41 |
| 48 | 345 | -0.84, 0.96 | +0.44, 1.23 | +0.36, 1.18 | -0.42, 0.51 | -0.43, 0.52 |

HY1 and PH1 both under-forecast peaks by about 0.3 m out to 24 hours. HY0 and PH0 over-forecast them by more than
that. The test period had no large flood (its highest level, 21 Sep 2025, was about 1.0 to 1.4 times the top of each
gauge's usual range), so none of this says how the models behave in a big flood.

## 5. Intervals (test period only)

Share of observed levels inside, below and above the 10 to 90% interval, and its mean width. HY1's quantiles come
from calibration errors only; the test levels played no part in them.

| Lead (h) | HY1 inside | below | above | width (m) | HY0 inside | below | above | width (m) |
|---|---|---|---|---|---|---|---|---|
| 3 | 0.830 | 0.092 | 0.078 | 0.077 | 0.299 | 0.690 | 0.011 | 0.161 |
| 6 | 0.823 | 0.105 | 0.072 | 0.136 | 0.286 | 0.706 | 0.008 | 0.232 |
| 12 | 0.801 | 0.127 | 0.072 | 0.221 | 0.286 | 0.708 | 0.006 | 0.295 |
| 24 | 0.785 | 0.162 | 0.053 | 0.293 | 0.279 | 0.715 | 0.006 | 0.304 |
| 48 | 0.784 | 0.165 | 0.051 | 0.357 | 0.271 | 0.720 | 0.010 | 0.339 |
| 72 | 0.785 | 0.153 | 0.062 | 0.385 | 0.363 | 0.604 | 0.033 | 0.356 |
| 120 | 0.779 | 0.160 | 0.061 | 0.463 | 0.356 | 0.602 | 0.043 | 0.357 |

HY1's coverage is close to the 80% aim, but the misses are not balanced: from 24 hours, levels fall below the
interval about three times as often as above it. HY1 tends to forecast too high when the river is low or falling,
and too low at peaks, so one interval per lead hides two different errors. Intervals that depend on the regime or
on forecast rain would be the next thing to test.

The HY0 interval tested here is only its q10 and q90 part. The page also widens it with the ECMWF ensemble, which is
not in this archive, so the page's full band is not tested.

## 6. Why HY0 fails

PH0 over-forecasts on average. A check of its error at issue time (physics only, before any correction), by month,
at Kettlewell, Arthington and Tadcaster: the monthly mean error is mostly 0 to +0.3 m and reaches +0.4 to +0.9 m in
the wettest months sampled (November 2025, February 2026). PH0 was fitted on about two wet weeks (20 Nov to 5 Dec
2026, per the prototype README) with a large start-of-record term (for example -2.43 m at Arthington). Applied to 21 months that include dry
summers, its baseline looks too high. This is a likely cause, not a tested one. HY0's correction removes about 44% of PH0's error at 3 hours but only 6% at 12 hours, so the bias returns.

The prototype's 10-day check (beat persistence at 10 of 10 gauges from 24 hours) used analysed rain, in the days just after the
fit. This backtest shows that check did not carry over.

## 7. The HY1 fit

Fitted on calibration hours only (1 Jan 2024 to 31 Jan 2025; 717 to 720 calibration issues per gauge). At all ten
gauges the search chose the slowest store allowed (ks = 240 hours, the rules' upper limit) and no wetness scaling
(wet = 0). A limit that binds at every gauge suggests a slower store would fit better; the limit was set so that
the live log's 60-day history can start the stores, and it stays for this test. Lag grows down the river, from
2 hours at Kettlewell to 12 hours at Tadcaster.

Correction factors (beta) after smoothing, 3 h to 120 h: from about 0.85 to 0.94 at 3 hours down to 0.13 to 0.34 at
120 hours.

## 8. Galileo

Scored 22 Dec 2026. The river-network work fitted one gradient-boosted model per lead, pooled over the ten gauges,
predicting the change in level from levels at or before the issue hour, day0 catchment rain at or before it, and
issue-time forecast rain (previous_dayN, as section 2). It was trained only on calibration data (FIT_FROM to CAL_TO,
file `cal_inputs.json.gz`, SHA-256 6be47cf2...) and frozen before any test data was fetched: model SHA-256
258b157d83a80cb1d14306f294768db85de7b2dc719ca677f290e90a640d5e10 (code: ProjectGalileo PR 24), recorded 16 Dec 2026.

The test-period inputs were fetched again on 22 Dec 2026 with this backtest's code (SHA-256 of the gzip 52732986...).
Their calibration part is identical, cell for cell, to the file the model was trained on. The model's predictions are
in `data/research/river_twin_galileo_predictions.v1.json` (89,831 forecasts). `run(data, grid, frozen, {galileo})`
scored them on the same targets and with the same week-block bootstrap as section 2. Every target that the other
candidates were scored on had a Galileo forecast, and the HY1 - PERS results were unchanged to four decimals.
Galileo gives single values only, so it has no row in section 5.

RMSE in metres, all regimes, and GAL - HY1 with its 95% interval (negative: Galileo better):

| Lead (h) | n | PERS | HY1 | GAL | GAL - HY1 |
|---|---|---|---|---|---|
| 3 | 12,833 | 0.083 | 0.080 | 0.066 | -0.014 (-0.017 to -0.010) |
| 6 | 12,833 | 0.134 | 0.113 | 0.105 | -0.008 (-0.015 to -0.001) |
| 12 | 12,781 | 0.194 | 0.142 | 0.135 | -0.007 (-0.017 to +0.003) |
| 24 | 12,729 | 0.258 | 0.170 | 0.185 | +0.015 (0.000 to +0.030) |
| 48 | 12,726 | 0.307 | 0.198 | 0.229 | +0.032 (+0.013 to +0.053) |
| 72 | 12,726 | 0.322 | 0.205 | 0.240 | +0.035 (+0.017 to +0.056) |
| 120 | 12,726 | 0.331 | 0.252 | 0.275 | +0.023 (-0.006 to +0.047) |

By regime, GAL - HY1:

| Lead (h) | Rising | Peak | Falling | Steady |
|---|---|---|---|---|
| 3 | -0.024 (-0.036 to -0.011) | -0.017 (-0.041 to +0.004) | -0.019 (-0.027 to -0.012) | -0.018 (-0.021 to -0.015) |
| 6 | -0.004 (-0.027 to +0.020) | +0.034 (-0.025 to +0.091) | -0.006 (-0.013 to +0.000) | -0.022 (-0.028 to -0.016) |
| 12 | +0.026 (-0.010 to +0.062) | +0.041 (-0.024 to +0.107) | -0.010 (-0.021 to +0.002) | -0.022 (-0.029 to -0.014) |
| 24 | +0.030 (-0.002 to +0.066) | +0.117 (+0.019 to +0.198) | +0.016 (-0.002 to +0.036) | +0.004 (-0.012 to +0.023) |
| 48 | +0.040 (+0.006 to +0.081) | +0.155 (+0.040 to +0.280) | +0.043 (+0.022 to +0.066) | +0.018 (-0.006 to +0.045) |
| 72 | +0.071 (+0.024 to +0.130) | +0.186 (+0.076 to +0.304) | +0.058 (+0.032 to +0.086) | +0.009 (-0.005 to +0.026) |
| 120 | +0.059 (+0.026 to +0.092) | +0.088 (+0.012 to +0.176) | +0.027 (+0.005 to +0.053) | +0.011 (-0.030 to +0.048) |

Storm peaks (as section 4: median error, mean absolute error, metres):

| Lead (h) | Peaks | HY1 | GAL |
|---|---|---|---|
| 6 | 337 | -0.27, 0.39 | -0.37, 0.47 |
| 12 | 335 | -0.30, 0.39 | -0.42, 0.51 |
| 24 | 340 | -0.30, 0.41 | -0.49, 0.61 |
| 48 | 345 | -0.43, 0.52 | -0.61, 0.74 |

What this says:

- Galileo is the best of the candidates at 3 and 6 hours, mostly because it handles steady and falling water better
  than HY1. HY1's weakness in steady water (section 3) is where Galileo gains.
- From 24 hours on, Galileo is worse than HY1, and the gap is largest at peaks. It under-forecasts storm peaks by
  more than HY1, which already under-forecasts them (section 12).
- Galileo's mean absolute error is below HY1's out to 24 hours (0.089 against 0.097 m at 24 h) while its RMSE is above
  it. So it is closer on ordinary hours and further off on the few large ones, which RMSE weighs heavily.
- Galileo beats persistence at every lead, but this table gives no interval for that comparison: the frozen rules
  pair Galileo only with HY1.
- One test period, ten gauges on one river, no large flood (section 4). A combination (Galileo at short leads, HY1
  beyond) is suggested by the table, but choosing it from these results would be fitting to the test period; it
  would need its own frozen rule and a prospective test.

## 9. Changes from the rules, and their effect

1. HY0 interval (rules section 5 says "the prototype's own q10 and q90 added to HY0"). The prototype's page never lets
   the band exclude its middle estimate, so the code clamps q10 at or below 0 and q90 at or above 0. This was added
   before any score (commit `38baeec0`) to match the prototype. Effect, both versions run on the same data: coverage
   0.27 to 0.36 with the clamp, 0.15 to 0.28 without it. No other number changes.
2. HY1 start-of-record term. In the backtest this term is `ad x exp(-t / ks)` with t counted from 1 Dec 2023, so it is
   0 to machine precision at every scored issue. The live log counts t from the start of its 60-day history, where
   the term would not have decayed (up to 0.04 m at Tadcaster). The frozen v3 file sets it to 0 and keeps the fitted
   value as `ad_fitted`. The log then gives what the backtest gives; `tests/test_river_twin_log.py` checks this
   against `backtest.js` for every gauge and lead.

## 10. Limits

- One calibration year and 21 test months on one river, with no large flood in the test period.
- Day0 rain for the last hours before an issue may come from a run published a few hours later (rules section 2);
  this touches the stores at issue time, not the forecast rain.
- The ensemble part of the page's band is not tested.
- All gauges share the same weather, so the ten gauges are not ten independent tests; the bootstrap resamples whole
  weeks across all gauges for that reason.

## 11. Next

- The prospective log (rules section 8) reads v3 since #1026 (16 Dec 2026). Until then it had written no rows: the
  build's call pacing never left its rain request spare. #1027 checks the hard daily ration instead, with at most two
  requests a slot.
- Galileo arm: scored (section 8). Any short-lead Galileo / long-lead HY1 combination needs its own frozen rule and
  a prospective test, not a choice made from this test period.
- The twin page: model comparison and forecast-against-observation playback from these runs.

## 12. Why HY1 under-forecasts storm peaks (exploratory, 16 Dec 2026)

Ethan asked for this after reading the results. It re-uses the test period's levels, so it is a diagnosis, not a
new test; nothing below changes a frozen number. For every scored storm peak, HY1's peak error was recomputed twice:
with the forecast rain known at issue (as scored), and with the rain that later fell (day0 for every hour). Medians,
metres; "large" = peaks above the gauge's calibration 99.5th percentile (55 of 345).

| Lead (h) | Peaks | Forecast rain | Rain that fell | Large peaks: forecast rain | Large peaks: rain that fell |
|---|---|---|---|---|---|
| 6 | 337 | -0.27 | -0.27 | -0.42 | -0.33 |
| 12 | 335 | -0.30 | -0.28 | -0.49 | -0.43 |
| 24 | 340 | -0.31 | -0.27 | -0.71 | -0.42 |
| 48 | 345 | -0.43 | -0.27 | -0.72 | -0.44 |

At 24 hours, split by how far the river rose from issue to peak (thirds of 340 peaks): rises of about 0.4 m are
under-forecast by 0.13 m, rises of 0.8 m by 0.29 to 0.31 m, rises of 1.5 m by 0.53 to 0.66 m (rain that fell to
forecast rain). In the calibration year, with the rain that fell and the model fitted on that same year, the median
24-hour peak error is -0.30 m (263 peaks).

What this shows:

1. **Most of the shortfall is the model, not the rain forecast.** With perfect rain HY1 still misses peaks by about
   0.27 m at every lead, and it misses by the same amount on the year it was fitted on.
2. **The shortfall grows with the size of the rise**, roughly in proportion. A model whose level is a straight line in
   two linear stores, fitted by least squares on all hours (most of them low and steady), flattens the rare large
   responses. The fit also chose no wetness scaling (wet = 0) at all ten gauges, so the same rain gives the same
   rise on dry and on saturated ground.
3. **Forecast rain matters for large peaks and long leads.** At 48 hours it adds about 0.16 m to the median miss, and
   for large peaks about 0.3 m at 24 to 48 hours. In 52 to 61% of peaks the forecast rain to the peak was below the
   rain that fell.

Candidates for a next model (each needs its own frozen rules and a test on data it was not chosen on): a non-linear
response (a power of the slow store, or runoff that rises with wetness), a fit weighted towards high water, and a
wider search than the present limits (lag to 12 h, kq to 24 h, ks to 240 h). Meanwhile the page should not present the interval's
upper edge as a bound on peak height: near peaks HY1 tends to be too low.
