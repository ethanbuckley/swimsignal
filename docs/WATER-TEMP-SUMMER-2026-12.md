# Why the river water temperature estimate missed in summer 2026, and a frozen candidate

Written 11 December 2026 against main `dc95096c`. Register row: the river temperature row ("River temperature model",
issue #492). Follows [WATER-TEMP-DAYS-2026-12.md](WATER-TEMP-DAYS-2026-12.md) (#902), whose summer rivers failed its
3 °C bar at every lead. Nothing here changes #902's protocol, threshold or results, a page, an issued estimate, a
frozen window or the 2027 primary evaluation. Offline: no request was sent.

Part 1 is a diagnosis on rows #902 already scored, so it is **exploratory (development)**. Part 2 states one candidate
and its bar. **Part 2 is committed and pushed before the candidate is scored on any held-out row.** Results go below
the line at the end; nothing above it changes after a result is seen.

Script: `scripts/water_temp_summer_offsets.py` (stages `diagnose`, `freeze`, `score`). Tests:
`tests/test_water_temp_summer_offsets.py`. Diagnosis output: `docs/WATER-TEMP-SUMMER-2026-12-diagnose.json`.

## Part 1. Diagnosis on #902's summer 2026 river rows (seen data, exploratory)

**Rows.** #902's 2,953 summer river rows (459 water groups, 630 EA points), its estimates file at the hash in its build
record (`d530f4ab…`). Every row went by the `river_model` route, so the route explains nothing. Error is the shown
lead-0 estimate minus the EA reading, °C. G90 is the 90th percentile of the absolute error. Plain statistics, no
intervals, unless stated. The diagnosis recomputes the unrounded estimate; rounded, it equals the shown value on 97%
of rows (the shown value used the 06:00 forecast for the rest of the day; the diagnosis uses the latest run).

### What the miss is

**1. The error grows with the 7-day air, and 2026 had far more hot days.** By the bridged 7-day mean air (a7, the
model's main input):

| a7 | rows | bias | RMSE | G90 | within 3 °C |
|---|---|---|---|---|---|
| 12 °C or under | 461 | +0.15 | 1.48 | 2.5 | 96% |
| 12-14 | 337 | −0.11 | 1.50 | 2.4 | 95% |
| 14-16 | 422 | −0.20 | 1.63 | 2.4 | 95% |
| 16-18 | 641 | −0.06 | 1.66 | 2.5 | 95% |
| 18-20 | 509 | +0.22 | 2.09 | 3.2 | 89% |
| 20-22 | 435 | +0.43 | 2.23 | 3.8 | 83% |
| over 22 | 148 | +0.63 | 2.29 | 3.6 | 84% |

At a7 of 18 °C or under the estimate clears the 3 °C bar (G90 2.4 to 2.5). Above 18 it does not (3.2 to 3.8).

- 37% of the 2026 rows had a7 above 18 °C. In the 2000-22 training rows it was 11%; in the 2023-25 test rows (air
  only, no outcome read) 17%.
- July's mean a7 was 19.6 °C. The warmest July in training was 2006 at 19.3; 2023-25 averaged 16.5.
- 14% of 2026 rows sat above the training rows' 99th percentile of a7 (20.7 °C). Training did hold hot rows: 1,473
  above 22 °C, up to 25.7.

By month (May to September): RMSE 1.70, 1.71, **2.22**, 1.89, 1.46; G90 2.8, 2.7, **3.4**, 2.9, 2.2. Split by heat,
the cool rows clear the bar in every month but July (G90 2.3 to 2.5; July's 156 cool rows 3.1, after the heat), and
the hot rows miss it in May to August (3.3 to 4.2).

**2. The same pattern exists in training.** The live model's in-sample error on its own 2000-22 rows also rises with
a7: RMSE 1.39 at 12 °C or under, 1.59 at 16-18, 1.76 at 18-20, 1.95 at 20-22, 2.01 above 22 (G90 2.1 to 3.1). So
hot weather was harder before 2026. 2026 put more of its rows there.

**3. Most of the error is a lasting offset at each EA point, and heat makes it larger.** Each point's 2026 rows were
split alternately into two halves. The two halves' point means correlate at 0.75 (493 points). Their covariance, which
estimates the variance of a lasting point offset free of reading noise, is 2.04 °C² of a total error variance of 3.24
(63%). On hot rows it is 3.03 of 4.50; on cool rows 1.49 of 2.44. The mean bias on hot rows is only +0.36 °C.
- A curve that reads too warm or too cold in heat is not the main story: removing the hot-row bias entirely would take
  RMSE from about 2.15 to 2.12 on those rows (computed from the bias and variance above, not run).
- The offsets were already there before 2026. At the 444 points with 10 or more training rows, a point's mean 2026
  error correlates at 0.71 with its mean in-sample residual in 2000-22. 85% of the 2026 rows are at points with
  training rows.
- In 2000-22, points' offsets in hot rows (a7 over 18) are their cool offsets scaled up: correlation 0.89, slope 1.26,
  spread 1.37 against 0.97 °C (4,946 points with 5 or more of each).
- The largest point means are what one would expect of rivers fed by groundwater, shaded or regulated, read as cool or
  warm by an air-only model: the Test (+1.9 °C, 65 rows, chalk), Tarn Beck (−4.4), Worm Gill (−3.3), the Bain (−2.8),
  the Thames (−1.9, 59 rows). That reading of the causes is **inferred, not tested**: no groundwater, shade or flow
  input was joined. The top 10 water groups hold 26% of the squared error.

**4. Where else the error sits.** Small rivers (under 20 km upstream) RMSE 1.95, G90 3.0; over 1,000 km 1.21. Cells
over 200 m read 1.2 °C cold (269 rows, RMSE 2.42); low cells read slightly warm (under 50 m, +0.37).

### What the miss is not

- **Not the forecast air.** #902 already showed the issued forecast adds at most 0.06 °C.
- **Not the change of air source.** The model was tested on ERA5-Land air; the site feeds it the forecast model's
  latest run. At the 666 summer river rows whose cells have ERA5-Land air in the private cache (`open-meteo-2026`,
  fetched 27 October for the lake test), ERA5-Land gives RMSE 1.88 and the latest run 1.85 (G90 2.83 and 2.91). The
  bridged 7-day air of the two agrees to within 0.25 °C on average in every month (sd about 0.5).
- **Not air outside anything the model saw.** Hot rows did exist in training. The model is not extrapolating into
  empty space; it carries a point-specific heat response it cannot see, and hot weeks enlarge it.
- **Not beaten by carrying a measured value forward.** No continuous sensor reading for 2026 is cached (the sensor
  replay holds 2023-25). Using the EA's own spot readings: the last reading at the same point, 1 to 7 days earlier,
  carried forward, has RMSE 2.33 (G90 3.7) on 510 rows where the live estimate has 1.73 (2.7). At 8 to 14 days 3.08
  against 1.68.
- **Flow (wet or dry spell): not measured.** No 2026 flow or rain for these cells is cached; joining it needs new EA
  or Open-Meteo requests. Left open.

**So, to #902's open question:** the July miss is a heat effect, but not a model running off the end of its training
range. Hot weeks multiply each river's own lasting offset, and summer 2026 had about three times the share of hot
weeks of the training years. A fix should target the offsets.

## Part 2. The candidate (stated before any held-out score)

### C1: the live estimate less the EA point's own past offset

- **Rule.** For an EA monitoring point with May-September rows in 2000-22:
  `offset = Σ(live estimate − reading) / (n + k)` over its n rows, and the candidate is `live estimate − offset`.
  The live estimate is `water_temp_model.json` unchanged (hash `637674ae…`, the one #902 froze), on the model's own
  2000-22 features (HadUK air). A point with no such rows keeps the live estimate.
- **k** is fixed by a rule, not tuned: within-point variance over between-point variance of the residuals, from points
  with 10 or more rows. It came out k = 1.39 (within 1.397 °C², between 1.004, 10,510 points). So a point with 1 row
  moves 42% of its residual, one with 20 rows 94%.
- **Frozen file:** `data/research/water_temp_point_offsets.v1.json`, 15,805 points, SHA-256
  `464e6fd66e7659397d0bd2ee8d1626b29d2c1d3adce62ab66dc0a0cacd74c146`. Fitted on 2000-22 only (the script asserts it).
- **Why this one:** Part 1 says the miss is a lasting per-point offset that heat enlarges. A heat-scaled offset (slope
  1.26) is the natural next step, but it adds a parameter; C1 is the simplest test of the mechanism.
- **What was looked at on 2026 before choosing (disclosed):** an earlier exploratory run applied shrunken offsets with
  k of 0, 5, 10 and 20 and water-group offsets to the 2026 rows. The rule above was then fixed without reference to
  which k did best (they were within 0.03 °C of RMSE of each other; group offsets were worse). 2026 is therefore
  development for C1, never its held-out test.

### Held-out rows

The model test's May-September 2023-25 river test rows (`predictions_primary.parquet`), bridged ERA5-Land air, as that
test's primary input. **Seen before?** These years were scored for the live model in October 2026 (the model test). Nothing about
C1 was fitted, chosen or tuned on them: its offsets stop at 2022, its rule was fixed above, and no 2023-25 residual has
been read in this work (only the share of hot air, an input). The workflow allows reusing them on that condition.
Both arms use the same live model on the same rows; only the offset differs.

Known differences from the site: EA points are not swim spots; ERA5-Land rather than forecast air (Part 1 found the two
equivalent in 2026); unrounded values (the page rounds).

### Conditions, written before scoring

Error = estimate minus reading. 95% intervals by #902's two-way cluster bootstrap (water group and ISO week, drawn
independently), 2,000 draws, seed 20261211. Gate: 30 groups and 300 rows, else "too few to judge".

1. **Better than the live estimate:** RMSE(C1) − RMSE(live) on all held-out river rows, upper end of the interval
   **−0.05 °C or below**.
2. **Clears #902's bar:** the upper end of C1's G90 interval is **3.0 °C or less** on all held-out rows, **and** on the
   held-out rows with a7 above 18 °C (if those pass the gate; if not, this part is "too few" and condition 2 rests on
   all rows, said so).

**C1 passes** when 1 and 2 both hold.

Reported, deciding nothing: the same on the rows with an offset only; by year and month; and **development**: C1 with
the same frozen offsets on #902's 2026 rows at leads 0 to 4 (rounded, as shown), the hot rows, and by month.

### What each outcome leads to

| Outcome | What follows |
|---|---|
| C1 passes, and on the 2026 development rows its lead-1 to lead-4 G90 is 3.0 or less | The record says summer days-ahead could reopen for 2027 with C1 **at river spots that have an EA point with past readings nearby**. The page change is a separate PR with Ethan's wording, and it would log C1 and the live figure side by side (a versioned log, as `water_temp_days_v1`). Summer 2027 is the monitoring read, with #902's rollback rule |
| C1 passes, 2026 development misses 3.0 | The offset is real but not enough for 2026's heat. Next: the heat-scaled offset (slope from 2000-22), stated and scored the same way |
| C1 fails condition 1 | The offsets do not carry across years: archived, with the reopen condition being a dated input that explains them (groundwater share, shade or flow) |
| C1 passes 1, fails 2 | The offset helps but the bar stays out of reach in heat: heat-scaled offset next, as above |

A pass is about the estimate's past error at EA monitoring points. It says nothing of safety or cold-water risk, and
it does not by itself put anything on a page.

### Limits, stated now

- Offsets exist only where the EA has sampled. Of 84 river spots in `spots.csv` and `spots-osm.csv`, 25 have an EA
  point with 2000-22 summer rows within 250 m, 35 within 500 m and 58 within 1 km (straight line, not checked to be
  the same river). A point's offset may not hold a few hundred metres away; that is not measured here.
- One mechanism, one candidate. Flow, groundwater and shade are not joined.

---

## Results

### Run log (11 December 2026)

1. Diagnosis and freeze run offline before the statement; statement, script, tests and the offsets file pushed as
   `bbe16183`.
2. **Score:** one run at 19:32 UTC. No request sent. Input hashes before and after are equal (in the score file):
   features `4e9ca630…`, held-out rows `efd7012c…`, offsets `464e6fd6…`, the 2026 EA pages, ERA5-Land and air caches.
   Output: `docs/WATER-TEMP-SUMMER-2026-12-score.json`.

### Result

**Held out, May-September 2023-25 rivers: C1 passes both conditions.** 66,577 rows, 3,798 water groups; 83% of rows
are at a point with an offset.

| Rows | Live RMSE | Live G90 | C1 RMSE | C1 G90 | C1 − live RMSE | Condition |
|---|---|---|---|---|---|---|
| All | 1.52 [1.45, 1.60] | 2.44 [2.33, 2.56] | **1.30** [1.24, 1.36] | **2.06** [1.97, 2.17] | **−0.22** [−0.25, −0.19] | 1 passes (≤ −0.05); 2 passes (≤ 3.0) |
| a7 over 18 °C | 1.84 [1.72, 1.95] | 2.96 [2.76, 3.17] | **1.52** [1.42, 1.62] | **2.41** [2.22, 2.57] | −0.32 [−0.36, −0.27] | 2 passes (11,485 rows, 2,410 groups) |
| With an offset (reported) | 1.48 | 2.39 | 1.21 | 1.93 | −0.27 [−0.31, −0.23] | |

- By year, live then C1 RMSE: 2023 1.51 and 1.27; 2024 1.43 and 1.23; 2025 1.62 and 1.41. By month C1 is better in
  every month (May 1.54 to 1.41, July 1.55 to 1.29, September 1.33 to 1.18).
- Bias: live +0.27, C1 +0.18 (hot rows +0.55 and +0.48). The offset does not remove the warm lean in heat.
- The live model's RMSE here (1.52) is below the model test's 1.56 because that test used fold models that had never
  seen the water; here the live model, fitted on all 2000-22 waters, predicts both arms.
- Note: in 2023-25 the live estimate's own hot rows were already at the edge of the bar (G90 upper end 3.17).

**Development, #902's summer 2026 rivers (seen; frozen offsets, rounded as shown):**

| Lead | Live RMSE | Live G90 | C1 RMSE | C1 G90 | C1 − live |
|---|---|---|---|---|---|
| 0 | 1.82 | 2.9 [2.5, 3.2] | 1.58 [1.38, 1.80] | 2.5 [2.2, **2.8**] | −0.25 [−0.34, −0.16] |
| 1 | 1.84 | 2.9 [2.5, 3.3] | 1.59 [1.39, 1.82] | 2.5 [2.2, **2.8**] | −0.25 [−0.35, −0.16] |
| 2 | 1.87 | 2.9 [2.6, 3.3] | 1.63 [1.42, 1.89] | 2.5 [2.3, **2.9**] | −0.23 [−0.32, −0.14] |
| 3 | 1.88 | 2.9 [2.6, 3.3] | 1.64 [1.44, 1.88] | 2.6 [2.3, **2.9**] | −0.23 [−0.32, −0.15] |
| 4 | 1.88 | 3.0 [2.6, 3.4] | 1.65 [1.45, 1.88] | 2.6 [2.3, **2.9**] | −0.23 [−0.32, −0.15] |

- Hot 2026 rows (a7 over 18, lead 0, 1,092 rows): live G90 3.5 [3.0, 4.0], C1 2.9 [2.5, 3.3]. In heat C1 is better
  but does not clear the bar on 2026's hot rows alone.
- July, lead 0: live RMSE 2.21 and G90 3.3; C1 1.88 and 2.9. Every month improves.
- The live columns reproduce #902's table at leads 1 to 4. At lead 0 the upper end is 3.2 here against #902's 3.3:
  the diagnosis rebuilt the unrounded estimate, and 3% of rows round differently from the shown value.
- C1 was not compared with carrying today forward (#902's condition B). The offset is the same at every lead, so it
  cannot change the lead-to-lead gaps; not run.

### Read against the statement

**C1 passes.** On 2023-25, which played no part in choosing it, C1 is better than the live estimate by 0.22 °C of RMSE
(interval −0.25 to −0.19) and keeps 9 in 10 readings within 2.1 °C (upper end 2.17), within 2.4 °C on hot rows (upper
end 2.57). On 2026 (development) its lead-1 to lead-4 G90 upper ends are 2.8 to 2.9, so the first row of the outcome
table applies.

### What it means

- **Established (held out, 2023-25):** subtracting an EA point's own shrunken past error, learned on 2000-22, makes the
  summer river estimate at that point better in every year and month, in hot weeks too.
- **Development (2026, seen):** with the same frozen offsets, the days ahead at #902's rows would have cleared its
  3 °C bar at every lead (upper ends 2.8 to 2.9). July's miss shrinks but does not vanish: hot 2026 rows alone still
  reach 3.3 at the upper end.
- **Inferred, not checked:** that a point's offset holds at a swim spot a few hundred metres away, or on the same
  river further off. The test is at the EA points themselves.
- **For a swimmer:** nothing changes yet. A river spot page could, from May 2027, show the next four days in summer
  where an EA point with past readings sits beside the spot. That needs a page PR and Ethan's wording.

### Next

- **Page PR (separate, research may build it; Ethan decides the wording and the distance rule):** C1 at river spots with
  an EA point that has past summer readings within a fixed distance (25 spots within 250 m, 35 within 500 m), for leads
  0 to 4 from May to September, with the live figure logged beside it in `water_temp_days_v1` (a new column or a
  `water_temp_days_v2` table). The offsets for a release should be refitted on 2000-25 by the same rule; that refit is
  a new file with its own hash, and the 2023-25 result above is the evidence for the rule, not for that file.
- **Before that PR, a distance check on seen data:** score each EA point's offset at a different EA point on the same
  water group 250 m to 2 km away (2023-25, development), to set the distance rule on evidence.
- **Monitoring:** summer 2027 EA readings scored by this script's method after 31 March 2028, with #902's rollback rule
  (a lead comes off if its G90 is more than 0.5 °C above the figure shown).
- **Heat-scaled offset** (slope 1.26 from 2000-22) as a second candidate if the 2027 read of hot weeks misses.
- **Lakes:** the same mechanism is the register's next step for the 15 linked lakes (row LAKE-TEMP); not tested here.

## Distance check (11 December 2026, development)

Added after the results above; nothing in them changed. **Development:** the 2023-25 rows are the ones C1 was
scored on, so this is seen data. Script `scripts/water_temp_offset_distance.py`, tests
`tests/test_water_temp_offset_distance.py`, output `docs/WATER-TEMP-SUMMER-2026-12-distance.json`. Offline; offsets
file as frozen (`464e6fd6…`); inputs hashed before and after, unchanged.

**Question.** A swim spot is not an EA point. Does a point's frozen C1 offset help at another EA point on the same water
group some distance away?

**Method.** For each 2023-25 May-September river row, in each straight-line distance band, the nearest other EA point
on the same water group that has an offset (the donor). The candidate is the live estimate less the donor's offset.
Same rows for both arms; #902's two-way bootstrap (water group and ISO week), 2,000 draws. The 0 to 250 m band was
added beside the three asked for. For scale, the row's own offset on the rows that have one.

| Distance to donor | Rows | Groups | Live RMSE | Donor offset RMSE | Donor − live | Own offset − live (same band's rows) |
|---|---|---|---|---|---|---|
| 0 to 250 m | 5,971 | 456 | 1.69 | 1.74 | +0.05 [−0.07, +0.17] | −0.35 [−0.45, −0.25] |
| 250 to 500 m | 6,411 | 452 | 1.55 | 1.55 | +0.00 [−0.08, +0.10] | −0.29 [−0.39, −0.20] |
| 500 m to 1 km | 13,133 | 744 | 1.57 | 1.61 | +0.04 [−0.02, +0.10] | −0.29 [−0.34, −0.23] |
| 1 to 2 km | 22,609 | 1,026 | 1.50 | 1.51 | +0.02 [−0.03, +0.07] | −0.31 [−0.36, −0.26] |

**Result.** The gain does not fall off with distance. It is absent at every distance tested, including under 250 m.
A neighbour's offset is no better than none (every interval spans zero, point estimates 0.00 to +0.05 worse). On the
same rows, each point's own offset gains 0.29 to 0.35 °C.

**What it means.**
- **Established (development):** C1's offset belongs to the sampling point, not to the stretch of river. Two EA points a
  few hundred metres apart on one water group carry unrelated offsets.
- **Inferred, not checked:** that the offset reflects the exact sampling place and habit (a shaded bank, a spring, an
  outfall, a fixed time of day) rather than the river. Nothing here identifies which.

**Proposed rule (not adopted).** No distance rule is supported. An offset could go only to a spot that **is** the EA
sampling point: the spot's position within 50 m of an offset point on the same named river, **and** the point
confirmed as sampled at the spot (for example a bathing water's own sampling point). Of the 84 river spots, 8 have an
offset point within 50 m (8 on the same named river), 13 within 100 m, 23 within 250 m. So at most 8 spots, before the
identity check; the 0 to 250 m band says nearness alone is not enough. Counts use `spots.csv` and `spots-osm.csv`.

**Next, replacing the page step in the record above.** Summer days ahead at most spots cannot come from point offsets.
1. **Identity check of the 8 spots within 50 m** (research, by 31 January 2027): is each EA point the spot's own
   sampling point? If some are, a page PR for those spots only, with Ethan's wording, before May 2027.
2. **A reach-level input** for the other spots: what about a river makes its own offset (groundwater share, shade, a
   reservoir upstream). Next step: test whether offsets in 2000-22 track a public, dated catchment property, stated
   before any join, on seen data first. Which property and its licence are not yet checked.

## Spot identity check (11 December 2026)

Added after the sections above; nothing in them changed. Is the EA point within 50 m of each of these 8 river spots
the spot's own sampling point? Script `scripts/water_temp_offset_spots.py`, offline. What was checked, for each pair:
- the EA point's name, type, sampling purposes, grid reference and years sampled, from the cached EA archive pages
  (`swimsignal-private/water-temperature/ea` and `ea-2026`);
- the spot's pin, name and river (`spots.csv`, `spots-osm.csv`);
- the straight-line distance and the water group in the model test's point table.

**Not checked:** whether a weir, outfall or confluence lies between the pin and the point. That needs a map or
the EA's outfall data, and no such source was opened. At 2 to 40 m it is unlikely but not ruled out. One pair (South
Tyne) is at a gauging station, which usually has a weir: inferred from the name, not seen.

| Spot | EA point | EA name and type | Distance | Years with rows | Offset | Verdict |
|---|---|---|---|---|---|---|
| Wharfe at Cromwheel, Ilkley | NE-49705000 | WHARFE AT CROMWHEEL - ILKLEY BATHING WATER (08901); bathing water | 2 m | 2021-26 (29 training rows, 2021-22) | −1.43 | **Same point**: the bathing water's own sampling point |
| River Ribble at Edisford Bridge | NW-88003439 | RIVER RIBBLE AT EDDISFORD BRIDGE; bathing water | 2 m | 2000-26 | −0.32 | **Same point**: the bathing water's own sampling point |
| River Eden, Armathwaite | NW-88006301 | RIVER EDEN AT ARMATHWAITE; river | 6 m | 2000-17 | +0.23 | **Same place** by name and position. Not sampled since 2017 |
| River Barle, Tarr Steps | SW-70581085 | RIVER BARLE AT TARR STEPS; river | 31 m | 2000-26 | +0.38 | **Same place** by name and position |
| River Fowey, Respryn Bridge, Lanhydrock | SW-81520205 | RIVER FOWEY AT RESPRYN BRIDGE; river | 40 m | 2000-26 | +0.54 | **Same place** by name and position |
| River South Tyne, Featherstone Castle | NE-43200307 | SOUTH TYNE AT FEATHERSTONE GAUGING STATION; river | 33 m | 2012-26 | −0.14 | **Probably the same place**: the names differ (castle, gauging station); a gauging weir is likely there, not seen |
| River Test, Chilbolton Cow Common | SO-G0003926 | RIVER TEST AT WHERWELL; river | 26 m | 2000-15 | +0.99 | **Unclear**: the position matches, the name is the neighbouring village. The Test runs in several channels there (general knowledge, not checked on a map), so the same channel is not established. Not sampled since 2015 |
| River Dart, Dartington Pontoon | SW-70729999 | MISCELLANEOUS DART CATCHMENT; pollution and investigation point | 20 m | 2002-24 (9 training rows) | +0.79 | **Not the spot's point**: a catch-all point whose grid reference is rounded to 100 m (280000, 61300); its rows may come from anywhere in the catchment |

**Result.** 5 spots match by name and position: Wharfe at Ilkley, Ribble at Edisford Bridge, Eden at Armathwaite,
Barle at Tarr Steps and Fowey at Respryn Bridge. Two of them are bathing waters whose EA point is the designated
sampling point. South Tyne at Featherstone is probable. The Test at Chilbolton is unclear and the Dart is not a match.
So C1 could apply at 5 of the 84 river spots, 6 with Featherstone.

**Two weak offsets among the matches.** Ilkley's offset rests on 29 rows from 2021-22. Armathwaite has no reading since
2017, so its offset is at least nine years old. The distance check above shows offsets differ point to point. It does
not show whether one point's offset holds for a decade; the held-out test covered a 1 to 3 year gap.

**What this changes.** Summer days ahead from C1 would reach about 5 spots. Whether that is worth a page change is
Ethan's call (the summer wording and the rule are his). Nothing was built. Most spots need a reach-level input
(see Next above).

## C1 at the spots that are an EA point (11 December 2026)

Added after the sections above; nothing in them changed. Script `scripts/water_temp_c1_spots.py` (stages `settle`,
`export`, `reproduce`), tests `tests/test_water_temp_c1.py`, output `docs/WATER-TEMP-SUMMER-2026-12-c1.json`. Offline:
no request was sent. The cached EA pages (`ea`, `ea-2026`), the OS Open Rivers network pickle (read only, from the main
checkout), the offsets file, both spot lists and the held-out rows were hashed before and after each stage: unchanged.

### Featherstone and Chilbolton settled

Both from the cached EA pages, the committed spot lists and records, and OS Open Rivers.

| | South Tyne, Featherstone Castle | River Test, Chilbolton Cow Common |
|---|---|---|
| EA point | NE-43200307, SOUTH TYNE AT FEATHERSTONE GAUGING STATION | SO-G0003926, RIVER TEST AT WHERWELL |
| Type, status | Freshwater river, open | Freshwater river, **closed** |
| Grid reference | 367206 561066, the same in all 91 cached rows, to the metre (not rounded) | 438945 140131, the same in all 265 rows, to the metre |
| Rows cached | 2012-26, 2 to 10 a year | 2000-15, 5 to 27 a year; none since 22 September 2015 |
| Straight line to the pin | 33 m | 26 m |
| OS Open Rivers | Pin (0 m) and point (22 m) both nearest the same South Tyne link; along it the point is 25 m downstream of the pin | Pin (9 m) and point (14 m) both nearest the same River Test link; along it 13 m apart |
| What joins nearby | Hartley Burn 129 m upstream of the pin, Glencune Burn 305 m downstream. Nothing between pin and point | An unnamed channel rejoins 109 m downstream; the Test's channels meet 668 m upstream. Nothing between pin and point |
| Other channels | None within 150 m but the links meeting at the Hartley Burn confluence (127 m) | One mapped side channel, 90 m from the pin and 88 m from the point |
| Other EA points within 1 km | NE-RSN0223 "D/S Featherstone Castle", 339 m, 10 rows in 2023-24 and no offset; Hartley Burn at Burnfoot, 612 m | None |
| Verdict | **Same place.** The point is the gauging station; the spot's record ([SPOT-ADDITIONS-ENGLAND-2026-11-10.md](SPOT-ADDITIONS-ENGLAND-2026-11-10.md)) names a weir about 40 m from the pin, and the spot takes its name from the castle 215 m away | **Same place, on the same mapped channel.** The name is a neighbouring village. Old: the offset rests on 2000-15 |

**Not checked.** Channels too small for OS Open Rivers, which leaves out minor carriers; at Chilbolton such a channel
between pin and point is not ruled out. Which side of the Featherstone weir each lies on (with nothing joining over
25 m, a weir is not expected to change the temperature: inferred, not measured). The Featherstone gauging point and the
point 339 m downstream were never sampled on the same day, so they cannot be compared.

**Result.** C1 can apply at **7** of the 84 river spots: Wharfe at Ilkley, Ribble at Edisford Bridge, Eden at
Armathwaite, Barle at Tarr Steps, Fowey at Respryn Bridge, South Tyne at Featherstone, Test at Chilbolton. Dartington
stays out. Two offsets are old: Armathwaite's (no reading since 2017) and Chilbolton's (none since 2015). The held-out
test covered a gap of 1 to 3 years, not 10.

### The frozen offsets reproduce #916, and the matched points' own held-out rows

`reproduce` rebuilt #916's held-out result from the committed offsets file: 66,577 rows, 3,798 water groups, RMSE 1.518
for the live estimate and 1.301 for C1 (1.52 and 1.30 in the record). The test does the same where the private rows exist.

Four of the seven points have held-out 2023-25 rows (development detail: split per point after the result, a few dozen
rows each, no intervals):

| Spot | Rows | Live RMSE | C1 RMSE | Live bias | C1 bias |
|---|---|---|---|---|---|
| Wharfe at Ilkley | 63 | 2.38 | 1.60 | −1.80 | −0.37 |
| Ribble at Edisford Bridge | 45 | 2.12 | 1.92 | −1.41 | −1.09 |
| Fowey at Respryn Bridge | 15 | 1.00 | 0.89 | +0.46 | −0.08 |
| South Tyne at Featherstone | 28 | 1.45 | 1.45 | −0.04 | +0.10 |

Tarr Steps, Armathwaite and Chilbolton have none. Featherstone's offset is small (−0.14 °C), so C1 barely moves it.

### Built, switched off

- **Data.** `data/processed/water_temp_c1_spots.v1.json`: the 7 spots, each with its EA point, that point's offset
  copied unchanged from the frozen file (`464e6fd6…`) and why it matches; Dartington listed as not matched. The build
  refuses a file whose `offsets_sha256` is not the frozen one.
- **Code.** `src/dipcast/water_temp_c1.py`, called from `build_site.attach_water_temperature_estimate`. It changes
  today's river estimate on the route #916 tested (`river_model`, May to September) at those 7 spots only: the figure
  becomes `round(max(0, live unrounded estimate − offset))`. Lakes, October to April, the days ahead and every other spot
  are untouched. `water_temp.py` is not edited, because its hash gates the days ahead; the unrounded estimate is rebuilt
  from its own functions, and C1 applies only when the rebuilt figure rounds to the live one (45 cases tested).
- **The switch.** `DIPCAST_WATER_TEMP_C1=1` (`config.WATER_TEMP_C1`), off by default. The site workflow does not pass it:
  turning it on needs one line in `.github/workflows/site.yml` and the repository variable. Both are Ethan's.
- **With it on.** The estimate keeps its fields and words and adds `c1` (point, offset, live figure). The health entry
  counts `c1.applied`. The state log `water_temp_estimates.parquet` gains `c1_live_temp_c` and `c1_offset_c`, so a
  monitoring read can score both figures. The page reads `temp_c` alone, so it shows the C1 figure with the same words.
- **Tests.** Off: the build step's spots and health, as JSON, equal main's (`90c176ad`) on fixed inputs; run beside main's
  build step on 14 July, 3 August, 10 November and 2 May, identical; the log keeps its old columns, and nothing in
  `water_temp_c1` is called. On: Ilkley's figure on a 16 °C July month moves from 16 to 17 by its offset, a river that is
  not an EA point and a lake are unchanged, and November is unchanged. The file's offsets equal the frozen file's.
- **Not verified.** A full site build with the switch on (no forecast request was made in this work), and the page with it
  on at a phone width. Only the number changes, not the words.

### Ilkley's water temperature line on a July day, for Ethan

Today's line at a river place reads "About N °C" with "An estimate, typically within 2 °C." (`preview/model.js`,
`waterTemp`; **already decided**, #492). C1 changes the number and not the words. Ilkley's offset is −1.43 °C: the live
estimate has read cold there, so C1 adds 1.4 °C and the figure goes up by 1 or 2.

On 2 July 2025 (a held-out row, 7-day air 16.8 °C):

- **Switch off:** Water, "About 16 °C". "An estimate, typically within 2 °C."
- **Switch on:** Water, "About 17 °C". "An estimate, typically within 2 °C."
- The EA measured 17.6 °C at the bathing water's sampling point that day.

Over Ilkley's 14 July readings in 2023-25 (held out), the shown figure averaged 1.4 °C below the reading with the switch
off and 0.1 °C below with it on. It was within 2 °C on 11 of 14 days off and 12 of 14 on. C1 was closer on 10 days, the
live figure on 3, and 1 was a tie. On 12 July 2025 both missed by more than 4 °C (reading 22.3 °C, shown 17 off and 18
on). Ilkley's offset rests on 29 rows from 2021-22.

"Typically within 2 °C" stays true with C1: held out, 9 in 10 within 2.06 °C at all points (upper end 2.17) and 1.93 at
points with an offset. No new words are proposed.

### Next

- **Ethan:** whether to switch C1 on for summer 2027 (variable and the site.yml line). Nothing differs until then.
- **Age check, by 31 January 2027 (development, research):** offsets refitted on 2000-12 only, by the same rule, scored
  on the 2023-25 held-out rows against the 2000-22 offsets on the same rows. If a decade-old offset keeps most of its
  gain, Armathwaite and Chilbolton stay; if not, they come out of the spots file before May 2027.
- **Refit for release (optional, research):** the same rule on 2000-25 would give Ilkley 63 more rows than its 29. That is
  a new file with its own hash; the 2023-25 result is evidence for the rule, not for that file.
- **Monitoring:** summer 2027 EA readings at the 5 points still sampled, scored after 31 March 2028 with the logged live
  and C1 figures, and #902's rollback rule. Armathwaite and Chilbolton cannot be monitored while the EA does not sample them.
- **Summer days ahead** at these spots stay off: `water_temp_ahead.py` shows October to December only. Reopening them
  with C1 is a separate change under #902's gate.

## Offset age check (11 December 2026, development)

Added after the sections above; nothing in them changed. Two of the river spots that are an EA point have old offsets
(PR #929 settles Chilbolton as the same place): the Eden at Armathwaite (NW-88006301, 75 rows from 2000-17, 63 of them
in 2000-12) and the Test at Chilbolton (SO-G0003926, 257 rows from 2000-15, 191 in 2000-12). In summer 2027 their
offsets would be 10 and 12 years old. C1's held-out test mostly covered gaps of 1 to 3 years. Does an offset that old
still help? Script `scripts/water_temp_offset_age.py`, tests `tests/test_water_temp_offset_age.py`, output
`docs/WATER-TEMP-SUMMER-2026-12-age.json`. Offline; inputs hashed before and after.

**Development, not held out.** The 2023-25 rows are the ones C1 was scored on, with its 2000-22 offsets. The 2000-12
offsets are new, but the rows are seen. Before this rule was written, rows were counted by gap (no error read): 41,834
of the 66,577 held-out rows, at 3,745 points, have a 2000-12 row at their point.

### Rule (committed before scoring)

- **Offsets.** O22 is C1's frozen file (`464e6fd6…`), unchanged. O12 is the same rule on the same residuals (the live
  model `637674ae…` on its own 2000-22 HadUK features), kept to the rows from 2000-12, with C1's k = 1.3919 taken from
  the frozen file, not estimated again. O12 is not a release candidate and is not written to `data/`. Both come from
  one live model fitted on 2000-22, so O12's residuals come from a model that also saw 2013-22: this checks the age of
  the offset, not of the model.
- **Rows.** The May-September 2023-25 river rows C1 was scored on (`predictions_primary.parquet`, bridged ERA5-Land
  air), at points with at least one 2000-12 row, so that both offsets exist. Unrounded estimates.
- **Gap.** For a row: the scored year less the last year of the point's rows that the offset was fitted on. O12's gaps
  run from 11 to 25 years, in bands 11-13, 14-16 and 17-25. O22's gaps, on every held-out row whose point has an O22
  offset, in bands 1-3, 4-6, 7-10 and 11-25.
- **Metric.** RMSE difference, by #902's two-way cluster bootstrap (water group and ISO week, drawn independently),
  2,000 draws, seed 20261211. Gate: 30 groups and 300 rows, else "too few to judge".
- **Still helps.** An offset still helps in a gap band when RMSE(O12) − RMSE(live) on that band's rows has its upper end
  at **−0.05 °C or below** (C1's condition 1 margin). The decision band is O12's **11 to 13 years**.
- **Age limit.** The top of the oldest band that still helps, counting up from 11-13 and stopping at the first band that
  does not (or is too few): 13, 16 or 25 years. An offset younger than 11 years is taken to help when 11-13 does
  (inferred from O22's gain at 1-3 years, not tested at 4 to 10 years except in O22's reported bands).
- **Reported, deciding nothing.** O12 − O22 on the same rows (what the age costs), and the share of O22's gain O12
  keeps. O22 by its own gap band. An equal-rows contrast: O_recent, each point's offset from its latest n rows in
  2000-22, where n is its count of 2000-12 rows, so that O12 and O_recent differ in age but not in rows. By point, at
  points with 5 or more held-out rows: the share whose mean squared error each offset lowers. The two spots' own mean
  residuals in 2000-12 and in their later years (in-sample; one point each).

### What each outcome leads to

| Outcome | What follows |
|---|---|
| O12 still helps at 11-13 years | Armathwaite and Chilbolton stay among the spots C1 can apply to, each while its offset's age is within the age limit (Armathwaite is 10 in 2027, Chilbolton 12, one more each summer). The C1 spots file records the last sampled year so the limit can be applied |
| O12 does not still help at 11-13 years | Both come off the C1 spot list and keep the live estimate: C1 would apply at 5 spots. Either returns if the EA samples it again and a fresh offset is fitted |
| Too few to judge | No change; C1 stays switched off (#929) and the two stay listed with this check open |

A result says how an EA point's offset ages at EA points. It says nothing of safety or cold-water risk and puts
nothing on a page.

### Age check results

**Run log.** One run at 23:14 UTC on 11 December 2026, after the rule above was pushed as `673f5254`. No request sent.
Input hashes before and after are equal (in the output file) and match C1's score record: features `4e9ca630…`,
held-out rows `efd7012c…`, offsets `464e6fd6…`. The script first rebuilt C1's frozen offsets from the residuals (equal
to 4 decimal places), so O12 differs from O22 only in the years kept. O12 covers 12,353 points.

**Main comparison** (development). Rows at points with a 2000-12 row; RMSE in °C; intervals 95%, two-way.

| O12's gap | Rows | Groups | Points | Live | O12 | O22 | O12 − live | O22 − live | O12 − O22 | O12 keeps of O22's gain |
|---|---|---|---|---|---|---|---|---|---|---|
| All | 41,834 | 2,217 | 3,745 | 1.43 | 1.24 | 1.18 | −0.20 [−0.23, −0.16] | −0.25 [−0.29, −0.22] | +0.05 [+0.04, +0.07] | 79% |
| **11-13 years** (decision) | 29,452 | 1,549 | 2,526 | 1.42 | 1.22 | 1.17 | **−0.21 [−0.25, −0.17]** | −0.26 [−0.29, −0.22] | +0.05 [+0.04, +0.06] | 81% |
| 14-16 years | 6,066 | 619 | 722 | 1.44 | 1.30 | 1.24 | −0.14 [−0.21, −0.07] | −0.20 [−0.27, −0.14] | +0.06 [+0.04, +0.08] | 71% |
| 17-25 years | 6,316 | 613 | 727 | 1.48 | 1.26 | 1.18 | −0.22 [−0.31, −0.15] | −0.29 [−0.38, −0.22] | +0.07 [+0.05, +0.10] | 76% |

- 9 in 10 within (point values, no interval), 11-13 years: live 2.30 °C, O12 1.96, O22 1.88.
- **Equal rows.** O_recent (each point's latest n rows, n as for O12) has RMSE 1.18 on all these rows, O_recent − live
  −0.26 [−0.29, −0.22], about the same as O22. O12 − O_recent is +0.06 [+0.05, +0.08]. With the row count held equal,
  the older rows cost the same 0.05 to 0.06 °C, so what O12 loses against O22 is age, not fewer rows.
- **By point** (3,103 points with 5 or more rows): O12 lowers the point's error at 63% of them, O22 at 66%. Median
  change in a point's RMSE: −0.07 °C for O12, −0.09 for O22.

**Gain by gap.** O22 on every held-out row whose point has an offset, by the gap since the point's last 2000-22 row.
The longer gaps are points the EA stopped sampling and later sampled again, a different set from the 1-3 year rows.

| O22's gap | Rows | Groups | Points | Live | O22 | O22 − live |
|---|---|---|---|---|---|---|
| 1-3 years | 39,777 | 1,896 | 3,218 | 1.49 | 1.21 | −0.28 [−0.32, −0.24] |
| 4-6 | 10,598 | 1,180 | 1,634 | 1.45 | 1.20 | −0.25 [−0.30, −0.20] |
| 7-10 | 3,600 | 518 | 606 | 1.49 | 1.25 | −0.24 [−0.33, −0.16] |
| 11-25 | 1,576 | 240 | 286 | 1.68 | 1.40 | −0.28 [−0.44, −0.13] |

By single year (point values in the output file), O22's gain is −0.24 to −0.29 °C at every gap from 1 to 9 years, and
O12's is −0.13 to −0.27 at every gap from 11 to 21 years. Gaps past 21 rest on fewer than 140 rows each and swing both
ways. Across points the gain shows no steady fall with the gap. The like-for-like figure is the same-rows one: about
ten more years of age costs about 0.05 °C of the 0.25 °C gain.

**Read against the rule.** O12 still helps at 11-13 years (upper end −0.17, margin −0.05), at 14-16 (−0.07) and at
17-25 (−0.15). Age limit: **25 years**.

**Armathwaite and Chilbolton.** Neither point has a 2023-25 row, so neither was scored itself. Their own residuals
(in-sample: the live model saw these rows):

| Spot | EA point | Rows (2000-12) | Last sampled | Age in 2027 | O22 | O12 | Mean residual 2000-12 | After 2012 |
|---|---|---|---|---|---|---|---|---|
| Eden at Armathwaite | NW-88006301 | 75 (63) | 2017 | 10 | +0.23 | +0.19 | +0.20 | +0.44 (12 rows) |
| Test at Chilbolton | SO-G0003926 | 257 (191) | 2015 | 12 | +0.99 | +1.04 | +1.05 | +0.85 (66 rows) |

By the outcome table, **both stay among the spots C1 can apply to**, up to the 25-year limit (Chilbolton to 2040,
Armathwaite to 2042). Chilbolton's age in 2027 is inside the decision band. Armathwaite's 10 years is below the tested
range and is taken to help, as the rule says (inferred). Each point's own offset kept its sign and rough size across its
sampled years. Armathwaite's offset is small: it moves the unrounded figure by 0.23 °C, so the shown whole number
changes only on some days.

### What the age check means

- **Established (development, seen rows):** an EA point's offset fitted on rows that ended 11 to 25 years earlier still
  lowers the summer river error at that point, by 0.14 to 0.22 °C of RMSE by band. It keeps about four fifths of a
  2000-22 offset's gain. Ten more years of age cost about 0.05 °C, the same at equal row counts.
- **Inferred, not checked:** that Armathwaite's and Chilbolton's own offsets age like the average point. O12 helps at
  63% of points, not all. No reading since 2017 and 2015 exists to check them. A river that changed at the point (a new
  weir, an abstraction, tree cover cut or grown) would break its offset; no such change was looked for.
- **For a swimmer:** nothing changes. C1 stays switched off (#929); Ethan decides whether to turn it on.

### Next after the age check

- The C1 spots file (#929) could carry each point's last sampled year, so the 25-year limit is applied in code. It
  binds only from 2040. Research may add it in #929 or after it merges.
- Armathwaite and Chilbolton cannot be monitored the way C1's other spots are: the EA no longer samples them. Their
  evidence is this check, and a fresh offset if the EA samples either again.
- Monitoring of the other 5 spots as stated in C1's Next: summer 2027 EA readings scored after 31 March 2028.
