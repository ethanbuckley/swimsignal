# ml-combined-v2-live on river points no model has seen: inventory and statement, 15 December 2026

**Nothing below "Result" existed when this was pushed. No row at the points named here had been built, joined to
rain or scored, and no result at them had been opened.** The counts come from positions, dates and purposes only
(`scripts/ml_combined/v2_live_unseen.py`, which never reads the sealed table's result column).

## The answer

Unseen rows exist, but not at swimming places.

- **5,171 summer E. coli results at 226 Environment Agency river monitoring points, 2012 to 2026, in 73 river
  systems.** No model here has been fitted, tuned or scored on them. RIVER-UNSEEN fetched them on 15 November 2026
  and left them out at its rule 1 (fewer than 30 kept rows in 2012-22, or fewer than three seasons). Every row
  builder since starts from that rule, so none was ever placed, built or read.
- **At swimming places: 79 results at 6 places.** Too few for any test.
- **At bathing waters: none.** All 20 English river bathing waters are in v2-live's fit. The only river bathing
  waters elsewhere hold 24, 37 and 20 samples, and the Welsh two were part of the test that chose production's river
  rule.

The shadow's gate (300 paired samples at 10 or more places) is met at monitoring points. So this record states a
read there, once, and keeps the 2027 shadow exactly as it is.

## Why no rows were held back

ml-combined-v2's read spent the river points' 2023-26 rows before anyone checked whether v2 could run live. It
could not (its rain came from ERA5-Land, which the build does not fetch). Nobody kept a slice back for a live-input
version.

I then made it worse in [the v2-live record](ML-COMBINED-V2-LIVE-2026-12.md): "Every set of river E. coli rows this
project holds has been read." That was wrong. I checked the sets earlier reads had built, not the points RIVER-UNSEEN
fetched and left out. The record now carries a correction.

The rule this adds to [the research workflow](RESEARCH-WORKFLOW.md): before spending held-out rows, check the model
can run on live inputs; if it can't, fit the live-input version first and read that one.

## Inventory

"Seen" means a model here was fitted, tuned, chosen or scored on the rows, or the rows chose an input v2-live takes.
v2-live's inputs: Open-Meteo `best_match` rain, production's chance (it is a feature), the count of monitored
overflows upstream, and the place's own earlier results.

| Source | Samples, places, years | Seen? | v2-live's inputs there | Use |
|---|---|---|---|---|
| EA archive, points RIVER-UNSEEN's rule 1 left out (OGL) | 14,668 kept summer rows at 616 points, 2012-26 | **No.** Never placed or built (every builder starts from rule 1) | Rain: fetchable, sized below. Production: rebuilt as v2-live's September scoring did. Upstream: the site's trace. Own record: the point's own earlier results | **The set below: 5,171 rows at 226 points after the rules** |
| EA archive, 2023-26 rows at the 32 placed points whose 2012-22 rows RIVER-UNSEEN's sensitivity and no-overflow sets scored | 1,730 rows | The rows no; the places yes | As above | Left out: the places were looked at |
| England's 20 river bathing waters | 943 rows 2023-26, 60 rows 2021-22; 20 rows after 1 September 2026 | Yes: v2-live's fit, bench read 3, and the bench's seen rows (development from the start) | All | None |
| Wales: Llandeilo Swing Bridge and The Warren, Hay-on-Wye (NRW, OGL) | 24 and 37 samples, 2023-26 | Yes: W10 and the soil-moisture rivers test scored 185 NRW archive rows at 11 stations by these waters, and that test helped choose production's river rule (#361, 26 Oct 2026) | | None |
| NRW Water Quality Archive, other Welsh river points (OGL) | Not counted: the download was never opened | Unknown | As the row above | A later source, if it holds river E. coli; it needs its own sizing |
| Scotland | No designated river bathing water; SEPA samples designated waters only | | | None |
| Northern Ireland (DAERA, OGL) | Rea's Wood, Lough Neagh: 75 samples 2023-26 | Not checked | A lake: v2-live is a river model | None |
| Ireland (EPA, CC BY 4.0) | 1 river bathing water (Halton's River, 20 samples 2022-26); 19 lakes; 6 estuaries | Not checked | No overflow data for Ireland in the site's overflow table | Too few |
| Wessex Water river E. coli (CC BY 4.0) | 4,123 results at 99 points, 2019-25 | Yes: in-season rows were scored in the soil-moisture rivers test, which helped choose production's river rule | | None: production's chance is a v2-live input |
| iWharfe citizen science (UKCEH, OGL) | 308 E. coli at 116 points, 2019-21, ALS lab | No: displayed only (only the site build reads `data/group-samples/`) | Under 3 results a point | Too few a point for the own record or C3 |
| Friends of the Dart, through Clear Rivers (CC BY 4.0) | 1,372 culture results at 37 sites, 2022-26 | No (displayed only) | The page says they are not accredited laboratory results | Left out: a mixed set would test the method as well as the model |
| River Thames Water Quality Testing Group (reuse with attribution) | 1,048 E. coli at 23 sites, 2024-26 | No | No positions, only site names | Not placeable without guessing |
| Surfers Against Sewage Data HQ | 3,555 E. coli at 139 sites, 2023-26 | No | | Conditional permission, not an open licence |

Sources: [RIVER-UNSEEN](RIVER-UNSEEN-PROTOCOL-2026-11.md), [the Wales samples record](WALES-SAMPLE-HISTORY-2026-11.md),
`data/research/sample_history_{ireland,northern_ireland,wales}.v1.json`, [the source inventory](SOURCE-INVENTORY-2026-11.md),
[the group samples inventory](GROUP-SAMPLES-INVENTORY-2026-12.md), [the Wessex check](WESSEX-RIVER-SAMPLES-CHECK-2026-11.md).

## The set, fixed from positions and counts

Every rule was decided before any row was built. Placement ran in a scratch root with the site's own trace
(`stage.place` from RIVER-UNSEEN, unchanged), and wrote `docs/ml-combined/v2-live-unseen/candidates.csv`.

A point is in the set when all of these hold:

1. **Not seen.** It failed RIVER-UNSEEN's rule 1 and has one or more kept summer rows.
2. **On a river.** River mode within 50 m of a network link (RIVER-UNSEEN's rule 2).
3. **The right river.** The link's name appears in the point's label, or the link has no name (its rule 3).
4. **Overflows upstream.** One or more monitored overflows (its rule 4). The fit's 59 archive points all have one.
5. **Away from seen places.** More than 500 m from each of RIVER-UNSEEN's 115 rule-1 points and the 20 river
   bathing waters.

Rows: RIVER-UNSEEN's kept rows (river water, May to September, planned monitoring and planned investigation
purposes; reactive and follow-up samples are out because they select on the outcome), one per point and time.

| Step | Rows | Points |
|---|---|---|
| Kept summer rows at points that failed rule 1 | 14,668 | 616 |
| Not on a river (rule 2) | −4,441 | −171 |
| Wrong river (rule 3) | −2,098 | −100 |
| No monitored overflow upstream (rule 4) | −2,366 | −103 |
| Within 500 m of a seen place | −592 | −16 |
| **The set** | **5,171** | **226** |

- 73 river systems (outlets on the network). 2,302 rows are in a system that also holds a seen place.
- 121 points have 15 or more rows (4,664 rows).
- By year: 2012-22, 1,731 rows; 2023-26, 3,440 rows (1,297 in 2025, 1,321 in 2026 to 15 November).
- By purpose: planned investigation 4,571, monitoring 600.
- By region: South West 2,747, North East 769, North West 626, Southern 320, Midlands 318, Anglian 225, Thames 166.
- Earlier results at the same point, at least 7 days before (the own record's lag): none for 269 rows, 1 to 9 for
  1,527, 10 to 29 for 1,968, 30 or more for 1,407.

**Swimming places.** A point counts as one when it is within 500 m of a listed river swim spot (`spots.csv`, the 49
curated river spots; the designated ones are bathing waters and already seen). Six points, 79 rows: the Wharfe at
Burnsall Bridge (36), at Grassington (20), and above and below Burnsall's works (6 each); the Dove in Dovedale (6);
the Stour at Dedham Bridge (5). They are scored with the rest and reported apart. They decide nothing.

**With few earlier results.** v2-live's own-record figures shrink toward the fit's pooled figures with m = 10. With
n earlier results the point's own mean gets weight n / (n + 10). At n = 0 the model sees only the pooled figures and
`own_n` = 0; at 10, half its own; at 30, three quarters. The fit's 59 archive points also began with n = 0 in 2012,
so the model has seen small counts. 3,764 of the 5,171 rows have fewer than 30 earlier results.

## Candidate, comparator, inputs

- **Candidate:** ml-combined-v2-live as frozen, `data/processed/ml_combined_v2_live.model.json`, SHA-256
  `9e343339…`. Nothing about it changes.
- **Comparator:** production as deployed, `data/processed/ecoli_model.json`, SHA-256 `7daf7c8e…`, rebuilt at lead 0
  on the same rain by `scripts/river_unseen/read.py` `production_deployed`, as v2-live's September scoring did.
  Production never issued a forecast at these points, so there is no issued comparator.
- **Rows:** `scripts/river_unseen/build_rows.py`'s code (rain in the 24 and 48 hours before each sample and the
  lead-0 hindcast exposure), on Open-Meteo `best_match` archive rain. A row whose rain window is incomplete is
  dropped and counted.
- **Own record:** from the point's own kept results at least 7 local days earlier, from 2012 on, as v2's code builds
  it. Results enter the own record as inputs; they are never fitted on.
- **Known differences from live:** archive rain, not the forecast's; lead 0 only; the own record holds archive
  results, where the live build holds EA bathing-water results.

## Conditions, as v2's

- **C1, Brier.** Brier for over 900, v2-live minus production. Passes when the 95% interval is below zero.
- **C2, level matched.** Each model's chances moved by one constant on the logit scale until their mean equals the
  share over 900 in the scored rows; Brier difference as C1. Passes when the interval is below zero.
- **C3, order within a point.** Mean over points with 15 or more scored rows of the Spearman correlation between the
  chance and log10 E. coli, v2-live minus production. Passes when the interval is above zero.
- **Intervals:** 2,000 resamples of river-system seasons with replacement, seed 20261115 (the code v2's read used).
- **Gate:** 300 or more scored rows at 10 or more points after drops, and 10 or more points with 15 or more rows for
  C3. Below the gate, the read reports counts only.
- One read. The script refuses a second.

Reported beside the conditions, deciding nothing: 2012-22 and 2023-26 apart; systems with and without a seen place;
rows by earlier-result band; the six swimming places; each model's mean chance against the share over 900.

## What each outcome allows

Public swimming guidance keeps its full evidence bar. This read is at monitoring points, not bathing waters. v2's own
record says most of its gain was production's average level at monitoring points (−0.103 of −0.186), and summer
levels at monitoring points run above those at bathing waters (RIVER-WINTER-SIZE put the gap at 1.30 on the log-odds
scale). A level gain here does not carry to a swimming place. And v2 failed C3.

- **C3 passes** (whatever C1 and C2 do): v2-live orders days within an unseen place better than production. The
  summer "higher or lower than usual here" word at river spots rests on exactly this kind of evidence (RIVER-UNSEEN's
  order pass at monitoring points; [decided 17 November 2026](RIVER-ORDER-LINE-PROPOSAL-2026-11.md)). The next step
  would be a proposal for Ethan: make that word from v2-live from 1 May 2027, with new cut-points frozen before then.
  The chance shown, the level and the colour stay production's.
- **C1 and C2 pass, C3 fails:** v2-live is better at unseen monitoring points beyond the average level. Nothing a
  swimmer sees changes. The 2027 shadow decides for bathing waters in November 2027.
- **C1 passes, C2 fails:** the gain is the average level at monitoring points, again. Nothing changes.
- **C1 fails:** v2's pass did not carry to new places. The record says so and names where it failed. The shadow still
  runs: it is the only bathing-water test and costs nothing while off.

Whatever the result, the 2027 shadow, its switch, its read date and its gate stay as
[the v2-live record](ML-COMBINED-V2-LIVE-2026-12.md) states them.

## Limits, stated now

- Monitoring points, not swimming places. 88% of rows are planned investigations, placed where pollution is
  suspected.
- 45% of rows share a river system with a seen place, so some days' weather was in the fit at another point.
- Few earlier results at most points, so the own-record part is weak here; a C3 fail could reflect that.
- Over half the rows are from 2025 and 2026, so a few seasons carry the interval.

## Rain to fetch, sized before the run

`python scripts/ml_combined/v2_live_unseen.py cells` (`docs/ml-combined/v2-live-unseen/rain_size.json`): each set
point's cell and its upstream overflows' cells, for each year it has rows.

| Cell-years wanted | Already cached (scratch or main, read-only) | To fetch | Requests (10 cells each) | Weighted calls |
|---|---|---|---|---|
| 795 | 257 | 538 | 60 | about 1,403 |

Open-Meteo archive, `best_match` (no model named), as v2-live's fetch: 3 s between requests, strict (a refused or
failed cell stops the run), into the scratch cache only. Cap: 80 requests. A 429 stops the run.

## Steps

1. `v2_live_unseen.py fetch`: the rain above.
2. `v2_live_unseen.py build`: refuses unless this statement and the script are committed; builds the rows into the
   private folder and prints counts and drops, never a result. (Amendment 1: the v2-live half only.)
3. `v2_live_unseen.py read`: refuses unless both are committed and the model is at its hash; scores once and appends
   to `docs/ml-combined/v2-live-unseen/reads.jsonl`.

Isolation: scratch `DIPCAST_ROOT`, `DIPCAST_STATE` and `DIPCAST_CACHE`; fingerprints of the shared inputs before
(`fingerprint_before.json`, taken before placement) and after.

## Amendment 1, before any row is built: half the set is held back

Written after the statement above was pushed (`0aea111b`) and the rain fetch started, and before any row was built
or any result opened. Ethan is considering a v3 aimed at what v2 misses: telling one day from another at a place
(a target of the day's log count minus the place's usual, river flow and its change at the nearest gauge, and
sunshine over the last one or two days). So the set is split, and only one half is spent on v2-live.

**The rule** (`v2_live_unseen.py split`, from counts only): the set's 73 river systems are taken in the order of
SHA-256 of "ml-combined-v2-live unseen split, 15 December 2026" followed by the system's outlet id. Each goes to the
half with fewer rows so far, a tie to v2-live. Splitting by system, not by year, keeps every row from one river
system on one side, and keeps a place's earlier results out of the other half's read.

| Half | Rows | Points | Points with 15 or more rows | Systems | Rows 2012-22 / 2023-26 | Swimming-place rows |
|---|---|---|---|---|---|---|
| **v2-live, built and read now** | 2,626 | 101 | 62 | 29 | 561 / 2,065 | 0 |
| **Held back, unread** | 2,545 | 125 | 59 | 44 | 1,170 / 1,375 | 79 |

Each half meets the gate (300 rows at 10 points, and 10 points with 15 or more rows).

What changes above:

- **The read uses the v2-live half only.** `build` builds only its points and `read` stops if any held-back row
  was built. The gate, C1, C2, C3, the interval and every outcome are as stated, on that half.
- **The six swimming places are all in the held-back half**, so this read scores none of them. The "reported apart"
  line above has nothing to report.
- **The held-back half** (`docs/ml-combined/v2-live-unseen/split.csv`, its points listed in `split.json`) stays
  unread. Its rain is already in the scratch cache; no row there is built and no result is opened. Any candidate
  read on it is frozen first, under its own statement. Which candidate gets it is Ethan's decision.
- 29 systems is fewer clusters than the whole set, so the v2-live half's intervals are wider than the whole set's
  would have been.

## Result, 15 December 2026: C1 and C2 pass, C3 fails

Read once at 11:34 UTC on commit `b6ffa362`, the v2-live half only (`docs/ml-combined/v2-live-unseen/result.json`,
`reads.jsonl`). Built rows: 2,597 at 101 points in 29 river systems (83 system-seasons); 29 rows dropped for an
incomplete rain window, none for anything else. 52.1% of results were over 900.

| | v2-live | Production | v2-live minus production (95% interval) | |
|---|---|---|---|---|
| C1, Brier | 0.186 | 0.354 | −0.167 (−0.211 to −0.125) | **passes** |
| C2, level matched | 0.184 | 0.271 | −0.087 (−0.118 to −0.063) | **passes** |
| C3, order within a point (62 points) | 0.351 | 0.364 | −0.013 (−0.062 to +0.009) | **fails** |

Mean chance: v2-live 47.6%, production 20.4%, against 52.1% over 900.

**By the map: v2-live is better at unseen monitoring points beyond the average level. Nothing a swimmer sees
changes. The 2027 shadow decides for bathing waters in November 2027.**

What is established: at 101 river monitoring points no model here had seen, v2-live's gain over production holds,
and part of it survives matching both models to the true average level. That is v2's C1 and C2 result again, now
for the version that can run live and on places it never saw. Its order within a place is no better than
production's (the point estimate is slightly below).

Reported, deciding nothing (Brier difference / level-matched difference):

- **By years:** 2012-22, −0.153 / −0.074 (561 rows); 2023-26, −0.171 / −0.090 (2,036 rows).
- **By system:** a system with no seen place, −0.187 / −0.101 (1,756 rows, 76 points); one shared with a seen place,
  −0.126 / −0.055 (841 rows, 25 points). The gain is not carried by systems the fit saw.
- **By earlier results at the point:** none, −0.037 / −0.029 (107 rows); 1 to 9, −0.114 / −0.062 (668); 10 to 29,
  −0.156 / −0.081 (1,088); 30 or more, −0.251 / −0.114 (734). Inferred, not tested: the gain beyond the average
  level grows with the point's own record, so it comes mostly from knowing which places run high, as v2's diagnosis
  found.
- **By region:** better in six of seven. In the North West v2-live was worse (+0.046 Brier; 75 rows at 7 points,
  14.7% over, where v2-live's mean chance was 42%): it read places with few results over 900 too high. Few rows.
- **Swimming places:** none in this half (amendment 1).
- Within-point order by years: v2-live 0.334 and 0.336, production 0.367 and 0.348.

What it means:

- **For the site: nothing changes.** The gain is level and place, at monitoring points, where production reads far
  too low. Whether v2-live's level is right at bathing waters is what the shadow measures; this read cannot say.
- **For v3:** neither model orders days within a place better than about 0.35, and v2-live adds nothing there. That
  is the part a v3 would aim at. The held-back half (2,545 rows at 125 points in 44 systems, 59 points with 15 or
  more rows, the six swimming places among them) is unread and is that test, if Ethan chooses it.
- **The 2027 shadow** is unchanged.

Isolation: `fingerprint_before.json` (taken before placement) and `fingerprint_after.json` are identical. The scratch
state folder is empty. Nothing was written to the main checkout.

## Later, 15 December 2026: the held-back half is spent

Ethan chose ml-combined-v3 for the held-back half ("Yes, build v3"). v3 was frozen and its statement pushed before
any held-back row was built, then read once: C1 and C2 pass, C3 fails again (+0.029, −0.016 to +0.067). The record
is [ML-COMBINED-V3](ML-COMBINED-V3-2026-12.md). Nothing above changes.
