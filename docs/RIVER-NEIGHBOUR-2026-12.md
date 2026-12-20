# RIVER-NEIGHBOUR: do earlier upstream river results add information? (December 2026)

**Status:** statement pushed at `13e2ad3` before any E. coli result was joined to a feature; run once the same
day, result below the line (C1 fails). Development evidence on seen rows. Internal research only: nothing live, public or issued changes, and no switch is added.

## The question

SwimSignal's biggest known gap is days with no river sample. On most river days nobody has tested the water at
the place a swimmer cares about. Sometimes another point on the same river was sampled a few days earlier.

**Question:** does an E. coli result from a connected *upstream* river point, sampled 3 to 14 days before the
target day, improve a prediction of the target point's result beyond what the point's own history, its own last
result, recent rain and the season already give?

Two controls ask whether any gain is specific to the river:

- the same feature from a nearby point that is **not** connected along the river (within 20 km in a straight line);
- the same feature from a connected **downstream** point.

This is a test of added predictive information at a lag that a forecast could use. It is not a test of whether
pollution travels downstream. Most water between connected points here arrives within a day (median travel
time 10.8 hours, [V4-OBSERVED-SPILLS](V4-OBSERVED-SPILLS-2026-12.md)), so a result 3 or more days old mostly
carries a river-wide state (recent wet weather, a long spill, low flow), not the same water.

## What already exists, and how this differs

| Work | What it found | Overlap |
|---|---|---|
| [V4-OBSERVED-SPILLS](V4-OBSERVED-SPILLS-2026-12.md), H1 and H2 ([#1012](https://github.com/ethanbuckley/swimsignal/pull/1012)) | Same-day deviations correlate more at connected than at unconnected points, +0.140 (+0.080 to +0.192). Upstream-earlier minus downstream-earlier, +0.028 (−0.127 to +0.115), failed; the caveat says a raw direction test is confounded, so the operational neighbour arm (arm 7) is "not yet tested" | Uses the same pair rules. That work asked about direction on raw deviations; this one asks about added information against a matched model |
| [V4-TRANSPORT-DESIGN](V4-TRANSPORT-DESIGN-2026-12.md), arm 7 | Planned: upstream results *published by issue time*, decided by Galileo's residual lag test on an operational model's residuals and a measured EA publication delay | **Not run here.** That test needs the operational model with spill features (arm O or PO) and is owned by the river work. This experiment is simpler: a matched baseline without spills, and lags fixed in advance rather than a measured publication delay. A pass here would not settle arm 7; a fail would lower its priority |
| [NOISE-CEILING](NOISE-CEILING-2026-12.md) ([#1013](https://github.com/ethanbuckley/swimsignal/pull/1013)) | Same-day neighbours add about +0.06 in hindsight | Lag 0 is reported here only as the same hindsight reference |
| [UPSTREAM-GAUGES-SCOPE](UPSTREAM-GAUGES-SCOPE-2026-12.md) (UPSTREAM-1, #1057) | River-level gauges upstream | No overlap: level gauges, not water quality results |
| [RIVER-UNSEEN](RIVER-UNSEEN-PROTOCOL-2026-11.md) | Fetched the same summer F6 rows for an unseen-place test | Same source and purpose filter; its staged `samples.parquet` is not read |

## Sealed sets: what is not touched

- RIVER-UNSEEN's `samples.parquet` and its odd-winter reserve: not read. Rows here come from a separate fetch of
  May to September only.
- RIVER-WINTER's 1,028 sealed odd-winter rows at points with no overflow: no October to April row is fetched.
  The reader stops if one reaches it (a test checks this).
- The bench's held-out bathing-water rows (rivers 2021-22 at 2 sites; unread lakes 2012-22): this fetch asks
  only for sampling point type F6 (rivers). Bathing waters are not F6.
- The 2027 primary evaluation and all frozen windows: no 2027 row exists or is used.

**Every row used here was read before.** The May to September F6 rows for 2012 to 2026 were read by RIVER-UNSEEN
(held-out 2012-22, development 2023-26) and by v3 (held-back half). This is development evidence.

**Disclosure:** while checking the fetch, a probe printed 3 E. coli results from 2024 summer rows. Nothing else
about outcomes has been seen. The points, pairs, gauges and counts steps read only point names, positions,
dates, purposes and materials.

## Data

- **River samples:** Environment Agency Water Quality Archive, determinand 2348 (E. coli), sampling point type F6,
  1 May to 30 September of each year 2012 to 2026. 26 requests, all HTTP 200, 47,304 rows, 19.3 MB, every
  request in a ledger with its hash (`scripts/river_neighbour/fetch.py`; caps 60 requests and 80 MB, 4 s apart).
  2020 has only 13 rows.
- **Kept rows:** material starting "RIVER" and RIVER-UNSEEN's six planned purposes, word for word (statutory
  directive monitoring, GQA and RE, UK government policy, national agency policy, and the two planned
  investigation purposes). Reactive purposes, such as "statutory failures (follow ups)", are dropped.
  734 points and 29,316 point-days.
- **Target:** the point-day mean of log10(E. coli per 100 ml), with results below 1 set to 1 and "<" or ">"
  removed (the number is kept as it stands).
- **River network and placement:** the project's own `river_network.pkl` (sha256 `fc66101d…`, the hash in the
  build ledger), with V4's placement and upstream search, unchanged.
- **Pairs:** V4's rules, unchanged. Connected: one point upstream of the other within 60 km along the river.
  Unconnected: not connected, within 20 km in a straight line. 681 of 734 points placed; 1,469 upstream
  relations; 11,638 ordered unconnected pairs. 674 points have at least one partner (26,807 point-days).
- **Rain:** EA Hydrology API daily rainfall totals at the nearest gauge within 15 km of each point (186 gauges;
  2 return empty files). 257 requests, all HTTP 200. A first call also fetched second and third gauges until its
  150 MB cap stopped it; those files are not read. Rain over the 7 days before the target day is complete for
  92.2% of point-days.
- Licences: Open Government Licence v3.0 for both EA sources.

## Availability window

A partner result is **available** for target day *t* if the partner was sampled on a day in [*t* − 14, *t* − 3].
If several partners qualify, the latest sampling day is used, ties going to the nearest partner (along the
river for connected, in a straight line for unconnected).

The 3-day lag assumes a result could be had within 3 days of sampling. The archive's real publication delay is
not measured here and is probably longer; lag 7 is reported to show how much depends on that. Lags 0 and 1 are
reported only as references (lag 0, the same day, is hindsight).

The same lag applies to the point's own last result, so the baseline gets no fresher information than the arms.

## The matched baseline and the arms

Every arm is an ordinary least squares regression fitted on the same rows with the same features as the
baseline, plus one feature.

**Baseline B:**

- own history: the mean of the point's results on all days at least 3 days earlier (all earlier years), shrunk
  toward the training mean with weight 10 (as ml-combined-v2 does);
- own last result: the latest own result in [*t* − 14, *t* − 3], as a deviation from that history, with a
  missing flag;
- rain: log(1 + total) for day *t* − 1, days *t* − 2 to *t* − 3, and days *t* − 4 to *t* − 7;
- season: sine and cosine of the day of the year.

**Arms (each is B plus one feature and its missing flag, filled with 0 when missing):**

| Arm | Feature |
|---|---|
| U (primary) | upstream partner's result on its day, minus that partner's mean on strictly earlier days |
| X (control) | the same, from the nearest-day unconnected partner |
| D (control) | the same, from a downstream partner |
| Ur, Dr (reported) | upstream or downstream partner's result minus B's out-of-fold prediction for that partner-day |

There is no residual arm for unconnected partners: an unconnected partner can sit in another fold, and its
out-of-fold prediction would then come from a model fitted on the target's fold.

**B is not the production model.** It has no spill, flow or overflow features. A gain over B may shrink against
the production model, which already carries some river-wide state.

## Holdouts and leakage safeguards

- **River-system folds.** Points joined by any connected pair form one river system (union over connected pairs).
  229 systems; 222 contain analysis points, the largest holding 6.8% of rows. Whole systems go to 5 folds
  (seeded random order, each system to the fold with fewest rows). A point and its upstream partners are always
  in the same fold, so no model sees the target's own river in training.
- **Why not V4's cluster rule.** V4 joined connected pairs and unconnected pairs within 20 km. On these rows that
  put 64% of rows into one South West cluster, which cannot make 5 balanced folds. This was decided from
  counts of rows by date, before any result was joined.
- **Intervals** come from 2,000 resamples of (50 km square, year) blocks, seed 20261220: nearby rivers share
  weather, so a square is the unit, and each season is resampled whole. 53 squares hold analysis points.
- **Time.** Every feature uses only days before the target: own history at least 3 days before, partner days
  in the window, a partner's usual level from strictly earlier days, and rain from earlier days.
- **Rows without complete rain** are dropped for every arm alike.
- **One known second-order leak, in Ur and Dr only.** The partner's out-of-fold prediction in fold *g* comes from
  coefficients fitted on the other folds, including the test fold. This touches coefficients, not the target's
  own result. It is why the primary is U, which has no such step.
- **Rain date convention.** The gauge's daily total is labelled with a 09:00 time. If that marks the start of the
  24 hours, day *t* − 1's total runs to 09:00 on day *t* and can overlap a sample taken before 09:00. The same
  rain enters every arm, so it cannot favour one arm.

## Metrics and decision rules

Mean squared error of log10 E. coli, out of fold.

- **Primary population, P_up:** rows with an available upstream partner (lag 3).
- **C1, adds information:** U minus B on P_up has an upper 95% limit below 0.
- **C2, practical size:** U reduces B's mean squared error on P_up by at least 1%.
- **C3, specific to the river:** on rows with both an upstream and an unconnected partner, U minus X has an upper
  95% limit below 0.

Reported, with no decision attached: Ur − B; X − B on rows with an unconnected partner; U − D and Ur − Dr on rows
with both an upstream and a downstream partner; U − B on every row at points that have any upstream partner
(the cost of missing partners included); the mean within-point difference in Spearman correlation (points with
15 or more rows); and all of these at lags 0, 1 and 7.

## Minimum data, and the sizes found by date

The run stops before scoring if fewer than 300 rows or 8 river systems have an available upstream partner.

Counted by date only (no result read):

| | Rows | River systems |
|---|---|---|
| Point-days at analysis points | 26,807 | 222 |
| With an upstream partner (lag 3) | 9,279 (8,242 with complete rain) | 100 |
| With a downstream partner | 11,321 | 96 |
| With an unconnected partner | 22,169 | 200 |
| With upstream and unconnected | 7,821 | |
| With upstream and downstream | 4,838 | |

## Limits

- Seen rows: a pass is development evidence, not confirmation.
- Most rows come from planned monitoring and investigations, often sampled in programmes along a river. A partner
  sampled a few days earlier may belong to the same visit plan, which says something about why the river was
  being sampled.
- The archive's publication delay is unknown; lag 3 may be optimistic.
- B leaves out spills and flow. A gain over B is an upper bound on what the feature could add to the production
  model.
- The residual arms carry the coefficient leak noted above.
- One rain gauge per point; gauge records include values marked "Suspect" by the EA, kept as published.

## What each outcome leads to

- **C1, C2 and C3 all pass:** build the upstream feature into a candidate under the V4 transport design (arm 7),
  measure the archive's publication delay from logged fetches, and test against the production model on a frozen
  backtest. No public change without that.
- **C1 passes but not C3:** nearby rivers carry shared weather or regional state, not river-specific information.
  Record it; the next step is a regional-state feature, not a river-network one.
- **C1 fails:** an earlier upstream result adds nothing useful at a usable lag beyond own history and rain.
  Record it as a negative result and lower arm 7's priority; the residual lag test in V4 can still run.
- **Stopped for size:** record the counts.

## Reproduce

```bash
W=<scratch dir>; export DIPCAST_ROOT=$W/root DIPCAST_STATE=$W/state
python scripts/river_neighbour/fetch.py $W/wq
python scripts/river_neighbour/rn.py points $W/wq $W/out
python scripts/river_neighbour/rn.py pairs $W/out <river_network.pkl>
python scripts/river_neighbour/rn.py gauges $W/out
python scripts/river_neighbour/rn.py counts $W/wq $W/out
python scripts/river_neighbour/rn.py run $W/wq $W/out $W/result.json
```

`run` refuses unless this file and `rn.py` are committed and unchanged. It records the commit, input hashes and
counts with the result.

---

## Result

Run once on 20 December 2026 at commit `13e2ad3` (this statement and `rn.py` as pushed). Full output:
[result-2026-12-20.json](river-neighbour/result-2026-12-20.json), with input hashes. The project's inputs
(`lakes.parquet`, `network_fixes.csv`, `river_network.pkl`) had the same sha256 before and after.

24,709 point-days had complete rain (2,098 dropped for every arm alike), at 221 river systems.

**Reading as stated: C1 fails, C2 fails, C3 fails.** An upstream result from 3 to 14 days earlier adds no
measurable information beyond the point's own history, its own last result, rain and season.

Mean squared error of log10 E. coli, out of fold. Baseline B's error on P_up is 0.281, so 1% is 0.0028.

| Comparison (lag 3) | Rows | River systems | Difference | 95% interval |
|---|---|---|---|---|
| U − B, primary (P_up) | 8,065 | 92 | −0.00005 | −0.00025 to +0.00016 |
| Ur − B (P_up) | 8,065 | 92 | −0.00009 | −0.00069 to +0.00050 |
| X − B (rows with an unconnected partner) | 19,980 | 198 | −0.00025 | −0.00056 to +0.00005 |
| U − X (rows with both) | 6,703 | 82 | +0.00020 | −0.00026 to +0.00068 |
| U − D (rows with upstream and downstream) | 4,106 | 44 | −0.00030 | −0.00103 to +0.00043 |
| U − B at every row of points with any upstream partner | 12,008 | 92 | −0.00001 | −0.00016 to +0.00012 |

The whole interval for U − B lies within −0.00025 to +0.00016, under 0.1% of B's error either way. A gain as large as the 1% stated
in advance is excluded. Within points, the Spearman correlation with the result changed by −0.001 on average
(165 points).

**Other lags (reported only):**

| Lag | U − B on P_up | 95% interval | Rows |
|---|---|---|---|
| 0, same day (hindsight) | −0.032 (11% of B's 0.295) | −0.041 to −0.024 | 8,595 |
| 1 | −0.00003 | −0.00024 to +0.00019 | 8,097 |
| 7 | +0.00001 | −0.00035 to +0.00036 | 7,020 |

At lag 0 the same machinery finds a large gain, and connected partners beat unconnected ones (U − X −0.015,
−0.023 to −0.008). So the method can detect a neighbour signal when one is there. The signal is in same-day
samples, which a forecast cannot have in time.

**Checked after the run (not a rule; on the same rows):**

- **How old the upstream samples are.** At lag 3, the upstream sample was a median of 7 days older than the
  target (10% at 4 days or less, 90% at 10 days or less). At lag 1, only 203 rows had an upstream sample from the
  day before. Planned sampling visits a river on the same day or about a week apart. So these rows mostly ask
  whether a week-old upstream result helps; they say little about a 1 or 2 day old result.
- **The fitted weight is close to 0.** The correlation between the upstream deviation and B's out-of-fold error
  was −0.007 at lag 3 and −0.010 at lag 1, and stayed within ±0.04 in every gap band checked (3 to 4, 5 to 8 and
  9 to 14 days). This is consistent with no information, not a feature that failed to load: 8,065 rows had the
  feature present.

**What this does and does not show.**

- It shows that a result from a connected upstream point, sampled about a week earlier, does not improve a
  prediction of the river point's E. coli once its own history, its last result and recent rain are known.
- It does not show that a 1 or 2 day old upstream result is useless: the archive has too few such rows (203) to
  say.
- It does not test transport, and it does not settle V4's arm 7, which needs results published by issue time
  and the operational model with spills.
- Seen rows: development evidence.

**What happens next (from the outcomes stated above, "C1 fails"):** record the negative result and lower the
priority of an upstream-results feature built from archive samples. The archive's sampling pattern, not only
the result, limits this route: few upstream samples are 1 or 2 days old. V4's residual lag test can still run
under its own statement. A same-day or next-day upstream result would need a sampling source that reports
faster than the archive, such as a partner's own programme; that is a data question for Ethan, not a model
question. Nothing live changes.

## Decision on #1066 (20 December 2026, Ethan)

Kept as **development evidence**, scoped as follows.

- **What it supports:** on these seen rows, an upstream sample taken 3 to 14 days earlier, typically about 7 days
  earlier, did not help.
- **Not to be generalised to 1 or 2 day old samples.** The lag 1 row in the table above means "at least 1 day
  old". The rows it uses are still mostly a week old: only 203 had an upstream sample from the day before.
- **No claim of an operational same-day benefit.** The 11% at lag 0 is hindsight. Whether any upstream result
  could reach a forecast in time is unknown until publication latency is measured. That cuts both ways: this
  record does not say same-day results arrive too late either.
- The outcome rule stated above ("lower arm 7's priority") applies only to upstream features built from
  week-old archive samples. It does not decide V4's arm 7.

## Bounded future design: if a partner offers timely samples

Written for the record only. Nobody is contacted and nothing is bought or built from this section. It applies
only if a partner offers river samples through Ethan, unprompted. Each phase needs Ethan's go-ahead.

**Question.** Does an upstream result *published* no more than 2 days before issue time improve the downstream
point's prediction beyond the production model?

**What the offer would need (data contract):**

- point id and position;
- sampling time;
- result and method;
- the time each result was published or sent;
- a licence that allows research use.

If publication times are not supplied, we log the time each result is received and use that instead.

**Phase 1: latency and counts. No outcome is read.**

- From the logged receipt or publication times, measure the delay from sampling to availability.
- Count usable pairs: a partner point connected upstream (within 60 km along the river, the rules above) of a
  point with its own results, where the partner result is available by issue time and sampled within 2 days.
- **Gate:** at least 300 such pairs across at least 8 river systems. Below that, report the counts and stop.

**Phase 2: test.** Only after a statement is pushed, and before any result is joined.

- **Availability:** the feature uses a result only if its logged availability time is at or before issue time.
  It never uses the sampling time plus an assumed delay.
- **Comparators:** the production model's logged prediction, and baseline B from this record.
- **Arms and controls:** the upstream arm (U), with unconnected (X) and downstream (D) controls.
- **Holdouts and intervals:** river-system folds or a time-forward split, and (50 km square, year) intervals.
  The margin is fixed in the new statement and is not tuned on this record's rows.
- **Prospective evidence:** a shadow log with issue-time inputs, a versioned log of its own, and a logged
  comparator and fallback.

**Excluded:**

- the 2027 primary evaluation and other sealed sets: no rows or outcomes from them;
- public wording;
- any claim about water safety or transport;
- any new scheduler, Worker, cost or account without Ethan's say.

**Blocker:** the design needs a partner offer and its licence. Both are Ethan's call.
