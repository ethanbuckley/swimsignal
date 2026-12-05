# C2: do recorded spills near a beach add order to C1? The statement, before anything is fitted

Written 4 December 2026 (23:55 UTC). Owner: research sessions. This file and `scripts/coastal_c1/spills.py` are
committed and pushed before any spill coefficient is fitted, and the frozen file is pushed before any held-out sample is
joined to a spill record.

## Why

`docs/COASTAL-BASELINES-2026-11.md` tried recorded spill hours on the two seasons with EA event files, 2024 and 2025.
Spills improved ranking in every split (AUC +0.06 to +0.12) but the Brier interval included zero when whole years were
held out, and with two seasons that split could not say much. Its next step was left open. Three companies' own event
files reach further back than the EA's (`docs/EARLIER-SPILL-HISTORY-2026-10.md`): Northumbrian 2020 to 2024, Wessex
2020 to 2023, United Utilities 2023. Those seasons played no part in the November fit, and their files carry outfall
coordinates, which the November test lacked. So history can give a held-out read now.

## The question

**On beach seasons that no spill model has been fitted on, does adding recorded spill hours near the beach to the
frozen rain model order the samples better than the rain model alone?**

Order, not chance: any wording that could follow on a beach card is an order word (`docs/COASTAL-C1-SHADOW-2027.md`),
so the primary measure is ranking.

## What is fixed here

- **Base models.** C1 (`c1_frozen.v1.json`, SHA-256 `90b390ba…`) for E. coli over 500 and C1e (`c1e_frozen.v1.json`,
  SHA-256 `2a350fab…`) for enterococci over 185. Neither is refitted.
- **Spill features.** Hours of recorded events in the 72 hours before the sample, summed over overflows in two groups
  by straight-line distance from the sampling point: `near` (within 2 km) and `ring` (2 to 5 km). The November
  definitions, without its river group. `log1p` of each.
- **C2 and C2e.** A logistic regression with three inputs and an intercept: the logit of the base model's chance,
  `log1p(near)`, `log1p(ring)`. Fitted by `c1fit.fit` (as C1).
- **Fit rows.** The committed 2024 and 2025 samples (`data/research/coastal/samples.parquet`) with covered rain, using
  the `near_h` and `ring_h` columns already in that file (EA event files, the overflow table's positions).
- **Held-out rows.** Statutory samples, May to September, at English coastal bathing waters whose company in
  `data/research/coastal/sites.csv` is Northumbrian (2020 to 2023), Wessex (2020 to 2023) or United Utilities (2023),
  with covered rain. Spill hours come from that company's own event file, by the outfall coordinates in the file. An
  overflow with no event counts as zero, as in November.
- **Primary.** Enterococci over 185: AUC of C2e minus AUC of C1e on the held-out rows. Interval: 95% percentile, 2,000
  bootstrap resamples of whole ISO weeks (a storm reaches many beaches at once), seed 20261205.
- **Pass.** The interval lies wholly above 0, with at least 150 held-out samples over 185.
- **Could not judge.** Fewer than 150 held-out samples over 185. The figures are still reported.
- **Reported, deciding nothing.** The same for E. coli over 500 (C2 against C1); Brier differences; each company
  alone; the within-beach rank correlation with the count; the fitted spill coefficients; and, with no outcome
  involved, how the two position sources agree on Northumbrian 2024 (the one company-year in both).
- **One read.** `spills.py backtest` checks the frozen file's hash and refuses a second read.

## What has already been seen

- The November baselines read 2024 and 2025 samples against spills. Those are the fit rows here, so nothing held out
  was seen through them.
- C1 and C1e were fitted on 2022 to 2026, so the base models have seen the 2022 and 2023 held-out samples; the 2020
  and 2021 samples they have not. The spill coefficients see no held-out row. Both models under comparison share the
  same base, so the comparison is of the spill terms alone.
- Before writing this I counted held-out rows for 2022 and 2023 by company (samples, over 500, over 185): Northumbrian
  1,169, 18, 55; Wessex 1,335, 9, 45; United Utilities 472, 29, 34. No spill record was joined to any of them.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| Pass | Recorded spills near a beach add order beyond rain. Next: a C2e log beside the 2027 shadows, fed by the companies' live status the build already holds, under its own protocol; and the wording record for 2028 may count spills |
| Interval includes zero | Not shown. Spills at these positions and distances add no order that rain does not already carry on these coasts. Next: the EA profiles' outfall points and direction of travel, which needs currents |
| Could not judge | Too few exceedances. The record says so; the 2027 season is the next chance, and the log is still worth building |

## Known limits

- Three companies and two coasts and a half: the North East, Dorset and Somerset, and one North West season.
- The fit rows use the overflow table's positions and the held-out rows use the company files' outfall coordinates.
  The Northumbrian 2024 check reports how far apart the two are.
- These are records published afterwards, not a live feed. A pass supports the input, not an issue-time forecast.
- A silent overflow and an unmonitored one both count as zero hours.

## Freeze, 5 December 2026

`data/research/coastal/c2_frozen.v1.json`, SHA-256 `23163357d8614c24fec155ebf6ea7398527449b5ee607e64ae8747cc377ca4a0`,
fitted by `spills.py fit` at the commit above. 13,042 rows at 400 sites in 2024 and 2025 for each count; 486 over 185
and 216 over 500; 1,754 rows with a spill within 2 km in the 72 hours and 3,104 with one at 2 to 5 km. Coefficients
(intercept, base logit, near, ring): enterococci −0.190, 1.010, 0.209, 0.141; E. coli −0.157, 1.004, 0.316, 0.101.
No held-out sample had been joined to a spill record when this was pushed.

## The held-out read, 4 December 2026: not shown

Scored once (`docs/coastal-c2/result.json`, `reads.jsonl`), at the frozen file above.

| | Rows | Over the line | AUC, base | AUC, with spills | Difference (95%) | Brier difference (95%) |
|---|---|---|---|---|---|---|
| **Enterococci over 185 (primary)** | 4,401 | 208 | 0.8066 | 0.8052 | **−0.0014 (−0.0111 to 0.0087)** | −0.00030 (−0.00102 to 0.00038) |
| E. coli over 500 | 4,401 | 76 | 0.8729 | 0.8836 | 0.0107 (−0.0074 to 0.0343) | −0.00014 (−0.00053 to 0.00018) |

**Verdict: not shown.** There were enough samples over the line to judge (208 against a floor of 150), and the
interval for the primary sits across zero and is narrow: spills within 5 km moved the AUC by about one hundredth at
most, either way. 105 beaches, 76 weeks, 761 rows with a spill within 2 km and 1,320 with one at 2 to 5 km.

Reported, deciding nothing:

- **By company, enterococci:** Northumbrian −0.0155 (−0.0330 to 0.0029) on 85 over the line; Wessex 0.0129 (0.0024
  to 0.0245) on 89; United Utilities −0.0013 (−0.0219 to 0.0458) on 34. Wessex alone is above zero. That is one
  subgroup of three, picked after the read, so it is a lead and not a finding.
- **By company, E. coli:** Northumbrian −0.0025, Wessex 0.0378 (−0.0070 to 0.0947), United Utilities −0.0203
  (−0.0373 to −0.0013).
- **Within-beach rank correlation with the count:** 0.324 for C1e and 0.322 with spills; 0.302 for C1 and 0.306.
- **Positions are not the reason.** On Northumbrian 2024, the company file's outfall coordinates and the overflow
  table's positions give the same spill hours: correlation 0.9996 near and 0.9998 ring, the same 126 and 240 rows over
  zero.

**What it means.** On these coasts, rain over 24 and 72 hours already carries what recorded spill hours within 5 km
would add. This agrees with November's whole-year result and now rests on seasons no spill model was fitted on. It
does not show that sewage does not reach beaches: it shows that knowing an overflow nearby ran, beyond knowing it
rained, does not help order the samples.

**What follows** (the statement's second row): no C2 log is built for 2027. The open coastal question is where the
water goes after the outfall, which needs currents (`docs/SEA-CURRENTS-SCOPING-2026-10.md`: a Copernicus Marine
account, Ethan's step). The beach work that can move without it is C1 and C1e on forecast rain
(`docs/COASTAL-C1-LEADS-STATEMENT-2026-12.md`).

**Two dates above are wrong by minutes.** The statement's "23:55 UTC" and the freeze heading's "5 December" were
written from a misread clock: the statement was pushed at 23:46 UTC on 4 December (commit 04052acd) and the freeze a
moment later (7c8d3405). The order is as stated: statement, freeze, read.

## A look at seen seasons, 5 December 2026 (exploratory)

After C2 and C3 (`docs/COASTAL-C3-CURRENTS-STATEMENT-2026-12.md`) both came back "not shown", Ethan asked whether
something had been missed. I tabulated the 2024 and 2025 samples (C2's fit rows, already seen) by whether an overflow
within 5 km had a recorded spill in the 72 hours before, against what frozen C1e expected:

| Spill in the 72 hours | Samples | C1e expected over 185 | Seen over 185 | Site-and-month reference |
|---|---|---|---|---|
| None | 9,341 | 3.4% | 2.7% | 3.8% |
| 2 to 5 km only | 1,947 | 5.5% | 6.0% | 4.1% |
| Within 2 km | 1,754 | 5.3% | 6.8% | 3.9% |

The same direction holds inside each of four bands of 72 hour rain. **This is a lead, not a result:** the rows are
C1e's own fit rows and C2's, and the split was chosen by looking. It says the rain model may under-predict where a
spill was recorded and over-predict where none was. It also names three ways the two reads could have missed that:

- C2's held-out seasons were 2020 to 2023, when not every overflow had a monitor, so real spills counted as none. I
  have not measured the monitored share in those files.
- C3 kept only the 461 overflows marked `marine` and dropped the rest within range.
- AUC over all rows moves little when seven rows in ten have no spill.

## A second read, on 2026: stated before any 2026 sample is joined to a spill record

**Why 2026.** Its samples are in the committed table and have never been joined to a spill record. Three companies
publish a 2026 event history with outfall coordinates as open data (CC BY 4.0), fetched on 5 December 2026 by
`scripts/coastal_c1/fetch_spills_2026.py`: South West Water (17,442 events in the season window, 773 overflows),
Wessex (8,154, 765) and Yorkshire (10,381, 1,633). By 2026 every overflow is monitored. The other companies have no
2026 history I could read cleanly: Anglian's is spread over monthly layers with mixed fields and one with dates that
do not parse, and Southern, Northumbrian and United Utilities publish none yet.

**What is read.** The frozen C2 file above (SHA-256 `23163357…`), unchanged: its coefficients were fixed on
4 December, before the look above. Rows: the committed 2026 samples, May to September, at English coastal bathing
waters whose company is South West, Wessex or Yorkshire, with covered rain. Spill hours as C2's held-out rows: the
company's own events, by the outfall coordinates in the file, within 2 km and 2 to 5 km, 72 hours.

**Two things are judged, each by its own rule, fixed here:**

1. **Order (C2's primary, unchanged).** Enterococci over 185: AUC of C2e minus AUC of C1e. 95% percentile interval,
   2,000 resamples of whole ISO weeks, seed 20261207. **Pass** if wholly above 0 with at least 150 over the line.
2. **The lead above.** The gap: the mean of (seen minus C1e's chance) over rows with any spill within 5 km, minus the
   same mean over rows with none. Same bootstrap, seed 20261208. **The lead stands** if the interval is wholly above 0.

Reported, deciding nothing: Brier differences; the table above remade for 2026; E. coli over 500; each company alone.

**What each outcome leads to.**

| Outcome | What follows |
|---|---|
| 1 passes | Spills add order on a fully monitored season. C2e joins the 2027 shadows as its own log, from the live status the build already holds, under its own protocol. The register's "closed" is withdrawn |
| 1 not shown, 2 stands | The rain model is miscalibrated by spill. The same C2e log is built for 2027, judged there on Brier, and the register says the line is open for calibration and not for order |
| Neither | The lead was a pattern in seen data. The register's "closed" stands, now with a third read |

**Limits.** One season and three companies: the South West, Dorset and Somerset, and Yorkshire. C1e was fitted on
2022 to 2026, so the base has seen these samples; C2's spill coefficients have not. Under 150 over the line means
rule 1 cannot judge, and the figures are still reported. One read: `spills.py read2026` refuses a second.

## The 2026 read, 5 December 2026: order could not be judged; the lead does not stand

Scored once (`docs/coastal-c2/result_2026.json`, `reads_2026.jsonl`): 3,213 samples with an enterococci count at 213
beaches of South West Water, Wessex and Yorkshire; 190 rows with a spill within 2 km and 383 with one at 2 to 5 km.

1. **Order: could not judge.** 72 samples were over 185, under the floor of 150. 2026 was a clean season on these
   coasts (2.2% over the line against 3.9% in 2024 and 2025). The figures, for the record: AUC 0.8981 for C1e and
   0.8991 with spills, difference 0.0010 (−0.0074 to 0.0132); Brier difference 0.00018 (−0.00011 to 0.00048).
2. **The lead: does not stand.** The gap was 0.0069 (−0.0159 to 0.0378): the interval includes zero.

| Spill in the 72 hours, 2026 | Samples | C1e expected over 185 | Seen over 185 |
|---|---|---|---|
| None | 2,747 | 2.6% | 2.0% |
| 2 to 5 km only | 276 | 3.4% | 4.0% |
| Within 2 km | 190 | 4.3% | 3.7% |

Rows with no spill came in under what the rain model expected, as in 2024 and 2025. But rows with a spill within
2 km came in under too, where the lead said they would come in over. E. coli over 500 had 16 samples over the line
and says nothing (gap −0.0013, −0.0096 to 0.0102).

**What it means.** Three reads now: C2 on 2020 to 2023, C3 on 2025, and this one on 2026. None shows recorded spills
adding to the rain model. This one is weak evidence either way, because so few samples were dirty: it cannot rule out
the size of gap seen in 2024 and 2025 (about three points), and it does not show it. The pattern in the look above
has not been reproduced on a season it was not found in.

**What follows** (the table's third row, with its limit stated). The register's "closed" stands for building
anything from spills now. One thing is cheap enough to do anyway and is recorded as the next check: when the EA
publishes its 2026 event files for every company (I have not checked when; its files have followed each year), the same frozen C2 can be read
on the 2026 samples of the other four coastal companies, which this read left out. That is a fourth read by the same
rules, not a new search.
