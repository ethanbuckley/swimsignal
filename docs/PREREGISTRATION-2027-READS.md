# Every read committed for 2027 and later, in one place

Written 28 November 2026 against main `a9e7291d`. Handoff task G (`docs/HANDOFF-2026-10-04.md`) set 30 April 2027 as
the deadline to pre-register the 2027 test. The frozen 2027 primary evaluation is already filed:
[PREREGISTRATION-2027.md](PREREGISTRATION-2027.md), with amendments 1 to 3 in its section 17 and
[amendment 4](PREREGISTRATION-2027-AMENDMENT-4.md) as its own file. Since then many other records have each fixed a
read on 2027 data, or on data after it. This file lists all of them, so that none is chosen after looking.

**Why this file has its own name.** `docs/PREREGISTRATION-2027.md` is the frozen primary. Amendment 4 records its
SHA-256, and the research catalogue lists it as `primary-2027`. Writing this list into that path would alter the
frozen evaluation, so it lives beside it instead.

**What this file changes: nothing that already exists.** No rule, threshold, window, frozen file or evaluation is
altered here. Each rule in section 1 is quoted or closely paraphrased from the record named beside it. Where the two
differ, the record wins. Section 3 adds new rules only where a record promised a read and left part of its rule
unstated. Each one is marked "new, 28 November 2026" and is built only from rules already used elsewhere, named in
each case.

**How to read it.** "Established" means read in the named record or checked here with a command. "Inferred" is said
each time. Dates are the earliest a read may run ("on or after"). No one reads a score before its date.

**How it is kept.** A new read on 2027 or later data is added here before its window opens, with its statement's
path. A read that runs gets its result in its own record, not here.

## 1. Reads with a stated rule, by earliest date

"Running" says what was established about the log or input on 28 November 2026.

| # | What is read | Statement that fixes it | Metric and pass rule, as that record states them | Data, and where from | Earliest read | Owner | What a pass or fail leads to |
|---|---|---|---|---|---|---|---|
| 1 | **Scotland Gate B**: the Scottish shadow's live check of the spill forecast at leads 1 to 3. Running: Scottish Water polling since 11 October 2026 (`DIPCAST_SCOTTISH_WATER`) | [SCOTLAND-GATE-B-READ-RULE-2026-11.md](SCOTLAND-GATE-B-READ-RULE-2026-11.md); Gate B itself in [SCOTLAND-PLAN-2026-10.md](SCOTLAND-PLAN-2026-10.md) section 6 | Overflow-days at leads 1 to 3, forecast issued latest by 08:00 local, target days 1 November 2026 to 31 January 2027. Rows whose stamps differ only in `code=` or `ecoli=` are one piece; the judged piece is the one with the most target days (a tie goes to the later). Pass: "at least 200 distinct overflow-days with a spill, and the lower end of the 95% interval of Brier skill against climatology above zero (2,000 resamples of target days, seed 0)" | The shadow's scored rows in the state directory (Actions cache); Scottish Water's live API | February 2027 ("the February read"). On or after 3 February 2027 is inferred from the map arm, which is read "with Gate B". Under 200 spill-days: repeated once on or after 3 March 2027, over 1 November 2026 to 28 February 2027 | Not named; register row SCOT-TRIAL | Pass: "the live check supports the Scottish trial at leads 1 to 3". Making it permanent still needs Scottish Water to name the live feed's licence. Not passed: the trial keeps its label and the 2021 backtest stays its evidence |
| 2 | **Scotland map arm** `scotland-map-v1`: the mapped forecast the trial shows. Running: logging from the first build after #685 (merged 13 November 2026), per the register; not checked here | [SCOTLAND-MAP-SHADOW-ARM-2026-11.md](SCOTLAND-MAP-SHADOW-ARM-2026-11.md) sections 5 and 8 | At leads 1 to 3, Gate B's scoring rules and intervals (2,000 resamples of target days, seed 0). M1: Brier skill of `p_map` against climatology, lower end above zero, with at least 200 spill-days. M2: level, sum of `p_map` over spill-days, between 0.9 and 1.1. M3: 1 − Brier(`p_map`) / Brier(`p_prod`), lower end above zero. "An interval that includes zero shows neither" | `scottish_water_map_v1.duckdb` in the state directory | Once, on or after 3 February 2027, target days to 31 January 2027. Fewer than 200 spill-days or under 30 target days: the first week of April 2027 | SCOT-TRIAL | All three hold: live support at leads 1 to 3; rewording "Not yet confirmed on live data" is Ethan's decision. M1 fails: Ethan is told the live evidence does not support the trial being on; then a diagnosis. M2 or M3 fails alone: the record and next steps in section 8 of the statement |
| 3 | **River rises C3**, winter shadow of the early-warning candidate. Running: logger `river-shadow/` deployed 10 November 2026 on Ethan's yes (register) | [RIVER-RISES-C3-2026-11.md](RIVER-RISES-C3-2026-11.md), "The shadow log" and its 6 November amendment | Frozen C3 against R1 and against R3 on issue times 1 December 2026 to 28 February 2027, inputs only from logged hours. Brier skill, river-system cluster bootstrap, "B = 0.02 and H = 0.01", and the near-miss labels of the 26 October addendum. No non-inferiority claim. The record says the read "can only show a gain several times B (about 0.14 with 19 systems)" | Hourly records in the logger's own KV namespace; labels from the EA Hydrology archive afterwards | On or after 8 March 2027 | Not stated | C3 "Better" against both R1 and R3: a separate proposal for a research-page observation, not a warning. Otherwise nothing reaches the site |
| 4 | **Winter recalibration**: candidates R2 and R3 against the published spill forecast | [CALIBRATION-TEST-PROPOSAL-2026-11.md](CALIBRATION-TEST-PROPOSAL-2026-11.md), "The evaluation window" and "Decision rules"; approved 26 October 2026 | Fit on or after 10 December 2026 to data through 6 December. Target days 14 December 2026 to 7 March 2027 (twelve ISO weeks). Route 1: g ≥ 1% with g's 97.5% interval wholly above 0. Route 2: g > 0, g's 97.5% interval wholly above −1%, and a shown calibration gain. Guardrail G1 at every company with 50 or more spill overflow-days at lead 0. "Only the comparison with production decides" | Scored rows of `verification_live.csv`, leads 0 to 4, poll-based live labels | On or after 9 March 2027. Sixteen weeks if the power check requires it (on or after 6 April 2027); under 800 spill overflow-days at lead 0, one four-week extension (6 April or 4 May 2027) | Not stated | A candidate qualifies: a separate rollout review, never an automatic switch-on. None qualifies: nothing changes |
| 5 | **Radar to the issue hour**, in shadow (`shadow_radar_v1`). Running: the repository variable `DIPCAST_RADAR_SHADOW` has been `1` since 15 November 2026 19:23 UTC (checked with `gh variable list`). The register row still says "not running". Whether rows are being written was not checked | [RADAR-SHADOW-2026-11.md](RADAR-SHADOW-2026-11.md), "The window" and "The bar". It is the statement for the read that [RADAR-ISSUE-HOUR-TEST-2026-11.md](RADAR-ISSUE-HOUR-TEST-2026-11.md) proposed | D = mean Brier(`p_candidate`) − Brier(`p_reference`). Two-way bootstrap over overflows and ISO weeks, 2,000 draws, seed 20261113. H: interval wholly below zero and skill at least 1%. S: wholly below zero, skill under 1%. W: wholly above zero. N: interval includes zero. Too few: under 12 ISO weeks or under 1,000 labelled spill rows. The interim read uses the 99% interval and only H or W there is acted on | The logged table; poll-based labels | Interim on or after 8 April 2027 (rows to 31 March). Final on or after 8 September 2027 (logging stops after issue day 31 August 2027) | Not stated | "Nothing on the site or in production changes, whatever the result." H: a refitted production candidate with radar to the issue hour, shown no worse by a frozen-model backtest, in its own PR. Live use would need a dated amendment to the 2027 stamp before 1 May 2027 |
| 6 | **Water temperature off season**, the "typically within 2 °C" wording, as monitoring | [WATER-TEMP-WINTER-BACKTEST-2026-11.md](WATER-TEMP-WINTER-BACKTEST-2026-11.md), "Monitoring after any release" and amendment 1's result | The same script scores winter 2026 (October 2026 to April 2027) at the same cells, for W2 and the old route. Rollback: "if a type's RMSE there is more than 0.5 °C above its figure here (rivers 2.13, lakes 2.26 °C), that type goes back to the old curve and the 'not yet checked' wording" | `scripts/water_temp_winter_backtest.py` with the backtest's cells and sources; the live log `state/water_temp_estimates.parquet` | After 30 April 2027 | Not stated | Within the margin: wording stays. Beyond it: that type's rollback, above. Monitoring, not a gate |
| 7 | **Lake range** (lake-range-v1) at lakes with overflows upstream: `shadow_lake_range_v1`. Running: logging since #585 (merged 1 November 2026); all 11 lake bathing waters had rows when checked on 6 November 2026 ([LAKE-LINE-2012-22-CHECK-2026-11.md](LAKE-LINE-2012-22-CHECK-2026-11.md)) | [LAKE-RANGE-WORDING-2026-11.md](LAKE-RANGE-WORDING-2026-11.md) section 3 | EA samples 1 May to 30 September 2027 at lake bathing waters in the file, each paired with the shadow row issued last before it (lead 0; lead 1 reported). ISO-week bootstrap, 2,000 resamples, seed 0. (1) the central 80% range holds 70-90% of results at lead 0; (2) the log score beats the frozen background's, interval above zero; (3) each water body (Windermere, Coniston, Derwent Water, Rutland, Frensham) holds at least 60% inside | The logged rows and the frozen model file; EA bathing-water samples | On or after 15 October 2027 | Claude session "ecoli-estimate-lakes" | Not stated in section 3: see G9. The order comparison that rows 8 and 11 rely on is fixed in G3 |
| 8 | **The lake direction line** at the 11 lakes with their own samples ("higher than usual for this lake in early July"), live since #630 | [LAKE-RANGE-DIRECTION-PROPOSAL-2026-11.md](LAKE-RANGE-DIRECTION-PROPOSAL-2026-11.md), "How it would be judged" | (1) Order: "the mean within-site rho of the logged lake-range-v1 median against production's logged lake chance", ISO-week intervals. (2) The words: on 2027 samples paired with lead-0 rows, "the share of results above the lake's own 2023-26 median result on 'higher than usual' days, minus that share on 'lower than usual' days. It must be above zero with its interval above zero for the line to stay." Direction is recomputed from the logged median and the usual file, with the "both under 10" display rule | `shadow_lake_range_v1`; `data/processed/lake_range_usual.v1.json`; `forecast_points.p_ecoli`; EA samples | On or after 15 October 2027 | Not stated (register row LAKE-CONC) | "If either fails, the line is removed for 2028 and the record says why." What "fails" means for check 1 was not stated: see G3 |
| 9 | **The frozen lake line file**: daily lake chances at 900 and 500 from `lake_line_frozen.v2.json`, with v1 reported beside it. Not a shadow log; computed at read time | [LAKE-LINE-CANDIDATES-2026-11.md](LAKE-LINE-CANDIDATES-2026-11.md), "Continuation decision" and the Colwick results | Rows and pairing from `shadow_lake_range_v1` (a spot within 100 m of a bathing water in the file; other lake rows use the file's prior). Each candidate's P(>900) and P(>500) by `frozen_probs`, against production's logged lake chance and the frozen usual rate (0.02163 at 900, 0.04327 at 500): Brier, skill with the 0.10 margin, and mean within-site rho for plain and B. ISO-week intervals | As row 8 | On or after 15 October 2027 | Not stated (LAKE-CONC) | Not stated: see G4 |
| 10 | **The lake word** at the 5 lakes with no overflow upstream (the Serpentine, the three Hampstead ponds, Colwick West Lake), today only, May to September | [LAKE-ORDER-NO-OVERFLOW-2026-11.md](LAKE-ORDER-NO-OVERFLOW-2026-11.md), "How it will be judged" | Each 2027 sample's word recomputed from the frozen model, `lake_order.v1.json` and Open-Meteo archive rain at lead 0. "The geometric mean of samples on 'higher' days over that on 'lower' days, pooled within lake, interval from lake-weeks. It stays in 2028 only if that ratio is above 1 with its interval above 1." A wide interval is recorded as "the season could not judge it, not that it passed" | No log needed (the word is a fixed function of frozen files and archive rain); EA samples, about 100 a season over the 5 lakes | On or after 15 October 2027 | Not stated | Stays in 2028 only on a pass. Resamples, seed and censored results: see G6 |
| 11 | **The lake word at the 7 English overflow lakes** whose range is withheld (Ullswater ×3, Bassenthwaite, Grasmere, Rydal Water, Elter Water) | [LAKE-ORDER-OVERFLOW-LAKES-2026-11.md](LAKE-ORDER-OVERFLOW-LAKES-2026-11.md), "How it will be judged" | No samples there. "The order it rests on is judged again by the 2027 read of `shadow_lake_range_v1` at Windermere and Frensham (on or after 15 October 2027). If that read finds the order no better than production's, the word comes off these 7 too" | As row 8, at Windermere's four bathing waters and Frensham | On or after 15 October 2027 | Not stated | As stated. Row 7's statement has no order condition, so "no better than production's" is fixed in G3 |
| 12 | **Lake range on own levels** at the same 5 lakes as row 10 (shown from 1 May 2027, #771). Not logged | [LAKE-RANGE-OWN-LEVELS-2026-11.md](LAKE-RANGE-OWN-LEVELS-2026-11.md), "Next" | "The bench's rule applied to 2027 samples: coverage of the frozen range, 70% to 90%, read after the season." The rest of the rule is not stated | Frozen `lake_range_levels.v1.json` and lake-range-v1; EA samples | After the season; on or after 15 October 2027 per the Research Lab page (`prototypes/research-lab/lakes/index.html`) | Research sessions | Not stated: see G1 |
| 13 | **The river order line** at river spots in season, "That is higher than usual here." (#709) | [RIVER-ORDER-LINE-PROPOSAL-2026-11.md](RIVER-ORDER-LINE-PROPOSAL-2026-11.md), "How it would be judged"; decided 17 November 2026 | "At river bathing waters, which have samples: the geometric mean of samples taken on 'higher' days over that on 'lower' days, pooled within site, with an interval from site-weeks. It must be above 1 with its interval above 1 for the line to stay in 2028." The 37 spots that are not bathing waters cannot be judged | Words recomputed from the frozen `river_usual.v1.json` and the day's logged figure (inferred: `forecast_points.p_ecoli` is logged since September 2026; whether the word itself is logged was not checked); EA river bathing-water samples | On or after 15 October 2027 | Not stated (register row RIVER-UNSEEN) | Stays in 2028 only on a pass. Resamples, seed and censored results: see G6 |
| 14 | **Coastal C1 with issue-time rain** at English beaches (`shadow_coastal_c1_v1`). Running: logger merged in #775 (28 November 2026); it writes nothing before 1 May 2027 | [COASTAL-C1-SHADOW-2027.md](COASTAL-C1-SHADOW-2027.md), "How it will be judged" | EA 2027 statutory (MS) E. coli samples at English coastal bathing waters, 1 May to 30 September, joined to the log row for the site and day issued before the sample. Primary: Brier for over 500, C1 minus C0, on covered rows; 95% percentile interval, 2,000 resamples of whole ISO weeks, seed 20270501. Pass: "The interval lies wholly below 0" | The build's cached Open-Meteo forecast cells; EA samples; one ERA5-Land download after the season (reported only) | On or after 15 October 2027 | Not stated; the protocol was due from "research sessions" ([COASTAL-C1-PROTOCOL-2026-11.md](COASTAL-C1-PROTOCOL-2026-11.md)) | Pass: a wording record for English beach cards in 2028, an order word, never a chance. Fail: cards keep counts only. Under 2,000 covered rows: the season could not judge it, the log continues into 2028 unchanged |
| 15 | **C1's order at inland waters** in the Republic, Wales and Northern Ireland, at the 900 line | [INLAND-RAIN-HISTORY-2026-11.md](INLAND-RAIN-HISTORY-2026-11.md), "Next" | "A frozen-model read of C1's order on them, at the 900 line, after the season." Metric and pass rule not stated | The nations' 2027 sample results; ERA5-Land rain | On or after 15 October 2027 | Research sessions | Not stated: see G2 |
| 16 | **The 2027 primary evaluation**. Frozen; referenced, not restated | [PREREGISTRATION-2027.md](PREREGISTRATION-2027.md) sections 7 to 12 and 15; amendments 1 to 3 in its section 17; [amendment 4](PREREGISTRATION-2027-AMENDMENT-4.md) | Four primary outcomes, each "the skill against the season/site climatology with its 95% interval": spills same day, spills in advance, river E. coli same day, river E. coli in advance. "A primary outcome shows skill when the lower end of its interval is above 0." Two-way bootstrap, 2,000 draws, seed 20270501. Secondary: S1 and S2 for a spot's level (amendments 1 and 2) and persistence and the rain rule (amendment 4), descriptive only | Published files from the first successful build on or after 31 October 2027, saved with SHA-256 | The snapshot of 31 October 2027; "The analysis runs once" | Ethan (freeze steps "Dated, for Ethan") | Results published in full. Region and coastal releases need positive held-out skill with uncertainty and an external review (section 8, citing `EXPANSION-2026-10.md`). The model is tagged by 30 April 2027 |
| 17 | **Soil moisture on rivers**, the prospective check of the rule adopted in amendment 3 | [SOIL-MOISTURE-RIVERS-TEST-2026-11.md](SOIL-MOISTURE-RIVERS-TEST-2026-11.md) part (c); amendment 3 of the primary | "The same rule against today's model on the EA's 2027 samples at inland bathing waters with overflows upstream, at leads 0 to 4". Conditions 1 and 2 of the rivers test, "with rivers and lakes as the subgroups": a pooled gain with its 95% interval wholly above zero, and no subgroup clearly worse (interval wholly below zero, or Brier more than 1% above the reference's) | EA 2027 bathing-water samples; the two E. coli model files | "After the 2027 season"; no date. See G5 | Not stated | "If it shows the rule clearly worse, the rule is withdrawn." Reported in a dated addendum to the rivers test. Clusters and leads: see G5 |
| 18 | **Wessex Water's river samples** against the issued river estimate, prospectively | [WESSEX-RIVER-SAMPLES-CHECK-2026-11.md](WESSEX-RIVER-SAMPLES-CHECK-2026-11.md), "What follows" | "The prospective join of issued `p_ecoli` ... against Wessex samples taken after it was issued." Metric not stated | `forecast_points.p_ecoli` since late September 2026; Wessex Water's sample layer | First check of the layer for new rows on 1 July 2027. The record infers 2027 rows arrive in mid-2028 | The research session that owns WESSEX-RIVER | Not stated: see G7 |
| 19 | **Satellite chlorophyll**: candidates A and C against the #386 baseline, in shadow. Running: starts with the first weekly pilot run after #626 (merged 6 November 2026); not checked here | [SATELLITE-CHL-CANDIDATES-2026-11.md](SATELLITE-CHL-CANDIDATES-2026-11.md), amendment 1 | Lab samples (determinand 7887) at the 38 points with a scene within a day, May to September 2027; frozen models; skill gain over the baseline, cluster bootstrap by lake (2,000 draws). "Not worse" if the gain's lower end is above −0.05; "better" if also the gain is at least +0.03 with its lower end above 0. Too few below 60 pairs at 10 lakes | `data/research/satellite/chl_shadow_log.v1.json`; EA lab values | On or after 1 February 2028; later if the minimum is not met | Not stated for the read; the register names Claude (this session family) for the next development steps | Nothing on the site even on a pass (not a chlorophyll measurement). A known blocker: weekly reads at the 38 points need the open runner |
| 20 | **A further spill forecast candidate**, added 31 December 2026. Out of date order: the rows above keep their numbers | A private statement and scoring script, committed 31 December 2026 before the window. SHA-256: statement `ae96ab2e8a1c7ae49fb462f4c82a971f2f160bfd8ddd9ae160f817da4b1a16c6`, script `b9dffeb4fa4d7ce5cbf8e75b6e3a939d20fd830a48a78721a856ed843029dfd9` | Fixed in the statement. Not published here | The forecast log and poll-based labels, issue days 1 January to 31 March 2027 | On or after 13 April 2027, and only after the four-input rule comparison for the same window is recorded or closed | A research session | Nothing on the site changes whatever the result |

## 2. Reads that wait on something first

Each of these is promised, but cannot run until a decision, a data release or a frozen candidate exists. None is a
commitment yet in the sense of section 1.

| What would be read | Record | What it waits on | Date or rule in the record |
|---|---|---|---|
| Lake E. coli lines at 235 and 500, prospective part | [LAKE-ECOLI-LINE-TEST-2026-10.md](LAKE-ECOLI-LINE-TEST-2026-10.md), "The prospective part: 2027" | Ethan approving a shadow log and the section 17 amendment it needs, before 1 May 2027. No approval found in the docs | Pass per line: at least 10 EA lake samples over the line, Brier skill against frozen R1 above zero with the 97.5% site-bootstrap lower end above zero, AUC above 0.5 |
| Satellite chlorophyll at shallow lakes, the fresh-data confirmation | [SATELLITE-RECOVERY-2026-10.md](SATELLITE-RECOVERY-2026-10.md) section 5 | "Status: draft, not yet reviewed"; margins to settle before 1 May 2027. [SATELLITE-LOW-SIGNAL-CHLOROPHYLL-2026-11.md](SATELLITE-LOW-SIGNAL-CHLOROPHYLL-2026-11.md) adds a low-signal exclusion to consider in the same review | Lab values fetched once after 31 October 2027 |
| DENSE read 1: issued chance against Yorkshire Water's lab samples at river spots | [AMBITION-PORTFOLIO-2026-11.md](AMBITION-PORTFOLIO-2026-11.md), "Drafted statement: DENSE read 1" | The samples' release and licence; Ethan's email (drafted, unsent) | Kill rule: no release and no reply by 1 March 2027 |
| Scotland 2026 frozen-model backtest | [SCOTLAND-2026-BACKTEST-INVENTORY-2026-11.md](SCOTLAND-2026-BACKTEST-INVENTORY-2026-11.md) section 4 | Scottish Water's 2026 annual file, planned for March 2027; a protocol pushed before the download | Protocol by the end of February 2027. Rule fixed in G8 |
| Measured E. coli on days right now's spills would have carried | [CARRY-SPILL-WATER-CHECK-2026-11-05.md](CARRY-SPILL-WATER-CHECK-2026-11-05.md), "Next useful deliverable" | Archived; this is its reopening condition. Protocol to be written | Protocol before 1 May 2027; read at 30 such samples or on 30 September 2027, whichever is first |
| The rain word at a listed upland beck | [RAIN-WORD-NO-OVERFLOW-2026-11.md](RAIN-WORD-NO-OVERFLOW-2026-11.md), "Next check" | Winter samples at a listed upland beck ("none known now") | None |
| A new summer lake temperature candidate | [LAKE-TEMP-LOCAL-MODEL-2026-11.md](LAKE-TEMP-LOCAL-MODEL-2026-11.md), "What follows" | A candidate frozen with its protocol and hashes before May 2027. None is | EA lake rows May to September 2027, read after 31 October 2027 |
| EA sonde readings in the river estimate | [SONDE-SIGNAL-TEST-2026-10.md](SONDE-SIGNAL-TEST-2026-10.md) | Parked by Ethan, 27 October 2026; the gate (150 rows at 4 sites) stays as written | Revisit after the 2027 season (October 2027) |
| Waterhead models (Tim Boden) in shadow for 2027 | [PARTNER-PROGRAMME-2026-11.md](PARTNER-PROGRAMME-2026-11.md); register row WET | His model files, and a written holdout agreement (Ethan's email, not sent) | Agreement before 1 April 2027 |
| WINDERMERE-100 and SPILL-UNSEEN | Register, six two-year bets | Permissions from outside bodies (Ethan's drafts, unsent) | Kill dates 28 February 2027 and 31 January 2027 |

**Left out, and why.** Reads dated before 2027 (combined-v1 on 21 December 2026, option B on 2 December 2026, ensemble
rain's extension on 3 December 2026, and the earlier spill reads in `data/research/model_scorecard.v1.json`). The lake
algae forward part: not triggered, because A failed and B was too few ([LAKE-ALGAE-SATELLITE-TEST-2026-10.md](LAKE-ALGAE-SATELLITE-TEST-2026-10.md),
"Results"). The river-level bathing shadow: not triggered, because the range passed with no gain over the old one
([RIVER-LEVEL-BATHING-BACKTEST-2026-11.md](RIVER-LEVEL-BATHING-BACKTEST-2026-11.md)). Dated deliverables that are
not reads: SOURCE-ID, LAKE-ECO's inventory and RESTORE by 31 January 2027, LAKE-ECO's rule before 1 May 2027
([AMBITIOUS-RESEARCH-SCOPING-2026-11.md](AMBITIOUS-RESEARCH-SCOPING-2026-11.md)), and the model tag by 30 April 2027.

## 3. Gaps: reads promised with part of the rule unstated

Each rule below is **new, 28 November 2026**. It fills only what the record left open. It is built from rules
already used elsewhere, named in each case. It changes no existing rule, threshold, window or frozen file. A later
record may replace one of these only before the read's data exist, and must say so.

### G1. Lake range on own levels at the 5 lakes (row 12). New, 28 November 2026

From bench read 2 ([BENCH-READ-LAKE-RANGE-COVERAGE-2026-11.md](BENCH-READ-LAKE-RANGE-COVERAGE-2026-11.md)), whose
conditions are #584's conditions 1 and 3, and from the lake word's own judging (row 10).

- **Rows.** EA samples with an E. coli count, 1 May to 30 September 2027, at the 5 lake bathing waters shown (the
  Serpentine, Hampstead Heath's Ladies, Mens and Mixed Ponds, Colwick West Lake). Cotswold Country Park and Henleaze
  Lake have levels in the file but no daily forecast. Their samples are scored the same way and reported beside,
  deciding nothing.
- **The range for each sample.** Recomputed from the frozen lake-range-v1 file and the frozen
  `lake_range_levels.v1.json`, with Open-Meteo archive rain at the spot's cell at lead 0, as the lake word's 2027
  judging recomputes its word. These lakes are not logged, so nothing is taken from a log.
- **Coverage.** `bench.inside80`: the share of results whose randomised PIT lies in 0.1 to 0.9, taken as its
  expectation. A "<10" or ">10000" result counts by the chance the model gives below or above the lab's limit.
- **Conditions,** on the point figures as in #584 and bench read 2:
  1. The share inside the 8-in-10 range is between 70% and 90%.
  2. At each water body (the Serpentine, Hampstead Heath with its three ponds together, Colwick), at least 60% inside.
- **Interval, reported.** 95%, 2,000 resamples of ISO weeks, seed 0, as row 7. One season cannot be resampled by
  season.
- **Read** on or after 15 October 2027, once. No variant on these rows.
- **What follows.** Both hold: the range stays at the 5 in 2028. Either fails: no range at these lakes in 2028; the
  record says where it missed (too wide or too narrow, which lakes). Next candidate, as bench read 2 named it: "a
  noise level fitted for lakes like these", judged under its own statement. The lake word and the 11 lakes' range are
  untouched either way.

*Inferred:* about 100 samples a season over these lakes (the lake word's record), so condition 2 will rest on a few
dozen samples a water body.

### G2. C1's order at inland waters, at the 900 line (row 15). New, 28 November 2026

From ANYWATER-IE's metric and pass rule ([ANYWATER-IE-STATEMENT-2026-11.md](ANYWATER-IE-STATEMENT-2026-11.md)),
which reported the inland figure the rain-history record cites, and ANYWATER-UK's bar.

- **Rows.** In-season results (May to September) from 2027 on, at the inland waters (lakes and rivers) of the
  Republic, Wales and Northern Ireland in `coastal_rain_history.v1.json`. A date with no time counts as 12:00 local.
  Rain: ERA5-Land, window W1 (24 and 72 hours), 90% coverage, C1's cell rule. Each water is new to the frozen model, so
  its site rate is the pooled p0. C1 frozen (`c1_frozen.v1.json`, `90b390ba…`); the score script checks the hash.
- **A water counts** with 20 or more such rows (ANYWATER-IE).
- **Primary.** The mean over waters of the within-water Spearman correlation between C1's chance and the measured
  count ("<" below every count, ">" above, ties at the mean rank). 95% percentile interval, 2,000 resamples drawing
  whole waters and whole seasons independently, seed 20261127.
- **Pass.** The interval lies wholly above 0.10.
- **Reported, deciding nothing.** C1 minus C0 and C1 minus month with the same intervals; the Brier score for over
  900 for C1, C0 and month (ANYWATER-IE's Brier report, at the inland line); each nation apart.
- **Too few.** Under 10 counting waters (the minimum of 10 water bodies is borrowed from the satellite chlorophyll
  read, row 19): not judged that year. The count is repeated on or after each 15 October, pooling every season from
  2027 under the same frozen C1, and the read runs once, the first year the minimum is met.
- **What follows,** as ANYWATER-IE's table: pass, the inland line is labelled "tested this way"; fail, the line stays
  with no tested label. It never becomes a chance or a level.

*Inferred from the committed file:* inland waters gave 4 to 19 in-season samples a season each, so no water is likely
to reach 20 rows in 2027 alone. The read will probably first run after the 2028 or 2029 season.

### G3. "Better than production" for lake order (rows 8 and 11). New, 28 November 2026

The direction line's check 1 gives a metric and no pass rule. The 7 overflow lakes' word cites an order condition
that row 7's statement does not contain. Both are fixed here by the rule
[LAKE-LINE-2012-22-CHECK-2026-11.md](LAKE-LINE-2012-22-CHECK-2026-11.md) used for the same comparison ("It holds
for a model if its interval is above zero"), and by the "could not judge" wording of the lake word (row 10).

- **Rows.** 2027 EA samples at the 11 lake bathing waters with shadow rows, paired with the `shadow_lake_range_v1` row
  issued last before the sample (lead 0), and production's lake chance (`forecast_points.p_ecoli`) on the same issue.
- **Figure.** Mean within-site Spearman rho of the logged lake-range-v1 median with the measured count, minus the same
  for production's lake chance. 95% interval, 2,000 resamples of ISO weeks, seed 0.
- **Holds** when the interval lies wholly above zero.
- **What follows.** Holds: check 1 of the direction line passes, and the 7 lakes' word keeps its basis. Does not hold:
  check 1 fails, so the direction line comes off for 2028; and the order is "no better than production's", so the word
  at the 7 overflow lakes comes off for 2028 too. If the interval is wide, the record says the season could not judge
  it, not that it passed. The same figure restricted to Windermere's four bathing waters and Frensham is reported, deciding nothing,
  since row 11's record names those lakes.

### G4. The frozen lake line file: what follows (row 9). New, 28 November 2026

The read's figures are stated; what they lead to is not. From the candidates record's own question Q-A ("skill over
the usual rate at least 0.10, #625's margin unchanged, with the interval ... above zero") and the pattern of #584 and
RIVER-WINTER, where a pass leads to a proposal and not to a change.

- **"A useful daily lake chance"** for a candidate when, at 900, its skill over the frozen usual rate is at least 0.10
  with its ISO-week interval wholly above zero, using `lake_line_frozen.v2.json`. v1 is reported beside, deciding
  nothing.
- **Pass:** a wording proposal for Ethan. Nothing is shown until he decides. **Otherwise:** the over-900 chance stays
  off lake pages, as now, and the record gives each figure and by how much it missed.

### G5. Soil moisture on rivers, part (c) (row 17). New, 28 November 2026

The record substitutes rivers and lakes for regions but leaves the clusters, the leads that decide and the date open.

- **Clusters:** (subgroup, sampling day), 2,000 draws, `numpy.random.default_rng(0)`: the rivers test's bootstrap
  with "region" replaced by the subgroup, as the record's own substitution does.
- **Leads:** judged at lead 0 and at leads 1 to 4 pooled, the primary's two E. coli outcomes (section 8). Each lead is
  reported. "Clearly worse" at either is clearly worse.
- **Read** on or after 31 October 2027, from the same published files as the primary, for the same reason (late
  samples reach the Water Quality Archive).

### G6. Geometric-mean reads: resamples, seed and censored results (rows 10 and 13). New, 28 November 2026

- **Interval:** 2,000 resamples of lake-weeks (row 10) or site-weeks (row 13), seed 0, 95% percentile: the resample
  count, seed and percentile of row 7.
- **Censored results:** a "<" result is taken as half its limit, as #386 handled censored lab values
  ([SATELLITE-RECOVERY-2026-10.md](SATELLITE-RECOVERY-2026-10.md) section 5). A ">" result is taken at its limit. The
  count of each is reported.
- **"About usual" days** are counted and reported. Only "higher" and "lower" days enter the ratio, as stated.

### G7. Wessex Water's samples against the issued estimate (row 18). New, 28 November 2026

From the check's own readout A, which it used on seen data. Description only; it decides nothing, as the record says
three points cannot carry a per-site correction.

- **Rows.** Each Wessex sample at Warleigh Weir, Farleigh Hungerford and Tellisford Weir taken after an issued
  estimate for its spot and day, joined to the last estimate issued before the sample (lead 0).
- **Level.** Observed share over 900 with a Wilson 95% interval beside the mean issued estimate. "Off" when the interval
  excludes the mean.
- **Order.** Within-point Spearman rho with an approximate Fisher-z 95% interval.
- **When.** At each check of the layer from 1 July 2027 that finds new joined rows. Reported in the check's record.

### G8. The Scotland 2026 backtest (section 2). New, 28 November 2026

From the 2021 backtest's rules ([SCOTLAND-2021-BACKTEST-2026-11.md](SCOTLAND-2021-BACKTEST-2026-11.md) section 6),
unchanged. The inventory names a 2026 frozen-model test as the route once the file exists. The full protocol (data, rain budget,
pace) is still the owner's, pushed before the 2026 file is downloaded, and may not change these rules.

- **Runs only if** the production spill model `808da63d` and Scotland's pinned map are those the trial uses when the
  file arrives. If the spill model has changed, the inventory's rule applies instead.
- **Target days** 1 January to 10 October 2026: the part no model, map or shadow read has seen.
- **Pass:** B1, B2 and B3 of the 2021 backtest, all three. Cluster bootstrap over overflows × ISO weeks, 2,000 draws,
  seed 0. NOT COMPLETE under 10 overflows or 100 spill-days.
- **Reported, deciding nothing:** the overflow-years Gate A's season flag marks, apart
  ([SCOTLAND-GATE-A-SEASON-FLAG-2026-11.md](SCOTLAND-GATE-A-SEASON-FLAG-2026-11.md)).
- **What follows:** the 2021 backtest's section 9, read with 2026 in place of 2021.

### G9. The lake range's 2027 read: what follows (row 7). New, 28 November 2026

The range has been on lake pages since #585, so its 2027 read is monitoring of a released output. The workflow asks
for "a stated rollback rule" for such a window ([RESEARCH-WORKFLOW.md](RESEARCH-WORKFLOW.md), "Backtest instead of
waiting"); section 3 of the statement gives none. Built from the direction line's rule ("the line comes off for 2028
and the record says why"), bench read 2's fail wording, and the workflow's "protect small subgroups with fallback
rather than automatically blocking gains elsewhere".

- **All three conditions hold:** the range stays at the 11 lakes in 2028.
- **Condition 1 or 2 fails:** the range comes off the 11 lakes for 2028. The record says which condition, too wide or
  too narrow, and at which lakes.
- **Condition 3 fails at a water body, with 1 and 2 holding:** the range comes off that water body only for 2028.

### Not filled, and why

- **The river winter word** (#736, switched on 25 November 2026). No record promises a later read: checked
  [RIVER-WINTER-READ-2026-11.md](RIVER-WINTER-READ-2026-11.md), [RIVER-WINTER-LINE-2026-11.md](RIVER-WINTER-LINE-2026-11.md)
  and DESIGN.md. Its evidence is the read of 24 November on even winters 2012 to 2022, with the odd winters sealed as
  the check "on any later change". A prospective read would need winter samples at or near listed river spots. *Inferred:*
  EA monitoring points give too few for one winter (the read half held 2,855 rows over six winters, and recent winters
  hold far fewer). DENSE's all-year Yorkshire samples (section 2) would be the first source. Writing a rule now would
  choose a new test, not fill a gap.
- **Measured E. coli on carried days** (section 2). The record names the data but not what the carry is compared with.
  No existing rule settles that, so the protocol stays the owner's, due before 1 May 2027.

## 4. Scotland in 2027

**What the plan says.** "Stage D: the 2027 season. If Scotland is released, the 2027 pre-registration (handoff task G,
deadline 30 April 2027) lists it as a separately labelled region with its own eligible sites"
([SCOTLAND-PLAN-2026-10.md](SCOTLAND-PLAN-2026-10.md) section 6; task S11).

**Where it stands (established).** The trial is live now as a labelled trial. The repository variable
`DIPCAST_SCOTLAND_TRIAL` has been `1` since 1 November 2026 18:16 UTC (checked with `gh variable list`). Its record
calls it a "Limited forecast (research workflow): three SEPA lochs, labelled trial", with nine more spots added that
evening ([SCOTLAND-TRIAL-2026-11.md](SCOTLAND-TRIAL-2026-11.md)). Its evidence is Gate A and the 2021 frozen-model
backtest, which passed at lead 0 on 10 November 2026. Gate B has not passed: its first read found pieces of 3 to 7
days, each too short.

**What would have to be true to list it as a released region.**

1. **Gate B passes** at its February 2027 read, or at the one repeat on or after 3 March 2027 (row 1). If it does not,
   "the trial keeps its label" and is not a released region.
2. **Scottish Water names the live feed's licence.** The feed says only "an open license for reuse". Gate B's read
   rule says making the trial permanent "still needs Scottish Water to name the live feed's licence (plan section 1,
   point 2), which is Ethan's contact".
3. **The plan's outside review** (Stage C, the Stirling invitation) is still owed. The plan's decision of 4 October
   2026 put "right now" and the forecast live together "after the outside review"; the map arm's statement says
   "Outside review is still owed" even if its measures hold.

**How it would be listed without touching the frozen primary.** The primary's eligible sites are English and frozen
(section 3 and its hashes). So a released Scotland would be listed in its own dated document, filed before 1 May
2027, with its own eligible overflows and spots and its own read, reported apart from the four primary outcomes. That
document is not written here: none of the three conditions holds yet. *Inferred:* Gate B's read (February or March
2027) lands in time for that deadline; the licence and the review depend on replies only Ethan can seek.

**What cannot be scored in Scotland.** SEPA's sample results are under terms that prohibit republishing
([LAKE-RANGE-WORDING-2026-11.md](LAKE-RANGE-WORDING-2026-11.md)), so the risk index there is checked only through the
spill forecast underneath it, as the plan says.

## 5. Calendar

| Earliest date | Read (section 1 row, or gap) |
|---|---|
| 3 February 2027 (inferred) | Gate B (1); map arm (2) |
| 3 March 2027 | Gate B repeat, if under 200 spill-days (1) |
| 8 March 2027 | River rises C3 (3) |
| 9 March 2027 | Winter recalibration (4); 6 April or 4 May 2027 if extended |
| First week of April 2027 | Map arm, if too few (2) |
| 8 April 2027 | Radar shadow, interim (5) |
| After 30 April 2027 | Water temperature off season (6) |
| 1 July 2027 | Wessex layer, first check (18, G7) |
| 8 September 2027 | Radar shadow, final (5) |
| 15 October 2027 | Lake range (7, G9); direction line (8, G3); frozen lake line file (9, G4); lake word at 5 lakes (10, G6); lake word at 7 overflow lakes (11, G3); own-level range at 5 lakes (12, G1); river order line (13, G6); coastal C1 (14); inland C1 order (15, G2) |
| 31 October 2027 | 2027 primary evaluation (16); soil moisture part (c) (17, G5) |
| 1 February 2028 | Satellite chlorophyll shadow (19) |
