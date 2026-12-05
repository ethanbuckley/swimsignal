# C3: does the direction the sea was moving make recorded spills useful? The statement, before any current is joined

Written 5 December 2026 (01:25 UTC). Owner: research sessions. This file and `scripts/coastal_c1/currents.py` are
committed and pushed before any current is joined to a sample, and the frozen file is pushed before any 2025 sample is
scored.

## Why

C2 (`docs/COASTAL-C2-SPILLS-STATEMENT-2026-12.md`) found that recorded spill hours within 5 km of a beach add no
order beyond rain. One reading is that distance alone is too blunt: a spill 4 km along the coast matters when the tide
carries it to the beach and not when it carries it away. `docs/SEA-CURRENTS-SCOPING-2026-10.md` left that open for want
of a Copernicus Marine account. Ethan registered one on 5 December 2026.

## The question

**Do spill hours whose water the modelled current carried to the beach order the samples better than the rain model
alone, and better than the same spill hours counted without direction?**

## What is fixed here

- **Currents.** Copernicus Marine `NWSHELF_ANALYSISFORECAST_PHY_004_013`, dataset
  `cmems_mod_nws_phy-cur_anfc_1.5km-2D_PT1H-i`: hourly surface currents (`uo`, `vo`) on the 1.5 km AMM15 grid. It
  starts on 29 September 2023, so the seasons it covers with spill records are 2024 and 2025. This is an analysis
  published afterwards, not a forecast.
- **Sea outfalls.** Overflows the overflow table marks `marine` (`snap_confidence`), within 15 km of the sampling
  point in a straight line, with a wet model cell within 3 km of the overflow. Others play no part.
- **A parcel for each spilling hour.** For each of the 72 hours before the sample, the share of that hour the outfall
  was recorded spilling (EA event files, as November) releases a parcel at the outfall at the start of the hour. The
  parcel moves each hour by the current at the wet cell nearest the outfall, until the sample's hour. It **arrives** if
  at any hourly position it is within 2 km of the sampling point.
- **Features.** `arrive_h`: spilling hours whose parcel arrives. `miss_h`: the rest. `log1p` of each.
- **Models,** each a logistic regression on the logit of the frozen base chance (C1e for enterococci over 185, C1 for
  E. coli over 500; neither refitted) plus: **C3**, `log1p(arrive_h)` and `log1p(miss_h)`; **S**, the comparator
  without direction, `log1p(arrive_h + miss_h)`.
- **Fit rows:** the committed 2024 samples with covered rain. **Held-out rows:** the committed 2025 samples with
  covered rain. A sample at a beach with no sea outfall in range has zero in both features and stays in.
- **Primary.** Enterococci over 185 on 2025: AUC of C3 minus AUC of C1e. Interval: 95% percentile, 2,000 bootstrap
  resamples of whole ISO weeks, seed 20261206.
- **Pass.** The interval lies wholly above 0, with at least 150 held-out samples over 185.
- **Reported, deciding nothing.** C3 minus S (what direction adds to the same spills); the fitted coefficients for
  arriving and missing hours; the same for E. coli over 500; Brier differences; the share of spilling hours that
  arrive; how many outfalls had no wet cell.
- **One read.** `currents.py score` checks the frozen file's hash and refuses a second read.

## This is development evidence

The 2024 and 2025 samples have been read against spill records twice (November's baselines, C2's fit), and the base
models were fitted on 2022 to 2026. No current has been joined to any sample. 2025 is held out from C3's and S's
coefficients, and that is all the holding out there is. A pass here supports building the input and a blind read on
the 2027 season; it is not confirmation.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| Pass | Direction makes spills useful. Next: a protocol for a 2027 log of C3 from the product's forecast currents and the companies' live status, with the account's use on a build runner as the stated blocker; and an observation line for beach pages ("a spill 3 km away, and the current was carrying it this way") put to Ethan |
| C3 above S but not above C1e | Direction orders spills but rain already says it. Recorded; no log |
| Not shown | Advecting spills by the 1.5 km surface current adds no order. The coastal spill line closes with C2 and this as evidence; beach work rests on rain |

## Known limits

- One cell's current moves the parcel for its whole path: no shear, no shoreline, no wind drift, no decay, no mixing.
  At 1.5 km the model does not resolve surf-zone flow, where a beach sample is taken.
- An overflow's table position is where the monitor or outfall is recorded, not always where the water enters the sea
  (C2's check found the two position sources agree on spill hours, not that either is the pipe's end).
- One held-out season.
