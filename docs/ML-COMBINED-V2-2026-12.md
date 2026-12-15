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

## Result, 15 December 2026: C1 and C2 pass, C3 fails

**In one line: at 30 EA river monitoring points in 2023-26, v2's chance of a result over 900 scored a Brier of 0.157
against production's 0.343. The gain is knowing which places run high. It is no better at telling a place's bad days
from its good ones.**

### The read

The rows were built at about 00:15 UTC by `v2_read.py build` (13.6 s): 1,435 rows at 30 points, `e7b679f0…`, the 60
September 2026 samples dropped as expected. The read ran once at 00:15:50 UTC on commit `c966e495`
([`result.json`](ml-combined/v2/result.json), logged in [`reads.jsonl`](ml-combined/reads.jsonl), committed as
`87162611`). 695 of the 1,435 results (48.4%) were over 900. 66 river-system seasons; 26 points with 15 rows or more.

| Figure | Brier over 900 | Level matched | Mean chance | Within-point order |
|---|---|---|---|---|
| **ml-combined-v2** | **0.157** | **0.156** | 0.460 | 0.438 |
| Production as deployed | 0.343 | 0.239 | 0.151 | 0.412 |
| v2 without the own record | 0.208 | 0.207 | 0.455 | 0.471 |
| v1e (ML-COMBINED's river variant) | 0.308 | 0.245 | 0.216 | 0.322 |
| v2, own record 30 days old | 0.161 | 0.160 | 0.463 | 0.415 |
| Production refitted | 0.347 | 0.242 | 0.145 | 0.371 |
| Rain rule | 0.314 | 0.244 | 0.223 | 0.265 |
| Month rate | 0.323 | 0.255 | 0.218 | −0.059 |

| Condition | v2 minus production | 95% interval | |
|---|---|---|---|
| C1, Brier | −0.186 | −0.242 to −0.135 | **passes** |
| C2, level matched | −0.083 | −0.105 to −0.061 | **passes** |
| C3, within-point order | +0.025 | −0.035 to +0.073 | **fails** |

By the statement's map: **C1 and C2 pass, so v2 is better at these points beyond the average level.** C3 is its own
claim and fails: v2 is not shown to order a point's days better than production.

Reported, deciding nothing:

- **What the own record adds**, with the fit rows held equal: v2 minus v2 without it, −0.051 (−0.067 to −0.036), the
  same level matched (−0.051). It makes the order within a point slightly worse: −0.033 (−0.096 to −0.014).
- v1e minus production: −0.035 (−0.048 to −0.022), and +0.006 (−0.007 to +0.021) level matched, as in read 2.
- A record 30 days old instead of 7: Brier 0.161, worse than 7 days by 0.0035 (0.0010 to 0.0063). Most of the gain
  does not need fresh results.
- By catchment band, level matched: large (134 rows, 4 points) −0.019 (−0.057 to +0.002); medium (835, 17) −0.087
  (−0.120 to −0.056); small (466, 9) −0.069 (−0.092 to −0.046).
- By year: C1 and C2 both below zero in each of 2023, 2024, 2025 and 2026 (2026 to August).
- Shared inputs: fingerprints before and after are identical, including the sealed table and the main checkout's
  data tree; the scratch state stayed empty.

## Diagnosis (after the read, exploratory)

Computed after the read, on rows now seen ([`diagnosis.json`](ml-combined/v2/diagnosis.json)). It explains the result;
it is not a new test.

**Where the −0.186 comes from.** Matching each model's level to the share over 900 in hindsight, first over all rows
and then at each point:

| Part | Size | How it is measured |
|---|---|---|
| Production's average level is too low | −0.103 | C1 minus C2 |
| Knowing which places run high | −0.073 | C2 minus the per-point matched difference |
| Left within a point's days | −0.010 (−0.016 to −0.005) | each point's level matched in hindsight |

- Across the 26 points with 15 rows or more (shares over 900 from 0% to 94%), the rank correlation of a point's mean
  chance with its share over 900 is 0.87 for v2, 0.43 without the own record, and 0.28 for production.
- With each point's level matched, v2 and v2 without the own record are level (−0.006 to +0.002). So the own record's
  whole gain is between places.
- Calibration by tenths of v2's chance: within 0.12 everywhere; too low at the top (0.68 against 0.79 observed,
  0.76 against 0.86) and too high at the bottom (0.09 against 0.04).
- Every scored row had more than 30 earlier samples at its place. The read says nothing about a place with a short
  record, such as a recently designated bathing water.

**In plain words.** At these points a place's own past results say much more about its chance of a result over 900
than rain and spills do. v2 knows which places usually run high and which run clean. It does not pick a place's bad
days better than production.

## Live inputs

The statement asked what a pass would need live. As fitted, v2 cannot run live, and for more reasons than #977's
shadow:

| Input | Fitted on | Live? |
|---|---|---|
| Rain in the last 48 and 24 hours | ERA5-Land at the sample hour | **No.** ERA5-Land runs about 5 days behind (ECMWF, as #702's record quotes). Production's live rain is Open-Meteo `best_match`, which failed #702's match check against ERA5-Land |
| Exposure (`logit_risk`) | the spill model on ERA5-Land rain | **No**, for the same reason |
| Wet weeks | ERA5-Land, ending 7 days before | Only with a live ERA5-Land source: #977's blocker |
| Own record | EA samples at least 7 days old | At bathing waters, production already gets results through the archive, "a few days later" (`src/dipcast/ingest/bwq.py`; not measured). A 30-day-old record kept most of the gain |
| Overflows upstream | the overflow list | Yes |

**Would Open-Meteo's `era5_land` do?** Not as tested. Four requests on 15 December 2026 (one cell, 51.5° N 0.2° W,
`models=era5_land`, hourly `precipitation`): 1 to 14 December 2026, November 2026, August to October 2026 and 1 to 7
July 2025 all came back with no precipitation value at all. The 2025 week rules out a simple delay. Inferred, not
checked against Open-Meteo's documentation: its `era5_land` model does not serve precipitation under that name. The
live ERA5-Land route is the CDS, from a Mac job.

**The live version, `v2-live`.** The same code fitted on rows whose 48-hour rain and exposure come from production's
own live source (Open-Meteo `best_match`), so a live build gives it the inputs it was fitted on. Wet weeks either from
a CDS Mac job or left out, decided in its statement before any fit. The cache holds `best_match` rain for 29 of the 85
cells, 2023-26 only, so its rows need a fetch, sized in its statement first. Its test cannot be these 2023-26 rows
again (they are now read): it is a prospective 2027 shadow at river bathing waters and at these points.

## What this leads to

**Nothing changes for swimmers.** These are monitoring points, mostly not swimming spots. At river bathing waters
production was fitted on those sites' own samples, so its level there may be right, and the large level gain here may
not carry. That is what a shadow would test.

**Next deliverable (Claude):** the `v2-live` statement, with the `best_match` fetch sized, by 15 January 2027; fitted and
frozen, with a shadow logger built and tested, before 1 May 2027.

**Superseded, 15 December 2026:** [ML-COMBINED-V2-LIVE-2026-12.md](ML-COMBINED-V2-LIVE-2026-12.md) builds `v2-live`. Its wet weeks come from the 31 past days the build's own rain request already holds, so no CDS job is needed and step 2 below falls away. I was wrong to offer only a CDS job or leaving them out. The variable is `DIPCAST_ML_V2_SHADOW` and the log is the state table `shadow_ml_v2_live`; the steps in that record replace these.

**Ethan's steps**, only if he wants the 2027 shadow:

1. Say yes or no to a 2027 shadow of `v2-live` at river bathing waters. Nothing is shown to swimmers either way.
2. Choose the wet weeks' source: a CDS Mac job (the same one #977's shadow waits on, so one job serves both), or tell
   me to leave wet weeks out of `v2-live`. Leaving them out needs nothing from you.
3. When the logger's PR is merged, add its `site.yml` line and the repository variable `DIPCAST_ML_COMBINED_V2_SHADOW`
   set to `1`. You will know it worked when the state release's `shadow_ml_combined_v2.jsonl` gains a line for each
   river bathing water on each build. The likely mistake: setting the variable without the `site.yml` line. Unset or
   unread, it stays off, so nothing errors and nothing logs.

## Interview line

> We built a machine-learning model from what we hold at forecast time: rain in the last two days and the weeks before,
> our forecast's own sewage-spill figure, the overflows upstream, and each place's own past results. We froze it and
> scored it once on Environment Agency samples it had never seen: 1,435 samples from 2023 to 2026 at 30 river monitoring
> points. Its error score for the chance of a bad result was less than half our published forecast's (Brier 0.157
> against 0.343). Most of that is knowing which places usually run high; it isn't better at picking a place's bad days.
> Those are monitoring points, not swimming spots, so nothing has changed for swimmers yet. The next step we've planned
> is running it beside the live forecast at river bathing waters in 2027, and only a pass there would change what we
> show.
