# Gate B: how its pieces are combined at the February read

Written 28 November 2026 and pushed before the code that computes it. Gate B is the Scottish shadow's live check
(`docs/SCOTLAND-PLAN-2026-10.md`, section 6; computation fixed in `scottish_shadow.py` on 11 October 2026). The
shadow-arm statement (`SCOTLAND-MAP-SHADOW-ARM-2026-11.md`, section 10) said how its pieces combine "is a decision to
state before the read". This is that statement. No Gate B score was looked at to write it.

## The problem

Gate B scores each arm apart, where an arm is the forecast's version stamp less its code part. The rule of 11 October
says why: "a new spill model, calibration map or covariate file starts a new arm". But the stamp also carries the
E. coli model's hash (`ecoli=`), and the E. coli model plays no part in a spill chance, which is all Gate B scores. It
was refitted on 12, 13, 17 and 25 October, and the 1 November read found five pieces of 3 to 7 days, each too short to
judge (`SCOTLAND-TRIAL-2026-11.md`). Splitting on it was never the rule's intent.

## The read rule, fixed now

1. **Rows.** Gate B's scored rows as now: overflow-days at leads 1 to 3, the forecast issued latest by 08:00 local
   (or the first of the day), stuck site-days left out, target days **1 November 2026 to 31 January 2027** (the plan's
   window).
2. **Pieces.** Rows whose stamps differ only in `code=` or `ecoli=` are one piece. A change of spill model (`spill=`),
   calibration map (`cal=`), rain source (`rain=`) or covariate file (`cov=`) still starts a new piece, as on
   11 October.
3. **The judged piece.** The piece with the most target days in the window; on a tie, the later one. Every other piece
   is reported beside it and decides nothing.
4. **Pass.** Gate B's own: at least 200 distinct overflow-days with a spill, and the lower end of the 95% interval of
   Brier skill against climatology above zero (2,000 resamples of target days, seed 0).
5. **Reported, deciding nothing.** The judged piece's November to December and January apart (January uses the
   covariate amendment, `SCOTLAND-COVARIATE-AMENDMENT-2026-11.md`); every row in the window pooled regardless of stamp;
   the existing per-arm table, unchanged.
6. **Too few spill-days.** If the judged piece has under 200, Gate B is not judged in February. The read repeats once,
   on or after 3 March 2027, over 1 November 2026 to 28 February 2027 with this same rule. No further extension
   without a new statement.

## What follows

- **Pass:** the live check supports the Scottish trial at leads 1 to 3. Making it permanent still needs Scottish Water
  to name the live feed's licence (plan section 1, point 2), which is Ethan's contact.
- **Not passed:** the trial keeps its label and the record says where skill fell short; the 2021 backtest remains the
  evidence for the limited release.
- **Either way:** the mapped arm's own read (`SCOTLAND-MAP-SHADOW-ARM-2026-11.md`) is separate and unchanged.

## How it is computed

`scottish_shadow.gate_b_read(rows)`, written into the shadow's scores beside the existing `gate_b` table, which is not
changed. Tests in `tests/test_scottish_shadow.py` use made-up rows.
