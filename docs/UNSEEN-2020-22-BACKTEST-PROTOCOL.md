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
