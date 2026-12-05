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

## Amendment before the fit, 5 December 2026

Written after the currents were downloaded and the arrive and miss hours computed, and before either was joined to any
sample result.

- **The product does not reach back to 29 September 2023.** Its only version (`202511`) starts at 01:00 UTC on
  4 August 2024: the service's own catalogue gives that as the first hour, for both of its access services.
  `docs/SEA-CURRENTS-SCOPING-2026-10.md` read 29 September 2023 from the product page in October. The archive
  appears to roll forward. I have not found a statement of its length.
- **So the fit rows are fewer than stated.** 2024 samples need 72 hours of currents before them, which leaves those
  from 7 August 2024: 1,086 of August's 1,399 and 1,018 of September's 1,028 (counted without reading a result). May
  to July 2024 have none. All 6,598 samples of 2025 have theirs.
- **What changes:** the fit rows are the 2024 samples with currents. **What does not:** the features, the models, the
  held-out season, the primary, the interval, the seed, the pass rule.
- **What this costs:** two or three coefficients fitted on about 2,100 rows from two late-season months. The held-out
  read is as strong as before; the coefficients it reads are less well fixed.
- **Counted, no result read:** 461 sea outfalls within 15 km of a beach, 26 with no wet cell within 3 km; 391 beaches
  with at least one outfall in range; 22.7% of spilling hours arrive. The downloaded boxes (1.4 GB, 4 August 2024 to
  1 October 2025 for the two seasons' windows) are in `~/dipcast-scratch/coastal-c3-currents`, and are the only copy
  of those hours if the archive does roll.

## Freeze, 5 December 2026

`data/research/coastal/c3_frozen.v1.json`, SHA-256 `70a9a67d27c73adc94b9dd6a6b61da47ea0b9bc9c359fea7cf730445ab400c8c`. Fitted on 2,096 samples at 400 beaches from 7 August to
30 September 2024: 117 over 185 and 41 over 500; 231 rows with arriving hours and 450 with missing hours.
Coefficients (intercept, base logit, arrive, miss): enterococci −0.259, 0.924, 0.029, −0.047; E. coli −0.610, 0.827,
0.616, −0.586. Without direction (intercept, base logit, all hours): enterococci −0.276, 0.921, −0.013; E. coli
−0.694, 0.796, −0.257. No 2025 sample had been scored when this was pushed.

## The 2025 read, 5 December 2026: not shown

Scored once (`docs/coastal-c3/result.json`, `reads.jsonl`) on 6,578 samples of 2025 at the frozen file above; 834 rows
had arriving hours and 1,589 missing hours.

| | Over the line | AUC, rain model | AUC, C3 | C3 minus rain model (95%) | C3 minus spills without direction (95%) |
|---|---|---|---|---|---|
| **Enterococci over 185 (primary)** | 201 | 0.8031 | 0.8029 | **−0.0002 (−0.0017 to 0.0014)** | −0.0001 (−0.0013 to 0.0012) |
| E. coli over 500 | 84 | 0.8446 | 0.8116 | −0.0330 (−0.0653 to −0.0068) | −0.0264 (−0.0454 to −0.0124) |

**Verdict: not shown.** 201 samples over the line, against a floor of 150, and an interval two thousandths wide
around zero. Splitting spill hours by where the modelled current carried them changed the order of the enterococci
samples by nothing that can be measured. Spills without direction did no better (−0.0001, −0.0007 to 0.0004).

Reported, deciding nothing:

- **E. coli got worse**, and the interval is wholly below zero. Its coefficients were large (arrive 0.616, miss
  −0.586) and came from 41 samples over the line in two months. They did not hold in 2025. That is what a fit on
  noise looks like; it is not evidence that arriving water lowers risk.
- **Within-beach rank correlation with the count:** 0.262 for C1e and 0.260 for C3; 0.232 for C1 and 0.203 for C3.
- **Brier, enterococci:** −0.00002 (−0.00015 to 0.00012).

**What it means.** With C2, this is two held-out reads, on different seasons and coasts, in which recorded spills
near a beach add no order beyond rain: counted by distance (C2) or by drift on a 1.5 km surface current (C3). Rain
over 24 and 72 hours already says what these records say.

**What it does not mean.** It does not show that sewage does not reach beaches, or that currents do not matter. The
limits above stand: one cell's current for the whole path, no surf zone, positions that are not always the pipe's
end, and a fit on two months. A finer model might find what this did not. Nothing here supports building one now.

**What follows** (the statement's third row). The coastal spill line closes with C2 and C3 as its evidence. No C3
log is built for 2027. Beach work rests on rain: C1 and C1e on forecast rain
(`docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md`), then their 2027 shadows.
