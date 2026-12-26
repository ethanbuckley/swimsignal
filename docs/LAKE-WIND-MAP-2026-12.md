# The lake map: what the wind crosses (December 2026)

Lake places have a line under the hours, "What the wind crosses on Windermere". Opening it shows the lake, the land round it
and what lies upwind of each part, for the wind at the hour picked above.

## What it shows

- **Water upwind:** the distance across open water to the shore the wind comes from.
- **Land upwind:** how high the land within 3 km upwind stands above the water, as an angle.
- One wind for the whole lake: the hour's forecast speed, gusts and direction. A reader can turn the wind and go back.

## What it does not say

It gives no wind speed for a part of the lake, no wave height, no shelter figure and no verdict on a swim. Since [calmer water](LAKE-CALMER-WATER-2026-12.md), some lakes have a third view that compares parts of the lake with each other. The two
shapes stay apart, because nothing shows that a figure made from both would hold. The page says that little water upwind does
not mean shelter or safety: hills can speed the wind up, and wind off the land pushes floats away from the shore.
Neither shape has been checked as a guide to the wind at a shore.

## Where it is

16 lakes with 26 listed places. The list is `LAKES` in `preview/lakewind.js`, and a test holds it to the files.
No map: Scottish lochs, Hatchmere, Colwick, Cotswold Country Park, Hampstead Heath, the Serpentine, Henleaze, Loughrigg
Tarn, Blea Tarn and Carding Mill. Most have no outline in the lake file used here. Hatchmere has one, but it is only about
four of the 50 m squares wide that the heights come in, too few to draw from.

A few listed points stand on land or in a village: Pooley Bridge is 587 m from Ullswater, and Buttermere's 338 m from its lake. The
map puts each at the nearest water, 15 m in.

## How it is made

`uv run python scripts/wind_exposure/build.py <OS Terrain 50 zip> src/dipcast/site/preview/lakes`

The shapes do not change with the weather, so the files are made once and kept in the repository (1.3 MB). The site build only
copies them. A reader fetches one lake, 55 to 146 kB before compression, and only on opening the map. After a lake place
is added or moved, run it again and add the place to `LAKES`.

`preview/hours.js` passes on the wind at the hour picked (`onWind`). With no hourly file, the map opens and says there is no
forecast to show.

Sources: lake outlines from the Environment Agency and heights from OS Terrain 50, both Open Government Licence v3.0. The
credit is under the map.

## Checked

Widths of 320, 390, 768 and 1,280 px in headless Chrome: no sideways scroll, no script error, no button under 44 px, and no
axe-core failure. A picked hour changes the wind. A direction the reader chose stays when the page is drawn again.
Not checked: Safari, a real phone, a screen reader, and whether readers take "little water upwind" to mean "safe".

Design marks. **New:** the map, its two shapes and the wind dial. **Already decided:** no score, no lake wave height.
