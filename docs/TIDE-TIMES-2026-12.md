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
