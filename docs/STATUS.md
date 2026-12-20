# SwimSignal and Galileo: status

Last updated 20 Dec 2026 (afternoon): #1062 live, ERA5-Land norm checked, UPSTREAM-1 held-out read. One page, kept current.
Detail lives in the linked records and in [the recovery register](RESEARCH-RECOVERY-2026-10.md); this
page only points.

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

No switch changed in this batch.

Shipped 18-20 Dec (each checked on swimsignal.co.uk after its build):
- #1042, #1043 (18 Dec): measured river rises and falls, observation window, gauge freshness,
  stale-gauge dates, different-watercourse caveat, auto-expiry of river trends.
- #1044 (19 Dec): river level days 1-3 drawn on live place pages. The switch had been on since
  15 Dec but only the classic page drew it. Rows logged as `production` from 15 Dec until this merge
  were never shown; treat them as shadow.
- #1046 (19 Dec): river level chart (24 h / 48 h / 7 days, default 48 h), EA usual range labelled as
  the EA's with unpublished years, forecast as day-wide bars with its real issue time, warning when
  readings since issue differ from day 1 by more than 0.12 m. Same-build check: header and chart end
  agree at Ilkley (0.87 m, 18:00) and Aboyne (1.08 m, 18:30). `river.js` was left out of the build's
  file list; #1045 fixed it. Live from 19 Dec 19:00.
- #1045 (19 Dec): rain day by day tile. Past rain is Open-Meteo model output, labelled "estimated".
- #1047 (19 Dec): Research Lab exhibit 11, a storm on the Wharfe (`/lab/storm/`). A replay of
  records, labelled "Not a live forecast". Quotes 79% inside the range this storm and 27-36% over
  21 months.
- #1048, #1049 (19 Dec): this page; upstream gauge scope and protocol UPSTREAM-1.
- #1058 (20 Dec, 597b3cf3): no day 1-3 forecast at the seven gauges that did worse than persistence (Avon at
  Salisbury, East Mills and Bathford, Stour at Lamarsh, Teme at Ludlow, Tone at Taunton, Derwent at
  Yorkshire Bridge). Logging continues there; readings and chart stay. A forecast day is dropped once
  that UK day has started or once it is over 30 h old. A later day's tab names the day.
- #1060 (20 Dec, 3c6361fc): rain tile says whether the last 7 days were drier, about the same or wetter than the
  same weeks in 2023 to 2025 (25th to 75th percentile), at 79 places in 57 squares that hold all three
  years. Never says "usual".
- #1062 (20 Dec, f7941b66): the week word no longer drops when the rain was fetched before midnight
  UTC. Checked on the 02:05 UTC build: 76 places carry it; Wharfe at Cromwheel, Ilkley reads "About the
  same as this week in 2023 to 2025" (25.6 mm; 12.7 to 45.2 mm).

Console note: the in-app browser logs "An unknown error occurred when fetching the script" on every
page. That is its own service-worker limit: headless Chrome registers `sw.js` on the live site
without error (20 Dec). Not a site fault.

## 2. Built, not live

Switches off:
- `DIPCAST_WAVES_AHEAD`: needs the Mac job's waves step.
- `DIPCAST_REGIONAL_ROUTING`: waits for the shadow read on or after 26 Dec 2026.
- `DIPCAST_BEACH_RAIN_WORD`: needs Ethan's wording and the delay read by 11 Jan 2027.
- `DIPCAST_RIVER_WINTER_DAYS`: development evidence only. Keep off.
- `DIPCAST_NI_PREDICTIONS`: waits on DAERA reuse terms.
- `DIPCAST_PUSH_SUITS`, `_EMBED_COUNT`, `_PUSH_CLEARS`: each needs a Worker deployed first.

Open draft PRs, rebased on main 20 Dec; none merged in this batch:
- #1050 swimmer mark (approved, teal #0f5a61). Merge after the redesign #1051 (its own session),
  then run `assets/brand/swimmer-2026-12/swap_header_mark.py`. Needs one `docs/DESIGN.md` rebase then
  (every PR here adds a section at the file's end).
- #1052 rain norm check and ensemble range costing (research record).
- #1053 six-next audit and its December checkpoint in the register.
- #1054 flagship storm replay (river strip, rain slider, layers with sources, phone sheet).
- #1055 restored offline checks: sample time, Wharfe timing probe, interval calibration.
- #1056 ERA5-Land point importer, the 1991-2020 norm check and its result (research only; see section 4).
- #1057 UPSTREAM-1 development read, frozen candidate and the held-out result (failed; see section 5).

## 3. Validated (passed a frozen test on data that played no part in choosing it)

- River level ahead days 1-3, 44 gauges, Feb 2025 to Nov 2026. Day 4 failed.
- Live overflow status, own-record offsets, beach winter word, sea temp days 1-2, today's waves.
- Scotland 2021 backtest (lead 0), unseen 2022 spill backtest, lake E. coli range (2012-22).

## 4. Results this batch against their baselines (development on seen data unless stated)

| Check | Candidate | Baseline | Verdict |
|---|---|---|---|
| P2 point model, forecast-high days, 179 gauges | MAE 12.62 m3/s; extremes 37.34 | Base 13.79; 42.77 | Better (development) |
| P2 frozen, later 5 gauges 2022-25 | MAE 15.29; extremes 25.54 | Base 20.40; 33.16 | Better at 4 of 5 (Frome worse) |
| "Could reach" U2 upper figure | Reaches 82.0% of extremes (179), 94.5% (later 5) | Point 45.8% | Meets bar; crossed on ~9% of days vs nominal 5% |
| P1 single bias shift | Typical high MAE 13.60; extremes 44.83 | 13.79; 42.76 | Fails on extremes |
| UPSTREAM-1, 1.5 h delay, held-out Oct 2020 to Sep 2024 (read once 20 Dec) | Wharfe 3.5 h notice, 91% hits, false alarms 0.37; Coquet 4.12 h, 85%, 0.41 | False alarms 0.33 or less | Fails, both pairs on false alarms only; closed |
| ERA5-Land 1991-2020 weekly norm vs EA gauges (N2), 2021-25 | Agreement 0.736 (0.727 to 0.744), 68 gauges, 19,641 weeks; wetter/drier right 0.735/0.766 | 0.70, each year 0.60 | Passes |
| Live estimate vs ERA5-Land (N1), 25 Nov to 12 Dec 2026 | Live 1.35x ERA5-Land pooled; same class 0.735 | Ratio 0.90-1.10, class 0.80 | Fails; no "usual" wording |
| S1 weather spread vs Wharfe twin error (1 GB cap, 12 days) | 48 h error ratio 3.03 | 1 (no link) | Not met: interval 0.89-7.09 |
| Three-member rain ensemble range | Holds gauge rain 67-69% of days | Bar 40-60% | Fails; no range shown |
| Weekly rain word from model archive | Agrees with EA gauges 0.731 (63 places, 9,683 weeks) | Chance | Supports a dated word only |
| River forecast warning threshold (15-19 Dec) | 2x gauge error fires on 35.8% | 0.12 m fires on 34.6% | Keep 0.12 m; reread after 4 more weeks |
| Tadcaster rain sensitivity (CAMELS-GB, test 2014-22) | Past 24 h rain: RMSE 16.12 at 24 h | No rain 18.41 | Small gain, shrinks by 48 h |

Shadow logs running: river level ahead (all leads, about 165 rows a day since 15 Dec), Wharfe twin,
lake satellite 2027, algae weather, ML-combined v2-live (2027).

## 5. Failed, and why (kept)

- JEPA and pretraining: no consistent paired gain over simple models.
- Lake temperature L2, L3, L4-sat: none beat the base route; archived.
- ML-combined v3: fails day order (C3); archived.
- Coast plume C4: AUC +0.003, interval over zero.
- River rises C3: not shown better than base rate.
- UPSTREAM-1 (upstream gauge's rise as a flag): held-out false alarms 0.37 and 0.41 against a 0.33 bar,
  though notice (3.5 to 4.1 h) and hits (85 to 91%) held up. Record `docs/UPSTREAM-1-TEST-2026-12.md` (#1057).
- River level ahead day 4: fails on bands.
- P1 single bias shift: helped typical high days, worsened extremes.
- Three-member rain ensemble range: too wide (see table).

## 6. Where the work is saved

- Public repo: everything above with a PR number.
- ProjectGalileo (private), branch `research/galileo-peak-notice-20261217` at 6124f4f: P1, U, U2,
  P2, S1, and (20 Dec) the 16 Dec Tadcaster rain check and the four-model ensemble scorer with tests,
  which had been only on this Mac.
- ProjectGalileo draft PR #25: the six-next research checkpoint of 17-18 Dec (555 files).
- Nothing scheduled and no collector or Worker running from this batch.

## 7. Blocked, and on whom

- `engine-arm-replay/v1` outputs: in a claude.ai Project's files, not reachable from here. The two
  offline weather checks on them wait until Ethan copies them in.
- S1 with about 60 days needs about 5 GB of downloads (Ethan: home broadband, not the phone hotspot).
- ERA5-Land "usual" wording: the norm itself checks out against gauges, but the live figure does not
  match it (N1). Options for Ethan: a line about ERA5-Land's own week (about 6 days behind), or wait for a
  winter of live weeks and re-read N1 as a new check.
- Fresher gauge readings via the push Worker cache: `npx wrangler deploy` by Ethan.
- `gauge_levels.json` between builds: apply `actions/patches/site-yml-gauge-levels-state.patch`
  (this token cannot edit workflows). Until then each build refetches the week.
- Galileo receipts for 19 Dec: no EA "Good" data yet (lags weeks).

## 8. Open wording questions (Ethan)

- Aboyne reads "High, rising" at 1.08 m inside SEPA's usual range 0.39-1.34 m. Correct by the rules
  (top 40% of the range is high), may read as a contradiction.
- Link the storm replay from the Research page and Wharfe place pages.
