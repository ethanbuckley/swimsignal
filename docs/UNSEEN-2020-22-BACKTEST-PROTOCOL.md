# Unseen 2020-22: frozen-model backtest of live status, combined-v1 and regional-v1, stated before any score

Written 1 December 2026, before any forecast from these models was computed on 2020-22 rows and before any 2020-22
label was joined to a forecast. Committed and pushed before the run, with the harness and its tests. Results go below
the line at the end. Nothing above that line changes after a result is seen, except a plain bug fix, listed under
"Changes after this statement" with what it changed.

The rule this follows is "Backtest instead of waiting" in `docs/RESEARCH-WORKFLOW.md` (Ethan, 6 Nov 2026).

## Why

A review on 1 December 2026 found that the live spill forecast over-warns at the top, mostly at overflows that were
not spilling at issue time (Thames, United Utilities, Wessex). Three candidates fix much of this on development data:

| Candidate | Development evidence (January to August 2026, all seen) |
|---|---|
| Live status (#639) | Frozen-model backtest passed all five of #254's conditions at every lead. Lead 1, all nine: 0.0316 against production 0.0419 |
| combined-v1 (#666) | Passed #666's bar at eight companies; failed at United Utilities. Lead 1, all nine: 0.0307 against 0.0419 |
| regional-v1 (#490, on #357's scores) | Thames 0.0375 against production 0.0489; Severn Trent 0.0341 against 0.0413; Wessex 0.0374 against 0.0435 |

Every one of those figures is **development**: 2026 had been seen, and the routing rule and the combination were
chosen after it. None is confirmation. The workflow allows a limited release now if a frozen model is scored on
held-out years that played no part in choosing it. PR #258 holds event-level records for Northumbrian from 2020 and
Wessex from 2020. No record scores any model on either company's 2020 to 2022.

## Step 1: inventory (counts only, no label joined to any forecast)

Run 1 December 2026 with this commit's `inventory` and `count` stages. They build rows and count them. They compute
no forecast and summarise no label. Output: `~/dipcast-scratch/unseen-2020-22/out/inventory.json`,
`counts-2022.json`, `counts-2023.json`.

### Event records held

| Company | 2020 | 2021 | 2022 | 2023 | Source |
|---|---|---|---|---|---|
| Northumbrian | 82,186 events, 1,232 overflows | 100,022, 1,251 | 66,407, 1,256 | 116,994, 1,381 | Stream layer (#258); identical to the EA file in 2024 |
| Wessex | 262,733, 827 | 174,019, 926 | 143,235, 996 | 354,362, 1,117 | Wessex's own layer, crosswalked to return ids (#258) |
| Thames | none | none | 607, 320 | 19,573, 418 | Alert stream (#258) |

These are the counts #258 published. No other company has an open event record before 2023 (2024 for most).

### The covariate question: do the models' annual-return inputs for 2020-22 carry those years' own spill counts?

The frozen models read three inputs from the EA annual returns: `log_lta_spills`, `log_spill_hours` and `edm_pct`.
All four model files were fitted with each row's inputs from **the year before's return**: `training.site_years` for
D2, the live-status candidates and v2; `train.py`'s `site_year_covariates` for production. The EA's layer, and
`data/processed/annual_returns.parquet`, hold the 2021 to 2025 returns only.

| Row year | Return the frozen rule needs | Held? | Leak? |
|---|---|---|---|
| 2020 | 2019 | No | The only existing 2020 rows (#259's training rows) read the 2021 return: the next year's counts |
| 2021 | 2020 | No | #259's 2021 rows read the 2022 return. Reading the 2021 return would give each overflow its own year's count: the leak |
| 2022 | 2021 | **Yes** | **No.** The 2021 return counts 2021's spills, not 2022's |

- **2022 is kept, with lagged inputs.** The 2021 return gives no long-term average on any row (0 of 1,567
  Northumbrian rows, 0 of 1,297 Wessex rows). Its own counted spills stand in for it, #259's rule. `spill_hours` and
  `edm_operational_pct` come from the 2021 return as they are. A value the return lacks is filled with the company
  median over the test overflows, as D2 and #639 did (`site_static_features`): 8 Northumbrian and 80 Wessex
  overflows.
- **2020 and 2021 are dropped.** No return before them is held. Counts rebuilt from the 2020 events cannot stand in:
  an overflow with no 2020 event may have been monitored and quiet, or not yet monitored, and without a 2020 return
  nothing says which. Neither year is scored here at all, so both stay unseen for a later test.
- **Not checked:** whether the EA's 2019 and 2020 returns can be obtained in a form that joins to current ids. That
  would make 2020 and 2021 scoreable under this statement's rule.

### Thames from December 2022

The alert stream holds 52 discharges in November 2022, 522 in December 2022 and 2,934 in January 2023. #258 found
the stream keeps only a snapshot before its go-live on 30 December 2022. So December 2022 is not a complete record:
status and labels rebuilt from it would miss events. **It is not scored.** Thames 2023 is in the 2023 block below,
which is not unseen.

### The rows the frozen rule keeps

`training.site_years`, unchanged, on return rows with an id: a position in the year before's return; an event in the
year or 0 spills in that year's return; EDM operation not under 50% that year.

| | With a position in the year-before return | No event and no "0 spills" | EDM under 50% | Kept | Rows (UTC days) |
|---|---|---|---|---|---|
| Northumbrian 2022 | 1,004 | 45 | 20 | **939** | 342,735 |
| Wessex 2022 | 934 | 106 | 6 | **822** | 300,030 |
| Northumbrian 2023 | 1,006 | 12 | 28 | 966 | 352,590 |
| Wessex 2023 | 1,037 | 52 | 2 | 983 | 358,795 |
| Thames 2023 | 471 | 59 | 10 | 402 | 146,730 |

- The 2021 return has no current id on 550 of Northumbrian's 1,567 rows and 351 of Wessex's 1,297 (#259). Those
  overflows have no 2021 inputs, and the frozen rule leaves them out. So 2022 holds fewer overflows than the 1,256
  and 996 with a 2022 event. This is the models' own rule, as in #639; it selects on ids, not on outcomes.
- Every 2022 and 2023 row has a finite day's rain. The 2023 counts equal #259's 2023 rows exactly.

### Rain

| Year | Cells | Files | Every hour present | Hours held twice |
|---|---|---|---|---|
| 2022 (with December 2021) | 236 | 472, all from `rain_multi` (#259's fetch) | 236 of 236 cells, 9,504 hours each | 0 |
| 2023 (with December 2022) | 386 | 690 from `rain_multi`, 82 from `rain` | 386 of 386 | 0 |

- **Open-Meteo calls: 0.** Nothing is fetched.
- The source is the Open-Meteo archive, requested the same way as every earlier spill test and the models' own
  training rain. #639 and #666 call it ERA5-Land. The backtest bench record infers that files from 2017 on follow
  the IFS grid. Every predictor reads the same rain.
- **No forecast rain exists for 2020-22.** No lead file is cached for 2020, 2021 or 2022. The 206 cached 2023 lead
  files hold lead 0 only; leads 1 to 4 are empty in every hour. So every lead here reads reanalysis rain, and only
  the age of the status changes with lead. **This tests the status and routing mechanisms with known rain. It does
  not test forecast-rain skill.**

### Status

- 2022: status unknown on 917 rows at lead 0 up to 1,441 at lead 4. These are 131 overflows not known in 2021, in
  the first days of January. The fallback applies there.
- P (persistence) can be applied on 642,503 of 642,765 rows at lead 0 and 641,979 at lead 4. R (rain rule) on every
  row.

## Is 2022 unseen for these candidates?

| Model or choice | Fitted or chosen | On what |
|---|---|---|
| Production, `spill_model.pkl` | 13 Sep 2026 | United Utilities 2023-25 |
| D2 and the five live-status candidates | 18 Oct 2026 | EA files, nine companies, 2024 rows; settings with 2025 held out |
| v2 arm (b) | stated 25 Oct 2026 | EA files, nine companies, 2024-25 rows |
| regional-v1's rule | 30 Oct 2026 (#490) | v2's per-company January to August 2026 scores |
| combined-v1's combination | 10 Nov 2026 (#666) | #639's and #357's 2026 results |
| P and R | 10 Nov 2026 (#662) | the live poll record, 29 Sep to 23 Oct 2026 |

None used a 2022 row. What has touched 2020-22 before this statement:
- #258 counted events, overflows and spill-days per year, to check the records. No model.
- #259 trained two other models (its A and B) on Northumbrian and Wessex 2020-22 rows and scored them on 2023. The
  live-status candidates and D2 were fitted the day before. v2's statement lists what its authors read, and #259 is
  not on it. *Inferred:* nothing in v2 was chosen from #259.
- #260 compared each company's median spill hours in the 2021 and 2022 returns with yearly rain. No model, no daily
  label. It changed no candidate.
- This session's inventory and count stages, above.

**So 2022 is unseen for every candidate and for production.** By the workflow's rule, a pass here is confirmation for
the "Limited forecast" route at that company, for what this test measures.

## The frozen candidates

| What | File | SHA-256 | Code commit |
|---|---|---|---|
| v2 arm (b): regional-v1 at these companies, and combined-v1's base | `data/processed/regional/spill_model_v2_offsets.pkl` | `9e0fc54a9356e4cea528606422dc569691453fc3ab98ea31986f19437ba501f2` | `scripts/regional_routing.py`, `927aeb6b` |
| Live-status candidate, lead 0 | `data/processed/live_status/candidate_lead0.pkl` | `deb5e1e5ee64df0e48e789b9b8eba9bb0be76fba4a23e6745f6a259cec436d00` | #639's predictor, `scripts/live_status_backtest_2026.py`, `61bcab5c` |
| lead 1 | `candidate_lead1.pkl` | `e0756b1e97485d458bafb868480d73b8c95c502f4136aa05937cb166d3909c3e` | |
| lead 2 | `candidate_lead2.pkl` | `ed5bb2b9a39ee222303e3c923b824deffde00e1c63eca89371a3800e51c894da` | |
| lead 3 | `candidate_lead3.pkl` | `5180de7086c682fcfebcc9b02e12e197bbd7fb09d5aeb7dfeb940350d8a1360f` | |
| lead 4 | `candidate_lead4.pkl` | `ecc835c96d707534d88dbecf6f286c59adb90839f31985926110b85ec4824066` | |
| D2, combined-v1's uplift reference | `data/processed/combined/spill_model_nine_2024.pkl` | `1603678923ccdd1553830fa67c2069714c0a836c9df7e8c52578aabd729b5bcc` | `combine` in `scripts/combined_candidate_backtest_2026.py`, `4d66d7c7` |
| Production, the comparator | `data/processed/spill_model.pkl` | `faa7917e2be725a9441b277fc111091c5bdffe45c80ab4fd042682aa9de4210e` | |
| Annual returns | `data/processed/annual_returns.parquet` | `9f8604f9bbea29b993deadaf70ca92ae9a08050aaa717a731c58e8269db45065` | |
| Northumbrian events | `stream_events_northumbrian_water.parquet` (main checkout) | `5d9ca39aa228bdbe7764e8b5f707fb0dd68ad0f7d9f3ef3805e26807f2643c63` | |
| Wessex events | `stream_events_wessex_water.parquet` (main checkout) | `bb9a759dd789cc4d8dc1e52669cd613b05a5bd66045fd69ed9bdd17487635bf8` | |
| Thames events (2023 only) | `api_events_thames_water.parquet` (main checkout) | `51910905ff23ce36224b8233bfbee085b0bd507178828758534c02f0cdc26ba2` | |
| Rain file lists (name and size) | 2022; 2023 | `ecd4ce6d…f5a3bf`; `a986b428…bd31f5` | |
| This harness | `scripts/unseen_2020_22_backtest.py`, `tests/test_unseen_2020_22_backtest.py` | | this commit |

All hashes were checked on 1 December 2026 against the files on disk. The models are the files #639 and #666 scored.
Their loaders stop if any differs; the harness also stops on the returns, the event files and the rain lists. The
three harness files above have not changed since their commits.

At Northumbrian, Wessex and Thames regional-v1 sends every row to v2. So at these companies **regional-v1 is v2 arm
(b)**.

## The predictors

For overflow *i*, target day *d* and lead *k*, issued at 00:00 UTC of day *d*−*k*:

| Name | What |
|---|---|
| **regional-v1** | v2 arm (b)'s raw chance |
| **live status** | lead *k*'s candidate where all three status inputs are known; production's raw chance where any is unknown (#639's Q2 predictor, #262's fallback) |
| **combined-v1** | v2's log-odds plus logit(candidate *k*) − logit(D2) where the status is known; v2 alone where it is not (#666, unchanged) |
| Production (comparator) | `spill_model.pkl`, raw. It has no site offsets at these companies, so it runs on its pooled layer, as it does live. The lead map is fitted for forecast rain and is not applied to reanalysis rows, as in #639 and #666 |
| P, persistence | #666's rule: active if an event runs at the issue time or a spill-day falls on day *d*−*k*−1 or *d*−*k*−2. Each side's chance is (spills + 0.5) ÷ (rows + 1) over target days *I*−28 to *I*−1 of the same lead, *I* the issue day, both companies pooled; under 100 rows gives no chance |
| R, rain rule | #666's rule: wet if rain on day *d* plus day *d*−1 is over 10 mm. Chance fitted as for P |
| D2 (reported) | The same model as the candidates without the status inputs |

No row from the year before is added to P's and R's fit, so the first days of January have no chance. Every
comparison with P or R uses only the rows where both have one.

## The rows and the inputs

- **Days:** UTC days, 1 January to 31 December 2022.
- **Label:** a UTC day is a spill-day if an event in the company's record touches it (`features.spill_days`).
- **Status:** #254's three inputs (`spilling_at_issue`, `spill_hours_24h`, `spill_days_7d`), rebuilt from the same
  records by #254's `Status` with merged events, on a grid from 1 January 2021. A day of 2021 is known if the overflow
  had a 2021 event, or 0 spills in the 2021 return, and EDM operation of at least 50% (#254's rule). A day of 2022 by
  the same rule with 2022; every kept overflow is known in 2022.
- **Inputs:** from the 2021 return, as above.

### Known differences from what production would have shown in 2022

1. **Status comes from the company's complete record, not from polls.** Polls, short events they miss, and the
   8-hour stale rule are not tested, as in #639 and #666.
2. **Rain is reanalysis at every lead** (above).
3. **The layer-2 offsets of v2, D2 and the candidates were fitted on 2024-25.** They carry each overflow's later
   record, which a 2022 forecast could not have had. This scores the frozen models on earlier years. It is not a
   replay of what could have been issued then. *Inferred:* an overflow that changed between 2022 and 2024-25 (an
   upgrade, a new monitor) makes its offset wrong for 2022, so this works against the offset models. Production has
   no offsets at these companies.
4. **The 2021 return was published in 2022** (inferred: spring), so January to March rows read a return not yet out.
   #639 did the same with the 2025 return. Live production reads a long-term average; here 2021's count stands in.
5. **UTC days**, as #639 and #666. v2 was fitted on UK local days.
6. **Wessex's record is its own layer with #258's crosswalk.** About 5% of its overflows keep Wessex's own ids and
   drop out. Northumbrian's layer equals the EA file in 2024 (#258).
7. **P and R are pooled over two companies**, not nine as in #666.

## The metric, the intervals and the bar

- **Brier score**, at leads 0 to 4, per company and for both together. AUC, log loss, ECE (`training.ece`) and mean
  forecast reported.
- **Calibration at the top:** for each predictor, rows with a chance of 0.40 or more (the Accuracy page's warning
  line): their number, spill-days, mean forecast, observed rate and **observed over forecast**. Also split by
  spilling at issue or not, since the review found the over-warning at overflows not spilling. Reported.
- **Warnings** at 0.40: hit rate and false-alarm share (#666's counts). Reported.
- **Intervals:** #639's two-way cluster bootstrap by **overflow and ISO week** of the target day (`TwoWay`, imported
  unchanged): 2,000 draws from `numpy.random.default_rng(20261201)`, overflows first then weeks, one set of draws for
  every comparison in a year. 95% interval: the 2.5th and 97.5th percentiles. P's and R's fitted chances are held
  fixed within a draw. The week-only interval is reported beside it.

### The bar (#666's), per candidate and per company, on 2022

At **lead 1 and lead 2**, against each of **production, P and R**, the candidate's Brier is lower and the 95%
two-way interval of (candidate minus reference) lies wholly below zero. Six cells.

| Verdict | Rule |
|---|---|
| **Pass** | All six cells below zero |
| **Fail** | Any cell wholly above zero: clearly worse than a reference |
| **Inconclusive** | Neither |

- Each company decides for itself: Northumbrian 2022, Wessex 2022.
- Both companies together are reported, not deciding.
- The three candidates are read once, together. Each verdict is about its own candidate. Requiring all six cells
  needs no adjustment within a candidate. No correction is made across candidates. If more than one passes at a
  company, this record reports each and does not pick one; that is Ethan's decision (below).
- **Reported, not deciding:** leads 0, 3 and 4; combined-v1 against live status; live status against regional-v1;
  D2 against production; monthly Brier at lead 1; all calibration and warning figures; the 2023 block.

### 2023, reported apart, not unseen

The same predictors, metric and bar on Northumbrian, Wessex and Thames 2023 (inputs from the 2022 return, which has a
long-term average). **Not unseen:** #259 scored D2 on these rows, and production's pooled layer was fitted on United
Utilities 2023 rows, the same year's storms. Thames's status and labels come from its alert stream, which missed
about a tenth of the EA's spill-days in 2024 (#258). Its results decide nothing. It is stated now so that adding it
is not a choice made after seeing 2022.

## Checks that stop the run

- Any model file, the annual returns, an event file or a year's rain file list differs from the stated hash.
- Rows differ from the count stage per company (`EXPECTED_ROWS` in the harness).
- Any predictor gives a non-finite forecast.
- A row of these companies is not routed to v2.
- **The rows are checked against #259 before any 2022 score.** The `reproduce` stage builds the 2023 rows with this
  harness and scores D2 alone on them. #259 scored the same model on the same rows from an independent harness. Base
  rates must agree to 0.000001 and D2's Brier to 0.0001 at Northumbrian (#259: 0.05288), Wessex (0.05779) and Thames
  (0.06025). The tolerance allows for one known difference: #259's rain series start on 1 December 2019, so its
  antecedent index differs slightly in early January. `run` refuses to start until this check agrees.

## Expected, stated now (inferred, not conditions)

- **Live status and combined-v1:** lower than production at both companies at leads 1 and 2. On 2026 (development)
  live status was −0.0077 at Northumbrian and −0.0150 at Wessex at lead 1; Northumbrian's intervals were nearest
  zero. 2022 was a dry year (#259's 2022 rows had a base rate of 0.057), so the absolute gains may be smaller.
- **regional-v1:** lower than production at both on 2026 (development: Northumbrian 0.0363 against 0.0422, Wessex
  0.0374 against 0.0435). The offsets' age (difference 3) may cost it more on 2022.
- **Against P:** likely, since P has no rain. **Against R:** open.

## What follows, by outcome

Nothing here changes a live switch, threshold, issued forecast, shadow log or frozen window, or what a swimmer is
told. The 2027 primary evaluation is untouched.

- **Pass, for a candidate at a company.** Unseen evidence that the frozen candidate beats production, persistence and
  the rain rule there, at leads 1 and 2, with known rain. It supports a **limited release of that candidate at that
  company on Ethan's switch**, with its shadow kept as monitoring, not as a gate. The next deliverable is a separate
  PR: that candidate behind a switch that is off by default and limited to the passing companies, production
  elsewhere, with a stated rollback. Two facts go with any such proposal, stated now:
  1. Live status and combined-v1 need a polled status. No decision forecast has had a known status since issue day
     27 Oct 2026, and faster builds wait on Ethan's token and deploy (#708, #800). A pass does not remove that
     blocker. regional-v1 needs no live input.
  2. Forecast-rain skill is not tested here. #639 and #666 measured it on 2026, as development.
- **Fail, for a candidate at a company.** Production stays there for that candidate. The next deliverable is a
  diagnosis from the same tables: which reference it loses to; base or uplift (regional-v1, live status, combined-v1
  and D2 on the same rows); level or ranking (ECE, AUC, calibration at 0.40). No rerun with changed settings.
- **Inconclusive.** Production stays there; the gain is not shown either way. The next deliverable is more unseen data
  for the same frozen candidate: the EA's September to December 2026 start/stop records when published (#666's
  route), and Northumbrian and Wessex 2020-21 if their 2019 and 2020 returns can be obtained.

## Network, resources and isolation

- **Open-Meteo: 0 calls. No download.** All rain is cached; the event files are #258's.
- **Isolation.** Scratch `DIPCAST_ROOT`, `DIPCAST_STATE` and output under `~/dipcast-scratch/unseen-2020-22/`.
  `DIPCAST_CACHE` points at the main checkout's rain cache, read only. The event files are read from the main
  checkout's `data/processed/`, read only. Nothing is written to the main checkout or any shared cache.
- **Fingerprint** of the shared inputs (models, returns, event files, and the rain-cache listing with sizes and
  modification times): `f40d3d97d1ac7240e6ea3018ef2d43bf634d7ac4116233d5747859b19985ad61` on 1 December 2026 before
  the count stage. Taken again after the run.
- The count stage took 4 s and 1.1 GB (2022), 7 s and 1.4 GB (2023).
- No shadow log is read.

## Order of work

1. Commit and push this statement, the harness and its tests on `claude/unseen-2020-22-backtest`. Record the commit
   below the line before any score.
2. Check no other heavy run is going (`pgrep -fl`, never `pkill`).
3. From a `git archive` of that commit: `reproduce --year 2023`. Stop if it disagrees.
4. `run --year 2022`, once.
5. `run --year 2023`, once.
6. Fingerprint again. Write the results below the line. Commit the tables beside this file.
7. Update the register row and the catalogue entry. Open the PR.

---

## The statement's commit

The statement above, the harness and its tests are commit **`dcee12a6`**
(`dcee12a6522905188bd16a4e690b23fb51ff8faf`), pushed to `claude/unseen-2020-22-backtest` at 13:33 UTC on
1 December 2026. At that time no 2020-22 forecast had been computed and no 2020-22 label had been joined to one. The
run uses a `git archive` of that commit.

## Results

Run once, 1 December 2026, on this Mac, from a `git archive` of `dcee12a6`. The harness did not change after that
commit. No other heavy run was going (`pgrep`: one `gh` polling loop from another session).

| Stage | UTC | Time, peak memory | Exit |
|---|---|---|---|
| `reproduce --year 2023` | 13:33 | 7 s, 1.4 GB | 0 |
| `run --year 2022` | 13:34:00 to 13:34:32 | 31 s, 1.4 GB | 0 |
| `run --year 2023` | 13:34:41 to 13:35:23 | 42 s, 1.7 GB | 0 |

Open-Meteo calls: 0. Downloads: 0. The shared inputs' fingerprint was `f40d3d97…` before the count stage and after
the 2023 run. The scratch root and state stayed empty. Tables beside this file, one set per year:
- `-2022-scores.csv`, `-2023-scores.csv`: Brier, AUC, log loss, ECE, mean forecast, per lead, company and predictor,
  on all rows and on the rows P and R both cover;
- `-intervals.csv`: every difference with the two-way and the week-only interval;
- `-calibration.csv`: rows at a chance of 0.40 or more, observed over forecast, by spilling at issue or not;
- `-warnings.csv`, `-monthly.csv`, `-checks.json` (inputs, row counts, status-unknown counts, the bar cell by cell);
- `-reproduce-2023.json` (the row check) and `-inventory.json` (step 1).

**Every 2022 figure below is unseen. Every 2023 figure is not unseen. Every 2026 figure quoted for comparison is
development.**

### Checks

- Every model file, the annual returns, the three event files and both rain file lists matched the stated SHA-256.
- Rows equalled the count stage: 342,735 Northumbrian and 300,030 Wessex rows in 2022.
- **The row check agreed with #259.** On the 2023 rows, base rates equal #259's exactly at all three companies. D2's
  Brier is 0.052885 against #259's 0.052884 (Northumbrian), 0.057786 against 0.057786 (Wessex) and 0.060249 against
  0.060249 (Thames): differences of 0.0000006, 0.00000002 and 0.
- Every 2022 row went to v2 under regional-v1 (642,765 of 642,765).
- Status unknown, so on the fallback: 917 rows at lead 0 to 1,441 at lead 4 (2022), as counted.
- Every predictor gave a finite forecast on every row.
- Rows where P and R both have a chance: 640,873 of 642,765 at lead 0 to 633,829 at lead 4. The rows lost are the
  first days of January.

### Verdict, 2022 (unseen)

**All three candidates pass the bar at Northumbrian and at Wessex.** Every one of the 36 deciding cells lies wholly
below zero. The closest to zero is regional-v1 against production at Wessex: −0.0025 [−0.0045, −0.0007]. The
week-only intervals also lie below zero in every cell.

Brier difference, candidate minus reference, 95% two-way interval (overflow and ISO week). Negative is better.

| Candidate | Company | Lead 1 vs production | Lead 1 vs P | Lead 1 vs R | Lead 2 vs production | Lead 2 vs P | Lead 2 vs R | Verdict |
|---|---|---|---|---|---|---|---|---|
| regional-v1 | Northumbrian | −0.0025 [−0.0044, −0.0010] | −0.0102 [−0.0163, −0.0057] | −0.0093 [−0.0147, −0.0052] | −0.0025 [−0.0044, −0.0010] | −0.0112 [−0.0184, −0.0061] | −0.0090 [−0.0146, −0.0049] | **pass** |
| regional-v1 | Wessex | −0.0025 [−0.0045, −0.0007] | −0.0082 [−0.0128, −0.0047] | −0.0085 [−0.0128, −0.0050] | −0.0025 [−0.0045, −0.0007] | −0.0102 [−0.0157, −0.0058] | −0.0086 [−0.0130, −0.0051] | **pass** |
| live status | Northumbrian | −0.0036 [−0.0059, −0.0016] | −0.0113 [−0.0178, −0.0064] | −0.0103 [−0.0162, −0.0057] | −0.0032 [−0.0056, −0.0012] | −0.0119 [−0.0193, −0.0065] | −0.0096 [−0.0155, −0.0052] | **pass** |
| live status | Wessex | −0.0074 [−0.0121, −0.0037] | −0.0131 [−0.0196, −0.0078] | −0.0134 [−0.0199, −0.0078] | −0.0065 [−0.0107, −0.0031] | −0.0142 [−0.0213, −0.0083] | −0.0125 [−0.0188, −0.0072] | **pass** |
| combined-v1 | Northumbrian | −0.0032 [−0.0059, −0.0012] | −0.0110 [−0.0178, −0.0060] | −0.0100 [−0.0164, −0.0052] | −0.0030 [−0.0058, −0.0008] | −0.0116 [−0.0195, −0.0061] | −0.0094 [−0.0158, −0.0047] | **pass** |
| combined-v1 | Wessex | −0.0072 [−0.0119, −0.0035] | −0.0129 [−0.0194, −0.0077] | −0.0132 [−0.0199, −0.0076] | −0.0063 [−0.0106, −0.0027] | −0.0139 [−0.0211, −0.0081] | −0.0123 [−0.0188, −0.0070] | **pass** |
| *Both together (reported)* | | | | | | | | |
| regional-v1 | both | −0.0025 [−0.0040, −0.0012] | −0.0093 [−0.0141, −0.0056] | −0.0089 [−0.0130, −0.0054] | −0.0025 [−0.0040, −0.0012] | −0.0108 [−0.0164, −0.0065] | −0.0088 [−0.0130, −0.0053] | pass |
| live status | both | −0.0054 [−0.0082, −0.0031] | −0.0121 [−0.0179, −0.0077] | −0.0117 [−0.0171, −0.0073] | −0.0047 [−0.0074, −0.0026] | −0.0129 [−0.0192, −0.0081] | −0.0110 [−0.0161, −0.0067] | pass |
| combined-v1 | both | −0.0051 [−0.0079, −0.0028] | −0.0119 [−0.0177, −0.0074] | −0.0115 [−0.0168, −0.0070] | −0.0045 [−0.0072, −0.0023] | −0.0127 [−0.0191, −0.0078] | −0.0108 [−0.0159, −0.0064] | pass |

### The Brier scores behind it (2022, unseen, lead 1)

| Company | Rows | Base rate | regional-v1 | live status | combined-v1 | Production | D2 | P | R |
|---|---|---|---|---|---|---|---|---|---|
| Northumbrian | 342,735 | 0.053 | 0.0379 | **0.0368** | 0.0371 | 0.0404 | 0.0387 | 0.0481 | 0.0471 |
| Wessex | 300,030 | 0.050 | 0.0338 | **0.0288** | 0.0290 | 0.0362 | 0.0349 | 0.0419 | 0.0422 |
| Both | 642,765 | 0.052 | 0.0360 | **0.0331** | 0.0333 | 0.0384 | 0.0369 | 0.0452 | 0.0448 |

P and R are on the rows both cover. Against production, lead 1: live status is 8.8% lower at Northumbrian and 20.5%
lower at Wessex; combined-v1 8.0% and 19.9%; regional-v1 6.2% and 6.8%.

| Company | ECE: regional-v1 / live status / combined-v1 / production | AUC: the same four | Mean forecast: the same four |
|---|---|---|---|
| Northumbrian | 0.014 / 0.013 / 0.015 / 0.027 | 0.905 / 0.915 / 0.916 / 0.904 | 0.039 / 0.040 / 0.041 / 0.026 |
| Wessex | 0.008 / 0.004 / 0.007 / 0.019 | 0.935 / 0.950 / 0.951 / 0.925 | 0.043 / 0.047 / 0.044 / 0.032 |

**By lead, both companies (2022, unseen):** live status 0.0294, 0.0331, 0.0337, 0.0346, 0.0348 at leads 0 to 4;
combined-v1 0.0297, 0.0333, 0.0339, 0.0347, 0.0347; regional-v1 0.0360 and production 0.0384 at every lead. Against
production every candidate is below zero at every lead at both companies (`-2022-intervals.csv`). At Northumbrian the
status candidates' lead-3 and lead-4 gains are about the size of regional-v1's (−0.0020 to −0.0022 against −0.0025).

**Against 2026 (development), lead 1 against production:** live status −0.0077 at Northumbrian and −0.0150 at
Wessex (#639); combined-v1 −0.0083 and −0.0153 (#666); routing alone −0.0059 and −0.0061 (#666). The 2022 gains
are 39% to 49% of those. Base rates: Northumbrian 0.053 in both; Wessex 0.050 in 2022 against 0.066 in January to
August 2026.

### Calibration at the top (2022, unseen, reported)

Rows with a chance of 0.40 or more at lead 1, both companies:

| Predictor | Rows | Mean forecast | Observed rate | Observed over forecast |
|---|---|---|---|---|
| regional-v1 | 15,464 | 0.602 | 0.619 | 1.03 |
| live status | 19,588 | 0.646 | 0.645 | 1.00 |
| combined-v1 | 19,751 | 0.660 | 0.636 | 0.96 |
| Production | 7,708 | 0.592 | 0.716 | **1.21** |
| D2 | 16,621 | 0.591 | 0.577 | 0.98 |

- **Here production's top chances are too low, not too high.** Observed over forecast is 1.34 at Northumbrian and
  1.12 at Wessex. The review's over-warning was on the live record, with forecast rain and the lead map. This test
  has neither, so it does not reproduce that finding and cannot say whether the candidates fix it.
- **Not spilling at issue** (15,513 live-status rows): live status 1.02, combined-v1 0.97, regional-v1 0.99,
  production 1.17.
- **Spilling at issue**, where the status lifts the chance: live status 0.94 overall, but **0.80 at Northumbrian**
  (1,351 rows: mean forecast 0.73, observed 0.58), and combined-v1 0.77 there (1,359 rows). So at Northumbrian a
  running spill lifts the next days' chances further than 2022 bore out. At Wessex both are 1.01 to 1.03.

### Warnings at 0.40 (2022, unseen, reported)

Lead 1. Hit rate is the share of spill-days warned of; false-alarm share is the share of warnings with no spill.

| Predictor | Both: hit rate / false alarms | Northumbrian | Wessex |
|---|---|---|---|
| regional-v1 | 29% / 38% | 25% / 38% | 33% / 39% |
| live status | 38% / 36% | 31% / 39% | 47% / 33% |
| combined-v1 | 38% / 36% | 32% / 41% | 45% / 32% |
| Production | 17% / 28% | 14% / 21% | 20% / 33% |
| P as a yes/no rule | 41% / 75% | 37% / 78% | 46% / 70% |
| R as a yes/no rule | 56% / 80% | 47% / 79% | 66% / 80% |

The candidates warn of about twice the share of spill-days. At Northumbrian their false-alarm share is also higher
than production's (38 to 41% against 21%). At Wessex it is 32% and 33% for the status candidates and 39% for
regional-v1, against production's 33%. R's fitted chance never
reaches 0.40, so it is shown only as a yes/no rule.

### The candidates against each other (2022, unseen, reported)

| Comparison, both companies | Lead 0 | Lead 1 | Lead 2 | Lead 4 |
|---|---|---|---|---|
| combined-v1 minus live status | +0.0003 [−0.0001, +0.0007] | +0.0003 [−0.0001, +0.0007] | +0.0002 [−0.0002, +0.0007] | −0.0001 [−0.0007, +0.0005] |
| live status minus regional-v1 | −0.0066 [−0.0094, −0.0042] | −0.0029 [−0.0045, −0.0015] | −0.0022 [−0.0037, −0.0010] | −0.0012 [−0.0023, −0.0002] |
| D2 minus production | −0.0015 [−0.0028, −0.0004] | the same | the same | the same |

- **combined-v1 is not shown better than live status.** Its point estimate is slightly higher at leads 0 to 2. v2's
  base under the status adds nothing measurable here, as on 2026 (#666).
- **Live status is lower than regional-v1** at every lead for both together. At Northumbrian alone that holds at
  leads 0 and 1 only; at leads 3 and 4 regional-v1 is level or slightly lower (intervals span zero).
- D2 alone is lower than production (−0.0015; Wessex alone −0.0014 [−0.0033, +0.0005]). So part of live status's
  gain is D2's base, as #639 found on 2026.

### By month (2022, unseen, lead 1, both companies, reported)

The gain over production sits in the wet months. Live status against production: January 0.0135 against 0.0173,
February 0.0294 against 0.0343, November 0.0719 against 0.0905, December 0.0501 against 0.0668. From May to August
all five model predictors are within 0.0017 of each other, and in August production is lowest (0.0188 against live
status 0.0193).

### 2023 (not unseen, reported apart, deciding nothing)

All three candidates pass the same bar at Northumbrian and Wessex. At Thames (alert-stream labels) live status and
combined-v1 pass; **regional-v1 is inconclusive at Thames**: lower than production and R, but not shown lower than P
(lead 1 −0.0014 [−0.0076, +0.0042]; lead 2 −0.0046 [−0.0108, +0.0009]). Lead 1 against production: live status
−0.0091 (Northumbrian), −0.0203 (Wessex), −0.0270 (Thames); regional-v1 −0.0036, −0.0059, −0.0085. Production's top
chances were again too low (observed over forecast 1.32 at chances of 0.40 or more, three companies together); live
status 1.04. These rows are not unseen (#259 scored D2 on them; production was fitted on United Utilities 2023).

### What is established

Measured on Northumbrian and Wessex 2022, a year no model and no choice in these candidates had used (**unseen**):
- Each of regional-v1, live status and combined-v1 beats production, same-day persistence and the 10 mm rain rule at
  leads 1 and 2, at each company, with every two-way interval below zero. With known rain.
- The gains over production are smaller than on 2026 (development): 39% to 49% of them. Live status gains most
  (8.8% at Northumbrian, 20.5% at Wessex at lead 1); regional-v1 least (6.2% and 6.8%).
- The candidates' chances are better calibrated than production's (ECE 0.004 to 0.015 against 0.019 and 0.027).
- combined-v1 is not shown better than live status alone.

### What is inferred, not tested

- *Forecast rain.* Every lead here reads known rain. #639 and #666 found similar gains with archived forecast rain on
  2026 (development), but Northumbrian had no forecast-rain rows there either.
- *Polls.* The status here is the company's complete record. The site would read polls, which have not given a known
  status since 27 Oct 2026 (#708).
- *The over-warning.* The review's over-warning at the top is not reproduced here; production's top chances are too
  low on reanalysis rain. *Inferred:* the over-warning comes from the forecast rain or the lead map. Not measured here.
- *The offsets.* They were fitted on 2024-25 and still beat production's pooled layer on 2022, but the size of any
  cost from overflows that changed since was not measured.

### What follows, as stated

**Pass, for every candidate at both companies.** This is the confirmation the workflow's "Limited forecast" route
asks for, at Northumbrian and Wessex, for leads 1 and 2 with known rain. It supports a **limited release of one
candidate at those two companies on Ethan's switch**, with its shadow kept as monitoring, not as a gate. This record
does not pick the candidate. The facts for that choice:

| | regional-v1 | live status | combined-v1 |
|---|---|---|---|
| Lead 1 gain over production, 2022 (unseen) | −0.0025 at both | −0.0036 N, −0.0074 W | −0.0032 N, −0.0072 W |
| Needs a polled status | No | Yes | Yes |
| Switch that exists | None (shadow logger only, #490) | `DIPCAST_LIVE_STATUS`, off, all nine companies (#639) | None (shadow logger only, #686) |
| Blocker | None found here | No known polled status since 27 Oct (#708); faster builds wait on Ethan (#800) | The same |

- **Next deliverable:** a separate PR, after Ethan names the candidate: that candidate behind a switch that is off by
  default and limited to Northumbrian and Wessex, production elsewhere, with a stated rollback. Not built in this PR.
- **Nothing changes for United Utilities, Thames or the other five companies.** No unseen year exists for them here.
  Thames's 2023 result above decides nothing.
- **Northumbrian, running spills:** the status candidates' chances of 0.40 or more at overflows spilling at issue were
  too high (0.80 and 0.77 observed over forecast). A release there should report this line in its monitoring.

Nothing was switched, refitted or rerun. No live switch, threshold, issued forecast, shadow log or frozen window was
touched.

## Changes after this statement

None.
