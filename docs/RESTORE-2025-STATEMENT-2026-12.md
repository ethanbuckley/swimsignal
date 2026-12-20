# RESTORE, first check: did overflows with an improvement completed in 2024 spill less in 2025 than the year explains?

Written 20 December 2026 against `c616953` (PR #1066), before any improvement flag was joined to a 2025 count. Project
**RESTORE** ("did the restoration work?", [scoping](AMBITIOUS-RESEARCH-SCOPING-2026-11.md) section 4). Its owner is
Ethan; this is its first deliverable, built by the Claude session "galileo sprint 20 Dec". It uses SPILL-CHANGE's
company-wide expectation ([record](SPILL-CHANGE-2026-12.md)) instead of the rain caches RESTORE first planned.

**Exploratory, development grade.** The 2025 counts have been seen in aggregate (SPILL-CHANGE's held-out read and
other projects). Which overflows had an improvement completed has not been joined to them. The plan below is fixed
first so the comparison cannot be chosen after the outcome; it is still not fresh confirmation. The 2026 returns
(expected about spring 2027) are the confirmation, on overflows completed in 2025.

Nothing on the site changes. No company is named in a public figure (Ethan's decision, still open).

## Why this can run now

RESTORE's scoping said "no source gives an actual completion date per overflow". The EA annual returns do record, per
overflow and year, whether an improvement was **completed in that reporting year** (`overflow_record.parquet`,
column `improvement`, from `make_overflow_record.py`; 2024 and 2025 returns only). That gives a year, not a date, and
the company's own description of the action. The PR24 WINEP file holds deadlines from 31 March 2026 only, so it
cannot answer for 2025.

## Groups, from the 2024 return's `improvement` text

- **CAP:** contains "UWWTR improvement completed", "Env Act (SODRP) improvement completed" or "Bathing Water and/or
  Shellfish Water improvement completed".
- **OP:** contains "Operational improvement completed" and is not CAP.
- **NONE:** "No improvement action in reporting period" in both the 2024 and the 2025 returns.
- Everything else (ongoing only, or no 2024 text) is counted and not compared.

## Population and expectation

Overflows with a monitor working 90% or more in 2022, 2023 and 2025, a 2025 position and a group above. The base years
are **2022 and 2023**, both before any 2024 completion (2024 is skipped because it mixes before and after).

Expected 2025 count: E = (b + 0.5) x S_2025 / S_base, where b is the overflow's 2022 plus 2023 count and the sums run
over the **same company's NONE overflows**, excluding itself. Peers come only from NONE so that improvements elsewhere
do not lower the expectation. This is SPILL-CHANGE's R1 with a two-year gap and a cleaner peer set; it was not tuned.

## The measures

- **Primary, band-adjusted ratio:** overflows selected for improvement tend to be heavy spillers, which tend to fall
  back anyway. So within each band of base-year mean spills (0 to 10, 10 to 30, 30 to 60, 60 and over a year), take
  NONE's ratio ΣO / ΣE; the group's expected-if-like-NONE count is Σ over its overflows of E x that band's NONE
  ratio. The measure is the group's ΣO divided by that: 1 means it changed like comparable unimproved overflows.
- **Secondary:** the plain ratio of ratios (group ΣO / ΣE over NONE ΣO / ΣE), and each group's ΣO / ΣE.
- Intervals: 95%, 2,000 resamples of 50 km OSGB squares, seed 20261220. By company, reported, not deciding.

## What each outcome leads to

- **CAP's primary ratio has a 95% interval below 1** (and CAP has 30 or more overflows): RESTORE's record says, for
  these overflows, "spilled about X% less in 2025 than comparable overflows with no improvement, allowing for the
  year", with the interval, the group's size and the caveats below. Next: per-place case notes for listed places with
  a CAP overflow upstream, by 31 January 2027; the 2026 returns repeat it as the confirmation.
- **Interval includes 1:** "not shown in 2025", with the effect size; not "no effect". Next: the same plan on the 2026
  returns with 2025's completions (a larger group with a full year after).
- **CAP under 30 overflows:** case notes only, no pooled figure (RESTORE's stop rule in spirit).
- OP is reported the same way and decides nothing.

## Caveats fixed now

"Completed" is the company's own report and gives no date in the year. An improvement can change what a monitor counts
as well as what spills. Overflows chosen for schemes differ in other ways than base-year spills (size, company plans).
A count is not a water test.

## How to run

```
python scripts/spill_change/restore.py --out docs/RESTORE-2025-2026-12.json
```
