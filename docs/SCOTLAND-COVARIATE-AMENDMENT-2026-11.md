# Amendment: Scottish forecasts keep the latest return year held, from 1 January 2027

Written 28 November 2026 and pushed before the code that applies it. Ethan's decision, 28 November 2026 ("Yes, write
it"), on the question the shadow-arm statement raised for him (`SCOTLAND-MAP-SHADOW-ARM-2026-11.md`, section 10).

## The problem

Every Scottish forecast (the live trial, the Scottish shadow and the `scotland-map-v1` arm) takes each overflow's
covariates (long-term average spills, spill hours, monitor uptime) from Scottish Water's return for the year before the
forecast's year (`sw_covariates.covariates_for`). The committed table ends at return year 2025. Scottish Water plans its
2026 file for March 2027. So from 1 January 2027 a forecast for 2027 finds no 2026 row for any overflow, and every one
falls to the default fill. On Gate A's rows, default covariates gave a level of 0.20 and a Brier skill of −0.28
(established, from the statement).

## The amendment

When the table holds no return for `year` − 1 at all (the case from 1 January 2027 until the 2026 file is added), a
Scottish forecast for `year` uses, for each overflow, the latest earlier return year the table holds for it with a
count. When the table holds return year `year` − 1, the rule is unchanged: that year only, and an overflow without a
count there takes the default fill as now. Nothing else changes: the spill model, the calibration map, the rain, the
arms, the stamps, the windows and every read rule stay as they are.

(Corrected before any code, 28 November 2026: the first wording applied the latest year per overflow at all times,
which would have changed figures now for overflows with no 2025 count but an older one.)

- **What it means in practice.** Until Scottish Water's 2026 file is added, January 2027 onwards uses return year 2025,
  the same values November and December 2026 used. The series Gate B reads keeps the same inputs across New Year rather
  than switching to defaults.
- **How rows say it.** Each logged row's `covariates` field reads `sw2025` when the year before was held (as now) and
  `sw2025-latest` when this amendment supplied it. The arm's stamp (`cov=sw:<file hash>`) is unchanged, because the
  values are the same; when the 2026 file is added the hash changes and the stamp with it, as before.
- **What is not known.** No test has measured a forecast run on covariates two years old. Gate A measured one-year-old
  covariates (level 0.98 to 1.03 after the map) and defaults (0.20). That a two-year-old return sits much nearer the
  first than the second is inferred, not measured. Gate B's read reports November to December and January apart, as
  already planned, so January's rows can be judged on their own.
- **Not changed.** Historical runs (Gate A, the 2021 backtest, any hindcast) keep `covariates_for` exactly as it is: the
  amendment is a separate function used only by the live and shadow path (`scottish_shadow.covariates`).

## When it takes effect

At the first build after it merges. Before 1 January 2027 it changes nothing: the year before (2025) is held for every
overflow that has a count, so every row still reads `sw2025` and every figure is identical (tested).
