# Lake water temperature for the next four days: a frozen-model backtest on held-out winters

Statement written 11 December 2026 against main `90c176ad`, under the workflow's "Backtest instead of waiting".
**It is pushed before any lead 1 to 4 estimate is computed and before any reading is joined to one.** Results go below
the line at the end. Nothing above the line changes after a result is seen. Any change is a dated amendment, with both
results kept. Register row: 5 / LAKE-TEMP. Nothing here changes a page, an issued estimate, a frozen window or the 2027
primary evaluation.

## Question

River spot pages show the water temperature for each of the next four days from October to December (#902, #906).
Lake spots show today's figure only (`src/dipcast/water_temp_ahead.py`, `KINDS = ("river",)`). Could a lake spot show
the next four days too?

## What exists (read before writing this)

- **Measured lake temperatures in the repo:** `data/research/lake_temperature_obs.v1.json`, built by
  `scripts/export_lake_temperature_obs.py` from the lake test's cached EA readings. It is what
  `/lake-temperatures.html` shows: EA spot readings, May to September 2000-2026, 210 lakes. No winter months.
- **Winter lake readings, cached, not committed:** EA determinand 0076 for winters 2020-25 in
  `swimsignal-private/water-temperature/winter-2026-11/ea`, and 1 October to 10 December 2026 in
  `~/dipcast-scratch/water-temp-days/ea`.
- **Today's lake estimate** (`water_temp.estimate_any`): May to September, the lake model (lakes under 1 km² or of
  unknown size) or the summer lake curve (1 km² and over); October to April, the W2 winter lake curve, a Mohseni curve
  in the bridged 7-day air (`data/processed/water_temp_winter.json`). In winter the figure depends on the 7-day air
  alone.
- **Already tested for lakes (#902):** summer lakes, as development, miss the 3 °C bar at every lead (the upper end of
  the 9-in-10 error is 3.4 to 3.5); winter lakes had 120 rows, too few to judge.

## Scope: winter only

**Summer lakes are not scored again.** No summer is held out for the live summer lake route: 2023-25 was its test
(which lakes failed), 2026 was the lake test's held-out set (#419) and #902's development set. Today's own summer
spread already misses the bar. What would reopen it is a summer lake model whose own spread clears 3 °C on a held-out
summer (register row 5 names the per-lake offset, judged on May-September 2027).

**Winter (October to April) is scored here.** The question is the W2 lake curve's days ahead.

## The frozen model

Nothing is refitted. The run reads these files at these hashes and refuses to score if any differs (the same as #902):

| File | SHA-256 |
|---|---|
| `src/dipcast/model/water_temp.py` | `29306b88330f064e478fd8fda224ef4f53a14d50943d74cbc11acd35133cd139` |
| `data/processed/water_temp_model.json` (the air bridge) | `637674ae2b60631d0589a9eceec1ef4fd7fc9ed21d344c397dff7820e0e2087d` |
| `data/processed/water_temp_winter.json` (W2) | `4444fa139d1d36b7644f462177ada0c187fba12e92c275b8caeb2ff0c1f8764d` |

The shown value is the W2 lake curve in the 7-day air for day T, `int(round(max(0, t)))`, as `estimate_any` gives it
for a lake from October to April. It is computed from the 7-day air directly, as the W2 test did, because
`estimate_any` asks for 30 days of air and the cached winters start on 23 September; in these months the 30-day and
1-day means do not enter the figure. A unit test checks the two agree where 30 days exist.

**Lead k** means: the estimate for day T, made at 06:00 Europe/London on day T − k (k = 0 to 4).

## The air at issue time

**No issued forecast exists for these winters in any cache, and this run sends no Open-Meteo request.** So the air is:

- **at or before the issue time:** the cached Historical Forecast API `temperature_2m`, the same air W2's own test
  used;
- **after the issue time (the stand-in forecast):** the last 24 hours before the issue time, repeated. An hour h takes
  the value at h − 24n hours, n = the hours from the issue time to h divided by 24, rounded up.

The stand-in uses only what a build at the issue time holds. **Known difference:** the live page would use a weather
forecast, which should be closer to the real air than "the last day again" at leads 1 to 4. That is checked, not
assumed (condition S).

**Condition S, the stand-in does not flatter.** On 1 October to 10 December 2026, at the 200 cells of #902, the cached
previous-runs answers hold the forecasts as issued. Without any water reading, for every cell, day and lead, compute
the W2 lake curve (unrounded) with (i) the issued forecast and (ii) the stand-in, each minus the curve with archive air
for every hour. S holds at lead k when the stand-in's root-mean-square change is at least the issued forecast's. Where
S holds, a lead that passes with the stand-in supports the page's figure with the forecast air. Where it fails, that
lead is "inconclusive".

## Held-out rows

The lake rows of W2's own lake test (`docs/WATER-TEMP-WINTER-BACKTEST-2026-11.md`), from its cached EA pages and air:

| Set | Rows (W2 test) | Air cache |
|---|---|---|
| Winter 2022 (Oct 2022 to Apr 2023) at the 11 lake cells of `plan.json` (the reserved set) | 266, 41 water groups | `winter-2026-11/air`, prefix none |
| Amendment 1: winters 2020 and 2021, and winter 2022 outside the 149 cells (`plan-lakes.json`) | 634, 94 water groups | `winter-2026-11/air-lakes`, prefix `h` |

Cleaning, point tables and cells are the W2 test's (`water_temp_winter_backtest.build_rows`), lake rows only.

**Why these count as held out.** W2 was fitted on winters 2023-25 and frozen before any older winter was fetched.
These rows played no part in fitting or choosing it. **What has been seen:** W2's lead-0 figure on them, with archive
air for all of day T (RMSE 1.76 °C and 92.9% within 3 °C on the 634 rows; 266 rows reported in the reserved read). No
lead 1 to 4 figure, and no stand-in figure, has been computed for any lake row before 2026. The conditions below are
#902's, copied unchanged; nothing here was chosen after looking at these rows.

**Rows scored.** A row is scored only if the estimate exists at every lead 0 to 4 and persistence at every lead 1 to 4,
so every lead is judged on the same rows. Rows on 1 to 3 October drop (persistence at lead 4 needs the 7-day air of
27 to 29 September, before the cache starts). The number lost is reported.

## References

- **Persistence (the comparator):** the lead-0 estimate issued on T − k for day T − k, by the same air rule, compared
  with the reading on day T. That is what a lake page that shows only today tells a swimmer about day T.
- **Perfect air**, reported only: archive air for every hour of day T (W2's own test value).

## Conditions, written before scoring (#902's, unchanged)

Error is shown estimate minus reading. Each interval is 95%, from a two-way cluster bootstrap: water groups and ISO
weeks of the target day, drawn with replacement independently, a row weighted by the product of its group's and its
week's counts. 2,000 draws, seed 20261211. Pooled over October to April and all three winters.

- **Gate:** at least 30 water groups and 300 rows. Below it: "too few to judge".
- **A, a usable error bar.** G_k is the 90th percentile of the absolute error. The upper end of G_k's interval must be
  **3.0 °C or less**. The page's figure for that lead would be the upper end rounded up to a whole degree.
- **B, no worse than persistence.** RMSE at lead k minus persistence's RMSE at lead k (same rows, same draws). The
  upper end must be **+0.10 °C or less**.
- **S**, as above.
- **A lead holds** when A, B and S hold. Lakes can show days ahead up to the last lead L such that leads 1 to L all
  hold.

**Reported, deciding nothing:** RMSE, bias, mean absolute error, within 2 and 3 °C, for every lead, persistence and
perfect air; by winter, by month, by October to December alone (the river release's months), and by lake size (under
1 km², 1 km² and over, unknown).

## What each outcome leads to

| Outcome | What follows |
|---|---|
| **Leads 1 to L hold** | The record describes the page change it supports: lake spots show leads 1 to L in the months tested, "About N °C", give or take the figure per lead. Not shipped here. A separate PR, with Ethan's wording, adds `lake` to `water_temp_ahead.KINDS`, logs lake figures to `water_temp_days_v1`, and #902's script scores the issued lake figures on winter 2026-27 lake rows after 30 April 2027 as monitoring. Rollback as #906: a lead comes off if its G there is more than 0.5 °C above the figure shown |
| Lead 1 fails A | No days-ahead figure. The record says whether perfect air passes A: if not, the cost is W2's own lake error, not the forecast |
| A passes, B fails | The days ahead say nothing better than today's figure. No days-ahead figure |
| S fails at a lead that otherwise holds | That lead is inconclusive. The as-issued read is #902's script on October 2026 to April 2027 lake rows (about mid-May 2027), with the number of lake cells it needs for 300 rows named in the record |

A pass is about the estimate's past error at EA monitoring points. It is not a forecast of swimming conditions, a
safety statement or any part of a pollution level.

## Caps and isolation

- **No network request of any kind.** Every input is cached.
- The point tables, the winter EA pages, both air caches and #902's 2026 air cache are read only and hashed before and
  after the run.
- Scratch `DIPCAST_ROOT` and `DIPCAST_STATE`; outputs to this session's scratchpad, then the summary JSON to
  `docs/WATER-TEMP-LAKES-DAYS-2026-12-score.json`.
- `src/dipcast/water_temp*` is not edited.

## Limits, stated now

- EA monitoring points are not swim spots. A reading is one moment, mostly in the working day; the estimate is for the
  day.
- Three winters, 2020-22, dominated by winter 2021 (434 of the 634 amendment rows). W2 reads lakes about 2 °C cold in
  April (W2 record); the month table will show it.
- The stand-in is a model of the forecast, not the forecast. S checks its size on one autumn only.

---

## Results
