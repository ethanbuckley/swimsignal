# The inputs behind each logged spill chance

From the build that includes `src/dipcast/input_log.py`, the state folder keeps what the spill model was given, so a
logged chance can be worked out again. Before it, the forecast log kept the chance, the model stamp and the target
day's rain total, but not the rain of the days before, the busiest 1, 3 and 6 hours or the overflow's three facts.

Only the site build writes it: it starts holding before the spots are forecast and writes straight after.

## Files

| File | One row for | Values |
|---|---|---|
| `inputs-rain-YYYY-MM.parquet` | a rain cell, a local day and a member (-1 the single forecast, 0 up the ensemble) | the ten rain features |
| `inputs-sites-YYYY-MM.parquet` | an overflow | its rain cell, `log_lta_spills`, `log_spill_hours`, `edm_pct` |

A row is added only when its values change. The rows in force for a forecast are, for each key, the latest with
`seen_at` at or before the forecast's `issued_at` (`input_log.lookup`).

## Rebuilding one chance

1. Join the overflow's site row to the rain row for its cell and the target day.
2. Add `doy_sin` and `doy_cos` from the day.
3. Run the spill model at the stamp's `spill` hash, with the offsets named by `own=`. This gives `p_raw`.
4. Apply the calibration map (`cal=`). Where `status=` is in the stamp and `status_known` is true, run the lead's
   live-status candidate with the three logged status values instead. At the leads `head=` names, take the mean of
   `p_cal_members`.
5. Scottish Water's rows (ids beginning `CSO`) take Scotland's own map (`scotland_trial.apply_map`) on the raw chance in
   place of the `cal=` map, for the single forecast and for each member.

The first live build with the inputs (1 January 2027, 72e37d9) was rebuilt this way: 13,240 of 13,240 chances were identical.

`tests/test_input_log.py` checks step 3 gives the same number to the last digit.

## Not covered

- The E. coli figure: its 24-hour rain at the spot and the soil moisture are still not kept.
- The river network and the overflow table, which set each overflow's weight and travel time. The log already keeps
  both numbers on each row.
- Shadow models' inputs.

## Size and cost

No request, no page and no change to any forecast. In a dry run of the 126 spots with made-up rain, holding and
writing took about 1 second, and writing onto a 31 MB month file took 0.8 seconds. A new weather fetch in which every
value changed added 117 KB. At 12 such fetches a day that is about 40 MB a month, an upper bound because past days
rarely change. Nothing more is written once the two sets pass 300 MB, and the build then warns.
