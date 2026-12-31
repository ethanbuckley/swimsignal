# Where your water comes from (31 December 2026)

One page for a place: the land that drains to it, its rivers, river and rain gauges, the storm overflows above it, and one
past storm that can be played. First place: the Wharfe at Cromwheel, Ilkley, with the storm of 28 to 30 December 2026.
On since 31 December 2026 (`DIPCAST_WATER_FROM="1"` in switches.toml) for Ilkley.

Page: `src/dipcast/site/water-from/`. Data: `data/research/water_from/`, made by `scripts/make_water_from.py`.
The build copies the files and asks no service for anything. In the browser the page also reads the site's own
`data/upstream/<id>.json` for each overflow's state at the last read.

## The drainage line

Copernicus DEM GLO-30 resampled to 50 m (100 m for windows over 9 million cells). Every mapped OS Open Rivers channel is
cut 10 m into it, then priority-flood (Barnes et al. 2014) sends each cell to a lowest way out. The line holds every
cell that drains to the largest channel within 200 m of the place.

It is a surface calculation. It knows nothing of drains, pumped water, transfers between valleys or groundwater that
crosses a surface divide, which matters on chalk.

## Coverage, run on 31 December 2026

106 places in `spots.csv`: 69 river, 37 lake. Lakes were not run: the outlet of a lake has to be found first.

| River places | Count |
|---|---|
| Line closes, is over 1 km2 and holds at least 95% of the mapped river above the place | 62 of 69 |
| Of those, with a level gauge, a rain gauge and an overflow inside | 51 |
| Of those, missing at least one of the three (upland places, mostly) | 11 |

The seven that failed: Wolvercote Mill Stream, Buscot Weir, Hurley, Dedham and Mildenhall (side channels, where the
place snaps to the wrong channel), Santon Downham (holds 87.5% of the river) and Salisbury's Queen Elizabeth Gardens
(the line runs off the window).

Checked against NRFA catchment areas at 43 gauges on the same river within 8 km of a place: 30 within 2%, 38 within 5%,
39 within 10%. Of the five over 5%, two are the Thames at Days Weir, where the gauge's own point snaps to a side
channel. Severn at Montford (8%), Avon at Bathford (15%) and Tone at Bishops Hull (48%) are not explained. A place
should be checked against its gauge before its page is published.

## What it does not do

No arrival times and no pollution moving down a river: the held-out test of arrival times failed
(UPSTREAM-1-TEST-2026-12.md). No verdict on the water. An overflow with no usable record is not counted as quiet.

## River readings and the running river tests

The stored storm holds Environment Agency levels for 28 to 30 December 2026 at seven gauges, some of which the running
river tests score. The page shows them. No model is fitted, scored or tuned on them, and none should be.

## The advice on the page

The build writes the place's rating, official notices and local advice into the data file, and the page words them as
the place page does (`levels.js`, `poorAdvice`; `eatoday.js`, `eaTodayAdvice`).

## Release

Linked from the Upstream section of Ilkley's page. To undo, revert the merge commit, then run a build.

## Counting use

Page views are counted by Cloudflare Web Analytics, which the privacy notice already covers. That gives how often the
page is opened. It cannot tell a first visit from a repeat.

To count repeat use, the action counter needs two names: `waterfrom` (the page opened) and `waterback` (opened again on a
later day, at most once a day for a browser, the same method as `savedback`). The browser would keep one date. That
changes the privacy notice (nineteen actions, and the date kept) and needs the Worker deployed first
(actions/README.md). Not built: it needs approval first.

## To make another place or a newer storm

    uv run --with rasterio --with pillow python scripts/make_water_from.py PLACE_ID --from YYYY-MM-DD --days 3 \
      --network river_network.pkl --state STATE_DIR --dem DEM_DIR --cache CACHE --gauge EA_STATION

The Environment Agency's live service holds about four weeks, so the storm has to be recent.

## Not checked

Safari, a real phone and a screen reader. No swimmer has seen it.
