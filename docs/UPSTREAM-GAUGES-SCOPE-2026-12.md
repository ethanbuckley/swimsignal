# Upstream gauges: what we already know, and a protocol for a rising-water notice

19 December 2026. This is a scoping record with a protocol written before any run. Nothing was fitted or scored for
it. Nothing on the site changes, and no switch changes.

The question: can a swimmer be told "Rising upstream at X, usually reaches here in about N hours", and what would we
need to show first?

## Short answer

Most river places have an EA gauge upstream. Six have real evidence that a rise takes three hours or more to arrive.
Three earlier tests have already shown where the idea is weak: past about three hours of delay, an upstream reading
stops adding anything. So the useful version is narrow. It is an observation at a few long rivers, judged on whether
it gives notice the spot's own gauge does not.

## Coverage at the 113 gauged places

The counts below come from the live `data/spots-lite.json` (19 Dec 2026, 13:30 UTC), joined to the October river-rises
scope (`RIVER-RISES-SCOPE-2026-10-gauges.csv` and `-upstream.csv`, PR #383). "Upstream" there means upstream along the
OS Open Rivers network within 50 km, and at least 0.5 km away.

| Group | Places | Gauges |
|---|---|---|
| All places with a gauge reading | 113 | |
| Lakes | 20 | |
| Rivers on a SEPA gauge (Scotland) | 8 | |
| Rivers on an EA gauge | 85 | 72 |
| ... whose gauge was in the October scope | 65 | 53 |
| ... with an EA level gauge upstream within 50 km | 47 | 37 |
| ... with one on the same river name | 45 | |
| ... with a measured arrival lag of 3 h or more over at least 5 rises | **6** | **4** |

The six places are:

- Coquet at Rothbury (1 place). Median lag 6.1 h over 12 rises.
- Ribble at Low Moor (2 places). Median lag 6.8 h over 13 rises.
- Eden at Great Corby (1 place). Median lag 4.4 h over 12 rises.
- Wharfe at Addingham (2 places, Bolton Abbey and Appletreewick). Median lag 3.0 h over 31 rises.

These lags come from one year of 15-minute readings, October 2025 to October 2026, at 25 sampled pairs
(`RIVER-RISES-SCOPE-2026-10.md`, "Arrival lags"). A fifth long pair, the Wye at Old Wye Bridge, Hereford, has no
place on that gauge today.

Two Thames pairs show long lags: Sutton Courtenay 28 h and Farmoor 16.6 h. They rest on one and two rises, so they
are not evidence. The per-pair lag table was not committed, so I cannot map the other 18 measured pairs to today's
places without rerunning the scope.

**Not covered:**

- 20 EA river places whose gauge joined the site after October 2026.
- All 8 SEPA places.
- Lakes. An upstream inflow gauge would be a different question.

**Inferred, not checked:** at Hambleden Lock, Temple Lock, Houghton and Barcombe, the October scope found no upstream
gauge although there are gauges upstream on the map. Their gauges probably snapped to a lock cut. So 47 is a lower
bound.

## What is already known (cite, do not repeat)

| Work | What it found | What it rules out |
|---|---|---|
| River rises #627 (`RIVER-RISES-SCOPE-2026-10.md`, results 6 Nov) | C1 and C2 (spot trend, upstream gauges, radar; chance of a rise in the next 3 h) failed the stated conditions. Not adopted. | Re-fitting a pooled 3-hour rise probability with upstream inputs, unchanged |
| River rises C3 (`RIVER-RISES-C3-2026-11.md`) | Radar plus the gauge's own base rate. The gain came mostly from one system (Yorkshire Ouse), about 0.02 forward-only, and was **gone at 3 h delay**. The shadow logger is running, read 8 Mar 2027. | Claiming upstream skill at the delays the site actually has |
| Arrival lags (same scope) | Median peak-to-peak lag 1.5 h. Median feed age about 0.5 h on one evening. Builds ran a median 5.9 h apart in the C3 fresh week (25 to 31 Oct). | A notice at most pairs: about an hour, less than the build gap |
| Galileo river chain (ProjectGalileo `research/early-notice/river_chain`, 18 Dec) | Wharfe, hourly, 10 gauges. Normalised level RMSE 0.061 local, 0.052 with one upstream gauge, 0.042 with two. The gain was 30.7% at 1 h of upstream delay, 6.9% at 3 h, none at 6 h. | Any lead beyond a few hours from gauges alone |
| National daily pairs (swimsignal branch `research/wharfe-validation-20261216`, `research/swimsignal-2026-12/upstream/`, commits 4fd578d7, 739cc9e0) | 179 CAMELS-GB pairs. A same-day upstream daily mean cut next-day RMSE by a median 4.8% (162 of 179 better). One day late, 0.5%. A second upstream gauge helped 85 of 100 fresh and 68 of 100 delayed. Wharfe pair: 31% at one day. | Daily means as a swimmer's notice: they do not establish travel time |
| Upstream delivery (register note on that branch, 18 Dec, f81304b8) | An EA bulk reader returned 10 of 10 on two snapshots. "Check delivery timestamps before a fresh trial." | A trial before delivery delay is measured |
| Neighbour test #1012 | No evidence that upstream water-quality results predict downstream ones | Extending this to pollution. It is about level only |
| River twin HY1 (`RIVER-TWIN-PHASE2-RESULTS-2026-12.md`) | One river. Beats persistence from 6 to 120 h, ties at 3 h, loses in steady water up to 24 h. | Expecting a short-lead gain from a rain-driven model |

Taken together:

- Data coverage is not the obstacle.
- Lead time is the obstacle: the arrival lag minus the feed delay minus the build gap.
- Any test must be at the site's real delay.

## The candidate feature (not built)

At a river place whose gauge has a named upstream gauge with a measured lag, the River level row gets one line when the
upstream gauge has just risen:

> Rising upstream at Addingham since 10:15. A rise there has usually reached this gauge in about 3 hours.

Rules it would keep:

- It is an observation. It is dated, and tagged as measured upstream, not as a forecast.
- It never says "safe". It never changes the pollution level or any colour.
- It appears only where the pair passed the test below. Other pairs show nothing.
- It is drawn from the build. Without a client-side fetch, the build gap limits it. Inferred: the feature is only worth
  building where the lag exceeds the usual feed age plus the usual build gap.

## Protocol UPSTREAM-1 (written 19 December 2026, before any data is fetched or scored)

**Pairs.** Each spot gauge on an EA river place, paired with the upstream gauge chosen by #627's frozen rule. That gauge
must be the nearest on the same river name, at least 3 km up, with at least a quarter of the catchment. The pair list
is frozen from `RIVER-RISES-SCOPE-2026-10-upstream.csv` before any history is read. The 6 places above are a reporting
subgroup only. They were picked on 2025-26 readings, so the test years must not include those.

**Data.** EA Hydrology 15-minute levels. Development runs October 2015 to September 2020. The held-out test runs
October 2020 to September 2024. #627 fetched from 20 November 2024, and the lag study used October 2025 onwards, so
these test years have not been read for this question at these pairs. Galileo's CAMELS daily flows to 2022 overlap in
time. They are a different quantity (daily discharge, not 15-minute level). Fetches follow the size-first rule: the
request count is stated before any fetch.

**Events.**

- A spot rise is the site's rule: more than 0.2 of the EA usual range within 3 h. At most one rise per 48 h.
- An upstream flag fires when the upstream gauge meets the same rule on its own usual range. The EA usual range is
  asked for this time.

**Delay.** The flag is seen at upstream time plus d. The primary d is the 90th percentile of feed age plus the median
build gap, both measured from the build logs before the run. The sensitivity is d = 3 h. If d cannot be measured from
existing logs, the run waits, and that is the blocker named.

**What each pair learns in development (frozen before the test).**

- N: the median flag-to-onset lag.
- Whether the pair is eligible: at least 8 development rises, and N minus d of at least 1 h.

**Comparator: persistence of the spot gauge.** At the same issue time, the spot gauge's own trend at the same delay d.
It flags when the spot gauge has already risen by 0.1 of its range in the last hour. That is what the page shows
today.

**Measures on held-out storms, eligible pairs pooled.**

1. **Extra notice.** For each spot rise, the time from the first available upstream flag to the first available
   persistence flag. If upstream never flagged, it counts as 0.
2. **Hit rate.** The share of spot rises with an upstream flag at least 1 h before the spot's onset.
3. **False alarms.** The share of upstream flags with no spot rise within N + 3 h.
4. **Lag honesty.** The share of hits whose realised lag falls within 0.5 N to 1.5 N.

**Bar, all four needed for a pair to show the line.**

- Median extra notice of at least 1 h, with the lower end of the 95% interval above 0. The interval comes from a
  bootstrap over rises, in blocks by storm.
- Hit rate of at least 50%.
- False alarms of 1 in 3 or fewer.
- Lag honesty of at least 60%.

Results pooled over pairs are also reported, with river-system blocks, but a pair shows the line only on its own pass.
Rises at managed reaches (locks, sluices and reservoir releases, listed before the run from EA metadata) are reported
apart. Pairs whose lags in development are mostly negative are dropped before the test.

**Read once.** The test years are scored once. A failed pair stays failed. A new rule needs a new statement and
prospective data (the shadow route).

## What would come first, in order

1. **Measure the real delay.** Use feed age at each build for the spot and upstream gauges, plus the gap between
   builds. The build already makes one latest-readings call. Logging two timestamps a gauge is the cheapest piece and
   settles whether any pair can clear N minus d of at least 1 h.
2. **Freeze the pair list and the managed-reach list.**
3. **Size the fetch.** 15-minute history for about 37 gauge pairs over nine years. The figure gets stated before
   running.
4. **Run development, freeze, then read the test once.**
5. **SEPA.** Scotland needs its own pair list from SEPA's station metadata. It is not covered by anything above.

Owner: research sessions. Nothing here needs a paid service. The step that might need Ethan is a client-side live fetch
in the page, if the build gap turns out to be the binding limit.
