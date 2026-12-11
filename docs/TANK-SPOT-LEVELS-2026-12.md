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

## Results (run 11 December 2026)

The order of work, each step pushed before the next:
1. The statement, `7c8fb87b`.
2. The script and tests, `1279c425`.
3. `prepare`, then `levels`, which reads only the bench's identity, day and risk columns.
4. `read`.

Offline, nothing fetched. `prepare` hashed its shared inputs (750 rain files, the annual returns, the ledger, the season
file, the model and calibration) before and after: unchanged. `read` hashed the bench rows, the season file and the
rebuilt chances before and after: unchanged. The bench rows match the manifest's SHA-256. Outputs:
`docs/TANK-SPOT-LEVELS-2026-12-{prepare,levels,read}.json`.

**Rebuild check.** At the 280 bench river samples of 2025 (14 sites), the rebuilt production risk differs from the
bench's own `risk_model` by a median of 0.0046 (largest 0.076) and gives the same level on 97.5% of them. I did not
trace the small differences; one known source is the ledger's rounding of travel times to 0.1 hour (#727). No chance is
missing in either season up to the last scored day (2025 to 30 September, 2026 to 31 August).

**The factors.** H sets the median Thames and Wessex tank to 0. In the 2025 season 84 of Thames's 122 tanks with a
record recorded no spill day, and 26 of Wessex's 46. The median over all 344 tanks is 0.18. C1's median is 1.10 at
Thames's tanks and 0.95 at Wessex's: the 2024 rates barely move 2025.

### Part 1: what is at stake (20 Thames and Wessex river spots, 15 May to 30 September 2025, 2,780 spot-days)

Production's rebuilt levels: low 2,291 (82.4%), moderate 320 (11.5%), high 125 (4.5%), very high 44 (1.6%).

| Arm | Spot-days changed | Down | Up | High or very high days falling below high | Moves |
|---|---|---|---|---|---|
| H (hindsight bound) | 265 (9.5%) | 265 | 0 | 56 of 169 (33%) | moderate → low 189; high → moderate 54; very high → high 20; high → low 2 |
| C1 (season before) | 51 (1.8%) | 15 | 36 | 3 of 169; 3 rise to high | low → moderate 33; moderate → low 11; high → moderate 3; moderate → high 3; very high → high 1 |

The 20 spots are the eight bench bathing waters and twelve other listed river spots: the Avon at Warleigh Weir and at
Barton Farm, the Frome at Tellisford Weir, the Thames at Lechlade, Buscot Weir, Clifton Hampden, Henley, Hurley, Port
Meadow and Long Bridges, the Windrush at Minster Lovell and the Wey at Waverley.

### Part 2: ordering the 2025 samples (development)

Mean within-site Spearman correlation of the risk with log10 E. coli:

| Rows | Production | H | C1 | H − production | C1 − production |
|---|---|---|---|---|---|
| Thames and Wessex, 5 sites, 99 samples (12 over 900) | 0.385 | 0.343 | 0.388 | −0.042 (−0.108 to +0.026) | +0.003 (−0.015 to +0.024) |
| Every bench river, 14 sites, 280 samples (50 over 900), reported beside | 0.504 | 0.482 | 0.506 | −0.022 (−0.050 to +0.006) | +0.002 (−0.011 to +0.014) |

- **Leave one site out, H − production at the five:** −0.007 without Wolvercote Mill Stream, and −0.049 to −0.053
  without any one of the others. Most of H's loss is at Wolvercote.
- **Within-site AUC for results over 900 at the five:** production 0.855, H 0.786, C1 0.841. Every river: 0.820,
  0.795, 0.819.
- **Samples whose level changes:** H 12.1% at the five (5.7% over every river); C1 2.0% (3.2%).

### Part 3: C1 on 2026 (development)

At the eight Thames and Wessex bathing waters, 128 samples to 31 August (14 over 900): production 0.213, C1 0.207,
difference −0.006 (−0.026 to +0.010). AUC for results over 900: 0.695 and 0.683. C1 changes the level of 3.1% of these
samples.

### Read against the statement

**Verdict: the tank gap changes how high the level reads in a dry summer, not which days it picks out.**

- **H's interval includes zero, and its point is below.** As stated, correcting the tanks' season totals does not
  improve how the risk orders samples at these spots. The point estimate is worse (−0.042), and the interval allows
  anything from a loss of 0.108 to a gain of 0.026. So the stake is the level's height (Part 1), not its order. No
  ordering candidate is built.
- **C1's interval includes zero in 2025 and in 2026.** Archived as stated. A previous-season rate does not carry into
  a dry summer that follows a wet one: it raised more 2025 spot-days (36) than it lowered (15), the wrong way for
  2025.

### Exploratory, not in the statement (counts too small to decide anything)

Samples by production's level against H's, with how many were over 900:

| Level | Five sites, production | Five sites, H | Every river, production | Every river, H |
|---|---|---|---|---|
| Low | 76 (4 over 900) | 85 (5) | 197 (13) | 207 (15) |
| Moderate | 18 (5) | 11 (4) | 43 (15) | 38 (14) |
| High | 4 (2) | 3 (3) | 34 (16) | 30 (16) |
| Very high | 1 (1) | 0 | 6 (6) | 5 (5) |

At the five, H moves 9 samples from moderate to low. One of them was over 900.

### What it means

- **Established, development (2025 is seen on every count):** in summer 2025 the tank over-expectation put about 1
  in 10 Thames and Wessex river spot-days (265 of 2,780) a level higher than the tanks' own records would have. None
  went the other way. 56 of the 169 high or very high spot-days were that high only because of it. Most of the moves
  (189) are moderate days that would have been low.
- **Established, development:** lowering the tanks to their recorded rate did not make the level better at telling the
  sampled days with more E. coli from those with less. Five sites and 99 samples is a small base, and the interval
  is wide.
- **Inferred, not checked:** a tank's modelled chance rises with rain, and rain also brings E. coli from other sources
  (runoff, small discharges). So the too-high tank chance still carries a rain signal that orders samples, and taking
  it out loses some of that.
- **For a swimmer:** in a dry summer a Thames or Wessex river spot reads "moderate" or "high" more often than the
  overflows' own records support. The corrected version would not have picked out the dirtier sampled days any
  better. So the days the level flags are no worse a guide. But part of a dry-summer "high" at these spots is the
  model expecting tanks to spill when, in 2025, 110 of these companies' 168 tanks with a record (65%) recorded no spill day at all.
  Nothing on the site changes from this record.

## Next deliverable

- **The level's height is a wording and calibration question for Ethan, not a model fix.** The page could say, at
  spots where storm tanks at works carry much of the weight, that in dry spells those tanks often do not spill. That
  is a product decision, and nothing is built for it here.
- **The tank work continues as #887 names it:** tank-v2, a season-scale dryness term on the tank's level, statement
  and frozen file by 31 January 2027. Any tank-v2 must now also pass this record's check: it must not order the
  bench's river samples worse than production. That condition goes in tank-v2's statement.
- **A data improvement that would help:** more samples at listed river spots below storm tanks in a dry summer. The
  nearest planned source is DENSE (Yorkshire Water's four-a-week samples, waiting on Ethan's drafted email). Nothing
  here waits on it.
