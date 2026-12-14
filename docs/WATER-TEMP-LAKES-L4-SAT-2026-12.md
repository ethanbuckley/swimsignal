# Lake water temperature L4-sat: the estimate corrected by the newest satellite reading

Written 14 December 2026 against main `70c83524`. Ethan approved building it now ("Yes, start those three", relayed
by the overnight session), rather than waiting for #964's 31 January date. Register rows: 5 / LAKE-TEMP-DRIFT-LAG
(#959) and 5 / LAKE-SAT-TEMP (#964).

**This statement is committed and pushed before the script exists, before any new image is read and before any score
is computed.** Results go below the line at the end. Nothing above the line changes after a result is seen; any
change is a dated amendment, with both results kept. Nothing here changes a page, an issued estimate, a frozen window
or the 2027 primary evaluation. **This is development evidence on seen data**: every lake season 2013-26 has already
been scored for some lake model (#419, #698, #902, #936, #959), and #964 looked at the same-day satellite gaps on
92 lake-days. The first clean summer is May-September 2027.

Script: `scripts/water_temp_lake_l4_sat.py`. Tests: `tests/test_water_temp_lake_l4_sat.py`. It reuses #959's rows,
air and scoring (`scripts/water_temp_lake_drift_lag.py`) and #964's reader and request rules
(`scripts/lake_satellite_temp.py`).

## Why this

#964 found, exploratory and chosen after looking, that on the day of a clear image the satellite's gap to the EA
sample and the live estimate's gap are unrelated (correlation 0.0), and that their plain mean was typically 1.34 °C
out against the estimate's 2.00. A reading is not in the catalogue on its own day: the measured delay is a median 10
to 12 days (#964). L4-sat asks whether the newest reading **actually available on the day**, carried forward and
shrunk with its age, makes today's lake estimate better.

## The rule

For a row at EA point `p`, on day `d`, at a lake with a WFD outline:

1. **The reading.** The lake's satellite readings as #964 defines them (median of clear water pixels at least 100 m
   inside the outline; at least 10 pixels and half the shrunk outline), taken in the same year from 1 May on (the
   30-day air the estimate needs starts 1 April). A reading taken on day `a` is **available from `a + 12`**: 12 days is
   the measured median delay rounded up. The history has no true publication date (Collection 2 was reprocessed in
   2020-21), so a fixed delay is the only honest choice.
2. **Applies** when a reading is available on `d` and is at most **60 days** old (`d − a ≤ 60`); the newest such
   reading is used. Otherwise L4-sat is the live estimate.
3. **The offset** is `x = s − live_p(a)`: the satellite reading minus the live estimate at the same point on the
   reading's day, rebuilt from the same cached air the live route uses (checked: the cached `a1`, `a7` and `a30` of
   every scored row rebuild exactly, largest difference 0.0).
4. **The estimate:** `L4 = live_p(d) + e·(w·x + c)`, with `e = exp(−(d − a)/τ)`.
5. **Fitted on earlier seasons only.** For season `Y`, `τ` and `w` are chosen on a grid (`τ` in 10, 20, 30, 45, 60,
   90 days or no decay; `w` in 0, 0.1, ..., 1.0) and `c` by least squares given them, to minimise the squared error
   against the EA temperature on the applying rows of seasons before `Y`. With fewer than **100** such training rows,
   there is no fit and L4-sat is the live estimate for all of `Y`.

`c` takes up the satellite's skin bias (#964: about +0.9 °C in summer) and any bias of the correction itself; `w`
says how much of the gap to trust; `τ` how fast it fades.

## Rows, years and what the data supports

#959's rows: 8,167 EA lake rows, May to September 2013-26, with the live route's estimate (`load_rows`). Landsat 8's
first science scenes are from April 2013 and Landsat 9's from late 2021, so **2013 is the first year with any
reading** and only 2015 on can be scored with two earlier seasons to fit on. 4,132 of the rows (150 lakes) are at a
lake whose outline keeps pixels after the 100 m shrink; the rest can never have a reading and stay live.

- **Scored:** each season 2015-26 from fits on the seasons before it.
- **Judged on the rows where L4-sat applies.** Only those rows would change on a page; a lake with no recent clear
  image keeps today's estimate. #959 judged all rows because its arms applied to most of them; here that would
  dilute a change made on a minority of rows. All rows are reported too.

## Conditions, fixed now

The two-way cluster bootstrap of #902, #936 and #959 (lake group × ISO week), 2,000 draws, seed 20261214, 95%
intervals, shown whole degrees.

- **Gate:** at least 300 applying rows at 30 lakes. Below it: "too few to judge".
- **Condition 1:** RMSE(L4-sat) − RMSE(live) on the applying rows, upper end **≤ −0.05 °C**.
- **Condition 2:** 9 in 10 within X °C, upper end of X **≤ 3.0 °C**, on the applying rows and on the applying rows at
  lakes of 1 km² and over (when those pass the gate).
- **Condition 3 (guard):** on the applying rows of 2023-26 (out of sample for the live model) the RMSE difference's
  interval is not wholly above 0.
- **Linked lakes** (the 15 WFD lake bodies linked to listed places in `lake_temperature_obs.v1.json`) reported
  apart, without a gate.

Reported whatever the verdict: the same with the delay at **27 days** (the slowest 9 in 10 of #964's measured delays)
and the fits each season (`τ`, `w`, `c`, training rows). Exploratory, labelled so: by age of the reading, by lake
size, by year.

**If it passes:**
1. Freeze the rule with `τ`, `w` and `c` fitted on 2013-26, write the frozen file and its hash, and state the
   prospective May-September 2027 judgement (the same conditions on 2027's EA rows) before May 2027.
2. Days ahead: carry the same correction to each lead with #902's 2026 issued forecasts, and judge each lead as #959
   did (9 in 10 upper end ≤ 3.0; RMSE minus own persistence upper end ≤ +0.10).
3. Propose how it would show on lake pages, read against `docs/DESIGN.md`, and build it behind a switch that is off by
   default, with the lake places that cannot show it named.

**If it fails:** record it, and name the next deliverable the evidence supports.

## Size, before any download

The scene catalogue is #964's search of 14 December (7,939 scenes, May to September 2013-26), reused: no new search.
The 682 lake-scenes #964 read are reused.

- **New reads:** every scene from 1 May to 12 days before the season's last EA row, at the 578 lake-seasons with an
  EA row, whose footprint holds the whole outline and whose cloud cover is under 100%: **11,126 lake-scenes in 2,070
  scenes.**
- **Cost, scaled from #964's measured run** (1,318 requests and 25 MB for 682 lake-scenes, 102 of them clear): one
  quality-file header per scene, about one quality tile read per lake-scene, and for the roughly 15% that are clear a
  temperature header and tile read. About **16,000 requests and 330 MB**; at #964's pace (8 reads at a time, no pause
  on the file store) **under 5 minutes**.
- **Caps** (own ledger, the URL without its token): **25,000 requests and 600 MB a run; 40,000 requests and 1 GB over
  all runs.** The hosts, stop rules and token handling are #964's `Net` and `Token`, unchanged.

## Run log

1. 14 December: statement written and pushed before the script. The sizing above was computed offline from #964's
   catalogue and readings (no request).
