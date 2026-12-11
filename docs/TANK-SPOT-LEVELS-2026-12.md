# TANK-SPOTS: does the dry-summer over-expectation at storm tanks push river spots too high?

Statement written 11 December 2026 against main `a1df29be`, **before any E. coli result was joined to a rebuilt
level**. It follows [TANK-SPILL-VARIANT-2026-12.md](TANK-SPILL-VARIANT-2026-12.md) (#887), which found that in dry
seasons the spill model expects far more spill days at storm tanks at treatment works than they record. Register row
**LEDGER**. Route: bounded exploration. Nothing here changes a forecast, an issued prediction, a frozen window, a page
or what a swimmer is told.

## Question

The level a river spot shows comes from its risk score: every upstream overflow's daily spill chance, weighted and
shifted by travel time, combined (`transport.combine_daily`), then cut at 15, 40 and 70 (`risk_label`). If the tanks'
chances are too high in a dry summer, the spots below them may show levels that are too high. Two questions:

1. **How much is at stake?** If each tank's 2025 chance had matched its own recorded 2025 rate, what share of Thames and
   Wessex river spot-days would have shown a different level, and in which direction?
2. **Would it order samples better?** At the bench's Thames and Wessex river bathing waters, does the rescaled risk put
   the EA's 2025 samples in a better order than production's risk?

## What this read can and cannot be

- **Bench split.** The bench's 2025 samples are in its **seen** part (`docs/BACKTEST-BENCH-2026-11.md`: seen
  2023-26, used by `bench.py dev`; held out 2012-22). Production's E. coli models were fitted on them.
- **2025 tank rates were seen.** The tank shortfall was found in 2025 (`OVERFLOW-LEDGER-GAP-2026-11.md`), and tank-v1
  and tank-v0 were fitted on 2024-25 (#887).
- **So every 2025 figure here is development evidence.** It cannot confirm anything.
- **H is a hindsight bound, not a candidate.** It scales each tank by its recorded rate in the same season it scores.
  No forecast could have known that rate. It measures the most that fixing tank chances could have moved, in this
  season, if the fix had been perfect on the season total. It is not a model to ship.
- **C1 is the stated candidate, because it could have been issued.** It scales each tank by its rate in the season
  before (2024 for 2025, from the EA file published in spring 2025).

## Arms

All three use the same rebuilt chances: production's committed spill model (md5 `808da63d`) and lead calibration
(md5 `9b3cc24c`), lead 0 on ERA5-Land archive rain, covariates from the return of the year before. This is CATCH-SIM's
`Hindcast` through the season script's `Season` class, on a day grid from 15 April so travel shifts reach back before
the first sample. Weights and travel times are the overflow ledger's (`overflow_ledger.v1.json`, exhibit 2's export).

- **Production:** the risk as rebuilt. This is "the level as shown", rebuilt as a lead-0 hindcast. SwimSignal issued
  no forecasts in 2025.
- **H (hindsight bound):** at each storm tank at a works (flag from the return of the year before, as in #887), the
  chance becomes min(1, k × p). k is the tank's recorded ÷ expected spill days, 15 May to 30 September 2025, from the
  committed season file (`overflow_ledger_season.v1.json`). A tank with no usable 2025 record, or with expected days
  of 0, takes its company's pooled 2025 tank ratio over usable tanks. Other overflows keep p.
- **C1 (stated candidate):** the same, with k = (recorded₂₀₂₄ + 5) ÷ (expected₂₀₂₄ + 5), shrunk toward 1 by 5
  expected days. Tanks without a usable 2024 record take their company's pooled 2024 tank ratio.

**What I know before the read (from #791's tables, not from any sample):** in 2024 Thames's tanks recorded 1.11 of
expected and Wessex's 1.08. So C1 will mostly leave 2025 tanks alone or raise them a little, while H lowers them
sharply (Thames 2025 tanks 0.10). I expect C1 to move little. I state it anyway, because it is the version that could
have been issued.

## Part 1: what is at stake (no samples)

**Spots:** ledger river spots where Thames Water's and Wessex Water's overflows carry at least half of the spot's
summed link weight. **Days:** 15 May to 30 September 2025. For H and for C1 against production, I report:
- the share of spot-days whose level changes;
- the moves from each level to each level;
- the share of production's high and very high spot-days that would fall below high.

## Part 2: ordering the 2025 samples (development)

**Rows:** the bench's seen rows (`swimsignal-private/bench/ecoli-v1/seen.parquet`, SHA-256 `417648aa…`, checked
against the manifest), season 2025, river, at Thames and Wessex bathing waters. That is Wolvercote Mill Stream,
Wallingford Beach, River Avon at Fordingbridge, River Frome at Farleigh Hungerford and River Tone at French Weir Park:
5 sites, 99 samples. Ham and Kingston, Pangbourne and Queen Elizabeth Gardens have no 2025 rows. Each sample gets its
day's risk under each arm by bathing-water id and local date.

**Metric:** the bench's rank figure, the mean over sites of the within-site Spearman correlation between the risk and
log10 E. coli. Each difference (H − production, C1 − production) gets a 95% interval from 2,000 resamples of samples
within each site (seed 20261211). Five sites is few, so I also report each leave-one-site-out mean.

Reported beside, deciding nothing:
- the within-site AUC for results over 900, with the event count;
- the same figures at every bench river site with 2025 rows (14 sites, all companies, H and C1 built the same way);
- how well the rebuilt production risk agrees with the bench's own `risk_model` on the sample days (largest
  difference, and level agreement).

**How I will read it (development, deciding no release):**
- **If H's interval lies above zero:** the tank over-expectation costs order at these spots. Next: a dated
  "season-to-date" candidate (a tank's recorded rate so far this season, from live status), stated and frozen, read
  on the EA's 2026 files and the 2027 samples.
- **If H's interval includes zero or lies below:** fixing tank totals does not improve the order of samples here. The
  stake is the level's height (Part 1), not order. Next: report the level shift to Ethan as a calibration question
  and do not build an ordering candidate.
- **C1:**
  - If its interval lies above zero, it goes to Part 3.
  - If not, it is archived. A previous-season rate does not carry into a dry summer that follows a wet one.

## Part 3: C1 on 2026 (development, closer to a fresh read)

C1 for 2026 uses the 2025 rates (the EA file published in spring 2026) and the tank flag from the 2025 return.
**Rows:** bench river rows in 2026 at the eight Thames and Wessex bathing waters, on days with archive rain on disk
(to 31 August). Same metric and interval. 2026 samples are in the bench's seen split, and #887 saw Thames's 2026 tank
record, so this is development too. No figure ordering 2026 samples by a tank-scaled risk exists. It is run whatever
Part 2 shows, and reported.

## Code and run

`scripts/tank_spot_levels.py` (tests: `tests/test_tank_spot_levels.py`). Stages:
- `prepare`: chances, no samples;
- `levels`: Part 1 and the agreement check, no E. coli results;
- `read`: the only stage that opens the bench's outcome columns.

Offline, nothing fetched, scratch `DIPCAST_ROOT` and `DIPCAST_STATE`; shared inputs hashed before and after each stage.

## Results

Not yet run.
