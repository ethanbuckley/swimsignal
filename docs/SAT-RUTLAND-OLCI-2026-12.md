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
