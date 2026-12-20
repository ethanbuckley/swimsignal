# SAT-RUTLAND: can Sentinel-3 OLCI see Rutland Water, and does it add colour days?

Written 20 December 2026, **before any OLCI pixel value is read**. Satellite programme, follow-up 3 of
SAT-OBSERVATORY (#1070), whose record says OLCI cannot resolve the four Lake District outlines but could at Rutland
Water (7.1 whole-water 300 m pixels with a one-pixel margin, on a nominal grid). Development. Nothing on the site changes.

**What it is not.** A colour index from orbit is not a chlorophyll, algae or toxin measurement, and says nothing about
whether the water is safe. A day without a usable view is unknown.

## What was read before writing this

- One catalogue search (June 2026 over Rutland): 18 OLCI water (WFR) granules on Planetary Computer, anonymous.
- One granule's file layout by range reads (4 requests, 1 MB, no pixel value summarised): water flags (WQSF, uint64)
  in 585 x 695 chunks; reflectances in about 1,023 x 1,217 chunks; geolocation as a tie-point grid (every row, every
  64th column, 1.3 MB whole). So a Rutland window costs a few MB a granule, not the 60 MB of the full files.
- Rutland's outline: WFD `GB30536479`, 11.9 km² (`data/processed/lakes.parquet`). Sentinel-2's existing Rutland series
  (`data/research/lake_observations.v1.json`, two places, 300 m disks). No EA chlorophyll for Rutland is held in the
  repository (both places' lab series are empty), so there is no lab match-up here.

## Questions and rules

Period: **1 June to 31 August 2026**, every WFR granule whose footprint covers the outline (both Sentinel-3A and 3B).

1. **Real grid.** Per granule, pixel centres from the tie-point grid (linear in the column between tie points),
   projected to British National Grid. A pixel is *pure* if its centre lies inside the outline shrunk by 150 m, and
   *pure + margin* if inside the outline shrunk by 450 m (#1070's square-by-buffer rule at the nominal 300 m). Reported:
   median count per granule against #1070's 7.1. *Limit:* real OLCI pixels widen away from nadir; the nominal size is
   used throughout.
2. **Usable views.** A pure + margin pixel is *valid* if none of these WQSF flags is set (read by name from the file's
   own `flag_meanings`; a name the file lacks is skipped and listed): INVALID, LAND, CLOUD, CLOUD_AMBIGUOUS,
   CLOUD_MARGIN, SNOW_ICE, SUSPECT, HISOLZEN, SATURATED, AC_FAIL, ADJAC. A granule is **usable** with at least 4 valid
   pure + margin pixels (#1070's rule). A day is usable if any granule that day is.
   Compared with Sentinel-2's clear views at Rutland in the same period (either place, `clear_core` at least 0.8 of
   `n_core`): OLCI usable days, Sentinel-2 days, and OLCI days with no Sentinel-2 view the day before, on the day or
   the day after (#1070's A4 rule).
3. **Agreement with Sentinel-2 (exploratory).** On days both are usable: Spearman correlation between Sentinel-2's
   NDCI (Sykes Lane, the series' primary place; Whitwell Creek if Sykes Lane is missing) and OLCI's NDCI analogue
   (Oa11 - Oa08) / (Oa11 + Oa08), the median over valid pure + margin pixels. Computed only with at least 8 pairs;
   otherwise the count alone. Reflectances are read only for usable granules on such days.

## What each outcome leads to

- OLCI adds days **and** agrees (rho at least 0.6 on at least 8 pairs): the next deliverable is an OLCI row on a
  Rutland strip in the Lab, labelled as a colour index, with the same wording rules as Sentinel-2.
- OLCI adds days but agreement is weak or unmeasurable: shown nowhere; the record says why.
- OLCI adds no days: OLCI is closed for Rutland.

## Caps, provenance, licence

- Hosts: planetarycomputer.microsoft.com (search, anonymous token) and sentinel3euwest.blob.core.windows.net (range
  reads). Caps: **250 MB and 1,500 requests**, counted in a ledger. If a cap stops the run, the dates done are
  reported and nothing is extrapolated.
- `h5py` 3.16.0 is installed in a scratch folder for this run only, not in the project environment.
- Copernicus Sentinel data are free, full and open, commercial use allowed; credit "Contains modified Copernicus
  Sentinel data 2026". Raw pixel values stay in scratch; the repository gets counts and summaries.

## Run log

1. 20 December 2026: this statement, before any OLCI pixel value is read.
2. Two reader bugs, fixed before any result was used: scale attributes are one-element arrays (every granule failed),
   and the first window search needed a tie point inside the lake's box, which a 19 km tie spacing rarely gives (20 of
   27 granules "not in grid"). Neither changed a rule. Failed runs kept in scratch.
3. Flags read for all 27 granules (443 requests, 114 MB so far).

## Result under the stated rule

- **Grid.** 27 granules covering the outline, 1 June to 10 August 2026 (19 in June, 6 in July, 2 in August: the
  catalogue holds nothing after 10 August for this outline). Pure pixels per granule: median 83 (77 to 86). Pure +
  margin: median **8** (6 to 11), against #1070's nominal 7.1. The geometry estimate holds on the real grid.
- **Usable views: none.** In all 27 granules, every pure + margin pixel has **both LAND and INLAND_WATER** set. The
  stated rule rejects LAND, so no pixel can be valid by construction: 0 usable granules, 0 usable days. This says
  nothing about the water. It is how the files flag inland water: water-processing flags (CHLOR_A_FAIL, the negative
  reflectance flags RWNEG_*) are set on some of the same pixels, so the water processor did run on them. *Inferred, not
  checked against the product handbook:* LAND marks "not open sea" here, and INLAND_WATER says which land pixels are
  water.
- So the stated outcome is "adds no days", but for a reason the rule did not intend. It is kept as the primary result.

## Amendment A1 (post hoc, exploratory), written before any per-pixel flag combination is read

What has been seen: per-granule counts of each flag on margin pixels (not which pixels share flags). From those counts,
probably two granules (10 and 12 July) have no cloud flag on any margin pixel.

- **A1 rule:** the stated rule with LAND dropped and INLAND_WATER required. Everything else unchanged (same flags,
  same pixels, same 4-pixel rule, same Sentinel-2 days, same plus-or-minus-one-day rule, same agreement threshold).
- **Extra read:** the flags are read again (same windows, about 52 MB, inside the 250 MB cap) and the raw flag words of
  margin pixels are kept in scratch so no third read is needed. Reflectances only for A1-usable granules on Sentinel-2
  days.
- **Label:** post hoc on seen flag counts. A1 cannot reopen OLCI as a feature by itself; if it shows added days, the
  next step is a fresh period (June to August 2025, untouched) under the A1 rule as written here.

## Result under A1 (post hoc, exploratory)

- The flags were read again: same windows, and the stated-rule counts matched the first read in all 27 granules.
- **2 of 27 granules usable** under A1: 10 July (6 valid margin pixels) and 12 July (8). Two more had a single valid
  pixel (9 June, 10 July's other pass). The other 23 had cloud, cloud-margin or invalid flags on enough margin pixels
  to fall under 4.
- **Days added: none.** Sentinel-2 had a clear Rutland view on 9 July (the day before the 10 July pass) and on 12 July
  itself. Sentinel-2 had 23 clear days in June to August; OLCI had 15 days with a granule and 2 usable.
- **Agreement: not measurable.** One same-day pair (12 July): Sentinel-2 NDCI 0.019, OLCI analogue -0.476 over 5
  pixels (3 of the 8 valid pixels had no reflectance value). One pair cannot be judged, and 8 were needed.
- **Outcome: OLCI adds no days at Rutland under either rule.** Under the stated plan that closes OLCI for Rutland.
  A1 gave no added days, so the fresh 2025 period named above is not run.

## What is and is not established

- Established: the real OLCI grid keeps a median of 8 pure + margin pixels over Rutland (6 to 11), close to the
  nominal 7.1, so size alone does not rule OLCI out. In summer 2026 cloud and its margin removed almost every pass,
  and the two passes that survived came on days Sentinel-2 also saw the lake.
- Not established: whether a cloud-margin rule looser than the standard flags would add days (not tested, and doing
  so after seeing this would be choosing a rule to pass), or whether the catalogue's thin July and August holdings (6
  and 2 granules, none after 10 August) reflect the satellites or the free copy. *Inferred:* the free copy is
  incomplete, since Sentinel-3A and 3B each pass over England most days. Not checked against the Copernicus archive.
- Not measured at all: chlorophyll, algae, toxins, or anything about whether Rutland is safe to swim in.

## Requests and data

- 651 requests and 167.7 MB in all (one search, two failed reader runs, two full flag reads of 204 requests and 52 MB
  each, one reflectance read of 4 requests), inside the 250 MB and 1,500-request caps. Before the statement: one June
  search and a 4-request, 1 MB layout probe. Ledger and raw flag words in scratch only.
- `data/research/sat_rutland_olci.v1.json` holds counts, dates and the one pair: no pixel values.

## Notes after independent review (20 December 2026; no result changed)

- "Every margin pixel has both LAND and INLAND_WATER" was first backed by per-flag totals (the smaller of the two
  counts), which only implies it. It is now counted per pixel from the saved flag words
  (`margin_pixels_with_land_and_inland_water`): in all 27 granules it equals the margin count.
- The JSON now lists each granule's time and pixel counts (`granules`), so the single-pixel passes (9 June 10:56 and
  10 July 10:14 UTC) can be checked.
- Reading the flag bit positions for that recount took one more request (0.26 MB): 652 requests and 168.0 MB in all.
- The nominal 7.1 comes from `data/research/sat_observatory_geometry_england.v1.json`, committed in #1070.
- The Sentinel-2 series prefers Sykes Lane's reading on a day both places have one, even if Sykes Lane is not clear.
  An "either place clear" count gives the same 23 days for June to August 2026, so no figure changes.
