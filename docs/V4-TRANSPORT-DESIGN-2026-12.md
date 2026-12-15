# v4-transport: design of the pollution transport experiment, 15 December 2026

A design, not a result. Nothing here has been fitted or scored. Ethan asked on 15 December 2026 to "Design the
physics-informed pollution transport experiment" with six arms, to target "a practically meaningful improvement of
**+0.05 or greater**", to establish whether discharge-arrival days "can be identified prospectively without future
information", and to "Retain Wales as supplementary geographic validation". It follows
[V4-OBSERVED-SPILLS](V4-OBSERVED-SPILLS-2026-12.md), whose first run found observed history +0.014 (−0.0003 to
+0.026) over predicted history, and +0.073 on days with discharge arriving (a subgroup found after the run, so
exploratory until the replication in that record is read).

## The question

Does knowing *when* upstream discharge reaches a place, and how much the river dilutes it, order that place's days
better than knowing only *that* discharge happened?

Earlier near-field weighting work changed how much an overflow counts. This changes when it counts.

## Pollution pressure

For a place s at time t, with upstream overflows i:

P_s(t) = (1 / (Q_s(t) + ε)) × Σ_i Σ_τ L_i(t − τ) K_i(τ) 10^(−τ / T90)

| Term | What it is here |
|---|---|
| L_i(t) | 1 while overflow i is discharging, else 0 (start/stop records). Duration is only a proxy for load: no volume or concentration is known |
| K_i(τ) | The travel-time distribution from i to s: a gamma kernel with mean m × the production travel time (`upstream_overflows`' travel_h) and a coefficient of variation c |
| T90 | Production's die-off time (`config.T90_HOURS`), unchanged |
| Q_s(t) | A flow proxy at the place (below). ε keeps the ratio finite |
| Weight | Production's transport weight per overflow, unchanged |

The kernel grid is small and fixed now: m in {0.5, 1, 2}, c in {0 (a single delay), 0.5}, so six kernels. The trees
get the six pressures and choose among them; no kernel parameter is tuned on outcomes.

## Arms

All on the same rows and folds, with the target and tree settings of V4-OBSERVED-SPILLS (log10 count minus the
place's usual level; v3's settings).

| Arm | Inputs | What it isolates |
|---|---|---|
| 1. Production baseline | Production's chance as deployed, rebuilt at lead 0 | The reference everything is shown against |
| 2. Predicted spill history | Rain, date, upstream count + `logit_risk` (arm P) | What the spill model's prediction adds |
| 3. Observed spill history, untimed | Rain, date, upstream count + discharge hours at the overflows in the last 6, 6-24 and 24-48 hours, active count, sources in 48 h, all on the overflow's own clock (no travel shift) | Observation without timing: the simple model Ethan's kill condition names |
| 4. Travel-time-adjusted observed history | Arm 3's inputs on the arrival clock (arm O of V4-OBSERVED-SPILLS) + the six kernel pressures with Q fixed at 1 | Timing |
| 5. Arm 4 with flow-dependent dilution | Arm 4 with each pressure divided by Q: (a) static, production's catchment-area flow (`flow_dilution`); (b) time-varying, the river-level index at the build's gauge (v3's `lv_now`, a stage proxy, since the build has no live flow at most places) | Dilution |
| 6. Environmental regime interactions | Arm 5 + a regime label and its products with the pressures: dry (under 1 mm in 48 h, no arrival), discharge arriving, post-storm recovery (last arrival 24 to 96 hours ago), wet with no recorded discharge (a proxy for diffuse runoff) | Whether one mechanism dominates by day; simple interaction terms before any mixture of experts |

### Neighbour arms (added 15 December 2026, after the noise-ceiling read)

The noise-ceiling read ([#1013](https://github.com/ethanbuckley/swimsignal/pull/1013)) found that same-day results at
other points on the river add about +0.06 to the within-place order on top of hindsight weather and level. Those
results are outcomes a forecast does not have at issue time, so they enter only as named here:

| Arm | Inputs | Use |
|---|---|---|
| 7. Operational neighbours | The best arm of 1 to 6, plus connected upstream points' latest results *published by issue time*, each as a deviation from that point's usual level, weighted by travel time | **Not yet tested.** The raw direction test (V4-OBSERVED-SPILLS, H2: +0.028, −0.127 to +0.115) cannot decide it: Galileo's synthetic rivers show such tests are biased by visible rain and spills that travel downstream. Decided by a residual lag test (operational model's residuals, aligned to travel time), stated before outcomes are joined, and by a measured EA publication delay |
| H. Hindsight neighbours | The best arm, plus same-day results at connected points | **Diagnostic only.** The upper reference each arm's gain is reported against, as a share of the H-arm gain. Never a forecast, never on the site |
| D. Distilled | The best arm's inputs only, trained to match arm H's predictions as well as the counts (privileged-information distillation: the teacher sees neighbours, the student does not) | A forecast candidate. Kept only if it beats the best arm on the same folds by the margin below |

Every report shows hindsight figures (arm H) in a separate table from operational ones (arms 1 to 7 and D).

## Rows and splits

- Development: the V4-OBSERVED-SPILLS first-run rows and its replication rows (all seen), 2020 to August 2026, where
  the spill record covers 95% of the upstream weight. Five folds of whole river systems, so a held-out place shares
  no river with a fitted one (connected-river holdout).
- Reported apart, never pooled into the headline: monitoring points and bathing waters; arrival and other days;
  by season; by company.

## Metric, margin and kill condition, fixed now

- **Metric:** mean within-place Spearman correlation of score with log10 count at places with 15 or more rows. 95%
  intervals from 2,000 resamples of river-system seasons.
- **Practical margin: +0.05.** A difference is called practically meaningful only if its point is +0.05 or more and
  its interval is wholly above 0. Smaller effects are reported with their intervals.
- **Kill condition (Ethan's):** transport fails to improve substantially over untimed history, or worsens swimming
  sites. Made exact: arm 4 minus arm 3 has a point below +0.05, **or** arm 4 minus arm 3 at the bathing waters has a
  point below 0. Then the timing variant is archived, with "a measured travel time (a dye or sonde arrival study)"
  as what would reopen it.
- **Power:** the noise-ceiling record estimates that about 65 independent river systems give an 80% chance of
  detecting a true +0.05 (inferred from v3's interval width, which shrinks about as one over the square root of the
  number of systems). The development rows here have 54 (first run) and 30 (replication) systems, so a +0.05
  difference may still be missed in either alone; both are reported. The 2027 prospective window is unlikely to
  reach 65 systems at bathing waters alone, so its read reports the interval and does not claim non-inferiority.
- **Ablation order:** 3 against 2, 4 against 3, 5 against 4, 6 against 5. Each step is judged alone, so a gain can
  be traced to one change.
- **Formal interaction test:** for arm 6, the regime × pressure coefficients in a least-squares fit of the centred
  count, standard errors clustered by river system (as in V4-OBSERVED-SPILLS's replication).

## Can arrival be known at issue time?

Checked on the first-run rows, inputs only ([`arrival_at_issue.json`](v4-observed/arrival_at_issue.json),
`scripts/v4_observed/arrival_at_issue.py`). A row is an arrival day when discharge reaches the place in the 48 hours
before sampling. From records visible at an issue time before the sample:

| Issue time before sampling | Arrival days found (of 798) | Missed |
|---|---|---|
| 1 hour | 798 (100%) | 0 |
| 6 hours | 790 (99%) | 8 |
| 24 hours | 701 (88%) | 97 |
| 48 hours | 527 (66%) | 271 |

Nothing is wrongly flagged by construction: an issue-time flag uses a subset of the same records. Water reaching a
place left its overflow travel_h earlier, so wherever the travel time is longer than the lead, the discharge has
already started by issue time. The median nearest-overflow travel time is 1.6 hours (10th to 90th percentile 0.1
to 11.9), so at day-ahead leads most arrivals depend on spills that have not started yet. **So arrival can be known
from the live feed for today, and needs a spill forecast for tomorrow and beyond.**

Limits: this uses the corrected annual records. The live feed aims to report within an hour, misses some very short
spills at Yorkshire Water and reads an hour early at Wessex Water in September 2026
([EVENT-RECORDS](EVENT-RECORDS-2026-11.md)). Those differences are not modelled here.

## Confirmation

The development rows above use every spill year held (2020-26). No unseen years with spill records remain, so a
frozen-model backtest cannot confirm a candidate. The confirmation is prospective: freeze the chosen arm before 1 May
2027 and read it at the 2027 river bathing waters beside production, with the read date, metric and margin fixed
before the window opens. That needs an issue-time history of the Hub feed's starts and stops, kept apart from issued forecasts.
#1011 (open) already logs them; **checking and extending that log is the first build step**, before any arm is
fitted, so the 2027 window is not lost.

## Wales: supplementary geographic validation only

- Welsh rows are never pooled into the English headline. They test transfer to new rivers.
- Routine and reactive samples are scored separately. Ethan's reading of the Welsh results (15 December 2026) is
  that 58% of Welsh samples followed a previous failure, which selects for polluted days. Not rechecked here.
- Spill records: the repository holds Dŵr Cymru events only as a test set (`EA_TEST_ONLY` in
  `src/dipcast/ingest/edm_events.py`), and the data-sources record found no Dŵr Cymru licence for its own map
  ([DATA-SOURCES](DATA-SOURCES-2026-12.md), row 11). Welsh spill data are not used to fit any arm or shown publicly.
  Where Welsh scoring needs them, the read says which file and why.

## Cost and compute

£0. Local compute only: the kernels are a few convolutions per place over precomputed travel times. No paid compute.

## Steps

1. ~~Read the replication in V4-OBSERVED-SPILLS.~~ Read 15 December 2026: the arrival gain did not replicate (R2
   +0.039, −0.004 to +0.088). So the experiment is judged on all rows; arrival days are a reported subgroup.
2. Extend the spill-feed log of [#1011](https://github.com/ethanbuckley/swimsignal/pull/1011)
   (`log_spill_feed_delay_v1`: each new start and stop, the feed's time, when SwimSignal first saw it) so the
   arrival-clock windows can be rebuilt from it at issue time. No second logger.
3. Compute the kernel pressures and the untimed history (arm 3) in `scripts/v4_observed/`, inputs only.
4. Push the statement (arms, metric, margin, kill condition as above), then run the development comparison.
5. Freeze the chosen arm before 1 May 2027 and read it at the 2027 river bathing waters.

Later, outside this experiment: compare the chosen arm, Project Galileo's learned representation and a hybrid under
identical evaluation conditions.
