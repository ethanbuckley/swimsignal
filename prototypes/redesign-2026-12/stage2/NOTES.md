# SwimSignal stage 2 prototype: notes

A prototype only. It is not part of the site build, it changes no forecast logic, archive, holdout or Galileo
experiment, and it reads a frozen copy of one real issue (15 December 2026, 21:59 UTC) from `../shared/data.js`.

## Run it

```sh
python3 prototypes/redesign-2026-12/tools/serve.py 8811        # from the repository root; serves byte ranges
open http://localhost:8811/prototypes/redesign-2026-12/stage2/
```

`python3 -m http.server` will not do: PMTiles reads parts of a file (HTTP Range), which that server ignores.

The OpenStreetMap basemap is not committed (1.4 GB). Fetch it once, or the map falls back to its own river map:

```sh
go install github.com/protomaps/go-pmtiles@latest              # or a release binary
sh prototypes/redesign-2026-12/tools/fetch_basemap.sh 14        # writes stage2/tiles/uk-osm.pmtiles
```

Switches for review: `?theme=dark`, `?type=figtree|instrument|archivo`, `?day=0..4`, `?stale` (the page 31 hours
after the issue), `?noosm` (river map only), `?nomap` (the map failing), `?near=54.0,-1.9`.
`type.html` compares the three typefaces.

## What it is

The combination chosen on 16 December 2026.

| Brief | Where it is |
|---|---|
| Desktop home: C's interactive map | `index.html`: map on the right, the day's answers on the left |
| Phone home: personalised briefing, map one tap away | Your places, near you, the timeline, then discovery; the Map tab opens the full map |
| Place pages: A's forecast and charts | Answer, what is changing, five days with the rain-forecast range, conditions, upstream overflows, the past six weeks, accuracy |
| Discovery: B's photography | Shelves by level, lakes and area, with B's rule that a photo goes grey while the risk there is high or very high |
| Map: light, detailed, river-focused | Every river in Great Britain from OS Open Rivers, drawn by size; OpenStreetMap land, woods, water, roads and towns underneath |
| Dark mode: C's style, optional | The moon button or `?theme=dark`; remembered on the device |
| Five-day timeline as the signature | One timeline moves every layer, the panel's lists and counts, and the place's day strip together |

Kept distinct, in words and in marks, never by colour alone:

- **Forecast risk**: filled circle with one to four bars (low to very high), on the map, in lists and on the page.
- **No monitored overflow upstream**: an open teal ring and those words. It is never counted as low.
- **Missing information**: a dashed grey ring and "No forecast"; an overflow with no current reading is a grey
  cross in lists and on the map, and the live line says it "could be spilling unseen".
- **Observed overflows**: triangles pointing down (filled: discharging at the last poll; outlined: stopped in the
  last 48 hours). They are live only: on later days they fade to 18% and the key says why.
- **Official warnings**: a dark red diamond round the place, and a boxed notice above the forecast that says it
  outranks the forecast.

## Decisions against docs/DESIGN.md

- **Map-led desktop home, briefing-led phone home**: new.
- **Self-hosted vector map (MapLibre and PMTiles) instead of OpenStreetMap's raster tiles through Leaflet**:
  reversing "The map" and "A grey map, then blue water". Reason: the brief asks for a detailed river-focused map,
  a timeline that redraws it, and room for Galileo layers. Raster tiles cannot be restyled or joined to river links.
  The light map keeps the decided idea: land quiet, water a muted blue, the markers the only strong colours.
- **Dark map**: reversing "Light only" as an option only. DESIGN.md allows "a deliberate toggle with its own
  palette", which this is (own tokens, its own map style). Light stays the default.
- **Level colours, the teal ring and the grey**: already decided ("Colour": `#3b7d4f`, `#b7791f`, `#c2552a`,
  `#a32d2d`, teal `#4aa39a`, grey `#98a2aa`, and the darker text shades). Paper `#f6f4ee` and brand teal `#0f5a61`
  are the decided values too.
- **Bars inside the level mark** (one to four): new. They make the level readable without colour on the map.
- **Typeface**: already decided, Figtree (8 December 2026). The prototype keeps it; see "Typefaces".
- **One caveat per view, live status before the level, "risk" with every level, no E. coli estimate October to
  April**: already decided, kept.

## The map

### Layers and time

`map.js` keeps a registry. Each layer has a group and a time rule:

- group: `forecast` (modelled), `observed` (measured now), `official` (regulator advice), `context`;
- time: `day` (follows the timeline), `live` (now only, dimmed on other days), `none`.

Moving the timeline calls `update(map, t)` on every layer, so a new layer joins the timeline by registering.
Built now: places, the open place's upstream overflows and path, live overflows. Slots for Galileo, described in
`map.js` and not built because their data does not exist yet:

- **rainfall radar**: group observed, time hour, a raster source per hour under the rivers;
- **river flow**: river links coloured by flow against usual, joined through `feature-state` on the river tiles'
  link number (`i`, from the river network in the data-v1 release), so no tiles need rebuilding;
- **pollution transport**: spill water moving down each link, the same join;
- **uncertainty**: the rain-forecast members' spread as a ring round each place.

The timeline would need an hourly mode for radar and flow; the registry's `time: 'hour'` is reserved for it.

### Files

| File | What | Size | Licence |
|---|---|---|---|
| `tiles/river-basemap.pmtiles` (committed) | 193,040 river links from OS Open Rivers with upstream length; Natural Earth land, lakes and Ireland's main rivers; zoom 0 to 12 | 25.7 MB | OGL v3 (OS); public domain (Natural Earth) |
| `tiles/uk-osm.pmtiles` (not committed) | Protomaps basemap cut to the UK and Ireland, zoom 0 to 14 | 1.39 GB | ODbL, "© OpenStreetMap contributors" |
| `vendor/maplibre-gl.js` 5.24.2 | the renderer | 1,035 KB (269 KB gzipped) | BSD-3-Clause |
| `vendor/pmtiles.js` 4.5.0 | reads tiles from one file by byte range | 19 KB (7 KB gzipped) | BSD-3-Clause |
| `glyphs/` | map label sheets for the three faces | 1.2 MB in all, 75 to 150 KB per view | OFL |

Measured extract sizes for the same box: zoom 12 320 MB, 13 684 MB, 14 1.4 GB, 15 2.8 GB.

### Licensing

- MapLibre and pmtiles.js: BSD-3-Clause, no fees; keep the licence text (`vendor/LICENSE-maplibre.txt`).
- OpenStreetMap data (ODbL): show "© OpenStreetMap contributors" with a link to the copyright page; the map does.
  Share-alike applies to a changed database made public, not to the rendered map. The Protomaps build itself is
  under the same terms.
- OS Open Rivers: Open Government Licence v3, attribution in the credit line.
- No API key, no account and no third-party request at view time if the tiles are served from SwimSignal's own
  hosting. The privacy notice would then lose OpenStreetMap's tile servers as a recipient.

For comparison (read 16 December 2026): CARTO's terms of 29 September 2026 make its free basemaps revocable at
any time and cap commercial use at 1 million tiles a month; OpenStreetMap's own tile servers forbid heavy use and
prefetching. Both are poor foundations for a map that is meant to become the product.

### Hosting and cost

Prices read on 16 December 2026 from each provider's documentation.

- **The river file (25.7 MB)** fits on GitHub Pages (published sites up to 1 GB) and, only just, on Cloudflare
  Pages (25 MiB, 26,214,400 bytes, per file). If it grows past 25 MiB, split it by zoom (the build already makes
  two files and joins them).
- **The OpenStreetMap file (1.39 GB)** fits neither: GitHub Pages caps the whole site at 1 GB, Cloudflare Pages
  caps a file at 25 MiB. GitHub's Pages terms also rule out sites "primarily directed at" commercial transactions
  or SaaS, which matters if SwimSignal sells services later.
- **Cloudflare R2** is the cheapest fit I found. Free each month: 10 GB stored, 1 million writes, 10 million reads,
  and no charge for data sent out. After that: $0.36 per million reads, and storage at $0.0185 per GB-month for
  accounts opened from 1 January 2027.
  - A map view made 7 tile reads (UK view) to 39 (a place, zoomed in) in my tests, so 10 million reads is roughly
    250,000 to 1.4 million map views a month before any charge. 10 million more reads would cost $3.60.
  - 1.4 GB stored is well inside 10 GB, so two versions can sit side by side during an update.
  - It needs a Cloudflare account and a public bucket. The `r2.dev` address is meant for development; a custom
    domain (for example `tiles.swimsignal.co.uk`) needs the domain's DNS on Cloudflare. Both are steps only Ethan
    can take.
- **Fallback**: at zoom 12 the extract is 320 MB, which GitHub Pages could hold with the rest of the site. Streets
  would blur past zoom 12 (MapLibre overzooms), but towns, roads, woods and water stay.

### Upkeep

- **Basemap**: refresh a few times a year. Run `tools/fetch_basemap.sh` against a newer Protomaps build and upload
  the file under a new name, then switch the style's URL, so a half-uploaded file is never served. The mirror used
  here is the build of 30 August 2024. Newer builds (`maps.protomaps.com/builds`, daily; Protomaps asks that they
  are copied, not hot-linked) rename fields (`pmap:kind` became `kind`), so the style needs a small change at the
  first refresh. This container could not reach the newer builds; a GitHub Actions runner can.
- **Rivers**: rebuild only when the river network changes (commands below).
- **Renderer**: MapLibre releases often; pin a version in `vendor/` and update deliberately.

### If the map fails

The panel never depends on the map. With no WebGL or a failed MapLibre load, the map area says "The map could not
load here" and every forecast, list, count and timeline still works (`?nomap`; screenshot 14). With no
OpenStreetMap file the map draws its own river basemap (`?noosm`; screenshot 13).

### Building the river tiles

```sh
# IN_DIR holds river_network.pkl (data-v1 release) and Natural Earth 10 m rivers_europe, land, lakes, lakes_europe
python3 prototypes/redesign-2026-12/tools/make_rivers.py IN_DIR OUT_DIR     # needs geopandas: use the repo's .venv
cd OUT_DIR
# Low zooms: rivers merged by name and size band, shown by upstream length (u, km)
tippecanoe -q -f -o lo.pmtiles -Z0 -z9 --simplification=6 --no-tile-size-limit \
  -j '{"rivers":["any",[">=","u",150],["all",[">=","$zoom",5],[">=","u",40]],["all",[">=","$zoom",7],[">=","u",10]],["all",[">=","$zoom",9],[">=","u",3]]]}' \
  -L rivers:rivers_lo.geojsonl -L land:land.geojsonl -L lakes:lakes.geojsonl
tippecanoe -q -f -o hi.pmtiles -Z10 -z12 --simplification=5 --no-tile-size-limit \
  -L rivers:rivers_hi.geojsonl -L land:land.geojsonl -L lakes:lakes.geojsonl
tile-join -q -f -o river-basemap.pmtiles --attribution='Rivers: contains OS data © Crown copyright and database right 2026 (OS Open Rivers, OGL v3). Land, lakes and Irish rivers: Natural Earth.' lo.pmtiles hi.pmtiles
```

tippecanoe's per-feature `"tippecanoe":{"minzoom":n}` key left one feature per tile in version 2.49; the `-j`
filter above avoids it. Rebuilt from scratch on 16 December 2026 with these commands: 193,048 links, 15 seconds,
25,734,743 bytes against the committed 25,744,493 (the merge of low-zoom lines differs slightly).

## Typefaces

`type.html` sets the same forecast in each face (screenshot 15). Measured from the files served here:

| | Figtree | Instrument Sans | Archivo |
|---|---|---|---|
| File (Latin and Latin Extended, variable weight) | 25 KB | 45 KB | 56 KB |
| x-height / capitals (em) | 0.50 / 0.70 | 0.51 / 0.72 | 0.53 / 0.69 |
| Width of "River Wharfe, Burnsall" (em) | 9.58 | 10.21 | 10.28 |
| Tabular figures, Welsh ŵ ŷ, OFL | yes | yes | yes |

My recommendation is to keep Figtree. It is the decided face, the smallest file and the narrowest, which helps
long place names in the panel and labels on the map. Instrument Sans reads plainer and more technical, which suits
"scientifically credible", at 20 KB more and 7% more width. Archivo has the largest x-height, which helps small
map labels, but it is the heaviest file and the widest. The differences are small at these sizes; this is a
judgement of tone, not of legibility.

One finding for the live site: its `Figtree-latin.woff2` lacks ŵ and ŷ, so Welsh names would fall back to another
font. The prototype's files cover Latin Extended (`fonts/README.txt`).

## Tests

Run on 16 December 2026 in headless Chromium (Playwright) with a software GPU (SwiftShader), against the local
server. Scripts are not committed; the method is below so it can be repeated.

### Accessibility

- **axe-core 4.14.1**, WCAG 2.0, 2.1 and 2.2 A and AA plus best practice, on 14 views (desktop home, place, dark
  place, dark home, official advice, area; phone home, place, map, search, no monitored overflow, older forecast;
  map failed; typefaces): **no violations** after fixes. Fixed on the way: a definition list with stray `div`s,
  the map's credit links shown only by colour, missing `main` landmark on phones, a duplicate landmark name, a
  low-contrast specimen colour.
- **Keyboard**: "Skip to the forecast" and "Skip to the five-day timeline" are the first two stops. The timeline is
  a radio group: arrow keys change the day and the whole map follows. Skip links no longer change the address
  (they had sent a reader on a place page back to the home page).
- **Not by colour alone**: levels carry one to four bars and a word; the open ring, dashed ring, triangle and
  diamond each have their own shape and words.
- **Contrast on the map** (computed, axe cannot see into the canvas): labels 5.2:1 to 12.9:1 on every land colour;
  river names 4.4:1 to 5.6:1. The ochre, teal and grey marks are 2.4:1 to 3.3:1 against pale land by themselves,
  so every mark has a white ring and a faint dark hairline round it, and the label beside it gives the level.
- **Reduced motion**: map flights jump instead of fly; playing the timeline steps more slowly.
- **Not tested**: screen readers by hand, Safari and Firefox, real phones, 200% zoom.

### Performance

Local server, no compression (real hosting gzips scripts and data). Cold load, cache empty.

| View | First paint | Panel ready | Map tiles loaded | Day change, map settled | Transferred |
|---|---|---|---|---|---|
| Desktop home, no throttling | 76 ms | 0.45 s | 1.2 s | 0.39 s | 5.2 MB |
| Desktop place | 64 ms | 0.35 s | 1.2 s | 1.5 s (tiles still arriving after the flight) | 4.9 MB |
| Phone home, CPU slowed 4 times | 136 ms | 0.79 s | 1.1 s | 0.38 s | 5.2 MB |
| Phone map, CPU slowed 4 times | 0.50 s | 0.92 s | 1.8 s | 0.36 s | 2.9 MB |
| Phone home, 9 Mbit/s and 80 ms latency, CPU slowed 4 times | 0.44 s | 2.5 s | 4.5 s | 0.38 s | 4.4 MB |

Where the bytes go on the desktop home: discovery photos 2.45 MB (33 files, full size from `guides/photos/`),
MapLibre 1.04 MB (269 KB gzipped), the frozen data file 1.02 MB (186 KB gzipped), OpenStreetMap tiles 254 KB in 7
reads, river tiles 84 KB in 5 reads, one label sheet 73 KB, the font 25 KB. Production would want 400 px photo
thumbnails (about 20 KB each); with those and compression the same view would be about 1.6 MB, most of it
thumbnails that could wait until they are scrolled into view. A day change redraws every layer in under 0.4 s on a software GPU.

## Known gaps

- The data is one frozen issue; "now" is fixed at 55 minutes after it.
- River levels are fetched for four places only (`../shared/levels.js`).
- The OpenStreetMap extract is from August 2024.
- OS Open Rivers covers Great Britain only. On the island of Ireland the river map has Natural Earth's main rivers,
  and the OpenStreetMap basemap adds its own water at closer zooms.
- The upstream table on a place page shows up to 8 overflows (weight 0.5% or more, or discharging now), from the
  15 largest the data file keeps for each place.
- No hourly timeline yet, so the Galileo slots stay empty by design.
