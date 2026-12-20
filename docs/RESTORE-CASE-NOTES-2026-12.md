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

Places: every listed place in the overflow ledger (`data/research/overflow_ledger.v1.json`) with at least one CAP
overflow from the first check's panel upstream. The first check found 13. The script finds them again and stops if
the number differs.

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

Not yet run.
