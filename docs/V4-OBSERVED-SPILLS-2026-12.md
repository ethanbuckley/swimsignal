# v4-observed-spills: do observed spills order a place's days better than predicted spills? 15 December 2026

Ethan asked on 15 December 2026 to "rapidly develop the plan" for the next generation of ML work. This is idea 2 of
that plan: replace the predicted spill history with the observed one, and test a "spill surprise" (observed minus
expected). Development only, on rows every earlier study has already read. Nothing on the site changes. No
forecast, issued prediction, frozen window, held-back row or the 2027 primary evaluation is touched.

**Status: first run and replication read, 15 December 2026, on seen rows. Observed history: not shown either way
in both (+0.014, −0.0003 to +0.026; replication +0.023, −0.018 to +0.043). The discharge-arrival gain did not
replicate (R2 +0.039, −0.004 to +0.088). Spill surprise: killed as stated (−0.003).** The plan, the kill condition and the
code were pushed in `5d969210` before any outcome was joined; the result section below was added after the run.

## The question

Production's E. coli model sees spills only as a *prediction*: the spill model's chance that each upstream overflow
spilled, from rain, carried downstream by the transport step (`risk_model`, as `logit_risk` in the model). For past
days the water companies' start/stop records say what actually happened.

**On the same rows, does the observed discharge history order a place's days better than the predicted history?
Does the gap between them (spill surprise) add anything once the prediction is in?**

Order within a place is the open problem: three reads put every model at about 0.35 to 0.41 there
([ML-COMBINED-V3](ML-COMBINED-V3-2026-12.md)).

## The observed-discharge timeline

`scripts/v4_observed/features.py`. For each place it takes the upstream overflows the production transport step
finds (`upstream_overflows`: a weight and a travel time each; the counts match the rows' stored `upstream` at all 99
places), and their start/stop records. A discharge at time s is taken to reach the place at s + travel time. Every
window ends at the sample time t; nothing after t enters a row.

| Feature | What it captures |
|---|---|
| `obs_active_w`, `obs_n_active` | Discharge arriving now: summed weight, and how many overflows |
| `obs_h6`, `obs_h6_24`, `obs_h24_48` | Weight times discharge hours arriving 0 to 6, 6 to 24 and 24 to 48 hours ago |
| `obs_lsince` | Hours since discharge last arrived (log, capped at 30 days) |
| `obs_nsrc48` | Distinct overflows with discharge arriving in the last 48 hours |
| `obs_cover` | Share of upstream weight whose company's record covers the window |
| `obs_exposure` | Production's exposure formula with each overflow-day's predicted chance replaced by 1 if it discharged that day, else 0 |
| `surprise` | `obs_exposure` minus `risk_model`: observed minus expected exposure on the sample day |

`obs_exposure` uses the same weights, travel times and daily combination (`combine_daily`) as `risk_model`, so the
two are on one scale and the surprise compares like with like.

**Source.** The EA's "Event Duration Monitoring - Storm Overflow - Start/Stop Detailed Data" for 2024, 2025 and 2026
to August (Thames to July): nine English companies, read with `read_ea_events` unchanged. The 2026 zip (SHA-256
`d0dbf32f…`, the copy [EVENT-RECORDS](EVENT-RECORDS-2026-11.md) recorded) imports to 983,409 events, as that record
found. 1,270 of the 1,426 upstream place-overflow links (89%) have at least one event in the span. The
"proportion of monitors reporting" in the plan is measured here only at company level (`obs_cover`): the start/stop
files list discharges, not monitor downtime, so an overflow with no events cannot be told from one whose monitor
was off.

Built in a scratch root ([`features.json`](v4-observed/features.json)): 3,866 rows at 99 places from 2024 on; 3,647
with `obs_cover` of 0.95 or more. The 219 others are September 2026 samples after the EA file ends.

## Live-ability: this is development evidence, not issue-time evidence

- **The annual files are corrected returns**, published months later and "not subject to any formal verification by
  the Environment Agency" (data.gov.uk, checked 15 December 2026; licence: Open Government Licence v3.0). They say
  what happened, not what a build could have known at issue time. Every figure below is development evidence about
  what an observed history carries.
- **A live build sees the companies' near-real-time feeds** (the National Storm Overflow Hub): each overflow's
  current status and latest start and stop, not a history. A history at issue time exists only where SwimSignal
  logs the feed itself. Where the feed and the annual record both hold a spill, durations agree to the minute at
  Thames (89 of 90) and Wessex (99 of 105, after Wessex's one-hour clock difference); Yorkshire's record runs a median
  9 minutes longer and lacks most very short spills ([EVENT-RECORDS](EVENT-RECORDS-2026-11.md), section on duration).
  The Hub itself says its data "is not the same as the regulatory EDM reporting" and that companies *aim* to send
  a discharge within an hour.
- **Live-feed reuse terms.** The site's terms page records each of the nine company feeds as CC BY 4.0 via the Hub,
  with named credits (`src/dipcast/pages/terms.html`, "Storm overflow status"). Rechecking each feed's licence on 15
  December 2026 was not possible from this session: this container's network refuses arcgis.com, and the Hub's
  public page does not state a licence in the part that loads. **Not rechecked today.** The terms already
  relied on for the live status are the same terms an observed-history feature would use; no new source is added.

## The comparison, stated before any outcome was joined

`scripts/v4_observed/compare.py`. It refuses to run until this file, it and `features.py` are committed unchanged.

**Rows.** The feature rows with `obs_cover` ≥ 0.95. Every row was read before (development rows of
[ML-COMBINED-V3](ML-COMBINED-V3-2026-12.md): RIVER-UNSEEN's points 2023-26, the v2-live half of the unseen set
2023-26, the bench's 20 river bathing waters). **No held-back row is used** (`unseen_set_heldback_*` was not copied
into the scratch store).

**Target and model.** The day's log10 count minus the place's usual level (ml-combined-v2's own record: results at
least 7 local days earlier, shrunk with m = 10 to the training folds' pooled mean), as v3's R5. Gradient-boosted
regression trees with v3's settings (depth 3, 100 trees, 30 rows a leaf, rate 0.05, L2 1.0, 64 bins, seed
20261214), monotone up in rain and predicted exposure. Five folds of whole river systems, as v3's development.
Score = usual level + out-of-fold prediction.

**Arms, on identical rows and folds:**

| Arm | Inputs |
|---|---|
| B | Rain 48 h and 24 h, the date terms, the upstream count |
| P, predicted history | B + `logit_risk` |
| O, observed history | B + the seven observed features (`obs_active_w` to `obs_nsrc48`) |
| S, spill surprise | P + `surprise` |
| PO | P + the observed features |

**Metric.** The mean over places with 15 or more rows of the within-place Spearman correlation between the score
and log10 E. coli (v3's C3 figure). 95% intervals from 2,000 resamples of river-system seasons, seed 20261115.
Reported beside it, deciding nothing: mean squared error of log10 count; P − B, O − B, PO − P; monitoring points
and bathing waters apart; rows with and without discharge arriving in 48 hours; by season; each input's own
within-place correlation with the count and with what B leaves.

**Kill condition and what each outcome leads to (fixed now).** D_O = O − P and D_S = S − P, each judged alone.

| Outcome | Meaning | Next deliverable |
|---|---|---|
| Interval wholly above 0 | Observed history (or surprise) orders days better than predicted history, on seen rows | A live logger of the Hub feed's starts and stops (issue-time history), then a candidate frozen with it and read on years it did not choose from |
| Point above +0.005, interval includes 0 | Not shown either way | Extend the rows with the company histories held for 2020-23 (Northumbrian, Wessex, United Utilities) and Thames's alert stream, stated before they are joined; and feed the timeline to idea 1 (transport timing) |
| Point at or below +0.005 | **Killed as stated**: observed history adds nothing usable over the predicted history at these places | Archive the variant as a model input. Keep `features.py` as the timeline idea 1 needs; reopen with timing (idea 1) or volume, not occurrence |

An interval that includes zero does not show the two equal.

## Limits, stated now

- Rows are seen. This can rank the arms; it cannot confirm one.
- 2024 to August 2026 only, summer samples: about a third of the place-seasons the earlier reads used.
- Occurrence and duration only. The records hold no volume or concentration.
- Travel time is production's fixed-speed estimate; a wrong travel time blurs the windows (that is idea 1's question).
- `obs_cover` is company-level; monitor downtime at a single overflow is invisible here.

## Result, 15 December 2026 (development, seen rows)

Run once on commit `5d969210` ([`compare.json`](v4-observed/compare.json)). 3,647 rows at 98 places in 54 river
systems (132 system-seasons), 92 places with 15 or more rows; 44.9% over 900. Same rows, same folds, every arm.

| Arm | Within-place order | Mean squared error, log10 count |
|---|---|---|
| B, rain and date | 0.391 | 0.243 |
| P, predicted history | 0.402 | 0.240 |
| O, observed history | 0.416 | 0.231 |
| S, P + spill surprise | 0.399 | 0.237 |
| PO, P + observed history | 0.418 | 0.230 |

| Difference | Point | 95% interval | By the plan |
|---|---|---|---|
| **D_O = O − P** | **+0.014** | **−0.0003 to +0.026** | **Not shown either way** (point above +0.005, interval includes 0) |
| **D_S = S − P** | **−0.003** | **−0.014 to +0.006** | **Killed as stated** (point at or below +0.005) |
| PO − P | +0.016 | +0.007 to +0.029 | Reported, deciding nothing |
| P − B | +0.011 | +0.006 to +0.025 | Reported |
| O − B | +0.025 | +0.014 to +0.042 | Reported |

**By the plan: observed history is not shown to order a place's days better than predicted history; its interval
stops just short of zero. Spill surprise, as defined here, adds nothing once the prediction is in.**

What is established, on seen rows:

- **Observed history carries more of what rain leaves than predicted history does.** Each input's within-place
  correlation with what arm B leaves unexplained: discharge hours arriving in the last 6 hours 0.23, discharge
  arriving now 0.23, 6 to 24 hours 0.20, observed exposure 0.18, against 0.04 for the predicted exposure. Taken
  alone, both exposures correlate about equally with the count (0.36 each): most of what each knows is rain.
- **The gain sits on the days when discharge is arriving.** With discharge arriving in the last 48 hours (798 rows,
  23 places with 15 or more of them): O − P +0.073. With none (2,849 rows): −0.015. Inferred, not tested: on dry
  days the observed inputs are all zero and add only noise to the trees.
- **Spill surprise alone does not add order once the prediction is in** (−0.003). It does correlate with what
  arm B leaves (0.12), less than the observed features do. Inferred, not tested: one number mixes "more spill than
  expected" with "less than expected", and most days it is a small negative figure set by the prediction.
- **The order figures are the same size as the earlier reads** (0.39 to 0.42 here, 0.35 to 0.41 in
  [ML-COMBINED-V3](ML-COMBINED-V3-2026-12.md)). Observed spills move it by about +0.01 to +0.02.

Reported, deciding nothing (order, O / P; difference O − P):

- **Bathing waters** (852 rows, 17 places with 15 or more): 0.479 / 0.451, +0.028; PO − P +0.036.
  **Monitoring points** (2,795 rows, 75 places): 0.401 / 0.391, +0.010.
- **By season:** 2024 +0.030 (40 places), 2025 +0.017 (70), 2026 −0.002 (64).
- The place's usual level on its own orders days at −0.09: it moves slowly, so it says nothing about one day
  against another (expected; it is there to set the level).

What it means:

- **For the site: nothing changes.** No forecast, wording or shadow follows from a development result.
- **For the question.** The interval misses zero by 0.0003, and a reported arm (PO) clears it. That is a reason to
  get more rows, not a pass: PO was not the stated contrast, and a result chosen after the run would not count.
- **For idea 1 (transport timing).** The signal is in *recent arriving* discharge, which depends on travel time.
  That is the timing idea 1 tests. The timeline here is its input.

## Kill-condition outcome and next deliverable

- **Observed history: inconclusive, continue.** Next, as fixed before the run: extend the rows with the company
  histories already held for 2020 to 2023 (Northumbrian 2020-24, Wessex 2020-23 and United Utilities 2023), and
  Thames's alert stream (April 2022 on), with a statement pushed before those rows are joined. How many rows
  that adds is counted in the statement, before any outcome is joined. The read decides on D_O with
  the same rule. Owner: Claude (research sessions); by 31 January 2027.
- **Spill surprise: archived as an input.** Reopens if a signed version (more than expected, separately from less)
  or a volume-based expectation is proposed, stated before rows are joined.
- **Live-ability, before any candidate is frozen:** an issue-time history needs a log of the Hub feed's starts and
  stops, kept apart from issued forecasts. The live-status shadow already reads the feed each build; whether its
  log holds enough to rebuild these windows is not checked here.

## Isolation

Scratch `DIPCAST_ROOT`, `DIPCAST_STATE` (empty after) and cache in the cloud session; the main checkout and
`swimsignal-private` on Ethan's Mac were read only (folder access granted read-only), copied file by file. The
development row files match ml-combined-v3's recorded SHA-256 (`9c532d1c…`, `3fc62c45…`, `dc4de676…`,
`4205dde1…`). The held-back half was not copied. Features file SHA-256 `cc03ae7f…7d92` (not in git).

## Replication, stated before any outcome was joined (15 December 2026)

Ethan, 15 December 2026, on the result above: "Continue with the 2020–23 discharge histories. Prioritise
investigating the +0.073 discharge-arrival result, treating it as exploratory until independently replicated."
And: "target a practically meaningful improvement of **+0.05 or greater**, while retaining smaller effects in the
reporting." He agreed (decision card, 15 December 2026) to use the held-back half of the unseen river points for
this. ml-combined-v3 read those rows once earlier the same day, so they are now seen rows; none of them was used to
find the +0.073 or to fit any arm here.

**What the 2020-23 histories cover (inputs only, counted before any outcome was joined).** The company histories held
for those years cover Northumbrian Water 2020-23, Wessex Water 2020-23, United Utilities 2023 and Thames Water's alert
stream from April 2022. Most 2020-23 development rows sit at South West, Anglian and Southern places, which have no
history in those years. So only **369 of 1,578 rows** (10 places with 15 or more rows, 10 river systems, 76 arrival
rows) have 95% of their upstream weight covered ([`features_extension.json`](v4-observed/features_extension.json)).
That is too few to answer the question alone, which is why the held-back half is added.

**Replication rows.** Both with `obs_cover` ≥ 0.95:

| Part | Source of spill records | Rows | Places (15 or more rows) | River systems | Arrival rows |
|---|---|---|---|---|---|
| Held-back half, 2024 to Aug 2026 | EA annual files, as the first run | 1,032 | 49 (28) | 20 | 180 |
| Development rows, 2020-23 | Company histories above | 369 | (10) | 10 | 76 |

Feature code is unchanged apart from choosing the source; rerunning the first run's build gives the same file to
within 7e-15 (summation order).

**Models.** The arms B, P, O and PO are fitted once on all 3,647 first-run rows, with compare.py's target and
settings, and score the replication rows unchanged. Spill surprise is dropped, as Ethan asked.

**Deciding, each alone** (`scripts/v4_observed/replicate.py`):

| | Figure | Passes when |
|---|---|---|
| R1 | D_O = O − P, within-place order (places with 15 or more rows), all replication rows | The first run's rule: 95% interval wholly above 0 continues; point above +0.005 with the interval including 0 is not shown; point at or below +0.005 kills observed history as an input |
| R2 | On discharge-arrival rows: the mean gain in squared error of O over P, with the count and both scores centred on each place's mean (places with 5 or more replication rows) | Replicates when the 95% interval is wholly above 0 |
| R3 | Interaction: R2's mean gain on arrival rows minus the same on other rows | Shown when the 95% interval is wholly above 0 |

R2 and R3 use squared error, not the within-place order, because few places have 15 arrival rows (4 in the held-back
half). Intervals: 2,000 resamples of river-system seasons, seed 20261115.

**Reported, deciding nothing:** every figure against the +0.05 practical margin; the two parts apart; within-place
order on arrival rows at places with 8 or more of them; a least-squares fit of the centred count on Pc, Oc − Pc,
arrival and arrival × (Oc − Pc), with standard errors clustered by river system (the interaction coefficient is the
formal test Ethan asked for, beside R3); and the same R2, R3 and regression on the first run's out-of-fold rows,
labelled exploratory, because that is where the +0.073 was found.

**What each outcome leads to.**

- R2 and R3 both pass: the arrival effect replicates. It becomes the primary hypothesis of the transport experiment
  ([design](V4-TRANSPORT-DESIGN-2026-12.md)), with arrival defined at issue time (below).
- R2 passes, R3 does not: observed history helps on arrival days, but it is not shown to help *more* there. The
  transport experiment keeps arrival as a reported subgroup, not its primary.
- R2 fails: the +0.073 does not replicate. It is recorded as a first-run subgroup finding only, and the transport
  experiment is judged on all rows.

## Replication result, 15 December 2026

Read once on commit `676c505` ([`replicate.json`](v4-observed/replicate.json)), after the statement above was pushed.
1,401 rows at 66 places in 30 river systems (58 system-seasons), 38 places with 15 or more rows; 256 arrival rows,
at only 4 places with 15 or more of them (13 with 8 or more). 49.8% over 900.

| | Point | 95% interval | By the statement |
|---|---|---|---|
| **R1**, D_O = O − P, within-place order | +0.023 | −0.018 to +0.043 | **Not shown either way** |
| **R2**, gain of O over P on arrival rows | +0.039 | −0.004 to +0.088 | **Does not replicate** (interval includes 0) |
| **R3**, R2 on arrival rows minus other rows | +0.035 | −0.007 to +0.082 | **Interaction not shown** |

Order by arm: B 0.410, P 0.419, O 0.442, PO 0.445. No figure reaches the +0.05 practical margin with an interval
above zero.

Reported, deciding nothing:

| Rows | D_O | R2 | R3 | Arrival rows, order O − P (places with 8 or more) | Regression interaction (clustered 95% interval) |
|---|---|---|---|---|---|
| First run, out-of-fold (exploratory) | +0.014 | +0.044 (+0.024 to +0.065) | +0.042 (+0.023 to +0.063) | +0.103 (35 places) | +0.42 (+0.02 to +0.81), 54 systems |
| Replication, both parts | +0.023 | +0.039 | +0.035 | +0.076 (13 places) | +0.25 (−0.27 to +0.77), 25 systems |
| Held-back half 2024-26 | +0.021 | +0.010 | +0.007 | −0.007 (8 places) | +0.13 (−0.51 to +0.77), 16 systems |
| Development rows 2020-23 | +0.028 | +0.116 | +0.109 | +0.208 (5 places) | +0.80 (+0.11 to +1.48), 9 systems |

What this establishes:

- **The arrival gain is not replicated.** On the independent rows its interval includes zero, and on the larger
  part (the held-back half, 20 systems) it is near zero. The 2020-23 rows show it strongly, but from 5 places and 9
  systems, and they share places (not years) with the first run. Not replicated does not mean disproved: the
  replication interval (−0.004 to +0.088) includes the first-run size (+0.044).
- **Observed history again points the same way overall** (+0.023 here, +0.014 before), and again cannot be told
  from zero. Neither read alone reaches +0.05.
- **The sample, not the method, limits this.** Only 4 replication places have 15 arrival rows. Every year with
  spill records is now used.

**By the statement:** the +0.073 is recorded as a first-run subgroup finding only. The transport experiment
([design](V4-TRANSPORT-DESIGN-2026-12.md)) is judged on all rows, with arrival days a reported subgroup and the
regime interaction (arm 6) its formal test.

**Next deliverable:** the transport experiment's first build step, an issue-time history of the Hub feed's starts
and stops, so the 2027 bathing season can give rows no read has seen. [#1011](https://github.com/ethanbuckley/swimsignal/pull/1011)
(open) already logs each new start and stop with the feed's own time and when SwimSignal first saw it
(`log_spill_feed_delay_v1`); this extends that log (overflow id and the per-place windows), rather than adding a
second logger. Then the kernel pressures
and the untimed arm, under a statement pushed first. Owner: Claude (research sessions); logger by 31 January 2027.

## Connected points, stated before any outcome was joined (15 December 2026)

Ethan, 15 December 2026, on the noise-ceiling result ([#1013](https://github.com/ethanbuckley/swimsignal/pull/1013):
same-day results elsewhere on the river add about +0.06 on top of hindsight weather and level): "Prioritise the
river-network transport experiment ... Separate hindsight diagnostic results from operational forecasts." The
noise-ceiling record's own next step was to split that neighbour gain "by distance and direction along the river".
This does that, on rows already read, before any model is built.

**Pairs** (`scripts/v4_observed/neighbours.py map`, inputs only, [`neighbours_map.json`](v4-observed/neighbours_map.json)).
Every river point of the RIVER-UNSEEN rows (all six files, all now seen) is placed on the network as the builds
place it. A *connected* pair (A, B) has A upstream of B within 60 km along the river: 339 ordered pairs, travel time
at production's fixed speed median 10.8 hours (10th to 90th percentile 1.2 to 45.9). An *unconnected* pair has
neither point upstream of the other and lies within 20 km in a straight line, so it shares weather but not water:
928 pairs. 277 points are in some pair. Clusters for resampling are connected groups of points over all pairs: 24,
which is conservative (nearby rivers fall into one cluster).

**Deviation.** A point's day value is the mean log10 count that local day, minus the point's mean on its other days.

**Deciding, each alone** (`neighbours.py read`):

| | What it compares | Supports transport along the river when |
|---|---|---|
| H1, hindsight | Same-day deviations: correlation over connected pairs minus correlation over unconnected pairs | 95% interval wholly above 0 |
| H2, earlier days | The earlier point's latest deviation 1 to 3 days before the later point's sample, against that sample: upstream point earlier minus downstream point earlier (the reverse direction as control) | 95% interval wholly above 0 |

Intervals: 2,000 resamples of (cluster, season) blocks, seed 20261115. Reported, deciding nothing: correlations by
travel-time band (under 6 hours, 6 to 24, 24 or more); pair-day and cluster counts.

**What each outcome leads to.**

- H1 passes: river connection carries day-to-day signal beyond shared weather. The transport design keeps a
  same-day-neighbour *hindsight* arm as its upper reference and teacher (below), never as a forecast input.
- H2 passes: an upstream result from earlier days says something about a downstream day, in the direction water
  flows. The design adds an *operational* neighbour arm: connected upstream results that were published by issue
  time. How long the EA archive takes to publish a result is not measured here; that is checked before that arm is
  fitted.
- H2 fails, H1 passes: the shared signal is same-day only; earlier results are not a forecast input.
- H1 fails: the neighbour gain is mostly shared weather or catchment, not river connection. Transport keeps its
  discharge-timing arms only.

**Limits.** The point's mean uses its later days too, so this is an association diagnostic, not a forecast. Most
samples are planned investigations. Travel time is the fixed-speed estimate.

## Connected points: result, 15 December 2026

Read once on commit `3531e40` ([`neighbours.json`](v4-observed/neighbours.json)). Development, seen rows; an
association diagnostic, not a forecast.

| | Correlation | Pair-days (clusters) | Difference | 95% interval | By the statement |
|---|---|---|---|---|---|
| **H1, same day: connected pairs** | 0.537 | 7,149 (17) | | | |
| H1, same day: unconnected pairs within 20 km | 0.397 | 8,276 (18) | **+0.140** | **+0.080 to +0.192** | **Passes** |
| **H2, earlier days: upstream point earlier** | 0.288 | 1,048 (12) | | | |
| H2, earlier days: downstream point earlier | 0.260 | 1,036 (14) | **+0.028** | **−0.127 to +0.115** | **Fails** |

Reported, deciding nothing:

- **Same-day correlation falls with travel time along the river:** 0.62 under 6 hours (2,346 pair-days), 0.50 at 6
  to 24 hours (2,837), 0.42 at 24 hours or more (1,966).
- **Earlier days carry signal in both directions alike** (0.29 and 0.26). Wet spells lasting several days would
  give that. It is not evidence against transport (see the caveat below).
- **Distance check, added after the read (not stated before it):** connected pairs are closer in a straight line
  than unconnected ones (median 5.7 km against 12.0 km), so they share more rain. Comparing only pairs 4 to 20 km
  apart, the difference shrinks to +0.088 (+0.001 to +0.167); at 8 to 20 km, +0.109 (−0.031 to +0.232)
  ([`neighbours_distance_matched.json`](v4-observed/neighbours_distance_matched.json)). About a third of H1 is
  closeness; the rest does not go away, but its interval touches zero once distance is matched.

What it means:

- **H1 passes: points on the same river share more of their day than nearby points on other rivers.** That fits
  the noise-ceiling finding that same-day neighbours add about +0.06. It does not show the shared part is sewage
  moving downstream: the same EA sampling trip and lab batch, shared runoff along one valley and closeness could
  all give it.
- **H2 fails: an upstream result from earlier days is not shown to say more about a downstream day than the
  reverse.** That alone does not settle arm 7 (see the caveat below). Same-day neighbours stay a hindsight reference
  and teacher (arms H and D in the [design](V4-TRANSPORT-DESIGN-2026-12.md)), never a forecast input.
### Caveat added 15 December 2026, after the read: what H1 and H2 cannot show

Project Galileo's synthetic river networks, where the true answer is known
([ProjectGalileo #7](https://github.com/ethanbuckley/projectgalileo/pull/7), `docs/exp4_river_network.md`, section 9),
found that an upstream-against-downstream direction test favoured upstream in *every* scenario, including one with no
hidden river signal at all. Rain runoff and spills that the model can already see move downstream themselves, so
upstream information looks useful whatever the hidden process is. That applies here:

- **H2 was the wrong test for the decision it was used for.** Its direction contrast on raw deviations is biased
  *toward* finding transport, so a pass would not have shown transport. Its fail does not show the absence of
  transport either: the interval (−0.127 to +0.115) is wide. The 1 to 3 day lag also misses most river travel here:
  the median travel time between connected points is 10.8 hours, so most moving water arrives the same day.
  **"Earlier days carry signal in both directions alike" stays a description, not evidence against transport.**
- **H1 is confounded the same way.** Points on one river share upstream rain and the same visible spills as well as
  any moving pollution. Its pass shows that connection matters; it does not say through what.
- **What changes:** the operational neighbour arm (arm 7) is *not yet tested*, rather than ruled out. The test that
  answers it is Galileo's residual lag test: take each result minus an operational model's out-of-fold prediction
  (arm O or PO here), then ask whether the upstream residual from before the downstream sample, aligned to the
  travel time, predicts the downstream residual better than the reverse. It will be stated and pushed before any
  outcome is joined, and run before the transport comparison.

- **Next deliverable:** the transport development comparison (design arms 2 to 6, H and D), with each operational
  arm's gain reported as a share of the hindsight-neighbour gain, under a statement pushed first. Owner: Claude
  (research sessions); by 31 January 2027, after the spill-feed log in #1011 is checked.
