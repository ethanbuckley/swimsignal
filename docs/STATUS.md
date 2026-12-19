# SwimSignal and Galileo: status

Last updated 19 Dec 2026. One page, kept current. Detail lives in the linked records and in
[the recovery register](RESEARCH-RECOVERY-2026-10.md); this page only points.

Sources checked for this version: `switches.toml` on main at 2ace0b93, the register, `gh pr list`,
the local research checkouts under `~/Documents/ChatGPT/Project Stealth/`.

## 1. Live

Place pages render from `src/dipcast/site/preview/` (the "preview" name is historical). A change is
live only once it shows there on swimsignal.co.uk.

Switches on (all since 15 Dec 2026, "All ready ones"):

| Switch | What swimmers see | Record |
|---|---|---|
| `DIPCAST_LIVE_STATUS` | Spill chance uses each overflow's live status | LIVE-FORECAST-2026-12.md s.8 |
| `DIPCAST_OWN_RECORD` | Per-overflow record offsets (Severn Trent, Southern, Yorkshire) | OWN-RECORD-2026-12-switch.md, #965 |
| `DIPCAST_BEACH_WINTER_WORD` | Winter rain word on beach pages | BEACH-WINTER-STATEMENT-2026-12.md, #984 |
| `DIPCAST_RIVER_LEVEL_AHEAD=a` | River level days 1-3 at gauged river places | RIVER-LEVEL-AHEAD-2026-12.md, #991 |
| `DIPCAST_SEA_TEMP_AHEAD` | Sea temperature today + 2 days | SEA-TEMP-LEADS-2026-12.md, #972 |
| `DIPCAST_LAKE_SAT`, `_SATVIEW` | Dated Landsat reading and Sentinel-2 picture on lakes | #980, #986 |

Also live (18 Dec, #1042, #1043): measured river rises and falls, observation window, gauge
freshness, stale-gauge dates, different-watercourse caveat, auto-expiry of river trends.

**River level ahead is switched on but not shown (established 19 Dec).** The build puts days 1-3
in `river_state.ahead` at 51 places (42 gauges), but the live `preview/` template never draws it;
PR #991 wired only the classic page. Fix: draft PR #1044. `verification_archive.py` labels days 1-3
`production` from 15 Dec; until #1044 is live those rows are shadow only.

## 2. Built, switched off

- `DIPCAST_WAVES_AHEAD`: needs the Mac job's waves step.
- `DIPCAST_REGIONAL_ROUTING`: waits for the shadow read on or after 26 Dec 2026.
- `DIPCAST_BEACH_RAIN_WORD`: needs Ethan's wording and the delay read by 11 Jan 2027.
- `DIPCAST_RIVER_WINTER_DAYS`: development evidence only. Keep off.
- `DIPCAST_NI_PREDICTIONS`: waits on DAERA reuse terms.
- `DIPCAST_PUSH_SUITS`, `_EMBED_COUNT`, `_PUSH_CLEARS`: each needs a Worker deployed first.

## 3. Validated (passed a frozen test on data that played no part in choosing it)

- River level ahead days 1-3, 44 gauges, Feb 2025 to Nov 2026. Day 4 failed. 10 of 44 gauges worse
  than persistence on day 1.
- Live overflow status, own-record offsets, beach winter word, sea temp days 1-2, today's waves.
- Scotland 2021 backtest (lead 0), unseen 2022 spill backtest, lake E. coli range (2012-22).

## 4. Experimental (development evidence on seen data)

Galileo, local branch `research/galileo-peak-notice-20261217` at 1f3064b (pushed):
- Flow ranges scaled with forecast flow: high-flow coverage up at all 179 gauges. Extreme-day
  coverage 49.3% to 56.7% (179 gauges, 2018-22) and 68.7% to 73.6% (5 gauges, 2022-25). Still
  misses many extremes. Point forecasts are the bigger problem.
- Conditional calibration on 27,912 predicted high-flow days: coverage 72.5% to 87.3%, wider ranges.
- IMERG catchment rainfall: 179 catchments, three 24-hour windows, 537 estimates. NRFA date-label
  convention still provisional.
- Four-model weather ensemble: spill Brier 3.4-6.0% better in one autumn replay, about 3.7% after
  bias correction. One season, one region. Not shown to generalise.
- P1 point bias correction on forecast-high days (19 Dec, b4fffd4): typical high days better
  (MAE 13.79 to 13.60, 116 of 177 gauges), observed extremes worse (42.76 to 44.83, 128 of 172).
  One correction cannot serve both.
- "Could reach" upper figure on forecast-high days (19 Dec, d1eeb92): reaches 78.5-79.7% of observed
  extremes against 45.8% for the point forecast; crossed on 9.3-9.4% of forecast-high days (nominal 5%);
  only about 37% of warning days were extremes. Met its development bar. Next: the later five-gauge
  archive, then a prospective log.
- Shadow logs running: river level ahead (all leads, 156-168 rows a day since 15 Dec), Wharfe twin, lake satellite 2027, algae weather,
  ML-combined v2-live (2027).

## 5. Failed, and why (kept)

- JEPA and pretraining: no consistent paired gain over simple models.
- Lake temperature L2, L3, L4-sat: none beat the base route; archived.
- ML-combined v3: fails day order (C3); archived.
- Coast plume C4: AUC +0.003, interval over zero.
- River rises C3: not shown better than base rate.
- River level ahead day 4: fails on bands.

## 6. Running now

- Draft PRs from 19 Dec: #1044 level-ahead render fix, #1045 rain tile, #1046 river chart (fixes in
  progress), #1047 storm replay. #1045 and #1046 touch the same script lists; merge one, rebase the other.
- Codex observation collector: stopped after bounded testing. No scheduler installed.

## 7. Needs Ethan

- `research/pilot-readiness-20261217` in `Project Stealth/six-next`: 46 commits exist only on this Mac
  (no remote branch). The repo is public and the commits mention private capture. Decide: push to the
  public repo, push to the private repo, or keep a local bundle.
- Merge #1044 (river level days 1-3 on live pages).
- Withhold the day 1-3 line at 7 gauges worse than persistence on every lead (Avon Salisbury, Avon
  East Mills, Stour Lamarsh, Teme Ludlow, Tone Taunton, Derwent Yorkshire Bridge, Avon Bathford)?
  A display choice made after seeing held-out rows, not evidence. Release check:
  RIVER-LEVEL-AHEAD-RELEASE-CHECK-2026-12.md.
- Galileo receipts for 19 Dec cannot verify: the ledger needs EA "Good" data, which lags weeks to
  months (Frome newest Good 20 Oct). Add a separately labelled check on Unchecked values?
- #1045 rain day-by-day tile (draft). Past rain is Open-Meteo model output, labelled "estimated", not
  observed. Open-Meteo's free plan is non-commercial: any paid product needs their subscription.
  Follow-ups to decide: EA gauge rain at river/lake places (no extra requests, about 2 days back);
  a 7-day norm from ERA5-Land (needs its own check); ensemble range at each place (1 call per square).
- #1046 river level chart (draft; fixes in progress 19 Dec). Data: new `state/gauge_levels.json`
  (about 60 EA requests + 1 SEPA per build, incremental), `data/levels/<gauge>.json` about 230 kB.
  Decide: EA "typical range" band without years, or drop it; add `gauge_levels.json` to site.yml's
  state release list (needs your workflow scope); open on 48 hours or 7 days.
- #1047 Lab exhibit 11 "A storm on the Wharfe" (draft): replay of 12-19 Dec 2026 from EA levels and
  rain, Yorkshire Water overflow reports, the frozen HY0 forecast of 15 Dec. HY0's range held 79% of
  gauge-hours in this storm but only 27-36% over 21 months; the page quotes both. Decide: link it
  from the Research page and Wharfe place pages.
- #1049 upstream scope (docs only): merge. If the build gap is the binding limit, allow place pages
  to fetch EA readings live in the browser? That reverses the "no third-party request" decision.
- Any switch change, merge or deploy from the workstream PRs.

## 8. Next

- Upstream gauges for advance notice (roadmap, Ethan 19 Dec): scope + protocol UPSTREAM-1 in draft
  PR #1049. 47 of 85 EA river places have an upstream EA gauge within 50 km; only 6 have travel-time
  evidence (lag 3 h or more over 5+ rises). The limit is lead time (lag minus feed delay minus build
  gap), not coverage. First step: measure feed age and build gaps from the logs. Test once on
  Oct 2020 to Sep 2024.
- `gauge_levels.json` between builds: patch ready at `actions/patches/site-yml-gauge-levels-state.patch`
  for Ethan to apply (`git apply`), since this token cannot edit workflows.

- Fill in from the four workstream reports.
- Verify the three prospective persistence forecasts for the period ending 09:00 UTC 19 Dec.
- Extend IMERG history before any claim about forecast gain.
- Test the weather-ensemble gain on another season and region before any promotion.
