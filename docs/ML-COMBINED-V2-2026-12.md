# ml-combined-v2: a place's own record, stated before any fit

Written 15 December 2026, before ml-combined-v2 has been fitted on any row and before any 2023-26 river point row has
been built. **Nothing below the line "Result" existed when this was pushed.** The next step named by
[ML-COMBINED](ML-COMBINED-2026-12.md) (#977, merged).

Nothing on the site changes. No forecast, frozen file, active window or the 2027 primary evaluation is touched.

## The question

ML-COMBINED's river read passed only on level. Its model had no record for the 59 river points, so it gave every
point the pooled figure, and it beat production because production runs low there. With levels matched in hindsight
the gain was −0.0014 (−0.0084 to +0.0053), and it ordered a point's days worse (0.327 against 0.376).

**Does a place's own record up to the forecast date make the chance of a result over 900 better than production's,
and is any gain more than the average level?**

The three conditions below are fixed now, so a win on level and a win on ranking are told apart before the read.

## The rows it is scored on, and why they count

May to September samples from 2023 to August 2026 at RIVER-UNSEEN's 59 kept points (EA river monitoring points, not
bathing waters). They come from the sealed table `swimsignal-private/river-unseen/samples.parquet`, rows with `kept` and
`span == "development"`.

**No model has scored them.** Checked on 15 December 2026:

- `docs/river-unseen/reads.jsonl` holds one read, of 2012-22. `docs/ml-combined/reads.jsonl` holds one, of 2012-22.
  The register row RIVER-UNSEEN says "The 2023-26 rows at these points are unscored".
- `build_rows.py points` joins results to inputs. Its `development` span has never been built: there is no such file
  in `swimsignal-private/river-unseen/` or under `~/dipcast-scratch/`.
- RIVER-WINTER and RIVER-WINTER-DAYS read these points in October to April only. The rows on disk from the latter
  are months 10 to 4 (364 rows). RIVER-WINTER's `--dev` trial used 2012-22 summer rows.
- PLACE-LEVEL and the river level candidate used the 2012-22 rows only.

What this cannot rule out: someone reading the raw results in the sealed table by hand without a record. Nothing
suggests it.

**Their class.** RIVER-UNSEEN's own statement named them development rows and kept them out of its read. No model has
been fitted to them or scored on them, so a frozen model scored once on them is a frozen-model backtest at these
points. It is held out in time, not in place: the same points' 2012-22 samples were read, and the idea for v2 came
from that read. A pass is evidence for these points in later years. It says nothing directly about bathing waters.

**Counts, from every column of the sealed table except the result.** 1,495 samples at 30 of the 59 points (29 points
have no kept summer sample after 2022), in 21 river systems and 66 river-system seasons:

| Year | May | June | July | August | September |
|---|---|---|---|---|---|
| 2023 | 54 | 73 | 65 | 71 | 56 |
| 2024 | 93 | 83 | 100 | 87 | 79 |
| 2025 | 103 | 103 | 108 | 65 | 52 |
| 2026 | 41 | 72 | 69 | 61 | 60 |

By catchment band: large 138 samples at 4 points, medium 862 at 17, small 495 at 9. 26 points have 15 samples or
more. The ERA5-Land rain on disk ends at August 2026, so the 60 September 2026 samples will drop at the 90% rain-cover
rule, as 20 did in RIVER-UNSEEN. About 1,435 rows are expected. In 2012-22, 48% of results at the 59 points were over
900, so the read should have many events; its width is set by the 66 river-system seasons.

**No download.** Every one of RIVER-UNSEEN's 85 rain cells (points and upstream overflows) has ERA5-Land files for
2023, 2024, 2025 and 2026 in `~/dipcast-scratch/era5land/cache/rain`, checked on 15 December 2026.

## No bathing-water read on the bench

The bench (#700) gives a candidate its held-out rows with every outcome blinded. A place's running record needs the
results of its earlier held-out samples, so it cannot be computed inside the bench without changing #700's scoring script.
And ML-COMBINED's bench read 3 read all 2,395 held-out rows; a v2 read would be a second variant of one family on the
same rows, which the bench's record calls weaker evidence. So there is no bench read. At bathing-water rivers the test
is a prospective one, after this.

## The candidate, `ml-combined-v2`

`scripts/ml_combined/ml_combined_v2.py`. It reuses the frozen v1 file (`94d25fc4…`) for the ERA5-Land wet weeks and
the model settings, and checks that file's hash.

| Group | Features | Monotone |
|---|---|---|
| P, production's inputs | `lrain48`, `lrain24`, `logit_risk`, `doy_sin`, `doy_cos` (no `lake`: rivers only; no `sm`: the points have none) | up for rain and exposure |
| O, the place's own record | `own_meanlog`, `own_recent`, `own_rate900`, `own_n` | up for the first three |
| U, upstream | `lupstream`: log1p of the monitored overflows upstream | none |
| W, wet weeks | `wet7`, `wet30`: ERA5-Land, days D−13 to D−7 and D−36 to D−7, as v1 | up |

**The own record.** For a row at place p sampled at time t: every earlier row at p whose local sample day is at
least 7 days before t's local day. The 7 days stand for the lab and publication delay; it is an assumption, not a
checked figure. With n such rows, k of them over 900, and μ0 and p0 the pooled mean log10 count and share over 900 of
the fit rows:

- `own_meanlog` = (sum of their log10 counts + 10 μ0) / (n + 10)
- `own_recent` = the same over the last 10 of them only
- `own_rate900` = (k + 10 p0) / (n + 10)
- `own_n` = log1p(n)

A place with no earlier row gets the pooled figures and `own_n` = 0. History comes from built rows only: a sample the
row builder dropped is not in anyone's history, in the fit or the read. No season is left out: every input is from
before the forecast date, so the same rule holds in fitting and in scoring.

**Settings.** v1's, unchanged and not tuned: gradient-boosted trees (scikit-learn), depth 3, 100 trees, at least 30
rows a leaf, learning rate 0.05, L2 1.0, 64 bins, seed 20261214, monotone constraints as above. No development run
changes them.

**Fit rows, 7,245, all read before.** RIVER-UNSEEN's 6,322 held-out rows (2012-22, `heldout_rows_era5land.parquet`,
`382a335e…`) and the bench's 923 seen river rows rebuilt on ERA5-Land (2023-26 bathing waters,
`seen_river_rows_era5land.parquet`, `7fac233d…`). Every input is ERA5-Land, as in the scored rows. The fit rows hold no
2023-26 sample at any scored point.

**Frozen before any scored row is built.** The fitted model goes to `docs/ml-combined/v2/ml_combined_v2.model.json`
with its SHA-256, and the comparison model `ml-combined-v2-noown` (the same code without group O, fitted on the same
7,245 rows) beside it. Both are committed before `build_rows.py points … development` runs.

## The comparisons, fixed now

All on every scored row. Intervals are 95%, from 2,000 resamples of river-system seasons with replacement
(RIVER-UNSEEN's unit and seed, 20261115); a season drawn twice counts twice.

- **C1, the Brier score.** Brier for over 900, v2 minus production as deployed (`data/processed/ecoli_model.json`,
  `7daf7c8e…`, through RIVER-UNSEEN's `production_deployed`). Passes when the interval lies wholly below zero.
- **C2, level matched.** Each model's chances moved by one constant on the logit scale until their mean equals the
  share of scored results over 900 (computed once, on all scored rows, from the results). Then the same difference
  and interval. Passes when the interval lies wholly below zero. This removes any gain from the average level alone.
- **C3, ranking within a point.** The mean over points with 15 or more scored rows of the Spearman correlation
  between the chance and the measured log10 count, v2 minus production. Each resample recomputes every point's
  correlation on the rows drawn. Passes when the interval lies wholly above zero.

**What each outcome leads to.**

- **C1 and C2 pass:** v2 is better at these points beyond the average level. The record then says what live inputs a
  forecast would need and writes Ethan's steps. A shadow log at river bathing waters is the next test there.
- **C1 passes, C2 fails:** the gain is the average level again, as v1e's was. No claim about ranking; no shadow from
  this read.
- **C1 fails:** no. The diagnosis says where.
- **C3** is reported as its own claim, pass or fail, whatever C1 and C2 do.

An interval that includes zero is not evidence that two models are equal.

**Reported, deciding nothing.** v1e (ML-COMBINED's river variant, fitted as in its read 2); `ml-combined-v2-noown`
(what the own record adds, with the fit rows held equal); the rain rule and month rate; mean chance against the share
over 900; by catchment band and by year; v2 with a 30-day lag instead of 7 (same fitted model, the record computed
with the longer lag), for places whose results publish slowly.

## Procedure

1. This statement is pushed.
2. The candidate, the read script and their tests are committed. Tests use made-up rows only.
3. `scripts/ml_combined/v2_read.py freeze` refuses unless 1 and 2 are committed and the fit rows match their hashes.
   It writes the two model files. They are committed and pushed with their hashes in an amendment.
4. `v2_read.py build` refuses unless the model files are committed. It runs `build_rows.py points … development`
   unchanged, in a scratch root, and prints counts only.
5. `v2_read.py read` refuses unless everything above is committed and unchanged. It scores once, writes
   `docs/ml-combined/v2/result.json` and appends a line to `docs/ml-combined/reads.jsonl`, whatever the result.

**Isolation.** Scratch `DIPCAST_ROOT` (APFS clones of the main checkout's `data/raw` and `data/processed`, this commit's
tracked data laid over), `DIPCAST_STATE` and a `DIPCAST_CACHE` holding clones of only the 85 cells' ERA5-Land files for
2022-26. Fingerprints of the shared inputs before and after, including the sealed table.

## Limits known now

- These are monitoring points, mostly not swimming spots. A pass is about them.
- The own record here comes from the EA archive's kept summer samples. A live forecast at a river bathing water would
  take it from that site's bathing-water results; at other places there is none, and v2 falls back to the pooled
  figure.
- The 7-day delay is assumed. The archive's real publication delay at monitoring points is not checked.
- v2's 48-hour rain and exposure are ERA5-Land, which runs about 5 days behind. As fitted, v2 cannot run live. If it
  passes, the readout says what a live version needs.

**Edit before any fit.** One word in "No bathing-water read on the bench" was changed after the first push (commit
`30ab6dc3`, 00:08:51 UTC): a word on the style list was replaced by "scoring script". Nothing else changed.

## Amendment 1, 15 December 2026: frozen before any scored row is built

`v2_read.py freeze` ran at 00:12:58 UTC on commit `bd5df8ae`, on the 7,245 fit rows (79 places: the 59 points and 20
bathing waters). No 2023-26 point row existed then.

| File | SHA-256 | Exported trees against scikit-learn on the fit rows |
|---|---|---|
| `scripts/ml_combined/ml_combined_v2.py` | `3271a2c647c7dd1e8a749a221c9098e51ae8b550f8641d9ae73d9564134a791a` | |
| `docs/ml-combined/v2/ml_combined_v2.model.json` | `59e2c2eeed6d90642530f699835dab378ea4eb3aa272915a2c3f753b1183106c` | largest difference 0.0 |
| `docs/ml-combined/v2/ml_combined_v2_noown.model.json` | `4a0c9eaa0e29709074c7660218f3dd1864fa6893f3d904a9acc482d2c6cdbc89` | largest difference 0.0 |

Pooled figures of the fit rows: 44.9% over 900, mean log10 count 2.947. `selftest` then ran the scoring path on
1,500 of the fit rows (in sample; it prints no figure) to check that it runs: 78 seconds, no missing chance. Shared
inputs fingerprinted before any run: `docs/ml-combined/v2/fingerprint_before.json` (the sealed table's SHA-256
`95ca8c9f…` matches RIVER-UNSEEN's manifest).
