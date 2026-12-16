# SwimSignal redesign, stage 1: audit, research and three prototypes

Written 16 December 2026. Nothing here changes the live site. This folder is not published: `scripts/build_site.py`
copies `prototypes/research-lab/` only.

## In short

- Three working prototypes run on the real forecast issued at 21:59 UTC on 15 December 2026 (142 places, 14,214
  monitored overflows, OS Open Rivers). Each has a desktop home, a phone home, a map, a place page, a five-day page
  and a page for a returning user. Run them with `python3 -m http.server 8811` from the repository root, then open
  `http://localhost:8811/prototypes/redesign-2026-12/`.
- **A, premium environmental intelligence:** a calm, editorial instrument. Warm white, serif display type, fine rules
  instead of cards. The clearest answer and the best charts. The map is secondary.
- **B, immersive outdoor exploration:** a field guide. Photo-led discovery shelves, a map beside the list, condensed
  trail-sign type. The most distinctive brand and the best discovery.
- **C, map-first forecasting:** the map is the home page. Rivers glow on a navy night map, a five-day timeline
  recolours the places, and a place opens in a panel (desktop) or sheet (phone) over its own river. The best sense
  of place and of where pollution comes from.
- **My recommendation:** take C's structure (the map as the home on wide screens, the timeline, a place opening over
  its river) on a **light** map by default, A's answer block and charts on the place page, and B's discovery
  shelves and photo rules. On a phone, open on the answer list, not the map. Reasons and the weighting are below.
  This is my judgement from building and reviewing the three, not a user test.
- **Map provider:** the live map uses CARTO's free basemap. CARTO's terms changed on 29 September 2026 and make the
  free tier revocable at any time, with a lower cap for commercial use (details below). For stage 2 I recommend
  MapLibre GL JS with self-hosted Protomaps vector tiles built from OpenStreetMap, plus OS Open Rivers for the
  rivers. Both are free, with attribution. OpenFreeMap is a hosted free fallback.

## What I checked, and what I could not

- **Live site:** read in the Mac's built-in browser on 16 December at about 00:05 UTC (home, an area, River Wharfe at
  Burnsall, the map, How accurate is it?, the Research Lab), at 390 px and 1,280 px wide. The cloud container
  cannot reach swimsignal.co.uk.
- **Saved screenshots of the current site** (`screenshots/current/`, mobile 390, tablet 768, desktop 1,440) come
  from the repository's offline preview with the test fixture: the forecast of 5 November 2026, 3 places, and no
  map tiles. So they show the "Older forecast" notice and blank map tiles. They record the layout, not today's data.
- **Prototype screenshots** (`screenshots/a`, `b`, `c`) are at 2x. Side-by-side sheets of all three are in
  `screenshots/compare/`.
- **Not checked:** Safari, a real phone, a screen reader, real geolocation, slow networks. The reference products
  below are described from my knowledge of them, not from a fresh look in this session.

## Audit of the current site

Each finding is marked **new**, **already decided** (with the section of `docs/DESIGN.md`), or **reversing**.

### What works and should stay

- **The answer card on a place page** (already decided, "The answer is one card", 8 December 2026). On a phone the
  level, its reason and the action sentence are on the first screen at Burnsall. The level is in words with a
  four-step scale, never colour alone.
- **Honest wording throughout** (already decided). "A forecast, not a water test", "No monitored overflow found
  upstream" in teal and never counted as low, and a separate "River rising fast" hazard line that says it is not
  part of the pollution level.
- **The accuracy page's two headline figures** (new observation). "It warned of 29% of spills, and 47% of its
  warnings came true" is plain and honest, with dot grids that read at a glance.

### Problems, most important first

1. **The home page answers almost nothing.** Without saved places, the home page gives one fact ("51 of the 142
   places are at low risk today") and 13 area cards. A returning swimmer must open an area, then a place, to learn
   anything about their own water. The morning briefing (PR #1009, "Your places first", 15 December) helps only
   after saving. **New.** All three prototypes lead with the reader's places or the nearest place.
2. **The place page is long and loose below the answer.** At Burnsall on a phone there are about 15 tiles after the
   answer card: conditions, cold-water advice, behind the level, upstream, down the river, the record, the Research
   Lab, river-group samples, getting there, bus and train, your swims, reviews. Each tile has the same weight, so
   nothing says which matters today. **New**, though the tiles themselves are already decided ("The app look").
3. **Two tiles appear to contradict each other.** The answer card says "Recent sewage spills. About 1 of the 5
   overflows upstream is expected to spill today", while the Upstream tile says "None discharging now". Both are
   true (expected today against right now), but side by side they read as a conflict. Similarly "Lab samples here:
   None" sits next to "Samples here by river groups: 5 samples", whose large figure is a sample from 23 August 2021.
   **New.**
4. **The map relies on colour alone.** Places are plain coloured dots with no mark or word, though the site's rule is
   that a level is never colour alone (already decided, "The app look", Kept). Discharging overflows use the same red
   as "Very high" places. About 900 rings for bathing waters SwimSignal does not forecast crowd every coast at UK
   scale. The rivers, which are what the forecast is about, barely show on the pale basemap. **New.**
5. **The forecast length shifts after midnight without saying so.** At 00:05 on 16 December the home page still
   said "the next five days" while every day strip showed four (Today 16 to Sat 19), because Tuesday had dropped
   off and the next issue had not run. **New.**
6. **The accuracy evidence never reaches the place page.** The live scoring is the site's strongest trust signal,
   but it sits on a 37,000-character page with 21 sections. A swimmer at Burnsall is not told that the forecast
   warned of about 3 in 10 spills. **New.** (The prototypes also missed this: their data file held no accuracy
   figures. Stage 2 should add it.)
7. **Brand.** Figtree on a grey-white page with white rounded tiles is clean but generic: it looks like many app
   templates. The photos carry all the character. **New** opinion; Figtree and the palette were Ethan's choices
   ("The app look", 8 December), so changing them would be **reversing**.
8. **Older page templates show through.** The 404 page and some prose pages have a different footer ("Support
   SwimSignal", "Data credits", "spots" rather than "places"). **New.**

## Reference products: what to take

| Product (weight) | Principle | Where it shows in the prototypes |
|---|---|---|
| Apple Weather (30%) | One answer at the top in large type, then the next days as a compact list with ranges, then detail tiles | A's place page and five-day rows; B's answer card |
| Windy (25%) | The map is the product; a timeline scrubs through time and recolours everything; layers are switched, not stacked | C's home, timeline and Layers panel |
| AllTrails (20%) | Browse by place with photos and a few facts; the map and the list are two views of one result set | B's home shelves and list beside the map |
| Oura (15%) | A personal daily summary, with "what changed since yesterday" and trends over weeks | A's and B's "since yesterday" lines; A's past-levels step chart; each "You" page |
| Patagonia (10%) | A brand rooted in real places: honest photography, restraint, plain words | B's photo rules (no photo larger than it can bear; a high-risk place's photo shown without colour) |

None of these products has the problem SwimSignal has: a raised risk that must not be softened by a pleasant
picture. So every prototype keeps the level in words beside its mark, puts the action sentence on the first screen
and shows official advice above the forecast.

## The three prototypes compared

Side-by-side sheets: `screenshots/compare/home-desktop.jpg`, `home-mobile.jpg`, `place-desktop.jpg`,
`place-mobile.jpg`, `map-desktop.jpg`, `map-mobile.jpg`, `days-desktop.jpg`, `days-mobile.jpg`, `you-mobile.jpg`,
`place-none-mobile.jpg` (no monitored overflow upstream), `place-official-mobile.jpg` (Environment Agency advice),
`stale-mobile.jpg` (a forecast 31 hours old) and `tablet-home.jpg`.

| | A: instrument | B: field guide | C: map first |
|---|---|---|---|
| First thing you see | Counts at each level today and over five days; search | Headline, search, low-risk places as photos, map beside | The UK map with glowing rivers and level marks |
| Place page | Answer, then "What is changing" in sentences, five-day chart with member range, upstream table, past levels | Answer card, four "changes" lines, photo, evidence with one glyph per kind of information | Panel over the map, which flies to the place and draws its river and each upstream overflow's status |
| Level mark | Four-bar meter | Ring filled by quarters | Disc with one to four bars |
| Type | Newsreader serif display, Schibsted Grotesk text | Archivo (condensed for headings), Newsreader italic for captions | Instrument Sans |
| Colour | Warm white, navy ink, teal | Warm paper, peat navy, lake teal | Navy night map by default, warm-white day map |
| Strongest | Clarity; charts; official advice clearly outranks the forecast | Discovery; identity; photo handling | Sense of place; seeing where pollution comes from; the timeline |
| Weakest | Home list repetitive; map an afterthought | Desktop home dense; long phone page | Phone overview cramped; clusters overlap; dark default |

### Against Ethan's weighting

A score of 1 to 5 on each weighted quality. These are my judgements, so treat the totals as a summary of the
reasoning above, not as a measurement.

| Quality (weight) | A | B | C |
|---|---|---|---|
| Clarity and forecasting (30%) | 5 | 4 | 4 |
| Geographical exploration (25%) | 2 | 3 | 5 |
| Location discovery (20%) | 2 | 5 | 3 |
| Personalisation and data presentation (15%) | 4 | 3 | 4 |
| Outdoor brand identity (10%) | 4 | 5 | 3 |
| **Weighted total** | **3.4** | **3.9** | **3.95** |

B and C are close, and either ordering is within my uncertainty. A scores lowest but has the best place page. That
is why I recommend a combination rather than one prototype as it stands.

### Recommendation

1. **Structure from C.** On a wide screen the home is the map, with the forecast in a panel beside it and a five-day
   timeline. A place opens over its own river, with upstream overflows drawn. **New** (reverses the boxed map of
   the current home page, not a recorded decision as far as I found).
2. **Light by default.** C's night map is the most striking of the three, but the site is light only (already
   decided, DESIGN.md notes "the site is light only"), swimmers read it outdoors in daylight, and a dark map makes
   every level colour glow, which risks making a high level look attractive. Offer the dark map as an option at most.
3. **The place page from A.** A's answer block, "What is changing" lines, the five-day chart with the range across
   the three rain-forecast members, and the upstream table. Add the live accuracy figures from the accuracy page.
4. **Discovery and photos from B.** B's shelves (low risk on a chosen day, nothing monitored upstream, by area) on the
   phone home and in the map's panel, with B's photo rules.
5. **Phone home is the answer list, not the map.** The reader's saved places with today's answer (the briefing), then
   nearest places, with the map one tap away. C's own notes say its phone overview is too cramped.
6. **Map marks never colour alone.** Use a mark whose shape shows the level (A's and C's bars, or B's quarter ring),
   with the word on hover, focus and selection, and give discharging overflows a shape distinct from place marks.
7. **Type:** decide this on its own. All three prototypes replace Figtree, which Ethan chose on 8 December, so any
   change is **reversing**. Ethan's complaint then was "ai font" about a serif and sans pairing, so A's serif carries
   that risk. My suggestion is one characterful sans for everything (Instrument Sans from C, or Archivo from B), and
   a short side-by-side before choosing.

## Map providers: licence, attribution and cost

| Option | Cost | Licence and attribution | Risks |
|---|---|---|---|
| **CARTO basemaps** (used now) | Free with a CARTO-issued key: non-commercial use up to 5 million tile requests a month, commercial use up to 1 million. Above that, US$500 a month for 10 million | Must show "© OpenStreetMap contributors, © CARTO", prominently | Terms of 29 September 2026: the free service may be suspended, rate-limited or ended "at any time ... for any or no reason, without prior notice" (section 3). "Commercial use" includes a service "that generates revenue (including through advertising)" or is run by a business. Keys issued before 23 September 2026 lost their commercial-use transition on 30 November 2026. The site calls itself "free, non-commercial", so today the 5 million limit should apply; any revenue would move it to the 1 million limit |
| **Protomaps, self-hosted** (recommended) | Free software. Cost is storage and bandwidth for one PMTiles file of the UK and Ireland, served by HTTP range requests from a static host | OpenStreetMap data, ODbL: "© OpenStreetMap contributors". Protomaps code BSD-3, styles CC0 | File size and host limits need measuring before stage 2 (a street-level UK extract may be too large for some free static hosts; capping the zoom reduces it). Updating it is a manual or scheduled job |
| **OpenFreeMap** (fallback) | Free, no key, no request limit stated, commercial use allowed | OpenStreetMap, ODbL attribution | Donation funded with no service guarantee |
| **OpenStreetMap's own tiles** | Free | "© OpenStreetMap contributors" visible on the map | The tile policy forbids heavy use, bulk downloading and "prefetch features", so no offline map pack; access can be blocked without notice. Not suitable as the main map |
| **MapTiler** | Free plan | | Free plan is non-commercial only. Paid above that. Not recommended |
| **OS Open Rivers** (used by the prototypes) | Free | Open Government Licence: "Contains OS data © Crown copyright and database right 2026" | Great Britain only; Ireland's rivers need another source (the prototypes use Natural Earth) |

Sources: carto.com/legal/basemap-terms (read 16 December 2026, sections 1, 3, 12 and 13); the OSM Foundation's tile
usage policy, operations.osmfoundation.org/policies/tiles; protomaps.com and docs.protomaps.com; openfreemap.org;
MapTiler Cloud terms; data.gov.uk for OS Open Rivers. I could not see the site's current monthly tile count: it is on
CARTO's dashboard.

The prototypes draw their own map on a canvas from OS Open Rivers and Natural Earth, with no tile provider. That
works from UK scale to a valley, but has no roads, towns or paths, so it cannot replace a basemap for finding a
swim spot. Natural Earth also lacks some lakes (Windermere is missing).

## Data and wording issues found while building

Fixed in the shared code here: "No change since on Monday"; "since yesterday" compared with the live status
rather than the issued level; overflow names without a "/" (e.g. "Near Sawrey sewage works overflow"); river-level
readings later than the page's own "now" are now dropped.

Still open, for stage 2 (none of these touch the forecast):

- **The issued score can sit outside the three members' range** (205 to 333 of about 430 to 556 day-ahead cases,
  depending on how it is counted). Days 3 to 5 use the ensemble average of each overflow's chance (DESIGN.md, 7
  December), so this is expected, but a chart that draws both needs to say why. A and C say so; B stretches its
  range to include the issued score, which misstates the members' spread and should change.
- **Rain on day 0 is worded three ways:** "in the 48 hours to midday tomorrow" (A), "rain tomorrow" (B) and "forecast
  in the 48 hours to midday today" (C). The live site says "in the 2 days to midday". Use the site's words.
- Upstream overflow lists stop at 15 (the Lune has 26). Lakes have no water temperature in the data. The water
  temperature file also holds air temperature, which no prototype shows.
- Counting differs by one from the live site ("59 at low risk" against "58 of the 142" for the same issue).

## Next steps

1. Ethan picks a direction (or the combination above), and says which parts of each he wants kept or dropped.
2. Stage 2 starts with the design system: type, colour tokens, level marks, map marks, spacing, recorded in
   DESIGN.md and checked by `tests/test_design_tokens.py`.
3. Measure a self-hosted Protomaps extract (size, zoom cap, host) before any map change.
4. Then the home page, place page and map, each as its own reviewable PR, with the live wording unchanged.
