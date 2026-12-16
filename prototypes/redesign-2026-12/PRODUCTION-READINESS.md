# Redesign: production-readiness audit (16 December 2026)

Ethan asked (16 December, 12:28) to move the redesign towards production readiness in the isolated prototype, and
for an audit covering performance, accessibility, browser compatibility, feature parity, SEO, failure behaviour and
migration risks. Production is unchanged. PR 1025 stays unmerged.

**The short answer: the prototype is not a production candidate on its own, and should not replace the live pages
as it is.** It is a design and a set of tested parts. The live swimmer pages (`src/dipcast/site/preview/`, about
3,800 lines, plus about 45 shared scripts) do many things the prototype does not. The safe route is to bring the
prototype's design and its new parts into the live pages, one part at a time, behind the existing preview switch.
That route is set out at the end.

## What the prototype now has

| Ethan's list | In the prototype | Notes |
|---|---|---|
| Fast regional maps, progressive loading | Done | Light 8.5 MB first file, 58 regional files. A region's first read took 0.1 to 0.9 s on the test host, against 9.2 s for the single 320 MB file. NOTES.md, fourth round. |
| Personalised morning briefing | Done | "Your places" with each place's change since yesterday, and a new first line: "Since yesterday: 1 up, 3 unchanged. 1 with live readings that disagree." |
| Saved locations | Done | Saved on the device only. First-time setup by area. |
| Interactive five-day forecasting | Done | The timeline drives the map and the panel; arrow keys move between days. |
| Uncertainty and explanations | Done, aligned | The five-day chart's thin line now follows the decided rule (DESIGN.md, 7 December): days 3 to 5 only, none where the three forecasts agree or where spills do not set the level, and the methods page's own words. The live-readings box and its closed "How the forecast counts these overflows" section explain disagreements. |
| Location comparisons | New this round | `#/compare`: up to three saved places, five days, live overflow status, official advice, water temperature, river level and what each level rests on. Every cell says something; a missing value says "Not known". No column is called the best. Modelled on the live "Compare your spots" (DESIGN.md), with fewer rows. |
| Forecast change notifications | Not in the prototype | The live site already sends alerts through its alert service (`preview/alerts.js`, web push, one setting shared with the main pages). The prototype has no service worker or alert service, and showing a button that does nothing would invent functionality, so it is left out. In production the design would reuse `alerts.js` unchanged. |
| Accessible mobile interactions | Tested | Phone layouts at 320 to 430 px, 44 px targets on new controls, focus moves to the heading after a route change, the compare choices fold on a phone (the live page's finding of 6 November). |
| Historical accuracy page | New this round | `#/accuracy`: the live accuracy page's main counts in this design, from a frozen copy (`shared/accuracy.js`, read 16 December 11:59 UTC; the counts add up to the live totals, checked). Spills warned of and warnings that came true, overall, by day ahead and by company, and a reliability chart with its table. It links to the live page for the method and the E. coli checks. |
| Observed, modelled, official, missing | New this round | One label system, in words and a shape, never colour alone: Measured (filled dot), Forecast (open arc), Modelled (half dot), Official (diamond), Not known (dashed ring), Too old (open ring). Used in Conditions and Compare, with a "What the labels mean" key. The kinds are the live compare table's own (`vt`: measured, estimate, none, stale), plus forecast and official. |

## Feature parity with the live swimmer pages

What the live preview pages do that the prototype does not. "Port" means: keep the live code and give it the new
design; do not rewrite it.

| Live feature | Prototype | What production needs |
|---|---|---|
| Search by postcode, river, town | Name, river and area only | Port the live search (postcodes file, waters list). |
| Alerts for saved places (web push) | None | Port `alerts.js` as it is. |
| Plan a swim (outing planner, bus and train, toilets and parking, accessible toilet) | None | Port `plan.js`, `outing.js` and their data. |
| Your swims (a private log), From swimmers (reviews) | None | Port. |
| The record here (past levels, samples by river group) | Past levels chart and E. coli samples, from frozen data | Port the live record code; the prototype's charts are a design for it. |
| "This point": a forecast for any point clicked on a river | None | Port `anypoint.js`; the MapLibre map would need the same click route. |
| Bathing waters SwimSignal does not forecast | None | Port the list. |
| Conditions: thunder, UV, sheltered shore (decided 7 December) | None | Port `answer`/`condsHtml` fields into the Conditions block. |
| Share this list | Share one place only | Port. |
| Compare: rating, samples, algae, access rows, and a shared link that opens the comparison (`&compare=`) | Fewer rows, no shared link | Keep the live `compareTable` and give it the new labels and rows. |
| Offline copy (service worker, manifest) | None | Keep the live worker; check it caches the new files and does not cache the map files. |
| Welsh place names (ŵ, ŷ) | Same gap as live: the Figtree file lacks them (found 16 December) | Fix the font subset for both. |
| Live data | A frozen issue (15 December 21:59) in one 1 MB script | Read the build's own files, per place where possible (see Performance). |

## Performance

Measured on 16 December unless said. Local figures are from the container with gzip, as Pages serves.

- **Lighthouse, mobile, local**: performance 74, accessibility 100, best practices 96; first paint 0.9 s, largest
  paint 4.2 s, blocking time 0.5 s, layout shift 0. Not measured on the real host: the container cannot reach it.
- **The heaviest parts**: MapLibre 277 KB gzipped (1.06 MB raw), the frozen data 197 KB gzipped (1.05 MB raw),
  app and map code 29 KB, styles 8 KB. The live preview loads its map library (Leaflet) only when a map is opened.
  **Production should do the same on phones**: load MapLibre only for the Map tab and the place map, so a phone's
  first view carries no map code. The desktop layout is map-led, so it loads it at once.
- **Data**: production should not ship one 1 MB file. The build already writes per-place files for the live pages
  (`detail_file`); the redesign should read the same, with the five-day levels for all places in one small file.
- **Map**: regional files, as above. Bytes for one exploring visit are the same as the single file (973 KB
  against 961 KB on the real host).
- **The forecast never waits for the map**: with every regional file held back 8 s, the place page showed its
  answer in 0.47 s.

## Accessibility

- axe-core 4.14 (WCAG 2.0 to 2.2 A and AA, and best practice): no violations on the 22 usual views, and none on
  the new compare and accuracy pages, phone and dark desktop, nor on the label key opened.
- Keyboard: route changes move focus to the page heading; the timeline is a radio group with arrow keys; the
  compare choices keep focus after a change.
- Forced colours (Windows high contrast): checked in round 2; the new labels and bars carry a border or system
  colour there.
- Not done: a real screen reader (VoiceOver, TalkBack, NVDA), and a person using switch control or zoom at 400%.

## Browsers

| Browser | How | Result |
|---|---|---|
| Chromium (Playwright) | Container | All views; regional map works. |
| Firefox 162 | Container, real WebGL under Xvfb | Home, place, compare, accuracy; regional map loads ("regional", tiles loaded). |
| WebKit (WebKitGTK 2.52.6) | Container | Place and accuracy pages, no script errors, regional map loads. Not Safari itself. |
| Chrome on the Mac | Built-in browser, real host | Map, range reads, caching (rounds 3 and 4). |
| Safari on iPhone, Chrome on Android | Not tested | Needs Ethan's phones. |

## Search engines (SEO)

The largest migration risk. The live site has a crawlable page per place, a sitemap, canonical links and link
previews (`scripts/build_site.py`: `sitemap`, place pages, river pages). The prototype is one page with `#/place/...`
addresses, which search engines treat as one page. **Production must keep the build's per-place pages, sitemap and
canonical links**, with the new design rendered into them, not move to hash addresses. The test site is marked
noindex and disallowed in robots.txt, so it competes with nothing.

## Failure behaviour

| Failure | What happens | Checked |
|---|---|---|
| No WebGL | The map says it cannot draw; every forecast stays in the panel | Yes (`?nomap`) |
| Street map files missing | Rivers, land and lakes only, with a note | Yes (`?noosm`) |
| A regional file slow or missing | The river file's land and the largest lakes show underneath; rivers and marks stay | Yes (held back 8 s) |
| Forecast older than usual | "Older forecast" notice; live readings hidden past 6 h | Yes (`?stale`) |
| A gauge reading over a day old | "Too old" label, not shown as now | Yes |
| Live data file fails to load | Not testable: the prototype embeds its data | Production must show a clear error and keep the last good copy, as the live pages do |
| Storage blocked (private browsing) | Saving fails quietly; the page works | Partly (code paths catch it) |

## Migration risks

1. **Lost features.** Shipping the prototype would remove planning, alerts, reviews, the swim log, postcode search
   and any-point forecasts. Mitigation: port the design into the live code, not the reverse.
2. **Search ranking.** Hash addresses would collapse every place into one page. Mitigation: keep the build's
   static place pages.
3. **Map hosting.** 355 MB more on Pages per deploy if the map ships with the site, and each deploy clears its
   cache. Mitigation: a separate map site that redeploys only when the map changes (rounds 3 and 4).
4. **Map licence and load.** The live preview draws tiles from tile.openstreetmap.org, whose usage policy limits
   heavy use. The self-hosted Protomaps files remove that dependency (OSM data, ODbL, credited).
5. **Words that have not been approved.** New wording this round: the label names and key, the briefing line, the
   compare page's lines. Each is marked in NOTES.md for Ethan's review; the uncertainty line now uses the methods
   page's decided words.
6. **Two designs at once.** The preview switch lets both run side by side; keep it until the redesign has been on
   real phones.

## Recommended route to production

1. Port the design tokens, type sizes and the answer card into `preview/` (a visual change only).
2. Port the live-readings box (round 2 and 3) into the place answer: it reads the same data the live page has.
3. Port Compare's new rows and the label system into the live compare table.
4. Add the regional map as a separate Pages site and switch the preview's map to MapLibre for the Map view,
   loaded only when opened on phones.
5. Restyle the accuracy page from the build's own `data/verification.json`.
6. Test each step on Ethan's phones before the next.

Each step is small, reversible with the preview switch, and keeps every feature the live pages have.
