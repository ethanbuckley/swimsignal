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

Press **Play the storm replay** for the guided, autoplaying tour, or open `?tour=1` to `?tour=11` for one step.
Other switches: `?manifest=` (another data set), `?speed=2` (faster autoplay, for recordings), `?layer=rain|flow|level|overflow|quality|satellite|confidence|compare`, `?h=-30` or `?h=40` (hours from
now), `?est=spatial` (flow layer: Galileo's spatial model instead of area ratio), `?sel=gauge:F1902`, `sel=station:F2002`, `sel=link:200`, `sel=place:wharfe-burnsall`.

This folder is not copied to the site: `scripts/build_site.py` publishes only `prototypes/research-lab/`. The page
also carries `noindex`.

| Flow now | Model comparison, +10 h | Published risk, +30 h |
|---|---|---|
| ![](shots/1-flow-now.png) | ![](shots/2-compare.png) | ![](shots/3-quality.png) |

| Satellite | Confidence, +30 h |
|---|---|
| ![](shots/4-satellite.jpg) | ![](shots/5-confidence.png) |

| Replay step 3 | Replay step 10 |
|---|---|
| ![](shots/6-tour-step3.png) | ![](shots/7-tour-step10.png) |

| Flow from Galileo's spatial model, Addingham, 14 Dec water day |
|---|
| ![](shots/8-spatial-addingham.png) |

## Storm replay (the public demonstration candidate)

Ethan chose a curated storm replay (16 Dec 2026) as the first public form. Eleven steps in
`data/replay-wharfe-2026-12.json` walk through 12 to 16 December: rain over the Dales, seven overflow discharges,
the rise travelling from Netherside Hall to Tadcaster in about 15 hours, a second rise, estimated flows and how far
to trust them, a second estimate from Galileo's spatial model, what SwimSignal published at 6.37 pm on 15 December, the forecast, and what the river did next.
Autoplay animates the clock between steps (one hour per frame) and holds each step long enough to read; it jumps
instead when the visitor asks for reduced motion. Any click on the slider or a layer stops it.

Every number in the step text was read from the data files:

| Claim | Where it comes from |
|---|---|
| About 3 mm an hour, 7 to 9 pm, 12 Dec | twin `rain_past` above Netherside Hall: 3.2 and 2.9 mm (Open-Meteo estimate) |
| Seven overflows, 7.20 to 11 pm; most under 2 h, three a minute or two | event start and end times in the snapshot's `overflows` |
| Netherside Hall 0.57 m to 1.42 m in three hours | twin `obs`, 21:00 to 00:00 |
| Tadcaster peak 0.67 m around 3 pm, about 15 h later, about 80 km | twin `obs`; gauge distances above the outlet (84.9 and 2.7 km) |
| Addingham about 55 m³/s at 5 am 15 Dec | rated flow, layer file |
| Spatial model: uses a gauge on the same stretch; reads low in floods by roughly a quarter or more in national tests | spatial workstream (meta file; its 16 Dec note on flood-day bias) |
| Skirfare (link 314), water day from 9 am 14 Dec: spatial model 1.6 m³/s, area ratio from Addingham 4.7 | layer file `spatial.links[314]`; Addingham rated daily mean 27.06 × 73.7 / 427 km² |
| Published words at 6.37 pm | `risk` tracks in the layer file (issue 2026-12-15T18:37Z) |
| Tadcaster: forecast 16 vs recorded 32 m³/s at midnight; 63 by noon vs top of range 48 | layer file `p50`, `p90`, `after` |
| Netherside Hall 23 cm vs 47 cm for "stays" | `afterCheck` on the 18 recorded hours |

**Before it goes public** (Ethan decides; nothing is published by this PR):

- Moving the folder into `prototypes/research-lab/` would publish it with the site. The `noindex` tag would then
  need removing if it should be found by search.
- Open-Meteo's free API is for non-commercial use. A public demo on a free site fits; a paid product would need
  their commercial plan or another rain source (NOAA GFS is public domain).
- Attribution lines for EA (OGL), OS Open Rivers (OGL), Open-Meteo (CC BY 4.0), Yorkshire Water (CC BY 4.0) and
  Copernicus Sentinel data are on the page.
- The published risk words are shown as they were issued; check that showing a past "very high" with the
  replay's caveats is acceptable to you.
- Checked: keyboard (layer buttons with arrow keys, tour buttons, gauges and places with Enter), phone width
  (iPhone 13: no sideways scroll), no page errors in Chromium. Not yet checked: Firefox, Safari, screen readers.

## Towards a live twin

The page reads everything through one manifest (`?manifest=`, default `data/replay-wharfe-2026-12.json`): the
twin snapshot, the layer file, the satellite image, and the tour. A live version publishes a manifest with
`"mode": "live"`, the newest files and no tour; the interface does not change. What a live version still needs:
a scheduled rebuild of the twin snapshot (it reads Open-Meteo, which the cloud container cannot reach, so the
rebuild would run in a GitHub Action or the Mac's browser), and a decision on where it runs and is hosted.

## The layers

| Layer | Before now | After now | How far to trust it |
|---|---|---|---|
| Rainfall | Open-Meteo estimate (squares); 5 EA rain gauges measured | Open-Meteo forecast, ECMWF ensemble range | One weather source on the map. |
| River flow | Measured at Tadcaster; rated at Addingham; estimated on 488 reaches | The twin's level forecast through the ratings | Two switchable estimates: area ratio (hourly) and Galileo's spatial model (daily, 80% range, no forecast); see below. |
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

### Galileo's spatial model (second estimate)

The flow layer's switch "Galileo spatial model (daily)" shows the spatial workstream's frozen estimator
(ProjectGalileo branch `claude/project-thread-vpdk4g`, commit 477ebd1, file
`/mnt/project-files/galileo-spatial/wharfe/wharfe_estimates.csv`). It gives one value per EA water day (9 am to 9 am
UTC) with an 80% range, from 239 live EA flow and rain gauges around the Wharfe. The Explorer keeps only the 14 water
days (1 to 14 Dec) that had finished by "now"; the 15 Dec day and every hour after now have no value. Regulated
rivers (Washburn, Dibb) are greyed out because the model treats them as natural; 72 reaches under 1 km² have no
value (smaller than any training catchment). In the workstream's national test on 501 gauges it was not trained on
(Oct 2022 to Sep 2026) its median NSE of log flow was 0.64 (0.60 to 0.68), against 0.57 from rain alone. It
underestimates high flows, by roughly a quarter or more on flood days.

Where a live gauge is within 2 km and its catchment is within 25% of the reach's, the file gives the gauge's value
scaled by area ("measured", no range): that covers the two main-channel reaches at Tadcaster (file re-issued at
commit d94f0ad, which fixed an earlier snap to a 0.1 km² stub).

**Internal sanity check, not evidence.** The page's notes compare the model with Addingham's rated daily flow, 1 to
14 Dec: within 12% on the eight quieter days, 34% to 66% low on the six days above 15 m³/s, inside its 80% range on
13 of 14 days; scaling Tadcaster's flow instead was 29% to 73% low every day. Addingham is one of the Wharfe gauges
reserved for Galileo's river-network research, so scoring models there is that workstream's call, and Addingham's
record to September 2022 was a training label for this model. The table checks that the numbers are sensible; it
is not a measure of skill and should not be quoted as one. The spatial workstream is not tuning the model on these
gauges for the same reason. No leave-one-gauge-out score was run for these Wharfe stations:
they are reserved development systems for the river-network experiment, so scoring them needs that workstream's
agreement.

## Rebuilding

```
# layer file (needs the repository environment for the river network)
PYTHONPATH=src .venv/bin/python -I prototypes/galileo-explorer/build_explorer.py \
  --snapshot prototypes/river-twin/data/wharfe-2026-12-15.json --network river_network.pkl \
  --issued issued-2026-12.parquet --fm FM_DIR --hydrology HY_DIR --stations stations_meta.json \
  --spatial /mnt/project-files/galileo-spatial/wharfe \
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

- Re-read the spatial workstream's file once it fixes the Tadcaster snap; consider blending to area ratio near gauges.
- Add HY1 levels once the prospective log (`river_twin_log_v1`) has rows for this window, and the shadow engine's
  E. coli candidates next to the published risk.
- A live mode that rebuilds the snapshot on a schedule. Not started: it needs Open-Meteo, which the cloud
  container cannot reach, and a decision on where it would run.

## Data and licences

Environment Agency flood-monitoring and Hydrology APIs (Open Government Licence v3.0); Open-Meteo (CC BY 4.0);
National Storm Overflow Hub via SwimSignal (Yorkshire Water, CC BY 4.0); OS Open Rivers (OGL v3.0, contains OS
data © Crown copyright and database right 2026); Copernicus Sentinel-2 data 2026 (ESA), via the Earth Search
public bucket. Cost: £0.
