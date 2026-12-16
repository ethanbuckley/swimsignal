# SwimSignal stage 2 prototype: notes

A prototype only. It is not part of the site build, it changes no forecast logic, archive, holdout or Galileo
experiment, and it reads a frozen copy of one real issue (15 December 2026, 21:59 UTC) from `../shared/data.js`.

## Run it

```sh
python3 prototypes/redesign-2026-12/tools/serve.py 8811        # from the repository root; serves byte ranges
open http://localhost:8811/prototypes/redesign-2026-12/stage2/
```

`python3 -m http.server` will not do: PMTiles reads parts of a file (HTTP Range), which that server ignores.

The OpenStreetMap basemap is not committed (320 MB to zoom 12, the default since stage 3; 1.4 GB to zoom 14).
Fetch it once, or the map falls back to its own river map:

```sh
go install github.com/protomaps/go-pmtiles@latest              # or a release binary
sh prototypes/redesign-2026-12/tools/fetch_basemap.sh           # zoom 12, writes stage2/tiles/uk-osm.pmtiles
sh prototypes/redesign-2026-12/tools/fetch_basemap.sh 14        # the 1.4 GB file, for comparison
python3 prototypes/redesign-2026-12/tools/split_basemap.py      # light first file + regional files in stage2/tiles/region/
```

Switches for review: `?theme=dark`, `?type=figtree|instrument|archivo`, `?day=0..4`, `?stale` (the page 31 hours
after the issue) or `?stale=N` (N hours after), `?osm=z12|z14` (reads `tiles/uk-osm-z12.pmtiles` or
`tiles/uk-osm-z14.pmtiles`), `?osm=single` (the one file even when `tiles/region/` exists), `?nolite`, `?noosm` (river map only), `?nomap` (the map failing), `?near=54.0,-1.9`.
`type.html` compares the three typefaces. To see the first-time setup again, clear the site's local storage.

## Stage 3 (16 December 2026)

Ethan approved stage 3 on 16 December: keep Figtree and the combined direction, trial the 320 MB map first, and
refine the look, the forecast hierarchy, the photographs, the map's clutter and the first visit. He also asked
for the stale-forecast fault to be fixed. Screenshots: `../screenshots/stage3/`.

| Ask | What changed | Against docs/DESIGN.md |
|---|---|---|
| Stale forecasts must not look fresh | "Now" comes from the real clock, not the issue. Days before today show as "Past" and cannot be picked. The live wording, the blue live dot and "Now" appear only when the overflow poll is under 6 hours old. Otherwise: a red clock on the issue line, "Today: forecast only, live status too old", "Last overflow poll 21:56, 31 h ago: too old to use". A river-level reading over a day old shows no figure and says when it was read. The browser title names the real today. | Already decided: the 6-hour feed rule (`drawnStatus`), "Forecast only", "too old to use" and the day-old reading rule (`outingFresh`). Applied here. |
| Make the risk the focal point | The answer is the page's one card: its top edge in the level colour, a 54 px mark, the risk word at 42 px (38 on a phone), a thicker four-step scale, then the action. A label at its top right says where the level comes from: "Live status and forecast", "Forecast", "Forecast, less certain", "Forecast only" or "Issued 31 h ago". | The one card: already decided ("One white surface per page"). The 42 px risk word: new, beyond the decided six sizes (the headline level was 30). Reason: Ethan asked for the risk to be unmistakable. Approved by Ethan on 16 December. |
| Type and spacing | The six decided sizes (13, 15, 17, 20, 30, 36). Section headings in ink at 17 px, not 13 px grey. Titles at 30 px, weight 750; the date on the home page at 36 (30 on a phone). About 38 px between sections. | Already decided (fifth round: six sizes; 32 to 40 px between sections). Stage 2 had drifted to 21, 28 and 34. Page titles are 30 rather than the decided 36 on a wide screen, because the panel is 432 px wide. |
| Stronger brand | The site's own drawn fells (`icons/fells-wide.webp`, 26 KB, no licence needed) behind the day on the home page, with "Sewage pollution risk where you swim" above the date in teal. A heavier wordmark. | Already decided: the picture of the fells has been the motif since 2 October 2026. The river line stays off the pages, as decided then. |
| Better photographs (B) | A place opens with its photograph across the panel (196 px; 210 px on a phone), credited on the picture and in full at the foot of the page. It loses its colour while the risk is high or very high. Places without one show the drawn fells. Area pages open the same way. Discovery cards are larger (232 px, 5:4) with the credit on each picture, which stage 2 lacked. The map's hover card shows the photograph. | New: a photograph at the top of a place page. The live site's opening is the drawn fells. The greyscale rule comes from prototype B. Approved by Ethan on 16 December. |
| A cleaner map | Place marks no longer overlap: when two collide, the map keeps official advice first, then saved places, then the worse level. Names appear from zoom 9 and level words from zoom 11. Overflows that are not discharging appear from zoom 11. River lines no longer cross lakes once the basemap is drawn. An area page fits the map to the area. | New. |
| A more expressive timeline | Each day has a column. For one place it fills to the day's score in the level colour. For all places it stacks the level counts. One sentence above says how the week moves ("Very high risk today, high risk tomorrow, moderate risk on Thursday, then high risk again from Friday."). The phone place page uses the same strip. | New. The five days as the signature: Ethan's stage 2 choice. |
| Better first visit | The example "Your places" are gone. A first visit asks "Where do you swim?" and offers "Near me", "Search by name" or an area. An area lists its places with Save buttons, and on a wide screen the map moves to it. Saved places then lead the page. Saving stays on the device, with no account. | New. Saving on the device: already decided. |

Also fixed: past days in the timeline had too little contrast; keyboard focus now moves to the new page's heading
after a link (it was left on the page body); "On Saturday, Saturday 19 December" now reads "Saturday 19 December".
Discovery photographs now load only when they are about to be seen.

### Second round (16 December 2026)

Ethan reviewed the stage 3 screenshots the same night. He approved both departures from DESIGN.md (the 42 px risk
word and the photograph at the top of a place page), approved an isolated, no-cost, reversible test deployment of
the 320 MB map that leaves production alone, and asked for four things: show conflicting live readings
prominently, make the home page more distinctive, test Firefox, mobile, accessibility and performance, and keep
this PR unmerged.

| Ask | What changed | Against docs/DESIGN.md |
|---|---|---|
| Live readings that disagree with the forecast (Windermere: low risk, while 1 overflow upstream is discharging and 1 is not reporting) | When today's forecast is low or moderate and an overflow upstream is discharging, or a monitor upstream is not reporting, the answer card opens with a red-edged box above the level: "Live readings show a spill upstream, polled 21:56". It names each overflow with its distance, how long its water takes to arrive and its weight, and names the monitors that are not reporting. The card's label says "Live readings disagree", and the level reads "Low risk from sewage spills, in the forecast". The same disagreement shows in lists (a red triangle and "1 overflow upstream discharging now"), in the week sentence, in the map's hover card, and on the map as a red triangle on the place's mark (with a key row). The forecast itself is unchanged. In the frozen issue 26 of 142 places show the box: 15 with a spill upstream, 11 with monitors not reporting. | Already decided: live status comes before the level. The box, the badge and the wording: new. |
| A more distinctive home page | The masthead is the drawn fells at dusk (the same picture recoloured, 18 KB), with the date in white and three figures: places at low risk, places at high or very high risk, and overflows discharging at the last poll. The live figure shows only while the poll is fresh; otherwise "–, live overflow status too old". A favicon from the logo. | The fells: already decided (the motif). The dusk colouring and the figures: new. |

### Third round: test deployment and simpler live readings (16 December 2026)

Ethan made a public test repository, [swimsignal/swimsignal-map-test](https://github.com/swimsignal/swimsignal-map-test),
and switched its Pages source to GitHub Actions. Its workflow cuts the 320 MB file (zoom 12) from the Protomaps
build on each run, because the file is too large to commit, adds a `robots.txt` that disallows everything and a
`noindex` tag, and publishes this prototype with the guide photos as a Pages site:
<https://swimsignal.github.io/swimsignal-map-test/prototypes/redesign-2026-12/stage2/>. Production, its repository
and its Pages site are untouched. It costs nothing: Pages and Actions are free for a public repository.
**To remove it, delete the repository** (Settings, Danger zone); that also removes the site.

Results, measured from the Mac's built-in browser in London on 16 December, 03:00 to 03:15 UTC:

- **The build works.** The cut took 70 seconds and the 320 MB file published without complaint (the published
  site is 355 MB, under the 1 GB limit). The first run failed only because Pages was not yet switched on.
- **Range reads work.** Every read of the map file came back 206 with `accept-ranges: bytes` and the right
  `content-range`, through Fastly (`x-served-by: cache-lhr-...`), `cache-control: max-age=600`. The map renders.
- **The first read after a quiet spell is slow.** The first read of a freshly deployed file took 7.5 s once and
  10.6 s the second time (`x-cache: MISS`). Every later read, anywhere in the file, took 11 to 25 ms (`HIT`),
  including reads 300 MB in. Ten minutes later, once `max-age=600` had run out, the first read was a `MISS` again
  and took 6.1 s; the reads after it were `HIT`s at 15 to 18 ms. The pattern fits Fastly fetching the whole file
  again whenever its cached copy is more than 10 minutes old, though the timings alone cannot prove that. So in
  each Fastly location the first visitor once the copy is 10 minutes old, not only after a deploy, waits about 6
  to 11 s for the basemap. The page, the rivers and every forecast in the panel appear without waiting for it.
- **A query string does not dodge the cache**: `?cold=...` on the file was still a `HIT`, so Pages ignores the
  query for caching.
- **Bytes per visit match the local trial.** Opening River Wharfe, Burnsall and zooming in to 13, 14, a pan and 15
  made 48 map reads, 2.0 MB from the 320 MB file and 0.5 MB of river tiles; the whole page read 3.2 MB. The
  median map read took 42 ms. The local trial measured 2.4 MB for the same steps.
- **Not measured**: whether Fastly drops the file sooner than 10 minutes when its cache is busy, and timings
  from other regions. Render timings here are not reliable: the browser pane was hidden, which pauses drawing.

What this means for production: the 320 MB file can live on Pages at no cost, and it works, but the basemap
will often be slow to appear while traffic is light, because Pages fixes the cache time at 10 minutes and it
cannot be changed there. Traffic should not keep it warm: the `age` header counts from when the copy was fetched,
so the copy runs out every 10 minutes however busy the site is. Two further points apply whatever is chosen: the file
should not be rebuilt and redeployed every 30 minutes with the forecast (each deploy also clears the cache and
uploads an extra 320 MB), so it belongs on a separate Pages site that redeploys only when the map changes; and
the ways to shorten the wait are untested and Ethan's to choose: a host with a longer cache, such as Cloudflare R2,
or smaller regional files, which a cache could fetch faster. None of them is done.

Ethan also asked (16 December, 02:58) to simplify the live-readings box and move model weights out of it:

| Ask | What changed | Against docs/DESIGN.md |
|---|---|---|
| Simpler words; no model weights in the box | The box now says what the monitors show in two short sentences: "Near Sawrey sewage works overflow (7 km upstream) has been spilling since 18:59." and "1 of 2 monitors upstream is not sending readings, so that overflow could be spilling unseen." The note under them is shorter. Travel times and model weights moved into a closed "How the forecast counts these overflows" section, with DESIGN.md's definition of weight. "polled" became "checked". The upstream table's column says "Model weight", DESIGN.md's term. | The box: new (round 2). The weight term and its definition: already decided (30 October 2026). |

axe-core finds no violations on the 22 usual views, and none on the Windermere page with the new section open
(phone, and desktop in the dark theme).

### Fourth round: regional map files (16 December 2026, midday)

Ethan chose to trial smaller regional files first, with progressive loading and a light first basemap, keeping
forecasts available at once, the £0 limit and production unchanged.

**What changed.** `tools/split_basemap.py` cuts the 320 MB file into `tiles/region/`:

- `light.pmtiles`, zooms 0 to 8 for the whole map, 8.5 MB. The first view of the map reads only this file.
- 58 regional files for zooms 9 to 12: one per square of the zoom-7 tile grid, or of the zoom-8 grid where a
  zoom-7 square came to more than 20 MB (London, the Midlands, the North West). Largest 17.8 MB, median 4.4 MB,
  311 MB in all. `index.json` lists them.
- Each tile from zoom 9 to 12 lies inside exactly one square. Checked: the files hold 43,695 tiles between them,
  the same as the single file.

`map.js` reads the light file for zooms 0 to 8 and, above that, the file for the square that holds each tile, so
a visitor only touches the light file and the files for the area in view. While a regional file loads, the river
file's own land and lakes (Natural Earth, already loaded with the rivers) are drawn underneath, so the coast and
the largest lakes show at no extra download; smaller lakes such as Windermere appear only with the street map.
`?osm=single` uses the single file; with no `tiles/region/` the map uses the single file as before.
`?nolite` leaves out the land underneath (to measure it). The test site serves both sets.

**Results on the real host** (Mac's built-in browser, London, 16 December, 12:00 to 12:10 UTC, minutes after a
deploy, so every file started cold):

| File | Size | First read (cold, `MISS`) | Next read (`HIT`) |
|---|---|---|---|
| Regional, small | 1.4 MB | 0.11 s | 13 ms |
| Regional, median | 3.9 MB | 0.21 s | 13 ms |
| Light first file | 8.5 MB | 0.33 s | 13 ms |
| Regional, largest | 17.8 MB | 0.51 s | 16 ms |
| River file | 26 MB | 0.65 s | 15 ms |
| Single file | 320 MB | 9.2 s | 14 ms |

- Jumping the map to three areas nobody had loaded (Dartmoor, mid Wales, Norfolk, zoom 11) read one regional file
  each; its first read took 0.25 to 0.92 s and the view settled within about 1 s.
- **Bytes per visit are the same.** The Burnsall session (open the place, zoom to 13, 14, pan, 15), run with the
  same script on both: 973 KB of street map from the regional files against 961 KB from the single file, plus
  about 0.24 MB of river tiles either way. The first view of the whole map read 366 KB from the light file.
- The forecast panel does not wait for the map. Locally, with every regional file held back for 8 s, the place
  page showed its answer in 0.47 s, and the map showed rivers, marks and land within 3 s.
- axe-core: no violations on the 22 usual views.

**What it means.** The wait after the 10-minute cache runs out falls from 6 to 11 s to under 1 s in these
tests, because the cache only has to fetch the small file for one area. The cost: about 60 files to publish
instead of one, a build step of under a minute, and twice the storage while both sets are kept. On Pages the
site stays well under 1 GB with one set (about 355 MB, as now). Not measured: other regions of the world, phones on
mobile networks, and how often real visitors meet a cold file.

### Fifth round: towards production (16 December 2026, afternoon)

Ethan's list of 16 December, 12:28. The audit is in `../PRODUCTION-READINESS.md`. Each change is marked as new,
already decided, or reversing, as AGENTS.md asks.

- **Compare (`#/compare`)**. New design; the idea and the phone fold are the live Saved page's "Compare your spots" (DESIGN.md). Up to three saved
  places side by side: five days, live overflow status, official advice, water temperature, river level and what
  each level rests on. No column is called the best. A missing value says "Not known". The home page links to it
  once two places are saved. On a phone the place choices fold away, as decided for the live page on 6 November (DESIGN.md).
- **Morning summary line**. New. Above "Your places", on today's forecast only: "Since yesterday: N up, N down,
  N unchanged", and how many saved places have live readings that disagree with the forecast. It counts the same
  change marks each row already shows.
- **Labels for where a figure comes from**. Kinds already decided by the live compare table (`vt`: measured,
  estimate, none, stale); "Forecast" and "Official" are new. Each label is a word plus a shape, never colour alone,
  with a "What the labels mean" key. "estimate" is shown as "Modelled". Used in Conditions and Compare.
- **The thin line on the five-day chart**. Brought in line with a decision (DESIGN.md, 7 December): days 3 to 5
  only, none where the three forecasts agree or where spills do not set the level, and the methods page's own
  words. Stage 3 drew it from day 2 and said when the bar fell outside it; both are removed.
- **Accuracy (`#/accuracy`)**. New design over the live accuracy page's own counts, frozen in
  `../shared/accuracy.js` (read 16 December 11:59 UTC; 50 days, 264,492 overflow-days). Lead, company and
  reliability counts each add up to the live totals (checked). It links to the live page for method and E. coli.
  The place page's "How accurate it has been" link now opens it.
- **Not done, on purpose**: forecast change alerts. The live site sends them through its alert service; the
  prototype has no service worker, and a button that does nothing would invent a feature.

New words for Ethan to check: the label names and key, the summary line, and the compare and accuracy text.

**Tests.** axe-core 4.14: no violations on the 22 usual views, nor on compare and accuracy (phone, dark desktop,
label key open). Firefox 162 and WebKitGTK 2.52.6: compare, accuracy and place pages draw with no script errors and
the regional map loads. Not tested: real phones and screen readers.

### Sixth round: live coverage words (16 December 2026, late afternoon)

Ethan approved the direction of the six labels and the spill-only accuracy explanation (16 December, 14:48), and
asked for one fix, marked new here: how live overflow status reads when monitors are missing. One helper,
`SS.liveCover` in `../shared/model.js`, now feeds the compare cell, the place page's live line and source label,
the conflict box and the list and map flags.

- **No monitors reporting**: "No monitors reporting (5 upstream)", labelled Not known. Never "Measured" and never
  "None discharging". The place page says the level comes from the forecast alone.
- **Some missing**: "No discharge reported by the 15 of 16 monitors reporting; 1 is not reporting".
- **All reporting**: "No discharge reported by all 5 monitors".
- **Status missing from the feed** (no discharge count): "Live status not available", labelled Not known.
- **Low or moderate forecast with missing readings**: the conflict box says "Live readings are missing" or "are
  incomplete"; with a spill, "show a spill upstream", as before.
- **Stale live data** still comes first: "Live status too old", and no live claim anywhere.

Tested with a script that sets each state (none, some, all reporting, a spill, no count) on a low and a very high
place, with fresh and 8-hour-old data: 20 cases, words as above, no script errors. axe-core: no violations on the
compare, accuracy, place and home views. The live preview's own "Live readings upstream" row says "None spilling"
when some monitors are missing; that is production code and is unchanged here.

### The 320 MB map trial

Both files are cut from the same Protomaps build (30 August 2024): `uk-osm-z12.pmtiles` is 319,774,714 bytes,
`uk-osm-z14.pmtiles` 1,391,459,780 bytes. A middle file to zoom 13 is 684 MB. Side-by-side pictures are in
`../screenshots/stage3/map-trial/` (Burnsall at zooms 12 to 15, Waterhead, Llanberis).

- **Up to zoom 12** the two maps are the same.
- **At zoom 13** the 320 MB map has fewer footpaths.
- **At zooms 14 and 15** it has no buildings, most footpaths and lane names are gone, and lines are drawn from
  coarser data, so they look smoother. Water, woods, main roads, towns and villages stay. The river lines and the
  marks come from SwimSignal's own files, so they are the same on both.
- **Bytes per visit are about the same**: a session that opens a place and zooms in to 15 read 49 tiles (2.4 MB)
  from the 320 MB file and 58 tiles (2.3 MB) from the 1.4 GB file. The bigger file costs storage, not traffic.
- **Speed**: settled in 1.8 to 2.7 s (320 MB) and 1.9 to 3.3 s (1.4 GB) on a software GPU. No clear difference.
- **Range requests on the live host**: swimsignal.co.uk is on GitHub Pages (its deploy job runs; the Cloudflare
  one is skipped). A test from the Mac's browser on 16 December: it answers byte ranges with 206 and
  `accept-ranges: bytes`, through Fastly, cached for 10 minutes: about 110 to 120 ms uncached and 10 to 17 ms
  cached for a 1 KB range of a photo. The 320 MB file itself was tested on a separate Pages site: see the third round above.
- **GitHub Pages limits** (read 16 December): 1 GB per published site, a soft limit of 100 GB of traffic a month,
  and no sites mainly for commercial transactions or SaaS. The live site's last build artifact is 82 MB, so the
  320 MB file fits (about 400 MB in all) and the 1.4 GB file does not. At 2.5 to 3 MB per exploring visit, 100 GB
  is roughly 35,000 to 40,000 such visits a month; most visits read far fewer tiles. Each Pages build also
  uploads the whole site, so a 320 MB file adds that upload to every build (the site builds every 30 minutes)
  unless the map is deployed separately.

**Recommendation**: use the 320 MB file now. It fits GitHub Pages at no cost, and nothing a swimmer needs is lost
up to zoom 13. If footpaths to the water matter at street level, the 684 MB file to zoom 13 still fits under
1 GB. Cloudflare R2 stays the route for the 1.4 GB file, and it is not enabled, as asked.

### Testing in stage 3

- **axe-core 4.14.1**, same rules as stage 2, on 19 views: the 14 from stage 2 plus the older forecast on a
  desktop place page, the first-time setup on a phone and on a desktop after saving, the 8-hour-old forecast on
  a phone, and the dark area page. No violations.
- **WebKit**: WebKitGTK 2.52.6 (the engine family Safari uses) through its WebDriver, at 1440 and 447 px wide (the
  narrowest its window goes). Home, place, older forecast and area pages render as in Chromium, with the vector
  map, PMTiles range reads, Figtree and the timeline, and no script errors.
- **Firefox**: not tested. Ubuntu ships it only as a snap here, and Playwright's own Firefox download is not
  allowed in this environment.
- **Keyboard**: the tab order on a place page runs the two skip links, the wordmark, search, the breadcrumbs, Save, Share, then the rest of the page.
  Arrow keys on the timeline change the day. In the first-time setup, Enter on an area lists its places and
  keeps focus on the area; Save keeps focus on the same button after the list redraws.
- **Screen-reader tree** (Playwright's accessibility snapshot, not a screen reader): the answer is a region named
  by its level ("Moderate risk from sewage spills"); each day is a radio named with its date and level; the
  setup's Save buttons are named with the place ("Save Bassenthwaite Lake").
- **Slow connection** (9 Mbit/s, 80 ms latency, phone CPU slowed 4 times): see the performance table.

Second round:

- **Firefox 162** (the conda-forge build, driven by geckodriver 0.37.1) on a virtual display with software
  WebGL, at 1440 px and 500 px wide (its narrowest window): home, Windermere, the older forecast and Yorkshire
  render as in Chromium, with the vector map, range reads, Figtree, the timeline and the conflict box, and no
  script errors. Headless Firefox without WebGL showed the map-failed message, with the forecast intact.
- **WebKitGTK 2.52.6** again on the Windermere page: no errors.
- **Lighthouse 12, mobile preset** (simulated slow 4G and a CPU 4 times slower), with text files gzipped as GitHub
  Pages serves them (`tools/serve.py` now does this): performance 74, accessibility 100, best practices 96 on
  both the home page and a place page. First paint 0.9 s, largest paint 4.2 s, total blocking time 0.5 s, layout
  shift 0. Most of the blocking time is MapLibre starting (3.1 s of script time at that CPU, on a software GPU).
  The one best-practice miss was a missing favicon, now added. Without gzip the same run scored 42 (first paint
  6.6 s), which is why compression matters on the real host.
- **Reflow at 320 px wide** (WCAG 1.4.10, the same as 400% zoom on a 1280 px screen): nothing wider than the
  screen on home, two place pages, the older forecast, an area, search and the map.
- **Windows high-contrast mode** (forced colours, emulated): the timeline columns, scale and level marks keep their
  colours, controls get edges, and the chosen day and area use the system highlight. Before the fix the timeline
  columns and the chosen day disappeared.
- **axe** on 22 views (the 19 above plus Windermere on a desktop and a phone, and the Cumbria area): no
  violations. It caught one fault on the way: the search page's title had turned white with the new masthead.

**Needs physical devices** (not possible here): Safari on an iPhone and an iPad (WebKitGTK is close but not the
same browser), VoiceOver on iOS and macOS, TalkBack on Android with Chrome, Firefox on desktop and Android,
touch gestures on the map (pinch, two-finger pan), the map's GPU memory with the 320 MB file on an older phone,
outdoor glare on the light theme, and "Near me" with a real location prompt.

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
- **Fallback, now the default**: at zoom 12 the extract is 320 MB, which GitHub Pages can hold with the rest of the
  site. See "The 320 MB map trial" under stage 3 for the comparison and the recommendation.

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
- **Not tested in stage 2**: screen readers by hand, Safari and Firefox, real phones, 200% zoom. See stage 3.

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

Stage 3, same method, with the 320 MB map file:

| View | First paint | Panel ready | Map tiles loaded | Day change, map settled | Transferred |
|---|---|---|---|---|---|
| Desktop home, no throttling | 60 ms | 0.32 s | 0.90 s | 0.35 s | 2.8 MB |
| Desktop place, no throttling | 60 ms | 0.31 s | 1.1 s | 0.39 to 0.47 s (after the flight) | 5.6 MB |
| Phone home, CPU slowed 4 times | 128 ms | 0.67 s | 1.0 s | 0.39 s | 2.8 MB |
| Desktop home, 9 Mbit/s and 80 ms latency | 0.43 s | 2.4 s | 3.5 s | 0.37 s | 2.8 MB |
| Phone home, 9 Mbit/s, 80 ms, CPU slowed 4 times | 0.46 s | 2.5 s | 3.7 s | 0.40 s | 2.8 MB |

The home page dropped from 5.2 MB to 2.8 MB because discovery photographs now wait until they are near the
screen. Before that change, on the slow connection the desktop panel took 3.5 s.

## Known gaps

- The data is one frozen issue; "now" is fixed at 55 minutes after it.
- River levels are fetched for four places only (`../shared/levels.js`).
- The OpenStreetMap extract is from August 2024.
- OS Open Rivers covers Great Britain only. On the island of Ireland the river map has Natural Earth's main rivers,
  and the OpenStreetMap basemap adds its own water at closer zooms.
- The upstream table on a place page shows up to 8 overflows (weight 0.5% or more, or discharging now), from the
  15 largest the data file keeps for each place.
- No hourly timeline yet, so the Galileo slots stay empty by design.
