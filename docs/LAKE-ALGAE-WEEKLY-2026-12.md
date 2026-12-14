# A weekly "algae likely" line from Sentinel-2: frozen candidate and 2018-19 backtest

Project ID **ALGAE-WEEK**. Written 14 December 2026, before any 2018 or 2019 outcome, sample date or image was
fetched for it. Ethan picked this as idea 9 of nine on 14 December. It follows the research workflow
([RESEARCH-WORKFLOW.md](RESEARCH-WORKFLOW.md), "Backtest instead of waiting") and the
[recovery register](RESEARCH-RECOVERY-2026-10.md). Results go below the line at the end. Nothing above the line
changes after a 2018 or 2019 outcome is seen; an amendment says what it changes and when.

## The question

Can a Sentinel-2 image from the last seven days tell a swimmer "algae is likely here" at an English lake, often enough
to be right, on two summers that played no part in building it?

The line it would support, for the Research Lab first:

> Satellite image of 6 June: algae is likely here (the water looked green from space).

or, when no usable image exists that week, "No clear satellite image this week." That is missing, not a negative. The
line never says "no algae", "clear" or anything like it. Below the threshold it says nothing about algae.

What it cannot be, whatever the result:
- **Not blue-green algae or toxins.** Sentinel-2 has no band at the phycocyanin peak. NDCI responds to chlorophyll,
  which all algae carry (#377, "Why"). The lab label below is chlorophyll, not cyanobacteria or toxin.
- **Not the whole lake, the shore or the days between images.** One reading is the median over open-water pixels
  within 1 km of the point. Scum blown onto one shore can be missed.
- **Not swimming advice.** Official notices stay first wherever they exist.

## What was known before this statement

- [#377](LAKE-ALGAE-SATELLITE-TEST-2026-10.md): NDCI against the EA sampler's visual algae check at 14 lake bathing
  waters, 2020-26. "Algae seen" AUC 0.604 [0.394, 0.746]: failed. "Objectionable" had 20 events.
- [#385](LAKE-ALGAE-INCIDENT-TEST-2026-10.md): EA harmful-algae incidents (BWQ type 014): 13 incidents at 3 water
  bodies in 2020-26, too few to judge.
- [#386](LAKE-CHLOROPHYLL-NDCI-TEST-2026-10.md): NDCI against EA lab chlorophyll (determinand 7887) at 38 lake points,
  2021-26: Spearman 0.502; failed as stated, promising.
- [#623](SATELLITE-SHORE-OUTLIERS-2026-11.md) and [#626](SATELLITE-LOW-SIGNAL-CHLOROPHYLL-2026-11.md),
  [candidates](SATELLITE-CHL-CANDIDATES-2026-11.md): big shifts at shore margins are dark-water noise. Excluding
  readings contract 1.4 marks low-signal (candidate A) raised held-out-lake skill from 0.163 to 0.306, gain +0.143
  [+0.005, +0.306], on 183 seen pairs. Model A was frozen for a shadow log
  (`data/research/satellite/chl_shadow_model.v1.json`).
- Seen while writing this (development data, 2021-26, from the published #626 rows): of the 148 unmarked paired
  samples, 46% had 20 µg/l or more. Model A's threshold for 20 µg/l flagged 29% of them; 77% of those flagged had
  20 µg/l or more, and 49% of the samples at 20 µg/l or more were flagged. These are same-day or next-day pairs on
  seen data. They are why the candidate looks worth testing, and they are not evidence for this test.

## 1. Which lakes, and the size cut

**The cut: at least 9 open-water pixels of 20 m that are not on the shore.** NDCI uses band 5 (red edge), which is
20 m. A pixel that touches the shore mixes land, shallows and water, and #623 found the big NDCI swings sit there.
#377's rule keeps "core" pixels, whose eight neighbours are all water, and needs 9 of them (0.36 ha) within 1 km of
the point; #620 kept that one-pixel margin. On a lake outline I apply it as: the lake polygon shrunk by 45 m (a 60 m
square centred on a core pixel fits inside it) must keep at least 0.36 ha within 1 km of the place. For the readings
themselves the pixel rule on the images decides, as in #377.

**Counted 14 December 2026** (offline: the EA's WFD Lake Water Bodies Cycle 3, England, OGL,
`data/raw/wfd_lakes_cycle3.geojson` in the main checkout, SHA-256 `c355d810…f1cd9f1bb287`; `spots.csv`,
`spots-osm.csv`; #377's `sizes.json`):

| Set | Count | Pass the cut |
|---|---|---|
| EA WFD lakes and reservoirs in England | 564 (545 named) | **454** (453 named): 279 heavily modified, 105 artificial, 70 natural |
| The site's listed English lake places | 37 | **31**, on 18 WFD lakes plus Colwick, Cotswold Country Park and the Serpentine (not WFD lakes; #377's image rule passes them) |

Out: the three Hampstead Heath ponds and Henleaze Lake (0 core pixels in #377), Blea Tarn (Langdale) and Carding Mill
Valley Reservoir (no WFD outline with a core within 1 km). Many WFD lakes are reservoirs with no swimming. "Where
people swim" is the 31 listed places; the 453 are where the line could be read if someone taps the lake on the map.
The full list is `docs/LAKE-ALGAE-WEEKLY-2026-12-lakes.json`.

## 2. Labels and the held-out years

**Held out: May to September 2018 and 2019.** Fixed now, before anything is built or fetched for them.

Why these years:
- `sentinel-2-c1-l2a` on Earth Search holds them, on processing baseline 05.00 (checked 14 December with three
  metadata searches at Rutland Water: 36 items May-Sep 2018, 60 in 2019; none in 2017 or 2022). The 2020-26 items the
  candidate was built on are the same collection.
- No satellite test has paired a 2018 or 2019 outcome with a reading. #377 and #385 used 2020-26, #386 and #626
  2021-26, the algae-weather exhibit was fitted on 2020-24 and read on 2025-26. Model A, its threshold and every pixel
  rule were set on 2020-26 data only.
- 2020 has no in-season lab chlorophyll (#386: routine sampling stopped in spring 2020), and 2022 has no image.

**Primary label: EA lab chlorophyll of 20 µg/l or more** (Water Quality Archive, determinand 7887, acetone extract,
µg/l, every sampling purpose) at #386's 38 points past the size rule
(`docs/LAKE-CHLOROPHYLL-NDCI-TEST-2026-10-lakes.json`), sample dated 1 May to 30 September 2018 or 2019. 20 µg/l is
my cut for "a lot of algae in the water". It is a choice, not a health threshold; a third of the 2021-26 samples at
these points reach it. A result below a reporting limit ("<x") counts as under 20 when x is 20 or less, and is left out
and counted otherwise. Two results at one point on one day: the first by time, as #386.

**Secondary label (description, decides nothing): the EA sampler's visual algae check** (determinand 4824), "some at
intervals" or "objectionable" (#377's levels 2 and 3), at the 14 lake bathing waters past #377's size rule, same
months. It is a look at the shore, not the water column, and #377 failed against it.

**Not used, and why:**
- EA harmful-algae incidents (type 014): 13 in 2020-26 at 3 water bodies (#385). Any 2018-19 incidents in #385's
  cached history are counted and reported, not scored.
- The EA's Cumbria and Lancashire blue-green algae table: no licence on the page (DATA-SOURCES rank 9). Ethan's step:
  ask the EA about reuse.
- UKCEH Bloomin' Algae: licence blocked (register, item 6). The Big Windermere Survey: a few survey days at one lake,
  none in 2018-19.

## 3. The frozen candidate

`scripts/lake_algae_weekly_candidate.py` and `data/research/lake_algae_weekly_candidate.v1.json`:

| File | SHA-256 |
|---|---|
| `scripts/lake_algae_weekly_candidate.py` | `4cc55da4fd843d45265fa0aa950fc51fe9dcbaec001c289df3951363a7654587` |
| `data/research/lake_algae_weekly_candidate.v1.json` | `71eb8a014555ff0c06055782f0e8b57fad070bde979f67e8f2d5770b21bf95b7` |

For a point on day d:
1. **Scenes:** usable under #377's rules (the point's core pixels on that tile from #386's or #377's cached masks, at
   least 80% of them clear in the scene's SCL), dated d - 6 to d, with a reading (median NDCI over clear core pixels),
   and **not marked low-signal** by contract 1.4 (median B4 + B5 under 0.015, or pixel NDCI interquartile range 0.1 or
   more). Model A is fitted on unmarked readings, so marked ones are not used.
2. **The week's image:** the latest such scene (the one the line would date). Two on one date: more clear core
   pixels, then the first item id.
3. **No such scene:** "no clear image this week": missing, left out of the score and counted as coverage.
4. **"Algae likely"** when that reading is at least **NDCI 0.1203**: where model A (log10 chlorophyll = 0.8783 +
   3.5137 × NDCI) gives 20 µg/l. Nothing was tuned on any 2018 or 2019 value.

The window looks back only, as the line would on the sample day.

## 4. The test

**Pairs.** Each primary sample (point, date) with its week's image. Samples with no image are counted, not scored.

**Measures.** Base rate: the share of pairs at 20 µg/l or more. Precision: that share among pairs flagged "algae
likely". **Lift: precision minus base rate.** Sensitivity: the share of the 20 µg/l pairs that were flagged.
Coverage: the share of samples with a week's image.

**Interval.** Cluster bootstrap over water bodies (WFD lake id; points on one lake are one cluster), drawn with
replacement, 2,000 draws, numpy `default_rng(20261214)`, 95% (2.5th to 97.5th percentile). A draw with no flagged
pair is skipped and counted.

**Gate, checked first.** At least 60 pairs, at least 10 water bodies with a pair, at least 15 flagged pairs and at
least 15 pairs at 20 µg/l or more. If any fails: **too few to judge**, and the figures are description.

**It passes if all of these hold:**
1. Lift at least **+0.15**, and the interval's lower end above 0.
2. Precision at least **0.60**: when the line says "likely", it is right more often than not, by a margin.
3. Sensitivity at least **0.40**: it catches a useful share of the high-chlorophyll weeks.
4. Leaving out each water body in turn, lift stays above 0: no single lake carries it.

Bars 1 to 3 are a convention I set now for a line a swimmer reads. They are not a measure of harm.

**Transfer check (decides scope, not pass).** The 38 points are the lakes model A was fitted on. To ask whether the
threshold carries to lakes it never saw, model A is refitted 38 times on the published #626 rows (unmarked paired
samples, 2021-26) leaving out each water body, its own 20 µg/l threshold computed, and applied to that water body's
2018-19 pairs. If that lift is at least +0.10, a pass covers the 453 qualifying lakes; if not, it covers only lakes with
EA chlorophyll points.

**Description only:**
- **The lake's own history:** "likely" when at least half the point's 2021-26 samples reached 20 µg/l. At a sampled
  lake this may well do as well as the satellite (#626: the lake's own mean beat every candidate on seasons and
  years). It is not available at the 400-odd lakes with no sampling, which is where the line would add most, so it is
  reported, not required.
- The visual-check label at the 14 bathing waters; Spearman of the week's reading with chlorophyll; results by lake
  type (shallow, deeper), by year, and by image age (0-2, 3-6 days).
- 2018-19 harmful-algae incidents, as counts.

## 5. What each outcome leads to

- **Pass:** build the weekly line for the Research Lab first, as a dated record: for each qualifying listed lake place,
  the line for each week of the latest season with readings, worded as above, with the image date, "no clear image this
  week" shown as missing, and the official notice first where one exists. A place-page line is a written proposal for
  Ethan, not built. A weekly in-season refresh at the 453 lakes needs a runner (about 5,000 requests and 1.3 GB a
  week: three scenes a lake, a third of them clear, at #377's per-scene costs); that is the named blocker, with the code built and tested up to it. The 2027 season
  runs as monitoring, with the rule: if precision on 2027 pairs falls below 0.50, the line comes off the Lab.
- **Fail with the gate met:** record what is supported (the measured precision, sensitivity and lift, with
  intervals). Next deliverable: a diagnosis of the misses (which lakes, image ages and readings), then the
  lake-anomaly candidate #626 named (the lake's training mean plus a satellite anomaly), on development years. The Lab
  keeps the dated NDCI observations it has and shows no "algae likely" line.
- **Too few:** the frozen candidate runs as a shadow log at the 38 points and 14 bathing waters from May 2027 (its own
  versioned file, never shown), read after 30 September 2027 against the same bars; and Ethan asks the EA about the
  Cumbria table, which could label more lakes.

## 6. The fetch, and its caps

All with the existing capped client (`scripts/lake_algae_sat_eval/net.py`: hosts listed, no account, stop on 429 or
5xx, ledger per step); the Earth Search STAC API one request a second; the public COG bucket 16 reads at a time (#377's
A1). Written now, before any request:

| Step | What | Cap (requests, bytes) |
|---|---|---|
| `dates` | EA sample dates only (results dropped as each row is read, `wqa_meta.keep_only`): 7887 at the 40 points, 4824 at the 18 lake bathing waters, 24 Apr 2018 to 30 Sep 2019 | 150, 30 MB |
| `items` | STAC items over each point, 24 Apr to 30 Sep 2018 and 2019 | 400, 400 MB |
| `scl` | SCL windows of items dated in the 7 days to a sample date, on a tile where the point has a core | 10,000, 600 MB |
| `bands` | B4 and B5 of the usable scenes among them | 5,000, 2.5 GiB |
| `labels` | the EA results, after the readings file is hashed and committed | 150, 30 MB |

Sizes are estimated in an amendment after `dates` and `items` (counts only, no outcome) and before any band read.
**A dropped connection with no HTTP status is retried once for that request**; a second drop on the same request, or
any HTTP error, stops the step, and the step can be run again to resume from its cache. Pixels stay in a private cache
outside git (`~/Documents/GitHub/swimsignal-private/lake-algae-weekly/`); only readings and the score are published.
This Mac has 22 GiB free; the stored windows are small (about 0.1 MB a scene).

Order: statement pushed; `dates`, `items`, `scl`, `bands`; readings computed and their SHA-256 committed; only then
`labels` and `score`, once. The cached #386 and #377 masks, items and features are read only, fingerprinted before
and after each step.

### Amendment 1 (14 December 2026, after `dates`, `items` and `scl`, before any band read or label)

Counts only; no 2018 or 2019 result or band value has been read.
- `dates`: 57 requests, 0.4 MB. **309 lab chlorophyll sample dates at 33 of the 38 points**, and 324 visual checks at
  8 of the 14 bathing waters, May to September 2018-19. The service answers HTTP 204 for a point with no sample in the
  range; the script now reads that as an empty page (it is counted in the ledger), where the shared client would have
  stopped. Nothing else about the stop rules changed.
- `items`: 82 requests, 79 MB. 1,757 scenes dated in the 7 days to a sample date, on a tile with a core, at 41 sites.
  Every window lines up with the cached 2020-26 mask on its tile (the step stops otherwise).
- `scl`: 3,708 requests, 55 MB, no retry needed. **371 of the 1,757 scenes are usable** (182 in 2018, 189 in 2019).
- `bands`, estimate: 371 scenes at about 5 requests and 2.6 MB each, about 1,900 requests and 1 GB, inside the caps.
- The read-only inputs' fingerprint (`f00df04b…dd675529`) was the same before and after each step.
- A fix to my own code, not to any rule: the SCL step first reloaded each site's item list once per scene, which made
  it crawl; I stopped my run before any window was read and now load each list once.

### Amendment 2 (14 December 2026, after `bands` and `readings`, before any label)

- `bands`: 1,604 requests, 864,301,830 bytes (824 MiB), no retry needed. The private cache is 116 MB.
- `readings`: 1,757 scenes, 371 usable, 371 with a reading; 88 of them marked low-signal by contract 1.4.
  **`readings.parquet` SHA-256 `f1c1e9ef4bf5d2204b724c7361bf4910868569812b6c588542a0a83f4cbae045`**, committed here
  before `labels` runs. `labels` and `score` refuse to run if it, or either candidate hash, differs.
- Fingerprint of the read-only inputs unchanged.

---

## Results

Scored once on 14 December 2026, after amendment 2 (`ec7bd14f`). `labels`: 52 requests, 0.4 MB, 893 rows, SHA-256
`2c0c78764da54d7d92c75dbf1e6d38c668f10e5d4e93652462cec15e199557eb`. The first `score` run stopped on a bug in the
description-only visual-check code (the levels map gives pairs, not numbers) before it wrote or printed anything; I
fixed that line and ran it again. Nothing about the candidate, the label, the pairing or the bars changed. Full
output: [`LAKE-ALGAE-WEEKLY-2026-12-score.json`](LAKE-ALGAE-WEEKLY-2026-12-score.json), every pair included.

**Verdict: passes as stated.** Gate met; all four conditions hold; the transfer check holds.

| Measure | 2018-19, held out | Bar |
|---|---|---|
| Samples / with a week's image | 309 / **85** (coverage 28%) at 30 water bodies | gate 60 pairs, 10 water bodies |
| Flagged "algae likely" / at 20 µg/l or more | 25 / 52 | gate 15 / 15 |
| Base rate | 0.61 | |
| **Precision** | **0.88** (22 of 25), interval 0.67 to 1.00 | at least 0.60 |
| **Lift** | **+0.27**, interval +0.09 to +0.41 | at least +0.15, lower end above 0 |
| **Sensitivity** | **0.42** (22 of 52), interval 0.19 to 0.68 | at least 0.40 |
| Leaving out each water body | lift +0.25 to +0.31 | above 0 every time |
| Transfer (threshold refitted without the lake) | lift +0.27 (thresholds 0.112 to 0.127) | at least +0.10 |

The transfer figures equal the primary ones. That is real, not a fault: I checked the five scored readings between
0.105 and 0.135, and none falls on the other side of its own lake's refitted threshold.

### What weakens it (description; decides nothing, and the verdict above stands)

- **It leans on the Norfolk Broads.** 19 of the 25 flagged pairs are at Broads. Four of the flagged water bodies,
  Ormesby, Ormesby Little, Rollesby and Filby Broads, are the connected Trinity Broads, which the pre-stated cluster
  rule (WFD lake id) counts as four lakes. Counted as one cluster, a check I chose after seeing the result, the lift
  interval is −0.03 to +0.41. Leaving those four out: precision 0.77 (10 of 13), lift +0.21, sensitivity 0.28.
  Outside all Broads: precision 0.67 (4 of 6), sensitivity 0.17.
- **Deeper lakes barely tested.** 25 pairs, 5 at 20 µg/l or more, 2 flagged (1 right). The Lake District places sit in
  this group, so at them the line rests on the shallow-lake evidence.
- **Most weeks have no clear image.** 72% of samples had no usable, unmarked scene in the 7 days before.
- **Image age.** Images 0-2 days old: lift +0.10 (40 pairs); 3-6 days: +0.43 (45 pairs). No sign that older images
  are worse here, which I did not expect; with these counts it says little.
- **By year.** 2018: precision 0.87 (15 flagged), sensitivity 0.52. 2019: precision 0.90 (10 flagged), sensitivity 0.33.
- **The lake's own history** (likely when half its 2021-26 samples reached 20 µg/l) does nearly as well where it
  exists: precision 0.80, lift +0.18, sensitivity 0.67. It exists only at the 38 sampled points.
- **The sampler's visual check** (14 bathing waters, 90 pairs at 5 of them): 3 flagged, 1 with algae at "some" or
  more. As in #377, NDCI says little about what the sampler sees at the shore.
- Spearman of the week's reading with chlorophyll: 0.60. No harmful-algae incident in 2018-19 in #385's history.

### What this supports

On two summers it never saw, at EA-sampled English lakes, when the latest clear image of the week was at NDCI 0.1203 or
more, the lab found 20 µg/l of chlorophyll or more 22 times in 25. It said so in about 4 of every 10 high-chlorophyll
weeks that had an image, and most weeks had none. The evidence is strongest at shallow lowland lakes, the Broads
above all, and thin at deep lakes. It supports a dated, positive-only line, "algae likely", never a negative one. It
is chlorophyll, not blue-green algae and not toxins.

### What happens next (section 5, pass)

- **Built in this PR:** the Research Lab line, on exhibit 9, for the 2026 season at the listed lake places on WFD
  lakes (see "The Lab line" below).
- **A proposal for Ethan, not built:** a place-page line (below).
- **Named blocker:** a weekly in-season refresh needs a runner (about 5,000 requests and 1.3 GB a week at the 453
  lakes; less at the listed places). The code reads one season on demand; a scheduled job is Ethan's decision.
- **Monitoring in 2027:** the frozen candidate runs at the 38 points and 14 bathing waters; if precision on 2027 pairs
  falls below 0.50, the line comes off the Lab. Because of the Broads, the 2027 read also reports precision outside the
  Broads, as description.

## The Lab line

Built 14 December 2026, after the read; not part of the test. Research Lab exhibit 9, section 3 (DESIGN.md, "Algae
from space, week by week"), from `prototypes/research-lab/algae-weather/space.json`, made by
`scripts/lake_algae_weekly.py season-items`, `season-scl`, `season-bands` and `lab`.

- **Places:** the 28 listed lake places on a WFD lake that passes the size cut. Masks: #377's cached cores at the 11
  lake bathing waters; at the other 17, #377's rule on the 2026 season's SCL stack alone (one season, not seven).
- **Weeks:** each Sunday from 3 May to 27 September 2026 (22), with the frozen candidate's rule.
- **Fetch:** 17 searches (29 MB), 4,292 SCL requests (62 MB), 1,818 band requests (1,013,255,805 bytes, 966 MiB),
  inside the caps written in the script (200 / 300 MB, 8,000 / 200 MB, 5,000 / 2.5 GiB). Bands are read newest first
  within each week and stop at the first unmarked reading, in 5 rounds. Read-only fingerprint unchanged.
- **What it shows:** 23 of the 28 places have readings; 506 place-weeks; 251 with a clear image, 255 with none; **12
  "algae likely"**: Frensham Great Pond 7 (every image from 9 July to 22 September), and one each at Crummock Water,
  Bassenthwaite Lake, Rydal Water, Derwent Water (Calfclose Bay) and Hatchmere.
- **No reading at 5 places:** Ullswater at Glenridding and at Pooley Bridge, Buttermere, Semerwater and Elter Water.
  The image rule reads open water within 300 m of the place's map point; these points sit up to 600 m from the water,
  or the water there is narrow. The page says so for each.
- **Frensham, description only:** the EA's harmful-algae incident there opened on 19 June 2026 (#385). The line's
  first "likely" is the image of 9 July; the images of 19 and 24 June were under the threshold. A seen 2026 case,
  not evidence for the test.
- **Checked** in a local preview (Chrome, 1,440 and 375 px): Frensham opened from `#space=`, both sections keep their
  own hash keys, no sideways scroll on the phone, no console error from these files (the two 404s are `refresh.json`
  and `places.json`, which only a site build writes). **Not checked:** a full site build, Safari, a screen reader.
