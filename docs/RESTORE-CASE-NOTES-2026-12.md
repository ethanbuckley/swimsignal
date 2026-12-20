# RESTORE case notes and a spill-hours comparison: plan, 20 December 2026

**Internal research, development grade. Not for the public site.** Project RESTORE's second deliverable, after its
first check ([statement and result](RESTORE-2025-STATEMENT-2026-12.md), PR #1066). Built by the Claude session
"galileo sprint 20 Dec". Its owner is Ethan.

This plan was committed and pushed before two things were looked at: any spill-hours figure split by improvement
group, and any per-overflow 2025 figure for the overflows in the case notes. The 2025 counts had been seen in
aggregate (the first check, SPILL-CHANGE). So this is exploratory, not confirmation. The confirmation is the first
check's plan, unchanged, on the 2026 returns (about spring 2027).

## What the comparator is, and what it is not

Every expected figure here comes from **the same company's overflows that recorded no improvement in 2024 or 2025**
(group NONE): how much their total changed from 2022-23 to 2025. That change carries everything the company's
unimproved overflows shared that year: the weather, and also anything company-wide, such as how its monitors count,
its operations, or improvement work not recorded against those overflows. It is **not** a weather correction, and a
difference from it is **not** evidence that a scheme caused anything. These notes describe; they do not attribute.

## Part 1: spill hours, the same plan as the first check

Why: the first check used counted spills, which depend on the 12/24 hour counting rule. Hours do not. If a scheme
changed how events are counted (for example, merging events) rather than how long the overflow spilled, counts and
hours would disagree. Hours are a second, partly independent view, not a better one.

Fixed now, all copied from the first check unless said:
- Population: the first check's panel (monitor working 90% or more in 2022, 2023 and 2025, a 2025 position, a group).
  An overflow whose `spill_hours` is missing in any of the three years leaves this part and is counted.
- Groups CAP, OP, NONE, OTHER from the 2024 return, as before.
- Expected 2025 hours: (h_b + 0.5) x H_2025 / H_base over the same company's NONE overflows, excluding itself, where
  h_b is the overflow's 2022 plus 2023 hours. The 0.5 is the first check's constant, kept, not tuned.
- Primary: the band-adjusted ratio, with **bands defined by base-year mean spill counts** (0 to 10, 10 to 30, 30 to
  60, 60 and over), so the bands and the overflows in them are exactly the first check's. NONE's hours ratio in each
  band gives the group's expected-if-like-NONE hours.
- Secondary: the plain ratio of ratios, each group's own ratio, the company split (reported, not deciding).
- 95% intervals: 2,000 resamples of 50 km OSGB squares, seed 20261220.
- Reading: CAP's interval wholly below 1 is reported as "hours also fell more than at comparable unimproved
  overflows"; an interval including 1 as "not shown in hours", with the effect size. Neither changes the first
  check's result. If counts and hours disagree, both are reported and neither is preferred.
- Caveat fixed now: hours are heavy-tailed (2025 median 22 hours, maximum 5,446 across all returns), so a ratio of
  sums weights long-spilling overflows. The share of CAP hours from the top three overflows is reported.

## Part 2: case notes for the 13 places

Places: every listed place in the overflow ledger (`data/research/overflow_ledger.v1.json`) with at least one
overflow upstream whose 2024 return records a completed scheme (CAP), whether or not it is in the first check's panel.
The first check found 13 this way. The script finds them again and stops if the number differs.

*Correction, 20 Dec 2026, before any output was seen.* The first version of this paragraph said "CAP overflow from the
first check's panel". The script's first run stopped at its own guard (10 places, not 13) and printed nothing else.
The first check's 13 had been listed from every CAP-flagged overflow, so the paragraph above now says that. A CAP
overflow outside the panel gets a row with its yearly figures and the reason it is out (usually a monitor under 90% in
a year), and no expected figure.

For each place, fixed now:
- **Coverage.** All overflows the ledger traces upstream; how many are in the panel (a working monitor 90% or more
  in 2022, 2023 and 2025); how many fall in each group; how many are left out and why (monitor under 90% in a year,
  no return row, ambiguous id).
- **Companies.** Which companies' overflows are upstream, by count.
- **Each CAP overflow** (and, in a second table, each OP overflow): its name and id, company, the improvement text
  from its 2024 return, the ledger's link weight and river distance to the place (model accounting from exhibit 2,
  not a measured share), monitor percentage, counted spills and hours for 2022 to 2025, and for 2025 the expected
  count and hours from the company's NONE overflows and the expected-if-like-NONE figure for its band.
- **A comparison spread, not a test.** For each CAP overflow, the share of NONE overflows in the same company and
  the same band whose own 2025 ratio (observed over expected) was at or below this overflow's. A low share means
  few comparable unimproved overflows fell as far. With one overflow and one year this is a description of where it
  sits, not a probability that the scheme worked. If the company has fewer than 20 NONE overflows in that band, all
  companies' NONE overflows in the band are used, and the note says so.
- **The place as a whole.** For all the place's panel overflows together: 2025 observed against the company-wide NONE
  expectation, counts and hours, with the share of the place's 2022-23 spills that came from CAP overflows. No
  interval is given: SPILL-CHANGE's held-out read found its place ranges did not hold their stated coverage.
- **What each note does not say:** that the water is cleaner; that any scheme caused the change; anything about
  overflows without a working monitor; anything about bathing safety. A low spill count does not mean safe water.

## Output

`scripts/spill_change/restore_notes.py --out docs/RESTORE-CASE-NOTES-2026-12.json` writes Part 1 and Part 2 as data.
The record below the line is written from that file. Reads committed files only; no network.

---

## Result

Run 20 December 2026 at 14:32 UTC, output regenerated with reworded flags at the time in the file's `run_at` (`scripts/spill_change/restore_notes.py`, plan pushed first in `8d2b262`). Output:
`docs/RESTORE-CASE-NOTES-2026-12.json`. Inputs, checked unchanged before and after: annual returns `9f8604f9…`,
overflow record `bfdf5b33…`, overflow ledger `b705b5ee…`. No network request. The first run stopped at the place-count
guard and printed nothing else (see the correction above). A second fix after the run gave company names in place of
the ledger's company index numbers and added the reported-data anomaly flags below; no figure changed.

All figures are development grade and internal. Expected figures come from the same company's unimproved overflows,
so they carry every change those overflows shared, not weather alone.

### Part 1: spill hours

Same 8,572 overflows as the first check; none had missing hours.

| Group (2024 return) | Overflows | 2025 hours | Expected | Against comparable unimproved (primary) | Plain ratio of ratios |
|---|---|---|---|---|---|
| CAP, scheme completed | 46 | 25,152 | 31,296 | **0.88 (95%: 0.73 to 1.07)** | 0.81 (0.67 to 0.99) |
| OP, operational only | 750 | 192,317 | 253,515 | 0.82 (0.74 to 0.91) | 0.76 (0.69 to 0.85) |
| NONE | 5,149 | 547,689 | 549,308 | reference (0.997) | reference |
| OTHER | 2,627 | 503,069 | 525,086 | not compared | not compared |

Reading as stated: **not shown in hours.** The primary interval includes 1. For counts the same plan gave 0.69 (0.57
to 0.79). So the 46 schemes' fall is clearer in counted spills than in hours. Two readings fit that, and this check
cannot tell them apart, and neither is verified: spills got fewer but not much shorter, or part of the change was in
how events were counted or reported.
The top three CAP overflows hold 28% of the group's 2025 hours. By company (plain hours ratio, deciding nothing):
Severn Trent 0.38 (12 overflows), Anglian 0.29 (2), Wessex 0.65 (5), South West 0.86 (23), Northumbrian 1.03 (1),
Thames 1.17 (3). OP's hours fall (0.82) is close to its count fall (0.83).

**Sensitivity, chosen after seeing the notes.** Dropping Princetown's SSO (a reported-data anomaly, below) moves CAP to about 0.66 in
counts and 0.84 in hours (point estimates only). It does not change either reading.

### Part 2: the case notes

**Coverage and companies.** Each place has overflows from one company only: Thames Water at the six Thames places and
the Wey, Severn Trent at the two Severn places, Wessex at Warleigh Weir, South West Water at the three Dart places.
Six CAP overflows with a working monitor serve the 13 places; Benson serves four places and Princetown's two serve
three. Five more CAP overflows upstream are outside the panel. Three of the 13 places (Clifton Hampden, Shrewsbury and
the Wey) have no CAP overflow in the panel; at Wallingford and Long Bridges some are outside it.

| Place | Overflows upstream | In the panel | Left out (main reason) | CAP in panel | Share of the place's 2022-23 spills from CAP | Place 2025 counts / expected | Place 2025 hours / expected |
|---|---|---|---|---|---|---|---|
| Pangbourne Meadow | 31 | 26 | 5 (no 2022 row) | 1 (Benson) | 1.3% | 1.05 | 0.95 |
| Wallingford Beach | 44 | 36 | 8 (no 2022 row) | 1 (Benson) | 1.0% | 1.03 | 0.90 |
| Clifton Hampden | 40 | 31 | 9 (no 2022 row) | 0 | 0% | 0.94 | 0.80 |
| Henley-on-Thames | 50 | 37 | 13 (monitor under 90%) | 1 (Benson) | 0.9% | 0.90 | 0.80 |
| Hurley | 43 | 33 | 10 (monitor under 90%) | 1 (Benson) | 1.1% | 0.88 | 0.81 |
| Long Bridges, Oxford | 45 | 35 | 10 (no 2022 row) | 1 (Kings Sutton) | 0.8% | 0.90 | 0.78 |
| River Wey, Waverley | 5 | 4 | 1 (monitor under 90%) | 0 | 0% | 0.42 | 0.37 |
| Severn, Ironbridge | 87 | 44 | 43 (monitor under 90%) | 1 (Wem Aston Road) | 7.4% | 1.01 | 0.72 |
| Severn, Shrewsbury | 21 | 7 | 14 (monitor under 90%) | 0 | 0% | 0.73 | 0.66 |
| Avon, Warleigh Weir | 185 | 103 | 82 (no 2022 row; no id match) | 1 (Bradford-on-Avon) | 1.5% | 0.91 | 0.85 |
| Dart, Spitchwick | 3 | 3 | 0 | 2 (Princetown) | 57% | 1.21 | 0.68 |
| Dart, Sharrah Pool | 3 | 3 | 0 | 2 (Princetown) | 57% | 1.21 | 0.68 |
| Dart, Dartington Pontoon | 20 | 11 | 9 (monitor under 90%) | 2 (Princetown) | 14% | 0.87 | 0.77 |

The place ratios are sums over the panel overflows only; the left-out ones are not in them. They carry no interval,
because SPILL-CHANGE's place ranges did not hold their coverage. At 10 of the 13 places the CAP overflows held under
8% of the place's base-year spills, so **the place figure says almost nothing about the scheme**. Only the Dart places
are dominated by CAP overflows.

**Each CAP overflow with a working monitor.** Spills (hours) by year; 2025 expected if it had changed like comparable
unimproved overflows of its company and size band. "Share at or below" is the share of those unimproved overflows
whose own 2025 ratio was as low or lower: a description of where it sits, not a probability.

| Overflow | Places, ledger weight, river km | 2022 | 2023 | 2024 (completed) | 2025 | 2025 expected like unimproved: counts, hours | Share at or below: counts, hours |
|---|---|---|---|---|---|---|---|
| Benson STW (TWL00034), Thames | Wallingford 0.071, 2 km; Pangbourne 0.042, 25 km; Henley 0.011, 61 km; Hurley 0.007, 74 km | 13 (2) | 12 (164) | 101 (1,771) | 18 (361) | 9.7, 83 | 88%, 98% of 60 |
| Kings Sutton STW (TWL00255), Thames | Long Bridges 0.009, 72 km | 8 (14) | 16 (38) | 36 (310) | 6 (45) | 9.3, 26 | 38%, 87% of 60 |
| Wem Aston Road STW (SVT02498), Severn Trent | Ironbridge 0.011, 81 km | 58 (414) | 78 (470) | 131 (1,899) | 13 (116) | 53.3, 296 | 4%, 12% of 508 (all companies) |
| Bradford-on-Avon Culver Street (WXW00884), Wessex | Warleigh Weir 0.489, 12 km | 42 (92) | 58 (237) | 54 (276) | 4 (11) | 35.0, 120 | 0%, 1% of 78 |
| Princetown STW SO (SBB00985), South West | Sharrah 0.220, 22 km; Spitchwick 0.185, 26 km; Dartington 0.050, 56 km | 0 (0) | 253 (5,244) | 149 (1,824) | 101 (1,150) | 121.7, 2,562 | 30%, 12% of 74 |
| Princetown STW SSO (SBB00986), South West | as above | 0 (0) | 0 (0) | 102 (1,421) | 75 (1,135) | 0.5, 0.8 | 100%, 100% of 296 |

Monitors worked 90% or more in each year shown (lowest: Princetown SSO 94.7% in 2025, Benson 95.2% in 2022, Wem 90.4%
in 2022). The ledger weight is model accounting from Research Lab exhibit 2 (each link's share of the model's exposure
at the place), not a measured share of the water.

**What each says, and its limits.**
- **Bradford-on-Avon (Warleigh Weir).** The clearest: 4 spills in 2025 against about 35 had it changed like Wessex's
  comparable unimproved overflows; none of 78 such overflows fell as far. One overflow, one year after. It held 1.5% of
  Warleigh Weir's base-year spills from the panel, so it is a fact about this overflow, not about the swim spot.
- **Wem Aston Road (Ironbridge).** 13 against about 53; 4% of comparable overflows fell as far. It is 81 river km
  upstream with a ledger weight of 0.011.
- **Benson (four Thames places).** Above expectation in 2025 (18 against about 10 spills; 361 against about 83 hours).
  Its completion year, 2024, was its highest in four years. Its 2022 return reports 13 spills in 2.1 hours, a
  reported-data anomaly (below).
- **Kings Sutton (Long Bridges).** 6 against about 9 spills, near the middle of comparable overflows; hours above.
- **Princetown (three Dart places).** Not readable as a before and after on these returns. In the EA annual returns
  both overflows report 0 spills in 2022 with the monitor reported 100% working; the SSO also reports 0 in 2023, then
  102 in 2024 and 75 in 2025. This is a reported-data anomaly (below), not a confirmed reporting change. Taken at face
  value, the SO is a little below expectation and the SSO far above it.
- **Not in the panel**, yearly figures only: Islip STW (TWL00244; Wallingford, Clifton Hampden, Long Bridges) 70, 61,
  34 spills in 2023-25; Bloxham STW (TWL00045; Long Bridges) 94, 71, 28; Mile Oak STW (SVT01737; Shrewsbury) 122, 85,
  40. All three have no 2022 return row under their current id (their 2023 rows carry old ids ThW0131, ThW0026 and
  SVE1458, not linked here), so they have no base in this plan. Newman Lane (Alton) SPS (TWL00310; the Wey) had its
  monitor at 16% in 2022 and 87% in 2023; it reported 0 spills in 2025.

**Reported-data anomalies (observed after the run, not rules).** Source for each: the EA's Event Duration Monitoring
annual returns (OGL v3), as held in `data/processed/annual_returns.parquet`.
- Princetown STW SSO (SBB00986): 0 spills and 0 hours in the 2022 and 2023 returns, monitor 100% in both; 102 spills
  (1,421 hours) in 2024 and 75 (1,135) in 2025.
- Princetown STW SO (SBB00985): 0 spills and 0 hours in the 2022 return, monitor 100%; 253 spills (5,244 hours) in
  2023, 149 in 2024, 101 in 2025.
- Benson STW (TWL00034): 13 spills in 2.1 hours in the 2022 return, monitor 95.2%.
- Shrewsbury Millers Green CSO (SVT01619, an OP overflow upstream of Ironbridge): 28 spills in 12.9 hours in the
  2022 return, monitor 100%. Its 2023 to 2025 returns also report short spills (32 in 16.7 hours, 31 in 31.5, 26 in
  21.1), so short real events fit this one well.

Several explanations fit each one, and these notes cannot choose between them: a real change in how the overflow
operated (including the works or the scheme itself), a monitor that was new, moved or reassigned between outlets, or a
change in how events were counted or reported. None is verified. Each is a question for the company or the EA before
any outside use. None was removed from Part 1's figures; the sensitivity above shows the SSO's weight.

**What the notes do not say.** That the water at any place is cleaner, that any scheme caused a change, or anything
about bathing safety. A low spill count does not mean safe water. Overflows without a working monitor are not counted.

**Next.** The confirmation stays the first check's plan on the 2026 returns (about spring 2027), now with hours beside
counts as a reported second view. Linking the old ids (ThW0131, ThW0026, SVE1458 and others) would bring three more CAP
overflows into a base; that is a data fix for the overflow record, owner to be chosen. Ethan: whether any named-overflow
note may leave internal research; no public claim is made here.
