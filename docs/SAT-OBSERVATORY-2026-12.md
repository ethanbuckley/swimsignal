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
- **Delay:** catalogue `created` (or, where absent, `published`) minus sensing `datetime`, per scene, in hours;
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

## Results

(Written after the runs.)
