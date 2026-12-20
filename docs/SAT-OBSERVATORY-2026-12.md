# Multi-satellite lake observatory and fresh lake temperature: statement and results

Project ID **SAT-OBSERVATORY** (tracks A and C of the satellite programme Ethan set on 20 December 2026). Written
20 December 2026 against main `de446ce2`. Sections 1 to 6 are committed and pushed **before any image or quality
band is read** for this work. Only catalogue listings had run (7 requests, 1.8 MB, collection descriptions only).
Results go under "Results". A change after a result is seen is a dated amendment, with both versions kept.

This is **observation and access research**. It changes no page, issued estimate, switch, frozen window, the 2027
primary evaluation, or the protocols of #964, #971, #980, #982 and #986. Nothing here is a chlorophyll, toxin,
E. coli or swimming-safety claim. Missing imagery is never a negative observation.

Code: `scripts/sat_observatory/`. Tests: `tests/test_sat_observatory.py`.

## 1. Questions

**Track A (lake observatory).** For Coniston Water, Derwent Water and Windermere (north and south basins, two WFD
outlines), over the 12 months 1 December 2025 to 30 November 2026:

1. On how many days did each source see each outline at all (footprint holding the whole outline)?
2. On how many of those days was the view usable under a fixed quality rule (section 3)?
3. How long after the pass could a free, anonymous user first get it (catalogue time minus sensing time), measured on
   the most recent 90 days (16 September to 15 December 2026), because older catalogue times can reflect reprocessing?
4. Does Landsat add colour dates that Sentinel-2 does not already give, once Landsat's aerosol flags are applied?
5. Can Sentinel-3 OLCI (300 m) resolve each lake: how many whole-water pixels, with and without a one-pixel margin
   for blur and shore light?

**Track C (fresh lake temperature).** Is there a zero-cost source of lake surface temperature that is fresher than
Landsat on Planetary Computer (a median 10 to 12 days late, #964) and fine enough for the listed lakes?

## 2. Sources

| Source | Catalogue (anonymous) | What it measures | Used for |
|---|---|---|---|
| Sentinel-2 MSI L2A, Collection 1 | Earth Search `sentinel-2-c1-l2a` | Surface reflectance, 10 to 60 m; scene classes (SCL) at 20 m | A1-A4 |
| Landsat 8 and 9, Collection 2 Level 2 | Planetary Computer `landsat-c2-l2` | Surface reflectance 30 m; surface temperature (100 m sensor on a 30 m grid); QA_PIXEL; SR_QA_AEROSOL | A1-A4, C |
| Sentinel-1 RTC | Planetary Computer `sentinel-1-rtc` | C-band radar backscatter (surface roughness and geometry, not colour) | A1, A3 (metadata only) |
| Sentinel-3 OLCI Level 2 water, full resolution | Planetary Computer `sentinel-3-olci-wfr-l2-netcdf`; CDSE STAC (search only) | Water-leaving reflectance, 300 m | A1, A3, A5 |
| Sentinel-3 SLSTR Level 2 LST | Planetary Computer `sentinel-3-slstr-lst-l2-netcdf` | Skin temperature, 1 km | C (metadata, geometry) |
| MODIS Terra and Aqua MOD11A1 / MYD11A1 v6.1 | Planetary Computer `modis-11A1-061` | Daily skin temperature, about 1 km | C |
| Landsat at source | USGS STAC server `landsatlook.usgs.gov` (search only) | Same Landsat products, USGS's own catalogue times | C (is USGS faster than Planetary Computer?) |

No account, key or credential is used. Ethan's Copernicus account is not used: the CDSE catalogue is searched
anonymously and nothing is downloaded from it. Licences are checked and recorded in the results, including commercial
reuse.

## 3. Rules, fixed before any read

Outlines: `data/processed/lakes.parquet` (WFD, EPSG:27700): Coniston `GB31229321`, Derwent `GB31228965`, Windermere
north `GB31247007`, south `GB31247008`. A scene counts for an outline only if its footprint holds the whole outline.
One row per source, outline and UTC day: the best scene that day.

- **Sentinel-2, usable:** #986's picture rule, unchanged: at least 9 in 10 of the 20 m SCL pixels whose centre is
  inside the outline are in the clear classes (2 dark, 4 vegetation, 5 bare, 6 water, 7 unclassified), with at least
  25 pixels inside.
- **Landsat, quality-clear:** of the 30 m QA_PIXEL pixels inside the outline shrunk by 30 m, at least 9 in 10 are
  clear water (bit 7 set; bits 0 to 5 unset: fill, dilated cloud, cirrus, cloud, cloud shadow, snow), with at least 25.
- **Landsat, colour-usable:** quality-clear, and at least half of those clear-water pixels have an aerosol level
  (SR_QA_AEROSOL bits 6-7) below "high". The share with the "valid aerosol retrieval" bit (1) set and the share
  interpolated (bit 5) are reported, not used to decide.
- **Landsat adds a colour date** when it is colour-usable on a day with no usable Sentinel-2 view of that outline on
  the same day or the day before or after.
- **Sentinel-1 and Sentinel-3:** metadata only (footprint, sensing time, catalogue time, orbit). No pixel is read, so
  no usable-day count is claimed for them; radar dates are only "dates with radar data".
- **Delay:** catalogue `created` (or, where absent, `published`; always `published` for Copernicus Data Space, whose `created` can precede sensing) minus sensing `datetime`, per scene, in hours;
  reported as median, 10th and 90th percentile. A catalogue time is when the record was written, an upper bound on
  when a user could first find it.
- **OLCI geometry (A5):** `scripts/sat_observatory/geometry.py`, offline; a square of the nominal pixel size on a
  regular grid, counted "pure" when wholly inside the outline and "pure + margin" when still inside after growing by
  one pixel; the mean over 16 grid shifts. An upper bound for a nadir view.

**Track C, fixed now.**

- **Geometry gate.** A source is a candidate for a lake only if that lake holds at least **4 pure + margin pixels**
  at the source's nominal pixel size. Below that, every reading is mixed with shore, and the source is reported as
  unable to resolve the lake, without a match-up.
- **Freshness.** A candidate must be fresher than Planetary Computer Landsat: median delay under 3 days on the
  recent 90 days.
- **Match-up, if any source passes both:** same-day Environment Agency lake readings already used by #964 (seen data;
  development evidence), with the same lake-day definition and statistics as #964 section 3, and, on the same
  lake-days, the live lake estimate (#964's `live_context`) and **persistence** (the lake's previous EA reading,
  carried forward, at most 30 days old). The comparison that matters is against the live estimate and persistence,
  not only the gap to the EA reading.
- **Mixed-pixel check, whatever the gate says:** at Windermere north (the largest listed lake with EA readings),
  MODIS daytime LST from the one 1 km pixel holding the most water, on EA lake-days from 2018 to 2026, scored as above
  and labelled **diagnostic**: it shows how much shore contamination costs, not a candidate.
- **No new forecast or line** comes from Track C. Any candidate that looks useful goes to a separate frozen statement
  with a prospective or untouched evaluation, as AGENTS.md requires. #971's verdict and #982's 2027 protocol are
  unchanged and not re-scored.

## 4. What is not done

No full scenes are downloaded; reads are windowed byte ranges of cloud-optimised files. No Sentinel-3 netCDF is read
(no windowed reader here; a file size is measured with one request instead). No scheduled job, Worker or switch.

## 5. Caps

All requests go through `scripts/sat_observatory/satnet.py`: allowed hosts only, https, no credential header, one JSON
line per request in a ledger (URL without the Planetary Computer SAS token), stop on 429, any 5xx or any status other
than 200/206, nothing retried. **Session budget for every track of the programme together: 500 MB and 20,000
requests.** Track A and C per-run cap: 3,000 requests and 200 MB.

Estimate before any read: metadata searches about 60 requests and 15 MB; Sentinel-2 SCL windows about 4 outlines x
150 scenes x (header 16 KB + 1-2 tiles), about 60 MB; Landsat QA and aerosol about 4 x 45 x 3 reads x 30 KB, about
20 MB; MODIS diagnostic about 250 lake-days x (header + tile) x 2 bands, about 40 MB. Total about **140 MB**.

## 6. What happens with each answer

- A Sentinel-2 or Landsat usable-day timeline that is correct and tested becomes a data file and a dated,
  source-labelled research view; a product view needs a separate review against `docs/DESIGN.md`.
- If Landsat adds no colour date after aerosol screening, the observatory keeps Landsat for temperature only.
- If OLCI holds fewer than 4 pure + margin pixels at a lake, OLCI is not shown for that lake.
- If no Track C source passes the gate and freshness, the record says so, names the source that would (and its cost or
  access), and the existing Landsat line (#980) stays as the dated reading.

## Run log

1. 20 December: collection listings, 7 requests, 1.8 MB. Statement written before any read.
2. Catalogue searches (22 requests, 20.6 MB), then the Sentinel-2 search again to keep each asset's grid
   (`proj:transform`; 5 requests, 10.1 MB). My client was first shadowed by the older harness's `net.py` on the import
   path and refused every Planetary Computer request before sending it; renamed `satnet.py`. No result was seen.
3. Landsat quality reads (613 requests, 4.0 MB) and Sentinel-2 SCL reads (2,175 requests, 39.4 MB); no read failed.
4. **Amendment A1, before any MODIS value was read (one header test, 3 requests, 50 KB):** the MODIS diagnostic uses
   **Terra (MOD11A1) as primary** (10:30 local pass, nearer the EA sampling time and Landsat's), **Aqua (MYD11A1)
   reported apart**; a value counts when `QC_Day` bits 0-1 are 0 (good) or 1 (other quality, LST produced), with
   good-only as a sensitivity; LST = value x 0.02 K, 0 is no data. The pixel is the 1 km sinusoidal cell with the
   largest share of the outline's area, fixed for all days. Uncertainty: 2,000 bootstrap draws over calendar years,
   seed 20261220. Copernicus Data Space `created` is not a catalogue time for Sentinel-1 (it precedes sensing), so CDSE
   delays use `published`.

5. MODIS diagnostic: 372 requests, 8.3 MB (one fix before any value was used: some search results had no grid, so
   the tile h17v03's fixed grid is used and other tiles are skipped). Score offline; the cached EA files and the lake
   outlines hashed before and after: unchanged.
6. Freshness at search time (20 December, 14:13 UTC), one search per catalogue for 10 to 20 December: 11 requests.
7. **Legend audit (20 December, after the results; wording and display only, no request, no number above changed).**
   Ethan asked for the research view's legend to be checked against the code before release. The first legend
   overstated four things: "a clear view of the whole lake" (the rule allows 1 in 10 cells cloudy, Landsat leaves out
   a 30 m shore strip, and the flags themselves miss some haze); "pass, not clear" (it also held 158 lake-days whose
   scene was too cloudy to read: Sentinel-2 tiles at 98% or more, two Landsat scenes at 100%); "no pass over the whole lake" (it also held 51 Landsat
   lake-days when a scene crossed only part of a Windermere basin); and radar marks read as passes when no radar pixel
   was opened. The day file now carries part-only days (`partial`, from the cached footprints) and a `states` block,
   and the view draws five optical states (below). In the same exhibit, the Rutland pass note said "29 dates in the
   fortnight"; the 29 dates run from 20 October to 14 December 2026 across eight weekly runs. It now names that range.

All Track A and C runs: about 4,000 requests and 90 MB. With Track B (130 MB, ProjectGalileo) the session used
about 220 MB of its 500 MB budget. *(Corrected in item 10: about 3,000 requests and 83 MB for Tracks A and C.)* Numbers: `data/research/sat_observatory.v1.json`; per-day table:
`data/research/sat_observatory_days.v1.json`.

## Results (20 December 2026)

Everything below is **established** from the reads and catalogue records unless marked *inferred*. Development
evidence where EA readings are used (seen data). No result here is a chlorophyll, toxin or safety claim.

### A1-A2. How often each source saw each lake, 1 Dec 2025 to 30 Nov 2026

| Lake | S2 days seen | S2 read (cloud < 98%) | **S2 usable** | Landsat days seen | Landsat quality-clear | Landsat colour-usable | S1 radar days | OLCI days (Planetary Computer) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Coniston Water | 174 | 127 | **23** | 77 | 6 | 6 | 196 | 122 |
| Derwent Water | 174 | 127 | **27** | 77 | 5 | 3 | 237 | 123 |
| Windermere north | 174 | 143 | **23** | 45 | 3 | 3 | 206 | 122 |
| Windermere south | 174 | 143 | **23** | 40 | 4 | 3 | 210 | 122 |

A usable Sentinel-2 view came on about 1 day in 15. The longest run with no usable Sentinel-2 view was 42 to 69 days
(Coniston 69, from late January). Radar dates are dates with data, not usable colour: radar sees surface roughness,
not colour.

### What the strips measure (research view, Lab exhibit 1 section 6)

Each mark is an **acquisition date** (UTC, the catalogue item's `datetime`). When the picture became available is the
separate delay in A3; the strips say nothing about it.

| State (optical rows) | What it establishes | What it does not |
|---|---|---|
| Clear by the rule (filled) | The quality layer was read at every cell whose centre lies inside the outline (not a sample). Sentinel-2 SCL, 20 m: at least 9 in 10 cells in classes 2, 4, 5, 6, 7 and 25 cells or more. Landsat QA_PIXEL, 30 m, outline shrunk 30 m: at least 9 in 10 cells clear water and 25 or more, and SR_QA_AEROSOL not high on half or more of those | That the whole lake was clear: up to 1 in 10 cells may be cloud, shadow or missing; SCL misses some thin cloud and haze; cells straddling the shore count when their centre is inside; Landsat aerosol is mostly interpolated (A4) |
| Checked, rule not met (pale) | A footprint contained the outline, the layer was read, the rule failed | That the lake was fully cloud-covered: it may have been 80% clear |
| Covered, not checked (short pale) | A footprint contained the outline; the tile's own cloud cover was 98% or more (Sentinel-2) or 100% (Landsat), so the lake was not read. 47 or 31 Sentinel-2 days a lake, 1 Landsat day at Coniston and Derwent | Anything about the lake that day |
| Part of the lake only (short dark) | Footprints that day crossed the outline but none contained it. Landsat: Windermere north 33 days, south 18; Sentinel-2: none | Anything: nothing was read |
| No picture in the catalogue (hatched) | No item in the searched collection crossed the outline that day. The search used a box around all four lakes with no cloud filter; Landsat 7 was not searched | That no satellite passed: other collections and copies were not searched |
| Radar row | Tall mark: a Sentinel-1 RTC footprint contained the outline; short mark: part only (Coniston 41, Windermere north 31, south 27) | Any radar measurement: no radar pixel was read |

Footprints are the catalogue's polygons, not a pixel check; no-data cells inside a "covered" footprint count as not
clear when read. No state is an algae, toxin or swimming-safety reading. A day without a clear view is unknown.
Tests: `tests/test_sat_observatory.py`, the boundary tests (exactly 9 in 10, exactly 25 cells, a cell centre on the
outline, a footprint only touching the outline, part and whole cover on one day, exactly half low aerosol).

### A3. Delay from pass to catalogue

| Source and copy | Median | 10th to 90th percentile | Free and anonymous? |
|---|---:|---|---|
| Sentinel-2 L2A, Earth Search | 4.7 h | 2.8 to 8.0 h (n 107) | yes |
| Landsat C2 L2, Planetary Computer | **15.1 days** | 3.9 to 24.7 days (n 24) | yes |
| Landsat C2 L2, USGS's own catalogue (processing date in the scene ID) | 6 days | (n 25) | **no**: download needs a USGS login (HTTP 302 to ers.cr.usgs.gov) or a requester-pays bucket |
| Sentinel-3 OLCI water, Copernicus near-real-time | 2.1 h | 2.0 to 6.2 h (n 86) | **no**: CDSE download needs a login (search is anonymous) |
| Sentinel-3 OLCI water, Copernicus non-time-critical | 30.1 h | 29.1 to 50.2 h (n 53) | the copy on Planetary Computer is anonymous; its own ingest delay is not recorded |
| Sentinel-3 SLSTR LST, near-real-time / non-time-critical | 2.5 h / 37.5 h | | as OLCI |
| Sentinel-1 GRD, Copernicus | 1.0 h | 0.8 to 1.3 h (n 20) | no (login); Planetary Computer's RTC copy has no ingest time recorded |

Newest item at search time (20 December, 14:13 UTC). This is the age of the newest pass each copy held, not a
measured ingest delay: it mixes pass timing with ingest. Planetary
Computer SLSTR 40 h, OLCI 51 h, Sentinel-1 RTC 32 h (no pass since), MODIS daily product 86 h from the start of its day;
Copernicus near-real-time Sentinel-3 3 to 4 h. Landsat on Planetary Computer had nothing newer than 24 November.

### A4. Does Landsat add colour dates?

Barely. Days on which Landsat was colour-usable with no usable Sentinel-2 view the day before, on the day or the day
after: **Coniston 2** (3 March, 28 September), **Windermere north 1** (8 June), Derwent 0, Windermere south 0. On the
quality-clear rule alone (no aerosol rule) Derwent and Windermere south gain one each. The aerosol screen is weak
over water: on quality-clear days only 0.02% to 8.4% of the lake's pixels had the "valid aerosol retrieval" bit, and
about 89% were interpolated. So "aerosol not high" is mostly an interpolated value, not a retrieval over the lake.
Landsat's main use stays temperature.

### A5. Can Sentinel-3 OLCI resolve the lakes?

Not under section 6's rule. Whole-water 300 m pixels with a one-pixel margin: Windermere north 3.6, Derwent 3.7,
Coniston 0, Windermere south 0 (without the margin: 50, 31, 21, 27). All are under 4, so OLCI is not shown for any of
these four outlines. Some whole-water pixels fit (21 to 50 with no margin), but the rule keeps a one-pixel margin from
the shore against blur and shore light, and fewer than 4 pass it. Across England, the largest lakes
reach 4 or more margin pixels at 300 m only at Rutland Water (7.1), Kielder (6.6) and Grafham Water (14.4)
(`geometry.py --min-area 2`). *(Corrected in item 9: five lakes, adding Chew Valley and Hanningfield.)*

### Track C. A fresher lake temperature than Landsat?

**No free source passes both gates for any listed English lake.**

- **Geometry gate, 1 km (MODIS, Sentinel-3 SLSTR):** no English lake has a single 1 km pixel with a one-pixel
  margin. The best without a margin is Grafham Water at 4.4 whole pixels; Windermere north 0.4. *(Corrected in item 9: Grafham 1.0, Windermere north 0.3.)*
- **VIIRS 375 m:** Windermere north 0.4 and Derwent 0.6 margin pixels; fails too. *(Corrected in item 9: Grafham Water reaches 4.4.)* It is also not on any free
  anonymous windowed store checked; NOAA's open buckets hold whole swath files of tens of MB each (*inferred* from
  their listing structure, not measured here).
- **Freshness:** Planetary Computer's SLSTR runs 40 h or more behind and MODIS about 2.5 days or more after its day ends.
  That is faster than Landsat (15 days) but fails geometry. The fast Copernicus copies need a login.
- **Mixed-pixel diagnostic (Windermere north, 2018-2026, the 1 km cell with the most water: 88% water):** MODIS Terra
  had a value on 45 of 169 EA lake-days (cloud removes the rest). On those days:

| On the same 45 lake-days | Mean gap | RMSE | Within 2 °C |
|---|---:|---:|---:|
| MODIS Terra, best cell | -0.83 | **3.19** | 49% |
| Live lake estimate | -0.77 | 2.05 | 73% |
| Persistence (previous EA reading, 30 days or less; 42 days) | -0.25 | 2.38 | 64% |

  RMSE MODIS minus live **+1.13 (+0.61 to +2.25)**, minus persistence +0.84 (-0.06 to +1.47), over 8 years. Removing
  MODIS's own mean gap (leave-one-year-out, exploratory) leaves +1.08 (+0.60 to +2.18). Aqua was no better (+0.83,
  -0.32 to +1.99, 30 days). Good-quality-only flags leave 16 Terra days: +0.0 (-0.5 to +2.2), too few to read. Winter
  readings were 4.5 °C too cold on 5 days, as expected from a cold shore mixed into the cell.

So a 1 km satellite reading at Windermere is worse than the live estimate, and does not beat simply carrying the last
reading forward. #971's verdict and #982's 2027 protocol are untouched; nothing here re-scores them.

### What this means

1. **For the lake page:** Sentinel-2 remains the only useful free colour source at these lakes, and it delivers a
   usable view about once a fortnight, less in winter. The existing picture rule (#986) is right not to explain gaps.
2. **Landsat as a colour source adds 0 to 2 dates a year** at these lakes, on a weak aerosol basis. Not worth adding
   to the picture.
3. **Sentinel-3 OLCI cannot resolve these four outlines.** It could at Rutland Water (7.1 margin pixels), Kielder
   and Grafham. Rutland has two SwimSignal places (Whitwell Creek and Sykes Lane, both mapped to its outline by #964's
   rule; checked). Kielder and Grafham have none. So the next OLCI step is a Rutland-only screen: real OLCI pixel
   grid over the outline, its quality flags, usable days against Sentinel-2's, and a match-up with EA chlorophyll
   samples at Rutland if there are enough. Reading OLCI needs a windowed netCDF reader (not in the repository's
   environment; `h5py` is missing) or a whole variable file per granule.
4. **No faster free lake temperature exists for English lakes.** The only route to fresher Landsat is USGS's own copy
   (a median 6 days, not 15), which needs a USGS account. That is Ethan's decision; no account was applied for.
5. **Loch Lomond** (seven SwimSignal places, several km wide) is the one listed lake a 1 km sensor could resolve. The
   repository has no Scottish lake outline, so the pilot there was not run. Next step: an OGL outline for Loch Lomond
   (OS Open Zoomstack or similar), then the same MODIS and SLSTR screen. No independent temperature readings for the
   loch were found in the caches.

### Known failed or weak results kept

- #964: Landsat surface temperature, 92 lake-days, too few to judge. #971: satellite-corrected estimate fails.
  #982: 2027 test frozen. All unchanged.
- The 17 December access screen (June 2025, three lakes, nine-pixel patches) found one extra Landsat candidate,
  rejected for aerosol. This 12-month whole-outline screen finds 0 to 2 a lake on a weaker aerosol rule.

## Corrections after review (20 December 2026)

8. The Lab table said OLCI could show nothing because "every pixel mixes shore and water". A5 says 21 to 50 whole-water
   pixels fit with no margin and fewer than 4 survive the one-pixel margin the rule requires. The table and A5 now say
   that, with the counts read from `sat_observatory.v1.json`. The table's single "typical wait (free copy)" column put
   Copernicus's own publication delay (login needed to download) under the free copy. It now has two columns: the
   median delay at the source, and the anonymous copy, measured only for Sentinel-2 (Earth Search) and Landsat
   (Planetary Computer); for the other Planetary Computer copies, whose ingest time is not recorded, it gives only the
   newest item's age at one search. The A3 note that called those ages "a lower bound" on staleness was wrong (an age
   mixes pass timing with ingest) and is reworded. Tests: `test_olci_row_states_margin_rule`,
   `test_table_separates_source_and_free_copy`.

9. Second review (cross-PR review session, head 0500bb7). The England-wide pixel counts were from an uncommitted run.
   They are now committed: `data/research/sat_observatory_geometry_england.v1.json` (`geometry.py --min-area 2`, 27
   lakes). Re-reading them found three errors in this record, corrected here and left in place above:
   - A5 named three lakes reaching 4 or more OLCI margin pixels. There are five: Grafham Water 14.4, Rutland Water 7.1,
     Kielder 6.6, **Chew Valley lake 5.2** and **Hanningfield Reservoir 4.2**. Neither added lake has a SwimSignal place
     (checked in `lake_observations.v1.json`), so the Rutland-first choice stands.
   - Track C said the best 1 km count without a margin was "Grafham Water at 4.4 whole pixels; Windermere north 0.4".
     The file gives **Grafham 1.0 and Windermere north 0.3**. The 4.4 was Grafham's VIIRS 375 m count with a margin,
     and the 0.4 was Windermere north's VIIRS count.
   - So **VIIRS 375 m passes the 4-pixel rule at one English lake, Grafham Water (4.4)**. The next best is Chew Valley
     at 1.1. Track C's verdict still holds, because VIIRS fails the access gate: no free anonymous windowed copy was
     found. But "fails too" was true only of the lakes it named.
   - Delay method: Copernicus Data Space rows use `published`, not `created`. `created` can come before sensing
     (Sentinel-1 median about -0.1 h). The run log said so; the method line now says so too.
   - The Lab note no longer calls every wait a median from the pass to the catalogue. It now says which are medians,
     which are one search's newest-item age, and that the USGS figure is the processing date in the scene name.

10. Independent review (20 December 2026). The request and byte figures above were wrong. `sat_observatory.v1.json`
    reports 4,916 requests and 253.8 MB because it totals the whole shared ledger (`scratchpad/obs/ledger.jsonl`),
    which also holds SAT-SKY's MODIS reads (1,800 requests, 41.1 MB) and ProjectGalileo's IMERG reads (100 requests,
    130.1 MB). By host, Tracks A and C used about 3,000 requests and 83 MB. Every ledger of the programme together
    (this one, SAT-SUN's two ECMWF ledgers of 8.2 and 40.8 MB, and SAT-RUTLAND's 168.7 MB) comes to about **472 MB**,
    under the 500 MB budget. The "about 220 MB" figure was written before SAT-SUN and SAT-RUTLAND ran and was never
    updated.
