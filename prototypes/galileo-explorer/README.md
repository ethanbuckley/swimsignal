# Galileo Explorer: River Wharfe (internal research prototype, not published)

One map of the Wharfe above Tadcaster with eight layers and one time slider, from 72 hours of records before
"now" (15 December 2026, 18:00 UTC) to 120 hours of forecasts after it. It is built on the Wharfe twin
(`prototypes/river-twin/`, PR 1018) and reads the twin's snapshot unchanged.

The rule the whole page follows: **every value has a kind, and each kind has one look.**

| Kind | Meaning | Drawn as |
|---|---|---|
| Measured | an instrument's record | solid line, filled marker |
| Rated | a measured level turned into flow with a rating curve | solid, darker grey-blue |
| Estimated | no instrument here; scaled from one that is | thin, lighter line |
| Forecast | a model's value after now | dashed, 10 to 90% band |
| Published | what SwimSignal told swimmers at the time (a model) | coloured diamond or dot |
| Recorded after now | hindsight, only to check forecasts | dotted, amber |

## Run it

Serve the `prototypes/` folder (the page reads `../river-twin/data/`):

```
cd prototypes && python -m http.server 8840
# open http://localhost:8840/galileo-explorer/
```

Switches: `?layer=rain|flow|level|overflow|quality|satellite|confidence|compare`, `?h=-30` or `?h=40` (hours from
now), `?sel=gauge:F1902`, `sel=station:F2002`, `sel=link:200`, `sel=place:wharfe-burnsall`.

This folder is not copied to the site: `scripts/build_site.py` publishes only `prototypes/research-lab/`. The page
also carries `noindex`.

| Flow now | Model comparison, +10 h | Published risk, +30 h |
|---|---|---|
| ![](shots/1-flow-now.png) | ![](shots/2-compare.png) | ![](shots/3-quality.png) |

| Satellite | Confidence, +30 h |
|---|---|
| ![](shots/4-satellite.jpg) | ![](shots/5-confidence.png) |

## The layers

| Layer | Before now | After now | How far to trust it |
|---|---|---|---|
| Rainfall | Open-Meteo estimate (squares); 5 EA rain gauges measured | Open-Meteo forecast, ECMWF ensemble range | One weather source on the map. |
| River flow | Measured at Tadcaster; rated at Addingham; estimated on 488 reaches | The twin's level forecast through the ratings | Area-ratio placeholder; see below. |
| Water level | 10 EA gauges measured | Twin model HY0 | HY0 lost to "stays as it is" in the frozen 2025-26 backtest; HY1 (better from 6 h) is not in the snapshot. |
| Overflow activity | 70 monitors from the live feed | Nothing: discharges are not forecast | Feed delays apply (see the spill delay log). |
| Water quality | SwimSignal's published risk word at that hour | The daily words of the forecast issued at now | A model; no samples in winter, so unchecked. |
| Satellite | One Sentinel-2 true-colour image, 16 Nov 2026 | Same image | December passes were cloudy or had the sun under 15 degrees. |
| Confidence | Flow-estimate class per reach | Plus width of the level forecast's range at gauges | Rules of thumb, not a fitted error model. |
| Model comparison | Two donor stations for every reach | Twin forecast vs "stays as it is" on the 18 hours recorded after now | 18 hours is an illustration, not a test. |

## How the flow layer is made

Only two flow stations inside the catchment report in real time: Tadcaster (EA F2002, 818 km², flow in the live
feed) and Addingham (F1903, 427 km², level only in the live feed). Netherside Hall's live flow measure was empty;
Hebden Beck and Grimwith (below a reservoir) report level only.

1. **Ratings.** `Q = a (h - h0)^b`, fitted to EA Hydrology's published 15-minute level and flow pairs from
   October 2024 to June 2026 and checked on July to November 2026. Median error on the check months: 5.5% at
   Addingham, 13.3% at Tadcaster. At Tadcaster the live feed has both level and flow, so the rating could also be
   checked on live data: within 7.6% (median) over 709 hours. That also shows the live and archive levels share a
   datum there; Addingham's datum is assumed the same.
2. **Catchment areas.** OS Open Rivers gives river length, not area. Area = k × (km of river upstream)^b, fitted on
   45 EA stations with a published area in and around the Wharfe (b = 0.98). Median error 12%. It gives 797 km²
   for Tadcaster (published 818) and 410 km² for Addingham (427).
3. **Estimates.** Each reach takes the flow per km² of its donor (Addingham for everything above it, Tadcaster for
   the rest) times its estimated area. No travel-time shift: small streams rise earlier and sharper than drawn. The
   Washburn and the Dibb are not estimated (reservoirs).
4. **Forecast flow.** The twin's level forecast through the ratings. At Tadcaster the forecast is scaled by
   measured flow ÷ rated flow at now (1.18) so it starts from the measured value.

The spatial workstream (Galileo PR 18) is building a frozen estimator that uses gauges on neighbouring rivers and
gives 80% intervals; when its Wharfe estimates land in `/mnt/project-files/galileo-spatial/wharfe/` they should
replace step 3. Its national never-gauged benchmark puts median daily NSE of log flow at about 0.68 within 10 km of
a gauge and 0.62 at 50 km. No leave-one-gauge-out score was run for these Wharfe stations: they are reserved
development systems for the river-network experiment, so scoring them needs that workstream's agreement.

## Rebuilding

```
# layer file (needs the repository environment for the river network)
PYTHONPATH=src .venv/bin/python -I prototypes/galileo-explorer/build_explorer.py \
  --snapshot prototypes/river-twin/data/wharfe-2026-12-15.json --network river_network.pkl \
  --issued issued-2026-12.parquet --fm FM_DIR --hydrology HY_DIR --stations stations_meta.json \
  --out prototypes/galileo-explorer/data/explorer-wharfe-2026-12-15.json

# satellite image (needs rasterio, numpy, pillow, boto3)
python -I prototypes/galileo-explorer/fetch_satellite.py --snapshot prototypes/river-twin/data/wharfe-2026-12-15.json \
  --scenes S2A_T30UWE_20261116T112248_L2A S2A_T30UXE_20261116T112248_L2A S2A_T30UWF_20261116T112248_L2A \
  --out prototypes/galileo-explorer/data/sentinel2-2026-11-16
```

Inputs, read 16 Dec 2026 around 12:35 UTC:

- `river_network.pkl` from the `data-v1` release; `issued-2026-12.parquet` from the `state` release.
- `FM_DIR`: EA flood-monitoring readings, `/id/measures/<measure>/readings.csv?since=2026-11-15T00:00:00Z&_sorted&_limit=10000`,
  one file per measure named `<measure>.csv` (`<gauge>-level-stage-i-15_min-m` for the 10 twin gauges,
  `F2002-flow-logged-i-15_min-m3_s`).
- `HY_DIR`: EA Hydrology 15-minute readings from 2024-10-01 for Addingham and Tadcaster, files
  `add_level-i-900-m.csv`, `add_flow-i-900-m3s.csv`, `tad_level-i-900-m.csv`, `tad_flow-i-900-m3s.csv`
  (`/hydrology/id/measures/<station guid>-<measure>-qualified/readings.csv?mineq-date=2024-10-01&_limit=200000`).
  The archive lags by about a month: it ended on 14 November when read.
- `stations_meta.json`: EA Hydrology flow stations (copy in `/mnt/project-files/galileo-spatial/ea_daily_all/`).

Tests: `node --test tests/galileo_explorer_model.test.cjs` (the layer rules in `explorer_model.js`, and checks that
the committed layer file keeps hindsight apart and never uses a forecast issued after now).

## Next steps

- Replace area-ratio estimates with the spatial workstream's frozen estimator (daily, with intervals).
- Add HY1 levels once the prospective log (`river_twin_log_v1`) has rows for this window, and the shadow engine's
  E. coli candidates next to the published risk.
- A live mode that rebuilds the snapshot on a schedule. Not started: it needs Open-Meteo, which the cloud
  container cannot reach, and a decision on where it would run.

## Data and licences

Environment Agency flood-monitoring and Hydrology APIs (Open Government Licence v3.0); Open-Meteo (CC BY 4.0);
National Storm Overflow Hub via SwimSignal (Yorkshire Water, CC BY 4.0); OS Open Rivers (OGL v3.0, contains OS
data © Crown copyright and database right 2026); Copernicus Sentinel-2 data 2026 (ESA), via the Earth Search
public bucket. Cost: £0.
