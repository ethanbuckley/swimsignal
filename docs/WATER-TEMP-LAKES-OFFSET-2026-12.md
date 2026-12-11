# Lake water temperature: each lake's own past offset (the lake version of C1)

Written 11 December 2026 against main `b1a6c070`. Register row: 5 / LAKE-TEMP (its "Next": a per-lake own-history
offset for the 15 lakes linked to listed spots, development on seen years now). **This is development evidence on seen
data.** Every May-September lake year from 2000 to 2026 has already been scored for some lake model (#414, #419, #698,
#902), so nothing here is a held-out confirmation. The first clean summer for lakes is May-September 2027.

**The rule is committed and pushed before any 2023-26 residual is computed.** Results go below the line at the end.
Nothing above the line changes after a result is seen; any change is a dated amendment, with both results kept.
Nothing here changes a page, an issued estimate, a frozen window or the 2027 primary evaluation. Offline: no network
request of any kind.

Script: `scripts/water_temp_lake_offsets.py` (stages `freeze`, `score`). Tests: `tests/test_water_temp_lake_offsets.py`.

## Why this, now

- **#931** (open): lake places cannot show water temperature days ahead in winter. At lead 1, 9 in 10 within 2.9 °C,
  upper end 3.3, against a 3.0 bar; perfect air misses too (upper end 3.1), so the miss is the lake estimate's own
  error. Exploratory there: lakes of 1 km² and over read 0.6 °C cold.
- **#902**: summer lakes miss the same 3 °C bar at every lead (upper end 3.4 to 3.5), as development.
- **#698**: the large-lake error is a lake's own offset, not a depth class, and it "changes sign between eras" (deep
  lakes too warm in 2000-11, too cold in 2026).
- **#916** (merged, `docs/WATER-TEMP-SUMMER-2026-12.md`): for rivers, C1 (the live estimate less the EA point's own
  shrunken past error, learned on 2000-22) beat the live estimate on held-out 2023-25 by 0.22 °C of RMSE and cleared
  the 3 °C bar. Its distance check found the offset belongs to the sampling point, not the river reach.

So the question here: **does a lake's own past error, learned on earlier years, make the summer lake estimate better on
later years, enough to clear the 3 °C bar?** And is a lake's offset stable between the two halves of its history?

## Scope: summer only

May to September, the live summer lake route. Winter is not scored here. The cached winter lake readings cover winters
2020-25 only, and W2 was fitted on 2023-25, so a winter offset would be learned on W2's own fitting winters and scored
backwards in time on 2020-22, at the few of the 15 lakes with winter readings. That is named under Next if the summer
result supports the mechanism.

## The rows

#419's lake features file, `swimsignal-private/water-temperature/lake-test/work/features.parquet`, SHA-256
`fe42bd203ed50251909bab23220547843224177eccd6f03171cfd1befb436dc3` (EA determinand 0076 at lake points, May-September,
one row per point and local day). Rows kept as #698 kept them: HadUK air (`hk_ok`) for 2000-25, #419's bridged
Open-Meteo air (`om_ok`, the `_om` columns) for 2026.

**A lake** is #419's water group (`group`): a WFD lake id, else its OS-link or own-water group. Windermere's two basins
stay two lakes, as in `lake_temperature_obs.v1.json` and its spot links.

**The 15 linked lakes** are the lakes with a listed spot in `data/research/lake_temperature_obs.v1.json` (`spots` not
empty). Counted before writing this (row counts only, no temperature read): 13 of them have rows in 2023-26; Crummock
Water and Wast Water have none.

## The live estimate (frozen, not refitted)

`estimate_any`'s summer lake route, unchanged: lakes under 1 km² or of unknown size, the #414 model as a lake
(`lake_model`); 1 km² and over, the lake curve in the 7-day air (`lake_curve`). `src/dipcast/model/water_temp.py`
`29306b88…` and `data/processed/water_temp_model.json` `637674ae…`, checked by #902's `check_frozen`. Fed the row's
air as #698 did (`live_deployed`). Unrounded for the offsets; **scored as shown on the page: rounded to a whole degree,
not below 0**.

## The candidate, L1

- **Offset years:** May-September **2000-2022**, the live model's own training years (as C1).
- **Rule:** for each lake with rows in those years, `offset = Σ(live estimate − reading) / (n + k)` over its n rows.
  The candidate is `live estimate − offset`. A lake with no 2000-22 row keeps the live estimate.
- **k** is fixed by C1's rule, not tuned: within-lake variance over between-lake variance of the 2000-22 residuals,
  from lakes with 10 or more rows (`shrink_k`, as C1, with lakes in place of points). All lakes in the file count
  toward k, not only the 15.
- **Freeze:** the `freeze` stage reads 2000-22 readings only (the script asserts it), writes
  `docs/WATER-TEMP-LAKES-OFFSET-2026-12-offsets.json`, and prints its SHA-256. That file and its hash are committed and
  pushed before `score` runs. `score` refuses if the hash differs.
- **Why per lake, not per EA point:** a swim spot is not an EA point, and #916 found a point's offset does not carry to
  another point on the same river. A lake's offset pools all its points. Whether that carries to another place on the
  same lake is checked below (variant O).

## Score rows and what has been seen

May-September **2023-2026** lake rows: 2023-25 with HadUK air, 2026 with the bridged Open-Meteo air (the route the
site's own input takes). None of them is used to make an offset.

**Seen before:** yes, all of them, for the live route: #414 and #419 scored 2023-25, #419 and #902 scored 2026, and
#698 reported deep lakes in 2026 reading about 1 °C cold. **Not computed before this rule:** any lake's 2023-26 mean
error, and any candidate value. The rule is C1's, copied, so nothing about it was chosen on these rows. That makes the
score development evidence, not confirmation.

## Conditions, written before scoring (C1's, with lakes in place of points)

Error = shown estimate minus reading, °C. G90 = the 90th percentile of the absolute error ("9 in 10 within"). 95%
intervals by #902's two-way cluster bootstrap (lake group and ISO week, drawn independently, a row weighted by the
product of the counts), 2,000 draws, seed 20261211. Gate: 30 lake groups and 300 rows, else "too few to judge".

1. **Better than the live estimate:** RMSE(L1) − RMSE(live) on all 2023-26 lake rows, upper end of the interval
   **−0.05 °C or below**.
2. **Clears the 3 °C bar:** upper end of L1's G90 interval **3.0 °C or less** on all 2023-26 lake rows, **and** on the
   rows at lakes of 1 km² and over (if they pass the gate; if not, that part is "too few" and condition 2 rests on all
   rows, said so).

**L1 passes** when 1 and 2 both hold. Development evidence either way.

**Reported, deciding nothing:**
- the same with intervals on: rows at lakes with an offset; **the 15 linked lakes** (below the gate: intervals shown,
  marked "few"); 2023-25 and 2026 apart; lakes under 1 km², 1 km² and over, unknown size;
- by year and by month (plain statistics);
- each linked lake: rows in 2000-22 and 2023-26, its offset, live and L1 RMSE and bias;
- unrounded RMSE for both arms;
- **variant R (recent):** offsets from 2012-22 only, k recomputed by the same rule on those years. Asks whether a
  shorter memory follows a drifting offset better;
- **variant O (other points):** each row's lake offset computed without its own EA point's 2000-22 rows (lakes with
  only one point drop out of this arm and keep the live estimate). Asks whether a lake's offset carries to another
  place on the lake, which is what a swim spot needs.

### Split-half stability (C1's check, on the offset years only)

On the 2000-22 residuals of lakes with 10 or more rows:
- **(a) alternate rows** (C1's split): each lake's rows in date order, alternately into two halves;
- **(b) earlier and later** (the stability question): each lake's rows in date order, the first half of its rows and
  the second half (an odd row goes to the later half).

For each: the number of lakes, the correlation of the two halves' lake means, and their covariance (the variance of a
lasting lake offset, free of reading noise) as a share of the residual variance. For the linked lakes with 10 or more
rows: each half's mean and whether the sign agrees. Also, for lakes with 10 or more rows in both 2000-22 and 2023-26:
the correlation of the frozen offset with the lake's 2023-26 mean live error.

No threshold decides anything here. Reading, stated now: if (b) correlates well below (a), the offset drifts with time
and an old offset is a weak guide to the next year; if the two are close, the offset is a lasting fact of the lake.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| L1 passes | A per-lake offset is supported as development evidence at lakes with a record. Next: offsets refitted on 2000-26 by the same rule (a new file with its own hash) and frozen before May 2027; judged on May-September 2027 EA lake rows after 31 October 2027, the first clean summer (as register row 5 says). Summer lake days ahead would be re-asked on 2027 with #902's script and L1. No page change before that read without Ethan's decision and wording |
| Passes 1, fails 2 | The offset helps but the 3 °C bar stays out of reach: no days ahead for lakes. L1 is still frozen for the 2027 read as a better "today" figure. Next: a lake input that explains the offsets (surface altitude, measured depth), which needs Ethan |
| Fails 1 | Past lake offsets do not carry forward in time: L1 archived for lakes, reopen with a dated lake input or a lake's own recent readings in season (a different candidate, stated on its own) |
| Too few to judge | Said so, with the rows and lakes that would be needed |

The offset is the same at every lead, so it cannot change how the error grows from lead 0 to lead 4. If L1's lead-0
upper end with this air is above 3.0, its days ahead cannot pass either. If it is at or below 3.0, the days ahead still
need #902's lead rows scored, not run here.

A pass is about the estimate's past error at EA monitoring points. It says nothing of safety or cold-water risk, and it
does not by itself put anything on a page.

## Limits, stated now

- The live model was fitted on 2000-22 rows that include these lakes, so 2000-22 residuals are in-sample and smaller
  than its real error. That shrinks the offsets toward zero (it can only make L1 more cautious).
- The offsets come from HadUK air; 2026 rows use bridged Open-Meteo air. A source shift could add its own offset;
  2023-25 and 2026 are reported apart.
- EA points are not swim spots. A reading is one moment, mostly in the working day.
- 13 linked lakes with score rows, three of them (Windermere's basins, Coniston) holding most rows.

## Caps and isolation

No network request. The features file, `lake_temperature_obs.v1.json`, the model file and `water_temp.py` are read
only and hashed before and after each stage. Scratch `DIPCAST_ROOT` and `DIPCAST_STATE`; working files in this
session's scratchpad; only the offsets file and the summary score JSON are copied into `docs/`.
`src/dipcast/water_temp*` is not edited.

---

## Run log (written before any score)

1. Statement pushed as `9a40d9ab` before the script existed.
2. **Freeze** (11 December 2026, offline): 12,370 rows from May-September 2000-22 at 390 lakes; readings after 2022
   were removed before the live estimate was computed (the script asserts it). **k = 3.75** (within 2.74 °C², between
   0.73, 177 lakes with 10 or more rows), so a lake with 4 rows moves about half of its mean residual, one with 40
   rows 91%. Variant R (2012-22): k = 3.46 (105 lakes). Offsets file
   `docs/WATER-TEMP-LAKES-OFFSET-2026-12-offsets.json`, **SHA-256 `5b2298f3a9d0ec040674511c4cf1b4a7437c489caecc77d9944b5416a198aa36`**,
   written into the script's `OFFSETS_SHA` and pushed with the script and tests before `score`.

3. **Score:** one run, 23:15 UTC, from `5f3baa0c`. The offsets hash matched; the features file, the observations
   export, the model file and `water_temp.py` had the same SHA-256 before and after (the script asserts it, and they
   are in the score file). No request was sent. Output `docs/WATER-TEMP-LAKES-OFFSET-2026-12-score.json`.

## Results

**Development evidence on seen data, all of it.** Error is the shown estimate (whole degrees) minus the EA reading,
°C. G90 = 9 in 10 within. Intervals 95%, two-way (lake group and ISO week).

### L1 fails both conditions

4,309 lake rows, May-September 2023-26, 410 lakes; 55% of rows are at a lake with an offset.

| Rows | Lakes | Live RMSE | Live G90 | L1 RMSE | L1 G90 | L1 − live RMSE |
|---|---|---|---|---|---|---|
| **All (decides)** | 410 | 1.71 [1.57, 1.87] | 2.8 [2.5, 3.1] | 1.70 [1.55, 1.87] | 2.7 [2.5, **3.1**] | **−0.01** [−0.06, **+0.03**] |
| 1 km² and over | 16 | | | | | too few to judge (942 rows) |
| With an offset | 106 | 1.68 | 2.7 [2.3, 3.1] | 1.66 | 2.6 [2.3, 3.1] | −0.02 [−0.12, +0.07] |
| **15 linked lakes** (13 with rows; few) | 13 | 1.81 [1.47, 2.21] | 2.9 [2.3, 3.5] | 1.86 [1.43, 2.34] | 2.9 [2.3, 3.6] | **+0.05** [−0.08, +0.16] |
| 2023-25 (HadUK air) | 306 | 1.65 | 2.7 [2.4, 3.0] | 1.62 | 2.7 [2.4, 2.9] | −0.02 [−0.07, +0.03] |
| 2026 (bridged Open-Meteo air) | 220 | 1.84 | 3.0 [2.4, 3.5] | 1.85 | 3.0 [2.3, 3.6] | +0.01 [−0.08, +0.09] |

- **Condition 1 fails:** the upper end is +0.03, against −0.05 or below.
- **Condition 2 fails:** L1's G90 upper end is 3.1, against 3.0. Lakes of 1 km² and over have 16 groups, under the
  gate, so condition 2 rests on all rows.
- Bias: live −0.16, L1 −0.27. Unrounded RMSE: live 1.69, L1 1.68.
- By year, live then L1 RMSE: 2023 1.73 and 1.68; 2024 1.56 and 1.56; 2025 1.68 and 1.65; 2026 1.84 and 1.85. By
  month the two are within 0.04 °C everywhere; July is the worst month for both (1.90 and 1.89, G90 3.1).
- By size: under 1 km² +0.01 [−0.06, +0.09]; unknown size −0.04 [−0.11, +0.01].

**Variants (named before scoring, deciding nothing):**

| Rows | R (offsets from 2012-22) − live | O (offset from the lake's other points) − live |
|---|---|---|
| All | −0.02 [−0.07, +0.01] | **+0.06 [+0.02, +0.11]** |
| With an offset | −0.05 [−0.13, +0.02] | +0.11 [+0.05, +0.19] |
| 15 linked lakes | −0.03 [−0.12, +0.05] | **+0.19 [+0.05, +0.37]** |

A lake's offset taken from its other sampling points makes the estimate worse, with the interval above zero. A lake
offset does not carry to another place on the same lake, as #916 found for rivers.

**The linked lakes one by one** (2000-22 rows and offset; 2023-26 rows; live then L1 RMSE and bias):

| Lake | Rows 2000-22 | Offset | Rows 2023-26 | Live | L1 |
|---|---|---|---|---|---|
| Windermere (N Basin) | 518 | +0.07 | 204 | 1.70 (−0.71) | 1.70 (−0.75) |
| Windermere (S Basin) | 616 | −0.02 | 195 | 1.76 (−0.53) | 1.76 (−0.53) |
| Coniston Water | 92 | +0.34 | 192 | 2.25 (−1.13) | 2.47 (−1.47) |
| Rutland Water | 322 | +1.01 | 171 | 1.39 (+0.54) | 1.36 (−0.46) |
| Derwent Water | 72 | +0.03 | 79 | 1.34 (−0.36) | 1.34 (−0.37) |
| Frensham Great Pond | 208 | −0.54 | 57 | 1.49 (−0.69) | 1.22 (−0.24) |
| Rydal Water | 8 | −0.86 | 14 | 2.73 (−1.53) | 2.39 (−0.67) |
| Grasmere | 122 | +0.74 | 12 | 2.52 (−1.08) | 2.79 (−1.83) |
| Elter Water | 77 | +0.56 | 11 | 3.41 (−0.76) | 3.76 (−1.76) |
| Brothers Water | 14 | +0.89 | 8 | 1.96 (+1.46) | 1.39 (+0.46) |
| Bassenthwaite Lake | 112 | +0.12 | 4 | 2.40 (−1.83) | 2.78 (−2.08) |
| Loweswater | 154 | −0.52 | 4 | 1.46 (−0.15) | 1.46 (−0.15) |
| Hatch Mere | 53 | +0.23 | 3 | 0.08 (0.00) | 0.64 (−0.33) |
| Crummock Water | 3 | +0.41 | 0 | | |
| Wast Water | 26 | +1.47 | 0 | | |

Most linked lakes read warm in 2000-22 (positive offset) and cold in 2023-26 (negative bias), so subtracting the old
offset pushes them colder still. Windermere's basins, with the most rows, have offsets near zero and are unchanged.

### Is a lake's offset stable between halves of its history?

On the 2000-22 residuals (unrounded), lakes with 10 or more rows:

| Split | Lakes | Correlation of the halves' lake means | Lasting offset variance | Share of residual variance |
|---|---|---|---|---|
| (a) alternate rows (C1's split) | 177 | 0.87 | 0.76 °C² | 24% |
| (b) earlier half and later half | 177 | **0.78** | 0.71 °C² | 22% |

- **Across all lakes, fairly stable:** the earlier and later halves agree at 0.78, a little below the alternate split's
  0.87. And the frozen offset correlates at 0.62 with a lake's mean error in 2023-26 (45 lakes with 10 or more rows in
  both).
- **But small:** a lasting lake offset is 22-24% of the lake residual variance. For river points in 2026 it was 63%
  (#916). Even a perfect lake offset removes little of the error.
- **At the linked lakes, not stable:** in the alternate split 11 of 13 linked lakes with 10 or more rows keep the
  sign of their offset. In the earlier and later halves only 7 of 13 do. Six change sign: Bassenthwaite (+0.53 to
  −0.28), Grasmere (+2.05 to −0.52), Coniston (+0.76 to −0.05), Hatch Mere (+1.06 to −0.54), Windermere North (+0.38
  to −0.25) and Windermere South (+0.33 to −0.36). This is #698's "changes sign between eras" seen inside 2000-22.

### Diagnosis (exploratory: chosen after seeing the tables above, on these seen rows)

Mean residual of the live estimate (unrounded, estimate minus reading, °C) by period:

| Period | All lakes | Rows | Linked lakes | Rows |
|---|---|---|---|---|
| 2000-05 | +0.28 | 3,724 | +0.77 | 787 |
| 2006-11 | +0.02 | 4,283 | −0.15 | 1,022 |
| 2012-16 | +0.03 | 1,937 | +0.10 | 326 |
| 2017-22 | −0.19 | 2,426 | −0.27 | 262 |
| 2023-25 | −0.12 | 2,973 | −0.37 | 687 |
| 2026 | −0.27 | 1,336 | −0.88 | 267 |

The live estimate drifts from too warm to too cold over 26 years, at every lake on average and about three times as
fast at the linked lakes. A whole-history offset carries the early warm years forward. That is why L1 overcorrects
there, and why the recent variant R does slightly better. **Inferred, not tested:** that lakes have warmed faster
than the air model expects, or that EA sampling (place, depth, time of day) changed. Nothing here separates the two.

### What it means

- **Established (development, seen data):** a lake's own 2000-22 offset, shrunk by C1's rule, does not make the summer
  lake estimate better on 2023-26 (−0.01 °C of RMSE, interval −0.06 to +0.03), and the estimate with it still misses
  the 3 °C bar (9 in 10 within 2.7 °C, upper end 3.1). At the 13 linked lakes with rows it is no better (+0.05, interval
  −0.08 to +0.16, few lakes).
- **Established (development):** a lake's offset from its other sampling points is worse than none (+0.06, interval
  +0.02 to +0.11). Offsets belong partly to the sampling point, as at rivers. A swim spot is not the EA point.
- **Established (development):** across 177 lakes the offset is fairly stable between halves (0.78), but it is under a
  quarter of the error, and at the linked lakes it is not stable (6 of 13 change sign).
- **For days ahead:** the offset is the same at every lead. Since L1's lead-0 upper end is 3.1 with this air, its days
  ahead cannot clear 3.0 either. #931's answer for lakes stands, in summer as in winter.
- **For a swimmer:** nothing changes. Lake pages keep today's figure; no days ahead.

### Next

Per the outcome table ("Fails 1"): **L1 is archived for lakes.** Reopen it with a dated lake input or a lake's own
recent readings, each as a new candidate with its own statement.

- **Next deliverable (development, research chat for LAKE-TEMP, by 31 January 2027):** L2, stated before any score:
  the live lake estimate plus a pooled lake drift term (a trend in year fitted on lake residuals), with or without a
  per-lake offset from the last 10 seasons only. Scored forward-chained on seen rows (fit to year Y, score Y+1, for
  2013-26), against live and R. It answers whether the diagnosis above is a usable correction. If one form passes C1's
  two conditions there, it is frozen before May 2027 and judged on May-September 2027 EA lake rows after
  31 October 2027, the first clean summer. Cached data only; no request.
- **Winter offset:** not run. The mechanism failed in summer and the drift would apply there too; #931's next steps
  (a winter candidate for April and large lakes, and the as-issued read about mid-May 2027) stand.
- **Inputs that need Ethan** are unchanged from register row 5: lake surface altitude (HydroLAKES re-download),
  measured depths, March HadUK air, and buoy data once UKCEH reuse terms are confirmed.
