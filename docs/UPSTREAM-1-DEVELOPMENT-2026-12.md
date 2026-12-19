# UPSTREAM-1: measured delay, river pairs, development scores and the frozen candidate

19 December 2026. Research only. Nothing on the site, no switch and no forecast changes. The protocol is UPSTREAM-1 in
`docs/UPSTREAM-GAUGES-SCOPE-2026-12.md` (PR #1049). Every number below is **development**: seen data from October 2015
to September 2020. The held-out test years (October 2020 to September 2024) were not fetched or read. The code refuses
any readings request that reaches them (`guard_dev_only`).

Code: `scripts/upstream_one.py` (steps `delay`, `pairs`, `fetch`, `develop`, `snapshot`), tests in
`tests/test_upstream_one.py`. Outputs: `UPSTREAM-1-2026-12-*.{json,csv,tsv}` and the frozen candidate
`UPSTREAM-1-FROZEN-2026-12.json` with its `.sha256`.

## Short answer

- **The delay is set by the build gap, not by the EA.** A level reading is a median 0.4 h old when a build fetches it
  (90th percentile 0.64 h). Builds ran a median 0.76 h apart over the last 60 days, but a swimmer arriving at a random
  moment met a page whose data was a median 2.0 h old (90th percentile 6.7 h). The protocol's delay comes out at
  d = 1.5 h.
- **31 of the 72 EA river gauges (40 of 85 places) have an upstream pair under #627's rule.** 21 had enough
  development history to measure a travel time. 12 pairs (15 places) are eligible: at least 8 rises and a lag at least
  1 h longer than d.
- **Two pairs meet all four bars in development.** Wharfe at Addingham from Netherside Hall (Bolton Abbey and
  Appletreewick) and Coquet at Rothbury from Alwinton Bridge. Both give a median 3.5 to 3.75 h more notice than the spot
  gauge's own trend, flag about 9 rises in 10 at least an hour ahead, and raise a false alarm about 1 time in 4.
- **The usual failure is false alarms**, not lead time. Eden at Great Corby, Wye at Ashford and Tame at Tamworth give
  4.5 to 5.75 h of notice and hit 78 to 94% of rises, but 53 to 74% of their upstream flags are not followed by a spot
  rise of the protocol's size.
- **Recommended way to fresher readings at £0:** have the existing push Worker fetch the EA's latest levels every
  15 to 30 minutes and serve the place gauges from its own cache. One EA request a run, no browser calls the EA. It
  needs Ethan to approve and deploy it. Section 2.

## 1. Feed delay and build gap (UPSTREAM-1 step 1)

Window: 20 October to 18 December 2026 (60 days). `UPSTREAM-1-2026-12-delay.json`.

**Build gap. Established** (site.yml's run list through `gh api`, read-only; cross-checked with the state release's
`poll_log.parquet`):

| | Value |
|---|---|
| Successful builds | 686 (11.4 a day): 359 push, 201 schedule, 126 dispatch. Also 140 cancelled, 11 failed |
| Gap between builds | median 0.76 h, 75th percentile 3.0 h, 90th 5.7 h, 95th 7.7 h, longest 35.0 h |
| Poll log, same window | 661 polls; median gap 0.89 h, 90th 5.85 h, longest 24.9 h |
| Age of the latest build at a random moment (every 5 min) | median 1.98 h, 90th percentile 6.74 h |
| Build length, start to finish | median 12.4 min, 90th percentile 23.3 min |

**Feed age at fetch. Established, but only for 4.5 days.** The build did not record the time of each gauge's latest
reading before 15 December, so a 60-day figure for river levels does not exist in the logs. What does exist:

| Source | Window | Rows | Median | 90th percentile |
|---|---|---|---|---|
| `shadow_river_level_ahead_v1` (level gauges, each build's own reading) | 15 to 19 Dec, 15 builds, 42 gauges | 206 | 0.41 h | 0.64 h |
| `log_gauge_feed_delay_v1` (EA rain gauges, same telemetry) | 8 to 19 Dec, 12 builds | 1,296 | 0.39 h | 0.64 h |
| Live `spots-lite.json`, one build (19 Dec 16:23 UTC) | 97 EA level gauges | 97 | 0.6 h | 0.8 h |
| One snapshot of my own, the build's call (19 Dec 17:04 UTC) | 90 place and upstream gauges | 90 | 0.33 h | 0.58 h |

The shadow table drops a gauge whose reading is over 24 h old, so its tail is cut. The two longer logs agree on 0.64 h.

**The delay.** d = 90th percentile feed age (0.64 h) + median build gap (0.76 h) = 1.4 h, up to the next 15 minutes:
**d = 1.5 h.** The sensitivity is d = 3 h, as the protocol says.

**Inferred.** The median gap understates the wait a swimmer meets, because push builds come in bursts while someone
is working. With the random-moment median instead, d would be 2.75 h, close to the 3 h sensitivity. Both are scored
below.

## 2. Fresher readings at £0, with no browser calling the EA

Ethan's decision (19 Dec): browsers do not call the EA; readings are collected and cached centrally. The four options:

| Option | What it does | Requests and limits | Data age a swimmer meets | Needs from Ethan |
|---|---|---|---|---|
| A. More builds | Lower the push Worker's `DISPATCH_FRESH_MIN` (150 min today) so it asks for a full build more often | Public repository: GitHub's standard runners cost nothing (GitHub's billing page, not rechecked today). Each full build uses Open-Meteo calls; 32 builds used 6,827 of the 9,000-a-day ration on 31 Oct, so about 40 builds a day is the ceiling. One build is 12 to 23 min of runner time | Bounded by the dispatch pace plus build length: about 1 to 1.5 h at a 60-minute pace | The `GITHUB_DISPATCH_TOKEN` secret, a `wrangler deploy` (`push/README.md`, "Starting the site's build") |
| **B. Worker gauge cache (recommended)** | On its existing cron, the push Worker asks the EA for the latest reading of every level measure every 15 or 30 minutes, keeps the place and upstream gauges (about 130) in one KV entry, and serves them as JSON at its own address. The page reads that, never the EA | One EA request a run: 4,161 measures, 81 kB compressed, 13 s to answer (measured 19 Dec). Parsing took 1.3 ms in Node on this Mac, inside the free plan's 10 ms of CPU a run (inferred for Workers, not measured there). 1 subrequest of 50. 48 to 96 KV writes a day of the 1,000 free, shared with push alerts (which budget about 180). Page reads: Workers' 100,000 free requests a day against about 400 visits a week | Feed age (90th percentile 0.64 h) plus up to 15 or 30 min | Approve that the page fetches from the Worker, then `npx wrangler deploy` from his login. No new account, secret or cron |
| C. Gauges-only Actions job | A small workflow writes a gauge JSON on a schedule | GitHub ran 201 of the roughly 2,880 scheduled builds asked for in 60 days (7%), so a schedule alone does not deliver. Publishing a file means a whole Pages deploy or a commit every run | Not better than A unless the Worker dispatches it | As A, plus a new workflow |
| D. Nothing | Keep today's builds | None | Median 2.0 h, 90th percentile 6.7 h | Nothing |

**Recommendation: B.** It is the only option where a gauge's age stops depending on the full build, and it costs one EA
request a run inside free limits. Its risk is the shared KV write budget and the Worker's 10 ms CPU; the first is about
10% of the daily writes, the second should be measured with `wrangler tail` before anything relies on it. If B is ever
deployed, d falls to about 1 h and the eligibility below changes, so that would need a new statement, not a reuse of
this one. Nothing was deployed.

## 3. River-network pairs and travel times

`UPSTREAM-1-2026-12-pairs.csv`, every EA river place gauge in the live spots file (19 Dec 16:23 UTC).

- **Rule (#627's, unchanged):** the nearest upstream EA level gauge along OS Open Rivers (`river_network.pkl`) on the
  same river name, at least 3 km up, at least a quarter of the spot gauge's catchment, both gauges with 15-minute
  Hydrology levels. For the 53 gauges in the October scope the frozen `RIVER-RISES-SCOPE-2026-10-upstream.csv` was used
  as it stands. The 19 gauges that joined the site later got the same rule on the same network (`source: added`), before
  any history was read.
- **No Overpass, no new network.** The network file, the October tables and the spots file were fingerprinted before
  and after; all unchanged.

| EA river places (gauges) | Count |
|---|---|
| All, live 19 Dec | 85 places (72 gauges) |
| Some EA level gauge upstream within 50 km | 60 (49) |
| Paired under the rule | **40 (31)**: 23 October gauges, 8 added |
| Spot gauge has no 15-minute Hydrology level | 18 (15), 5 of the gauges at locks or sluices |
| No upstream gauge within 50 km on the network | 16 (16) |
| Upstream gauges exist but none meets the rule | 11 (10) |
| Paired, with a travel time measured on 2015 to 2020 | 21 pairs |
| Not covered at all | 8 SEPA places, 20 lakes |

**Travel time** is N, the median time from the upstream gauge's rise flag to the spot gauge's rise onset, both on the
protocol's rule (more than 0.2 of the EA usual range within 3 h, at most one per 48 h). Fetch: EA Hydrology, 53
measures x 5 water years = 265 requests (304 with one earlier failed run and the station lists), 1.59 GB, sized before
it ran. Across the 21 pairs, N had a median of 3.0 h (10th to 90th percentile 1.25 to 8.75 h). Ten pairs had no
usable N. Seven had no rise on the 3 h rule, or none matched to an upstream flag: the Thames at Reading, Farmoor,
Sutton Courtenay and Hannington Bridge, the Severn at Buildwas and Welsh Bridge, and the Avon at Salisbury, whose levels
rarely rise that fast. Bathford's gauge had no readings in those years. The two Wye pairs at Hereford and Lydbrook have
upstream stations with a space in their EA id and no usual range from the API.

## 4. Development scores

Against the spot gauge's own trend (risen 0.1 of its range in the last hour) at the same delay. **Development, seen
data. Not the test.** `UPSTREAM-1-2026-12-dev.json`, per pair in `UPSTREAM-1-2026-12-dev-pairs.csv`. The 95% interval
for extra notice is a bootstrap over rises in storm blocks (2,000 draws). Bar: median extra notice at least 1 h with the
interval above 0, hits at least 50%, false alarms at most 1 in 3, lag honesty at least 60%.

| River | Spot gauge | Upstream gauge | km | Rises | N, h | Extra notice, h (95%) | Hits | False alarms | Lag honesty | Eligible | Meets bar |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Thames | Trowlock Island | Thames Ditton Island | 4.8 | 232 | 24.25 | 0.0 (0.0, 0.0) | 0.09 | 0.87 | 0.85 | yes | no |
| Stour | Langham | Westmill | 37.4 | 8 | 11.25 | 0.0 (0.0, 0.0) | 0.13 | 0.00 (1 flag) | 1.0 | yes | no |
| Derwent | Mytham Bridge | Yorkshire Bridge | 4.3 | 16 | 8.75 | 3.75 (0.0, 8.25) | 0.56 | 0.96 | 0.67 | yes | no |
| Ribble | Low Moor | Penny Bridge | 38.5 | 120 | 7.0 | 1.25 (0.0, 5.0) | 0.49 | 0.66 | 0.71 | yes | no |
| Tame | Tamworth | Lea Marston | 12.8 | 107 | 6.0 | 5.75 (5.25, 6.0) | 0.87 | 0.74 | 0.83 | yes | no |
| Wye (Derbyshire) | Ashford in the Water | Buxton | 19.6 | 55 | 5.0 | 4.5 (4.0, 4.75) | 0.78 | 0.53 | 0.86 | yes | no |
| Eden | Great Corby | Temple Sowerby | 40.7 | 46 | 5.0 | 4.75 (4.0, 5.0) | 0.94 | 0.60 | 0.91 | yes | no |
| Teme | Ludlow | Criftin Ford Bridge | 18.4 | 8 | 4.5 | 0.0 (0.0, 0.0) | 0.13 | 0.83 | 1.0 | yes | no |
| **Coquet** | **Rothbury** | **Alwinton Bridge** | 25.2 | 59 | 4.25 | **3.75 (3.25, 4.5)** | **0.86** | **0.25** | **0.90** | yes | **yes** |
| **Wharfe** | **Addingham** | **Netherside Hall** | 24.9 | 151 | 4.0 | **3.5 (3.5, 3.75)** | **0.91** | **0.29** | **0.96** | yes | **yes** |
| Eden | Temple Sowerby | Appleby | 16.8 | 97 | 3.0 | 2.5 (1.25, 2.75) | 0.52 | 0.64 | 0.76 | yes | no |
| Avon | Bradford on Avon | Great Somerford | 47.3 | 10 | 2.62 | 2.12 (0.0, 9.0) | 0.30 | 0.88 | 0.33 | yes | no |
| South Tyne | Featherstone | Alston | 18.4 | 94 | 2.0 | 1.62 | 0.26 | 0.41 | 0.58 | no | no |
| Lune | Killington | Lunes Bridge | 14.8 | 111 | 1.75 | 1.5 | 0.14 | 0.28 | 0.20 | no | no |
| Wharfe | Otley | Ilkley | 12.0 | 129 | 1.75 | 1.5 | 0.12 | 0.24 | 0.27 | no | no |
| Tone | Taunton | Bishops Hull | 3.1 | 3 | 1.75 | 2.25 | 0.0 | 0.94 | | no | no |
| Wharfe | Flint Mill | Collingham | 6.7 | 38 | 1.5 | 1.0 | 0.05 | 0.69 | 0.0 | no | no |
| Wharfe | Netherside Hall | Kettlewell | 8.1 | 195 | 1.25 | 0.5 | 0.04 | 0.20 | 0.0 | no | no |
| Somerset Frome | Tellisford | Frome Rodden | 13.6 | 28 | 1.25 | 0.0 | 0.04 | 0.29 | 0.0 | no | no |
| Wharfe | Ilkley | Addingham | 3.2 | 156 | 0.5 | 0.25 | 0.05 | 0.34 | 0.0 | no | no |
| Fowey | Restormel | Wainsford | 8.1 | 18 | 0.25 | 0.0 | 0.0 | 0.61 | | no | no |

Pooled over the 12 eligible pairs (909 rises): median extra notice 3.0 h (2.75 to 3.25), hits 56%, false alarms 65%.
Over all 21 measured pairs: 1.25 h (1.0 to 1.25), hits 35%, false alarms 54%.

**Sensitivities, development only:**

- **d = 3 h:** 10 pairs eligible, 1 meets the bar (Wharfe at Addingham; its hits fall to 52%). Coquet's hits fall below
  50%.
- **The site's own "rising fast" rule (6 h window instead of 3 h):** 18 eligible, 3 meet the bar: Wharfe at Addingham,
  Coquet at Rothbury, and Severn at Welsh Bridge (Shrewsbury) from Montford (N 5.25 h, extra notice 5.25 h, hits 79%,
  false alarms 32%). The Severn's rises are too slow for the 3 h rule, so in the primary run it had none.

**What this agrees with.** The October scope's six places with a lag of 3 h or more (Coquet, Ribble, Eden, Wharfe at
Addingham) are all eligible here on different years, and two of the four rivers meet the bar. The Galileo Wharfe chain
found the upstream gain mostly gone at 3 h of delay; here the Wharfe pair that gains is the long one (25 km, N 4 h), and
the short Wharfe pairs (3 to 12 km, N 0.5 to 1.75 h) give almost nothing once d is applied.

## 5. Limits and choices to know before the test

- **Protocol text versus the site's rule.** UPSTREAM-1 calls "more than 0.2 of the range within 3 h" the site's rule.
  The site's `flows.RISE_WINDOW_H` is 6 h. I kept the protocol's 3 h as primary, since it was written down first, and
  report 6 h as a sensitivity. Ethan or the next session should say which one the single test read uses before it runs;
  the frozen file says 3 h.
- **The negative-lag drop rule cannot fire.** Flags are matched only before the onset, so no lag is negative. The rule
  stays in the frozen file for completeness.
- **Managed reaches.** The rule fixed before the run (lock, weir, sluice, reservoir in the EA label) found none among
  the 31 pairs. After the run I named six by hand, for reporting apart only: the five Thames lock-reach pairs and the
  Derwent below Ladybower (`MANAGED_KNOWN`). No eligibility or bar changes.
- **Usual ranges are today's.** The EA's typical range was asked on 19 December and applied to 2015 to 2020. A gauge
  whose datum moved in between would be mis-scaled. Not checked.
- **Extra notice is signed** and counts 0 when upstream never flagged, as written. A pair can show positive median
  extra notice with few hits (Otley), because the comparator also fires late.
- **False alarms use the pair's own N** and leave out flags whose following window has under 80% of the spot gauge's
  readings.
- Two Wye pairs and the Thames and Severn pairs above have no development verdict; the test cannot add them.

## 6. The frozen candidate, and what the single test read needs

`UPSTREAM-1-FROZEN-2026-12.json`, SHA-256 in `UPSTREAM-1-FROZEN-2026-12.json.sha256`. It holds all 31 pairs with their
measures, N, eligibility, the rules, the bar, d = 1.5 h (sensitivity 3 h), the delay inputs and the code's hash. 12
pairs are eligible; the test scores those 12 once, each on its own bar, and a failed pair stays failed.

The test read needs, in order:

1. A `test` step in the script that checks the frozen file's hash, then fetches only the 23 measures of the 12
   eligible pairs for October 2020 to September 2024 (92 requests, about 1.1 GB, 1 to 60 s each), and scores with the
   frozen rules. Not written yet, so nothing can read the test years by accident.
2. The 3 h or 6 h choice above, settled before it runs.
3. No approval or spending: the EA Hydrology API is free under OGL.

## 7. Integration into the river chart (design only)

The river chart in PR #1046 (`preview/river.js`, data `data/levels/<gauge>.json` from `level_history.py`). For a place
whose pair passes the test and only there:

- **Data.** `level_history.py` keeps the upstream gauge's readings beside the spot gauge's (one more `since` request a
  build). `river_state.upstream = {station, km, lag_h, flag_at, history}`, with `lag_h` the frozen N.
- **On the chart (new).** The upstream gauge's last 48 hours as a faint second line, drawn as a share of its own usual
  range so the two gauges' different datums do not mislead. Not shifted in time: a shifted line would read as a
  forecast. A small marker where it rose.
- **The words (new).** Under the chart, only while the upstream flag is live and younger than N + 3 h: "Rising upstream
  at Netherside Hall since 10:15. A rise there has usually reached this gauge in about 4 hours." Dated, tagged as
  measured upstream, never "safe", never a colour change, as the scope already decided.
- **Reading a point (already decided, #1046).** Over the faint line: "Netherside Hall, 25 km upstream: 0.84 m, measured
  Sat 19 Dec, 10:15."
- **Freshness.** With today's builds the flag can be 2 to 7 hours old when seen, which eats most of a 4-hour lag. The
  line is only worth building with option B in section 2, or with the page saying how old the upstream reading is.

## Inputs and isolation

Scratch `DIPCAST_ROOT`, `DIPCAST_STATE`, cache and outputs outside the repository. Read-only: the main checkout's
`river_network.pkl` (sha256 unchanged), the October scope tables, the live spots file, a copy of the state release's
`dipcast.duckdb` and `poll_log.parquet`. Requests: `UPSTREAM-1-2026-12-requests.tsv` (EA only; one 429 from
flood-monitoring after 13 requests one second apart, after which station requests were paced 4 s apart).
