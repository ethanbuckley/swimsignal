# Scotland trial: frozen-model backtest on 2026

Protocol written 28 November 2026 and pushed before Scottish Water publishes its 2026 overflow event file. Main was
at `a9e7291d`. Route: [Backtest instead of waiting](RESEARCH-WORKFLOW.md). Asked for in the SCOT-TRIAL row of the
[recovery register](RESEARCH-RECOVERY-2026-10.md): "A 2026 protocol pushed by end Feb 2027, before Scottish Water's
2026 file". Modelled on the [2021 backtest](SCOTLAND-2021-BACKTEST-2026-11.md), which passed on 10 November 2026.
Contains Scottish Water data licensed under the Open Government Licence v3.0 (the covariates and the map).

No code was run to score anything for this protocol, no rain or Scottish Water data was fetched, and no model, map
or table was changed. Section 3 lists the counts read to size the rain budget.

Nothing below may change after a 2026 forecast is scored. A different rule would be a new, dated rule beside this
one, and the record would report both. Amendments before the 2026 file is downloaded may fix procedure (a URL, a
loader detail). They may not change the frozen files, the test window, the metric, the interval or the pass rule.

**Established** means read in a file or the code named beside it, or counted on 28 November 2026. **Inferred** means
a deduction that no source settles.

## 1. The question

Does the Scotland trial's forecast, frozen as it stands, beat each overflow's own earlier-years spill rate, at the
right level, on 2026? The spill model, the covariate rule and the calibration map were never fitted, chosen or
checked on any 2026 day before 11 October 2026 ([inventory](SCOTLAND-2026-BACKTEST-INVENTORY-2026-11.md), section 2).

Two things are new compared with 2021:

- **Many more overflows.** The covariate table holds a 2025 count for 1,287 overflows, against 273 for 2024
  (established, counted on 28 November 2026). So about 1,138 overflows could enter the test set, against 83 in 2021
  (section 3).
- **Leads 1 to 3 can be tested on an unseen year.** The map's only check at leads 1 to 3 is on 2025, which is
  exploratory because 2025 was seen in aggregate ([trial record](SCOTLAND-TRIAL-2026-11.md), section 1). Open-Meteo
  holds archived forecasts for 2026 for English cells (established) and, inferred, for Scottish ones (section 3).
  If so, this test gives the first unseen evidence at those leads.

A pass supports the existing limited release only: the twelve listed Scottish spots, labelled trial. It changes no
level, threshold, wording or switch. `DIPCAST_SCOTLAND_TRIAL` stays Ethan's.

## 2. What is frozen

SHA-256 computed on 28 November 2026 with `shasum -a 256` on the files committed at `a9e7291d`, except the
two event files, which are not committed and were hashed in the main checkout.

| Part | File | Identity |
|---|---|---|
| Spill model | `data/processed/spill_model.pkl` | SHA-256 `faa7917e2be725a9441b277fc111091c5bdffe45c80ab4fd042682aa9de4210e`, stamp `808da63d` (first 8 of its MD5), trained on United Utilities 2023-25. Layer 1 (`predict_pooled`). Not refitted |
| Calibration map | `data/processed/scotland_calibration.json` | SHA-256 `447a02a1556fd811719bc49776131ef1a2e386020ad5449030624755b172811d`. Platt map on the logit, a = 0.44928584513880876, b = 0.7496750672880154, fitted 2022-24 (commit 42efc002), `spill_stamp` 808da63d |
| Covariate table | `data/processed/sw_covariates.parquet` | SHA-256 `1ee52787be8b78fda1d7f44cee31deb0f35a0f3c9c1d9d9c31317c63c5f3e672`, committed 11 Oct 2026 (d0656520). Return years 2021 to 2025 |
| Event history 2021-25 | `data/processed/sw_events.parquet` (main checkout, not committed) | SHA-256 `11ef6d05c99cf2ce929da7bce845ef7a0747163275a8414a666665a8299b5f68`, the file Gate A and the 2021 backtest used. Its companion `sw_events_yearly.parquet`: SHA-256 `d9990d33b8f29b3630efbff14571f0d637482245d8e0e191010433b2a2baffd4` |
| Gate A's own model (reported only) | `data/processed/spill_model_holdout_2025.pkl` | SHA-256 `882f9d4fb2c9314943fa861d8c6f4c62d8cd1eb57f1aa25059f4eb27d07068dc` |
| Scoring code | at `a9e7291d` | `scripts/hindcast_scotland.py` `c3ede7a3a40ea278f398bc44a27c5edd039838af020fb966821741d4547a75eb`; `scripts/hindcast_wales.py` `3b0780a26a975ebd9bb0f3ec8a7fd2affb6f29e09471db6be9dbeebb7c177756`; `src/dipcast/ingest/sw_covariates.py` `673ab33bbdb9159b11663fbec0eaee52ef3cbdb5e1c3a2e52c495b2b97b34692`; `src/dipcast/ingest/sw_history.py` `e61fe295adcd348c47a41c6d98eed14afe1ff8ac47e0dea6c2d5ba4b2cee89f3`; `src/dipcast/scotland_trial.py` `d26ca3dc0cbf2696b9a1a5c6ff4c91265972f8a2a464443ccaf1a7463a7599cf` |

The first three hashes are the same as the 2021 backtest's and the inventory's (established). The trial applies the
map to the model's raw chance for Scottish rows (`scotland_trial.calibrate`), so the forecast scored here is
`apply_map(predict_pooled(features))`, as in 2021.

**If production moves on first.** If the spill model changes before the run, the trial switches itself off
(`scotland_trial.calibration_map` checks the stamp). This test still scores the frozen pair above, as a record of the
trial as it stood. Its result then speaks to that pair only. A new model and map need their own protocol, and 2026
tests them only if neither was fitted or chosen on 2026.

**Code for the run.** A driver may be added after this protocol and before the download, in its own commit, with
tests on made-up rows. It calls Gate A's functions for labels, eligibility, set G, the earlier-years baseline, lead
rain and the bootstrap, and passes the test year and lead year as arguments. It does not change those definitions.
If any file in the scoring-code row differs at run time, the record lists the diff and says why no definition
changed.

## 3. What was seen before this protocol

- **No 2026 Scottish Water outcome record exists.** The first will be Scottish Water's 2026 file, planned for March
  2027 (inventory, section 3, quoting Scottish Water's page).
- **2026 aggregates already read.** The inventory counted 2026 event starts by month in one saved API answer, which
  keeps only the latest and previous event per asset (from 20 in January to 718 in October). The live shadow scored 11 to 31 October
  2026 with England's calibration, and the trial record reports it (Gate B not passed, five pieces). Nothing else.
- **Gate B's window and the map arm.** Both are being logged now and will be read on or after 3 February 2027
  ([Gate B read rule](SCOTLAND-GATE-B-READ-RULE-2026-11.md), [map arm](SCOTLAND-MAP-SHADOW-ARM-2026-11.md)), with a
  possible repeat on or after 3 March 2027. So by the time of this run, 1 November to 31 December 2026 will have been
  seen through live polls (inferred from those dates). Section 4 keeps those days out of the gated figures.
- **2025 was seen.** Gate A scored it and the map was checked on it (exploratory). Here 2025 is used only as
  input: covariates and the earlier-years baseline.
- **Counted on 28 November 2026 to size the rain budget**, from the committed covariate table and the local events
  (read only, `python -I`; no forecast made, no 2026 outcome read):
  - 1,285 overflows have a 2025 count and a position. 100 are emergency overflows (API type or name). 47 more had
    uptime below 50% in 2025. 1,138 are left. *Inferred:* G(2026) is at most about this size, less overflows that are
    not counted in 2026 or fall below 50% uptime then.
  - Those 1,138 sit in 310 rain cells. All 1,285 sit in 325.
  - Shared rain cache for the 325 cells: 2025 archive cached for 168 (165 of the 310), every one 1 January 00:00 to
    31 December 23:00 with no missing hour. 2026 archive: none. 2026 archived forecasts: none.
  - One English cell's 2026 archived-forecast file (`leads_50.900_-1.800_2026.parquet`) runs from 1 January to
    13 September 2026, with all five leads filled. So Open-Meteo's previous-runs API served 2026 for English cells
    (established). *Inferred:* it holds 2026 for Scottish cells too. Not checked; no request was made.
- `covariates_for(cov, 2026)` returns 1,287 rows ([map arm statement](SCOTLAND-MAP-SHADOW-ARM-2026-11.md), section 10).

## 4. Data

**Test window, primary.** Target days **1 January to 10 October 2026**: 283 days, the part of 2026 no one has seen.

**Reported apart, never pooled into the gated figures.** 11 October to 31 December 2026, labelled "seen through the
live shadow and Gate B". And the whole of 2026, labelled the same. These decide nothing.

**2026 labels.** From Scottish Water's 2026 file, by `hindcast_scotland.labels`: a spill-day is a UTC day touched by
an event over 15 min 30 s or of unknown duration; a day record labels its local date. Rows in that file for years
before 2026 are not used for labels, covariates or the baseline. They are compared, counts only (section 5).

**Reading the file.** It goes into its own new empty folder outside the repository. Its URL, size and SHA-256 are
recorded. `sw_history.read_workbook` where the layout matches the 2025 editions (summary sheet, "Overflow Events in
<year>" sheets, the same column names). Where it does not, a loader maps each column by its header text to the same
meaning. If a column's meaning cannot be read from its header or the file's own guide, stop and record it rather than
guess. A file that is neither a workbook nor a table of events stops the run. The time-zone rule, day records, text
cells and the 60-day cut are `sw_history`'s.

**Asset IDs.** The covariates are keyed by the IDs of the 2025 editions. So `sw_history.assign_sites` takes the local
reported and non-reported summaries first, then the 2026 file's own, so a 2026 measurement point maps to the ID its
covariates use. A 2026 ID that links to no 2025 ID keeps its own and has no 2025 count. The links are counted and
reported before any label join. No fuzzy name matching.

**Covariates for 2026 rows.** Return year 2025, from the frozen table, by `sw_covariates.covariates_for(cov, 2026)`,
unchanged. The table holds return year 2025, so the [covariate amendment](SCOTLAND-COVARIATE-AMENDMENT-2026-11.md)
does not apply: `covariates_live` returns exactly `covariates_for` when the year before is held (read in
`sw_covariates.py`). These are the values the live shadow and the trial use for every 2026 forecast. A missing value
takes the median of the year's G overflows, then the model default, as Gate A.

**Eligibility in 2026.** `sw_covariates.covariates(events, yearly)` over the local events and the 2026 file together,
first year 2021. Only its 2026 rows are used, and only for status and uptime. They never enter the model.

**Set G(2026).** Gate A's set G with test year 2026: overflow-years counted in 2026 and in 2025, with a position, not
emergency (API type or name), uptime not below 50% (unknown uptime kept).

**Set N(2026), reported only.** Overflows eligible in 2026 with no 2025 count. Scored with the trial forecast on the
median fill, as the live trial would forecast them, on the cells already fetched. Decides nothing.

**Earlier-years baseline.** Gate A's: the overflow's spill-day rate over its eligible counted years before 2026
(2021 to 2025, from the frozen events and table); where it has none, the rate of all such overflow-years in the same
calendar month; clipped to 0.001 to 0.95.

**Rain, lead 0.** Open-Meteo's archive API, hourly precipitation per 0.1° cell, with no model named, exactly as
`rainfall.fetch_archive` asks. This is the source Gate A, the map's fit and the 2021 backtest used. The code calls it
ERA5-Land; the [ERA5-Land bulk record](ERA5-LAND-BULK-RAIN-2026-11.md) infers it is mostly the IFS analysis from 2017
on. Either way it is the source the map was fitted on, so it is not swapped for another. Features from
`features.daily_rain_features` as Gate A builds them, with 2025 for January's antecedent windows. Rows whose day has
no rain total are dropped and counted.

**Rain, leads 1 to 3.** Open-Meteo's previous-runs API for 2026, the five variables `rainfall_leads.VARS`, built as
`hindcast_scotland.score_leads` builds them (`hindcast_wales.with_lead`: the target day and the two days before from
the forecast, longer windows from the archive). This is how the map's 2025 check built leads 1 to 3. Rows whose cell
has no rain at that lead are dropped.

**If 2026 archived forecasts cannot be had** (the API holds none for these cells, or refuses within the budget),
leads 1 to 3 are **not run**, and the test is lead 0 only. The record then says why, and leads 1 to 3 keep resting on
the 2025 check and the map arm's live read.

**Rain is fixed before labels.** Every rain file is fetched, checked for completeness and hashed before the 2026 file
is joined. None is fetched again after.

## 5. Checks before any 2026 forecast is made

1. **Isolation.** Scratch `DIPCAST_ROOT`, `DIPCAST_STATE`, `DIPCAST_CACHE` and output folders before any import. The
   shared caches and the main checkout are read only. `scripts/fetch_scotland_history.py` writes the covariate table
   unless given `--no-write`; it is never run against the main checkout.
2. **Hashes.** Every file in section 2 matches its hash before and after the run. If one does not, stop.
3. **Covariate code unchanged.** `sw_covariates.covariates` with first year 2021 on the local events alone reproduces
   the committed table's covariate columns. If not, stop.
4. **Rain complete.** Every 2026 archive file runs from 1 January 00:00 to 31 December 23:00 UTC, 2026. Every 2025
   file copied from the shared cache runs the whole of 2025. Each lead file's share of finite hours per lead is
   reported. Files hashed.
5. **Edition overlap, counts only.** If the 2026 file holds 2025 rows, 2025 counts per overflow against the local
   file. Reported, not used to choose anything.
6. **Links.** How many 2026 IDs link to a 2025 ID, and how many do not (section 4). Reported before any label join.

## 6. The forecast, the metric and the pass rule

**Scored forecast.** The trial's: production model `808da63d`, layer 1, Scottish covariates of return year 2025,
Scotland's map applied.

**Reported beside it, not gated.** The same model unmapped; England's lead calibration on the raw chance
(`forecast.calibrate_at_lead`, what the existing shadow scores) at each lead; Gate A's arm (holdout model, Scottish
covariates, unmapped); default covariates; the flat rate (uses the answer).

**Metric.** Brier score. Brier skill score (BSS) = 1 − Brier(forecast) / Brier(reference). Intervals:
`hindcast_wales.Scorer`, a cluster bootstrap over overflows × ISO weeks, 2,000 draws, seed 0, 95% percentile. The
primary window holds about 41 ISO weeks.

**Pass rule at lead 0, the main verdict.** On G(2026), primary window, archive rain. All three must hold:

- **B1 (Gate A's G1).** The lower end of the 95% interval of BSS, trial forecast against earlier years, is above
  zero.
- **B2 (the map's R1).** The trial forecast's level, sum of forecasts / spill-days, is between 0.9 and 1.1.
- **B3 (the map's R2).** The lower end of the 95% interval of 1 − Brier(mapped) / Brier(unmapped) is above zero.

G(2026) with rain needs at least 10 overflows and 100 spill-days (Gate A's minimum); otherwise the lead 0 result is
**NOT COMPLETE**. **PASS** if all three hold, **FAIL** if any fails.

**Pass rule at leads 1 to 3, a second verdict.** On G(2026), primary window, rows with rain at that lead. At each of
leads 1, 2 and 3:

- **L1.** The lower end of the 95% interval of BSS, trial forecast against earlier years, is above zero.
- **L2.** The level is between 0.9 and 1.1.
- **L3.** The lower end of the 95% interval of 1 − Brier(mapped) / Brier(unmapped) is above zero.

A lead is tested only if its rows hold at least 20 overflows and 200 spill-days (Gate A's lead minimum). **PASS** if
all nine parts are tested and hold. **FAIL** if any tested part fails. **NOT COMPLETE** if none fails and a lead is
untested. **NOT RUN** if 2026 archived forecasts could not be had (section 4). This verdict decides the leads 1 to 3
claim only. It cannot turn a lead 0 FAIL into a pass.

The margin in B3 and L3 is zero, so they test "better", not "not worse". An interval that includes zero shows
neither.

**Reported, not gated.**

- Lead 0 from the archived forecasts' own `precipitation`, and lead 4, each with the same three figures.
- Reliability by tenths; wet and dry days (over 10 mm on the day and the day before).
- By calendar month; by overflow type and local authority (Gate A's groups and minimums).
- By history length: overflows whose only counted year before 2026 is 2025, and those with more. The table holds a
  count for 273 overflows in 2024 and 1,287 in 2025 (established), so for most of G(2026) lta_spills and the
  baseline rest on one year (inferred from those counts).
- By covariates: own 2025 count or median fill.
- Without any overflow flagged as reporting in the bathing season only, if the 2026 file flags any.
- Set N(2026).
- The seen days apart: 11 October to 31 December 2026, and the whole year, with every figure above.
- If a copy of the shadow's state is available: on 11 October to 31 December 2026, how often the live polls' spill-days
  agree with the 2026 file's, per overflow-day. This tells Gate B's read how far live polls stand in for the annual
  record. Counts only.

## 7. Differences from the live forecast

- Lead 0 uses the rain that fell, not issue-time forecasts. Leads 1 to 3 use Open-Meteo's archived forecasts, not
  the forecast API's answer at issue time. The shadow's rain is rationed and can be up to 24 hours old (map arm
  statement, section 4).
- Labels come from Scottish Water's annual file, not from the live polls.
- Overflows: G(2026), at most about 1,138, against the shadow's about 1,485 and the trial's few upstream of its
  spots. Positions are Scottish Water's; the trial's moved point for Dores Village CSO is not used.
- Covariates are the same return year 2025 values the live trial and shadow use for 2026 forecasts. They come from
  an edition dated August 2026 (2021 record, section 4), so a forecast issued early in 2026 could not have had them.
  *Inferred:* no issued forecast differs, because the shadow started on 11 October 2026.
- Overflow-days, not the level a swimmer sees at a loch. Not E. coli.
- Lead 5 is not tested; the trial shows it with the same map.

## 8. Rain budget and pace

**Counted before any run, on 28 November 2026 (section 3).** The fetch covers the 325 cells of every overflow with a
2025 count and a position. That is a superset of G(2026)'s cells, fixed from 2025 data now, so the fetch can run
before the 2026 file exists and nothing about it depends on 2026 outcomes.

| What | Files | Weight each | Weighted calls | Requests |
|---|---:|---:|---:|---:|
| 2026 archive | 325 | 2.61 | 847 | 33 (10 cells each) |
| 2025 archive, not cached | 157 | 2.61 | 409 | 16 |
| 2026 archived forecasts, 5 variables | 325 | 13.04 | 4,237 | 163 (2 cells each) |
| **Total** | | | **5,493** | **212** |

Weights are Open-Meteo's own rule (`rainfall.call_weight`: per location max(1, v/10, v/10 × days/14), v the
variables): one variable over 365 days is 2.61 a cell, five are 13.04. *Inferred:* the archive and previous-runs APIs
weigh requests by the same rule as the forecast API, as `call_weight`'s docstring assumes. The scripts' older count
(`archive_calls`, days/14 a location) gives about 21,000 for the same files. The 2021 backtest paced by that larger
count. This one paces by `call_weight`, as the [coastal C1 protocol](COASTAL-C1-PROTOCOL-2026-11.md) does, because
`call_weight` follows Open-Meteo's own code (read 16 October 2026) and `archive_calls` overstates a year-long
one-variable request tenfold.

**Ceiling.** 5,600 weighted calls in all, retries included. The run stops if it would pass it.

**Daily cap and the site's ration.** At most 1,000 weighted calls a UTC day, booked in a scratch ledger
(`rainfall.spend`, `DIPCAST_OPEN_METEO_DAILY_CALLS=1000` in the scratch cache). So about 6 UTC days.

- The site's ration is 9,000 a UTC day, booked in its own ledger in the build's cache (`rainfall.DAILY_CALLS`). This
  fetch does not book there and takes nothing from it.
- Open-Meteo's free limit is 10,000 a day (`rainfall.py`). The builds' planned most is 8,750 a day
  (`rainfall.PLANNED_DAY_CALLS`). 8,750 + 1,000 = 9,750, under 10,000, so even if Open-Meteo counted this Mac and the
  runners together the day stays inside its limit. On the busiest measured day in the C1 protocol's week (5,850, 8
  November) the sum would be 6,850, under the site's own 9,000.
- *Inferred, not relied on:* Open-Meteo counts by IP address, and this fetch runs from the Mac, not a runner.
- Before each fetch day, the previous UTC day's `open_meteo` total in the last build's summary is read. If it is
  over 8,000, that day is skipped.
- Hour and minute limits (5,000 and 600): at most 26.1 weighted calls a request and 5 s between requests is at most
  about 313 a minute.

**Rules.**

- Not before **8 January 2027**, so the archive (which stops 6 days before today) reaches 31 December 2026.
- Not beside another Open-Meteo job on this Mac (the C1 fetch, the hindcast scripts, any other session's fetch).
- Into the scratch cache only. The 168 cached 2025 files are copied in from the shared cache with their hashes; the
  shared cache is never written.
- A 429 is not retried; the first refusal or failed request stops the run, and the same command resumes later.
- Ethan approves the ceiling and the download of the 2026 file before either happens. One answer can cover both.

## 9. What follows each outcome

- **Lead 0 PASS.** Recorded here, in the inventory, the register and the catalogue (by the session that runs it).
  The trial's evidence gains "checked on 2026, a second year neither model nor map saw", on many more overflows than
  2021. It supports the existing limited release only. The switch stays Ethan's. Gate B and the map arm continue as
  monitoring.
- **Lead 0 FAIL on B1.** The trial's claim that it beats each overflow's history is not confirmed on 2026. Record it,
  and tell Ethan the evidence no longer supports switching the trial on. Next deliverable: a diagnosis by history
  length, overflow type, month and file (reported or non-reported). Any new candidate gets its own protocol and is
  scored on years not yet used for it (2018-20 from the archived editions, or 2027).
- **Lead 0 FAIL on B2 or B3 only.** The ranking holds; the map's level or gain is not confirmed. Next deliverable:
  the mapped forecast's level by year 2021-26 and by month, offline. Any refitted map gets its own protocol and is
  tested on a year it was not fitted on. It is not fitted on 2026 and checked on 2026.
- **Lead 0 NOT COMPLETE.** Record the counts. Next deliverable: the reason (links, eligibility or rain), fixed under
  a dated amendment that changes no rule in section 6, or a new protocol.
- **Leads 1 to 3 PASS.** The first unseen evidence for the forecast the trial shows at leads 1 to 3. It is still a
  backtest, not live evidence, so the trial page's "Not yet confirmed on live data" stays unless Ethan decides
  otherwise.
- **Leads 1 to 3 FAIL.** Leads 1 to 3 keep resting on the 2025 check. Next deliverable: a diagnosis of forecast rain
  against archive rain by lead, and of the level by lead. Ethan is told which leads failed.
- **Leads 1 to 3 NOT RUN or NOT COMPLETE.** Recorded with the reason. Lead 0 stands on its own verdict.
- **The 2026 file is not published by 30 April 2027, or cannot be read without guessing.** Record the blocker in the
  register. Asking Scottish Water for 2026 events (question 7 of the draft email, [Scotland plan](SCOTLAND-PLAN-2026-10.md),
  section 8.1) is Ethan's to send. The rain fetched stays in the scratch cache for when it arrives.

**In every outcome, separately.** Once the score is recorded, the 2026 file can be added to the event history and the
covariate table, so 2027 forecasts take return year 2026 and the covariate amendment stops applying. That changes the
arms' `cov=` stamp. It is its own PR, and that PR states how it falls against the Gate B and map arm reads.

## 10. Continuation

| Field | Content |
|---|---|
| Identity | SCOT-TRIAL. This protocol, `docs/SCOTLAND-2026-BACKTEST-PROTOCOL.md` |
| Evidence so far | None from 2026. Gate A (2022-25), the map's 2025 check (exploratory), the 2021 backtest at lead 0 (confirmation, 83 overflows) |
| Stage | Unchanged: limited forecast, labelled trial, off by default |
| Next deliverable | The driver code with tests on made-up rows, before the download. Then the rain fetch from 8 January 2027 (5,493 weighted calls, 6 UTC days). Then the score, when Scottish Water publishes (planned March 2027) |
| Milestone and budget | Ethan's yes to the 5,600-call ceiling and to the download. Blocker date: 30 April 2027 if no file |
| Release route | Unchanged. The trial switch stays Ethan's. A pass supports the existing limited release and changes no level, threshold or wording |

## 11. Result

Not run. This section is filled in after the score, with the time, the code commit and the hashes after the run.
