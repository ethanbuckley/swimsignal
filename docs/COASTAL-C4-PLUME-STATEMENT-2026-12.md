# C4: does spill water followed on the tide add to the rain model at beaches? The statement, before any dose is joined

Written 14 December 2026. Owner: research sessions (idea 7 of Ethan's 14 December list). This file,
`scripts/coastal_c1/sea_plume.py`, `scripts/coastal_c1/sea_plume_steps.py` and `tests/test_coastal_c4_plume.py` are
committed and pushed before any dose is joined to a sample result. The frozen file is pushed before any held-out
sample is joined to a dose.

## Why

A beach page could say which recent spills' water may have reached the beach. That is a model claim, so it needs a
model and a test. Two reads already found that recorded spills near a beach add no order beyond rain:
C2 counted spill hours by straight-line distance (`docs/COASTAL-C2-SPILLS-STATEMENT-2026-12.md`, read on 2020-23 and
2026), and C3 moved each spilling hour as one parcel on the 1.5 km sea model's hourly current at the outfall's own
square, with no die-off (`docs/COASTAL-C3-CURRENTS-STATEMENT-2026-12.md`, read on 2025).

C4 differs from both in three ways, each one a limit those records named:

1. **The current varies along the path.** The water moves on the stream at wherever it is, not the outfall's square.
2. **The water fades.** Bacteria die in sea water, faster in sunlight. A spill 40 hours ago counts for less than one
   4 hours ago.
3. **The tide can be worked out for any year.** C3 needed the sea model's hours, which start on 4 August 2024, so it
   could read only 2025. The tide's waves fitted to those hours give the stream for any hour of any year, so C4 can be
   read on 2020 to 2023 and 2026, where company event files exist.

What it gives up: wind and the weather's part of the current. The tide's fit includes the mean current over the
fitted months, so a steady drift is kept; a storm's is not.

## The model, in one sentence

Water from each spilling hour is followed for 48 hours on the tide's stream, fading as sunlight and salt kill the
bacteria (90% gone in 24 hours), and a beach's dose is how much of it is within 2 km of the beach's sea square at the
sample's hour.

## What is fixed here

- **The tide's stream.** The Copernicus Marine surface current (`cmems_mod_nws_phy-cur_anfc_1.5km-2D_PT1H-i`) already
  on disk for C3: 143 boxes, 4 August to 1 October 2024 and 27 April to 1 October 2025. At every square that has a
  current in 99% of hours (45,489 squares), the mean and the same 11 waves as `data/raw/tide_streams.json`, fitted by
  least squares to all those hours. Land squares have no current.
- **Counted overflows.** Any overflow whose position is within 1.5 km of a sea square's centre and within 20 km of an
  English coastal sampling point. Its water is released at that nearest sea square. Positions come from each event
  file (the median of an overflow's rows). The same rule for every source, so `marine` in the overflow table plays no
  part (C3 used it, and its 5 December look named that as a way spills were missed).
- **Releases.** Each hour's share spent spilling (overlapping events merged first) releases that weight at the start of
  the hour, as 16 particles.
- **Motion.** 15-minute midpoint steps on the stream, read between the four nearest squares; a random spread with a
  diffusivity of 1 m²/s (Okubo 1971, at the 1.5 km scale of the squares); a step that would end on a land square is not
  taken. Seed 20261214.
- **Die-off.** The weight falls as 10^(-age / T90), **T90 = 24 hours**. Source: Kay et al. 2005, *Water Research*
  39:655-667, doi:10.1016/j.watres.2004.11.014, intestinal enterococci in Severn Estuary, Bristol Channel and coastal
  water: T90 6.6 h in light and 24.8 h in the dark for clear coastal water, 39.5 h and 65.1 h for turbid estuary
  water. With about 10 hours of strong light in a summer day, that is an effective T90 of about 11.5 h (clear) to
  51 h (turbid). 24 h is near the middle of that range on a log scale (the geometric mean of 11.5 and 51 is 24.2).
  The same T90 is used for E. coli; E. coli usually dies faster in sunlit sea water, so this is generous to it.
- **The beach.** The nearest sea square within 3 km of the sampling point (as the tide's stream on beach pages). A
  beach with none gets dose 0 and is counted.
- **Dose.** At the sample's hour (UTC, rounded down), the faded weight of particles within 2 km of the beach's sea
  square, released in the 48 hours before, from overflows counted for that beach, divided by 16. Its unit is
  spilling hours still present. Features use `log1p`.
- **The comparator without the tide (S).** The same spilling hours, the same 48 hours and the same die-off, summed
  over counted overflows within 5 km of the sampling point in a straight line.
- **Models.** A logistic regression on the logit of the frozen base chance plus `log1p` of the feature: **C4e** with
  C1e (enterococci over 185, SHA-256 `2a350fab…`) and **C4** with C1 (E. coli over 500, `90b390ba…`); S and Se the
  same with the comparator. Neither base is refitted. Fitted by `c1fit.fit`, as C2 and C3.
- **Fit rows.** The committed 2024 and 2025 samples, May to September, with covered rain, at every English coastal
  bathing water. Spills from the EA event files for 2024 and 2025 (`data/processed/ea_events_*.parquet`). The tide does
  not need the sea model's own hours, so May to July 2024 are in, which C3 had to drop.
- **Held-out rows.** C2's held-out company-years with their own event files: Northumbrian 2020-23, Wessex 2020-23,
  United Utilities 2023. And the three 2026 files C2's second read used: South West Water, Wessex, Yorkshire 2026. Each
  company's events count only at its own beaches, as in C2. Pooled into one read.
- **Primary.** Enterococci over 185: AUC of C4e minus AUC of C1e on the pooled held-out rows. 95% percentile interval
  from 2,000 resamples of whole ISO weeks (a storm reaches many beaches at once), seed 20261214.
- **Pass.** The interval lies wholly above 0, with at least 150 held-out samples over 185.
- **Could not judge.** Fewer than 150 over 185. The figures are still reported.
- **Reported, deciding nothing.** C4e minus Se (what the tide adds to the same spills and die-off); Se minus C1e;
  the same for E. coli over 500; Brier differences; each company-year part; T90 of 11.5 h and 51 h (each fitted on
  the same rows); the gap: mean (seen minus C1e's chance) where the dose is above zero, minus the same where it is
  zero; how many rows have a dose.
- **One read.** `sea_plume.py read` checks the frozen file's hash and the dose file's hash, and refuses a second read.

## Checks on the model before any join (no outcome involved)

`sea_plume.py check` reports, from currents and positions only:

1. **The tide against the sea model on hours it did not see.** The tide fitted before 1 August 2025, against the sea
   model's current in August and September 2025, at each counted overflow's square: the share of variance explained.
2. **Paths on the tide against paths on the sea model's hourly current**, from 600 overflow-hours in July and
   September 2025: how far apart after 6, 12, 24 and 48 hours, and whether both say the water came within 2 km of the
   same beaches.

These say how much the tide alone loses against the full current. They do not decide the read.

## How much data there is, and what cannot answer

| Source | Spill times | Rows it could add | Can it answer? |
|---|---|---|---|
| Held-out company files (above) | Yes, event by event, with outfall coordinates | C2's records: 4,401 enterococci rows with 208 over 185 (2020-23), 3,213 with 72 (2026) | Yes: 280 over 185 pooled, above the floor of 150 |
| The build's poll history (`state` release) | Yes, from 11 September 2026 | 586 English coastal samples after 12 September 2026, at about 2 to 3% over 185: roughly 12 to 18 | No: a tenth of the floor, and those rows are already in the 2026 files above |
| EA annual returns | No: one total of spills and hours per overflow a year | None that can be timed against a sample's 48 hours | No |
| EA event files for 2026, all companies | Yes | The other coastal companies' 2026 samples | Not yet published (C2's register entry names it as the next check) |

The pooled held-out set is the only one large enough. It was counted from C2's records, not by a new read.

## What has already been seen

- Every held-out row has been read before against spill records: C2 joined straight-line spill hours to 2020-23 and
  2026 and found no order gained (and a Wessex-only gain on 2020-23 picked after its read). I know those results.
  Nothing in C4 was chosen from them: its parameters come from the sea model, the literature above, the task's 48 hours
  and the beach pages' 3 km square rule. The one thing those reads did shape is the decision to try a model at all.
  So this is a frozen-model backtest on seasons scored before for a different model, which `docs/RESEARCH-WORKFLOW.md`
  allows with this said. It is not blind.
- C1 and C1e were fitted on 2022 to 2026, so the bases have seen the 2022, 2023 and 2026 rows. Both sides of the
  comparison share the base.
- The fit rows (2024-25) were read against spills by the November baselines, C2's fit and C3.
- Currents: the 2025 hours on disk were used to fit the tide. They are currents, not outcomes.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| Pass | Tide-carried spill water adds order beyond rain. Next, in the same PR: a draft beach-page line, marked new in `docs/DESIGN.md`, worded as a model estimate with the spill map's wording, built from the build's live spills and this model, switched off until Ethan decides; and a 2027 shadow protocol for C4e beside the C1e shadow |
| Not shown | Following spill water on the tide with die-off adds no order beyond rain on these seasons. The register records a fourth spill read on the coast, with C4 archived and what would reopen it. Next deliverable, in this PR: a diagnosis of the highest-dose samples (which beaches, which overflows, what the samples showed against C1e) to say whether the miss is the model's (positions, near-shore flow) or the mechanism's |
| Could not judge | The figures are recorded. The next read is the same frozen model on the other companies' 2026 samples when the EA publishes its 2026 event files |

## Known limits

- Tide and a mean drift only: no wind, waves, river plumes or storm surges. The 1.5 km squares do not resolve the surf
  zone where samples are taken; "within 2 km of the beach's sea square" stands in for that.
- An overflow's recorded position is the monitor or outfall as the file gives it, not always the end of a long sea
  outfall. The true discharge point of a long outfall can be kilometres offshore.
- Die-off is one number. Real T90 swings with sunlight, depth and turbidity by a factor of ten.
- The tide's fit uses about 7 months of 2024-25 hours and leaves out the 18.6-year nodal change (a few per cent of M2).
- Unmonitored overflows count as no spill. Before 2023 not every overflow had a monitor.

## The checks before any join, 14 December 2026

From currents and positions only (`sea_plume.py check`, `docs/coastal-c4/check.json`). 1,048 overflows are counted
across England's coast.

1. **The tide against the sea model on hours it did not see.** At the 276 counted overflows' squares inside a box with
   August and September 2025 hours, the tide fitted before 1 August 2025 explains a median 94% of the sea model's
   current variance; 94% of squares are over 70% and 1% under 50%.
2. **Paths.** 615 overflow-hours followed for 48 hours on the tide and on the sea model's hourly current: median
   distance apart 1.1 km after 6 hours, 1.5 km after 12, 2.9 km after 24 and 5.0 km after 48 (three in four within
   2.3, 2.8, 4.7 and 7.4 km). Of the outfall-beach pairs where the full current brought the water within 2 km, the tide
   alone did too in 85% (703 of 828); of those where the tide brought it, the full current did too in 85% (703 of 829).
   35 paths ended near the edge of a box, where the full current's path was cut short.

So over a day the tide alone stays within a few kilometres of the sea model, and it agrees with it about which beaches
the water came near in about 85% of pairs. It is a fair stand-in for the sea model; whether either matters at the
beach is the read.

**Doses, no count read** (`docs/coastal-c4/features.json`, dose file SHA-256 `9a93aad6…`). Samples with a dose above
zero: 1,275 of 13,042 in 2024-25; Northumbrian 2020-23 273 of 1,852; Wessex 2020-23 107 of 2,077; United Utilities 2023
64 of 472; South West Water 2026 66 of 2,307; Wessex 2026 18 of 620; Yorkshire 2026 15 of 325 (sample times of both
counts). One limit found here and left as stated: South West Water's 2026 file holds 773 overflows (58 counted) where
its 2024-25 EA files hold 1,236 (132 counted), and 2026 was dry (465 spilling hours at counted overflows). The 2026 rows
add little to the read.

## Freeze, 14 December 2026

`data/research/coastal/c4_frozen.v1.json`, SHA-256 `29f239981f4e3a5f3a41d6c705855d48819b9e7c0c56e04537c5718d134635e3`,
fitted by `sea_plume.py fit` with the doses from commit `f86577c4`. 13,042 rows at 400 beaches in 2024 and 2025; 486
over 185 and 216 over 500; 1,275 with a dose and 1,780 with a decayed spill within 5 km; 289 at beaches with no sea
square within 3 km. Coefficients (intercept, base logit, `log1p` feature):

| | C4 (T90 24 h) | S (no tide) | T90 11.5 h | T90 51 h |
|---|---|---|---|---|
| Enterococci | −0.062, 1.027, 1.181 | −0.118, 1.014, 0.605 | −0.031, 1.032, 1.418 | −0.073, 1.027, 0.929 |
| E. coli | 0.223, 1.072, 1.050 | 0.005, 1.026, 0.671 | 0.279, 1.079, 1.093 | 0.168, 1.063, 0.892 |

No held-out sample had been joined to a dose when this was pushed.

## The held-out read, 14 December 2026: not shown

Scored once (`docs/coastal-c4/result.json`, `reads.jsonl`) at the frozen file above: 7,614 samples with an
enterococci count at 273 beaches, 96 ISO weeks; 541 with a dose above zero, 967 with a decayed spill within 5 km, 275
at beaches with no sea square within 3 km.

| | Over the line | AUC, rain model | AUC, C4 | C4 minus rain model (95%) | C4 minus S, no tide (95%) | Brier, C4 minus rain model (95%) |
|---|---|---|---|---|---|---|
| **Enterococci over 185 (primary)** | 280 | 0.8439 | 0.8469 | **+0.0030 (−0.0018 to +0.0093)** | −0.0004 (−0.0031 to +0.0019) | +0.00019 (−0.00030 to +0.00071) |
| E. coli over 500 | 92 | 0.8834 | 0.8813 | −0.0021 (−0.0044 to +0.0011) | −0.0024 (−0.0070 to +0.0012) | −0.00002 (−0.00023 to +0.00015) |

**Verdict: not shown.** 280 samples over the line against a floor of 150, and the interval includes zero. Following
spill water on the tide with die-off moved the order of the enterococci samples by a few thousandths at most, and the
tide added nothing to the same spills and die-off counted within 5 km in a straight line.

Reported, deciding nothing:

- **Without the tide (S minus rain model):** +0.0033 (−0.0025 to +0.0109). The same size as C4's, also across zero.
- **T90:** 11.5 hours +0.0027 (−0.0011 to +0.0076); 51 hours +0.0026 (−0.0032 to +0.0095). The die-off rate does not
  change the answer.
- **By part, enterococci:** Northumbrian 2020-23 +0.0025 (−0.0080 to +0.0154) on 85 over the line; Wessex 2020-23
  +0.0081 (−0.0023 to +0.0240) on 89; United Utilities 2023 −0.0062 (−0.0135 to −0.0009) on 34; South West Water 2026
  +0.0035 (−0.0024 to +0.0131) on 39; Wessex 2026 −0.0019 on 22; Yorkshire 2026 0.0000 on 11.
- **The gap.** Where the plume reached the sample, 8.5% of 541 samples were over 185 against 6.2% that the rain model
  expected; where it did not, 3.3% of 7,073 against 3.7%. The difference of the two gaps is +0.027 (−0.003 to +0.057):
  the interval just includes zero. For E. coli it is +0.004 (−0.009 to +0.018).
- **Brier got slightly worse** for enterococci (+0.00019, interval across zero). The fitted coefficient on the dose
  (1.18 on `log1p`) says more than the held-out seasons bear out: at a dose over 2, C4e multiplies the odds about four
  times, and those 34 samples came in at 4 over the line against 2.7 expected.

## Diagnosis, 14 December 2026 (after the read)

`sea_plume.py diagnose`, `docs/coastal-c4/diagnosis.json`. Held-out enterococci rows by dose:

| Dose (spilling hours still present) | Samples | Over 185, seen | Over 185, rain model expected |
|---|---|---|---|
| 0 | 7,073 | 234 | 262.5 |
| above 0 to 0.1 | 321 | 20 | 19.3 |
| 0.1 to 0.5 | 109 | 10 | 5.6 |
| 0.5 to 2 | 77 | 12 | 5.8 |
| over 2 | 34 | 4 | 2.7 |

- **Where the dose was above 0.1, samples were dirty about twice as often as rain predicts** (26 seen against 14.2
  expected, 220 samples). Below that the plume says nothing the rain model does not.
- **The highest doses were mostly clean.** Of the 25 highest, 3 were over 185 against 1.7 expected. 18 of the 25 are on
  the Tees and Northumberland coast (Redcar, Saltburn, Marske, Blyth, Newbiggin), where many outfalls sit close
  together and the model fills the water near every beach with something; 5 are Wessex beaches in Dorset. Of the 15
  beaches with the most reached samples, 12 are Northumbrian.
- **Why the order did not move.** Only 7% of samples were reached, and among them the rain model already gave higher
  chances (6.2% against 3.7%): rain both causes the spills and predicts the samples. The extra the plume carries is
  in a few hundred samples, too few to shift an AUC over 7,614.

**What it means.** On seasons no spill coefficient was fitted on, a tide-only plume with die-off does not order beach
samples better than rain. It also does no better than spills counted within 5 km by distance, so the tide's direction
is not what is missing. That matches C2 and C3. One thing is new: samples the plume reached at a dose above 0.1 were
dirty more often than rain explains, on held-out seasons, though the interval for the whole reached group includes
zero and the dose bands were looked at after the read. That is a lead for calibration, not a result.

**What it does not mean.** It does not show that spill water does not reach beaches. The limits above stand: positions
that may not be the outfall's end, squares that do not see the surf zone, no wind, one T90.

## What follows (the statement's "not shown" row)

- **No beach-page line.** The product step was conditional on a pass. Beach pages keep the spill list they have
  (#730, "overflows near or upstream of its sampling point and how many reported a spill in the last 48 hours"), which
  makes no claim about where the water went.
- **C4 as an order input is not built further.** Four reads now (C2 twice, C3, C4) find spills near a beach add no
  order to rain.
- **The next check, stated here before any of its data exists:** when the EA publishes its 2026 event files for every
  company (I have not checked when), the frozen C4 file above (SHA-256 `29f23998…`) is read once on the 2026 samples
  of the coastal companies this read left out (Northumbrian, United Utilities, Southern, Anglian, Thames). One rule:
  the gap as defined above (seen minus C1e's chance where the dose is above zero, minus the same where it is zero),
  2,000 resamples of whole ISO weeks, seed 20261215. **The lead stands** if the interval lies wholly above 0. If it
  stands, a calibration statement for C1e on reached samples follows (Brier, not order); if not, C4 is archived with
  the reopen conditions in the register. The dose bands in the diagnosis are not a rule there: they were seen.
- **What would reopen C4 for order:** where long sea outfalls actually discharge (their end positions, not the
  monitor's), or currents that resolve the water within a few hundred metres of the shore.
