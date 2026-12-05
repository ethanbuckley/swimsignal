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
