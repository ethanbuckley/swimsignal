# ml-combined-v2-live: statement, 15 December 2026

Written and pushed before any rain was fetched, any row built or any model fitted. The next step
[ML-COMBINED-V2-2026-12.md](ML-COMBINED-V2-2026-12.md) named.

## The question

ml-combined-v2 passed C1 and C2 on 1,435 unscored river samples from 2023 to 2026, and failed C3. As fitted it
cannot run live: its 48-hour rain, exposure and wet weeks are ERA5-Land, about 5 days late. Does the same model,
fitted on the rain production itself uses, beat production at river bathing waters when it runs live?

## Which held-out rows are left

**Correction, 15 December 2026:** the next sentence was wrong. 5,171 summer results at 226 archive river points that
RIVER-UNSEEN fetched and left out at its rule 1 had never been placed, built or read. They are now the subject of
[their own statement and read](ML-COMBINED-V2-LIVE-UNSEEN-2026-12.md). The shadow below is unchanged.

**None large enough for a test.** Every set of river E. coli rows this project holds has been read:

| Rows | Read by |
|---|---|
| RIVER-UNSEEN's 59 river points, 2012-22 | RIVER-UNSEEN read 0 and ML-COMBINED's river read (docs/river-unseen/reads.jsonl, docs/ml-combined/reads.jsonl) |
| The same points, May 2023 to August 2026 | ml-combined-v2's read, 15 December 2026 |
| Bathing waters, 2012-22 (the bench's held-out rows, 60 of them at rivers) | bench read 3 (docs/backtest-bench/ledger.jsonl) |
| Bathing waters, 2023-26 (the bench's seen rows, 943 at rivers) | development rows from the start |

The only unscored summer rows are the **60 September 2026 samples at the river points**, which v2's build dropped
because its ERA5-Land rain ended in August. Sixty rows in one month at about twenty points cannot carry an interval
that means anything. They are kept out of the fit and scored once, reported, deciding nothing.

So **the honest test is prospective**: a shadow log through the 2027 bathing season, with issue-time inputs only,
read once after the season against EA's results.

## The candidate

`scripts/ml_combined/ml_combined_v2_live.py`. It imports ml-combined-v2's frozen file (`ml_combined_v2.py`, sha256
`3271a2c6…`, refused at any other hash) for the own record, the tree settings, the export and the tree walk. Two
things differ, both forced by what a live build holds:

1. **Rain source.** Every rain input is Open-Meteo's archive with no `models` parameter (`best_match`), the rain the
   bench and production's own fit use: the 48 and 24 hours before the sample, the lead-0 exposure built from it
   (`logit_risk`), and the wet weeks. Live, the build's own forecast request gives the same inputs, as it does for
   production.
2. **Wet weeks.** `wet7` (local days D-13 to D-7, as v2) and `wet24` (D-30 to D-7) in place of `wet30` (D-36 to
   D-7). The build's forecast request holds 31 past days (`config.FORECAST_PAST_DAYS`), so D-36 is not there at issue
   time. Missing when under 90% of the window's hours have a value, as v2.

Groups: P (lrain48, lrain24, logit_risk, doy_sin, doy_cos), O (own record: results at least 7 local days old,
shrunk with m = 10, last 10, share over 900, count), U (log1p of the monitored overflows upstream), W (wet7, wet24).
Settings are v1's and v2's, untuned: depth 3, 100 trees, minimum leaf 30, learning rate 0.05, seed 20261214,
monotone where v2 had it.

**Fit rows**, all already read, none to be scored again:

- May to September rows at RIVER-UNSEEN's 59 points, 2012 to August 2026, rebuilt by `build_rows.py points` (spans
  `held_out` and `development`, `kept`) on `best_match` rain. September 2026 rows are kept out (above).
- The bench's river bathing-water rows, seen (943) and held-out (60), as they are: their rain is already
  `best_match`.

Each row's own record comes from the fit rows at its place, as v2's `fit` does.

## Download, sized before it runs

`best_match` rain is cached for 29 of the 85 river-point cells, 2023 to 2026 only. The fit needs 1,163 more
cell-years (85 cells, 2012 to 2026) and 3 at two bathing-water cells (2021-22): **1,166 cell-years**.

- Production's own fetcher (`rainfall.fetch_archive`, 10 cells a request, `strict`), into a scratch cache only.
- About 120 requests. Open-Meteo counts 2.6 a cell-year (`rainfall.call_weight`), so about **3,040 weighted calls**:
  under a third of one day's free limit (10,000), under the hour's (5,000).
- Paced at one request every 3 seconds, so at most about 520 a minute against the limit of 600. About 8 minutes.
- Stops at the first refusal. Nothing is fetched into the main checkout's cache.

## Freeze

The fitted model is exported to `data/processed/ml_combined_v2_live.model.json` (where the build reads its frozen
files; edited during the fetch, before any row was built or model fitted) with the own-record
state of each river bathing water at the end of the 2026 season (every result up to 30 September 2026, as counts and
sums, and the last 10). Its sha256 goes into an amendment and into the logger, which refuses any other file. That
happens before the logger can write a line.

## The shadow log (the test)

`src/dipcast/shadow_ml_v2.py`, called from the forecast inside a guard that logs and carries on if it fails. Off
unless `DIPCAST_ML_V2_SHADOW=1`.

- **Where:** every listed river spot whose bathing-water id has a record in the frozen file. Lead 0 (today) only,
  as v2 was read.
- **Inputs, all as the build holds them at issue:** production's own day row for today (48 and 24-hour rain from the
  forecast request, today's exposure, the date terms); the count of overflows upstream as the forecast lists them;
  `wet7` and `wet24` from the same forecast request's past days; the own record from the frozen 2026 state plus this
  season's EA results in the build's sample file whose local day is at least 7 days before today.
- **Comparator, logged on the same line:** production's `p_ecoli_gt900` for the same spot and day from the same
  build, as issued.
- **Fallback:** if any input is missing, the line logs no v2-live chance, `used: production`, and the reason.
- **Each line:** version, model sha, issue time (UTC), bathing-water id, day, both chances (and production's
  figure as published), which is used, every input. As the table `shadow_ml_v2_live` in the state database, the way
  the radar shadow logs, so it persists with the state. (Edited before the fit: this said a JSONL file.) No page,
  alert, level or score reads it. It is not the 2027 primary evaluation, which stays as frozen.
- **When:** builds from May to September, until 30 September 2028 at the latest (the 2028 season is needed only if
  2027 misses the row gate). If it is, the 2027 results must be added to the carried own-record state by a dated
  amendment before 1 May 2028, because the build's sample file holds only the current season.

## The read

**Once, on or after 1 November 2027**, against EA's results for 15 May to 30 September 2027 at the logged bathing
waters (the archive lags the season by weeks).

- **Pairing:** each sample is paired with the last line issued before its sample time on the same local day. A
  sample with no such line is not scored; the count is reported.
- **Outcome:** E. coli over 900 cfu/100 ml as reported; a ">" result counts as over, a "<" result as under.
- **Fallback lines** are scored with production's chance for both models (the candidate includes its fallback). The
  share that fell back is reported.
- **Row gate:** at least 300 paired samples at 10 or more bathing waters. Below it, no verdict for 2027: the log
  runs through the 2028 season under the same rules and the read happens once after it, on all rows.
- **Intervals:** 2,000 bootstrap draws of river systems (a system's bathing waters drawn together), seed 20261215.

| Condition | Figure, v2-live minus production | Passes when |
|---|---|---|
| C1 | Brier score for over 900 | the 95% interval is wholly below 0 |
| C2 | Brier with each model's average moved to the observed share by one logit constant over all rows | wholly below 0 |
| C3 | mean within-bathing-water Spearman rank correlation of chance with log10 E. coli, as v2, at bathing waters with 15 or more paired rows | wholly above 0 |

Outcome map, as v2: C1 and C2 pass means better beyond the average level; C1 alone means the gain is level; C1 fails
means no. C3 is its own claim: better at ordering a bathing water's own days.

Reported, deciding nothing: each model's Brier and mean chance, by bathing water and by month; the gain split
into level, between places and within places, as v2's diagnosis did; the 60 September 2026 rows.

## What a pass would and would not mean

A pass on C1 and C2 is evidence that v2-live's figure is better than production's at river bathing waters in 2027.
It would not by itself change what swimmers see: that needs a separate switch-on decision by Ethan, with the
figure's wording reviewed. A C1 pass with C2 failing would say production's average is off at these places, which
is cheaper to fix by recalibrating production.

## Limits, stated now

- One season, about 15 to 20 river bathing waters. The interval will be wide.
- The fit's rain is archive rain; live it is the forecast request's past days and forecast hours, as for production.
- Production's chance may change during 2027. The read uses the comparator as logged.
- Upstream count: the fit's `upstream` is the rows' own; live it is the forecast's count. The frozen file carries
  each bathing water's count from its fit rows and the log keeps both, so the read can check they agree.

## Amendment 1, 15 December 2026: fetched, built, frozen

Nothing below was scored. The September 2026 rows are scored after this is committed.

- **Fetch.** 1,166 cell-years as sized, 139 requests (123 planned; the rest retries after slow handshakes), none
  refused, nothing missing ([`fetch_log.jsonl`](ml-combined/v2-live/fetch_log.jsonl)). 46 bathing-water cell-years
  for the wet weeks were cloned from the main cache, which held them; no request.
- **Rows.** `build_rows.py points` on `best_match`: 2012-22, 6,322 rows at 59 points, no drops (`9c532d1c…`);
  2023-26, 1,492 of 1,495 (3 dropped: rain window), of which 57 are September 2026 (`3fc62c45…`).
- **Fit.** 8,760 rows at 79 places (6,322 + 1,435 point rows to August 2026 + 1,003 bathing-water rows); 45.2% over
  900; no wet week missing. Fitted 01:09 UTC on commit `40d19dd0`.
- **Frozen model:** `data/processed/ml_combined_v2_live.model.json`, sha256
  `9e343339a88e26e8ca3939a9a6a785e463f0cbded78a862d7458eb49addfd86f` (candidate `455f86a3…`, v2 `3271a2c6…`).
  The logger (`shadow_ml_v2.SHA256`) holds this hash and is off at any other.
- **Checks.** The export reproduces scikit-learn on every fit row (largest difference 0.0). The build's evaluator
  gives the same chance as the script's (0.0). From the carried state alone, the own record on 15 June 2027 at each of
  the 20 bathing waters equals v2's code on the full rows to 3e-15. The carried state ends at the last bathing-water
  result in the fit rows, 6 September 2026.

## Where it stands, 15 December 2026

**No retrospective test was possible, so none was run.** v2-live is fitted, frozen and wired into the build behind a
switch that is off. The test is the 2027 shadow, read once on or after 1 November 2027.

**The September 2026 rows (development, deciding nothing).** 57 samples at 16 river points, 45.6% over 900, scored
once after amendment 1 ([`september_2026.json`](ml-combined/v2-live/september_2026.json)): Brier 0.160 for v2-live,
0.270 for production as deployed; mean chance 0.50 and 0.23. That is the same direction as v2's read, on rows too few
to carry an interval. It is a check that the `best_match` version behaves, nothing more.

Established:

- The fetch, rows, fit and freeze in amendment 1, with the hashes there.
- The build's evaluator and carried own-record state give the script's figures exactly (amendment 1).
- The logger: off by default; off at any other model hash; one line per bathing water per build; a missing input
  logs production with the reason; results inside the 7-day lag change nothing; nothing outside May to September
  (`tests/test_ml_combined_v2_live.py`, 6 tests). The forecast tests that call `forecast_point` pass with it wired in.
- Shared inputs: fingerprints before and after identical; the scratch state stayed empty.

Not checked, and how it will be:

- **It has not run inside a real build.** The wiring is covered by the tests above with made-up inputs, not by a
  build. The first May 2027 build will show it; Claude checks the table in the first week of May.
- **Whether live `upstream` matches the fit's** at each bathing water: both are logged, so the first day's rows show it.
- **The rain mismatch.** The fit's rain is the archive; live it is the forecast request's past days and forecast
  hours. Production has the same mismatch. The read measures the result, not the mismatch.

## Recommendation for the 2027 shadow

Yes: start the 2027 shadow of ml-combined-v2-live at river bathing waters, with its wet weeks from the 31 days of rain
the build already fetches, which needs no CDS job and no new request; it is one `site.yml` line and one variable, and
nothing a swimmer sees changes.

## Ethan's steps to start the shadow

Nothing logs before May, so any time before 1 May 2027 will do. Nothing a swimmer sees changes either way.

1. In `.github/workflows/site.yml`, find the line `DIPCAST_RADAR_SHADOW: ${{ vars.DIPCAST_RADAR_SHADOW }}` (in the
   build step's `env:` block). Add these three lines directly under it, with the same 10-space indent:

   ```yaml
          # ml-combined-v2-live shadow (docs/ML-COMBINED-V2-LIVE-2026-12.md): 1 logs the frozen model beside production
          # at river bathing waters, May to September, in state only; publishes nothing; unset = off.
          DIPCAST_ML_V2_SHADOW: ${{ vars.DIPCAST_ML_V2_SHADOW }}
   ```

   Commit it to `main` yourself: my GitHub token cannot push workflow files.
2. Set the repository variable:

   ```bash
   gh variable set DIPCAST_ML_V2_SHADOW --body 1 --repo ethanbuckley/swimsignal
   ```

3. How you will know it worked, from the first build on or after 1 May 2027:

   ```bash
   gh release download state -p dipcast.duckdb -D /tmp/swimsignal-state --clobber --repo ethanbuckley/swimsignal
   ```

   ```bash
   cd ~/Documents/GitHub/dipcast && .venv/bin/python -c "import duckdb; print(duckdb.connect('/tmp/swimsignal-state/dipcast.duckdb', read_only=True).execute('SELECT issue_day, count(*), count(p_model) FROM shadow_ml_v2_live GROUP BY 1 ORDER BY 1 DESC LIMIT 3').fetchall())"
   ```

   Each day should show about 20 rows (one for each river bathing water), nearly all with a model chance. Before May the
   table does not exist yet, and the query says so.

The mistake most likely: setting the variable (step 2) without the `site.yml` line (step 1), or putting the line in
the tests step's `env:` block instead of the build step's. Either way nothing errors and nothing logs, because an
unset or unread variable means off. Other switches wait on `site.yml` the same way (`DIPCAST_LAKE_SAT_SHADOW` has no
line there either), so they can go in one commit.
