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

## Results

(Written after the score.)
