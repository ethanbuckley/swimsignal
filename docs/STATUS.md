# SwimSignal and Galileo: status

Last updated 19 Dec 2026, evening. One page, kept current. Detail lives in the linked records and in
[the recovery register](RESEARCH-RECOVERY-2026-10.md); this page only points.

Place pages render from `src/dipcast/site/preview/` (the "preview" name is historical). A change is
live only once it shows there on swimsignal.co.uk.

## 1. Live

Switches on (all since 15 Dec 2026, "All ready ones"):

| Switch | What swimmers see | Record |
|---|---|---|
| `DIPCAST_LIVE_STATUS` | Spill chance uses each overflow's live status | LIVE-FORECAST-2026-12.md s.8 |
| `DIPCAST_OWN_RECORD` | Per-overflow record offsets (Severn Trent, Southern, Yorkshire) | OWN-RECORD-2026-12-switch.md, #965 |
| `DIPCAST_BEACH_WINTER_WORD` | Winter rain word on beach pages | BEACH-WINTER-STATEMENT-2026-12.md, #984 |
| `DIPCAST_RIVER_LEVEL_AHEAD=a` | River level days 1-3 at gauged river places | RIVER-LEVEL-AHEAD-2026-12.md, #991 |
| `DIPCAST_SEA_TEMP_AHEAD` | Sea temperature today + 2 days | SEA-TEMP-LEADS-2026-12.md, #972 |
| `DIPCAST_LAKE_SAT`, `_SATVIEW` | Dated Landsat reading and Sentinel-2 picture on lakes | #980, #986 |

Shipped 18-19 Dec:
- #1042, #1043 (18 Dec): measured river rises and falls, observation window, gauge freshness,
  stale-gauge dates, different-watercourse caveat, auto-expiry of river trends.
- #1044 (19 Dec): river level days 1-3 now drawn on live place pages. The switch had been on since
  15 Dec but only the classic page drew it. Checked live on the Ilkley Sunday tab. Rows logged as
  `production` from 15 Dec until this merge were never shown; treat them as shadow.
- #1046 (19 Dec): river level chart (24 h / 48 h / 7 days, default 48 h), EA usual range labelled as
  the EA's with unpublished years, forecast as day-wide bars with its real issue time, warning when
  readings since issue differ from day 1 by more than 0.12 m, touch and keyboard inspection.
  Same-build check: header and chart end agree at Ilkley (0.87 m, 18:00) and Aboyne (1.08 m, 18:30).

## 2. Built, switched off or not yet merged

Switches off:
- `DIPCAST_WAVES_AHEAD`: needs the Mac job's waves step.
- `DIPCAST_REGIONAL_ROUTING`: waits for the shadow read on or after 26 Dec 2026.
- `DIPCAST_BEACH_RAIN_WORD`: needs Ethan's wording and the delay read by 11 Jan 2027.
- `DIPCAST_RIVER_WINTER_DAYS`: development evidence only. Keep off.
- `DIPCAST_NI_PREDICTIONS`: waits on DAERA reuse terms.
- `DIPCAST_PUSH_SUITS`, `_EMBED_COUNT`, `_PUSH_CLEARS`: each needs a Worker deployed first.

Open PRs:
- Approved, merging in order: #1045 rain tile, #1047 storm replay, #1048 this page, #1049 upstream scope.
- #1050 swimmer mark (approved design, teal #0f5a61): icons and share card. Merge after the redesign
  PR #1051 (owned by the redesign session), then run the header swap script.
- #1052 rain norm check, #1053 six-next audit, #1054 flagship storm replay, #1055 restored offline
  tools, #1056 ERA5-Land importer, #1057 UPSTREAM-1 development. Branch `site/rain-week-compare-20261219`
  waits for #1045.
- Forecast follow-up (in progress): suppress days 1-3 at 7 gauges, hide expired forecasts.

## 3. Validated (passed a frozen test on data that played no part in choosing it)

- River level ahead days 1-3, 44 gauges, Feb 2025 to Nov 2026. Day 4 failed.
- Live overflow status, own-record offsets, beach winter word, sea temp days 1-2, today's waves.
- Scotland 2021 backtest (lead 0), unseen 2022 spill backtest, lake E. coli range (2012-22).

## 4. Experimental (development evidence on seen data)

Galileo (private ProjectGalileo, `research/galileo-peak-notice-20261217`, 530d988):
- P2 high-flow point model: on 179 gauges, forecast-high error 13.79 to 12.62 m3/s, extremes 42.77
  to 37.34. Frozen on the later five gauges (2022-25): pooled 20.40 to 15.29 and 33.16 to 25.54,
  better at 4 of 5 (Frome worse).
- "Could reach" upper figure on P2 (U2): reaches 82.0% of extremes (179 gauges) and 94.5% (later 5),
  crossed on about 9% of forecast-high days against a nominal 5%. A shown pair needs a rule keeping
  the upper figure at or above the point.
- Rain norm check (#1052): weekly drier/same/wetter class from the model archive agrees with EA gauges
  0.731 of the time (63 places, 9,683 weeks). Supports a word dated "2023 to 2025", not "usual".
- UPSTREAM-1 development (#1057): 2 of 12 eligible pairs pass all bars at a 1.5 h delay (Wharfe at
  Addingham, 3.5 h notice; Coquet at Rothbury, 3.75 h). Only Wharfe passes at 3 h. Frozen candidate
  hashed; held-out years 2020-24 untouched.
- Weather spread S1 (Wharfe, 12 days only): error rises with spread at 48 h but the interval includes
  no effect. Needs about 60 days.
- Shadow logs running: river level ahead (all leads, about 165 rows a day since 15 Dec), Wharfe twin,
  lake satellite 2027, algae weather, ML-combined v2-live (2027).

## 5. Failed, and why (kept)

- JEPA and pretraining: no consistent paired gain over simple models.
- Lake temperature L2, L3, L4-sat: none beat the base route; archived.
- ML-combined v3: fails day order (C3); archived.
- Coast plume C4: AUC +0.003, interval over zero.
- River rises C3: not shown better than base rate.
- River level ahead day 4: fails on bands.
- P1 single bias shift on forecast-high days: helped typical high days, worsened extremes.
- Three-member rain ensemble range: contained gauge rain 67-69% of days against a 40-60% bar. No range shown.

## 6. Running now

- Rebase of #1045 onto main; forecast suppression and expiry PR.
- Galileo receipts for 19 Dec: no EA "Good" value yet. Provisional check on unchecked data: Frome
  6.96 forecast vs 9.81 m3/s, Avon 15.7 vs 42.2; Wye no readings. Three receipts are not a sample.
- Nothing scheduled. No collector or Worker running from this work.

## 7. Needs Ethan

- Connection: about 3.4 GB was downloaded on 19 Dec; the Mac showed a phone-hotspot address
  (172.20.10.x) during part of it. Check mobile data use. Large fetches paused until confirmed.
- CDS account and ERA5-Land licence for the 1991-2020 rain norm (steps in #1056).
- Upstream: rise window for the held-out test (3 h as frozen, or the site's 6 h); approve the push
  Worker gauge cache (`npx wrangler deploy` by Ethan) for fresher readings.
- Weather spread: approve about 5 GB on home broadband for S1 with about 60 days, or supply the
  earlier cloud session's `engine-arm-replay/v1` outputs (in a claude.ai Project's files, not
  reachable from here).
- `gauge_levels.json` between builds: apply `actions/patches/site-yml-gauge-levels-state.patch`.
- Wording: Aboyne reads "High, rising" at 1.08 m inside SEPA's usual range 0.39-1.34 m (top 40% of the
  range counts as high). Correct by the rules, may read as a contradiction.
- Link the storm replay from the Research page and Wharfe place pages; CI step for `research/` tests.

## 8. Next

- Finish the approved merges and check the live site after each.
- Forecast follow-up PR; dated rain-week word after #1045.
- UPSTREAM-1 held-out test once the rise window is settled.
- P2 prospective log beside the persistence receipts.
