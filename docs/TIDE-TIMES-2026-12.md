# Tide times at beaches: is a model's tide close enough to measured high and low water?

Statement written 5 December 2026 against main `1c9bf253`, and pushed **before any sea level was downloaded**, from
the model or from a gauge. Project ID: TIDE-TIMES. Owner: the Claude session "tide times", started from the research
session that wrote [RESEARCH-EXPANSION-2026-12.md](RESEARCH-EXPANSION-2026-12.md) (rank 2). New project; it changes no
other record, model, window or the 2027 primary evaluation.

Nothing on the site changes unless the read below passes.

## Why this

- The site has no tide times anywhere (RESEARCH-EXPANSION, checked by search of `docs/`). At a beach, high water
  decides when there is water to swim in, how far it goes out, and when the stream is slack.
- The tide's stream (#842, #843, #845) already fits tidal waves to the Copernicus Marine model's currents at each
  beach and works out any hour in the build. The same method on the model's sea level gives high and low water. It
  has only been checked against the model itself. This check is against measured sea level.

## What was known when this was written

Metadata only:

- The model's 15-minute sea level, `cmems_mod_nws_phy-ssh_anfc_1.5km-2D_PT15M-i` (product
  NWSHELF_ANALYSISFORECAST_PHY_004_013, DOI 10.48670/moi-00054), variable `zos` in metres above the geoid. Its
  catalogue gives times from 4 Aug 2024 00:15 UTC to 11 Dec 2026, on a grid of 0.0135° latitude by 0.0303°
  longitude. The archive rolls: it does not reach back to 29 Sep 2023 as the expansion record said.
- The model's static depth grid (`cmems_mod_nws_phy_anfc_1.5km_static`, `deptho`). Land in it is filled with one
  value, 21.202 m.
- The Environment Agency's lists of stations and measures with the qualifier "Tidal Level" (303 measures) and of
  stations of type TideGauge (88: the national tide gauge network, each gauge listed twice). The readings API keeps
  four weeks. The daily archive files keep one year: on 5 Dec 2026 they run from 5 Dec 2025 to 4 Dec 2026, about
  59 MB a day, and the oldest day goes each day.
- The Marine Institute's Irish National Tide Gauge Network on ERDDAP: 24 stations, 5-minute readings from 2000,
  Creative Commons Attribution 4.0.
- No sea level value from the model or from any gauge has been read.

## Gauges

`scripts/tide_times/stations.py` made `docs/tide-times/gauges.csv` and `stage.json` (the lists' SHA-256) before this
statement was pushed. Its rules: a level measure every 15 minutes, not a difference between two gauges; one measure a
station (instantaneous before a 15-minute mean, then mAOD); stations within 250 m of each other, or national stations
of the same name, are one site; and a site is scored only if the model has a sea square within 3 km of it, the rule a
beach must meet to get times.

116 sites are scored: 42 national network gauges, 57 Environment Agency local gauges (harbours, piers, sluices on the
coast and a few river mouths) and 17 Irish gauges. 70 sites have no sea square within 3 km and are not scored (the
tidal Thames, the Broads, the Fens' sluices, Ullapool, Kinvara, Dingle, Castletownbere, Union Hall and others).

## The model, fixed now: `tide-v1`

- **Fit year.** The model's 15-minute sea level from 5 Dec 2024 00:00 to 4 Dec 2025 23:45 UTC: the 365 days before
  the gauge year. Nothing from the gauge year is used in a fit.
- **Square.** The nearest model square within 3 km of the site whose sea level is present at every step of the fit
  year and whose lowest value in the fit year is more than 0.5 m above minus its depth (otherwise it may have dried
  at low water). None: the site is reported as having no sea square and is not scored. Beaches get the same rule.
- **Waves.** A mean and 32 waves: Sa, Ssa; 2Q1, Q1, RHO1, O1, P1, K1, J1, OO1; 2N2, MU2, N2, NU2, M2, LAM2, L2, T2,
  S2, K2; MO3, M3, MK3; MN4, M4, MS4, MK4, S4; 2MN6, M6, 2MS6; M8. Each lunar wave carries the standard nodal factor
  and phase for the time (Schureman's series; L2 takes M2's). Fitted by least squares.
- **High and low water.** The fitted level's turning points on a 1-minute grid. A rise or dip under 10 cm between
  two turning points is a stand: the pair goes and the higher high (or lower low) stays.
- The code is `src/dipcast/tide_times.py` at this commit. Its SHA-256 goes into the frozen file, and the build will
  use the same file.

## Gauge readings

- **Days.** Twelve blocks of 15 days, from the 5th to the 19th of each month, December 2025 to November 2026 (180
  days). Each block holds a full spring-neap cycle, and only the ends of a block lose a tide.
- **England, Wales, Scotland and Northern Ireland:** the EA archive file for each day, keeping only the listed
  measures. **Ireland:** the same days from ERDDAP, `Water_Level_OD_Malin`, readings on the quarter hour only (so all
  gauges are read at the same spacing), QC flag 0 or 1.
- **Spikes.** A reading more than 0.5 m from the median of the readings within an hour either side is dropped.
- **Times** are UTC as published. The national network's values are labelled 15-minute means; the EA's local gauges
  and the Irish ones are instantaneous. No shift is applied for that. The signed median error is reported for each
  kind, so a constant offset can be seen.
- **Fallback.** If a site's measure gives fewer than 100 matched high waters, the next station listed at the same
  place is used, in the listed order.

## Matching and errors

For each predicted high water at time T with T − 3 h and T + 3 h inside a block:

1. Take the gauge's readings from T − 3 h to T + 3 h. At least 20 of the 25 must be there.
2. The highest of them must be at least 30 minutes inside both ends of that window.
3. Fit a quadratic to the readings within 60 minutes either side of the highest (at least 7 of 9). It must open
   downwards and its top must fall inside those 60 minutes. Its top is the gauge's high water: a time and a height.
4. Otherwise the tide is skipped, and counted.

Low water is the same with the lowest reading and a quadratic that opens upwards.

- **Time error:** predicted time minus gauge time, in minutes.
- **Height error:** each height is taken from its own mean over the block (the gauge's readings, and the prediction
  at the same timestamps), so the gauges' different datums do not count as error. Reported, not deciding.
- **Range error:** a high water and the low water before it, both matched: predicted rise minus measured rise.
- **A gauge that dries.** A site's low water is not judged if, in more than 10% of its matched low waters, the lowest
  three readings lie within 1 cm of each other and within 2 cm of the site's 1st percentile reading. It is reported.

## Conditions

Per site, with at least 100 matched high waters (else "too few"):

- **High water:** median absolute time error 15 minutes or less, and 90th percentile 30 minutes or less.
- **Low water:** the same, at sites not flagged as drying.
- **Range:** median absolute range error 10% or less of the site's median measured range, and 90th percentile 20%
  or less.

The decision:

- **C1, high water times in Great Britain and Northern Ireland:** at least 80% of the scored national network sites
  pass the high water test.
- **C2, low water times as well:** at least 80% of the scored national sites not flagged as drying pass low water.
- **C3, the rise as well:** at least 80% of the scored national sites pass range.
- **C4, the Republic of Ireland:** its beaches get what C1 to C3 allow only if at least 80% of the scored Irish sites
  pass the same per-site tests. With fewer than 8 Irish sites scored, they get nothing.
- **Near a failing gauge.** Any scored site (national, local or Irish) that fails a per-site test withholds that
  item from beaches within 15 km of it. A site with too few tides, or no sea square, withholds nothing.

Each site's median and 90th percentile also get an interval: 2,000 bootstrap draws over its 12 blocks, seed
20261205, 2.5th and 97.5th percentiles. Reported, not deciding.

## Reported beside it, not deciding

- **The model on the day:** its own 15-minute sea level, weather included, at the same square, matched the same
  way. Shows what a daily Copernicus fetch could add over the fitted tide.
- **The gauge's own tide:** `tide-v1`'s waves fitted to the gauge's readings in blocks 1 to 6, scored on blocks 7 to
  12. The best a tide table could do there with half a year of readings; the gap to it is the model's grid.
- **The same rule on both sides:** the prediction's high and low water found by step 3's quadratic at the gauge's
  timestamps, against the gauge's.
- **Grid against gauge:** distance from the gauge to its square, the square's depth, and the site's setting (my
  label: open coast, harbour, estuary or river mouth), with where the method fails.

## What follows

- **C1 passes:** tide times go on beach pages the way the tide's stream does. Coefficients for each beach in
  `data/raw/tide_times.json`, from the same fit year and the same code; the build works out the coming hours with no
  request; the Copernicus credit and DOI on the page; wording that says it is a model's tide, not the sea on the day
  with its surge. Low water and the rise only as C2 and C3 allow; Ireland only as C4 allows; nothing within 15 km of
  a failing gauge. Register, catalogue and DESIGN entries. Monitoring: the same frozen fits read again against the
  EA archive in December 2027 (the second year after the fit), and a yearly refit on the latest 12 months, scored
  the same way before it replaces the file.
- **C1 fails:** recorded, no page change, and the work stops there. The record says which sites failed and how
  (grid, estuary, double tides, a constant offset), so that a later candidate, such as a correction from the nearest
  gauge, can be stated on its own.
- **Fewer than 20 national sites scored:** inconclusive. Next: find out why (gaps, squares), and state a new read on
  later archive days.

## Caps and order

- **Model:** 116 boxes of about 6.5 by 6.5 km (latitude ±0.03°, longitude ±0.055°), 5 Dec 2024 to 4 Dec 2026, about
  650 MB, one request a box, at most two at a time. A pass adds the beaches' boxes for the fit year only (about 1,000
  more, about 3 GB).
- **EA:** 180 daily files, about 10.6 GB, one at a time, streamed; only the listed measures' lines are written.
- **Ireland:** 17 stations by 12 blocks, 204 ERDDAP requests, one at a time.
- Downloads go to `~/dipcast-scratch/tide-times`, never the repository. No Open-Meteo call.

1. This statement, the gauge list, `stations.py`, `src/dipcast/tide_times.py` and the fetch scripts are pushed.
2. The gauge files are downloaded straight away, oldest first, because the EA archive drops a day every day. They
   are written to scratch and not read for values until step 4.
3. The model boxes. `scripts/tide_times/fit.py freeze` writes `data/research/tide_times/frozen.v1.json`: each site's
   square and coefficients, the SHA-256 of `tide_times.py` and of every box file. Committed and pushed.
4. `scripts/tide_times/score.py` checks the frozen file against its committed hash, refuses a second read, scores
   once and writes `docs/tide-times/read.json`.

## Freeze, 5 December 2026

`data/research/tide_times/frozen.v1.json`, SHA-256 `0a91c0aab03b14eade2f7f56af32bfb46f4280a4e81c87c855bf5f1fff83e2a5`,
made by `fit.py freeze` from the 116 model boxes (fetched 5 Dec, 214 MB unpacked). `src/dipcast/tide_times.py` is
unchanged from the statement's commit (SHA-256 `93035f33…edfeae6`).

- 106 sites have a square: 39 national, 50 local, 17 Irish. The squares are a median 1.3 km from their gauge, at most
  2.9 km.
- 10 have none: Tees Dock, Liverpool, Wells, Barmouth, Rye Harbour, Woolston, Lymington, Lympstone, Plymouth and Hayle
  Tideflap. Each has squares within 3 km, but every one either drops out at some step or comes within 0.5 m of
  drying by the static depth. They are not scored, and a beach in the same position would get nothing.
- The fitted tide explains a median 98% of the model's own sea level in the later year (Bournemouth lowest at 83%,
  where the tide is small and the weather's share large). That is the model against itself, not against a gauge.
- `docs/tide-times/settings.csv` holds each site's setting label, written before any reading was opened: 50 harbour,
  34 estuary, 19 river mouth, 13 open coast.

The gauge files were downloading while this was done; none has been opened for values.

## Amendment 1, before the read (5 December 2026)

"The gauge's own tide" (reported, not deciding) is fitted on the odd blocks and scored on the even ones, with every
wave except Sa and T2, instead of blocks 1 to 6 then 7 to 12. Half a year cannot tell K2 from S2 or P1 from K1: on
synthetic readings made from a frozen fit, the old split showed a median 8.7 minutes of error from the missing waves
alone, the new one 3.0. No condition, rule or frozen number changes. Written after the freeze and before any gauge
reading was opened.

## The read, 5 December 2026: C1 fails, nothing goes on the pages

`scripts/tide_times/score.py` ran once on 5 December 2026, after the freeze and the amendment. The decision is in
`docs/tide-times/read.json` and each site's figures are in `docs/tide-times/sites.csv`.

| | Scored | Pass | Share | Bar | Result |
|---|---:|---:|---:|---:|---|
| C1 high water, national sites | 35 | 20 | 57% | 80% | fails |
| C2 low water, national sites (none drying) | 35 | 22 | 63% | 80% | fails |
| C3 rise, national sites | 35 | 28 | 80% | 80% | met |
| C4 Ireland, high water | 17 | 12 | 71% | 80% | fails |
| C4 Ireland, low water | 17 | 14 | 82% | 80% | not met, because C2 fails |
| C4 Ireland, rise | 17 | 16 | 94% | 80% | met |

Not inconclusive: 35 national sites were scored, against the floor of 20. C1 fails, so as stated there is no page
change and the work stops here. C3 being met gives a beach nothing on its own.

Sites with too few tides: 4 of the 39 national sites with a square (Stornoway and Mumbles had no lines for their
measure in any archive file; Washpile matched 84 high waters and Jersey 89) and 13 local ones (ten with no lines,
including Bridlington, Fleetwood, Minehead, Ryde, Langstone and Portsmouth Harbour; Tetney matched none, New Holland 4,
Silloth 6, Breydon Bridge 50). Why those measures were missing from the archive is not established.

### How the national sites fail

Signed medians are predicted minus measured: negative means the model's high water comes early.

- **Early by 15 to 40 minutes, steady through the year, 10 sites.** Nine of the ten east coast sites from Wick to
  Sheerness: Immingham −40, Wick −30, North Shields −22, Leith −21, Whitby −20, Aberdeen −19, Lowestoft −19,
  Sheerness −19, Harwich −15. Cromer, at −6, is the one that passes. Also Bangor on Belfast Lough, −15.
- **Late, 1 site.** Portsmouth +20. The local Solent gauges are later still: Hamble +35, Cowes +39, Yarmouth +51.
- **Small tides, 3 sites.** Bournemouth (M2 amplitude 0.37 m), Weymouth (0.58 m) and Portrush (0.57 m). High water
  there is flat or double, and the 90th percentiles are 37 to 55 minutes.
- **Millport** fails on the 90th percentile only (34 minutes; median 10.9).

Across the 35, the median of the site medians is 10.6 minutes for high water, and of the 90th percentiles 24.2.

### Model, fit or grid

- **The model, not the fit.** The model's own 15-minute sea level, weather included, matched the same way, gives the
  same errors: Immingham 38.9 minutes, Wick 28.8, Portsmouth 17.1; national median 9.8 against the fit's 10.6. So the
  fit loses almost nothing, and fetching the model every day would not fix it.
- **A tide table can do it at these gauges.** The gauge's own tide (Amendment 1) has a national median of 4.4 minutes,
  2.7 to 9.9 at the failing east coast sites. Bournemouth (16.5) and Portrush (14.3) are hard even for that.
  Inferred from these two: the error is in when the model's tide arrives at these squares.
- **Distance and depth do not explain it.** Failing national sites were nearer their square than passing ones
  (median 0.98 km against 1.33 km), though in shallower water (6.2 m against 10.5 m).
- **Setting, all 89 scored sites:** harbour 27 of 42 pass, open coast 6 of 11, estuary 9 of 22, river mouth 3 of 14.
  The worst are gauges up a river or estuary from their square, where the model does not reach: Great Yarmouth
  Haven Bridge −90, Orford Ness −73, Southwold −45, Great Yarmouth −39, Fowey −35, Wexford Harbour −34.
- **Chiswell**, two gauges at the south end of Chesil Beach, gives −144 and +46. The gauge's own tide misses at the second by 95
  minutes, so the record there does not follow a clean tide.
- **By network:** national 20 of 35 pass high water, the EA's local gauges 13 of 37 (median of medians 17.9 minutes),
  Ireland 12 of 17 (9.5).
- **Not checked:** whether the national gauges' 15-minute means are stamped at the start, middle or end of the 15
  minutes. An end stamp would make every national site look up to 7.5 minutes earlier than it is. It could not turn
  Immingham's −40 into a pass.

### Exploratory, after the read

`scripts/tide_times/offsets.py` re-scores the read's matched events. Seen data, and it uses the gauge being scored,
so it decides nothing.

- A constant time offset per gauge, taken from the odd blocks and removed from the even blocks, would pass 32 of 35
  national sites at high water and 33 of 35 at low water (even blocks only, at least 50 tides each).
- Removing each site's own median offset from all its tides passes 31 and 33.
- The three still failing at high water are the small-tide sites: Bournemouth, Weymouth and Portrush.

So the model's timing error at a gauge holds steady across the year. It does not show that a beach away from a gauge
can borrow it: the offset changes over short distances (Spurn Point −21 against Immingham −40, about 20 km apart).

### Next

`tide-v2`, stated on its own before any number: the model's tide plus a time and height correction carried from the
nearest gauges, with the question whether the correction carries to a beach 5 to 15 km away. First, development
evidence from history: leave-one-gauge-out over the 89 scored gauges, each gauge corrected only from its neighbours.
Then an unseen read: the archive days between this read's blocks (the 20th to the 4th of each month, December 2025 to
November 2026) were never downloaded. They are unseen and still in the archive: it held 23 November 2025 on 5 December
2026, so it keeps a little over a year, and the oldest gap days go first. Owner: research sessions, with Ethan
deciding any page use. Milestone: the `tide-v2` statement pushed and the gap days fetched before 20 December 2026.

The beach page code drafted for a pass (`scripts/make_tide_times.py`, `src/dipcast/tide_table.py`) is not committed.

## tide-v2: statement, 7 December 2026

Written against `93f42d37` (#854's branch) and pushed **before any gap-day reading was downloaded**. Owner: the
Claude session "tide-v2", started from the research session of 7 December 2026. tide-v1's statement, freeze, read
and verdict above stay as they are. tide-v2 is a new candidate stated on its own, as "C1 fails" said it should be.

### The question

Does a time offset learned at tide gauges carry to a place without one? tide-v1's errors at a gauge held steady
through the year (odd blocks to even blocks, above), but a beach has no gauge. So every site in this read is
corrected **only from other gauges**, as a beach would be.

### The model, fixed before the read

- **The tide:** `tide-v1` unchanged. Same frozen coefficients (`frozen.v1.json`, SHA-256 `0a91c0aa…`), same squares,
  same `src/dipcast/tide_times.py`, same turning points.
- **Offsets:** for each of tide-v1's scored sites, its median signed time error (predicted minus measured) over all
  twelve blocks of the tide-v1 read, for high water and low water apart. A site gives a high water offset if it
  matched at least 100 high waters, and a low water offset if it matched at least 100 low waters and was not
  flagged as drying. These are seen data, used only as donors.
- **Carry rule:** a place takes an offset from donor gauges within 50 km, never from a gauge at the place itself
  (in this read: never from the site being scored). 50 km because 95% of the 520 English and Welsh beaches that
  have the tide's stream lie within 50 km of a scored gauge (median 12.8 km). Among the 89 scored gauges the nearest
  other gauge is a median 20.3 km away, so this read carries offsets farther than most beaches would need. The
  candidates:
  - **A:** the nearest donor's offset.
  - **B:** the two nearest donors' offsets, weighted by 1 over distance (at least 1 km); one if only one is in range.
  - **C:** as B, with only harbour and open coast gauges as donors (`settings.csv`, written before tide-v1's read),
    since the worst v1 sites were gauges up a river or estuary.
- **Corrected time:** tide-v1's high or low water time minus the carried offset. Heights are not changed, and the
  page will show no heights.
- **No donor within 50 km:** the place gets no time and the site is not scored.

### Choosing A, B or C (development, seen data)

`scripts/tide_times/carry.py develop` runs A, B and C leave-one-gauge-out on tide-v1's matched tides from the twelve
blocks (`events.csv`, seen). The choice is the rule with the most national sites passing high water, then the most
passing low water, then the simpler (A before B before C). Its figures are development evidence only and go in
`docs/tide-times/v2_develop.json`. Then `carry.py freeze` writes `data/research/tide_times/carry.v2.json` (every
donor's offsets and position, the chosen rule, and the SHA-256 of `carry.py`, of `frozen.v1.json` and of the events
file). It is committed and its hash written here before the read.

### The unseen days

The gap days between tide-v1's blocks: the 20th of each month to the 4th of the next, 20 December 2025 to 4 December
2026. Twelve gaps, 185 days (the February gap is 13 days, the others 15 or 16). None of these days was downloaded
for tide-v1: its EA files and ERDDAP requests covered the 5th to the 19th only. The model's own sea level on these
days was in tide-v1's boxes and used only for the model-against-itself check, never against a gauge.

`scripts/tide_times/fetch_gauges.py --gaps` downloads them into `~/dipcast-scratch/tide-times/gauges-gaps` the same
way: EA archive files for England, Wales, Scotland and Northern Ireland, ERDDAP for Ireland, same measures, same
fallback station order.

### Matching, conditions and decision

All as tide-v1, applied to the corrected times on the gap days: same matching, despiking and quadratic, same
per-site tests (at least 100 matched high waters; median absolute error 15 minutes or less and 90th percentile 30
or less), same bars:

- **C1:** at least 80% of the scored national sites pass high water.
- **C2:** at least 80% of the scored national sites not drying pass low water.
- **C3, the rise:** scored and reported. Time offsets do not change heights, and tide-v2 shows no heights or rise,
  so C3 gates nothing here.
- **C4, Ireland:** at least 80% of at least 8 scored Irish sites, and only for what C1 and C2 allow.
- **Near a failing site:** any scored site (national, local or Irish) that fails a per-site test withholds that item
  from beaches within 15 km.
- **Inconclusive:** fewer than 20 national sites scored (with a donor in range and 100 high waters).

Reported, not deciding: tide-v1 uncorrected on the gap days (does v1's failure repeat on unseen days?), and each
gauge corrected by its **own** seen offset (does the correction hold at the gauge itself on unseen days?).

`carry.py score` refuses to run if `read_v2.json` exists, if `carry.v2.json` differs from the committed file, or if
`carry.py`, `frozen.v1.json` or `tide_times.py` differ from the hashes it holds. It runs once.

### What follows

- **C1 passes:** high water times (and low water if C2 passes; Ireland as C4 allows) go on coastal beach pages
  (`water/<id>/`) behind a switch that is off by default. The build works them out from committed files with no
  request: tide-v1's coefficients for each beach's square (fit year only, the beaches' model boxes fetched once) and
  the offset carried to the beach by the frozen rule from all the donors. Nothing where no donor is within 50 km or a
  failing site is within 15 km. Wording: predicted tide times from a model, not the sea on the day, not advice. The
  Copernicus credit and DOI. Ethan decides when the switch goes on. Monitoring: the same frozen files read again on
  later archive days before any refit replaces them.
- **C1 fails:** recorded, no page change. The record says where the carry broke down (distance to donors, estuary
  donors, small tides) and whether the own-offset check held at the gauges. If it held, the next candidate is
  narrower: times only at beaches close to a gauge, with that distance tested on its own statement.
- **Inconclusive:** find out why sites dropped out (no donor, gaps), and state a read on later days.

Caps: EA 185 daily files of about 59 MB, one at a time, streamed, only the listed measures kept (about 11 GB read,
about 270 MB written). Ireland 17 stations by 12 gaps, 204 ERDDAP requests, one at a time. On a pass, about 630
beach boxes from Copernicus for the fit year, two at a time. No Open-Meteo call.

### Development and freeze, 7 December 2026

`carry.py develop` on tide-v1's seen blocks (`docs/tide-times/v2_develop.json`), leave-one-gauge-out. Seen data:
these figures chose the rule and are not evidence that it works.

| Rule | National sites with a donor within 50 km | Pass high water | v1 passed, same sites | Pass low water |
|---|---:|---:|---:|---:|
| A, nearest | 19 of 35 | 12 | 9 | 11 of 17 |
| B, two nearest | 19 of 35 | 12 | 9 | 10 of 17 |
| C, two nearest coast gauges | 13 of 35 | 8 | 4 | 6 of 11 |

A is chosen (ties B on high water, wins on low water). Read before the gap days are opened, this says two things
that the statement did not foresee. Sixteen national sites have no other gauge within 50 km (Lerwick, Wick, Aberdeen,
Leith, Whitby, Holyhead, Dover and others), so the read can score at most 19 national sites, under the floor of 20:
**the read is expected to be inconclusive by its own rule.** And of the 19, 12 pass on seen data (63%, bar 80%).
Neither changes the statement. Moving the 50 km or the floor now would be fitting the rule to what was just seen.

`data/research/tide_times/carry.v2.json`, SHA-256 `ee8ce6d947427094aaf58e94098f59dc0e519965563e0f4b6786e3ce4e78218b`:
rule A, 89 high water donors, 76 low water donors. The gap-day files were downloading while this was written; none
has been opened for values.

## tide-v2 read, 7 December 2026: inconclusive, and the carried offset fails where it can be scored

`carry.py score` ran once on 7 December 2026, after the freeze, on the gap days: 183 of the 185 EA days (25 July and
20 August 2026 were not in the archive) and all 204 Irish requests. The result is `docs/tide-times/read_v2.json`.

| | Scored | Pass | Share | Bar | Result |
|---|---:|---:|---:|---:|---|
| C1 high water, national sites | 19 | 12 | 63% | 80% | fails; and 19 is under the floor of 20, so **inconclusive** |
| C2 low water, national sites | 17 | 10 | 59% | 80% | fails |
| C3 rise, national sites | 17 | 13 | 76% | 80% | not met (gates nothing in v2) |
| C4 Ireland, high water | 13 | 10 | 77% | 80% | fails |
| EA local gauges, high water (reported) | 35 | 18 | 51% | | |

Sixteen national sites had no other gauge within 50 km and were not scored, as the development run foretold. As
stated, nothing goes on the pages. The verdict is "inconclusive" by the floor rule. It could not have passed with
one more site: the best case is 13 of 20 (65%), against the 16 the bar needs.

### What else the gap days show (reported, not deciding)

- **tide-v1's failure repeats on unseen days.** Uncorrected, high water passes at 21 of 35 national sites (60%; it
  was 57% on the blocks), median of the site medians 10.2 minutes. Ireland 13 of 17.
- **A gauge's own offset holds on unseen days.** tide-v1 moved by the gauge's own offset from the blocks passes high
  water at 31 of 35 national sites (89%) and low water at 33 of 35 (94%); Ireland 16 of 17 at both. Median of the
  site medians 6.0 minutes, of the 90th percentiles 17.4. Failing: Bournemouth, Portrush and Lowestoft, as before,
  and Millport. This is an out-of-time check on days never opened before: at a gauge's own position, the corrected
  model tide meets tide-v1's bars.
- **The offset does not carry, even over short distances.** By the nearest donor's distance, all networks: within
  10 km 10 of 20 sites pass, 10 to 25 km 17 of 29, 25 to 50 km 13 of 18. A nearer gauge is no better.
- **How it breaks.** The donor is often a gauge in a different setting. Cromer took Great Yarmouth Haven Bridge's
  −90 minutes (a gauge up a river) and went from passing to an 82-minute error. Bournemouth took Christchurch
  harbour's −57. Weymouth took Portland harbour's −18 and failed where v1 passed. Where donor and site share open
  water, the carry helped: North Shields (24 to 5 minutes), Sheerness (21 to 10), Harwich (16 to 11), Immingham (42
  to 21, still failing). Rosslare and Wexford Harbour, 13 km apart, fail on each other's offsets.

### Decision and next

Recorded as inconclusive for tide-v2. No page change, no switch. tide-v1's verdict is unchanged.

The supported claim is narrower than a beach: the model tide corrected by a gauge's own offset gives high and low
water within tide-v1's bars **at that gauge**, on unseen days, at 31 of 35 national gauges and 16 of 17 Irish ones.
How far from a gauge that stays true is not shown: the carry across 10 km failed half the time, so "beaches close to
a gauge" (the narrower candidate named in the statement) is not supported by this read either.

Next deliverables, in order:

1. **A product question for Ethan:** show predicted high and low water *for the nearest tide gauge, by name and
   distance* on a coastal beach page ("Harwich gauge, 6 km: high water about 14:30"), the way a tide table gives a
   standard port. The claim is exactly what the read supports, at the gauge. Whether a swimmer reads a gauge's
   time as their beach's is a wording and design decision, not a statistical one.
2. **tide-v3, if beach times are still wanted:** a correction that knows the water it carries across. Candidates to
   state on their own: donors only from the same setting and water body (hand-labelled before any reading), or a
   correction to the model's M2 and S2 phase taken from each gauge's own fitted tide and carried along the coast
   rather than as one time shift. Development evidence would come from these 185 gap days and the blocks
   (seen); the unseen check would need later archive days (December 2026 onwards, read after December 2027's
   archive holds a year).
3. **Monitoring of the own-offset claim** comes free with any later read: the same frozen files on new days.

Owner: research sessions; Ethan for item 1. Milestone: item 1 raised in the PR for this read; a tide-v3 statement,
if wanted, by 31 January 2027.

### After the read: one line removed from `carry.py` (8 December 2026)

The linter found an unused import in `carry.py` (`from dipcast import tide_times as tt`). The line was removed after
the read, and nothing else in the file changed. `carry.v2.json` keeps the SHA-256 of the code that ran
(`carry.py` at `d491c3f3`); the file now hashes to `9a35c2f9…`. `carry.py score` would refuse to run now. A second
read is already blocked because `read_v2.json` exists.

## Shipped by Ethan's decision, 8 December 2026: the nearest gauge's times

Ethan chose item 1 above: "Yes, build it". Beach pages now show high and low water **at the nearest tide gauge**, named,
with its distance and the words "These are the gauge's times, not this beach's" (`src/dipcast/tide_gauge.py`;
DESIGN.md, "Tide times at the nearest gauge"). This is the claim the read supports. tide-v1's verdict (fails) and
tide-v2's (inconclusive) are unchanged, no bar is moved, and no beach's own time is shown.

- **Gauges:** the 47 national and Irish gauges whose own-offset high water passed on the unseen days
  (`data/raw/tide_gauges.json`, made by `scripts/make_tide_gauges.py` from `frozen.v1.json` and `read_v2.json`; it
  refuses to run if `tide_times.py` is not the frozen code). Low water only where the gauge passed it. EA local gauges
  are not named: their own-offset share, 24 of 37, missed the bar.
- **Beaches:** a sea square within 3 km, a passing gauge within 20 miles, and no scored gauge of any network that
  failed within 15 km (this statement's withholding rule). 440 of 853 on 8 December 2026.
- **Times:** tide-v1's turning points at the gauge's square, each moved by the gauge's own offset for high or low
  water, rounded to 5 minutes, local time, for the build's day and the next.
- **Check after shipping (monitoring, not a read):** the build's times against the measured tide from 5 to 8 December
  2026 at Leith, North Shields, Dover, Newlyn, Milford Haven and Galway Port: median errors of 3 to 11 minutes, 5 or 6
  tides a gauge.

## Days 3 to 5, 11 December 2026: the same bar holds at every lead

The pages showed two days because days 3 to 5 had not been checked (USEFUL-IDEAS, idea 8). This is that check.
Code: `scripts/tide_times/leads.py`. Result: `docs/tide-times/leads.json`.

**Why lead should not matter, and the check that it does not.** A page's times come from `tide_gauge.times`: tide-v1's
turning points at the gauge, from the frozen coefficients and the date alone, moved by the gauge's own offset. Nothing
in that sum depends on the day it is worked out. A time five days ahead is the same calculation as one for today. So a
lead is only how far the shown day is from the build's day. `tests/test_tide_gauge.py` checks this: a day's times are
the same whether the run starts on that day or four days earlier. Weather does not depend on lead either: a surge
moves the sea on the day it happens, whenever the prediction was made.

**What is not new.** The fit used the model's sea level from 5 December 2024 to 4 December 2025. The gauges' own
offsets came from the twelve blocks (5th to 19th of each month, December 2025 to November 2026). Neither used a gauge
reading from the days scored here. The gauges, matching, error and bar are tide-v1's, unchanged: `score.match` with
`carry.shifted` and the gauge's own offset, then `score.stats`. A gauge passes when its median absolute time error is
15 minutes or less, its 90th percentile 30 or less, over at least 100 tides. The 47 gauges are the ones the pages name
(`data/raw/tide_gauges.json`); low water is judged at the 46 that show it.

**Two sets of days.**

- **The gap days** (tide-v2's unseen days, 20th of a month to 4th of the next, 183 EA days and every Irish one). A build
  on each gap day shows that day and the four after it, inside the gap. Lead L is every tide at least L days into its
  gap. The shown gauges were chosen on these days, so this is a like-for-like comparison with days 1 and 2. It is not a
  new test of which gauges to show.
- **Fresh days**, read by nothing before: 5 to 9 December 2026, after the last gap day. These are 5 EA archive files
  (318 MB, one at a time) and one ERDDAP request a station for the 17 Irish gauges, a second apart. One build on
  5 December, leads 0 to 4, about 2 tides a gauge a lead. That is too few for the per-gauge bar, so the fresh days are
  pooled, as monitoring.

Lead 0 is the build's day (page day 1); leads 2 to 4 are days 3 to 5.

| Lead | Gap days: high water tides | median / 90th pct, min | low water median / 90th | gauges passing high | gauges passing low | median of gauge medians, high | Fresh: high water tides | median / 90th | low water median / 90th | median signed, high |
|---:|---:|---|---|---|---|---:|---:|---|---|---:|
| 0 | 15,942 | 6.1 / 18.5 | 6.1 / 20.1 | 47 of 47 | 46 of 46 | 5.9 | 71 | 10.3 / 19.1 | 10.5 / 17.6 | −10.1 |
| 1 | 15,090 | 6.0 / 18.5 | 6.0 / 20.1 | 47 of 47 | 46 of 46 | 5.8 | 92 | 7.3 / 14.4 | 4.0 / 13.2 | −6.6 |
| 2 | 14,041 | 6.0 / 18.5 | 5.9 / 19.9 | 47 of 47 | 46 of 46 | 5.8 | 91 | 3.6 / 7.9 | 2.5 / 10.5 | −2.7 |
| 3 | 12,973 | 5.9 / 18.5 | 5.8 / 19.8 | 47 of 47 | 46 of 46 | 5.6 | 90 | 3.0 / 8.3 | 4.9 / 10.3 | 2.0 |
| 4 | 11,913 | 5.8 / 18.5 | 5.7 / 19.7 | 47 of 47 | 46 of 46 | 5.5 | 75 | 4.8 / 11.3 | 5.2 / 12.2 | 3.8 |

High water heights, from each block's mean, as tide-v1 reported them (not deciding; the pages give no height): median
absolute error 0.135 m at lead 0 on the gap days and 0.148 m at lead 4; 0.20 m on the fresh 5 December and 0.11 m on
9 December.

**Read.** Days 3 to 5 meet the same bar as days 1 and 2: every shown gauge passes high water at every lead, and every
gauge that shows low water passes it. The gap days hardly move with lead. The small shifts come from which days of a gap
each lead includes, not from the lead. The fresh days move from day to day, worst on the build's own day: high water
came about 10 minutes before the times worked out on 5 December and about 4 minutes after on 9 December. That is the
weather of those days. The same days would score the same at any lead. All five fresh days are inside the bar, pooled.

**What follows.** The pages show five days (DESIGN.md, "Tide times at the nearest gauge, five days"). Nothing else
changes: the gauges, the withholding, the words, and the note giving each gauge's own error. The fresh-day check can be
run again on any later days by changing `FRESH` in the script.

## tide-v3: the tides the sea model leaves out. Statement, 23 December 2026

Written before tide-v3 is scored against any British gauge. An independent check of the live pages found times about 5
minutes late at 30 of 31 national gauges on 8 to 22 December. Ethan asked for the cause and a fix (23 Dec 2026).

**What is wrong.** It is not a steady lateness. Day by day the median error at the national gauges ran from 17 minutes
early on 1 December to 20 minutes late on 19 December. Seventeen Irish gauges over two years (5 Dec 2024 to 22 Dec
2026) show the same swing in bursts. Fitting this file's waves to the Irish readings of tide-v1's own fit year, and
setting them beside the model's, gives the cause. The model has the large tides right (M2, S2, N2 and K2 within 5% in
size and 3 degrees in timing) and almost lacks six smaller ones: NU2 at 0.09 of its measured size, 2N2 0.12, T2 0.06,
L2 0.28, LAM2 0.41, MU2 0.43 (medians). Together they move high water by up to 20 minutes when the tide is near neaps.

**The candidate.** Each missing wave is worked out from the large waves the model has, by the tide-raising force: the
sea's response (size and delay for a unit of force) at NU2, MU2 and 2N2 is read off a straight line in speed through N2
and M2, and at L2, LAM2 and T2 through M2 and S2. The forces are the published equilibrium sizes (Cartwright and
Tayler) and the standard astronomical arguments. The result is added to the model's own coefficient, because what the
model has there is made in shallow water, not by the missing force. **No gauge reading sets any of these numbers.**
`tide_times.py` does not change. Three ways to read the response were compared on Irish readings, 5 Dec 2024 to 4 Dec
2025; the straight line was best (90th percentile of the high water error, about its own median: 19.4 minutes live,
12.6 with it).

**The test.** National gauges, EA archive. Each gauge's own offset is learned again with tide-v3 on tide-v1's twelve
blocks (the 5th to the 19th, December 2025 to November 2026, from 23 December 2025 as the archive now starts there),
then scored on the days between them and on 5 to 21 December 2026. The live method is scored on the same days with its
own offsets learned from the same blocks. Those days have been scored before, but with the live method only.

**It replaces the live method if, on those days:** the median over the gauges of the 90th percentile error falls at
high water and at low water; no gauge now shown stops meeting tide-v1's bars (median 15 minutes, 90th percentile 30);
and the spread of the national daily median error falls. A gauge that fails today and passes with tide-v3 is reported
and not added.

### tide-v3 read, 23 December 2026: it passes, and replaces the live method

`scripts/tide_times/missing.py`, run once, on 361 of 364 days (25 July, 16 August and 20 August 2026 were not in the
archive). Offsets learned on January to November's blocks, then scored on the days between and 5 to 21 December.
`docs/tide-times/read_v3.json`. Medians over the gauges, minutes:

| | Gauges | Typical error, live | tide-v3 | 9 in 10 within, live | tide-v3 | Meet the bars, live | tide-v3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| High water, national | 35 | 5.9 | 4.4 | 18.0 | 12.2 | 31 | 33 |
| Low water, national | 35 | 5.9 | 4.7 | 20.1 | 14.4 | 33 | 33 |
| High water, Irish | 17 | 6.2 | 4.5 | 18.7 | 12.4 | 16 | 16 |
| Low water, Irish | 17 | 5.7 | 4.3 | 19.0 | 12.2 | 16 | 16 |

- **The swing shrinks.** The middle 90% of days' national medians ran from 14.8 minutes early to 14.1 late at high water, and
  now from 5.9 to 7.1. On 19 December, the worst day the check found, it goes from 20 late to 8.
- **All three conditions are met.** No gauge the site shows stops meeting the bars. Bournemouth's low water does (it is not
  shown, since its high water fails). Millport, Lowestoft and Avonmouth's low water now pass. They are not added here.
- **Irish figures lean on Irish data**: the way to read the sea's response was chosen on those gauges, in the year before these days.
- **What is left** is about 5 to 8 minutes in the worst weeks, with weather. Some is likely the L2 and MU2 waves, which are
  the least well recovered. Times are still rounded to 5 minutes and still belong to the gauge, not the beach.
- **The local EA gauges were not read again**, so which beaches get no times stays as tide-v2 left it.
- **The tide's stream** comes from the same model's currents and probably lacks the same waves. Not checked: no current
  measurement has been read. **Next:** the same sum on the stream's fits, tested against measured currents if any are open.
