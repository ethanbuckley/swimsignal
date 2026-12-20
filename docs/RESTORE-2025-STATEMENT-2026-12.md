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

---

## Result

**Wording note, added 20 December 2026 after the result.** The title's "than the year explains" and "allowing for
the year" below mean: against the same company's unimproved overflows in the same years. That comparator carries every
change those overflows shared, not weather alone, and a difference from it is not evidence of cause.

Run once, 20 December 2026 at 13:26 UTC, from `89c6c22` (statement and script pushed first). Output as produced:
`docs/RESTORE-2025-2026-12.json`. Inputs: annual returns `9f8604f9…`, overflow record `bfdf5b33…`.

| Group (2024 return) | Overflows | Reported 2025 | Expected from the year | Ratio | Against comparable unimproved (primary) | Plain ratio of ratios |
|---|---|---|---|---|---|---|
| CAP, scheme completed | 46 | 1,848 | 2,963 | 0.62 | **0.69 (95%: 0.57 to 0.79)** | 0.63 (0.53 to 0.72) |
| OP, operational only | 750 | 25,719 | 33,639 | 0.76 | 0.83 (0.78 to 0.91) | 0.77 (0.72 to 0.85) |
| NONE, no action 2024 or 2025 | 5,149 | 86,581 | 87,608 | 0.99 | reference | reference |
| OTHER (ongoing, mixed) | 2,627 | 72,843 | 76,711 | 0.95 | not compared | not compared |

Outcome as stated: **shown**. Overflows whose 2024 return recorded a completed scheme reported about 31% fewer spills
in 2025 than unimproved overflows of similar base-year size, allowing for the year (interval 21% to 43% fewer).
Adjusting for size moved the figure from 0.63 to 0.69: part of the plain fall is overflows chosen because they
spilled a lot, falling back anyway. Development grade: the 2025 counts had been seen in aggregate.

**Where it rests.** 35 of the 46 CAP overflows are South West Water's (23, ratio 0.66) and Severn Trent's (12, 0.39);
Wessex 5, Thames 3, Anglian 2, Northumbrian 1. So it is mostly a two-company result. 35 of the 46 had a base mean of
30 or more spills a year, where the NONE reference has 1,410 overflows. Company ratios are the plain ΣO/ΣE, not
band-adjusted, and decide nothing.

**What it does not say.** That the water downstream is cleaner; that any scheme caused the fall rather than a change in
monitoring or counting at the same overflow; anything about overflows completed without a working monitor.

**Listed places with a CAP overflow upstream (13)**, for RESTORE's case notes: Pangbourne Meadow, Wallingford Beach,
Clifton Hampden, Henley-on-Thames, Hurley and Long Bridges Oxford (River Thames); River Wey at Waverley; River Severn at
Ironbridge and in Shrewsbury; River Avon at Warleigh Weir; River Dart at Spitchwick, Sharrah Pool and Dartington
Pontoon.

**Option B.** RESTORE was to start after option B's read so that nothing pre-empted it. On 20 December option B's
results still read "Not yet run" (`docs/UPGRADED-OVERFLOWS-TEST-B-2026-10.md`). Its outcomes are January to August
2026 spill days from the EA's start and stop file; this check reads only the 2022 to 2025 annual returns, so it opens
none of them. Option B's overdue read is Ethan's or a research session's to schedule.

**Next.** Per-place case notes for those 13 by 31 January 2027 (RESTORE's record date), with each overflow's own
before and after beside the year's expectation. Confirmation: the same plan, unchanged, on the 2026 returns with
2025's completions (about spring 2027). Ethan: whether a public page may say a named company's scheme was followed by
fewer spills than comparable unimproved overflows.
