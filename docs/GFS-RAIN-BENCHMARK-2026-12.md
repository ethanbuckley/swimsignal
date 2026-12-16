# NOAA GFS rain as the live input to the spill model: the test, stated before any score

Written 16 December 2026, before any GFS-based forecast was scored. **Development, not confirmatory:** the
live period below has been seen (its production scores are on the public Accuracy page), so nothing here can
pass a forecast change on its own. Production is not changed by this work, and no switch is proposed by it.

## Why

A paid API cannot sell the pollution forecast while its rain comes from Open-Meteo's free, non-commercial
API ([INTELLIGENCE-API-2026-12](INTELLIGENCE-API-2026-12.md), sections 4 and 4a). NOAA GFS is open
(NODD: "open to the public and can be used as desired", attribution requested; read 16 Dec 2026 on
registry.opendata.aws/noaa-gfs-bdp-pds), free, archived with every run on AWS, and the Galileo issue-time rain
test already fetched it at issue time. The question: how much forecast skill would the spill model lose, or
gain, if its live rain came from GFS instead?

## Seen before writing

- The forecast log `dipcast.duckdb` in the state release of 15 Dec 22:07 UTC: 9.3M rows, 12 Sep to 15 Dec.
  The spill model (`spill=808da63d`) and lead calibration (`cal=9b3cc24c`) are the same from the first stamped
  row (28 Sep) to now, and equal `data/processed/spill_model.pkl` and `lead_calibration.json` on main. From
  7 Dec the headline at leads 2 to 4 is the mean of the three ensemble members (`head=ens-mean-2-4`).
- The decision rows (`forecast_log.select_decision_forecasts`, cutoff 14 Dec, issued by 08:00 local, version
  stamped): 453,372 rows, issue days 29 Sep to 14 Dec, 1,483 overflows. Their issue times are 23:00 to 07:59 UTC.
  No outcome was joined to them before this file was written.
- One GFS record (00z 15 Dec, f001 to f012, f123, f126) to check the fetch and the run-total accumulations.

## The rows

The decision rows above, scored under `forecast_log.verify_live`'s rules unchanged: coverage, the feed
currency rule, missed deadlines excluded, observed spill days from `live_history.parquet`. Only rows where the
GFS arm has a complete rain series (every hour of the 31 past days and the target day; `MIN_HOURS_PER_DAY`
applies) are kept, and every arm is scored on the same rows.

## The GFS rain (fixed now)

- **Source:** GFS 0.25°, the APCP run-total record (`0-f hour acc`) fetched by byte range from
  noaa-gfs-bdp-pds, bilinear to each overflow's 0.1° rain cell centre (`ingest.rainfall.grid_cell`).
- **Availability rule:** a row uses the latest cycle whose cycle time plus 5 hours is at or before the row's
  `issued_at`. With these issue times that is 00z of the issue day (issued 05:00 to 07:59 UTC) or 18z of the
  day before (issued 23:00 to 04:59 UTC). GFS completes in about 3.5 to 4 hours, so 5 hours is cautious.
- **Forecast hours** after the cycle time come from that cycle: hourly totals A(f) − A(f−1) for f = 1 to 120,
  then the 3-hour totals to f126 spread evenly over their three hours (GFS writes 3-hourly after f120; only the
  18z cycle's lead-4 day needs them, and only for its last 6 hours).
- **Past hours** before the cycle time come from a chain of short forecasts: for each 6-hour slot, hours f001 to
  f006 of the cycle that starts it. That is the nearest GFS gives to observed rain. It is not a rain analysis,
  and production's past rain (Open-Meteo `best_match`) is closer to observed. This is part of what is tested.
- **Overflow table:** the state release's `live_latest.parquet` positions, the latest annual return per overflow
  (`overflows.latest_annual_returns`) and `features.fill_covariates`. Production's table also moves some
  positions to the river network (`choose_positions`); that is not repeated here, so a few overflows may sit in
  a neighbouring 0.1° cell. This affects only the GFS arms.

## The arms

| Arm | What |
|---|---|
| P | Production as logged: `p_cal` (the headline, the ensemble mean at leads 2 to 4 from 7 Dec) |
| P1 | Production's single run as logged: `p_cal_single` where logged, else `p_cal` |
| G0 | The frozen spill model with GFS rain and production's lead calibration. Only the rain changes. |
| G1 | G0's raw chance recalibrated per lead by isotonic regression, cross-fitted: fitted on alternate ISO weeks, scored on the others, both ways |
| P2 | Production's logged `p_raw` recalibrated the same way as G1, so recalibration is not credited to GFS alone |

The full refit of the spill model on GFS-matched training rain needs the EA start/stop event files, which are
not in the cloud copy (they are on Ethan's Mac). It is the next step if G0 and G1 fall short, and is not run here.

## The comparisons

- **Primary:** Brier score, leads 1 to 4 together ("in advance"), G0 against P, and G1 against P2.
- **Intervals:** 2,000 bootstrap draws of target days with replacement (all rows of a drawn day together),
  seed 20261216, on the paired difference.
- **Margin:** 5% of the comparator's Brier score. "No worse" needs the upper end of the 95% interval of
  Brier(GFS arm) − Brier(comparator) at or below that margin. An interval that merely includes zero does not
  show "no worse".
- **Secondary, reported, not read for a verdict:** lead 0; each lead; G0 against P1 (single run against single
  run); AUC; Brier skill against the overflow climatology (`forecast_log._site_climatology` on this table);
  by company; before and after 7 Dec; GFS rain against the logged Open-Meteo `rain_mm` for the same
  overflow-days (Spearman, mean difference, share of days both call dry under 1 mm).

## What follows

- **G0 no worse than P:** GFS can replace the live rain without a refit at no meaningful loss over this period.
  Next: the same comparison as a frozen-model backtest on a held-out year with archived GFS (Galileo holds 914
  dates), then a separate shadow log. Switching production stays Ethan's decision.
- **G0 worse, G1 no worse than P2:** the loss is calibration; refit the lead calibration on GFS rain.
- **Both worse:** report the gap by lead and company. Next is the spill-model refit on GFS-matched training rain
  (needs the event files), or ECMWF open data as the second open route.

Whatever the result, the commercial profile keeps withholding the forecast until a model trained and run on
licence-clean data passes a frozen-model backtest. One run of this plan; no rerun with other margins, cycles or
rows after seeing a score.

## Code and data

Scratch only: `DIPCAST_ROOT` and `DIPCAST_STATE` point to a scratch folder; the state release is read, never
written. The scripts are in `scripts/gfs_rain_benchmark/` (`fetch_gfs_uk.py`, then `run.py`); the full result is
[GFS-RAIN-BENCHMARK-2026-12-result.json](GFS-RAIN-BENCHMARK-2026-12-result.json).

## Result (run once, 16 Dec 2026, about 03:30 UTC)

**Development evidence on a seen period. Production is unchanged.**

- **Data:** 18,788 forecast records (154 cycles) and 2,712 chain records, 7 minutes, no record missing in the
  end. One fetch bug was fixed before scoring: GFS labels a run total at a whole day `0-1 day acc`, not
  `0-24 hour acc`, so hours 24, 48, 72, 96 and 120 were first missing; they were fetched again (the plan is
  unchanged).
- **Rows:** 248,915 scored rows (1,356 overflows, issue days 29 Sep to 14 Dec); every one had complete GFS rain,
  so no row was dropped. Leads 1 to 4: 194,116 rows on 48 target days, spill-day rate 5.0%. 60% of rows used the
  00z cycle and 40% the 18z cycle of the day before.

| Primary, leads 1 to 4 | Brier, GFS arm | Brier, comparator | Difference (95% interval) | Margin | No worse? |
|---|---|---|---|---|---|
| G0 (GFS, frozen model and calibration) vs P (production as logged) | 0.03784 | 0.03967 | −0.00184 (−0.00371 to −0.00035) | 0.00198 | Yes |
| G1 vs P2 (both recalibrated, cross-fitted) | 0.03876 | 0.04109 | −0.00233 (−0.00500 to −0.00011) | 0.00205 | Yes |

So **G0 is no worse than production, and on these rows a little better** (the whole interval is below zero).
Per the plan, the next step is a frozen-model backtest on a held-out year with archived GFS.

Secondary, reported only:

- **Discrimination** (AUC, leads 1 to 4): production 0.854, GFS 0.863. **Skill over the overflow climatology:**
  0.212 production, 0.249 GFS.
- **Calibration:** production over-forecasts at the top (forecast 0.59, observed 0.47 in the 0.4 to 1 bin; 0.28
  against 0.23 in 0.2 to 0.4); GFS is closer (0.58 against 0.52; 0.28 against 0.28). GFS's mean rain is lower
  (2.2 mm against 2.6 mm at lead 0) and its mean forecast 0.047 against production's 0.055, with a spill-day
  rate of 0.050. Part of the gain may be GFS's lower rain offsetting the model's over-forecast in this autumn,
  which would not carry over to another season [inferred]. The backtest is the test of that.
- **By lead (G0 − P):** lead 0 +0.00009 (−0.0008 to +0.0011); lead 1 −0.0011; lead 2 +0.0001; lead 3 −0.0011;
  lead 4 −0.0055 (−0.0100 to −0.0018). Most of the gain is at lead 4.
- **Lead 0, recalibrated:** G1 is worse than P2: +0.0017 (+0.0006 to +0.0031) against a margin of 0.0018, so
  not shown no worse. Same-day rain is probably where Open-Meteo's UK model helps most [inferred].
- **Single run against single run** (G0 vs P1): −0.0020 (−0.0038 to −0.0004).
- **Before and from 7 Dec:** −0.0018 on 44 target days; −0.0018 (−0.0043 to +0.0005) on 7 target days.
- **By company:** GFS lower Brier at six of nine (United Utilities 0.0684 against 0.0738, Southern, Wessex,
  Thames, Severn Trent, South West); a little higher at Anglian, Northumbrian and Yorkshire.
- **Rain agreement** with the logged Open-Meteo rain, same overflow-days: Spearman 0.85 at lead 0, 0.87 at 1,
  0.79 at 2, 0.68 at 3, 0.46 at 4; both sides of 1 mm agree on 87% of days at lead 0 and 68% at lead 4.

**What this does not show.** It is one autumn (48 scored target days, clustered in a few wet spells), seen
before the plan; the overflow table is approximated (no river-network positions); and the spill model was still
trained on rain fetched through Open-Meteo's free API, so even a GFS-run forecast is not yet clear for sale
(INTELLIGENCE-API section 4a). The full refit needs the EA event files on Ethan's Mac.

**Next, in order:**

1. Frozen-model backtest with archived GFS on a held-out year (2025 with `spill_model_holdout_2025.pkl`,
   trained on 2023-24), its plan pushed first. Needs the EA start/stop files for 2025 (on the Mac).
2. Refit the spill model on licence-clean training rain (ERA5 from Copernicus, or the GFS short-range chain),
   then the same backtest.
3. Only then a separate shadow log beside production. Switching production is Ethan's decision.
