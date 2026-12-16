# River Wharfe twin (research prototype, not published)

One river as a working model: the last 72 hours of records and the next 120 hours of modelled levels on one time
slider. Open `index.html` through any local web server (for example `python -m http.server` in this folder).
`?h=-60` or `?h=48` opens at that hour from now, `?gauge=F1906` picks a gauge, `?pulse=1` turns on the
pollution spread layer.

This folder is **not** copied to the site. `scripts/build_site.py` publishes only `prototypes/research-lab/`.
The page carries `noindex` as a second guard.

![Now](shots/1-now.png)

| Past storm (records only) | Five days ahead (model only) | Pollution spread layer (unvalidated) |
|---|---|---|
| ![](shots/2-storm-past.png) | ![](shots/3-forecast.png) | ![](shots/4-pulse.png) |

## Why the Wharfe

The brief asked for one river picked by sensor density, monitoring frequency and independent validation data.
Candidates were compared from the repository's own river network and live overflow feed.

| River | Level gauges (EA, 15-minute) | Monitored overflows draining to it | Independent water-quality data | Main problem |
|---|---|---|---|---|
| **Wharfe above Tadcaster** | 10 inside the catchment (5 in the river-level research set) | 70, all Yorkshire Water | 2 designated bathing waters (Ilkley 2021, Wetherby 2024; about 20 EA samples a season); iWharfe citizen science 2019-21 in the repository | none found |
| Dart | not counted | 29 | no designated river bathing water | no E. coli check |
| Wye | not counted | 14 named for it in the feed | no designated bathing water; Welsh data needs Dŵr Cymru's permission | permission |
| Thames | not counted | 121 named for it | 4 bathing waters | about 4,600 km², lock-managed and tidal: too big for a first twin |

The Wharfe is also fast: the upper river rises within hours of rain on the Dales, so five days hold whole storms.

## What is observed and what is modelled

- **Observed (records):** gauge levels before now; EA rain-gauge totals before now; overflow monitors reporting a
  discharge (from the live feed SwimSignal polls).
- **Modelled:** the gridded rain (Open-Meteo, an estimate before now and a forecast after); every level after now,
  drawn dashed with a 10 to 90% band; the grey dotted "model over the past" line on the chart.
- **Not modelled:** new overflow discharges. After now every monitor is drawn hollow.
- **Modelled and unvalidated:** the pollution spread layer, off by default. It shows where water from each recorded
  discharge could be at 0.3 to 1.0 m/s, fading by half every 24 hours. These are assumptions. The neighbour test
  (#1012) found no evidence that upstream sample results predict downstream ones, so the layer says nothing about
  whether downstream water is polluted. It needs its own test (for example, dye or tracer timing, or paired samples
  timed to a discharge) before it could mean anything.

## The level model

`twin_model.js`, tested by `tests/river_twin_model.test.cjs` (`node --test tests/river_twin_model.test.cjs`).

1. **Physics part.** For each gauge, catchment-mean hourly rain fills a fast and a slow linear store after a delay;
   rain on wet ground (72-hour antecedent index) can count for more. Level = intercept + weighted stores + a decay
   term for the starting state. Delay and both emptying times come from a grid search; weights from least squares.
2. **Learned part.** At issue time the physics part has a known error. A per-lead factor (0 to 1.2) says how much of
   that error to carry forward. Fitted on forecasts issued inside the training period. A neural network was not used:
   30 days of one river hold a few storms, far fewer than such a model's weights.
3. **Uncertainty.** All 51 members of ECMWF's IFS ensemble (Open-Meteo) run through the model; the band is widened by
   the 10th and 90th percentiles of the held-back error at each lead.

### How well it did (development, not a frozen test)

Fitted on 20 November to 5 December 2026, scored on forecasts issued every 3 hours from 5 to 15 December, which the
fit did not see. Root mean square error in centimetres, against "the level stays as it is":

| Lead | Gauges where the model beat "stays" |
|---|---|
| 3 h | 6 of 10 |
| 6 h | 7 of 10 |
| 24 h | 10 of 10 |
| 72 h | 10 of 10 |
| 120 h | 10 of 10 |

Ilkley, for example: 22 cm (stays) against 15 cm (model) at 24 hours; 28 against 16 at 120 hours. The full table is
on the page.

Caveats:

- **The test flatters the model at longer leads.** It used the rain that fell (Open-Meteo's estimate afterwards), not
  the forecast known at issue time. A fair test needs archived forecasts (Open-Meteo's previous-runs API) or a
  forward log.
- Ten test days and one river. These are seen-data development numbers in the sense of `AGENTS.md`.
- At the lower gauges (Arthington, Collingham, Flint Mill, Tadcaster) "stays" wins for the first few hours. A
  production version should blend in persistence there.
- The record held no large flood, so levels above the usual range are untested.
- The frozen RIVER-LEVEL-AHEAD model was not used here; comparing the two on the same gauges is a natural next step.

### Phase 2: frozen backtest with issue-time rain (16 December 2026)

`backtest.js` scores these models and a calibration-period refit (HY1) on February 2025 to November 2026 with the
rain forecasts known at each issue time. The models above (HY0) lose to "stays" at every lead there. HY1 beats it
from 6 to 120 hours, ties at 3 hours, and loses in steady water up to 24 hours. Full results and caveats:
`docs/RIVER-TWIN-PHASE2-RESULTS-2026-12.md`. HY1 is frozen in `data/research/river_twin_models.v3.json`.

## Rebuilding the snapshot

The cloud container cannot reach environment.data.gov.uk or Open-Meteo, so the 15 December snapshot was fetched in a
browser (the functions in `build_snapshot.js` run there and in Node), then joined to the river network and the
overflow feed here:

1. `build_snapshot.js`: `TwinBuild.fetchInputs(cfg)` reads EA levels and rain gauges, Open-Meteo past-and-forecast
   rain and the ensemble; `TwinBuild.buildModelPart(inputs, cfg)` fits and scores each gauge and writes
   `data/model-part-<date>.json`.
2. `prepare_snapshot.py`: traces the catchment above Tadcaster on `river_network.pkl` (data-v1 release), snaps
   overflows from the state release's `live_latest.parquet`, rebuilds discharge events from `live_history.parquet`,
   and writes `data/wharfe-<date>.json`:

   ```
   PYTHONPATH=src python -I prototypes/river-twin/prepare_snapshot.py --network river_network.pkl \
     --latest live_latest.parquet --history live_history.parquet \
     --model prototypes/river-twin/data/model-part-2026-12-15.json \
     --grid prototypes/river-twin/data/rain-grid.json --out prototypes/river-twin/data/wharfe-2026-12-15.json
   ```

Event ends missing from the feed are taken from the next poll (3 such events in this window). 8 overflow outlets
are more than 100 m from the mapped river and are placed approximately.

## Data and licences

Environment Agency flood-monitoring API (Open Government Licence v3.0); Open-Meteo forecast and ensemble APIs
(CC BY 4.0); overflow statuses as polled by SwimSignal from the National Storm Overflow Hub (Yorkshire Water,
CC BY 4.0); OS Open Rivers (OGL v3.0, contains OS data © Crown copyright and database right 2026). Cost: £0.
