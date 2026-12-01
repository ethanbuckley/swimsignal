# Regional routing of the nine-company v2 spill model: candidate, seen-data description and shadow plan

Written 30 October 2026 under `docs/RESEARCH-WORKFLOW.md`, register row **2 / REGIONAL**
(`docs/RESEARCH-RECOVERY-2026-10.md`). This is development, not an adoption. It changes no production model, no
displayed level, no alert and no active window (lead calibration B, ensemble rain D4, live-status shadow, A8,
option B, winter recalibration, the 2027 primary evaluation).

## Continuation record

| Field | Content |
|---|---|
| Identity | REGIONAL; owner: Claude session "SwimSignal pollution event lifecycle"; this PR; code `scripts/regional_routing.py`, `scripts/regional_routing_rebuild.py`; models in `swimsignal-private/baselines/regional-routing/` |
| Evidence | v2 (#357) arm (b), trained on 2024-25, scored on January-August 2026: all nine Brier 0.03654 against production 0.04204; better at eight companies by 11-23%; **United Utilities worse**, 0.03902 against 0.03774 (+3.4%, interval wholly above zero). The historical verdict stands: not adopted. Every January-August 2026 row has been seen |
| Stage and claim | Development: a frozen routing candidate and a prospective shadow plan. No claim of improvement until the shadow reads |
| Next deliverable | **Built in this PR** (section 4): `src/dipcast/shadow_regional.py`, hooked into the forecast behind guards, writing table `shadow_regional_v1`; `scripts/regional_shadow_check.py`. Next: the read harness (labels and scores), before the window ends |
| Milestone and budget | Logger built 30 October 2026 (due 6 November). The window opens on the first full UK day after the first build that logs shadow rows once this merges, runs 28 days, and is read the next day (about early December). Read harness due one week before the window ends. No fetch, no Open-Meteo call, no new account; one extra model prediction per overflow-day in the build; the v2 file adds 1.1 MB to the repository |
| Release route | If the shadow is useful (section 5), a limited-rollout proposal for the eight companies with United Utilities and every other site on production, staged after the frozen windows close and stated against the 2027 tag date. Rollback: the routing table falls back to production for every company |

## 1. The candidate's files (recovered and verified)

The v2 run's arm (b) file had not survived on disk; only arm (a) remained in a scratch folder. It was rebuilt on
30 October from the run's own tagged code (`record/nine-company-v2-run`), in a scratch root with the 2024-25 inputs
linked read only, with the run's library versions (scikit-learn 1.9.1, pandas 3.0.5, numpy 2.5.3):
`scripts/regional_routing_rebuild.py`. **All three files match the recorded SHA-256 byte for byte:**

| File | SHA-256 |
|---|---|
| `spill_model_v2_offsets.pkl` (arm b, the candidate) | `9e0fc54a9356e4cea528606422dc569691453fc3ab98ea31986f19437ba501f2` |
| `spill_model_v2_pooled.pkl` (arm a) | `bd8faaaf31031fa3ca8ac763dc7047c9b591ffe37feddb220b7e52d73b1f2dc3` |
| `spill_model_v2_offsets_r025.pkl` | `ab2e7ba834bab881…` (not kept) |

The shared inputs (annual returns and the nine companies' 2024-25 event files) hashed to `df2ce1501c254996` before
and after; nothing was written to the scratch root or to any shared cache. The two kept files and a SHA256SUMS are in
`swimsignal-private/baselines/regional-routing/`. Production is `data/processed/spill_model.pkl`, SHA-256 `faa7917e…`
on main, the model v2 was compared with.

## 2. The routing rule, frozen

`regional-v1` (`scripts/regional_routing.py`, three tests):
- the eight companies other than United Utilities → v2 arm (b);
- United Utilities, any other company (Welsh, Scottish, Irish sites), and a row with no company → production.

Both models take the same 15 inputs, so one frame serves both. A site with no v2 offset gets v2's pooled layer, the
model's own rule. The rule was **chosen after seeing** v2's per-company results, so it is a development hypothesis;
the whole rule, fallback included, is what the shadow judges.

## 3. What the seen rows say (a description, not evidence)

From v2's committed per-company scores (`docs/NINE-COMPANY-MODEL-V2-TEST-2026-11-scores.csv`), weighting each
company's Brier by its rows, January-August 2026, ERA5-Land rain, lead 0:

| | All nine, Brier |
|---|---|
| Production | 0.04204 |
| v2 arm (b) everywhere | 0.03654 |
| **regional-v1** (v2 at eight, production at United Utilities) | **0.03633** (13.6% below production) |
| Overflow climatology / company flat rate | 0.05261 / 0.05608 |

This is the rows that chose the rule, scored with reanalysis rain, without the lead-calibration map the live site
applies. It says the rule is worth a prospective look. It does not say how it will do live.

## 4. The shadow plan (draft for review before the logger merges)

- **What runs (built).** In each site build, for every overflow-day and lead 0 or later that a spot's forecast
  computes, the routed raw chance (`regional-v1`; the rule and the v2 file's hash on every row; production's version
  stamp too) beside production's raw and shown (lead-calibrated) chance. Both models read production's own site-day
  frame, so the shadow makes no rain request. Written to its **own table, `shadow_regional_v1`,** in the state
  database (`dipcast.duckdb`, which the build already uploads to the `state` release): not the issued-forecast table
  (`forecast_overflows`, whose history the product chat owns), and never into any displayed value, alert, score or
  level. The module returns new arrays, never alters its inputs, runs only behind guards that log and carry on, and
  is off when the committed v2 file (`data/processed/regional/`) is missing or has another hash. Rows repeat where
  several spots share an overflow, as the issued table's do; the read takes one per build, overflow, day and lead.
- **Checked on 30 October** (offline, archived rain passed in, no Open-Meteo call): 16 real overflows at four
  companies; the four United Utilities overflows identical to production; the twelve others from v2 (mean absolute
  difference 0.013); every value finite where production's is; production's arrays and frame unaltered; shared
  inputs hashed the same before and after.
- **Check before the window opens** (`scripts/regional_shadow_check.py` on a copy of the state database): every
  production-routed row carries production's raw chance; the eight companies, and only they, are routed to v2; the
  rule and model stamp are the frozen ones. It prints the window the first logged build implies.
- **Labels.** Spill-days from SwimSignal's own polls, with the live-status shadow's rule for a known status (no gap
  between current readings over 8 hours). A missing or stale status is unknown, never a dry day.
- **Window.** 28 UK days from the first full day after the first logged build. Not extended or cut after it starts.
- **Primary measure (lead 0, the eight companies):** Brier of the routed probability against production as shown,
  difference with a 95% interval from a two-way bootstrap over overflows and 7-day blocks (2,000 resamples, seed
  20261106). **Proposed useful margin:** an improvement of at least 5% of production's Brier with the interval below
  zero. Why 5%: the seen gain (13.6%) came from the rows that chose the rule, with reanalysis rain; live winter poll
  labels and forecast rain will shrink it; 5% is about the gain worth carrying a second model and its monitoring.
  To settle in review, before the window opens.
- **Guardrails.** Reported per company, with the same interval: a company whose routed Brier is worse than
  production's by more than 5% with the interval wholly above zero goes to the fallback in any rollout proposal,
  rather than blocking the others. United Utilities is production by construction.
- **Secondary, reported:** leads 1-4; routed against production's raw probability; reliability tables; the two simple
  references (company flat rate, overflow climatology, from 2024-25); coverage (rows with a known label).
- **Not decided by the shadow:** any change to the shown level. A useful result earns a limited-rollout proposal of
  its own (staging, fallback, monitoring, and its effect on the 2027 tag on 30 April 2027).

## 5. What would end or change this

- **Useful:** limited-rollout proposal for the eight companies, United Utilities and all other sites on production.
- **Not useful:** the record says by how much; v2 stays a development model. Reopen with a new input or a new
  population, not by rerunning this window.
- **Too few known labels** (under 10,000 known overflow-days at the eight companies): extend by one further
  28-day window, stated now, then read.

## Settled before the window opened (30 October 2026, 22:57 UTC)

Recorded before the first possible window day (31 October, UK time), with no shadow row read:
- **Useful margin: 5%,** as proposed in section 4: the routed lead-0 Brier at the eight companies at least 5% below
  production's as shown, with the 95% interval of the difference below zero.
- **Guardrail: 5%,** as proposed: a company worse than production by more than 5% with its interval wholly above zero
  goes to the fallback in any rollout proposal.
- **First logged build (inferred, to be confirmed):** the publishing build of the merge, run 41140069210 (forecasts
  22:48-22:55 UTC on 30 October, 109 spots, no shadow warning in its log). Its state stays in the build cache until
  the release copy is next published (when it is over 12 hours old, after about 07:45 UTC on 31 October). The window
  is whatever `scripts/regional_shadow_check.py` reports from the first logged rows: if that is this build, 31
  October to 27 November, read on 28 November.

## Window confirmed (31 October 2026)

`scripts/regional_shadow_check.py` on the state release copy published at 09:15:58 UTC on 31 October (code: an archive
of main at 257b38bf), read only:
- 35,640 shadow rows: 29,880 routed to v2, 5,760 to production; **checks hold** (every production-routed row carries
  production's raw chance, the eight companies and only they go to v2, the frozen rule and model stamp throughout).
- First logged build: **22:49 UTC on 30 October 2026**, the merge's publishing build (run 41140069210), as inferred.
- **Window: 31 October to 27 November 2026; read on 28 November 2026.** Margin and guardrail 5%, settled before it
  opened (#510). The read harness is due by 20 November.

## The read, 1 December 2026: too few known labels, so the window extends to 25 December

**Verdict: none yet.** The sanity checks pass. The minimum data is not met: **9,987 known overflow-days at the eight
companies, against 10,000.** Under section 5 the window extends once, by 28 days, to target day **25 December 2026**.
The read that decides is **on or after 26 December 2026**, on target days 31 October to 25 December. Nothing changes
on the site, in the forecast or in the shadow.

The read was due on 28 November and its read script by 20 November. Both were late: the script was written on 1 December
and run the same day. No row with a target day from 28 November on was read or counted.

### The read script

`scripts/regional_shadow_read.py`, new with this read, with 19 tests on synthetic rows
(`tests/test_regional_shadow_read.py`). It computes section 4's measures and section 5's outcomes with the margin and
guardrail settled on 30 October. Nothing else decides. Where the protocol left a detail open, the script chose as
follows, in code written before any score was computed:
- **Rows.** The published scored rows (`verification_live.csv`, `forecast_log.verify_live`'s selection and labels),
  as the live-status shadow's read uses them. Each is joined to the shadow row of the same decision forecast: the
  forecast log's rule (the latest issued by 08:00 local on the issue day, rain present) applied to
  `shadow_regional_v1`. Production as shown is that shadow row's own `p_cal`, logged on the same issue.
- **Known overflow-days.** Distinct pairs of overflow and target day with a scored label at the eight. Here this equals
  the lead-0 rows (9,987 both ways), so the choice does not change the outcome.
- **7-day blocks** of target days, counted from 31 October (31 October to 6 November is the first). The first window
  has 4 blocks; the extended one will have 8.
- **The two references.** Company flat rate and overflow climatology: spill-days over days, on every UK local day of
  the overflow-years v2 trained on (`training.site_years`, 2024 and 2025), from the EA start/stop files. An overflow with
  no 2024-25 rate takes its company's, as in v2's evaluation. Committed as `REGIONAL-ROUTING-2026-11-references.csv`
  (`regional_shadow_read.py refs`), so the next read needs no private file.
- **Checks of its own** (not the protocol's): the pre-window checks (`scripts/regional_shadow_check.py`) on the joined
  rows; at least 99% of scored rows at the eight issued from 31 October have a shadow row; at least 99% of those come
  from the same issue minute; the logged chances equal the published ones to the file's 4 decimals. A row from another
  issue is left out of both sides.

Two changes after the first run on the real files:
1. The first run stopped at a check: 87.6% of scored rows at the eight had a shadow row. The 6,014 without one were
   all issued before 31 October (leads 1 to 4 on target day 31 October, leads 2 to 4 on 1 November), before the
   shadow's first logged build. The check now counts only rows issued from 31 October, and earlier issues are left out
   of both sides. No score had been computed.
2. United Utilities' reported row was empty (a mask that kept only the eight). Fixed after the figures below had been
   seen. It decides nothing: United Utilities is production by construction.

### Inputs

Opened read-only. Every hash was the same before and after the run.
- `dipcast.duckdb` from the `state` release, updated 1 Dec 2026 06:37 UTC, 461,647,872 bytes, SHA-256 beginning
  `64fb1700b15b4cd0` (the copy the ensemble rain D4 read used).
- The published `data/verification_live.csv`, last modified 1 Dec 2026 13:15 UTC, 16,514,890 bytes, SHA-256
  beginning `a1a37c7d6f015b43`. Against the D4 read's copy (06:37 UTC, `e788498ad8e34f1b`), the window holds the same
  55,731 rows with the same forecasts; 10 labels changed from dry to spill, all Thames Water: two overflow-days at
  every lead.
- The nine companies' EA start/stop files and `annual_returns.parquet`, read from copies of the main checkout's files
  for the references. The originals' hashes were the same before and after.

Run from main at `af8cdb85` with this PR's read script, scratch `DIPCAST_ROOT` and `DIPCAST_STATE`, no Open-Meteo call:

    PYTHONPATH=src python scripts/regional_shadow_read.py read --db dipcast.duckdb --scored verification_live.csv \
        --refs docs/REGIONAL-ROUTING-2026-11-references.csv --end 2026-11-27 --out read.json

The output is saved beside this file as `REGIONAL-ROUTING-2026-11-read-2026-12-01.json`.

### Sanity checks: all pass

- `scripts/regional_shadow_check.py` on all 3,022,035 shadow rows (first build 22:49 UTC on 30 October, last 06:30
  UTC on 1 December): checks hold. Every row has rule `regional-v1`, model stamp `9e0fc54a9356e4ce` and production's
  stamp `spill=808da63d;cal=9b3cc24c`. Neither model changed inside the window.
- 48,560 scored rows at the eight in the window. 6,014 were issued before 31 October, as above. All 42,546 others
  have a shadow row from the same issue minute. The largest gap between a logged chance and the published one is
  0.00005, the file's rounding.
- 48,728 rows used across the nine companies, 9,987 of them at lead 0 at the eight.

### Minimum data: not met

| | Needed | Found | |
|---|---:|---:|---|
| Known overflow-days at the eight companies | 10,000 | 9,987 | short by 13 |

Only 10 of the 28 target days have scored rows: 31 October and 1, 6, 7, 8, 10, 12, 14, 18 and 25 November. Each gave
846 to 1,163 lead-0 rows at the eight. They are the nine days that pass the scoring rule in
[BUILD-CADENCE-2026-12.md](BUILD-CADENCE-2026-12.md)'s table, plus 10 November, which that record also found scored.
Of the 31,952 lead-0 decision forecasts at the eight, 9,987 (31%) have a known label; at leads 1 to 4, 30% to 31%.

### The measures on these rows: computed, not deciding

The script computes every measure whatever the minimum. With the minimum unmet, none of these decides anything. They
are written down so the read after 25 December can be set beside them. These target days are part of that read too.

**Primary, lead 0, the eight companies.** 9,987 rows, 299 spills, 1,181 overflows. The bootstrap draws from the 1,329
overflows and 4 blocks of every row used.

| | Routed | Production as shown | Routed minus shown | 95% interval | Useful as settled? |
|---|---:|---:|---:|---|---|
| Brier | 0.02443 | 0.02372 | +0.00071 (+3.0%) | −0.00036 to +0.00282 | no: needs 5% lower, interval below zero |

**Guardrail, lead 0, per company.** None would go to the fallback: no company is more than 5% worse with its interval
wholly above zero. Severn Trent's interval stops just below zero.

| Company | Rows | Spills | Routed | Shown | Difference | 95% interval |
|---|---:|---:|---:|---:|---:|---|
| Anglian | 1,636 | 32 | 0.01936 | 0.01886 | +0.00050 (+2.6%) | −0.00045 to +0.00290 |
| Northumbrian | 168 | 8 | 0.03587 | 0.03732 | −0.00145 (−3.9%) | −0.00877 to +0.00273 |
| Severn Trent | 2,107 | 29 | 0.01611 | 0.01410 | +0.00201 (+14.3%) | −0.00005 to +0.00736 |
| South West | 307 | 39 | 0.08088 | 0.08468 | −0.00380 (−4.5%) | −0.01936 to +0.00782 |
| Southern | 465 | 56 | 0.09934 | 0.10600 | −0.00666 (−6.3%) | −0.03481 to +0.00452 |
| Thames | 1,878 | 45 | 0.01636 | 0.01628 | +0.00009 (+0.5%) | −0.00159 to +0.00220 |
| Wessex | 2,272 | 68 | 0.01918 | 0.01806 | +0.00112 (+6.2%) | −0.00018 to +0.00413 |
| Yorkshire | 1,154 | 22 | 0.02337 | 0.02007 | +0.00330 (+16.5%) | −0.00091 to +0.01362 |
| United Utilities (routed is production's raw chance; reported) | 1,442 | 79 | 0.03309 | 0.03291 | +0.00018 (+0.5%) | −0.00027 to +0.00119 |

**Reported, not deciding.** The eight companies at each lead. Intervals in brackets.

| Lead | Rows | Spills | Routed | Shown | Raw | Routed minus shown | Routed minus raw | ECE routed / shown / raw |
|---|---:|---:|---:|---:|---:|---|---|---|
| 0 | 9,987 | 299 | 0.02443 | 0.02372 | 0.02376 | +0.00071 [−0.00036, +0.00282] | +0.00067 [−0.00030, +0.00258] | 0.010 / 0.009 / 0.007 |
| 1 | 8,951 | 290 | 0.02863 | 0.02820 | 0.02882 | +0.00043 [−0.00044, +0.00207] | −0.00018 [−0.00143, +0.00065] | 0.010 / 0.007 / 0.010 |
| 2 | 7,949 | 283 | 0.03008 | 0.02960 | 0.03021 | +0.00048 [−0.00043, +0.00208] | −0.00013 [−0.00156, +0.00161] | 0.009 / 0.009 / 0.011 |
| 3 | 7,901 | 283 | 0.04393 | 0.03443 | 0.03572 | +0.00950 [−0.00230, +0.04293] | +0.00821 [−0.00297, +0.03822] | 0.034 / 0.018 / 0.022 |
| 4 | 7,758 | 282 | 0.06326 | 0.04438 | 0.05198 | +0.01888 [−0.00044, +0.05356] | +0.01128 [−0.00195, +0.03292] | 0.061 / 0.039 / 0.049 |

The two references on the same rows (every row has a company rate; at lead 0, 9,664 of 9,987 have the overflow's own):

| Lead | Company flat rate | Overflow climatology | Routed minus flat rate | Routed minus climatology |
|---|---:|---:|---|---|
| 0 | 0.03039 | 0.03589 | −0.00596 [−0.01362, −0.00252] | −0.01147 [−0.01443, −0.00760] |
| 1 | 0.03251 | 0.03757 | −0.00387 [−0.00853, −0.00151] | −0.00894 [−0.01362, −0.00205] |
| 2 | 0.03525 | 0.03979 | −0.00517 [−0.01183, −0.00172] | −0.00970 [−0.01367, −0.00488] |
| 3 | 0.03544 | 0.03991 | +0.00849 [−0.00957, +0.05299] | +0.00403 [−0.01276, +0.05095] |
| 4 | 0.03592 | 0.04044 | +0.02734 [−0.00790, +0.08597] | +0.02282 [−0.00673, +0.08308] |

Reliability tables for the routed, shown and raw chances at every lead are in the JSON file. At lead 0 both the routed
and the shown chance run high above 0.1. In the 0.5 to 0.6 bin, the routed chance's 82 rows forecast 0.554 on average
and 27% spilled; the shown chance's 42 rows forecast 0.555 and 29% spilled.

**Seen while checking (exploration on these rows, not measures).**
- At leads 3 and 4 the routed chance's Brier is above production as shown and above both references (point estimates;
  every interval spans zero), and its calibration error is the highest of the three. At lead 4 three companies
  (Anglian, Wessex, Yorkshire) have a routed-minus-shown interval wholly above zero. Inferred, not checked: v2's raw
  chance runs high on forecast rain at long leads, and production's lead map pulls production's raw chance down there.
  The routed chance has no lead map, as section 4 defines it.
- With 4 blocks the bootstrap draws from 4 clusters in time. The intervals will move when the extension adds blocks.

### What follows

- **Now.** No verdict, so nothing changes. v2 stays in development. The shadow keeps logging in every site build, as it
  has since 22:49 UTC on 30 October; nothing public reads it.
- **The read that decides: on or after 26 December 2026.** The same command with `--end 2026-12-25`, on that day's
  `state` release and published file. A dry day needs a poll on the next day, so a read a day or two later lets
  25 December's labels in. Section 5 says "then read": that read decides whatever the count.
- **Will the extension reach 10,000? Probably (inferred from public run records).** It needs 13 more known
  overflow-days; each scored day in the first window gave at least 846. BUILD-CADENCE-2026-12.md finds 29 November
  passes the scoring rule (47 builds, longest gap 0.9 hours), so one scorable day is probably already inside the
  extension. The published file runs to target day 29 November; its rows after 27 November were not opened. At the pace
  since 20 November, 2 to 5 builds a day, few other days will be scored, so the intervals will stay wide.
- **What would change that.** #800, merged on 1 December, has the push Worker ask for a build when the last forecast
  is 150 minutes old, about every 3 hours. It starts only once Ethan sets `GITHUB_DISPATCH_TOKEN` and deploys the
  Worker (`push/README.md`, "Setting it up", steps 1 to 8). From then most days should pass the scoring rule, each
  adding about 850 to 1,150 lead-0 rows at the eight (inferred from the first window's scored days).
- **Then, as section 5 states.** Useful: a limited-rollout proposal for the eight, with United Utilities, every other
  site and any guardrail company on production. Not useful: the record says by how much, v2 stays a development model,
  and it reopens with a new input or a new population, not by rerunning this window.
- **Owner and budget.** The research sessions. No fetch, no Open-Meteo call. No scheduled task for the 26 December read
  existed on 1 December.
