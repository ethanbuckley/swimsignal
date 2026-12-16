# Offline four-arm replay of the forecast engine's weather arms (December 2026)

Status: **development result on seen data.** Shadow research only. It changes no issued forecast, no frozen window
and no engine setting. The trial switch (`DIPCAST_ENGINE_SHADOW`) stays off.

Asked for by Ethan on 16 Dec 2026: "a reproducible offline four-arm replay with issue-time, fallback and calibration
diagnostics". Arms as agreed in WX-CANDIDATES v1 ([trial doc](ENGINE-SHADOW-TRIAL-2026-12.md), section 11).

## 1. What was replayed

| Arm | What it is | How the replay gets it |
|---|---|---|
| REF | production as published | the logged decision forecast (`forecast_overflows.p_cal`, latest issued by 08:00 local), read from a copy of the state database. Open-Meteo's past forecasts cannot be fetched from the cloud, so this arm is the log, not a rerun |
| B0 `gfs` | NOAA GFS 0.25 alone | production's spill model, lead calibration and Scottish map run on GFS rain |
| C1 `aifs` | ECMWF AIFS-single alone | the same steps on AIFS rain after its run time, GFS 6-hour chain before it |
| C2 `mm4` | equal hourly mean of GFS, GEFS mean, IFS HRES and AIFS | the same steps on the mean; all four must be there |

- **Unit:** one overflow, one target day, one lead (0 to 3). This is the spill forecast that feeds every spot's
  exposure, and the unit the Accuracy page scores.
- **Issue days:** 29 Sep to 14 Dec 2026, 74 days (no build was logged by 08:00 on the other 3). 29 Sep is the first
  day whose logged model hashes (`spill=808da63d`, `cal=9b3cc24c`) match the files in this repository. So the
  candidate arms run the same spill model and calibration that production ran.
- **Issue time:** one per day, the latest `issued_at` among that day's decision rows. They all come from one build,
  within 26 to 120 seconds of each other.
- **Which weather run:** the live rule. Each provider's run is the newest whose archived records were all published
  (object Last-Modified) by the issue time. The archives keep the original upload times. I checked GFS, GEFS, IFS and
  AIFS objects from September and October 2026, and their times match the publication delays seen live on 16 Dec.
  So no candidate saw a run that production could not have had.
- **Truth and scoring rules:** those of `forecast_log.verify_live`. An overflow-day counts only if the feed's coverage
  supports a "no spill" verdict. A recorded discharge that day counts as a spill.

The arms are compared only on rows where all four have a figure (paired). The intervals come from resampling whole
issue days (2,000 draws). Resampling days matters because one day's weather moves every overflow together.

## 2. Results

202,349 scored overflow-day forecasts. "Change" is the arm's Brier score against production's on the same rows.
A negative change means the candidate is better. The interval is for the Brier difference, in units of 0.0001.

| Leads | Arm | n | Observed spill rate | Mean forecast | Brier | Skill vs climatology | AUC | Change | 95% interval (×1e-4) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | REF | 54,799 | 0.048 | 0.055 | 0.0359 | 0.268 | 0.879 | | |
| 0 | gfs | | | 0.049 | 0.0358 | 0.270 | 0.876 | -0.3% | -9.6 to +8.2 |
| 0 | aifs | | | 0.045 | 0.0351 | 0.285 | 0.880 | -2.3% | -17.4 to +1.1 |
| 0 | mm4 | | | 0.046 | 0.0347 | 0.293 | 0.882 | -3.4% | -21.2 to -3.6 |
| 1 | REF | 51,146 | 0.048 | 0.058 | 0.0365 | 0.255 | 0.872 | | |
| 1 | gfs | | | 0.050 | 0.0352 | 0.281 | 0.876 | -3.4% | -26.0 to -0.4 |
| 1 | aifs | | | 0.045 | 0.0350 | 0.285 | 0.877 | -4.0% | -28.2 to -2.6 |
| 1 | mm4 | | | 0.046 | 0.0343 | 0.300 | 0.880 | -6.0% | -39.7 to -7.7 |
| 2-3 | REF | 96,404 | 0.050 | 0.053 | 0.0384 | 0.239 | 0.863 | | |
| 2-3 | gfs | | | 0.045 | 0.0377 | 0.252 | 0.864 | -1.8% | -21.4 to +6.7 |
| 2-3 | aifs | | | 0.042 | 0.0366 | 0.274 | 0.876 | -4.6% | -30.1 to -6.8 |
| 2-3 | mm4 | | | 0.041 | 0.0365 | 0.275 | 0.875 | -4.8% | -30.1 to -7.5 |
| all | REF | 202,349 | 0.049 | 0.055 | 0.0372 | 0.251 | 0.869 | | |
| all | gfs | | | 0.047 | 0.0366 | 0.264 | 0.870 | -1.8% | -15.7 to +1.3 |
| all | aifs | | | 0.044 | 0.0358 | 0.279 | 0.877 | -3.8% | -23.0 to -7.2 |
| all | mm4 | | | 0.043 | 0.0355 | 0.286 | 0.878 | -4.7% | -26.7 to -10.2 |

What this shows:

1. **The equal mean (C2) beats production at every lead group.** Every interval is below zero. The gain is 3.4% at
   lead 0, 6.0% at lead 1 and 4.8% at leads 2-3.
2. **AIFS alone (C1) is nearly as good.** Its intervals exclude zero at lead 1 and leads 2-3, but not at lead 0.
3. **GFS alone (B0) is not clearly better than production.** Only lead 1 excludes zero, and only just.
4. **The direction held in each month:**

   | Month | Change for mm4 | Change for aifs | Change for gfs |
   |---|---|---|---|
   | Oct | -4.0% | -3.3% | -0.8% |
   | Nov | -9.1% | -7.2% | -5.9% |
   | Dec (to 14th) | -2.6% | -1.9% | -0.7% |

   September (2 days, 2,942 rows) went slightly the other way, at +0.4% to +2.2%.

### Where the gain comes from

Production over-forecasts in this period. Its mean forecast is 0.055, against an observed rate of 0.049. At lead 1,
its 0.30 to 0.50 bin saw spills on 28% of days, and its 0.50 to 0.70 bin on 46%. The candidates forecast lower, and
in the same bins C2 sits close to the diagonal (38% forecast, 38% observed; 59% forecast, 57% observed).

Part of the gain is therefore the overall level, and part is ranking. As a diagnostic only, I removed each arm's
overall bias with an in-sample shift on the log-odds scale. After that shift:

- production's Brier score falls to 0.03684;
- C2's Brier score is still 3.7% lower (0.03548);
- AIFS is still 2.6% lower;
- GFS is only 0.6% lower.

So the AIFS and multi-model gains are mostly better ranking of which overflows spill (AUC +0.008 to +0.012 at leads
2-3). GFS's gain is mostly level. The shift used this period's own outcomes, so it is not a forecast anyone could
have issued.

## 3. Issue-time diagnostics

Every provider had a usable run on all 74 days (296 of 296 provider-days ok).

| Provider | Median run age at issue (h) | Max run age (h) | Median publication delay after run time (h) | Median margin before issue (h) |
|---|---|---|---|---|
| GFS | 7.4 | 15.0 | 4.2 | 3.2 |
| GEFS mean | 7.8 | 32.2 | 4.5 | 3.3 |
| IFS HRES | 10.0 | 24.5 | 6.5 | 3.5 |
| AIFS-single | 8.4 | 11.6 | 5.4 | 2.9 |

- Production's decision builds ran between 00:38 and 07:56 local, so most issues used the previous evening's 18z runs.
- The longest ages (GEFS 32 h, IFS 24.5 h) are days when the newer runs were missing from the archive, so the
  replay used an older run. This is what the live rule would do on such a day.
- The narrowest margin between publication and issue was 0.04 h for AIFS. The rule held: nothing published after the
  issue was used.

Per-day detail is in `data/research/engine/arm_replay_v1/issue_times.csv`.

## 4. Fallback diagnostics

- **No weather fallback.** On every replayed row, each candidate had rain for the cell and day.
- **Rows not replayed:** 2,806 to 2,929 decision rows per lead group (about 3%). They belong to 123 overflow ids,
  all starting `CSO`. These ids are in the log but not in the overflow table the replay rebuilt from the 16 Dec state.
  None of them is in the live feed history either, so none has an observation, and none is in the scored rows. I have
  not traced where these ids came from. This is a limit of the replay, not a fallback of a candidate.

See `fallback.csv`.

## 5. Limits

- **Seen data, development only.** The candidate definitions were fixed before this replay (WX-CANDIDATES v1, 16 Dec),
  and nothing was tuned on it. But the period is past and was visible, so this is not a confirmatory result.
- **REF is production as published.** At leads 2-3, production's published figure is the Open-Meteo ensemble mean
  (`ENSEMBLE_HEADLINE_LEADS`), not its single forecast. So at those leads the comparison is against a different
  production pipeline. The single-forecast figure (`p_cal_single`) was only logged from 8 Dec. That is too short a
  span for its own comparison.
- **Spills, not E. coli.** The decision rows start on 29 Sep, but the latest bathing-water sample in the state is from
  28 Sep. So the E. coli forecasts cannot be scored on this window. The engine's E. coli comparison will need the
  2027 season, or a backfill over the 2025 season (which the phase 2 thread asked about).
- **Autumn and early winter only.** The bathing season is May to September. A wetter or drier summer may differ.
- **Spot exposure was not replayed.** Spot-level exposure needs each spot's river speed at the issue time, from the
  gauge. That reading cannot be replayed. The per-overflow result above is the input that every spot's exposure
  is built from.
- **One production run per day.** The replay scores the decision forecast only, not the other hourly builds.

## 6. Reproduce

```
DIPCAST_STATE=<scratch state with live_history, live_coverage, poll_log, overflows> DIPCAST_CACHE=<scratch cache> \
  python scripts/engine/replay_arms.py run   --db <copy of dipcast.duckdb> --out <dir>   # resumable; repeat until done
  python scripts/engine/replay_arms.py score --db <copy of dipcast.duckdb> --out <dir>
```

- **Inputs:** the `state` release assets of 16 Dec 2026. The sha256 prefixes are in `summary.json`: db
  `dfc9a62115c6`, live_history `ab0c7acc5eb8`, coverage `2e0035d729bc`, poll_log `57981fc15e80`.
- **Cost:** about 85 minutes of wall time over 74 days, at a median of 456 requests a day (2,086 on a cold first day), all to free public archives
  (NOAA on AWS, ECMWF open data on Google Cloud). The cache is 303 MB.
- **Outputs:** per-day probabilities and the scored rows are in the project files (`engine-arm-replay/v1/`, with
  SHA256SUMS). The small tables are committed under `data/research/engine/arm_replay_v1/`.
- **Code:**
  - `src/dipcast/engine/arm_replay.py` holds the replay and scoring.
  - `wx.arms_at` gives the arms as of any issue time. It is the same assembly the build uses.
  - `src/dipcast/engine/replay.py` is the earlier, separate replay of logged engine issues, and is unchanged.

Two engine changes came out of the replay:

- **Atomic cache writes (`gfs.write_record`).** Three replay days first failed because a GEFS total read a bucket file
  while another fetch thread was still writing it. The live engine could hit the same race in a build.
- **No requests for a run under 3 hours old (`wx.EARLIEST`).** No provider has published that fast (earliest seen:
  3.9 h), so this saves requests without changing which run is chosen.

## 7. What this means for the next steps

- **For the 2027 plan.** The prospective plan's candidate is chosen by a fixed rule on a frozen backtest. This replay
  is consistent with C2, or C1, being that candidate. It does not replace the 2025 backtest, and it reads no sealed
  data.
- **For the shadow trial.** The trial is unchanged and stays off until Ethan approves it. This replay is the offline
  check that the arms run end to end at real past issue times, with no weather fallbacks.
