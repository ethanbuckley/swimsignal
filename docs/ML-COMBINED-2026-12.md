# ML-COMBINED: one gradient-boosted model on every cached signal, scored once on held-out years

Written 14 December 2026 at 21:15 UTC, against main `3a180a93`, before any model in this record was fitted.
**Nothing below the line "Dev results" existed when this was first pushed.** No held-out outcome has been read by this
work, and no figure has been computed against one.

Nothing on the site changes, whatever the result. No issued forecast, frozen file, active window or the 2027 primary
evaluation is touched. This is step 12 of the [year-round plan](AMBITION-APP-2026-12.md) extended to E. coli: the
machine learning queued there is all spill-model work (combined, regional, radar, duration), so this duplicates none
of it.

## The question

Does one machine-learning model that combines every signal cached at issue time give a better chance of an E. coli
result over 900 than the forecast the site issues now, on years neither was fitted on?

## Target, rows and why

- **Target:** the chance that an Environment Agency bathing-water sample's E. coli count is over 900 cfu per 100 ml
  (the bench's `over`). It is the line production's E. coli chance is about, so the two can be scored on the same
  rows with the same rule.
- **Not the log count.** Production gives a chance, not a count. The within-site order of the log count (`rho_site`)
  is reported, deciding nothing.
- **Rows:** the [backtest bench](BACKTEST-BENCH-2026-11.md) (#700). Fit on the seen rows (2,153 samples at 38 inland
  bathing waters, May to September 2023-26, the years production was fitted on). Score once on the held-out rows
  (2,395 samples, 2012-22), with `bench.py final`, which appends the read to the bench's ledger.
- **Not beaches.** The site issues no E. coli figure at beaches, so there is no current forecast to beat there, and
  the bench holds no beach rows.
- **Power, stated now.** 53 held-out results are over 900, 41 of them at lakes. 2,335 of the 2,395 held-out rows
  (97.5%) are at lakes; rivers are 60 rows at 2 sites. In the seen rows, lakes have 20 results over 900 in 1,210, and
  rivers 199 in 943. So this read is, in effect, a read at lakes, and the model learns most of what it knows about rain
  and overflows from rivers. Rivers cannot be judged here. A small real gain may not show.

## What was known when this was written

- The bench's records, and the published summaries of its two earlier reads (lake-range-v1 orders a lake's days better
  than production; its chance over 900 is no better). Every record this one cites.
- From the seen rows (development data): summary statistics of the input columns, and the count over 900 by season
  and water type (above).
- From the held-out file: only input columns (`bw_id`, `name`, `kind`, `lat`, `lon`, `sample_time`, `season`,
  `undertaker`), read to count rain cells and satellite coverage. No outcome column was read.

## Features, issue time only

Every feature is either in the bench row already or computed from data stamped before the sample. A test
(`tests/test_ml_combined.py`) checks that rain after a window's end, outcome columns and post-season columns cannot
change a prediction.

| Group | Feature | Source | Live at issue time? |
|---|---|---|---|
| P, production's inputs | `lrain48`, `lrain24`: log of rain in the 48 and 24 hours to the sample hour | Bench row (Open-Meteo archive, `best_match`) | Yes, as production reads it |
| P | `logit_risk`: modelled spill exposure from every upstream overflow | Bench row (spill model, lead-0 calibration, transport) | Yes |
| P | `lake`, `doy_sin`, `doy_cos` | Bench row | Yes |
| P | `sm`: soil moisture at 00:00 UTC of the sample day, river rows only (missing at lakes) | Bench row (Previous Runs, `ecmwf_ifs`) | Yes |
| S, the site | Site's share of results over 900, shrunk toward the pooled share (m = 10) | Training rows only | Yes (from 2023-26 samples) |
| S | Site's mean log10 count, shrunk toward the pooled mean (m = 10) | Training rows only | Yes |
| S | `log1p` of the number of monitored overflows upstream | Bench row | Yes |
| L, last sample | `prev_over_3d`: the site's previous sample that season, at least 3 days before, was over 900 (missing when none) | Bench row | Yes, if the lab reports within 3 days (not checked; BENCH RC0) |
| W, wet weeks | ERA5-Land rain over the 7 and the 30 whole days ending 7 days before the sample day (days D−13 to D−7, D−36 to D−7), `log1p` mm, missing below 90% of hours | Bulk ERA5-Land files (Copernicus CDS, #702), one source for every year | Yes: ERA5-Land-T runs about 5 days behind (#702 record), so the window ends a day inside that |

Inside `fit`, each training row's site figures leave out its own season, so the model learns how far to trust a site
figure that did not include the row. At prediction the site figures come from every training row. A site with no
training rows gets the pooled figures.

Why the wet weeks lag: a window ending at the sample would need ERA5-Land for the last 5 days, which does not exist at
issue time, and filling it from another source would give the live model inputs it was not fitted on. The 48 hours
before the sample are production's `best_match` rain. The days between (about D−6 to D−3) are in neither.

**Not in the model, and why.**

| Signal | Why not |
|---|---|
| Live spill status, recorded spill events upstream | No held-out year (2012-22) has either: status is polled from 2025, event files start in 2024 (2020 at two companies). A model using them cannot be tested on these rows. They are named for a later shadow variant |
| River flow and level | No gauge history is cached at the bench's sites |
| Water and air temperature | No cached source covers 2012-19 at these sites (the ERA5-Land weather on disk is April to September 2020-26 in one box). The season terms carry the seasonal part |
| Tide and coast | No beach rows |
| Satellite (Sentinel-2 NDCI) | 18 of the 38 sites have a series, May to September 2020-21 and 2023-26, none in 2022, none before 2020. A model using it cannot be tested on most held-out years. A development check at those 18 sites may be reported, deciding nothing |
| Forecast rain | The bench's rain is archive rain to the sample hour (a lead-0 hindcast). Leads 1 to 4 are not measured |
| `classification`, `discountable`, `abnormal_weather` | Set after the season or at the sample, not at issue. Excluded; the test checks it |

## The model

scikit-learn 1.9.1 (installed in the project's venv; LightGBM and XGBoost are not), `HistGradientBoostingClassifier`,
log loss, learning rate 0.05, L2 penalty 1.0, 64 bins, no early stopping, seed 20261214. Missing values go down
whichever branch fits better, which is how a lake's missing `sm` is handled. Kept small on purpose: 2,153 training rows.

**Tuned on the seen rows only**, by leaving one season out (2023 to 2026), pooled Brier score for over 900:

- grid: tree depth 2 or 3; 100 or 250 trees; at least 30 or 80 rows a leaf; monotone constraints on or off (when on,
  the chance can only rise with `lrain48`, `lrain24`, `logit_risk`, both site figures, `prev_over_3d`, both wet weeks
  and `sm`). 16 settings, all with every group.
- choose the lowest pooled Brier; settings within 0.0001 of it count as tied, and the smallest wins (depth, then trees,
  then leaf size larger, then constraints on; the last tie-break was added at 21:50 UTC, before any dev run).
- then the groups: with that setting, drop whichever of S, L and W lowers the dev Brier most when dropped, if any does;
  repeat until none does. P always stays.
- `bench.py dev` is then run once on the frozen candidate for the record.

Every dev run is written to `docs/ml-combined/dev.json` by `scripts/ml_combined/dev_tune.py`, which never opens the
held-out file.

## The read

After tuning, the candidate (`scripts/backtest_bench/candidates/ml_combined_v1.py`, self-contained) is committed with
its SHA-256 in a dated amendment below, pushed, and then read once:

```bash
python scripts/backtest_bench/bench.py final --candidate scripts/backtest_bench/candidates/ml_combined_v1.py \
  --statement docs/ML-COMBINED-2026-12.md
```

This would be the third read of the bench's held-out rows (ledger lines 1 and 2: lake-range candidates). Nothing about
this candidate was chosen after seeing a held-out result; the earlier reads' published summaries were known.

## Metric and pass rule, fixed now

- **Primary:** Brier score for over 900 on all 2,395 held-out rows, candidate minus `production_deployed` (the E. coli
  models as deployed: `ecoli_model.json` `7daf7c8e…`, `ecoli_model_sm.json` `34d1a7aa…`, the hashes the bench froze).
- **Pass:** the 95% interval from resampling water bodies within seasons (the bench's `ci95_season`, 2,000 draws, seed
  20261115) lies wholly below zero. Water-body seasons decide because there are only 9 water bodies; the water-body
  interval (`ci95`) is reported beside it and decides nothing.
- **Scope of a pass:** bathing-water lakes at lead 0, since 97.5% of the rows are lakes. Rivers untested.
- **Reported, deciding nothing:** the same difference at lakes, in seasons to 2016 and from 2017 (the archive rain's
  source most likely changes at 2017), and on rows never read before; within-site AUC and `rho_site` against
  production; the Brier difference from production refitted, the month rate and the site's own rate (whether the
  model adds more than the site's own record); the relative change in Brier.
- An interval that includes zero is not evidence that the two are equal.

## What each outcome leads to

- **Pass.** A shadow log: the model frozen and versioned, its inputs as they stood at issue time on each build,
  production's figure logged beside it on the same issues, a fallback to production when an input is missing, its own
  file, nothing shown to swimmers. Then a proposal for how it could reach a page behind a switch, off.
- **Interval includes zero.** No shadow on this evidence. A diagnosis of where it gained and lost: by water type,
  season, company and water body. The next candidate is named from it. The default, unless the diagnosis points
  elsewhere: the same form refitted on ERA5-Land river rows and read once on RIVER-UNSEEN's 6,322 river samples
  (2012-22, 59 points), where there are enough results over 900 to judge rivers.
- **Interval wholly above zero (worse).** The same diagnosis; this form is not taken further at lakes.

## Isolation

Own worktree; scratch `DIPCAST_ROOT`, `DIPCAST_STATE` and output in `~/dipcast-scratch/ml-combined/`. The bench rows,
the ERA5-Land files and the production model files are only read. Their SHA-256 (bench rows, the ERA5-Land files the
model opens, the model files) and the main checkout's `data/raw`, `data/processed` and `data/cache` (path, size and
modified time of every file) are fingerprinted before and after the runs. No download: every input is on disk.

---

## Dev results

Added 14 December 2026 after tuning, before the read. Seen rows only: development evidence. `production_deployed` is
in-sample on these rows (it was fitted on them), so the fair comparison here is production refitted the same way.
Every run is in [`docs/ml-combined/dev.json`](ml-combined/dev.json); `dev_tune.py` took 25 seconds.

**Setting chosen:** tree depth 3, 100 trees, at least 30 rows a leaf, constraints on. No other setting tied (the next
was 0.000145 behind). **Groups chosen:** P, S and W. With every group in, dropping L lowered the dev Brier from
0.063834 to 0.063676; then dropping S (0.066037) or W (0.064024) raised it, so both stay.

Pooled Brier for over 900, leaving one season out (2,153 rows, 219 over 900):

| Figure | All | Lakes (1,210) | Rivers (943) |
|---|---|---|---|
| ml-combined-v1 (P, S, W) | 0.0637 | 0.0172 | 0.1233 |
| Production refitted (same folds) | 0.0698 | 0.0163 | 0.1384 |
| Production as deployed (in-sample) | 0.0623 | 0.0162 | 0.1214 |
| Site's own rate | 0.0809 | 0.0158 | 0.1644 |
| Month rate | 0.0929 | 0.0240 | 0.1813 |

What each group adds to P alone (dev Brier, all rows): P alone 0.0663; with S 0.0640; with L 0.0652; with W 0.0660.

**`bench.py dev` on the frozen candidate** (run once, as stated; finished during the read because the machine was
loaded; [`docs/ml-combined/bench_dev.json`](ml-combined/bench_dev.json)). Differences from production refitted, with
the intervals over water bodies and over water-body seasons:

| Rows | Brier for over 900 | Within-site order (`rho_site`) |
|---|---|---|
| All (2,153) | −0.0061 (−0.0143 to +0.0008; −0.0121 to −0.0005) | +0.048 (−0.015 to +0.109; −0.012 to +0.096) |
| Lakes (1,210) | +0.0009 (−0.0003 to +0.0034; −0.0012 to +0.0042) | +0.115 (+0.027 to +0.208; +0.031 to +0.214) |
| Rivers (943) | −0.0152 (−0.0294 to −0.0003; −0.0278 to −0.0033) | −0.013 (−0.088 to +0.059; −0.080 to +0.016) |

At lakes the model orders a lake's own days better than production refitted, while its chance over 900 is no better.

**What dev says about the read, before it.** The model's dev gain is at rivers. At lakes it is slightly worse than
production refitted (+0.0009) and the site's own rate (+0.0014). The held-out rows are 97.5% lakes. So on dev
evidence the read is more likely to fail than pass. The procedure above was followed as written; it was not changed
after seeing this.

## Amendment 1, frozen before the read (14 December 2026, 21:30 UTC)

The candidate is frozen: `scripts/backtest_bench/candidates/ml_combined_v1.py`, SHA-256
`94d25fc41824bfdc8e5ac6481df1c1a5251b20cd8c99de0bbc7d1cd915f0bcf1`, commit `c4aa935a`. Setting and groups as
"Dev results" chose them. No held-out outcome had been read when this was pushed. Nothing about the metric, the
reference, the pass rule or what each outcome leads to has changed since the first push (`8ccafb89`); the one edit
before any dev run was the last tie-break, recorded where it applies.

`tests/test_ml_combined.py` (7 tests, synthetic rows) checks that rain after a window's end cannot change a feature,
that a window under 90% covered is missing and never zero, that outcome and post-season columns cannot change a
prediction, that a training row's site figures leave out its own season, and that one row's prediction does not depend
on the other rows scored with it.

`scripts/ml_combined/diagnose.py` breaks the result down by water type, water body, company, month and season band.
It refuses to run until the ledger holds this candidate's read.

## Amendment 2, a second read at river points (14 December 2026, 21:32 UTC)

Written while the bench read was running and before its result was known. It adds a read; it changes nothing above.

**Why.** The bench cannot judge rivers (60 held-out rows at 2 sites), and the dev gain is at rivers. RIVER-UNSEEN
(#705) holds 6,322 river samples from 2012-22 at 59 Environment Agency points that no model here was fitted on, with
rain and exposure rebuilt on ERA5-Land. The statement named this as the default next candidate on a fail; it is run
whatever the bench shows.

**Candidate `ml-combined-v1e`.** The frozen `ml_combined_v1.py` (`94d25fc4…`), unchanged, with two adjustments made in
the read script because of what the rows hold, not what they show: `sm` leaves group P (no held-out river point has
soil moisture, and an all-missing column cannot be fitted), and `lake` is 0 on every row. Same setting and groups.
Refitted on the 923 seen river rows rebuilt on ERA5-Land (`seen_river_rows_era5land.parquet`, `7fac233d…`), because a
model must be fitted and tested on the same rain source. No held-out point is a training site, so the two site figures
are the pooled ones everywhere; group S adds only the overflow count.

**Rows.** `heldout_rows_era5land.parquet` (`382a335e…`): 6,322 samples, 59 points, 33 river systems. RIVER-UNSEEN
read them once on 16 November with a different model. Known before this was written: that read's published Brier
scores (rain rule 0.286, production as deployed 0.300, refitted 0.305, its candidate 0.306, month rate 0.319; 48.3% of
results over 900) and its order figures. Nothing about v1 was chosen from them: v1 was frozen on the bench's dev rows
before this read was planned.

**Comparator.** Production as deployed for a river without soil moisture (`read.production_deployed` in
`scripts/river_unseen/read.py`, unchanged), on the same ERA5-Land inputs.

**Pass, fixed now.** Brier score for over 900, candidate minus production as deployed, on all 6,322 rows: the 95%
interval from 2,000 resamples of river-system seasons (seed 20261115) lies wholly below zero.

**Reported, deciding nothing.** The difference from production refitted, the rain rule and the month rate; the mean
within-point order correlation; seasons to 2016 and from 2017; by catchment band and by sampling purpose.

**A handicap both share, stated now.** Both models were fitted at bathing waters, where 21% of river results are over
900; at these points 48% are. Both chances will run low. A pass says the model sizes and orders river days better than
production under the same handicap. It does not say its figure is right at these points, which are not swimming spots
(48 of 59 are in the South West).

**What it leads to.** Pass: with the bench's dev evidence at bathing-water rivers, a shadow log at river places is
justified. Fail: no river shadow on this evidence, and a diagnosis.

**Script.** `scripts/ml_combined/river_read.py`. It refuses unless the candidate, this statement and itself are
committed and unchanged and every input matches its hash; it writes `docs/ml-combined/river_result.json` and appends to
`docs/ml-combined/reads.jsonl` whatever the result. `--dev` scores the seen rows on themselves and logs nothing (a test
of the script, in-sample, no evidence).
