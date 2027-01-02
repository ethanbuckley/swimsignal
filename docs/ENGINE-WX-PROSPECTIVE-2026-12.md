# Prospective validation of the frozen weather ensemble (plan, 16 December 2026)

Status: **frozen before any evaluation date existed.** Shadow research only. Production, the published forecasts
and the engine switch stay as they are.

Ethan asked for this on 16 Dec 2026 at 17:06 UTC: "For the ensemble, freeze the candidate definition before
prospective validation. Keep production unchanged." The earlier review asked for "prospective validation on
completely unseen dates, including consecutive storm periods and missing weather inputs".

## 1. What is frozen

The manifest is [`data/research/engine/wx_candidate_frozen.v1.json`](../data/research/engine/wx_candidate_frozen.v1.json),
id `wx-candidate-frozen-v1`.

- **Primary candidate: `mm4` (C2).** It is the equal-weight hourly mean of four rain forecasts: NOAA GFS 0.25, the
  NOAA GEFS ensemble mean, ECMWF IFS HRES and ECMWF AIFS-single. All four must be present. Otherwise the row falls
  back to production's figure. There is no weighting.
- **Secondary arms:** `aifs` (C1, AIFS alone) and `gfs` (B0, the free baseline).
- **Run rule:** each provider's newest run that was fully published by the issue time. The hours before that run come
  from the GFS 6-hour chain. Production's spill model, lead calibration and Scottish map are used unchanged.
- **Comparator:** production as published. This is the logged decision forecast issued by 08:00 local, with the
  same spill and calibration hashes as now (`spill=808da63d;cal=9b3cc24c`).
- **Hashes.** The manifest holds the SHA-256 of:
  - the engine files (`wx.py`, `gfs.py`, `arm_replay.py`, `replay_arms.py`);
  - the spill model and calibration files;
  - the source of the eight production functions the candidate runs.

How changes are caught:

- `tests/test_engine_freeze.py` fails if an engine file, a model file or one of those functions changes.
- The score step also writes any change into `summary.json` under `freeze.deviations`, so a later change is recorded
  against the result even if the test was not run.
- A deliberate change needs a new manifest (v2) and a note in this plan. It is never an edit to v1.

## 2. Unseen dates

- **Evaluation window:** issue days from 17 Dec 2026 to 16 Mar 2027, which is 90 days. All of them come after the
  freeze. The replay that chose the candidate used issue days up to 14 Dec. The forecasts for 15 and 16 Dec exist,
  but they were never scored, and they are not in the window.
- **Scoring date:** from 21 Mar 2027. By then the last target day (19 Mar) has its next-day observation.
- **How:** run `scripts/engine/replay_arms.py run`, then `score`, with the frozen code, on a fresh copy of the
  `state` release.
  - The weather archives keep the original publication times, so the replay chooses the runs that were really
    available at each issue time.
  - This needs no new scheduler and no paid service.
  - The replay of 74 days took about 85 minutes of cloud time.

## 3. What is measured

**Primary measure:**
- The comparison is mm4 *as it would have been published* against production.
- "As published" means mm4's own figure where it has one, and production's figure where it falls back.
- The score is the Brier score over every scored overflow-day forecast, with leads 0 to 3 pooled.
- The 95% interval comes from 2,000 resamples of whole issue days.
- **Success** means the upper end of the interval is below zero and the point estimate is a reduction of at least 2%.

Because fallback rows count as production's figure, missing inputs and rows that could not be replayed count
against the candidate. They are not dropped from the comparison. This answers Ethan's point that zero fallbacks did
not mean full coverage.

**Secondary measures:**
- the same comparison for leads 0, 1 and 2-3 separately, with a Holm correction over the three;
- aifs and gfs, scored the same way;
- the own share: the candidate's figures as a share of every decision row, including rows not replayed.

**Storm periods (reported):**
- A storm day is a UTC day whose mean rain over the overflow cells, from the GFS 6-hour chain, is at least 8.22 mm.
- 8.22 mm is the 90th percentile of 29 Sep to 14 Dec, fixed now.
- A storm period is two or more storm days in a row.
- The rule uses rain, not spills. A rule based on spills would favour whichever forecast runs higher.

**Missing and stale inputs (reported):**
- for each provider and day: the run used, when it was published, its age at the issue, and the margin;
- the days on which a provider had no run, or only a run more than 24 h old;
- the score on those days.

**Exclusions:**
- Any issue day whose logged spill or calibration hash differs from the comparator's is dropped and counted. That
  would only happen if production's model changed.
- Nothing else is excluded.

## 4. Dry run on the replayed period (seen data, not a result)

I ran the frozen scoring once on the 29 Sep to 14 Dec replay, to check that it works. These numbers are development
figures.

| Measure | gfs | aifs | mm4 |
|---|---|---|---|
| All rows, leads 0-3 (202,349 rows, 68 issue days) | -1.8% (-15.7 to +1.3) | -3.8% (-23.0 to -7.2) | **-4.7% (-26.7 to -10.2)** |
| Storm periods (22,088 rows; one period, 20 to 24 Oct) | +1.1% (-33.3 to +65.2) | -2.1% (-62.4 to +23.8) | -3.1% (-70.0 to +5.8) |
| Days with a provider's run over 24 h old (17,924 rows, 7 days) | +0.9% | -2.1% | -1.7% |

The figures are the change in Brier score against production. The intervals, in brackets, are in units of 0.0001.

What the dry run shows:

- On every scored row, the candidates had their own figure. Over all decision rows, the own share is 97%. The other
  3% were never replayed, and none of them has an observation.
- **Storm periods are the weak point.** Only one storm period occurred in the replayed period. In it, mm4 was 5.5%
  and 5.8% better at leads 0 and 1, but 0.5% better at leads 2-3, with an interval either side of zero. A winter
  window should contain more storm periods. With fewer than three periods, the storm result will be reported as too
  few to judge.
- **Stale inputs** were mostly GEFS runs that were missing from the archive (8 days with a run over 24 h old). On
  those days the gain was smaller (-1.7%). In the live engine, the same gap would stale the mean in the same way.
  The plan reports these days; it does not hide them.

## 5. What this plan does not do

- It does not change production or set `DIPCAST_ENGINE_SHADOW`.
- It does not score E. coli. There are no bathing-water samples from December to March. The 2027 season plan
  (PROSPECTIVE-2027-SCORING-PLAN in Galileo) covers E. coli.
- It does not test the per-spot exposure that swimmers see. The overflow-level spill forecast is the input that
  exposure is built from.

Next check: 21 Mar 2027, with the score run described in section 2. The owner is the forecast engine research session.

## Amendment 1 (31 December 2026): the comparator without live status

Written before any outcome of the window was compared with any arm. The candidate, its files and hashes, the window,
the measure and the success rule are unchanged.

**What went wrong.** Live status was switched on on 15 December, the day before this plan was frozen, and the plan
does not mention it. Where an overflow's status is known, the logged `p_cal` is now the live-status candidate's
figure. The frozen arms use rain without status. So section 3's comparison sets two changes against each other at
once, different rain and no status, and cannot say what the rain does. The dry run in section 4 used days before the
switch and could not show this.

**The change.**

- **Decides:** mm4 against the forecast without live status. It is rebuilt from the same log row: `p_cal_single` at
  leads 0 and 1, the members' mean at leads 2 and 3 (`p_cal_single` where a member is missing). Where a status was
  not known this equals `p_cal`, and the script checks that before it rewrites anything.
- **Also reported:** the comparison as first written, against `p_cal` as published.
- **How:** `python scripts/engine/no_status_reference.py <copy of dipcast.duckdb> <new file>`, then run the frozen
  `replay_arms.py score` once with `--db <new file>` and once with `--db <the copy>`, into two output folders. Pass
  `--last 2027-03-16`.

**What a pass would mean now.** mm4 rain beats production's rain in a forecast without live status. It would not show
that putting mm4 rain into the live-status candidates helps, and replacing production with mm4 alone would lose the
status. Adoption would need that combination tested first.
