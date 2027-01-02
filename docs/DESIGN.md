# SwimSignal design system

Written 1 October 2026, when the site was redrawn to look like one product rather than a set of
generated pages, and revised on 2 October 2026 for the fifth round, "a field guide, not a
dashboard", and the seventh, "the sky and the glass" (both below). This file is the reference for
anyone changing how the site looks: what was wrong, what was decided, and the rules that keep the
pages consistent. The stylesheet that carries the system is `src/dipcast/pages/page.css`; the
app page, `src/dipcast/site/index.html`, repeats the tokens and the header inline so that it paints
before any stylesheet arrives and works offline on its own. A token changed in one must be changed
in the other: `tests/test_design_tokens.py` fails the build when the two sets differ, or when a rule
in either writes a colour, a font size or a radius instead of using a token.

## What was wrong

Seen on 1 October 2026, at 375 px and 1440 px, light and dark:

- **No typeface had been chosen.** Everything was the system font stack, so the site inherited
  whatever the device had. Headlines were 800 weight with tight tracking, under small uppercase
  tracked labels ("PLAN YOUR NEXT SWIM", "POLLUTION RISK", "SEWAGE SPILLS UPSTREAM"). That stack,
  eyebrow + heavy headline + muted lede, is the signature of generated interfaces.
- **Rounded, floating surfaces.** Cards at 16 px radius with two-layer drop shadows, pill buttons
  at 999 px, a gradient-tinted intro card, hero cards washed in the level's pastel. Eight different
  corner radii were in use (8, 10, 11, 12, 14, 16, 20 and 999 px).
- **Two sites.** The app had a teal bar, cards and a grey page; the prose pages (About, Accuracy,
  Terms, Privacy, Testing, Feedback) had a white page, a plain text nav, smaller type and their own
  heading sizes. Their navs disagreed on names ("Map" and "Explore" for the same page) and the
  page titles put the brand on different sides ("SwimSignal · About", "Feedback · SwimSignal").
- **The accuracy page read as a notebook dump:** a callout box, then a wall of small grey
  paragraphs and bare tables in a monospaced font, with no way to see the four numbers that matter.
- **Text glyphs as icons:** ★ and ☆ on the Save button, ← on back links, + and – on folds, ✓ on
  the swim log, and a 64 px "404".
- **Caveats repeated** under every control, so the honest ones were lost among the decorative ones.

## Decisions

### Type

Two typefaces, both by Adobe under the SIL Open Font License, served from this site (`fonts/`, with
the licence beside them) so that no third party receives a request:

- **Source Serif 4** for the wordmark, page headings and spot names. A serif at
  600 weight, never heavier. Variable optical size, so it is sturdy at 18 px and fine at
  34 px. The file is Google Fonts' own for weight 600 alone (52 kB, against 122 kB for weights 200
  to 900, 6 October 2026), and both stylesheets declare 600 only: a serif at another weight would
  be drawn from the 600 file, or thickened by the browser. A trimmed file of our own would be a
  Modified Version under the OFL and could not keep the Reserved Font Name "Source".
- **Source Sans 3** for everything else: body, labels, controls, tables. Weights 400 and 600, and
  700 for headlines and level words; 300 (Light) for a tile's figure (seventh round). The file
  carries weights 200 to 900, and both stylesheets declare all of them.
  Risk levels, operational card headings and numerical results use the sans: they need to read
  quickly, while the serif gives places and reports their character. Tables and headline figures
  explicitly use tabular numerals.
- The monospaced stack is kept for one thing: model version strings.

Six sizes, in pixels, as tokens (`--fs-*`) in both stylesheets, and no other size anywhere: 13
meta (used sparingly: a row's kind, the week's letters, a tile's label, the foot), 15 notes (notes,
controls, a row's headline, a tile's sentence), 17 body (the app and the prose pages alike), 20
section headings (and the wordmark, a prose page's lede and h2, a saved spot's level), 30 a figure
(a tile's, a headline without a level), 36 the spot's name, page titles and the answer's level, 30
on phones (800 px wide or less, where the app's phone layout begins, and the same step on the prose
pages; until 2 October the prose pages dropped it at 540 px). A prose page's h3 is the body size in the
serif. Line height 1.5 for text (both files; `page.css` had 1.55), 1.1 to 1.25 for headings. No
letter-spacing except −0.01em on the 36 px headings (`--fs-title`: page titles, the spot's name, the
answer's level, the Accuracy figures), and no uppercase labels anywhere. (Until 2 October the
wordmark and every h1 to h3 had −0.005em and the 30 px figures −0.01em, below what the eye can see at
those sizes; they were taken off to keep the rule simple.)

### Colour

- A warm paper page `#f6f4ee`, one white surface `#fff`, ink `#1b2328`, muted `#5a6166` (5.7:1 on
  the paper), hairlines `#e0dbd0`. Light only (fifth round): nothing is hard-coded in a rule.
- Brand teal `#0f5a61` (the icon's), the one accent: the mark, links, the primary button, a chosen
  filter, focus rings. The low-risk filter uses the moss text shade `#326a43` with white text.
  White on a fill (the bar, the brand, a chosen control) is `--on-fill`; the veil over the map
  that says "two fingers to move" is `--scrim`.
- The mark in every header is the icon's teal too. It was a lighter `#1a6871` from 1 October,
  chosen to stand off the teal bar of the time; on the slate bar both shades are about 1.1:1 to it
  (`#1a6871` 1.14, `#0f5a61` 1.07), so the lighter one no longer bought anything and the two marks
  were unified on 2 October. The mark reads by its river, dot and ring, not by its square.
- `--faint` (`#676b6e`, the week's letters, a placeholder) is 4.9:1 on the paper and 5.4:1 on
  white, but 4.25:1 on the bare sky, under AA. It is for tiles, fields and the paper only: checked on
  2 October at 375 and 1440 px, every piece of faint text on the list, a spot and the Saved page
  sits on a tile.
- The header is a slate bar, `#3d5b5d` (`--bar`, seventh round), a darker shade of the picture's
  nearest fells: white on it is 7.4:1, and the links' 86% white (`--bar-ink`) 5.6:1.
- The four levels keep their meaning and are the only strong colours on a page, in one natural
  palette: moss, ochre, rust and brick. Marks (map, day strips, bars, rules): low `#3b7d4f`,
  moderate `#b7791f`, high `#c2552a`, very high `#a32d2d`. Text (headlines, values): `#326a43`,
  `#855817`, `#a04623`, `#992a2a`, which pass 4.5:1 on the paper and on white (5.6:1 or more on the
  paper). The ochre and rust marks are too light for text (3.3:1 and 4.1:1 on the paper), hence
  the two sets. A spot with no monitored overflow upstream is teal `#4aa39a`, not grey: it is a
  calm answer, not a missing one. Grey `#98a2aa` means no level. An isolated lake, which the river
  network links to no monitored overflow, is teal too since 11 October 2026: it has the same words.
  An overflow discharging now is
  the very-high brick. An overflow with no current reading is the light grey, and the map keys call it
  that, "no current reading" (4 October 2026; they said "offline" and "offline or no feed"): a monitor
  offline, no live feed, or a feed that has not updated within six hours, whose "not discharging" may
  be out of date (`drawnStatus`). The same dot in a picked day's list of overflows.
- The map: OpenStreetMap's tiles with the land in grey and the water (sea, lakes, rivers) in a
  muted blue, `#bccfd8`, about as light as the grey it replaced (L* 82 against 83; chroma 8). Its
  hue (235°) is 48° from the teal marker's, which keeps a paper ring, and the open spot's dark
  teal ring has 4.9:1 against it. CSS filters change every colour alike, so the tiles go through
  an SVG filter in `index.html` (`#tiles`) that finds OpenStreetMap's water by its colour. That
  blue is not a token: the filter's numbers cannot read one.
- A level colours the answer's big word, a day's bar and the dot on a scale. The written level
  carries the meaning even when colour is hard to see; the marks are a supporting cue. It never fills
  a surface: the washed-tint card was the dashboard look, and five of them in a column were a wall
  of pastel. A level word in a table or the swim journal is the word in its text colour, not a filled
  label.

### Shape and surface

- One corner radius, 8 px (`--radius`), for the hero, inputs, buttons, a chosen chip, the maps,
  and the controls, tooltips and credit on the map. Count badges and dots are round, because they
  are circles. Nothing else is a pill. Two small radii are tokens of their own and used for nothing
  else: the mark's 6 px corner (`--radius-mark`) and the 4 px of a focus ring round a text link
  (`--radius-ring`). A header link's hover, the map's credit, its tooltips and its "Map" button had
  6 px until 2 October; they are 8 now. Bars are square, on the Accuracy page as in the app.
- The answer has no box (seventh round): its words sit on the sky. Everything after it is a tile,
  frosted where the picture is behind it and near white on the paper below, with no border; inside
  a tile, hairlines. No shadows and no gradients, except a 1 px lift under the controls that sit on
  the map, which need to read against tiles. Notices (stale, offline) keep their box: they are
  exceptions to read first.
- The five days are rows, as Apple's ten days: the day, its level, and a bar of four bands filled
  into the day's band. The open day is shown by a shaded row with a rule at its left, not a glow.
- The forecast issue time is the answer's last line, before the five days, so freshness is
  visible at the point of deciding.

### Words

- Labels are sentences or phrases in normal case: "Sewage spills upstream", "Water quality",
  "Saved spots", "All spots".
- A level says "risk" wherever it heads a line (seventh round): "Very high risk today: sewage
  spills", "Low risk by Tuesday", "High risk" in the answer and on a saved card, the map's
  tooltips, a picked day's rows. A bare "Very high" read as very high what. The word stands alone
  only under a heading that names it: the five days ("Pollution risk, next five days"), the
  day-by-day table's "Risk" column, the map's key.
- The answer's headline names what it covers where the spills set the level (20 October 2026, after an
  outside review read "Moderate risk" at Long Bridges as a verdict on the water): "Moderate risk from sewage
  spills", every word at the title's size, and the line under it says when ("Tomorrow", "Right now"), not
  the cause again; recent spills say "Recent spills, right now". A low level reads "Low risk from sewage
  spills" over its days. A poor rating, algae, a lab sample and the E. coli estimate are not forecasts of
  spills: "High risk" over "Rated poor", as before. The shared picture says the same. The list, the map's
  tooltips, Nearby, the comparison, a saved card, the embed and the alerts keep the short form, whose raised
  rows name the cause after a colon ("Moderate risk tomorrow: sewage spills"). The words are `HEAD_SCOPE` in
  `levels.js`; the reviewer's own, "Moderate predicted risk from monitored sewage overflows", were option A.
- Right now raised with no overflow upstream discharging (4 October 2026): a spill counts until 48 h
  after its water has passed, so the reason is "recent sewage spills" ("Moderate risk right now: recent
  sewage spills"; the answer's line under the level is "Recent sewage spills"). "Sewage spills right now"
  over a Right now tile saying "0 of 60 discharging" read as a contradiction (`nowBecause` in `levels.js`).
- A level set by the Environment Agency's rating leads with the level, then the reason (6 October
  2026): "High risk: rated poor", and in the bathing season "High risk: rated poor, advice against
  bathing". "Rated poor" alone left 13 rows on the list with no level, and in October "advice against
  bathing from 15 May" read as though the advice began on that date. The rating's tile gives the dates.
- Every tile the level rests on says in one line, under its figure, how it stands to the level above
  (6 October 2026, `tileLine` in `levels.js`): "This sets the level above.", "On its own: moderate
  risk. The poor rating raises the level to high risk.", "Tomorrow's spill forecast raises the level to
  high risk.", "Not counted in the level: only a poor rating is.", "Does not raise the level." A picked
  day's rows do the same for that day. An E. coli estimate out of season has no line: its tile says so. Wharfe at
  Cromwheel read "High risk" over a spills tile at "Moderate risk" and five days at "High", with
  nothing to join them up.
- Where the model has nothing to forecast, the level is a plain one that says what is true there
  (3 October 2026), in the answer, on a saved card, in the list row, the map's tooltip and key,
  and the alerts (the key lists it in the teal):
  - **"No monitored overflow found upstream"**, in the clear teal, where the trace finds no
    monitored overflow within 60 km upstream, and for an isolated lake (the forecast's `error` begins
    "An isolated lake"), whose spills row says why in plain words (levels.js, `ISOLATED_WHY`). Until
    11 October 2026 these were "No sewage risk from monitored overflows", which read as no risk at
    all, and "No monitored overflow drains into this lake", in grey, which only 3 of the 12 lakes with
    nothing upstream got. Before that the lake's was "No river connection: overflows cannot reach this
    lake", false at a fell tarn with becks in and out that the river network does not draw (Loughrigg
    Tarn). The levels' keys, `no overflows` and `no river connection`, stay: the alerts, the journal and
    the push Worker store them.
  - Under either, one line kept in view: "Other risks apply: algae, wildlife, runoff and bathers.
    Check the signs at the water." That line is the view's one "check the signs", so the caveat
    in the tile under the answer drops its own. Then, where the forecast has it, the rain in the 48 hours
    to midday today as a sentence: "12 mm of rain in the last two days".
  - No E. coli estimate on these spots, in a tile, a day's cell or the table: the model was fitted
    on sites with overflows upstream. The EA rating, the algae check and the river level stay as
    tiles.
  - A rating of sufficient or poor, or algae at the last check, still sets the level where it
    raises it ("High risk: rated poor"). An excellent or good rating no longer makes
    such a spot "low": that was the same word as a forecast that had looked and found nothing.
  - Before this the page said "No monitored overflows upstream" or "Not covered by the
    forecast", which a swimmer read as "no information".
- Units (4 October 2026): a distance a swimmer travels is in miles ("7.7 miles away", "under a mile
  away"), in the list, "Nearby" and Plan a swim; a distance the water travels, or to a gauge or a
  sensor, is in km ("2.1 km upstream", "Gauge at Addingham, 3.4 km away"), as the model counts it.
- The weekend (4 October 2026, Ethan's choices): while the five days reach a Saturday or a Sunday,
  the best-day line on the list and the Saved page first says how the weekend looks, so Show stays
  last, beside the week's best day: "Best this weekend: Saturday, 64 spots at low risk. Lowest
  pollution risk this week: tomorrow". Both days are words, as in any sentence: a later day by its
  full weekday, "today" and "tomorrow" in lower case (until then the best day took the day picker's
  "Tomorrow" or "Fri 9 Oct"). Only the better weekend day is named. On a Tuesday Saturday is alone,
  so there is no "best": "This weekend: 64 spots at low risk on Saturday." Equal days are said
  together. Nothing is added on a Sunday, when the weekend is today and the list shows it, or when
  the week's best day is itself a weekend day, which the line then names once.
- The list's two opening lines (20 October 2026, Ethan's pick, option B): the answer names the
  weekend's better day while the five days reach one, "Saturday: 19 of 105 spots at low risk · Show".
  When another of the five days has more spots at low risk, the line under it says so in the same
  form, the day in bold: "Today: 43 of 105, the most this week · Show". Until then the second line was
  "Lowest pollution risk this week: today", with no count, and read as contradicting the first, which
  never says it is the weekend's day. The Saved page keeps its own best-day line, above.
- One caveat per view, in the place it is read: the intro says "Forecasts, not water tests" once;
  the hero's last line says to check the signs at the water. The rest of the explanation lives
  under "About these forecasts" and on the About and Accuracy pages.
- A row says one sentence and folds the rest (fifth round): the hero's rows keep the sentence with
  the figures in view and put the rest under a fold named for its tile, "<label>: what this means"
  (one name per fold, so a screen reader's list of them tells them apart; until 2 October every
  one was "What this means"), word for word. What the strip's
  cells show folds into the water row, or the spills row where there is no water estimate. The EA rating keeps its
  advice in view and folds how it is rated and the years before. A section's note under the answer
  does the same: River level keeps "Not part of the pollution level." in view, and the definition
  of reach under the overflows folds whole.
- "About these forecasts" is in full on the list only. A spot's page and the Saved page give it one
  line, "About these forecasts · How accurate is it?", which opens it in place; so does any link to
  a part of it (the levels, what E. coli counts, your data).
- Kept in view, once per view, whatever else folds: "A forecast, not a water test: check the signs
  at the water before you swim", every Environment Agency advice sentence, the issue time, the
  data credits in the foot, and every sentence of the terms and the privacy notice. Consent text
  (the alerts) folds under what it is about, before the button, and keeps every sentence.
- Names agree everywhere: the home page is **Today** (**Explore** until 11 November 2026: "Today: the home page"), the
  verification page is **Accuracy**.
  Page titles are "Page · SwimSignal", where the page's name leaves out the brand its heading may
  carry: "About SwimSignal" is "About · SwimSignal", "Testing SwimSignal this winter" is "Testing
  this winter · SwimSignal". A spot's page is "Name: pollution risk forecast · SwimSignal". One
  exception, kept for search: the home page is "SwimSignal · pollution risk forecasts for swim
  spots", so a search result starts with the name.
- One name for each thing (2 October 2026). Before this the product went by four descriptions, the
  E. coli figure by six names and the spill score by four.
  - The product is a **pollution risk forecast**, in titles, descriptions, the manifest, the foot
    and the About page. Not "sewage-spill forecast" or "sewage-overflow risk": the level also
    takes in water quality and the bathing-water rating, and the strip already says "Pollution
    risk". "Sewage" stays where a sentence is about the overflows themselves.
  - The spill score is the **exposure index**, defined where it is explained (About, Accuracy,
    Testing, a spot's page) as "a 0–100 score for sewage from upstream reaching the spot", then
    "It is a score, not a probability." Not "spill risk", "overflow exposure" or "the modelled
    chance", and not called a probability. Until 11 October 2026 the definition said "how likely
    sewage from upstream is to reach the spot", which read as a probability beside the Method
    page's "not a probability". An overflow's **weight** (30 October 2026; until then "reach", "the share of
    a spill's bacteria the model expects to arrive") is a modelled relative contribution weight, from the
    transport assumptions (travel time and die-off, and dilution): neither a measured bacterial
    concentration nor a calibrated chance of contamination. Pages say "22% weight" or "model weight", define it
    once in `levels.js` (`WEIGHT_SAID`), and never call it reach or a chance. File and column names
    (`weight`, `reach` in the organisers' CSV) are kept.
    Its tile and rows keep their labels, "Sewage spills" and "Sewage spills upstream".
  - The E. coli figure is the **E. coli estimate** in prose, and its tile is **Water quality**.
    Not "E. coli chance", "E. coli risk", "E. coli > 900" or "water-quality estimate".
  - **Dŵr Cymru Welsh Water**, with the circumflex, in prose.
- Abbreviations are spelled out where a reader meets them: "Environment Agency" in full before
  "EA" on any page; "WwTW", "STW", "CSO" and "SPS" in overflow names are explained on the About
  page; "lead calibration" is defined under the live table on Accuracy. "cfu" is not used: the
  threshold is "900 E. coli per 100 ml".
- Overflow names (6 October 2026, markets plan B1): a plain name first, made from the company's
  (`plainName` in `levels.js`): "Addingham sewage works overflow" for "Addingham/NO 1 SPS/Preliminary
  Treatment-STW/6Xdwf Overflow", "Rivadale View storm overflow" for "RIVADALE VIEW/CSO". The company's
  name, in normal case, sits beside it, smaller and muted, because it is the name to look the overflow
  up by: first in the overflows tile's meta line, under the name in the organisers' table, in brackets
  in a picked day's rows, on its own line in the map's popup. The organisers' CSV keeps `site_name`
  and adds `plain_name`. A sentence ("Where the risk comes from", the clearing time) and a map tooltip
  give the plain name alone. A name with no code, or with nothing left once the codes are out, is
  shown as `nameCase` sets it, never with a guessed place: on 6 October 2026 that was 1,686 of the
  14,374 named overflows, 1,078 of them Wessex Water's, whose names carry no code.
- A part that cannot be used yet is not shown: Compare appears on the Saved page once two spots
  are saved. A picked day's details begin with its rows, because the hero's headline already
  gives that day's level and why.
- One date on a spot's page (22 October 2026). A picked day moves every forecast tile with it:
  Sewage spills, the E. coli estimate, Rain here and Weather sit under "Forecast for Saturday 24
  October" (or "Forecast for today"). The readings, Right now, River level, Water temperature and the
  algae check, sit apart under "Latest readings", which says they do not change with the day. An
  outside review had picked Saturday at Long Bridges and found the tiles below still on today.
- The live status before the level (30 October 2026, review of PR #463; docs/EVIDENCE-MAP-2026-10.md). A
  spot's answer opens, on today's view, with how many overflows upstream gave a status at the last poll, in
  ink: "Live status from 13 of 16 overflows upstream: none spilling at the last poll; 3 do not report, so
  could be spilling unseen." Where none did, it leads in bold with "Live sewage spill status unavailable",
  and the level under it is labelled "Modelled forecast" with its inputs. The compact headline leads with
  the status where right now is not known ("Live sewage spill status unavailable: low risk forecast"), and
  a raised day with nothing reporting says "(modelled, no live status)". The words are `liveHead` and
  `liveLine` in `levels.js`. "Forecast only: no overflow upstream reports live", under a big green "Low
  risk", was read as an observation at the Wye at Symonds Yat.

### Icons

One stroke set, 1.75 px, round caps: search, map, bookmark (Save and Saved), chevron (back links
and folds), and since the seventh round one for each tile's label (`ICON`: the
days, spills, water, right now, river level, rain, sun, rating, algae, map, nearby, the table, and a
question in a circle for Not known here).
The chevrons drawn in CSS (back links, folds, a tile's corner) and a select's arrow (`--arrow`) use
the same 1.75 px. The search icon (`SEARCH_ICON`) was still 2.2 on 2 October.
Inline SVG, so they inherit `currentColor` and need no file. The brand mark is inlined in every
header for the same reason: it needs no path to resolve at any depth.

From the fifth round to the seventh the one decorative element was the river line, the mark's
river turned to run across, under the list's heading and on the empty states. Ethan had it taken
off the pages on 2 October 2026: the picture of the fells is the motif now. The link-preview card
(`icons/og.png`, drawn by `scripts/make_share_image.py`) still draws it under the name, on the
paper, as the site's first screen looked in the fifth round.

### Layout

- **Header**, shared by every page: the slate bar (seventh round), the mark, the serif wordmark and
  the main links in white (from 2 November 2026: Plan a swim, Saved, Accuracy, About, Research Lab; "Home and Plan
  as reference screens", below). The current page is underlined in white.
- **App, desktop:** every view is a page under the header from 1,100 px (20 Oct 2026). A spot opens as
  a page: the map moves into the spot's own tile, 400 px tall; the opening spans the page over the
  wide sky (`icons/fells-wide.webp`, `make_sky_image.py --wide`), and under it two columns, 5 to 7,
  1,180 px at most: the five days, nearby and the water on the left, the map and why on the right.
  **Replaced 1 November 2026** by sections across the page ("The spot page on a desktop", at the end): the two
  independent columns left a long left column beside an empty right half below the first screens.
  Before, a spot was 3,803 px tall in the 460 px column at 1,440 x 900, beside a map already used to
  pick it. The list, Saved and Plan a swim match it (`cols`, `col-list`, `col-map`): the opening
  (`.lead`) centred over the wide sky, 760 px at most, the back link at the left edge as on a spot;
  on the list the search and "Show spots near me" share a row, as do the day and "Low risk only";
  under it the view on the left (5) and the full map on the right (7), in a glass tile labelled Map
  that is sticky under the header, the screen's height less the header and two 24 px gaps, never
  under 480 px. It keeps its controls, its legend (wrapped to the tile, above the credit) and
  click-anywhere. The page scrolls as one, in the panel, so the list keeps its place and the map its
  view when a spot is opened and closed. At 1,440 x 900 the map is 646 x 735 (880 x 836 beside the
  560 px column before); the list's opening ends 425 px down, so 427 px of the 788 px tile show on the
  first screen, and a river picked from the search scrolls the page until the whole tile is in view
  (`mapInView`). In the tile the map takes quarter steps of zoom (`snapMap`) and fits all the spots
  close to their own bounds, clear of the legend (`fitAll`): zoom 6.5 there, where a whole step left
  England under half the tile. A phone's map and the desktop's column keep whole steps and their fits. About and the foot share the 1,180 px
  frame, About's text at 720 px.
  From 801 to 1,099 px a spot is one 720 px column, and the list, Saved and Plan keep the old layout:
  map left, a 460 px column right. One 720 px column would put the map between the opening and the
  first spot: the opening ended about 520 px down at 1,440 before it was shortened, so with a 320 px map tile (a spot's at
  this width) the first spot would start near the foot of a 900 px screen (an estimate, not built).
  Two columns would leave the list 380 px wide, a phone's. A row's five days carry their short names ("Tue") over bars 32 px wide from
  1,200 px. On the list the day and "Low risk only" are the opening's alone; the map shows its own
  pair only on Saved and Plan, which have none.
  Saved since the second outside review (20 Oct 2026: "give the saved forecasts more width and make
  the map secondary... the nationwide map currently dominates even the empty Saved page"): the
  forecasts take the wide column and the map the narrow one, 7 to 5 (`cols(v, 'wide-list')`; 674 and
  482 px at 1,440), the map's tile 480 px tall, still sticky. With nothing saved there is no map at all
  from 1,100 px: the page is one 720 px column (`solo`). This turns round part of the layout of 20 Oct
  2026 for Saved alone: the list and Plan a swim keep 5 to 7. From 801 to 1,099 px Saved keeps the map
  on the left.
  **App, phone:** list first, the map one tap away in the bar at the bottom, a spot's page with its
  own small map. Unchanged: the two columns are `display:contents` there, so the order is the one
  stack it was.
- **Prose pages:** one 720 px column, serif headings, 17 px text, a summary box where a page has an
  answer in a few lines, and the shared foot: one line about what the site is, then the small links.
- **Accuracy page:** since 24 October 2026 (review C5), a one-screen summary opens it, under the lede: four
  figures in the ruled definition list, one sentence each (spills warned of, warnings that came true, pairs ranked
  the right way round, lower error live), then the warnings by company in one line, computed from the scorer's rows
  (the share warned of at the company the model learned from, the other companies together, and the range among
  those with 100 spill forecasts or more), then the contents list, which now starts with the warnings and In short.
  Every figure comes from `verification.json`; none is written in. The held-out year's lower error and the count of
  lab samples, tiles until then, are in In short. The rest below keeps its order. Before that the page opened with
  the forecasts as warnings (4 October 2026): a plain sentence with the figures, the
  share right always beside what saying "no" every time gets right, then a two-by-two table of hits, misses,
  false alarms and correct quiet days, each count over its name so it fits a 320 px phone. Under it (11 October
  2026) the warnings by company, a sentence and a table, since most hits were at the one company the model
  learned from, then the error read as a chance against both the long-run rate and a flat forecast at the
  period's own rate. Then the same for the E. coli estimate. A scored row is a forecast (one overflow, day and
  lead), never called an overflow-day, and days are counted, never spanned. Then the four numbers that matter
  in a ruled definition list, a short "in short" list,
  a contents list, then sections in the same order as before, with "Did the forecast run on time?" last of the
  live ones. The held-out ranking (an AUC) is said as pairs, "93 in 100", over "Pairs ranked the right way round"
  and a line saying it is a ranking, not a share of forecasts right (4 October 2026): as "93%" under "warned of 21% of
  spills" it read as accuracy, and 93% is also NSW Beachwatch's headline figure, a different measure. The opening
  paragraph is short sentences, one idea each. Tables share one style; the three
  reliability tables draw forecast against observed as bars. A table wider than the screen scrolls
  sideways in its own box, between two hairlines, and the bar column keeps at least 120 px. The
  scoring rules fold away under "How the live scoring works", so the page opens on results.

#### Head of every page

Each prose page's `<head>` carries, in this order:

- the title, "Page · SwimSignal", and a meta description (Terms and Privacy have none);
- `theme-color`, the header's slate, `#3d5b5d`, so the browser's own bar runs on from it (one
  value: the site is light only);
- the icon, `icons/icon.svg`, and the Home Screen icon, `icons/apple-touch-icon.png`;
- the stylesheet, `page.css`;
- preloads for the two faces every page uses, `SourceSans3-latin.woff2` and
  `SourceSerif4-latin.woff2`, so that text swaps into them sooner. The italic is rarely used and
  is not preloaded.

The pages were written for an API server (removed 20 Oct 2026), so these links start `/static/`;
`scripts/build_site.py` rewrites each one for the static site (`REWRITES`), and the icons are the
site's own, `src/dipcast/site/icons/`. The 404 page, which the build writes, has the same head with
absolute links, `noindex` and no description. The app page's head is its own, in `index.html`: it
adds the manifest and the Home Screen tags, and asks for `data/spots-lite.json` (`FORECAST`, which
`main()` awaits). Every view's largest paint is the picture behind its opening words. Asked for
later, the forecast waited for the scripts at the foot of the page and the picture for the
forecast (5 October 2026). Since then the build writes each view's opening into the page, and since
5 November 2026 the phone's picture too: `build_site.with_inline_sky` puts `icons/fells.webp` into
the page's style as a data address, so nothing is fetched before a phone's first paint. On a slow
phone connection that paint, and the largest, came at 0.91 s rather than 1.46 s in 18 of 18 runs
of a probe, and at 0.93-0.96 s rather than 1.49-1.73 s in 20 of 20 of Lighthouse's own throttled runs
on a GitHub runner (8 November; on a loaded Mac about half had painted at 2.7 s, PR #617). The page is 10.7 kB larger compressed, and the 9.0 kB
request is gone. A wide screen still preloads the wide
sky, `icons/fells-wide.webp`. A spot's page asks for the spot's own file there too, `data/spot/<id>.json` (`DETAIL`): its overflows and guide, which `spots-lite.json` leaves out (6 October 2026). The Home Screen app's status bar is
`black-translucent`: the page draws under it, its white text sits on the slate, and the header's
top padding takes in the safe area. (From the fifth round to the seventh it was `default`, dark
text, over the paper header.) Nothing in any head is fetched from another site: the app's map
library is this site's own (below). The API server's `/` sends a visitor to the site
(`DIPCAST_SITE_URL`, else swimsignal.co.uk); its own map page, `static/index.html`, which had the
system font, uppercase pill badges and a palette of its own, was removed on 2 October.

#### The map library and the offline copy

Leaflet 1.9.4 is served from this site, `vendor/leaflet/` (from `src/dipcast/site/vendor/leaflet/`,
which the build copies), with its BSD 2-Clause licence and a `VERSION.txt` beside it, for the same
reason as the fonts: no third party receives a request when a page opens. Until 2 October it came
from unpkg.com, which the privacy notice then had to list. The page still pins both files by hash
(`integrity`), and a test checks the hashes against the files; an upgrade replaces the files and
the two hashes together. Its stylesheet is preloaded and becomes a stylesheet when it arrives
(`onload`), so it does not hold back the first paint; only the map uses it, and the map is drawn
after every script has arrived.

The offline copy (`sw.js`) stores only this site's files. Its cache is named `dipcast-<stamp>`,
where the stamp is a hash of the files it stores or that decide what it stores (`SHELL_SOURCES` in
`scripts/build_site.py`: the page, the worker, the scripts, the stylesheet, the icons, the picture,
the fonts, `vendor/`). The build writes the stamp into the worker, so a changed file changes
`sw.js`, browsers install the new worker, and it fills a new cache from the server (`no-cache`),
deleting the old one when it takes over. A hash of the files, not the commit, so a commit that
touches neither (the model, the tests) does not make every visitor download the shell again. The
page asks for `levels.js` and `experience.js` at `?v=<stamp>`, so a page and its level rules always
come from one build, even when one of them loses the 4 s race to the network. A file added to the
worker's `SHELL` belongs in `SHELL_SOURCES` too. The `dipcast-` prefix stays: the worker and the
page's "Turn off the offline copy" clear caches by it.

### What a swimmer wants first (second round, 1 October 2026)

The question a swimmer brings is one of three: is my spot all right today or this weekend; where
near me is low on Saturday; why is it high, and when does it ease. So the home page opens on the
answer. First the heading, one line and the search. Then one row of controls, the day picker and
Low risk, with one muted line under it holding the caveat ("Forecasts, not water tests.") and the
week's best day. Then the saved spots, or one line on how to save one. The kinds of water (rivers,
lakes, bathing waters) are a second row under All spots, because they narrow that list only. The
list carries no colour key: each row says its level in words, and the bars are explained once at
the foot of the list. On a 375 px phone the first saved spot is now above the fold; before, the
first screen was controls alone.

On a spot's page the issue time and today's weather share one muted line between the answer and
the five days, so freshness is read at the point of deciding. While the forecast loads, the home
page shows the list's shape in hairline grey rather than a line of text. Leaflet's own controls
(zoom, attribution, popups, tooltips) use the tokens, the one radius and the map lift, so the map
no longer carries a second visual language. A control keeps its own corner when focused. Fold
summaries and stand-alone text buttons are 44 px targets. (Since 2 October.) Every map's credit is
OpenStreetMap's alone; the terms credit Leaflet. On a map too narrow for the legend and the credit
side by side, the legend sits above the credit's line. A phone's Upstream map shows neither the
legend nor the list's controls, which covered the ringed spot. The phone's small map under a spot's
name is hidden from screen readers (`aria-hidden`), so its credit's links leave the Tab order
(`tabindex="-1"`): the credit stays on the map, a tap still opens its links, and "Open map" beside it
is the way in for a keyboard or a screen reader. (Since 7 October.)

### Where instead (third round, 1 October 2026)

A spot that reads moderate or worse on the day shown, or is rated poor, carries a "Lower risk
nearby" card after its answer: up to three spots within 40 km that are lower that day, nearest
first, each opening on the same day, with one line under them saying a lower level is not clean
water. A spot without a level is never offered, and nor is a water rated poor, because advice
against bathing applies there whatever the level of the spot beside it. In the hero's rows the
sentence with the figures stays in view and the explanation folds under "<label>: what this means"; the
EA advice and "A forecast, not a water test" stay visible. The list's counts begin with the issue
time. On the Saved page the cards come first and Compare below them. A redrawn view rises 4 px
into place over 0.22 s, as a picked day does, and not at all for anyone who asked for less motion.
The desktop legend is the title, the six levels in two wrapping lines and the overflows' key: about
half its old height. A spot's four actions are a two-by-two grid. The brand link is a 44 px target
(padding inside a negative margin, so nothing moves) and the mark's corner is 6 px, the small
radius.

### The way back (fourth round, 1 October 2026)

Back returns to the place it left. The list and the Saved page keep their scroll, and the row that
had the focus, whenever they are left (for a spot, for each other, by Back or Forward) or covered
by the full map, and get both back once on the way back: a reader at row 60 of 89 is not sent to
row 1, and the next Tab carries on from the row they opened. Explore and a fresh load still start
at the top. On a phone, a spot opened from a marker on the full map goes back to the map at the
view it had; its back link reads "Map", and closing the map forgets it. Every spot with a forecast
has a "Nearby" card: the three nearest spots within 40 km, whatever their level, each row giving
its headline. A spot that reads moderate or worse that day, or is rated poor, keeps "Lower risk
nearby", with only lower spots and the line that a lower level is not clean water. On a desktop,
"/" puts the focus in the search and Escape empties it.

Two wording rules came out of this round. A level word stands beside the thing at risk, never
beside the thing measured: the water-quality row says "Very high risk", and a list row "E. coli
risk 63%", because beside "Water quality" a bare "Very high" read as very good water. The
Environment Agency's classification words (excellent, good, sufficient, poor) are used only for
the Agency's own rating. And a button says what happens: the feedback form's button is "Send by
email", which opens the reader's email app with the message, with the copy of the text beneath
as the fallback; it was "Prepare email" followed by a second step.

### A field guide, not a dashboard (fifth round, 2 October 2026)

After four rounds the site still read as generated, and the reasons were specific (they are listed
in `docs/DESIGN-HANDOFF.md`): every block a bordered white card in a column, a saturated teal bar
the loudest thing on every page, a page grey so close to white that only borders separated
anything, seventeen type sizes, a Leaflet-demo map, and no motif. So:

- **One white surface per page.** The hero is the only card. Right now, River level, Nearby,
  Overflows, Day by day, the Saved page's sections and the About section are unboxed: a hairline,
  a serif heading, the content. The list and the Nearby rows lost their container and kept their
  dividers. The Saved page's spots are entries between hairlines, the name in the serif, then the
  headline and the strip. A list someone shared keeps a box while it is on offer.
- **A warm paper page** (`#f6f4ee`), so the white hero lifts without a border and the map reads
  as a different material.
- **A light header**: the paper, the mark and the wordmark in teal, ink links, a hairline. The
  phone's bar at the bottom is unchanged.
- **Six type sizes** (13, 15, 17, 20, 30, 36) as tokens, the spot's name and page titles at 36 (30
  on phones), the headline level at 30, then a real drop to the 17 px body. 40 px from the answer
  to the first section, 32 between sections, 8 and 12 within them.
- **Natural level colours**, moss, ochre, rust and brick, with darker text shades that pass AA on
  the paper and on white.
- **A grey map, then blue water**: the tiles in greyscale, so the markers are the only strong
  colours on it; markers a size larger with a 2 px paper ring; the legend the six keys in one
  line, with the overflows' key below it only while overflows are on the map. Still
  OpenStreetMap, which the privacy notice names. The same day the water came back as a muted blue
  (Colour, above): grey, the lakes had matched the woods and the fells around them, and at street
  level Derwent Water could hardly be told from the land. Faded OpenStreetMap colours were tried
  and dropped, because they bring back the green parks and the coloured roads that competed with
  the markers; so was a paper-coloured land, which turns the fells brown.
- **The river line** from the mark as the one decorative element.
- **Quieter controls**: the chips and the sort control lost their borders (words in the text's
  weight, the chosen one filled); the day strip lost its outer box.
- **Light only.** The dark theme was the light one with inverted tokens, not a design; the site is
  read outdoors, where the light theme's contrast is what counts; and keeping two palettes in step
  had cost each round effort. A dark theme, if wanted later, is a deliberate toggle with its own
  palette.

### The sky and the glass (seventh round, 2 October 2026)

Ethan asked for the cleanness of Apple Weather, and chose the closest of four mock-ups (a paper
version, Apple's order without boxes, Apple's tiles on paper, and this) over the recommended one.
What makes Apple's page clean, and what was taken from it:

- **One answer, first.** The level and "risk" at one size, the title's (36 px, 30 on phones), in
  semibold sans and the level's colour: "High risk", since a bare "High" read as high what. Under
  it, what set it and when ("Sewage spills today"), where the five days go ("Low risk by Tuesday",
  Apple's high and low) and the issue time. Centred, with no box. The first build set the level
  alone at 72 px Light with a small "risk" beside it, as Apple sets "19°"; Ethan found it goofy and
  too large, and picked this from three settings (Regular at 44, this, Bold at 30).
- **A sentence over the days**, as Apple's over its hours, saying something the headline does not:
  "About 13 of the 60 overflows upstream are expected to spill today, fewer each day after."
- **Data drawn.** The five days are rows with a bar of four bands, filled into the day's band and
  placed in it by what set the level (the exposure index, the E. coli estimate where it counts, the
  foot of high for a water rated poor), so the bar always agrees with the word beside it. Drawn
  from the spills alone, a water rated poor showed "High" beside an almost empty bar. The tiles draw
  the exposure index and the E. coli estimate on stepped scales, the river's level on its usual range, every
  overflow upstream as a dot, the rain as columns and the sun's path over the day.
- **One anatomy.** Every tile is a label with its icon, one figure, one drawing, one sentence, and
  the rest of the explanation behind a chevron in its corner: Sewage spills, Water quality, Right
  now, River level, Rain, Weather, the EA rating and the algae where they apply, then Nearby, the
  Upstream map, the overflows that matter most and the day-by-day numbers.
- **A background that is the place.** A picture of fells over a lake (`icons/fells.webp`, 8 KB,
  drawn by `scripts/make_sky_image.py`, so it needs no licence and no request to anyone else) hangs
  behind the opening of each view: its sky ends at the bottom of the answer's words, its fells fill a
  128 px band below them (48 px on a phone since 6 October 2026: see "The first screen"; the list's
  band is 48 px on a wider screen and 28 px on a phone since 14–15 October 2026), and it is
  the paper about 300 px further down. Its top rows are the
  `--sky` colour that runs on up to the header, so it has no edge. The weather data has only the
  day's high, sunrise and sunset, so the picture cannot follow the weather, as Apple's does. A
  photograph would be a separate job, with sourcing and licences. The picture is 500 CSS px wide; from
  2 October a view wider than that (a screen 501 to 800 px wide: a phone on its side, a small tablet) stretches it
  sideways to both edges at the same 600 px height, where before its sides showed as hard vertical edges.
- **Glass, light.** The tiles are frosted (`--glass`, a blur and 76% white). Measured on 2 October
  2026 over the darkest fell: the grey text and the level colours pass 4.5:1 at 76% and fail at
  64% (4.1 to 4.2), so the panes are three-quarters white and the picture shows through them only
  faintly. On the built pages (8,492 text runs, nine views at 320, 375 and 1440 px) every one passes
  AA, against the darkest pixel behind it: the closest are 4.70:1 on the sky and 4.82:1 on the
  glass. Nothing below the
  answer's words sits on the picture without a tile: on the list the saved spots, the hint and all
  the spots are tiles, and so is the empty Saved page. Plain white where a browser draws no blur, or
  the reader has asked for less transparency.
- **Saved as Apple's places**: each spot's name, its level with "risk" (20 px bold), what set it
  and where the week goes, and the week as small bars. The list shows the same cards on one tile.
- **Day by day on Saved** (second outside review, 20 Oct 2026: aligned, the weeks "would improve
  scanning"): a tile above the cards with every saved spot's five days in line (`savedGrid`; the
  cells are `weekCells` in `experience.js`). The names down the left, the days across the top
  ("Today", "Wed"), each cell the day's level with its noun ("Moderate risk") in the level's text
  colour under its 4 px rule, a link to the spot on that day. A day the forecast does not have says
  "No forecast", in grey with no rule. A spot whose level is the same every day has one cell across
  the five in its headline's words, with a rule only if that is a level: "No monitored overflow
  found upstream" in the plain teal, no rule. The Saved page's own cards no longer draw the week:
  the grid gives it once, in line, and the cards keep the answer and why. On a phone each name has
  its own line over its five days, so the days keep the width: 61 px each at 375 px ("Moderate" is
  53 px); the grid is never under 280 px, so a 320 px phone scrolls it sideways by about 20 px.
- **A slate bar on top.** Shown the old teal bar, a sky with no bar and a slate bar beside the
  paper header, Ethan chose the slate: a darker shade of the picture's nearest fells, so it frames
  the sky and echoes the fells under the answer, where the old teal swallowed the mark's teal
  square and competed with the level colours. The river line came off the pages at the same time
  (Icons).

What it reverses, knowingly: one white surface per page (round five) becomes tiles, as Apple's page
is; the level's headline grows from 30 px bold to the title's size, semibold; the light header
(round five) becomes a dark bar again, slate rather than teal. Uppercase labels, borders, shadows
and gradients stay out: a tile's label is normal case, and a bar's bands are steps. Overflow names
that arrive in capitals ("LITTLE SALKELD WwTW") are set in normal case (`nameCase`). The daily E.
coli figures left the five days for the water tile (today and tomorrow) and the day-by-day table.
The prose pages keep the paper.

### What the level counts (11 October 2026)

A Lake District water-quality group wrote that a "Low risk" at Waterhead on Windermere read as "the water
is fine", while rain washes in runoff from grazing land and roads whatever the overflows do, and the wind
decides whether an overflow's water reaches the shore. Nothing near the headline said what the level
counts. So a spot with a daily level has one more line in the answer, after what to do and before the
river line and the issue time (`levelScope` in `levels.js`, `.scope` in `index.html`): ink, the notes' size,
centred as the answer is, no box, no bold lead. Once a page, never in a tile. (20 October 2026: under the
five days, in their tile, after what to do; see "A tighter opening".)

- Every spot with a daily level: "This forecast counts sewage from the monitored storm overflows upstream,
  and the rain that makes them spill. It does not count treated sewage from sewage works, runoff from
  farmland and roads, wildlife or other bathers."
- On a river from May to September, where the E. coli estimate counts that day, the second sentence is
  "It counts treated sewage from sewage works, runoff, wildlife and other bathers only as an average. That
  average comes from the rain here and the time of year."
- Treated sewage, which a works lets out every day, was added to both on 11 October 2026, and to the Method
  page's limits and About's "What it cannot see": it is a source of its own, apart from the storm spills.
- A lake adds "In a lake, the wind decides where river water goes. The forecast does not use wind."
- Private sewage (31 December 2026, after a reader's point about Grasmere and Windermere): the second sentence
  is followed by "Nor does it count private sewage, from septic tanks and small treatment plants." (in season it
  joins the list counted as an average). Grasmere and the two Windermere basins add what a public source says of
  private sewage there (`privateSewageHere`; sources in Method, "Septic tanks and other private sewage"), as do
  Ullswater, Derwent Water and Loweswater, where the Catchment Data Explorer lists it as a confirmed reason. It is in
  no level: no record says when a private system flows. No map of them: the Environment Agency's permit register
  may not be published (conditional licence), and most small systems need no permit.
- A plain level keeps its own line, "Other risks apply: ...", which says the same in its place.
- "This forecast", not "the level": at a bathing water the level also takes in the Environment Agency's
  rating and the algae check, which are not forecasts. The words do not rename the level: whether to call
  it a sewage risk is Ethan's decision.

The Method page's "What the forecast does not count" (`methods.html#limits`) is the one place for each
limit and what a swimmer can do instead: runoff, treated sewage from sewage works, wildlife and bathers,
wind and mixing on a lake, spills in dry weather. The page for groups says the same under its levels, and
About's "What it cannot see" (which the decision record copies word for word) adds wildlife, bathers and
the wind. A record shows the lines that apply to its spot (`cannotSee` in `record.js`, 11 October 2026):
Dŵr Cymru's only where its overflows are upstream, and the E. coli estimate's sentence only where the spot
shows the estimate.

### A tighter opening (20 October 2026)

A second outside review: "Its long, centred introduction pushes the five-day forecast down", and "make
the important missing input visible without searching through the page". On a 375 x 812 phone the five
days began 739 px down at Long Bridges and 802 px down at Ludlow, below the screen. So:

- **The answer is one block:** the place, the level, why and when, where the week goes, a long spill that
  may be a fault, the river's separate hazard, one line on what the forecast could read, and the issue
  time. The five days follow at once.
- **What the forecast could read** (`coverLine`, `.cover`): ink, the notes' size, centred, just above the
  issue time. Clauses, each only where it applies: how many overflows upstream report live ("44 of 45
  overflows upstream report live; 1 does not", and "All 45 ..." too, so the line is there every time; on
  today's view only, and not where the line under the level already says "Forecast only: no overflow
  upstream reports live"); the days of the five with no forecast; "Overflows in Wales not counted (12% of
  the river above)"; "Today's EA advice not checked: open it before you swim", linked. A missing input is
  said as missing, never as low. The Wales and EA sentences that sat beside the level since 11 October are
  these clauses now, shorter, in the same place.
- **Under the five days**, in their tile (`answerAfter`, `.after`): what to do, at the sentence's size after
  a hairline, then what the level counts, at the notes' size. A picked day fills it again.
- **Kept:** the sky picture and its glass (seventh round), the 48 px and 128 px bands, the level's size,
  every word of what to do and what the level counts. The answer stays the same element, so the largest
  paint is still the picture behind it.
- Measured on the live data of 20 October 2026, the top of the five days' rows, before and after: Long
  Bridges 739 to 576 px at 375 x 812 and 684 to 543 px at 1440 x 900; River Dart, Spitchwick (low) 669 to
  529 and 677 to 558; Ludlow 802 to 600 and 740 to 585.
- **29 October 2026:** the sentence over the five days had grown again where an overflow too far away
  to count is named ("Grasmere sewage works overflow is upstream too, but too little of its water would
  reach here to count"), and with a flood alert the rows fell below the bottom bar at Waterhead (777 px at
  375 x 812, the bar at 748). That clause now ends what the level counts, under the five days
  (`answerAfter`), word for word. On the live data of 29 October, spots whose first day row did not
  clear the bar went from 7 to 3: Waterhead 777 to 706, Tonbridge 749 to 701, the three Windermere
  bathing waters 716 to 669. Still below it: Frensham Great Pond (the EA's advice against bathing comes
  first, on purpose), River Dart at Spitchwick (two overflows discharging now, 734) and Waterhead by 4 px.
- **Later on 29 October 2026 (the v2 mock-up, Ethan: "Build all of it"):** the spot's name comes first
  and the place (kind, water, size, `.kind`) moves under the issue time; why and when share a line
  ("Right now · Low risk tomorrow", `.wn`), as do what the forecast could read and the issue time
  (`.ci`). Words unchanged. On a phone the page is then the answer, the five days and "Lower risk
  nearby"; everything else goes in three folds named for the question each answers (`phoneFolds`):
  *Why this level* (where the risk comes from, the Upstream map, the day's tiles), *At the water*
  (readings now, the phone's small map, the rating, the practical guide, then reviews, visit notes
  and illness reports), *What this forecast cannot see* ("Not known here", what the level counts,
  the water-test line, the folded detail). Waterhead at 375 x 812 went from 8.7 screens to 3.3, Henley
  from 5.8 to 2.9. A desktop keeps its columns; crossing 800 px draws the page again. The Upstream map
  is closed by default on a phone: the trade-off Ethan accepted for a short page.

### River high and flood alerts (3 October 2026)

A high river and a flood are a different hazard from pollution, so they never set or colour the
level. They get one line in the answer, after where the five days go and before the issue time, on
every day's view (`flowLine` in `index.html`; the facts and their words are `flowFacts` and
`flowSentence` in `experience.js`). The line is in ink, centred as the answer is, its lead in bold,
and it always ends "A separate hazard, not part of the pollution level." The leads:

- "**River high**: the gauge at Addingham is above its usual range."
- "**River rising fast**: the gauge at Addingham rose 0.40 m between 08:45 and 14:30." (more than a
  fifth of the gauge's usual range in six hours).
- "**Flood alert in force here** (Environment Agency): Upper River Wharfe.", the area linked to its
  page, with "and 1 more" where there are others. "Flood warning" or "Severe flood warning" leads
  instead when that is the most severe. "Here", not "nearby": an alert is named only when the EA's
  outline of its area covers the spot's point on its water, or reaches its lake (26 Oct 2026: "nearby"
  had named the River Ure at Burnsall on the Wharfe, 16.7 km away). An alert for the spot's own river or
  lake whose area does not cover it, or one with no outline, is a quiet row of Not known here: "A flood
  alert or warning is in force that could not be matched to this spot." with the EA's flood map linked
  (`floodUnmatched`); never "nearby", since such an area can be 11.6 km away (Lower River Ure at Aysgarth). Alerts for other water are counted in the data, never named.

A failed check never reads as none in force, and it is not a hazard either, so it gets no bold line
in the answer (16 Oct 2026: in bold above the five days on 48 of 105 pages, it read like one).
Instead a quiet line, in the muted meta size, sits under the River or Lake level tile, or under
Weather at a spot with no gauge: "Flood warnings not checked for this forecast. See the Environment
Agency." (`floodUnchecked` and `floodUncheckedLine` in `experience.js`; `.t-note` in `index.html`).
The build asks a failed request once more, 20 s later, before it gives up
(`build_site.attach_flow_state`).

Nothing is said that may have stopped being true. A river word needs a gauge on the spot's own river
and a reading under a day old, and a rise needs its last reading under six hours old; a build over a
day old shows no line at all. Lakes get no river word, because the gauge matched to a lake can be on
a beck or river that shares its name (`build_site.attach_flow_state`); flood alerts apply to lakes as
to rivers. The same sentences go in a plan for today, and the flood ones, with the quiet "not checked" line,
in the Compare table's "Local warnings" row. The River level tile keeps its own words in ink too ("High water", "Usual
level"): "High" in a level's colour read as a pollution level.

### What to do (4 October 2026)

NSW Beachwatch gives an action with each of its levels; SwimSignal gave a level and why, and left the
decision to the reader. The answer now has one line on what to do, after where the five days go and
before the river line and the issue time (`levelAction` and `dayAction` in `levels.js`, `.act` in
`index.html`). Since 20 October 2026 it follows the five days instead, in their tile (see "A tighter
opening"); a spot with no five days keeps it in the answer. It is a sentence in ink, centred as the answer is: never a level's colour, a box or a
bold lead, so it reads as following from the level rather than as a second one. A picked day gets that
day's line, and very high names its day: "Avoid swimming here tomorrow: choose a lower day or spot." A
water rated poor, algae at the last check and the spots without a level have lines of their own. No
line says a spot is safe. The embed card and `alerts.json` carry the same line, and so does a push
notification for one spot, after its headline (4 October 2026: "Very high risk right now: sewage spills. Avoid
swimming here right now: choose a lower day or spot."); the saved cards and the list leave it out, since they are
for comparing spots. Each line and its sources are on the Method
page (`methods.html#actions`), which `tests/site_actions.test.cjs` checks word for word.

### Water on its way (4 October 2026)

Right now's level holds each spill in full until its water has passed the spot, its end plus its travel
time, and counts it for 48 hours after that (`transport.live_now_risk`). Before, a spill died off from
its end, so the headline eased while water from far upstream was still arriving, and before "should
clear by" did. A spill whose water has not reached the spot yet counts from its start: Ethan chose that
over also waiting for the water, which would have dropped headlines to "Low risk" with sewage minutes
away. So the level never waits; one line says when the water gets there.

- In "Where the risk comes from", after right now's sources and before the clearing time, when spills
  whose water has not arrived hold at least half of right now's risk (`now.arriving`): "Water from a
  spill 3.1 km upstream reaches here in about 20 minutes." The tile's other sentences' ink, no bold.
- The time is counted when the page is read: "in a few minutes" under ten, to the nearest ten minutes
  under the hour, "in about an hour", whole hours under twelve, then the part of the day as the clearing
  time says it ("by about Sunday evening"). Moderate or worse only, today only, and nothing once the time
  has passed.
- The Right now tile says "3 stopped lately: a spill counts until 48 h after its water has passed here."
  It said "3 finished in the last 48 h", which a spill far upstream now outlasts. "None stopped lately"
  where there are none.

### Water temperature (3 October 2026)

The Water temperature tile (`waterTile` in `index.html`; the reading is
`build_site.attach_water_temperature`'s) has the tiles' anatomy, after "Rain here" and before
"Weather", with a thermometer from the stroke set. Its figure is the reading in whole degrees, "14°"
with "C", in ink: a temperature is not a level. It has no drawing. Its sentence says where and how old,
counted when the page is read, not when it was built: "Measured at Bures Mill on the Stour, 10.9 km
downstream, 2 h ago." The fold says it is the nearest Environment Agency sensor on the spot's own river,
within 15 km, that has reported in the last day, upstream if there is one; that the water where you swim can be warmer or
colder; and that it is not part of the pollution level, with a link to the sensor's page. Rivers only:
a river sensor is not a lake's water. Where there is no such sensor there is no tile, since the
temperature is never estimated.

### Swimmers' reviews (3 October 2026)

On a place's page this is replaced by "Reviews with stars" (22 December 2026), under Waterline.

Reviews (`reviews.js`; the service is `reviews/`) are one more tile with the same anatomy, the last of
the part about the water, after the guide and the notes (see "A swimmer's order"). Its figure
is the share who would swim there again, "75% would swim here again", shown from three reviews
(fewer would make a percentage of one or two people), drawn as a bar in ink: a score is not a level,
so it never takes a level's colour, and no tomato, star or thumb stands in for the words. Under the
figure, one sentence ("3 of 4 swimmers would swim here again"), then the reviews between hairlines,
newest swim first: the yes or no in bold as the row's headline, then who and when ("Priya · swam 21
Sept 2026"), the text, photos as 72 px squares that open full size over the page, and Report (Delete
on your own review) in the meta size. The first three show; "Show all" opens the rest. The score is
also a link at the end of the line over the spot's name, the place's own facts, in the meta size,
never in the answer. Writing one opens a form in place of the button: a question to each field, in
the order a swimmer answers them, the yes or no as two buttons that fill when chosen, as a chosen
chip does.

### Practical guides (3 October 2026)

The practical guide (`guide.js`; the facts are hand-written in `guides/`, whose README has the
format) is one more tile with the same anatomy, in the part about the water, after the EA's rating and
before the notes and the reviews: facts first, then opinion. Its label is "Practical guide" with a signpost icon from the stroke set.
Its first line says how far to trust the whole tile: "Checked 3 Oct 2026 from the published pages
linked below, not on site", or "Checked on site", and past a year that fees, opening times and paths
may have changed. Then the facts as a ruled list, a topic's name over its facts, in the order a
swimmer meets them: parking, the path, getting in, getting out, toilets, changing, fees, opening
times, who can swim. Under each fact, in the meta size, who says so, in words: "**Verified**:
City of London Corporation" (the page linked) or "**A swimmer's suggestion**, from Sam, 12 Sept 2026.
Not yet checked by SwimSignal." No colour tells them apart, since colour on the page means a level,
and no badge or pill. Topics with no fact are named in one line, "Not in this guide yet: toilets,
changing", so a gap reads as unknown rather than as none. A photo runs the tile's width in the one
radius, its labels as numbered round markers (ink, with a white ring, as a dot has) and the same
numbers in a list under it, then the caption, the credit and the day. The tile ends with one line
and a link to the feedback form set to a guide. A spot without a guide gets a short tile asking for
one; a point clicked on the map gets none.

Since 4 October 2026:

- **One word.** "Verified" is the notes' word for checked against an official source, so the guide
  uses it too. Before that the tile said "Confirmed". The notes keep "confirm" for a swimmer saying
  something is still so. The files keep `status = "confirmed"`.
- **A dated record says "Source".** A fact from a record of a past date, such as a Defra designation
  consultation, says it is "a February 2026 listing, not a current check". Under it, "Verified"
  would contradict it, so its line is "**Source**: Defra, February 2026." (the page linked), from the
  file's `source_date` (since 27 October 2026).
- **One line for a run.** Facts next to each other under one topic, with the same line of who says
  so, share it. It shows once, after the last of them. Facts in a run sit 4 px apart, closer than the
  10 px between runs, so the line reads as theirs. A new topic, page, day or swimmer starts a new
  line, and a suggestion never shares a verified fact's line.
- **Fold after four topics.** Past five topics, the first four show and "Show all 7 topics" opens
  the rest, as the reviews and the notes do. At five or fewer all show, so the button never hides a
  single topic. "Not in this guide yet" and the photos stay below it. Farleigh Hungerford's tile was
  2,136 px tall on a 320 px phone; folded it is 789 px.
- **Bus and train** (30 October 2026), after Parking, from an operator's or a council's own page. Not
  listed under "Not in this guide yet", as the guides written before it would all gain the same gap.
- **The arrival guide** (prototype, `?arrive=1` only, `arrive.js`; docs/ARRIVAL-GUIDE-2026-10.md). The
  same facts and lines of who says so, in the guide tile's place, as a journey: getting there (by bus or
  train, by car), the path, getting in, getting out, toilets and changing, seasons and fees, each step
  numbered in the sans with its facts as the guide's rows. Then "Who can swim here", "The water" (a
  link to the forecast, nothing restated) and "What nobody has checked", each under a serif heading at
  the body size over a hairline, so that permission, the way in and the water read as three separate
  things. A step with no fact says "Nothing in this guide yet."; a step a photo would make findable
  says "No photo yet of the place to get in." beside a camera from the stroke set, muted, not boxed.
  A photo sits in the step of its `topic` and no other; an overview leads the journey; a sign's photo
  sits under "Who can swim here", after a line saying its wording now and its scope are not verified.
- **Historical photos** (30 October 2026): Geograph's, under CC BY-SA 2.0. The line under one says
  "**Historical photo** by Oliver Dixon, taken 16 May 2023", the title linked to its page, the licence
  linked to its deed, the changes, that this copy is under the same licence, and that it is not
  SwimSignal's and shows that day only, not today's access, permission, water level or conditions. No
  labels on it, and no "Photo:" credit in the caption, which the line already gives.
- **Who can swim stays in view** (30 October 2026). Past the fold, the first four topics and Who can
  swim show, wherever it falls; the fold still opens only when two or more topics would go.

### Notes on a visit (3 October 2026)

A review describes the place; a note describes a day. The notes (`visits.js`; the service is the
reviews Worker in `reviews/`) are one more tile, "Recent visits", with a flag from the stroke set.
The order in the part about the water is the guide, the notes, the reviews. The tile is there only
while reviews are on, and never on a point clicked on the map.

- A note is ticks from a fixed list ("Entry steps or path damaged", "Car park closed", "Very busy",
  "Water looked clear"), a few words and one photo. The ticks, joined by " · ", are the row's headline
  in bold, as a review's yes or no is. Then the meta line ("Seen yesterday · shown until 1 Nov unless
  confirmed again"), the words, and the photo as a 72 px square.
- Each tick ends by itself (`VISIT_KINDS`, which must match `reviews/src/rules.js`): a day for how
  busy it was, a full car park and good news; two for rough water; three for pollution; seven for
  algae; 14 for a closed car park or way in; 30 for damage and a new sign.
- Worst first: suspected pollution or algae, then hazards, then the rest, then good news. Four show,
  and "Show all 6" opens the rest. A good note never sits above a warning. Where the forecast or a
  note warns, a muted line above the first good note says the good one changes nothing, such as "A
  good visit does not change the forecast above."
- Two words are kept apart. **Confirm**: another swimmer says damage, a closure or a sign is still
  there, with "Still like this"; the meta line then says "confirmed by 1 more swimmer, the last today",
  and the tick's days start again. **Verify**: the operator names an official source for a note of
  pollution or algae. Until then the tick reads "Suspected pollution" or "Suspected algae" over "Not
  verified: what one swimmer saw, not a water test."; once verified it reads "Pollution" or "Algae"
  over "Verified: <the source>." Only those two can be verified, and only damage, closures and signs
  confirmed.
- No level colour and no badge on a note: a note is not a level.
- A note of ticks alone is published at the next build without being read first
  (`PUBLISH_TICKS_AT_ONCE` in `reviews/src/rules.js`; kept on 4 October 2026). A note about today is
  worth little two days later, the words are the site's own and it names no one. Words and photos
  are read first. Against a false tick: ten notes a day per connection, "Not verified" on pollution
  and algae, Report, and Delete on `/moderate`.
- The form opens in place of "Say what it's like today". "When were you here?" is Today or Yesterday
  as two chips; the ticks are chips two to a row. Ticking pollution or algae shows the Environment
  Agency's and Natural Resources Wales's incident phone numbers.

### Illness after swimming (4 October 2026, off until Ethan switches it on)

One more tile after the reviews (`illness.js`; the service is the reviews Worker, `reviews/README.md`,
"Illness reports"), there only while reports are on. Its label is "Illness after swimming" with a
thermometer from the stroke set. No report is ever shown, only counts, from five.

- The figure is a count in ink, never a level colour: "6 reports in the last 30 days", or, when the
  30 days have fewer than five, the 12 months' count. Then one sentence, "6 swimmers reported being ill
  after swimming here in the last 30 days, and 11 in the last 12 months.", and "Unverified: what
  swimmers told the site, not a test of the water or a diagnosis." A spot without a count says "No
  count to show: fewer than 5 swimmers have reported being ill after swimming here in the last 12
  months."
- "I got ill after swimming here" is a plain button, not filled: the tile is not an invitation. The
  line on getting help, "Unwell now? Call 111 or go to 111.nhs.uk ...", sits outside the part the form
  replaces, so it stays in view while the form is open.
- The form is the reviews' form: the day of the swim from a list of the last 15 days, the symptoms and
  the onset as the notes' chips, two to a row, the doctor question as two chips, and the consent as its
  own tick with the words "information about my health". An onset that would fall after today is
  shown but cannot be chosen.

### The E. coli estimate out of season, and Not known here (20 October 2026)

An outside reviewer looked at the Thames at Long Bridges, Oxford, on 20 October 2026: "Moderate risk" in the
answer, and under it an E. coli tile whose figure was "56%", labelled "Untested in October". They read two
answers to reconcile, and wrote that publishing a precise number gives it authority whatever the text beside it
says. They asked for observations, missing information and experimental estimates to sit apart.

- **No percentage in view out of season.** From October to April (`ecoliUntested`) no E. coli percentage is in
  a tile's figure, a picked day's row, the shared picture, the organisers' page or the decision record. The tile
  is named "Experimental E. coli estimate"; its figure is "Out of season" (`ECOLI_OFF` in `levels.js`), with no
  band and no scale, whose dot was the figure; its sentence is the one that said what the level counts instead.
  The daily figures fold under "Experimental estimate", with the live record and the Welsh test. The tile goes
  last, after the tiles of what is observed. A picked day's row does the same. The shared picture gives the rain
  under each day unless all five are in season. The organisers' page and the record give `ECOLI_OFF_SAID` in the
  row's place. The day-by-day numbers keep the figures, marked †, since a reader opens that table for the
  numbers; its note says they are experimental. In season nothing changes. On 11 October the band had already
  gone ("Very high risk" under a "Low risk" answer read as a contradiction).
- **Not known here.** One tile straight after the five days, a row for each thing the page could not see, as a
  picked day's rows: the label, two or three words on the right ("1 of 45 not reporting", "Not checked", "Not
  counted", "Not confirmed"), then the sentence it had before. The rows: live readings missing (the overflows
  that could be spilling unseen, a feed down or stale), overflows in Wales, today's EA advice at a bathing water,
  access (the desk check; it was a paragraph under the five days), flood warnings not checked (a note under River
  level since 16 October). No tile where there is no gap. The Right now tile keeps its count and "44 of 45 report
  live."; which do not, and why, moved to the tile.
- **Kept beside the answer as well:** the lines for today's EA advice and Wales (11 October: beside the level,
  where "Low risk" and "Usual care" had stood in for them). Their rows repeat them, so the tile is whole. A long
  spill that may be a monitor fault stays in the answer only: it is a reading, not a gap.
- **Not done:** headings over the tiles ("Forecast", "Observed", "Experimental"), which would put words between
  tiles; proposed in the pull request with a mock, to wait for user testing.

### What the level rests on (4 October 2026)

One tile (`evidence.js`) after the forecast's tiles, folded whole as the day-by-day numbers are (6 October
2026: its figures are on the tiles above it). It lists the
evidence the level rests on, each item with how old it is and whose it is, and then says what there is
none of here. Its figures are already on the tiles above it. This is the one place where their ages and
sources sit together, and the only place with the latest lab sample.

- The rows are a picked day's rows (`.factor`): the item on the left, its age on the right, what it says
  in ink, then whose it is at the meta size. They sit 8 px apart, not 12. Measured at 375 px on the data of
  4 October: five rows (Wharfe at Cromwheel) make a 554 px tile, two rows and a gap (the Eden at
  Armathwaite) 306 px.
- The items, in this order: the overflows upstream (discharging, stopped lately, and how many report
  live, with why the others do not: offline, a feed that is down, a stale feed with its last update, or no
  live feed); the rain; the Environment Agency rating and its year; the algae at the last check; the latest
  lab sample. These are what the forecast takes in, not what it gives out: the exposure index and the
  E. coli estimate stay in their tiles. The river level and the water temperature are left out: they are
  not part of the level, and their tiles date them.
- Ages are counted when the page is read, in UK time: "1 h 30 min ago" within a day, as the issue time
  says it, then "Yesterday", "10 days ago", then whole months.
- The lab sample is one sentence: the count, the day, and whether the count is over 900, the line the
  E. coli estimate is about: "380 E. coli per 100 ml, taken 24 Sept: under 900." A fact about the number,
  not advice. 900 is the inland "sufficient" standard's (Bathing Water Regulations 2013, schedule 5), on a
  90-percentile evaluation over four seasons, so one sample sets no rating; the comparison links to the
  About section's E. coli entry, which says so. A count of exactly 900 is "not over 900". A count given as
  a limit is compared only where the limit settles it ("Under 10 …: under 900"; "Under 1,000 …" is not
  compared). The Compare table on the Saved page gives the sample in the same words (`evidenceSample`).
- The gaps come last, under a hairline, a sentence each, in ink: "No lab samples, algae checks or rating
  here." (the facts only: the line under the five days already says it is not a designated bathing
  water), "No monitored overflow within 60 km upstream, so no spills to go on; farms, wildlife and
  unmonitored sources are not modelled.", "No rain forecast arrived for Thursday.", "No lab sample here
  this season." A sample missing because the build had no samples file says that instead, and links the
  Environment Agency's page.
- Runoff from farms (18 October 2026, review task D7). Where the Environment Agency's Catchment Data
  Explorer lists agriculture and rural land management as a confirmed or probable reason the spot's water
  body does not reach good status, under "Pollution from rural areas", the gaps say so in its words and
  with its certainty, "Environment Agency" linking to its page for the water body: "Runoff from farms here
  is not modelled. The Environment Agency lists agriculture and rural land management as a probable
  reason this stretch of river does not reach good status." A lake is "this lake". Under the no-overflow
  gap, which already says farms are not modelled, only the second sentence. It is a gap, not a row: the
  level does not take it in. The Agency's reasons are about the water body's plants, animals and
  chemistry, not bacteria, so the line says nothing about today's water. "Good status" is left as the
  Agency says it; its page, one tap away, explains it. On the data of 18 October 2026, 36 of the 105
  spots carry the line (23 rivers, 13 lakes), the two Wye spots among them, both "probable".
- No level colour anywhere in it: the rating's word is in ink here, since its tile already colours it.
- Not on a point clicked on the map, nor on a spot without a forecast, whose answer says why.

### How the forecast has done here (6 October 2026, draft)

One tile (`spotscores.js`) right after "What the level rests on", from `data/spot_scores.json`
(`src/dipcast/spot_scores.py`). The live scores are per overflow, so the tile gives the plain sums of the
spot's upstream overflows' rows in `data/verification_live.csv`, under the Accuracy page's rules and its
High risk line (a 40% spill chance at the overflow). Nothing is weighted by reach, so each count can be
found in the CSV.

- Two short paragraphs, then a link to the Accuracy page, then the tile's fold for the definitions.
- First: since when, at how many of the overflows upstream, how many overflow-days, how many with a spill.
- Then one of three: no spill ("nothing yet to judge its warnings by"); under 10 spill days (the counts
  and "Too few spills to give a share: that takes 10"); or 10 or more (the share, worded as the Accuracy
  page words it, "It warned of 26% of those spills", with its counts, and the Accuracy page's "too few to
  judge across different weather" while under 14 days). False alarms are counted as forecasts, as hits are.
- None scored: says so, and why an overflow cannot be scored (no live feed, or no day that passed the
  scoring rules).
- Never "accurate" or "safe". No level colour.
- Not on a point clicked on the map, a failed forecast, an isolated lake, a spot with no monitored overflow
  upstream (What the level rests on already says so), or when the file is missing.

### Today's EA advice (4 October 2026)

The Environment Agency's short-term advice against bathing, after a pollution incident or an algal
bloom, cannot reach the forecast: its service refuses the build's machines, and its API does not answer
other sites' pages. On a designated bathing water's page the rating tile now ends in a fold, "Today's EA
advice" (`eatoday.js`), as each English coastal site on the coverage page has (#116).

- It sits under a hairline at the foot of the tile, after the rating's sentence and its "what this
  means". The summary is in the notes' size at 600, with the folds' chevron. One per page: a picked
  day's rating row has none.
- Opening it loads the EA's embeddable panel for the site, once per page view, from the reader's
  browser, in a frame sandboxed with scripts off that sends no referrer. Nothing is stored. The panel
  keeps the EA's design, since a page cannot style another site's frame, at most 343 px wide as on the
  coverage page. A page cannot read the frame's height either, so it is fixed: 280 px, as on the coverage
  page, and 340 px for a site with no rating yet, whose panel adds two lines saying so; under 375 px wide,
  330 and 400. Measured on the 38 panels on 4 October 2026 (`index.html` has the figures), 280 px alone
  cut the EA's credit line off six panels at every width and seven on a 320 px phone.
- Under it, muted, in the notes' size: "The Environment Agency's own panel, loaded 4 Oct 2026, 16:45. It
  shows no issue time, and browsers may keep it for up to an hour. No warning is not a water test."
- The line under the five days points to it, and its link opens the fold: "Open Today's EA advice, below,
  for the Environment Agency's own panel. It shows any advice against bathing there today, which this
  forecast does not include." (6 October 2026: it said the fold "shows" the advice, but the fold shows
  nothing until it is opened, and the page may not open it for the reader, since the privacy notice says
  the EA is asked only when you choose to.) The rating's sentence no longer says the page lacks the advice.
- The line under the panel ends "If the panel does not show, open the EA's page.", linked (6 October 2026).
  The closed fold's link to the EA's page was replaced by the frame, so a panel that did not load (offline,
  or a frame the browser blocks) left no way to the advice.
- Out of season the panel still shows an open incident: on 6 October 2026 Frensham Great Pond's read
  "Bathing is not advised today due to pollution from harmful algae", Hampstead Heath (Mixed Pond)'s
  "Pollution forecasts will resume when the season starts", and Wharfe at Cromwheel's, rated poor,
  "Bathing is not advised".
- It never sets the level, since the page cannot read the frame. It is not in the embed, the organisers'
  sign or the alerts.

### The swim journal (4 October 2026)

A swimmer's own record of swims (`journal.js`), on the device only. It replaced the one-tap log, "I
swam here today", and reads its entries.

- **On the Saved page, not a page of its own.** A phone's bar at the bottom has three tabs and its header
  one link; a `journal/` page would have needed a fourth tab, or been reachable only from Saved. Saved is
  already the page about what this device keeps, and the one-tap log was there. The journal is its last
  tile.
- **"Log a swim"** takes the log's place in a spot's four actions and opens a form in a tile under them,
  the reviews' form: the day, a note of 280 characters, up to three photos, then the time and the minutes in
  the water side by side (one above the other at 360 px and under), then "Kept with the swim", what will
  be kept, in the journal's words. Until 17 November 2026 the time and the minutes came before the note
  (see "Saved and the journal, less in the way"). The day and the time are filled in, so logging is two taps where it
  was one. No health questions: the illness reports are separate.
- **"Only on this device."** in bold leads the form's line and the journal's: reviews and notes on a visit,
  further up the same page, are public.
- **What is kept** is what the page showed when the swim was logged: the level and what set it, in a picked
  day's words ("Moderate risk: sewage spills"; right now's spills where they are worse), with the forecast's
  issue time; the rain in the last two days; how many overflows upstream were discharging; the river level
  and the water temperature where the page showed a figure. Only for a swim on the day it is logged, at or
  after the forecast's issue time: the page has no forecast for the days before, and one issued after the
  swim was not there when they swam (a swim with no time keeps none, since that cannot be told). The form
  says which of these it is, under "Kept with the swim".
- **A row** is a review's: the day and time in bold, the spot (linked while it is listed) and the minutes,
  the level in its text colour with "in the forecast issued Sun 4 Oct, 15:29", the figures in the meta
  size, the note, the photos as 72 px squares that open full size, then Delete. No link that sends anything,
  since the journal is private (Ethan, 4 October 2026: the one-tap log's "How was it?" went). Five show,
  newest first; "Show all" opens the rest. A one-tap log entry shows its level "in the day's forecast".
- **A copy**: over the swims, under the journal's first line (17 November 2026; it was under the swims, with Delete
  all, which stays at the foot). "Save a copy" makes a file of the swims, notes and photos (a phone offers its share sheet);
  "Add swims from a copy" reads one back, leaving out swims already there. It is how the journal moves to
  another phone, or between Safari and the Home Screen app on an iPhone, which keep separate storage.

### A point off the list (3 October 2026)

A click on the map away from the listed spots (`anypoint.js`) gives a forecast for that point, worked
out in the browser from the files in `data/anypoint/`. On a phone only the full map takes the click.
The card is a listed spot's card (`render` in `index.html`) with these differences:

- The line over the name begins "Unlisted point: not hand-checked".
- No Save. The spot's four actions (the link, the picture, Log a swim, the feedback link) give way
  to one button, "Request this as a spot", which opens a request on GitHub with the point's position
  filled in.
- No E. coli estimate: the Water quality tile reads "not estimated" and says the estimate needs a rain
  forecast for the spot itself, which only listed spots get.
- No practical guide, no notes on a visit, no reviews and no river or flood line.
- The map rings the point with the open spot's teal ring; the point has no marker of its own.
- A click in Wales or Scotland, or on their estuaries, reads "Not covered by the forecast" and "SwimSignal
  has overflow data for England only, so it has no forecast here.", with no request button. The overflow
  data covers England only, so "No sewage risk" there would be false (`outside_england.json`).
- A click anywhere on the island of Ireland, or on its sea loughs, reads the same, ending "no forecast in
  Northern Ireland." or "no forecast in the Republic of Ireland." (4 October 2026). Before, it read "No river
  or lake near this point has a monitored storm overflow within 60 km upstream", which SwimSignal had no
  basis for: its river map has no link there and it reads no Irish overflow data.
- Outside England the card's sentence "This is not a designated bathing water, so the Environment Agency
  does not test it for bathing" gives way to the official source there, after "A forecast, not a water
  test: check the signs at the water before you swim.": DAERA's Bathing Water Quality Dashboard in Northern
  Ireland, the Environmental Protection Agency's beaches.ie in the Republic, and in Wales and Scotland the
  coverage page, which links to Natural Resources Wales and the Scottish Environment Protection Agency.
  The words say who publishes what, and nothing about the water.

### The list's order: lowest risk first (29 October 2026)

The list opens lowest risk first, the question a swimmer asks ("where can I go?"), in place of A–Z by area.
Four sorts: Lowest risk, Highest risk, A–Z, Near me (`SORTS`; Ethan: "surely we want to be able to sort for
lowest risk, and even lowest risk near me?"). The order (`lowOrder`): low, moderate, high, very high, then
spots with no level, then spots whose official notice restricts swimming, last of all whatever their level
(the reverse of Highest risk, where they lead); the nearer first among equals once a place is given; then the
name. A line over the list says "Spots with an official notice come last." while one is in it. A–Z keeps the
areas; the other sorts are one list. Once a place is given, the cards over the list are the lowest-risk spots
within 30 miles in that order (`nearCards`, "Lowest risk within 30 miles"); with none so near, the three
nearest ("Near you"). Before, the three nearest of any level put River Avon, Warleigh Weir (high, 13 miles)
above the Wye at Symonds Yat (low, 27 miles) for a Bristol location. The trade-off: a close moderate spot is
not among the cards when low ones lie within 30 miles; the list, nearest first under Near me, still has it.

### A swimmer's order (6 October 2026)

A spot's page had grown to 7,087 px at 375 px wide (Wharfe at Cromwheel, about nine screens), and its
order followed when each part was built: ten tiles of readings came before the practical guide, the notes
and the reviews, and the Upstream map was near the bottom. The page now follows a swimmer's questions, in
three parts, with no heading of their own (each tile keeps its label, and no eyebrow is added):

- **Should I go**: the answer, the five days, the phone's small map, Nearby or Lower risk nearby.
- **At the water**: the Environment Agency rating, with Today's EA advice at its foot, then the practical
  guide, the notes on a visit and the reviews (and the illness counts, when on). The rating leads because
  it carries the Agency's advice, which stays in view, and because Today's EA advice is the box the line
  under the five days sends the reader to.
- **Why**: "Where the risk comes from" in words, the Upstream map (phones), the tiles of readings, What the
  level rests on, the overflows that matter most and the day-by-day numbers. The last three fold whole,
  with the tile's label as the summary, since their figures are on the tiles above or on the map. The
  overflows' explanation, in a tile's corner fold elsewhere, sits under the rows once the tile is open,
  because the corner would sit on the fold's own chevron.

The order is the DOM's, not CSS `order`, so the keyboard and a screen reader meet the parts in the same
order: after a spot opens the focus is on its name, and the next Tab stops are the five days, the EA
advice link, the map button, Nearby, the rating, the guide, the notes and the reviews. The notes and the
reviews still mount after `#guide`, which stays a child of `.stack`. A tile added after What the level rests
on falls inside Why without any change here. Nothing was removed.

Measured at 375 px on the data of 6 October 2026 (Wharfe at Cromwheel; y is from the top of the page): the
page is 6,079 px, from 7,087; the part about the water starts at 1,642 px, where the practical guide was
at 3,685 and the reviews at 4,839; Why starts at 3,289. At 1,440 px the panel is 5,030 px, from 5,929. A
spot with no overflows (Semerwater) is 3,644 px, from 3,866; a point off the list, 3,755 from 4,177.

Two other orders were shown to Ethan with this one: the same order with nothing folded (7,087 px, the
same as before), and the whole of Why under one fold (4,193 px), which hides the readings' tiles and the
map he chose in the seventh round.

### Why each nearby spot (20 October 2026)

An outside review found the Nearby card around Oxford offering other places on the Thames, which can
share pollution sources, with nothing to say so: Long Bridges, at moderate risk, offered "Lower risk
nearby: River Thames, Hurley", 87 km of river downstream. Each row now has one more line under its meta
line, in the planner rows' `.why` style (the note size, ink): why it is there, from how its water is joined
to this spot's (the build's `catchment` and `linked`, `src/dipcast/spot_links.py`).

- "Same river, shares overflows with this spot." ("Shares overflows with this spot." between a river and a
  lake, or rivers of two names): at least one monitored overflow counts at both.
- "Same river, further downstream." ("Downstream of this spot." otherwise; upstream likewise), then "The
  forecast counts none of the same overflows." where both have overflows upstream: joined by the river,
  but further apart along it than the 60 km the forecast traces. Hurley's row on Long Bridges says this.
- "Same catchment, another branch.": neither's water reaches the other before the tide.
- "Different catchment.": they reach tidal water apart. A plain fact in ink, never a level's colour or a
  reassuring word, since a different catchment has overflows and runoff of its own. Where one is shown
  under "Lower risk nearby", the note under the rows adds: "A different catchment or branch has overflows
  and runoff of its own."
- "Fewer missing upstream readings.": fewer of its overflows upstream give no current reading, and no
  smaller a share of their weight reports.
- No reason where either spot has no place on the network (an isolated lake).

The rows keep every earlier rule: lower on the same days, never a plain level, never a water rated poor,
a known now, within 40 km, nearest first. One rule is added: where none of the nearest three is known to
be on other water, the third gives way to the nearest that is, if one is within 40 km. On the data of
20 October 2026 this changed 8 of the 73 cards: Greenholme offers the Ribble at Stainforth Force in place
of the Wharfe at Burnsall, and Hurley the Wey at Waverley in place of Wallingford. "Lower predicted spill
influence" is not a row's reason: under "Lower risk nearby" every row is lower by the card's own rule,
and the note under the rows says so.

### Four picks from mock-ups (29 October 2026)

A review that day (Vercel's interface guidelines and the "taste" skill's rules, each finding checked)
left four layout questions. Each was mocked up beside the current page, and Ethan picked:

- **The counts go under the list.** Over the list: "Updated Thu 15:42." and any official notice
  (`overviewTop`); the full counts (`overview`, less its issue time) follow the last row
  (`#overview-foot`). The day's answer line above already gives the overall picture. At 375 x 812 the
  first spot moved from 732 to 664 px down, clear of the bottom bar at 748; at 320 x 640 from 843 to 753,
  still below the bar (576), where no option fitted. Rejected: three counts kept above (687 px).
- **The opening on the left edge from 1,100 px.** The spot's answer and the list's, Saved's and Plan's
  openings line up with the tiles below instead of centring over them, which gave a wide screen four
  left edges. Phones keep the centred answer. Rejected: left on phones too.
- **The prose pages take the app's links:** Plan a swim, Saved, Accuracy, About, Feedback. Explore
  went (the wordmark goes home, as in the app). On a phone Feedback leaves the header row, so four fit,
  and stays in every page's foot. Rejected: Explore added to every page, the app included.
- **The Method page's opening:** the lead paragraph in ink, and "In short" on the paper under a hairline
  instead of a white box (Rules for changes, 3). `p.lead` and `.summary` are shared, so every prose
  page's opening is ink and every summary unboxed. From 1,100 px "On this page" sits beside the text
  and stays in view while reading (Method only). Rejected: the same without the contents beside.

### The list's choices in one sheet (29 October 2026)

The sorts, the kinds of water and Low risk only were nine controls between the opening and the first spot
(Hick's law: the more choices in view, the longer each decision). They are now behind one Filter button
beside "All spots", in a sheet that rises from the foot of a phone's screen and sits centred on a wider one
(`#filter-sheet`, a `<dialog>`; Escape or a tap on the backdrop closes it). Inside: Sort, Water, Risk, as
labels in the sans, then "Show 13 spots", the count the list will show. The button carries a count of the
choices that differ from how the list opens ("Filter, 2 on"). The day picker stays in the opening: it
changes every level on the page, not just the list. "Low risk only" left the opening (and the build's copy
of it, `home_lead`); the note under the opening that explains it still shows while it is on.

### What was kept on purpose

The information architecture (list → spot → day), every word of the terms and privacy notice, the
accessibility work (focus rings, `aria-pressed`, 16 px inputs so iOS does not zoom, 44 px targets),
the phone's bottom bar, offline behaviour, and the level rules in `levels.js`. The redesign changed
how things look, not what the site says.

## Rules for changes

1. Add a colour, size or radius only as a token in `page.css`, and mirror it in `index.html`. A
   font size is one of the six `--fs-*` tokens, or it is a seventh size. The two sets must stay
   equal (`tests/test_design_tokens.py`); only the app's layout and filter tokens (`--tile-filter`,
   `--header-h`, `--nav-h`) live in `index.html` alone. The Research Lab's editorial variant (a warmer paper,
   the deep frontispiece, the selected rust, the gap hatching) lives in `lab.css` alone, over `page.css`
   ("The Research Lab", below); a Lab token never redefines the site's radius, ink, brand or type sizes.
2. Place names, page titles and section headings in the serif, 600; risk levels, a row's headline,
   controls and numbers in the sans. No uppercase labels, no tracking.
3. No new radius, shadow or gradient. In the app the answer is unboxed and everything after it is a
   tile (seventh round); within a tile, and on the prose pages, separate with a hairline and
   whitespace, not a box. No words on the picture below the answer's own without a tile under them.
4. Icons are inline SVG from the one stroke set; never a text glyph.
5. A level may colour text, a day's bar and a dot on a scale. It may not fill a surface.
6. Check a change at 320, 375 and 1440 px before opening a pull request. The local preview is
   `.claude/launch.json` (`python3 -m http.server 8766 --directory site`) after
   `scripts/build_site.py` has written `site/`, or after writing the pages alone with
   `build_site.write_pages` over a downloaded `site/data/spots.json`.
7. In `page.css`, the prose defaults for paragraph and list spacing are written as
   `:where(main.doc) p`, with no specificity, so that a component's class sets its own spacing.
   Written as `main.doc p`, a default outranks a single class such as `.note`, and the
   component's spacing is silently lost.
8. Nothing is fetched from another site but the map's tiles (and, when it is on, the page-view
   counter). The exceptions each start with something the reader does, and the privacy notice
   names each: alerts, while they are on (the push Worker); sending, reporting, confirming or
   deleting a review or a note on a visit, and asking about one of yours that is waiting (the
   reviews Worker); opening the Welsh list on the coverage page (Natural Resources Wales's
   data service); and opening "Today's EA advice" on the coverage page or a bathing water's page
   (the Environment Agency's own panel, in a frame with scripts off); and pressing Ask in Ask SwimSignal, while
   it is on (the Ask Worker, and Anthropic behind it). A library is copied into `src/dipcast/site/vendor/` with its licence and pinned
   by hash.

## Review refinements

The PR review kept the editorial identity but made the decision easier to scan: stronger sans-serif
risk headlines, readable day cells with aligned levels, plain place metadata instead of decorative
chips, a visible issue time, and 44 px controls. Secondary text and keyboard focus use shades that
stay legible on the page. The accuracy figures sit on the page between rules, rather than in four
more cards; their numbers use tabular sans-serif digits. Reliability bars draw the forecast in the link shade and the
observed in the muted grey (until 2 October the observed bar was the high level's rust, a level colour on something that is not a
level; then briefly ink, which beside the teal read as two near-black strips). Teal and grey differ in hue more than
in lightness (1.26:1; ink was 2.02:1), so the order, forecast above observed, and the key carry the difference too;
the grey is 4.45:1 on the empty track. On phones the prose header
gives all four navigation links a single full-width row.

## Plan a swim (3 October 2026)

- `plan/` is a view of the app, as Saved is, reached from "Plan a swim" in the header. On a phone it
  was the header's one link until 29 October 2026; it is now "Plan" in the bar at the bottom, which has
  four places: Explore, Map, Plan, Saved, home on the left and yours on the right, each icon over its
  label, as phone apps have them (Jakob's law: people expect an app to work like the ones they know).
  A phone's header is the wordmark alone, and Map's "Back" over the full map. Its choices sit on the sky as the list's do: the day and the distance side by side,
  the starting place as a field with the pin icon where the search has the glass, the kinds of water
  as the list's chips. The distances read "20 miles", not "Within 20 miles", which did not fit a
  320 px phone; the count under the chips says "within".
- The day is a strip of the five days (`planStrip`; second outside review, 20 October 2026), in place
  of a select: each day its short name over its date ("Thu", "23 Oct") in a 44 px target, the day
  chosen filled as a chosen chip is, in a field's box. Radio buttons under it, hidden but focusable,
  so the arrow keys move along the strip and a screen reader reads "Day" and each day. Under 600 px
  the distance is under the strip, full width (the first spot 58 px lower at 375 px than with the
  select); from 600 px beside it, 3 to 1. The address keeps `day=`. The list's and the map's "Today and
  tomorrow" is not offered: a plan has always been for one day (`readPlan`).
- The spots come in up to four tiles, each the list's rows between hairlines with one more line in
  ink, why the spot is there: "Low risk on Saturday", "No monitored overflow found upstream" (a plain
  level), "Moderate risk or higher on Saturday", "No level". Until 20 October 2026 the first two were
  one tile, "Nothing flagged on Saturday", which an outside review read as one answer: a forecast that
  looked and found the risk low, and a spot with nothing upstream to forecast from. The plain tile says
  so in one line under its heading, with the other risks; the foot keeps the view's one "check the
  signs". "Share this plan" holds both tiles' spots and counts each ("14 at low risk on Saturday and 6
  with no monitored overflow found upstream").
- Under each row with a daily forecast, one line on how much evidence sits behind its level, apart
  from the reasons above it (20 October 2026; the outside review asked for the pollution signals and the
  evidence coverage as two things). Muted, the meta size, outside the row's link (`.ev-line`,
  `evidenceCoverage` in `evidence.js`):
  - on a plan for today, a low row whose right now is not known (no overflow upstream reports live, or
    those that matter most do not, a stale feed included): "Forecast only: ...", the words a saved card
    uses. Until 20 October 2026 this was in the why line;
  - whose overflows these are, by reach, and the share of spills the live warnings caught across that
    company's own network, labelled as the network's: "Overflows upstream: Yorkshire Water's. Across
    Yorkshire Water's network, not only upstream of here, the forecast has warned of 25% of spills since
    29 Sept. The spill model learned from United Utilities' spills." Every company with an overflow upstream
    is named, the largest share of the reach first; "mostly" when they hold under nine tenths. A share is
    given only for a company that has a record; where none has (Welsh Water and Scottish Water on 21
    December), there is no line.
    The share links to the Accuracy page's warning table (verification.html#warnings) and comes from its
    file (verification.json, `live.warning_table`, `by_company`), fetched once when the plan opens; until it
    arrives, or if it fails, the rows have no such sentence. (21 December 2026, Ethan's decision: the line
    must not read as the spot's own record. Until then companies the model did not learn from were pooled
    as "other companies".)
  - Said once where rows share it (22 October 2026: an outside review found the same sentence under all
    eight Oxford rows, which made them harder to compare). The company sentence most rows share, if two
    or more do, is the line under the count instead (`#plan-basis`; `planShared` and `planSharedWho` in
    `plan.js`): "All 8 spots: Overflows upstream: Thames Water's. ...", "9 of the 12 spots with a forecast:
    Overflows upstream: Yorkshire Water's. ...". Counted among the spots with a forecast where some have none, so
    the reader is not left to work out which ones are meant. A row keeps its own company sentence only
    where it differs (Skipton's three United Utilities rows), and its "Forecast only" part always.
  - The list and the planner load spots-lite.json, which has no contributors; the build gives each spot
    `reach_by_company` there for this line.
  - Not on a plain level or a row with no level: the first has its heading's line, the second its own.
  - Not on the spot page's answer: the answer is drawn into the built page before any script runs, the
    figure is in a file the spot page does not load, and the line would arrive after the answer and push
    it down. The spot's own scores are in "How the forecast has done here".
- A row's distance leads its meta line ("7.7 miles away · Lake · bathing water"). Miles: travel is
  planned in miles, and Ethan's own example was "within 20 miles". Since 4 October 2026 every
  distance a swimmer travels is in miles, the list's and "Nearby" too; distances the water travels,
  and to a gauge or sensor, stay in km, as the model counts them.
- Before a starting place is chosen, a tile asks for one, with "Use my location" as its button, so no
  words sit on the picture below the band.
- Under that tile since 24 October 2026 (review C6, "the page is empty until a place is typed"): "Most spots at
  low risk today", the three areas with the most spots of the chosen kind at low risk on the day, each a row
  that starts the plan from the middle of the area's spots, at the distance that reaches them all (50 miles at
  most): "Cumbria and the Lake District / 8 of 25 spots at low risk today, within 30 miles" (`planAreas` in
  `plan.js`). Where "Near me" on the list has already taken your position on this page, the plan starts from
  it at once, as before. The page never asks for a position to fill this, and the position is still kept in no
  storage: the privacy notice says it "is not stored, and it is gone when you close the page", so a new page
  load suggests areas instead.
- "Compare these spots" (20 October 2026; the outside review asked "which of these places should I
  look into further for Saturday?" without leaving the plan): a fold under the groups and before "Share
  this plan", as Compare is under the cards on the Saved page. Three selects, offered in the plan's own
  groups, start on the first three spots shown. While it is open it is in the address
  (`&compare=<id>,<id>,<id>`, `plan.js`), so a shared link opens on it, and the page moves to it. A spot
  that leaves the plan (a shorter distance, another kind) drops out, and the first spots shown fill it
  back to three.
  - Found from the count (22 October 2026: an outside review found it worked once opened but was easy to
    miss under the results). The count line ends "Compare spots", which opens the fold and goes to it,
    and reads "Go to the comparison" while it is open. The fold stays under the groups: open, it is about
    2,800 px tall on a 375 px phone, and above the groups it pushed them almost three screens down.
  - While it is open each row has a "Compare" tick at the right of its name (`.cmp-pick`, outside the row's
    link), the first three ticked. A tick adds or removes that spot and the selects follow; with three
    ticked, the others are greyed until one is unticked. Shut, the ticks are hidden.
- Saved's "Compare your spots" and the plan's are one table (`compareTable`; the cells in
  `experience.js`, `compareDays` and `compareRows`). A column a spot, at least 150 px, so two sit side by
  side on a 375 px phone and three in the 1,440 px desktop's list column; a third on a phone scrolls
  sideways. Each row's label is a band across the table, its words kept in view as it scrolls. Until 20
  October 2026 a column of labels took a third of a phone's width and Saved compared one day at a time,
  picked in a select of its own; now both give the five days first, each cell naming its day over the
  level in its colour, the plan's day (or the map's on Saved, else today) shaded with a rule at its left.
  A spot whose level is the same every day has one cell for the five. Then: Right now (what the overflows
  upstream are doing, how many report live and why the others do not, the words of "What the level rests
  on"), the Environment Agency rating, Today's EA advice (never read, so "could not be checked" with the
  EA's page linked, or "None: not a designated bathing water"), water samples, algae, access (the desk
  check's words and date, then what the spot's guide covers in the planner's words, "Its guide covers parking,
  the path, getting in", with its date; "Loading its guide…" until the spot's own file comes, "Its guide could
  not be loaded" if it does not, and "No access information" only when there is neither; 6 Nov 2026: 52 of the 56
  guided spots said "No access information" under a plan row naming their guide), local warnings and model limits. Each cell says
  what is not known rather than stay blank. The note above the table: "A lower forecast level does not
  mean safe water: check the signs at the water." No column is called the best.

## The home page's opening, shorter (29 October 2026)

The v2 mock-up's opening, built (Ethan: "Build all of it"). Before it a phone met 14 controls before the
first spot's answer; the first row began 732 px down a 375 x 812 screen, under the tab bar at 748.

- **Near me is a pin at the end of the search field** (`NEAR_PIN`, `.search-loc`, "Spots near me"), as a
  maps app has it, in place of a full-width button. It stays once a place is given.
- **"Or check the river or lake where you are" went**, with `hereForecast`: the map's tap on any river or
  lake does the same. The trade-off Ethan accepted.
- **The five days are a strip**, Plan's (`list-days`), each day with how many spots are at low risk that
  day (`lowOn`, the same count Low risk only gives), and a line under it: "Under each day: the spots at
  low risk, of 109." It replaced the select ("Today and tomorrow" first) and the line under it ("This
  weekend, Sunday: 66 of 109 spots at low risk · Show", `answerLines`, removed). The list opens on today,
  not today and tomorrow together (the other trade-off accepted); the map's own picker keeps both. A
  link from the list carries `#day=` only for a day that is not today, so a spot opens on its own answer.
- The build's copy (`home_lead`) has the pin and the strip, today checked, the counts waiting for the
  forecast.

At 375 x 812 the first spot now begins 544 px down (320 x 640: 555, the bar at 576).

## Your outing, back on Explore (29 October 2026)

An outing made on Plan a swim (a spot, a backup, a time, what for) was kept in this browser (`dipcast.plan`),
but found again only by opening Plan. Explore now shows it above Saved spots, "Your outing", while its day is
one of the five days, its spot is still listed and it has a starting place (`planOuting` in plan.js; without
a starting place Plan draws no outing, so its link would open an empty plan). Under the heading, the plan's
own words for when and what for and the backup by name (`outingResumeSaid`), then the spot as a saved card
for the outing's day (`savedCard`: official advice first, then that day's level), then, where the spot has
official advice, the spot page's line "This level is SwimSignal's forecast. The official advice above is
separate." With paddling or paddleboarding, the plan's note "The level is for the water, the same whatever
you do on it." "Open your plan" opens Plan a swim on the kept plan. Hidden while the list is narrowed, as
Saved spots is. Nothing new is stored, and a day gone by takes it away.

## How an outing's backup is joined to its spot (30 October 2026)

A backup on the same water as the spot can be hit by the same spill, and the outing tile did not say so.
The spot page's Nearby card already works out how two spots are joined (`joined`, `nearWhy`, from
`src/dipcast/spot_links.py`), so the tile now says it in the card's words, in one plain line over the two
columns (`outingJoin` in outing.js): "Backup: shares overflows with your spot." (with "same river" where
both are on a river of one name), "same river, further downstream" or "upstream", "same catchment, another
branch", or "different catchment". The line sits over the columns, not under them: each column runs on
through its access guide, so under them it would be two phone screens from the names. A different catchment
or branch gets a plain fact, never a reassuring word: "It has overflows and runoff of its own." Nothing is
said where either spot has no catchment, or while a shared overflow cannot yet be ruled out (same catchment,
neither spot's own file in). In the backup's list, a spot in another catchment than the spot's carries
", different catchment" after its name; a long name loses the end of it in a closed select on a phone, and
the line says it in full.

## Since you last looked (4 October 2026)

- A saved spot's card says what changed since this browser last showed it, in one line under the
  card's own (`since.js`): "Was low risk when you looked on Friday at 18:20; now moderate risk." In the
  muted grey at the notes' size, since it is history, and never in a level's colour. The same cards on
  the list's Saved spots tile carry it too, while no day is picked.
- One change a card, the first of: the level ("risk" on both sides, as everywhere), a new Environment
  Agency rating ("Was rated good for 2025 ...; now rated excellent for 2026."), and an overflow upstream
  starting or stopping ("No overflow upstream was discharging when you looked on Friday at 18:20; now 2
  are."). A stop is said only while every feed upstream is current, since a feed that is down drops its
  overflows from the count. The day is `levels.js`'s `dayWord` within the week before the forecast's
  day, and the date further back.
- Nothing on a first look, when nothing changed, or when the forecast is the one already seen.
- A spot counts as looked at when its level is on screen with no day picked: its card on the Saved page
  or the list, or its own page. The lines compare with the notes as they were when the page opened, so
  they stay for the visit and are gone on the next unless something changes again.
- Not on a spot's own page: its answer already fills a 320 px phone's first screen (River Eden at
  Armathwaite, 4 October 2026: the five days' heading at 590 px of 640), and one more line would sit
  between what to do and the issue time.

## Named lists and shared links (4 October 2026)

- Saved spots can be kept in named lists (`lists.js`; "Weekend", "Club"). With one list the Saved page
  looks as before. With more, the lists are chips under the heading, as the list's filters are, the one
  shown filled, and the lede names it: "The next five days at the 3 spots in Weekend". The cards, Compare
  and "Share this list" are the list shown; the alerts, the badge and the list's "Saved spots" group are
  every list together.
- "Your lists" folds under the cards, as Compare does: move or copy a spot (a spot, from any list, and a
  list to put it in), rename the list shown, make a new list, and delete the list shown, which asks first
  and says how many spots would no longer be saved. Forms between hairlines; no new colour or radius.
- Save on a spot's page adds to the list shown. With more than one list it says which, "Save to Weekend"
  and "Saved in Weekend"; a long name ends in an ellipsis, and the back link keeps to one line.
- A shared list opens as a page of its own, read only: the list's name as the title, one sentence saying
  someone shared it and that it is not kept until added, one button, "Add to my lists", then the cards as
  tiles without the bookmark. This replaces the fifth round's box offering a shared list. A list already
  added says so, with "Show it". A plan's link opens the cards on the plan's day.
- A spot's back link names the list it returns to (26 October 2026): a shared list's name ("Windermere"),
  or the list shown when there are several of my own ("Weekend"); with one list it stays "Saved spots".
  It said "Saved spots" from a shared list too, though Back went to the shared list. A click still goes
  back in the history; the link's address is the list's, for a new tab. A long name ends in an ellipsis,
  as Save's does, so the row keeps to one line at 320 px.
- Someone with nothing saved who adds a shared list gets that one list (26 October 2026): it takes the
  place of the empty "My spots" a first visit makes (lists.js, `addSharedList`), so there is no chip for
  an empty list beside it. With anything saved, another list, or "My spots" renamed, it is added beside them.
- "Open a list from a link" (26 October 2026, a phone-journey audit): the Home Screen app on an iPhone
  has no address bar and keeps its own storage, so a list sent to someone, or saved in Safari, could not
  be opened in it. A text box on the Saved page takes a pasted link and opens it as the shared-list page
  above, with its own "Add to my lists" and "It is in your lists already"; nothing new is drawn after the
  paste. Only a link to this site's `saved/` with a list in it is taken (`pastedList` in `lists.js`); else
  one muted line says why. Nothing is read from the clipboard. The form sits in "Your lists"; with nothing
  saved, when "Your lists" is not shown, it is a tile of its own under the empty tile, whose Home Screen
  sentence points to it.
- The next step after saving (25 October 2026, a 375 px walk through the Facebook post's link). Save on a
  spot's page says what it did in a muted line straight under the button (`#save-msg`, empty and without
  room until then), with Saved as a link and, where the site has alerts, "There you can also set up alerts
  for them." It said it at the foot of the page, about 6,700 px below a phone's first screen. Where the
  site has alerts, a shared list's lede adds "Once added, it stays under Saved, where you can set up alerts for
  its spots.", and the note after "Add to my lists" ends "To hear when one of its spots reaches high or
  very high risk: Go to alerts", which brings the Alerts tile (about two screens down) into view.
- Facebook's and Instagram's own browsers (`IN_APP`, by their user agents), where a tapped link opens: a
  shared list says, before its button, that a list added there stays in that app and that alerts cannot be
  turned on there, and to open the page in Safari (or the reader's own browser) from the app's menu. The
  Alerts tile there says the same, then, on an iPhone, the Home Screen steps. "Tap Share, then Add to Home
  Screen" was wrong inside the app, which has no Add to Home Screen.
- What a link holds is said beside its button, once: "It holds the list's name, Weekend, and which spots
  are in it, nothing else." A plan's adds the day and "not where you start from".

## The embed and the data page (3 October 2026)

- **The embed**, `embed.html?spot=<id>` (`src/dipcast/site/embed.html` and `embed.js`), is one spot's
  card for a club's or a council's page, in an iframe. It is a white tile with a hairline and the one
  radius on a transparent page, so whatever is behind the frame shows round it. In order: the place
  name in the serif; the headline as a saved spot's card sets its level (20 px bold, in the level's
  text shade, "risk" in it as everywhere); where the week goes; the five days as the spot's page's
  rows under "Pollution risk, next five days"; the caveat; the issue time with the link back; the
  data credits at the meta size. The credits name each source and licence in short, and give the
  Ordnance Survey and Copernicus notices word for word, as `data_credits` in `scripts/build_site.py`
  does. It uses page.css's tokens and typefaces, and
  `tests/test_design_tokens.py` checks its styles as it checks the app's.
- Its rows are 32 px, not 46, since nothing in them is a button. A day's bar fills the day's band (a
  quarter for low, all four for very high) rather than being placed within it: that rule is
  `levelPlace` in `index.html`, and the card does not keep a second copy of it.
- Every link opens a new tab: inside a frame, a link that opened in place would leave the site
  squeezed into someone else's page. It has no map, no page-view counter, and stores nothing.
- It fits a column from 320 px. Measured in Chrome on 4 October 2026 over all 105 spots, with the
  full credits, the tallest card was 783 px at 320 px wide, 681 at 375 and 578 at 480, and none
  overflowed sideways. The snippet on About asks for 800. With the shorter credits that came first, the
  tallest was 637, 553 and 487 on the same data. A stale forecast's notice adds about 90 px, and that
  card scrolls inside its frame.
- **The data page**, `data.html`, is a prose page. A file's fields are a ruled list (`dl.fields`), the
  name over what it holds: in a two-column table the long field names squeezed the words into a
  column a few words wide on a phone.

## Organisers, signs and the live sign (4 October 2026)

- **The organisers' page**, `organisers.html` (`organisers.js`), is a prose page, linked from the app's
  foot ("For event organisers"), from one line under every spot's actions and from About. A spot and a
  day are chosen at the top and kept after the #. Within the five days the day's level is set as a saved
  card sets it (20 px bold, the level's text shade), with a 4 px rule in the level's mark colour at its
  left; the day detail's rows follow as a ruled list (`dl.fields`), in the spot page's words (`spilling`
  and `howSure` are copies, and a test checks `index.html` still has them). Beyond the five days it says
  when the day's forecast first appears (four days before, as the last of its five) and what is known
  now. Always: the overflows upstream as a table, which on a phone becomes a block per overflow, the
  name over its figures two to a line, each with its label; a CSV with the credits; and the checklist,
  which is in the page so that it prints without a script. Printed: A4, no controls.
- **The event week** (6 October 2026). Beyond the five days the page adds "Dates to plan for", a ruled list
  (`dl.fields`): the three laboratory tests British Triathlon's guidance suggests (about a month, two weeks
  and a week before; a month before is the same day of the month before, or its last day), the day the
  forecast first covers the event, and the event. A test date that has passed says so. Dates in another
  year carry the year. Under it, "Add these dates to your calendar" makes an .ics file in the browser, with
  the dates still to come as all-day events. Inside the five days the day view is as it was. Where the build
  says the alert service takes dates (`push.dates` in `spots.json`), "Alert me about this date" follows, in
  either view, only in a browser that has alerts on: its consent folds under "What asking sends", before the
  button, as the Saved page's does.
- The overflows are every one upstream, ordered by reach, which does not change with the weather, since
  an event can be weeks away. `spots.json` keeps ten (`KEEP_CONTRIBUTORS`); where a spot has more, the page
  loads `data/upstream/<id>.json` (4 October 2026; before, 42 of 105 spots' tables were partial) and shows the
  ten until it arrives, saying so, or if it cannot. A tiny reach is "<1%" in the table. The number headers wrap,
  and a feed's name may break after its "_", "/" or "&", so the table fits the 720 px column: measured at 1440 px
  over all 81 spots with overflows, none is wider than its column (14 were before, the widest by 93 px).
- **The sign**, `spot/<id>/sign/`, is a white sheet, centred: the mark and wordmark, the name in the
  serif, one line on what the forecast is, the QR code (black on white, made at build time by
  `src/dipcast/signs.py`), the short address, the caveat in bold under a hairline, and one line of
  credit. It gives no level: printed, a level is out of date within hours. It has no script, and asks
  search engines to leave it out.
- **Where a place has no forecast (25 December 2026; corrects the sign).** The trace finds no monitored overflow upstream of
  36 of the 144 places, so they have no five-day forecast. Their signs promised one. They now say that there is none and
  why, then "Other risks apply", since "none found" alone reads as clean water. The same words were corrected in
  the every-spot page, the page-not-found page, a place's data for search engines and an official water's page (Loch
  Morlich). The rule is one function, `spill_forecast.none_here`.
- **The live sign**, `embed.html?spot=<id>&screen`, is the embed's card in two columns on the paper: the
  answer and the caveat on the left, the five days on the right, the QR code and address at the bottom
  left, when it last checked at the bottom right. It asks for the forecast every 20 minutes and redraws
  every minute; the 8 h stale notice says whether the build or the screen's connection is behind.
- Both signs are read from metres away, where 36 px is small. Each is laid out in the six sizes at a
  fixed size and zoomed whole: the sign at A6, printed at twice that on A4; the live sign at 960 by 540,
  zoomed to the screen (twice at 1920 by 1080). The steps between the sizes stay the system's.
- None of the three is stored ahead in the offline copy: they are used with a connection, at a desk or
  on a screen, and the live sign must show the newest forecast. A page once visited is kept, as any is.

## The sites view and the decision record (6 October 2026)

- **The sites view**, `sites.html#spots=a,b,c&name=…` (`sites.js`), is a prose page for a centre, a club or a
  council: the name as the title, the issue time once with the app's stale notice, then one row a spot
  between hairlines. A row is the name in the serif with its kind under it, the headline in the level's
  text shade (`headParts`, so "High risk", "High risk tomorrow", the plain levels), the reason in one line,
  links to a decision record for today and tomorrow, and the five days as the list's bars (`.week`, read
  out in words). Where the headline already names the later day, the reason is today's spills in the spot
  page's words. On a phone the name goes above, the bars stay beside the headline. An id not in the
  forecast is named under the rows as not found. The issue line carries the issue id and the site's
  address, and the data credits for the listed spots close the page. Printed: A4, the meta and notes sizes,
  margins 9 by 11 mm, rows 4 px apart, no site foot, since the issue line says what it said. Nine rows and
  the credits fit one page; ten rows did before the credits (5 October 2026), and now carry the credits' end
  to a second page for 13 of 41 lists of ten (live data of 20 October 2026).
  Headings (27 October 2026): the name is the h1, each spot's name an h2 and "Data credits" an h2, so no
  level is skipped and a screen reader steps from spot to spot. Both h2s keep the look they had: the name's
  h2 (`.s-h`) takes no size or margins of its own, and the credits' heading is set at the notes size.
- The link comes from "Make a sites link": under "Share this list" on the Saved page, for the list shown
  (`lists.js`, `sitesHash`), and in a fold on the organisers' page, where several spots are ticked in a box
  that scrolls on its own, in the order they were picked.
- **The decision record**, `record.html#spot=<id>&day=YYYY-MM-DD` (`record.js`), is up to two A4 pages: first what
  it is and is not, with the live warning-table figures; the spot, the day, the level with the 4 px rule
  the organisers' page uses, and why; every input with its time, its age and its source as a ruled list;
  the About page's "What it cannot see", word for word; then labelled lines to write on; then the data
  credits. Printed, the
  rows are two columns and the limits two columns, at reading size: Ethan chose two pages over one page
  zoomed to 0.8, about 8 pt (6 Oct 2026). The decision lines are kept together on one page. Outside the five days it
  says when the day's forecast first appears and gives no record. Linked from the organisers' page for
  the picked day, from each row of the sites view, and as "Print a decision record" under a spot's day.
- **For paid pilots** (20 October 2026, `docs/ORGANISER-PIVOT-2026-10.md`, OP2 to OP4; the wording waits for
  Ethan's approval, then a solicitor's). The record's opening says it is one input to the organisation's own
  risk assessment, beside lab tests, checks at the water, the EA's advice and the water companies' alerts;
  names what it does not cover (algae, leptospirosis, farm and road runoff, outfalls no one monitors,
  physical dangers); says missing data never means low risk; and leaves the decision to the organisation.
  `&org=<name>` in the address names the organisation in the opening and on the first decision line.
- **The issue id** (`printed.js`, both pages) is the build's commit and the forecast's issue time in UTC to
  the minute, `3ed1b5a-20261020T1216Z`: under the record's day and in its printed foot, and in the sites
  view's issue line. spots.json carries the commit as `commit`; every logged forecast's model version has
  the same one.
- **The data credits** (`printed.js`, both pages) are the build's (`data_credits`: `sources`, `companies`),
  one source a line with its licence and what SwimSignal changed, for the sources the page's spots use:
  the companies upstream by name (`upstream_summary.companies`), the EA, OS, Open-Meteo and the Met Office
  where there is rain, Copernicus where there is a model, HydroLAKES where sewage crosses a lake, the EA's
  flood API where the record shows a gauge or flood alerts, OpenStreetMap with its address written out for
  an OpenStreetMap spot. Then the licences written out, since a printed link cannot be followed. On screen a
  list at the meta size; printed, run-on text in two columns at the meta size, line height 1.3, under a
  run-in "Data credits." (a list's items left the foot of each column short).
- The record printed: margins 7 by 10 mm, labels 136 px, writing lines 27 px, the decision beside the
  signature. No `break-after:avoid` on the rows' labels: a label shares its grid row with its text, so the
  rule forbade every break in the list and left a third of page 1 empty. Measured on all 105 spots, today
  and tomorrow, on the live data of 20 October 2026: every record on two pages, the fullest with about 66 px
  to spare (about 107 px before the credits).
- Neither is in the offline copy; both are in the sitemap, as the organisers' page is.

## The coverage page (3 October 2026)

- `coverage.html` is a prose page, linked from the app's foot as "Coasts, Wales, Scotland, Ireland
  and algae" (Ireland added 4 October 2026). It sends a reader to the official services for the
  English coast, Wales, Scotland, the Republic of Ireland and Northern Ireland, and to the UK Centre
  for Ecology & Hydrology's algae map. SwimSignal forecasts none of these.
- Each directory (the English coast, `coastal.py`; Wales, `wales.py`; Scotland, `scotland.py`; the
  Republic, `ireland.py`; Northern Ireland, `northern_ireland.py`) is
  written into the page by `scripts/build_site.py` and folds under its own summary, "Search the
  English coastal directory" and the like, so the page opens on the links and what they are for. The
  lists are in the page, so they work without JavaScript.
- Inside, a search field filters by name, with a count kept up to date ("<n> of <total> sites").
  Accents and apostrophes do not count, so "Tra Mor" finds "Trá Mór". The
  list is rows with a hairline under each, in a box at most 32rem tall that scrolls on its own
  (`page.css`).
- A row is the water's name, linked to its official page, over one small paragraph: its kind and its
  rating with the year ("2025 rating: Excellent"), then, where the source has them, the advice and the
  latest sample, each with its date. The advice names its agency ("At snapshot: EA: increased
  pollution risk"). Advice past its expiry is replaced in the browser by "This EA advice has expired;
  check the official profile". A Scottish row has the rating alone and sends the reader to the
  Scottish Environment Protection Agency's page for the rest. An Irish row shows a restriction in
  force, or DAERA's advice against bathing, in semibold before the sample, in the source's own words
  with its date; nothing on the page is coloured by a SwimSignal level. A sample more than 30 days old says so.
- **Sewage overflows near each English beach (22 November 2026, new).** An English coastal row ends with the
  overflows near or upstream of its sampling point and how many reported a spill in the 48 hours to the build
  (`coastal_spills.py`, the coastal baselines' rule: within 2 km in a straight line, or upstream on a river that
  reaches within 2 km, up to 30 km along it). One note above the list says what "near or upstream" means, that
  the counts are the monitors' reports and not volumes, and that this is not a water test, a forecast or the EA's
  advice; the row repeats none of it. Plain text like the rest of the row, no colour, no level. Overflows that are
  not reporting live are counted as able to have spilled unseen, never as quiet. Asked for by a windsurfer on
  Facebook (15 Nov) who wanted her own beaches compared after a storm; the page has no coastal forecast to do it.
- Opening the Welsh list asks Natural Resources Wales's data service for current samples and
  forecasts, from the reader's browser, and the privacy notice names it. Rule 8 under Rules for
  changes does not yet list this request.
- Each list ends with its credit and licence, and says the agency does not endorse SwimSignal.

## Overflow history and the page for groups (6 October 2026)

- **Overflow history**, `spot/<id>/profile/` (`src/dipcast/profile.py`, template `src/dipcast/site/profile.html`,
  written by `write_profiles` in `scripts/build_site.py`), is a prose page with no script, one per spot with a
  page. In order: the title, links back to the spot and the organisers' page, the caveat in a plain paragraph,
  "In short" as a summary box, each year 2021 to 2025 as a table, then every overflow upstream by reach, then
  the sources. Tables are the Accuracy page's (`.tw`, numbers right in tabular figures); the number headers
  wrap. On a phone (540 px or less) the overflows' ten columns become a block per overflow, the name over its
  figures two to a line, each with its label, as on the organisers' page. A spot with nothing upstream, an
  isolated lake or no forecast gets the caveat and one paragraph saying so. Linked from the spot's
  "Overflows that matter most" tile and under the organisers' table as "Overflow history, 2021 to 2025".
  In the sitemap; not on the data page (it is HTML, not data) and not in the offline copy. Printed: A4, no nav.
- **For clubs, centres and leaders**, `clubs.html`, is a prose page like About, linked from About and the
  app's foot beside "For event organisers". Its limits come first, in a summary box. Its action lines are
  `levels.js`'s word for word (a test checks), each quote is word for word from a page opened on the date
  given in the page's comment, and level words carry "risk".

## Each overflow's record (31 October 2026)

- **`overflow/<id>/`** (`src/dipcast/overflow_record.py`, template `src/dipcast/site/overflow.html`, written by
  `write_overflow_pages` in `scripts/build_site.py`) is a prose page with no script, one for every overflow with an
  annual-returns id upstream of a spot with a page. In order: the plain name, then the company, its own name and the id
  as the dateline; the caveat (not a water test; a spill count is not a finding that a permit was broken); the record
  as label-and-value rows (stacked on a phone); the spots downstream, each linked to its page and its overflow history;
  spills each year as the Accuracy page's table; recent spills; improvements recorded; spills in dry weather only where
  the spot page's rule notes them, labelled as SwimSignal's inference with the method linked; "Send this record"; the
  sources.
- Every figure is a source's, credited on the page. What a licence does not allow is named with its reason ("not
  published here"): the consents register (internal use only), Southern's and Yorkshire's own event files and the
  companies' plan layers (no licence), Water UK's plan (its terms forbid reuse).
- Words: neutral and factual. Never "breach", "illegal" or "safe"; a WINEP date is "the date the action should be
  delivered, a deadline, not a record that it was".
- "Send this record" is the one filled button (`.btn.primary`). It is a `mailto:` with no address: the draft names the
  company, the overflow, its last two years' counts, the improvement entry and the WINEP date, asks one question and
  links the page. The company's own contact page and UK Parliament's "Find your MP" are ordinary links. The draft is
  also shown in a fold for anyone without a mail app. SwimSignal sends nothing.
- Linked from each overflow's name in the spot page's "Overflows that matter most" and on its overflow history. In
  the sitemap; not in the offline copy or on the data page. Printed: no nav, no send section.

## The first screen (6 October 2026)

- **The first saved spot fits on a 375 x 812 phone.** Before, the Saved tile began behind the bar at
  the bottom. Three changes, from three options shown to Ethan (the PR lists them): the caveat and the
  line for groups are one line ("For swimming and water sports. Forecasts, not water tests.", then the
  link to the clubs page; two short sentences, since one sentence joining the caveat to the list of
  activities read oddly); the week's best day follows it on its own line; and on
  a phone the fells' band under the opening is 48 px, not 128, so the first tile starts on the fells,
  which show through its glass. Wider screens keep 128.
- **15 October 2026: the list's band on a wider screen is 48 px.** At 128 it was an empty band of fells
  between the opening and the list, and on a 1440 x 900 screen only the first spot showed, at the
  foot. A spot's page keeps 128 on a wider screen.
- **15 October 2026: the list's answer line** (option B of the 13 October mock-ups): "Sunday: 67 of
  105 spots at low risk · Show", in the display face at the heading size (the body size on a phone,
  so it stays one line at 375 px), the count in the low colour. It names the weekend's better day
  while the five days reach one, and otherwise the week's best. The best-day line follows only when
  the week's best is another day with more spots at low risk.
- **"Low risk only"**, not "Low risk", on the list's switch: it hides every spot that is not low risk,
  as the map's switch of the same name does. Under 375 px it takes two lines ("Low risk", "only") so
  that "Today and tomorrow" still fits beside it.
- **The opening is in the built page.** The home page carries the list's opening down to the caveat's
  line (`home_lead` in `scripts/build_site.py`, word for word the script's, which a test checks), and a
  spot's page its name and description under the sky, each with the first tile's shape in grey below.
  So the picture, the largest thing on the first screen, paints without waiting for the forecast:
  measured on 6 October 2026 at 375 px on slow 4G, the largest paint moved from 4.4 to 2.4 s on the
  home page and from 4.3 to 2.4 s on a spot's page. What depends on the forecast (the best day, the
  build's notices) comes after the caveat's line, so the opening never grows above it and the
  picture never paints again, larger, when the script draws the real one. Words typed into the search
  before then carry over.

## Near you first (14 October 2026)

Ethan chose this from three mock-ups (near you first, an answer line with the list by area, a trim
only), shown at 375 and 1440 px on the day's data.

- **Near me under the search.** One full-width button, "Show spots near me", the way most people come
  in. It is in the built page too (`NEAR_CTA`, word for word the script's), so the picture still paints
  before the forecast. Once a place is given, the button goes and the three nearest spots show as cards
  ("Near you") above the list, each with how far it is; the list sorts by distance. The cards hide while
  the list is narrowed by a search, a kind of water or Low risk only. The place stays in the page, as
  before.
- **A–Z until then.** The list no longer opens on the highest risk, so a first look is not a stack of
  red rows. A refused or failed location says so under the button that asked, and the list keeps its order.
- **Less before the first spot.** The line for groups moved to the foot of the list. The line on how to
  save a spot shows only once a spot has been opened in this visit (nothing is stored for it). On a
  phone the fells' band under the list's opening is 28 px; a spot's page keeps 48.
- **Not changed:** the counts line keeps "Pollution risk:", since a level word needs its noun.

## Cards to share (11 October 2026, draft)

Pictures of the forecast for Instagram and Facebook groups, drawn by `src/dipcast/cards.py` at
1080 x 1350 and 1080 x 1080, with a caption to paste beside each. The build writes them to
`site/cards/`, with a page at `cards/index.html` (noindex, in no sitemap, linked from no page) that
shows them with their download links; `scripts/make_cards.py --out <dir>` makes the same from the
live site's data.

- **Two kinds.** A weekend card per area (`AREAS`: an area's spots and the short name each gets on
  the card): the coming Saturday and Sunday, or today and tomorrow when run on a Saturday or a Sunday;
  none on a Monday or a Tuesday, when the five days do not reach Sunday. A storm card: the spots with
  monitored overflows upstream discharging now, most first, at most eight; none at all when no
  overflow is discharging, never an "all clear" card.
- **The page's words, not new ones.** A day's level is `alerts.json`'s, which `levels.js` writes, so a
  card says what the spot's page says on that day. The cells sit under a column headed "Pollution
  risk"; a spot with no daily level goes in a line under the table in its headline's words ("No sewage
  risk from monitored overflows at Buttermere and Wastwater."); a water rated poor gets the rating's
  sentence. The storm card's clearing time is the "Right now" tile's (`clearSentence`, `partOfDay`),
  and its count is in the very-high brick, the colour of an overflow discharging now.
- **The site's look.** The slate header with the mark and the address, the paper, Source Serif 4 for
  the area and the spots, Source Sans 3 for the rest, hairlines between rows, dots in the level marks
  and level words in the text shades. No text under 28 px, since the card is seen at about a third of
  its size; every text colour is 4.5:1 or more on its ground (a test checks). The foot gives the issue
  time and "A forecast, not a water test."; the storm card adds the overflow data's CC BY 4.0 credit.

## The map's dots, the list's key and the folds (31 October 2026)

From a walk through the live site at 375 px. What was measured, and what changed:

- **A tap lists the spots under it.** At the zoom a phone opens on, 100 of the 109 dots overlapped
  another (each 18 px across, the nearest a median 4 px away), and a tap opened whichever was drawn
  last. Now every dot within 20 px of the tap is listed in a card at the map's foot, as the list's own
  rows; a row opens its spot, and past three, "Zoom in" fits the map to them (the Lakes went from one
  pile to a median 19 px apart). On a phone even a lone dot gives a card, so you see what you hit
  before the map goes; with a mouse, which can hover for the name, a lone dot opens at once. The dots
  are not grouped under a count: a cluster's one colour would hide a high level among lows.
- **One float at the map's foot.** "Forecast for any water" and "Search an area" moved into the key,
  now "Map key, notices and help". A returning visitor's phone map had three floats there, a first
  visit four (with the first-tap line); now one, or two.
- **The list's key once.** "Risk L/M/H/VH" (#519) is on the first row with risk bars, in the list and
  in the map's card; rain rows keep "Rain mm", the exception. Every row's letters and its full
  description for screen readers stay. The bars sit at the row's edge, so they line up without the key.
  Six rows fit on a 375 px screen where five did.
- **Every folded tile alike.** Saved's "Activity preferences and swim journal" and "Learn about water
  conditions" had the browser's triangle in the text face, beside "Open a shared list" in the display
  face with the chevron. Every `details.sec.tile` now opens on its name in the display face with the
  chevron.
- **Plan's place field** kept 52 px on its right for the location pin it does not have, and read
  "Starting fror" at 375 px.

## Ask SwimSignal (31 October 2026, off until Ethan deploys it)

A question in plain words on Plan a swim, answered from SwimSignal's own data (`ask/README.md`). One tile, "Ask
SwimSignal", above the plan's groups, only while spots.json has `ask` (`DIPCAST_ASK_URL`): a field and an Ask
button on one row, and one muted line saying an AI model answers from SwimSignal's data, that the question goes to
SwimSignal and Anthropic, and to leave out personal details, with a link to the privacy section.

- **The model's words apart from the data's.** The day as a small heading, the model's summary, then "Read as:"
  with how it read the question, muted. Then the spots, one a row between hairlines: the name (a link to the
  spot's page, on the day), distance, kind and area muted, the model's phrase on why it fits, then SwimSignal's lines
  for the day, each with its source and date muted under it. The official advice line is first and in 600 weight;
  the rest are regular. Then "Not known", a list, and the notes, muted. The last line says when the data was issued,
  that an AI model wrote the answer, and links to Plan a swim with the same day, place and distance.
- **No box for the answer**, no pill, no eyebrow, no callout: it is the tile's content, as the plan's groups are.
- **Never "safe" or "clean"**, as everywhere on the site. The Worker refuses an answer whose words use them,
  judge a spot for children, or name a condition or a number its data did not give.


## The Research Lab, and its manner on the rest of the site (1 November 2026)

Ethan chose the Research Lab's look as the reference for the deeper evidence: real satellite plates, drawn
catchments, ink on paper, serif headings, numbered figures with captions, and gaps drawn as gaps. This pass made the
Lab part of the same product and carried a restrained share of that manner into the forecast pages. The forecast
answer, the five days and official advice keep their place and their look.

**One shell.** Every Lab page loads `page.css` and then `prototypes/research-lab/lab.css`. The build puts the site's
own header (`build_site.site_header`, with Research Lab as the current page) and the phone bar in place of the
stand-in a repository preview shows. So the fonts, header, phone bar, fields, select arrows, tables and type sizes
are the site's, written once. `lab.css` resets the few prose-page defaults that would otherwise reach its controls
(labels, check boxes, range sliders, `.note`), each with `:where(.lab)` so any Lab class still wins.

**The Lab's editorial variant.** These tokens differ from the site's on purpose, in `lab.css` alone:
- a warmer paper (`--paper`, `--paper-2`) with its grain, and a warmer `--card`, `--line` and `--rule`;
- the deep frontispiece (`--deep-2`, `--deep-ink`, `--deep-muted`; `--deep` itself is a shared token, since the
  covers on the forecast pages sit on it while they load);
- `--pick`, the selected state's rust, and `--gap`, the hatching for missing data;
- `--fs-title` 44 px (32 on phones), an exhibit's one large line.

Radius, ink, brand, bar and the six type sizes are the site's. The Lab's old 6 px radius and its 21 px heading
size are gone.

**Navigation.** The header's desktop links gained "Research Lab" (`lab/`) and renamed "Research" to "Research &amp;
data" (`research.html`, now titled "Research and data"). The phone's More menu has both. The four primary phone
destinations are unchanged. Under the header each Lab page has its own bar: "Research Lab", then the exhibits
numbered (five from 2 November 2026, when sampling gaps was added; six from 25 November 2026, the overflow ledger; seven the same day, the river tests, with the bar's link padding 10 px to 8 px so seven fit at 1,440 px; eight with the lake tests; nine from 8 December 2026, warm weeks and algae. With eight the bar was already 1,305 px in the 1,180 px frame, so at 1,440 px the last links sit past the edge and are reached by scrolling the bar, as on a phone; not yet decided). The page you are on is in white with a rule under it, so colour is not the only sign. On a phone the bar
scrolls sideways, and the current one is scrolled into view. Each exhibit ends with the previous and next exhibit by
name, the overview at either end, and "Back to the forecasts".

**An exhibit's opening.** The order is the title, the question, then the answer in a sentence or two. "The figures
behind it" are folded under the answer. Then one scope line (exploratory, the outcome cutoff), then "Data as of": the
dates in one line, with how each part is refreshed and when the page was built inside the fold. A part past its
refresh limit is said outside the fold, in amber, never hidden. A file that fails to load replaces the answer with a
plain sentence. The repository-only advice ("serve the repository root") is in the README, not on the site.

**Places.** A spot's page has "Explore the evidence" after its detail tiles, never above the answer. It lists only
the exhibits that hold that spot's own record, each opened on it: its lake (`#lake=`), its overflows (`#spot=`), its
bathing water (`#bw=`), and its workspace catchment with the spot in focus (`#c=…&spot=`). The keys come from
`build_site.attach_lab_links`, in the spot's own file. A spot no exhibit holds is told so, with a link to all four.
Each exhibit links back to "Today's forecast for" the place it shows. A link to a lake, bathing water, catchment or
spot an exhibit lacks says so in a status line and names what is shown instead. It never swaps one in quietly. In
exhibit 1 the wide picture follows the selected lake. Where that lake has no wide picture, the line under the
pictures says which lake the picture is.

**Covers.** The four exhibit covers are pictures (`prototypes/research-lab/assets/covers/*.jpg`, 320 px), taken from
the Lab front page's own drawn covers. They appear on the Research page, on Accuracy (exhibit 3), in the spot page's
tile and in the home page's invitation. On the Lab's front page each card is one link. Its cover is drawn inert
(`drawMap({inert: true})`: no focusable points, `aria-hidden`), with `pointer-events: none` inside, so nothing in a
card is a control of its own.

**The manner on the forecast pages:**
- **Routes** (`.routes`, in `page.css`, repeated in `index.html` as the tokens are): the cover in the plate's ink
  hairline, "Exhibit n" in the monospaced face of a figure label, the name in the serif, one line, between hairlines.
  There is no card.
- **The home page:** one compact "Research Lab" block after the list and its footnotes, below the task of finding a
  spot. It shows the four routes, two columns from 541 px.
- **A spot's Upstream map:** a figure in the Lab's manner. The map is square-cornered in an ink hairline with the
  plate's corner ticks, and its caption opens with its name in the serif ("Upstream of …"). Only this map: the small
  phone map and the full map are unchanged.
- **Accuracy:** one route to exhibit 3 under the lede, in place of a link in the lede's last sentence.

**Words.** The Lab's pages say "exploratory" and keep their distinctions: a satellite index is not a toxin
measurement; a hindsight estimate "would have flagged", it did not warn; the model's weight is a factor from 0 to 1,
not a share arriving; the lake coverage is pooled over five sites. The spot page's tile says the Lab changes nothing
in the forecast.

## The spot page on a desktop (1 November 2026)

Ethan's screenshot of River Eden, Armathwaite on a Mac showed the fault the two columns made: below the first screens
the right column ("Latest readings") ended, and the left ran on alone for about 3,000 px at 1,440 px wide (the
detail, history, spill map, nearby and the guide). The page is now a run of **sections, each across the width**
(`index.html` `deskSections`, from 801 px; a phone keeps its one stack and `phoneFolds` unchanged):

1. **The opening** (`spotTop`): the place, the level, the issue time and official advice when there is any; the
   sky picture with 32 px under it, not 48.
2. **Forecast and upstream:** the five days, beside the Upstream map, where the risk comes from and what the
   level cannot see (5 to 7), so the two halves end near each other.
3. **Conditions:** water temperature, river level, rain and air in one row of four; three or two in a row of three or
   two, so no cell sits beside an empty one. Each keeps its unit, its estimate or source line and its corner button.
4. **The open day:** its forecast ("Forecast for …", which showDay changes) beside the latest readings, measured
   (7 to 5); alone across the width when there are no readings, with a lake's past temperatures and local samples
   under it.
5. **Evidence and history:** one paper surface, its tiles as sections between hairlines, not separate boxes: what the
   level rests on, how the forecast has done here, past spills, the timeline, the overflows that matter most and the
   day-by-day numbers, beside the spill map ("Where spill water may be", a model estimate) (7 to 5). Past spills by
   month, a chart, opens on a desktop as it does on a phone. Without a spill
   map (lakes, or no file) the evidence takes the width (`.row:has(> .col-b:empty)`).
6. **At the water and nearby:** one paper surface: the EA's rating and any lab results beside the nearby spots, then
   the practical guide across the section in two columns of its sections and pictures, and after it the notes and
   reviews. Without a rating, the nearby spots pair with "Know this spot?".
7. **The Research Lab's exhibits** on this spot, the routes side by side.

Then the actions and the technical details, as before. Rules that hold for the whole page:
- **No column outlives its section.** Two halves sit side by side only where they are of similar height, or where
  the shorter one is the section's natural end. Never masonry, never equal-height boxes to hide a gap.
- **Widths:** the page 1,320 px at most (the list, Saved and Plan too, and the foot on the same edges); paragraphs in
  the evidence and water sections at most 68 characters. From 801 to 999 px each section is one 720 px column; the two
  halves sit side by side from 1,000 px.
- **DOM order is reading order**, and Tab order, in both layouts. The mount points (`#sources-host`, `#nearby-host`,
  `#plume-host`, `#replay-host`, `#since-last-host`, `#evmap-host`, `#scores-host`) and tile ids are the same in both,
  so later fills, showDay and the notes and reviews find them.
- **Headings name the kind of evidence:** "Forecast for …" (forecast), "Latest readings" (measured), "Evidence and
  history" (records, measurements and model estimates, each tile saying which), the spill map "a model estimate".

**The rest of the product, in the same pass:** the home page's Research Lab block opens under an ink rule, as a Lab
section does. Accuracy and Research and data open each section under an ink rule (`body.report`), so a long page
reads as parts. The list, Saved and Plan a swim take the same 1,320 px width. Their own layouts are unchanged.

**Checked:** headless Chrome at 390, 768, 1024, 1280, 1440 and 1920 px, whole pages, four spots (Armathwaite, Ilkley,
Derwent Water, Janet's Foss with no overflow upstream). The tall captures were stitched from screenfuls: one
capture taller than the screen painted a lazily drawn map as blank. Not checked: Safari on a Mac (the session had no
Safari driver), a screen reader.

## Home and Plan as reference screens (2 November 2026)

Ethan approved a design pass making the working screens read as the Research Lab does, with no new theme and no
change to a forecast. Home and Plan a swim set the pattern; Saved and the prose pages take its primitives.

**Navigation.** The desktop header has five links: Plan a swim, Saved, Accuracy, About, Research Lab. Research and
data and Feedback left it: they are in the phone's More menu, on the Lab's front page (Research and data) and in every
page's foot, so neither is a dead end. The Lab stays one click away. Each link stays on one line.

**Working screens: quieter scenery, opaque paper.** On the list, Plan a swim and Saved, the sky picture behind the
opening is at 45% (`body:is(.view-list, .view-plan, .view-saved) .lead::before`). Their groups sit on opaque paper
(`--card`) with a hairline, in place of frosted glass, so a row reads the same wherever it scrolls. A spot's page
keeps both: there the picture is the place.

**Home, from 1,100 px.** The title (at the level size, 30 px), one line under it, then the search and the five days
on one row, then the count line and the freshness: the list and the map start about 290 px down at 1,440 x 900
(about 440 before). The markup is the built page's (`home_lead`); only the layout changed, so nothing moves when the
script draws. A phone is unchanged. After the list, the Research Lab block opens under an ink rule.

**Plan a swim, from 1,100 px.** One planning bar on the paper, laid out in the order the Tab key moves (the phone's):
- the day, beside what for (swim, kayak or canoe, paddleboard);
- where from and how far, with the lines that answer them under it (where the plan starts, the count and Compare
  spots), beside the kinds of water;
- what the activity changes, at the foot under a hairline (it holds no control, so the Tab order is unaffected).

The options, the outing and the results with the map start about 460 px down (about 610 before). The DOM order is
the phone's, so a phone and the Tab order are unchanged. The activity a visitor chose is kept in their browser as
before. It is never a default for anyone else.

**Comparing.** The planner's main action.
- Every result row has its Compare tick, always.
- Nothing is chosen until ticked. The first three used to come pre-ticked, which read as a choice already made.
- A tray at the head of the results (`planTray`) says what to do with none or one chosen. With some chosen it names
  them, each with its distance and a cross to take it out, then "Compare 2 spots" and Clear.
- The ticks are kept for the visit (`PLAN_PICKS`), so opening a spot and coming back keeps them. They are never
  stored.
- The table aligns the same fields for every spot: the five days, Distance, Water today, Right now, the EA's rating,
  today's EA advice, water samples, algae, access, local warnings and model limits.
- Water today says the temperature as measured or an estimate (provisional where it is), and the river or lake level
  with its gauge named, since spots on one river often share one. Otherwise it says "No water temperature", "No
  river gauge" or "No current level reading".

**States.**
- The forecast that did not load says so in a tile, with the reason, Try again, and where official advice is (the
  Environment Agency's pages and the signs), and that no level is shown rather than an old one.
- An empty Saved page says what saving does and that saved spots stay in the browser, with Find a spot and Plan a
  swim.
- The planner's empty, no-place and no-results states are unchanged. They already say what to do.

**Checked:**
- Real Safari 26.6.2 on this Mac, at 1,440 px:
  - Plan from Oxford for kayak or canoe on Tuesday: two spots ticked, compared (Distance and Water today rows), a spot
    opened (its page on Tuesday), and back (`history.back()`). The plan came back on the same day, activity and
    place, with both ticks.
  - Saved, empty and with three spots.
- Headless Chrome, whole pages: Home and Plan at 1,440 px.
- Not checked: a screen reader, a five-person usability study (later, by people, not invented here), and Safari at
  increased zoom.

## Plan a swim: caveats once, and what kind of value (2 November 2026)

**Caveats said once.** A caveat that applies to every option, or to every row of a group, is said once above them.
A line stays with an option only where it differs for that spot.
- "Options today": the intro says "A forecast for the whole day, not by the hour, and not a water test: check the
  signs at the water before you go in." Under it, "The same at all three" (or "both") holds the rows whose words
  match at every option. Today these are water temperature, daylight and, for a boat or a board, wind. It also holds
  the gaps every option has ("Not known at any of them: access."). See `dpShared` in `dayplan.js`.
- Access, rules for boats and boards, launching, the river level and finishes stay with each option even when they
  match. They are the spot's own facts, and "not confirmed" or "Not known" qualifies that spot's level.
- Official advice stays above each option's level.
- The result list: when every row in a group has "a spill … is possible, not expected", the group's line says it once.
  Each row keeps its own count ("43 overflows upstream."). See `planQuiet` in `index.html`.

**The comparison.**
- Short labels, with official advice first: Today's official advice, Right now, Bathing-water rating, Latest lab
  sample, Algae, Access, Flood warnings, Model limits.
- The caveat every column shares is the row's note, in muted text under its label. Examples: "From up to four
  seasons of samples; not today's water quality" and "A desk check of published sources; signs at the water not
  inspected". It is the third field of `compareRows`.
- A row whose cells all say the same is one cell across the columns.
- Distance reads "1.1 miles".
- On a phone it opens on the answer (6 November 2026). The three spot selects fold under "Choose the spots" (a
  `details.more`, `compare-pick`) once two spots are chosen; the table's heads already name them. At 375 x 812 the
  first day's row moved from 660-721 px to 470-532 px, clear of the tab bar at 748 px. The fold opens by itself while
  fewer than two are chosen and closes again when two are, unless the change came from its own selects or it was
  opened by hand (`comparePick`). Wider than 800 px it is drawn open with no line, so a desktop is unchanged. The
  status line and the note ("Issued …. A lower forecast level does not mean safe water …") stay above the table.
- Water today is two rows, Water temperature and Water level.
- Figures use tabular numerals.

**What kind of value.** One treatment, `valueTag(kind, words)` in `index.html` (classes `vt vt-<kind>`), wherever
the planner or a comparison gives a reading:

| kind | how it looks | words |
|---|---|---|
| `measured` | value, then a muted word at the meta size | its source and time: "Measured at Bowness, 2 h ago"; "Checked 3 Oct 2026"; "Seen 23 Sept 2026" |
| `estimate` | value, then a muted word | "Estimate", "Provisional estimate" |
| `stale` | a muted word after "Not known", led by a dash | past its age rule: "Last reading at Addingham 2 days ago: too old to use" |
| `none` | the words are the value, in ink, semibold, at body size | "Not known", "No reading", "No gauge", "None recorded in this update" |

- The word carries the kind, so colour is never the only cue.
- The risk colours are not used and keep their meanings.
- In the comparison, a value's kind sits on its own line under the value.
- A gap is set in ink, not grey, so it never reads as small print (the 31 Oct 2026 rule that "Not known" is as plain
  as a fact). `.vt-none` replaces the old `.dp-unk`.
- When Node runs `dayplan.js` alone, `dpTag` writes the same markup. Saved and Conditions take the same helper.

## The organisers' worked example (2 November 2026)

`demo.html` (`demo.js`) is a prose page that walks one invented activity centre's session on four Windermere
bathing waters through the existing tools, on the live forecast: the session, the briefing in `briefing.py`'s words,
the sites view for the session's day, what changed since the previous update, the issue id with the decision record,
and the signs. Each step is an h2 with a number; the part the script draws sits under a hairline (`.d-live`), so it
reads as the tool's own output. The sites view's rows are `sites.js`'s markup with its CSS copied, without its print
button (`view(..., { print: false })`). A "Free today" summary box opens the page: the tools are free, paid terms are
only being explored, no organisation pays, swimmers' features stay free. Linked from the organisers' and clubs pages;
in the sitemap, not in the offline copy. The commercial wording and the interview plan are in
`docs/ORGANISER-INTERVIEWS-2026-11.md`.

## Saved as a starting page (2 November 2026)

Saved opened on a day-by-day grid and five tall cards beside a 480 px map. At 1,440 px the map ended about 420 px
down and the right half stayed empty for about 2,800 px. It is now a page to start a visit from. It uses the
primitives from "Home and Plan as reference screens": opaque paper, hairlines, the list chips. It adds no new
colour, radius or box.

**Order (one stack on a phone; the same DOM and Tab order on a desktop).**
1. The opening, as before: the heading, the list chips when there are several lists, the lede ("kept in this
   browser"), notices, the best-day line.
2. **Since you last looked:** one tile, one sentence (`since.js`, `sinceSummary`). See below.
3. **The places, grouped** (`lists.js`, `savedGroups`), each group a paper tile with its heading and the cards
   between hairlines:
   - With more than one list, the list shown is the group, under its name. Its chips already choose it, and Share,
     Compare and Save act on it. Showing every list at once would cut those tools off from what is on screen.
   - With one list, its spots are grouped by area. Inside an area they keep the order saved. The areas come in the
     order their first spot was saved.
4. Beside 2 and 3 on a desktop, the map. It is sticky, so it stays beside the places while they scroll, and it ends
   with them.
5. Then, each across the width (`.saved-secs`): Day by day; Alerts beside Share this list; Compare; Your lists;
   Find a window; the journal beside Water-wise. Two tiles sit side by side (`.saved-pair`, from 1,000 px) only when
   both are drawn and of similar height. A tile drawn alone takes the width. Paragraphs stop at 68 characters.

**A card says less, in this order.**
1. The name, and the kind of water.
2. Official advice first (`eaTodayTag`).
3. The level with its noun ("Low risk"), and the line under it, as before.
4. The water now, only what is known: the temperature, and the river or lake level with its own words. Each is
   tagged as measured or an estimate with the shared `valueTag` from the planner wording work. Where neither is
   known, nothing is said. The spot's page says what is missing and why.
5. Its own change line (`sinceSaid`), unchanged.
6. Its alerts.

**Since you last looked.** The summary uses the cards' own rules (`sinceLine`), so it never says more than they do,
and it never says why something changed.
- First look: no tile (17 November 2026). Until then it said "This browser has not shown these spots before, so there is
  nothing to compare yet.", above the places. `sinceSummary` still gives it, state `none`, and `renderSaved` draws nothing.
- Same forecast as last time: "No new forecast since you looked on Friday at 18:20."
- Newer forecast, nothing the cards would say: it lists what was checked: no level, rating or official notice
  changed, and no overflow upstream was reported starting or stopping. It never says "safe" or "all clear".
- Changes: how many, and which spots by name, then "Each card says what changed and which forecasts it compares."
  Names hold commas, so a list of them is separated with semicolons.
- A time is given only when every note compared came from the same look. Otherwise it says "since you last looked
  at each".
- A spot saved since the last look is counted separately ("One spot has nothing to compare with yet").
- The notes are read as they were when the page opened, so the summary and the lines stay for the whole visit.

**Alerts on each card** (`lists.js`, `spotAlert`):
- **On:** a tick, "Alerts for this spot", and "A notification if it reaches high or very high risk."
  - Unticking leaves that spot out of the list sent to the alert service. Nothing else is sent. The left-out spots
    are kept in the browser's alert record (`dipcast.push`, as `off`), so the page's re-sends leave them out too.
    Turning alerts off forgets them with the rest.
  - The saved lists and `dipcast.saved` are untouched.
- **Off:** "Alerts are off." and a "Set up alerts" button. It brings the Alerts tile into view and focuses its
  heading. The tile holds what turning alerts on sends, so nothing is turned on from a card.
- **Blocked in the browser's settings:** nothing on the card. The Alerts tile says it once (6 November 2026: every
  card said it, and the tile again).
- **No notifications in this browser** (an iPhone outside the Home Screen app, Facebook's or Instagram's browser, the
  offline copy turned off, no web push): nothing on the card. The Alerts tile says why and what to do, once, and holds
  the email form where email alerts exist (8 November 2026: every card said "Notifications cannot be had in this
  browser." with "See Alerts").
- **The alert service did not answer** (a network error, a time-out or a 5xx): "The alert service did not answer,
  so alerts for this spot are as they were. Try again later." The Alerts tile says the same in its own message.
  Before, it said "Could not change alerts: Failed to fetch."
- **Nothing** where the site has no alerts.
- Alerts for a date (`push.dates`, on since 31 Oct) are untouched. The app never sends dates, and the alert service
  keeps the dates asked for on the organisers' page or an outing.

**Unchanged:** the empty state from #600 ("Saved spots stay in this browser: nothing is sent to SwimSignal.", Find a
spot, Plan a swim, no heading); a shared list's page; storage of the lists; one spot keeps its week on its card and
has no grid.

**Checked:**
- Headless Chrome, whole pages at 390, 1,024 and 1,440 px, before and after: empty, one spot, and five spots in four
  areas, two of which changed since a look on Friday (made by editing the kept notes, not the forecast).
- Real Safari 26.6.2 at 1,440 px, five spots: the summary, four groups, the alert lines, both pairs side by side,
  no sideways scroll.
- Headless Chrome: the on, left-out, service-down and off states, and "Set up alerts" focusing the Alerts heading.
  The states were set in the page. No subscription was made.
- The Browser pane, where notifications are denied: the blocked state on each card, matching the tile.
- Not checked: a real subscription (no notification is sent to anyone in testing), iPhone Safari, a screen reader.

## Conditions for your outing (2 November 2026)

On Plan a swim, the outing gains a panel under the spot and its backup (and a paddle's finish): **Conditions for your
outing** (`outing.js`, `outingConditions`). It uses the primitives from "Home and Plan as reference screens": the
spot page's figure-and-caption cells (`.cond`, `.cell`, `.cfig`, `.csub`) on the opaque paper of the working screens.
Each spot has six cells, three to a line at every width: water temperature, river or lake level, air, wind, sunset,
rain. The figures are a size down from the spot page's, since the outing shows two or three spots' worth.

**Every value keeps its real resolution.**
- A water sensor or a gauge reading says where it was read and how long ago. On a later day, one line says the
  readings are the latest measured, not forecasts for that day.
- The water estimate is today's only (`waterEstOk`). On a later day the cell says "Not known for Tuesday" and gives
  today's estimate in words, never as Tuesday's figure.
- The high, the wind, sunrise and sunset are the outing day's daily figures. They never carry an hour. The foot of the
  panel says so.
- A level trend is shown only from the gauge's own readings over the six hours to the build (`rise_6h_m`), with the
  times it runs between. Without those readings the cell says "No recent trend from this gauge". For a lake it says
  "No trend is read for a lake".
- A reading over a day old is stale (`outingFresh`, as `conditionsSummary`). The cell shows no figure and no trend,
  and says when it was last read.
- With a time picked, the sunset cell says when all or part of that time is after sunset or before sunrise. It is a
  fact about daylight, not a judgement on the swim.

**Kinds of value.** Each cell's caption says what the value is through the page's shared `valueTag` (measured,
estimate, stale, none), defined by the planner-wording work. Weather figures are worded as forecasts ("Forecast high
today"). Missing data is said as "Not known", "No reading" or "No gauge", never as a value or as calm.

**Wind.** The build asks Open-Meteo for each day's strongest wind and gust at 10 m alongside the high, sunrise and
sunset (`WEATHER_DAILY`). Five daily variables over five days still weigh one call a location
(`rainfall.call_weight`), so the ration does not change. The panel shows it in mph and says it is a model's figure for
open ground: at the water it can be calmer, or gustier near hills and buildings. The day plan's Wind row
(`dayplan.js`) uses the same figures where an update has them, and still says "Not known" where it does not.

**What it is not.** No score and no overall verdict. None of it is part of the pollution level, and the panel says so.

**Checked:** headless Chrome at 390 and 1,440 px; real Safari 26.6.2 at 1,440 px, for today and for tomorrow.

## The phone journey's wording (6 November 2026)

An audit of the phone journey (find a spot, save it, compare) found the same thing said four different ways. Each now
has one wording:

- **Compare names the days as the rest of the site does:** "Today", then the weekday ("Sat"), from `shortDay` in
  `levels.js`. The home day strip, Saved's day by day and the plan's day chips already did. Compare said "Tomorrow"
  and "Sun 8 Nov" for the same days.
- **Compare's Right now row says "no monitored overflow" one way:** "No monitored overflow found upstream, so no
  spills to report. Other pollution sources may still affect this water." This applies whether the trace found
  nothing within 60 km (Brothers Water) or the lake is isolated (Loughrigg Tarn). The isolated lake's cell had
  dropped the second sentence. Neither reads as a low risk.
- **A plan row for an isolated lake gives its reason**, `ISOLATED_WHY`: the river network draws no river or beck
  into the lake, so no monitored overflow can be traced to it, and small becks it does not draw are not checked. In
  the plan's "No monitored overflow found upstream" group, Loughrigg Tarn had no reason line. The other rows gave
  "No monitored storm overflow within 60 km upstream."
- **"Notifications are blocked for this site in your browser settings." is said once,** in the Alerts tile. Each
  saved card said it too.

## One product in the bar, one entry for organisations (6 November 2026)

The first build step of the strategy review (`docs/STRATEGY-REVIEW-2026-11.md`, section 9): the site reads as one
thing, the forecast, and everything else is reached from About, the foot or the organisations page.

- **Navigation.** (Replaced on 1 December 2026 by one header and one bar for every page: "Five reversals from the design review, decided".) The desktop
  header has five links: Plan a swim, Saved, Accuracy, About, For organisations (`clubs.html`). Research Lab left the header and the phone's More; the Lab is reached from Research & data, from
  About, from the accuracy page's exhibit and from each spot's "Explore the evidence". The More menu is Accuracy,
  About, For organisations, Feedback (`build_site.MORE_LINKS`; the app's bar lists the same). A Lab page's header
  marks nothing current; the labnav does.
- **For organisations** is `clubs.html` retitled: the one page for clubs, centres, leaders, schools and event
  organisers, which links the organisers' page, the signs, the sites view, the decision record, the overflow history
  and the sampling partners. The foot's two links (For event organisers, For clubs, centres and leaders) became one.
- **The home page's opening is one sentence:** "Pollution risk for the next five days at N river and lake swim
  spots in England [, and in Scotland as a trial], and anywhere you tap/click on the map. How it works". "As a
  trial" stays (8 Nov 2026): a tap in Scotland is not forecast (#647), so "England and Scotland … anywhere you tap"
  would claim more than the site does; the coverage page says what the trial is. The line under the day strip no longer explains the
  strip ("70 low risk" says it); it keeps the first visit's hint and is hidden afterwards.
- **The Research Lab block after the list went.** Its five exhibits stay on Research & data and on each spot.
- **The foot's data credit is one line:** the providers named (the Hub, the Environment Agency with the flood API's
  required sentence, OS, Open-Meteo and the Met Office, OpenStreetMap) and "All credits and licences", which is the
  terms page's full list with every licence. `embed.js` keeps its full credit, since it sits on another site.
- **Counts.** The README's spot counts are checked against the spot files by `tests/test_readme_counts.py`; the
  site's own counts were already the build's.

## Alert wording after the phone audit (8 November 2026)

Three smaller alert lines left by the 6 November audit (#642):

- **iPhone outside the Home Screen app:** each saved card said "Notifications cannot be had in this browser." with
  "See Alerts". The cards now say nothing, for this and every other browser without notifications. The Alerts tile
  says it once: "On iPhone and iPad, alerts work only in the Home Screen app: tap Share, then Add to Home Screen, open
  SwimSignal from there and save your spots in it." That is the line under Save on a spot's page (#653), for a list.
- **An outing with notifications blocked** said so and offered the calendar. It now gives the same steps to allow them
  as the Saved page's tile (`lists.js`, `unblockHow`), then "Or add it to your calendar." The outing's alerts are drawn
  again when the page is back in view or the browser reports the change.
- **The browser's question closed without a choice** read "Could not change alerts: notifications are not allowed for
  this site." It now reads "You did not allow notifications, so alerts are still off. Tap Turn on alerts to be asked
  again." ("Click" on a desktop). Closed a second time on the same visit, or refused without the site being blocked,
  it adds "Your browser may not ask again for a while." and the steps to allow them (`lists.js`, `notAllowedSaid`).
  Why: Chrome and Firefox both answer a closed question with `default`, so asking again is allowed. Chrome stops asking
  a site for 7 days after the third close. Whether it then reports the site as blocked is not documented; if it does,
  the tile is drawn as blocked, as before. Firefox can refuse for a while after "Block" without "Remember". Safari and
  the iPhone Home Screen app offer only Allow or Don't Allow, so they do not reach this line.

## The level's names, checked (6 November 2026)

Build step 2 of the strategy review asked for one name for the level. The survey found the rule of 2 October
("One name for each thing", above) in force: the product and the day's level are the **pollution risk** (95 uses),
the spill score is the **sewage spill risk** (63), and a headline whose level the spills set says so, "Low risk
from sewage spills" (`levels.js`, `HEAD_SCOPE`). The review overstated the drift. Three strays were swept:

- The list's counts line said "Sewage pollution risk:" whenever a spot was under official advice and "Pollution
  risk:" otherwise. It says "Pollution risk:" always; its "under official advice restricting swimming" words
  carry the distinction.
- The method page's "No level" row named the no-level case by its 2026 wording, "no sewage risk from monitored
  overflows", which left the site on 3 October. It names the cases as the pages do: no monitored overflow found
  upstream, no river or beck draining into the lake, or no forecast.
- A comment in the push Worker's date alerts quoted the same old wording.

Left for after PR #645 lands, since it edits the same line: the organisations page's opening says "forecasts the
risk of sewage pollution at a spot"; it should say the spot's pollution risk forecast.

## The data feed page (10 November 2026)

`data-feed.html`, linked from For organisations, is for apps, charities and networks that already reach swimmers
(build step 7 of the strategy review). It is a prose page like the data files page, and leans on it for the fields:

- **What a licensee gets** in five groups (each spot's forecast, the overflows upstream with live status, any point,
  spill history, the scored record). Each file has one record from this build, folded under "Example: <file>":
  `build_site.feed_examples` takes the clubs page's spot (Wharfe at Cromwheel) from the build's own files, cuts lists
  to their first entry and leaves some fields out, so an example cannot drift from the fields. A record is a
  `pre.example`: whole lines, scrolled sideways inside itself on a phone, at the meta size.
- **The cadence as measured**, never "every 30 minutes": that is only what the schedule asks for.
- **The licences** as a ruled list (`dl.fields`), source over licence and "In a paid product", not a three-column
  table, which squeezed the words on a phone. Open-Meteo's free plan is non-commercial; the consents register is in
  no file; Scottish Water's live status names no licence.
- **The credit** is `data_credits`' own words, filled in by the build. The live warning figures are the clubs
  page's (`with_warning_words`).
- **No prices.** The way in is hello@swimsignal.co.uk or For organisations.

## A spot's opening (10 November 2026)

Step 3 of the 6 November strategy review: spot pages as a search asset. Google sent about a dozen visits a week and
the spot pages were "discovered, not indexed"; every page's description was the same sentence with the name changed.
The 40 most-visited spots now have an **opening**: two or three sentences of plain fact about the place
(`guides/openings/openings.toml`, `src/dipcast/openings.py`).

- **What it says.** One or two hand-written sentences on the water and how people reach it, each fact from a page the
  entry cites (most restate facts already in the spot's practical guide, from the same pages) or from what the site
  already shows (the river, the lake's size). Then one sentence the build writes from its own trace: how many monitored
  storm overflows are upstream, whose, the nearest by water, and how many do not report live. Where the trace finds
  none it says what is not traced; an isolated lake says no overflow can be traced to it. Missing data is never "low".
- **What it never says.** No safety claim and no verdict on the water, no advert's words (the file is checked for
  them), no prices or hours (those stay in the guide, dated). Permission is said as the source says it, named as theirs.
- **Where it shows.** As the page's description (its search result and link preview, in place of the one-line blurb),
  as the Place's description in the structured data, and as a tile, "The place", just before the practical guide in the
  part about the water, its pages linked under it as the guide's are (`guide.js`, `placeTile`). Not in the opening
  under the sky: the five days stay where "A tighter opening" (20 October 2026) put them. The build also writes the tile
  into the built page after the five days, for a crawler and a reader without scripts; the script draws it again in
  its place.
- **Which spots.** Ranked by spot-page visits in the private weekly counts (figures not in the repository), then the
  rest of the Lake District focus area; the file's head says how.

## A photo of each place (10 November 2026)

Step 3 of the strategy review, its photo half. 108 spots now carry one historical photo from Geograph, an overview
of the water, through the practical guide (`guides/<id>.toml`, status `historical`; "Historical photos" under
Practical guides above). The photo sits where a guide's photos already sit, at the foot of the guide tile, with the
historical-photo line under it. It is also the Place's `image` in the structured data. It is not a banner over the
answer: that would push the five days down, against "A tighter opening". (Turned round the next day, from mock-ups
Ethan approved: "A spot's page: the place first", 11 November 2026. The guide keeps the photo and its full line.)

A spot that had no guide now has one holding only the photo. Its tile's first line says "No facts checked here yet:
only a photo of the place, below.", and "Not in this guide yet" names every topic, so the picture is never read as
a checked guide. The choices and the rejected candidates are in `guides/photo-candidates/decisions.tsv`.

## Today: the home page (11 November 2026)

Ethan approved a set of mock-ups for the swimmer's site ("build it all") after the organisation pilots were drafted.
This is the first part: the home page. Measured on the live site that day, a phone's first screen showed no forecast
for any place: a title, the search, the five days and thirteen area folds, two taps from one answer. And nothing on
the page was the visitor's own unless they scrolled to it.

**The name.** The phone's first tab is **Today**, with the sun for its icon (the magnifier went with "Explore"). The
prose pages' bar says the same (`build_site.phone_nav`). Back links still say "All spots".

**With spots saved** the page opens on what they say (`homeHead`, `homeYours` in `index.html`):
- The title counts the saved spots whose card reads moderate risk or higher on the day shown: "Raised risk today at
  3 of your 4 saved spots". The line under it, in ink, names those levels ("1 at very high risk, 2 at moderate risk."),
  then the first of the five days on which every raised spot is forecast low ("All 3 are forecast low risk by
  Saturday."), then when the forecast was issued. A day picked on the strip changes all three.
- With none raised it says "Low risk today at both of your saved spots" only when every saved spot has that level and
  none is under official advice restricting swimming. A spot with no monitored overflow found upstream is not at low
  risk, so the title is then "No raised risk today at your 2 saved spots". A notice is said in the line: "1 has an
  official notice: follow it first."
- The title and the line are the built page's own two elements (`overBuilt` patches them), so the sky is not painted
  again. A script in the head reads only whether `dipcast.saved` holds an id and sets `has-saved` on the page before
  its first paint; the build's copy of the first visit's title and line is then not shown while the forecast loads.
- **On a phone the search field opens from a button in the header** (`searchbtn`, `openSearch`), so Your places starts
  one row higher: 325 px down a 375 x 812 screen on 11 November. A search in progress keeps the field open, and the
  full map's "Search an area" opens it. The five days stay: they change the cards. A desktop keeps the field.
- **Upstream of your saved spots, last 48 hours** (`upstreamFeed`, `homeFeed`, `mountHomeFeed`), under Your places:
  each overflow, among the ten that count most at a saved spot, whose latest reported spill began in that time or that
  is discharging now. One row each: when it began, its plain name and how long it spilled ("spilled for 22 minutes",
  "is spilling now"), and where it is from the nearest saved spot it is above (`overflowWhere`'s words). A row opens
  that spot. The record is the water companies' own, so the tile says "reported" and, in its last line, that a monitor
  that is off reports nothing. With nothing reported: "No spill reported in the last 48 hours by the overflows that
  count most upstream." It reads the saved spots' own files (the first eight), which the page already fetches for a
  spot's page; nothing new is stored.

**A first visit** keeps the built opening word for word, so nothing moves when the script draws. Before the areas it
gains two tiles, which go while the list is searched or filtered:
- **Today across the 133 spots** (`homeNow`): one bar in the level colours and four figures, the counts `overview()`
  gives at the foot of the list. Low is the day strip's count; a spot at low risk under advice restricting swimming is
  said in a line under the figures. The heading names the day picked.
- **Very high risk today** (`homeWorst`): the spots at very high risk on the day shown, two at most, as the list's own
  rows, with how many more. None at very high risk: no tile. This turns round part of "Near you first" (14 October),
  which opened the list A to Z so that a first look was not a stack of red rows: two rows, under a count that is
  mostly green, say what the forecast is doing today.

**Not changed:** a level, a count, any card's words, the order of the saved cards, the list, the Saved page.

**Checked:** headless Chrome on the day's live data at 320, 375 and 1,440 px, a first visit and four saved spots
(three raised); the node tests (`tests/site_today_home.test.cjs`). Not checked: the built page's first paint with
spots saved (the preview serves the page unbuilt), Safari, a screen reader.

## A spot's page: the place first (11 November 2026)

The second part of the swimmer's redesign (mock-ups Ethan approved, "build it all"). Measured on the live site that
day, River Dart, Dartington Pontoon was 6,033 px tall at 606 px wide, 1,506 words, and its picture was the same drawn
fells as every other spot's.

**The place's photo opens the answer** (`guideHero` in `guide.js`; `spotTop` writes it first inside `#risk-hero`).
- The guide's overview photo, where it is a historical one with no labels: 109 of 133 spots on 11 November. A spot
  without one keeps the sky.
- One line under it, the day first, since the photo is of that day and not today: "Photo from 20 May 2020 · Derek
  Harper · CC BY-SA 2.0 · About". The licence is linked, and named only where the page knows it. "About" goes to the
  guide, which keeps the photo with its full line (title, source, changes, "Not taken by SwimSignal", "It shows that
  day only"). Each part keeps to one line with its dot after it, so a 320 px phone's second line never starts with a
  dot. (The first build's line was two lines, "Historical photo by ..., CC BY-SA 2.0. It shows that day only. About
  this photo"; Ethan liked the photo and asked for the opening to be more polished.)
- A phone: from the header down, edge to edge, square, 212 px tall. (140 px from 1 December 2026: "Five reversals from the design review, decided".) **The back link and Save sit on the photo**, as
  white buttons with the map controls' lift, 16 px in from its top and sides (`.top-row:has(+ [data-notices]:empty +
  .answer > .hero)`). With a notice to read first (stale, offline) they stay above it, on the paper, and the photo
  follows the notice.
- **The words start at the left edge at every width**, as the photo's line does. Centred under a photo with a
  left-hand caption, they read as two layouts. Their order, drawn with `order` on the answer (a flex column; the wide
  desktop's grid takes it too): the name; what kind of water it is, straight under the name at the meta size (it sat
  under the issue time, the third grey line in a row); the level; when; the issue time. The page's own order, and a
  screen reader's, is unchanged: the kind still follows the words, as at a spot without a photo.
- The photo's box is the sky's colour until the picture arrives.
- What Save did, and the line on saving for alerts, end the answer at the meta size, under its words, where the spot has a photo
  (`spotTop`): above the photo they were a strip of paper between the header and the picture. Without a photo they
  stay under Save, as before.
- From 801 px: 240 px tall with the one radius, the back link and Save above it. From 1,100 px: beside the answer's
  words, 440 px wide.
- With a photo the page has no sky. The tiles sit on the paper as cards with a hairline, as the working screens' do.
- It is in the build's copy of the page (`scripts/prerender_spots.js` loads `guide.js`), inside the answer, so
  `overBuilt` keeps its element and the picture is painted once. It is not lazy, and asks for a high priority.
- **The cost, accepted:** the five days start lower. Dartington at 375 x 812, before the photo: the five days' tile
  at about 426 px, four day rows on the first screen. With it, polished: the level at about 390 px, the tile at about
  575 px, and the first day row on the first screen. (As first built: the tile at about 618 px and no day row.) This turns round "A photo of each place" (10 November), which kept the photo out of the
  opening for that reason.

**The river as a sketch** (`riverSketch`), at the foot of "Where the risk comes from" on today's view.
- Up to five of the overflows that count here, in order along the water, the furthest first, then the spot, ringed,
  under "Here". Each row: its distance, its plain name and what its monitor last reported.
- One discharging, or whose latest spill began in the last 48 hours, is drawn in the discharging colour and is chosen
  first; the rest by model weight. A spill that has ended says when it began and how long it ran ("Spilled Tuesday
  09:30, for 22 minutes."). The other status words are the overflows list's own (`statusSaid`, `statusText`).
- Through a lake it says how the water comes, in `overflowWhere`'s words ("Across the lake.").
- Its last line says it is a sketch, not to scale, how many of the overflows upstream it shows and how they were
  chosen, and links the overflows that matter most.
- On a low day there is no sentence to give, so the sketch stands alone under "Where a spill would come from".
- The river's line is the rain's blue at 35%: the map's water blue is not a token.

**Past spills, this month in a sentence** (`seasonalWords().now`): "November in those years: a spill reported on 42
of 60 days. The smallest share: June, 11 of 60." Under the chart's lead, over the columns.

**"Lower risk nearby" never offers a spot at high or very high risk.** Under a very high Dartington it listed River
Teign, Fingle Bridge, reading "High risk right now": lower, and its own advice is to choose a lower day or spot.

**A phone, a low day.** Today at low risk, or with no monitored overflow found upstream, and no day picked: the
conditions come first, over the five days, with "Log a swim here" under them, which opens the journal's own form at
the foot of the page (`phoneFolds`, `lowNow`). Any other day keeps the order of 5 November. A desktop is unchanged.

**Checked:** headless Chrome on the day's live data: Dartington (very high) at 375, 900 and 1,440 px, Windermere at
Millerground (low) at 375 px; `tests/site_spot_place.test.cjs`. Not checked: the built page (the preview serves the
page unbuilt), the largest paint's time with the photo, Safari, a screen reader.

## The day it is forecast low, and the map's five days (11 November 2026)

The third part of the swimmer's redesign. The mock-ups had a button on a raised spot, "Tell me when it is back to low
risk". It is not built as drawn, on purpose.

**Why not "back to low risk".** The alert service sends warnings only. Its own rule (`push/src/index.js`, `newAdvice`)
is that a spot falling back from high sends nothing, because a message saying so "would read as an all-clear, which
neither SwimSignal's level nor a lifted notice is". A "back to low risk" message is that all-clear, pushed to a phone.
Turning the rule round is Ethan's decision, not a design pass's.

**What is built instead** uses alerts for a date, which the Worker already sends (on since 31 October) for the
organisers' page and a plan's outing (`clearDay`, `clearAlert`, `mountClear` in `index.html`):
- At a spot whose level is moderate or higher, where one of the five days ahead is at low risk: under the five days,
  over "Plan a swim here", a button, "Alert me if Saturday's forecast changes", and under it "Forecast low risk on
  Saturday. A message each time that day's level here changes, up or down."
- The message is the Worker's own for a date: the spot and the day, that day's headline and what to do, and what the
  level was. It says a change, in either direction. It never says the water is clear.
- On: "Alerts are on for Saturday 14 November here: a message each time that day's level changes." and "Stop alerts
  for Saturday".
- Alerts not yet on in this browser: one line, "To hear if Saturday's forecast here changes, first turn on alerts in
  this browser, from the Saved page. Go to alerts". Nothing is turned on from a spot: the Saved page's tile says what
  turning alerts on sends.
- Where this browser cannot have notifications (blocked, an iPhone outside the Home Screen app, Facebook's browser),
  nothing is said, as on a saved card. The Alerts tile says why, once.
- Nothing new is stored or sent: the list of dates is the one the organisers' page and the outing keep
  (`dipcast.pushdates`), sent whole, at most ten.
- Not built: email for this. Email alerts are built in the Worker but off, and cover rises only.

**The full map on a phone, over the list:** the five days as the list's own strip, each with its count of spots at
low risk, beside the zoom buttons, in place of the select (`#mapdays`, `fillMapDays`). The select stays for the maps
of Saved and Plan a swim, which can show today and tomorrow together.

**Checked:** headless Chrome at 375 px on the day's live data (the map; Dartington with alerts off);
`tests/site_day_alert.test.cjs`. Not checked: the button with alerts on (no subscription is made in testing), a
real notification, Safari.

## Back to low risk, asked for (11 November 2026)

Shown the Worker's rule against a message that a spot has fallen back ("The day it is forecast low", above), Ethan
chose to build it: "Yes, build it". It is off until he deploys the Worker and sets `DIPCAST_PUSH_CLEARS`
(`push/README.md`, "Back to low risk").

- **Where:** a spot at moderate risk or higher with a page of its own, under the five days, over "Plan a swim here".
  With the switch on it takes the place of the date alert's button there.
- **The button:** "Tell me when it is back to low risk", the primary button, with the bell. Under it: "One message,
  the first time this spot's forecast level is low risk again: the forecast says Saturday. The forecast's level, not
  a test of the water." With no low day in the five, the day is left out.
- **On:** "You will get one message when this spot's forecast level is low risk again. The request lapses after 14
  days." and "Stop this alert".
- **Alerts not yet on in this browser:** one line that points to the Saved page. Nothing is turned on from a spot.
  Where notifications cannot be had, nothing is said.
- **The message:** the spot's name with "back to low risk", the page's headline and what to do, then "A forecast, not
  a water test: check the signs at the water before you swim." Never while a notice restricting swimming shows there.
- **What is kept:** the alert service keeps the spot's id and the day the request lapses. The browser keeps the same
  (`dipcast.pushclears`) to show which are on, and forgets a request when it sees the spot at low risk, since the
  service cannot tell it the message went. Turning alerts off removes both.
- **Said where consent is given:** the Alerts tile's "What turning alerts on sends" gains "Asking, on a spot's page,
  to hear when it is back to low risk adds only that spot." The privacy notice gains two sentences
  (`PUSH_CLEARS_SWAPS` in `build_site.py`). Both only with the switch on. The notice's wording is a draft for Ethan
  to read before he sets the variable.
- **Unchanged:** saving a spot still sends nothing when it falls back from high.

**Checked:** the Worker's tests (`push/test/clears.test.js`), the page's (`tests/site_day_alert.test.cjs`), the
build's (`tests/test_site_pages.py`); the button, on and stop on the real page in a browser, with the alert service
stubbed. Not checked: a real subscription or a real notification (none is made in testing), the deployed Worker.

## The home page, tightened (12 November 2026)

Ethan found the home page "a bit clunky as you log on" and the layout poor on it and on the page a spot opens. A
review that day (`docs/REVIEW-2026-11-12.md`) measured what was behind that. These are the layout faults it found and
what changed. No level, count or sentence of the forecast changed.

**The page moved as it loaded.** The built page ended under four grey rows, so on a phone "About these forecasts" was
painted on the first screen and then pushed off it when the list was drawn. With a spot saved, the feed's tile was
hidden until its files came and then pushed the list down. Measured in Chrome at 375 x 812 on the day's data, the
layout shift was 0.06 on a first visit and 0.22 with one spot saved (0.1 is the limit of "good").
- The built page is at least a screen tall until the forecast is drawn (`#result[data-built]:has(.skel)`).
- The feed's tile is drawn at once with its heading and a line saying it is reading the reports (`feedHead`,
  `.home-feed.loading`), about two rows tall. It goes only when no saved spot has an overflow upstream.
- After both: 0 on a first visit and 0 with a spot saved, same screen and data.

**The same count three times.** A first visit read the day's count on the strip ("67 low risk"), in the count tile,
and again in a sentence at the foot of the list. The foot's tally is no longer written while the count tile shows
(`drawSpots`); a search or a filter, which hide the tile, bring it back.

**The count tile, shorter.** Its four figures are one line that wraps (`.nowfig`), not four rows: 257 px to 187 px
at 375 px. The bar, the words and the line about official advice are unchanged.

**The hint under the day strip went** ("Open a spot to see why. Save the ones you use to keep them at the top.",
30 October). The count and the very high rows now say what the page is, the spot page says what Save is for, and the
built page showed the line to everyone until the script hid it. With these three, the list starts about 125 px
higher on a phone (878 to 755 px) and the whole "Very high risk today" row is on the first screen.

**A desktop: the opening on the columns' grid.** From 1,100 px the search and the five days were on a grid of their
own (the search ended 200 px past the list under it, and the days began 200 px into the map's tile). They now use the
columns' grid, 5 to 7 with the same gap: the search is the list's width and the days the map's.

**A spot with no photo.** "Save this spot to have alerts for it." sat at the left under "All spots", over the name.
It is now at the right under the Save button, at the meta size. From 1,100 px the notes under the level keep a prose
measure (68 characters) and break where the words do: balanced at 30 em for the phone's centred answer, they broke
after "open it" with most of the row empty. A phone's centred answer and a spot with a photo are unchanged.

**Copy corrected.** "What each part of a spot's page means" said the water temperature "is never estimated". Every
river and lake spot has shown an estimate since 31 October. It now says what the tile shows.

**Checked:** headless Chrome at 375 x 812 and 1,440 x 900 on the live data of 12 November 10:35, a first visit and
one saved spot; the node tests (1,113 pass) and the Python site tests. A spot with a photo (Wharfe at Cromwheel) was looked at on a phone and is unchanged. Not checked: 320 px,
Safari, a screen reader, and the live network (the shifts were measured on a local server).

## After the review: near me, the record, the research, a shorter phone page (12 November 2026)

Ethan asked for the review's open items to be built ("do all those fixes"). No level, count or forecast changes.

- **Spots near me, in words.** A first visit has one full-width button over the day's count (`homeNear`). It does what
  the search field's pin does (`locate`), and goes once a place is given, when the cards of the lowest-risk spots
  within 30 miles take its place. It is drawn by the script, in the list's column, so the built opening is unchanged.
  The pin stays. This brings back the button of 14 October ("Near you first"), which became the pin on 29 October to
  save a row; the row the hint used is the one it takes.
- **The record, at the five days.** Under the five days a line gives how the High risk line has done at the overflows
  upstream (`scoresLine` in `spotscores.js`): "Record here since 29 Sept: 23 of the 76 forecasts at the High risk
  line upstream (30%) were followed by a spill." It links the tile below, whose counts it uses. It is shown only from
  ten spill days, the tile's own rule for a share, and only where a forecast reached the line: 64 of 98 scored spots
  on 12 November. It arrives with the scores' file, after the tile's caveat, below a phone's first screen.
- **The research, one line on the home page.** After the list: how many candidates are being scored beside the live
  forecast and the date the next test is read (`researchNow`, from the scorecard's own file), with links to the
  scorecard and the Lab. Without the file it reads "Research: a model is tested before it changes a forecast." The
  bar is unchanged ("One product in the bar", 6 November). The Accuracy page's opening links the scorecard.
- **A phone's spot page, shorter** (`phoneShort`, from `phoneFolds`). A sentence over the five days longer than five
  lines shows three and a "Read the rest" button; the words stay in the page for a screen reader. The guide's photos
  wait behind one button ("Show 3 photos of the place"), since the place's photo opens the page. At 375 px Cromwheel
  went from 9,943 to 8,807 px, and at Shrewsbury the day rows start 672 px down (about 800 before). A desktop is
  unchanged. The review suggested halving the page; this is 11%. The rest of the length is the forecast's own
  sections, each moved up on purpose on 5 November, and the guide's text. Folding those was tried on 29 October and
  undone on 31 October, so it is not repeated here.
- **Method page.** It said the winter temperature's error "has not been measured yet" and that "Lakes have no
  estimate". The winter test of 6 November is now cited, and the lake sentence says the summer lake estimate stays
  provisional because it failed twice.

**Checked:** the in-app browser at 375 x 812 and 1,440 x 900 on the data of 12 November 10:35: the button, both
lines, the clamp and its button, the photos button; layout shift on the home page still 0. Node tests 1,117 pass.
Not checked: pressing "Spots near me" with a real location (the preview cannot grant one; it calls the pin's own
function), 320 px, Safari, a screen reader.

## One foot, one opening (12 November 2026)

The last open items of the review of 12 November (`docs/REVIEW-2026-11-12.md`), built at Ethan's request.

- **One foot.** The app's foot had 12 links, the prose pages 7 and the Research Lab 4. Every page now has the same
  links in the same order (`build_site.FOOT_LINKS`, `foot_links`): About SwimSignal, How accurate is it?, Method,
  Every spot, Research and data, Coasts, Wales, Scotland, Ireland and algae, For organisations, Feedback, Request a
  spot, Terms of use, Privacy, Data credits, Source code. The app's foot leaves out only Data credits, which the
  credit line under its links gives. The pages write the line by hand, as before; `tests/test_one_footer.py` holds
  them to the list. The Lab's foot keeps its two lines about covers and exploratory work above the links.
- **One opening for a spot.** A spot with a photo read down the left edge. One without (25 of 133, and every point
  clicked on the map) was centred on a phone. Both now read down the left edge at every width, the way Ethan chose
  last for the photo ("This is it", 11 November). This turns round "Phones keep the centred answer" (29 October). The
  sky stays behind a spot with no photo. No words or order changed.
- **Pages with one way in.** `quality.html` was linked from About only and `data-feed.html` from For organisations
  only. The data page's "In short" now links both, Research and data lists the overflow records to check, and the
  sampling partners' page links the sampling planner.

**Checked:** headless Chrome at 375 x 812 on the data of 12 November 10:35: Shrewsbury's opening (no photo), the
About page's foot; the Lab's foot at 1,440 px was built and its links resolve. Not checked by eye: a point clicked
on the map, 320 px, Safari.

## The strip counts your spots, and Waterhead from its neighbours (12 November 2026)

The review's last two items (`docs/REVIEW-2026-11-12.md`, section 9).

- **The list's day strip.** With spots saved it counts them: "1 of 3 low risk" under each day (`stripCount`), below a
  title that is already about them. The count of all 133 spots meant little to someone who swims in one river. A
  first visit keeps the count of every spot, which its opening line numbers. The rule is the same either way: a spot
  under official advice restricting swimming is never counted as low (`lowEligible`). The map's own strip still counts
  every spot, as the map shows every spot. At 320 px the figure and "low risk" take a line each.
- **Waterhead's samples, from the same water body.** The samples were linked from the Waterhead spot only. The other
  listed lake spots on the same Environment Agency water body now link them too (`build_site.wet_elsewhere`):
  Millerground Landing and Rayrigg Meadow, both in Windermere's north basin, about 5 km away. Their line says so:
  "Local water samples elsewhere on this lake ... about 5.0 km from here ... Past samples from another part of the
  lake, not this spot's water." Their evidence timelines do not show the samples, which are not theirs. Lakeside and
  Fellfoot are in the south basin, another water body, and get no link.

**Checked:** headless Chrome at 375 and 320 px with three spots saved; Millerground's page (the line, its link, no
samples in its timeline) and Fellfoot's (no line) in the in-app browser. Node tests 1,119 pass.

## Ammonium sensor (13 November 2026, draft)

A measured tile under "Latest readings" (`sondeTile` in `index.html`; the data is `build_site.attach_sondes`,
`docs/SONDE-READINGS-CONTRACT-v1.md`). Draft PR #687: the public wording is Ethan's to approve.

- **Where.** Only a river spot whose own river has a live Environment Agency sonde upstream of it along the river (20 km
  at most) or at it. On 13 November that is 2 of 85 river spots. No tile anywhere else: no sonde is not a gap to report.
- **Anatomy.** The tiles' own: a probe in the water from the stroke set, "Ammonium sensor", the reading as the figure
  in ink ("1.89" with "mg/L, measured"), a line of the last day's readings, one sentence, a quiet line, the fold. Full
  width (`wide`): half width beside Right now it ran to about twenty lines on a 375 px phone.
- **The sentence** says where and how old, as the water temperature does, counted when the page is read: "Measured at
  Boxtedmill on the Stour, 7.4 km upstream, 21 min ago. The Environment Agency labels it Unchecked." Then the day's
  range, then, every time a figure shows: "Ammonium is a marker that can come from sewage. It is not a count of
  bacteria and not a sign that the water is fit to swim in."
- **The quiet line** gives the same sonde's dissolved oxygen and turbidity, each with the EA's label and its age.
- **No level.** No colour, band, word or advice comes from any reading. The line is ink on a hairline from zero
  (`.sline`), so a small change is not drawn as a large one, with the first and last times under it.
- **Old or missing.** Over a day old: no figure, "Last reading … 26 h ago: too old to use." No reading: "No ammonium
  reading in the last day from the sensor …". Both end "No reading does not mean clean water."
- **The fold** says what a sonde is, what ammonium is and is not, what "Unchecked" means, how the sensor was chosen,
  that it is not part of the pollution level, links the EA's page for the sensor and gives the OGL credit.

**Checked:** headless Chrome at 375 and 1,440 px on the live data of 13 November with the run's readings (Dedham,
Dosthill); `tests/site_sonde.test.cjs`. Not checked: 320 px, Safari, a screen reader.

## Higher or lower than usual, at river spots (17 November 2026)

Ethan's decision of 17 November 2026, from `docs/RIVER-ORDER-LINE-PROPOSAL-2026-11.md` (on the RIVER-UNSEEN pull
request, #705): at a river spot in season, the E. coli tile's sentence gains one more after the percentage's.

- The three forms: "That is higher than usual here.", "That is lower than usual here.", "That is about usual here."
  (`RIVER_USUAL` in `levels.js`). After "Chance a water sample would show E. coli over 900 per 100 ml today; 9%
  tomorrow." and before what the estimate counts. Today's only: tomorrow's figure gets no sentence.
- **The percentage, its band, its scale and the level do not change.** Words in place of the percentage at spots
  that are not bathing waters were proposed and not taken: with the estimate out of the level, 57% of season
  spot-days at those spots would have shown a lower level, while the test that prompted this found E. coli there
  running higher than the estimate says.
- Usual is the middle third of the spot's own figures on May to September days of 2023 to 2026
  (`river_usual.py`, `data/processed/river_usual.v1.json`). It compares the estimate with itself. It is not a
  reading, a safety claim or a level, takes no colour, and uses none of "safe", "clean", "exceed" or "breach".
- No sentence out of season, at a lake (which has its own line), on a point clicked on the map, at a spot with no
  cut-points, or when the file is missing or is not the frozen one. The tile then reads as before.
- Plain weight, as the lake's line.
- Not done: the same word in the day-by-day table, a picked day's row, the organisers' page and the record; the
  test's sentence in the tile's corner fold.

### The same word in winter, built and switched off (24 November 2026)

Built on Ethan's word of 24 November 2026 ("Build it, switched off. Decide on switching it on when you can see
it."), from `docs/RIVER-WINTER-READ-2026-11.md`. Record: `docs/RIVER-WINTER-LINE-2026-11.md`. **Off unless the
repository variable `DIPCAST_RIVER_WINTER_LINE` is 1. Not decided: whether to switch it on.** **Decided 25 November
2026: switched on by Ethan, once the redesign's row read the word (set at 13:27 UTC; first forecast with it issued
13:34 UTC). The reversal below is now in force.**

- Switched on, it **reverses part of "The E. coli estimate out of season" (20 October 2026)**: from October to
  April the out-of-season tile at a river spot says "Today the estimate is higher than usual here for October to
  April." (or lower, or about usual), then one sentence on what that rests on (`RIVER_USUAL_WINTER`,
  `RIVER_USUAL_WINTER_SAID`, `ecoliOffSaid` in `levels.js`). The reason: that rule kept the estimate out of view
  because it was untested out of season, and its order has since been tested on winter samples it never saw.
- What the 20 October rule keeps: the tile's figure still reads "Out of season"; no percentage, band or scale;
  the estimate is not part of the level; the organisers' page, the decision record, the shared picture and the
  day-by-day table do not change.
- Today's day only, from the river model without soil moisture, against the spot's own October to April days
  (`river_usual.winter_direction`, `data/processed/river_usual_winter.v1.json`). The method page gains one
  paragraph only while the switch is on (`build_site.with_river_winter`).
- Switched off, which is now: the page's words are as before, and no day carries the field.

### The same word on the next four days, built and switched off (14 December 2026)

From the single read of `docs/RIVER-WINTER-DAYS-STATEMENT-2026-12.md` (14 December 2026): the figure the winter word
is made from, given the rain and spills a 06:00 build held one to four days before, still put a point's winter days in
order at every lead from 1 to 4 (month removed 0.605 at lead 1 to 0.535 at lead 4; bar 0.15). Development evidence: 9
river monitoring points, 2 winters, none a swim spot. **Off unless the repository variable
`DIPCAST_RIVER_WINTER_DAYS` is 1, and it does nothing unless `DIPCAST_RIVER_WINTER_LINE` is 1 too. Not decided:
whether to switch it on (Ethan).** Rollback: delete the variable.

- **Reversing, only when switched on:** "Today's day only" in "The same word in winter, built and switched off"
  (24 November 2026), for days 1 to 4. The reason for that rule was that the winter read scored the day's measured
  rain; the forecast's rain has now been scored at each of those days ahead. Day 5 and later keep no word: lead 5
  was not tested (`config.RIVER_WINTER_DAYS_AHEAD`).
- **Already decided** (24 November 2026 and 20 October 2026): no figure, no percentage, no band, no colour; the
  level is unchanged; the word comes from the river model without soil moisture against the spot's own October to
  April days; the redesign's row reads the day shown, so a day carries only its own word.
- **Already decided** (left at `classic/`, 24 November 2026): the earlier page's tile reads today's day only, so it
  shows no word for a later day. It is not changed.
- **New:** a later day's sentence does not say "Today": "On this day the estimate is higher than usual here for
  October to April." (or lower, or about usual), then one sentence saying the order held with the forecast rain up to
  four days ahead (`RIVER_USUAL_WINTER_AHEAD`, `RIVER_USUAL_WINTER_AHEAD_SAID`, `riverUsualWinterSaid` in
  `levels.js`). The build marks such a day with `ecoli_usual_winter_lead`; today's sentences are unchanged.
- **New:** while both switches are on, the method page's winter paragraph says the word is on today and the next
  four days and links the second test (`RIVER_WINTER_METHOD_DAYS` in `build_site.py`).
- **New, not on any page:** every build logs the figure without soil moisture at every lead in `forecast_points`
  (`p_ecoli_plain`), switch or not, so this winter's river bathing-water samples can check the days ahead after April
  2027.

## Share at the top of a spot's page (17 November 2026)

A first-visit review on 17 November 2026 found "Share this spot" only at the foot of a phone page some eleven
screens long (Long Bridges measured 8,712 px). A second button now sits beside Save in the top row, opposite the
back link: the stroke set's share glyph and "Share", at Save's size and style. It shares the same link as the one at
the foot (`bindShare`): the share sheet on a phone, a copied link elsewhere, said under the row where Save says what
it did. Under 400 px wide it is the glyph alone and keeps its name for a screen reader. Measured at 320, 375 and
1024 px: the row keeps one line and nothing overflows. The button at the foot stays.

## The map never moves to where you are (decided earlier; restated 17 November 2026)

The map does not centre on a visitor's own location, and has no "near me" button. Its images are fetched from
OpenStreetMap, so asking for the ones around a visitor would tell OpenStreetMap roughly where they are. The
privacy page promises this of "Near me" on the list and "Use my location" on Plan a swim: "Neither choice moves
the map". The code says the same where Plan a swim draws its start (`offerOnMap` in `index.html`).

A first-visit review on 17 November 2026 proposed a "where I am" button on the map as new. It would reverse this
rule and make the privacy page's sentence false. Ethan's decision, 17 November 2026: keep the rule. "What is near
me" is answered by the list's Near me sort and by Plan a swim. Any later change needs the privacy page changed in
the same PR.

## A postcode is a place (17 November 2026)

Until 17 November 2026 a postcode typed in the search or on Plan a swim got "Postcodes do not work here yet". Now it
is a place, as a town is (`postcodePlace` in `plan.js`; `offerOnMap` and `planType` in `index.html`).

- **What is read.** A district ("LS29"), a sector ("LS29 9") or a whole postcode, in any case, with or without the
  space. A whole postcode is read as its sector. A sector missing from the file falls back to its district.
- **What is shown.** In the search: "Near LS29 9" with the spots within 10 miles, then "Plan a swim · from a
  postcode" and the map row, as under a town. A postcode far from every spot gets the same line a far town gets
  ("No listed spot within 20 miles. The nearest is ..."). On Plan a swim the field changes to the sector and the
  plan starts from it.
- **Named by the sector, never the whole postcode.** The plan's address and a shared link hold "LS29 9". A whole
  postcode can be a handful of houses, and a link is something people pass on.
- **The file.** `data/postcodes.json` (`scripts/make_postcodes.py`): 2,863 districts and 10,839 sectors of Great
  Britain from OS Open Names, each at the mean position of its postcodes to two decimal places, 298 kB (73 kB
  compressed). Fetched the first time a postcode is typed and looked up on the device, as places are.
- **Not found.** "No postcode found for “BT1 5GS”: type a town, a village or a river." Northern Ireland's
  postcodes are not in OS Open Names, and SwimSignal has no spot there.
- Checked in a local preview at 375 px and desktop width with LS29 9BZ, LA22, OX1 4, CF10 1AA, EH1, BT1 5GS and
  ZZ99. Not checked: 320 px, dark mode, a real phone's keyboard.

## The answer first on Accuracy, Research and For organisations (17 November 2026)

An outside design audit of 17 November 2026 (sections 9 to 11) found these three pages slow to reach their answer.
Order and wording only: no figure, anchor or tool changed.

- **Accuracy.** The lede is its first sentence. Under it, "Issued forecasts: live results" opens with one paragraph
  in the page's own numbers: how many spill forecasts for monitored overflows were scored, from and to which day, on
  how many days, the share of spills warned of and the share of warnings that came true, and that these describe
  monitored overflows, not whether the water at a spot is safe (`liveMeaning`). Then the two warning figures, the
  line by company, and the two simple rules in the verdicts' own words (`rulesLine`). The error read as a chance has
  its own h3 naming its reference ("against a flat forecast at this period's own rate", or "against each overflow's
  long-run rate" without one), over its figure. The held-out test, In short and the rest follow as before. The rest
  of the lede and its caveat paragraph follow the summary, word for word. Still four figures in ruled lists
  ("Accuracy page", above).
- **Research and data** opens "Explore satellite images, river maps and lab results." Each item keeps its status line.
- **For organisations** opens on two tasks, "Brief a session" (the organisers' page) and "Compare your venues" (its
  sites fold, which `#sites-maker` now opens), then one line: "It is a forecast, not a water test. It misses many
  spills, and your organisation makes the decision." "What it cannot do" follows at once, word for word with its
  build-time figures. Who the page is for moved under "Tools for planning a session". The worked example's briefing
  step no longer names `scripts/briefing.py`; the "Free today" box is unchanged.

## Saved and the journal, less in the way (17 November 2026)

An outside design audit of the live site (17 November 2026, section 7) found the Saved page and the journal opened on
setup words, not on what is saved. Six changes, nothing stored changes, and the privacy notice is untouched.

1. **A first look shows no "Since you last looked" tile.** It said there was nothing to compare yet, above the one
   spot just saved. The cards already say nothing on a first look ("Since you last looked", 4 October 2026), and a part
   that cannot be used yet is not shown (Compare, above). This changes the first-look line of "Saved as a starting
   page" (2 November 2026), which gave no reason for it.
2. **Where saved spots are kept is said once.** With nothing saved and one list, the lede ("Spots you save are kept in
   this browser.") went: the empty tile from #600 already says "Saved spots stay in this browser: nothing is sent to
   SwimSignal." With several lists the lede stays, since the tile does not say it then.
3. **One saved spot:** "Its page has why, and what it is like at the water: <name>." went. The card's name links to
   the page. "Going? Plan a swim here." stays.
4. **Cancel goes back to what opened the form.** On a phone's low day "Log a swim here" sits over the five days and
   the form opens under the spot's actions, about 6,000 px further down. Cancel moved focus to "Log a swim" there.
   Now it goes to the control pressed (`journalLogFrom`, `jnBackTo` in `journal.js`) and scrolls it to the middle of
   the screen. Saving still goes to "Log a swim", where "Logged in your swim journal" is said.
5. **The form: day, note and photos first,** then the optional time and minutes, then "Kept with the swim". The time
   is still filled in, so what is kept with a swim is unchanged. The notice about unsent answers sits over the buttons
   (`data-draft-note`, `draftTrack`), not over the first field. The reviews', visit notes' and illness forms keep it
   at the top. At 320 px the day, the note and Add photos fit on the screen under the heading.
6. **The copy is over the swims.** "Save a copy" and "Add swims from a copy" moved from under the list to under the
   journal's first line, with one more sentence: "Clearing this browser's data deletes the journal, so a copy is its
   backup." Delete all stays at the foot, in its own row.

**Not built, and why:** the audit's map of visited places, monthly photo strip and moving Water-wise behind an opt-in.
The passport beside the journal is a decision of PR #458; a map and a strip are new features, not friction.

**Checked:** `tests/site_saved_friction.test.cjs`; `tests/browser_smoke.mjs` (one spot, empty, and the form opened
and cancelled at 375 and 1,440 px, which fail on the code before this change); a local build on the live forecast of
17 November 2026 at 390 and 320 px, by pointer and by keyboard (Enter on "Log a swim here", Enter on Cancel). Not
checked: Safari, a screen reader, a real phone.

## Four states that misled (17 November 2026)

An outside design audit of the live site (17 November 2026, sections 2, 4 and 5) found four states that said
something the page did not mean. Presentation only: no level, forecast or alert changes.

- **A picked day's sentence over the five days.** Saturday picked at Henley still read "4 upstream overflows are
  discharging now: moderate risk from them right now. About 14 of the 49 overflows upstream are expected to spill
  today", over Saturday's answer. The sentence was drawn once with the tile and a picked day never drew it again.
  Now a day other than today gets its own ("About 3 of the 49 overflows upstream are expected to spill on Saturday.",
  `pickedSentence`). Today's view is unchanged. The live status keeps its line under the rows, with the poll's time
  (`liveRow`, "The live status before the level" above). This completes "One date on a spot's page" (22 October).
- **"Plan a swim here" for a paddler.** The link carries the activity this browser chose (`act=`, kept since 31
  October), so it opened Kayak/canoe under the words "Plan a swim here". The words now follow what the link opens:
  "Plan kayaking or canoeing here", "Plan paddleboarding here" (`planHereWords`, from `OUTING_ACT_WORDS`). A first
  visit and a swim keep "Plan a swim here". The other choice, a swim link that drops the chosen activity, would undo
  the 31 October rule that a paddler's next plan starts as paddling. Not changed here: Saved's one-spot line, "Going?
  Plan a swim here" (`savedOneNext`), which has the same fault.
- **A postcode with spots near it.** "LS29 9BZ" listed four spots under "No listed spot matches.". Where spots near
  the place are found, that line is hidden and their heading leads with the count: "4 spots near LS29 9 · within 10
  miles, nearest first" (`nearHead`, which replaced `nearSaid`). Towns take the same heading ("5 spots near
  Ambleside · the nearest of 6 within 10 miles"). The postcode is still named by its sector.
- **A day's words for a screen reader, where the rain runs' band shows.** "Saturday 21 November: moderate risk.
  Three Met Office rain forecasts give low risk." read as two answers. Now: "Saturday 21 November: forecast moderate
  risk. Range from three other Met Office rain runs: low risk." (`bandSaid`, `dayRows`).

**Checked:** a local preview built from the live data of 17 November 2026, headless Chrome at 390 and 320 px with the
clock at 21:00 that evening; `tests/site_honest_headlines`, `site_plan_here`, `site_postcode_said`, `site_town_search`,
`site_ensemble_band`. Not checked: a screen reader, Safari, a real phone.

## What to do under the level (18 November 2026)

An outside audit of the live site (17 November 2026) measured Wharfe at Cromwheel, Ilkley at 390 px: the level at
about 427 px, and "Avoid swimming here right now: choose a lower day or spot." at about 1,159 px, under the five days.
Ethan was shown three mock-ups and chose option A: the action under the level. The photo opening is unchanged (212 px
on a phone, "A spot's page: the place first").

- **The kind line** (`spotTop`): the water's name, the kind only where the name does not say it, then "Designated
  bathing water". "River Wharfe · Designated bathing water", not "River · Environment Agency designated bathing water ·
  River Wharfe"; "Lake · Windermere · 14.7 km² · Designated bathing water". Without a photo it now sits under the name
  too, drawn with `order` as with one; the page's own order, and a screen reader's, is unchanged.
- **The level, then one grey line**: the level's day and the issue time, "Today, Tuesday 17 November · Issued 19:40, 1 h
  ago" (`cardDay`). Tomorrow's date where tomorrow sets the headline; the picked day's on a picked day. The issue time
  drops its weekday where it is the same day. The build's copy has no age, as before.
- **The card** (`actCard`), at moderate risk or higher, or at a water rated poor:
  - the what-to-do line, word for word ("What to do", 4 October), its first sentence in bold;
  - why and when, from the answer's own words (`actWhy`: `sub` and `next`): "Recent sewage spills. Rated poor, so every
    day here is at least high risk." "Rated poor, so every day here is at least high risk" is the mock-up's; the rest is
    the page's. "Rated poor, advice against bathing" keeps its words;
  - a way on, only where one exists (`actGo`, `actPlan`): "Find another spot", Plan a swim from here on the day shown,
    where the plan's reach (20 miles unless changed) holds a listed spot at low or moderate risk that day, not rated poor
    and not under a notice restricting swimming, as "Lower risk nearby" chooses; and the first of the five days at low
    risk, or else at moderate, after the one shown ("Low risk on Saturday"), which opens that day. Neither: no button.
    At Ilkley on 17 November every listed spot within 20 miles was high or very high, so the card had no button;
  - today's official advice, where it was not checked (`eaAdviceLine`).
- **No card at low risk, or with no level.** A low level has no action to bring forward: its line is "Usual care", and a
  card over it would read as a warning. It keeps its place under the five days, as does a plain level's.
- **Said once.** With the card, what to do is not said again under the five days (`answerAfter`), and the advice is not
  in the line by the issue time.
- **An official notice** stays above the level, in its own block, as before. With one that restricts swimming, the
  card's line is "Follow the official advice above first." (`eaTodayAct`).
- **Today's advice, not checked**, everywhere the answer says it: "Today's official advice was not checked. Check
  Environment Agency advice", the link on the second sentence. It was "Today's EA advice not checked: open it before you
  swim" ("A tighter opening", 20 October). The share picture and the sites view keep their own short words.
- **Reverses:** "What to do" (4 October) kept the line "never a level's colour, a box or a bold lead", and "A tighter
  opening" (20 October) put it under the five days. Ethan chose option A knowing both. The card is in ink on white with
  a hairline, never a level's colour.
- **Contrast** of what is new: ink on the card 15.9:1, links 7.9:1, white on the button 7.9:1, the grey line on the paper
  5.7:1. No level colour is used under 30 px.

**Measured** in a local preview of the live data of 17 November 2026 (clock 21:00 that evening), the what-to-do line's
top, before and after, at 390 px: Ilkley 1,159 to 554; Linton Falls (high) 1,043 to 521; Devil's Bridge (moderate)
1,076 to 554; Henley with Saturday picked 1,073 to 532; Houghton Mill (no photo) 899 to 388; Wye at Hereford (no live
status) 1,050 to 640; Frensham Great Pond with a notice (its level raised in a copy of the data) 1,205 to 736; Ilkley
with the stale notice 1,333 to 727. Windermere at Millerground (low) has no card: 1,367 and 1,370.
`tests/site_act_card.test.cjs`. Not checked: a point clicked on the map in the browser (the card is tested in
`site_act_card`), Safari, a screen reader, a real phone.

## Tried and removed: the poster home page (19 to 20 November 2026)

A trial home page ran behind `?home=bold` for one day (PR #726). It showed the day's spots as five coloured bands, sized
by how many spots sat at each level, above the same search box, day strip and list. Ethan rejected it on 20 November:
"kind of the same but just massive color blocks for no reason at the top". The code is removed.

What it taught: a count of spots per level across the country answers a question no swimmer asks. Changing how the home
page looks, while it still does the same job with the same parts, does not read as a new page. Do not bring the bands
back as a restyle.

## A redesign kept as a preview (24 November 2026, for Ethan's review)

A working redesign of the swimmer's journey, in `src/dipcast/site/preview/` (`index.html`, `preview.css`, `model.js`,
`app.js`, and from later the same day `map.js` and `alerts.js`: "The map, alerts, Plan and Saved" below). Ethan asked for it to be published once checked ("get it live", 24 November 2026): the build copies it to
`preview/` beside the live pages (`build_site.write_preview`), marked `noindex`, in no sitemap and linked from no live
page, so it is reached only by its address, `https://swimsignal.co.uk/preview/`. The live pages are unchanged but for one
line in `sw.js`, which leaves `preview/` to the browser: the offline copy would otherwise hand a slow first visit the
app's home page in its place. `python3 scripts/preview_redesign.py` serves the same files locally on the live forecast at
`http://localhost:8797/preview/`. It loads the live `levels.js` and `eatoday.js`, so a level and an official notice read
the same in both. The build writes it one file, `preview/hero-photos.json`: each spot's opening photo by `guideHero`'s
rule (`src/dipcast/hero_photos.py`), so a list can show a photo beside each place without reading 133 files.
`tests/site_preview.test.cjs` and `tests/test_preview_site.py` hold the rules below.

**What prompted it.** Walked on a phone on 24 November 2026: the home page's first screen named no place; at Ilkley the
day rows began 728 px down and Saturday sat at 1,092 px; picking it changed a headline that was off the screen; "Find
another spot" opened Plan a swim, whose first option was 789 px down a 7,813 px page; the spot's page was
8,739 px and 1,971 words (the preview's: 5,761 px and 956 words, the day tabs 409 px down). Two layouts were built on that day's data and compared: A (photo, day tabs, one answer) and B (the week as a
table, nearby places as a grid of days, the photo a thumbnail). A was taken. B lost the photo and the action card,
which are what the live page does best. Two of B's parts were kept: the score for all five days, and places by river.

**Kept, as already decided here:** the two typefaces, six sizes, paper, slate bar, teal, four level colours, one 8 px
radius, hairlines and no shadows ("Decisions"); the photo from the header down with the back link and Save on it, one
quiet credit line, words down the left edge ("A spot's page: the place first", 11 November); the action in a white card
under the level, its first sentence bold ("What to do under the level", 18 November); an official notice in its own
block before the level, and the level said to be apart from it; "No monitored overflow found upstream" in teal, never
counted or listed as low; a level always with "risk"; plain overflow names; miles for a swimmer, km for the water;
"Lower risk nearby never offers a spot at high or very high risk" (11 November); the stale notice from 8 hours.

**New:**
- **The opening asks "Where do you swim?"** (the /next/ trial's question, PR #729): a search for a river, lake, town or
  postcode, "Places near me" in words, saved places, then the 13 areas under a photo of one of their places. An area's
  page lists its places by river, from the top of the river down where each place's `downstream` list links the next.
- **The five days are tabs over the answer**, each with the day, a mark in its level's colour and the level's word. On a
  phone they stay at the top of the screen for the whole page. The day shown is in the address (`?spot=<id>&day=<date>`),
  so a shared link opens on the day that was meant; a day that has passed falls back to today and says so.
- **One date for the whole page** ("One date on a spot's page", 22 October, taken further): the answer, the conditions,
  Behind the level, each overflow's chance of a spill, and Elsewhere all follow the tab.
- **Behind the level**: three things a level word runs together, on separate rows. The level and what set it; the
  sewage spill risk, modelled, as "27 of 100", with its own word, its four bands and the five days' scores; live
  readings upstream, as how many report and what the rest could hide. Then what is not counted.
- **Upstream is the river as a line**, drawn in the mark's own terms: this place is the ring, each monitored overflow a
  stop set off by the water between, the nearest first, all of them behind "Show all". One discharging is always drawn.
- **Elsewhere is on the place's page**, on the day shown: low risk first, then moderate where this place is high or
  very high ("lower than here"), then places with no daily level under their own heading, then official advice. The
  action card's button says how many and goes there.

**Reverses, for Ethan to accept or not:** the home page's count across all spots and its very high rows ("Today: the
home page", 11 November) are not in the preview; the five days are tabs, not Apple's rows ("Shape and surface"); the
live status sentence before the level (30 October) moved into Behind the level, except where no overflow reports,
which still leads the answer in bold; the E. coli estimate is a row, not a tile.

**Where the live site is better, and the preview does not replace it** (so it is a second way in, not the site): a
forecast for any river or lake tapped on the map; an outing with a backup, a time and a link to send; sharing a list and
finding a low-risk day across saved places; the swim journal and passport; swimmers' reviews and visit notes; the record
of how the forecast has done here; past spills by month; a page built without scripts, which is what a search engine and
a link preview read; the offline copy. The preview links to the live page for each. The map, alerts, Plan a swim and
Saved were on this list until they were added (below).

**Each area's photo** is one place's, picked by eye from the photos the guides hold (`AREA_PHOTO` in `app.js`): open
water in good light. The first build took each area's first landscape photo, and Cumbria's was the bow of a kayak.

**Its own storage, until the same evening:** saved places were first kept under `swimsignal.preview.places`, apart from
the live site's `dipcast.saved`. That is reversed below: the preview now keeps what the live site keeps, under the live
site's keys.

**Checked:** headless Chrome on the live issue of 24 November 2026 13:21 at 320, 390, 820 and 1,440 px; keyboard and
pointer in the in-app browser; Safari on an iPhone 17 simulator (iOS 27): the opening of Ilkley, a day picked by tap,
the tabs pinned while scrolling. Every control: an overflow's details, "Show all", the three distances, Save, Share
(the copied-link fallback), a search with no match, a postcode not in the file, a place that is not listed, a location
refused. Contrast: every text colour is 4.5:1 or more on each surface it sits on; the dashed ring for "no current
reading" is 3.5:1. The scripts use no syntax Safari before 16.4 refuses. Ilkley (rated poor), Dartington (very high), Bolton Abbey (moderate on Saturday), Linton
Falls (low), Frensham Great Pond (official advice), Janet's Foss (no daily forecast), Symonds Yat (no live reading),
Shrewsbury (no photo, Wales not counted), the forecast read nine hours late, and a link for a day that has passed. No
sideways scroll at 320 px on the four pages measured. Not checked: a real phone, a screen reader, an iPhone older
than the simulator's, dark mode (the site is light only), a location actually given to "Places near me".

### The map, alerts, Plan and Saved (24 November 2026, evening)

Ethan, told these four were why the preview could not stand in for the site: "lets add these to it and then get it
live". They are in the preview now, each made from the live site's own rules and data, not a second copy of them.
Pictures 9 to 14 in `docs/redesign-preview-2026-11/`.

- **The four places** (already decided: "Plan a swim", four places in a phone's bar at the bottom, each icon over its
  label). Today, Map, Plan, Saved: the bar at the bottom on a phone, links in the header from 960 px. `?view=map`,
  `?view=plan` and `?view=saved` are their addresses, so each can be linked and Back works.
- **One set of saved places** (reverses this section's "Its own storage"). `lists.js` reads and writes the lists under
  `dipcast.lists` and `dipcast.saved`, the live page's keys, so a place saved on one page is saved on the other, and a
  list made on the live site shows here. What the preview had kept under its own key is moved across once. Saved shows
  the list on the day picked, lets a place be taken off, and makes, renames and deletes lists. Sharing a list, Find a
  window and the journal stay on the live Saved page, which it links to.
- **Alerts are the live site's alerts** (new here; the words already decided). The same alert service, the same record
  in the browser (`dipcast.push`), the same body sent, so they are one setting. What is sent, to whom and how to take it
  back is the live tile's text word for word, and a test holds the two together. Nothing is asked of the browser, and
  the worker is not started, until "Turn on alerts" is pressed. On an iPhone alerts need the Home Screen app, which
  opens the live site and keeps its own saved places, so there the tile sends the reader to the live Saved page.
- **Plan a swim is the live plan's rules** (`plan.js`: `planSpots`, `betterDay`, `planAreas`), and its choices sit after
  the `#` in the live site's own form, so they reach no server and the same link opens on either page. The plan kept
  in the browser is the live site's (`dipcast.plan`); a plan opened from a link is shown and not kept until it is
  changed. **Reverses, in part:** the kinds of water are a menu beside the distance, not the list's chips ("Plan a
  swim": "the kinds of water as the list's chips"): as chips the two choices took four rows on a 375 px screen; as two menus
  they take one, and the first place begins 608 px down (measured; the live plan's first option: 789 px). An outing, with its backup,
  time and link to send, stays on the live plan, which the page links to on the same plan.
- **The map** (new). Every listed place as a dot in its level's colour on the day picked, ringed where there is an
  official notice, in the live map's colours and on the live map's tiles: the build writes the provider's address,
  credit and colour filter to `preview/map.json` (`build_site.preview_map`). A tap picks the nearest place within
  26 px, so a 16 px dot is not a 16 px target, and its row opens under the map; the key is under the map in words, not
  on it. The library is the live site's copy of Leaflet, asked for only when a map is opened. A forecast for any water
  tapped stays on the live map.
- **Upstream, "As a line" or "On a map"** (new). The map draws the water the forecast traced
  (`data/spot/<id>-trace.json`) and each monitored overflow with the line's own mark and words, so the two cannot
  disagree. On a touch screen one finger scrolls the page and two move the map, as on the live spot page.

**Still not a replacement for the home page.** What the list above ("Where the live site is better") names is still
only on the live pages. Two of them decided it on the evening of 24 November: the pages built without scripts are what
search engines index and what a shared link previews, and the offline copy is what works at the water's edge. Both are
answered for the preview in the next section; what a swap still needs is at its end.

**Checked, 24 November 2026, evening:** in-app browser at 375 and 1,280 px and headless Chrome at 375 and 1,440 px, on
the 13:21 issue: the map drawn and a place picked; Saved on Saturday with a place saved from its page, a list made,
renamed and deleted, a place removed; a plan from Ilkley typed and picked by Enter, its distance, waters and day
changed, a shared `from=here` link (asks, and leaves the kept plan alone); Ilkley's water upstream on a map. No page
error, and no sideways scroll at 320 px on Map, Saved or Plan. The alerts tile was walked with the browser and the alert service stood in for (on, the weekly note, off, a
refusal, the service not answering); viewing the page registered no worker. Safari on an iPhone 17 simulator (iOS 27): the map drawn in the live colours, a place
picked by tap, Saved with the iPhone's own alerts line. **Not checked:** turning alerts on for
real in any browser, a real phone, a screen reader, the CARTO tiles the live build uses (locally the map drew
OpenStreetMap's).

### A page for each place, written by the build (24 November 2026, night)

Ethan chose the home-page swap as the next work. This is the part of it that can be built and checked at `preview/`
without touching a live page. Marked: all new, none reversing a decision here.

- **A place has an address of its own**, `preview/spot/<id>/?day=<date>`, as a live spot page has. Every address the
  page writes is relative to where the pages are published, and every page carries a `<base>` there, so the same
  script would work at the site's root. A link from earlier in the day (`?spot=<id>`) opens the same place and the
  address in the bar becomes the new one.
- **The build writes each of those pages with its answer in the HTML** (`build_site.write_preview`,
  `scripts/prerender_preview.js`), as it does for the live spot pages: the preview's own `app.js` is run in Node on
  the build's data, as at the moment the forecast was issued, and what it draws is put in the page. The script then
  draws the same markup in the same place. 133 pages, 3.8 MB in all on the 13:21 issue of 24 November. The whole page
  is built, down to the overflows upstream and the places elsewhere. A live spot page has its top built.
- **Without scripts** a place's page reads in full. A note says when the forecast was issued and what scripts would
  add (the other days, the map, saved places), and the buttons only a script answers are hidden. The day tabs stay:
  they show the five levels.
- **Each place's `<head>` is the live spot page's** (`page_meta`): its title, description and share card. While it is
  a preview it keeps `noindex` and stays out of the sitemap. `preview_place_page(..., live=True)` gives the form a swap
  would publish (the site's own address as canonical, no `noindex`, the live page's structured data); a test holds it
  and the build does not ask for it.
- **The offline copy keeps a preview page once it has been opened** (`sw.js`), the network first as for the site's
  own pages. A preview page never opened before gets the preview's opening as its stand-in, never the app's home
  page, which is why the preview had been left to the browser. The preview's files are not among those every visitor
  stores at install, and the preview does not start the worker itself: only a browser that already has it (from the
  live site, or from turning alerts on) keeps these pages.
- **If the forecast cannot be read**, a built page keeps what it says and adds a line that it is the forecast as it
  was when the page was made.

**What a swap still needs, in the order I would do it.** None of it is built.
1. A switch in the build that publishes these pages at the site's root (`/`, `spot/<id>/`) in place of the app's, with
   `plan/` and `saved/` opening the redesign's Plan and Saved, so every address already shared keeps working.
2. Somewhere for the app to live on after that (`classic/`, say), because a forecast for any water tapped on the map,
   outings, the journal, reviews and visit notes exist only there. Each then needs a decision: port it, link to it,
   or let it go.
3. The worker to store the redesign's files at install, and the redesign to start the worker (with the existing
   "turn off the offline copy" choice honoured).
4. The page-view counter and the action counter, which the preview does not have.
5. Ethan's yes or no on the five reversals listed above. (Given 25 November 2026: "The five reversals, decided", below.)

**Checked, 24 November 2026, night:** every place page built from the 13:21 issue (133 of 133 with their answer).
Ilkley's page in headless Chrome with scripts off at 375 and 1,440 px, and with scripts on: the two differ in height
by the note alone, so nothing moves when the script draws. In the in-app browser on the built pages: a link opened on
Saturday, a day picked, a place opened from Elsewhere, Back. An old `?spot=` link. The skip link. No page error.
**Not checked:** the worker in a real browser (its rules are tested in Node with a stand-in cache, as the site's
others are), a link preview in a messaging app, a crawler.

### The switch: the redesign as the site (24 November 2026, night)

Ethan, the same evening: "lets get the redesign site live rn and then lets add these features once the redesign is
actually live". So the redesign takes the site's addresses now, and the app it replaces is kept whole at `classic/`
until each thing only it has is in the redesign. Marked: new, and it supersedes "What a swap still needs" above.

- **One build setting.** With the repository variable `DIPCAST_REDESIGN` set to `1`, the build writes the redesign at
  `/`, `spot/<id>/`, `plan/` and `saved/` (`build_site.write_redesign`) and the app at `classic/`,
  `classic/spot/<id>/`, `classic/plan/` and `classic/saved/` (`classic_page`). Unset, or any other value, and every
  page is as before, with the redesign at `preview/`. Deleting the variable puts the app back at the next build.
- **Checked that off changes nothing:** the site was built from `main` (9fc0c570) and from this change with the
  switch off, on the same forecast. All 1,851 pages outside `preview/` are the same but for the build's stamp. Four
  lines differ in the app's script, and they do the same thing while the app is at the root (next point).
- **The app has two roots** (`index.html`): `ROOT`, where its own pages are, and `SITE_ROOT`, where the site's files
  are. They are the same place unless the build writes `<html data-home="classic/">`. The app already read its page
  from the end of the address (`/spot/<id>/`, `/saved/`, `/plan/`), so nothing else in it had to change. The build
  rewrites the six links in its header and phone bar.
- **The redesign reads everything from the site's root too**, where each page's `<base>` points, and
  `<html data-home>` says where its own pages are under that: `preview/`, or nothing. Its files stay in `preview/`
  either way (the app has an `app.js` of its own at the root).
- **Addresses already in the world keep working.** A place, Plan a swim (`plan/#...`) and Saved open in the
  redesign. A list someone shared (`saved/#list=...`) and an outing someone sent (`plan/#...&spot=...`) are passed on
  to `classic/`, which can show them. `?map=1` opens the map. A `preview/` address opens the same page at the site's
  address. An alert's link is `spot/<id>/`, which is now the redesign's page.
- **As the site's own pages** they lose `noindex`, carry the app's page's title, description, share card and
  structured data, the Home Screen app's manifest, and the page-view counter, and they start the offline worker
  (unless the offline copy was turned off). The sitemap is unchanged: the same addresses.
- **The app at `classic/`** is out of search engines, names the redesign's page as its canonical one, and says at
  the top what it is, with a link to the new site.
- **Words.** As the site the redesign says nothing of a preview. It calls the app "the earlier version".

**Only at `classic/` until ported** (the order I would port them; the first is done, below): swimmers' reviews,
visit notes and illness reports on a place; the record of how the forecast has done there, past spills by month and
lab results; sharing a
list, Find a window and what changed since you last looked, on Saved; the swim journal and passport; a forecast for
any water tapped on the map; outings. The action counter is not in the redesign.

**Not right in this first cut, and known:** a few links inside the app at `classic/` are written without `ROOT`
(the journal's links to a place, a kept outing's list of pages) and open the redesign's page for that address; the
app's built pages point "All spots" at the redesign until its script has run.

**Checked, 24 November 2026, night,** on a local build of the whole site from the 18:59 forecast with the switch on:
the redesign at `/` (search, a place, a day, Saved, Plan, the map, the worker started); the app at `classic/` (home,
a place opened and reloaded, Saved, Plan, the list, the map with its 133 places; every file asked for from the
site's root); `plan/#...`, `saved/`, a shared list, a sent outing, `?map=1` and an old `preview/?spot=` link.
**Not checked:** the live tile provider and the counter on the redesign's pages at the root, alerts, the Home
Screen app, a search engine's or a messaging app's reading of the new pages.

### The five reversals, decided (25 November 2026)

Ethan's answer to the five reversals listed under "A redesign kept as a preview", given on 25 November 2026 after
seeing each before and after on the live site at phone width. All five stand, the first with one line put back.

1. **No count across all spots on the home page: accepted, with one line kept.** The tile answered "how is the
   country today", which is not what a swimmer asks. But the opening's five days showed only dates. Under them is now
   one line, "62 of the 133 places are at low risk today", for the day shown. Low is a row's own group, so a place
   under official advice, one with no monitored overflow found upstream and one with no forecast for the day are
   never counted. On 25 November the five days read 62, 75, 64, 42 and 37, the earlier page's own figures. The line
   is not drawn over a search or an area, whose rows say it.
2. **No very high rows on the home page: accepted.** The map shows them.
3. **The five days as tabs, not rows: accepted.** On a phone the tabs put all five levels on the first screen. The
   cost, known: a day's rain and air need a tap.
4. **The live-status sentence in "Behind the level": accepted.** The opening still leads with live status when it
   changes the answer.
5. **E. coli as a row, not a tile: accepted for now.** Out of season both say only "Out of season". To be looked at
   again in May 2027, when there is a figure to show.

### Ported: the research line on the home page (25 November 2026)

Proposal: `docs/RESEARCH-ON-THE-SITE-2026-11.md`, item 4. It was dropped when the redesign became the site and is not
among the five reversals above.

- **Already decided** ("After the review: near me, the record, the research, a shorter phone page", 12 November
  2026): one line after the list, how many candidate models are being scored beside the live forecast, without changing
  it, and the date the next test is read, from the scorecard's own file, with "What is being tested now" (the
  scorecard) and "Research Lab"; "Research: a model is tested before it changes a forecast." without the file. The rule
  and words are the earlier page's (`researchNow`, now also in `model.js`; a test holds the two together).
- **New:** its place, under the issue line at the foot of the opening's lists, at the meta size. The built page has the
  plain line, so the page is the same height when the count arrives. Only on the opening, not on Map, Plan or Saved.

**Checked:** headless Chrome at 375 and 1,440 px on the forecast of 25 November 2026, 13:34, with the live scorecard
file. `tests/site_preview_research_line.test.cjs`. **Not checked:** Safari, a screen reader.

### A gap the switch opened: "Saved spots, offline use and your data" (24 November 2026, night)

**Reversing nothing; restoring a thing the switch dropped.** The privacy notice tells a visitor that the offline
copy can be turned off, and "Don't count my visits" chosen, 'under "Saved spots, offline use and your data" at the
bottom of the home page'. The redesign had no such fold. From 19:53 UTC on 24 November, when it became the home
page, until this was published, the two controls were only at `classic/`, where the notice did not send anyone.
The counter still honoured a choice already made, Global Privacy Control and Do Not Track (`counter.js`), and the
worker was still not started in a browser that had turned it off. What was missing was the way to make the choice.

- **Already decided** (PECR, Schedule A1; the comments in `index.html` and `counter.js`): storage and a counter the
  site works without need clear information and a free, simple way to object. So where the redesign is the site
  it has the fold, by the notice's name, with the live page's words, keys and order of work: alerts off first,
  then the worker, then everything it stored, a kept outing included.
- **New:** it is on the foot of every redesign page and not the home page alone, since a place's page is where
  most visits land. It is not drawn at `/preview/`, where the home page is still the app's.
- **New:** the alerts card's "Turn it back on" opens this fold on the same page.
- The footer's sentence about what is still on the earlier version no longer lists the forecast for any river or
  lake, which the redesign has had since that port.

**Checked:** in a browser on a local build with the switch on (below, in the pull request). **Not checked:** the
counter's row on the live site, which needs the build's token.

### The winter word in the redesign's E. coli row (25 November 2026)

**The switch is still off** (`DIPCAST_RIVER_WINTER_LINE` is not set). **Not decided: whether to switch it on.** While
it is off no day carries `ecoli_usual_winter`, so the row reads as before.

- **Already decided** ("The same word in winter, built and switched off", #736): the words and their limits. Today's
  day only; no figure, no percentage, no band; the level is unchanged; the word comes from the river model without
  soil moisture. The sentences are `levels.js`'s own (`riverUsualWinter`, `RIVER_USUAL_WINTER_SAID`, as
  `ecoliOffSaid` puts them together for the earlier page's tile).
- **Already decided** ("The E. coli estimate out of season", 20 October 2026): switching it on reverses part of that
  rule, here as at `classic/`. What the rule keeps is kept: the row's value still reads "Out of season". (From 1
  December 2026 the value is the word itself: "Five reversals from the design review, decided".)
- **New:** the redesign's "E. coli estimate, experimental" row in "Behind the level" reads the word too. Where the day
  shown carries one, the row's line is the earlier page's two sentences. Otherwise it is the row's own sentence, as
  before. The row reads the day shown, so a later day never borrows today's word. Until now the word would have shown
  only at `classic/`.

### A rain word where no overflow is upstream (25 November 2026)

From `docs/RAIN-WORD-NO-OVERFLOW-2026-11.md` (rank 2 of the November shortlist): a rain-only word, frozen and read
once on the winter reserve at river monitoring points with no overflow upstream. Both conditions passed (0.504 raw,
0.415 with month means removed; bar 0.15). Ethan left the wording to this work ("Everything else is yours to
decide"); it is his to overrule.

- **New:** at a river spot with no monitored overflow found upstream, on today's day only, the answer's line under
  "No monitored overflow found upstream" gains one sentence: "More rain than usual here in the last two days." (or
  "About the usual rain here in the last two days.", "Less rain than usual here in the last two days."). Under the
  answer, after "Other risks apply", one sentence says what it rests on: river sampling points with no overflow
  upstream, past winter samples kept back for the test, weaker on summer samples, Environment Agency monitoring points on
  lowland rivers, not upland streams like this one and not swim spots, "This is not a level." (`RAIN_USUAL`, `RAIN_USUAL_SAID`, `rainUsual` in `levels.js`;
  `answer` in `preview/model.js`). Usual is the middle third of the spot's own 48-hour rain to midday, 2023 to 2026,
  October to April or May to September (`rain_usual.py`, `data/processed/rain_usual.v1.json`, frozen).
- **Already decided, kept** (3 and 11 October 2026, "Where the model has nothing to forecast"): the plain level and
  its words, the teal, "Other risks apply: algae, wildlife, runoff and bathers. Check the signs at the water.", no E.
  coli estimate at these spots, and the rain in the 48 hours to midday as a figure. The word sits beside that figure
  and does not replace it. It is a word about rain, not an estimate, so the "no E. coli estimate" rule stands.
- **Already decided, followed** ("higher or lower than usual here", #709, and its winter form, #736): a spot's own
  thirds, a word with no colour, no level and no figure, today only where the test was at lead 0, and none of
  "safe", "clean", "exceed" or "breach".
- **Reverses nothing.** The shortlist said this needed Ethan's wording decision against the 11 October rule; the
  rule's words all stay, and the decision was delegated.
- Not at a lake, a clicked point, a spot with any monitored overflow upstream, or on a later day. Not in the list
  rows, the five-day tabs, the shared picture, the planner, alerts or `classic/` (whose plain-level rain sentence is
  unchanged).

**Checked:** a local build in a scratch root with the redesign on, a spot page at 375 and 1,440 px (in the pull
request). **Not checked:** the live site, which needs the merge.

### A lake word where no overflow is upstream (27 November 2026)

From `docs/LAKE-ORDER-NO-OVERFLOW-2026-11.md` (rank 6 of the forecast map): bench read 1 passed for the order of
lake-range-v1's likely reading at lake bathing waters it has no own level for (0.289 against production's −0.015,
2012-22, unseen). Ethan said "Yes, lakes next" and left the rest to this work; it is his to overrule.

- **New:** at the Serpentine, the three Hampstead Heath ponds and Colwick (West Lake), on today's day only and May to
  September only, the answer's line under "No monitored overflow found upstream" gains one sentence: "Today E. coli is
  estimated higher than usual for this lake." (or "about usual", "lower than usual"). After "Other risks apply", one
  sentence says what it rests on: rain and the time of year, only its order tested, on past summer samples kept back,
  at this lake and six others with no overflow upstream, no figure, "This is not a level." (`LAKE_ORDER`,
  `LAKE_ORDER_SAID`, `lakeOrder` in `levels.js`; `answer` in `preview/model.js`). Usual is the spot's own thirds of
  2023-26 season days (`lake_order.py`, `data/processed/lake_order.v1.json`, frozen).
- **Reverses, at these 5 lakes only:** "no E. coli estimate at these spots" (3 and 11 October 2026, "Where the model
  has nothing to forecast"). That rule stood because nothing had tested an estimate there. Bench read 1 has, for
  order, so a word about order is shown; still no figure, and the level is unchanged.
- **Already decided, followed:** the rain word's place and form (25 November 2026, above): the plain level, its words,
  the teal and "Other risks apply" all stay; a spot's own thirds; no colour, level or figure; today only; none of
  "safe", "clean", "exceed" or "breach".
- **Changed from the lake proposal's rule** (twice or half usual, `LAKE-RANGE-DIRECTION-PROPOSAL-2026-11.md`), at
  these 5 only: it read "about usual" on 402 of 403 past sample days there, so the rivers' thirds are used. The 11 lakes
  with their own level keep it.
- Not at Cotswold Country Park or Henleaze Lake (isolated, no daily forecast), any other lake, a clicked point, a later
  day, the list rows, tabs, picture, planner, alerts or `classic/`.
- **Decided by Ethan, 27 November 2026:** Colwick stays in, though its seen-years samples ran the wrong way (higher
  over lower 0.49); his answer to "Keep Colwick in the lake word?" was "Keep Colwick".

**Checked:** the rule in `tests/site_preview.test.cjs` and `tests/test_lake_order.py`. **Not checked:** a word on the
live site, which cannot appear before 1 May 2027.

### Two page faults and the search title (30 November 2026)

From `docs/OPPORTUNITIES-2026-12.md`, items 5 and 6, listed there as needing no decision.

- **Already decided, restored: "From swimmers" with no review yet.** "Ported: reviews, notes on a visit and reports of
  illness" (24 November) says an empty list offers the forms. The redesign also added "Reviews and notes are not being
  taken just now" whenever no `.rv-tile` was drawn, so it sat under the "Know this spot?" tile (class `know`) at every
  place. The refusal now shows only when nothing was drawn, which is when the reviews list cannot be read or reviews
  are off (`preview/app.js`, `mountSwimmers`).
- **New: one sentence in the coverage page's opening.** "Many cards below also carry two lines of ours, "Past samples
  here by rain" and "Rain here in the 2 days to midday": past samples and today's rain, not a forecast and never a
  chance or a level, and not tested at lakes and rivers." It names the lines by the words the cards print
  (`rain_history.line`, `now_line`). It extends "The coverage page" (3 October) and reverses nothing; "never a chance
  or a level" is `docs/FORECAST-MAP-2026-11.md`, rank 1.
- **Already decided, restored: a place keeps its search title.** `spot_title` (#683, 13 November) gives the built page
  "Wharfe at Cromwheel, Ilkley: sewage spill risk for swimming · SwimSignal", or "swimming and sewage overflows" where
  the trace finds no overflow upstream. The redesign's script replaced it with "Wharfe at Cromwheel, Ilkley ·
  SwimSignal". It now writes the build's title (`model.js`, `placeTitle`); a test runs both rules on a river with
  overflows, one with none, an isolated lake and a Scottish trial spot. The other screens keep their short names.

### Thames stream warnings beside the river state (30 November 2026)

From `docs/THAMES-STREAM-WARNINGS-2026-11.md` (the shortlist's rank 4, option C; OPPORTUNITIES-2026-12 section 7).

- **New:** at the 11 listed Thames spots, the Environment Agency's stream board for the spot's lock reach (both
  reaches where it is beside a lock), in the Agency's own words, with the Agency's time and a link to its River Thames
  conditions page: "Thames stream warnings (Environment Agency), Marsh Lock to Hambleden Lock: “No stream warnings”.
  Updated Sun 29 Nov, 10:32. Not part of the pollution level." On the classic page it is a quiet line under the River
  level cell; on the redesign, a row of "The place" after River level. No colour and no level from it.
- **New:** a reading that failed, a reach the page did not list, or a page over 30 hours old says "reading unavailable"
  and "This does not mean there is no warning", never "No stream warnings". 30 h is the page's longest normal gap
  between daily updates (29.9 h since January 2025), as 8 h is for the forecast.
- **Already decided, followed:** a different hazard never sets or colours the level and, when in force, gets the
  answer's line that ends "A separate hazard, not part of the pollution level." ("River high and flood alerts", 3
  October 2026). On the classic page a warning joins that line; "none" and "unavailable" stay under the cell, as a
  failed flood check stays out of the answer (16 October 2026). On the redesign a warning stays in "The place", where
  it shows flood alerts; moving both into the answer is not done here.

### Welsh sample lists at every Welsh card (29 November 2026)

From `docs/WALES-SAMPLE-HISTORY-2026-11.md` (#784). The register's next step for sample histories.

- **Changed:** every Welsh card on the coverage page links its water's dated list on `samples.html`, as the Irish
  cards do (before: Hay-on-Wye and Llandeilo only). The list starts in 2012: NRW's older rows count faecal coliforms,
  and the page says so.
- **New:** NRW's "discounted" mark shown beside the 76 samples that carry it, with no reason given (NRW gives none).
  The 112 added waters' samples read "In-season sample", not "statutory".
- **Already decided, followed:** the sample list's layout and qualifiers (#691, 13 November).

### Scottish river spots on guidebook and press sources (28 November 2026, night)

From `docs/SCOTLAND-RIVER-SPOTS-2026-11.md` (#785). Ethan: "yes lets add more scottish river spots accept guidebooka
nd press", then "Yes, keep both" (Kelso and Carron).

- **New:** eight Scottish river spots in the trial (20 Scottish spots in all), each labelled trial like the first
  twelve. Source bar as England's of 10 November: a guidebook, a newspaper or broadcaster, or a public body or charity.
- **New:** a checked guide fact at the Cobby, Kelso, under "Getting in": Tay FM's 2021 report of a lifebelt campaign
  after a drowning in 2009, linked. The spot's notes keep only the swimming source, as the Scottish notes rule requires.
- **Already decided, followed:** the trial label and wording (Scotland trial, 1 November); tap-anywhere stays England
  only until February's Gate B read.

### The what-if view, Research Lab only, overflows unnamed (28 November 2026, night)

From `docs/WHATIF-LAB-PUBLISH-2026-11.md` (#787). Ethan took "Lab-only, overflows unnamed".

- **New:** `lab/workspace/whatif/`, linked only from section 5 of the catchment workspace (exhibit 4). Not on the Lab
  bar, the Lab front page, any swimmer page or the site header. Its opening keeps the label "The model's answer to a
  what-if, on days already past. Not a prediction of a real upgrade."
- **New:** overflows read "overflow A", "overflow B", ... in the model's weight order; no company name or id on the
  page or in its data (tested).
- **Already decided, followed:** the Lab's shell and manner (the Research Lab, 1 November 2026); overflows named one
  catchment at a time and never as a national list (19 November 2026) is not reversed: the what-if names none.

### Research Lab exhibit 8, lake tests (28 November 2026, night)

From `docs/LAB-LAKES-EXHIBIT-2026-11.md`. Ethan: "Yes, build them".

- **New:** `lab/lakes/`, "A lake the model has never seen": the order held at unknown lakes, a typical lake's level did
  not, each lake's own level did. Linked from every exhibit's bar, the front page, the Research page and the 12 tested
  lakes' "Explore the evidence".
- **Already decided, followed:** the Lab's shell, bar, pager and covers (the Research Lab, 1 November 2026).

### Today's rain lines: 10 km cap, English gaps, Scotland (28 November 2026, night)

From `docs/RAIN-LINES-MORE-2026-11.md`. Ethan: "Yes, build them".

- **Changed:** a neighbouring square farther than 10 km from the water gives no rain line (a card's own square still
  counts as "here"). Llanishen Reservoir's 17 km line goes.
- **New:** English beach cards the click-anywhere squares missed take today's rain from the directory cells; Scottish
  cards take today's rain with no comparison (no past samples are allowed there).
- **Already decided, followed:** the line's words (#764, #774).

### Past samples after rain at the 5 no-overflow lakes (28 November 2026, night)

From `docs/AFTER-RAIN-LAKES-2026-11.md`, rebuilding #703 (Ethan's choice of 15 November; "Yes, rebuild it", 28 November).

- **Already decided, followed:** the line itself and its figures (#703, 15 November): each lake's own 2023-26 samples
  split at 10 mm of rain in the 2 days before, with today's rain; past samples, not a forecast; in season only.
- **New:** where it sits, an "After rain" fact in "The place", and its words, which follow the beach cards' "by rain"
  lines. `classic/` is unchanged.
- #703's "Not done: a higher / lower than usual line" referred to the twice-or-half rule; the lake word (#767, own
  thirds) is shown there now, beside this line and the range (#771).

### Today's rain on Welsh, Northern Irish and Irish cards (28 November 2026, evening)

From `docs/DIRECTORY-RAIN-NOW-2026-11.md`. Ethan: "Yes, Wales inland".

- **New:** each card in Wales, Northern Ireland and the Republic with "Past samples here by rain" gains the English
  cards' today's-rain line (#764), from the cached forecast cells the build keeps for water temperature: "Rain here in
  the 2 days to midday on <date>: <mm> mm (forecast service, fetched <time>)", with the group it falls in; "at a point
  N km away" for a neighbouring square. No request.
- **Already decided, followed:** the line's words and groups (#764).
- The English rain word (#763) is not used here: it was tested at English rivers with no overflow upstream.

### The lake word where the range is withheld (28 November 2026, evening)

From `docs/LAKE-ORDER-OVERFLOW-LAKES-2026-11.md`. Ethan: "Yes, lake word".

- **New:** at Ullswater ×3, Bassenthwaite, Grasmere, Rydal Water and Elter Water (English lakes with overflows upstream
  whose average-lake range is withheld), today's "higher / about / lower than usual for this lake", in season, after
  the level's reasons, with its own note (`LAKE_ORDER_UP_SAID`): rain, spills upstream and the date; order tested at
  Windermere and Frensham; not tested here; no amount; not a level.
- **Already decided, followed:** the lake word's words and form (#767), own thirds, today only.
- Not at the 8 Scottish loch spots (no reason built), and not at lakes whose range is shown.

### No range on the average-lake basis (28 November 2026, later)

From `docs/LAKE-AVERAGE-BASIS-CHECK-2026-11.md` (plan pushed before the run; seen rows, development): treated as
unknown, sampled lakes held only 69% of their samples inside the average lake's 8-in-10 range, 41% at the worst; a
mixture of known lakes failed at Derwent Water (53%); another site on the same lake held 83%. Ethan: "Yes, check it".

- **Reverses, at 15 spots:** the average-lake range shown since #585 (Ullswater ×3, Bassenthwaite, Grasmere, Rydal,
  Elter, Loch Ness, Loch Lomond ×7). The row says "Not given here", with the reason (`LAKE_RANGE_WITHHELD`); `classic/`'s
  E. coli row says "Not shown here" with the same reason. The reason for the reversal: the range failed when checked.
- **Changed, at 2 spots:** Windermere Waterhead and Derwent Water Calfclose Bay show their lake's level, basis "this
  lake's sampled sites" (`lake_range.SAME_LAKE`), with its own sentence.
- **Unchanged:** the shadow table's rows, lake-range-v1, the 11 lakes, the 5 with own levels.

### Ported, and at 5 more lakes: the lake range as a row (28 November 2026)

From `docs/LAKE-RANGE-OWN-LEVELS-2026-11.md`, after bench read 2 passed (86.9% of 2012-22 samples inside the range at
the 7 lake bathing waters with no level, given their own). Ethan: "Yes, build it".

- **Ported:** the lake range (#585, #630) was only at `classic/` after the switch. The redesign's "Behind the level"
  gains "E. coli estimate at a lake, experimental" at every lake spot with a range: the likely reading as its value,
  the 8-in-10 range, the usual line where the lake has one, what it rests on by basis, "It does not set the level."
  Out of season "Out of season" and one line (`lakeRangeRow`, `LAKE_RANGE_BASIS`, `LAKE_RANGE_OFF` in `levels.js`;
  `ledger` in `preview/model.js`). No colour, band or level.
- **Already decided, followed:** E. coli as a row, "Out of season" out of season (the five reversals, item 5); the
  range's figures and the usual line (#585, #630).
- **Reverses, at the Serpentine, the three Hampstead ponds and Colwick only:** "no E. coli estimate at these spots"
  (3 and 11 October 2026). Bench read 2 tested a figure there on each lake's own level.
- **New:** the row's words; the "own level, tested here" basis; the average-lake basis now says samples fell outside
  the range both below (Windermere and Frensham, #584) and above (seven lakes, read 2's seen years), where `classic/`
  says only below. The lake word's note says "How far above or below usual is not tested, so the word gives no
  amount." in place of "Its size is not tested, so it gives no figure.", as a figure now sits beside it.
- `classic/` is unchanged.

**Checked:** `tests/site_preview.test.cjs`, a local preview at 375 and 320 px with ranges put on by hand. **Not
checked:** a live build's range at the 5.

### Ported: the spill map, "Where spill water may be" (24 November 2026, night)

The live page's spill map (`plume.js`, docs/PLUME-MAP-2026-10.md), which was only at `classic/` after the switch.

- **Already decided:** everything it shows and says. It is the live script, loaded unchanged: the official notice
  first, "A model estimate of where water from reported spills may be, not a measurement of pollution", the
  slider from 48 hours before the update to 48 after, the key, the words under the map, the two folds. The script,
  the map's library and the place's three files are asked for when its place on the page is within a screen of
  view, as on the live page.
- **New:** its place, after "Upstream" and before "Elsewhere today", with its heading as a section's on this page.
  It draws on the redesign's own map tiles. Kept through a redraw, so a day picked does not move the slider.
- For a listed place with a daily forecast. A place with no routes file (a lake) shows nothing, with no rule or gap.

**Checked:** in-app browser at 375 px on the live forecast: Ilkley's map with its two overflows, the slider moved
and its words following, a day picked with the slider and the map staying put; Wastwater has none. **Not checked:**
Play, which did not advance in the hidden browser pane (it runs on animation frames, which a hidden page does not
get); a place with a spill's water drawn (none was reported upstream of the places tried); 1,440 px by eye.

### Ported: reviews, notes on a visit and reports of illness (24 November 2026, night)

The redesign went live at 19:53 UTC on 24 November 2026 (`DIPCAST_REDESIGN=1`, #738), and Ethan said to port what
was only at `classic/`. This is the first. Marked: the words and rules are already decided ("Swimmer reviews",
"Visit notes"); the section and its look are new.

- **The live scripts, as they are.** `reviews.js`, `visits.js` and `illness.js` are loaded by the redesign and draw
  themselves into the place's page, in a section named "From swimmers" under "The place". What a swimmer is asked,
  told and sent is one set of code for both sites. `preview/host.js` gives those scripts the few names they expect
  of their page (`showRest`, `draftTrack`, `draftForget`, and the question before leaving a form half written), with
  the live page's own sentences; a test holds each sentence to the live page's.
- **This is how the rest can be ported.** The redesign reads from the site's root as the app does, so a live
  script's own requests work here unchanged. Each needs a place to draw into, named as the live page names it, and
  rules in `preview.css` for the classes it writes.
- **Kept when the page is drawn again.** The page redraws when a day is picked or the place's file arrives. What the
  three have drawn is one element, put back each time, so a form half written keeps its words and the cursor.
- **The look.** No tile: each is a block under a hairline, its name in the serif, the figure in the level's size but
  in ink, since a review is not a level. Every class the scripts write has a rule; a test lists them.
- **Not in a built page.** The list of reviews is read in the browser, as on the live page, so the section appears
  when the script runs. On 24 November the live list held no review and no note: the section then offers the two
  forms.

**Checked:** in-app browser at 375 px with a stand-in list (four reviews, one note) and a stand-in for the service:
the notes and reviews drawn, "Show all", the review form opened, a day picked with the form open (same form, words
and cursor kept), the question before leaving, a review sent and kept as this browser's own. With the live list
(empty): both forms offered. Headless Chrome at 375 and 1,440 px. **Not checked:** a review really sent, a photo
added, the illness tile (off on the live site), the report form.

### Ported: a place as a picture to share (25 November 2026)

The earlier version's "Share as a picture" (`index.html`, `shareImage`), which was only at `classic/`. Marked:

- **Already decided:** what the picture says and in what order. The wordmark and the host, the place's name, an
  official notice, the headline in its level's colour with why, the five days with the level, "risk" under it and the
  rain, "Pollution risk each day, and rain in the 48 h to midday.", "Forecast issued <day and time>. A pollution risk
  forecast, not a water test: check the signs at the water." and the place's address. Its layout and type sizes at
  1,080 px wide.
- **Already decided:** the official notice comes first, in the earlier picture's words (`shareNotice`). The short notes
  (overflows in Wales, the Scotland trial, today's EA advice not checked) keep the picture's own words (`levels.js`,
  `walesWords`; "What to do under the level", 18 November).
- **Already decided:** nothing leaves the device before the share sheet. Without one the picture is saved, and the
  three messages are the earlier page's, word for word.
- **New:** the button, "Share as a picture", beside "Plan a swim here" under the answer. Not on a point tapped on the
  map. What it says goes in the line under the place's name, as Save and Share do.
- **New:** the words come from this page's own answer for the day shown (`model.js`, `pictureOf` from `answer` and
  `dayTabs`), so the picture and the page cannot disagree. The day it is for is said above the headline, as on the page.
  The address is the place's page for that day.
- **Not carried:** the E. coli percentage under each day in the tested season (May to September). The picture gives the
  rain under each day all year.

**Checked:** the model's words against `answer` in tests, and the button in every page the build draws. **Not
checked:** the picture itself in a browser.

### Ported: the links for a group, the decision record, and telling Ethan (24 November 2026, night)

The redesign's place page had no way to the event page, the clubs' tools, the decision record or the feedback
form, and Saved had none to the sites view. All five are pages of their own that were never part of the app, so
this is five links, in the live page's words. Marked:

- **Already decided:** the two lines under a place's buttons ("Taking a group in the water here, or running an
  event?" and "Did the forecast change where or when you swam? Tell Ethan."), and the line under Share this list
  ("For a club or a centre: these spots on one page to print").
- **New:** where they sit. The two lines close "The place"; the sites view's line closes "Share this list".
- **New:** one decision record link, for the day shown ("a decision record for Thursday"). The live page has a
  link under each of the five days; the redesign shows one day at a time.
- Not on a point tapped on the map, which those pages cannot open.

**Checked:** in-app browser, Ilkley on Thursday: the four addresses, the record's with the day shown; all five
pages answer on the live site. **Not checked:** each page opened from the link on a phone.

### Ported: the record at a place (24 November 2026, night)

The second port from `classic/`. Marked: the words and the counts are already decided ("How the forecast has done
here", "Past spills upstream, by month"); the section is new.

- **"The record here"**, a section of a place's page under the three about the forecast, for a place where the
  forecast counts an overflow upstream. Two parts, both the live site's own scripts giving their markup:
  `spotscores.js` (how the forecast has done at the overflows upstream since live scoring began, from
  `data/spot_scores.json`) and `seasonal.js` (on how many days of each month a spill was reported upstream, from the
  place's own file, folded).
- **It does not follow the day picked**, and says so: it is history. What is drawn is kept when the page is drawn
  again, so the months stay open.
- **The look.** The months are grey bars with this month in ink. History takes no level's colour.
- **Still only at `classic/` from this group:** lab results an organisation sent (`measured.js`). No place has any on
  24 November 2026, and it needs the evidence script's ages, so it waits for the evidence timeline's port.

**Checked:** in-app browser at 375 px on the 13:21 issue and the live record file: Ilkley's counts (531
overflow-days, 16 with a spill; 27 of 70 forecasts for those spills reached the High risk line), its twelve months
with November marked, the fold kept open through a day picked; Wastwater, with no overflow upstream, has no such
section. Headless Chrome at 1,440 px. **Not checked:** a place whose entry in the record file is missing.

### Ported: Explore the evidence, the foot's links and where the places stop (25 November 2026)

Ethan, 25 November 2026: the redesign had no link to the Lab, to Research and data or to the coverage page. Proposal:
`docs/RESEARCH-ON-THE-SITE-2026-11.md`, items 1, 6 and 7. Marked:

- **Already decided** ("The Research Lab, and its manner on the rest of the site", Places, 1 November 2026): "Explore
  the evidence" on a place's page, the exhibits that hold that place's record, each opened on it, from the keys in its
  own file (`lab`, `build_site.attach_lab_links`), in the earlier tile's words and covers (`labHtml` in `app.js`). A
  place no exhibit holds is told so. A point tapped on the map has none. The routes are drawn as page.css draws them
  (`.labx .routes` in `preview.css`): the cover in an ink hairline, "Exhibit n" in the monospaced face, the name in
  the serif, one line, between hairlines, two columns from 620 px.
- **Already decided** ("One foot, one opening", 12 November 2026): the foot's links are `build_site.FOOT_LINKS`, less
  Data credits, as on the earlier app's foot, since the foot's own fold gives the credits
  (`tests/test_preview_research_links.py`). It had four links of its own. The redesign's first sentence, "Saved spots,
  offline use and your data" and the credits fold are unchanged.
- **Already decided** ("One product in the bar", 6 November 2026): no Lab link in the header.
- **New:** "Explore the evidence" is last before the foot, after From swimmers. Its id is `lab-exhibits`: `evidence`
  is the record's "What the level rests on" (`evidence.js`). Its last line adds Research and data and the coverage page.
- **New:** one line under the opening's areas, and under a search that found nothing: "Beaches, and waters in Wales,
  Scotland and Ireland that are not listed here: their official sources and past samples", linked to `coverage.html`
  (`COVERAGE_LINE`). "Not listed here", not "not forecast": the Scotland trial lists some Scottish places.

**Checked:** headless Chrome at 375 and 1,440 px on the forecast of 25 November 2026, 13:34, through
`scripts/preview_redesign.py`: Windermere, Lakeside YMCA (all four exhibits), Wastwater (none), the opening's line, a
search. No sideways scroll. The site is light only, so a dark preference changes nothing (captured, the same).
`tests/site_preview_lab.test.cjs`. **Not checked:** Safari, a screen reader, the built pages on the live host.

### Ported: Saved's extras (24 November 2026, night)

The third port from `classic/`. Marked: the rules and words are already decided ("Saved as a starting page", the
lists, Find a window); their place in the redesign's Saved is new.

- **Since you last looked** (`since.js`): one sentence over the places and a line under each place that changed,
  only while today is shown, and nothing over them on a first look. The note of what a place showed is the live
  site's own (`dipcast.seen`), so the two sites share one. It is written when a saved place's level is on screen
  with today picked: on Saved and on the place's own page.
- **Find a window** (`findwindow.js`): the live section, for two saved places or more, its links to the redesign's
  addresses.
- **Share this list**, and **a list someone shared**: the live link's own form (`saved/#list=...&spots=...`) and
  words. A shared list is shown, not kept, with one thing to do, "Add to my lists"; one already held says so. It
  was passed on to `classic/` until this port; an outing someone sent still is.
- **Still only at `classic/` on Saved:** the swim journal and passport, comparing places day by day, moving a place
  between lists, and pasting a list's link.

**Checked:** in-app browser at 375 px, with three places saved and a note written a day earlier that Linton Falls
was at high risk: the sentence names it, its row says "Was high risk when you looked on Monday at 18:19; now low
risk", and the notes are rewritten for the forecast on screen. Find a window's three rows. The link copied. A shared
list of three, one not in the forecast: shown with two, added, then said to be held already, with "Show it".
**Not checked:** a phone's own share sheet, 1,440 px by eye.

### Ported: a place moved between lists, and a list opened from a pasted link (24 November 2026, night)

Both were in the live page's "Your lists" fold and only at `classic/` after the switch. Marked:

- **Already decided** (the phone audit of 25 October 2026): the Home Screen app on an iPhone has no address bar
  and keeps its lists apart from Safari's, so a list's link is pasted into the page. Only a link to a Saved page
  of this site that holds a list is taken (`lists.js`, `pastedList`), and it opens as a shared list, read only,
  with its own "Add to my lists". Nothing is read from the clipboard.
- **Already decided:** a place can be moved or copied between lists (`moveToList`, `copyToList`), with the live
  page's words for what happened.
- **New:** where they sit. The redesign has no "Your lists" fold. Its list tools are a row of text buttons under
  the list, and these are two more: "Move or copy a place" (with two lists or more) and "Open a list from a
  link" (always, an empty Saved included, since that is where a new Home Screen app starts). Each opens a small
  form in the row's place. The move form stays up after a move, since sorting a list takes several.

**Checked:** in-app browser at 375 px on two lists: a move, a copy, "is in Club already", the four refusals of a
pasted link, a good link opening the shared list, and Back returning to Saved. **Not checked:** the Home Screen
app on an iPhone, where the paste matters most.

### Ported: compare your places (24 November 2026, night)

The live page's "Compare your spots", which was only at `classic/` after the switch. Marked:

- **Already decided** (experience.js, compareDays and compareRows; "Compare" in this document): up to three saved
  places side by side, a column each; the five days first, the day shown shaded; then the water today and what
  each level rests on and leaves out. Every cell says something. No column is called the best. It opens on the
  first three places of the list shown. On a phone the three selects fold once two are chosen (6 November 2026).
- **New:** it is a section of Saved, after "Find a window", and not a fold: the redesign's Saved has no folds
  around its sections. Drawn only with two places or more in the list shown.
- **Reversing, in one sentence:** the live table's note says a lower level "does not mean safe water". The redesign
  never uses that word (its test refuses it), so the note is its own: "A lower level is the forecast for sewage
  pollution, not a safety check".
- **Not carried:** the names pinned under the header while a phone reads the table down (the redesign's header is
  not fixed, so there is nothing to pin under), and "Plan here" in a column (outings are not ported yet).

**Checked:** in-app browser at 375 px and 1,280 px on four saved places: Ilkley, Wastwater (one cell for the five
days) and a second Wharfe place side by side; a third place removed and another chosen; the Access row filled in
when the places' own files arrived; the table scrolls sideways inside itself at 375 px with three columns and the
page does not. **Not checked:** a screen reader's reading of the table.

### Ported: the swim journal and the passport (24 November 2026, night)

The fourth port from `classic/`. Marked: the journal's rules and words are already decided ("The swim journal", the
passport); where they sit in the redesign is new.

- **"Your swims" on a place's page**: one button, "Log a swim", whose form opens under it and keeps what the
  forecast showed. The live script (`journal.js`) binds the button and draws the form.
- **On Saved**: the journal, then the passport made from it (`passport.js`), each drawn and redrawn by its own
  script. A swim just logged links to the journal there.
- **One journal for both sites**: the live site's own key (`dipcast.swims`) and its photo store. Nothing in it is
  sent anywhere; a test checks the script makes no request.
- **Kept when the page is drawn again**, as the reviews are, so a form half written keeps its words.

**Checked:** in-app browser at 375 px: a swim logged at Linton Falls (the form, "Kept with the swim: Low risk in
the forecast issued Tue 24 Nov, 13:21", a day picked with the form open, the swim stored), the link to the journal,
the journal's one entry and the passport's first badge on Saved, the entry's link back to the place.
**Not checked:** a photo added, a copy saved and added back, the passport's lesson, 1,440 px by eye.

### Ported: a forecast for any river or lake on the map (24 November 2026, night)

The fifth port from `classic/`. Marked: the arithmetic and its words are already decided ("Click anywhere"); how the
redesign shows a point is new, and one thing differs from the live page on purpose (the address).

- **A tap on the map that is on no listed place** is read as a river or lake to forecast. `anypoint.js` is loaded as
  it is and its own arithmetic is called (`AnyPoint.point`), from the same files under `data/anypoint/`. Its page
  wiring is for the live page's map and does not run here.
- **Further out than the live map's own zoom** a tap zooms in and the line under the map asks for another, as the live
  map does. A tap outside Britain and Ireland is said to be.
- **A point is drawn as a place is**, by the same page: its name, "Unlisted point: not hand-checked", the five days,
  the answer, Behind the level, the overflows upstream as a line, and the places elsewhere. It has no Save, no
  journal, no reviews and no record, and a section "This point" says what it lacks beside a listed place, with the
  live page's "Request this as a spot".
- **A point with no forecast** (outside England, off the network, an isolated lake) says why in the live script's own
  words, gives the official source for where it is, and lists the places near it.
- **The address differs from the live page's, on purpose.** The live page keeps a point out of the address
  altogether. Here it is after the `#` (`#point=<lat>,<lon>`), which a browser never sends to a server, so a point
  can be reloaded, kept or sent and where someone tapped still reaches nobody. A point in the query is not read.

**Checked:** in-app browser at 375 px against the live point files: a point on the Wharfe above Ilkley (five days,
ten overflows upstream, Saturday picked), Windermere's north basin (a lake, three overflows), a point in Wales
("England only", with the official sources), a point in the sea (no forecast), a far tap (zooms in and asks again),
a near tap (the point's page), and Map back from it. **Not checked:** 1,440 px by eye, a point in Scotland during
the trial, a link to a point opened on another device.

### Ported: what the level rests on, lab results and the evidence timeline (24 November 2026, night)

The sixth port from `classic/`. Marked: the content is already decided ("What the level rests on", the evidence
timeline, lab results an organisation sent); its place in "The record here" is new.

- **"The record here" is on every listed place's page.** Before this port it was on those with an overflow
  upstream. In order:
  what the level rests on (`evidence.js`: each item's age and whose it is, and the gaps), lab results an
  organisation sent (`measured.js`, where there are any), how the forecast has done here, past spills by month, and
  the evidence timeline (`timeline.js`), which reads its files when it is opened.
- **A point tapped on the map has no record**, as on the live page.

**Checked:** in-app browser at 375 px: Ilkley's five items (overflows upstream, rain here, the rating, algae at the
last check, the latest lab sample), its timeline of 82 dated items with "Show all", both folds kept open through a
day picked; Wastwater, with no overflow upstream, has the items, the months' note and the timeline, and no forecast
score. **Not checked:** a place with a lab result from an organisation (none exists on 24 November), 1,440 px by eye.


### Ported: your outing, on Plan a swim (25 November 2026)

The last feature that kept `classic/` necessary. The outing is `outing.js`, loaded as it is with `outingwatch.js`,
`spotdate.js` and `guide.js`: the script draws its own tile and answers its own controls, and the page gives it the
names it expects (`app.js`, "What outing.js expects of its page"). Marked:

- **Already decided** ("Plan a swim", 3 October; "Your outing, back on Explore", 29 October; "How an outing's backup
  is joined to its spot", 30 October; "Conditions for your outing", 2 November): everything the tile holds and says.
  When, the spot, a backup, what for and where to meet, by fixed choices and never typed words; the two side by side
  with what each level rests on; what would change the plan; the conditions; the calendar file with no level in it;
  the link to send, with the forecast's issue time and each level when sent; alerts for its date, asked for by a
  button; an outing from a link shown and not kept until "Keep this outing"; "Clear outing".
- **Already decided** (17 November): "Plan a swim here" under a place's five days, its words following what the
  link opens. Here it is under the day's answer, since the redesign shows one day at a time.
- **Already decided:** "Plan here" in a comparison's column.
- **New:** its look. A card at the top of the plan's results, the one card on Plan, with the redesign's selects,
  type sizes and rules. A place's level keeps its colour and nothing else in the card is coloured.
- **New:** a sent outing (`plan/#...&spot=`) opens on these pages. Until now it was passed on to `classic/`.
- **New:** a place's address with the day after the `#` (`spot/<id>/#day=2026-11-28`, the live page's form, which
  a calendar file made before the switch carries) opens on that day. It opened on today.
- **Reversing nothing.** One difference in words: a column's "why" line is the redesign's own sentence for that
  place and day (`model.js`, `answer`), where the live tile used the planner's (`planWhy`). Both come from the
  same level and counts.

**Not carried, and said in every page's foot:**

- Keeping an outing for offline use (`outingpack.js`). The pack stores the files the worker lists for the app
  (`sw.js`, `SHELL`), which are not the redesign's scripts, so a pack kept here could open a page that cannot
  run. It needs the worker to list the redesign's files first: a change to `sw.js`, in a PR of its own.
- The day plan's options ("Plan the day here") and the plan as a picture (`dayplan.js`), and a place as a picture.
- The plan's rows do not change for a kayak or a board (the live list's launch and finish lines). The outing's own
  "What for", its finish and its stretch are here.
- `arrive.js` and `brief.js` are behind a query flag on the live page and stay there.

**Checked:** in-app browser at 375 px and 1,280 px. On the source: "Plan a swim here" at Ilkley starts an outing
and keeps it; a backup, a time and a meeting place change the address, the kept plan and the note of what each
place shows; the link to send carries `sent=`, `lv=` and `blv=`; that link opened beside another kept outing reads
"Outing shared with you", leaves the kept one alone through a change, and replaces it on "Keep this outing"; a
place's name opens the place with one step of history; a day picked drops the time; "Clear outing"; Plan with
nothing kept shows no tile; a kayak's outing from a link offers Ilkley's two finishes, and picking Greenholme
draws the finish and the 5.5 km stretch with its six overflows. On a local build of the whole site with the switch on: `plan/#...&spot=...&sent=...`
opens here, its link to send is `plan/#...`, its calendar file's place is `spot/<id>/#day=...`, and that address
opens Thursday. **Not checked:** alerts for a date turned on (the test browser blocks notifications, and I will not
send a test subscription to the alert service); a real phone; Safari.

### What each figure was tested on (25 November 2026)

Folded under its heading from 1 December 2026 ("Five reversals from the design review, decided"). Ethan, 25 November 2026: results lived in documents a
swimmer never sees. Proposal:
`docs/RESEARCH-ON-THE-SITE-2026-11.md`, items 2, 3, 9 and 10. All new; none reverses a decision here.

- **A section on a place's page**, "What each figure was tested on", after Behind the level, Upstream and Elsewhere
  and before The record here (`testedHtml` in `app.js`). One row for each figure the page shows for that place on the
  day shown (`figuresShown` in `model.js`): the sewage spill risk and each overflow's chance, how far spill water
  travels and each overflow's weight, the E. coli estimate (its percentage in season, its winter word today, or out of
  season), the water temperature estimate by its route. A reading (a sensor, a gauge, a sample, a rating) is a
  measurement and gets no row; one line says so.
- **A row:** the figure's name in the sans, 700, at the notes' size; under it, muted, the basis in the catalogue's
  fixed words ("Tested on data it never saw", "Development result, on data already seen", "Checked against samples:
  no gain shown", "Not tested"); then "Tested on:", the result, "Not known:" in ink, and the links. Between hairlines,
  68 characters wide; two rows to a line from 960 px. No pill, badge or colour: colour on the page means a level.
- **Named so, not "What this rests on"**: "What the level rests on" (4 October 2026) is the inputs-and-ages tile in The
  record here, and the two would read as one.
- **One file drives it**: the research catalogue's `figures` (version 1.1.0), written by the build to
  `data/research/figures.json` (`build_site.write_figures`), which the page reads with the forecast and the build's
  copy of each place's page holds (`prerender_preview.js`). The method page's section (`#tested`, `with_figures`) is
  the same rows for every kind of water. `tests/test_research_figures.py` holds every number in a row to the entries,
  models or quotes it names, so a row cannot drift from its record.
- **The wording rules, held by the data:** an untested row has no "Tested on" line (checked); a development result
  carries "Development result" (its basis); a gap is "Not known", never a negative; a row about a satellite index must
  say it is not a toxin measurement (checked); no row says safe, clean or accurate (checked).
- **A beach later:** a row with `"kinds": ["coast"]` and either a key drawn on a place's page or `shown_on` naming the
  page that shows it (a beach card on `coverage.html`).
- **Research and data** links the method page's section under "Tests and their results".

**Checked:** headless Chrome at 375 and 1,440 px on the forecast of 25 November 2026, 13:34: Wharfe at Cromwheel,
Ilkley today (four rows: the spill risk, travel, the winter word, the winter water estimate), Windermere at Lakeside
YMCA on Saturday (the spill risk and the lake row); the method page at both widths. No sideways scroll. **Not
checked:** Safari, a screen reader, a lake in season (May), the built site on the live host.

## Alerts on the redesign: a raised place's date alert, back to low risk, and email (1 December 2026)

`docs/OPPORTUNITIES-2026-12.md`, item 1, first PR. Marked: the words and rules are already decided ("The day it is
forecast low" and "Back to low risk, asked for", 11 November; email alerts in `push/README.md`). This ports them; none
is new and none reverses a decision.

**Found while porting.** Alerts for a date on a raised place's page have been on since 31 October (`DIPCAST_PUSH_DATES`)
and were only at `classic/` after the switch of 24 November. So since then a swimmer on the site could not ask to hear
about the low day ahead from a place's page. That is put back here, and it is the one change a visitor sees today.

- **Where:** a listed place at moderate risk or higher, under the answer, over "Plan a swim here", after a hairline,
  560 px wide at most. A point tapped on the map gets nothing, as on the earlier app (no page of its own).
- **What:** the earlier app's, from one copy. `clearDay`, `clearAlert` and the requests kept in this browser
  (`keptClears`, `withClear`, `sendClears`, `forgetClear`) moved from `index.html` to `lists.js`, which both designs
  load, so the button, the words and what is kept and sent cannot drift apart. The earlier app's behaviour is unchanged.
- **Whether alerts are on** comes from `outing.js`'s `outingPushState`, which the redesign already supplies for the
  outing. Nothing asks the browser for permission from a place's page.
- **"Go to alerts"** opens Saved at its Alerts section (`saved/#alerts`), with focus on the heading.
- **Back to low risk** shows only with `DIPCAST_PUSH_CLEARS` set (still off), in place of the date's button, as decided.
- **Email:** with `DIPCAST_EMAIL_URL` set (still off), Saved's Alerts gains the earlier app's form, word for word:
  "Or by email" under the push button after a hairline, or "Your email address" alone; the consent fold, "Email me
  alerts", the same request (the address, the saved places' ids, the bots' field) and nothing kept in this browser.
  Where push cannot be had, its line ends "Or have them by email." as the earlier app's does.
- **The privacy notice** names a switch's section after its date, as the counter, tips and map images do: "(email
  alerts)" with email on, "(back to low risk alerts)" with that switch on. Before this a reader would have found new
  sections under the old date.

**Checked:** a local build of the whole site from the forecast of 1 December 2026, 11:03, with the redesign on and
email turned on in a copy of the data, in the browser pane at 800 px: Burnsall (high today, low Friday) with alerts
off (the line to Saved) and with a stubbed subscription (the button, a press, the request body, "Alerts are on for
Friday 4 December here", focus on Stop); Saved opened at Alerts from the link; the email form's empty-field message
and a stubbed sign-up's request and reply. `tests/site_preview_alerts_port.test.cjs`, `tests/site_day_alert.test.cjs`,
`tests/test_email_alerts.py`. **Not checked:** a real subscription or notification, Safari, a phone, dark mode.

## The nearest at lower risk, where nothing within reach is (1 December 2026)

New. `docs/ALTERNATIVES-NEARBY-2026-12.md`: in November 2026, on its 08:00 issues, 325 of 1,348 raised place-days showed
no lower-risk place, and 231 of those had one within 40 miles. The line under the answer ended "See what is nearby",
which then listed nothing lower.

- **Where:** the answer's line "No listed place within 20 miles is at lower risk today" (`nextSteps`, `nearby-none`).
- **What:** after it, "The nearest at lower risk is <place>, 21 miles west, at moderate risk.", the place a link to its
  page on the same day. "Lower" is "Lower risk nearby"'s own rule (`elsewhere`: low, or moderate seen from high or very
  high; never high; not under advice restricting swimming), so "never offers a spot at high or very high risk" (11
  November) holds.
- **How far:** 40 miles, Elsewhere's widest chip (`FAR_MILES`). Beyond it, or where the reach has already widened to the
  nearest eight, the line stays as it was, with "See what is nearby".
- **Follows** the postcode search's "No listed spot within 20 miles. The nearest is ..." (17 November). Reverses nothing.

**Also fixed:** a place whose two files (its detail and its line upstream) both failed to load said "0 monitored storm
overflows within 60 km upstream: none discharging now", which reads as none upstream. It now says the list could not be
read, as it did when the line was empty.

**Checked:** a local build of the forecast of 1 Dec 2026, 11:03, in the browser pane: Wharfe at Wilderness Carpark
(very high today; nothing lower within 20 miles) names Bolton Abbey, 21 miles west, at moderate risk.
`tests/site_preview.test.cjs`. **Not checked:** a phone, Safari, dark mode.

## Polish from a design review (1 December 2026)

A review of the live site at 320, 390 and 1,440 px, light and dark, with a throttled phone for speed (issue of 1 Dec
2026, 11:32). Text contrast passed everywhere (lowest 5.61:1), nothing scrolled sideways and nothing shifted on load.
These are its fixes that needed no new decision.

- **Gutters below 960 px** (new). `.first` is `display: contents` on a phone, so "Plan a swim here", "Share as a
  picture" and the date-alert line touched the screen's left edge. They take the gutter.
- **44 px targets** (already decided, "What was kept on purpose"). `.textbtn` was 32 px tall ("Details", "Show all"),
  `.chip` 40 px ("As a line", the distance chips), the photo credits' summary 32 px. All 44 px now.
- **Focus never under the tab bar** (new). `scroll-padding-bottom: 72px` below 960 px; focused controls had landed
  under the 57 px bar.
- **The map in the site's dress** (already decided, Type, and the map's look). `leaflet.css` loads after the page's
  stylesheet and won at equal specificity: Helvetica Neue, Leaflet's blue links, 30 px zoom buttons on touch. Each
  rule now carries the map's own class too. At 1,440 px the map is fitted in quarter steps of zoom, as the earlier
  map's tile is (`snapMap`); at whole steps it showed Norway to France.
- **Photo credits look tappable** (already decided, Icons): the link colour and the folds' chevron, not grey text with
  the browser's triangle.
- **"Places near me" off the hills at under 360 px** (already decided, rule 3: no words on the picture without a tile
  under them). The words wrap to more lines there and the cover-scaled hills rose behind the link (2.2:1 to 3.2:1).
  Under 360 px the picture is drawn full width from the bottom, so the link sits on the pale water and the hills
  behind the search field.
- **The first picture asked for first** (new for the redesign; the earlier app's spot pages have done it since 12
  November, `with_hero_first`). The home page's head asks for the sky by width, and a place page with a photo for its
  photo, before the stylesheet's other requests and the 30 scripts (`with_first_picture` in `build_site.py`). The
  review measured LCP 2.84 s on the home page's sky and 3.19 s on a place's photo, both asked for late. The gain after
  this change was not measured; on the earlier app the same change took a spot page's phone LCP from 2.79 s to 2.63 s.

**For Ethan, not done here** (all three decided later that day: "Five reversals from the design review, decided"): the answer sits low on a phone place page (the level at 526 to 595 px of an 844 px
screen; the action button under the tab bar), which a shorter photo would fix but reverses "A spot's page: the place
first" (11 November); one header and tab bar for the redesign and the prose pages (two sets of labels, each decided
separately); the pinned day tabs keeping their level word.

**Checked:** a local build of the forecast of 1 Dec 2026, 11:32, in the browser pane at 320 and 390 px: the gutters,
the targets' heights, the map's font, the opening at 320 px; the head of the home page and 109 place pages.
`tests/test_preview_site.py`, the site's Node tests. **Not checked:** the LCP after the change, a real phone, Safari.

## Three rules the redesign dropped, put back (1 December 2026)

A review of the live place pages at 390 px (issue of 1 Dec 2026, 11:32) found three rules the earlier app keeps that
the redesign's own code never carried over. Marked: all three **already decided**; this restores them.

- **A high river, a flood alert or warning, or a Thames stream warning in force, in the answer** ("River high and
  flood alerts", 3 October 2026; the Thames line, 30 November). Under the action card, before the issue line, in ink,
  ending "A separate hazard, not part of the pollution level." The facts and words are `experience.js`'s, as the
  earlier app's `flowLine` (`flowHtml` in `app.js`). Until now the redesign showed them only in "The place": Derwent
  Water at Crow Park's "Flood warning / Keswick Campsite" sat at 7,490 px, its level at 526 px; now 599 px at 1,024 px
  wide. The 30 November entry's "moving both into the answer is not done here" is done here for a warning in force;
  "none" and "reading unavailable" stay in "The place".
- **No lower day before right now's spills have passed** (`backToLow` in `levels.js`, 5 November 2026). `lowerDay`
  now skips a day before `now.clears_at`'s UK date. On the forecast of 1 Dec 2026, 15 offers at 7 places changed,
  among them Plankey Mill's "Low risk here tomorrow" under "should have passed and died off by Thursday 00:39".
- **"Know this spot?" has its rules** (the earlier app's `.know-list`): each way to add something on its own line, a
  44 px target, its sentence muted under it. Without them "Say what it's like today" and "A note on the day" ran into
  one line.

**Checked:** a local build of the forecast of 1 Dec 2026, 11:32, in the browser pane (Derwent Water at Crow Park);
the 15 changed offers listed from the page's own `lowerDay` with and without the rule. `tests/site_preview.test.cjs`.
**Not checked:** a phone, Safari, dark mode.

## Counts that agree on a place's page (1 December 2026)

A review of the live pages (1 Dec 2026, 11:32 issue). Marked **new**; the counts' rules are unchanged.

- **The overflows the forecast counts.** Where some overflows upstream weigh too little here to count (`too_far`,
  19 places that day), the answer said "All 2 overflows upstream are expected to spill today" while Upstream listed 6
  and added "4 more overflows are upstream", counting them twice (Windermere at Lakeside YMCA). Now the answer says
  "Both overflows the forecast counts here are expected to spill today" (`spillingSaid`, its `some` case), and Upstream
  says of its own list "The forecast counts 2 of them. The other 4 are far enough upstream that their model weight here
  is too small to count." (`countedSaid`). Where the list does not add up to the two counts, the old sentence stays.
  "Both" replaces "All 2" everywhere.
- **No chance of a spill today beside "Discharging now".** An overflow spilling at the last poll showed "Chance of a
  spill today: 39%" (St Boswells, above Kelso). On today's view its chance is left out; the status says it. Later days
  keep their chances.
- **An area's places with no monitored overflow.** "London 5 places · 0 at low risk today", where 4 have no monitored
  overflow found upstream, now ends "· 4 with no monitored overflow upstream". They are still never counted as low
  ("Already decided", 25 November, reversal 1).
- **The 40% dated.** "Live, its chances run too high: 388 of 963 high warnings came true (40%)" sat beside the Accuracy
  page's running "48% of its warnings came true". It now says the figure is from the live check of 29 September to 23
  October 2026 (the research catalogue's `spill-risk` figure).

**Not changed, and worth a look:** at a lake a counted overflow can be expected to spill while the level stays low,
since the lake's dilution weighs it down ("Low risk" beside "Both overflows the forecast counts here are expected to
spill today" at Lakeside YMCA). That is the model's output, not a wording fault.

## The coverage and method pages agree with the site (1 December 2026)

Marked **new**: two prose pages said what the site no longer does. Words only.

- **Coverage page.** "SwimSignal forecasts listed rivers and lakes in England." while the home page lists Scottish
  places, and "SwimSignal has not validated a Scottish pollution forecast." Now: "...in England, and some Scottish rivers
  and lochs as a trial, not yet confirmed on live data." and "SwimSignal's Scottish places are a trial: checked on
  Scottish Water's past records, not yet confirmed on live data." (the trial's own words, `levels.js`, `trialWords`).
  No count is written in, so the page does not go stale as places are added.
- **Method page, the E. coli estimate.** "From October to April nothing tests it ... It is not shown on lakes." sat above
  the page's own winter paragraph (a tested order word) and lake paragraphs (a likely reading and a range). Now the
  chance itself is said to be untested in winter and marked experimental; the winter word and the lake figures are
  pointed to below.

## The map's "Near me" taken off again (1 December 2026)

**Already decided:** "The map never moves to where you are" (restated 17 November 2026, Ethan's decision to keep it).
The redesign's map had a "Near me" button over its corner, added with the map itself (commit 91a4377e) and not recorded
here. It centred the map on the visitor at zoom 10, so the tiles around them were fetched from the map's provider, and
the privacy page's "Neither choice moves the map" was false. The button and its handler are gone. A position already
given to the list's Near me still shows as a dot, which moves nothing. "What is near me" stays with the list's Near
me and Plan a swim. `tests/site_preview.test.cjs` holds the rule.

## Five reversals from the design review, decided (1 December 2026)

Ethan, 1 December 2026: "take all your recommendations on the design changes". The five below were left for him under
"Polish from a design review" and in that day's summary, because each reverses something decided here. All five are
**reversing**; the decision each one turns round is named, with the reason.

1. **A shorter photo on a phone place page.** Reverses part of "A spot's page: the place first" (11 November), which
   made the photo 212 px tall (216 px as built) and accepted the level at about 390 px. The tabs and the credit line
   added since pushed the level to 526 to 595 px at 390 x 844 (the review's figures), and the action button under the
   tab bar. Below 620 px the photo is now 140 px tall; 300 px from 620 px and beside the words from 960 px are
   unchanged. Measured on a local build at 390 x 844 (River Wharfe, Burnsall, the stale-forecast notice taken out): the
   level at 450 to 519 px, the first action button at 727 to 775 px, above the bar at 787 px. The back link and Save
   still sit on the photo.
2. **One header and one phone bar on every page.** Reverses the redesign's own header and bar (24 November) and the
   prose pages' header (6 November, "One product in the bar"), which had drifted apart: 52 px against 42 px on a phone
   and 64 px at 1,440; "Saved places" against "Saved"; four places in the bar against five. The one set:
   - From 960 px the header holds Map, Plan a swim, Saved places, Accuracy, About and For organisations (on a place,
     "Find a place" first). It is 52 px tall at every width, with the redesign's gutter.
   - Below 960 px the header is the mark alone and the bar at the foot holds Today, Map, Plan, Saved and More. More is
     Accuracy, About, For organisations and Feedback, as `build_site.MORE_LINKS` already had it. The prose pages' bar
     moved from 800 px to 960 px, so a tablet has the same bar on both.
   - The bar is drawn as the redesign drew it: 56 px, 22 px icons, muted labels, a hairline over it.
   - "Earlier version" leaves the redesign's header; the foot's sentence still links it.
   - `build_site.SITE_LINKS` and `MORE_LINKS` are the one list. The build puts `site_header` in place of the header a
     prose page wrote (`with_phone_nav`), keeping the link it marked as current, so a page's own header is only a
     fallback. `tests/test_site_nav.py` holds `app.js` to the same links, labels, heights and width.
   - The earlier version at `classic/` keeps its own header and bar.
3. **Pinned day tabs keep the level word.** Reverses the pinned state of "The five days as tabs" (25 November), which
   kept only a 4 px coloured bar. Under simulated red-green colour blindness moderate and high differ by ΔE 8.5. Pinned,
   a tab now shows the day, the bar and the word, and drops the date. The pinned strip is 70 px tall at 390 px. The review's
   "Pollution risk" caption over the tabs was not added.
4. **"What each figure was tested on" folded.** Reverses the open section of 25 November. Open, it made a place's page
   as long as the one the redesign replaced (Ilkley 9,440 px, about 1,900 words). It is a fold under its own heading, in
   the folds' chevron, as the record's are; Burnsall at 390 px is 1,472 px shorter with it shut. It stays as the visitor
   left it when the day changes, and an address ending `#tested` opens it. The method page's section is unchanged.
5. **The winter E. coli row's value is the word.** Reverses what "The winter word in the redesign's E. coli row" (25
   November) kept from 20 October: "Out of season" as the value. With the winter switch on, the value read "Out of
   season" over a sentence saying the estimate is higher than usual. Where today carries the word, the value is now
   "Higher than usual", "Lower than usual" or "About usual", in ink: the word is not a level, so it takes no level's
   colour. Its sentence is unchanged. Any other day out of season reads "Out of season", as before. The earlier
   version's tile, the organisers' page, the shared picture and the day-by-day table are unchanged.

**Checked:** a local build of the forecast of 1 Dec 2026, 13:11, in the browser pane at 375 x 812, 390 x 844, 960 and
1,280 px: the photo's and the level's positions, the pinned tabs, the fold shut, open and kept open across a day
change, the winter row at Burnsall, More opened and its Accuracy link followed, the prose header and bar on Accuracy and
About, no sideways scroll at 960 px. `tests/test_site_nav.py`, `tests/site_preview.test.cjs`, the site's Python page
tests. **Not checked:** a real phone, Safari's popover, a screen reader, the photo itself (the local build has no
photos).

## A page for each bathing water outside the forecast (4 December 2026)

From `docs/OPPORTUNITIES-2026-12.md`, item 3. Ethan's yes to its decision E8, 4 December.

- **New: `water/<id>/`**, one prose page for each row of the coverage page's five directories (`src/dipcast/water_pages.py`,
  template `src/dipcast/site/water.html`, written by `write_water_pages` in `scripts/build_site.py`). 906 pages on the
  snapshots of 4 December: England's coast and estuaries 426, Wales 114, Scotland 90, the Republic 243, Northern
  Ireland 33. The id is the source's own (`ukk1202-35700`, `sepa-344047`, `daera-30061`, the EPA's code). A row sat
  folded inside a page of over a megabyte and had no address, so a beach could not be linked, shared or found by its
  name.
- **In order:** the water's name; a dateline, "Bathing water in England · not forecast by SwimSignal"; one paragraph
  saying SwimSignal makes no forecast here and that nothing below is a forecast or a test of today's water; the
  official page as a link in a sentence (one of the Republic's "other monitored waters", which has no rating, is
  called a monitored water, not a bathing water); "On record for this water", the row's own lines, one a row under a hairline;
  "What these lines are", the notes the coverage page gives once above each list, kept to the ones this water's
  lines need; "More waters", back to the list and to Every spot; "Sources", the source's credit and licence.
- **The lines are the row's.** Each directory has a `card_lines` function that its row on the coverage page and the
  water's page both print, so the two cannot differ. The page adds no figure of its own. The refactor left the five
  lists byte-identical on the live snapshots before the row's link was added.
- **No level, no chance, no colour.** Extends "The coverage page" (3 October): "nothing on the page is coloured by a
  SwimSignal level". A test refuses SwimSignal's level words and level classes in every page's main. "EA: increased
  pollution risk" is the Environment Agency's own advice and stays in its words. The "by rain" lines keep "Not a
  forecast" and their tested-on note; at lakes and rivers the note says they were not tested, as on the coverage page.
- **Scotland** has the rating and the sentence sending the reader to SEPA's page, as its row does.
- **Wales** prints the snapshot's sample with its date. The coverage page asks Natural Resources Wales for current
  samples from the reader's browser; a water's page asks no one, so rule 8 is unchanged.
- **One script, on English pages with dated advice only:** official advice past its expiry is replaced by "This EA
  advice has expired; check the official profile", the coverage page's own two lines. A page can be read long after
  the build that wrote it. Every other water's page has no script.
- **In the head:** the title is the name and what the page holds ("Longniddry bathing water: rating"); the
  description gives the source's rating with its year where the row's first line has one, and ends "Not a forecast
  and not a water test."; a schema.org Place with the name, the official page and, where the source gives one, the
  position. The Place holds no rating and no level, as a spot's does not (`spot_structured_data`, 10 November).
- **Reached from** the row's last line on the coverage page, "This water's own page" (new; the row's name stays the
  link to the official page, as decided 3 October), and the sitemap. Not in the offline copy, not on the data page.
- **Kill rule, stated before the pages went live:** fewer than 50 visits to `water/` in July 2027 and the pages fold
  back into the coverage page.

**Checked:** all 906 pages written from the live snapshots of 4 Dec 2026, 13:57; Weston-super-Mare Uphill Slipway and
Longniddry in the browser pane at 320 px, Llanishen Reservoir at 375 px and Ballyallia Lake at 1,440 px (no sideways
scroll at any, measured; the text column 720 px at 1,440);
`tests/test_water_pages.py`. **Not checked:** a real phone, Safari, a screen reader, the expiry script against live
advice (none is issued in December), search engines' treatment of the pages.

## The search finds bathing waters outside the forecast (4 December 2026)

Follows "A page for each bathing water outside the forecast" (4 December). New; it extends the line "Beaches, and
waters in Wales, Scotland and Ireland that are not listed here" (25 November) and reverses nothing.

- **The fault.** A beach's name typed into the home page's search found nothing, or found the river places near a
  town of that name. About 61 readers came from one post in a surfing group in the week of 15 November and landed on
  a page that lists rivers and lakes.
- **Now** a search of three letters or more also lists the bathing waters outside the forecast whose name holds
  every word typed, six at most, a name that starts with what was typed first, then A to Z (`findWaters` in
  `preview/model.js`). Accents do not count. A postcode matches no name.
- **Near a town or a postcode.** A name search alone failed the commonest case: "bude" matches no water, because the
  beaches there are called Summerleaze and Crooklets. So for each town or postcode found, the four nearest waters
  within 15 miles in a straight line are listed too, eight rows at most, each with "1 mile north of Bude" after its
  country (`watersNear`). The positions ride in `water/index.json`: the site's own, or the sampling point's in
  England and Wales (`data/raw/bathing_water_points.json`).
- **Order.** The section sits under the forecast places near the town, unless a listed water is nearer the town than
  the nearest forecast place. Then it goes above them: Bude's beaches are under a mile away and its nearest forecast
  place is 24 miles inland.
- **How it is shown.** Under the places and towns that match, a section headed "Bathing waters SwimSignal does not
  forecast": each a plain link to its page (`water/<id>/`) with its country in the muted grey, a row under a hairline.
  One line under them: "No level for these. Each page shows what the official source publishes, with dates." No
  level word, no dot, no bar, no colour: these are not `placeRow` rows. A test holds that.
- **"Nothing found"** is said only when no place, no town and no bathing water matches.
- **The names** are `water/index.json`, written by `write_water_pages`: name, id and country for each page written,
  about 50 kB. It is read with the towns, the first time someone searches, and never at page load. If it cannot be
  read the towns still work. It is on SwimSignal's own site, so rule 8 is unchanged.
- The earlier version at `classic/` is unchanged.

## The map shows bathing waters outside the forecast (4 December 2026)

Follows "A page for each bathing water outside the forecast" and "The search finds bathing waters outside the
forecast" (both 4 December). New. It reverses nothing: "The map, alerts, Plan and Saved" keeps its dots, its 26 px
tap and its key in words, and the map still never moves to where you are.

- **The fault.** The map showed 141 rivers and lakes and an empty coast. A reader looking at Cornwall saw nothing
  within 20 miles of the sea, though the site holds a page for 906 bathing waters.
- **Now** each of those waters with a position is a small hollow ring, ink on paper, drawn under the places' dots
  (`PVMap.home`, `preview/map.js`). 4 px radius from zoom 8, 2.5 px further out, where full rings drew the coast as a
  black line. All of them on one canvas.
- **No level.** A ring is not a level dot: no fill from the level colours, and not the grey of "No level", which the
  key gives a meaning. The key says "Small ring: a bathing water SwimSignal does not forecast". A test holds it.
- **A tap.** A listed place within 26 px wins, as before. Otherwise the nearest ring within 20 px opens a card: the
  water's name as a link to its page, its country, and "not forecast by SwimSignal. Its page shows what the official
  source publishes, with dates." Otherwise the tap is a river or lake to forecast, as before.
- **Clustering stays rejected** ("The map's dots, the list's key and the folds"). The rings carry no level, so
  nothing is hidden by drawing them small.
- **The file.** `water/index.json` (60 kB with positions; the 50 kB above was before them) is read once the map is
  up, never at page load. Without it the map is as it was. It is SwimSignal's own file, so rule 8 is unchanged, and
  the tiles asked for are the same ones.

## Conditions gives the river level (4 December 2026)

Already decided for the earlier page ("The spot page on a desktop": water temperature, river level, rain, air) and
for Plan ("Conditions for your outing": level is one of six cells). The redesign's Conditions box left it out and
showed it only under The place, four sections down. Ported, not new. "No score and no overall verdict" stands.

- **The row.** "River level" (or "Lake level"): Low, Usual level, High or Very high, then ", rising", ", falling" or
  ", steady" where the gauge gives a six-hour change (5 cm either way is the line). Under it the reading and the
  gauge: "0.73 m at Cambridge Jesus Lock", with ", a different watercourse" where that is so.
- **Today only**, and only while the build marks the reading fresh. A gauge reading says nothing about Saturday.
- **Not part of the pollution level.** The box sits apart from the answer, and The place keeps its longer line, with
  the distance to the gauge and "Not part of the level."

## Bathing waters near you and near a place (4 December 2026)

Follows "The search finds bathing waters outside the forecast" (4 December). New; reverses nothing.

- **Places near me** lists, with the nearest forecast places, up to five bathing waters outside the forecast within
  15 miles of the reader, each a plain link with its country and "2 miles north of you". As in the search, the
  section goes above the forecast places only when one of the waters is the nearer.
- **A place's Elsewhere section** ends with "Bathing waters SwimSignal does not forecast": up to five within the
  miles chosen (10, 20 or 40), measured from the place or from the reader, as the rest of the section is. A reader
  of a river page near the coast is told the beaches exist.
- Both use the search's list: no level, no dot, no colour, and the line "No level for these. Each page shows what
  the official source publishes, with dates."
- `water/index.json` is asked for once, when a position or a place page first needs it, after the page is up. On a
  place page only the Elsewhere section is drawn again when it arrives.

## An area opens on the area, and a search above the keyboard (4 December 2026)

A review of the redesign on the forecast of 4 Dec 2026, 17:07, at 320, 390 and 1,440 px. Four changes, all **new**;
none reverses a decision.

- **A picked area opens on the area.** An area's page (`?area=Yorkshire`) kept the home page's opening: "Where do you
  swim?", the sentence, the search and "Places near me". At 390 x 844 the area's name began at 560 px and its first
  place at about 640 px, and the browser's title stayed "Where do you swim?". Now the opening is the slim one Saved
  and Plan have: "All areas" as the way back, the area's name as the page's `h1`, and its count under it, the same
  sentence as its card on the home page (`areaCount`, so the two cannot differ). The first place is at 347 px.
  The title is "Yorkshire · SwimSignal". The search is the header's "Find a place", as on a place's page. Under 360 px
  the area's opening has no picture: a long name wraps onto the hills (rule 3). "An area's page lists its places by
  river" (24 November) is unchanged.
- **A focused search field goes to the top of a phone's screen.** At 390 x 844 a search for "ilkley" put its first
  heading at about 426 px and its first place at about 470 px, where a phone's keyboard is. Below 620 px, when the
  home page's search or Plan's start field takes focus, the page scrolls so the field is 12 px from the top
  (measured). Where the results are shorter than the screen the page cannot scroll that far: for "ilkley" the field
  rests at 69 px, the heading at 291 px and the first place at 323 px.
- **The count of every place is not shown over a search.** "50 of the 141 places are at low risk today" was meant
  to be left out over a search (25 November), but typing redraws only the results, so it stayed. Typing now hides it
  and clearing the field shows it.
- **No day tabs on Saved with nothing saved.** Five days to pick, and nothing on the page that a day changes.

**Seen and left for Ethan** (each needs a decision or more than a quick fix):
- A place's page is long on a phone: Wharfe at Cromwheel is 8,824 px at 390 px. Upstream is 1,290 px and "The place"
  about 1,500 px. Folding either reverses what was decided open on 24 and 25 November.
- The home page's day tabs change only the count line and the areas' counts. On a first visit they are the largest
  control under the search and do the least. Decided 25 November (reversal 1), so left.
- An area card's caption runs to three lines on a phone ("29 places · 14 at low risk today · 9 with no monitored
  overflow upstream"). Decided 1 December, so left.
- At 1,440 px the home page's opening uses the left 560 px; the right half is sky.

**Checked:** `scripts/preview_redesign.py` on the forecast of 4 Dec 2026, 17:07, in the browser pane: Yorkshire at
390 and 1,440 px (today and Sunday; its first place at 347 px at 390 x 844), Cumbria and the Lake District at 320 px
(no sideways scroll, measured), the search field clicked and "ilkley" typed at 390 px, Saved with nothing saved. `tests/site_preview.test.cjs`,
`tests/site_preview_page_faults.test.cjs`. **Not checked:** a real phone or its keyboard, Safari, a screen reader,
the built (prerendered) pages, the prose pages (About, Accuracy and the rest were not part of this review).

## Ported: the overflows on the map (4 December 2026)

Already decided on the earlier app: every monitored overflow in view once the map is zoomed in, by tile, with a key
that "shows only while overflows are on the map" ("A grey map, then blue water"). The redesign's map had lost the
layer. Ported, with two changes that are new.

- **When.** From zoom 10, the tiles' own zoom (the earlier app began at 9). Only the tiles in view are read
  (`data/overflows/<x>-<y>.json`, a few kB each), never the 6 MB file.
- **The marks** are worked out by Upstream's `markOf`: discharging (a 7 px red dot), not discharging on a current
  reading, or no current reading (a dashed ring). A reading over six hours old is never drawn as not discharging.
- **New: a quiet overflow is a small solid grey dot**, not Upstream's white ring. Beside a bathing water's ink ring
  the white ring read as the same thing.
- **New: a tap within 16 px opens the overflow's words** (its plain name, its status in Upstream's words, its
  company). A listed place within 26 px and a bathing water within 20 px still win. The tap is not also read as a
  river or lake to forecast.
- **The key** "Sewage overflows" and a count ("42 monitored overflows in view, 0 discharging.") sit under the map
  only while any are drawn.
- Not a level and not part of one. The dots sit under the places and the bathing waters.

## The overflows discharging now, across the whole map (4 December 2026)

Follows "Ported: the overflows on the map" (4 December). New; reverses nothing.

- **The fault.** The overflow layer starts at zoom 10. The map opens on the whole country, so a reader saw no sign
  that it exists, or of where sewage was being discharged.
- **Now** the tiles' index (`data/overflows/index.json`) also lists the overflows discharging at the build's poll, by
  position to three decimal places, and how many have a live reading. Further out than zoom 10 the map draws each
  as a 7 px red dot with no words of its own, under the places and the bathing waters.
- **Only a current discharge counts:** status 1 on a feed that is not stale. One the feed last reported hours ago is
  left out here and still drawn, in Upstream's words, once zoomed in.
- **Under the map**, while further out: "Sewage overflows" with the one mark and "312 overflows discharging, of
  14,213 with a live reading, when the companies' feeds were read at 17:01. Zoom in for each one's name and
  status." The time is the build's poll, in UK time.
- Not a level. No tile is read until zoom 10, and the index grows by about 16 bytes a discharging overflow.

## The foot and the About page say the Scottish trial (4 December 2026)

Marked **new**; words only. It follows "The coverage and method pages agree with the site" (1 December).

The foot of 34 pages said "for river and lake swim spots in England", the About page opened the same way, and the
organisations page said "It covers rivers and lakes in England." The forecast of 4 December lists 141 places, 20 of
them in Scotland. Now:

- **The foot:** "...for river and lake swim spots in England, and some in Scotland as a trial, run by Ethan Buckley."
- **About, its opening:** "...in England, and some Scottish rivers and lochs as a trial, not yet confirmed on live
  data." The coverage page's own words.
- **For organisations, "What it cannot do":** "It covers rivers and lakes in England, and some in Scotland as a trial.
  Coasts are not forecast."

No count of Scottish places is written in, so the pages do not go stale. The pages' descriptions for search engines
still say England; they were left as they are.

**Checked:** `tests/test_answer_first_openings.py` and the page tests. **Not checked:** the built pages in a browser
(the change is one sentence in each).

- **The search descriptions say it too (4 December 2026, later).** Five descriptions a search engine or a share
  preview shows still said England alone: the home page's two, About's, For organisations' and Every spot's. Each now
  says "in England, and some in Scotland as a trial" (Every spot: "in England and on trial in Scotland"). The home
  page's is 182 characters, so a search engine may cut it after "trial". The sample page's description names
  England for the Environment Agency's samples, which is accurate, and is unchanged.

## More is marked on its own pages (4 December 2026)

Marked **new**. It extends "One header and one phone bar on every page" (1 December) and reverses nothing.

Below 960 px the header is the mark alone, so on Accuracy, About, For organisations and Feedback nothing said which
page this was: no item in the bar was marked. On those four pages More now carries the bar's mark for the current
place (the brand colour and the 3 px line, as the redesign's `.tabbar a[aria-current]`), and the page's own row in
More's list is in the brand colour with `aria-current="page"`. `build_site.phone_nav(r, current)` takes the page from
the header the page wrote, as `site_header` does. Feedback's own header gained a link marked current for this; the
build replaces that header, so nothing else shows it.

**Checked:** the About page written by `with_phone_nav` with the branch's `page.css`, in the browser pane at 390 px,
More opened. `tests/test_site_nav.py`. **Not checked:** the other three pages in a browser, Safari's popover, a screen
reader.

## A bathing water's page says what is nearby (4 December 2026)

Follows "A page for each bathing water outside the forecast" (4 December). New; reverses nothing.

- **The fault.** A beach's page ended at the official record and a link to the whole list. A reader who wanted
  somewhere SwimSignal does forecast, or the next beach along, had to go back and search.
- **Now** a Nearby section sits after "What these lines are": up to three places SwimSignal forecasts within 25
  miles, then up to five other bathing waters within 10 miles, nearest first, each a link with "5 miles north-east".
- **No level.** A level changes by the day and this page is written once a build, so a forecast place is given by
  name and distance only. Its own page has the level. A test holds it.
- A water with no position, or with nothing in reach, has no Nearby section. In a build from the live files 890 of
  906 pages have one.
- The distances are from the sampling point, in a straight line, in the home page's words (`miles_said`).

## A link opens the map on a named water (4 December 2026)

New. A bathing water's page (`water/<id>/`) starts its Nearby section with "See this water on the map". The link is
`?view=map#at=<lat>,<lon>`, and the map opens centred there at zoom 12, once.

- The map still never moves to where the reader is ("The map's 'Near me' taken off again", 1 December). This link
  carries the water's position, which the page already publishes, and nothing about the reader.
- The position sits after the `#`, so it is not sent to the server and is not in the page's address for the counts.
- A water with no known position has no link. A water with a position and nothing in reach has the link alone.
- The map draws nothing extra for the link: the water is the small ring in the middle, and a tap on it opens its card.

## A bathing water's page folds its long notes (4 December 2026)

Changes one line of "A page for each bathing water outside the forecast" (4 December): "What these lines are" printed
every note in view. Now the dated notes stay in view (when the lines were read, what could not be fetched, what a
sample is) and the long ones on how a kind of line is worked out go under one fold, `details.fold`, named for the
lines it covers: "How the past-sample, rain and overflow lines are worked out".

- Why: on Ainsdale at 375 px the notes ran to about three screens of small print between the water's lines and
  Nearby. The page is 3,004 px tall folded and 3,856 px open (measured).
- Every sentence is kept. This follows "A row says one sentence and folds the rest" and the fold's own rule: one name
  per fold, said in full.
- A page whose lines need no long note (Scotland's) has no fold.

**Checked:** Ainsdale at 375 px in the browser pane; `tests/test_water_pages.py`. **Not checked:** print (a closed
fold prints closed), a screen reader.

## Every lab sample at England's beaches, on the sample page (4 December 2026)

New data on a page already decided (`samples.html`, "Ported: what the level rests on, lab results and the evidence
timeline"). Nothing about the page's layout changes.

- **A fourth choice in "Where":** "England: coast and estuaries", after England's inland waters. 407 waters, 98,218 of
  the Environment Agency's statutory samples, May to September, 2012 to 2026. Its list is grouped by the council area the EA files each water under (Cornwall, Sefton), as
  Ireland's is by county.
- **The EA's rating and profile come first** for each water, then the counts, a chart a season and every sample, the
  order Wales and Ireland already have. "SwimSignal makes no forecast here."
- **One new line on each coastal card** on the coverage page, and so on each water's own page: "Every lab sample, 2012
  to 2026 (274)", after the "by rain" lines. It links to `samples.html#coast=<id>`. Extends "A page for each bathing
  water outside the forecast" (4 December): the line is the row's, printed by `coastal.card_lines`.
- **No level, no colour, no estimate**, as for Wales and Ireland. Dots over the line are filled; the line is the
  coastal "sufficient" line, 500.
- Intestinal enterococci are given for every year (added for 2012 to 2021 on 4 December, the file's 1.1.0).

**Checked:** Ainsdale at 375 px in the browser pane (15 season charts, 274 rows, no sideways scroll, measured);
`tests/test_sample_history.py`, `tests/site_samples.test.cjs`. **Not checked:** a real phone, a screen reader, the
picker with 361 coast names on iOS.

## A bathing water's page draws its recent samples (4 December 2026)

Changes one line of "A page for each bathing water outside the forecast" (4 December): "The page adds no figure of
its own". It now adds one drawing, of the source's own samples.

- **New:** "Samples, 2022 to 2026", after the water's lines and before "What these lines are". One panel a season,
  the last five seasons with a sample, May to September. 761 of the 906 pages have one: England's coast and
  estuaries, Wales and the Republic of Ireland, the three sets with a sample history. Scotland and Northern Ireland
  have none, so no figure.
- **The sample page's own marks, smaller** (`samples.js`, `samplesChart`): a scale from 10 to 10,000, a decade a step;
  the "sufficient" line dashed (500 coastal, 900 inland, none where the kind of water is not settled); a hollow dot
  for a count given only as a limit. Drawn at build time as SVG, so the page still has no script for it.
- **Brand ink only.** No level colour: a dot over the line is the same ink as one under it. A test refuses level words
  and level classes inside the figure.
- **The caption** says what a dot, a panel, the scale, the line and a hollow dot are, ends "Past samples, not today's
  water", and links to every sample on the sample page.
- No dot has a tooltip: the dates are one tap away on the sample page, and 100 titles would add about 6 kB a page.

**Checked:** Ainsdale at 375 px in the browser pane (100 dots, no sideways scroll, measured);
`tests/test_water_pages.py`. **Not checked:** a real phone, a screen reader, dark mode, a water whose lab counts from 1
(drawn at the foot of the scale, as 10).

## Northern Ireland's samples on the sample page and the water pages (4 December 2026)

New data on pages already decided, as "Every lab sample at England's beaches" above.

- **A fifth choice in "Where":** "Northern Ireland", 33 waters, 5,072 samples from DAERA's yearly results pages, 2017
  to 2026, grouped Coast, Inland. DAERA's profile comes first. No rating is printed there: the directory holds an
  indicator for the latest sample, not the yearly classification.
- **One new line on each Northern Irish card and water page:** "Every lab sample, 2017 to 2026 (174)", linking to
  `samples.html#ni=<id>`.
- **The water page's five-season chart** now draws for Northern Ireland too: 794 of the 906 pages have one. Scotland's
  90 have none, since no sample history is held for Scotland.
- A sample has a date and no time, and the table shows the date alone. 10 is DAERA's lowest value and is drawn as a
  filled dot at the foot of the scale, because DAERA gives no sign that it is a limit.

**Checked:** `tests/test_sample_history.py`, `tests/site_samples.test.cjs`, Ballycastle in the browser pane at 375 px.
**Not checked:** a real phone, a screen reader.

## The water page's chart draws enterococci too (4 December 2026)

**New.** A rating counts two bacteria, and a beach fails more often on intestinal enterococci than on E. coli. The
chart drew only E. coli.

- **A second chart under the first**, on the same seasons and the same scale, wherever the sample history gives an
  enterococci count. Each chart has its bacterium's name above it. Ainsdale: 6 of 100 samples over 500 E. coli, 7 of
  100 over 185 enterococci.
- **Its dashed line** is the "sufficient" standard's enterococci line: 185 at a coastal water, 330 at an inland one.
  At 185 the grey 100 line is left out, because the two labels would touch.
- **One caption for both.** A water with no enterococci count keeps the single chart and its old caption.
- Brand ink, no level colour, as before.

**Checked:** `tests/test_water_pages.py`, Ainsdale in the browser pane at 375 px.
**Not checked:** a real phone, a screen reader.

## Enterococci by rain, under the E. coli line (4 December 2026)

**New.** The "past samples here by rain" line counted E. coli alone.

- **One more line under it:** "Intestinal enterococci in the same samples: after rain, the middle of 75 read 27 (11
  over 185); after 2 dry days, the middle of 79 read under 10 (4 over 185). Per 100 ml. Not a forecast". 768 of the
  794 waters with a rain line have it. The line is 185 on the coast and 330 inland.
- **One more sentence in the folded note:** the pooled shares (English beaches: 10.0% over 185 after rain, 2.1% after
  2 dry days), and that the model test was on E. coli alone.
- **Already decided, followed:** past samples are said to be past samples, with "Not a forecast"; no level and no
  colour. The record is in `docs/INLAND-RAIN-HISTORY-2026-11.md`.

**Checked:** `tests/test_rain_history.py`, Ainsdale in the browser pane at 375 px.
**Not checked:** a real phone, a screen reader.

## The 2026 ratings, and each beach's earlier ones (4 December 2026)

**New data, one new line.** The Environment Agency and NRW have published 2026's ratings. Their services refuse
GitHub's runners, so the build reads dated copies in the repository, and those were from 3 October: every English and
Welsh bathing water still said "2025 rating".

- **Refreshed copies**, fetched 4 December: England's 426 coastal waters (`scripts/refresh_coastal_catalogue.py`, new),
  the 38 inland ones (`scripts/fetch_classifications.py`) and Wales's 114 (`scripts/fetch_wales.py`). 55 English beaches
  and 15 Welsh waters changed rating. Robin Hoods Bay and Cemaes are now Poor. Six inland waters have their first
  rating, four of them Poor.
- **One new line under an English or Welsh water's rating**, on its card and its own page: "Earlier ratings: Sufficient
  2023–2025, Good 2021–2022, Good 2015–2019. None for 2020". Years run together when the rating stayed the same.
  It starts at 2015, the first season rated under the present rules; the Agency marks earlier years as projected.
- **Already decided, followed:** the rating is the official body's word with its year, no level colour is added, and
  the card and the water's page print the same lines.
- The sample page's files carry the 2026 ratings too (Wales 1.1.1, England's coast 1.1.1; samples unchanged).

**Checked:** `tests/test_coastal.py`, `tests/test_sample_history.py`, Ainsdale in a local build.
**Not checked:** a real phone. Scotland, Ireland and Northern Ireland have no such line: their rating years are not
held here.

## A page for the year's ratings and what changed (4 December 2026)

**New.** `ratings.html`, "Bathing water ratings, 2026: what changed". The 2026 ratings came out and no page said which
waters had moved.

- **What it lists:** how many waters hold each rating in England (coast, and lakes and rivers) and Wales, this year
  with last year in brackets; every water rated Poor; every water rated lower, and higher, than the year before; the
  waters with no rating the year before. 577 waters, 37 Poor, 21 lower, 43 higher.
- **Each name is a link** to the water's own page (a forecast spot's page for an inland English water).
- **The ratings are the official bodies' own.** The page adds no level, no colour and no verdict. It says a rating
  describes past seasons and is not a forecast. The counts and the year-on-year comparison are SwimSignal's, and the
  sources line says so.
- **Where it is linked:** each English and Welsh water's page, under "More waters"; the coverage page's England
  section, after "A four-season rating is not today's water test"; and the sitemap. Not in the footer or the app's
  foot.
- **Not on it:** Scotland, the Republic of Ireland and Northern Ireland, whose rating years are not held here.
- A prose page with no script, written each build from the committed ratings (`dipcast/ratings_page.py`). The year in
  the title comes from the data, so next year's refresh changes it.
- **Already decided, followed:** overflows are never named as a national list (19 November 2026); this page names
  bathing waters by their official rating, which the Agency and NRW publish as national lists themselves.

**Checked:** `tests/test_ratings_page.py`, the page in the browser pane at 375 px.
**Not checked:** a real phone, a screen reader.

## A closed water says "Closed", and the build says when ratings are behind (4 December 2026)

- **New wording, one water:** Ilfracombe Tunnels Beach read "Historical rating unavailable". The Agency's catalogue
  gives its 2026 classification as "Closed", so the card and page now say "2026 rating: Closed", the Agency's word.
- **New build warning, no page change:** from 10 December, if no English (or Welsh) water has this year's rating, the
  build log says so and names the three scripts to run. The 2026 ratings went unnoticed here until 4 December.

## A beach rated Poor says what that means (4 December 2026)

**Ported, not new.** A river or lake spot rated poor has said "Advice against bathing applies here while the rating
is poor, and should be shown on signs at the water" since the winter rule (`levels.js`). A beach rated Poor said only
"2026 rating: Poor".

- **One line under the rating**, on the card and the water's page, at the 16 English and 4 Welsh waters rated Poor:
  "Advice against bathing applies here while the rating is Poor, from 15 May to 30 September, and should be shown on
  signs at the water". Semibold, as official advice against bathing is elsewhere ("in semibold before the sample").
- No level and no colour. The words are the rule's, not a SwimSignal verdict.
- The ratings page uses the same sentence.

## The enterococci note says what was tested (4 December 2026)

**Wording, one sentence, English beaches only.** The folded note under the rain lines said the model test "was on
E. coli alone". A second frozen model, for enterococci over 185, has since been scored on the 2012 to 2021 samples
(`docs/COASTAL-C1E-STATEMENT-2026-12.md`: supported, 9 of 10 seasons). The note now says so, and says why it is weaker
evidence than the E. coli test: those counts had been looked at with rain first. Wales, Northern Ireland and the
Republic keep "the test below was on E. coli alone". No probability is shown, and no beach has a forecast.

## Ratings page: each year since 2015 (4 December 2026)

**New, one section on `ratings.html`, before the sources.** Two plain tables, England and Wales, one row a year: how
many waters held each rating and the share rated Poor. From the rating histories already committed
(`ratings_page.years`). No colour, no level, no chart. The note says three things a reader could trip on: compare
shares not counts, only waters designated today are counted, and England has no 2020 ratings. A nation with fewer
than three years held gets no table.

## A shorter place page on a phone: the nearest three (4 December 2026)

Measured first, over all 141 places at 390 px wide (each page loaded by `scripts/preview_redesign.py` on the forecast
of 4 Dec 2026, its sections measured once the page stopped growing): the median page was about 6,800 px tall and the
longest 9,219 px (Windermere, Lakeside YMCA). "Elsewhere" ran from 467 px to 2,854 px, and Upstream to 1,960 px.

- **New:** below 620 px the line upstream is cut after the nearest three overflows, where it was cut after six. The
  rule is otherwise the line's own ("Upstream is the river as a line", 24 November): the rest is counted by status
  under "more further upstream", an overflow discharging further up is still drawn, "Show all" opens it, and a line
  with one or two more is shown whole. From 620 px it is cut after six, as before.
- **New:** below 620 px each list under "Elsewhere" shows its nearest three places, with "Show all 11 at low risk"
  under it. A list of four is shown whole. The button opens the list in place, focus goes to the first row that was
  hidden, and the list stays open through a change of day or distance. The order of the lists, their headings and
  their notes are unchanged ("Elsewhere is on the place's page", 24 November), and nothing is left off the page: the
  rows are in the page and the phone's stylesheet hides those past the third. From 620 px every row shows.
- **After:** over the 141 places the median is 6,448 px, nine in ten are under 7,207 px and the longest is 7,967 px.
  "Elsewhere" has a median of 966 px and runs to 1,611 px.
- **Not done here:** "Behind the level" (median 1,006 px) is unchanged, since each of its rows was placed by the
  decision of 24 November. With the record, the reviews, the journal, the exhibits and the foot, a place's page
  cannot come under about 5,000 px on a phone without folding a whole section.

**Checked:** the browser pane at 390, 320 and 1,440 px on Windermere, Lakeside YMCA: three rows and the button at 390
px, the button pressed (eleven rows, focus on the fourth), every row and no button at 1,440 px, no sideways scroll at
320 px (measured). All 141 pages measured before and after. `tests/site_preview.test.cjs`. **Not checked:** a real
phone, Safari, a screen reader, the built (prerendered) pages.

## Method and Accuracy fold their sections on a phone (4 December 2026)

At 390 px wide the Method page was 29,540 px tall and the Accuracy page 29,325 px (the live pages of 4 December,
measured on a copy without the counter). Both are reference pages that a reader arrives at for one section: a place's
page links to `methods.html#tested`, and "On this page" lists the rest.

- **New:** below 620 px each section of these two pages shows its heading alone, and the heading opens it. Shut, Method
  is 2,460 px and Accuracy 6,711 px. From 620 px the pages are as they were.
- **The answer is never folded** ("The answer first on Accuracy, Research and For organisations", 17 November):
  "In short", the contents list, and on Accuracy the live results that open the page stay open. That is why Accuracy is
  still 6,711 px.
- **A link opens its section.** An address ending in a section's name (`#tested`, `#live-scoring`) or naming
  anything inside one opens that section and lands on it, 16 px from the top (measured). So does a link pressed on
  the page, the contents list included.
- **"Open every section"** sits above the first heading. A search of the page cannot see inside a closed section in
  every browser, so this is the way to search the whole page.
- **Without the script nothing folds.** `src/dipcast/pages/sections.js` adds the buttons and the classes; `page.css`
  folds only what the script marked. The build puts the script in a page whose `<main>` says `data-sections="fold"`
  (`build_site.with_phone_nav`). Accuracy draws itself again when its figures arrive, and what was opened stays open.
- A heading stays a heading. The button is inside it and says whether its section is open (`aria-expanded`). It is 48
  px tall at least.
- **Not folded:** the other prose pages. About, For organisations, Privacy and the rest are read through, not looked
  up, and none was measured as long.

**Checked:** the browser pane on copies of the two live pages with the script and the styles added, at 390, 320 and
1,440 px: every section shut at 390 px, a heading pressed, a contents link pressed, `methods.html#tested` and
`verification.html#live-scoring` opened directly, "Open every section" and a heading pressed after it, Accuracy after
its figures were drawn again, nothing folded at 1,440 px, no sideways scroll at 320 px (measured).
`tests/site_sections.test.cjs`, `tests/test_site_nav.py`, `tests/test_site_pages.py`. **Not checked:** a real phone,
Safari, a screen reader, a built site (the script was added to the copies by hand, as the build does), printing from
a phone.

## A phone's place page as headings (5 December 2026)

Ethan, 5 December 2026, asked whether to fold whole sections on a phone's place page: "Yes, fold them". Cutting the
lists to three ("A shorter place page on a phone: the nearest three") left the median page at 6,448 px at 390 px,
because the sections themselves are long.

- **Reversing** the open sections of 24 November ("Behind the level", "Upstream is the river as a line", "Elsewhere
  is on the place's page") and the open record, place, reviews and exhibits, below 620 px only. The reason is the
  one that folded "What each figure was tested on" on 1 December: open, the page is as long as the one the redesign
  replaced. From 620 px every section is open, as before, and its markup is untouched.
- **What folds:** Behind the level, Upstream, Elsewhere, The record here, The place, From swimmers and Explore the
  evidence. Each is its heading, which opens it, and one line under it.
- **What never folds:** the photo, the day tabs, the answer and what to do, the conditions, and "Your swims" (one
  button). On a point with no forecast, "Elsewhere" stays open, since it is most of that page.
- **The line under a heading says what is inside**, so the facts that matter are read without opening anything:
  - Behind the level: "Sewage spill risk, modelled: 1 of 100 · Live readings upstream: 1 of 2 report".
  - Upstream: "6 monitored storm overflows within 60 km: 1 discharging now", the count discharging in the very high
    colour, as the section's own first line has it. While the list is being read it says so, never "none".
  - Elsewhere: "11 at low risk today within 20 miles".
  - The place: the facts it holds, such as "Rating, last sample, algae, lake level".
  - The record, the reviews and the exhibits: one fixed sentence each. (Reversed for the record, the place and the
    reviews on 9 December 2026: "Every tile leads with a figure", below.)
- **What goes to a section opens it.** The answer's "Compare places nearby" and its button for places at lower risk
  open "Elsewhere" and land on it. So does any link to a part of the page.
- **What a reader opens stays open** from day to day and place to place, until the page is loaded again.
- The map of where spill water may be sits after Upstream and is hidden with it. It is still asked for only when it
  comes near the screen.
- A heading stays a heading; the button inside it says whether the section is open and is 52 px tall at least.
  Printed, every section is whole.
- **Measured, all 141 places at 390 px:** median 2,388 px, nine in ten under 2,612 px, longest 2,754 px (River
  Thames, Port Meadow). Before the two changes the median was about 6,800 px and the longest 9,219 px. The first
  folded heading is at a median of 1,045 px, a little over one screen down.

**Checked:** the browser pane at 390, 320 and 1,440 px: Windermere, Lakeside YMCA shut (2,478 px), Upstream opened and
shut, its map opened inside it, a day changed with two sections open, "Compare places nearby" pressed (Elsewhere
opened, at 84 px under the pinned tabs, focus on its heading), every section opened at 320 px with no sideways scroll
(measured), no folds at 1,440 px. All 141 pages measured: seven folded sections on each, none wider than the screen.
`tests/site_preview.test.cjs`, `tests/browser_smoke.mjs`. **Not checked:** a real phone, Safari, a screen reader,
printing, the built (prerendered) pages, which are drawn open and fold when the script first draws.

## A phone's first screen: searching, and a place's level, reason and action (5 December 2026)

Ethan, 5 December 2026: "Yes, both" to checking the day's changes in iPhone Safari and then fitting a place's level,
reason and action on a phone's first screen. Checked in the iOS simulator's Safari (402 x 874 points; the page gets
about 715 of them while Safari's bar shows, and the site's own bar takes 57).

**What Safari showed.** The folds of 5 December open on a tap and a link into a folded section of Method opens it.
Two faults:

1. On the home page the keyboard opened with the search field left about 255 points down, and the one result for
   "ilkley" was behind the keyboard. "A phone moves a focused search field to the top" (the rule already here) moved
   it once, before the keyboard had settled, and Safari moved it back.
2. On a place's page the action was under the bars: at 59 of 141 places the whole action sentence was on the first
   screen (stale notice taken out).

**The home page while it is searched (new).** Below 620 px, a focused search field puts the page in a searching state
(`.home.searching`): the heading and its sentence are kept for a screen reader and not drawn, the sky picture is not
drawn, and the field is moved to the top again 400 ms later, after the keyboard. With something typed (`.has-q`) "Places near me"
goes too, so the results start under the day tabs. Left empty and unfocused, the opening comes back. From 620 px
nothing changes.

**A place's first screen (new, and one part reversing).**

- One reason sits between the level and the action. Where there is a reason for the day (`a.why`), the line on how the
  level was made ("From the rain forecast and each overflow's past spills..."), the line on when a spill clears, and
  "This level is SwimSignal's forecast..." are drawn under the action on a phone (class `after`, CSS `order`). The
  page's own order is unchanged, so a screen reader and a wider screen have them as before. Nothing is removed.
- The photo is `min(140px, 17svh)` tall below 620 px. This **reverses part of** "A shorter photo on a phone place
  page" (1 December), which set 140 px at every phone height: that entry measured 390 x 844 with no browser bar, and in
  Safari the page has about 130 px less. From about 824 px of height the photo is 140 px as decided; at 715 it is 121;
  on a 375 x 553 screen (an iPhone SE in Safari) 94. `svh` is the small viewport, which does not change as Safari's
  bars fold away, so the photo does not resize while the page is scrolled. A browser without `svh` keeps 140 px.
- Not changed: the photo's credit line, the date line over the level, the day tabs, the stale notice above the tabs.

**Measured** on a local copy at the live forecast, all 141 places, stale notice taken out. The count is places whose
whole action sentence ends above the site's bar:

| Screen | Before | After |
| --- | --- | --- |
| 390 x 844 (no browser bar) | 123 | 140 |
| 402 x 715 (Safari, bar showing) | 59 | 111 |
| 375 x 553 (iPhone SE in Safari) | 0 | 0 |

The level word is on the first screen at 140 of 141 at 402 x 715 (before and after), and at 115 of 141 at 375 x 553
(42 before). The one place where it is not, Frensham Great Pond, opens on the Environment Agency's advice against
bathing, which is the thing to read first there. At 402 x 715 the first action button is on the first screen at 14 of
52 places that have one (5 before): the button is under the sentence, and the 30 places still short have a two-line
level or a three-line reason. On an iPhone SE the action is a scroll away at every place; closing that would take the
photo or the title off, which is not done here.

`tests/site_preview.test.cjs` holds the searching state, the `after` class and both CSS rules.


## An English beach's page names the overflows that spilled, and says what was tested (5 December 2026)

Ethan's call, 5 December: show spills on beach pages as live facts, with a note on what the tests found. Spills stay
out of any forecast or level.

- **New.** A section "Sewage overflows near this water" on every English bathing water page that has matched
  overflows. It holds the count line the page already had, then up to three overflows that reported a spill in the
  last 48 hours, nearest first: plain name, straight-line distance from the sampling point, and either "spilling at
  the last update, since <time>" or "spilled for <how long>, ending <time>". If more spilled, one line says how many.
- **New.** A paragraph "What we tested" closes the section, shown, not folded. It says the three December 2026 tests
  (C2, C2 read on 2026, C3) found spill records added nothing measurable on top of rain, links both statements, and
  says what that does not show.
- **Moved.** The count line leaves the page's list of lines and sits in the section, so it is said once. Coverage
  cards and search rows are unchanged.
- **Already decided, followed.** Plain overflow names; no level and no colour on a water with no forecast; overflows
  named only beside the water they sit near, never as a national list.
- Wales, Scotland and both parts of Ireland get no section: no live spill feed is matched to their beaches.

`tests/test_coastal_spills.py` holds the order, the duration words, and the section's place on the page.

## The tide's stream on an English beach's page (5 December 2026)

Ethan asked for a sea current picture on 5 December, and for features a swimmer or paddler can read at a glance
rather than more evidence panels.

- **New.** A section "The tide's stream off this beach" on coastal bathing water pages in all five directories, after the samples
  and before the overflows. It holds a compass (north up, one arrow the way the water is moving, longer nearer the
  stream's fastest), a sentence in the display face ("Moving north at 1.1 mph (0.9 knots)"), and the next 30 hours as
  a filled curve with a small arrow every three hours and clock times beneath. Under it, the next four slowest and
  fastest moments as lines, then a note.
- **New.** Speeds are in miles an hour first and knots in brackets: mph for a swimmer, knots for a paddler or sailor.
  Under 0.2 mph the words are "hardly moving" and no direction is named.
- **New.** The page's script reads the clock and moves the sentence, the arrow and the upright line; the build draws
  the same thing for the minute it ran, with that time stated, so the page is true without the script.
- **Already decided, followed.** Brand ink only, no level colour, hairlines, the two typefaces, no card, no pill, no
  shadow. No SwimSignal level on a water with no forecast.
- **Wording that must stay.** "Tide only: wind, waves and rivers move the water too. It does not show rip currents or
  the water at the shore, and it says nothing about whether to swim." The Copernicus Marine credit with its DOI sits
  on the page, as the licence asks. **Reversing**, 8 December 2026 (Ethan), the last clause as first written: "and it
  is not advice that the sea is safe". Why: the sea temperature note on the same page ("Sea temperature on an English
  beach", below) ends "It says nothing about whether to swim" and keeps the word "safe" out, so the two notes now say
  it the same way. The word is still used in a negative on About, Terms, Clubs and Testing; this changes only the tide.
- Who gets what: 355 beaches the picture; 18 where the stream stays under 0.2 mph, one line; 37 where the tide did
  not explain the sea model's current in the months kept back (under 70%), nothing; 16 with no sea square within
  3 km, nothing. Wales joined the same day (93 pictures, 8 with one line, of 114 waters), then Scotland (57 and 12
  of 90), the Republic of Ireland (103 and 53 of 243) and Northern Ireland (25 and 7 of 33). Outside England and
  Wales the distance is from the water's listed position, so the note says "off this beach" everywhere.

Checked at 375 px and 1,024 px on Amble Links, Porlock Weir and Porthleven Sands. `tests/test_tide_stream.py` holds
the sums, the words, the section and its place on the page.

## About on the wide frame (5 December 2026)

Ethan, 5 December: About, Accuracy and For organisations "read like PDFs". The review measured why: one 720 px column at
every width, so half a 1,440 px screen was empty; section headings at 20 px, the lede's size and 3 px over the body, so a
page read as one run of text; no picture on 10 of the 12 prose pages, and About never showed the product; "How it works"
one 233-word paragraph. Mock-ups of all three pages were drawn on a canvas; Ethan chose to build About first, with the
30 px headings. The other pages follow one at a time.

- **Reverses "Type" (1 October): a prose h2 at 20 px.** On a page with `main.doc.wide` (About alone so far) a section
  heading is 30 px (`--fs-level`, the figure's size: no new size) under an ink rule, and an h3 20 px. At 20 px an h2 could
  not be told from the lede. The other prose pages keep 20 px until each moves to the wide frame.
- **Already decided, followed ("Layout": About and the foot share the 1,180 px frame, About's text at 720 px).** The
  opening runs across the frame; the text stays 720 px; About's foot takes the frame too.
- **New.** A contents rail beside the text from 1,100 px ("On this page"), sticky, between hairlines. Hidden on phones
  and on paper.
- **New.** The opening shows a real place: Warleigh Weir's photo, and its headline and five days as its own page drew
  them when the forecast was issued, read from that page's prerendered opening (`build_site.about_place`), so About and
  the place cannot differ. The caption gives the issue time and says it changes with each forecast; days are named, never
  "Today", because the page is read after it was built. Without the prerender, the photo and its link alone. It is the
  page's one white surface.
- **Already decided on Accuracy, extended.** Facts a reader looks for are figures, 30 px over a line: the spot count, the
  designated bathing waters, 5 days, Free. "How good it is" gives the share of spills warned of and of warnings that came
  true as two figures from the live table, and its words then leave those two shares out, so each is said once.
- **New for prose pages.** "How it works" is four numbered steps, two to a row from 620 px, then "A day's level" as four
  rows, the sewage spill risk's bands drawn (levels.js `SPILL_CUTS`: under 15, 15 to 40, 40 to 70, 70 and over), and the
  "No monitored overflow found upstream" note with its teal dot. No sentence was dropped; the old paragraph's facts are
  all in the steps and rows.
- **New.** "What it cannot see" is two columns between hairlines, the line on what "low" means across both at 20 px. Its
  items are unchanged, word for word (`tests/site_record.test.cjs`).
- **New.** Testing, contact and, with tips on, support sit side by side as short sections with 20 px headings.
- Not built from the mock-up: a photo of Ethan in "Who runs it" (none given), and a "Counted" column beside "What it
  cannot see", which would have said How it works again.

`tests/test_site_pages.py` holds the figure and its fallbacks; `tests/test_profile_pages.py` the two figures and the
words without them. Checked at 320, 375 and 1,440 px.

## Six prose pages on the wide frame (5 December 2026)

Coverage, Testing, Feedback, Support, Terms and Privacy move onto the frame About took today ("About on the wide
frame", above). Accuracy is being moved separately. Each page opts in with `body.wide` and
`main.doc.wide`; its own rules sit in its own `<style>`, and `page.css` is unchanged.

- **Reverses "Type" (1 October) for these six pages, as About did.** A section heading is 30 px under an ink rule, an
  h3 20 px. Why: at 20 px an h2 could not be told from the lede (the reason About gave).
- **Already decided, followed ("About on the wide frame").** The opening runs across the 1,180 px frame, the text stays
  720 px, and a contents rail sits beside it from 1,100 px on a page of four sections or more: Coverage (7), Testing
  (7), Support (4), Terms and Privacy. Feedback has none: it is one form.
- **New.** Terms and Privacy build their rail in the browser from the page's own headings. The build adds sections to
  both as features are switched on (reviews, tips, Ask, alerts, action counts), so a written list would go out of
  date. A heading keeps its id (`#data`, `#responsibility`, `#tips` and the rest, which other pages link to); one
  without gets an id from its words. Without the script the rail stays hidden and the page reads as before. Not one
  word of either changed: their body text, with the script, styles, comments and rail left out, is the same as on
  main, node for node, in the source and in a build with tips on.
- **New.** An opening with nothing beside it (Coverage, Support, Terms, Privacy) takes the text's 720 px rather than
  seven twelfths of the frame, so it lines up with the text under it.
- **New.** Testing's "In short" sits beside its opening from 960 px, its heading at 20 px. "What to do" is About's
  numbered steps (`.steps`); its bold words stay in their sentences. "What happens after" and "Contact" are short
  sections side by side with 20 px headings, as About's testing and contact are.
- **New.** Support's "What tips pay for" and "What a tip does not do" sit side by side the same way. With tips off the
  page is not written, as before.
- **New.** Feedback's form sits beside what sending does from 960 px, with the emergency note under those words. Below
  960 px it is one column, as before (1,632 px tall at 375 px, before and after). Every field, name, limit, the
  address and `?type=` are unchanged; the prepared email's heading stays 20 px inside its panel.
- **New.** Coverage's opening paragraph is split after its second sentence, so those two are the lede and the rest
  follows as a paragraph. No word changed.
- **Already decided, followed ("A bathing water's page folds its long notes", 4 December: `details.fold`).** Coverage's
  five directories fold under the shared style (hairlines, the chevron, a semibold name) instead of the browser's
  triangle. Each still folds under its own summary ("The coverage page", 3 October).
- **Fixed in passing.** On main the file name `data/verification_spots_live.csv` pushed Terms 11 px wider than a 320 px
  screen. A file name in Terms or Privacy may now break.

The pages are longer, not shorter: the 30 px headings bring 64 px above each. At 375 and 1,440 px, before and after:
Coverage 3,319/2,198 to 4,033/2,793, Testing 4,708/2,936 to 5,230/3,221, Feedback 1,632/1,292 to 1,632/1,011, Support
1,639/1,154 to 1,725/1,255, Terms 13,245/7,334 to 13,925/7,792, Privacy 11,854/6,970 to 12,669/7,617.

`tests/test_wide_prose_pages.py` holds the frame, the rails' targets, Coverage's folds, the headings the build adds
sections before, and Feedback's form; `tests/site_rail.test.cjs` the rail script; `tests/test_design_tokens.py` now
reads the six pages' own rules. **Checked:** 320, 375 and 1,440 px with no sideways scroll; tips on and off; Coverage's
`?q=` search; Feedback's `?type=spot`. **Not checked:** print, a screen reader, Safari.

## A place's page on a wide screen: the opening's two columns all the way down (5 December 2026)

Ethan, 5 December 2026, with a screenshot of Windermere, Fellfoot at about 1,440 px: the place page "still is[n't]
formatted well / designed well". Reproduced on the forecast of 5 Dec 2026, 02:49, through `scripts/preview_redesign.py`
at 1,440 x 900:

- The part under the opening (`.more`) was three equal columns, 347 px each, from the redesign's first build (24
  November) and never recorded here. Behind the level and Upstream took two. The third was the spill map's slot
  (`#plume-host`), which every listed place with a daily forecast gets and which stays empty where no map is drawn (a
  lake, or no file). Empty, it still held the column. So the right third was blank, and Elsewhere fell to a second row
  under Behind the level: one 347 px column, 2,363 px tall, beside two empty ones. At a river with a map, the map took
  the third column and Elsewhere fell the same way.
- Upstream's words were 257 px wide, so most overflow names took two lines.
- Five conditions under the photo, two to a row, left Lake level alone on a third row.
- Under those, the record, the place, your swims, swimmers' notes and the exhibits were a 760 px column with 360 px
  empty beside it, for about 2,000 px.
- **Not reproduced:** the empty teal band at the top of the screenshot. The live page's header draws its mark and
  links at 1,440 px in Chrome.

What changed. All of it is from 960 px, except the conditions, which change from 620 px. A phone is unchanged:
320 and 375 px are pixel for pixel the same before and after on all six places checked. The markup and its order are
unchanged, so a screen reader, the Tab key and the built pages read as before. No word, level or advice changes.

1. **Behind the level beside Upstream, on the opening's two columns (5 to 6).** New. Upstream is 589 px wide at
   1,440 px, the answer's width, and its words 499 px (257 before). Two rules from the earlier page are
   **already decided** ("The spot page on a desktop", 1 November 2026): two halves sit side by side where they are of
   similar height or the shorter is a section's natural end, and the page's order is the reading order. The order is
   kept. The heights are close at Fellfoot (916 and 1,105 px). At Warleigh Weir Upstream also draws the four overflows
   discharging further up and is 1,485 px beside 912, so about 570 px of it has nothing beside it; before, all three
   columns ran to 1,657 px with Upstream 347 px wide. With nothing upstream (Tarr Steps, Buttermere) Upstream is
   180 px beside 431.
2. **The spill map across the frame**, 1,120 x 400 px at 1,440. New. Empty, its slot now takes no column. Its words
   keep their 44em, and its slider now does too.
3. **Elsewhere across the frame, two places to a row**, nearest first along each row. New. Its lists, headings,
   notes and order are unchanged (**already decided**: "Elsewhere is on the place's page", 24 November), and a phone
   still shows the nearest three. At Fellfoot it starts at 1,826 px (2,056 before) and is 1,385 px tall (2,363).
4. **No condition beside an empty cell.** **Already decided** for the earlier page ("The spot page on a desktop",
   item 3: "three or two in a row of three or two, so no cell sits beside an empty one"); the redesign did not carry it
   over. Extended to five conditions, which the earlier page never had: a row of three, then a row of two (Rain, Air,
   Daylight; then Water and the lake or river level, which have the longest notes). From 620 px: four in a row, three
   or six in rows of three, five as three and two. Under the photo, from 960 px: two to a row, and rows of three where
   there are three, five or six. A phone keeps two to a row, so its fifth condition still sits alone. That is not
   changed here: phones are most visits, and a row of three at 375 px would be about 105 px a cell.
5. **The record beside the place, and your swims beside what swimmers say**, on the same two columns. New. Each pair
   is of similar height (555 and 684 px at Fellfoot), or the shorter one is a section's natural end (Your swims is
   one button). Beside the record, the place's own photos sit two to a row (one alone keeps the column): one under the
   other, Ilkley's two ran about 800 px past the record; now 414 (555 and 969 px). One of a pair without the other
   keeps the 760 px column it had.
6. **The exhibits' two columns are the page's two** (491 and 589 px at 1,440), so they line up with the sections
   above. New. They were two equal columns in 760 px. Two columns from 620 px is **already decided** ("Ported:
   Explore the evidence", 25 November) and kept.

Nothing here reverses a recorded decision. The three columns, the 760 px column and the two conditions to a row
beside the photo were in the redesign's stylesheet but not in this file.

**Page height at 1,440 px, before and after:** Fellfoot 6,976 and 5,098 px; Ilkley 6,672 and 5,371; Tarr Steps 3,432
and 3,105; Shrewsbury 5,436 and 5,019; Buttermere 5,014 and 3,968; Warleigh Weir 5,208 and 5,318, taller because its
spill map now has a row of its own instead of a 347 px column. At 768 px the conditions' row of three and row of two
make each page 16 or 17 px shorter, and nothing else moves: at Warleigh Weir all 615 elements below the opening,
outside the spill map, have the same left edge, width and height before and after.

**Checked:** headless Chrome, `main` and this change side by side, on the same downloaded forecast (5 Dec 2026, 02:49)
with the clock fixed at 02:57, at 320, 375, 768, 1,100 and 1,440 px, whole pages: Windermere, Fellfoot (a lake and a
designated bathing water), Wharfe at Cromwheel, Ilkley (a river, a designated bathing water, the spill map), River
Barle, Tarr Steps (no monitored overflow upstream), River Avon, Warleigh Weir (185 overflows upstream), River Severn
in Shrewsbury (no photo) and Buttermere (a lake with no overflow upstream). At 960 px, Fellfoot's five conditions
keep each value on one line. `tests/site_preview.test.cjs` holds the rules. **Not checked:** Safari, a screen reader, the built
(prerendered) pages and the live host. At 960 px the local preview's header is 43 px wider than the screen, from the
"Current site" link only the preview adds; not changed here.

## Method on the wide frame (5 December 2026)

Method moves onto the frame About took ("About on the wide frame", 5 December), after the six pages above. Its words
are the same except where a list had been written as a sentence: "X is Y" became a term and its definition, "It uses A, B and
C" became "It uses:" over the same items, and the sources' labels became terms. Long paragraphs were split where they
change subject. No claim and no number changed; the text was compared with main's line by line.

- **Already decided, followed ("About on the wide frame").** `<body class="wide">` and `main.doc.wide`: the opening
  across the 1,180 px frame, the text at 720 px and section headings at 30 px. With nothing beside it, the opening takes
  the text's 720 px, as on the six pages ("Six prose pages on the wide frame"). That entry reversed "Type" (a prose h2 at
  20 px) for pages on the wide frame; Method follows it.
- **Already decided, redrawn ("Four picks from mock-ups", 29 October: from 1,100 px "On this page" sits beside the
  text and stays in view, Method only).** Method's own contents column (`.toc`) gives way to About's rail, which does
  the same: it now starts level with the first section, between hairlines, and its twelve links lose the numbers 1 to
  12, as About's have none. The links and their words are unchanged.
- **Already decided, kept ("Method and Accuracy fold their sections on a phone": the contents are never folded).**
  About hides its rail below 1,100 px. Method shows it there as the list under In short, in two columns from 481 px.
  Below 1,100 px the text is held to the screen's width (`.wide-body` gets one `minmax(0, 1fr)` column): without it the
  column took the widest table's width and a 320 px phone scrolled the whole page sideways, 444 px (measured). On
  paper the contents are hidden, as About's are.
- **New.** Below 620 px, where the sections fold, their headings are 20 px, not 30. At 30 px nine of the twelve
  wrapped at 375 px and the shut page grew from 2,372 to 3,059 px. At 20 px it is 2,501 px. The rule is one line in
  `page.css`'s fold block, for any folding page on the wide frame, the same line as Accuracy's.
- **New.** In short runs across the frame, in two columns from 960 px, each point between hairlines.
- **Already decided ("Colour": a level word in a table is the word in its text colour, not a filled label).** The level
  table's first column and the four headings of "What to do at each risk level" are in the level's text colour.
- **New for Method, using About's parts.** Lists in the text are set as About's rows and steps: the four parts of a
  level, what to do at each level, the two factors of an overflow's weight and where the data comes from as rows; the
  right-now example as four numbered steps; the spill model's six inputs and the E. coli estimate's four as lists, two
  columns from 620 px. Method's rows are one column with the definition at 17 px, where About's are two columns at
  15 px: the four parts of a level run to 150 words, and at 15 px in half the column they read as footnotes.
- **New.** One drawing: the right-now example to scale, how much the spill counts hour by hour, from its start at 06:00
  to 48 hours after its water has passed. Its points are the example run through the code's own rule
  (`transport._contributions`) with the constants in `config`, and `tests/test_methods_csv_prf.py` works them out again,
  so the test fails if the page and the code differ. The four steps above it say the same in words; the drawing is
  hidden from screen readers and its caption says what it shows. Its last time reads "48 hours later", not "13:00 two
  days later": after "13:00 next day" on an axis, "two days later" would read as a day early.
- **New.** In "What the forecast does not count", each "What you can do:" starts its own line, and the definitions are
  17 px, not 15: they are the section's text, not notes.
- **New.** Known failures and corrections are entries between hairlines, without bullets.
- **Kept.** Every table as it was, scrolling sideways in its own box on a phone ("Layout", Accuracy's tables); the
  build's two slots (the winter river line, the figures tested); every anchor.
- **Not built.** Figures (`.figs`). Method's numbers are test results stated with their conditions and pinned to the
  committed CSVs by tests, and Accuracy already shows the headline ones as figures. As figures here they would be said
  twice.

**Measured** on a local build: at 1,440 px the page is 20,319 px tall (17,262 before), from the 30 px headings, the
rows and the drawing. At 375 px, shut, 2,501 px (2,372); every section open, 33,431 px (30,219). **Checked** in the
browser pane at 320, 375 and 1,440 px: no sideways scroll at 320 px, a contents link opening its section, every
section shut and open, the drawing's times apart at 320 px. `tests/test_design_tokens.py` now reads Method's own
styles. **Not checked:** a real phone, Safari, a screen reader, printing.

## For organisations and Sampling partners on the wide frame (5 December 2026)

For organisations (`clubs.html`) and Sampling partners (`partners.html`) move to About's frame, from the canvas mock-ups
of 5 December (desktop and phone). The review of 5 December also found For organisations linked one tool twice ("Brief a
session" and "The organisers' page", both the organisers' page) and another under two names ("Compare your venues" and
"A sites view"). Every sentence keeps its meaning; no claim, figure or tool changed.

- **Already decided, extended ("About on the wide frame", 5 December: "The other pages follow one at a time").** Both
  pages take `body.wide` and `main.doc.wide`: the 1,180 px frame, 30 px section headings under an ink rule, the text at
  720 px with the contents rail from 1,100 px. Sampling partners was not one of the three pages named; it follows
  because For organisations links it and the two read as one route.
- **Already decided, kept ("The answer first", 17 November; "Overflow history and the page for groups", 6 October).**
  For organisations still opens on its two tasks and the one line on the limit, and "What it cannot do" follows at once,
  word for word with its build-time figures. The mock-up moved the limits below the tools and levels; not followed.
- **Reverses "Overflow history and the page for groups" (6 October): "Its limits come first, in a summary box."** They
  still come first, but as About's "What it cannot see" draws its limits: two columns between hairlines, the first line
  ("It is a forecast, not a water test. Nothing on the site says the water is safe.") across both at 20 px. The box was
  there to make the limits stand out; on the wide frame the two pages' limits now look alike and the first line is
  larger than before.
- **New: each tool linked once, under one name.** The opening's "Brief a session" is the organisers' page's one link
  and "Compare your venues" the sites view's (`organisers.html#sites-maker`, where the sites link is made). The tools
  list loses "The organisers' page" and "A sites view" (`sites.html`); the sign, the live sign and the answer to Paddle
  UK's second question now say "Brief a session", unlinked, where they said "the organisers' page". No tool was
  removed. The only words lost are "in one table": Compare your venues' line describes the same page ("One page
  shows each with its five days"), which draws its spots as rows.
- **New.** The other five tools, two to a row from 620 px, each with a 24 px stroke drawing in the brand colour (the
  phone mock-up's), at every width. Not the desktop mock-up's sketches: they drew levels in place of screenshots, and a
  level in a picture goes out of date, the reason the printed sign shows none.
- **New.** Each opening has a photo from a guide, credited as About's: Millerground Landing (Anthony Parkes, Geograph,
  CC BY-SA 2.0), one of the worked example's four Windermere bathing waters, with the worked example's line as its
  caption ("shows them together" became "shows the tools together"); and Waterhead (Malc McDonald, Geograph, CC BY-SA
  2.0), where the first partner's samples are from, on Sampling partners. A picture, not a card, so neither page has a
  white surface. `build_site.copy_page_photos` copies a prose page's guide photos into the site whether or not the
  guide is published, since `copy_photos` copies only published guides'.
- **New.** "The same level, different exposure" as rows, each with an ink dot as large as its words say: full
  immersion (swimming, ghyll scrambling) 20 px, heads under at times (paddling, sailing) 14 px, splashes (rowing) 8 px.
  The mock-up ranked all five on one scale, which the words do not.
- **New.** The levels for a group as four rows, each with its level's 4 px bar and its word in the level's colour
  (level colours on a level's text and bars only). Low risk's line is new to the page: `levels.js` `ACTION.low` word for
  word, as the mock-up had it; the page gave three of the four. A test checks it with the others.
- **New.** Ghylls and upland becks carries About's teal dot. "A launch point or a ghyll that is not listed", "If you see
  pollution" and "On the coast" sit side by side as short sections with 20 px headings, as About's testing and contact.
- **New.** "Governing bodies" holds Paddle UK's two questions (the two as rows side by side), the Scouts' rule and the
  RYA as h3s, as the mock-up's "What your governing body asks" grouped them. "The RYA" is a new heading, a label only.
  "None of the bodies named on this page endorses SwimSignal" closes the section as its own line, since it is about
  all three. The ways on (sampling partners, the data feed, feedback) sit apart under a hairline.
- **New.** Sampling partners: "What we do with a file" as three numbered steps on one row from 620 px, the two
  permissions as rows, the rules for a file and "How your results are shown" between hairlines (the second two to a
  row). Every sentence is as it was.
- Not built from the mock-up: a lede for For organisations (no words of the page's own, and the 17 November order
  opens on the tasks); the data feed as an eighth tool (it is linked once, in the closing lines); "What it cannot do"
  beside "What a group can do" further down. About's two warning figures (`WARN_FIGS`) are not used: For organisations
  keeps its limits' words, figures and all, word for word.

`tests/test_wide_frame_pages.py` holds the frame, the rail's targets and the photos; `tests/test_profile_pages.py` each
tool linked once and the four action lines; `tests/test_design_tokens.py` now reads both pages' `<style>` blocks.
Checked at 320, 375 and 1,440 px.

## Research, Data files and the data feed on the wide frame (5 December 2026)

The next three prose pages after About, built on About's frame and parts. No sentence, link or licence line changed; the
rail is new text, and on the data feed the two warning shares moved from words to figures.

- **Already decided ("About on the wide frame", 5 December), followed.** All three take `main.doc.wide`: the 1,180 px
  frame, the opening across it, the text at 720 px with an "On this page" rail beside it from 1,100 px, section headings
  at 30 px under an ink rule and h3 at 20 px.
- **Already decided ("The spot page on a desktop", 1 November: Research opens each section under an ink rule), kept.**
  The wide frame draws that rule, so Research drops `body.report`, whose 44 px and 10 px spacing would override the
  frame's 64 px and 14 px.
- **Already decided ("The answer first", 17 November), kept.** Research opens with its lead, then the Lab; all 12 status
  lines stay. **New:** the "On this page" line stays on phones and tablets and hides from 1,100 px, where the rail lists the
  same five sections.
- **Already decided ("The Research Lab", 1 November: the covers in `.routes`), extended.** The Lab runs across the frame,
  four exhibits to a row from 1,100 px, two below.
- **New.** Research's four prototypes sit two to a row between hairlines. The observations stay one column: they run from 66 to
  143 words, and two to a row would set the 143-word satellite entry beside the 66-word lake temperatures. "How a prototype becomes part of the forecast pages"
  is About's numbered steps.
- **Already decided ("The embed and the data page", 3 October: a field's name over what it holds, not a two-column
  table), kept.** Every field list on Data files is unchanged, in its Fields fold.
- **Already decided ("Four picks from mock-ups", 29 October: `.summary` shared and unboxed), kept. New:** on Data files
  and the data feed, "In short" sits beside the opening words from 960 px, its heading at 20 px.
- **New.** The table of files runs across the frame. Its "What it holds" column is about 800 px, so the research/ row
  takes 4 lines, not 12. The rail lists all 24 sections and scrolls on its own when it is taller than the window. When
  illness reports are on, `reviews.with_illness` adds illness.json to the rail with its section.
- **Reverses About's 30 px heading, on Data files below 540 px only.** Its headings are file names, and at 30 px
  "verification_spots_live.csv" is 348 px, wider than a 375 px phone's column; it broke inside the name. Below 540 px they
  take the 20 px heading size, under the same ink rule.
- **Already decided ("The data feed page", 10 November: licences as source over licence and "In a paid product", not a
  three-column table), followed.** The eight sources are About's `.rows`: still source over licence, two to a row from
  620 px.
- **New.** "What it is not" on the data feed is About's two columns between hairlines, none of the four set larger; About's
  larger last line is about "low", which this list does not have.
- **Already decided on About and Accuracy, extended.** The data feed shows the share of spills warned of and of warnings
  followed by a spill as two figures from the live table (`with_warning_words`, as About), and its words leave those two
  out. Without the table the figures go and the hand-written words stay.
- **A fix to About's frame.** Below 1,100 px `.wide-body` had one grid column as wide as its longest unbroken word, so a
  long code path pushed the whole text 3 to 8 px past a 320 px screen. It is now as wide as the window. On Data files and
  the data feed a long path in a paragraph breaks; on main those two pages already ran 3 px and 8 px past a 320 px screen.
- Not done: no figures in these openings. A count of files or exhibits would need a new build slot, and a number typed
  into the page would drift. The data feed's cadence stays in words: it is a dated reading, said once.

`tests/test_data_feed_page.py` holds the two figures and the words without them; `tests/test_reviews.py` the illness
line in the rail; `tests/test_design_tokens.py` now reads these three pages' own style blocks. Checked at 320, 375, 1,024,
1,100 and 1,440 px.

## Accuracy on the wide frame (5 December 2026)

Ethan, 5 December, after About: "now do the Accuracy page the same way". Built from the canvas mock-up drawn that day.
No sentence of the page changed and no figure was written in: every number is from `verification.json`.

- **Already decided, followed ("About on the wide frame", above).** Accuracy takes the 1,180 px frame (`main.doc.wide`)
  and its 30 px section headings under an ink rule, the rest of the text at 720 px with a contents rail beside it from
  1,100 px. That rule already opened each section under an ink rule, so the page leaves `body.report` ("The rest of the
  product, in the same pass"), which Research and data still has.
- **New.** The live results run across the frame. From 960 px their words (what was scored, by company, the two simple
  rules) sit in one column and the two warning figures beside them. On a phone the order is the one "The answer first
  on Accuracy" (17 November) set: the paragraph, the figures, the company line, the rules line.
- **New.** Each warning figure is drawn as 100 dots, as many filled as its whole per cent (31% fills 31), in the link's
  teal, not a level's colour, with a line under them: "Each dot is 1 in 100 spills. Filled: warned of." The dots are round,
  as dots are ("Shape and surface"), and hidden from a screen reader, which has the figure and its sentence. The two
  figures line up row by row, so a label on two lines does not push one picture below the other.
- **New.** A figure on its own (the live error, the held-out ranking) takes the row. On a phone it had half of it, five
  words to a line; from 620 px its number sits beside its words.
- **New, the contents in the rail.** The rail lists In short and every section, from the same list as the contents list
  under In short, which gives way to it from 1,100 px. Phones keep the list. The build writes the rail in with the other
  boxes (`scripts/prerender_verification.js`, a sixth box, `rail`).
- **New on the page, from the file it already had.** "How far ahead it warns": the share of spills warned of at each lead,
  as a figure over a bar, and the share of the warnings at that lead that came true (`live.warning_table.by_lead`, the
  scorer's own counts; 43% the same day to 14% four days ahead on 5 December). Only the leads with a spill. It comes
  last in the warnings, under its own h3, because the company lines before it have no heading of their own.
- **Already decided, extended (the reliability tables' bars, "Accuracy page" above).** The warnings by company gain
  "Spills warned of", each company's share of its spill days warned of, as a figure over a bar, from the two counts
  beside it.
- **Already decided, kept ("Method and Accuracy fold their sections on a phone", 4 December).** Below 620 px the
  sections fold as before. On the wide frame a folded heading stays at the heading size, 20 px (`page.css`), as a row
  to press, not a 30 px title.
- **Not built from the mock-up.** Its "Every test, in full" index in place of the sections: folding them on a desktop
  would reverse the 4 December decision that from 620 px every section is open, and the rail now does the index's work.
  That is Ethan's call. Its sentence "Warnings that came true stay near half at every lead": the table gives the five
  figures, and a sentence would need its own rule for when it stopped being true. Its longer lede: the opening
  paragraph already gives both shares.

Page height at 1,440 px: 20,400 px before, 20,565 after. At 375 px, 6,874 before and 6,905 after: the dots add height
and the figures on their own, now a full row, give most of it back. No sideways scroll at 320 or 375 px (measured). `tests/site_verification.test.cjs` holds the dots, the lead table, the company shares and the rail, drawn and
built; `tests/test_site_nav.py` and `tests/test_site_pages.py` the fold and the built page. Checked in headless Chrome at
320, 375 and 1,440 px over the live `verification.json` of 5 December. Not checked: Safari, a screen reader, a real phone.

## The tide now, on a beach's row of the coverage page (5 December 2026)

Ethan's yes on 5 December to showing the tide in the beach lists, after "The tide's stream on an English beach's
page" the same day. A row said nothing about the tide, so the picture was found only by opening a beach's page.

- **New.** One line on a beach's row, above "This water's own page": "Tide now: moving north at 0.6 mph (0.5 knots) ·
  the next 30 hours". The link goes to the picture on the water's own page (`#tide`, an id the section's heading now
  has). A search of a directory shows the same rows, so the line is in search results too.
- **Who gets it.** The rows whose page has the picture get the line (633 on the file of 5 December). The rows whose
  page says "Hardly any" get "Tide: hardly any stream off this beach", with no script (98). Every other row is
  unchanged. `tide_stream.row_line` decides it with the same two thresholds as the page's section.
- **New: one same-origin request.** The numbers are `data/tide_now.json` (197 kB, 36 kB gzipped), asked for when a
  directory is first opened, never on a visit that opens none. No other site is asked, so rule 8 is unchanged.
  Without the script, or if the file fails, the line reads "The tide's stream off this beach · the next 30 hours".
- **Outside `card_lines`.** The line sits with the row's link (`water_pages.row_link`), as "This water's own page"
  does: the water's page has the section itself, so its "On record" lines do not repeat it.
- **Already decided, followed.** No level, no colour, the row's plain small text. Speeds in mph first, knots in
  brackets; under 0.2 mph "hardly moving" with no direction ("The tide's stream", 5 December).
- **New: three sentences in the page's opening**, after the sentence on the two lines of ours: what the tide line is,
  "not rip currents and not the water at the shore, and it says nothing about whether to swim", and the Copernicus
  Marine credit with its DOI, which the licence asks to be on a page that shows the product. The opening keeps the
  word "safe" out, as `tests/test_rain_history.py` already required, so the page's own sentence is not repeated here.

**Checked:** the coverage page rendered from the live snapshots of 5 December (Wales left out) in the browser pane:
540 rows carry the line and all 540 were filled; a search for "aber" showed Aberdeen "moving north at 0.6 mph (0.5
knots)", as its own live page said. `tests/test_tide_stream.py` runs the row's script in Node against the build's
own sum. Not checked: the built page's styling (the preview had no stylesheet), Safari, a real phone.

## Days 3 to 5 from the ensemble's average (7 December 2026, following the D4 protocol)

Not a design choice: the pre-registered D4 test (`docs/ENSEMBLE-RAIN-TEST-2026-11.md`, "What follows") said the
headline at leads 2 to 4 switches to the members' mean if M1 to M3 pass, and the read of 7 December 2026 passed all
three. Ethan approved the switch on those terms on 1 December.

- **Changed.** On a listed spot's page, the bar and level of days 3 to 5 come from each overflow's spill chance
  averaged over the three MOGREPS-UK members, where all three have one; the main forecast's chance elsewhere. The
  spot's risk is built from those chances by the same rule as before. Days 1 and 2, and a point clicked anywhere
  else on the map, are unchanged. Alerts, the planner and the Accuracy page follow the published figure.
- **Already decided, kept.** The thin line across the bar (the members' lowest to highest spot risk) stays, as the
  same read passed S1 and S2. No new words on the page: the "forecast confidence" words remain their own task, with
  Ethan's wording.
- **Seen in the scratch run (7 December, 121 listed spots, one night's rain).** The bar can sit outside the line.
  The bar is the risk of the averaged chances, and on day 3 it also carries day 2's single-forecast chances through
  travel time; the line's ends are each member's own risk. Before the switch the bar was outside the line on 160 of
  267 spot-days at days 3 to 5 with a line; after it, on 35 (26 of them on day 3). Left as it is: the line is the
  statement's, and the page says nothing about where the bar sits on it.
- **Method page.** A paragraph after the rain sentence (`#ensemble-days`) says where days 3 to 5 get their rain and
  what the test found; the line's paragraph (`#band`) no longer says the level uses the main forecast.
- **Rollback.** `config.ENSEMBLE_HEADLINE_LEADS = ()`.

## Thunder, UV and the sheltered shore on a day's conditions (7 December 2026, new)

New. A place's Conditions for the day shown (`preview/model.js`, `answer`; `app.js`, `condsHtml`) and the Plan
outing's tiles (`outing.js`, `outingCells`) gain three things, all from the daily weather call the build already makes
(`build_site.attach_weather`). The wording lives once, in `levels.js` (`thunderSaid`, `uvSaid`, `shoreSaid`).

**What it costs.** `WEATHER_DAILY` goes from five daily variables to eight: `weather_code`, `uv_index_max` and
`wind_direction_10m_dominant` added. Over five days that is max(1, 0.8, 0.8 x 5/14) = 1 call a location by
`rainfall.call_weight`, as before, so the ration does not change. Ten variables would still be one; an eleventh would
not. The lake geometry is read from `data/processed/lakes.parquet`, with no request.

**Thunder.** "Thunder: Possible, forecast, some time in the day" on a day whose Open-Meteo daily weather code is a
thunderstorm (WMO 95, 96 or 99). Said as a forecast, as the wind is ("Conditions for your outing", "Wind"). The daily
code gives no hour, so the line never says "this afternoon". On the outing, "Thunder possible" under the air's high.

**UV.** The day's highest UV index, from WHO's high band up (Global Solar UV Index, 2002): 6-7 "High", 8-10 "Very
high", 11 and over "Extreme", with the figure ("forecast peak 7"). Low (0-2) and moderate (3-5) are not shown:
moderate is most UK summer days, and a word on every one of them would stop being read. On the outing, "UV high (7)".

**The sheltered shore, at lake spots only.** The build works out, for each lake spot and each of eight directions, how
much open water lies upwind of the spot to the first shore or island (`build_site.lake_fetch`, `lake_shore.fetch_m`),
from the WFD lake outline the map's clicks use. A pin on the beach is moved to the water 5 m in from the nearest shore;
over 300 m from any outline, a spot gets none (27 of the 48 lake spots had one on 7 December: the Hampstead ponds, the
Serpentine and some tarns have no outline). The page takes the day's dominant wind direction to the nearest of the
eight and says one line under the cells: "Lake shore. Forecast wind from the north, across 5.2 km of water to here.
The north shore is sheltered." or, under 100 m of water upwind, "Forecast wind from the south, off the land here. The
north shore takes it." The outing's wind tile says only the part about the spot ("5.2 km of water upwind",
"Sheltered shore here"), since its tiles are three to a row on a phone. Not said under 20 km/h (Beaufort 4) for the
day's strongest wind: below that the wind is light and its averaged direction says little. Geometry only: no wave
height or "chop", since no lake wave measurement exists to check one against.

**What it is not.** No score and no overall verdict, as "Conditions for your outing" says. None of the three is part of
the pollution level, and none is a verdict on the swim: no "safe", no "calm", no "rough".

**Layout.** Thunder and UV take two more cells, so a river spot can now have seven. From 620 px seven run three then
four; under the photo on a wide screen, three then two and two (`preview.css`). The shore line is a sentence, not a
cell, so it never leaves one cell beside an empty space. The redesign is light only ("Light only", above), so a dark
preference changes nothing here.

**Checked:** headless Chrome at 320 and 390 px, light and dark preference, on the live forecast of 7 December with the
lake shores from the outlines and thunder, UV and direction set by hand on three places (the live file predates them).
No sideways scroll at either width. `tests/site_weather_lines.test.cjs`, `tests/test_weather_day_lines.py`. Not
checked: Safari, a real phone, a day where Open-Meteo itself returned a thunderstorm code.

## No shore is called sheltered (21 December 2026, reversing)

**Reversing** part of "Thunder, UV and the sheltered shore", above. The site no longer says that a lake shore is sheltered
or that a shore "takes" the wind. It says which way the wind is forecast to come from, and how much open water it
crosses to the spot.

| | Before | Now |
|---|---|---|
| Water upwind | "Forecast wind from the north, across 5.2 km of water to here. The north shore is sheltered." | "Forecast wind from the north, across 5.2 km of water to here." |
| Land upwind | "Forecast wind from the south, off the land here. The north shore takes it." | "Forecast wind from the south, off the land here." |
| Outing's wind tile, land upwind | "Sheltered shore here" | "Wind off the land here" |

**Why.** An estimate of shelter from lake shape and hills failed its test on four lake buoys. At Bassenthwaite, wind
from over high land reached the buoy stronger than the area's own wind. The old line used open water alone, which that
test did not judge at a shore, so it was never shown to be right. A reader could also take "sheltered" as "safe", and
wind off the land pushes floats and boards away from the shore.

**Unchanged.** The wind, gust and direction figures, the 20 km/h floor and where the line sits. A guide fact that repeats an
organiser's own words, with its source, stays as it is.

## River cloudiness in the conditions (7 December 2026)

**New.** The observation BROWN-WATER names after its forecast reads failed (`docs/BROWN-WATER-2026-12.md`): how cloudy
the river is today, from an Environment Agency turbidity sensor on the spot's own river, against that sensor's own
usual. Data: `build_site.attach_clarity`, `clarity` on the spot (`docs/SONDE-READINGS-CONTRACT-v1.md`, version 1.1).
Words: `experience.js`, `clarityNow` and `clarityLine`, shared by both pages.

- **The line.** "Cloudier than usual for this river today (EA sensor 7.5 km upstream, 08:15). Not a bacteria test."
  The other two words are "Clearer than usual" and "About as cloudy as usual". The time is the reading's, in UK time,
  with the weekday when it is not today's. "At the spot" for a sensor within 0.25 km along the river.
- **Where.** The classic page: under the River level cell in its small type, after the Thames stream line (`.csub`),
  as that line is (**already decided** for readings beside the level: "Conditions gives the river level", 4 December,
  and the Thames stream line). The redesign: a "River cloudiness" row in today's Conditions after River level, the
  word as the value and the sensor and time as the note. Today only.
- **Old or missing.** Over a day old when the page is read, or no reading: "River cloudiness: no current reading (EA
  sensor 7.4 km upstream, last read Sun 14:05)", as the river level says it has none (**already decided**). A sensor
  with no usual, because it sent too little in the last 30 days, gets no line: a dead sensor is not news to a swimmer.
- **Never a forecast.** No word about a later day, and nothing like "will run muddy": BROWN-WATER's rain-only reads
  failed as a forecast. The redesign's later days have no row.
- **Never part of the level, and never about bacteria** beyond saying it is not a bacteria test. No colour, band or
  advice. "Clearer" is not "clean", and nothing says the water is fit to swim in.
- **The rule for "usual" and the words** is the contract's: the sensor's median daily median over the 30 days before
  yesterday, cloudier at twice usual and 10 NTU above it, clearer at half and 2 NTU below.
- **Who gets it, 7 December.** 4 of 93 river spots have a sensor under the ammonium tile's rule: Dosthill (a word
  today), Dedham (no current reading), Ludlow and Shrewsbury (quiet, no line). The 11 turbidity-only stations add none.
  Respryn Bridge's sensor is 1.3 km downstream; letting it count would reverse the tile's rule (**reversing**, so
  left to Ethan).

**Checked:** headless Chrome on the live place pages of 7 December with this branch's `experience.js` and
`preview/model.js` and the real run's `clarity` blocks (`docs/screenshots/river-cloudiness-2026-12/`): River Tame,
Dosthill at 320 and 390 px, as run ("About as cloudy as usual") and with the word set to "cloudier" in a copy of the
data; River Stour, Dedham ("No current reading"). No sideways scroll at either width. Six conditions sit three rows of
two on a phone. A dark preference changes nothing: the site is light only (**already decided**, "Light only").
`tests/site_clarity.test.cjs` (the words, the age rule, both pages, the level unchanged) and `tests/test_sondes.py`.
Not checked: Safari, a screen reader, a real phone, the classic page in a browser (its line is checked in Node).

## The frame fills the screen (7 December 2026)

Ethan, 7 December 2026: the design "doesn't even fit the full screen". Measured on the live site the same day in
headless Chrome at 1,280 x 800, 1,440 x 900, 1,920 x 1,080, 2,560 x 1,440, 768 x 1,024 and 390 x 844, on the home page,
the map, Wharfe at Burnsall, Ainsdale's bathing water page, Coverage, Method and Accuracy:

- Every page was a fixed column in the middle of the screen, under a header that ran edge to edge. The home page, the
  map, a place's page and the foot were 1,184 px at most (`.home-body`, `.place`, `.foot` in `preview.css`), the prose
  pages 1,180 px (`main.doc.wide` in `page.css`), and a bathing water's page 720 px (`main.doc`). At 1,920 px that is
  62%, 62% and 37% of the screen; at 2,560 px, 46%, 46% and 28%.
- The map was two thirds of the 1,184 px column and 640 px tall at most (`.map-slot`, `min(66vh, 640px)`): 725 x 640 px
  on a 1,920 x 1,080 screen and on a 2,560 x 1,440 one.
- Nothing scrolled sideways at any size, and at 768 and 390 px every page used 88% to 96% of the width. The fault is a
  wide screen's.

What changed. All of it is from 960 px unless it says otherwise. At 768 and 390 px every page measured is the same
height and width as before, except a bathing water's page (item 10).

1. **One frame, 1,600 px, for the redesign and the prose pages.** Reverses the 1,180 px frame "Layout" gave About and
   the foot, which "About on the wide frame" and each wide-frame entry after it followed, and the redesign's 1,184 px, which
   was never recorded here (the earlier app's was 1,320 px: "The spot page on a desktop", 1 November). Why: measured,
   the old frame was 62% of a 1,920 px screen. The frame is the screen less its 32 px gutters up to 1,664 px, and
   1,600 px past that: 83% of 1,920 px, and 62.5% of 2,560 px on purpose. A row of places or a section's rule across
   2,500 px is hard to read along, and the text's 720 px measure does not change. `preview.css` names it `--frame`;
   `page.css` writes the number, since its tokens must match the classic app's (`tests/test_design_tokens.py`);
   `tests/test_site_frame.py` holds the two equal.
2. **The header's mark and links on the frame's edges.** New. Before, at 1,920 px the mark sat 368 px left of the page
   under it. Over the map, which runs to the gutters, the header keeps the gutters too.
3. **The map fills the window.** Restores a rule the earlier app had ("Layout", 20 October: the map "the screen's height
   less the header and two 24 px gaps, never under 480 px"), which the redesign did not carry over. The map takes the
   width less the gutters and its key's 320 px column, and the height to the screen's foot less a 24 px gap, never under
   480 px. The key's column scrolls on its own when it is longer. 864 x 646 px at 1,280 x 800, 1,024 x 746 at 1,440 x
   900, 1,504 x 926 at 1,920 x 1,080 and 2,144 x 1,286 at 2,560 x 1,440 (725 px wide and 528, 594, 640 and 640 tall
   before). The foot is under the first screen.
4. **The home page's areas fill their row**, each at least 240 px: four at 1,280 px, five at 1,440, six on the full
   frame. New. They were four at every width.
5. **The home page's places two to a row from 1,100 px and three from 1,400**, nearest first along each row, the hairline
   under each column's last place. Extends "Elsewhere across the frame" ("A place's page on a wide screen", 5 December,
   item 3). Saved and Plan a swim keep their 720 and 560 px columns, at the frame's left edge: they are forms, read down.
6. **Elsewhere three to a row from 1,400 px.** Extends the same item 3.
7. **A place's conditions under its answer from 1,400 px, beside the photo.** Reverses part of item 4 of "A place's page
   on a wide screen" (5 December: "Under the photo, from 960 px"). Why: at 1,920 px, with the conditions under the
   photo, the answer's column ended 350 px above the photo's. Under the answer they take the rows they have without a
   photo: four in a row, three or six in rows of three, five as three and two, seven ("Thunder, UV and the sheltered
   shore", above) as three and four. From 960 to 1,399 px nothing changes.
8. **On a prose page from 1,400 px, the rail at the frame's right edge, 280 px, and the text column the rest.** Partly
   reverses "the text at 720 px with an 'On this page' rail beside it" ("About on the wide frame"). The 720 px measure
   is kept: paragraphs, lists, h3s, notes and captions are 720 px at most, while a section's ink rule, its tables,
   figures and rows run across. Before, the text and its rail were 1,116 px in the middle, 58% of a 1,920 px screen.
   From 1,100 to 1,399 px, as before.
9. **"In short" (Method, Testing, the data feed) puts its points side by side from 1,400 px**, each at least 300 px.
   New. Across 1,600 px each point was two lines of about 100 characters.
10. **A bathing water's page on the wide frame.** Already decided, extended: "About on the wide frame" said the other
    prose pages would follow, and thirteen have. The name, its line and the opening words are the opening, at 720 px; the
    sections are the text, with an "On this page" rail from 1,100 px on a page of four sections or more, as on the
    other prose pages ("Six prose pages on the wide frame"). The build writes the rail (`water_pages.framed`), from the
    page's own headings, since the page is written once a build; Terms and Privacy build theirs in the browser because
    switches add sections to them. A heading gets an id from its words, and `#tide`, which Coverage links to, is kept.
    The page's `<base href="../../">` would send a bare `#id` to the home page, so each rail link carries the page's own
    path. Section headings are 30 px under an ink rule at every width, as on every wide prose page ("About on the wide
    frame", reversing "Type"). That makes the page longer: 4,831 to 5,285 px at 390 px, 3,904 to 4,227 at 768, and 3,846
    to 4,087 at 1,920. The words and their order are unchanged.

**Page height at 1,920 x 1,080, before and after:** home 1,998 and 1,698 px; Wharfe at Burnsall 4,761 and 4,596;
Coverage 2,895 and 2,856; Method 20,511 and 20,304; Accuracy 20,582 and 19,410; Ainsdale 3,846 and 4,087 (item 10).

**Checked:** headless Chrome on the live pages of 7 December 2026 with this change's `preview.css` and `page.css` served
in place of the live ones, and Ainsdale's live page put through `water_pages.framed` and the template's new rule; the
seven pages at the six sizes above, with a light and a dark preference. The site is light only ("Light only"), so a
dark preference draws the same page. No page scrolls sideways at any size, before or after. Not checked: Safari,
Firefox, a screen reader, a real phone, a full local build. `tests/test_site_frame.py` holds the frame, the header, the
map's fill and the bathing water page's rail. The first screens before and after, one sheet a size in light and
dark: `docs/frame-2026-12/`.

## A dated satellite reading of a lake's surface (15 December 2026, off until Ethan switches it on)

Ethan, 14 December, relayed: "Yes, do both" (the dated satellite reading, and a 2027 test of a fresh-reading
correction). An observation, not a forecast: #964's verdict ("too few to judge") and #971's (L4-sat does not pass)
stand. Rules and the reasons for them: [LAKE-SAT-READING-2026-12](LAKE-SAT-READING-2026-12.md). Data:
`build_site.attach_lake_sat`, `lake_sat` on a lake spot. Words: `model.js`, `lakeSatSaid`. Switch: `DIPCAST_LAKE_SAT=1`
(**new**), which Ethan adds to `site.yml` and sets.

- **The line.** "Satellite reading. 7 °C at the lake surface on Sunday 23 November (Landsat). In October to April it
  has been checked against EA water samples on only 13 days, when it read about 0.6 °C colder. Not part of the
  estimate. Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey." From May to September the
  middle sentence is "In May to September it reads about 0.9 °C warmer than EA water samples taken the same day, and
  within about 3 °C of them 9 times in 10."
- **Where.** A full-width line under today's Conditions grid, before the Lake shore line, in the same form (**already
  decided** for a lake's own line under the cells: "Thunder, UV and the sheltered shore", 7 December). A tile after
  Water was tried first and dropped: at 375 px the half-width tile ran to 15 lines beside a nearly empty Lake level
  tile.
- **Whole degrees and the day named** (**already decided**: "Water temperature", 3 October, and #964's statement).
  **Today only**, like the other readings in Conditions (**already decided**: "Conditions gives the river level", 4
  December; "River cloudiness in the conditions", 7 December).
- **At most 14 days old**, the image date to the page's own day; the page checks again, so an old page shows none
  (**already decided** in #964's statement, section 4; kept with the measurements in the rules file).
- **Missing imagery is not a reading** (**already decided**, AGENTS.md and #964). No line, and nothing said about
  why: never "cloudy", "no reading" or a guess.
- **The gap in the line itself, by season** (**new**): #964's summer figure for an image taken May to September, its
  13 winter days for one taken October to April. The pooled figure is not used, since it would call a winter reading
  warmer. The sea temperature line puts its check's error beside the figure the same way (**already decided**, "Sea
  temperature on an English beach").
- **Never mixed in** (**new**): the Water row, the cold-water line, the picture, the text to copy and the swim journal
  read only the estimate or the sensor, as before. A satellite reading under 15 °C does not bring the cold-water line.
- **No colour, band, verdict or "safe"** (**already decided** for every figure beside the level).
- **The credit in the line**, in USGS's own words (**new**).
- **Who can get it.** 25 of the 37 lake places map to one of 17 WFD outlines (#964); the other 12 never show it. On 14
  December none would: the newest clear readings were of 16 to 23 November.

**Checked:** the in-app browser at 375 × 812 and at desktop width, on a copy of the live site of 14 December 21:57
with this branch's `model.js` and `app.js` and a made-up reading at Ullswater, Glenridding (5 °C on 8 December),
since no real reading was under 14 days old. The line sits under the tiles, five lines on a phone; Tuesday's view has
none; no script errors (the copy's 404s are files it did not copy). Node tests (`site_lake_sat.test.cjs`) and the
build's (`test_lake_sat_build.py`). Not checked: a full build with the switch on, Safari, a screen reader.

## Sea temperature on an English beach (7 December 2026)

Ethan, 7 December, after the SEA-TEMP check failed (1.60 °C against a bar of 1.5): "i want to add the sea temp/ even if
error is a tiny bit above our arbiturary cut off value".

- **Reversing** the statement's fail path ([SEA-TEMPERATURE-CHECK-2026-12](SEA-TEMPERATURE-CHECK-2026-12.md), "What
  ships": "On a fail: no page code"). Why: the owner judged a figure typically within 1.6 °C useful to a swimmer
  choosing a wetsuit, provided the error is said beside it. The verdict stays a fail and the bar is not moved.
- **Reversing at 368 waters** the provisional air-curve line (#541) on English coastal rows and pages. The sea model's
  figure takes its place there. Estuaries and the other four directories keep the provisional line (**already
  decided** by the check: estuaries 1.76 °C, and the EA archive covers England only).
- **The line.** "Sea about 10 °C on Tue 8 Dec (Copernicus sea model, its day average under 1 km off this beach; not
  measured at the beach). Next days: Wed 11 °C, Thu 11 °C. In a check against EA beach samples it was typically
  within 1.6 °C, and often about 1.5 °C colder than the shore in May and June." Whole degrees, the day named and
  dated, as the water temperature line already is (**already decided**, "Water temperature"). Up to five days. "Sea",
  not "Water": it is the sea a square out, not the water at the shore (**new**).
- **The error sits in the line itself** (**new**): the check found the model colder than the shore in spring
  and early summer, which a swimmer acting on the figure needs to know. The page's notes give the check's numbers,
  that it missed the bar, and the Copernicus credit with its DOI, as the licence asks. The coverage page's opening
  says the same in one sentence beside the tide's credit.
- **No level, no colour, no verdict** (**already decided**). The word "safe" is kept out, and the note says the figure
  says nothing about whether to swim.
- **Old or missing.** The build reads a daily file that a job on Ethan's Mac uploads to the repository's `sea-temp`
  release (`docs/SEA-TEMP-DAILY-FETCH.md`; `DIPCAST_SEA_TEMP` points elsewhere, `off` reads nothing). Missing, over
  48 hours old or without today: the provisional line shows, as it did before (**new**). No stale sea figure is shown.

## Waves forecast on an English beach's page (15 December 2026)

WAVES ([check](WAVES-AHEAD-2026-12.md)): the Copernicus wave model's daytime wave height, today and on the days that
pass, behind `DIPCAST_WAVES_AHEAD` (off). Nothing shows until a check passes (`data/research/waves/passed.json`).

- **New: a "Waves forecast" tile**, after "Waves at the nearest buoy". It leads with today's figure ("0.8 m", **already
  decided**: "Every tile leads with a figure", 9 December), then the line "Tue 15 Dec: about 0.8 m at its roughest,
  7am to 7pm. Wed 1.2 m, Thu 1.5 m." with only the days that passed. Its sheet says what the figure is, that it is a
  model square near the beach and not measured there, that a bay, pier or harbour can be much calmer, that single waves
  can be up to twice the figure, and that it says nothing about whether to swim, with the Copernicus credit and DOI.
- **A separate tile, not the buoy tile** (**new**): the buoy tile is a measurement with its own three-hour rule
  (**already decided**, "Wave buoy readings on a beach's page", 11 December). Mixing a model figure into it would blur
  which is measured. Both can show on the 66 pages that have a buoy within 25 km.
- **The day's roughest hour, 7am to 7pm** (**new**): a swimmer's day, and the hour that matters for getting in and out.
  One decimal, as the buoy tile.
- **No level, colour or verdict** (**already decided** for the buoy tile and the sea temperature). No "calm" or
  "rough" word.
- **368 English coastal waters only** (**new**): the beaches with the sea temperature; the buoys checked are English.
- **No after-midnight script** (**new**): the tile names its first day by date, so a page read after midnight shows a
  dated past day rather than calling it today. The sea tile's script could be reused later if that reads badly.

## Sea temperature on the next days (14 December 2026)

SEA-LEADS ([check](SEA-TEMP-LEADS-2026-12.md)) scored the days after today on the sea line: days 1 and 2 pass, days 3
to 5 fail (a figure read 3 or more days early adds more than a quarter degree, mostly in spring).

- **New: a switch, `DIPCAST_SEA_TEMP_AHEAD`, off by default.** On, the line gives today and the next 2 days, and ends
  "The days after today are the model's forecast; a check found figures read 1 or 2 days early typically within 1.7
  to 1.8 °C." The same words go to the page's after-midnight script. Off, nothing changes.
- **Reversing, when switched on:** "Up to five days" in "Sea temperature on an English beach" (7 December). Why: days
  3 and 4 were shown without a check, and the check now says they add error a reader would notice. Today's figure
  and its error sentence are unchanged (**already decided**, 7 December).
- **Already decided:** whole degrees, the day named, no level, colour or verdict, the word "safe" kept out (7
  December). The tile ("Today. Modelled about 2 km off ...") is unchanged; it shows only today.
- **Not new:** no five-day row or chart. The two days stay in the sentence, as the line already lists its days. A
  separate day row would be a layout change for the beach page, which another session is changing now.

## When the sea-temp release has no file (15 December 2026)

On 14 December the job deleted the old `sea_temp.json` and then lost its connection: every English beach page lost its
sea line for a day. The job now never removes the old file before the new one is on the release
(`docs/SEA-TEMP-DAILY-FETCH.md`, "The release is never left empty"), and the build keeps the last good file.

- **Already decided:** the 48-hour rule ("Sea temperature on an English beach", 7 December, "Old or missing"). A kept
  file is used under the same rule, so the page shows nothing it could not have shown had the release kept yesterday's
  file. Over 48 hours old: the provisional line, as before.
- **New: the file's day is said when it is earlier than the build's.** The line reads "(Copernicus sea model, its day
  average under 1 km off this beach, as its forecast stood on Mon 14 Dec; not measured at the beach)", and the tile's
  face adds "From its forecast of Mon 14 Dec." This also shows on builds between midnight and the 06:30 run, which
  used the day before's file without saying so. Why: today's figure from yesterday's file is a forecast one day further
  ahead than usual, and a reader comparing pages should be able to see that.
- **New: no day at a lead the page does not already use.** Days are counted from the file's own day: from yesterday's
  file the sea line gives four days, not five, and with `DIPCAST_SEA_TEMP_AHEAD` on it gives today and tomorrow (days 1
  and 2, which SEA-LEADS passed), not three.
- **Correcting** "Waves forecast on an English beach's page" (15 December, off): the wave tile counts leads from the
  file's day too. Today from yesterday's file is a day-1 forecast, which WAVES has not passed, so the tile shows nothing
  until the morning's file arrives. Before this, an overnight build would have shown it as if checked.
- **Not new:** no level, colour or verdict; no "stale" or "old" badge. The day named in words is enough, as the
  forecast's own "issued" line already does on a place's page.

## The map's overflow popup links its record and the places it is counted at (7 December 2026)

From the review of Surfers Against Sewage's "Is it safe to swim?" map on 7 December. Their map is where most
people look first, and an overflow there is a dot with a status. Ours was the same: name, status, company. The
record page (31 October) was reached only from a spot's page.

- **New.** On the home map, an overflow with a record page (an id like `UUP00804`) gets two more lines under the
  company: "Counted in the forecast at Windermere, Rayrigg Meadow; Windermere, Millerground Landing; Windermere,
  Lakeside YMCA and 2 more." and "This overflow's record". Each place links to its page for the day the map shows.
  At most three places are named, nearest first, then "and N more". On a place's own map the popup gets the record
  link only, since the reader is already on the place.
- **New: "Counted in the forecast at", not "downstream".** A lake overflow reaches places across the lake, which
  "downstream" misdescribes. The places are the ones whose forecast includes the overflow, as on the record page's
  list.
- **New: data.** The overflow tiles (`data/overflows/<x>-<y>.json`) carry a `spots` list on the 1,413 overflows that
  have one (56 kB across all tiles before compression, on the build of 7 December). `overflow_spots` in
  `scripts/build_site.py` takes it from `overflow_reach.gather`, which the record pages also use, so the two cannot
  disagree. `gather` and the id pattern moved out of `overflow_record` and `profile` into that small module because
  the tiles are written in the forecast half of the build, which may not import a module that reads page sources
  (`tests/test_page_only.py`). An overflow with no record page gets no new lines.
- **Already decided, kept.** The plain name first and the company's name on its own line (6 October); neutral words
  (31 October); links in the popup in the body face, underlined, as every other link.

**Checked:** the redesign's map served over the live site's data with the new tiles, in the browser pane at phone
and desktop widths: the Glebe Road popup reads as above and its record link opens `overflow/UUP00804/`.
`tests/site_preview.test.cjs` covers the wording (one place, three, "and 2 more", none) and the record link;
`tests/test_site_pages.py` covers the tile's list. Not checked: Safari, a real phone.

## The app look (8 December 2026)

Ethan on the site as it stood, on his Mac: "very zoomed out", "unintuitive", "information / wording overload", "not
that friendly to engage with", and "looks like ai slop, with ai font and ai writing", "reads like a slop pdf". What he
asked for: "a clean site with clear friendly information", "like apple weather or instagram". He saw a mockup first
("defintely the right direction lets polish further and then build it") and picked the typeface (Figtree).

This section covers the swimmer pages (`src/dipcast/site/preview/`: home, an area, a place, Saved, Plan, Map) and,
under "The prose pages", every page that reads `page.css`. The older app at `classic/` is not changed.

What a page says is the same. No level, action sentence, figure or caveat is reworded, and none is removed. What
changes is how much is on the page before a reader asks for it.

### Reversed

Each of these was decided earlier in this file. Ethan's words above are the reason for all of them.

- **One typeface, Figtree** (reverses "Type": Source Serif 4 headings over Source Sans 3). Served from this site
  (`fonts/Figtree-latin.woff2`, 20 KB, SIL Open Font License, the Latin subset Google Fonts serves). A heading is the
  text face at 700. The page loads one font file where it loaded two.
- **A cool grey-white page, `#f2f5f6`, with white tiles** (reverses "Colour": the warm paper `#f6f4ee` and "at most
  one white surface"). Ink `#0f1c23`, muted `#56666f`, teal `#0b6e78`.
- **A light bar** (reverses the slate bar `#3d5b5d`): white at 78% over the page with a blur, the page's own ink on
  it. From 960 px it stays at the top of the window.
- **Brighter level colours** (reverses moss, ochre, rust and brick): `#2f9e5f`, `#d8980a`, `#e2622b`, `#c2302f`, and
  teal `#2c9f9a` for no monitored overflow upstream. The words use darker shades. Computed contrast of the word shades:
  5.3:1 or more on the page and 5.8:1 or more on a tile. Muted text is 5.4:1 on the page, links 5.5:1.
- **Three corner sizes** (reverses "one corner radius", 8 px): 12 px for a control, 18 px for a tile, 24 px for a
  photo and a sheet. Still no pills, no shadows, no gradients, no capitals for labels: the test that bans them stands.
- **A 1,120 px frame** (reverses "The frame fills the screen", 7 December 2026, 1,600 px, for these pages). The wide
  frame is what read as zoomed out: 15 px text across 1,600 px. The map view still fills the window.
- **Larger type.** The six sizes stay (the level is 40 px, a title 44 px) and five are added as tokens: 12 px for a
  day's word on a phone's strip, 22 px for a condition's figure, 24 px for a sheet's title, 30 px for a tile's figure,
  52 px for the home page's question.
- **A place's sections are tiles, and their contents open in a sheet** (reverses the open two-column page of
  "A place's page on a wide screen", 5 December 2026, and extends the phone's folded headings to every width). Shut, a
  tile shows its name, one figure and one line: "Behind the level" shows the modelled score on its scale, "Upstream"
  shows how many overflows are discharging and a small line of them. Opened, the same contents as before are in a
  panel on the right (520 px), or from the bottom on a phone. One sheet at a time. Escape, the close button and a
  click outside shut it, and focus goes back to the tile. Printed, every section is whole.
- **An area's places are photo cards** (reverses the rows of the list; the home page's areas were cards already):
  two to a row on a phone, four at 1,120 px. A place's card keeps its name, its level in words and its five-day
  marks. In a sheet a list is rows, as before.
- **The conditions are tiles** in one row on a wide screen, two to a row on a phone.
- **The spill map is a tile**, 380 px tall on a wide screen.

### Kept

- **already decided:** the level always with the word "risk"; nothing called safe or clean; "No monitored overflow
  upstream" in teal and never counted as low; the action sentences are `levels.js`'s; a level is never colour alone
  (every dot has its word beside or under it); one date through the page; the order of a place's sections.
- **already decided:** "What each figure was tested on" opens in place. "Your swims" is never folded.

### Checked

In the built-in browser against `scripts/preview_redesign.py` with the live site's data of 8 December 2026:

- 1,440 x 900: home, Yorkshire, River Wharfe at Burnsall (low risk, with a photo), "Behind the level" and "Upstream"
  open; Wharfe at Cromwheel (rated poor, high risk); Janet's Foss (no monitored overflow upstream); Plan, Saved and
  the map view, each as it opens. The Elsewhere, record, place and swimmers sheets open, and Escape shuts a sheet
  and returns focus to its tile. No console errors.
- 375 x 812: the same place and both lists, "Behind the level" open as a bottom sheet, the day strip stuck to the top.
- `node --test tests/*.cjs`: 1,318 pass. The Python tests for the site's pages: 762 pass.

### Not checked

- A place with no photo, a point picked on the map, a plan with results, a Saved page with places on it, and the
  "Explore the evidence" sheet.
- A real iPhone, and Safari on a Mac. The bar's blur needs `backdrop-filter`.
- Lighthouse. One font file is smaller than two, but the home page now shows a photo per area.
- A screen reader on the sheets. The markup is a section with a heading button (`aria-expanded`), not a dialog.

### The prose pages (8 December 2026, the same day)

Ethan, on being told the prose pages still had the old look: "yes prose pages, ensure everything we build is
intentional and useful". So each change here has a reason, and what had none was left out.

Changed, in `page.css` and the pages that read it (About, Accuracy, Method, For organisations, Research, Feedback,
Terms, Privacy, the beach pages, the tools, 404):

- **The same look, held by a test.** The typeface, page, ink, teal, bar, level colours, corner and the four text sizes
  are the swimmer pages' values. `tests/test_design_tokens.py` compares the two stylesheets token by token (it compared
  `page.css` with the older app before). Reason: a reader who follows "Accuracy" from a place should not land on
  another site.
- **The header** is the swimmer pages' bar: ink on glass, the current page on a tint. Reverses the slate bar and the
  white underline.
- **A 1,120 px frame** for the wide pages (reverses 1,600 px, "The frame fills the screen"; they were drawn at
  1,180 px until 7 December, so their rails and columns fit).
- **One font file per page.** Each page preloaded two (Source Sans 3, Source Serif 4) and now preloads Figtree alone.
- **The browser's bar** (`theme-color`, and the installed app's manifest) takes the page's colour, since the header no
  longer has one of its own.
- **The map's dots** (`preview/map.js`) take the new level colours. They were left on the old ones by the first
  commit, so the map and its key disagreed.
- **Terms** names Figtree in its line on the typefaces. `fonts/LICENSE.txt` holds all three licences.

Left as it was, on purpose:

- **The header scrolls away on these pages** and stays put on the swimmer pages. These are pages to read, several keep
  a contents rail stuck to the top of the window, and a second stuck bar would take 52 px from the text.
- **Hairlines, not tiles.** A report's sections stay under rules. Tiles are for a figure a reader acts on; a page of
  prose in boxes is the look this file set out to remove ("Rules for changes", 3).
- **Title and figure sizes** (36 px and 30 px). The 40 px level is the swimmer pages' answer, and these pages have
  none.
- **No italic file.** Three phrases on the site are italic (two titles, one emphasis). The browser slants them.
- **The Research Lab's own dark pages** and **the older app at `classic/`**. The older app keeps the Source typefaces
  and its slate bar; it holds the same token names with its own values.
- **The words.** Accuracy and Method are long. Shortening them is an edit of what the site claims, not a restyle, and
  is not done here.

Checked in the browser, on the live site's built pages served with this stylesheet: About, Accuracy, Method, Coasts,
For organisations, Feedback, Research, the Lab's opening and one beach page (Ainsdale) at 1,440 x 900; About and
Accuracy at 375 x 812; the map view's dots. Not checked: Terms, Privacy, the tools (sign, embed, organisers, sampling
planner), 404, print.

### Not done

- **A reader with scripts off** sees each tile's name and line on a built page, and cannot open it. Before this the
  built page had every section open from 620 px.
- **Share cards** (`src/dipcast/cards.py`) still draw with the Source typefaces.

### The answer is one card (8 December 2026, after the merge)

Ethan, with a screenshot of a place's answer on the live site: "this area doesnt look polished". What was wrong
(**new**, my reading of the screenshot): the dot was a brighter green than the words beside it, so the level read as
two marks; five lines in four sizes sat loose on the page with nothing holding them; the link to places nearby ran on
from the end of a sentence; and the issue line floated between the answer and the buttons.

- **One card.** The date, the level, the reason, what to do and the issue line are on one tile, 24 px corners.
- **Tinted with the level's colour**, 6 to 8% over white, with a border of the same colour at about a quarter. The
  level can be read from the card before the words. The words keep their own shade. Computed contrast on the tints:
  5.4:1 or more for the level's words (5.8:1 or more on white), 5.4:1 or more for muted text and links. A browser without `:has()` or `color-mix()` shows a white tile.
- **The dot is the words' colour** and smaller (0.4 em), so the level is one mark.
- **"Compare places nearby" is on its own line**, in the link colour at 600, under the sentence it followed.
- **The issue line is the card's foot**, under a hairline.
- **already decided, kept:** every word, the order, a raised level's white action box, and on a phone the action
  sentence on the first screen (measured at 390 x 844 on River Lune at Devil's Bridge, a three-line title: the
  sentence ends at 735 px and the tab bar starts at 787 px).

Checked at 1,440 x 900 and on a phone: low (Lune at Devil's Bridge), moderate (Eden at Lazonby), rated poor
(Cromwheel), no monitored overflow (Janet's Foss). Not checked: very high, a point picked on the map, Safari.

**The level is two lines and a scale (8 December 2026, Ethan's pick from four mockups).** The level word is 28 px
(26 px on a phone), down from 40 px, and "from sewage spills" sits under it at 15 px. The tint already says which
level it is, so the words did not need to be the biggest thing on the page. The heading's words and order are the
model's and unchanged: a screen reader still hears "Low risk from sewage spills".

Under the heading, four steps (Low, Moderate, High, Very high) are filled up to the day's level, in that level's
colour, with the day's own word in ink. The steps follow the level, not the score, because a poor rating can set
the level whatever the score. A place with no monitored overflow has no level, so it gets no scale: an empty scale
would read as "below low". The scale is `aria-hidden` because the heading says the same thing in words.

## Tide times at the nearest gauge (8 December 2026)

Ethan, 8 December 2026, on tide-v2's read ([TIDE-TIMES](TIDE-TIMES-2026-12.md)): "Yes, build it", to showing a beach
page the nearest tide gauge's high and low water, by name and distance. The read supports times at a gauge (the model's
tide moved by the gauge's own offset passed on unseen days at 31 of 35 national gauges and 16 of 17 Irish ones), not at
a beach (a correction carried to another gauge 10 km away held at half of them).

- **Reversing** tide-v1's and tide-v2's "nothing goes on the pages". Why: the owner judged a gauge's times, named as
  the gauge's, useful to a swimmer planning around the tide. The verdicts stand: tide-v1 fails, tide-v2 is
  inconclusive, and no beach's own time is shown.
- **The section** (**new**), `<h2 id="tide-times">Tide times at the nearest gauge</h2>`, just before the tide's stream:
  "At the Dover tide gauge, under a mile north of this beach. These are the gauge's times, not this beach's." Then one
  row a day for the build's day and the next, dated: "Tue 8 Dec: high water about 02:10 and 14:30; low water about
  08:20 and 20:45". Local time (Irish time in Ireland), rounded to 5 minutes, "about" before each.
- **The note** (**new**) gives that gauge's own error on the unseen days ("typically within 6 minutes ... 9 times in 10
  within 17"), that the correction did not carry 10 km, "Tide only: wind and air pressure move the sea too", and "It
  says nothing about whether to swim" (**already decided**: the tide's stream note, 8 December). The readings' licence
  (Environment Agency, Open Government Licence; Marine Institute, CC BY 4.0) and the Copernicus credit with its DOI.
- **Distance in miles and a compass point** from the beach (**already decided**: `miles_said`, as Nearby says it).
- **Which beaches.** A beach with a sea square within 3 km (a tide-stream fit; tide-v1's beach rule), a national or
  Irish gauge that passed high water within 20 miles (**already decided** as a reach: Plan a swim's 20 miles; **new**
  here), and no scored gauge of any network that failed high water within 15 km (**already decided**: tide-v1's
  withholding rule). Low water only where the named gauge passed it and none within 15 km failed it. EA local gauges
  are not named: their own-offset share, 24 of 37, missed the 80% bar.
- **Gauge names.** A few network labels are changed for the page: "Howth Water Level 1" is Howth, "Bangor" is
  "Bangor, County Down", "Newport" is "Newport, South Wales", "St Marys" is "St Mary's, Isles of Scilly" (**new**).
- **No level, no colour, no verdict** (**already decided**).

**Reach on 8 December:** 440 of the 853 beaches with a sea square: England 181 (141 with low water), Republic of
Ireland 154, Wales 62, Scotland 30, Northern Ireland 13. 95 get nothing because a gauge within 15 km failed (Bournemouth,
the Solent, Weymouth's harbours, south Cornwall's inlets, East Anglia's sluices, Wexford, Portrush, Millport).

**Checked:** the build's times against the measured tide at six gauges from 5 to 8 December 2026, after the read's last
day: median errors of 3 to 11 minutes at high water and 3 to 10 at low water, 5 or 6 tides each (Leith, North Shields,
Dover, Newlyn, Milford Haven, Galway Port). `tests/test_tide_gauge.py` remakes the gauge file from the frozen files and
checks the code's hash, the gauges, the withholding, the times and the words.

## The foot, the menus and the pages, cut (8 December 2026)

Ethan on the redesign: "still a lot of useless stuff on the site", "lots of pages with no clear use case", "a lot of
menu clutter and drop down clutter". He approved all twelve cuts proposed that evening ("all twelve"). Each item below
is marked **new**, or **reversing** with the section it reverses and why. The Research Lab's restyle is its own PR.

### The bar and the header

- **More is gone; About takes its place** (**reversing** "One product in the bar" of 6 November, which made More a list
  of Accuracy, About, For organisations and Feedback, and "More is marked on its own pages" of 4 December). Why: a menu
  of four links behind a button was the clutter Ethan named, and About already links all four. The phone bar on every
  page is Today, Map, Plan, Saved and About (`build_site.phone_nav`, app.js `tabbar`), with About marked on About,
  Accuracy, For organisations and Feedback (`ABOUT_PAGES`). The header is Map, Plan a swim, Saved places and About
  (`SITE_LINKS`, app.js `SITE_ABOUT`). `MORE_LINKS`, `MORE_FALLBACK` and every `.more-menu` rule are deleted.
- **About lists the rest** (**new**): one line under its opening, How accurate is it?, How it is made, For
  organisations, Research and data, Every spot, Beaches, Wales, Scotland and Ireland, and Feedback.

### The foot

- **13 links to 8** (**reversing** "One foot, one opening" of 12 November). Why: a foot of 13 links was the menu clutter
  again. Kept: About SwimSignal, How accurate is it?, For organisations, Feedback, Terms of use, Privacy, Data credits,
  Source code (the swimmer pages leave out Data credits, as before: their credits fold is below). Gone: Method (linked
  from Accuracy and About), Every spot and Research and data (from About), Coasts, Wales, Scotland, Ireland and algae
  (from About, from a search that finds nothing and from a map tap outside the forecast), Request a spot (from
  Feedback's own form).
- **No sentence about the earlier version** in any foot (**reversing** "The switch" of 24 November, which said
  so on every page until classic/ could go).

### Pages

- **classic/ is gone** (**reversing** "The switch", which kept the app whole at `classic/` "until each thing only it has
  is in the redesign"). Why: Ethan asked for it in the twelve. Two things only it had go with it: keeping an outing for
  offline use and sending a plan as a picture. Its addresses (`classic/`, `classic/plan/`, `classic/saved/`,
  `classic/spot/<id>/`) are now noindex pages that open the same address without `classic/` (`write_classic_moved`).
- **The organisers' worked example** (`demo.html`) is folded into For organisations, **the data feed**
  (`data-feed.html`) into Data files and **the research catalogue** (`research-catalogue.html`) into Research and data
  (**reversing** "The organisers' worked example" of 2 November and "The data feed page" of 10 November, and the
  catalogue page of 31 October). Why: none had a reader of its own. The example repeated the tools For organisations
  links. The feed's facts that Data files lacked (builds a median 4.6 to 5.8 hours apart, Open-Meteo's free plan is
  non-commercial, who to email about a licence) are now one item in Data files' "In short". The catalogue repeated
  the register kept in `docs/`. Each old address is a noindex page that opens the new one (`MOVED`, `write_moved`),
  and none is in the sitemap. The catalogue file, `data/research/research_catalogue.json`, is still written and listed.
- **The coverage page keeps its official links only** (**reversing** "The coverage page" of 3 October and "The tide
  now, on a beach's row" of 5 December). Why: its five folded lists, about 900 rows, each repeated what the water's own
  page shows, and the search and the map find every water by name. A water's page now links the map for "More waters".
- **Overflow history stays** (**new**, and not what the twelve proposed). Item 10 was to delete `spot/<id>/profile/`
  once the record covered it. It does not: For organisations, the organisers' page and the spill durations viewer link
  its table of each overflow's spill days by year, and its CSV, which the record sheet does not have. Kept until the
  record carries them.
- **testing.html stays until 28 February 2027** (**already decided**: its own date).

### A place's page

- **The place's tile line drops "River level"** when that is all it would name (**new**). It says "How it is listed,
  and tools for groups." instead.
- **Elsewhere has no tile** (**reversing** "The app look" of 8 December, which made it one). Why: the answer card's
  "Compare places nearby" and "One lower-risk place nearby" already open it, and a tile below repeated them. It is
  now a sheet those buttons open (`sheet-only`). Escape and Close return focus to the button.
- **"What each figure was tested on" and "Explore the evidence" close the record's sheet** as two h3 sections
  (**reversing** their tiles in "The app look"). Why: three tiles about evidence were one subject.
- **No folds inside a sheet** (**new**). Why: the record's sheet held five folds inside a sheet, which is the
  "drop down clutter". A sheet opens every `<details>` in it (`unfold`), and on screen its summaries read as headings.
- **The home page loses the research line and the beaches line** (**new**). The beaches line still shows under a
  search that finds nothing.

### Checked

Both test suites (`node --test tests/*.cjs`, `pytest`). In the browser at 390 px and 1,440 px: the home page, Warleigh
Weir's page (every tile, the record sheet with no fold left shut, Elsewhere opened from the answer and closed with
Escape), About with its bar marked, coverage, and `demo.html#x` opening `clubs.html#x`.

## The Research Lab on the app look (8 December 2026)

Ethan, 8 December 2026: "the resrerach lab looks like ai slop we need to refine that". The same day the rest of the
site moved to the app look ("The app look", above). The Lab was the one part still on its own warm paper with grain,
a dark band behind every opening, corner ticks on every picture, a monospaced face for labels and a second bar of
nine links under the header. It read as a different site, and the tells were the ones in "Design taste": decoration
standing in for content.

What a page says is unchanged. No claim, figure, caveat or "exploratory" line is reworded or removed. The charts, the
maps and their data colours are unchanged, and every one still draws.

**Reversing "The Research Lab, and its manner on the rest of the site" (1 November 2026).** On 1 November Ethan chose
the Lab's look (paper, ink, serif headings, plates) as the reference for the deeper evidence. His words above are the
reason for each of these:

- **The site's page, not the Lab's paper.** `body.lab` is `--bg`. The warm `--paper`, `--card`, `--line` and `--rule`
  and the grain are gone. `--paper` is now white, the stroke that parts a mark from the land.
- **No dark opening.** An exhibit's title, question and answer sit on the page in ink. The title is the site's
  `--fs-title` (36 px, 30 on a phone), not 44. The question is muted at 20 px; the answer is the one bold line (500 on
  a phone, where some answers run to six lines). The picture or map beside it is a white tile with 18 px corners, as a
  place's map is. The order (title, question, answer, the figures behind it, the scope line, "Data as of") is
  **already decided** there and kept.
- **No corner ticks or ink frames.** Satellite plates and pictures have 18 px corners and no border. The front page's
  covers lost their ticks and the 56 px numeral printed over each.
- **No monospaced face.** `--font-mono` is the text face inside `body.lab`, so labels, log lines, legends and years are
  Figtree, with tabular digits where figures line up.
- **No bar of every exhibit.** The nine-link `labnav` is gone. The 1 November section recorded it as 1,305 px in a
  1,180 px frame with eight links, the last ones past the edge ("not yet decided"); at nine the first link was cut to
  "ace" at 1,440 px. An exhibit now has one link back over its title, "Research Lab" with a chevron. The what-if view's
  link is "Catchment workspace", the exhibit it opens from. The front page lists every exhibit and each exhibit's pager
  leads to the previous and next, so none is harder to reach.
- **Maps without a graticule or north arrow.** Grey land on white water, the marks carrying the colour. Degree labels
  and a north arrow on a map of England told a reader nothing they used. A map a reader works with keeps its scale
  bar, muted; a cover has none.
- **Hairlines, not ink rules.** Section heads, the pager and the foot sit under `--line`, as the prose pages do. A
  section keeps its number, in the text face, because pages cite sections ("section 3").
- **No callouts.** The bordered "Illustration" note on exhibit 2, the limit note on exhibit 5 and the claim under a
  satellite reading are plain muted paragraphs. The "May to September" and "weekly check" badges are words joined by a
  dot; "experimental" keeps its amber.
- **A chosen row is a teal tint**, not a rust bar down its left edge (the lake index, the bathing-water list).

**New:**

- **The front page's exhibits are tiles**, as an area is on the home page: a 4:3 cover, the name, one line and a meta
  line that now starts "Exhibit n", since pages cite exhibits by number. Three to a row at 1,440 px, two below 860 px,
  one on a phone.
- **The front page's "Data as of"** moved from the opening to under the exhibits, where seven dates no longer stand
  between a reader and the exhibits. A part past its refresh is still said, in amber, outside the fold (**already
  decided**, kept).
- **Cover colours drawn for white:** teal for the river and lake tests, ink filled or a dashed ring for samples or
  none, the forecast record's own red and amber, green for algae. The workspace cover shows its river and overflows
  without a land fill, since at that zoom the whole frame was land.
- The Lab's frame is the site's 1,120 px.

**Kept:** `--pick`, the rust for a selection and a flagged day on charts; the hatching for missing data; the overflow
red and river teal of exhibits 2 and 4; section numbers; the pager and "Back to the forecasts"; the foot and its links,
word for word.

**Checked**, on a local build of the Lab (`build_site.write_lab` with the site's `page.css`): all eleven pages at
1,440 x 900 in the browser pane, with maps and charts drawn and no console errors; all eleven at 390 x 844 in headless
Chrome with phone emulation, none wider than the screen; by eye on a phone, the front page and exhibits 1 to 7.
`tests/test_lab_build.py` now holds one link back on each exhibit and none on the front page. **Not checked:**
exhibits 8, 9 and the what-if view on a phone by eye, Safari, a screen reader, and the live build's own data (the
local build reads the committed files, so some counts differ from the live pages).

## Every tile leads with a figure (9 December 2026)

Ethan, 9 December 2026, on a screenshot of a place's tiles: "this is the kind of thing that just looks like bad
design, literlaly nonthingness". The record, the place, your swims and the reviews each showed a name and a sentence
about what was inside, such as "What people who have been here say." This reverses "one fixed sentence each" in "A
phone's place page as headings" (5 December 2026). It carries the rule of "The app look" (a tile is its name, one
figure and one line) to the tiles that had no figure, and to Saved and Plan.

### A place's tiles
- **The record here:** this month's spill days upstream ("28 of 93 days" in December), the twelve months as small
  columns with this month marked, the years counted and the month with the fewest. Each column is its share against
  the highest month's, so the year's shape shows even where every share is small. The sheet's own chart keeps its
  absolute scale.
  - Without a seasonal record: E. coli at the last sample and how many samples were over 900; then algae at the last
    check; then "Spill history upstream: Not held for this place", naming SEPA's samples where SEPA holds them.
  - "No samples, algae checks or spill history" only where the place has no daily forecast at all, so a SEPA place
    is never told it has no samples.
- **The place:** the bathing water rating on the four grades, Poor to Excellent, by the Environment Agency or SEPA.
  Else who can swim: the first sentence of a confirmed rules note or the access note, only when it is a whole
  sentence about swimming of 90 characters or fewer. Else the count of guide notes and their topics. Else "Who can
  swim: Not checked here", with "A listing is not a right to swim or a check that it is allowed." A swimmer's
  unconfirmed suggestion is never the headline.
- **Your swims:** the count logged here and the last date, or "None logged here yet", and always "Kept on this device
  only". It changes as soon as a swim is logged.
- **From swimmers:** the share who would swim here again, on a bar, with the count of reviews; else the count; else
  "None yet" and the invitation. While the reviews are being read it says so.

### Saved and Plan
- **Saved's sections are tiles** like a place's: the name small and grey, the figure, one line, then the controls.
  - Your places: how many are at low risk on the day shown, or "None saved yet" with a Find a place button.
  - Alerts: On, Off, or why not here (blocked in this browser, the Home Screen app only, not in an app's own
    browser, the offline copy turned off, not in this browser). With alerts on, how many places they cover.
  - Find a window: how many saved places have a low-risk day, with how the windows are found folded under the rows.
  - Share this list: how many places it holds. Swim journal: swims logged and the last one. Water-wise: four
    questions, or "4 of 4 right" and the day.
  - Compare keeps its sentence as a caption, since the table under it is the content.
- The journal, Water-wise and Find a window are the current site's own scripts. The figure is drawn only when the
  redesign asks (`JN_FACE`, `PP_FACE`, `fwSection(..., { face: true })`), so the current site's words do not change.
- **Plan with no start** said "Where do you start? Type a town, a village or the first half of a postcode above.",
  which repeated the search box. The areas with places at low risk are now tiles with their counts ("14 of 20 at low
  risk today"), under "Or start from an area".
- Home already led with figures (each area's places and how many are at low risk), so it is unchanged.

### Two faults found on the way
- **The tile rules caught the journal.** The rules for a shut tile (`section.sec`) and the layer that makes a whole
  tile its button (`.sec-h::before`) also matched the journal's form, the journal and Water-wise headings, and Find a
  window, which carry the class `sec` from the current site. On a place's page, "Log a swim" opened a heading with no
  fields under it: the rule that hides a shut tile's contents came on 5 December (49cb0b51), and the fault was seen in
  the local preview on 9 December. On Saved, the heading's layer covered "Find a place" and "What turning alerts on
  sends". Every tile rule and script selector now names `section.sec[data-sec]`, which only `foldSec` gives, and the
  layer belongs to `button.sec-h`.
- **No lookbehind.** The first-sentence pick was first written with a lookbehind, which Safari before 16.4 refuses,
  stopping the whole script. The existing test caught it before it shipped.

### Checked
In the browser pane at 375 px and 1,280 px: Ullswater, Ilkley, Loch Ness (SEPA), Buttermere, Frensham and Low Force;
Saved empty and with two places; Plan with no start; logging a swim on a place's page and the count changing.
`tests/site_preview_tile_faces.test.cjs` and `tests/site_preview_saved_faces.test.cjs` hold the faces, the fallbacks,
the current site's words unchanged, and the tile rules reaching only the tiles.

### Not checked
Safari and an iPhone by eye, a screen reader, alerts turned on (the pane blocks notifications), and a place with
reviews (the live service holds none).

## The Research Lab on a place's page, and the places on the Lab (11 December 2026)

The Lab sat apart from the swimmer pages. A place's page reached it only through a list at the foot of the record's
sheet, and an exhibit linked back only to the one place it showed. This joins them where an exhibit holds something a
swimmer can use at that place.

### A place's page
- **A "Research Lab" tile only where an exhibit holds a reading this page does not show** (**reversing**, in part,
  "The foot, the menus and the pages, cut", 8 December 2026, which put "Explore the evidence" inside the record's
  sheet because "three tiles about evidence were one subject"). Why: the 8 December list led with each exhibit's
  description; this tile leads with a reading taken at the place, as "Every tile leads with a figure" (9 December)
  asks. The readings are the satellite's last clear pass over the lake (exhibit 1) and the Environment Agency
  sampler's algae checks (exhibit 9). 18 lake bathing waters get the tile on today's data.
  - Face, with algae checks (all 18 today): "Algae checks", "21 of 125", "Visits when the Environment Agency's sampler
    saw algae, 2020 to 2026.", then a smaller line, "Last clear satellite pass: 30 Sept (how green the water looked,
    not a toxin test)." Changed on review the same day: the first version led with the pass's date, which is not a
    reading and was two months old on 11 December. The checks are a count a swimmer can weigh.
  - Face, with a pass and no checks (none today, kept for a lake that gains a pass first): "Satellite, last clear pass",
    the date, then "How green the water looked from space. Not a test for algae toxins." Out of season the line says
    "outside May to September, so experimental". No "greener or less green than usual": the lake observations contract
    allows that comparison but its file holds no field for it, and the site does not work one out on its own.
  - Its sheet is "Explore the evidence" as before, which then leaves the record's sheet, so the list is on the page once.
  - No index value on the face: a number from −1 to 1 tells a swimmer nothing. It is in the sheet's line for exhibit 1.
- **Everywhere else the exhibits stay in the record's sheet** (**already decided**, 8 December, kept). A river's
  exhibit 2 count would repeat the Upstream tile's figure.
- **Each exhibit's line in the sheet leads with its value for the place** where the place's file holds one (**new**):
  "Last clear pass 30 Sept: index −0.04, on a scale from −1 to 1", "57 E. coli samples here, 0 over 900", the
  sampler's algae checks. The other lines keep their words.
- **No link to exhibit 2 for a place it never traced** (**new**, a fault found on the way). The 17 Scotland trial places
  have overflows upstream but are not in exhibit 2's export, so "Where does the pollution go?" opened on another
  place with a note. `attach_lab_links` now marks them (`op: false`) and they get no exhibit 2 link.
- The routes' "Exhibit n" label is in the text face, not monospaced (**new**: the Lab dropped the monospaced face on
  8 December, "The Research Lab on the app look").
- No evidence panel or test statistic is added. The words keep the satellite rules: an index is not a toxin
  measurement, missing passes are not a clear reading.

### The Lab
- **Each exhibit ends with "N places in this exhibit"** (**new**), before the pager: every listed place it holds, by
  name, each linked to its forecast, with "Here" to show that place in the exhibit. The count leads. Written by the
  build (`lab/places.json`, `build_site.write_lab_places`) from the same keys the place pages use. Exhibits 5 to 7 hold
  no listed-place key, so they list none.
- **The front page leads with the visitor's saved places** where they have any (**new**): "3 of your 3 saved places are
  in the Lab", each place with the exhibits that hold it, opened on it. Read from this browser's saved list; nothing is
  sent. No saved places: nothing is shown.
- **Each exhibit tile's line gains its count of places** ("Exhibit 1 · Satellite record · 2020 to now · 16 places").
  The tiles' descriptions are unchanged: rewording what each exhibit claims is not done here.
- **Not done: ordering by nearness or newness.** Nearness needs the visitor's location, and asking for it on a page of
  research is a prompt nobody came for; saved places say the same thing without asking. The exhibits keep their
  numbered order because pages cite them by number ("exhibit 2").

### Checked
On a copy of the live build of 10 December (23:00 UTC) with this branch's `app.js`, `preview.css` and Lab, in headless
Chrome at 375 and 1,440 px: Windermere, Lakeside YMCA (the tile shut and its sheet open); the Lab's front page with
three saved places; exhibit 1 and exhibit 2's place lists. The place files were the live ones with the new values
added by this branch's `attach_lab_links` (their existing keys matched the live files exactly).

### Not checked
Safari, an iPhone by eye, a screen reader on the place lists, and a full site build. "Here" on an exhibit reloads the
page with the place's hash, since the exhibits read their hash once.

## After midnight, every page takes the reader's day (11 December 2026)

The swimmer pages already move a spot's days to the device's date once it is later than the build's (levels.js,
`readerDay` and `fromDay`; docs/RELIABILITY-CHECKS-2026-11.md, "Midnight": "a forecast seen after midnight must not
call the day before Today"). Between midnight and the next build, other pages still used the build's day. Checked
with the clock at 00:30 on 11 December against the build of 23:08 on 10 December.

- **The embed and a venue's live screen** (`embed.js`) (**new**, following the Midnight rule). They called Thursday
  "Today" on Friday and gave its level, then listed Friday under it. They now take the reader's day, and the heading
  counts the days left: "Pollution risk, next four days".
- **The organisers' page, the decision record and the sites view** (`organisers.js`, `record.js`, `sites.js`)
  (**reversing** the note in levels.js that these "keep the build's day"). Why: the same Midnight rule. The record's
  "today" was the day before, and the sites view gave Thursday's line ("expected to spill today") on Friday. The issue
  id is unchanged, so a printed record still matches the forecast log.
- **Find a window** (`findwindow.js`) (**new**) says how many days are left: "No day in the next four is at low risk
  here". It counted five.
- **A beach's tide times** (`tide_gauge.py`) (**new**). The build writes a third day, hidden. A short script on the
  water page (`water_pages.DAY_SCRIPT`) drops the rows before the reader's day and shows the next, so two days from the
  reader's own are listed. Without the script the page is as before. A page so old that every row has passed keeps its
  dated rows.
- **A beach's sea temperature** (`sea_temp.py`) (**new**). The same script says the line again from the reader's day:
  "Sea about 11 °C on Fri 11 Dec ... Next days: Sat ...". Every word is the build's.

Looked at and left alone:

- The place page, lists, Plan, Saved, the map and the conditions (rain, air, daylight, water): already the reader's
  day; conditions are found by date.
- The provisional water temperature ("Water about 12 °C on 10 Dec: estimated ...") and the rain line on a water page:
  one dated figure, with no later day to move to.
- The sites view's opening sentence, "the next five days": a description of the page, not a count of rows.
- Share pictures, printed signs and the push alerts: made by the build or the Worker, not by these pages. Not checked here.

**"Moderate risk here on Sunday" at Chee Dale** (asked about on 11 December): right, by the decided rule. Today was
very high from a spill at Buxton, whose water was due to pass by Sunday 03:26 (`now.clears_at`). The next lower day is
never one before that (levels.js, `backToLow`, 5 November 2026), so Friday (moderate) and Saturday (low) are skipped,
and the sentence above the pointer gives the time. A reading of the day labels alone gives Friday.

## The days near a town (11 December 2026)

From a walk of the site as a Sunday dipper near Leeds ([USEFUL-IDEAS](USEFUL-IDEAS-2026-12.md)). Every place near Leeds
was high or very high today; Saturday had one at low risk and Sunday none, and the only way to see that was to tap each
day and read the list again. The search also showed Leedstown's Cornish beaches first.

- **A tile over the places near a town, a postcode or where you are** (**new**). Name small and grey, "Within 20 miles
  of Leeds"; the figure is the day with the most places at low risk, "Saturday", with "1 of 5 places at low risk, more
  than any other day". When days tie, the figure is the first and the line names the rest: "2 of 5 places at low risk,
  also Sunday". With none at low risk within reach on any day, the figure names no day: "None at low risk", "on any of
  the next 4 days" (the tile's name already says within how many miles), then "Nearest at low risk: River Wharfe, Bolton
  Abbey (Cavendish Pavilion), 33 miles west, tomorrow." (the nearest place at low risk on any of the days, out to
  40 miles, with its first such day), or "No listed place within 40 miles is at low risk on any of these days either."
  Where the reach is already 40 miles, nothing more is said. (Changed the same night on review of #888: "the most" read
  clumsily, and a tie or an empty week made the day the figure when it was not the answer.) Then a row a day: the
  day, a bar of that day's levels, the count in words ("None of 5 at low risk"), and the nearest place at low risk with
  its distance and that day's weather there ("High 8°, wind 24 km/h, light 08:17 to 15:45"). Leads with a figure
  (**already decided**, "Every tile leads with a figure"). The count per day follows the classic list's strip, which
  counted the places at low risk under each day (**already decided**, "The home page's opening, shorter", 29 October),
  narrowed to the places near the reader.
- **The reach.** Within the page's miles (20 unless a place's Elsewhere chips changed it). Where no listed place is
  that near, 40 miles; past 40, no tile. A day with none at low risk within reach names the nearest that is, out to
  40 miles, "Nearest at low risk: River Ure, Aysgarth Falls, 38 miles north-west" (**already decided**: a place's page
  does the same, `nearestLower`, FAR_MILES).
- **What counts as low.** `placeRow`'s group, so official advice restricting swimming is never counted low, and a place
  with no monitored overflow upstream never is (**already decided**, "The app look", Kept). Those places are counted in
  the foot: "One of these has no monitored overflow upstream, so no daily level."
- **The bar** (**new**) is one part a level, as wide as its share of the places, low first, then moderate, high, very
  high, no monitored overflow (teal) and no level (grey). It is `aria-hidden`: the words beside it carry the count, and
  each place's own level is in the list under the tile, beside its word (**already decided**: a level is never colour
  alone).
- **A count, never "best"** (**already decided**: Find a window has no ranking and no best; the classic list counted
  "the most this week", `mostWords`). **Reversed for this tile's figure only** by Ethan's card of 1 January 2027: it
  reads "Best on Sunday" or "Best today", because a day alone told a newcomer nothing. No place is ranked.
- **A day's name shows the list for that day**, as the day tabs do; the day shown is tinted. A place's name opens it on
  that day (**new**).
- **The weather is the named place's**, from the same daily figures as its Conditions (**already decided**: "Air",
  "Daylight" in the answer). No water temperature: the estimate is for today only. Weather and level sit side by side;
  nothing joins them into one call (AGENTS.md).
- **Where it shows**: over "Near <town>" for the first town or postcode found, and over "Nearest to you" after "Places
  near me" when nothing is typed. After a search by a place's name ("Windermere") it comes under the matches. Not on
  Plan or an area yet (USEFUL-IDEAS, idea 6).
- **A town typed in full finds that town alone** (**new**). "Leeds" found Leeds and Leedstown, and the beaches 4 miles
  from Leedstown came first because they were nearer to Leedstown than Leeds's nearest place was to Leeds. Now an exact
  name wins alone; "St Ives", which no town is called exactly, still finds two. The beaches-first rule measures only the
  first town's waters and those whose name matched.

**Checked** on a local copy of the live build of 10 December, 23:08, with these three files in it: Leeds, Windermere,
Oxford and "Places near me" (position set to Leeds) at 375 x 812 in headless Chrome and the browser pane, and Leeds and
Windermere at 1,440 x 900; the day links set the list's day. `tests/site_preview_days_near.test.cjs` holds the counts,
the reach, what is never low, the names and the words. **Not checked:** Safari or an iPhone by eye, a screen reader, a
postcode search, and a day whose forecast failed at some places.

## A polish pass on the live site (11 December 2026)

A check of the live site at 375 x 812 and 1,440 x 900 shortly after midnight on 11 December: home, a river place
(Wharfe at Cromwheel, Ilkley), a lake place (Windermere, Waterhead), a beach's water page (Brighton Central), the
map, Plan, Saved (empty and with two places), About and the Lab. No page was wider than the screen, no load moved
the layout, and the 122 internal links on those pages answered. Five small faults are fixed; nothing is restyled.

- **The day control has as many columns as days** (**new**). From midnight until the next build the forecast holds
  four days, and the strip kept a fifth, empty column on home, a place, the map, Plan and Saved. It now shares its
  width between the days it has. Five days look as before.
- **Plan's box says "Town, village or postcode"** (**new**). "Start from a town, village or postcode" was cut to
  "postc" on a phone. The label a screen reader hears is unchanged ("Where you start: a town, a village or a
  postcode"), and "Start from where I am" sits under it.
- **A Plan area tile's words wrap as one line under the count** (**new**). At three tiles to a row "at low risk
  today" broke over two lines spaced for the 30 px figure. The figure and words are the same (**already decided**:
  "Every tile leads with a figure", 9 December 2026).
- **"Behind the level"'s scale reads Low, Moderate, High, Very high** (**new**), capitalised as the answer card's
  scale and the place tile's rating scale are. It was the only lower-case scale on the page.
- **A lake's page asks for no spill map files** (**new**). The build writes none for a lake (`plume.py`), so each of
  the 48 lake pages logged a 404 in the console. The section was already absent there (**already decided**: "The
  spill map", PLUME-MAP-2026-10).
- **The spill map's foot no longer says "Every counted overflow upstream had a current reading" beside grey rings**
  (**new**). On Ilkley the map drew two overflows with no current reading and said so over the map, then this sentence
  under it. The sentence now shows only where no ring is drawn. No other word of the map changes.

Not fixed, and why:

- **The beach page lists yesterday's tide times after midnight** ("Thu 10 Dec: high water about 11:45" on Friday). The
  rows are written by the build; hiding past rows needs a script on a prose page. Next build corrects it.
- **Saved's "Find a window" says "No day in the next five"** when four remain after midnight. Those are the current
  site's own script (`findwindow.js`), which this pass leaves alone.
- **The Lab marks no tab in the phone bar.** About is marked on About's pages only (**already decided**: "The foot,
  the menus and the pages, cut").
- **Saved and Plan use about two thirds of the 1,120 px frame at 1,440 px.** A layout question, not a fault.

Checked: before and after shots from `scripts/preview_redesign.py` on the build of 10 December 23:00 UTC, at both
sizes; `node --test tests/*.cjs`.

## RNLI lifeguards on a beach's page (11 December 2026)

A beach's water page in England, Wales, Scotland and Northern Ireland gets a "Lifeguards" section, from the RNLI's own
list of its lifeguard units ([DATA-SOURCES-2026-12](DATA-SOURCES-2026-12.md)). `src/dipcast/lifeguards.py`.

- **The section** (**new**), after "On record for this water" and before the tide times. It leads with the answer in
  bold: "RNLI lifeguards in season." where a unit is within 0.5 km of the sampling point, or "No RNLI lifeguards
  listed here." with the nearest unit within 5 miles, named, with its distance in miles and a compass point
  (**already decided**: `miles_said`, as Nearby and the tide times say it). Further than 5 miles, no section.
- **No dates of our own** (**new**). The RNLI's list has none, so the page links the RNLI's page for the unit for the
  dates and hours, and says lifeguards are not on duty all year. "Swim between the red and yellow flags" is the RNLI's
  standard advice for when they are.
- **No claim past the list** (**already decided**: "a forecast, not a water test", and Official advice). The small line
  says council and club lifeguards are not on the RNLI's list, and that a lifeguard is not a water test. Nothing is
  called safe.
- **Ireland gets no section** (**new**): the RNLI runs no lifeguards in the Republic. Galway County Council's hours
  (CC BY 4.0) are the next step there.
- **The licence line in the section** (**new**): "Contains Open Data licensed under the GIS Open Data Licence", linked,
  as the licence asks, and the same line in Terms' data credits. The unit's name is shown as the RNLI gives it.

Checked: three pages rebuilt from the live build of 10 December (Swanpool, nearest unit Gyllyngvase; Sennen and
Exmouth, units at the beach), at 375 px and 1,440 px in headless Chrome. Not checked: Scottish and Northern Irish
pages by eye, Safari, a screen reader.

## Wave buoy readings on a beach's page (11 December 2026)

An English or Welsh beach's water page gets "Waves at the nearest buoy": the latest half hour measured at the nearest
Cefas WaveNet buoy, when one is within 25 km. `src/dipcast/wavenet.py`; the reasons for each number are in its opening
note and in [DATA-SOURCES-2026-12](DATA-SOURCES-2026-12.md).

- **The block** (**new**), after Lifeguards and before the tide times. It leads with the figures in bold: "Waves about
  1.3 m, every 7 seconds; sea 11.5 °C." Then the buoy by name, its distance in miles and a compass point (**already
  decided**: `miles_said`, as the tide times and Lifeguards say it) and the half hour it measured, in UK time.
- **The buoy's sea, not the beach's** (**new**, the rule the tide times set for a gauge: **already decided**, "Tide
  times at the nearest gauge"). The note says a bay, a pier or a harbour can be much calmer and the shallows warmer or
  colder, that the height is the significant wave height in plain words, that the readings are live and not fully
  checked, and that it says nothing about whether to swim. No level, no colour, no verdict.
- **25 km** (**new**): 66 English and Welsh sampling points, each in the buoy's own bay or channel (Poole Bay and
  Christchurch Bay, Swansea Bay and Gower, Sefton and Wirral, Thanet, Hastings, Southwold). The next buoys out are
  offshore stations in open sea, 38 km or more from any beach.
- **Three hours, then nothing** (**new**). At the build, and again in the reader's browser by a two-line script, since
  a page can wait hours for its next build. In the feed's 48 hours on 11 Dec 2026, wave height three hours on was
  within 27% of a reading nine times in ten, and within 44% after six hours. A feed that is down shows nothing; an old
  reading is never shown as the latest.
- **One block** (**new**): one `<section id="waves">` holding its heading, figures, note and credit, so it can move
  whole. **When beach pages become tiles in the app look, this should be a tile leading with the wave height**
  ("1.3 m"), with the period, sea temperature, buoy and time as its line, and the note in its sheet (**already
  decided**: "Every tile leads with a figure", 9 December 2026).
- **Credit** in the block and in Terms' data credits: Cefas WaveNet, © Crown copyright, Open Government Licence v3.0,
  as the holding's metadata asks.

Checked: three pages rebuilt from the live build of 10 December with the feed read at 01:07 UTC on 11 December
(Bournemouth Pier and Poole Bay; Formby and Liverpool Bay; Bracelet Bay and Scarweather), at 375 px and 1,440 px in
headless Chrome; the block gone with the browser's clock moved four hours on. Not checked: Safari, a screen reader,
a reader with scripts off (they see the reading with its time and date).

## The prose pages and the Lab, checked against each other (11 December 2026)

An audit of About, Accuracy, For organisations, Coverage, Terms, Privacy, Data credits, Feedback, Support, the 404
page and the Research Lab's front page and nine exhibits, at 375 px and 1,440 px, on the site.yml build of 11
December 01:06 UTC. Only sentences that were plainly wrong or plainly repeated changed. Terms and Privacy are not
reworded (standing rule). The rest is in the PR's ranked list.

- **Coverage names no directory and no list it no longer has** (**already decided**: "The coverage page keeps its
  official links only", 8 December). Two sentences still said to open "Today's EA advice" under a site "in the
  directory" and that "the list below" asks Natural Resources Wales for samples. Both are gone.
- **About says the winter test** (**new**). "The E. coli estimate is tested on rivers in the May to September
  sampling season only" was true until the winter backtest of 24 November (Lab exhibit 7). It now adds that a winter
  test at river monitoring points found its chance there too low.
- **For organisations says the Scottish trial where it lists the activities** (**new**). Its list of limits said
  "and some in Scotland as a trial"; the paragraph under "Tools for planning a session" said England alone. The
  paragraph stays where the 17 November audit put it.
- **The Accuracy page's error tile no longer repeats its heading** (**new**). Since 17 November the h3 names the
  flat forecast; the tile under it said "Read as a chance, against a flat forecast at this period's own rate" again.
  It now gives only the second figure, against each overflow's long-run rate.
- **The Lab's pager uses each exhibit's own title** (**new**). It said "Overflow ledger", "River tests", "Lake
  tests" and "Algae weather", names no page used, and exhibit 1 led back to "All seven exhibits" of nine.
- **Exhibits 2 and 6 say England** (**new**). They read the English spot lists only: 121 spots, beside the 141 the
  home page and About count. "Every listed swim spot", "121 spots" and "of the 121 listed spots" now say "in England".
- **The 404 page sits on the header's frame** (**new**). Its text was a 720 px column centred under a 1,120 px
  header, 220 px right of the logo. It now uses the frame and opening the other prose pages use.

Checked: the build copy with these edits applied, at 375 px and 1,440 px in headless Chrome; both test suites.
Not checked: Safari, a screen reader, the live site.

## The Lab's covers on a place's page, and exhibits 5 and 6 on it (11 December 2026)

Follows "The Research Lab on a place's page, and the places on the Lab (11 December 2026)" above.

- **The nine covers retaken (new).** The 320 px pictures in `lab/assets/covers/` were still the dark ones from 1 Nov and
  25 Nov, so the route list under "Explore the evidence", the Research page and Accuracy showed a different Lab from
  the one a click opens (light drawn covers since 8 December). All nine are retaken from the Lab front page as it is
  now, each cover drawn square with its text hidden. How to retake them is in the Lab's README.
- **No ink frame round a cover (new, follows 8 December).** A route's cover loses its 1 px ink border and dark fill and
  takes the card's radius and fill, as the Lab's own covers do. The exhibit number under it is in the text face, not the
  monospaced one (the same change #889 made on the place sheet, here on the Research and Accuracy pages too).
- **Exhibit 5 on a place (new).** Every place the sampling-gaps export holds gets a route that leads with its own count:
  "80 Environment Agency samples here, 2023 to 2026", "59 samples here from a local group, 2023 to 2026, none from the
  Environment Agency", or "No lab samples held here, 2023 to 2026: one of the gaps". It opens the exhibit on that place.
- **Exhibit 6 on a place (new).** Every place the overflow ledger traces gets a route that leads with the overflows the
  forecast counts there and how much of their summed weight the largest carries: "The forecast counts 16 overflows
  here; the largest carries 15% of their summed weight." One overflow reads "all of its weight rests on it". This is
  the model's own accounting, so it says "the forecast counts", never a spill or a measurement. No national list or
  table by company, as decided for exhibit 6.
- **Their pages list their places (new).** Sampling gaps lists 106 places and the overflow ledger 89, with the same
  "N places in this exhibit" block as the other exhibits, and the Lab home's saved-places list names both.
- **Where the routes sit (already decided).** They join the place's Lab sheet or record sheet as #889 placed the other
  exhibits; no tile of their own, since neither is a reading of the water.
- **Exhibit 2's places from the spot lists (fix, committed on #889's branch).** #889 first took the places exhibit 2 traces from the repository's copy of
  its index (106), but the build remakes that export from `spots.csv` and `spots-osm.csv` (118 on 10 December). It now
  reads those lists, so twelve English places that are in the live exhibit get their link back; the 17 Scottish trial
  places still get none.

Checked: node tests and the Lab and site pytest set, and a copy of the 10 December live build with this branch's page
code, Lab and place values, at 375 px and 1,440 px in headless Chrome. Not checked: Safari, an iPhone by eye, a screen
reader.

## A beach's page as tiles (11 December 2026)

An English beach's water page (`water/<id>/`) now opens on tiles in the app look, each leading with a figure, with the
prose and the pictures in sheets. Idea 1 in [USEFUL-IDEAS-2026-12](USEFUL-IDEAS-2026-12.md). `src/dipcast/water_tiles.py`;
`water_pages.page` uses it for England's coast and estuaries. Wales, Scotland, Northern Ireland and the Republic keep
the prose page for now.

- **Reversing "Hairlines, not tiles"** ("The app look", 8 December) for an English beach's page. Why: that rule kept
  tiles for a figure a reader acts on, and these pages are now mostly that: the sea's temperature, the next high
  water, the tide's stream, the waves, the last sample. On Porthmeor at 375 px the sea temperature sat 1,434 px down
  and the next high water 2,984 px; both now sit at 516 px, and the page is 2,979 px tall instead of 7,744
  (measured). Tynemouth Long Sands South: 1,467 and 3,043 px before, 549 px after, 8,398 px tall before and 3,152 after.
- **Reversing the fold** "How the past-sample, rain and overflow lines are worked out" (4 December) on these pages.
  Each note goes into the sheet of the tile whose line it explains, as no fold sits inside a sheet (**already
  decided**: "No folds inside a sheet", 8 December). Every line and note of the prose page is still on the page, and a
  test holds that.
- **The tiles, in this order** (**new**). A tile shows only when its line exists (Bournemouth Pier has no gauge in
  reach, so no high water tile).
  - Sea temperature: "12 °C", "Today. Modelled about 2 km off, typically within 1.6 °C." The error sits beside the
    figure (**already decided**: "Sea temperature on an English beach", 7 December). The browser picks the reader's
    day from the build's days. Without the sea model, the provisional estimate, "Estimated from the air, not measured."
  - Waves at the nearest buoy: "1.3 m", "Every 7 seconds; sea 11.5 °C. At the Poole Bay buoy, 9 miles south-east, at
    00:30 on Friday." (**already decided**: "Wave buoy readings on a beach's page" asked for this tile.) Its own
    script still takes the tile off three hours after the reading.
  - High water: "05:45 today", "About then at the Newlyn gauge, 8 miles south. Not this beach's time." (**already
    decided**: "Tide times at the nearest gauge", the gauge's time and never the beach's, with "about".) The browser
    moves on to the next high water once one has passed, and says "Passed" when the page's times have run out.
  - The tide's stream: "0.5 mph", "Moving east now, 0.5 knots, about 2 km off." Miles an hour first, knots after
    (**already decided**: "The tide's stream on an English beach's page", 5 December).
  - Rain: "1.3 mm", "In the 2 days to midday on 10 Dec." (**new** as a tile).
  - Sewage overflows: "15 of 289", "Reported a spill in the 48 hours to 23:08 on 10 Dec. 22 not reporting live." The
    named overflows are in the sheet (**already decided**: 5 December).
  - RNLI lifeguards: "Seasonal" where a unit is at the beach, with "Not on duty all year." on the face, else "Nearest:
    Gyllyngvase" with its distance. Not "In season": as the tile's figure on a December page it reads as "on duty now",
    and the prose section's next line, which says they are not, would sit in the sheet. The RNLI link and the dates are
    in the sheet (**already decided**: "RNLI lifeguards on a beach's page").
  - Bathing water rating: "Excellent", "2026, by the Environment Agency." Earlier years in the sheet. **New**: no
    four-grade bar here yet, which a place's tile has (9 December). The word is the figure.
  - Last sample: "<10 E. coli", "Per 100 ml, 22 Sep 2026. Enterococci <10." The samples chart is in the sheet. With
    no sample the tile says "None this season", "Unavailable" or "On the profile".
- **In view, not in a sheet** (**already decided**: official advice in view, and the expiry script of 4 December).
  The poor-rating advice and the Environment Agency's own advice sit above the tiles. The opening paragraph is
  unchanged.
- **No level, no colour, no verdict** (**already decided**). "Safe" is kept out. A test refuses level words and
  classes in the tiles.
- **Sheets work as a place's do** (**already decided**: "The app look"): from the right at 520 px on a wide screen,
  from the bottom under 620 px, shut by Escape, Close or a click outside, focus back to the tile, one open at a time.
  **New**: a link to a tile (`#tide`, `#samples`) opens its sheet.
- **Sizes** (**new**): the swimmer pages' tokens (`--radius-tile`, `--radius-big`, `--fs-fig`, `--fs-cond`,
  `--fs-sheet`) are set on `.wt-grid`, since `page.css` must keep the classic page's token names
  (`tests/test_design_tokens.py`). A test holds them equal to `preview.css`.
- **Without scripts** (**new**): the tiles print open, one after another, so every line can still be read.
- **Credits in Sources** (**new**): the Copernicus, RNLI and Cefas credits were only in sheets. Sources now carries
  them too, so a licence's line shows without opening anything.
- **After midnight** (#892): its day script finds the tide rows and the sea line inside the sheets, and the tiles use
  their own attributes (`data-sea-days`, `data-today`, `data-hw`), so the two do not collide.

Two faults fixed on the way (**new**):

- A Welsh water's page printed the latest sample and the water temperature on one row, as the water line was joined
  to the sample's line with a break. It is now a line of its own. The coverage page's row looks the same as before.
- The rain line gave its day as "2026-12-10". It now says "10 Dec", as every other line does.

Checked: Porthmeor and Tynemouth Long Sands South rebuilt from the live build of 10 December, and Bournemouth Pier
with the WaveNet test readings, at 375 px and 1,440 px in headless Chrome; every sheet opened and shut by its button,
Close, Escape and a click outside, with no script errors; #892 merged in, with the clock at 23:30 and 09:00
UTC, the rows and the sea line following the reader's day. `tests/test_water_tiles.py` and the water page tests. Not
checked: Safari, an iPhone by eye, a screen reader, a page with advice in force (none is issued in December).

## Bus and train: the nearest bus stop and station (11 December 2026)

A forecast place's page gets a "Bus and train" tile after The place: the nearest bus stop and railway station, from
NaPTAN, the Department for Transport's list of every stop (Open Government Licence v3.0). Code:
`scripts/make_getting_there.py` (cuts `data/raw/getting_there.json` once), `src/dipcast/getting_there.py` (into the
place's own file), `preview/app.js` (`getThereSaid`, `getThereHtml`).

What was already decided, and how this fits it:

- **The practical guide's "Bus and train" topic** (**already decided**, "Bus and train", 30 October 2026, in the guide
  section above): facts from an operator's or a council's own page, shown in The place under "Getting there and getting
  in". They stay there. This tile does not repeat them; where a guide has them, its sheet says how many and where
  (**new**). A guide's note says a bus runs; NaPTAN says only that a stop exists.
- **The arrival guide** (prototype, `?arrive=1`, docs/ARRIVAL-GUIDE-2026-10.md) keeps "Getting there" as its first step
  from the guide's facts. Not changed.
- **The tile's name is "Bus and train"** (**already decided**, the guide topic's label, "Bus and train", 30 October
  2026). The first draft called it "Getting there", but The place's tile just above already reads "Getting there and
  getting in", so two neighbouring tiles said the same words. The tile and its sheet use the topic's own label. When no
  stop is near, its face reads "Nearest bus stop or station: None near", so the label does not repeat the heading.
- **A place's tiles lead with a figure** (**already decided**, "Every tile leads with a figure", 9 December 2026).

New:

- **The face**: "Nearest bus stop", the distance as the figure ("70 m", "1.3 miles"), then the stop and its place and
  the nearest station: "Red Lion Hotel, Burnsall. Station 6.8 miles: Skipton." No bus stop within 3 km: the station
  leads. Neither: "None near", with both reaches. Under a mile in metres to the nearest 10; from a mile, miles (one
  decimal under 10), as the site says distances elsewhere.
- **The sheet**: up to three bus stops (one per name: a road's two sides share one) and two stations, each with its
  distance and an "On a map" link (OpenStreetMap, as the guide's facts have). A stop's direction is said where NaPTAN
  gives one ("southbound"); "opp", "o/s" and "adj" are left out, since they need a landmark the list does not give.
  Then: "A stop here is one that exists, not a bus or train that runs: check the times with Traveline (Traveline
  Scotland in Scotland) or the operator before you go. A straight line is not a route: the way may cross private land,
  a river or a road with no path." And the credit.
- **Which stops**: active only. Bus: on-street stops and bus station bays, not flexible zones or hail-and-ride
  sections. Rail: station entrances. Heritage railways' stations are in NaPTAN too and are not told apart.
- **The reaches**: bus stops within 3 km (about 40 minutes' walk; 136 of 141 places have one, the other five are 3.3
  to 6.1 km out), stations within 25 km (137 of 141; the other four 25.4 to 36.5 km). The reasons are in the script's
  opening note.
- **Distances are straight lines** from where the place is marked, said in the sheet's first line. Windermere's
  Lakeside YMCA shows Windermere station 6.0 miles off, across the lake: the caveat is the answer to that.
- **Not in the list every view loads**: in the place's own file, so the home list does not grow.

Checked: Burnsall, Windermere Lakeside YMCA, Port Meadow and Dores (Loch Ness) at 375 px and 1,440 px, tile and sheet,
on the preview server with the live build's data of 10 December and the stops added to each place's file; no console
errors. `tests/site_preview_getting_there.test.cjs`, `tests/test_getting_there.py`. Not checked: Safari, a screen
reader, a place with transport notes in its guide by eye (the test holds the pointer's words).

## Every water's page as tiles (11 December 2026)

The water pages of Wales, Scotland, Northern Ireland and the Republic of Ireland are now tiles, as England's are since
"A beach's page as tiles" (11 December 2026). Each is built from its own directory's lines (`water_pages.lines`),
sorted by what each line says (`water_tiles.split`). No line is added that the prose page did not have, and every
line and note of the prose page is still on the page (a test checks each water in the fixture).

- **The opening is the prose page's, word for word** (**already decided**: "A page for each bathing water outside
  the forecast", 4 December). "Bathing water in Wales · not forecast by SwimSignal" (or "Monitored water" for the
  Republic's other monitored waters), the paragraph saying none of it is a forecast or a test of today's water, and
  the official page as a link. Each directory's data stays official information, never part of a SwimSignal
  forecast, as Terms says.
- **Official advice stays in view, above the tiles** (**already decided**: "A beach's page as tiles"). Wales: "Current
  NRW forecast: open the profile", and what a Poor rating means. Scotland: "Signs, samples and current advice: on
  SEPA's page". Northern Ireland: DAERA's advice against bathing and its advice for the season. The Republic: a
  restriction in force, and the line saying when the EPA's list of restrictions was read.
- **The tiles** (**new**), each shown only when its line exists, in England's order:
  - Wales: water temperature, waves, high water, the tide's stream, rain, lifeguards, the rating ("Excellent",
    "2026, by Natural Resources Wales."), the last sample ("<10 E. coli", "Per 100 ml, 17 Sep 2026. Enterococci <10.").
  - Scotland: water temperature, high water, the tide's stream, rain, lifeguards, the rating ("Poor", "2026, by
    SEPA."; unrated: "Not rated", "Unclassified by SEPA in 2025."). No sample tile: SEPA's list holds no samples, and
    the line in view sends the reader to SEPA's page for them.
  - Northern Ireland: water temperature, high water, the tide's stream, rain, lifeguards, and "Water quality" led by
    DAERA's indicator ("Excellent", "Sampled 19 Oct 2026, by DAERA."). No rating tile: DAERA lists an indicator,
    not a rating. Where the indicator is advice against bathing, the line is in view and the tile leads with DAERA's
    words.
  - The Republic: water temperature, high water, the tide's stream, rain, the rating ("Excellent", "2025, by the
    EPA."; another monitored water: "Not rated", "Not a designated bathing water."), the last sample, with "out of
    season" on its line when it was. No lifeguards tile (**already decided**: "RNLI lifeguards on a beach's page", the
    RNLI runs none there).
- **Water temperature** (**already decided**: "Water temperature", the provisional estimate). Outside England's
  coast there is no sea model, so the tile leads with the estimate and says "Estimated from the air, not measured."
  The line with its typical error is in the sheet.
- **Lifeguards say "Seasonal"** with "Not on duty all year." on the face, in every nation (**already decided**: the
  change to "A beach's page as tiles" on #899).
- **Notes go with the tile they explain** (**already decided**: "No folds inside a sheet", 8 December). Wales's and
  the Republic's dated notes on samples, and DAERA's on its indicator, are in the last sample's sheet. SEPA's is in
  the rating's.
- **Irish times** (**new**). The page's script works in UK time. Irish time is the same all year, so the next high
  water and the stream are right on an Irish page.
- **Small pages** (**new**). From the build of 10 December: England 5 to 8 tiles a page, Wales 2 to 7, Scotland 1 to
  6, the Republic 2 to 6, Northern Ireland 1 to 5. Two pages have one tile: Rea's Wood (Lough Neagh, DAERA's advice
  against bathing in view) and Achmelvich (a rating only). That is all those pages had as prose.

A fault fixed on the way (**new**): Scotland's row printed the pointer to SEPA's page, the water temperature and the
rain as one row, the fault found in Wales on 11 December. Each is now a line of its own. The coverage page looks the
same.

Checked: all 906 pages written from the live build of 10 December with no failure. In headless Chrome at 375 px and
1,440 px, Rhossili, Watch House Bay (Poor), Llandeilo Swing Bridge (river), Kinghorn (Harbour Beach) (Poor), Ayr
(South Beach), Portrush Mill (West Strand), Rea's Wood, Dun Laoghaire Baths (restricted) and Salthill Beach: every
tile opened and shut, focus went back to its button, no sideways scroll and no script errors. Not checked: Safari, an
iPhone by eye, a screen reader, a Welsh page with waves on live buoy readings.

- **The air estimate keeps its caveat on the face** (**new**, overnight review). Where a water has no sea-model
  figure, the Water temperature tile leads with the air-curve estimate. Its face now ends with the line's own
  "Provisional: ..." clause, "not yet checked in these months" or the tested error, as the prose line does. Without it
  a December figure no test has checked (Dun Laoghaire, "13 °C") stood as the headline with no caveat.


## The Lab's openings stop moving the page, and two counts explained (11 December 2026)

Follows "The prose pages and the Lab, checked against each other" (11 December 2026), which listed these three.

- **Nothing under an exhibit's answer moves when the answer arrives** (**new**). Each exhibit writes its opening
  (the answer, the lines under it, the picture) from its data after the page has drawn. At 1,440 px that pushed the
  lines under the answer, and every section after the opening, 200 to 450 px down: a layout shift (CLS) of 0.18 to
  0.67 on eight of ten exhibits. On a phone the sections start below the screen, so nothing visible moved. Now
  lab.css keeps those parts laid out but hidden until `LAB.answer` or `LAB.failed` marks the page ready, and they
  then appear in place. If no script runs, a 4 s animation shows them anyway. The front page has no answer and is
  unchanged. Exhibits 6 and 7 drew their opening's map after the answer, which grew the opening again. They now
  fetch the map's outline with their file, so both are drawn in one pass. Rendering the openings in the build was
  the other way. It was not chosen because each answer is worked out by the page's own script from its data file,
  and the build would need to run ten exhibits' scripts in Node.
- **Exhibit 3 says why it counts 1,537 samples at 32 bathing waters** (**new**). The Accuracy and Method pages give
  the site's model as fitted on 1,502 samples at 31 (`data/processed/ecoli_model.json`). Both are right. Exhibit 3's
  estimates are the concentration study's rebuild from the files as they stood on 30 October 2026, which held more
  samples (`docs/CONCENTRATION-STUDY-2026-11.md`, "The study rows", where the cause, a larger archived-rain cache, is
  marked inferred). The opening now says so in one sentence. A test checks its two figures against the model file.
- **Exhibit 1 says which sites have no reading** (**new**). The opening counts 2,097 clear readings at 49 sites. The
  picker counted 55 sites on 48 water bodies. The six others are too small for the satellite's 20 m pixels
  (`coverage.too_small`), and the picker now says "6 too small for a reading".
## A place's day as text for a group chat (11 December 2026)

Idea 4 in docs/USEFUL-IDEAS-2026-12.md: most swims are arranged in a WhatsApp or Messenger group, and an organiser
pastes one line more often than a picture.

- **The button (new).** "Copy as text" sits after "Share as a picture" under the answer (already decided there, "Ported:
  a place as a picture to share", 25 November). On a phone with a share sheet it reads "Share as text" and opens the
  sheet with the text alone; the text ends with the place's page for the day, so no second link is passed. Elsewhere it
  copies to the clipboard, the button reads "Copied" for a moment, and a line under the buttons says "Copied. Paste it
  into the group chat:" with the text. Not on a point tapped on the map, as for the picture.
- **Where it says what it did (new, differs from the picture).** The picture says so in the line under the place's
  name. That line is a screen above the buttons on a phone, so the copied note sits under the buttons instead.
- **What it says (new).** `chatTextOf` in model.js, from the page's own `answer()` for the day picked, so text and page
  cannot disagree: "River Wharfe, Burnsall, Sat 12 Dec: Moderate risk from sewage spills (SwimSignal forecast, not a
  water test). High 8°, wind 21 km/h, light 08:17 to 15:44." then the link. The level is the page's headline, so it
  always carries "risk". The caveat is said once.
- **Only figures the page shows that day (already decided: the page and its picture agree).** The weather line only
  where the day has weather. The water temperature only where the page gives one (today, measured or estimated).
  No rain, scores or E. coli figures.
- **Official advice first (already decided, the picture's order).** "Official: EA advice against bathing (harmful
  algae) · since 19 Jun · ... Follow it first. SwimSignal: ... (a forecast, not a water test)." in the compact form the
  lists use (`eaTodayBrief`, `eaTodayFirst`).
- **No monitored overflow (already decided, never low).** "No monitored overflow found upstream, so no sewage spill
  level here". A standing level keeps its reason: "High risk, rated poor". A day with no forecast says "No forecast
  for this day".

Checked: node tests in local time and TZ=UTC, the preview pytest set, and a copy of the 10 December live build with
this branch's page at 375 px and 1,440 px in headless Chrome, with the button clicked (clipboard stubbed). Not
checked: a real phone's share sheet, WhatsApp's own preview of the link, Safari, a screen reader.

## Toilets and car parks from OpenStreetMap (11 December 2026)

Rank 5 in [DATA-SOURCES-2026-12](DATA-SOURCES-2026-12.md): public toilets and car parks within 1 km of each forecast
place and each bathing water. Code: `scripts/make_amenities.py` (cuts `data/raw/amenities.json` once, through the
Overpass API), `src/dipcast/amenities.py`, `water_tiles.amenities_tile`, and `preview/app.js` (`amenitiesSaid`,
`amenitiesHtml`).

- **A "Toilets and parking" tile** (**new**). On a place's page it follows "Bus and train"; on a beach's page it follows
  RNLI lifeguards. The nearest toilets lead, then the nearest car park: "Toilets 200 m", "Car park 350 m: Burnsall
  Village Hall. As mapped, not checked." With no toilets mapped, the car park leads and the line says none are mapped.
  Nothing mapped within 1 km: no tile, since a gap on the map is not a gap on the ground.
- **Every tile leads with a figure** (**already decided**, "Every tile leads with a figure", 9 December 2026).
  Distances are said as on "Bus and train" (**already decided**, 11 December 2026): metres to the nearest 10.
- **The practical guide comes first** (**already decided**, the guide's one rule: say who says so). Where the guide
  has a verified parking or toilet note, there is no tile. The guide's notes stay first in The place, and the mapped
  ones follow under the same heading as "Also mapped nearby", with a map link and the credit. They are not counted
  as the guide's notes. A swimmer's unchecked suggestion does not count as a verified note.
- **The sheet** (**new**): each toilet and car park with its distance, what the map says of it (free, pay or a charge,
  wheelchair accessible, seasonal), and an "On a map" link (OpenStreetMap, as the guide's facts and "Bus and train"
  have). Then: "A mapped toilet may be closed in winter, or gone, and a car park may charge or close: check before you
  rely on one. A straight line is not a route." Then "© OpenStreetMap contributors, ODbL".
- **What counts** (**new**): amenity=toilets and amenity=parking with access unset, yes, public or permissive. Private,
  customers-only, permit and residents' ones are left out. Lay-bys, roadside bays and garages are not car parks. Two
  within 60 m count once (a car park drawn in parts).
- **Licence** (**new**, following `spots-osm.csv`): the extract is a database derived from OpenStreetMap, so it is
  under the ODbL. Its own header says so, `LICENSE-DATA.md` has a section for it, and a place's file carries the
  credit and licence beside the field. The terms page's "Data sources and credits" has one new line. A beach page's
  Sources carries the credit too, so it shows without opening the sheet.
- **No request in the build** (**already decided** for the public Overpass servers in DATA-SOURCES: their policy
  discourages serving a site from them). The build reads the committed file. Rerun the script when places are added,
  and once a year.

Coverage, from the cut of 11 December 2026 (3,714 toilets and car parks kept, 415 kB): 124 of 141 places have a toilet
or car park within 1 km (93 toilets, 121 car parks), and 873 of 906 waters (734 toilets, 861 car parks). The file was
made again from Geofabrik's extracts on 12 December, with lay-bys left out as this section says: 122 of 141 places
(93 toilets, 119 car parks) and 872 of 906 waters (734 toilets, 859 car parks) ("Getting in for every place and
water, from OpenStreetMap's extracts").

Checked: `tests/test_amenities.py` (including the committed file's licence header) and
`tests/site_preview_amenities.test.cjs`. Not checked yet: screenshots at 375 px, Safari, a screen reader.

## A place's search by word starts, and a place with no photo at full width (11 December 2026)

- **Search matches the start of a word** (**new**). Each word typed must start a word of a place's name, river or
  area (`findSpots`), or of a water's name (`findWaters`). Before, any part of a word counted: "Chester" listed
  Grantchester Meadows beside Sandy Lane, Chester. "Wharf" still finds the Wharfe, and "devils" now finds Devil's
  Bridge (an apostrophe no longer counts).
- **A town's whole name matches whole words** (**new**). When what is typed is exactly a town's name (`townNamed`,
  the same test as `findTowns`' exact hit), a place must hold each word whole. "York" listed eight Yorkshire places
  above the places near York; it now lists none, then the places near York. "Yorkshire" still lists them. Until the
  towns file has been read, the search uses word starts.
- **A place with no photo puts its conditions beside the answer** from 960 px (**new**; the one 720 px column was
  set with the app look, 8 December, without a reason recorded for leaving the frame's right side empty). The
  conditions take the photo's 480 px column. With a photo, and on a phone, nothing changes (the shots of Ilkley at
  1,440 px and Neidpath at 375 px are identical before and after).

Checked on a copy of the live build of 10 December 23:08 with this branch's `preview/` files: Neidpath and Balmaha at
1,440 px, Ilkley at 1,440 px, Neidpath at 375 px, and "York" and "Chester" typed in the search at 375 px; and the
search over every place and water in that build ("Wharf", "Ilkley", "loch ness", "Windermere", "Tweed",
"Grantchester" find what they found before).

## The days near a town, on Plan and an area (11 December 2026)

Idea 6 in [USEFUL-IDEAS](USEFUL-IDEAS-2026-12.md). The tile from "The days near a town (11 December 2026)" now shows on
Plan and on an area's page as well. `daysNearHtml` in `preview/app.js` takes options; the counting is still the one
`P.daysNear` in `model.js`.

- **On Plan, over the list** (**new**). It counts the places within the plan's distance of its start, of the kind of
  water chosen. Its name says which: "Within 20 miles of Ambleside", "Lakes within 20 miles of Ambleside", "At any
  distance from Ambleside". A day's name opens Plan on that day, as Plan's own day strip does. A place's name opens the
  place on that day. Ambleside at 20 miles on the build of 10 December: "Saturday, 13 of 26 places at low risk, more
  than any other day".
- **It replaces Plan's better-day line** (**reversing** the line from "Plan a swim (3 October 2026)" and the live plan's
  rules, `betterDay` in `plan.js`). That line said "More of these are at low risk Saturday: 15, against 11 today. Show
  Saturday", and only when another day had at least two more, and a quarter more. The tile answers the same question
  ("is another day better for these places?") on every day at once, with the count each day and the nearest place.
  Two answers to one question, one above the other, would disagree whenever the margin rule hid the line. `betterDay`
  stays in `plan.js` for the live plan; the preview no longer draws it. Its counts differ a little from the tile's:
  `betterDay` leaves out places under official advice and ones with no daily forecast; the tile counts them in its
  "of 26" and never counts them as low, the same rule as the home page's tile (**already decided**, "What counts as
  low" in the 11 December section).
- **On an area's page, over its waters**, titled "In Yorkshire" (**new**). It counts that area's places only, every one
  of them. It gives no distances: the area has no start, and a distance from its middle would mean nothing to a reader.
  Each day names one place at low risk, the one nearest the middle of the area, with its weather there. A day's name
  shows the area on that day. The area's own count under its name stays ("14 places · 0 at low risk today"); the tile
  is the five days, the count is the day shown.
- **The reach.** Plan's distance as chosen; "Any distance" and an area have no limit, so the tile never names a place
  farther out (**already decided**: "Where the reach is already 40 miles, nothing more is said").
- **Not changed:** the tile's look, its words, the bar, and what counts as low, all as decided on 11 December.

**Checked** on a copy of the live build of 10 December, 23:08, in headless Chrome at 375 x 812 and 1,440 x 900: Plan
from Ambleside at 20 miles, all waters, and the Yorkshire area. No page was wider than the screen and there were no
console errors. `tests/site_preview_days_near_plan_area.test.cjs` draws both with the page's own code (via `PVBuilt`):
the counts, the kind of water, "Any distance", no distances on an area, the day links, the better-day line gone, and one
`P.daysNear`. **Not checked:** Safari or an iPhone by eye, a screen reader, a plan started from "where I am".

## Add to calendar on a place's page (11 December 2026)

Ideas 12 and 13 in docs/USEFUL-IDEAS-2026-12.md. Twelve is built; thirteen waits on a privacy notice change.

- **"Add to calendar" (new).** After "Share as a picture" and "Copy as text" under the answer, as the outing has it
  beside its share actions. It makes the outing's own file (`outing.js`, `outingIcs`, on spotdate.js's lines) for the
  day shown, in this browser, sent nowhere: a whole-day event "Swim: <place>", the outing's line "Check SwimSignal and
  any official notice before you go.", the place's page for that day, and the guide's confirmed parking and getting-in
  facts once the place's own file has come. There is no plan, so no "Your plan" line (`plan: null`). What it did is
  said in the line under the buttons, as "Copy as text" does.
- **No level in the file (already decided).** "the calendar file with no level in it" ("Ported: the outing", 24
  November, from 2 November), and the test that pins it. A level in a calendar is read days later, when it is out of
  date. The brief for this change asked for the level word and "A forecast, not a water test."; the recorded decision
  stands, and the note under the buttons says why. The outing's file has no light times, so neither does this.
- **"Changed since yesterday" on any place (not built; waits on Ethan).** `since.js` keeps a note only for saved places
  (`writeSeen` drops every other id, and `lookedAt` notes only saved ones). A line on any place's page needs a note for
  places opened but not saved, which is new storage on the device. privacy.html says the note is kept "for each saved
  spot", so it would no longer be true. The paragraph it would need, replacing the one that begins "So that a saved
  spot's card can say":

  > So that a place's page, and a saved place's card, can say what has changed since you last looked, your browser
  > keeps a note of what a place showed you when you last looked: its level, each day's level and what it rested on,
  > how many overflows upstream were discharging, its Environment Agency rating, any official notice it showed and
  > whether its reviewer marked it as restricting swimming, which forecast that was and when you looked. It keeps a
  > note for each saved place, and for the 30 other places you opened most recently; when you open another, the
  > oldest of those is dropped. The notes are kept in your browser's local storage and sent nowhere. A saved place's
  > note is removed when you remove the place, and clearing this site's data removes them all.

  The current paragraph also leaves out the per-day figures a note has held since 30 October (`seenInputs`: each
  day's level and cause, rain, spill score and expected spills, and the latest sample and algae check dates). The
  wording above names them in short as "each day's level and what it rested on".
- **The line it would show (proposed).** "Saturday was moderate risk when you looked on Wednesday, now low risk", from
  the day's level in the two notes (`whyDay`), on the day shown, only where both notes have that day and the newer
  forecast is newer. Nothing on a first visit.

Checked: node tests in local time and TZ=UTC, pytest test_design_tokens and test_site_pages, and a copy of the 10
December live build with this branch's page at 375 px and 1,440 px in headless Chrome, with the button clicked (the
download caught in the page). Not checked: the file opened in Apple, Google or Outlook calendars, Safari.

## Tide times at the nearest gauge, five days (11 December 2026)

USEFUL-IDEAS idea 8. A beach's tide times now run for the build's day and the four after it, not two days.

- **Five days** (**reversing** the two days in "Tide times at the nearest gauge", 8 December 2026). Why: those two
  days were all that had been checked. The check is now done ([TIDE-TIMES](TIDE-TIMES-2026-12.md), "Days 3 to 5,
  11 December 2026"). On tide-v2's unseen days, every one of the 47 named gauges passes high water at leads 0 to 4,
  and every one of the 46 that show low water passes it. The median error is 6.1 minutes on the build's day and
  5.8 minutes four days on. On the fresh days 5 to 9 December 2026, pooled, every day was inside the bar. The times
  are an astronomical sum with no issue time in it, so a later day is the same calculation as today.
- **Unchanged** (**already decided**, 8 December): the gauge named by name and distance, "These are the gauge's times,
  not this beach's", "Not this beach's time" on the High water tile, the gauge's own error in the note, the
  withholding within 15 km, low water only where it passed, local time rounded to 5 minutes with "about".
- **The hidden next day** (**already decided**, 11 December, `water_pages.DAY_SCRIPT`): the page now writes six rows
  and shows five. After midnight the script drops the passed day and shows the sixth. The High water tile's next high
  water is picked from all six days.

**Checked:** `tests/test_tide_gauge.py` covers the six days, five shown and one hidden, and checks that a day's times
do not depend on the day they are worked out. A second test holds `docs/tide-times/leads.json` to the bar at every
lead. The water page and tile tests pass. Sandwich Bay (tiles, Dover gauge) and An Trá Mór (Irish prose page, Galway
Port gauge) were rebuilt from the live build of 10 December and seen at 375 px and 1,440 px in headless Chrome, with
the clock at 23:10, 23:30 and 09:00 UTC and on 15 December at 16:00. Before midnight the sheet shows Thursday to
Monday with Tuesday hidden. At 09:00 Thursday has gone and Tuesday shows. On the 15th only Tuesday is left and the
tile says Passed. The tile read "00:00 tomorrow" at 23:30 and "12:15 today" at 09:00. No script errors, no sideways
scroll. **Not checked:** Safari, an iPhone by eye, a screen reader.
- **A small rise in low water is not named high water** (**new**, 23 December 2026). Weymouth's low water has two dips,
  and the pages of the seven beaches that use its gauge named the small rise between them "high water about 12:15". Both
  dips stay in the list; the rise goes (`tide_gauge.RIPPLE`). No other gauge has one. The curve still shows it.

## The Research Lab on a river place's page, and why not on a beach's (11 December 2026)

Follows "The Research Lab on a place's page, and the places on the Lab" and "The Lab's covers on a place's page" above
(lakes, #889 and #894). The ask: a tile wherever an exhibit holds this place's own result, leading with it; nothing
where none does.

Which exhibits hold a result for which pages, read from their files on 11 December:

| Exhibit | Per-place result | Beach water pages | River places |
|---|---|---|---|
| 1 The lake from space, 8 Lake tests, 9 Warm weeks and algae | lakes only | none | none |
| 2 Where the pollution goes | the paths traced, by spot | none (no beach is a spot) | a route in the sheet; the count is already the Upstream tile's |
| 3 How good the forecasts are | hits, misses and false alarms on past samples, 32 inland bathing waters (20 rivers) | none: no beach among them, and no inland bathing water has a water page | the tile's lead, where a sample here was over 900 (18 places) |
| 4 Catchment workspace | Windermere and Ilkley | none | a route |
| 5 Sampling gaps | samples held, 72 river and 37 lake spots | none | the lead where exhibit 3 has none (54) |
| 6 The overflow ledger | weights, 84 river and 37 lake spots | none | the lead where neither has (8) |
| 7 A river's bad days (summer and winter tests) | by EA sampling point, not by place | none | none: no point is joined to a place in the build |

The coastal rain test, the tide stream, the sea temperature and the sample viewer are not Lab exhibits; they are the
beach page's own tiles already (`water_tiles.py`). So no beach page changes, and no "see the Lab" link is added there.

- **A river place's tile (new; reverses part of #889).** #889 kept a river's exhibits in the record's sheet, since
  only lakes had a reading the page did not show. Exhibits 3, 5 and 6 now give a river place a figure of its own, so
  80 of the 93 listed river places get the "Research Lab" tile, with "Explore the evidence" as its sheet, as lakes do.
  The other 13 keep the routes in the record.
- **Its face, one plain line of what was checked here (new).** Exhibit 3 first: "Forecast checked here, 9 of 17
  flagged. Of 17 past samples over 900 E. coli here, the estimate rebuilt afterwards would have flagged 9 and missed
  8." and smaller: "11 false alarms in 40 samples under 900. A test of the estimate on past days, not of today's
  water." Misses are said as plainly as hits, as the exhibit does. Else exhibit 5: "Lab samples here, 80. Environment
  Agency samples taken here, 2023 to 2026", or "None ... This place is one of the gaps the Research Lab maps." Else
  exhibit 6: the overflows the forecast counts, "The model's own accounting, not a measurement."
- **From the build, not recomputed (already decided, the Lab's rule).** `attach_lab_links` now copies exhibit 3's own
  per-site counts into `samples` ([samples, over 900, flagged, missed, false alarms]). Nothing is worked out again.
- **Wording (already decided, "Research Lab").** Rebuilt afterwards is never called the forecast issued; nothing says
  safe, clean or clear; no score or Brier figure on a swimmer's page.

Checked: node tests with TZ=UTC; pytest lab_build, water_tiles, water_pages, design_tokens, site_pages,
preview_site, page_only; a copy of the 10 December live build with this branch's page and the place files' Lab values
remade, at 375 px and 1,440 px: Ilkley (exhibit 3 lead), Burnsall (exhibit 5, none held), and two beaches unchanged.
Not checked: Safari, a screen reader.

## A river from the top down (11 December 2026)

Idea 9 in [USEFUL-IDEAS](USEFUL-IDEAS-2026-12.md), for paddlers choosing a stretch. A river place's page gets a tile after
Elsewhere, "River Wharfe from the top down". Code: `riverStretch` in `preview/model.js`, and `riverSaid` and
`riverHtml` in `preview/app.js`.

- **Which places** (**already decided** rules, reused). The places on the same river are picked by outing.js's rule
  for calling a plan's backup "same river" (both river places on a river of one name; "How an outing's backup is
  joined to its spot", 30 October 2026). That rule is now one function, `outingSameRiver`, used by both. Of those places,
  the tile keeps the ones the build's `downstream` lists link to this place, through each other. So a different
  River Wharfe or River Wye elsewhere is never mixed in.
- **The order** (**already decided**: the area page's, "from the top of the river down where each place's
  `downstream` list links the next", from `waters` in `model.js`). Nothing is reordered here. Where those lists do not
  put the places in one line (two arms below one place), there is no tile, because there is no top-down order to show.
- **No tile under three places** (**new**). A place the lists do not link to the others is named in the sheet's foot
  ("Not in this order, because the route data does not link it to these: River Wharfe, Burnsall"). That place's own
  page has no tile. On the 10 December build Burnsall's list is empty and no other place lists it. On the Thames the
  same is true of Ham and Kingston, Wolvercote Mill Stream, Buscot Weir and Hurley. Fixing that is a build question,
  not a page one.
- **The face** (**already decided**: "Every tile leads with a figure", and the days-near tile's wording, "The days near
  a town", 11 December). It reads "Most at low risk", then the day with the most of these places at low risk as the
  figure, then "2 of 6 places on the Wharfe at low risk, more than any other day". Tied days are named after "also".
  With none at low risk on any day: "Down the river", "None at low risk", "of 6 places on the Wharfe, on any of the next
  4 days". It is a count, never "best".
- **The sheet** (**new**). A table with a row for each place from the top down and a column for each day. Each cell has
  the day strip's short word ("Low", "Moderate", "Very high"; "No level" for a place with no monitored overflow
  upstream) over a bar in its level's colour. For a screen reader the cell reads the full words, "Saturday 12 December:
  low risk". This place's row is tinted and says "this place"; the day the page shows is underlined. A day's name sets
  the page's day, as the day tabs do. A place's name opens it on the day shown. On a phone the table scrolls sideways
  inside the sheet, with the names held at the left.
- **What a row is** (**new** words, the outing's stretch note in substance, `outingStretch`): "Each row is the forecast
  at that place, not along the water between them. Just below an overflow that is spilling, the water between two
  places can be worse than at either one." Then "Low risk is the forecast for sewage pollution, not a safety check."
- **Not built:** the overflows between two places. The outing's paddle finish already has them (`stretches.py`, Plan),
  and this tile does not repeat them.

On the build of 10 December, 23:08:
- Wharfe from Bolton Abbey: Linton Falls, Appletreewick, Bolton Abbey, Ilkley, Greenholme, Wilderness Carpark. Saturday
  is the figure, "2 of 6 places on the Wharfe at low risk".
- Thames from Port Meadow: Lechlade, Port Meadow, Long Bridges, Clifton Hampden, Wallingford, Pangbourne, Henley.
  Saturday is the figure, "7 of 7 ... also Sunday and Monday". Four Thames places are named as not linked.

**Checked** on a copy of the 10 December live build, in headless Chrome at 375 x 812 and 1,440 x 900: Bolton Abbey and
Port Meadow, tile and sheet; Burnsall has no tile. No page was wider than the screen and there were no console errors.
`tests/site_preview_river_stretch.test.cjs` draws the page with `PVBuilt.place`. It checks the face, the empty week, the
order, the cells and their words, that another catchment's river of the same name and a lake are left out, that there
is no tile under three places, unlinked, or for a fork, and that the river rule is outing.js's. **Not checked:** Safari
or an iPhone by eye, a screen reader reading the table, and how it looks on a river with ten or more linked places
(none has that many yet).

## A river's order keeps places traced from a main channel (11 December 2026)

#901 found river places with no `downstream` list, so an area's page could not put their river in order: Burnsall on
the Wharfe, and Buscot Weir, Henley, Hurley, Wolvercote Mill Stream and Ham and Kingston on the Thames.

- **Why they dropped out (diagnosis).** `downstream` is a paddle's finishes (`stretches.py`, Swim Together S4). It
  leaves out every spot whose pin `locate_pin` moved from a side channel to the main river (`adopted_main_channel`).
  That is Ethan's rule of 29 October for a paddle's two ends ("keep refusing them", docs/SWIM-TOGETHER-2026-10.md).
  Burnsall, Buscot Weir, Hurley and Wolvercote Mill Stream are such pins. Henley had nothing to list because the next
  place down, Hurley, was one. Ham and Kingston is different: no listed place on the Thames is within the 60 km the
  forecast traces (with an 80 km cap it would join), so it stays out on purpose.
- **The fix (new).** The build walks the same routes once and writes two lists. `downstream` and `stretches` are as
  before, for a paddle. `river_below` ([[id, km]] in the lite file) has every listed river place below within 50 km,
  any pin, with a moved pin standing where the forecast traces from. It is for order only: an area's places from the
  top of the river down ("A redesign kept as a preview", 24 November, which named `downstream` for this; now
  `river_below`), and the places among the overflows on a place's Upstream list and "Downstream of here". No hand-made
  links.
- **A paddle is unchanged (already decided, 29 October).** No finish is offered to or from a moved pin. Rebuilt with
  the old code and the new from the same inputs, all 93 river places' `downstream` and `stretches` are identical.
- **The forecast is unchanged.** Nothing in placement, tracing or the overflow table changed. The forecast's upstream
  overflow set, the spill counts and `above` (overflows both ends count) are read, not written.
- **A moved pin's km (new).** It is measured from where the forecast traces, the arm's head or the nearest main
  channel, as the forecast's km to each overflow already is. It can differ from the pin by the arm's length.

Counts, on the 93 river places in the 10 December live build: 62 had no list of their own and 47 were in no link at
all (neither listing nor listed). With `river_below`: 55 and 37. Joined: Burnsall, Buscot Weir, Hurley, Wolvercote
Mill Stream, three more bathing waters (`bw-ukh1401-11051`, `bw-ukj3308-19001`, `bw-ukk1500-19002`), Great Ouse at
Houghton and Overcote, and Stour at Dedham. A cap of 60 km instead of 50 joins none more. The 37 left are mostly one
listed place on their river.

Checked: `tests/test_stretches.py` (a moved pin in order, in no paddle), `tests/test_spot_links.py`,
`tests/test_placement.py`, the page and preview pytest sets, node tests with TZ=UTC. The counts were made with the
branch's code on the shared network and overflow table, copied to a scratch root, their fingerprints the same before
and after. Not checked: a full build, and the area pages in a browser. #901's river tile reads `downstream` and will
need `riverBelow` once both are in.

## The water temperature on the next four days (11 December 2026)

Idea 5 in docs/USEFUL-IDEAS-2026-12.md, for rivers from October to December only. The evidence is #902
([WATER-TEMP-DAYS-2026-12](WATER-TEMP-DAYS-2026-12.md)): the river estimate for each of the next four days, on the air
forecast as it was issued, was within 2.3 to 2.4 °C 9 times in 10 from 1 October to 10 December 2026, data that played
no part in the method, and closer than repeating today's figure.

- **Reversing "today only" at river places, October to December.** The estimate was today's alone (#492; restated in
  "The days near a town", 11 December). Why: #902 tested the days ahead and they held. A river place's Conditions for
  a later day now include the water, as they include rain and air. Lakes, May to September and January to April keep
  today only: lakes had too few readings, summer missed the bar, January to April was not tested (read about mid-May
  2027).
- **The line (new, needs Ethan).** In the day's Conditions: "Water", "About 7 °C", and under it "A provisional
  estimate: give or take 3 °C, 9 times in 10, in a test on October to December 2026." Whole degrees, "About" and "A
  provisional estimate", as today's line (**already decided**, #492), with the test said the way today's says its own.
  The heading already names the day ("Conditions on Sunday"), so the line does not. #902 proposed "about 8 °C on
  Saturday, give or take 3" and left the wording to Ethan. A first draft added "from the forecast air" and "on
  rivers"; at 375 px that ran the Water tile to eight lines beside Daylight's two, so it was cut.
  - **Why it needs Ethan:** today's line, one tab away, says "typically within 2 °C in a test on past winters". That is
    the winter curve's typical error on past winters (1.63 °C). The later days' line gives the error 9 times in 10, the
    measure #902 set its bar on. In #902's own rows today's figure had the same 9-in-10 error as the days ahead (2.3 °C),
    so the step from 2 to 3 is the change of measure, not the forecast getting worse. Three ways to settle it: keep both
    lines as built; say today's the same way ("give or take 3, 9 times in 10"); or say the later days as "typically
    within 2 °C" (their RMSE was 1.46 to 1.53 °C, rounded up). Built as the first, which mirrors each test's own claim.
- **Where it shows (new).** The place page's Conditions for the day picked, and the text for a group chat, which says
  what the page says for the day (**already decided**, "A place's day as text for a group chat"). Compare, Plan, the
  days near a town, the picture, an outing and the classic page still give today's water only.
- **What each figure was tested on (already decided, 25 November).** A later day's figure has its own row, "Water
  temperature estimate, the next four days, October to December", tested on data it never saw. December's 49 readings
  are its Not known, a weakness of the pooled test, not a separate cut.
- **No safety or cold-water words (already decided).** The note says nothing about whether to swim or what cold water
  does. Idea 7, a cold-water line, stays Ethan's.
- **The gate (new), in `water_temp_ahead.py`.** The build sends a later day only at a river spot, for a day in October,
  November or December, from a forecast fetched that day (an older one would make day +4 a five-day lead), on the
  winter curve, and while `water_temp.py` and both model files match the hashes #902 froze. A changed file turns the
  days off and the build's health says why. Late December stops at the 31st; late September shows only its October
  days.
- **The log and the rollback (new).** Every figure a build issues at a river spot, today's and the days ahead, goes to
  its own table `water_temp_days_v1` in the state database, with issue time, spot, lead, day and value. The state
  release already carries that file, as it does the radar and coastal shadows. A lead comes off if its 9-in-10 error
  in a monitoring read is more than 0.5 °C above 3 (`leads_kept`). The read: #902's script on October to December 2027
  after 31 March 2028, with the logged figures scored against the same readings.

Checked: node tests in local time and TZ=UTC, the water temperature and research pytest sets, and the 10 December
live build (site.yml run 48668165614) with this branch's page and one river place's days filled in by this branch's
code from that cell's forecast, at 375 px and 1,440 px in headless Chrome. Not checked: a live build on the runner,
Safari, a screen reader.

## Why Irish and Welsh water pages lost their water temperature overnight (11 December 2026)

Dun Laoghaire Baths showed "No water temperature estimate in this update" from the 01:30 UTC build of 11 December,
though the 23:13 build of 10 December had a figure. It was the intended rule, made visible by a failed request and a
busy night. No page changed.

- **What happened.** The other nations' estimates read the 7-day air of cached forecast cells at most 30 hours old
  (`DIRECTORY_AIR_MAX_AGE_H`). A cell is asked for again after 22 hours, at most 40 a build, and only when
  `rainfall.spare_for` says the calls are spare with the ensemble's day held back. At 23:11 on 10 December the build
  asked for 40 cells and Open-Meteo's handshake timed out (site.yml run 48668165614). From 01:28 the 40 cells fetched
  about 30 hours before were too old, and every full build until 10:39 held its request (`held: 40`). That is
  `spare_for` saying no; the likely reason, not checked against the ledger, is that a night of 26 merges spent the
  day's calls faster than the even spread it allows. Ireland went from 236 sites with an estimate to 97
  (`build.ireland.water_temperature_estimate.missing.air` 146), Wales 107 to 38, Northern Ireland 32 to 17. Batches
  of 40 came back at 10:39, 10:47 and 14:00, the last 13 at 17:00; the 17:29 build had 243 in Ireland, none missing.
- **Already decided, kept.** A site with no fresh air says it has no estimate rather than show an older figure
  (#492 stage 4, "The other nations' directories" comment in `build_site.py`). The directories' cells come after the
  users the ration was planned for. Both stand.
- **Fixed (new).** The build's health said `asked: 40` for the failed request, because `fetch_forecast` logs a
  failure and returns without raising. `build.directory_air` now also has `fetched`, the cells that came back.
- **Needs Ethan.** The refresh window is 8 hours (22 to 30). Any 8 hours of held or failed requests empties the cells
  of one batch, and the cells all fall due together. A longer age (for example 48 hours: the file still holds the
  forecast air for the hours since) would have kept every figure overnight with no extra calls, but the estimate would
  then rest on forecast air for up to a day. That is a change to what the figure is, so it is his.

## Daylight on a water's page (11 December 2026)

Every water's page with a position (England, Wales, Scotland, Northern Ireland and the Republic) gets a Daylight tile
after the tide's stream. The user walk "A sea swim in Cornwall" (docs/USEFUL-IDEAS-2026-12.md) found no wind and no
daylight on a beach's page. Code: `src/dipcast/daylight.py`, `water_tiles.daylight_tile`.

- **No wind, thunder or UV here** (**new**, a finding, not a choice of wording). The build asks Open-Meteo for wind,
  gust, wind direction, thunder and UV only for the 141 forecast places (`attach_weather`). The 906 waters get only
  the hourly rain and air of the cells cached for the click-anywhere file (`FORECAST_VARIABLES` is
  "precipitation,temperature_2m"). Wind there would need new calls or a new variable, and Open-Meteo is near its
  daily limit, so it is left out. Only 39 of 464 English bathing waters, and none of 114 Welsh, sit within 2 km of a
  forecast place, and a river or lake place's wind is not the wind on an open beach, so none is borrowed. Idea 10 (wind and waves at beaches) stays
  blocked on a source that adds no Open-Meteo calls.
- **Daylight is worked out, not fetched** (**new**). NOAA's solar equations from the water's point and the date, no
  request. Checked against the times Open-Meteo gave the 141 places in the live build of 11 December: same minute or
  one minute apart on all 705 days. Seconds are dropped, as Open-Meteo drops them, so a place's page and a water's
  page nearby say the same time.
- **The face leads with sunset** (**new**): "16:18", then "Sunset today. Sunrise 08:11. Light until about 16:57." In
  winter, sunset is the time a swimmer plans around. "Light until" is civil twilight (sun 6 degrees down). A small
  "sunset" beside the figure broke in two in a 375 px tile, so the line names it. Follows "Every tile leads with a
  figure" (**already decided**, 9 December) and a place's Daylight condition (**already decided**: "08:15 to 15:45").
- **The sheet** (**new**): five days, each "Fri 11 Dec: sunrise 08:11, sunset 16:18, 8 h 08 min of daylight. First
  light 07:32, last light 16:57.", and a note: worked out for a clear, flat horizon at sea level; cliffs, hills and
  cloud make it darker sooner; UK time (Irish time is the same).
- **After midnight** (**already decided**: "After midnight, every page takes the reader's day"). A sixth day is
  written hidden; `DAY_SCRIPT` drops the passed rows, and the tiles' script moves the face to the reader's day from
  `data-light`.
- **No verdict** (**already decided**). The tile says when the sun is up. It says nothing about whether to swim.

Checked: Porthmeor from the test fixture with the clock at 10:00 UTC on 11 December, at 375 px and 1,440 px in
headless Chrome, face and sheet, no script errors. `tests/test_daylight.py`, `tests/test_water_tiles.py`. Not
checked: Safari, a screen reader, all 906 pages from a live build.

## Focus that leaves a sheet shuts it (11 December 2026)

A keyboard check of a place's page and a water's page, at 375 px and 1,440 px in headless Chrome over the 11 December
17:22 build. Opening a tile by Enter put focus on Close, and Escape shut the sheet and returned focus to the tile, as
decided ("The app look", 8 December 2026). But Tab past the sheet's last control went on to the tiles and links of the
page under it: 23 stops in a row on River Dart, Sharrah Pool and 24 on Weston-super-Mare Uphill Slipway, every one
hidden by the sheet or its dimmed page. A keyboard user could not see where they were.

- **New.** Focus that moves out of an open sheet shuts it, on a place's page (`preview/app.js`) and a water's page
  (`water_tiles.SCRIPT`). It is the keyboard's "click outside", which already shut it. Shift+Tab from Close to the
  sheet's own tile shuts it too. A click on the tile is left to the click handler, which shuts it as before.
- **Already decided, kept.** A sheet is a section with a heading button, not a dialog. Focus is not held inside it.
  Escape, Close and a click outside still shut it, and focus still goes back to the tile.

Checked in headless Chrome at 375 px and 1,440 px, with this branch's script over the live pages: after the sheet's
last control, the next Tab lands on the next tile with the sheet shut. Not checked: Safari, VoiceOver, a real phone.

## The day picker's unselected days, darker for contrast (11 December 2026)

A contrast check of the swimmer pages against WCAG AA, computed from the design tokens in headless Chrome over the
11 December 17:22 build. One text failed: on the home page, Plan, an area and Saved, the day picker's unselected days
("Sat", "12") were muted `#56666f` on the track, 12% ink over the page, which is 4.27:1. Body text needs 4.5:1.

- **Fixed (new).** Those two words take the darker grey the site already uses for a missing level's words, `--k-na`
  `#4f5a62`: 5.07:1 on the track. The selected day keeps ink on white. The track, the sizes and the weights are
  unchanged.
- **Already decided, kept.** Muted text is 5.4:1 on the page ("The app look", 8 December 2026). That figure was for
  the page; the track is darker than the page, which is where it fell short.

Everything else the check reached passed: the level words on tiles and in the river's top-down grid, the day strip,
the conditions, the water pages' tiles and sheets, at 375 px and 1,440 px. Text over photos was not checked.
`tests/site_preview.test.cjs` computes the ratio from the tokens.

## A place's tiles keep their gap on a phone and a tablet (11 December 2026)

At 375 px, Behind the level, Upstream and a river's new "from the top down" tile sat edge to edge on a place's page,
while every other tile had 12 px between them (River Dart, Sharrah Pool, 11 December 17:22 build). From 620 to 959 px
every tile on the page touched the next. The cause is the 5 December rule that set a section's top margin to 0 when
sections were headings under rules; since tiles (8 December), that rule left them touching wherever the other gaps did
not reach.

- **Fixed (new).** Under 960 px each tile after the first has 12 px above it, the gap the phone already used between
  the others. Elsewhere's sheet, which takes no room, is left out. From 960 px the tiles are a flex row with its own
  16 px gap, unchanged.
- **Already decided, kept.** Tiles at 18 px corners, no shadow ("The app look", 8 December 2026).

Checked in headless Chrome over the live build with this stylesheet, at 375, 768 and 1,440 px, on River Dart, Sharrah
Pool and Ribble at Stainforth Force: every gap under 960 px is 12 px, and 1,440 px is as before.

## The river's top-down grid is a named table (11 December 2026)

A screen reader check of "River Dart from the top down" through Chrome's accessibility tree (`Accessibility.getFullAXTree`)
over the 11 December 17:22 build. The grid already reads well: a table, each place a row header, each day a column
header ("Show Saturday 12 December"), and each cell the full words ("Saturday 12 December: moderate risk"), with the
short word and the colour mark hidden from it (**already decided**, "A river from the top down"). One gap: the table had
no name, so a reader moving by tables heard only "table".

- **Fixed (new).** The table is named by its sheet's heading (`aria-labelledby="riverdays-h"`): "River Dart from the
  top down, table". Nothing on screen changes.

Also checked and passing, nothing changed: a place's day strip (each day a link named "Friday 11 December: moderate
risk", the day shown marked current), the days near a town on an area page (each day "Show the list for ..."), and the
water pages' tiles (each a heading holding a button that says whether it is open). Not checked: VoiceOver or NVDA
themselves, Safari.

## Accessible toilets and disabled parking from OpenStreetMap (11 December 2026)

Idea 15 in [USEFUL-IDEAS](USEFUL-IDEAS-2026-12.md), "Step-free and easy entry", for disabled swimmers and families
with young children. It builds on "Toilets and car parks from OpenStreetMap" (11 December 2026): the same file, script
and credit. Code: `scripts/make_amenities.py` (the `wc`, `badge` and `edge` keys), `src/dipcast/amenities.py`
(`access_face`, `access_sheet`), `water_tiles.access_tile`, and `preview/app.js` (`accessSaid`, `accessHtml`).

- **An "Accessible toilet and parking" tile** (**new**). On a place's page it follows "Toilets and parking"; on every
  water's page it follows that tile too. It leads with the nearest public toilet mapped as wheelchair accessible, then
  the nearest disabled parking: "Accessible toilet 430 m", "Disabled parking 350 m: 4 disabled spaces. As mapped, not
  checked." With no accessible toilet mapped, the parking leads and the line says none is mapped. Neither mapped: no
  tile.
- **A gap is never "not accessible"** (**new**, following "a gap on the map is not a gap on the ground" in the toilets
  section). Most toilets and car parks carry no access tag, so the sheet says: "As mapped by volunteers, not checked.
  Most toilets and car parks have no access mapped at all, so one missing here may still be there. Nothing here says
  whether the way from the road to the water's edge is step-free." The face never says a place lacks access.
- **Kept apart from the nearest three** (**new**). The toilets tile keeps the three nearest of each kind. The nearest
  accessible toilet is often a fourth or fifth, so the script keeps it on its own (`wc`), and the nearest disabled
  parking (`badge`) the same way.
- **What counts** (**new**). An accessible toilet: a public toilet (the toilets tile's rule) tagged wheelchair=yes or
  designated. Disabled parking: a public car park with capacity:disabled above 0 or "yes", or a disabled bay
  (parking_space=disabled) not mapped private. A bay drawn on its own says "a disabled bay"; a car park with a number
  says "4 disabled spaces". "Disabled parking", not "Blue Badge": the Republic's permit has another name.
- **At the water** (**new**, in the sheet only): a beach, slipway, bathing place or swimming area within 500 m that
  carries a wheelchair tag (yes, limited or no), said as mapped ("mapped as partly wheelchair accessible"). A slipway
  with no tag is not listed: a slipway is not step-free by being a slipway, and some are steep or weeded.
- **No tile without the toilets tile's guide rule** (**new**). The toilets tile gives way to a verified guide note on
  parking or toilets. This one does not: the guide holds nothing on access yet.
- **No filter or search line yet** (**new**, a decision not to build). See the counts below.
- **The query** (**new**). One polite cut through Overpass, 20 points a query (40 timed out), 53 queries, 12 s
  apart. `--access-only` asks only for toilets with a wheelchair tag, car parks with capacity:disabled, disabled bays
  and tagged beaches and slipways, and adds those keys to the file, leaving the morning's toilets and car parks as
  they were. `--raw` keeps each answer, so a rerun after a timeout goes on from where it stopped.

### Coverage: places only, so far

On the evening of 11 December the public server (overpass-api.de) answered 502s and timeouts, then said this
machine's queries are banned. The ban may come from all the sessions on this machine, not this cut alone. No
further query was sent. The answers already saved cover the first 120 of the 141 places (6 queries), and no water.
Those 120 places have the keys; the other 21 places and all 906 waters have none, so they show no tile, the same as
a place where nothing is mapped. The water page's tile is built and tested but shows nowhere until the cut is
finished. Finishing it needs another Overpass server or a local one (Ethan).

Finished on 12 December 2026 from Geofabrik's extracts, with no Overpass server: see "Getting in for every place and
water, from OpenStreetMap's extracts" (12 December 2026).

What the 120 places have within reach:

- An accessible toilet within 1 km: 44. Disabled parking within 1 km: 29. Either: 54 (45%). Both: 19.
- A beach, slipway, bathing place or swimming area with a wheelchair tag within 500 m: 0. In an earlier wider pull
  round the first 60 places there were 37 slipways, 21 beaches, 5 swimming areas and a bathing place within 500 m,
  and not one carried a wheelchair tag. Three paths had ramp:wheelchair=yes. So "At the water" will almost never
  show, and the map cannot answer "can I get in here step-free".
- Of the 1,365 public toilets in the morning's cut, 577 are tagged wheelchair yes or designated, 99 no, 42 limited
  and 645 carry no tag. About half have no tag at all, which is why a gap is never said as "not accessible".

**No filter or search line** (**new**, a decision not to build yet). A filter "Accessible toilet within 1 km" would
hide more than half the places, many of which will have one that nobody has tagged. That reads as "these are not
accessible", the claim this tile is careful never to make. Waters have no data yet. Reconsider when the cut covers
the waters, and only as a line that says what is mapped, not as a filter that hides places.

Checked: `tests/test_amenities.py` and `tests/site_preview_amenities.test.cjs`; Wallingford Beach in a local preview
(scripts/preview_redesign.py, the live forecast of 11 December 17:29 with this branch's file for that place) at
375 px and 1,440 px, the tile and its sheet: "Accessible toilet 260 m. Disabled parking 250 m: 4 disabled spaces.
As mapped, not checked." There the guide has a verified parking note, so "Toilets and parking" is not shown and this
tile is. Not checked: a water page in a browser (no water has the keys yet), Safari, a screen reader.

## An area's places alone on their water fill the card rows (11 December 2026)

On an area's page each place alone on its water had a list of its own, so it took a row by itself: one card to a row,
the rest of the row empty. In Cumbria and the Lake District, 13 places from Bassenthwaite Lake to Wastwater ran down the
left half at 375 px and the left quarter at 1,440 px. And a place with no photo sat 16 px lower than the cards beside
it: its grey square took the 16 px top margin of the page's "Nothing found" line (`.none`).

- **Fixed (new).** The places alone on their water share one list after the named groups, so they are two to a row on
  a phone and four at 1,120 px, as decided for an area's cards ("The app look", 8 December 2026). Where named groups
  come before them, the list is headed "Other places" (**new words**), so the first of them does not read as one more
  place on the river above. An area with no group has no heading, as before. A group of two or more is unchanged.
- **Fixed (new).** The grey square of a place with no photo has no top margin, so it is level with its row.
- **Already decided, kept.** The groups' order (most places first, then by name), a river's "from the top of the river
  down", and every card's name, level word and five-day marks.

Checked in headless Chrome at 375 px and 1,440 px over the 11 December 17:22 build with this branch's script and
stylesheet: Cumbria's page has four named groups, one river and "Other places" with 13 cards, and Ullswater, Pooley
Bridge (no photo) sits level with its row. Not checked: Safari, other areas by eye.

## The Research Lab on a beach's page, exhibit 10, and where each result is used (11 December 2026)

Follows "The Research Lab on a river place's page, and why not on a beach's" (11 December 2026, above), which found no
exhibit with a per-beach result and left beach pages unchanged.

- **Exhibit 10, "Rain at the beach"** (**new**), `lab/beach-rain/`. The coastal C1 test and its Welsh, Northern Irish
  and Irish reads had no exhibit, though they are why every beach page carries "past samples here by rain". The page
  answers "Is a beach's sample more often over 500 E. coli after rain?" from the pooled shares (England 5.7% after 10 mm
  or more in 2 days, 0.6% after 2 dry days), lets a reader pick any of 769 beaches and see its own split, gives the
  test in the file's own `tested` sentences, and says what it cannot tell: not a chance for today (Brier skill 2.9%),
  not shown on forecast rain (#858), spills not shown to add (C2, C3). It reads `coastal_rain_history.v1.json`, the
  file the beach pages already read, copied into `lab/data/`; nothing is typed. Beach names come from the site's
  `water/index.json`, and the list of beaches sits in a fold, since 765 names would be a page of their own. Exhibit 9's
  pager now leads to it, and every "All nine exhibits" says ten.
- **A Research Lab tile on a beach's page** (**reverses** the same-day "no beach page changes", because exhibit 10 now
  holds the beach's own figure). On every coast page whose past samples after rain are counted, England, Wales,
  Northern Ireland and Ireland, the last tile is "Research Lab", led by the after-rain count: "0 of 17 over 500. Past E. coli
  samples here after 10 mm or more of rain in the 2 days before, 2012 to 2026. After 2 dry days, 0 of 79." (Porthmeor).
  Its sheet says what the figure is, that it is not a chance for today and not a water test, links the exhibit opened
  on the beach, and names the tile that holds the full line. #907's pattern: the figure first, then the route.
  The unit is "E. coli", as the Last sample tile beside it gives one, but in the line under the figure: "of 17 over
  500 E. coli" beside the figure put "E. coli" alone on a second line at 375 px (checked in a screenshot).
- **Exhibit 10 on the Research page's list of exhibits** (**new**), with a 320 px cover taken from the front page's
  drawn cover by the Lab README's recipe. Not on Accuracy (**already decided**): Accuracy links one exhibit, 3, beside
  the E. coli scores, and has no list of exhibits.
- **The full line stays where it was** (**already decided**: "A beach's page as tiles" keeps every prose line, and a
  test holds it). Moving it into the Lab tile would have broken the line under it, "as wet as the after-rain samples
  above". The face's figure repeats a count from that line; the words are not repeated.
- **No tile on an inland water** (**already decided**, rain_history: inland lines count over 900 and were not tested).
- **No colour, no level, no "safe"**: a count of past samples. "None was over 500" is said as plainly as a count of 3.
- **The Lab front says where each result is used** (**new**). Each exhibit tile ends with "On the site: ...": which
  page or tile shows it, or, for exhibit 7, that it is on no place's page because its points are not joined to places,
  and, for exhibit 9, that the weather model is not used yet. A test holds one such line per tile.
- **Lake tiles unchanged** (**already decided**, "The Research Lab on a place's page"): they already lead with exhibit
  9's own per-lake figure, the sampler's algae checks. Exhibit 9's per-lake result for the weather itself is a score
  gain, and no score goes on a swimmer's page.

Checked: node tests (1,358), pytest water_tiles, water_pages and lab_build (60); a scratch build of the Lab and ten water
pages (Porthmeor from the live values of 10 December, the rest the test fixture) with the live `water/index.json`, in
headless Chrome at 375 px and 1,440 px, clock fixed at 09:00 UTC 11 December, no script errors. Not checked: a full site
build, Safari, a screen reader, the exhibit on a phone with the beach list open by touch.

## The water temperature after midnight (11 December 2026)

Idea 5's night gap (docs/USEFUL-IDEAS-2026-12.md). A place's estimate (`water_temp_est`) is dated the build's day. From
midnight until the first build of the new day, the page takes the reader's day ("After midnight, every page takes the
reader's day"), and `waterTemp` (preview/model.js) found no figure for it. Checked with the clock at 00:30 on 12
December over the live build of 20:01 on 11 December (141 places):

- **What went blank.** All 48 lakes: Conditions had no Water row, the text for a group chat had no water, Compare said
  "No reading", and an outing's Water cell said "No reading". A river with no figure for the new day (a summer
  estimate, or a day outside #906's gate) went blank too; none did in this build. The 93 rivers carrying
  `water_temp_days` already had the new day's figure (#906) and still show it. A sensor's reading under a day old
  was never affected.
- **What did not.** A water's page (`water_tiles.sea_tile`, `coastal.water_line`): the air estimate is printed with its
  date ("Fri 11 Dec", "Water about 9 °C on 11 Dec: ..."), and the sea model's five days move with the day script
  (#892). Nothing goes blank there, so they are unchanged (**already decided**, "After midnight, every page takes the
  reader's day", looked at and left alone).
- **Now (new).** On the reader's day only, when the build's figure is the day before's, the page shows it with that
  day in the figure's own words: "About 9 °C, estimated for Friday", with the line its test gave it ("A provisional
  estimate, typically within 2 °C in a test on past winters"). That error was measured for the day it is dated, so
  it stays true. The day goes wherever the figure goes: the text for a group chat ("Water about 9 °C, estimated for
  Friday."), Compare, and an outing's cell ("Provisional estimate for Friday", not "for today"). What each figure was
  tested on keeps the estimate's own row.
- **Order.** A reading under a day old first, then an estimate dated the reader's day, then a river's figure for that
  day from the days ahead (#906, tested for that lead), and only then yesterday's dated one. A figure two or more days
  old shows nothing, and a later day never takes it.
- **Not reversing** the rule that an older estimate is never shown as today's (index.html, "not estimated today";
  #492 stage 4 for the other nations' directories, which is about the build's inputs). The figure is not today's and
  says so, as a water's page already does.
- **Left alone.** The outing has the place's estimate but not its days ahead, so at a river after midnight it shows
  yesterday's dated figure, not the new day's. Plan's picture (`dayplan.js`) still lists the water as not known after
  midnight, which is true. The classic page (`index.html`) is unchanged.
- **Width.** At 375 px the figure runs to three lines in its tile beside Daylight's two. Kept: the day belongs in the
  figure, which is the part the chat text and a quick look take.

Checked: `tests/site_water_temp_night.test.cjs` with fixed clocks in TZ=UTC and TZ=Europe/London; all node tests in
both; the live page for Rutland Water Whitwell Creek with this branch's three scripts in headless Chrome at 375 px and
1,440 px, the clock at 00:30 on 12 December, no script errors and no sideways scroll. Not checked: Safari, a screen
reader, a live build at night.

## A share picture for each water's page (11 December 2026)

Each of the 906 water pages now has its own share picture, `cards/water/<id>.png` (1200 x 630), named in its
`og:image` in place of the shared `icons/og.png`. A link to a beach on Facebook or WhatsApp then shows that beach.
Code: `src/dipcast/water_cards.py`, `build_site.write_water_pages`.

- **The look** (**already decided**: a place's share card, `cards.draw_spot`). The same slate header, mark and
  wordmark, the same faces and paper, the same 28 px floor. **New**: two white tiles side by side, as on the page.
- **What it says** (**new**). The water's name, "Bathing water in England" (the page's dateline), then the first two
  of the page's own tiles that exist, in this order: sea or water temperature, high water, the rating, the last
  sample. Each tile is read from the page as written, so the card and page cannot differ. Each keeps its date and
  caveat ("Fri 11 Dec. Modelled about 2 km off, typically within 1.6 °C."; "Not this beach's time."), because an app
  keeps a preview for days. Where a line does not fit, its first and last sentences are kept, since the last is often
  the caveat. The foot: "SwimSignal makes no forecast for this water. Check the official page and the signs."
- **No level, no colour, no verdict** (**already decided**: "A beach's page as tiles"). A test refuses level words
  and "safe" in every card's text.
- **Its address changes only when its words do** (**new**). The words are hashed. The hash goes on the address
  (`?v=`), so an app fetches the new picture once and not before. A card already drawn for the same words is kept in
  the cache (`DIPCAST_CACHE/water_cards`, which persists with the state) and copied, not drawn again.
- **Build time** (**new**, measured 11 December on this Mac under a load average of 9 to 13). From an empty
  cache: 906 drawn in 8.7 s. With the cache: 906 copied in 0.8 s. Drawing is capped at 20 s of drawing a build
  (`DRAW_BUDGET_S`): past that, a water with no kept card keeps `og.png`, and a later build draws it. Saved in 32
  colours: 18 KB a card, 19 MB for all 906, instead of 52 KB in full colour. In steady state, a card is drawn again
  when the next high water or the day's sea figure changes.

Checked: all 906 pages and cards written from the live directories of 11 December. The cards were looked at for
Porthmeor, Belmullet (the longest name), Aberafan, Aberdeen and Ballycastle. `tests/test_water_cards.py`,
`tests/test_water_pages.py`. Not checked: how Facebook and WhatsApp show it (it needs a live link and their
debuggers), a build on the runner.

## A water's page in a search result (11 December 2026)

Facebook referrals fell from 143 a week to 3, so a search for a beach's name is the other way in. This changes the
head of the 906 water pages (`water_pages.title`, `description`, `structured_data`). It changes the title's words
and the description's middle. It keeps the 4 December decision that a description ends with the caveat
("In the head" in "A page for each bathing water outside the forecast").

- **The title leads with the name and the words people search with** (**reverses** "Longniddry bathing water:
  rating"). "Exmouth: bathing water quality and water temperature", or "and sea temperature" where the sea model
  gives the page a figure. A name too long for 60 characters keeps "bathing water quality" alone. One of the
  Republic's monitored waters is "water quality samples": it is not a bathing water. Why: no title said "water
  quality", the words of a search, as the spot titles lacked "sewage" before 13 November.
- **The description gives the figures, each dated and named, and still ends with the caveat** (**new** middle;
  the ending is **already decided**, 4 December, shortened to "Not a forecast."). In order: the name and where; a
  restriction the EPA lists for the season or in force; the rating with its year and agency, or DAERA's words with
  its sampling day; the last sample's day; the temperature on the build's day, "Sea about 9 °C on 11 Dec (model)."
  or "Water about 13 °C on 11 Dec (estimated)."; then "Not a forecast.", on every page. Where the whole would pass
  155 characters, the least wanted goes first: the temperature, then the sample's day, then the place's words (the
  county, then the nation). The caveat, the rating and the name stay. Why: every one of the 906 was 162 to 279
  characters, so a search result cut it before the caveat, and none named a sample's day or a temperature. Each
  figure carries its day because a result can be shown for weeks. No SwimSignal level and never "safe" (a test).
- **The structured data says what the water is** (**new**). A schema.org `Beach` on the coast or an estuary,
  `LakeBodyOfWater` or `RiverBodyOfWater` inland, `Place` where the source gives no kind (Rea's Wood, "inland").
  It now has a plain description ("A designated bathing water on the coast in England, listed by the Environment
  Agency."), the nation as `containedInPlace`, and a position for England and Wales too, from the sampling points
  the page already uses. A `WebPage` about it gives the build's time as `dateModified`. Still no rating, no level
  and no temperature in it (**already decided**, 4 December: the Place holds no rating, as a spot's does not).
- **Unchanged:** the canonical address, the share tags, the sitemap (every page written is in it) and robots.txt.

Counted over all 906 pages written from the live directories of 11 December (wave buoys off):

| Missing | Before | After |
| --- | --- | --- |
| Title with "water quality" | 906 | 0 |
| Title over 60 characters before " · SwimSignal" | 44 | 2 (the two longest names) |
| Description over 155 characters | 906 | 0 |
| Description ending "Not a forecast" | 0 | 0 |
| Description with no figure or date | 125 | 0 |
| Description with the last sample's day | 906 | 117 (116 list none, Scotland's 90 among them; 1 dropped for length) |
| Description with a temperature | 906 | 200 (every page has one; dropped for length) |
| Position in the structured data | 540 | 0 |
| Description in the structured data | 906 | 0 |
| Page date in the structured data | 906 | 0 |
| Canonical link, sitemap entry | 0 | 0 |

No description had to drop the nation. `tests/test_water_pages.py`. Not checked: how Google shows the new titles
and descriptions, which only a recrawl and Search Console can tell.

## A cold-water line beside the water temperature (11 December 2026)

Idea 7 in [USEFUL-IDEAS-2026-12](USEFUL-IDEAS-2026-12.md). **New, and the wording needs Ethan's sign-off**: it is
public safety wording. Code: `preview/model.js` (`coldSaid`, `COLD_LINE`), `preview/app.js` (`condsHtml`),
`water_tiles.py` (`COLD_LINE`, `sea_tile`).

- **The source.** The RNLI's page "Cold water shock"
  (https://rnli.org/water-safety/know-the-risks/cold-water-shock, read 11 December 2026). It says anything below
  15 °C is defined as cold water; that the sudden cooling causes a gasp and uncontrolled breathing; that the initial
  effects pass in less than a minute, so don't try to swim straight away; and "Relax and Float to Live".
- **The line**: "Cold water. Below 15 °C is cold water, the RNLI says. The shock can make you gasp and breathe fast.
  It passes in less than a minute: don't try to swim straight away, relax and float." and a link, "RNLI: cold water
  shock". The same words on both kinds of page; a test holds them equal.
- **When it shows**: only when the water figure shown is under 15 °C, the RNLI's own line. At 15 °C or with no figure,
  nothing. No figure is never read as warm water (**already decided**: missing data is never a negative observation).
  An estimate of 15 or 16 °C can still be colder than 15, given its error of about 2 °C; the line follows the figure
  shown and does not guess. Ethan may prefer a margin.
- **Where**: a place's Conditions, under the tiles, in the style of the lake shore line, for the day picked (the water
  figure is there for today, and for later days at a river from October to December). A water's page: first in the
  sea or water temperature tile's sheet, and a short "Cold water, by the RNLI's measure." on the tile's face. The face's
  pointer follows the reader's day with the sea figure.
- **No verdict** (**already decided**: no swim or no-swim call, "Looked at and left" in USEFUL-IDEAS). The line says
  what the RNLI says cold water does and what it advises. It does not say whether to swim, and never "safe".
- **Reverses** "No safety or cold-water words" in "The water temperature on the next four days" (11 December), which
  left idea 7 to Ethan. This is that idea, built for his decision; it should not merge without his word.

Checked: River Wharfe at Burnsall (About 7 °C, live data of 11 December, preview server) and Porthmeor (test
fixture, 12 °C) at 375 px and 1,440 px in headless Chrome, no script errors. `tests/site_cold_water.test.cjs`,
`tests/test_water_tiles.py`. Not checked: Safari, a screen reader, the classic page (not changed), Compare, Plan and
the text for a group chat (not changed).

## The directories' air is asked for once more after a failed request (11 December 2026)

Follows "Why Irish and Welsh water pages lost their water temperature overnight" above. At 23:11 on 10 December one
40-cell request for the other nations' air timed out and nothing asked again until a later build. Now
`build_site.directory_air` asks once more in the same build, for the cells that did not come back only. No page
wording changes; a site still says it has no estimate when no cell is fresh enough.

- **One retry, in halves** (**new**). When the request fails or comes back short, the missing cells are asked for
  again in two smaller requests (`DIRECTORY_AIR_RETRY_PARTS`). The same fetch, the same two attempts a request and the
  same timeouts. No other cell, no other Open-Meteo request. A half that brings nothing back ends the retry, so a
  second failure costs one more request's wait, not two.
- **The same gates as the first request** (**already decided**, kept). Each half goes only if `rainfall.spare_for`
  still says the calls are spare with the ensemble's day held back, and not while Open-Meteo is taken as down
  (`rainfall.OUTAGE_AFTER`: two failed forecast requests in a row stop requests for 10 minutes). A cell that failed
  is let go from fetch_forecast's hold (`rainfall.forget_failed`), or the retry would send nothing.
- **The 30-hour age is unchanged** (**already decided**, #492 stage 4; raising it is Ethan's, as the section above
  says). A retry that also fails leaves exactly the cells and estimates a build with no request would have.
- **Health** (**new**). `build.directory_air` gains `retried` (cells asked for again), `retry_fetched` (of those, the
  cells that came back) and, when it happens, `retry_held` (cells the retry did not ask for). `fetched` now counts
  cells that came back at either try. `calls` includes the retry's requests.

Not established: whether the retry would have run, or worked, at 23:11 on 10 December. That build's log (site.yml run
48668165614) has a failed click-anywhere request at 23:09:45, two minutes earlier. If no forecast request succeeded
between the two, the directories' failure was the second in a row and the outage rule would have held the retry. Had
it run and worked, those 40 cells would have stayed under 30 hours old through the held builds of 01:28 to 10:39.
`tests/test_water_temp_estimate.py`.

## The Research Lab from the pages that ask its questions (11 December 2026)

Ethan asked for the Lab to be joined to the site much better. Before this, of the prose pages in the sitemap, only
Research and data listed the exhibits, Accuracy linked exhibit 3 and the satellite lakes page linked exhibit 1 for a
chosen lake. A place's page and a beach's water page already carry the exhibits that hold their own result
("The Research Lab on a place's page", "The Research Lab on a beach's page", above); they are unchanged. So are the
overflow pages and the Lab's exhibits.

Each new link is one plain line, or one sentence added to a paragraph, saying what the exhibit shows. No figure is
written into a link, so none goes stale. 17 links on 10 pages:

- **Accuracy: exhibits 7, 8 and 10 beside exhibit 3** (**reversing** "Not on Accuracy" in "The Research Lab on a
  beach's page, exhibit 10", earlier today, which kept Accuracy to one exhibit). Why: Ethan's ask, and Accuracy is
  where a reader asks how the estimate did on samples it never saw. 7 is the river tests (summer and winter), 8 the
  lake test, 10 the beach rain test. The four are routes, two to a row from 541 px, one on a phone, with the E. coli
  scores where exhibit 3 already was (**already decided**, 5 November: the exhibit sits with the E. coli scores).
- **Method** (**new**): exhibit 2 under "Which overflows reach the spot", exhibit 6 under "Each overflow's weight"
  (said as the model's own accounting, not a measurement), and exhibits 3, 7 and 8 at the end of Test 3. Both
  overflow lines say "in England", as exhibits 2 and 6 do ("The prose pages and the Lab, checked against each
  other").
- **E. coli samples** (**new**): exhibit 3 under "How the hindsight estimate was made" (both read the same
  `ecoli_evidence` file), exhibit 10 under the coast, Wales and Ireland section.
- **About** (**new**): one sentence after the winter test's, naming exhibit 7. The test's own sentence is unchanged
  (`tests/test_prose_polish.py` holds it).
- **Satellite lake observations** (**new**): exhibit 9 after "the Environment Agency's own checks are on each spot's
  page", with "A check is what the sampler saw, not a toxin test."
- **Sampling planner and Sampling partners** (**new**): exhibit 5, the same gaps on a map, place by place.
- **For organisations and For event organisers** (**new**): exhibit 2 where each says the spot lists the overflows
  upstream ("Are there CSOs upstream?" and the checklist's "Know what drains into the water"). For organisations links
  each tool once ("For organisations and Sampling partners on the wide frame"); this is the page's only Lab link.
- **Bathing water ratings** (**new**): exhibit 10 after "A rating describes past seasons", for a beach: how often its
  past samples were over 500 E. coli after rain and after dry days.
- **Not added.** Coverage keeps its official links only (**already decided**, "The foot, the menus and the pages,
  cut", 8 December). Lake temperatures: exhibit 9 reads the week's weather, not the water's measured temperature, so
  it does not answer that page's question. Spill durations and "Overflow records to check": no exhibit answers how long
  a spill lasted or which record to check. Exhibit 4 covers two places and is on both places' pages.

`tests/test_lab_build.py` holds each page's links; `tests/site_verification.test.cjs` holds the four routes on
Accuracy. Checked: a scratch copy of the nine changed pages (Accuracy with the live `verification.json` of 11
December) and the Lab, every new link answering 200, Accuracy's routes at 375 px and 1,440 px with no sideways scroll.
Not checked: a full site build, the ratings page as built, Safari, a screen reader.

## An overflow's page in a search result (11 December 2026)

The same change as "A water's page in a search result" for the 1,414 overflow pages (`overflow_record.title`,
`description`, `structured_data`, `water_said`). Only the head changes: the title, the description, the share tags that
repeat them, and new structured data. The page's body is unchanged (all 1,414 `<main>` blocks compared byte for byte).

- **The title: the place and its water, then "storm overflow", then the id** (**new**; the 31 October section records
  the body only). "Cuddington, River Thame: sewage works storm overflow (TWL00146)"; where the name and water would
  pass 60 characters, the water goes: "Hope And Anchor Wye St. Ross-On-Wye: storm overflow (DCW00063)", which was
  "Hope And Anchor Wye St. Ross-On-Wye storm overflow (DCW00063)". The place and kind come from the plain name the
  page heads with (**already decided**, 31 October), with "storm" added where the kind lacks it: the annual returns
  list every one as a storm overflow (asset types "SO on sewer network", "Storm tank at WwTW" and so on). The heading on
  the page keeps the plain name. The water is named only when the words before the id stay within 60 characters; the id
  may run past what a result shows, and a search for it still finds the page. An overflow with no name is its company's.
- **The water only where the company names it plainly** (**new**). The receiving water in the feed's row, else the
  return's, cleaned of "(S)", "VIA SWS" and Anglian's "NT", and named only when what is left is a plain name ("River
  Rea", "Cockhaise Brook", "Grasmere Lake", or "a tributary of the River Tame" in the description). 782 distinct
  spellings: "DITCH TRIB OF RIVER GREAT OUSE", "MEDWAY AT WEIR WOOD" and "Groundwater" give no water, and the page's own
  row still shows them as written.
- **The description leads with the latest year's count** (**new**). "2025 annual return: 56 spills, 274 hours, from
  Dŵr Cymru Welsh Water's monitor. Storm overflow on the River Wye, upstream of River Wye, Symonds Yat." A spill count
  and its hours are the monitor's, as the return gives them: not a measurement of pollution, never "safe" (**already
  decided**, 31 October, "Words"). A monitor that worked under 90% of the year says so beside its count. Missing is
  never none: no return under the id says "No Wessex Water annual return is filed under WSX10000, so no yearly spill
  count."; a return with no count says so and gives the last year that has one where it fits. Within 155 characters,
  the least wanted goes first: that earlier year, then the words "annual return", then the water, then the spot's name
  for the number of spots. The count, its year and the company stay.
- **Structured data** (**new**): a schema.org `Place` for the overflow (name, the EA id as `identifier`, "A Dŵr Cymru
  Welsh Water storm overflow on the River Wye." and its position from the feed's row) and a `WebPage` about it with the
  description and the build's time as `dateModified`. No count in the Place: the counts sit in the page's description,
  each with its year.
- **Unchanged:** the body, the canonical address, the shared preview picture, the sitemap.

Counted over all 1,414 pages written from the committed returns and the live site's `data/upstream/` of 10 December:

| | Before | After |
| --- | --- | --- |
| Description with the overflow's own count and year | 0 | 1,365 (1,363 the latest year, 2 an earlier one) |
| Description saying no return is filed under the id | 0 | 36 |
| Description saying the latest return has no count | 0 | 15 |
| Description giving the monitor's uptime (under 90%) | 0 | 79 |
| Description naming the water | 0 | 927 |
| Description naming the nearest swim spot | 0 | 1,305 |
| Description over 155 characters | 1,414 (longest 239) | 0 (longest 155) |
| Title with "storm" and "overflow" | 584 | 1,413 (one emergency overflow) |
| Title naming the water | 0 | 930 |
| Title over 60 characters with the id | 64 | 698 |
| Title over 60 characters before the id | 1 | 25 |
| Structured data with position, description and date | 0 | 1,414 |

`tests/test_overflow_pages.py`. Not checked: how Google shows them, which only a recrawl and Search Console can tell;
that every cleaned water name is the water the overflow discharges to, beyond the company's own words.

## The summer river figure at seven places, built switched off (11 December 2026)

Candidate C1 ([WATER-TEMP-SUMMER-2026-12](WATER-TEMP-SUMMER-2026-12.md), section "C1 at the spots that are an EA
point"): today's river water temperature from May to September, less the Environment Agency sampling point's own past
error, at the 7 river places that are that sampling point. Built behind `DIPCAST_WATER_TEMP_C1=1`, which is off. **No
page changes while it is off**; the build's output was checked equal to main's.

- **If Ethan switches it on, the number changes and the words do not (already decided, #492, and "Water temperature").**
  "About 17 °C" with "An estimate, typically within 2 °C." C1's own held-out test keeps that claim true (9 in 10 within
  2.06 °C). At Ilkley the figure goes up by 1 or 2 °C. No new wording is proposed, and nothing says the figure was
  corrected, since a swimmer reads the same kind of estimate.
- **Where (new).** Wharfe at Ilkley, Ribble at Edisford Bridge, Eden at Armathwaite, Barle at Tarr Steps, Fowey at
  Respryn Bridge, South Tyne at Featherstone, Test at Chilbolton. Today only, May to September; every other place, lakes,
  winter and the days ahead are unchanged.

## The water pages' tiles together on a phone (11 December 2026)

Daylight (#913), the Research Lab tile (#917), the share picture (#924) and the search head (#926) were each checked on
their own. This looked at them together, on all 906 pages written from the live directories of the 11 December 17:22
build (wave buoys off), in headless Chrome at 375 px and 768 px with the clock at 18:30 UTC: Porthmeor, Ayr (South
Beach), Rhossili, Portrush Mill (West Strand), Llandeilo Swing Bridge (river) and Llyn Padarn (lake), every tile's
sheet opened, and every distinct tile face of the 906 pages (4,683) measured in one page at 320, 375 and 768 px.

- **Fixed (new): a figure's small word breaks whole, never inside.** Beside the next high water, "tomorrow" broke as
  "tomor" and "row" at 375 px, on every high water tile each evening once the day's last high water had passed (762
  faces, all of them). The small word is now an inline block, so it goes to the next line whole. Split words at 375
  px: 767 to 5. At 320 px: 3,086 to 38. The words are unchanged.
- **Fixed (new): a tile alone in the last row takes the row** on a phone (two columns) and a tablet (three). Porthmeor's
  Research Lab tile sat in half a row with its line on 7 lines; across the row it is 158 px tall instead of 221. 438
  of the 906 pages have an odd number of tiles. Four columns from 960 px are unchanged.
- **Order: as decided.** Every page follows "A beach's page as tiles", Daylight after the tide's stream ("Daylight on
  a water's page"), toilets after lifeguards ("Toilets and car parks from OpenStreetMap"), the Research Lab last.
- **Dates: none missing.** Each figure that changes has its day or time on the face: Today or the date, the high
  water's day, Now, Sunset today, the rain's 2 days to midday, the overflows' 48 hours, the rating's year, the
  sample's date, the Lab's years. Lifeguards and toilets carry none, as decided.
- **The same fact twice: only where decided.** The Lab tile's figure repeats a count from the past-samples-by-rain
  line in the Rain tile's sheet ("The Research Lab on a beach's page": the figure, not the words). No face repeats
  another face.
- **Contrast and keyboard: no fault.** No text run under 4.5:1 on the 12 views or in the 90 open sheets (charts'
  SVG text not counted). Every sheet opened by Enter with focus on Close, shut by Escape with focus back on its tile,
  and shut by Tab past its last control.
- **Left, with the decision that holds them.** The rows still stretch to their tallest tile. The tallest faces are
  decided words: the air estimate's caveat on the face ("Every water's page as tiles", 6 to 7 lines at 375 px beside
  3 to 4) and the Lab tile's line (4 to 7 lines). Five long lifeguard names still break inside at 375 px ("Nearest:
  Tregonhawke", three pages; Challaborough; Littlehampton East (West)), 38 faces at 320 px. `hyphens: auto` made no
  difference in Chrome; a smaller size for long names would be a new choice, not made here.

Not checked: Safari, a real phone, a screen reader, the waves tile (buoys off), the faces after midnight.

## A place's pages on a phone, checked together (11 December 2026)

A week of separate changes to the app (the tide's stream, days near a town, a river from the top down, the water
temperature after midnight, the cold-water line, accessible toilet and parking, tile gaps, an area's single places in
one grid, focus leaving a sheet) had not been looked at together on a phone. Checked in headless Chrome at 375 x 812
and 768 x 1,024, with this branch's app over the live data of 11 December 21:37 and the clock at 22:30: home, Plan,
Cumbria and the Lake District, Saved, Wharfe at Cromwheel (Ilkley), Coniston Water (Monk Coniston), Luss Bay and
Ullswater (Glenridding). Every tile's sheet was opened from the keyboard (Tab to the tile, Enter), shot and shut with
Escape: 35 sheets at each width.

- **Fixed (new): a discharging overflow hidden on the Upstream tile.** The tile's small line draws each overflow as a
  ring at its distance, a discharging one filled red. Rings at one distance were drawn in the line's order, so a quiet
  ring drawn after a discharging one covered it. At Luss Bay the face said "1 discharging now" in red over a line of
  empty rings: three Strathblane overflows sit 32.9 km up and the one discharging came first. A discharging ring is
  now drawn last (`upstreamSaid`, `preview/app.js`). On the 21:37 data, 20 places had an overflow discharging; at 8 of
  them (Barcombe Mills and seven on Loch Lomond) the red ring was fully covered, and at 10 more a later ring sat
  within 5% of the line's width of it. `tests/site_preview_upstream_face.test.cjs`.
- **Passed, nothing changed.** No text overlapped or was cut off, and nothing but the two sideways tables below was
  wider than the screen. No text under 4.5:1 (3:1 for large text) on its background. Every sheet opened on Enter
  with focus on Close, shut on Escape and returned focus to its tile. No layout shift in the first five seconds,
  here or on the live pages with the build's pre-drawn HTML.
- **Seen, left as decided:**
  - The cold-water line sits under the Conditions tiles, after River level or Lake level, not beside the Water tile:
    "under the tiles, in the style of the lake shore line" ("A cold-water line beside the water temperature", above).
    With a river or lake level shown, one tile stands between the figure and the line. Moving it is Ethan's call
    with the wording.
  - River level reads "0.35 m at Ilkley" with no time ("Conditions gives the river level", 4 December 2026). The
    build shows a reading up to 24 hours old, and after midnight Friday's 21:00 reading is under Saturday's
    "Conditions today". The measured water temperature and river cloudiness both give their age.
  - The river's top-down table shows three days at 375 px and scrolls for the other two ("A river from the top
    down"); Compare shows two places and scrolls for a third ("Compare these spots"). Both tables end on a column's
    edge at 375 px, so nothing on screen shows there is more.
  - "Disabled parking 330 m: disabled spaces." where the car park is tagged with no number ("Accessible toilets and
    disabled parking").

Not checked: Safari or a real phone, a screen reader, widths other than 375 and 768, the map view.

## Statements no longer true, corrected (11 December 2026)

An audit of every count, nation list, "trial", "new" and dated claim in the home page's head, the prose pages, the
site's own pages, the Lab's front page, the manifest and the share descriptions, against the code and the committed
data. Words only. Most claims were still true: the forecast covers listed rivers and lakes in England (103 rows in
`spots.csv`, 18 in `spots-osm.csv`) and 20 Scottish places as a trial (`spots-scotland.csv`; Gate B has not passed,
`scotland_trial.py`); a tap on the map is England only (`DIPCAST_SCOTLAND_ANYPOINT` is not set in `site.yml`); the
data page's "about 26,000" places and "about 9,700" waters match `data/raw/places.json` (26,211) and `waters.json`
(9,696). Counts the build fills (About's figures, the home page's place count) were left to the build.

- **Corrections of fact** (each keeps the decided wording around it):
  - Coverage: each water's page "with its rating, its past samples" (**already decided**: "A page for each bathing
    water outside the forecast", 4 December). SEPA's list has no samples and DAERA gives an indicator, not a rating.
    It now says the page shows what the official source publishes, and says those two gaps.
  - For organisations, "On the coast": "The coverage page links the official results for each English beach." Since
    8 December the coverage page keeps one official link per nation ("The coverage page keeps its official links
    only"). Each beach's own page now does that.
  - Data files: "the coverage page asks NRW for those in the reader's browser" is now "each water's own page links
    NRW's profile for those".
  - Testing this winter: "From October to April nothing tests it" (the winter test of 24 November, About's own
    sentence since 11 December); "the steps are at the bottom of the home page" and "Copy link to this spot" (the
    redesign has neither: the steps sit with Saved's alerts on an iPhone, and a place has a share button);
    "opening Today's EA advice loads the Agency's own panel" (the redesign shows advice it has read above the
    forecast and has no panel).
  - The Lab's front page, the Research page and two exhibits' descriptions: exhibits 2 and 6 read the English spot
    lists only, so "a swim spot" and "each listed spot" now say England (**already decided** for the exhibits' own
    pages: "The prose pages and the Lab, checked against each other", 11 December). Exhibit 10 holds no Scottish
    beach, so "every bathing beach" names the four nations it holds, as its own description does.
  - The manifest's description said England alone. It now says the Scottish trial, as the foot does.
- **New**: the home page's description adds one sentence after the forecast's own words: "Each bathing water on
  England's coast and in Wales, Scotland, Northern Ireland and Ireland has its own page too, with its official
  records." Not "with no forecast": three Scottish bathing waters (Dores, Loch Morlich, Luss Bay) are also trial
  places.

Terms and Privacy are not changed (**already decided**: they are not reworded, facts included). Their sentences
that the 8 December cut made false (Privacy: the Welsh list and "Today's EA advice" on the Coverage page asking
environment.data.gov.uk; Terms: the four nations' data "shown on the Coverage page", NRW's forecasts shown, "a
river or lake in England" without the trial, and "the overflow data does not cover" Scotland) are listed in the PR
for Ethan, each with a suggested sentence.

Not changed, for Ethan: every water page says "SwimSignal makes no forecast for this water", which is false at those
three Scottish waters while the trial forecasts them; and a place's E. coli row says "Tested only for May to
September" (`preview/model.js`) beside the winter test.

## A water's page that is a trial place links its forecast (11 December 2026)

Three of the 906 water pages said "SwimSignal makes no forecast for this water" about a water the Scotland trial does
forecast: Dores (`sepa-200305`), Loch Morlich (`sepa-366986`) and Luss Bay (`sepa-125079`). Each is a trial place under
SEPA's own id (`spots-scotland.csv`, source "sepa"). The water pages never looked at the forecast places except to
list the nearest by distance, so their opening was the same sentence everywhere, and Nearby listed the water's own
place as "under a mile north". PR #933's audit found it. Code: `water_pages.forecast_place` and `water_pages.opening`,
used by the prose page and the tiles; `water_cards.foot`.

- **Matched by id, not by distance (new).** A place matches a water when its id is the water's (or `bw-` and it, an
  English bathing water's place id). From the published directories and `spots.json` of 11 December 23:25, the next
  nearest place to any water is 1.8 km away: the River Dart at Dartington, above the Dart Estuary's Steamer Quay, a
  different water. England's directory holds only its coast and estuaries, and none is a forecast place, so no English
  page changes.
- **The opening (new words, the trial's decided sentence kept).** The dateline ends "trial forecast by SwimSignal" in
  place of "not forecast by SwimSignal". Then: "SwimSignal forecasts this water. The pollution risk for the next five
  days is on its page, Dores, Loch Ness [linked]. SwimSignal's Scottish places are a trial: checked on Scottish Water's
  past records, not yet confirmed on live data. A forecast, not a water test." The trial sentence is the coverage
  page's (**already decided**: "The coverage and method pages agree with the site", 1 December). The paragraph about
  the source's lines follows unchanged, less its first sentence: they are still SEPA's, and none of them is a forecast.
- **No level** (**already decided**: "A bathing water's page says what is nearby", 4 December). The page is written once a
  build and a level changes by the day, so the place is named and linked, never given a level or a colour.
- **Nearby leaves out the water's own place (new).** The opening links it. At Dores, with no other place within 25
  miles, Nearby keeps the map link alone.
- **The share picture's foot (new words).** "SwimSignal forecasts this water as a trial. Check the official page and
  the signs." in place of "SwimSignal makes no forecast for this water. ...", read from the page's dateline, so the two
  cannot differ. The usual foot is not part of a card's hash, so the other 903 cards keep their address and are not
  drawn again.
- **The map and the search show the three as their places (new).** The app reads `water/index.json` less any water
  that is a forecast place (`model.js`, `outsideWaters`, the same rule). So no ring is drawn for them, and no ring card
  can say "not forecast by SwimSignal". They are not in any list headed "Bathing waters SwimSignal does not forecast"
  (the search, near you, near a town, near a place). The map's line says 903 bathing waters outside the forecast, not
  906. A search for "Dores", "Loch Morlich" or "Luss Bay" still finds the place, linked to its page, which carries the
  trial's words. The ring card's wording and the rows' wording are unchanged: rows carry no trial label anywhere.

**Counted** from the published directories and `spots.json` (11 December 23:25), all 906 pages written by main and by
this branch on the same clock: pages saying there is no forecast while a forecast place has the water's id, 3 before
(Dores, Loch Morlich, Luss Bay) and 0 after. The other 903 pages and cards are byte-identical. In the app, on the
published `water/index.json`: rings drawn for a forecast place 3 before, 0 after; searches by those three names listing
the water as not forecast 3 before, 0 after; lists within 15 miles of each place listing it 3 before, 0 after.
`tests/test_water_pages.py`, `tests/site_preview.test.cjs`. **Not changed:** the description for search engines still
ends "Not a forecast." (decided 4 December), about the facts it lists. **Not checked:** the pages and the map in a
browser, Safari, a screen reader.

## River and loch levels at the Scottish places, from SEPA (11 December 2026)

The Scottish trial places now get the level row English places have, from SEPA's gauges
([DATA-SCOUT-2026-12](DATA-SCOUT-2026-12.md), "Recommendation"). On 11 Dec 2026 at 23:40 UTC, 17 of the 20 places got
a current level; before, 1 did (The Cobby at Kelso, from the EA's Sprouston gauge). Dores (Loch Ness), Loch Morlich and
Loch Lubnaig have no gauge on their own loch within 15 km, so they get none, as an English lake does.

- **The words are already decided** ("Conditions gives the river level", 4 December 2026; "River high and flood
  alerts", 3 October 2026): "River level: Usual level, steady" with "0.43 m at Peebles" under it, "Lake level" at a
  loch, the longer line under The place, and "River high" or "River rising fast" from a gauge on the place's own river.
  The build writes SEPA's readings into the same `river_state` fields, so no page code chose new words for them.
- **A loch gets no ", steady" (already decided, as at an English lake).** The build asks no six-hour change for a
  lake's gauge, so the Loch Lomond row reads "Lake level: Usual level" with "8.24 m at Ross Priory".
- **The usual range means what the EA's means.** The EA's API reference defines its typical range as the levels
  exceeded for 5% and 95% of "the relevant data on record". SEPA gives none, so the build takes the same two points
  of five years of the gauge's daily mean levels. Same definition, other data: at Sprouston, where both publish a
  gauge, the EA's range is 0.38 to 1.63 m and SEPA's 0.33 to 1.55 m, so "High" there comes about 7 cm sooner. One
  gauge; elsewhere not checked. A gauge with under a year of daily means gets no range, and then no word and no row,
  as an EA gauge without a typical range.
- **An EA gauge stays where it is (new).** At Kelso the EA's own Sprouston reading, with the EA's range and its link to
  Check for flooding, is kept. SEPA's replaces an EA reading only where that is missing, over a day old, or on another
  watercourse while SEPA's is on the place's own water.
- **The source names SEPA (new).** The decision record's River level row says "Source: SEPA river and loch levels",
  and the evidence map's gauge "SEPA's river and loch levels", where they said the Environment Agency.
- **Credit (new).** While the trial is on, the data credits add "River and loch levels in Scotland from SEPA's Time
  Series Data Service. Contains public sector information licensed under the Open Government Licence v3.0". SEPA's
  page asks to be acknowledged in the attribution statement. Terms and Privacy text are unchanged.
- **Requests.** One a build for every gauge's last six hours, and three more once a week for the station list, the
  series and five years of daily means (`fetch_sepa_levels.build_levels`, kept in `sepa_level_stations.json` in the
  build's cache). The build health gives `sepa_levels` with the requests made. A failed request leaves the places
  without a SEPA level, never with an old or guessed one.

Not checked: the pages drawn from a full build (the tests run the parts on SEPA's saved answers and the row's code is
unchanged); whether SEPA's 5,000 credits a day, counted by IP, are ever spent by others on a shared runner.

## The summer river correction switched on (12 December 2026)

Ethan asked for a plain account of C1 ("whats the summer riveer correction simply?") and then said "yep switch it on".
C1 is described in "C1 at the spots that are an EA point" in docs/WATER-TEMP-SUMMER-2026-12.md: May to September, at
the 7 river places that are an Environment Agency sampling point, today's river water temperature less that point's
own frozen past error. It passed on 2023-25 rivers that played no part in choosing it (RMSE 1.30 against 1.52 °C).

- **On in code** (**reversing** "off by default" in #929, on Ethan's word). `config.WATER_TEMP_C1` is on unless
  `DIPCAST_WATER_TEMP_C1=0`. The site workflow passes no value, so no GitHub variable or workflow line was needed.
  Rollback is that variable set to 0 and passed by the workflow, or this line changed back.
- **What a swimmer sees.** Nothing until May 2027: from October to April the winter route is unchanged, and the days
  ahead are untouched. From May, at Ilkley, Edisford Bridge, Tarr Steps, Respryn Bridge, Armathwaite, Featherstone
  and Chilbolton, the river's "About N °C" moves by that point's offset (Ilkley about 1 °C warmer). The words are
  unchanged (**already decided**, #492, the provisional estimate's line, as "The water temperature on the next
  four days" keeps it).
- **Logged.** Each build's water temperature log keeps the live figure beside the one shown (`c1_live_temp_c`,
  `c1_offset_c`), so summer 2027 can be scored both ways. Monitoring as the register says, after 31 March 2028.


## Terms and Privacy corrected of fact (12 December 2026)

Ethan approved these in chat on 12 December 2026 ("Yes, do those four", answering "the Terms and Privacy edits in
#933's list"). This **reverses**, for these sentences only, the standing rule that Terms and Privacy are not reworded,
facts included ("What was kept on purpose"; "Statements no longer true, corrected", 11 December). The reason: each
sentence became false when the Coverage page lost its lists and their script on 8 December ("The coverage page keeps
its official links only"), or when the Scotland trial began on 1 November. The new sentences are #933's suggestions,
word for word. No other wording on either page changed.

- **Privacy, "Who sees your IP address".** Old: "One more service is asked only when you choose to, on the Coverage
  page or on a bathing water's page: the data service at environment.data.gov.uk. Opening the list of Welsh bathing
  waters on the Coverage page asks it for Natural Resources Wales's current samples and forecasts. Opening "Today's EA
  advice", under an English bathing water on the Coverage page or on a bathing water's page, loads the Environment
  Agency's own panel for that site from it;" New: "One more service is asked only when you choose to, on a bathing
  water's page: the data service at environment.data.gov.uk. Opening "Today's EA advice" on a bathing water's page
  loads the Environment Agency's own panel for that site from it;". The closing sentence now names only "the
  Environment Agency's personal information charter", without NRW's privacy notice. Why: the Coverage page has had no
  Welsh list and no EA panel since 8 December, and no page asks NRW from the browser now (`wales.py`).
- **Terms, "What SwimSignal is".** Old: "a spot on a river or lake in England, now and over the next few days." New:
  "a spot on a river or lake in England, and some in Scotland as a trial, now and over the next few days." Why: 20
  Scottish places have been forecast as a trial since 1 November; the foot has said so since 4 December.
- **Terms, NRW credit.** Old: "Welsh bathing waters, their ratings, latest in-season samples and pollution-risk
  forecasts, shown on the Coverage page as official information, never in a SwimSignal forecast;" New: "Welsh bathing
  waters, their ratings and latest in-season samples, shown on each water's own page as official information, never
  in a SwimSignal forecast;". Why: the snapshot never holds NRW's forecasts (`wales.py`); only the Coverage list's
  browser request showed them. A Welsh water's page says "Current NRW forecast: open the profile".
- **Terms, SEPA, EPA and DAERA credits.** Old: "shown on the Coverage page as official information" (once in each).
  New: "shown on each water's own page as official information". Why: since 8 December these rows are printed only on
  `water/<id>/` (`water_pages.lines`, which prints `scotland`, `ireland` and `northern_ireland`'s `card_lines`). The
  Coverage page links beaches.ie for Ireland and nothing more. For the EPA this is the same sentence as the other
  three: an Irish water's page shows its rating, its latest sample and the restrictions EPA lists (checked on the live
  page for IEWEBWC010_0000_0040, 12 December).
- **Terms, Country boundaries credit.** Old: "which the overflow data does not cover." New: "which the forecast for a
  clicked point does not cover." Why: under the trial the overflow data includes Scottish Water's overflows. The
  clicked-point forecast is still England only (`DIPCAST_SCOTLAND_ANYPOINT` is not set in `site.yml`).

Not changed: the "Last updated" dates (Privacy's "17 November 2026" is also the build's anchor for the page-view
counter's words, `NO_COUNTER` in `build_site.py`); the Republic of Ireland boundaries credit's "the overflow data does
not cover", which is still true; "changed since you last looked" (a separate decision). The Privacy sentence on
"Today's EA advice" describes the classic spot page: `eaTodayFold` is called only in the classic `index.html`, so on
the redesign no page loads the panel. Deleting the paragraph was offered in #933 and was not approved.

## The rain's window said one way (12 December 2026)

The same rain figure was worded two ways. A beach's page said "In the 2 days to midday on 12 Dec." ("A beach's page as
tiles", 11 December 2026). A place's page in the app said "6 mm, in the 48 hours to midday" (Neidpath, Peebles, Rain).
Ethan's decision, 12 December 2026: "Yes, do those four", the first being "in the 2 days to midday" everywhere,
keeping the date where a surface already shows one.

- **Reversing** the "48 hours" and "48 h" wording, on Ethan's word. The words it reverses were recorded under
  "Ported: a place as a picture to share" (25 November 2026), whose caption was "Pollution risk each day, and rain in
  the 48 h to midday.", and under "Words", "Where the model has nothing to forecast" (3 October 2026), which described
  the figure as "the rain in the 48 hours to midday". The figure and its window are unchanged: the forecast's rain
  over the 48 hours to 12:00 UK time (`rain_48h_mm`).
- **Followed** ("A beach's page as tiles", 11 December 2026): "in the 2 days to midday", with the day where the surface
  already gave one ("today", a weekday, "on Monday, 5 October 2026"). No surface gained a date it did not have.
- **Changed, 27 places in 11 files** (before: 27 lines said the window as 48 hours or 48 h; after: none). The app
  (`preview/model.js`): the Rain tile's note, now "in the 2 days to midday", and the share picture's two captions.
  The earlier app's page (`index.html`, built into `app.js`; 13): the wettest day ahead, the rain week's screen-reader
  label, a list row's rain, two screen-reader lines on the day rows, the Rain here tile (twice), the picture's two
  captions, the day detail's Rain here row, the day-by-day table's column ("Rain, 2 days"), the E. coli note and the
  conditions cell. Elsewhere: the evidence row (`evidence.js`, twice), the record (`record.js`, twice), the sites list's
  label (`sites.js`), what changed since (`since.js`), the organisers' day (`organisers.js`), the outing's Rain cell
  (`outing.js`), Clubs, the data page's `rain_48h_mm`, and the accuracy page's recent-samples column ("Rain, 2 days").
- **Left as they are, each a different thing:** the overflows' "Reported a spill in the 48 hours to 23:08" and every
  other spill window (replay, spill map, upstream feed, Right now); the sampling planner's "48 hours before the sample"
  (to a sample's own time); test rules and model inputs on Methods, Terms and Accuracy ("more than 10 mm of rain in 48
  hours", "Rain, previous 48 h", "the 48 hours and the 24 hours before midday"); DAERA's advice on Coverage; the
  Research Lab's rain-before-a-sample figures. Code comments and data field names (`rain_48h_mm`) keep "48 h".
- **Not changed, flagged for Ethan:** "12 mm of rain in the last two days" (`index.html`, `rainSaid`), the rain word
  "More rain than usual here in the last two days." (`levels.js`; "A rain word where no overflow is upstream", 25
  November 2026), the journal's "in the last two days", and the same phrase on About and Methods. They never said 48
  hours, and their wording was decided in those sections; making them "in the 2 days to midday" is a separate change.
- A test (`tests/site_rain_words.test.cjs`) fails if a line about rain in the site's scripts, the earlier app's page or
  the prose pages says its window as 48 hours again, except the lines above, each listed with its reason.

## An area's five days in words for a screen reader (12 December 2026)

Ethan, 12 December 2026, on the accessibility check's open items: "Yes, do those four". This is one of them. A place's
card in a list (an area's page, the home page's lists, Saved, Plan, the map's picked place, Elsewhere) shows its level
in words and its five days as colour marks, the day shown ringed. The marks were hidden from a screen reader
(`aria-hidden`, since the preview of 24 November: "these are a glance"), so the other four days were colour alone:
River Wharfe, Burnsall was read as "River Wharfe, Burnsall High risk" and nothing about the rest of the week.

- **Reversing** "The app look" (8 December 2026), "An area's places are photo cards", which kept each card's five-day
  marks with no words for them. Why: Ethan's decision above, and the rule kept in the same section that a level is
  never colour alone.
- **New.** After the marks, hidden text in the site's visually hidden class (`.sr`) reads each other day and its level:
  "Tomorrow: moderate risk. Monday: moderate risk. Tuesday: high risk. Wednesday: high risk." A day with no forecast
  is "Wednesday: no forecast", never a level. The words are the day strip's and the river grid's form, day then
  level with "risk" (**already decided**, "The river's top-down grid is a named table", 11 December 2026), with the
  day as the page says it elsewhere: today, tomorrow, then the weekday.
- **New.** The day shown is left out of the hidden text. Its level is already the card's words, so it is not read
  twice. With a later day picked, today is read with the others. The marks stay `aria-hidden`, so a mark and its words
  are never both read.
- **Already decided, kept.** The marks' look, the ring and the colours. Nothing on screen changes.

Code: `placeRow` in `preview/model.js` gives each mark its words (`said`); `week` in `preview/app.js` draws them.
Day names are worked out once a day: without that, `placeRow` over every place and day took 43 ms in Node, not 2 ms.

Checked in headless Chrome at 375 px over a copy of main and of this branch, both on the forecast of 12 December
00:59 with the clock at 09:00: Yorkshire's area page, the same with Monday picked, and Cumbria and the Lake District.
Each before and after pair is pixel-identical when taken in the same rendering state (repeat shots of the same code
alternate between two renderings of the bar and borders, main against itself as much as main against this branch). The
card boxes are at the same places. Chrome's accessibility tree (`Accessibility.getFullAXTree`) reads the new words in
11 of Yorkshire's 14 cards and 20 of Cumbria's 29; the rest have no daily level, so no marks. Before, none.
`tests/site_preview_area_days_sr.test.cjs`. Not checked: VoiceOver or NVDA themselves, Safari, a real phone, and the
other lists in the browser (they draw the same card).

## Getting in for every place and water, from OpenStreetMap's extracts (12 December 2026)

Ethan said "Yes, do those four" on 12 December, one of them finishing the getting-in keys ("Accessible toilets and
disabled parking from OpenStreetMap", 11 December 2026). overpass-api.de had banned this machine after 120 of the 141
places. The file is now read from Geofabrik's extracts instead: `great-britain-latest.osm.pbf` (2.2 GB) and
`ireland-and-northern-ireland-latest.osm.pbf` (0.4 GB), both holding OpenStreetMap as of 11 December 2026, 21:21 UTC,
each checked against its MD5. No Overpass server was asked.

- **Same file, same rules** (**already decided**, the two sections of 11 December). `make_amenities.py --pbf` writes
  `data/raw/amenities.json` in the same shape by the same code: public access only, the car park kinds, 1 km, the
  nearest three, 60 m merging, `wc`, `badge`, and `edge` within 500 m. A way's or relation's position is the middle of
  its bounding box, as Overpass's `out center` gave. The whole file was made again, so its `source` names one source:
  the two extracts and their date. Licence, credit and `LICENSE-DATA.md` are unchanged (the section there never named
  Overpass). One rule was mended, below: lay-bys.
- **Lay-bys are left out** (**already decided**: "Lay-bys, roadside bays and garages are not car parks", in "Toilets
  and car parks from OpenStreetMap"). The code left out `parking=street_side`, `lane` and the rest but not the older
  `parking=layby`, so 24 of the 2,415 car parks the first run kept were lay-bys. With `layby` added, the car park list
  changes at 14 places and 7 waters, and the nearest car park at 7 places and 4 waters. Bassenthwaite Lake, Hatchmere
  (Delamere) and Seahouses North had only a lay-by and no toilet within 1 km, so they lose the Toilets and parking
  tile. No getting-in key changed.
- **The water page's tile now shows** (**already decided**: "on every water's page it follows that tile too"). Its
  words and place are unchanged; until now no water had the keys. Checked at 375 px on Saltburn's page (the test
  record of Porthmeor with Saltburn's id, name and position) and on Balloch, Loch Lomond, one of the 21 places that had
  no keys: "Accessible toilet 640 m. Disabled parking 990 m: a disabled bay. As mapped, not checked."
- **How it reads an extract** (**new**, the script only). Three passes per file: the tagged toilets, car parks, bays
  and edges; the member ways of their relations; then the positions of only the 1.6 million nodes those use. No
  position index for all of Britain is built. Both files in 62 s on this Mac, peak memory 648 MB. pyosmium is
  imported only on this path and is not a project dependency, so the build and CI do not need it.

What has a key, within 1 km (`edge` within 500 m):

| | Accessible toilet (`wc`) | Disabled parking (`badge`) | Either (shows the tile) | Both | A tagged beach or slipway (`edge`) |
|---|---|---|---|---|---|
| Places (141) | 52 | 33 | 64 | 21 | 0 |
| Waters (906) | 435 | 274 | 521 | 188 | 5 |

By nation, waters with either: England 299 of 426, Wales 65 of 114, Scotland 50 of 90, Northern Ireland 23 of 33,
Republic of Ireland 84 of 243. Before this, 54 of 120 places had either and no water did. The five `edge` waters are
Killiney, White Strand at Miltown Malbay and Spanish Point (beaches mapped wheelchair yes), Westbrook Bay at Margate
(Margate Main Sands, limited) and Prestatyn Central (a slipway, yes). Each of the five also has an accessible toilet,
so no water's tile rests on an edge alone.

**Checked against the Overpass cut**, on a first run with the rules of 11 December unchanged (lay-bys still in). The
120 places done through Overpass on 11 December have the same `wc`, `badge` and `edge` as before, all 120 of each. Toilets are the same at all 141 places and 906 waters. Car parks differ at 7 of
1,047 points: at 6 a car park is 1 m nearer or further, and at Bray South Promenade a car park first mapped at 19:27
UTC on 11 December, after the morning's Overpass cut, is now the nearest (225 m). Of 3,737
items in both files, 3,716 sit at the same position and 21 ways moved by 0.00001 or 0.00002 degrees (1 to 2 m). Each
of those 21 has its centre within 0.0000001 degrees of a half-way point at the fifth decimal (51.34487495, for one),
so Overpass's centre, given to 7 places, rounds the other way; their last edits run from 2013 to October 2026. 154
car parks now carry their `capacity:disabled`, which the morning cut did not keep. No difference came from a bug.

**Found, not changed.**

- **The same toilet on two faces.** At 305 of the 435 waters with an accessible toilet (30 of 52 places) it is also
  the nearest toilet, so "Toilets 100 m" and "Accessible toilet 100 m" sit side by side, as on Saltburn's page. This
  follows the decision that the tile leads with the accessible toilet; whether the toilets tile should say "Toilets
  100 m, wheelchair accessible" and the second tile lead with the parking is a choice for Ethan.
- **No filter or search line** (**already decided**, 11 December: "reconsider when the cut covers the waters"). The
  cut now covers them; this change does not revisit it.

Not checked: Safari, a screen reader, a full build of all 906 water pages (the tile code is unchanged and tested).

## River pages, a draft (14 December 2026)

Ethan asked on 14 December for the next large piece of work. Pages for every inland swim spot came first, but
OpenStreetMap holds only about 181 natural-water swim places in Great Britain, about 50 of them in England away from
the listed places, so on "Yes, river pages" this was built instead: one page per river, from its top to where it
ends. Twenty rivers that have listed places were built as samples (22 pages: two Avons and two Wyes). The samples
were not published. The site build now writes the pages ("In the build", below), so they go live when that PR is
merged, which is Ethan's call.

What a page holds, at `river/<slug>/`, written by `scripts/make_river_pages.py` with `src/dipcast/river_pages.py`:

- **Four tiles, each a figure** (**already decided**: "every tile leads with a figure", 9 December; the tile itself is
  water.html's, "A beach's page as tiles", 11 December). Spilling now; spilled in the last 48 hours; storm overflows
  (on the river itself and up the streams that feed it); no current reading.
- **Down the river** (**new**). The river drawn as one line from the top down, to scale in km: listed places on the
  right with today's level word, overflows that spilled on the left, small dots for the rest, the named streams with
  at least 15 km of network above them, and the brick band where spill water may be now. A phone gets a second
  drawing with the line at the left and every label to its right, because the wide one scaled to 375 px had 6 px text.
  A label goes only where there is room within two slots of its point; the list below names every spill.
- **Overflows that spilled in the last 48 hours** (**new**), discharging first, each with when it stopped, where it is
  (on the river, or on a stream and how far up), its company, and where its water may be. Ten show; the rest fold.
- **Places on the river**, each with its level for the days the forecast covers (**already decided**: a level word
  carries "risk"; "low risk is the forecast for sewage pollution, not a safety check").
  - *Applied, 15 December 2026.* The day cells had said "High", "Very high" with no noun, and a place with no
    monitored overflow upstream (Janet's Foss, 14 of the 49 river pages with places) "No level" in grey, which means no
    forecast. Each cell now says "High risk", and such a place "No overflow upstream" with the teal bar and word, the
    forecast along the river's own cell words (`CELL_WORD`); its label on the drawing says "No monitored overflow found
    upstream". At 320 px a cell takes two lines ("Very / high risk") where it took one or two.

How a river is found (**new**, all in `river_pages.py`):

- **The network's own river.** Links carrying the same name that touch, from a listed place's nearest link of that
  name within 1.5 km. A reach named otherwise for up to 6 km (a pool, "Tough Bank Deep" on the Wharfe; a cut) is
  bridged when the name starts again. The main stem runs from the mouth up, taking at each fork the arm with the most
  network above it. A river of the same name elsewhere is never joined in.
- **Welsh names.** OS Open Rivers names the Wye and the Severn in Welsh first ("Afon Gwy", "Afon Hafren") with the
  English as the alternative. The English name is used and the Welsh shown in the dateline.
- **Side channels.** A braided river carries its name on a parallel channel too (the Hampshire Avon at Fordingbridge).
  A group whose places all lie within 1.5 km of a longer group's main stem is that river.
- **Two rivers, one name.** The samples use a hand list (Hampshire and Bristol Avon, Derbyshire Wye). All rivers
  would need a rule, for instance the county of the river's end from OS Open Names. Not built.
- **The end.** "Meets the River Ouse" when the next water also comes in from above; "Then Woolwich Reach" when the
  channel only takes another name; "Reaches the sea" at a sea outlet or a tidal end with no name below.

Which overflows, and what they show:

- **On the river and up its streams within 60 km** (**already decided**: `config.MAX_UPSTREAM_KM`, the distance a
  place's forecast traces). Each overflow from the build's own table (its link and place on it, network
  `b5724303`) is walked down the network; it counts if its water reaches the main stem within 60 km.
  - *Corrected, 20 December 2026* ("Every river", "Water that only passes the mouth", below). Reaching the stem's
    last node is not enough: the water must run on down a stem link. The York overflows on the Ouse reached the
    Wharfe's last node at Cawood, in the Ouse below the Wharfe, and were listed on the Wharfe's page.
- **Live state as an overflow's page reads it** (**already decided**: `overflow_record.live_said`). Discharging only
  when the feed is live and says so. Offline, out-of-date and no-feed overflows are counted under "No current
  reading", never as quiet (**already decided**: missing data is not a negative).
- **Where spill water may be** (**already decided**: the spill map's arithmetic and words, docs/PLUME-MAP-2026-10.md).
  0.2 m/s and a 72-hour T90, "A model estimate of where water from reported spills may be, not a measurement of
  pollution." The colours are the map's: brick for discharging, grey for quiet, a dashed ring for no reading. A
  stopped spill is a brick ring (**new**).

Not the same as "A river from the top down" (8 December), which is a tile on a place's page listing the river's other
places below it. That stays as it is.

**The samples**, from the live build of 23:11 UTC on 13 December: 3,628 overflow entries across the 22 pages (an
overflow on two rivers counts on both), 13 discharging, 220 stopped within 48 hours, 208 with no current reading.
The Ribble had 95 stopped within 48 hours, after rain on the evening of 12 December. United Utilities' end times
spread over Saturday evening, no more than 8 at any one minute, so the figure is the feed's and not a default time.
The Wye has 56 of 96 with no reading: Dŵr Cymru's overflows are not in a live feed.

**Checked.** On the Wharfe page, every overflow whose receiving water the companies name as the Wharfe and that
spilled in the last 48 hours is listed (7 of 7); the page lists 2 more, Draughton and Beamsley, which reach the Wharfe
by Ings Beck and Kex Beck. The network and overflow table were read from a scratch `DIPCAST_ROOT`; their SHA-256
fingerprints were the same before and after. Seen at 1440 and 375 px in Chrome.

**Not done.**

- Water still on a stream shows on the stem only once it reaches it; the list says "may reach the river in about 3
  hours".
- No forecast between places. The five days are the listed places' own. The tap-any-river forecast (anypoint.js) could
  give points between them; not used here.
- No structured data; Safari and a screen reader not tried.

**Every spill in the window** (later on 14 December, on Ethan's "All spills in the band"). The band and the list now
show every spill of the last 48 hours, not each overflow's latest event:

- **The spills are the catchment replay's** (**already decided**: `replay.spill_intervals`, from the poll history
  `live_history.parquet`, the latest poll and the poll log, which the site build keeps in the `state` release). The
  river pages call the same code. Each spill is released as the spill map releases it (**already decided**:
  `plumeReleases` in plume.js): solid where the feed reported it discharging, dashed from the last poll that saw it
  to the stop the feed gave, where the feed gave no exact end. The key names the dashed line only on a page that has
  one (**new**).
- **One rule differs from the replay's** (**new**). The replay keeps a spill the feed never closed, with no stop at
  all, as last known now, so it stays in every window. In the 08:11 build of 14 December that was 34 spills at 23
  live overflows last seen discharging before the window: Southern Water's SWS00699 was last seen discharging on 21
  September, Wessex Water's WXW00007 in early October. On a river page such a spill counts from the last poll that
  saw it discharging, and its dashed part ends at the first sign in the feed that it had stopped: the stop the feed
  gave, the overflow's next reported spill, or a poll that found it not discharging (`close_spills`). The spill map
  still uses the replay's rule. That it draws these old spills as dashed water on a spot's page is read from the code,
  not checked on a live page.
- **The list counts the spills** (**new**): "Spilled 8 times in the last 48 hours. The last stopped at 23:26 on
  Sunday after less than an hour." A discharging overflow says how often it spilled before. Where older water is on
  the river but the latest spill's is still on its stream, the line adds "Water from its latest spill may reach the
  river in about 7 hours". Water modelled past the end of the river is said, not left out (18 overflows in the
  samples).

**Rebuilt** from the live build of 08:11 UTC on 14 December and the `state` release of the same poll (08:06):
3,628 overflow entries, 11 discharging, 259 stopped within 48 hours, 213 with no current reading. 337 spills drawn;
39 overflows had two or more (Ravenstonedale on the Eden had 8); 31 stretches are dashed. Every one of the 40
overflow rows in five live replay files (Burnsall, Bolton Abbey, Brungerley, Lazonby, Crook o' Lune) has the same
spills, start to end, as the river pages' code gives. The network and overflow table fingerprints were unchanged;
seen at 1440 and 375 px.

**In the build** (later on 14 December, on Ethan's "Wire into the build"):

- **Written by the site build** (**new**): `build_site.write_river_pages`, in a full build and a page-only build
  alike, from what the build already has: `data/spots-lite.json` (the places' levels, by levels.js in Node,
  `src/dipcast/river_page_levels.cjs`, under src/ so that site.yml's push paths rebuild the site when it changes),
  `data/overflows.geojson` (each overflow's live state), the network and overflow
  table the forecast loaded, and the poll history in the state. It makes no request. Without the poll history only
  each overflow's latest spill is drawn, and the build log says so. On any failure no river page is written, the log
  says why, and the site publishes without them, as the ratings and cards pages do. `scripts/make_river_pages.py` is
  now a thin wrapper over the same code, for a preview from a live build's files.
- **Every river with a listed place, in England and Wales** (**new**). Places in the Scotland trial are left out, and
  so are Scottish Water's overflows: the build's overflow table holds them only with the trial on, and the poll
  history has none of their rows (checked in the `state` release of 08:06 on 14 December: nine English companies,
  no Scottish Water, while the build's overflows.geojson had 1,272 live Scottish Water rows). In that build this is 48
  pages; the six rivers whose places are all in the trial (the Almond, Tummel, Tweed, Garry, Spey and Aberdeenshire
  Dee) have none. A river that loses its last listed place loses its page.
- **The site's head** (**already decided**: the one header and phone bar of every prose page, `with_share_meta` and
  `with_phone_nav`). The page's own canonical link is dropped for the build's, with share tags and the page-view
  counter.
- **In the sitemap** (**already decided**: overflow and water pages are listed there).
- **Linked from a river place's Upstream section** (**new**): "The whole River Wharfe: every storm overflow on it and
  the streams that feed it, which spilled in the last 48 hours, and where that water may be now." It sits after the
  line or map and before the note on live readings. The pages are written before the place pages are drawn, so the
  link is in the built HTML for a reader or crawler without scripts. In the browser `river/index.json` (place id to
  river page) is asked for once, with the place's own files, and only for a river place.
- **Listed on spots.html** (**new**) under a "Rivers" heading after the areas, as plain links.

**Cost.** On this Mac, with the network already loaded: 15.3 s for the 48 pages, 1.12 GB peak for the whole process.
Both builds load the network already (the overflow table needs it). The network and overflow table fingerprints were
unchanged after the run.

## Posts on the Page on their own (14 December 2026, off)

A post for the SwimSignal Facebook Page, chosen and written by code from one forecast issue, at most one a day, so
the Page says something when a region's forecast changes without anyone writing it. Off until Ethan stores a Page
token and sets `DIPCAST_AUTOPOST` (`docs/AUTOPOST.md`). Code: `src/dipcast/autopost.py`, `scripts/autopost.py`.

- **The picture** (**already decided** by Ethan on 13 December for the group posts, `swimsignal-private/outreach/
  posts-2026-12-14/build/make.py`: "the real photo just makes the post look more real"). The place's photo over a
  white panel: its name, the river or the rest of its name, one level line in its level's colour, one sentence, the
  five days as bars, the address with the mark, the photo's credit. Where there is no photo, the big-figure card on
  the pale ground. No dark backgrounds, no maps, no screenshots.
- **Type and colour** (**already decided**: "App look redesign", 8 December; `site/preview/app.css`, the level marks
  `--low` to `--veryhigh` and the words `--k-low` to `--k-veryhigh`). Figtree, drawn with Pillow from the site's own
  font file.
- **No text under 28 px** (**already decided**: "Cards to share", 11 October). The photo credit keeps it too, on its
  own line under the address. The 13 December group pictures put it at 19 px beside the address; that is not carried.
- **The overflow credit on a picture that counts overflows running** (**already decided**: "Cards to share", the storm
  card).
- **Level words carry "risk"; never "safe", "clean" or "all clear"** (**already decided**: "Words"). A check refuses
  a caption that breaks it, and the post is not made.
- **"Back to low risk" with "if nothing new spills"** (**already decided**: the "Right now" tile's clearSentence, and
  "Back to low risk, asked for", 11 November). Said only where every forecast day from then on is low too, so the
  caption and the five bars cannot disagree (**new**).
- **The caption** (**new** for the Page; it follows Ethan's rules for group posts, 12 November and 13 December). The
  useful fact first, since three lines show before "See more". Then the detail, a line naming other places, the link
  to the place's page with one caveat, and a question about the reader. No name, no sign-off, no "free site called
  SwimSignal" template. 61 to 94 words in the dry run.
- **Never the same sentence twice in 90 days** (**new**). Each sentence has several wordings; a post with a needed
  sentence that has run out of wordings is held, not repeated.
- **Scotland left out** (**new**) while its forecast is a trial: the pages say so, a post in a Page's feed would not.
- **When** (**new**). From the first issue between 17:00 and 22:00 UK time, since Ethan's own posts went out between
  7 and 8.30pm. A region at most every 2 days, a place pictured at most every 7.

**Checked:** a dry run over the issued history of 1 to 14 December (8 posts; pictures looked at for Crook o' Lune,
Dartington Pontoon and Coniston Water), and `tests/test_autopost.py`. **Not checked:** a real post, how Facebook
crops the 1080 x 1350 picture in the feed, and whether readers find a post from code worth following.

### The second version, in the hand-made style (14 December 2026)

Ethan, the same day: "can the automatic posts be the new style they seem much better". The pictures now follow
`make.py` layouts A and C, and the captions follow `swimsignal-private/outreach/posts-2026-12-14/CAPTIONS.md`.

- **The name and its river on one line**, the river right-aligned on the name's baseline (**already decided**: make.py,
  13 December). It replaces the river on its own line under the name.
- **The photo credit on the address line**, right-aligned and wrapped to two lines when long (**already decided**:
  make.py). It stays at 28 px (**already decided**: "Cards to share"), not make.py's 19 px. This **reverses** this
  section's "on its own line under the address", which was there only to keep 28 px; at 28 px it still fits beside
  the address.
- **Four days, under "Sewage spill risk this week"** (**already decided**: make.py's heading and four bars). When the
  four days run into the next week the heading says "Sewage spill risk, Friday to Monday" instead (**new**), so it is
  never wrong about which week. This **reverses** the first version's five days.
- **Larger photos** (**new**). The guides' photos are 640 px. For 77 of the 109 places a 1,024 px or larger copy of
  the same Geograph photo was found (65 from Geograph, 12 from Wikimedia Commons), with the same credit and licence.
  The other 32 keep the guide's copy.
- **The caption** (**already decided**: CAPTIONS.md and Ethan's notes of 12 and 13 December). 80 to 120 words. The
  useful fact first, one small human line (a sunset time worked out for the place, the driest day, or a plain line
  like "Bring the flask."), the site named once as "the site I've been building" or close to it, one caveat, a
  question about the reader's own swimming, then the link on its own line last. This **reverses** the first
  version's "no 'free site' template": Ethan's own captions name the site once, and these do too, in 14 wordings.
- **Enough wordings for four weeks** (**new**). A test makes 28 daily storm posts across five regions: none is held
  and no sentence repeats.

**Checked:** the same dry run over 1 to 14 December (8 posts, 83 to 111 words), slopcheck on all 8 captions, pictures
looked at for Lazonby and Coniston Water. **Not checked:** the evening issue of 14 December, which had not run.

## A spill the feed never closed, on the spill map (14 December 2026)

Found while drawing every spill on the river pages (draft PR #945). The catchment replay counted a spill the feed never
closed as last known at the update, so it stayed in every 48-hour window. The spill map then drew it as dashed water
from the last poll that saw it discharging up to the update.

**Seen on the live site**, the build of 08:11 UTC on 14 December. On the page for River Test, Chilbolton Cow Common, the
spill map said "Water from one overflow is modelled to be reaching the spot" at 3 hours after the update, with dashed
water along the whole 14 km route. Run in Node on the same file, it says so at every step of the slider from 48 hours
before the update to 19.5 hours after it, and "passed the spot" for the rest. Its only spills were Southern Water's SWS90060 on 1, 7 and 11
October, listed under "Spills reported upstream in the last 48 hours". The feed last showed SWS90060 discharging on 12
October. After that it gave only "not discharging" with a status start from January 2026, so no stop was ever matched to
those spills. River Ribble at Edisford Bridge listed United Utilities' UUP02003 spill of 8 December beside the one
running at the update.

- **Reversing** the replay's window for such a spill (`replay.spot_replay`, in code since the replay's first data step
  on 26 October, b4a24556; not written in docs/CATCHMENT-REPLAY-2026-10.md). A spill with no end and no stop from the
  feed counted as last known at the update. It now counts from the last poll that saw it discharging, else its start
  (`replay.last_known`). A spill whose feed gave a stop after a poll gap (`end_by`) still counts to that stop.
  Why: a 48-hour list and a map that show October's spills as reaching the spot today say something the feed never
  said.
- **Reversing** where the spill map's unconfirmed water ends (docs/PLUME-MAP-2026-10.md, "What it draws": "from the
  last poll that saw it to the stop the feed gave, or to the update"). It now ends at the first sign in the feed that
  the spill had stopped: the stop the feed gave, else `stop_by`, else the update (`plumeReleases`). Why: Crook o'
  Lune's UUP00160 was drawn as dashed water for 39 hours after the overflow had started a new spill.
- **New: `stop_by`** in the replay file, for a spill with no end and no stop from the feed. It is the earliest of the
  overflow's next reported spill's start and a poll that found it not discharging. For that poll it takes the first
  poll that saw the state (`first_fetched_at`) when the history knows it and it is after the last sighting, else the
  last poll that saw the state. Never after the update. `replay.load_history` now reads `first_fetched_at` where the
  file has it.
- **Already decided** (river pages, draft PR #945, "Every spill in the window"): this is the river pages' rule
  (`close_spills` and `last_known` in `river_pages.py`), moved into `replay.py` so both can use one rule.
- `stop_by` bounds the dashed water only. It is not when the spill was last seen. Used for the window it would have
  kept SWS90060's 11 October spill: its only sign of stopping is the last poll that saw the old "not discharging", at
  08:05 on 14 December.

**Before and after**, the 08:11 build reproduced from the `state` release (polls to 08:05) and the live
`data/upstream/<id>.json` files: 106 spots with counted overflows. With the old code the reproduction matched the live
replay files at 104 spots. The other 2 are Scottish places with no poll history, where my inputs lacked some running
spills; their live files list every row, and none has such a spill.

| | before | after |
|---|---|---|
| spot rows with a spill last seen before the window and no end or stop | 2 (Chilbolton, Edisford Bridge) | 0 |
| such spills listed | 4 | 0 |
| Chilbolton's listed overflows | 1 (SWS90060, 3 spills) | 0; SWS90060 is counted with the quiet live ones |
| UUP02003's spills at Edisford Bridge | 2 | 1, the one running at the update |
| other spots whose rows, counts or quiet overflows changed | | none of 104 |

Chilbolton's map now says "no reported spill's water is modelled to be on these rivers" at every time on the slider.
Edisford Bridge's words are unchanged, since UUP02003's running spill is still drawn. Two spills in the window now stop
sooner: Crook o' Lune's UUP00160, last seen at 15:31 on 12 December, is dashed to 17:10, when its next spill began,
instead of to the update; Barcombe Mills' SWS00920 is dashed from 05:11 to 06:37 on 14 December. Their words are
unchanged.

Over all live overflows, counted at a spot or not, 34 such spills at 23 overflows were last seen before the
window and now drop out. 29 more were last seen in it and stay. All 63 get a `stop_by`: 47 from the next spill, 2 from
the first poll that found the overflow not discharging, 14 from the last such poll.

**Not changed.** A listed spill still says "the feed did not report when it stopped", which stays true. The replay page
(`replay.js`, `?replay=1`) and the arrival states read the same fields and ignore `stop_by`. Nothing in the forecast
reads the replay. The river pages keep their own copy of the rule until PR #945 calls this one.

Not checked: the map drawn in a browser after the change. The words were run in Node against the reproduced files, and
`tests/site_plume.test.cjs` covers where the dashed water ends.

## The event-day pack, a prototype for organiser interviews (14 December 2026, off until Ethan switches it on)

Ethan picked a paid product for event organisers as one of nine ideas on 14 December. The order set on 24 October holds
(docs/MARKETS-2026-10.md §6a): interviews first, no pitch, no price, nothing bought until a written commitment. This
page is something to show in an interview if the organiser asks what SwimSignal could do, and to test whether one
page for one event day is worth anything to them. It sells nothing.

`event.html#spot=<id>&day=YYYY-MM-DD&start=HH:MM&org=<name>` (`event.js`), written by `build_site.write_event`.

- **Off unless `DIPCAST_EVENT_PACK` is "1" (new).** The build writes the page and its script only then. site.yml does
  not pass the variable yet, so merging this changes nothing on the live site. Switching it on needs one line in
  site.yml's build step and the repository variable, both Ethan's.
- **Unlisted (new).** `noindex`, not in the sitemap, not linked from any page, not in the offline copy. A test fails if
  any built page links to it or the sitemap changes with it on. Swimmers never meet it.
- **A prose page with the record's look (already decided: "The sites view and the decision record", 6 October).** The
  record's head, header, foot, ruled lists (`dl.fields`), level word with its 4 px rule, and data credits with the
  issue id (`printed.js`). Three pickers: venue, day and start time (**new**: the start time).
- **The answer first, then one line (already decided: "The answer first on Accuracy, Research and For organisations",
  17 November).** After the venue, day and issue line: official advice, then the level and why, then "It is a
  forecast, not a water test. It misses many spills, and your organisation makes the decision.", word for word from
  For organisations. The full limits and the live warning-table figures follow later, under "What it is and is not".
  This differs from the decision record, which opens with its limits because it is attached to a signed decision.
  The pack links to the record for that.
- **Official advice first (already decided: "A place's day as text for a group chat", 11 December, and the record).**
  `eaTodayBrief`, "Not part of the level below", in the record's notice line.
- **The level and why are the record's own (already decided).** `Record.levelBlock`, so the pack, the record and the
  spot's page cannot disagree.
- **The five days as a ruled list (new).** One line a day: the date, the level word in its text shade (rule 5: colour
  on words only), and the rain in the two days to midday. The event day is in bold and marked "(event)".
- **Storm overflows, the last 48 hours (already decided: the spill map's words, "Ported: the spill map", 24
  November).** The counts, then `plumeSaid` at the start time, then each spill in `plumeRowSaid`'s words, then
  `plumeGapsSaid`. **New:** a start more than 48 hours after the update says the map cannot place any water there
  yet, since it draws only reported spills. A replay file that does not load says the spills are not known here,
  never "no spills" (already decided: missing data is not a negative).
- **Past lab samples (new layout; words already decided).** The Environment Agency rating with its year, the latest
  five samples from the sample page's file, a limit said in words ("below 10", as `samples.js`), the season counts,
  another group's samples nearby from `local-samples.json`, and "Past samples, not the water on the day". No level
  colour on a count (already decided: "A bathing water's page draws its recent samples"). None at all: "That is not a
  sign the water is clean".
- **Conditions on the day, not part of the level (already decided words).** Rain; the water temperature from the
  app's own `waterTemp` (preview/model.js), so lakes keep today only and river days ahead keep their tested wording
  ("The water temperature on the next four days", 11 December); the river or lake level, said as today's reading,
  not a forecast for the day (**new** wording); weather from `dayWeather` with gusts added (**new**); flood alerts;
  algae at the last check, "by eye, not a lab test". No cold-water line: that wording still waits for Ethan. No tide:
  none of the forecast's inland places carries one.
- **What changed since the last update (already decided: `lastSaid`, since.js).** Only when since-last.json is for
  the same issue as the page.
- **For an email (new).** The same facts as plain text, about 20 lines, in the page's order with official advice
  first, ending with the limits and the live address. Shown under a hairline above and below, not in a box (rule 3),
  with "Copy the summary" and "Print this page". The level line always carries "risk".
- **Updates through the day (already decided: the live sign's pace, "Organisers, signs and the live sign").** While
  open it asks for spots.json every 20 minutes and when it comes back into view, and redraws only when a newer
  forecast was issued. A line under the pickers says when it last checked. The 8-hour stale notice is the record's.
- **Printed (already decided: the record's A4 rules).** No controls, no site foot.

**Checked.** Node tests in local time and TZ=UTC (`tests/site_event.test.cjs`), the build tests with the setting off
and on, the design-token test, the record, organisers and spill map tests. The live build of 11:46 UTC on 14
December served from a scratch folder with this branch's page: Henley (river), Rutland Water Sykes Lane (lake centre)
and Windermere Rayrigg Meadow, no console errors, no sideways scroll at 320 and 375 px, seen at 1,280 px, printed to
PDF (three A4 pages each).

**Not checked.** Safari, a real phone, a screen reader, dark mode. The page on the live site (it is off). Whether an
organiser finds it useful: that is what the interviews are for.

## The organiser board: venues by day (21 December 2026)

Ethan's brief of 21 December: a professional multi-location organiser prototype. **Already built, kept:** the sites view
(`sites.html`, `sites.js`: several spots on one page with their five days, to print), the decision record (`record.html`) and the
organisers' page with its "Several spots on one page" maker. What was missing was the programme read as a grid: a club or
centre running sessions at several venues had to read each venue's row to compare days. **New.**

**What it is.** On `sites.html`, with two or more venues, a table above the rows: a row for each venue, a column for each
forecast day (`board`, `sites.js`). Each cell is the venue's own level for that day from `levels.js` (`risk`), as its word and a
bar in its colour, so it cannot disagree with the venue's page, the list or an alert. The last row is the highest level among the
venues that have one that day, named "Highest forecast or pollution level". Each cell of it says how many venues it includes
("2 of 3 venues included"), what is missing ("Missing: 1 no forecast, 1 without a level") and, on its own bold line, how many are
under a notice that restricts swimming ("1 under an official notice: read it first"). A held venue is never counted as a level.
Restrictions are counted for every venue under one, whether or not it has a forecast that day. A venue with both is in the missing
count too, and the line says so ("2 under an official notice: read it first (1 also counted as missing)"); the venue's own row keeps
its notice either way. (Fixed 21 December 2026: a venue with a notice and no forecast had dropped out of the restriction count.) A
low level with anything missing or held is neutral, never a green "Low risk" alone (changed 21 December 2026 from "Low risk at the
2 venues with a forecast", which did not say how many venues were left out). A day asked for (`&day=`) is marked in its column.
- **A level is always "Low risk", "High risk", never "Low" alone** (`tests/site_sites.test.cjs` holds this: a bare "low" is
  never written). In a narrow cell the words wrap.
- **Each forecast day is judged on its own.** A venue's headline is the near term's, so "no forecast" now, today and tomorrow does
  not hide a very high day five (the review of 21 December found it did): a venue is drawn day by day when any of its days has a level,
  and the board, the last row and the CSV all read each day's level from `risk`. Only a venue with no level on any day, or one whose
  headline is a cover (nothing upstream), is one cell across; the first is counted as "no forecast" in the last row, the second as
  "without a level". `tests/site_sites_board.test.cjs` holds late coverage, early coverage and the all-missing case.
- **No forecast is unknown, not low**: the cell says "No forecast", has no level tone, and is counted apart in the last row.
- **A venue with no pollution level** (nothing monitored upstream, no daily forecast) has one cell across the days in its own
  words ("No monitored overflow found upstream") and "Not a level for these days: see the venue's page". It is never a column of
  marks, and the last row says how many venues were left out.
- **A venue under a notice that restricts swimming** (`restricts`, eatoday.js) has neutral bars, "Official notice: read it first" in every
  cell, and is left out of the last row's level; `levels.js` does not fold advice into a level, so the board does not either. A notice
  that does not restrict marks the cells but keeps the colour.
- **Official advice stays on the venue's row**, in the list row's own words, with "Read the official notice first" where the
  notice restricts swimming (**already decided**, 15 December).
- **The board as a CSV file** ("Download the board as CSV"): one row for each venue and day, under comment lines that say what the
  file is, carry the issue id and the credits and licences, and say that "no forecast" is unknown. A venue with no level has one
  row, "none for these days". A name that a spreadsheet could read as a formula is quoted off, as in the overflows file.
- **Printed**, the board is set close and the list rows follow; five venues and the credits are now two A4 pages where the list
  alone held nine venues on one. The credits still run on in two columns. Nothing on the screen or the sheet says when it was
  printed (**already decided**, the sites view's rule).
- **On a phone** the days scroll under the venue's name (sticky first column), with a line saying so; only about half the days show at
  390 px. The list rows below are unchanged.

**Layout shift.** The sites view drew its rows after the data arrived, so the foot jumped (cumulative layout shift 0.26 on a 390 px phone, measured on the live page, 21 December). `#sites` now holds 70% of the screen's height while it waits; the same measure is 0 on the branch.

**Not done.** Saving notes against a venue or a day, a go/no-go field, and sharing a board as a short link: each needs somewhere to
keep them, and nothing here stores anything (the spots and name stay after the `#`). A board of the forecast's other days, or of
past issues, is not built.

**Checked:** `tests/site_sites_board.test.cjs` (10 cases) and the existing `site_sites` tests (two changed: the list row is now
found after the board, and the headings include "The venues by day"); headless Chrome at 390 and 1,280 px on the live data of 21
December (five venues, river and lake); a print to A4. **Not checked:** Safari, a screen reader beyond the table's headers and the
cells' labels.

## Every river (14 December 2026)

The binding problem is reach: 82 visits last week, 13 of them from Google. A river's name is something people search
for, so a page per river is a way in. This widens the river pages ("River pages, a draft", above) from the 48 rivers
with a listed place to every river in England with five or more monitored storm overflows on it: **496 pages** in the
live build of 11:46 UTC on 14 December (48 with a listed place, 448 from their overflows alone). Each now has the
sewage spill risk along the river for the next five days.

Which rivers (`river_pages.plan_rivers`, all **new** unless marked):

- **A river starts from its overflows too.** Each overflow's named link starts a river (`river_component`, then
  `grow_river`), as a listed place's link does. Overflows on links of one river count together.
- **The minimum is five overflows on the river's own links** (`MIN_OVERFLOWS`). Under five, most of a page is
  empty lists, and a beck with three overflows is not what a swimmer searches for. At five the 496 rivers hold 7,203
  overflows on their own links, about 63% of the 11,454 English overflows on a named link counted on 14 December; 106
  of the rivers have exactly five. A
  river with a listed place keeps its page whatever its count (**already decided**, 14 December).
- **Pieces of one river are joined** (`join_pieces`). OS names some reaches otherwise for more than `grow_river`'s 6 km:
  the Thames below Woolwich Reach, the Severn's estuary below Gloucester, the Great Ouse below the Hundred Foot, the
  upper Derwent above Ladybower. Where the water leaving a piece reaches a piece of the same name within 40 km, they are
  one river. Never by way of a canal: the Kennet and Avon would join the two Avons. The Mersey stays two pages (Sale,
  and Liverpool below the Ship Canal) for that reason.
- **Canals have no page.** OS names some canal links as rivers ("Birmingham Canal"); a name with "canal" is left out,
  as the search's list of waters does (`scripts/make_waters.py`, **already decided**).
- **The main stem follows the river** (**reverses** "taking at each fork the arm with the most network upstream", 14
  December). At a fork the stem now takes the arm with most of the river itself above it, and only where two arms are
  within 1 km of that, the one with most network. Why: a joined estuary carries other rivers' network, and the old rule
  walked the Severn up a 27 km side reach. Two outlets into one node (the Blackwater, the Wheelock) go by the same
  rule, then by link id, so every build picks the same river. Checked: the plan is identical under four hash seeds.

What the 48 live pages become: 7 are longer, joined to the rest of the river (Thames 286 to 341 km, Severn 277 to 354,
Great Ouse 187 to 250, Medway 89 to 113, Tees 134 to 158, Test 48 to 66, and the Derwent at Slippery Stones, 13 km with
no overflow, is now the whole Derbyshire Derwent, 108 km and 341 overflows). The others are within 1 km.

Two rivers, one name (**new**, replaces the hand list `QUALIFIER`):

- **The city on the river nearest its end, else the town on it nearest its middle**, from OS Open Names
  (`data/raw/places.json`, cities and towns; on it means within 3 km of the main stem). "River Avon (Bristol)",
  "River Avon (Salisbury)", "River Avon (Warwick)", "River Derwent (Derby)", "River Derwent (Malton)", "River Ouse
  (York)". With no city or town on it, "near" the nearest one: "River Esk (near Broughton in Furness)". A Welsh place
  listed under both names takes the English one (Chepstow, not Cas-Gwent). 57 titles are qualified. A name used once
  stays bare. Why not the county: places.json has no county, and a town is what people type after a river's name.
- **First addresses are kept** (**new**). 12 of the 48 first pages change address under the rule (river-wye is now
  river-wye-hereford, river-avon-hampshire river-avon-salisbury). Each old address gets a page that sends the reader on,
  as `moved_page` does elsewhere (noindex, a canonical link, an instant redirect and a plain link). The mapping is from
  the place each first page had (`FIRST_SLUGS`), so it holds whatever the new slug.

The forecast along the river (**new**; closes "No forecast between places" above):

- **Worked out at build time in Node, by anypoint.js's own `point()`** (`src/dipcast/river_page_forecast.cjs`), from the
  files the build has just written under `data/anypoint/`, with levels.js's `dayLevel` for each day. The page needs no
  script and is the same for a reader, a crawler and a phone without signal. In the browser every reader would first
  download the squares of `data/anypoint/` the river crosses and work out up to 60 points. The build's time is the
  script's "now", so right now's live weights are the build's.
- **The arithmetic and words are the tap-any-river forecast's** (**already decided**, "A point off the list", 3 October,
  and "Unlisted point: not hand-checked"). One point at the middle of each stretch: one every 2 km, at least 6 and at
  most 60 a river. No overflow within 60 km upstream is the map's teal and its words, "No monitored overflow found
  upstream"; Wales and Scotland are "Not covered by the forecast" in the map's grey. Missing data is never drawn as low
  risk (**already decided**).
- **Shown as five rows, a day each, the river from its top on the left**, to scale, the listed places marked across
  them and named under them where there is room, a line of figures for today ("Monday 14 December: 51 km moderate risk,
  33 km high risk, 22 km very high risk and 16 km with no monitored overflow found upstream."), and the same as a table
  by stretch, folded. A phone gets its own drawing, as the river line does. Each level word carries "risk" (**already
  decided**). It sits after the tiles, before "Down the river".
- **It can differ from a place's own level, and the page says why.** Of 83 places today, 68 had the level of the stretch
  they are on; 10 read high where the stretch reads low. A listed place's level also counts the E. coli estimate from
  the rain at the place itself, which a tap does not get (**already decided**: "No E. coli estimate" for a point).

Search (**new** unless marked):

- **Title:** "River Wharfe: sewage spill risk for swimming", as a place's page has it; a name too long for 60
  characters keeps "sewage spills". **Description:** the five days, the overflow counts with their time, and "A
  forecast, not a water test."
- **Structured data**, as a water's page has it (**already decided**, 11 December): a `RiverBodyOfWater` with its Welsh
  name, a point halfway down it and the country, and a `WebPage` with the build's time. No level and no count.
- **An index, `river/`**, every river by region, A to Z, with its length and overflows; no level, which would be a day
  old in a search result (**already decided** for spots.html, 24 October). A region is the area of the company with most
  overflows on the river: North West, North East, Yorkshire, Midlands, East of England, London and the Thames Valley,
  South East, Wessex, Devon and Cornwall, and Wales and the border. In the sitemap with every river page.
- **spots.html** links the index and keeps listing only the rivers with a listed place (**changes** "Listed on
  spots.html", 14 December: 496 links there would bury the spots).

**Build time** (**new**). Measured on this Mac under a load average of 21, from the live build's files in a scratch
root: plan 1.6 s, the forecast along 7,637 points 6.1 to 6.5 s (Node, 220 MB), the 496 pages 11.4 to 12 s; 34 s for the
whole script including loading the network, 1.1 GB peak. No cache was needed. Before two changes the pages took 77 s:
the overflows on a river were found by a walk 60 km down from every overflow near it (973,000 walks); they are now found
by one search up from the river's stem (`up_to_stem`), which gave the same overflows, km and distances on 62 rivers in
0.8 s against 15.1 s. And an overflow's spills are worked out once, not once per river it is on.

**Checked.** Pages written from the live build of 11:46 UTC on 14 December, the `state` release of 11:18 and an overflow
table rebuilt in the scratch root on the current network (c259f640; the local copy was on an older one). The network,
poll history and local table fingerprints were the same before and after. Seen in the in-app browser at 1440 and 375 px:
River Lark, River Mole (South Molton), River Blyth (Cramlington) and the index; the River Wharfe at 1440 px.

**Not done.**

- The Mersey is two pages; a canal between pieces is never crossed.
- A tributary's own forecast is not drawn; the strip is the main stem.
- The stretch levels and the places' levels are compared for one day only.
- Not seen in Safari or with a screen reader. Not seen live: Google's reading of the pages waits on the merge.

**Water that only passes the mouth, corrected (20 December 2026).** **Corrects** "it counts if its water reaches the
main stem" ("River pages, a draft", 14 December), a rule the search up from the stem (`up_to_stem`, "Build time",
above) kept. The live Wharfe page listed the York overflows on the Ouse (Skeldergate Bridge, Terry Avenue, Esplanade
York, Marygate Landing and others) and the Foss's, as "On the River Ouse, 16 km upstream of the river at 122 km from
the top", with water that "may reach the river". The Wharfe ends at Cawood, where it meets the Ouse below York. The
stem's last node is that confluence, and the search started from every stem node, so it went up the Ouse from there.
That water passes the Wharfe's mouth and never enters the Wharfe.

- **The rule** (**new**). An overflow counts when its water enters the stem. It is on a stem link, or its water reaches a
  stem node that a stem link leaves (`stem_entries`, every stem node but the mouth). One case still counts at the
  mouth. A link of the river's own, off the stem, that ends there carries the river's water, and so do the streams
  that feed it (`own_arm_to_mouth`). On the Medlock, the Wheelock and Sketchley Brook an arm of the river's own ends at
  the stem's last node; 68 overflows on those arms and their streams stay on their pages (29, 32 and 7).
- **Tributaries on the line** (**new**, same rule). A named stream that meets the river at its mouth joins the river
  below, so it is no longer drawn as a tributary. 278 pages lose one name. 243 of them were the river below, which the
  line already hid at the end ("Meets the River Ouse"). The other 35 were not hidden and were wrong, such as the River Mersey at
  the end of the Bollin, the River Yare at the end of the Bure and the River Tame at the end of Hockley Brook.
- **Its effect**, from the live build of 12:10 UTC on 20 December, its `state` release of 12:14 and an overflow table
  rebuilt in a scratch root, with `scripts/make_river_pages.py` before and after. All 498 pages are still written
  (which rivers get a page counts overflows on a river's own links, which this does not change). 315 pages lose
  overflows and none gain. Overflow entries across the pages fall from 41,389 to 20,602, and overflows discharging or
  stopped within 48 hours from 5,141 to 2,689. Of the 20,787 removed, 12,762 were on other named streams, 5,784 on the
  river below, 2,236 on unnamed links and 5 on a different stream of the same name (Chorlton Brook, Mill Stream). Every
  removed overflow had been placed at the river's last km. The Wharfe falls from 214 overflows to 75, and from 25
  discharging or stopped within 48 hours to 9; none on the Ouse or the Foss is left. The largest falls are on rivers
  that end in a bigger one, such as the Erewash 427 to 69, the Leen 398 to 40, Oakenshaw Beck 354 to 6. The network and
  poll history fingerprints were the same before and after. Test:
  `test_water_that_only_reaches_the_mouth_down_another_river_is_not_counted`.
- **Figures above are as they were.** The counts recorded on 13 and 14 December (3,628 entries in the samples, and
  the rest) were made under the old rule and are kept as recorded; they overstate the overflows that reach each river.
- **Audited** in docs/RIVER-MOUTH-AUDIT-2026-12.md, with the pages before and after and one row per page and overflow
  kept in `docs/river-mouth-audit-2026-12/`. An independent walk down from each overflow, distributaries included, agrees
  with the new rule on all 41,389 pairs. It lists where snapping or naming is uncertain, among them 29 excluded
  overflows the company names for the river itself, and 81 overflows now on no river page.
- **The 65 flagged overflows reviewed, none moved.** The 29 excluded overflows the company names for the river
  itself, and the 36 kept that it names for the river below, were checked against the feed and every annual return
  (not the consents register, internal use only). 7 are confirmed (for example a different Chorlton Brook and Mill
  Stream), 12 name the same water in another way (Lake Lothing as Inner Harbour) and 46 stay uncertain. None is
  corrected: for the 7 whose records agree on one river with a link of it within 30 m, the nearest point on that link
  is at or within 12 m of the confluence, inside the position's uncertainty, so a new join would be invented. One row each, with its reason, in
  `docs/river-mouth-audit-2026-12/conflict_resolution.csv`.
- **The map's popup says an overflow's last spill** (**new**; the words are **already decided**, a place's Upstream
  list, "Last spill ended 18 Dec"; on review, 20 December, it adds the end time with its zone when the source gives
  one, "Last spill ended 15:20 GMT on 18 Dec", and the date alone when it does not). 81 overflows leave every river page (the sea, Benfleet Creek, the Castle Eden
  Burn). Checked on the live site, none is on an overflow record page or a place's Upstream list, and 17 are in a beach
  page's group. South Street Queenborough, which spilled on 18 December, was then only a grey "Not discharging." dot
  on the map, so the popup of an overflow that is not discharging now adds its last spill (`model.js`, `statusLine`).
  It says nothing about where the water goes. The overflow layer stays off by default (**already decided**, 19
  December). A recent spill while it is off: decided 20 December, a separate layer, off by default and first of the
  overflow layers (ethanbuckley/swimsignal#1075).
- **What it is not.** This fixes which river an overflow's water enters (upstream attribution). It says nothing about
  water quality, and a shorter list on a page does not mean cleaner or safer water. No place's level changes.
- **Every river page says how an overflow is placed** (**new**, from the cross-PR review, 20 December): "Each
  overflow is put on the river map at the position its company gives. Where streams meet, a few may be on the wrong
  river, or missing from this page." (`river_pages.PLACED_NOTE`, the opening paragraph.) Six excluded overflows are
  probable false negatives: their company names the page's river and only the snap disagrees. They are marked so in
  the audit and not moved; whether to list them with a caveat is Ethan's decision.
- **The popup's end** (decided in the same review): no end later than the device's clock, and none beside a spill the
  feed still gives as running. The same lines are in #1075.
- **Not done.** The 46 uncertain placements stay uncertain, and none is moved (`RIVER-MOUTH-AUDIT-2026-12.md`, the
  recheck on the latest main, gives the risk of the 24 excluded ones). The inland dead ends that said "Reaches the
  sea" were fixed on `main` (#1071, "Where a river ends"). Not checked on the live site after the merge.

**The Yorkshire Don, corrected (20 December 2026).** **Corrects** `join_pieces` ("Every river"). The Yorkshire Don had
a page, but under the title "Sheffield and South Yorkshire Navigation" (`sheffield-and-south-yorkshire-navigation`):
102 km from its source above Penistone through Sheffield, Rotherham, Mexborough and Doncaster to the Dutch River, 98.5 km
of it named River Don and 2.3 km Navigation. Two of the Don's links carry the Navigation's name, and a one-link
Navigation piece upstream reached them, so `join_pieces` joined that piece to the Don and the joined river kept the
piece's name. A piece now joins only a piece of its own name, not a link of its name inside another river.

- **Effect**, from the same build of 12:10 UTC on 20 December: 2 of 498 pages change, no other. The Yorkshire Don is
  "River Don (Doncaster)" and the Tyneside Don "River Don (Jarrow)", by the qualifier rule (**already decided**, "Two
  rivers, one name"). The Yorkshire Don lists the same 499 overflows; one moves from "on the river itself" (111 to 110)
  to the streams, as the Navigation link it is on is no longer part of the river. Its tributaries include the Loxley,
  the Sheaf, the Rother and the Dearne. Tests: `test_a_link_of_another_name_inside_a_river_does_not_join_a_piece_of_that_name_to_it`.
- **Both old addresses are kept** (**new**, as "First addresses are kept" for the first pages). `river-don` and
  `sheffield-and-south-yorkshire-navigation` each send the reader on, found by the first link of the river's stem
  (`LATER_SLUGS`), so they hold whatever the new slug. Test:
  `test_a_later_page_whose_address_changed_sends_the_reader_on_by_its_stems_first_link`.
- **Not done.** The stem ends where OS stops naming it River Don, at the Dutch River about 8 km west of Goole. The
  Dutch River, the Don's cut to the Ouse at Goole, is not part of the page.

## Samples here by river groups (14 December 2026)

River-testing groups publish E. coli and enterococci counts where people swim. A listed place whose water a group has
sampled now shows those results in a tile of its own. The format is `docs/GROUP-SAMPLES-CONTRACT-v1.md`; the code is
`src/dipcast/group_samples.py` (build) and `groupsHtml` in `preview/app.js` (page). Marked:

- **The tile, "Samples here by river groups"** (**new**). After the record and the Research Lab tile, before The place.
  Only where a group's point is matched to the place: no tile elsewhere, as for lab results an organisation sent
  (**already decided**, `measured.js`: "a tile saying so on every page would be noise"). A point tapped on the map has
  none.
- **Its face leads with a figure** (**already decided**: "Every tile leads with a figure", 9 December): the latest
  count with its date and year, "E. coli at the latest sample, 20 Aug 2026 / 350 per 100 ml", then who, how many, how
  many over 900, and "Past samples, not today's water."
- **No level colour** (**already decided** three times: "History takes no level's colour", the record's port, 24
  November; "Brand ink only", a bathing water's samples, 4 December; `measured.js`, "a count is not one"). An E. coli
  count over 900 is said in a column, "Yes", "No" or "Not known" (a limit that does not settle it), as the Wessex page
  does (**already decided**, 13 November). A test refuses level classes and level words inside the tile and sheet.
- **The 900 line in `measured.js`'s words** (**already decided**, lab results an organisation sent): the threshold in
  the inland "sufficient" rating, worked out over four seasons, not a pass or fail for one sample.
- **Not a 30-day window** (**new**; `measured.js`'s 30 days stay for its own tile). A group's results are a record of
  the place, mostly seasonal and published in batches, so the latest ten occasions show whatever their age, each with
  its full date, and the tile and the sheet both say they are past samples. With 30 days, most of these tiles would be
  empty all winter.
- **The group credited and linked** (**new**): its name as the heading, linked to where it publishes; the credit in
  its words and the licence once under the table, with "The group's own results" linking the result page where one is
  given.
- **How it was tested, in words** (**new**): "Tested by a laboratory" with the lab and method, or "Counted by the group
  with a field test kit, not by a laboratory" with the kit. A kit count is never called a lab result.
- **Where, in words** (**new**; the sentence after it is **already decided**, the Wessex page, 13 November): "Taken
  at Linton Recreational, about 70 m downstream of this place along the river, on the River Wharfe." then "The same
  monitored storm overflows are upstream of both, and none discharges between them." A point belongs to a place only
  on the same named river, within 1 km of its pin, and once a network check (the Wessex points' checks) finds no
  overflow between them. A straight kilometre alone put points below Ilkley's sewage works on the bathing water above
  it. Points that fail are kept for the river pages, not shown on a place.
- **A published 0** (**new**): "A count of 0 is as published: the lowest count the test can detect is not given, so 0
  does not mean no bacteria." Only where a shown count is 0.
- **What it never says**: verified, safe, a pass, or that it changes the forecast. "SwimSignal did not take or check
  the samples, and they do not change the forecast" is `measured.js`'s sentence (**already decided**).

**On the site from this PR** (from committed files; nothing is fetched at build time): the Wharfe 2019 to 2021
samples (EIDC, OGL v3) at six places (Cromwheel, Burnsall, Appletreewick, Bolton Abbey, Linton Falls, Greenholme), and
Friends of the Dart's at Dartington Pontoon (Clear Rivers, CC BY 4.0). The Wharfe results are five to seven years old,
which the dates and "Past samples, not today's water" say.

**Checked:** `tests/site_preview_group_samples.test.cjs` (prerendered face and sheet, no tile without data, no level
class or word, the along-river words, the 0 note) and `tests/test_group_samples.py`; the tile and sheet drawn from the
real Linton Falls and Cromwheel entries at 375 px in the in-app browser, with no sideways scroll (the four-column table
fits once "Over 900" may wrap). **Not checked:** a full site build, a real phone, a screen reader.

## Algae from space, week by week, on Research Lab exhibit 9 (14 December 2026)

The weekly "algae likely" line passed its frozen-model backtest on 2018-19 (`docs/LAKE-ALGAE-WEEKLY-2026-12.md`, PR
#952). Its pre-stated next step was the Research Lab first and a place-page line only as a proposal. This is that.

- **Where: a new section 3 of exhibit 9, "Algae from space, week by week"** (**new**). Exhibit 9 is already the Lab's
  algae exhibit; a new exhibit would add an eleventh link to a bar that already runs past the frame at 1,440 px (the
  open item in "The Research Lab, and its manner"). Sections 3 to 6 become 4 to 7. The section opens by saying it asks
  a different question from the weather model above it.
- **What it shows: one cell a week of the 2026 summer** (Sundays 3 May to 27 September), at the 28 listed lake places
  on a WFD lake that passes the size cut (**new**). The three places off WFD lakes that #377's image rule passes
  (Colwick, Cotswold Country Park, the Serpentine) are left out: the test's transfer check covers WFD lakes only.
- **Three states, and never a fourth** (**new** wording; the rule that missing imagery is not a negative is
  **already decided**, AGENTS.md and contract 1.1):
  - "Satellite image of 6 Jun: algae is likely here. The water looked green from space." A filled cell in the brand
    colour, as exhibit 9's "algae seen".
  - "Satellite image of 6 Jun: no call. The water was not green enough from space to say algae is likely. That does not
    mean there is none." An outlined cell. It is not drawn pale or green, so it cannot read as "clear".
  - "No clear satellite image this week." The Lab's hatched gap (`--gap`, **already decided**).
- **A plain list behind a fold**, "The weeks as sentences", says each week in words; each cell also carries its
  sentence for a screen reader and as a tooltip (**new**).
- **The test, in words, from space.json**: how it was fixed, 22 right of 25 calls, 22 of 52 high-chlorophyll weeks
  caught, 19 of the 25 calls at the Norfolk Broads, and that deep lakes such as the Lake District's had 5 high weeks
  in the test. The Lake District places are most of the list, so this is said on the page, not only in the record
  (**new**). Then what it cannot tell: chlorophyll, not blue-green algae or toxins; open water, not the shore; a gap is
  missing, not clear; official notices first.
- **Not done:** the section is not in `lab/places.json` or a place page's "Explore the evidence" (its hash is
  `#space=<place id>`, read once). Wiring it there is part of the place-page decision below.

**Proposal for Ethan, not built: a line on a lake place's page.** In season only (May to September), under the
place's official advice and the algae check, one dated line: "Satellite image of 6 June: algae is likely here (the
water looked green from space)." with a link to the Lab section. Shown only for a call; no line in a week with an image
and no call, and none in winter, so the page never states a negative. "No clear satellite image this week" only if
Ethan wants the gap said on the page as well. It needs a weekly in-season run (about 5,000 requests and 1.3 GB a week
at the 453 lakes, far less at the 28 places) on a runner Ethan chooses.

## What a swimmer reads when the live-status switch is on (14 December 2026)

Record: `docs/LIVE-FORECAST-2026-12.md`, section 8. Built switched off: with `DIPCAST_LIVE_STATUS` unset nothing on any
page or in any file changes. Ethan decides whether and where to switch on.

- **A later day's live readings** (**new**). On a place's page, "Behind the level", "Live readings upstream" on any day
  but today ends, as before, "These are readings from now. Saturday's level comes from the rain forecast and each
  overflow's past spills." With the switch covering every company upstream: "…comes from the rain forecast, each
  overflow's past spills and, where an overflow's readings have been current all week, these readings too. A spill
  running now can raise Saturday as well as today." With only some covered, it names them: "…and, for Yorkshire
  Water's overflows whose readings have been current all week, these readings too." The old sentence would have been
  untrue with the switch on: the day's level would count today's poll. "Can raise", not "raises": the candidate only
  lifts a chance where the status is known. `laterFrom` in `preview/model.js`, from the data's `live_status`.
- **Today's view unchanged** (**already decided**: "The live status before the level", 30 October, and "Behind the
  level" in the redesign's accepted reversals, 25 November). Right now already lifts today for a running spill.
  `MODELLED_FROM` stays true where nothing reports, since those overflows fall back to the forecast without status.
- **The method page** (**new**): a paragraph after the spill model's list of inputs, only while the switch is on
  (`build_site.with_live_status`, marker `LIVE_STATUS_INPUTS`, the winter river line's pattern). It names the companies
  covered, the three readings, the 8-hour rule and the fallback, what the 2026 and unseen 2022 backtests showed, that
  both used the EA's complete records and not polls, and the United Utilities caveat only where United Utilities is
  covered. No level word, no "safe".
- **The data** (**new**): `spots.json` and `spots-lite.json` gain `live_status: {"model", "companies"}` only while the
  switch covers a company. The model stamp already says the same (`;status=live-status-v1`), but pages do not read the
  stamp.
- **The classic page** (**not changed**): its later days do not carry the sentence above.

## Days that suit you, on a saved place (14 December 2026, off until Ethan switches it on)

Built from the ambition brief of 14 December ("a high-end app that swimmers come back to"; alerts that match a swimmer's
own preferences give a reason to subscribe). Off until Ethan deploys the push Worker and sets `DIPCAST_PUSH_SUITS`
(`push/README.md`, "Days that suit you"). With the variable unset no page, file or message changes: `alerts.json` is
byte for byte as before (a test checks).

- **Where** (**new**, in a decided place): on a saved place's page, under the place's other alert (`clear-line`: the
  date alert, or back to low risk) and over "Plan a swim here", with the same hairline and 560 px width ("Alerts on the
  redesign", 1 December). Only at a saved place, only with a daily level, only in the redesign. Nothing on the Saved
  list itself, which the swim-log work is changing at the same time; the classic page does not offer it.
- **The button** (**new** words, **already decided** form): "Tell me when a day here suits me", a plain button with
  the bell, as the date alert's is. Under it: "Pick a level of risk, the water and the time of day. One message when a
  coming day in the forecast matches, at most one a day."
- **The form** (**already decided** form: Plan's menus, `.picks`, "The map, alerts, Plan and Saved", 24 November): a
  line "Tell me when a coming day here has", then four menus, one a row (**new**: two a row, as on Plan, cut
  "Evenings, sunset 6 pm or later" to "Evenings, su" at 320 px): Spill risk ("Low risk", "Low or moderate
  risk"), Water ("Any temperature", "At least 8 °C" to "At least 16 °C"), Days ("Any day", "Weekends", "Weekdays"),
  Time of day ("Any time", "Mornings, sunrise by 7:30", "Evenings, sunset 6 pm or later"). The defaults are low risk,
  any temperature, weekends, any time. Then one grey line: the level and the water are the forecast's, not a test of the
  water; today never counts; messages come between 7 am and 9 pm; a day with no water figure does not count. Then "Turn
  on this alert" (primary) and "Cancel". **New:** the daylight rule is said inside the menu option, so nobody has to
  guess what "morning" means.
- **The water menu only where the page shows a water figure for the days ahead** (**new**; follows "What each figure
  was tested on", 25 November): the river estimates of `water_temp_days`, October to December. Lakes and summer rivers
  have no figure for the days ahead, so they get no water choice. A choice already set keeps its menu, so it can be
  seen and changed.
- **On** (**new** words; leads with its value, **already decided**: "Every tile leads with a figure", 9 December): "Alert
  on: Low risk, water at least 10 °C, weekend mornings. One message when a coming day here matches, at most one a day."
  with "Change" and "Stop this alert" ("Stop this alert" is back to low risk's, **already decided**).
- **Alerts not on in this browser** (**already decided**, "Back to low risk, asked for", 11 November): one line to the
  Saved page, "Go to alerts". Nothing is turned on from a place. Where notifications cannot be had, nothing is said.
- **The message** (**new**; its words **already decided**): the place's name and "Saturday matches your alert", then
  each day's headline in the page's words ("Moderate risk: sewage spills", the level always with "risk"), the water as
  "about 11 °C, give or take 3 °C", the sunrise or sunset the choice was about, what to do for a single day, and back
  to low risk's caveat: "A forecast, not a water test: check the signs at the water before you swim." Never "safe",
  "clean" or an instruction to swim (tests check the words).
- **When** (**new** rules): never about today; never while a notice restricting swimming shows; between 07:00 and 21:00
  UK time; at most one message a place a day; never twice about the same day.
- **A message about a low day** (**reverses, in part**, the Worker's old rule that saved-spot alerts are warnings only,
  `push/src/index.js`, `newAdvice`): Ethan already chose one such message in "Back to low risk, asked for". This one is
  asked for place by place with explicit choices, says it is the forecast and not a test, and is never sent while a
  restricting notice shows. Saved-spot alerts themselves are unchanged.
- **Said where consent is given** (**new**, a draft for Ethan): the Alerts section's "What turning alerts on sends"
  gains "Setting, on a saved place's page, the days that suit you adds only those choices." (both apps, word for word).
  Its opening line gains "And, where you set it on a saved place's page, one when a coming day there matches what suits
  you." The privacy notice gains two swaps (`PUSH_SUITS_SWAPS` in `build_site.py`) and "(alerts for days that suit
  you)" after its date. All only with the switch on.

**Checked:** the Worker's tests (`push/test/suits.test.js`: the level, weekends, sunrise and sunset edges, the water,
one a day, the hours in winter and summer, the words, the record), the page's (`tests/site_suit_alert.test.cjs`, which
holds the page's choices equal to the Worker's), the build's (`tests/test_site_pages.py`). The matcher on the real
issue of 14 December 2026 20:06 UTC: "low risk, any day" matches at 69 places, "weekends" and "mornings" at none (the
five days are Monday to Friday, and every sunrise is after 07:30). **Not checked:** a real subscription or
notification, the deployed Worker, a real phone, a screen reader.

## The swim journal: the water as shown, a spreadsheet, a count built off (14 December 2026)

Asked for as "a swim log": tap on a place's page, keep what SwimSignal said that day, a personal log, a note, delete,
an export and an anonymous count. Most of it was built already, as the swim journal ("The swim journal", 4 October;
"Ported: the swim journal and the passport", 24 November), so this adds only what was missing. Nothing stored before
changes, and the privacy notice is untouched.

- **"Log a swim", not "I swam here"** (**already decided**, 4 October: the journal replaced the one-tap "I swam here
  today", and logging became two taps, the button and "Save to journal").
- **Its home is Saved** (**already decided**, 4 October and 24 November: a fourth tab or a page of its own was
  considered and turned down). New: a place's "Your swims", once a swim is logged there, says where the rest are:
  "The last on 5 Nov. Your swim journal is on Saved, kept on this device only.", the link opening Saved at the journal
  (`swimsSaid` in `preview/app.js`). Before, the only way there from a place was the line under the button just after
  saving.
- **The water as the page shows it** (**new**, closing a gap in a decided rule). "What is kept" (4 October) says the
  water temperature is kept "where the page showed a figure". The journal only knew the earlier page's measured river
  figure, so on the redesign a swim in winter kept no water at all while the Water temperature tile said "About 11 °C".
  The redesign now tells the journal what its tile shows today (`journalWaterShown`): measured, or the estimate, kept
  with `est: true` and said "water about 11°C, estimated" in the row. Not a later day's figure, and not the last
  build's figure for yesterday that shows after midnight. The measured figure keeps its words, "water 15°C".
- **Save as a spreadsheet** (**new**). Beside "Save a copy", only once there are swims: a CSV file of the swims, oldest
  first, one row a swim, with the day, the time, the place and its id, the minutes, what SwimSignal said ("Low risk",
  "Moderate risk: sewage spills", the head kept with the swim; "Moderate risk" for a one-tap entry), the forecast's issue
  time, the rain, the overflows (upstream, reporting live, discharging), the river level, the water and whether it was
  measured or estimated, the number of photos, and the note. No photos in it: those go in the copy. Every cell is quoted;
  a note a spreadsheet would run as a formula (one starting =, +, -, @) starts with an apostrophe. A byte-order mark
  first, so Excel reads "°C" right. The sentence under the copy gains one: "The spreadsheet is a CSV file of the swims
  and notes, without photos, for any spreadsheet app." The copy stays the way to move a journal: a spreadsheet is not
  read back. Made in the page; a phone offers its share sheet, as for the copy.
- **A kept swim counted, built switched off** (**new**). `logswim` counts "Log a swim" pressed, not a swim saved. A swim
  saved would be `keptswim`, the name alone, with no place, day, level or note. The deployed action counter refuses a
  name it does not know, so `COUNT_KEPT_SWIMS` in `preview/app.js` is false, and the switch-on (the Worker, the
  privacy notice's list, the switch) is `actions/patches/count-kept-swims.patch`, with Ethan's deploy steps in
  `actions/README.md`, "A swim kept: switched off". journal.js tells the page a swim was kept with a bare event; the
  journal itself still makes no request.
- **Words** (**already decided**): the row says what the forecast said, "Low risk in the forecast issued Thu 5 Nov,
  20:48", the level always with "risk", in its text colour. No line says a swim was or was not harmful, nothing says
  "safe" or "clean", and a swim with no forecast says so ("No forecast was kept with this swim"), never a level.

**Checked:** `tests/site_journal.test.cjs` (the water kept and read back, the spreadsheet's rows, quoting and formula
guard, the button only with swims); `tests/site_preview_action_counts.test.cjs` (the switch off sends nothing, on sends
`{"event":"keptswim"}` only; a name the Worker does not take may be sent only behind a switch that is off);
`tests/browser_smoke.mjs`, the redesign in headless Chrome at 375 and 1,440 px: a swim logged at Henley, kept with "Low
risk", the issue time and "water about 11°C, estimated"; "1 swim logged" on the place; its link to Saved; the row there;
the spreadsheet as the page made it; the swim deleted. Every request the page made meanwhile was a GET of a file, and
none carried the swim (a journal made to post its note fails this). With the patch applied, the Worker's tests, the
site tests and `tests/test_action_counts.py` pass. **Not checked:** a phone's share sheet for the spreadsheet; Excel or
Numbers opening the file (only its bytes were read); the deployed Worker taking `keptswim` (not deployed).

## Regional routing at Northumbrian and Wessex, built switched off (14 December 2026)

Record: `docs/UNSEEN-2020-22-BACKTEST-PROTOCOL.md` (2022, unseen: regional-v1 passed at both companies, leads 1 and
2) and `docs/REGIONAL-ROUTING-2026-11.md` (the live shadow, its monitoring). Ethan chose this candidate on 14 December
2026 ("go with all your recommendations", relayed). **Off unless the repository variable `DIPCAST_REGIONAL_ROUTING` is
1. Not decided: switching it on, which waits for the shadow's read on or after 26 December 2026 (Ethan).** Rollback:
delete the variable.

- **The spill chance** (**new**, numbers only): with the switch on, Northumbrian Water's and Wessex Water's overflows
  take regional-v1's chance at leads 0 to 2 (`config.REGIONAL_ROUTING_LEADS`), production's elsewhere. Leads 3 and 4
  keep production because the first shadow read found the routed chance, which has no lead map, running above
  production there. A spot's day 3 and day 4 levels can still move a little, as water from a day-2 spill can take up
  to two days to arrive. Where the live-status switch already uses an overflow's own readings, that overflow keeps
  them.
- **No level word, colour or sentence changes** (**already decided**: the level's words and cuts, "The level" and
  the redesign's ledger). A swimmer sees the same page with different numbers.
- **The method page** (**new**): one paragraph after the spill model's inputs, only while the switch is on
  (`build_site.with_regional_routing`, marker `REGIONAL_ROUTING`, the live-status paragraph's pattern). It names the
  two companies and the days, says the second version is fitted on all nine companies' 2024-25 spills, and links the
  2022 test and the live comparison. No "safe".
- **The data and the classic page** (**not changed**): nothing new in `spots.json`; the model stamp gains
  `;route=regional-v1:Northumbrian+Wessex:0-2`, so live scores split where it starts.

## The widget and its page (14 December 2026)

A free card for a club's, a centre's or an event's own website, and a page to make the code: "Put SwimSignal on your
website", `widget.html` (`widget.js`). The card is the embed of 3 October (`embed.html`, `embed.js`), extended rather
than copied, so there is still one card and one set of rules. It costs nothing to host: static files on Pages.

- **One card, not a second widget** (**already decided**, "The embed and the data page"): the place's name linked
  back, the headline, what to do, the five days, the caveat, the issue time and the credits in full. The credits stay
  in the card at the meta size; the terms ask for the card "whole, with its credits intact" and the OS and Copernicus
  notices are word for word. Not folded away to save height.
- **Every day's level says "risk"** (**new** for the card, following the rule already decided in levels.js and
  "a level word always needs its noun"): "High risk", "Very high risk", or "No data" where the forecast has none. The
  level column grew from 76 to 112 px; at 320 px the bar keeps 110 px. Measured over all 141 places at 320, 375 and
  480 px: no level word clipped, nothing scrolls sideways. The live sign's columns grew to match (176 px of 380).
- **The water temperature** (**new**): one line under the five days, "Water temperature: About 7 °C." with the place
  page's own words for how sure it is (`preview/model.js`, `waterTemp`, loaded as the event pack loads it). Where the
  place's page shows no figure, the card says "no figure for this place today": missing shows as missing, never as
  warm water. The cold-water line the place's page adds under 15 °C is not on the card: it added 87 px at 320 px, the
  largest single line, and it is one link away. Not on the live sign, whose two columns have no place for it.
- **Dark, chosen by the site** (**reversing** "Light only" for the card alone; the site stays light only). Why: the card
  sits on someone else's page, and a white tile on a dark site is the failure "Light only" did not have to consider.
  It follows that decision's own exception, "a deliberate toggle with its own palette": `&theme=dark`, or
  `&theme=auto` to follow the visitor's device. Default light. The palette is its own (the Research Lab's deep ink for
  the card, lighter level shades), every text shade 6.2:1 or more on the card, held by a test. The theme is set in the
  head before the card is drawn, so a dark page never flashes a white card. The frame's root keeps `color-scheme:
  normal`: a frame whose scheme differs from the page round it is drawn on an opaque backdrop, seen as a grey block
  under a dark card on a dark page.
- **The frame's height, per place** (**new**). A frame cannot grow to fit its card without a script on the host's
  page, which the card does without. The builder measures the chosen place's card at 320 px and asks for that plus
  120 px, rounded up to 20, capped at 1,140 (the tallest card over all places at 320 px on 14 December was 1,128,
  Loch Lomond at Balmaha; median 879; at 480 px the tallest was 815). A taller day scrolls inside the frame. About's
  snippet keeps the tallest, as decided on 3 October; its figures are updated from 4 October's (783 and 578), since
  the card has grown with the live-status and official lines.
- **The page** (**new**) is a prose page in the organisers' page's pattern: a place select grouped by area, the colours
  as three radios, the card in a frame on a plain backing of the chosen colour, the code in a read-only box with
  "Copy the code", then what the card shows and what we ask. No price, no sales words: it is a free tool. What we ask
  is the terms' own condition (non-commercial website, card whole, ask first about any other use); the terms are not
  changed. The choice is kept after the # so a link opens on it. Linked from About's embed section and from For
  organisations ("The embed card"); in the sitemap; not in the offline copy.
- **Counting** (**new**, built off). The action counter's Worker takes a twelfth action, `embed`, with the place's id.
  The card sends it once per showing only when the build sets `DIPCAST_EMBED_COUNT=1` (with the counter on); never for
  the builder's own preview (`&preview`), the live sign, a frame on SwimSignal itself, or a browser that sends Global
  Privacy Control or Do Not Track. The privacy notice's added sentences (`EMBED_PRIVACY`) say so, including that a
  "Don't count my visits" choice made on SwimSignal may not reach a card on another site. Steps in `actions/README.md`.

Checked: all 141 places' cards at 320, 375 and 480 px in Chrome on the live forecast of 14 December (20:06 issue);
the page and plain host pages (light, dark, a phone) in headless Chrome. Not checked: Safari, a real club's website
builder (WordPress, Wix, Squarespace), a screen reader, a dark host page that declares `color-scheme: dark` (Chrome
would then draw the light card's frame on an opaque backdrop).

## Spill water down the river, hour by hour (14 December 2026)

Part of the high-end, year-round app Ethan asked for on 14 December: on a river's page, the spills of the last 48
hours shown moving down the river, so a swimmer can see when water from a spill upstream may reach their place. The
script is `src/dipcast/site/riverplay.js`; its data and the page as at the update come from `river_pages.play_*`.

- **Play and a slider above "Down the river"** (**already decided**: the spill map's, "Ported: the spill map" (24
  November) and docs/PLUME-MAP-2026-10.md). From 48 hours before the update to 48 hours after, on the clock's quarter
  hours. Play moves 8 hours a second and reads Pause while it runs. The time reads "Mon 14 Dec 11:46, at the update".
- **48 hours after the update as well as the 48 before** (**widening the brief**, which asked for the last 48 hours).
  Water released before the update is still on its way after it, and when it reaches a place is what a swimmer plans
  by. The range is the spill map's.
- **The river line is the map** (**new**). The drawing from "River pages, a draft" moves with the slider. Each spill's
  water appears at its overflow when the spill started and moves down at 0.2 m/s, fading by the 72-hour T90, dashed
  where the feed gave no stop (**already decided**: the spill map's arithmetic and `plumeReleases`). A spill running at
  the update is drawn on after it as dashed water, as if it kept spilling (**already decided**, the spill map's). Water
  spilled up a stream is a short brick stretch from the overflow's mark to the river until it gets there (**new**; the
  page without the script draws the same at the update).
- **An overflow's mark follows the slider** (**new**): filled brick while it is spilling at the time shown, the brick
  ring of a stopped spill otherwise (the colours **already decided**, "River pages, a draft").
- **Places light up** (**new**). A listed place is filled brick while spill water may be at it. It keeps a brick ring
  for 48 hours after the water has passed, because the forecast counts a spill until 48 hours after its water has
  passed (**already decided**, "Water on its way", 4 October). Brick is the colour of spill water and of a
  discharging overflow on this drawing, not a level colour. The key names each mark only on a page whose slider can
  show it (as the dashed line's, **already decided**).
- **The words under the drawing follow the slider** (**new**). One sentence for the river, "Mon 14 Dec 11:46 (at the
  update): Water from 3 overflows may be on the river. Model estimate.", then one line for each listed place that spill
  water may be at, may reach or may have passed, top first: "Spill water may be reaching it.", "Spill water may reach
  it in about 6 hours.", "Spill water may have passed it in the last 48 hours." A pass is never hidden by more water on
  its way: "…passed it in the last 48 hours, and more may reach it in about 5 hours." A place with none is left out,
  never called clear. With no water on the river the sentence says "No reported spill's water is modelled to be on the
  river" and "That is what the feeds reported, not a measurement of the water." The words sit under the drawing and
  its key, so a change in their length never moves the drawing. They are `aria-live="polite"`, and Play sets
  `aria-busy` so a screen reader hears where Play stops, not every step (the spill map's rule, PLUME-MAP-2026-10.md).
- **Approximate, said once** (**new** wording; one caveat per view is **already decided**, "Decisions"). The note
  above the drawing ends: "It moves down at the forecast's one speed for every river, 0.72 km an hour, so its times
  are approximate. It fades as bacteria die off." The spill map's timing check (#947) found 17 rises too few to judge
  the speed, and a flow-based speed of about 0.19 m/s in dry spells; the words claim no more than that. The key's
  "Where spill water may be now" is now "Where spill water may be", since the slider moves it off now.
- **The control stays at the top of the screen** (**new**) while a long river line scrolls under it. On a phone the
  time has room for two lines at every time, so dragging the slider never moves the drawing. Play is a `.btn`.
- **The first Play runs from 48 hours before the update** (**new**). After the reader has moved the slider, Play goes on
  from there; at the end it starts again. Play keeps its own position between frames, so it moves 8 hours a second at
  60, 90 or 120 frames a second (a slider's value snaps to whole steps; adding a frame's fraction to it ran Play at
  twice the speed at 60 Hz in a test of this control).
- **Reduced motion** (**already decided**: the spill map hides Play, and "a redrawn view rises … not at all for anyone
  who asked for less motion", "Decisions"). No Play button, and the marks change without a fade. The slider works.
- **Without the script** (**new**): the control is hidden by a `noscript` style, so nothing moves, and the page is as
  it was at the update. The build draws the update with the same arithmetic as the script (`river_pages.play_*`), and
  a test runs the script against the build at every step of the slider. The forecast along the river still needs no
  script (**already decided**, "Every river").
- **A river with no spill in the 48 hours** (**new**) gets no control and no script, and a line in their place: "Nothing
  to play: no monitored overflow on the river or the streams that feed it reported a spill in the last 48 hours." Where
  some overflows have no reading it adds "3 of its 12 overflows have no current reading, so a spill there would not
  show." (**already decided**: missing data is not a negative). A river with no monitored overflow says that instead.
- **The small marks in "Down the river"'s key are round again** (a fix). A rule for the forecast-along-the-river key
  (`.key span i { border-radius:2px }`) had leaked onto it; it is now scoped to `#along`.

**Costs**, all 496 pages built from the inputs of the 11:46 UTC build on 14 December, against main on the same inputs:
316 pages have the control and 180 the empty line. A page with the control gains a median of 1.2 KB gzipped (3.8 KB
raw); the most is the Ribble's 4.4 KB gzipped, with 4.6 KB of data. The empty line adds about 0.2 KB. `riverplay.js`
is 14.4 KB raw and 5.6 KB gzipped, loaded with `defer` once for every river page and cached (`?v=` a hash of it). No
library. Play on the Ribble, the page with the most data, at 375 px with Chrome's CPU slowed four times: 60 frames a
second through the 12 seconds of Play; drawing a frame took 2.3 ms at the median and 3.8 ms at the 95th percentile,
and no frame took over 33 ms. Without the slowdown, 0.5 ms. The build wrote the 496 pages in 20 to 27 seconds over
five runs on a busy machine, against 20 seconds in one run of main.

**Checked:** `tests/test_river_play.py` (the timing maths, place states, words, the page with and without spills, and
the script against the build at all 385 steps of a test river); `tests/site_river_play.test.cjs` (the script: range
and times as the spill map's, speed and stream lag, Play at 8 hours a second at 60, 90 and 120 Hz, reduced motion with
no Play and no frame asked for, no wiring without spills); the script's words at the update the same bytes as the
built page's on all 316 pages; headless Chrome at 1,440 and 375 px with a fixed clock, reduced motion and an empty
river; a recording of Play on the Wharfe. **Not checked:** Safari, Firefox or a real phone; a screen reader by ear;
the live build.

## Rain at the nearest gauges on an English beach's page (14 December 2026)

Step 15 of [AMBITION-APP-2026-12](AMBITION-APP-2026-12.md): something on a beach's page that changes during the day.
Record and request sizing: [BEACH-GAUGES-2026-12](BEACH-GAUGES-2026-12.md). Code: `src/dipcast/beach_gauges.py`,
`water_tiles.gauges_tile`, the table `data/processed/beach_rain_gauges.v1.json` (`scripts/beach_rain_gauges.py`).

- **A tile, "Rain at the nearest gauge"** (**new**), after Rain and before Sewage overflows. It leads with a figure, as
  every tile does (**already decided**: "Every tile leads with a figure", 9 December): "4.2 mm", "In the 24 hours to
  20:45 on Mon 14 Dec, at the Marske gauge, 3 miles west. 0.6 mm in the last 3 hours." The sheet lists the one or two
  gauges within 10 km, each with its 3-hour and 24-hour totals and the time it last read, then the note and credit.
- **Beside the Rain tile, not inside it** (**new**). The Rain tile's figure is the modelled rain at the beach's square
  in the 2 days to midday (**already decided**: "The rain's window said one way", 12 December). The gauge figure is a
  measurement at a point, over another window, and moves every build. One tile, one figure.
- **The gauge's rain, not the beach's** (**already decided**, the rule "Tide times at the nearest gauge" and "Wave buoy
  readings on a beach's page" set for a gauge and a buoy): named, with its distance and compass point (`miles_said`),
  and the note says a shower can miss the gauge or the beach. No level, no colour, no verdict (**already decided**,
  "A beach's page as tiles"). "Safe" and "clean" are not used; a test refuses level words in the tile.
- **No reading is said as no reading** (**new**, from the brief's wording rule). A total needs readings for 90% of its
  15-minute slots, C1G's own cover rule. A gauge with gaps gets "readings missing, so no total"; one whose last reading
  is over 3 hours old at the build gets "no reading since 16:00 on Mon 14 Dec". With no gauge holding a full day, the
  last 3 hours lead, with "No full day of readings yet."; with no recent reading at all, the face is "No reading" and
  "That is not a reading of no rain", never "0 mm".
- **Nearest first, and the next only when the nearest has no full day** (**new**; reverses nothing). The face says so:
  "The nearer gauge has no full day." Unlike the wave buoy, where an old reading does not hand the beach to a further
  buoy, both gauges here are within the 10 km the C1G test used, and both are listed in the sheet.
- **Six hours, then gone** (**new**, the wave tile's pattern, **already decided** there): the tile's own script removes
  it 6 hours after the gauge's last reading, two builds, since a page can wait for its next build.
- **England only** (**new**): the EA's gauges. Welsh, Scottish and Irish beaches keep the Rain tile alone.
- **Credit** in the sheet, in Sources and in Terms' data credits: the EA's real-time data API (Beta), Open Government
  Licence v3.0, and the Hydrology API for the gauge names (**already decided**: credits in Sources, 11 December).

## Today's rain against usual on an English beach's page (14 December 2026)

Step 8 of [AMBITION-APP-2026-12](AMBITION-APP-2026-12.md). Built behind `DIPCAST_BEACH_RAIN_WORD`, off; nothing here
shows until Ethan switches it on. Record: [BEACH-RAIN-WORD-2026-12](BEACH-RAIN-WORD-2026-12.md). Code:
`src/dipcast/beach_rain_word.py`, `water_tiles.word_tile`.

- **A tile, "Rain against usual"** (**new**), after Rain and before "Rain at the nearest gauge". It leads with a word:
  "More rain than usual", "About the usual rain" or "Less rain than usual", then the gauge, its distance and "in the 3
  days to 6am today, against May to September here". A word leads where the figure would mislead (**already
  decided**: the river rain word, "More rain than usual here", and "Every tile leads with a figure", 9 December, which
  lets a word lead when it is the reading).
- **Its own tile, not a line in the gauge tile** (**new**). The gauge tile moves every build and counts to the last
  reading. The word is fixed at 06:00 and compares with the gauge's own past. Two windows in one tile would be read as
  one figure. Ethan may move it into the gauge tile instead; the record lists that choice.
- **No level, no colour, no chance** (**already decided**: C1's skill over the base rate was 2.9%, so the statement
  allowed an order word only). Its note gives the past shares over 500 for each word, says it is rain at one gauge and
  not a test of the water, and that no word on a day is not a sign of dry weather. "Safe" and "clean" are not used; a
  test refuses level words in the tile.
- **May to September, today only, gone at midnight** (**new**, from C1G's months and 06:00 window). Its script removes
  it at midnight UK time, as the word is that day's. No word outside those months; winter is step 9.
- **No word without full readings, and nothing in its place** (**new**). The gauge tile beside it already says when a
  gauge has no reading; a second "no reading" would repeat it.

## River level on the next days, built and switched off (15 December 2026)

RIVER-LEVEL-AHEAD ([record](RIVER-LEVEL-AHEAD-2026-12.md)) read once on 15 December 2026: a forecast of a gauge's
day-mean level beats "the river stays where it is" on days 1 to 3 and fails on day 4. Built behind
`DIPCAST_RIVER_LEVEL_AHEAD`, **off**. Nothing on a page changes until Ethan sets it.

- **Where (new).** Plan's River level cell, on a day after today, gets one more small line under the reading and its
  trend; the boat and board planner's River level row gets the same words after "a reading now, not a forecast". At
  river places whose gauge is one of the 44 the read scored, days 1 to 3 only. A lake, day 4 and later, and today show
  nothing new.
- **Today only, kept (already decided, "Conditions gives the river level", 4 December 2026).** The Conditions box's
  River level row stays today's reading alone. The forecast line is a separate thing beside it on later days, never a
  replacement for the reading, which keeps its "Measured" tag and its time.
- **Tagged as an estimate (already decided, "What kind of value").** The existing `estimate` value tag, no new colour
  or style. Never part of the pollution level, never a colour on the map.
- **Three wordings, for Ethan to pick (new).** The switch's value picks one: `a`, `b` or `c`. Any other value is off.
  The band words are the River level tile's (low, usual, high, very high for the gauge's EA usual range).
  - a: "Forecast for Friday: high for this gauge". Shortest; the band only, which is what condition 3 of the read tested.
  - b: "Forecast: likely higher than today, high for this gauge". Adds the direction. The read reported direction
    (right 90% to 92% of the time when the river moved by more than a tenth of its range) but did not set a bar on it.
  - c: "River level forecast: high for this gauge, from today's reading and the rain forecast; not a reading". Says
    where it comes from; the longest.
- **Never "safe".** A usual or low forecast level is not a statement about whether to swim. No wording says the water
  is fit, and a high band does not tell anyone to stay out: the flood alerts and "too high to swim" words keep their
  own rules.
- **The shadow log runs separately** (`DIPCAST_RIVER_LEVEL_AHEAD_SHADOW=1`): a table in the state database, nothing on
  a page. The page line, when set, reads the same rows, so it shows only on a day the log has run (the first build at
  or after 06:00 UTC).

## A lake from space on its place's page (15 December 2026, off until Ethan switches it on)

Steps 4 and 11 of the ambition plan, built as one feature. Rules, reads and results:
[LAKE-SATVIEW-2026-12](LAKE-SATVIEW-2026-12.md). Data: `build_site.attach_lake_satview`, `lake_satview` on a lake
spot. Words: `model.js`, `lakeSatviewSaid`. Markup: `app.js`, `condsHtml` and `mountSatview`. Switch:
`DIPCAST_LAKE_SATVIEW=1` (**new**), which Ethan adds to `site.yml` and sets.

- **Where: in today's Conditions, straight after the Landsat "Satellite reading." line** (**new**, beside an
  **already decided** place: "A dated satellite reading of a lake's surface", 15 December, put a lake's satellite line
  under the Conditions grid). That line is unchanged. The Lake shore and Cold water lines follow the picture. Not a
  tile: "Every tile leads with a figure" (9 December) asks for a figure, and a picture is not one; and the Research
  Lab tile ("The Research Lab on a place's page", 11 December) stays as it is.
- **The picture.** The newest clear Sentinel-2 true-colour image of the lake, at most 45 days old, cropped to the lake
  with a 150 m margin and at least 2 km a side, never taller than 280 px, its own shape (**new**). A long lake stands
  narrow and a small one square. Corner 12 px, as a guide's photos inside a tile (`.photos img`, **already decided**,
  "The app look", 8 December: no shadows, no gradients). Brightened by one factor for all three colours, so the hue is
  ESA's (**new**).
- **The caption**: "Satellite image, 16 November. Contains modified Copernicus Sentinel data 2026." The day and month
  without the weekday; the year only when it is not this year (**new**). The credit is Copernicus's own wording
  (**new**).
- **May to September, at 23 places, one line in bold above the caption** (**new**; the wording of the three states
  is the Lab's, **already decided** in "Algae from space, week by week, on Research Lab exhibit 9", 14 December):
  "From space this week: algae likely (image of 3 June).", "From space this week: no call (image of 3 June). The water
  was not green enough to say algae is likely. That does not mean there is none.", "From space this week: no clear
  image."
- **Reversing the Lab proposal's "positive only"** (14 December, "Proposal for Ethan, not built"). Why: the brief for
  this feature asks for "No clear image this week" on the page. Once the gap is said, saying nothing after a clear image
  below the line would itself read as "no algae". So all three states are said, and the no-call sentence says it does
  not mean there is none. Ethan can take this back to positive only by deleting the no-call and no-image branches of `lakeSatviewSaid`.
- **No algae line outside May to September** (**already decided** by the test's scope, LAKE-ALGAE-WEEKLY section 2,
  and the ambition plan, step 11): the call's meaning there is untested.
- **"How we know", folded** (**new** fold, in the form of "What turning alerts on sends", **already decided**): what the
  picture is and is not; in season, the 2018-19 test in words, 19 of the 25 calls at the Norfolk Broads, deep lakes
  barely tested, chlorophyll not toxins or the shore, official notices first.
- **Missing imagery is not a reading** (**already decided**, AGENTS.md and #964). No picture: nothing is shown and
  nothing is said about why. The only gap said is the week's, in season, as a gap.
- **No colour, level word, verdict, "safe" or "clean"** (**already decided** for every figure beside the level).
  "Algae likely" is in ink, not a level's colour.
- **Today only** (**already decided** for Conditions).
- **The picture loads only when it comes within 300 px of the screen** (**new**): on a phone it sits about 1,900 px
  down, and Chrome's own lazy loading fetched it with the page. Its width and height are in the markup, so nothing
  moves when it arrives (CLS 0).

**Checked:** headless Chrome at 375 × 812 and 1,440 × 900, with a fixed clock, on a copy of the live data of 15
December with this branch's `model.js`, `app.js` and `preview.css` and the real read of that day (Windermere,
Waterhead); and on the same copy moved back to 19 July with the real read of 19 July (Rydal Water, "algae likely"; the
page's other figures are December's). The fold opens; no script errors in the browser pane. Node tests
(`site_lake_satview.test.cjs`) and the build's (`test_lake_satview.py`). Phone Lighthouse: LCP equal to main (results
in the record). **Not checked:** a full build with the switch on, Safari, an iPhone by eye, a screen reader.

## Today's rain against usual on an English beach's page, October to April (15 December 2026)

Step 9 of [AMBITION-APP-2026-12](AMBITION-APP-2026-12.md). Built behind `DIPCAST_BEACH_WINTER_WORD`, off; nothing here
shows until Ethan switches it on. Record: [BEACH-WINTER-STATEMENT-2026-12](BEACH-WINTER-STATEMENT-2026-12.md), read
once on 15 December 2026, both conditions passed. Code: `src/dipcast/beach_winter_word.py`,
`water_tiles.winter_word_tile`. Screenshots at 375 px: [face](beach-winter/word-december.jpg),
[sheet](beach-winter/word-december-sheet.jpg).

- **The summer word's tile, name and place** (**already decided**: "Today's rain against usual on an English beach's
  page", 14 December): "Rain against usual", after Rain and before "Rain at the nearest gauge", leading with "More
  rain than usual", "About the usual rain" or "Less rain than usual". That entry said "winter is step 9"; this is it.
  The two words never show together: the summer one is May to September, this one October to April, and a test holds
  the months apart. A swimmer meets one tile name all year.
- **Its figure is the Rain tile's own** (**new**). The summer word rests on a gauge; the winter test used the rain at
  the beach's grid square, which the Rain tile already shows. So the face says "In the 2 days to midday today,
  against October to April here.", and the sheet gives that figure, the square's two cut-points in mm and where each
  comes from (**already decided**, the window's words: "The rain's window said one way", 12 December).
- **Its own tile, not a second line in the Rain tile** (**new**; the alternative is Ethan's to choose). A tile is a
  name, one figure and one line (**already decided**: "Every tile leads with a figure", 9 December); a word under the
  Rain tile's figure would be a second line. Moving it into the Rain tile is a small change if Ethan prefers fewer
  tiles.
- **No level, no colour, no chance** (**already decided**: the summer word, the river rain word's "This is not a
  level", 25 November). The read found "about" and "less" days read alike, so the word is an order only. Its note
  gives the past shares over 500 (25 in 100 after more rain than usual, 3 in 100 after usual or less), as the summer
  note does, says most of those samples were investigations, and that it is rain, not a test of the water. "Safe" and
  "clean" are not used; a test refuses level words in the tile.
- **Today only, gone at midnight** (**already decided**, the summer word's script). The test was on the rain before
  each sample; the build holds today's figure only.
- **No word without the beach's own square, and nothing in its place** (**new**). Where the Rain tile took a
  neighbouring square's rain ("4 km away"), the cut-points would be another square's, so there is no word. The Rain
  tile already says where its figure is from.
- **Coast and estuary waters, England only** (**new**, from the test's population: sea-water points, two of the ten
  were estuaries, all English). Welsh, Scottish and Irish beaches keep the Rain tile alone.
- **Reverses nothing.**

**Checked:** the tile's tests, and the live Cullercoats page of 15 December with the tile added and the site's
stylesheet, at 375 px, face and sheet. **Not checked:** a full local build with the switch on, and the live site,
which has it off.

## Switches in switches.toml, not only site.yml (15 December 2026)

Ethan asked how the features built and switched off could be turned on. Of 18 switches waiting, 16 needed a line in
`.github/workflows/site.yml` before a repository variable could reach the build, and a session's token cannot push
workflow files, so each waited on Ethan editing YAML by hand.

- **New:** the build reads `switches.toml` at the repository root (`src/dipcast/__init__.py`, on the first import of
  any dipcast module, before `config`). A line with a value turns a switch on; `""` is off. Every switch in it is off
  as committed. Each line has a note: its record, its evidence, and anything that must happen first (a Worker deploy,
  a release file, a wording choice).
- **New:** a repository variable set to anything non-empty wins over the file, so `gh variable set NAME --body 0`
  forces a switch off with no PR. `site.yml` passes an unset variable as `""`, which counts as unset. The 20 variables
  `site.yml` already passes behave as before.
- **New:** the build health carries `switches_file` with the switches the file turned on in that build.
- **New:** tests never read the file (`tests/conftest.py` sets `DIPCAST_SWITCHES=off`). `tests/test_switches.py` checks
  every name in the file is one the code reads, so a misspelt name fails CI instead of silently staying off.
- **Already decided, unchanged:** turning a switch on is Ethan's decision. A session changes a value only on his yes,
  in its own PR. The earlier entries that say "Ethan adds the line to `site.yml` and sets the variable" still work; the
  file is the second way, and the one a session can do for him.
- **Reverses nothing.**

**Switched on, 15 December 2026** (Ethan: "All ready ones"), in `switches.toml`: live spill status, the winter beach
rain word, river level days 1-3 in wording a ("Forecast for Friday: high for this gauge"), sea temperature days 1-2,
the dated Landsat reading and the lake from space, and four shadow logs (lake satellite, river level, ML v2-live,
algae weather), which log from 1 May 2027 or, for river level, from now. Each feature's own entry above describes
what a swimmer sees. Still off: own-record (its PR #965 is reworked to the file separately), waves (the Mac job's
waves step first), regional routing (the 26 Dec read), the gauge rain word (wording and the 11 Jan read), the three
Worker features (a Worker deploy first) and the winter river days (development evidence only).

## The own-record switch on the method page (14 December 2026)

Ethan switched C1 on for Severn Trent, Southern and Yorkshire on 14 December 2026 (`docs/OWN-RECORD-2026-12-switch.md`,
the switch-on PR). Words only, on the method page.

- **The method page** (**new**, using the pattern **already decided** for the live-status switch above and the winter
  river line: `build_site.with_live_status`, `with_river_winter`). The sentence "For United Utilities' overflows the
  forecast is also moved towards each one's own record." is now built from the switch (`build_site.with_own_record`,
  marker `OWN_RECORD`). With the variable unset, the page reads exactly as before. With it set, the sentence names
  United Utilities and the companies covered, says what their record is (January to August 2026 spills, against the
  company's other overflows on the same rain) and says the two tests found it closer to what the overflows did. So the
  page never says more than the build does, and deleting the variable takes the words back too. No level word, no
  "safe", no figure.
- **Nothing else changes** (**not changed**): the place pages, the five days and the alerts read the chance, not how
  it was made. The model stamp says the rest (`;own=c1-v1:...`).

## DAERA's daily prediction and confirmed blue-green algae on Northern Irish water pages (15 December 2026)

Two lines join a Northern Irish water's card and page (`northern_ireland.attach_extras`, `card_lines`), from DAERA's
open-data organisation, which the build already reads for the list. Audit: `docs/NORTHERN-IRELAND-AUDIT-2026-12.md`.

- **DAERA's prediction** (**new**, built switched off: `DIPCAST_NI_PREDICTIONS`, off until DAERA confirms the
  layer's reuse terms, Ethan 15 Dec 2026; following the official-prediction pattern **already decided** for England's and
  Wales's STP risk predictions): at the six waters in DAERA's predictive model, "DAERA's pollution prediction for
  today, 4 Jul 2027: <DAERA's text>." with a link to DAERA's dashboard. DAERA's words, never a SwimSignal level or
  colour. Shown only when the prediction is dated today; out of season the layer says "No Prediction Currently
  Available", which shows nothing. DAERA's in-season wording has not been seen (the layer was created 27 Aug 2026), so
  the text is shown as given and the 2027 season's first predictions should be read before anyone styles them.
- **Confirmed blue-green algae** (**new**; consistent with the rule **already decided** in AGENTS.md that missing
  data is not a negative observation): when NIEA confirmed a bloom within 1 km of the sampling point in the last
  365 days, one dated line names the place and distance, says blooms come and go and many are never reported, gives
  the Public Health Agency's advice (do not swim where there is a bloom, avoid contact), and links the confirmed
  locations map and the advice. No line where nothing was confirmed: never "no algae".

## Your places first: a morning briefing (15 December 2026)

Ethan, 15 December 2026, in his plan for the product ("SwimSignal: where I would take it next", items 6.1 and 9): a
regular swimmer should "open the app, see their own locations, understand what's changed and close it again within 15
seconds", with clear labels where a forecast is unavailable or unvalidated in winter, and the source observation time
shown apart from SwimSignal's update time. **New.** It turns round one part of the redesign's home page: with places
saved, the page no longer opens on "Where do you swim?". The earlier app's "Today: the home page" (11 November 2026)
had opened on the saved spots in the same way; the redesign had not carried it.

**When.** The home page, with at least one saved place, today's view, and no search or area (`briefShown` in
`app.js`). A day picked on the strip, a search being typed, an area, Map, Plan and Saved are as before. A first visit
with nothing saved is as before.

**Order.** The title "Your places today", then one line: the date, "SwimSignal updated 07:30, 30 min ago", and "Each
reading below has its own time." Then a card for each saved place, in the order saved, up to six, with a link to Saved
for the rest. Then the one "forecast, not a water test" line, and the RNLI's cold-water line once (not on each card)
when any card's water is under 15 °C. Then "Find another place" (the old opening as an h2: its lede, the search, Places
near me), the day strip and the areas. The "Your places" rows are not drawn under the cards on today's view, since they
would repeat them; on another day picked they come back.

**A card** (`model.js`, `briefing`), every part from what the place's page already says:
- The name and its water and area. Official advice or a notice first, as everywhere.
- The answer's headline and its first reason (`answer`), so the card and the place's page cannot disagree. Live status
  unknown leads, as on the page.
- Today, tomorrow and the day after, each with its short level word and mark (`dayTabs`). Not at a place with no daily
  forecast.
- Up to four readings, each a figure, one sentence and its own time: **Overflows upstream** ("None spilling" only when every
  monitor upstream reports; "No spills indicated by reporting monitors" when only some do; N spilling; or "Live status
  unavailable" when none do; then the count, "7 of 10 monitors reporting", and how many could be spilling unseen. Ethan's
  review, 15 December 2026: a swimmer who glances at the headline must not read "None spilling" under partial coverage; spills that ended in the last 48 hours; "Feeds updated 07:17", the
  companies' own times, a range where they differ by over 15 minutes, else the build's poll time); **River level**
  (the page's words and its rising or falling, "Reading 07:15"; a stale gauge says "No current reading" with its last
  time); **Water** (the page's own estimate and its sentence; an estimate is labelled "Estimate, not a reading");
  **Rain** (the 2 days to midday, "Rain forecast issued 06:24").
- What changed since an earlier day (below).
- What it cannot say, in view and never folded: "No E. coli estimate in December: it is tested only for May to
  September ... so it does not set this level" on any day out of season at a place with a daily forecast; "No daily
  sewage spill forecast here" at a place with none; "Forecast unavailable here in this update" where the forecast failed.
  No percentage is shown (20 October 2026 rule kept).

**What changed since an earlier day** (`briefNote`, `briefSince`). The comparison is with this browser's own note, not
with yesterday's forecast in general: the published `since-last.json` holds only the previous issue, about 30 minutes
earlier, and no file holds yesterday's. So each saved place keeps at most two notes under `dipcast.morning`: today's
(replaced at each look) and the latest from an earlier day, which today is compared with. Its heading says when that
was ("Since you looked yesterday at 07:40", "on Saturday at ..."), so a three-day gap is never called yesterday.
Compared: today's level in the forecast seen then and now, the overflows reported spilling (only where both counts are
known), the river level at the same gauge (0.05 m or more), the water estimate (1 °C or more), the rating, and the
official notice (one gone is "not an all-clear"). With nothing changed it names what was compared. A first look says
"Nothing to compare with yet. From tomorrow this card says what changed since today." It never says why a level moved.
The notes are read once when the page opens, so the lines stay for the visit. Removing a place removes its notes.
The privacy notice says what is kept.

**Not done:** a randomised comparison against the old home page (Ethan's proposed test: repeat visits without more
misunderstanding) needs a way to assign and count visitors that the page view counter does not have. The live
`since-last.json` comparison and the `since.js` "since you last looked" lines on Saved are unchanged.

**Checked:** headless Chromium on the smoke fixture (the forecast of 5 November 2026, three places: a raised river, a
low river with partial live status, an isolated lake), at 390 x 844 and 1,440 x 900: a first look, and a second look
with the kept notes moved back a day and edited by hand (Henley's level, overflow count, gauge and water) to show the
changed state. The node tests (`tests/site_morning_brief.test.cjs`) and `tests/browser_smoke.mjs`. **Not checked:** a
December forecast (no December fixture is in the repository, so the screenshots say November), Safari, a screen reader,
the built site.

## Scottish Water's overflow monitors near each Scottish bathing water (15 December 2026)

Ethan, 15 December 2026: "Build nearby-overflow coverage for 80 beaches: Yes", "Attribute Scottish Water prominently:
Yes", and keep displaying reported overflow activity apart from publishing predictions, preserving Scottish Water's
note that monitors indicate potential events without confirming them (`src/dipcast/scotland_spills.py`).

- **New:** each Scottish row on the coverage page, and each Scottish water's page, gets one line on the Scottish Water
  monitors near or upstream of the water and how many indicated an overflow in the 48 hours to the stored snapshot.
  The water's page shows it as a "Sewage overflows" tile (count in ink, "1 of 2"), and the prose page as its own
  section, as the English coast does. On the 4 October 2026 snapshot, 75 of the 90 Scottish waters have at least one
  monitor under the rule.
- **Already decided, followed:** England's rule and look ("Sewage overflows near each English beach", 22 November
  2026): within 2 km in a straight line, or upstream on a river that reaches within 2 km, up to 30 km along it. Plain
  text, no colour, no level. A monitor not reporting live is counted as able to have overflowed unseen.
- **New, Scotland only:** the words are Scottish Water's, not England's. A monitor "indicated an overflow"; nothing
  "spilled" or "discharged" (a test refuses those words in the line). The note quotes Scottish Water: monitors "do not
  confirm overflow events, they only indicate them".
- **New, Scotland only:** the point is SEPA's map point for the water (SEPA's layer has no sampling point), and the
  note says so. Outfalls into the sea and emergency overflows count, by distance alone: the forecast leaves them out
  because it cannot route them down a river, but at a beach they are often the nearest.
- **New, Scotland only:** the window ends at the snapshot's own fetch time, not the build's, since the API is asked
  about every 3 hours. A snapshot more than 6 hours old, or none, prints "Scottish Water's overflow monitors could not
  be read for this update ... That does not mean none overflowed" on every row, never nothing (the five-nation
  sewage floor: missing sewage data never reads as lower risk).
- **New:** Scottish Water's credit ("Overflow monitoring: Scottish Water", with a link to its overflow event data page
  and "provided under an open licence for reuse") sits under the line's note, under the Scottish list, and in the
  water page's Sources whenever the tile is on the page.
- **Not changed:** no Scottish beach gets a SwimSignal forecast, chance or level. Only with `DIPCAST_SCOTTISH_WATER=1`
  (the snapshot's poller); off, nothing is attached and every Scottish row is as before. The English TESTED paragraph
  is not shown: those tests were on English beaches.
- **Changed after Ethan's review, 15 December 2026 (new):** no headline says "none" without qualifying it. A quiet result reads "No overflows indicated by reporting monitors in the 48 hours to ..." followed by "7 of 10 monitors reporting". The tile's face is "None indicated" with "By reporting monitors ..." and the same count. When no monitor near the water is reporting, the line starts "Overflows unavailable" and the tile's face reads "Unavailable". A line that names overflows ends with the count too.
- **Reversing the English coastal line's words (22 November 2026 entry), Ethan, 15 December 2026:** "standardise the English beach overflow wording across all nations". England now reads the same way, in its own verb: "No spills reported by reporting monitors in the 48 hours to ... 7 of 10 monitors reporting, near or upstream of the sampling point"; "3 of 7 sewage overflows near or upstream of the sampling point reported a spill ... 5 of 7 monitors reporting"; "Spills unavailable: ..." when none reports. The tile's face is "None reported" or "Unavailable" with the count. Why: "none of 5 reported a spill" read as all clear to a swimmer who only glances at the headline, even when some monitors were not reporting. The rule, the note and the TESTED paragraph are unchanged. Only England and Scotland show overflow lines; Wales, Northern Ireland and the Republic have none yet, and any they get uses `coastal_spills.coverage` and the same pattern.
- **Reverses nothing.**

## The satellite algae line on a lake's page: a lake-level fact, not a weekly call (15 December 2026)

Ethan, 15 December 2026, after ProjectGalileo's satellite results (skill between lakes, none within a lake). Record:
[LAKE-SATVIEW-2026-12](LAKE-SATVIEW-2026-12.md), amendment 2. Words: `model.js`, `lakeSatviewSaid`. Markup:
`app.js`, `condsHtml`.

- **Reversing "May to September, at 23 places, one line in bold above the caption"** (15 December, "A lake from space
  on its place's page"). The weekly "From space this week: algae likely / no call / no clear image" line is gone from
  the page. Why: it is a claim about this week at this lake, and that has not been shown to work.
- **New: "This lake often appears green in satellite imagery."** in bold, then "This can be associated with algae, but
  satellite images cannot confirm harmful blooms or toxin levels." then "Latest clear satellite image: 9 December.",
  in one paragraph above the picture's caption, all year, only at lakes in `lake_often_green.v1.json` (today one:
  Frensham Great Pond). Ethan's wording, without the satellite emoji: the site uses no emoji (its icons are SVG and
  text glyphs, "Text glyphs as icons").
- **New: three kinds of algae evidence, kept apart.** Past satellite images: "Often appears green in satellite
  imagery". A recent change at one lake, once validated: "Greener than usual for this lake" (no code; off). An
  official report: "Confirmed blue-green algae", with date and source (Northern Ireland's line, unchanged).
- **Already decided, kept:** missing imagery is not a reading. No date leaves the date sentence out; nothing says "no
  clear image" or "no algae". No colour, level word or verdict.
- **Checked:** headless Chromium at 375 and 1,440 px on the smoke fixture with an often-green block added
  ([375 px](lake-satview/often-green-375.png), [1,440 px](lake-satview/often-green-1440.png)). The line is in the
  muted meta size of the Cold water and Lake shore lines, its first sentence in ink. **Not checked:** a build with
  real imagery, Safari, a screen reader.

## Plan a swim: a steady search box, beaches and sea, honest area counts (17 December 2026)

Ethan, 17 December 2026: "Text box in plan a swim is weird goes big and small", "Which waters can't select beach or
sea", and Plan a swim "doesn't work at all really". Code: `preview/app.js` (`planResultsHtml`, `planSeaHtml`),
`preview/model.js` (`seaNear`), `preview/preview.css`, `plan.js` (`PLAN_KINDS`, `planAreas`),
`water_pages.index`. Tests: `tests/site_preview_plan_sea.test.cjs`, `tests/browser_smoke.mjs` (plan-typing, plan-sea),
`tests/test_water_pages.py`.

- **Fixed: the field no longer changes width as you type.** From 620 px the form is a two-column grid, and the towns
  that match (`#offers`) took the second column, so the field went from 630 to 133 px wide as a name was typed. The
  field and "Start from where I am" now share the first row and the list has a row of its own under them. An empty
  list takes no grid gap. **New: "How far" and "Which waters" are in the body size, 17 px.** At 15 px Safari on an iPhone zooms
  the page in when one is tapped and leaves it zoomed, a likely second cause of "goes big and small" (not checked on an
  iPhone).
- **New: "Beaches" among Which waters (the shorter word fits a 375 px phone), and beaches after the places with All waters.** SwimSignal forecasts rivers
  and lakes only, so a plan from a seaside town (Bude, St Ives, Newquay) found nothing. Beaches are the official
  bathing waters on the coast or an estuary within the plan's distance, nearest first, from `water/index.json`, which
  now gives each placed water its kind (`INDEX_KINDS`) and a 1 where the RNLI lists a lifeguard unit within 0.5 km
  (`lifeguards.pick`, as the water's own page). **Already decided, kept:** a water SwimSignal does not forecast has no
  level and no level's colour ("Bathing waters outside the forecast"); each links its own page. "RNLI lifeguards in
  season" carries the RNLI's licence words, as on a beach's page. A file of the older five-field rows gives no
  beaches rather than a guess from a name. Rivers, Lakes and Designated bathing waters show no beaches.
- **Reversing "the area's own counts" on the suggested areas.** "South West, 8 of 17 at low risk" opened a plan of
  10 places, because the area is 63 miles across and the ring stops at 50; "Lancashire, 1 of 3" opened one of 6. A
  suggestion now counts the plan it opens: every place of the kind within its ring, whatever its area. An area whose
  ring holds none at low risk is not suggested.
- **Checked:** headless Chromium at 375 and 1,440 px, with the smoke fixture and with a fixture of all 142 listed
  places, the real place and postcode lists and England's 426 coastal bathing waters (levels made up):
  [phone, beaches from Bude](plan-sea/beaches-375.png), [desktop, typing](plan-sea/typing-1440.png). **Not checked:**
  an iPhone, a build with today's data.

## Pubs, ice cream, baths, parks and nature near a place (17 December 2026)

Ethan, 17 December 2026, asked for ice cream shops, parking, pubs, bath houses, dog rules, local wildlife, parks and
national parks, beach flags and lifeguarded beaches, "all in one PR". Code: `scripts/make_amenities.py` (`VENUES`),
`amenities.py` (`AFTER`), `scripts/make_designations.py`, `designations.py`, `water_tiles.py` (`after_tile`,
`outdoors_tile`), `preview/app.js` (`afterHtml`, `outdoorsHtml`). Tests: `tests/test_amenities.py`,
`tests/test_designations.py`, `tests/site_preview_after_outdoors.test.cjs`.

- **New: "After a swim".** Named pubs, ice cream sellers and baths or saunas within 1 km, up to three of each,
  nearest first, from OpenStreetMap (ODbL), in the same file and the same run as the toilets and car parks. The face
  leads with the nearest of the three and names the others' distances. A pub mapped access=customers is kept (a pub is
  for its customers); private or no is not. One with no name is left out: a list cannot point to it.
- **New: "Parks, access and nature".** The national park or National Landscape (formerly AONB) a place is in, open
  access land within 500 m (the CRoW layer: open country, common land, dedicated land; not the coast path's spreading
  room) and Sites of Special Scientific Interest, National Nature Reserves and Local Nature Reserves within 1 km, from
  Natural England (OGL v3.0). England only. The caveat says protected sites have their own rules on access, dogs, fires
  and boats, and that access land gives no right to swim, launch or park.
- **Already decided, kept:** a gap on the map is no tile, never "none here" or "not in a national park"
  ("Toilets and car parks from OpenStreetMap"). Parking stays the existing "Toilets and parking" tile. Lifeguarded
  beaches are the RNLI line on Plan a swim and a beach's page ("Plan a swim: a steady search box ...").
- **Not built: dog rules and beach flags.** Dog bans on beaches are set council by council in Public Spaces
  Protection Orders, with no national dataset; lifeguard flags are set on the beach each day and no feed is published.
  **Not built: wildlife records** from the NBN Atlas: its records carry mixed licences, and CC BY-NC ones may not be
  used by a service that charges.
## Your outing: the spot picked is always on offer, and backups near it (17 December 2026)

Ethan, 17 December 2026, "it still doesnt work", with two pictures of the outing box on Plan a swim: Ham and Kingston
was the outing's spot, but the Spot box read "Choose a spot", and the Backup box offered only his two saved spots in
Cumbria, each "different catchment". The box offered saved spots and the plan's own list, nothing else. A plan for
beaches (Which waters, kept in the browser from an earlier plan) or one with no start has no rivers in its list, so a
river spot had no backups near it and was missing from its own box. Code: `outing.js` (`outingOptions`, `outingNear`).
Tests: `tests/site_outing.test.cjs`, `tests/browser_smoke.mjs` ("outing-chosen", which fails on the old code).

- **The spot picked is always on offer**, under "Chosen for this outing" when neither saved nor in the plan.
- **"Nearby"**: after the saved spots and the plan's own, up to 8 listed spots of any kind within 40 km of the outing's
  spot (or of the plan's start, before a spot is picked), nearest first, each offered once.
- **Unchanged: a finish is a listed river spot downstream** (stretches.py). No listed spot is on the Thames below Ham and
  Kingston, so "no finish to pick" is right there.

## Plan a swim: one search, a best bet and a plan B (17 December 2026)

What was wrong. The search found towns and postcodes only, so "River Lune" or "Devil's Bridge" found nothing. The
outing was kept apart from the search: a new start left the old spot in place (Ham and Kingston, 165 miles from
Devil's Bridge), and "Nearby" backups were measured from that old spot. A "Beaches" filter kept from an earlier visit
hid every river. Five dropdowns sat in a row before any answer.

What the page does now.

- **One search.** The box takes a town, a postcode, a river or a place. Offers come in groups: rivers (plan.js
  `planRivers`, matched by name, placed at the middle of the river's listed places), places to swim (`planPlaces`,
  every word typed, apostrophes ignored), then towns and postcodes as before.
- **Every pick starts a fresh plan.** The outing's spot, backup, finish, time, meeting point, shared stamp, river and
  the kind filter are cleared (`PLAN_FRESH`). The day, the distance and the activity stay.
- **An answer, not only a list.** `planAnswer` gives a best bet (the place picked; else the first the plan lists on the
  river searched; else the first it lists), a plan B and up to five others. Plan B is the best-ranked other place,
  preferring one in another catchment, because one spill can reach two places in the same catchment. A place with no
  catchment known is never said to be apart. Each other row has "Make plan B".
- **The kayak finish sits inside the best bet** when the activity is kayak or paddleboard, from `outingFinishes`.
  Where no listed place is traced downstream, the card says so.
- **"Keep this plan"** writes spot, backup and finish into the plan. Only then does the outing tile (calendar, link,
  alerts) open under the answer. "See on the map" opens the map at the best bet.
- **Dropped.** "Which waters" is gone as a control. A kind kept in an old link shows as a chip with "Show all waters".

The full list within reach stays under the answer, as before.

### Never a suggestion under official advice (19 December 2026)

Ethan's review of #1051 found Ullswater, Glenridding, set under advice against bathing, offered as plan B with a green
"Low risk" and no warning. `planAnswer` sorted plan B by group and catchment only; `planSpots` puts advised places last
in their group but still in it. Now (**new**, plan.js `planAnswer`): a place under official advice restricting
swimming (`planAdvised`) is never the best bet, plan B or one of "Also within reach". Those within reach are listed
after them under "Under official advice", nearest first, each with its advice in the brief form and "Follow it first."
A place the visitor picked, or kept as spot or plan B, stays, and its card now shows its advice or notice
(`betAdvice`). With every place within reach under advice the answer says "No place to suggest" and lists them. A
notice that does not restrict swimming does not exclude a place; the card shows it to read first. The lists of places
below the answer are unchanged.

## Measured river change on the spot page (18 December 2026)

**New placement.** The River level cell in the main spot page’s Conditions section shows the measured change and its two UK times directly below the gauge. The different-watercourse qualification moves into view beside the station. Both use the existing caption style.

**Already decided.** “Conditions for your outing” (2 November) supplies the wording and actual observation window. “Conditions gives the river level” (4 December) keeps the measurement separate from pollution and future predictions. Show the change only for a confirmed same-river gauge with a current reading and a trend ending within six hours, as in the river warning freshness rule. Leave it out on lakes and where the observations are missing.

**New freshness labels.** Keep the observation clock in UK time and put the elapsed time beside it using the same minute refresh as water temperature. After 24 hours show the last reading’s date and time in place of the value. With an invalid, missing or future timestamp say the reading time is unavailable. Remove the measured change on the first minute check after its six-hour limit, even if an edit keeps the page open.

**Live template parity.** The main site uses the redesign in `site/preview/`. Its Conditions row follows the same timing and same-river rules as classic. Keep absolute UK times in pre-rendered pages and add elapsed time only in the browser. Refresh just this row each minute and on returning to the page.

## The next look, the site's look since 20 December 2026

Ethan's brief of 19 December asked for a ground-up redesign of Home, Plan, Map and Saved, with a ChatGPT mockup of the
four screens as the direction. It is built beside the current look, never in place of it: `?ui=next` on any redesign
page keeps it on in this browser (localStorage `dipcast.ui`), `?ui=current` turns it off. The prerender and every
visitor without the flag get the current look, unchanged. The code is the "next look" section of `preview/app.js`,
`preview/next.css` (loaded only with the flag) and two small additions to `preview/map.js` (`layers`, `size`). Nothing
merges until Ethan has seen the screenshots in `docs/redesign-next-2026-12/` and used the prototype.

Each item is marked **new**, **already decided** (with where) or **reversing** (with what and why).

### Navigation

- **Four tabs on a phone: Home, Plan, Map, Saved** (**reversing** "More is gone; About takes its place", 8 December,
  which made the bar Today, Map, Plan, Saved and About). Why: the brief asks for four tabs in the mockup's order, and
  About is not a task. About moves to the header's right on every width. "Today" becomes "Home" because the page is
  no longer one day's list. The selected tab has its icon on a soft teal shape and bold teal text, so it does not
  rely on colour alone. Saved shows its count.
- **Desktop keeps one header** with Home, Plan, Map and Saved from 960 px (**already decided**, "The app look",
  8 December: one header for every page).
- **URLs unchanged** (**already decided**): `?view=map|plan|saved`, a place's `?spot=`, Plan's hash and shared lists
  work in both looks. Back and forward redraw the same way.

### Home: find somewhere to swim

- **"Where do you swim?" and the search first, then your places** (**reversing** part of "Your places first: a
  morning briefing", 15 December, where a page with saved places opened on "Your places today" instead of the
  search). Why: the brief puts search above everything; "Your places" still starts about 300 px down a 375 x 812
  screen, so the first place's photo is seen without scrolling. Kept from 15 December: the first place's five days and "Since you
  looked" line. The briefing's readings, each with its own time, move into a sheet, "Today's readings for your
  places", one tap away.
- **The day strip leaves Home** (**new**). Each saved place shows its own five days instead, and Plan and Map keep a
  day control. A day picked on an old link (`?day=`) still works.
- **Nearby, Plan and Map shortcuts, areas as photos** (**new**). The tally line stays at the foot (**already
  decided**, 25 November five reversals: the tally line is kept on home).
- **Search results are rows**: photo, name, area, the level chip with "risk" (**already decided**, "Every tile leads
  with a figure", 9 December, and the rule that a level always carries "risk").

### Plan

- **Where, when and how far at the top; the answer under it** (**already decided**, "Plan a swim: one search, a best
  bet and a plan B", 17 December). The next look only changes the form: five day boxes, each with a bar for the share
  of places within reach at low risk that day; distance as one menu; activity behind Filters.
- **The first suggestion as a photo card** with its level, distance, date, one reason and "View conditions" (**new**
  layout, same `planAnswer`). Its label says what it was ranked on (see the refinement below). Plan B and the others keep "Plan B" buttons. Every place within reach sits in a closed fold under the
  answer, so nothing from the current Plan is gone.
- **An official notice shows on the card itself**, never behind a fold.

### Map

- **The map fills the screen** between header and tab bar, with search, Layers and Filter floating over it, the day
  chips under them, and a bottom card (**new**). Tapping a place raises the card; the grab handle expands it with the
  photo, the reason, five days and Save. Closing it keeps the map where it was.
- **Natural map colours in the next look** (**reversing** "A grey map, then blue water", 2 October). Why: the brief
  asks for a premium topographic map, and the greyscale filter flattened the fells and water a swimmer reads. Same tile
  provider and licence; the filter is simply not applied under `html.nx`. The OpenStreetMap credit moves to the top on
  phones so the card never covers it.
- **Layers in a sheet**: swimming places (always), overflows and bathing waters, both off until turned on (see the
  refinement below). The key and "What the map leaves out" are in the same sheet (**already decided**: the key is not
  lost, it is one tap away).
- **Filter by level** hides places only from the map, and says so (**new**).
- **The map never moves to your location on its own** (**already decided**, 17 November).

### Saved

- **A board: five weekday columns, a card per place with five cells** (**new**). Cells use the short level words
  (Low, Moderate, High, Very high) on the level tint; the column head says "Sewage pollution risk". A day with no
  forecast is its own hatched "No data" cell, never blank and never a colour. A place with no daily level has one cell
  across the row in its own words, because five cells would read as five days.
- **Official notices sit inside the place's card**, red-edged for advice against bathing, amber for a notice
  (**already decided**: an official notice is never folded away, 15 December briefing and eatoday.js).
- **Management off the main screen** (**new**): Alerts, Swim journal and Low-risk windows are rows that open sheets;
  sharing the list, new, rename, delete, move and open-from-link are in the ··· sheet. Compare places is
  a button that opens the comparison as a sheet. None of these lost a feature.
- **An empty state with a purpose** (**new**): a ghost board, one line on what Saved is for, Find a place, and three
  places at low risk today from different areas with a Save button each.

### Look

- **Figtree, ink, deep teal, white cards on a pale page** (**already decided**, "The app look", 8 December). Next
  look tokens: page `#f4f6f5`, teal `#0b6e78`, radii 12, 16 and 24.
- **Level chips and cells are tinted, not filled** (**new**). Measured text contrast on every visible text element of
  Home, Plan and Saved at 375 px: all pass WCAG AA.
- **Shadows only where something floats over the map or rises as a sheet** (**already decided** taste: no decorative
  shadows or gradients). The hatched "No data" cell is a pattern, not a gradient.
- **Touch targets**: the map's day chips are 40 px tall and the other controls at least 44 px. Smaller ones are
  text links inside a sentence or a place's name beside its own larger button.

### What is not changed

The forecast, its words, the order places are ranked, issue times, stale and missing states, the evidence a place's
page shows and every scientific setting. The place page itself keeps its current layout under the new header and tab
bar.

### Refinement after Ethan's review (19 December 2026)

Ethan reviewed #1051 the same day: Home 8/10, Plan 7/10, Map 6/10, Saved 9/10. He approved the direction (four tabs,
search-first Home, natural map colours, Saved's aligned days) and found three faults. All still behind `?ui=next`.

- **Official advice is never suggested** (**new**, fixes a fault). He set advice against bathing at Ullswater and Plan
  still offered it as plan B with a green "Low risk" and no warning: `planAnswer` sorts plan B by level and catchment
  only. The next look now leaves every place under advice restricting swimming (`planAdvised`) out of the first
  suggestion, plan B and "Also within reach", and lists them apart under "Under official advice", each with its
  advice. A place you chose (the plan's spot, or a plan B you kept) stays, with the advice on its card. Plan B's row now
  carries its notice in any case. The current look has the same `planAnswer`; it is not changed here.
- **The day planned goes with you** (**new**, fixes a fault). Plan for Sunday, open Map, and the map showed today. The
  tab bar's Plan and Map links and Plan's Map button now carry the day (`nxDay`), and a place's page keeps its own
  `?day=` as before.
- **"Expected to spill" beside "Low risk" says why** (**new**). The level comes from the sewage spill risk, a 0 to 100
  score after travel time, die-off and dilution (model.js `dayRows`). At Rydal Water on 19 December the one overflow
  upstream was expected to spill (0.8 expected) but its weight there is 1.8% and the water passes through the lake, so
  the score was 2 of 100, under the low cut. The reason line now ends "but little of it is modelled to reach here after
  travel, die-off and dilution: sewage spill risk 2 of 100." Only where the level is low and the first reason is an
  expected spill; the calculation is unchanged.
- **"Best bet" is gone** (**new**). The label is what `planSpots` ranked on: "Nearest at low risk", "Nearest with no
  monitored overflow upstream", or "Lowest forecast risk within reach", with "on the River X" for a river search, and
  "Your choice" for a place picked.
- **Map: swimming places only, grouped when zoomed out** (**reversing** the first pass's "overflows and bathing
  waters on by default, as now", which kept the current map's layers). Why: Ethan rated the map 6/10 as "still
  visually overwhelming at national zoom" and asked for swimming places by default with the monitoring layers
  optional. Below zoom 10, places within 46 px are one numbered circle with no level colour (map.js `placeDots`,
  only when the page turns `cluster` on); a tap, Enter or Space zooms to its places. The place picked is always its own
  dot. River gauges and rain are no longer listed as layers "not on the map yet": a control for something that does not
  exist did not earn its place.
- **The picked place's card** always has its photo, its level on the day shown, any official advice in full and its
  five days; opening it further adds the reason and a taller photo (**new**).
- **Five day chips that fit**: a grid of five equal 44 px chips, "Today" then "Sun 20" (**new**).
- **Plan's card gives the date** beside the distance (**new**).
- **Saved's secondary actions**: three rows under "For these places" (Alerts, Swim journal, Low-risk windows); sharing
  moved into the ··· sheet with the list's own actions (**new**).
- **A wide Home uses the width**: from 1,100 px your places on the left, Nearby, the shortcuts and the areas on the
  right (**new**).
- **Not done**: place pages keep their current layout under the new header and tabs; their redesign is a separate
  proposal (docs/redesign-next-2026-12/PLACE-PAGES-PROPOSAL.md).

### Launched as the default (20 December 2026)

Ethan authorised the launch on 20 December with no further design approval. What changed for it:

- **Default on** (**reversing** "behind `?ui=next`"). `preview/index.html` has `class="nx"` on `<html>` and links
  `preview/next.css` in its head, so the build's prerendered pages are drawn in the next look from the first paint
  and a reader without scripts gets it too. A script in the head takes the class off where the browser asked for the
  earlier look: `?ui=current` keeps it in that browser, `?ui=next` goes back. `NEXT` in app.js reads the class; the
  prerender, which has no class list, draws the next look. The build copies `next.css` with the other files
  (`PREVIEW_FILES`); before this it did not, so `?ui=next` on the published site would have been unstyled.
- **The swimmer mark** from #1050 (merged into this branch): the tab, home-screen and share icons, and the header
  mark in every page (`swap_header_mark.py`).
- **A place's page explains low risk beside an expected spill** with the same words as Plan and the map card (`nxWhy`).
- **Day boxes fill the row** when the forecast has four days left, on Plan and the map.
- **Rollback**: revert the merge commit on main (`git revert -m 1 <merge>`), push, and the next build publishes the
  earlier look. For one browser, `?ui=current`.
- **The other pages' header and phone bar follow** (**new**, found after the launch on 20 December): About, Research,
  the Lab, river and water pages still had Today, Map, Plan, Saved, About. They now have Home, Plan, Map, Saved, then
  About, with the house icon (`SITE_LINKS`, `phone_nav`). The addresses are unchanged.

## River level over the last week on a place's page (19 December 2026)

A chart of the spot gauge's measured level, built on the River level row (**already decided**: "Conditions gives the
river level", 4 December, and "Measured river change on the spot page", 18 December). Data: `level_history.py` writes
`data/levels/<gauge>.json`; words and drawing: `preview/river.js`; mount: two lines in `preview/app.js`.

- **Where (new).** Its own section straight after today's Conditions, above "Behind the level": "River level" (or
  "Lake level"). Today's tab only, and only while the Conditions row shows a current reading (**already decided**: a
  gauge reading says nothing about Saturday).
- **The word (already decided).** "Usual level, rising" and the rest are `gaugeCondition`'s, the Conditions row's own:
  the same 5 cm rule, same-river gauge, trend ending within six hours. The chart never works out a word of its own.
  Under it the level and the UK reading time; the browser adds the age and keeps it current each minute.
- **The line ends at that reading (new).** The chart stops at the reading the section shows (`river_state`), and the
  words under it end on it ("to 1.11 m (the reading above, 12:45)"). The build makes them the same reading: where the
  kept readings run past the latest lookup's, the spot's reading moves on to the newest kept one before anything reads
  it (level_history.newest_reading; Ethan, 19 Dec: use the newest reading, never cut real readings off). The page keeps
  a guard for files and spot data from different builds: a newer page reading than the file's last is added at its own
  time (joined only when it is the next slot, else a dot after a gap), and file readings after the page's are left off.
- **24 hours, 48 hours, 7 days (new; Ethan, 19 Dec: 48 hours first).** The page's existing chips (`.chip`,
  `aria-pressed`, 44 px), one tap away.
- **Reading a point (new).** Tap or drag on the chart, or focus it and use the arrow keys (Home, End, Escape): a cross on
  the nearest real reading and "1.11 m, measured Sat 19 Dec, 12:45" above the chart. Nothing in a gap. Over a forecast
  bar: "Daily average forecast for Sun 20 Dec: 0.63 m, issued 07:20. Not a reading." Vertical scrolling still works
  (`touch-action: pan-y`).
- **Gaps are gaps (new).** Readings sit on the gauge's own time step; a slot the gauge sent nothing for is null in the
  file and a break in the line. Nothing is drawn between two readings with a missing one between them. The words under
  the chart count the gaps.
- **The usual range (Ethan, 19 Dec).** The range the word already uses: "the usual range according to the Environment
  Agency (0.09 to 1.80 m; the EA does not publish the years it covers)", or for SEPA "from SEPA daily means, 2021 to
  2026". The chart's height is the readings' and the forecast's, never stretched to the range. Where the range crosses
  the chart it is shaded; where every value drawn is inside it (or all above, or all below) there is no shading, and a
  sentence in ink under the chart says so: "Every reading in the last 48 hours was inside the usual range according to
  the Environment Agency (...)". No band and "This gauge has no usual range." where it has none.
- **Forecast apart (already decided wording, new picture).** Where RIVER-LEVEL-AHEAD rows are on the page (switch
  `DIPCAST_RIVER_LEVEL_AHEAD`), the 7-day chart runs three days past a dotted line labelled "Daily average forecast"
  with a flat dashed-outline bar across each day from midnight: a day mean, so never a line from the last 15-minute
  reading, and the night between now and midnight stays empty. The legend names "Measured level" and "Daily average
  forecast". The lines under it are `levelAhead`'s wording with `dayNm`'s day name and outing.js's estimate
  tag, then the note of the "River level forecast" row (#1044): the same words that row shows on that day's tab. The
  lines are on today's tab only and the row on later tabs only; a test holds the two apart. Days 1 to 3 only. Never
  "safe"; never part of the level.
- **When the forecast was made (new; Ethan, 19 Dec: prominent).** "Issued 07:20" on the chart beside the dotted line,
  and first in the forecast block, in bold: "Forecast issued 07:20 today, before the latest readings." from the log's
  own time (`ahead[].issued_at`). The values are drawn as logged, never moved or hidden.
- **Readings that have left the forecast behind (new).** When the reading shown is more than 0.12 m from day 1's
  forecast mean (twice the day-1 backtest error, 0.060 m) or in another band word, and the forecast was issued before
  it: "Readings since then are well above this forecast." (or below), in bold, on the chart's label and in the words.
  Words and weight only, no level colour. Ethan, 19 Dec: keep the warning, and never withhold a forecast for this
  alone (see "River level forecast: withheld gauges, expired days and the day's name").
- **Look (already decided, "The app look").** Figtree, the accent for the line, the river colour for the band,
  hairline grid, no gradient, no shadow. Inline SVG drawn to the box's own width, so text keeps its size on a phone.
  The SVG has `role="img"` and an `aria-label` with the same sentence printed under it.
- **No third-party request (already decided, "Type").** The page reads its own `data/levels/` file, written at build;
  the browser asks the EA and SEPA nothing.
- **No upstream gauge yet.** No spot's data links an upstream gauge today; the section names the gauge, its distance
  and "on a different watercourse" where that is so.

## Rain day by day on a place's page (19 December 2026)

Workstream 2 of the December brief: past and forecast rain on a place's own page. Code: `src/dipcast/rain_timeline.py`
(build), `src/dipcast/site/preview/rain.js` (tile and sheet), `rainDaysTile` in `preview/app.js`.

- **A tile, "Rain day by day"** (**new**), after the river's places and before The record here. It leads with a figure,
  as every tile does (**already decided**: "Every tile leads with a figure", 9 December): "Rain here, last 7 days",
  "14 mm", then one column a day for the 7 days before today, today and the 4 days after it, then one sentence:
  "Estimated by a weather model, not measured. Forecast: 8 mm from now to Wednesday, most on Monday."
- **Beside the Conditions tile's rain, not in place of it** (**already decided**: "The rain's window said one way", 12
  December). The Conditions figure stays the 2 days to midday, the window the forecast uses, and the sheet says the two
  windows differ. One tile, one figure ("Rain at the nearest gauge on an English beach's page", 14 December).
- **Estimated, never measured** (**new**). Every figure is Open-Meteo's: the past hours are the weather model's own
  record of the rain, not a gauge. The face says "Estimated by a weather model, not measured" and the sheet says
  neither part is a rain gauge's reading. The EA gauges stay their own tile on beach pages.
- **Past dark, forecast lighter, a line between** (**new**). The past is the rain's dark blue (#1f5a85), the forecast a
  lighter blue (#6a98bd, 3:1 on the card), and a line in ink marks the hour the rain was fetched, inside today's
  column. A caption under the face's columns says "Estimated | Forecast" at that line. **Not hatching**: hatching is
  already the mark for missing data (`--gap`, the Lab's look), so a hatched forecast would read as a gap. The scale is
  at least 10 mm, so a damp week does not fill the box as a wet one would.
- **A gap is no figure** (**already decided**, the beach gauges' rule): a day needs 90% of its hours, and a part with
  fewer is "no estimate" or "no forecast", drawn as an empty column with a dashed foot, never 0.
- **The catchment, where the build already has one** (**new**). The 44 river-level-ahead gauges list their places and
  catchment squares. Where a place reads one, the sheet adds the same days as the mean over those squares, the rain the
  river level forecast reads, with how many squares had a figure. No other catchment mean exists in the build, so no
  other place gets one.
- **No "wetter than usual" sentence** (**new**, by absence). The only norm in the data is `rain_usual.py`'s, for the 2
  days to midday, at river places with no overflow upstream, and its places are decided ("A rain word where no
  overflow is upstream", 25 November: not in other tiles). There is no norm for 7 days, so nothing is said.
- **No band from the ensemble** (**new**, by absence). The three Met Office ensemble members are fetched for the
  overflows' squares, not the place's own, so a range at the place would need new requests.
- **Credit** in the sheet: Open-Meteo, CC BY 4.0, and the Met Office's Crown copyright, CC BY-SA 4.0, as Terms gives
  them, with a link to Sources and licences (**already decided**: credits in the sheet and in Terms, 11 December).
- **Requests:** none. `rain_timeline.attach` reads the forecast cache the build has just filled (`forecast_<cell>`
  files) and skips a file over 24 hours old. The days go in `data/spot/<id>.json` (`DETAIL_FIELDS`), about 300 bytes
  a place, so `spots-lite.json` does not grow.

- **Day letters under the face's columns** (**new**, Ethan's follow-up, 19 December): a letter a day, today's in ink
  and underlined, so the columns read without opening the sheet. The face stays one target: a tap anywhere on it opens
  the sheet, as on every tile.
- **A tap on a column in the sheet gives its day in words** (**new**): each column is a button (keyboard too) and its
  figures appear under the columns, "Saturday 19 December: 2.4 mm estimated to 14:39, then 1.3 mm forecast.", to one
  place; a day with no figure says "no figure". At 375 px a column is 25 by 150 px.
- **Measured at the nearest gauge, its own block** (**new**): "Measured at the Osney Lock gauge, 2 miles south-east",
  the 24 hours to the latest reading, then each whole day its readings cover and today to the latest reading. Under
  the estimate, after its credit, with a rule above it, and never drawn in the columns. The gauge is the nearest EA
  15-minute gauge within 10 km (`data/processed/place_rain_gauges.v1.json`, `scripts/place_rain_gauges.py`: 112 of
  122 places, 82 gauges). No request of its own: the beach gauge fetch already reads the whole network's readings and
  now keeps these measures too (`place_gauges.measures`), so it has only the hours that cache holds (up to 96). Gaps
  and stale gauges follow the beach tile's rules (**already decided**, 14 December): "Readings missing … so no total",
  "No reading since 03:00 on Sat 19 Dec. That is not a reading of no rain." Credit: EA real-time data API (Beta), OGL.

**Checked:** River Thames, Port Meadow, with this afternoon's live files and a fresh Open-Meteo answer for its square
and the Farmoor catchment's 8 squares, at 375 px and 1,440 px, the tile and its sheet. **Not checked:** a full build,
which runs on merge.

## Exhibit 11, a storm on the Wharfe: a replay, never a live view (19 December 2026)

Ethan asked for a public Galileo Explorer that replays a real storm across a river network, Wharfe first. Code:
`prototypes/research-lab/storm/` (`lab/storm/`), data `data/research/storm_wharfe_2026_12.v1.json` from
`scripts/make_storm_replay.py`. Tests: `tests/test_storm_replay.py`, `tests/test_lab_build.py`.

- **Where it lives: a Lab exhibit, number 11 (already decided).** The Lab is where exploratory evidence goes ("The
  Research Lab on the app look", 8 December; "An exhibit's opening"). Title, question, answer with its figures folded,
  scope line, "Data as of", numbered sections, pager, "Back to the forecasts". The internal prototype at
  `prototypes/galileo-explorer/` stays unpublished; this page is a smaller public cut of its storm replay with fewer
  layers (no flow estimates, no published risk words, no satellite picture).
- **New: "Replay" beside the clock, always.** The clock reads "Replay 1 pm, Wednesday 16 December 2026", never "now".
  The opening's scope line says "A replay of 12 to 19 December 2026, from records. Not a live forecast."
- **New: the forecast appears when the replay reaches the hour it was made.** Before 6 pm on 15 December the chart
  marks "A forecast is made here" and draws none; from that hour it shows the whole forecast as issued (dashed middle
  line, shaded 10 to 90% range), and the measured line catches up with it as the replay runs. So no frame shows a
  forecast before it existed.
- **New: one shade for the river.** Each stretch takes its gauge's level against that gauge's own lowest and highest
  in the week, light to dark teal. Not the twin's low/usual/high bands: on those the whole week stayed "usual" below
  Ilkley and the rise could not be seen travelling.
- **New: kinds kept apart on the map.** Rain gauges (measured) are circles, hollow and dashed for an hour with no
  reading, never drawn as dry. The weather model's rain is faint squares clipped to the catchment, ending at 6 pm on 15
  December with a line on the map saying so. Overflows are hollow squares, filled rust while a monitor reports a
  discharge. "Missing is not none" is kept from the overflow wording rules (15 December).
- **New: the guided steps' numbers come from the file** (`story()` and `answer()` in the script; a test recomputes
  them). The opening quotes the phase 2 backtest beside the week (HY0's range held 27 to 36% over 21 months) so the
  week's 79% is not read as a good model.
- **Not Leaflet (already decided).** The brief named Leaflet. The Lab draws its maps in SVG with no tiles ("drawn
  catchments", "One shell"), and the replay restyles ten river groups per frame; tiles would add requests on a phone
  and nothing the replay needs.
- **Look:** Figtree from page.css, white tiles at the Lab's 18 px corner, the site's teal and the Lab's `--pick` for the
  cursor and active overflows. No shadows, gradients, pills or eyebrows.
- **Not done:** no cover picture in `assets/covers/` (the exhibit is not linked from the Research page, Accuracy or a
  place yet); no satellite rain (no estimate exists locally for this window); not in `lab/places.json`.
- **Follow-up, same day (new):** the gauge line and picker say "Arthington, 29 km upstream of Tadcaster by river"
  (Tadcaster: "the lowest gauge on the map"). The forecast's line starts at its first hour with an open circle and is
  never joined to the measured line; the chart has its own key (solid ink measured, dashed teal forecast, shaded range,
  rain bars). A readout over the chart gives the hour, the measured level and, after 6 pm on 15 Dec, the forecast and
  its range. Tap or drag sideways on the chart moves the replay (`touch-action: pan-y`, so vertical drags still
  scroll); with focus, arrow keys move an hour, Shift a day, Home and End the ends; "[" and "]" step back and on.
  Play, Back, Next, the picker and the slider are 44 px or more.
- **Reverses nothing.**

### Exhibit 11 as a flagship demonstration (19 December 2026)

Ethan asked for the replay to work as a demonstration for investors, scientists, swim groups and environmental
groups, still plain, still real data only. Same files.

- **New: "Along the river" under the map.** Ten bars, top of the river on the left, Tadcaster on the right, each filled
  to its gauge's level against that gauge's own week (the map's shade, so one rule for both). A dashed tick marks
  where the bar stood 3 hours before. Pressing Play shows a rise as bars filling from left to right, which the map
  alone did not make obvious on a phone. Tapping a bar picks that gauge for the chart.
- **New: rising and falling marks.** A rust triangle above a gauge (map and strip) when its level rose 5 cm or more
  in the last 3 hours; a hollow triangle pointing down when it fell as much. The readout says "up 0.19 m in 3 hours".
  The 5 cm and 3 hours are a display rule, not a flood threshold; the layer panel says so in words.
- **New: a time slider over the week's rain.** The slider's track is a strip of the gauges' mean hourly rain (played
  hours solid, the rest faint), with day ticks, a dashed teal line at the forecast's hour, and the step numbers above
  (tap a number to go to that step). A speed button runs 1, 2 or 4 hours a tick; reduced motion keeps 6 hours every
  600 ms. The thumb is a 6 px rust bar, the Lab's `--pick` for "the hour you are at" (already decided for the chart
  cursor).
- **New: layers with their source one tap away.** River levels, rain at gauges, rain over the land, storm overflows
  and the forecast each have a switch, a line saying what kind of value it is ("measured, hourly", "estimate, weather
  model, to 6 pm 15 Dec", "as reported by the water company", "research model, made 6 pm 15 Dec") and a "Source"
  fold with the file's own licence line. The old key is folded into this list. Turning a step on switches back on any
  layer that step points at.
- **New: shorter steps that point at the map.** Eight steps of one or two sentences, each with "Look at:" naming
  what to watch (a gauge, the strip, the chart, the rain bars), and dashed rings on the gauges a step is about. Every
  number is still computed by `story()`; `make_storm_replay.py --retell` rewrites only the steps and the opening.
- **New: a bottom sheet on phones.** Below 900 px the map runs edge to edge, and the step, Back, Next, Play, speed and
  the slider sit in one sheet held at the bottom of the screen while the replay is in view, running under the tab
  bar so no page shows between them. On wide screens the step and layers stay in the right column and the slider sits
  under the map. A 10 km scale bar is on the map (from the frame's own scale).
- **Not added: an upstream-routing (HY1) view.** No HY1 forecasts or routing records exist for this week in the repo,
  so there is nothing real to draw. The brief said to skip it in that case.
- **Reverses nothing.** Still a Lab exhibit, not linked from the Research page or any place page.

### Finished for review (20 December 2026)

- **The phone sheet says what it is** (**new**): "Replay from records", the hour and a link to "What it cannot tell
  you" sit at the top of the sheet. The map's own clock scrolls away under it on a phone.
- **Layers fold on a phone** (**new**): closed below 901 px, a 44 px row "Layers: what each mark is, and its source".
  Open, they pushed the chart a screen down. Each layer still names its kind (measured, estimate, as reported, research
  model) and has its Source fold.
- **Two discreet routes in** (**new**): exhibit 11 on the Research page, with a cover cropped from the map, and one
  meta line on the page of a place on the River Wharfe, under the river page's line: "A storm on the Wharfe: how the
  river rose from 12 to 19 December 2026, replayed from records in the Research Lab." No other place gets it.
- Checked at 375 px: Next and Back, "[" and "]", the chart's arrow keys, Home and End, Play and Stop, and the readout's
  forecast range after 6 pm on 15 December.

## Swimmer mark (19 December 2026)

**Reverses** the river icon ("Colour", "Icons"): a river with an orange overflow dot upstream and a white
swim-spot ring downstream. Ethan supplied a new design on 19 December and approved the vector version the
same day. The overflow-dot meaning is dropped; the mark now says "a swimmer in open water" at a glance.

- **The mark.** Three shapes drawn by hand: an arm, a wave under it and a round orange head. Source and
  generator in `assets/brand/swimmer-2026-12/` (`build.py`; `preview.html` and `png/` show every version).
  Not traced from the bitmap.
- **Colours.** Brand teal `#0f5a61`, unchanged (already decided, "Colour"; Ethan chose it over the
  supplied design's greener `#036b61`). Head orange `#fe782e`. Wordmark ink `#00171a`. White on the teal
  is 7.9:1. The orange head is decorative and carries no information: 3.0:1 on the teal, 2.6:1 on white,
  2.4:1 on the paper, so it is never used for text.
- **Wordmark.** Figtree 750 in outlines in the lockup files (already decided: Figtree is the one typeface,
  8 December). The page header keeps the name as live text beside the mark.
- **Files.** `icons/icon.svg` (the browser tab and the manifest's any-size icon) fills 86% of its width
  with the mark so it reads at 16 and 32 px. `icon-192.png`, `icon-512.png` (also the maskable icon) and
  `apple-touch-icon.png` keep the mark inside the central circle of radius 205 that Android keeps.
  No separate 16 px drawing (Ethan, 19 December): at 16 px arm and wave merge, the orange head still shows.
- **Share card.** `icons/share.jpg` is drawn by `build.py --site` in Figtree over our own lake photograph
  (`share-photo.jpg`): the lockup, "Your wild swimming companion" and one line on the forecast (Ethan,
  22 December, replacing the paper card and its "five-day pollution risk forecasts" line). The home
  page's share title matches; its browser and search title do not change.
  `scripts/make_share_image.py` no longer draws the current card.
- **Headers not yet swapped.** The inline mark in every header (`MARK` in `preview/app.js` and
  `scripts/build_site.py`, `BRAND_SVG` in `river_pages.py`, 28 static pages) is still the river until
  `assets/brand/swimmer-2026-12/swap_header_mark.py` is run, after the redesign session's work on
  `app.js` lands. The tab icon, home-screen icons and share card change first.

## River level forecast: withheld gauges, expired days and the day's name (19 December 2026)

- **Seven gauges show no forecast (new; Ethan, 19 Dec: a display choice pending investigation).** Avon at Salisbury,
  Avon at East Mills, Stour at Lamarsh, Teme at Ludlow, Tone at Taunton, Derwent at Yorkshire Bridge and Avon at
  Bathford did worse than persistence in the backtest
  ([release check](RIVER-LEVEL-AHEAD-RELEASE-CHECK-2026-12.md)). Listed in
  `data/research/river_level_ahead_withheld.json`. Their places keep the measured reading and the river level chart,
  with no forecast row, bars or lines. The forecast is still logged there.
- **Expired and superseded days are not shown (new; Ethan, 19 Dec).** The build shows only its own UTC day's issue. The
  page drops a day that has started in the UK, and any issue over 30 hours old (`outing.js`, `aheadCurrent`). Both the
  later day's "River level forecast" row and the chart use it.
- **The warning stays (already decided, above; Ethan, 19 Dec).** A forecast is never hidden only because a reading
  differs from a daily mean. The 0.12 m rule is unchanged; a threshold for each gauge is proposed in the release check,
  not switched.
- **The day by name on a later day's tab (new, refines #1044).** The row says "Forecast for Sunday", never "Forecast
  for tomorrow": on Sunday's tab the reader is already looking at Sunday, and "tomorrow" there reads as Monday. On
  today's tab the chart's lines keep "tomorrow", which is right from today.

## The week's rain against the same weeks in 2023 to 2025 (19 December 2026)

Ethan's decision (19 December): include rain norms where supported, ship the dated comparison at complete places
only, name the statistic used, never "usual". Code: `src/dipcast/rain_week.py`, `scripts/rain_week_norm.py`,
`weekWord` and `weekHtml` in `preview/rain.js`. Evidence: [the 7-day norm check](RAIN-NORM-CHECK-2026-12.md)
(development, seen years).

- **One line on the Rain tile's face, under the figure** (**reversing** "No 'wetter than usual' sentence" above, which
  rested on there being no 7-day norm; the check now supports a dated one): "Wetter than this week in 2023 to 2025",
  "Drier than …" or "About the same as …". Whole words, in ink, no figure, no colour.
- **Names the years, never "usual"** (**new**). Three years is a short record. "Usual" waits for the 1991 to 2020
  ERA5-Land norm and its own checks (ERA5-LAND-POINT-NORM-2026-12.md).
- **The statistic, in the sheet** (**new**): above the columns, the word again, then "18 mm in the 7 days to Friday 18
  December, against 3 to 9 mm in the middle half of those weeks", and under it "Compared with the 25th to 75th
  percentile of the 7-day totals ending within 15 days of 18 December in 2023, 2024 and 2025, from Open-Meteo's
  archive for this square." Whole mm. Where rounding would make the numbers contradict the word (18 mm "wetter" than
  a top of 17.8), the sheet gives the word alone.
- **Complete places only** (**new**): the 79 places whose square has the cached archive for all of 2023, 2024 and
  2025 (57 squares). The other 43 get no line, never a guess from fewer years.
- **The tile's own week**: the 7 whole UK days before today, the figure on the face. If any day has no figure, no line.
  The norm's days are UTC days, an hour apart from UK days in summer; the live-versus-archive check used the same.
- **Frozen file, no request**: `data/processed/rain_week_norm.v1.json` (about 200 KB, read by the build, not shipped
  to the browser) holds each square's 25th and 75th percentiles for every day of the year. The line rides in
  `rain_timeline.week` in `data/spot/<id>.json`.

## Wildlife recorded nearby (20 December 2026)

Ethan's wildlife and nature brief, 20 December 2026, Release 1: life around each swim spot, what people have seen here
in this month in past years, and what lives beneath the surface. Code: `scripts/make_wildlife.py` (extract, by hand),
`src/dipcast/wildlife.py` (words), `water_tiles.wildlife_tile`, `wildlifeTile` in `preview/app.js`,
`preview/wildlife.js` (the map's controls). Sources and terms: [WILDLIFE-SOURCES-2026-12.md](WILDLIFE-SOURCES-2026-12.md).
Tests: `tests/test_wildlife.py`, `tests/site_preview_wildlife.test.cjs`.

- **Reversing "Not built: wildlife records"** ("Pubs, ice cream, baths, parks and nature near a place", 17 December).
  That rested on CC BY-NC records being unusable. SwimSignal now requests only the NBN Atlas's CC0, CC BY and OGL
  records (about a quarter of the Atlas's 387 million), so no non-commercial record is used. The reason for not building stands; the
  way round it is new.
- **A tile, "Wildlife recorded nearby"** (**new**), after "Parks, access and nature", on forecast places and on English
  and Welsh bathing waters' pages. It leads with a figure (**already decided**: "Every tile leads with a figure", 9
  December): the number of species with an open record within about 2 km since 2000, then one line naming the three
  most recorded, how many were recorded here in this month in past years, and "Records from 2000 to Aug 2026, not a live
  count."
- **What a record is, said first** (**new**). The sheet opens: a record says someone saw a species there on a day; it
  is not a count of what lives here or a forecast of what you will see, and a species missing from the list may well be
  here. A place with no kept record says "That is not a sign that nothing lives here."
- **This month in past years** (**new**, idea 4): species recorded here in the current calendar month in at least one
  year, animals first, with in how many different years (9 means 9 or more). "Not a forecast: it shows when people
  have looked and recorded." The month is the UK month when the site is built.
- **Beneath the surface** (**new**, idea 5): a hand-checked note with its own source where one exists (Loch Lomond's
  powan, NatureScot); in England, the EA's fish survey within 1 km, with its date, counts and the caveat that a fish
  not caught may still be there; and the fish, amphibians, water insects and water invertebrates the records name. On
  the coast only species the Atlas's taxon habitats call marine; inland, not those that are marine only.
- **By group** (**new**): every group's species count, the 6 most recorded named with the month of the latest record,
  and how many of the named species have a record accepted by a verifier.
- **Where in the area: squares, never points** (**new**, part of idea 7). Squares about 2 km across, shaded by records,
  with a ring at the place. A record is kept only when its own uncertainty fits such a square (1,415 m or less).
  `preview/wildlife.js` adds a group and a 5-year period picker; without it every record is shaded. A square with no
  record for a choice says "no records", never "none here". The site-wide wildlife map is Release 3.
- **Left out on purpose** (**new**). Every record the Atlas marks sensitive is dropped, never shown blurred and never
  un-blurred. Schedule 1 birds, freshwater pearl mussel and white-clawed crayfish are counted, not named. The sheet
  asks swimmers to watch from a distance, keep away from nests, seal pups and resting birds, and dry kit between waters.
- **Sightings go to iRecord** (**new**, part of idea 8): "SwimSignal does not collect sightings." A link to iRecord
  and local records centres. Public submission is not built: it would need moderation, consent and safe handling of
  locations, which SwimSignal does not have. *Superseded the same evening* (**reverses** this line, because wildlife notes
  went live with #1084): the sheets now say "A wildlife note left on SwimSignal is one swimmer's word: read before it
  appears, but not checked by a recorder or passed on to one." iRecord and the MCS stay the place for the public record.
- **Credits in the sheet and in Terms** (**already decided**: credits in the sheet and in Terms, 11 December): the NBN
  Atlas with the date read, every data partner and dataset with its licence, a link to all records near here on the
  Atlas, and the EA's OGL credit for fish surveys.
- **Requests:** none in the build or the browser. `data/raw/wildlife.json` is made by hand with small, paced requests;
  the words go into `data/spot/<id>.json` (`DETAIL_FIELDS`), so `spots-lite.json` does not grow.
- **Nothing about water quality or safety** (**new**). The tile sits after the water's own tiles, changes no forecast,
  and says nothing about whether a place is clean or safe.

## Sea life and jellyfish on a beach's page (20 December 2026)

Release 2 of the wildlife brief: dated marine sightings near the coast, and jellyfish identification and sting
guidance. Code: `scripts/make_sea_life.py`, `src/dipcast/sea_life.py`, `water_tiles.sea_life_tile`. Tests:
`tests/test_sea_life.py`. Sources: [WILDLIFE-SOURCES-2026-12.md](WILDLIFE-SOURCES-2026-12.md).

- **A tile, "Sea life recorded offshore"** (**new**), on English and Welsh coast and estuary pages, after "Wildlife
  recorded nearby". It leads with a figure (**already decided**: "Every tile leads with a figure", 9 December): how many
  species of whale, dolphin, porpoise, seal, basking shark, sunfish, turtle and jellyfish have an open record within
  about 25 km in the last ten years. The line names three, each with its latest month, and says "a record is not a live
  sighting".
- **Dated and regional, never placed** (**new**). Each species gives its records, its years, its latest month and,
  where a month has records in 2 or more years, the months most often recorded. The NBN Atlas blurs every seal, whale
  and dolphin record to a 10 km square. This tile is the one place SwimSignal counts such generalised records, and only
  as "within about 25 km": no square, map or distance is shown, so the blurring is kept, never undone. The 2 km tile
  ("Wildlife recorded nearby") still drops every generalised record.
- **Jellyfish: absence is never a negative** (**new**, idea 3). With records, they are listed with the note that
  jellyfish drift with the wind and the tide. Without, "No open jellyfish record … That does not mean there are none",
  with the reason: the Marine Conservation Society's jellyfish dataset is CC BY-NC, so it is not used. Every coastal tile
  links to the MCS's jellyfish sightings page (identification and reporting) and the NHS page on jellyfish and other
  sea creature stings, and says not to touch a jellyfish, even one washed up. No medical advice of SwimSignal's own.
- **Watching without disturbing** (**new**): watch from a distance, do not swim towards or follow seals, dolphins or
  whales, leave seals and pups alone. Sightings go to iRecord or the MCS; SwimSignal does not collect them.
- **Not built** (**new**): live or recent sighting feeds (Sea Watch Foundation, WDC Shorewatch, ORCA, the MCS) have no
  open licence or public API that SwimSignal can use; "Spotted" could not be identified. See the sources audit.
- **Nothing about water quality or safety** (**new**): the tile changes no forecast and says nothing about whether the
  sea is clean or safe.

**On the default place page (PR #1069, 20 December 2026).** "Wildlife recorded nearby" is the last row of the
"Around here" group, after "Outdoors nearby"; "Water temperature for the time of year" is the first row of "History",
since it sets today's reading against past years' readings. Both keep the place page's fold and sheet (**already decided**: #1069's
groups, with no other text added).

## Wildlife near swim spots (20 December 2026)

Release 3 of the wildlife brief, ideas 7 and 10: find a place by the wildlife recorded near it, with an optional map.
Code: `src/dipcast/wildlife_page.py`, `build_site.write_wildlife_page`. Page: `wildlife/`. Tests:
`tests/test_wildlife_page.py`.

- **A page of its own** (**new**), in the water pages' frame, linked from every "Wildlife recorded nearby" and "Sea life
  recorded offshore" sheet and listed in the sitemap. Not on Plan a swim: Plan's search, chips and answer are decided
  ("Plan a swim: one search, a best bet and a plan B", 17 December) and are being changed by open drafts, so a filter
  there waits for those.
- **Three choices** (**new**): what you hope to see (dragonflies and damselflies, frogs, toads and newts, fish, water
  voles, wild flowers; whales, dolphins and porpoises, seals, basking sharks, sunfish and turtles offshore), how recent
  the latest record must be (since 2000, 2016, 2021 or 2024: the time control), and the kind of water.
- **Transparent matching** (**new**): each result says why it matches: how many species and records, the area they come
  from (about 2 km, or about 25 km offshore) and the latest month. Newest record first. The page says the order says
  nothing about water quality or safety.
- **Missing data is not "none"** (**new**): places whose records have not been read are counted apart ("N places have
  no records read yet. They are not counted as having none") and never listed as non-matches.
- **Otters and beavers are not offered** (**new**): the NBN Atlas generalises all but 3 of over 45,000 open records of
  the two since 2016, and the 2 km tile uses no generalised record. The page says so rather than show empty results.
- **The map draws areas, never records** (**new**, idea 7): only when the reader asks, Leaflet (the site's copy) draws a
  circle of the records' area round each matching place, 2 km or 25 km. A place's own position is exact; no record is
  ever a point. Tiles from OpenStreetMap, as the site's other maps, requested only after "Show on a map".

## Wildlife in the swim journal (20 December 2026)

Idea 8 of the wildlife brief. Code: `journal.js`. Tests: `tests/site_journal.test.cjs`.

- **"Wildlife you saw", optional** (**new**), under the note, up to 200 characters, on the device only like every other
  field (**already decided**: "The swim journal", 4 October: nothing in the journal is sent). Shown in the swim's row,
  in the spreadsheet as a last column "Wildlife seen", and in a saved copy.
- **Public records go to iRecord** (**new**): "Kept here with your swim, never sent. To add a sighting to the public
  record, send it to iRecord, and leave out nests and other sensitive places."
- **Public submission to SwimSignal: not built** (**new**, blocked). It would need moderation, consent and the safe
  handling of exact locations of people and sensitive species, and SwimSignal has none of these for sightings. iRecord
  has verification and sensitivity rules of its own, so the handoff is a link, not a feed. *Superseded the same day*: see "Wildlife notes from swimmers", which uses the reviews service's moderation.

## The water temperature against the same weeks in past years (20 December 2026)

Idea 9 of the wildlife brief. Code: `scripts/make_water_temp_usual.py` (frozen baseline),
`src/dipcast/water_season.py`, `seasonTile` in `preview/app.js`. Tests: `tests/test_water_season.py`,
`tests/site_preview_wildlife.test.cjs`.

- **A tile, "Water temperature for the time of year"** (**new**), at a river place with a measured reading (the
  existing EA sensor rule, "Water temperature from the Hydrology API") whose sensor has a baseline. The figure is a
  word: "Colder", "Warmer" or "Middle range"; the line gives the reading, where and when, and "Colder than 9 in 10
  readings there in the same weeks of 2017 to 2025".
- **Names the years, never "usual"** (**already decided**: "The week's rain against the same weeks in 2023 to 2025",
  19 December). The sheet gives the baseline in full: every hourly reading within 15 days of the date in the years
  named, the days and years counted, and the 10th, 50th and 90th percentiles.
- **Time-safe and frozen** (**new**): the baseline holds 2025 and before, so no 2026 reading is in its own baseline.
  A year counts with at least 10 days of at least 12 readings in the window; at least 3 years, or no tile. 17 sensors
  have one.
- **Measured, never estimated** (**new**): no tile from the water temperature estimate. The sheet says the reading is
  provisional, where the sensor is along the river, that a few years make a short record, and that it says nothing about
  whether the water is clean or safe. Shown only while the reading is under 24 hours old, as the Water figure.
- **Not built: lakes and the sea** (**new**): lakes have no sensor in the water (a beck's sensor is not the lake), and
  sea temperature comes from Copernicus Marine through a login this work does not use.
  *Lakes: superseded the same day by "The lake level against the same weeks in past years" below, which uses the
  lake's level, not its temperature.*

## The lake level against the same weeks in past years (20 December 2026)

Idea 9 of the wildlife brief, for lakes. Code: `scripts/make_lake_level_usual.py` (frozen baseline,
`data/processed/lake_level_usual.v1.json`), `water_season.lake_block`, `seasonTile` in `preview/app.js`. Tests:
`tests/test_water_season.py`, `tests/site_preview_wildlife.test.cjs`.

- **A tile, "Lake level for the time of year"** (**new**), in the History group beside the water temperature tile, at
  a lake place whose own EA gauge (`river_state` with `water` "lake", the existing rule in "a lake keeps only a gauge
  on itself") has a current reading and a baseline. Five gauges: Far Sawrey (Windermere), Brown Howe (Coniston),
  Glenridding and Pooley Bridge (Ullswater), Castle Howe (Bassenthwaite). 12 places on 20 December 2026.
- **The same three words** (**already decided**: the water temperature tile above): "Lower", "Higher" or "Middle
  range" from the 10th and 90th percentiles of the level on each day within 15 days of the date, naming the years and
  never "usual". Years with gaps are said as "13 years between 2006 and 2025", not listed. Only the gauge's stage
  measure counts: another level measure on the same station may sit on another datum.
- **Time-safe and frozen** (**new**): 2006 to 2025 from the EA Hydrology API's daily lowest and highest qualified
  levels, a day's level the middle of the two for the EA's water day from 09:00 to 09:00 (each row's time is when the
  lowest or highest came, not the day it covers; corrected after review the same day, before merging: keying rows by
  their date had lost half the days and lowered the range, so Windermere read "Higher" instead of "Middle range");
  suspect and missing days left out; a year counts with 10 days in the
  window, at least 5 years or no tile. The live reading is the same gauge's 15-minute stage on the same datum: all five
  matched the Hydrology API's own 15-minute series to 4 mm on 20 December 2026.
- **What it does not say** (**new**): metres on the gauge are not the depth; nothing about temperature, cleanliness,
  safety or what the level will do next. Shown only while the reading is under 24 hours old and not stale.
- **Not built: Scotland and the sea** (**new**): SEPA's lake gauges (Loch Lomond, Loch Maree) have no archive read
  here. The sea failed its check (docs/SEA-SEASON-CHECK-2026-12.md, protocol fixed before the run): the reanalysis's
  days differed from the forecast model's by more than 1 °C on more than 1 day in 10 at most beaches, so no sea tile.

## The river in sequence: rain, level, spills (20 December 2026, already built)

Idea 6 of the wildlife brief is met by work already on the site, so nothing new was built: rain day by day
("Rain day by day on a place's page", 19 December), the river level over the last week with its forecast ("River level
over the last week on a place's page", 19 December), the catchment replay of the last 48 hours of spills upstream
(prototype behind `?replay=1`, docs/CATCHMENT-REPLAY-2026-10.md), the river page's play control ("Spill water down the
river, hour by hour", 14 December) and the Lab's storm replay (Exhibit 11). Each keeps reported, measured and modelled
apart and claims no cause. A single combined view on the place page waits for the open drafts that change that page
(#1064 and #1054) to land, so as not to build over them.

### A place's page in the next look: preview only (20 December 2026)

**New**, behind `?place=next` and off by default until 21 December 2026 (docs/redesign-next-2026-12/PLACE-PAGES-PROPOSAL.md, "Working
preview"). Same parts as the current place page, reordered: official advice before the name, then the dated forecast,
then actions, then conditions with each marked as a reading or a forecast, then the chart, rain and folded rows. Not
the default until Ethan has reviewed it. Decided by Ethan, 20 December 2026: alerts stay under the answer, not in the
action row, so the row is the same at every level; the four groups of folded rows have short visible headings (Why
this level, History, Around here, Swimmers) and no other text. After an independent review the same day, only the other reasons and
when it clears are folded; the lead, "modelled", the whole action, "official advice is separate" and the notes stay in
view; "The place" and the lake satellite lines are back. While off, the page says "Preview" at its top.

**Default on (PR #1069, 20 December 2026).** The place page above is the default for every listed place, including the
build's prerendered copy; the Preview line goes. `?place=current` kept the earlier layout in one browser until Waterline (21 December 2026), which took the switch out. The five
day cells change the day in place, as the day tabs did (`pnCells`, `data-day`). Rollout, checks and rollback:
docs/redesign-next-2026-12/PLACE-DEFAULT-ON.md.

## Since the peak, and river passports (20 December 2026)

Ethan's brief of 20 December: after rain or high flow, show what the nearest suitable gauge has actually done and
when it came back to a clearly defined usual range; and a richer river page that joins places, gauges, rain, group
samples and sources. Code: `src/dipcast/river_recovery.py` (facts), `rcSince` in `preview/river.js` (place page),
`src/dipcast/river_passport.py` (river page). Tests: `tests/test_river_recovery.py`, `tests/test_river_passport.py`,
`tests/site_river_chart.test.cjs`.

**Since the highest reading, on a place's page.**

- **Where (new).** Inside the River level section, under the chart's words and above the forecast block. Today's tab
  only, and only where the chart shows (**already decided**: "River level over the last week on a place's page", the
  same current-reading and same-river rules). Nothing on the first screen.
- **What it says (new), measured only.** The highest reading in the last 7 days and its time; whether any reading was
  above the usual range; for the latest spell above, when it began and when the first reading at or below the range's
  top came after it, and how many hours after the highest reading that was; or that it is still above, by how much.
  "It may have been higher before these readings start" when the highest is at the window's start. Readings missing
  around the return give a span between two readings, never a guessed time. Missing readings are counted.
- **"Usual range" is the range already drawn (already decided).** The EA's typical range or SEPA's from daily means,
  named under the chart. Back inside means at or below its top.
- **No return time is forecast (new).** While still above: "When it will be back inside is not forecast here." The
  forecast is a research question (`docs/RIVER-RECOVERY-2026-12.md`), not on a place page until a frozen-model
  backtest supports it.
- **Always with the water-quality line (new).** "The river level is not a measure of water quality. A river back
  inside its usual range can still carry sewage or farm run-off: the level says nothing about bacteria in the water."
  A lake says "lake". No level colour; ink and the note's grey only (**already decided**: a measurement is not a
  level).
- **One source of truth (new).** The build works the facts out from the same `data/levels/` file the chart draws
  (`river_recovery.attach`, after `level_history`), cut at the reading the page shows, and puts them on
  `river_state.recovery` (about 300 bytes a gauged place). The river pages read the same facts.

**The river page's new sections** (after "Places on the river"; all **new** unless marked):

- **River levels.** Each gauge a listed place on the river reads (same river only, one each), placed down the river
  in km: latest reading and its UK time, how long before the update, and inside, above or below the usual range.
  Over 6 hours old: no word against the range ("Not current"). Over 24 hours: the last reading's date and time only
  (**already decided**: the freshness rules of "Measured river change on the spot page"). A 7-day line with gaps left
  as gaps, the usual range shaded, the highest reading ringed, then the facts above in words. "Other gauges on the
  river are not shown": the build fetches no other, so a river with no gauged place says "No river level gauge read by
  a listed place is on the river", which is not a reading of a usual or low river.
- **Rain.** Each listed place's last 7 whole days, mm a day, "estimated by a weather model, not measured by a rain
  gauge" (**already decided**: "Rain day by day"), and the catchment means where the build has them. A day with too
  few hours is "no estimate" and its week "no total", never 0 (**already decided**: a gap is no figure).
- **Samples by river groups.** Every published sampling point on the river, matched to a place or not (the unmatched
  points "kept for the river pages", "Samples here by river groups", 14 December), top first, eight then a fold:
  group, occasions and dates, E. coli over 900 where the build has the count, lab or field kit in words, the place it
  shows on. "Past samples, not today's water. SwimSignal did not take or check them, and they do not change the
  forecast." (**already decided**, that tile's words). No level colour.
- **Explore.** Research Lab exhibits about the river and the community notebook where there is one. The Wharfe gets
  exhibit 11, "A storm on the Wharfe … A replay, not a live view." (**already decided** in #1054 for Wharfe place
  pages; the river page is a second route in.)
- **Sources and times.** One table: storm overflow feeds, the forecast, river levels, rain, group samples and the
  river network, each with its licence and its time, and "None" where the page has none, with "'None' means SwimSignal
  has no such data for this river, not that there is none or that it was zero."
- **No new request, no new colour, no new switch.** Every value is read from files the build has just written
  (`data/spots.json`, `data/levels/`, `data/research/group-samples.json`). A failure leaves that river's page without
  these sections and the build says why.

**Checked:** the Wharfe, Dart and Thames pages from the live files of the 12:10 UTC build of 20 December (river
network and overflow table read from a scratch `DIPCAST_ROOT`; inputs fingerprinted before and after), at 375 and
1,440 px with no sideways scroll; the place page block at the River Wey, Waverley (above its range at the time) and
Thames at Hurley (back inside). **Not checked:** Safari, a screen reader, a real phone.

## Since yesterday (20 December 2026)

A box on a listed place's Today tab, beside the river level box: what changed since the forecast issued about a day
before. Files: `src/dipcast/since_yesterday.py` (the facts, written by the issue history step into
`data/since-yesterday.json` after the pages) and `src/dipcast/site/preview/yesterday.js` (the words). **New**, built
on the issued-forecast history (**already decided**: "What changed since the last update", issue_history.py, 30 Oct).

- **Which two issues.** This issue and the kept issue nearest 24 hours before it, only if it is 20 to 28 hours older.
  The head names both issue times in UK time and the gap in hours. With none in that window it says so, and names the
  nearest kept before, and still gives the readings below. A kept issue can be one whose deploy then failed: the
  history keeps issues, not deployments. The file names the issue id, so it can be checked.
- **Issued with issued.** Today's sewage spill risk as each issue gave it ("The forecast before did not cover today"
  where the earlier issue had no today); overflows upstream reporting a spill and how many were reporting, "not known"
  where a feed was down or late (never 0); official advice by what it says, not by the day it was checked; the EA
  rating; a newer lab sample or algae check. Lines appear for advice, rating, sample and algae only when they changed.
- **Reading with reading.** The place gauge's latest reading and the one 24 hours before on the gauge's own time
  step, both with their UK times; the change is worked from the rounded figures shown. A reading over 6 hours old at
  the issue, or a missing reading 24 hours before, is said and not compared.
- **Rain.** The estimated rain on yesterday's and the day before's whole UK days, "a weather model's estimate, not a
  rain gauge" (**already decided**: "Rain day by day"); a missing day is "no estimate".
- **No cause.** No line says why. The foot: "Issued forecasts are compared with issued forecasts and readings with
  readings. Changes seen at the same time are not evidence that one caused the other, and the river level says
  nothing about bacteria in the water."
- **Hidden until filled.** Nothing shows if the file cannot be read, on other days' tabs, or for unlisted points. One
  request per visit, shared across places.
- **Saved places.** Under each saved place on today, one line of only what moved, or nothing: "Since yesterday:
  today's risk very high, moderate in the forecast 23 hours before" (issued with issued), "river 0.55 m lower than 24
  hours before" (reading with reading), official advice changed, a newer lab sample. The river only at 0.05 m or more.
  It sits beside "since you last looked" (since.js), which compares with this browser's last visit, not with an issue.

**Checked:** live files of the 12:10 UTC build of 20 December against the kept history (the 13:08 UTC issue of 19
December, 23 hours before), 142 places, 113 with a gauge (110 compared, 2 stale, 1 unreadable), at 375 and 1,440 px
with no sideways scroll and no script error. Screenshots in `docs/since-yesterday-2026-12/`. **Not checked:** Safari,
a screen reader, a real phone, a day with no kept issue in the window on the live site.

- **Nothing to compare, no box (1 January 2027, fix).** A place with no level at either issue gets no "today" line, and
  the box stays hidden when no line is left. It had said "Today's risk is not forecast. The earlier forecast said nothing
  for today." at 33 places. On a later day the water figure on the first screen reads "Today only", not "No figure".

## Two first-visitor wordings (1 January 2027, Ethan's card)

- The days-near tile's figure reads "Best on Sunday" or "Best today", not the day alone.
- "Since yesterday" says its foot ("Two changes at the same time...") only when a line reports a change.

## While a built page waits for its scripts (1 January 2027, fixes)

- A link to another day (`?day=`) on a place's page shows "Opening…" until the scripts draw that day. It had shown
  today's level for about three seconds on a slow phone. After 15 s without them the built page is shown.
- `plan/` and `saved/` are headed "Plan a swim" and "Saved places" while loading, not Home's question.
- The built pages carry the Discover switch, so the bar does not go from four tabs to five as the page loads.

## Community notebook (20 December 2026)

**New.** `notebook/<group>/`: one river group's published results as a timeline, by sampling day, newest first and
folded by year, with the EA river level and rain around each day and notes kept in the reader's browser. Full record
and checks in `docs/NOTEBOOK-2026-12.md`.

- **Counts as published**, "<" and ">" kept, per 100 ml; "not tested" where a determinand is missing. No colour, no
  threshold, no word on the water (**already decided**: "Samples here by river groups", 14 December: "Past samples,
  not today's water").
- **Two windows, said apart.** "Before the sampling day" ends by 00:00 UK time that day (no group gives a time), which
  is 09:00 GMT the day before; "Around the sampling day (may include rain and river after the sample)". Times are
  written in GMT with the day, as the EA's water days are.
- **What this data does not say** is a section of its own: no time of day, no lab, no river named, no enterococci,
  the EA's last published day.
- **Notes**: "Kept only in this browser on this device" in bold above the form, then not sent, not shared, not backed
  up; export and import as a file. "Sharing notes with a group is not built", with what it would need.
- **Reached from** the river page's Explore and samples sections, for a river the group's points or matched places
  are on. Not in the sitemap or the main menu yet.

## Where a river ends (20 December 2026)

**Correction.** A river page said "Reaches the sea" for any river whose last node has no link out in OS Open Rivers.
Nine inland rivers said it because the map data simply stops below them (a culvert, a gap, a link drawn the wrong
way): the River Medlock in Manchester, the River Wheelock, Sketchley Brook, Bedford Brook, Chinn Brook, Hockley Brook,
Knostrop Cut, Semington Brook and Wince Brook. Draft #1068 reported three such pages.

- **The rule now** (`river_pages.at_sea`): a river ends at the sea only where a tidal link flows into its last node,
  or a tidal link is within 2 km of it (the network's own rule for a dead end at the coast, `network/fixes.sea_ends`,
  `COAST_M`), or a coastal bathing water's sampling point is within the same 2 km. The EA samples bathing waters on
  the beach, so each point marks the shore; inland bathing waters are left out. Short streams that run onto a beach
  often have no tidal link drawn.
- **Otherwise** the page says "Where it flows next is not in the map data", on the river line and nowhere as "to the
  sea" (**new** wording; it does not guess where the water goes).
- **Measured** on the 498 river pages built from the live state of 20 December (scratch `DIPCAST_ROOT`; network and
  overflow table fingerprints unchanged): 98 said "Reaches the sea". 72 end beside a tidal link and 9 run on into an
  unnamed tidal channel, unchanged. Of the other 17, the 8 coastal streams (the Sid, the Lim, Dawlish Water,
  Brierdene Burn, Aldingbourne Rife, Teville Stream, Sea Cut, Burn Valley Beck) end within 1.9 km of a coastal bathing
  water point and keep "Reaches the sea"; the 9 inland rivers are 36 km or more from one and now say the map data
  stops. No page title changes. Using tidal links alone would have taken "Reaches the sea" off the 8 coastal streams
  too, so the beach points were added; the 2 km is the network's existing distance, not tuned here.
- **Limit:** a coastal stream with no tidal link and no designated beach within 2 km would say the map data stops.
  None of the 498 pages does today. Screenshot: `docs/river-outlet-2026-12/medlock-end-375.jpg`.

## The tip link, found again (20 December 2026)

Ethan could not find the tip link. Cause: `build_site.add_support_links` writes "Support SwimSignal" into every static
foot, but the app draws its own foot (app.js `FOOT_LINKS`) over the prerendered one, so once the script ran no
swimmer page (Home, Plan, Map, Saved, any place) linked the tip page. The support page and Ko-fi page themselves
worked (Ko-fi checked in a browser 20 December: loads, "Support SwimSignal", one-off amounts; no payment made).

- **The app's foot links Support SwimSignal after Feedback** while tips are on (**already decided**: "Tips", where
  every page's foot links the support page; the 8 December cut left the eight links and this one added by the build).
  The data says tips are on (`spots.json` `support`), so tips off still means no link anywhere.
- **Home ends with a short "Support SwimSignal" section** after the tally line, before the foot (**new**): one
  sentence and one card row, "Leave a tip", to the support page, never to Ko-fi directly, so the page that says what
  Ko-fi passes on is always read first. Shown only on Home's first look, never under a search. Its words keep to the
  support page's: free, no adverts or accounts, free whether or not you tip, tips towards running costs as more
  people use it. Nothing about research or new features, which no decision ties tips to.
- **Dead sources link an archived copy** (**new**): Defra's consultation site is gone (410) and SEPA's
  environmental-data page returns "Page Not Found". Each source now links the Wayback Machine's copy of the very page
  ("Defra (archived copy)"), so a fact stays checkable against what it was read from. `scripts/check_links.py` finds
  the next one.


## Wildlife notes from swimmers (20 December 2026)

Idea 8 of the wildlife brief, public part. **Reverses** "Public submission to SwimSignal: not built" (same day, above):
that entry missed that the reviews service already has the moderation, consent and location handling it asked for.
Code: `reviews/src/rules.js` (`VISIT_KINDS.wildlife`, `WILDLIFE_CHECK`), `reviews/src/index.js` (`submitVisit`,
`checkWildlife`, `visit_kinds` in `/published`), `reviews/src/moderate.js`, `src/dipcast/site/visits.js`,
`src/dipcast/reviews.py`. Tests: `reviews/test/visits.test.js`, `tests/site_visits.test.cjs`, `tests/test_reviews.py`.

- **A tick on "Recent visits"** (**already decided**: "Quick notes on a visit", the reviews README), "Wildlife (say
  what in the words below)", shown as "Wildlife seen" for a week. It must have words, and is sent on its own: with a
  30-day tick, or one "Still like this" extends, its words would outlast the wildlife tick and its caveat.
  With Wildlife ticked, the text box asks "What did you see?", marked "Needed", with "What you saw, not where exactly"
  (**new**, after review the same evening: it had said "Anything to add? Optional").
- **Always read first** (**new**): even a note of the tick alone waits for the operator, unlike other ticks
  (`PUBLISH_TICKS_AT_ONCE` does not apply). The moderation page reminds the operator of the rule on every wildlife
  note, and flags one whose words name a nest, den, holt, sett, roost or breeding site or a species protected from
  disturbance ("Check before publishing"). The flag never refuses a note: the operator decides.
- **Tied to the spot, never to the swimmer** (**already decided**: photos are re-saved on the phone without their
  position; a note names no one).
- **Not checked by a recorder** (**new**): each published note says "What one swimmer saw, not checked by a wildlife
  recorder". It sits after every warning, and no "good visit" line is drawn above it, since a sighting is not news
  about the water.
- **No feed to recorders** (**new**): SwimSignal passes nothing on. The form and the terms send a swimmer to iRecord
  to add a sighting to the public record.
- **Offered only once the Worker takes it** (**new**): the Worker lists its ticks in `/published` (`visit_kinds`); the
  build copies the list into `reviews/index.json`, and the page offers the wildlife tick only when it is listed. Until
  the Worker is deployed (`npx wrangler deploy` in `reviews/`, Ethan's step; no migration) nothing changes on the page.

## Which satellites could see the lake: Lab exhibit 1, section 6 (20 December 2026)

Research view, in the Lab only; nothing on place pages changes. Code: `prototypes/research-lab/lake-from-space/observatory.js`,
the `.o-*` rules in `lab.css`. Data: `data/research/sat_observatory.v1.json` and `sat_observatory_days.v1.json`, from
[the observatory record](SAT-OBSERVATORY-2026-12.md) (development, 1 Dec 2025 to 30 Nov 2026, four Lake District outlines).
What each state establishes is the record's table "What the strips measure"; the legend says no more than that.

- **One strip per source, one mark per acquisition date, a year wide** (**new**). Three rows per lake: Sentinel-2,
  Landsat 8 and 9, radar. The legend says a mark is the date the picture was taken, not the day it reached the
  catalogue; the waits are in the folded table.
- **Five optical states** (**new**, after Ethan's audit request on 20 December): clear by the rule (full height,
  `--brand`); checked, not clear (full height, `--rule`); covered, not checked because the tile was almost all cloud
  (half height, `--rule`); part of the lake only (half height, `--muted`); no picture in the catalogue (the hatch).
  Half height marks the two states where nothing was read at the lake.
- **The rule in words, not "a clear view of the whole lake"** (**new**): "at least 9 in 10 of the squares over the lake
  free of cloud, shadow, snow and missing data", then "Up to 1 in 10 can still be cloud, and the flags miss some thin
  haze." The first wording overstated the rule and is tested against (`test_legend_says_no_more_than_the_rule`).
- **No picture is the Lab's hatched gap** (`--gap`, **already decided**, "the hatching for missing data" above), worded
  "no picture in the catalogue", never "no pass": other copies and collections were not searched.
- **Radar on its own row, in `--muted`, tall for the whole outline and short for part** (**new**). The legend says none
  of its pictures were opened and that radar measures roughness, not colour.
- **No algae or safety reading** (**already decided**, exhibit 1 section 5 and the Lab's wording rules): "It is not a
  reading of algae and says nothing about whether it is safe to swim. A day without one is unknown, never clean."
- **Phone labels "S2", "Landsat", "Radar"** in a 4 em column under 520 px (**new**); full names on wider screens. Never
  hidden, since three unnamed strips read as one. Months as fixed three-letter names ("Sep") so they do not collide.
- **The sources table folds, below the strips** (**already decided**: the Lab's folded detail tables). Horizontal
  scroll only; a five-row table never scrolls inside itself.
- **Exhibit 1's pass note names its date range** (**new**, a correction): "on 29 dates from 20 Oct 2026 to 14 Dec 2026",
  not "in the fortnight", which stopped being true after the first weekly run.
- **Lab stylesheet version 16 on every Lab page** (**new**, routine): the appended rules would otherwise sit behind a
  cached v15.

## Five wording fixes from a read of the live pages (20 December 2026)

Read on the live site: a place page (Wharfe at Cromwheel), the rivers index and the River Bollin, an overflow record
(Hullavington), a beach's page (Ainsdale) and About. Each fix is **new** unless marked.

- **"SwimSignal cannot see today's official advice here. Check the Environment Agency's advice."** in place of
  "Today's official advice was not checked." The build cannot read the EA's daily advice at all (eatoday.js), so "was
  not checked" read as an omission on a day it could have been. The link and where it goes are unchanged
  (**already decided**, option A, 18 November). Short form: "Today's EA advice not shown: see the EA's page".
- **Since yesterday says "Today's risk level"**, not "Today's sewage spill risk". The figure compared is the place's
  whole level (since_yesterday.py `level`), which at a poor-rated water is set by the rating: at Ilkley the box said
  "sewage spill risk is high" beside a modelled spill risk of 27 of 100.
- **A river's dateline gives its length**: "River · 49 km long, then Manchester Ship Canal", "…, joins the River
  Ouse", "…, reaches the sea". It said "49 km from the top", which read as a distance to somewhere.
- **The tide tile labels its knots**: "Moving north-east now, about 2 km off. In knots: 0.4." The figure stays in mph
  for swimmers (**already decided**, tide_stream.speed_said). "0.5 mph" over "0.5 knots" read as a mismatch.
- **"None on our map" says what it covers**: "No monitored overflow near or upstream of the sampling point. Other
  sources can still pollute the water." The bare "Near or upstream of the sampling point" could read as no sewage
  (**already decided** rule: no missing data reads as clean water).

## Map key, Saved and Accuracy wording (20 December 2026)

Read on the live site: Plan, the Map (key sheet and a place card), Saved with four places, and Accuracy. Plan and
the map card read clearly and are unchanged. Each fix is **new**.

- **The map's "What the map leaves out" names what it leaves out.** It began with how to find an unlisted river. It
  now first says only monitored storm overflows are drawn: not unmonitored outfalls, farm or road runoff, or Dŵr
  Cymru's overflows in Wales (no licence yet, as About says).
- **Saved's summary loses its doubled lead-in.** "Since you last looked: Since you looked today at 17:01, ..." now
  reads "Since you looked today at 17:01, ...".
- **Saved's alerts row says "Not in this browser"**, not "Not here", when this browser cannot take push alerts. It
  fits one line at 375 px.
- **Accuracy says the simple-rules verdict once** when the same day and in advance agree: "on the same day and in
  advance, SwimSignal is not shown better or worse than persistence and beats the rain rule". Different verdicts are
  still given apart.
- **Accuracy says "At none of the 9 companies did that flat forecast score better"** in place of "At 0 of the 9".

Left as found: Saved and the weekend notes say "spots" where the rest of the app says "places". The words run through
several files and tests, so a change needs one decision for all of them.

## Spills in the last 48 hours, a map layer (20 December 2026)

Why: since the overflow layer went off by default (Ethan, 19 December, "Default to swimming places. Make secondary
monitoring layers optional"), a spill that has just stopped shows nowhere on the map, and the river-mouth audit found
81 overflows on no river page (PR #1068), among them South Street Queenborough, which spilled on 18 December. Each item
is marked **new**, **already decided** (with where) or **reversing**.

- **A separate layer, off by default, first of the overflow layers** (**new**; off by default is **already decided**,
  19 December; first in the sheet decided in the review of #1075, 20 December). The Layers sheet has "Spills in the
  last 48 hours" above "Sewage overflows": "Overflows discharging at the last reading, and a ring for each that stopped
  in the 48 hours before. A ring is not discharging. At any zoom." The default map is unchanged, and the tiles' index is
  read only once a layer that needs it is on.
- **A ring is a stop, never a dot** (**new**). Discharging stays the red dot ("The overflows discharging now", 4
  December, **already decided**). A spill that stopped is a red ring around paper, never filled. Zoomed out, the rings are
  2 px and faint, under the dots: about 1,800 at full size hid the discharging dots.
- **When a spill ended, to the minute, with its zone** (**new**, decided in the review of #1075). The popup reads "Not
  discharging. Last spill ended 15:20 GMT on 18 Dec." (`model.js` `statusLine`, `endSaid`), in UK time, GMT or BST.
  The minute only where the feed's time is a full time with its offset; a date alone, or a time with no offset, gives
  the source's date only ("18 Dec"); a time that cannot be read gives nothing. The year where it is not this year.
- **Fails closed on the feed's time** (**new**; fixes a fault found in review). The first version took a tile's "live"
  as current. But "live" means the feed had updated within 6 hours of the build's poll, the tiles carry no feed time
  for a live overflow (`overflows_geojson` writes `feed_updated_at` on stale ones only, 119 of 16,136 on 20
  December), and they carry no poll time at all, so an old snapshot was drawn as if current. Now the build reads the
  overflow table, which has the poll's time (`fetched_at`) and each feed's last update, and lists a stop only where:
  - the feed read it as not discharging (status 0, `has_live`, data state live);
  - the feed's last update is at most 6 hours before the poll and not after it;
  - the spill ended at most 48 hours before the poll and not after it, with no later start on record.

  The index gives `polled_at` and, for each stop, `[site_id, lat, lon, minutes from the stop to the poll, minutes from
  its feed's update to the poll]`, rounded up so the page never sees either as newer than it is
  (`build_site.recent_spills`). With no poll time, an unreadable one, one after the build, or one over 6 hours before
  it, there is no list, only `recent_withheld` and why.
- **The page checks again against its own clock** (**new**; `model.js` `recentStops`). No ring is drawn where the poll
  time is missing, unreadable, has no zone, is after the device's clock, or is more than 6 hours before it. A stop stays
  only while its feed's update is at most 6 hours old and its spill ended at most 48 hours ago, both not after now.
  Exactly 6 or 48 hours is in; a millisecond more is out. Zoomed in, an overflow is a ring only if this checked list
  names it (`recentStop`); the tile alone never makes one. The words say what is shown and why nothing is: "At the
  reading of 12:01 GMT on 20 Dec, 602 overflows were discharging. 1,499 had stopped in the last 48 hours, on a reading
  under 6 hours old (rings, not discharging)." An old reading: "At the reading of 05:01 GMT on 20 Dec, 11 h ago, 602
  overflows were discharging. Spills that have stopped are not shown: the reading is over 6 hours old, and one may have
  started again." The discharging dots keep their 4 December behaviour, now with the reading's time and age beside them.
- **Cost.** On the poll of 12:01 on 20 December the index grows from 21 kB to 80 kB (1,530 stops), read only with an
  overflow layer on.
- **Checked** in a browser on the live site at 16:18 on 20 December, with this PR's scripts and an index made from the
  live one plus the stops worked out from the 12:01 poll's table (`docs/recent-spills-2026-12/`):
  - nothing drawn by default;
  - with the layer on, 602 dots and 1,499 rings; the page's own clock dropped 31 of the 1,530 listed;
  - zoomed in at The Glen storm overflow (United Utilities), near Manchester: 11 rings; its popup "Not discharging. Last spill ended 13:02 GMT on 20 Dec.";
  - the same index with the poll moved 7 hours back: no rings at any zoom, even with both layers on, and the words
    above;
  - no script error.

  The JS tests pass with the device's clock in London, UTC, New York and Tokyo.
- **The map's own marks and words fail closed too** (**new**; found in the cross-PR review, 20 December). On the map,
  `markOf` and `statusSaid` read a tile with no feed time as a current "not discharging", and a live overflow's tile
  had none, so the "Sewage overflows" layer's grey dots and the popup ("Not discharging. Last spill ended ...") could
  come from an old build. The tiles now carry each feed's last update (`build_site.feed_times`, from the same table as
  the recent stops, rounded down to the minute; a time that cannot be read, or one after the build, is left out). The
  map draws an overflow as a current "not discharging" only while that time is a full time with its zone, not after
  the device's clock and at most 6 hours before it (`model.js` `feedNow`, `mapMark`); otherwise it is drawn as not
  known, and the popup says why: "No current reading: the feed gives no update time that can be checked." A discharge
  stays red, and without a current time says when it was read: "Discharging at the reading of 01:00 GMT on 20 Dec,
  over six hours ago, so it may have stopped." Zoomed in with this layer on, the count under the map leads with the
  reading's time, as it does zoomed out. On the 12:01 poll of 20 December no overflow in the table changes mark
  (13,278 not discharging before and after); the tiles grow from 6.5 MB to 7.0 MB in all, the largest from 159 kB to
  173 kB, and a view loads a few. Checked in a browser on the live site with this branch's scripts and tiles built
  from the 12:01 poll's table, the page's clock fixed (`docs/recent-spills-2026-12/failclosed.cjs`, results beside it),
  zoomed in on Manchester with both layers on:
  - at 12:31: 149 grey "not discharging", 2 rings, 1 not known;
  - the live tiles, which have no feed time, at 12:31: no grey dot; the 2 rings, from the checked index, stay; 150 not
    known, each popup "No current reading: the feed gives no update time that can be checked.";
  - at 19:00, 7 hours after the poll: no rings and no grey dot at any zoom; the count reads "At the reading of 12:01 GMT
    on 20 Dec, 7 h ago: 152 monitored overflows in view, 0 discharging; spills that have stopped are not shown, with no
    current reading.";
  - no script error.

  That scratch table has no Scottish Water rows, so their 1,153 tiles had no feed time there; in a build the table is
  the one the map's file is made from, and `ingest.live.data_states` gives every live row a feed time.
- **The popup's end** (decided in the same review). No end later than the device's clock (or a date after its UK
  date) is given, and none beside a spill the feed still gives as running ("Discharging when the feed last answered.").
- **Not done.** A place's Upstream list uses `markOf` and `statusSaid` on `data/upstream/` rows, which carry
  `feed_updated_at`, and on `data/spot/` contributors, which may not. Making those fail closed changes a place page's
  words, so it is left for its own change with its own check of what each file carries.
- **What it is not.** A ring says a spill stopped. It is not a measure of water quality, and no ring does not mean
  clean water: many overflows have no monitor or no live feed.

## Scottish waters: ask SEPA twice, then keep the last list (17 December 2026)

SEPA's map server sometimes did not answer a build within 15 seconds, and the site then went out with no Scottish
bathing waters. Now (scotland.py) a timeout, a lost connection or a server error is asked once more after 5 seconds.
If SEPA still does not answer, the list from the last build it did answer is used, for up to three days, and the page
says so: "as SEPA listed them on <date>, kept from an earlier build because SEPA did not answer". The build health
records the state ("live", "kept" or "unavailable") and the list's date. A wrong answer (a refusal, a cut list) is not
asked again and is never replaced by the kept copy's guess at it. This is how northern_ireland.py already treats
DAERA. The kept list is in the state cache, which every full build saves.

## A place's Upstream list fails closed on the feed's time (20 December 2026)

Why: the cross-PR review of #1075 found that a place's Upstream list and the counts above it used `markOf` and
`statusSaid`, which read a missing or unreadable feed time as current. The map stopped doing so in #1075; the place
page did not. Each item is marked **new**, **already decided** (with where) or **reversing**.

- **One rule for the map and the place page** (**new**; the rule itself is **already decided**, "Spills in the last 48
  hours, a map layer", above). An overflow in the Upstream list is "not discharging" only while its feed's last update
  is a full time with its zone, not after the device's clock and at most 6 hours before it (`model.js` `feedNow`,
  `mapMark`, `statusNow`). Otherwise it is not known, with the reason: "No current reading: the feed gives no update
  time that can be checked", "No current reading: the feed's update time is later than this device's clock", or "Not
  discharging at 09:39 GMT on 20 Dec, over six hours ago, so not current". Exactly 6 hours is current; a minute more
  is not. No end date is shown after now, or beside a spill still given as running.
- **An old "discharging" reading is not "discharging now"** (**new**). It stays a filled ring, as on the map, with
  "Discharging at the reading of 01:00 GMT on 20 Dec, over six hours ago, so it may have stopped". The counts line
  gives it apart: "9 discharging at a reading over six hours old, so may have stopped". A feed that has stopped
  answering while its last reading was discharging is counted there too: its reading is over 6 hours old by the
  definition of a stale feed.
- **"None discharging now" only where every overflow is current** (**new**, from the review of #1087; the rule is
  **already decided**: "Under partial coverage a quiet count is never said as 'none'", Ethan's review of PR 1009,
  `overflowFact`). With any overflow not current, or an old "discharging" reading, the line reads "none known to be
  discharging now", and the figure under the heading "None known to be discharging now" ("No current readings" with
  no current one at all). This changes today's pages: Ilkley's line, with 1 of 16 not in a live feed, read "none
  discharging now" and now reads "none known to be discharging now".
- **A company's quiet feed counts only on a current time** (**new**, from the review of #1087). `ageSpot` (and
  `index.html`'s `ageReadings`, for the earlier look) aged a company's quiet feed only on a readable time over six
  hours old, so a missing, unreadable, zoneless or future time counted as current, and the "Overflows upstream" fact
  could say "None spilling" and "5 of 5 monitors reporting" on it. Now a feed counts only by `feedNow`'s rule;
  otherwise its overflows are not reporting, and the earlier look names no time it cannot check or that is after
  now ("given no time for its last update"). "Feeds updated" gives current times only (`feedTimes`). On the live
  build of 17:59 GMT on 20 December all 103 such times were full, zoned and current.
- **A missing data state with a current time counts as live** (**already decided** in #1075, `mapMark`; recorded here
  at the reviewer's request). Rows from the place files carry `data_state`; a row without one is judged on its time
  alone.
- **The build writes each time in full** (**new**). `build_site.write_upstream` wrote a timestamp with `str()`, which
  gives "2026-12-20 15:31:00+00:00", with a space, which the page would read as having no time. It now writes ISO
  8601 (`iso_or_str`). The live files already had ISO times, from `forecast._clean`.
- **Effect on today's data.** On the live build of 17:50 GMT on 20 December, every live "not discharging" row carried
  a full zoned time (1,992 in `data/upstream`, 612 in `data/spot` contributors), so nothing a swimmer sees changes
  while the feeds are current. Checked in a browser on the live site with this branch's `model.js` and `app.js`
  (`docs/place-freshness-2026-12/placecheck.cjs`) at Ilkley (Wharfe), Warleigh Weir (Avon) and Henley (Thames):
  - at the real clock, the counts, marks, words and figure were the same as the live site's (for example Henley:
    "9 discharging now, 40 not discharging at the last poll, 1 with no current reading");
  - with the clock at 01:00 GMT on 21 December, over 6 hours after the poll: no row "not discharging"; Henley read
    "none known to be discharging now, 9 discharging at a reading over six hours old, so may have stopped, 0 not
    discharging at the last poll, 41 with no current reading";
  - no script error, and no old-style overflow list on the page.

  The JS tests pass with the device's clock in London and UTC. In New York and Tokyo, 18 and 23 older tests fail on
  `main` as well, unchanged by this work; the new tests pass in all four.

## Possibly connected overflows on a stream's page (20 December 2026)

Why: the river-mouth audit found six overflows whose company names a stream with its own page, while their position
puts them on another stream (`RIVER-MOUTH-AUDIT-2026-12.md`, "Six are probable false negatives"). The entry above,
"Every river page says how an overflow is placed", left listing them with a caveat to Ethan. His decision, 20
December: "include them only in a distinctly labelled 'possibly connected; placement unverified' section with source
and uncertainty, separate from confirmed counts and forecasts, and never assert a verified join". This settles that
open point. Each item is marked **new** or **already decided** (with where).

- **A section of its own, after the spills** (**new**). Heading "Possibly connected; placement unverified", on the
  Aller Brook, Coxhoe Beck, Savick Brook and Shirtcliff Brook pages only (`river_pages.POSSIBLY_CONNECTED`,
  `possible_section`). It opens: "These overflows may discharge into the Aller Brook: their company's live feed names
  the Aller Brook as their receiving water. But their position on record is nearer another stream, so they are not
  counted on this page: not in the figures above, the river line, the list of spills, the forecast or the places'
  levels. They may not reach the Aller Brook."
- **Both sources, dated, and the distance** (**new**). For each overflow: the receiving water as the live feed gives it
  (read on 20 December 2026), as the annual returns give it with the years, and how far its position on record is
  from the stream the map puts it on, and from this one where known: "Its position on record is 153 m from the River
  Lemon and 999 m from the Aller Brook, so the map puts it on the River Lemon."
- **Its status is the company's, at the page's update, and fails closed** (**new**; the rule is the river pages', a
  live data state, **already decided**). "At this page's update, the live feed from South West Water gave this
  overflow as not discharging. Its last reported spill ended 00:38 on Saturday." Not discharging only on a live
  reading (the feed updated within 6 hours of the poll); otherwise "No current reading from the live feed from United
  Utilities at this page's update." A discharge reads "gave this overflow as discharging. Where its water goes is not
  confirmed." No coloured mark, no end after the update, never "on the river".
- **Nothing else changes** (**new**). The list is read only by the section. No join, count, state, list of spills,
  drawing, play data, forecast, summary row, map mark, recent-spill ring, place page, alert or share text uses it. The
  overflows stay on the pages the map puts them on (for example SBB00719 on the River Teign's). On the live build of
  12:10 on 20 December all 501 river pages are byte for byte as on `main` outside the section. The other 40 uncertain
  placements are not listed and stay as they are. The audit's labels and CSVs are unchanged.
- **A time with a fraction of a second is read** (**new**, a fault found here). `live_table` read the feed's spill
  times with one format guessed from the first, so a time such as "2026-12-19T00:38:00.400000+00:00" (United
  Utilities, South West Water) was read as none: 1,011 of 13,820 ends on 20 December. The confirmed lists did not show
  it, because the build reads each spill from the poll history (no river page changes with the fix), but the section
  reads the table. Each time is now read as ISO 8601.

## Five days here (21 December 2026)

Ethan's brief of 21 December: an interactive five-day conditions timeline on a place's page. **New.** The page already had
the day strip (the pollution level for each day, in the answer card), "Rain day by day" (rain only), the river level's
chart (a gauge only) and, for the day shown, a Conditions tile. No place showed the days side by side for more than one
thing, and nothing said how old each input was in one place.

**What it is** (`preview/fivedays.js`, `fiveDaysHtml` in `app.js`; on the current place page and the next look's). A table
under the day's conditions: a column for each forecast day, a row for each thing a swimmer plans round.
- **Pollution**: the day strip's own words and mark (`dayTabs`), so it cannot disagree with the strip. That level is the combined one: the sewage-spill forecast joined with the water's standing record (the Environment Agency's rating, algae, recent samples). A water rated poor with a low spill forecast shows High, and the grid says so under the row and in its footer line (tested in `tests/site_five_days.test.cjs`). Spill probability is still not a water test.
- **Rain**: the forecast rain in the 2 days to midday that day (`days[].rain_48h_mm`), the figure the Conditions tile uses. A day
  with part of the forecast missing says "part missing" and that it is not a forecast of no rain; a day with no figure says
  "no figure". Neither is 0.
- **River** (rivers only): today the gauge's last reading ("no reading" when it is stale, never the old figure as today's); the
  next three days the level forecast `outing.js` keeps (`aheadCurrent` drops an expired or superseded row); after that "not
  forecast". Reading and forecast are marked as such. This is **already decided** (19 December: hide expired forecasts) and
  reuses that rule rather than copying it.
- **Water**: today's estimate and the four days of `water_temp_days`, always "estimate", never a reading.
- **Air**: the day's highest temperature, with the wind in km/h under it; the sentence adds gusts and daylight.

**Words.** The pollution row uses the day strip's own short words ("Low", "Moderate"), as the strip above it does; the rule that a level is always written "Low risk" is the sites view's and Plan's tables' (`site_sites.test.cjs`), and the grid's buttons and sentences say "low risk". A day with no level says "No forecast". The forecast's time is `generated_at`, as the page's "Issued" line uses it; a place's `query.issued_at` can be a few minutes earlier (14:03 against 14:08 on 21 December).

**Interaction.** Each column is a button (`aria-pressed`); a tap or Left and Right arrows read that day in sentences under the
grid (`role="status"`, so a screen reader hears it), with a link "Show Thursday above" that changes the day the page is drawn
for. Nothing in the grid changes the page by itself. The grid scrolls sideways under 340 px.

**Freshness: "How current is each input".** A fold under the grid, closed. One line for each input with its own time and age:
the pollution forecast's issue, the overflow monitors' feeds (a range where they differ by more than 15 minutes; "no feed time
within the last 6 hours" when none is current, said as no current time and never as fresh), the river gauge's reading, the
rain forecast's issue and the water temperature estimate's time. "Older than usual" appears only where the page's own rule says
it (the forecast over 8 hours, the gauge stale). **Not decided and not done:** an age rule for the rain forecast and the water
temperature estimate; their age is stated and not judged.

**Kept** (all already decided, 20 October and 15 December 2026): no percentage; official advice stays above in full and the grid
says it applies and is not changed by any row; a forecast or estimate is never drawn as a reading; the river's level, the water's
temperature and the rain are said once to be separate from the pollution level, so a usual river is never read as clean water;
the line "A forecast, not a water test."

**Not done.** Coastal and bathing-water pages (`/water/...`) are drawn by a different template and have no grid; a point picked on
the map has no daily forecast and none is drawn. Tides are not in it.

**Checked:** `tests/site_five_days.test.cjs` (12 cases: columns, the river's three rows, a stale gauge, a lake, missing and partial
rain, water, weather, official advice, freshness and no feed time, the markup, no forecast), headless Chrome at 390 and 1,440 px
on the live data of 21 December (a river and a lake). **Not checked:** Safari, a screen reader other than the accessible names
and the live region, a December build with the grid in the prerender (the screenshots were taken with the grid injected into
the live prerender).

## Search: river descriptions, a bathing-waters index, a lake pilot (21 December 2026)

[SEARCH-2026-12](SEARCH-2026-12.md) has the audit these come from.

- **River descriptions** (**changes** "Every river", 14 December, "Search"): at most 155 characters. Where the whole
  would pass that, "next five days" goes first, then the weekday, then the 48-hour counts; the name, the overflow
  count and "A forecast, not a water test." stay.
- **`water/`** (**new**): every bathing water's page as a plain link, by nation. Names and counties only.
- **Lake pages** (**new**, off): the places on one lake, the overflows upstream of any of them with each one's latest
  annual return, and measured water temperatures by month. No SwimSignal level. A place with overflows upstream and no
  file of them stops the pages being written, so a fault is never shown as none found.

## Waterline (21 December 2026)

The site's look. Ethan chose it from three treatments for Home and the place page and asked for it on every page. One
line runs through it: what a swimmer reads first above the water, what is behind it below. `preview/waterline.css` holds the look, over
`next.css`, under the class `wl` on `<html>`. The page code is `preview/app.js` (functions starting `wl` and `pn`).
`?ui=current` still shows the look before December.

### Rules

- **Two surfaces.** The bank is the light page. The deep is dark water. Both use the same token names (`--ink`,
  `--muted`, `--line`), set in two blocks at the top of `waterline.css`, so a part drawn with tokens works on either.
- **Where the wave goes.** Home, a place, an area and About. Plan, Map, Saved, search and the other prose pages use the
  colours, type and spacing without it. It never runs behind text, a table or a photo (22 December 2026: it crossed the five days, and
  the table was harder to read).
- **Orange is the search button only.** The day shown is a white buoy with an ink edge on the water, a white
  column in a place's five days, and filled ink on the other light pages. No risk colour marks a selection.
- **Prediction and measurement look different.** A forecast sits in a dashed outline and says "Predicted". A water test
  is a white label with its date. A level is always a word as well as a colour.
- **Official advice comes first.** It stands above the forecast, and SwimSignal's level steps back to its size.
- **No forecast is a state of its own.** The five days show the weather, and the level's row says "No pollution forecast here".

### One scale (22 December 2026)

The first version set its names, levels and headings at up to 116 px with every control a pill, and it read as a
template. Ethan asked for it smaller. Sizes are now five tokens at the top of `waterline.css`, and nothing is set larger.

| Token | Size, phone to laptop | For |
|---|---|---|
| `--t-title` | 26 to 36 px | a page's own heading, a place's name |
| `--t-level` | 34 to 44 px (30 px under 360 px wide) | the level, the largest words on the site |
| `--t-head` | 20 to 24 px | a section, official advice |
| `--t-fig` | 22 to 26 px | a reading |
| `--ctl` | 44 px, or 38 px with a mouse | the height of a button, a list or a tool |

- Headings are 600 to 650 in weight with -.02em of tracking. A row's title is 16 or 17 px.
- Corners are 10 px on a control, 12 px on a card and 8 px on a photo. (This reverses the pills
  of 21 December. The day marker in the five days was the one pill left, until later on 22 December.)
- The frame is 1,240 px, was 1,320 px, on the prose pages too. The words under Home's five photos stand on it.
- What a page offers on the way (save this, plan a swim, your weekend) sits on a hairline, not in a box. On Saved the
  five-day board comes first and Your weekend follows it.
- A list to pick from keeps 16 px text, or Safari on a phone zooms the page to it.

### Home

On a phone: search, then Near me, Plan and Map, then places. Someone with saved places sees them there, the first with
its photo and five days, the rest as rows. The heading stays for screen readers. On a wide screen five places stand side
by side, each photo meeting the water at one line, and the search floats on it.

### A place

The level is the largest thing after the name. The five days are one table on the light page: air, wind and
rain standing on a hairline, then the day, then the level, longer where the risk is higher. The wave comes under the
table on a wide screen, and under the answer and its buttons on a phone, so it is always directly above the first thing
in the water ("Planning a swim here?"). Drag along it, tap a day, or use the arrow keys. A 13 inch MacBook
leaves Safari about 720 px, and a phone on its side about 330 px; both have their own spacing so the levels stay on the
first screen.

### Reviews with stars (22 December 2026)

Nobody was finding the reviews. On a phone, "From swimmers" was a folded tile about 7,200 px down a 7,700 px page, and no
review had been published since October. Ethan asked for something like Google Maps' reviews, chose stars, and asked for
them by the launch.

- **Stars, one to five, for the place** (**reversing** "no tomato, star or thumb stands in for the words", 3 October). The old
  reason was that a score is not a level. It still holds, so: the stars are the brand's teal, never a level's colour or
  search's orange; the form asks for stars "for access, facilities and your overall experience. Not for how clean the
  water was"; and the line after the forecast says "visitor reviews" and "Access, facilities and overall experience".
- **A line after the official advice, the level and the five days** (**new**; under the name until later the same day, moved
  so that five stars never stand between a place's name and a warning): the score and the count from three starred reviews, the count below that, "No visitor
  reviews yet. Be the first" with none. It is a link to the reviews. No empty stars are drawn there: five hollow stars beside a
  level read as nought out of five.
- **The part stands open, after the conditions and before "Around here"** (**reversing** the fold and the place at the foot).
  Level, advice, days, water and weather still come first. Notes on a visit follow the reviews. "Your swims" closes the page.
- **What reviews are not, said first** (**already decided**, 3 October, now in view and not in a fold). On a day at moderate
  risk or higher, or under official advice, it leads with that: "High risk is forecast for today. Good reviews do not
  change that."
- **No invitation where swimming is advised against or not permitted** (**new**): no "Be the first", no prompts and no stars
  to press. It says "No reviews yet." with a plain button, so somebody who has been there can still write.
- **Three reviews before a score** (**already decided**), for the stars as for the share.
- **"Would you swim here again?" stays** (**already decided**), under the stars, so older reviews still count.
- **A word that the water was clean, or made someone ill, is answered, not refused** (**new**): the form says what nobody can
  tell from a swim, or gives 111, and `/moderate` marks the review. The rule is `WATER_CLAIM` (`reviews/src/rules.js`).
- **A tick that the swim was real and unpaid, and a published policy on fake reviews** (**new**), in the terms.
- **One switch** (**new**): `REVIEW_STARS` in `reviews/wrangler.toml`. Off, the page has the same layout with the share who
  would swim there again, and no stars in the form, the page or the terms.
- Left out of this version: marks for getting in or parking, topic filters, "Helpful", replies, a strip of all the photos.

Test it with five swimmers. If any of them reads the stars as "the water is fine", turn the switch off.

### Photos

`guides/photos/sizes/` holds other sizes of each opening photo, made by `scripts/photo_sizes.py`: 200 px for a row and,
for 75 of 131, a larger one of up to 1,280 px. The larger copies are the photographers' own uploads to Geograph, or the
same photo on Wikimedia Commons. On 21 December 2026 each was checked against Geograph's record: the photographer
matches the guide, and the licence is CC BY-SA 2.0. The script leaves out any that do not match. Resized copies stay
under that licence, and the page says they are resized and cropped. A page names the width it draws, so a browser
fetches no more than it needs. A photo that is missing or fails to load is replaced by the site's drawn fells, with a
caption that says so.

### Motion

The waterline drifts, slowly. The levels sink into place once, on the first visit to a page. The day's white column follows the finger. A place's photo is
carried from Home to its page where the browser can (view transitions). With reduced motion on, nothing moves.

## Coming back to a saved place (21 December 2026)

On the redesign's Home, Saved and place pages (`preview/returning.js`, `returning.css`). The journey as it was, what was built
and what is counted are in `docs/RETURNING-2026-12.md`.

- **What saving does, said before and after a save** (**new**).
- **What has changed, on Home** (**already decided**, "Your places first: a morning briefing", 15 December: this browser's own
  notes, the time of the look, no reason for a change). **New:** the last look is compared first, then an earlier day, and
  later days whose level moved are listed. It takes the place of the redesign's one "Changed" line.
- **Your weekend, against what suits you** (**new**). The levels are the day strip's. A missing figure is "Cannot say", never a
  match. No score and no ranking. "Matches what you chose" is about the swimmer's choices, never "safe".
- **Watch this swim** (**new**). The comparison is the outing's (`outingwatch.js`). It is the one way to ask about
  a day: a raised place's own offer for its next low day gives way to it, and an alert already on there can still be stopped.
- **Alerts turned on from a place's page** (**reversing** "Nothing is turned on from a spot", written with the alert for a date).
  That rule kept the wording about what is sent in one place. Here the same facts are shown on the place's page, before the
  browser asks, and only after a day is watched and "Notify me" is pressed.
- **Why notifications cannot work here is said** (**reversing** "nothing is said, as on a saved card"), but only to someone who
  is watching a day.
- No account, no new alert service and no new message (**already decided**).

Each part is one call in `app.js` (`PVReturn.homeSlot`, `placeSlot`, `savedSlot`, `drawn`), returning markup or nothing, so a
new treatment of Home or the place page can move it.

### Home opens on your places (22 December 2026)

Details and rules: `docs/RETURNING-2026-12.md`, "Home for someone with places saved".

- **A greeting and a one-sentence briefing replace "Where do you swim?"** once a place is saved (**already decided**, "Your places
  first", 15 December, whose title was "Your places today"; the greeting is **new**).
- **The photos are the swimmer's own places only** (**reversing** Waterline's wide Home, which filled five with low-risk places).
  With one place saved the three nearest others stand beside it, each with its distance.
- **One table, one figure to a column** (**new**), in place of levels with the weather in a line under each. Rain and water join it.
- **Changes are ordered by what matters** and the time of the look is said once, in the heading (**new**). They now include the
  weather on the days someone swims, past a set amount, and a new measured water temperature.
- **"Notify me" on Home, for a watched swim** (**new** place, **already decided** words and consent).
- **The Home Screen line on Home** (**reversing** "only on Saved and a saved place's page"): folded, and only for a browser that has come back.

## One swim from start to finish (22 December 2026)

`preview/journey.js` and `journey.css` (layout only, on the redesign's own variables). The journey as it was, the rules and
the checks are in `docs/SWIM-JOURNEY-2026-12.md`.

- **One hour across Plan, a place, the map, a shared link and a watch** (**new**). It is in the address, so Back and a copied link keep it.
- **A pollution level is for a whole day** (**already decided**). Picking an hour changes the weather and nothing else.
- **A new day keeps the time** (**reversing** "a day picked drops the time"). That rule belonged to an outing whose time was
  folded away. The time is now in view beside the day, and someone comparing Saturday with Sunday means the same hour.
- **"Watch this swim" replaces "Keep plan"** on the redesign's Plan (**reversing**). Both kept the choice, and only one said what changed.
- **Up to three places side by side, from Plan** (**new** place; **already decided** on Saved: three at most, no score, no order of merit).
- **Plan from a place keeps the plan's start and distance** when the place is within reach (**reversing** a fresh plan around the place).
- **"Your outing" is folded for the swimmer's own plan** (**reversing** open once a place is chosen). It opens for a shared one.
- **"What suits you" is also in Plan's filters** (**already decided** choices and wording). It hides no place and sorts none.

## Sharing and keeping (21 December 2026)

`preview/share.js` and `preview/keep.js`, with `share.css`, on the redesign's own variables. app.js calls each once, at
the end of `draw()`.

- **The picture** of a place now carries the place's photo, the water and air where the page
  has them, when it was made, and the place's address for that day. "For a story" is the same at 1080 x 1920, clear of a
  story app's own buttons at the foot. In Facebook's and Instagram's browsers, where a download often does nothing, the
  picture is shown to press and hold.
- **The photo's licence** (CC BY-SA 2.0). A card travels without the page around it, so under the photo it gives the
  title, the photographer, the date, the address of the original, the licence's address, that the photo was cropped, and
  that the crop is shared under the same licence. A photo whose licence cannot be named is left off the card.
- **A day with friends**: on Saved, the places in the list shown and one day, as a link (`lists.js` `shareHash` with
  `day=`). A link for a day the forecast no longer covers says so.
- **The Home Screen**: offered only once a place is saved, on Saved and on a saved place's page, in the page's flow,
  never fixed over the tab bar. "Not now" puts it away for good. An iPhone's Home Screen app keeps its own storage, so
  the steps start with copying the link to the saved places.
- **Offline**: a notice with the forecast's issue time whenever the device says it is offline. A page left for more than
  30 minutes is loaded afresh on return, unless something typed would be lost.

## How reliable is this forecast? (22 December 2026)

A spot's page says how the forecast made the day before has done at that spot (`site/reliability.js`, data
`data/spot_record.json` from `spot_record.py`). It is one fold in History, and replaces the "How the forecast has done
here" tile on the redesign. The tile counted forecasts at each upstream overflow. This counts days at the spot.

- Misses and false alarms are given only with 10 checked days that turned out High risk and 10 that did not. Below that
  the page gives the sample sizes and says they are too few.
- No score or percentage of confidence. No figure pooled across spots stands in for the spot's own.
- May to September 2027 is left out until the 2027 primary evaluation is read.

## No level on a place's share picture (22 December 2026)

A link to a place shows `cards/spot/<id>.png`. It now carries the place's name, where it is, any official advice,
"Five-day sewage spill forecast" and "Open the page for today's level". It no longer carries the day's level
(**reversing** the card of 13 October, which put the level beside its issue time). Why: an app keeps a preview for days
or weeks, and launch posts stay up that long, so "Very high risk right now" reads as current long after it stopped
being so. A water's card already followed this rule. A place with no monitored overflow upstream keeps its words.
The pictures a swimmer makes from "Share this forecast" still give the level, with its date.

## What is near a place, drawn (22 December 2026)

**Reversing** part of the grouped lower half of a place page: Around here, History and Swimmers were two columns of
like rows. Why: a list of distances does not show where anything is.

- **Around here** takes the full width. A drawing puts the nearest pub, toilets, car park, bus stop, station, ice cream
  and bath at their true direction and distance, north up, on two rings in metres. The list beside it gives the same in
  words, so the drawing is hidden from screen readers. A row opens the sheet that held the detail before.
- Only what the place's file already holds, within 1 km, in a straight line. "As mapped, not checked" stays, and so
  does "No toilets mapped within 1 km". A kind with no row keeps its tile if it has one.
- With fewer than two such things there is no drawing, and the page is as it was.
- **History**: the twelve months are taller, so the difference between them can be read. The figures are unchanged.

## A quick view on Home's dot map (22 December 2026)

Pointing at a place on the dot map showed the browser's own grey tooltip, with a name and a level. Ethan asked for a small
card with the essentials. `wlQuick` in `preview/app.js` draws it.

- **What it holds** (**new**): the name, any official advice first, the level on the day shown, the five days, and the day's
  water, air, wind and rain. Each figure is one the place's page gives, and one the forecast does not have is left out.
- **A mouse** shows it by pointing. A click opens the place, as before. It stands beside the dot, so moving up or down the
  map does not run into it. It stays while the pointer is on it, and Escape closes it.
- **A finger** has no hover, so a tap shows it, with Close and "Full forecast" (**reversing** a tap that opened the page at once).
- **The nearest dot is meant**, within 14 px for a mouse and 24 px for a finger. Many dots overlap, and the last one drawn
  used to win.
- No photo: photos belong above the waterline, and each needs its credit beside it.
- The map is still hidden from a screen reader and the Tab key (**already decided**). The list of areas beside it reaches the
  same places.
- The heading beside it says "river and lake spots", the agreed words, in place of "forecast waters".

## Fewer rings and pills (22 December 2026)

- **The ringed pill round the day in a place's five days is gone** (**reversing** "the white day marker is the one pill").
  Ethan found it unnecessary: the day's column is already white and outlined, and its date is bold. The outline is darker
  than it was, because it now marks the day alone.
- **The focus ring is for the keyboard** (**already decided** for headings in `preview.css`; Waterline's own rule had overridden
  it). The page moves focus to a new screen's heading so that a screen reader starts there, and a teal box was drawn round
  it for everyone. A heading now draws none. Safari also rings a button the page moves focus to after a click, so
  a mouse or a finger turns the ring off (`.by-pointer`) until a key is pressed. Text boxes keep their ring.

## The river level in figures (22 December 2026)

Beside the river level chart stood three blocks of sentences. Ethan found them unengaging. The facts are the same, laid out.

- **The chosen span** is three figures: the change, the highest and the lowest, each with its time.
- **Since the highest reading** is three figures and one line to scale: the usual range as its thick part, the week's highest
  as a ring and the latest reading as a dot. The four cases of `rcSinceWords` are kept, with missing readings said under them.
- **The next days** are one dashed box each, with the day and its word (**already decided**: a prediction has a dashed
  outline). The issue time stays above them, and stays in ink when the readings have moved away from the forecast.
- **"Not a measure of water quality"** stands apart with a rule beside it, its first sentence in ink. The words are unchanged.
- A screen reader gets the earlier sentences, and the figures are hidden from it, so nothing is said twice.
- Low, usual and high here are river levels, so they take none of the pollution level's colours (**already decided**).

## Dates on satellite pictures, and three overflow counts (22 December 2026)

Corrections to what the site said. No layout decision changes.

- **Exhibit 1 keeps three dates apart** (**new**): when the satellite took the picture ("Image captured"), when SwimSignal
  last looked for a newer one ("Last checked"), and why the passes in between gave none (cloud, low sun, faulty values).
  The five small pictures said "each on its newest picture" but were wide pictures made on 1 November. They are now each
  lake's newest usable picture from the imagery file. The large one stays the wide picture, with the date it was captured.
- **Upstream gives three counts where they differ** (**new**): traced, counted by the forecast, and reporting live. At
  Armathwaite, 60, 59 and 58. The Lab's tile now gives the forecast's own count. It had counted overflows whose weight is
  too small to count (`forecast.weighted_here`), so 19 places disagreed with their own page.

## Research where it helps (22 December 2026)

The Research Lab was a tile on a place's page, headed by a figure whose question was not given, then a sheet of numbered
exhibits with cover pictures, then a page that opened on its own introduction. From a place at Armathwaite, the place's own
result was 1,500 to 3,500 px down a phone's page. This has not been tried with swimmers yet.

- **One finding sits with its subject** (**new**). Upstream's tile ends with "How this forecast works": how few overflows
  make up half of the model's weighting there, that their actual contribution to pollution is unknown, and a link to the
  river network. One finding to a section at most. Weighting is never told as pollution.
- **"What our research found here"** closes History (**reversing** the Research Lab tile of 11 December). Its closed words
  are the number of questions answered. Its sheet asks and answers each one for this place, says what the answer does not
  show, and links to the page behind it.
- **A place the research holds nothing about has no row** (**reversing** 1 November, which told it so).
- **No exhibit numbers or covers on a card or sheet** (**reversing** 11 December). A number told a reader nothing. The
  classic page keeps its tile as it was.
- **No arrival time** (**new**). The model's hours from an overflow to a place assume one steady speed, and a river in
  flood is much faster. They are left off a place's page. On the Lab's page they are in a fold, called an illustration.
- **The E. coli model's test is never told as a test of the spill forecast** (already decided, 1 November; now said beside
  the result). It also shows where the model did badly: at Derwent Water it would have missed all 12 high readings.
- **The Lab's front page is eleven questions in four groups**, each with its answer and the kind of evidence, and a way to
  find a swim spot (**reversing** the drawn covers of 8 December). A question heads each page too.
- **A research page opened from a place leads with it** (**new**): the way back, the place, the question, its answer there
  and the limit of that answer, then the detail, then every spot together.
- **Back from a research page returns to the link followed**, with its sheet open (**new**, from the check of the live site
  the same day). The place's page had opened at its top. It stops as soon as the reader touches the page.
- **The E. coli page names what each part tests** (**new**): "The E. coli model against each sample", then "A separate test:
  the sewage spill forecast".

## No water estimate from a fell-top weather square (22 December 2026)

The water estimate uses a weather model's air temperature for a square about 7 by 11 km, given for the height of the square's centre. Two
Coniston places took the air of a fell top at 734 m and read 4 °C, while the same lake read 7 °C at Brown Howe. They now
take Brown Howe's square. A click on the map there still gave 4 °C, and a click at Grasmere 4 °C against 6 °C on its page.

- **No estimate from three Lake District squares** (**new**, `hill_squares.HILL_SQUARES`, centres at 588 to 734 m). A click on
  a lake or river there, and Blea Tarn (187 m), get no figure. The older page says why. No other air is borrowed for them:
  nothing measured shows which would be right.
- **Not a survey.** Other hill squares, such as north Dartmoor's at 520 m, have the same doubt and are left as they were.

## Where someone says not to swim (22 December 2026)

A review found Port Meadow, Oxford, at "Low risk" in search, on the map and in Plan, while Oxford City Council advises
against swimming there. The council's words were in the place's guide, folded under Your visit. Every rule in every guide
was read again: 14 listed places have such words. None had an official pollution notice, so nothing kept them back.

- **One notice above the forecast** (**new**, `src/dipcast/local_advice.py`, spots.json `local_advice`). It takes the
  official notice's place and look: who says it, a link and the day it was last checked. Its words are ours, not a quote.
- **Advice, a rule and a request are kept apart** (**new**). "Local advice" (a council or an estate advises against
  swimming, which is not a ban), "Local rule" (the Peak District authority does not permit it without a sign on site) and
  "Owner's request" (Tellisford Weir, 2022, and Spitchwick, 2023: dated news reports, with today's position not confirmed).
  None is called official.
- **Never a suggestion** (already decided, 19 December, for official advice; now these too): Home's photos, Plan's
  suggestions, "at low risk nearby", Saved's first three, every count of low places, and posts. Plan and Elsewhere list
  them apart, under "Swimming advised against or not permitted" (**reversing** "Under official advice").
- **Never "Low risk" on its own there** (**new**). The level reads "Sewage spill risk: low", in no level's colour, after the
  notice. Official advice restricting swimming gets the same words. Where a rating, a sample or the E. coli estimate set the
  level, it reads "Pollution risk: high". A search row drops its five coloured days, and a short list has "Advised against",
  "Not permitted" or "Asked not to swim" in place of the level.
- **Its five days have no level's colour either** (**reversing** the colours left on its page, Home and Saved). Each bar
  keeps its length and its word. Green bars under a notice that says not to swim gave two answers at once.
- **No message is sent for it** (**new**). It stands all year, so it is no news to someone who saved the place. It does lead
  the action in any message sent for another reason, and stops "back to low risk" (alerts.json `official_restricts`).
- **A test reads the guides** (`tests/test_local_advice.py`). A place whose rules say swimming is not advised, not permitted
  or not suitable must have a notice, or a written reason why not. Colwick has one: swimming is allowed in its sessions.

- **Hatchmere added** (23 December 2026). Cheshire Wildlife Trust, which runs the reserve, says "No swimming in Hatch Mere
  lake". The page listed it with a forecast and no word of that. Its heading is "Swimming is not allowed here", because the
  Peak District's "without a sign that allows it" is not the Trust's rule (`title` in `local_advice.py`).

- **Eight more added** (25 December 2026), after a check of all 144 places. Houghton Mill (National Trust) and Ironbridge
  (Telford & Wrekin Council) are named by the source. Tonbridge rests on the Environment Agency's 2013 Medway guide. Lechlade,
  Buscot Weir, Clifton Hampden, Henley and Hurley rest on its 2022 advice for the whole Thames, so each notice gives the year.
  The Thames places that are official bathing waters have no such notice.

Not covered: a place whose guide says nothing because nobody has found the rule, and signs on site, which nobody has checked.

## Every page read and used (22 December 2026)

About 80 pages were opened at 375 and 1,366 px, 1,752 links inside the site were followed, and the main journeys were
walked. No script error, broken picture or dead link was found. What was found is below.

- **Near me goes to its list** (**reversing** its place under the save section). The list sat well below the opening, so a
  tap on Near me left a phone's screen as it was. The list is now first below the opening, under the heading "Near you",
  and the page moves to it.
- **The level's line names what set it** (**new**, `setFrom`). Every place said the level was "worked out from the rain
  and the storm overflows upstream", even where a poor rating held it at high. It now names the rating, the E. coli
  estimate, the sample, the algae or the live readings, and keeps the old words where they are true.
- **A day's figures in named rows** (**reversing** one paragraph): Rain, River, Water, Air. The date and the level are in
  the heading above, so they are not said again.
- **Hours that have passed are not offered for today** (**new**, UK time). An hour already chosen stays.
- **The gap below the highest reading comes from the two figures shown** (**new**). Cromwheel showed 1.12 m, 0.37 m and
  "0.76 m below the highest".
- **"A spill today is possible but not expected"** (**reversing** "is possible today, not expected", which read as two answers).
- **A comma never starts a line** in a list of places, and **a distance on Around here is never under a sign** (**new**).
- **Research Lab pages are named by the titles they have** (already decided; six pages still used old ones).

Not checked: Safari, a real phone, a screen reader and links to other sites.

## The long pages read in full (22 December 2026)

The data, accuracy and method pages were read from end to end, leaving out figures inside closed folds.

- **What had gone out of date is put right.** The method page said other companies' overflows have no record of their own,
  while three companies' now do, as its own earlier paragraph says. The data page said SwimSignal makes no Scottish
  forecast, while Loch Morlich, Dores and Luss Bay are in the Scotland trial.
- **"The spilling-now rule"** (**reversing** "persistence"). The accuracy page's summary used the forecasters' word before
  saying what it meant. The word is kept once, where the rule is explained.
- **A long list of days not scored is a count, with the dates in a fold** (**reversing** the full list, from seven days up).
  28 dates stood before the scores. The reasons stay with the dates.
- **A page does not name who decided something** (**new**). The method page gave a name and an issue number.

## River pages, wildlife and tables (23 December 2026)

- **The wildlife list shows 40 places at a time, with a button for the next 40** (**reversing** the whole list). All 671
  matches made a page 88,900 px tall on a phone. The count and the map still take every match.
- **A river's drawing names the day, "High risk on Wednesday"** (**reversing** "High risk today"; already decided for the page's
  times). A page is still read after midnight, before the next forecast is made.
- **An overflow the company gives no name is "Overflow YWS02298"** on a river's page (**new**), not the bare code.
- **A drawing that holds links is a group, not an image** (**new**), so a screen reader reaches the links: a river's two
  drawings and the storm map.
- **A table that scrolls sideways can be reached and scrolled from the keyboard** (already decided; the ratings, models and
  sampling planner pages and three lab pages were missed).
- **The Research Lab's orange is a shade darker, #b04a22** (**reversing** #c2552a), so its small words reach a contrast of 4.5 to 1.
- **The organisers' page says "Put several spots on one page"** (**reversing** "make a sites link", a name nobody else uses).

## Waves and wind by the hour at beaches (22 December 2026)

On since 22 December (`DIPCAST_COAST_HOURS`; [COAST-HOURS](COAST-HOURS-2026-12.md)). Ethan asked for coastal conditions before the launch.

- **One section above the tiles** (**new**). It has the day, the hour, one large wave height, and one line for the gap, the
  swell and the wind. A reader moves the hour with a slider under the tide's curve. The tiles are as they were.
- **"Predicted" in a dashed outline, and dashed curves** (already decided for forecasts).
- **Wave height in metres, wind in mph** (already decided for beach pages).
- **Tomorrow's waves** (**reversing** "days 1 to 5 wait for Part 2", 15 December). A separate check of past forecasts passed for
  tomorrow. Part 2 stays unread.
- **The opening says "no pollution forecast"** (**reversing** "no forecast", only where the section shows). It says whose
  forecast the waves and wind are. "Not forecast by SwimSignal" and the share card stay, since the forecasts are the Met Office's.
- **What was tested is under the figures, in a fold** (**new**), with its limits, how to read an offshore wind, and 999.
- **No colour, score or word on whether to swim** (already decided).

## One unit for wind (23 December 2026)

- **Wind is in mph on every page** (**reversing** km/h for rivers and lakes; already decided for beach pages). A beach, the swim
  summary and the day plan said mph while Home, Plan, a place's five days, its hours and the lake map said km/h. The files keep
  km/h, and the page turns it into whole miles an hour. The same wind now gives the same figure wherever it is read.
- **"Suits you" offers up to 10, 15 or 25 mph** (**reversing** 15, 25 or 40 km/h). A kept 15 becomes 10 mph (16 km/h), and a kept 25
  becomes 15 mph (24 km/h). What counts as a large change in the wind is as it was.
- **"Air up to 13°", not "High 13°"** (**reversing** "High 8°"), in a list of days and in shared text. Beside "low risk", "High" can be
  read as a risk level.

## About, redrawn (22 December 2026)

Ethan said the About page looked dated and lacking. It was 4,815 px tall on a laptop and 7,841 px on a phone, in one
narrow column, and nothing on it looked like Home or a place's page. Its styles are in the page itself, as the coverage
page's are, so no other page changes.

- **The wave and the dark water** (**reversing** "no wave on the prose pages", 21 December, for About alone). The wave means the
  same as elsewhere: above it, what a reader sees first; below it, how the forecast is made.
- **The four steps sit on a drawn river** (**new**), from its tributaries to the place. On a phone the river runs down the
  side. The words carry the meaning, so the drawing is hidden from screen readers.
- **"Low does not mean clean, or safe to swim" is a white panel beside the levels** (**reversing** its place as the larger last
  line of "What it cannot see"). The list keeps its line, at the size of the rest.
- **"What it cannot see" keeps every word** (already decided: the forecast record prints it). The first words of each line are bold.
- **A bar under each of the two scores** (**new**). The build sets its length from the same figure (`--share`).
- **No contents rail and no dotted row of links** (**reversing** "About on the wide frame", 5 December, for About). Each heading
  stands beside its text, and the pages the menu does not carry are a list with a line on each. Every address other
  pages link to (`#ecoli`, `#embed` and the rest) still lands.
- **"5 days" and "Free" are no longer figures** (**reversing**, 5 December). The first sentence says both. The distance traced
  upstream takes their place.
- **Beaches** come under "Official services for places with no SwimSignal pollution forecast", so the page is right with the
  hourly beach conditions off or on.

## Spoken names match the words shown (23 December 2026)

- **A day link's spoken name starts with the words on it**, "Thu 24 December" (**reversing** "Thursday 24 December" and "Show the
  list for Thursday 24 December"), on Plan, the map, a search's days and a place's five days. Someone using voice control says
  what they see. A place's day still goes on to read its level, rain, water and air.
- **"Comparing" is said as "Comparing"** (**new**), with the place's name after it.
- **The reviews have one named region, not two of the same name** (**new**).

## Finding a river in the list (23 December 2026)

- **The rivers page has a "Find a river" box** (**new**). It lists 498 rivers, 25,700 px on a phone, by region, and a reader may not
  know which water company's area a river is under. Typing hides the names that do not match and the regions left with
  none. Accents and apostrophes are ignored. Without JavaScript there is no box and the list is whole.
- **The regions are not numbered** (**reversing** the numbered list): "1. North West 92" put two figures round one name.

## After midnight, and one left edge (23 December 2026)

The site was read just after midnight, on phone and laptop, before the first forecast of the new day.

- **"Today" is the reader's today** (already decided; two parts broke it). The river forecast said "issued 07:11 today" about the
  day before. "Since yesterday" called Tuesday's level today's on Wednesday, so it is not shown until the new day's
  first forecast.
- **The strip beside "9 of 14 at low risk" draws those 14** (**reversing** the teal for places with no daily forecast, 11 December).
  It drew 23. A place under advice against swimming is counted and never low, so it is grey, not green.
- **A column a day** (**new**). Saved's empty board kept five columns for four days.
- **A page of one column starts under the mark** (**reversing** the centred column; already decided for the 404 page, 11 December).
  The text of Every spot, the ratings, the organisers' page and a dozen others stood 323 px in on a laptop.
- **The wind map's fold looks like the page's other folds** (already decided, Waterline).

## Beaches through the site (23 December 2026)

Ethan asked for coasts to be part of SwimSignal and not a separate set of pages. Record: [COAST-HOURS](COAST-HOURS-2026-12.md).

- **A beach's highest wave of the day under its name** (**new**), in Near me, search, Plan, the map's card and Saved. It is in
  ink with no colour, and only for today and tomorrow. One note under each list says what the figure is and whose.
- **Near me lists beaches too** (**reversing** "forecast places only"). They come first when one is nearer than any river or lake.
- **A Beaches link beside Plan and Map on Home** (**new**). It opens Plan on its own "Beaches and sea" filter, which the first
  place typed keeps.
- **Save on a bathing water's page and on its map card** (**new**). They are a separate list on Saved and Home, which says they
  have no level and no alerts.
- **"No pollution forecast" in place of "no forecast"** (**reversing**) where these waters are listed, since they now have waves.
- **Waves at other beaches nearby** (**new**) on a beach's page: the nearest first, never sorted by waves.
- **No colour, score or word on whether to swim** (already decided).
- **A shorter opening on beach pages** (**reversing** 22 December). It ran to nine lines on a phone before the waves. Who
  forecasts what is now in the fold under the figures. "Check the official page and the signs" stays at the top.
- **"Now" with no clock time** (**reversing**). "Now, 00:00" at 00:20 read as a wrong clock.

## The picture and the weather on beach pages (23 December 2026)

Ethan asked for a satellite view on every beach page, and for beach pages as complete as river and lake pages.

- **A satellite picture above the hour's words** (**new**), beside them on a laptop. White marks for waves, wind and the tide's
  stream turn with the hour slider. No colour says good or bad.
- **The slider comes before the small print** (**reversing** 22 December), so the marks and the slider are on a phone's screen together.
- **The direction of the waves and the stream are in the words too** (**new**), since the marks are hidden from a screen reader.
- **Six days of weather below the tiles** (**new** here), in the same form as on a place's page. It has no pollution card.

## A page for beaches (23 December 2026)

Ethan: Home's Beaches button "takes you to plan a swim", beaches "should show on the map too", and the beach page "needs more
refinement". Code: `src/dipcast/beaches_page.py`. Tests: `tests/test_beaches_page.py`.

- **Home's Beaches button opens `beaches/`** (**reversing** "It opens Plan on its own 'Beaches and sea' filter", earlier the same
  day). Plan showed nothing until a place was typed. The filter stays on Plan.
- **Every sea water by country, then by stretch of coast, in folds** (**new**), each with its satellite picture and its highest wave
  today and tomorrow. All five countries show in the first screen, since a reader took Wales, Scotland and Ireland to be missing.
- **A box that finds a beach by name or coast, and Near me** (**new** here). A name that is not found links to Home's search,
  which knows towns. The location stays in the browser.
- **A to Z or nearest first, never by waves** (already decided). No colour or word says which is better. The page says there is no
  pollution forecast.
- **Beaches are on the map from the start** (**reversing** "Default to swimming places", 19 December, for beaches). Overflows still start off. The rings
  keep no level and no level's colour, stay under the places' dots, and can be turned off in Layers.
- **The map's search finds beaches** (**new**).
- **On a beach's page, the way back to its country's list and Save share one row over the name** (**new**). The picture is about 30 px
  nearer the top of a phone, with one more link than before.
- **Beaches already listed with their waves are not listed again under Nearby** (**new**).

## Samples near the date (23 December 2026)

Code: `src/dipcast/water_dates.py`, `waterDates` in `preview/model.js`, the Water row of `pnConds` in `preview/app.js`.
Tests: `tests/test_water_dates.py`, `tests/site_water_dates.test.cjs`.

- **A line under today's water figure, not a tile** (**new**). The page is already long.
- **Where samples fell** (**new**): "Water samples near here around this date, 2005 to 2025: 8 in 10 read 6 to 8 °C."
  Names the years, never "usual" (**already decided**). At the 98 places with enough samples of their own; no line from
  an estimate. A river place with the sensor's "for the time of year" tile keeps that alone. Samples are taken in
  working hours near the surface, so the range leans warm. The range is a smooth curve through the year, and 80% of the
  samples it was made from fall inside it.
- **An estimate above that range says so** (**new**, 25 December 2026): "Today's estimate is above that. On past days like
  this, the water was mostly colder than the estimate." October to April, for today's estimate only, never beside a reading.
  The winter estimate follows a week of air, and water warms more slowly than that in a mild week. The estimate is unchanged.
- **Today's estimate is "typically within 2 °C", not "give or take"** (**reversing**, in the five days' water row). "Give or
  take" is kept for the days ahead, where it means 9 times in 10.


## Every drawing gives its figures (23 December 2026)

A visitor who points at a graph expects its figure. Every large drawing was pointed at, tapped and stepped through on the live
site. Home's map, the river level chart and the past months answered. The rest did not. Code: `preview/marks.js`, `preview/marks.css`.

- **One label for every drawing** (**new**; the river level chart keeps its own line above it, **already decided**). Pointing, touching
  or, where the drawing takes focus, the arrow keys show the nearest mark's figure: a year in How today compares, a day's rain,
  a month's spill days, an hour's weather, a gauge's reading, a stretch or an overflow on a river's page, a beach's yearly
  rating and its samples. The label is hidden from a screen reader, which already has the drawing's own words or its table.
- **A line's label is a real reading.** A river page carries one reading an hour and the week's highest. It gives nothing in a gap
  of over 90 minutes, and never a figure between two readings.
- **An overflow's label is as at the update** and says so, because the slider moves the water and not the feed.
- **The hours can be picked on the beach plot**, as on the weather chart, and an hour gone by cannot. A tap there shows no label:
  the figures above it change instead. Where the curve is a tide gauge's, the label gives waves and wind and never a tide.
- **A tile that opens its sheet still does.** A mouse reads the drawing under the tile's button. A tap opens the sheet.

### The whole photo

A place's page crops its photo to fit, to a strip on a phone. A press on the photo, or the button on it, now shows all of it with
its caption and credit (**new**). Escape, the close button or a press beside it shuts it.

### Search by keyboard

Enter had stopped opening the first result when the rows changed their class. It opens the first result whose name holds the words
typed (**reversing** a fault). For a town alone, such as "Leeds", it goes to the first result and opens nothing, so nobody lands on
a place they did not name (**new**). The down and up arrows walk the results.

## A tile that says why its score and the level differ (23 December 2026)

- **"Behind the level" names what set the day's level when it is not the score's own band** (**new**): Burnsall read "Very
  high risk" from recent spills over a tile reading "21 of 100", in the moderate band. The line was inside the sheet only. It
  takes the place of the count of live readings, which stays in the sheet, so the face still has one line at most
  (**already decided**).

## A satellite map (23 December 2026)

Ethan, 23 December 2026: the maps look "a bit sad"; they asked for high quality or satellite maps like the beach pages'
pictures, and chose satellite with a street map button over a drawn map of hills and coast. Code: `preview/map.js`
(`satellite`, `dress`, `looks`), `satellite_tiles.py`, `scripts/make_satellite_tiles.py`, `scripts/make_town_names.cjs`.

- **Every map opens on satellite pictures, with Satellite and Street side by side on it** (**reversing**: the maps opened on
  streets). The choice holds for every map while the page is open and is not kept in the browser.
- **The pictures are the site's own files** (**new**), made once from ESA WorldCover's cloud-free Sentinel-2 pictures of 2021
  (10 m, CC BY 4.0). No other company sees a visitor for them. They are not live: they say nothing of today's water, and
  the credit on the map gives their year.
- **Past zoom 14 the street map takes over** (**new**), as 10 m pictures are too soft there. Choosing Satellite there zooms out
  to where it is sharp. Zoom 12 is held near swimming places and beaches only; elsewhere the zoom before it is enlarged.
- **Town names are drawn over the pictures** (**new**), white with a dark edge, each from the first zoom where no two overlap.
- **Levels keep their colours and their light ring** (**already decided**); today's button on the Map page gains a white edge,
  as its dark face was lost on the dark sea (**new**).
- **The traced water on a place's upstream map gains a white edge on satellite** (**new**), as teal on fields was hard to follow.
  On the street map it looks as before. The map of where spill water goes stays on streets (**already decided**).

## The empty half of a laptop's screen (23 December 2026)

- **Plan has its street map from the start** (**new**), from 1,100 px. Before a start is chosen it draws every place by its level and
  every beach as a ring, as the Map page does; pointing at one shows its preview, and a click plans from it. Once a start is
  chosen it draws the places suggested by number (**already decided**) and the other beaches round them.
- **All, Rivers, Lakes, Beaches stand over the days on Plan** (**new**). The kind could be set only by a link before. It now
  stays when the start changes, which **reverses** 17 December's rule: that rule was there because a kind kept from an earlier plan had
  no control on the page.
- **Beaches can be planned from**: the search on Plan offers them by name, and a beaches plan numbers its list and its map alike
  (**new**). No start yet: six seaside towns with a count of the beaches within 20 miles (**new**). A beach still has no level.
- **A search on Home answers in two columns** from 1,100 px: places on the left, the days round the town or the second list on
  the right (**new**). Below that width nothing changes.
- **The lake wind map answers a pointer**: the open water upwind of the point under it, and a pin's name (**new**).

## Water quality first on a beach's page (23 December 2026)

Ethan, 23 December 2026: the beach pages feel "a little empty / a shell"; they asked for more water quality, for cold water
and weever fish advice, and for "better quick previews" on the map. Most of the water quality was already on the page, but
below sixteen other tiles or inside a sheet. Code: `beach_quality.py`, `beach_quick.py`, `water_tiles.py`,
`preview/app.js` (`beachQuick`, `mapQuick`).

- **Tiles stand in groups** (**new**): Water quality, In the water, Before you get in, Getting in and out, Nature nearby.
  It **reverses** the one grid of "A beach's page as tiles" (11 December). A tile still holds what it held, and an address
  such as `#tide` still finds it.
- **Water quality comes first, on the site's deep water** (**new** for a beach; **already decided** for a place's readings).
  One blue throughout: no colour there says good or bad.
- **Small figures on the faces** (**new**): the four classes with this one marked, the rating by year with a gap where there
  was none, five seasons of samples with the 500 line, and the share of samples over it after rain and after dry days. A
  full bar is every sample, so a small share looks small.
- **Overflows name the nearest that spilled** and give the count for the last full year within 2 km, England only, from the
  Environment Agency's annual returns (**new**). A monitor that worked under nine tenths of the year is left out and said to be.
- **Rain to come** (**new**): "Not a forecast of the water." No beach has a pollution forecast (**already decided**).
  A tile now says so, and why.
- **A sample has its age** (**new**). Where the source did not answer, the newest sample in our copy of the record is
  shown, with those words. It was "Unavailable" at every Irish beach with September results on file.
- **Up to three figures under the name** (**new**): rating or last test, water, daylight. They hide themselves when the
  reader's day is no longer the build's. The waves come straight after.
- **"Before you get in"** (**new**): cold water in the RNLI's words, and weever fish and jellyfish in the NHS's and RNLI's.
  They differ on covering a weever wound; we follow the NHS, which says not to. It says we do not know what is in the
  water today.
- **"Research Lab" on a beach's page is now "Samples after rain"** (**reversing** the name; the link stays).
- **The opening is one sentence and a half** (**reversing** its length). It keeps that we make no pollution forecast, the
  link to the official page, and the signs.
- **Fewer words and boxes** (later on 23 December, on Ethan's "still a bit text filled, blocky and cumbersome"). "Waves and
  wind" loses its box, and its sentences are now three figures, waves, wind and the tide's stream, that follow the slider.
  "Every hour", "Nearby beaches" and "How far to trust it" are small buttons in one row (all **reversing** "By the hour").
  The other groups are lists with a line between, on a phone the name on the left and the figure on the right
  (**reversing** the boxed tile, on every bathing water's page).
  "Predicted", the distance offshore, "can be higher or lower where you get in", the picture's date and "not today's sea"
  stay in view. The credits moved to Sources, on the same page.
- **"Forecast made Tue 22 Dec"**, not "Forecast of" (**new**): the old words read as a forecast for a day already gone.

On the map (**new**, after Home's own preview of 22 December):

- With a mouse, a place shows the card Home's map shows. A beach shows official advice first, then the day's waves, wind,
  high water and water temperature, then its rating and the overflows near it. It was "no pollution forecast" alone.
- A tap opens the card with the same figures, the satellite picture and "About these figures", which says they are not
  advice on whether to swim, that there is no pollution forecast, and that high water is the gauge's.
- A figure we do not have is left out, never written as none. An overflow count over six hours old is left out.
- `water/quick.json` (about 175 kB, 15 kB as sent) is read once, when the map opens. Every day's figure is kept by its date.

**Not shown, and why:** SEPA's samples and predictions (its terms), Dŵr Cymru's overflows (no licence), and Natural
Resources Wales's daily forecast (it refuses the build). Each page links the official one.

## Today at the water (23 December 2026)

Idea 5 of Ethan's six of 23 December: quick swimmer reports of today's water and access, beaches included. The site
already took them ("Notes on a visit", 3 October 2026) but they reached other swimmers at the next build, up to a few
hours later, sat after the reviews, and no beach had them. This extends those notes. It adds no second kind of report.
On when the Worker has `TODAY_REPORTS = "on"` and migration 0007 (`reviews/README.md`); off, every page is as it was.

- **Read as they come.** The place's page asks the review service for every note showing now (`GET /visits/now`, kept a
  minute by the browser). **An exception to rule 8** (nothing is fetched from another site but the map's tiles), since a
  warning hours old is of little use. The request never says which place is open. The privacy notice says so while it is
  on. If the service does not answer in six seconds the last build's notes stand, and the page gives their time.
- **A line under the five days**, after the official advice and the level: at most two things, warnings first, with when
  and how many notes agree, and "Not checked." Good news is never in it. With no notes it is the way to write one,
  except where swimming is advised against, where nobody is asked.
- **"Today at the water"** is a part of its own before the reviews, and on a beach's page after the tiles. A water that
  is also a forecast place shares that place's notes.
- **The form** asks which part of today, or yesterday, and only offers parts that have begun. The ticks are in three
  questions. Three are new: too shallow to swim, jellyfish (at the sea), and a temperature from the swimmer's own
  thermometer. At the sea "Rough or fast water" reads "Big waves or strong current". Words and a photo are folded.

What could go wrong, and what is done about it:

- **A false warning.** Pollution and algae stay "Suspected" and "Not verified". Three notes a day from one connection
  about one place, ten in all. After eight unread notes about one place in a day, or 150 across the site, the rest wait
  for the operator. These limits slow one person with one connection. They do not stop somebody with many.
- **A false all-clear**, the more dangerous kind. No swimmer can take a warning down. "Not any more" puts a count beside
  the note and the note in the operator's queue, and the warning stays. Good notes keep their caveat ("A good visit does
  not cancel a warning"), and "Water looked clear" says "Clear water can still carry bacteria."
- **Unsafe advice.** Ticks are the site's own words, and words wait to be read. Where swimming is advised against, "Good
  swim" and "Water looked clear" are neither asked for nor shown, whatever was sent.
- **An old report.** Every tick still ends on its own day. The line says "this morning" or "yesterday", so nobody has to
  work out an age. No notes reads "That does not mean there is nothing to look out for."
- **A wrong temperature.** One reading is one person's thermometer, so it reads "measured", beside the site's estimate and
  never in place of it. A reading above a limit for the month (`TEMP_MAX`, our own generous figures) is refused.

**Not done:** a map of today's reports, alerts from them, points or names for reporters. Notes never change the forecast.
**Would end it (proposed, not agreed):** nobody uses it. If fewer than 20 notes from people other than us arrive in its first eight weeks of
summer, take the line under the five days off, because an empty invitation on every page is worse than none.

## I swam here today (31 December 2026)

Quick condition reports, as the Oak mountain app has them. SwimSignal already had them ("Today at the
water"), with none sent, so this makes the same note quick to send. No second system, and no change to what is kept
about anyone.

- **Two buttons** (**new**): "I swam here today" and "I looked, didn't swim". The second is so that a high river can be
  reported without anyone getting in. Neither is filled where the forecast warns. Where swimming is advised against
  there is one button, as before, and no question about getting in.
- **The form opens with what most reports need** (**reversing** the three questions of 23 December): did you get in, how
  it looked (clear, brown or murky, scum or algae, polluted, rough), the temperature and a photo. Everything else is
  folded. A temperature in the box is its own tick.
- **"Swam" is never news and never an all-clear** (**new**): good news under the caveat, not in the line under the five
  days, not shown where swimming is advised against.
- **A link ending `#report` opens the form** (**new**), for a swimming group's own message.
- **One way in from the top** (**new**, same day, after a review of the pictures). The button by Share was "Log a swim",
  private, and the report was far below. Where a report can be sent it reads "I swam here" and asks: tell other
  swimmers, just keep it in my log, or I looked and didn't swim. Nothing is shared unless chosen. After a swim is logged
  there is a "Tell other swimmers" button, which carries over no note or photo; after a report, "Also keep this swim in
  my log". The log's stored format is unchanged.
- **After a report goes, its buttons stay away** until the page is opened again (**new**).
- **The photo box** also says no child can be recognised (**new**).
- **The line of what swimmers say follows the five days** (**already decided**, 23 December). In the redesigned page it
  had ended up after the weather, screens down.
- The three new ticks need the Worker deployed (no migration). Until then the pages do not offer them.
- The temperature is still a thermometer's only (**already decided**, 23 December), so how it was measured is known.

## Reviews on beach pages (23 December 2026)

Ethan, 23 December 2026: "can we have beach reviews too". Every bathing water's page gets the reviews a river or lake
place has: the same stars, form, rules and moderation (`reviews.js`, `water_tiles.py`, `visits.css`). A water that is
also a forecast place shares that place's reviews.

- **The score comes after the official advice** and the three figures, with "Access, facilities and overall experience"
  under it (**already decided** for places). It stands near the bathing water rating, so those words matter more here.
- **Where swimming is advised against, or the water is rated Poor**, nobody is asked for the first review and the section
  opens with the advice. A review can still be sent.
- **No boxes but the one that asks for the first review.** "Today at the water" loses its box too (**reversing** 23
  December), and its line near the top has one only when it carries a warning.

## Watch my swims, under Alerts (23 December 2026, off until Ethan switches it on)

Rules, limits and deploy steps: `push/README.md`, "Watch my swims". Code: `myWatchHtml` in `lists.js`, `watchChanged` in
`preview/app.js`. With the switch unset no page, file or message changes.

- **One tick under the weekly note, and its choices once it is on** (**new**, in the weekly note's form). A tick is sent at
  once, with no Save button. The tick says what it changes: hours, and the step from high to very high.
- **It replaces the saved-spot alerts for that browser** (**new**), so one change is one message.
- **Good news is off to start with, and says it brings more messages** (**new**).
- **The wave height shows only with a saved beach** (**new**): 0.5 m or 1 m. Under it: open water off the beach, not breaking
  waves or rip currents. The message repeats it. No height is called safe.
- **A message about a river alone still gives the pollution level** (**new**), so that no word on pollution is not read as low.
- **The consent words and the privacy notice** gain a sentence and a paragraph (drafts for Ethan), only with the switch on.

## Paid swimming venues (23 December 2026)

Ethan's choice: list paid open-water lakes and quarries, not lidos or pools. `src/dipcast/venue_pages.py`, facts in
`data/raw/venues.json`, each read on the venue's own site. A venue sits beside the official waters: the same
`water/<id>/` address, the same ring on the map, the same search.

- **Tiles, with no sheets** (**new**). The first pages were prose and Ethan found them blocky (23 December). Each fact
  is a tile: a figure and one line. A tile shows only when the venue's site states it. A booking button comes first.
- **"Water quality: Not checked"** (**new**) on every venue page. SwimSignal has no forecast or test for these waters,
  and no level or colour is shown.
- **No prices.** They change. No photos: none is held that may be used.
- Adding a venue: add an entry to `venues.json` with the day its page was read. Read it again each season.

## Free swimming places at the sea (25 December 2026)

Tidal pools and beaches that no agency tests, where a council, landowner, operator or the RNLI says people swim.
`src/dipcast/swim_places.py`, facts in `data/raw/swim_places.json`. The paid venues' tiles, address, map ring and search.

- **What to know first comes first** (**new**): one or two wide tiles, for a dated notice and for the
  place's own warning ("Swim at low tide").
- **"Lifeguards: Not stated"** (**new**) where the page read does not mention them. It never says there are none.
- **"Water quality: Not checked"**, as on the venues' pages, then a link to the nearest official bathing water, which says its results are not
  for this place.
- The operator's own words "safe" and "sheltered" are left out.
- Most map positions are OpenStreetMap's, so the file is kept apart from our own data and each page carries the credit.
- Adding a place: the page must name it and say people swim there. Take a notice out once the council drops it.

## A risk says what it is of, and a phone names its rows (25 December 2026)

Found by opening the live site as a first visitor would, on a phone.

- **Home's cards say "Low risk of sewage pollution"** (**new**). "Low risk" alone, under a photograph on the first page,
  could be read as "safe to swim". On a phone, the short rows of saved places leave it out: the first card has it.
- **One line under the places a search finds** (**new**): "Each risk is the forecast for sewage pollution, not a safety
  check." The words are **already decided**: the lists of low-risk days carry the same line.
- **On a phone the five days name their last two rows, "Water, est." and "River level"** (**new**), inside the first
  column. The row names had been left off phones, so a river level of "High" stood alone under a pollution level of
  "Moderate". The table is 28 px taller where both rows show.

## The first seconds on a slow phone (25 December 2026)

Measured in Chrome slowed to a cheap phone on a weak signal: a built page is readable in 1 to 2 seconds and answers a press
after 5 to 6. In between, a press did nothing and words typed in Home's search were wiped.

- **A button pressed early is kept and pressed again once the page works** (**new**). It fades meanwhile. Only the last
  press is kept. Save keeps its own way (**already decided**, 21 December), so it never takes a place off.
- **Home's search keeps the words, the keyboard and the place on screen** (**new**): while the field is in use the built
  Home stays and only the results are filled in. Home is drawn afresh once the field is left empty.
- **A link to Plan, the map or Saved says "Opening…"** (**new**), where it had shown Home first.

## No time for spill water to clear (25 December 2026)

- **"It is not known when the water from the spills upstream will have passed here"** (**reversing**), on a place's page and
  in the alerts. It had said "should have passed and died off by Saturday 15:18", a choice of 16 October
  (`docs/REVIEW-2026-10-16.md`, G7). The time rests on one river speed that has not been measured, "died off" overstates
  it (90% of bacteria take 72 hours in the model), and a spill still running was taken to stop at once
  (`levels.js`, `clearWords`).
- **The cards to share and "what changed" drop their clearing time too** (**reversing**).
- **A later low day is still not offered before that time** (**already decided**). It only holds an offer back.

## Shorter long pages (25 December 2026)

The long pages were measured on a phone (390 by 844 px). The worst were long because they listed or said things twice.

- **Accuracy.** The two simple rules and the results by company are under the first figures, and no longer a second time
  under "In short". On a phone the "On this page" list is left out, because the folded sections below it are the same
  list. The data credits are in a fold. Every result is still on the page, the unfavourable ones among them. (reversing:
  the 10 November and 11 October lines in "In short")
- **About and For organisations.** The warning figures are the two shares, how many days they cover, and one comparison:
  the share of spills warned of at United Utilities and at the other companies. The counts, and which spills each model
  learned from, stay on Accuracy. (reversing)
- **"Misses most spills".** For organisations said "many" at the top and "most" further down. It now says "most" in both,
  as About and Accuracy do. (new)
- **Data files and the model scorecard** fold their sections on a phone, as Method and Accuracy do. (new, as already
  decided for those two on 4 December)

## Which companies the spill model learned from (23 December 2026)

Since 15 December the live-status switch publishes, where an overflow's readings are complete, a model fitted on all
nine English companies' 2024 records. The pages still said it had learned from United Utilities alone. **Reverses** the
21 December wording of the evidence line and the 11 October wording of the warnings, only while the switch is on
(`warning_table.live_status`); with it off the pages read as before.

## A first visit from a phone: search, the sea and the headings (25 December 2026)

Looked at as someone who has tapped a link. "Cornwall" found one beach, Seaton (Cornwall). "Kent" answered for Kentrigg in
Cumbria, "Wales" for a village by Sheffield, "Hull" for Hullbridge in Essex and "Perth" for Perthy in Shropshire.

- **A county, a country or a coast typed on Home is answered with a link to its beaches** (**new**), opened at that coast.
  Where the name is also a town's (Cork, Swansea), the town's own answer follows it.
- **The largest town of a name leads, by the map's list of towns** (**new**), and a place whose name only starts the same is
  dropped once a town is typed in full. "Newcastle" is Newcastle upon Tyne first. A county with no answer says nothing was
  found, not a village. Of the 3,673 names on that list, 266 were answered with a place over 25 km away before, and 8 after.
- **"Bathing waters with no pollution forecast"** (**reversing** "Bathing waters SwimSignal does not forecast"): the rows
  under it give a wave forecast.
- **A tap on the open sea, over 60 km from anything listed, no longer zooms the map in on blank water** (**new**). It says
  "Nothing is listed near there."
- **"The level here is the same every day" goes where there is no level** (**new**), as at Buttermere.
- **About's opening says there are beach pages, and that they get no pollution forecast** (**new**).

## River levels stay when the Environment Agency refuses one update (25 December 2026)

At 18:23 on 25 December the Agency answered HTTP 429 ("too many requests") to the build, and every place in England lost its
river level. Why it refused is not known.

- **The last good reading stays for up to 6 hours, with its own time** (**new**). The row already prints when a reading was
  taken and how long ago (**already decided**), so no word on the page changes. After 6 hours the row goes, as before.
- **A kept reading never makes "rising fast"** (**new**), and the build asks the Agency for nothing more about that gauge.
- **After a 429 the build waits a minute before its one second try** (**new**), or as long as the Agency asks, up to 90 seconds.
- **Flood warnings are never shown from a kept copy** (**already decided**, unchanged): the page says they were not checked.

## The national flood list stands in for a place's own search (25 December 2026)

In the 20:24 update on 25 December the Environment Agency gave its national list but left 48 of 144 places' own searches
unanswered, so those pages said "not checked" while the list held 14 alerts in force.

- **A place whose search goes unanswered is checked against the national list and the outline of each area on it** (**new**).
  The rule for which alert applies is the same (**already decided**), so the page's words do not change.
- **If any area in force has no outline, the place stays "not checked"** (**new**): that area could be the place's own.
- **The record says "None of the flood alerts or warnings the Environment Agency listed as in force was for an area within
  10 km"** (**new**) where that check found none, since the Agency's own 10 km search was not the source.

## A flood check that failed says so (25 December 2026)

The redesign's place page never carried over the quiet line of 16 October ("River high and flood alerts"), so a check the
Environment Agency did not answer looked the same as no warning in force.

- **"Flood warnings not checked for this forecast. See the Environment Agency."** (**already decided**, restored) under the
  figures in "In the water", in the muted size, on every day's view. Never in the answer, where in bold it read like a
  hazard. The row for an alert that could not be matched to the place comes back with it.
- **"Flood warnings are not checked for places in Scotland. See SEPA."** (**new**) at every place in Scotland. The Agency's
  service covers England, so its empty answer there says nothing.

## A place's page says each thing once (25 December 2026)

A place's page on a phone was over 14 screens long. The same river reading was printed nine times on the Burnsall page.
A repeat makes a page longer without telling the reader more, so each fact now has one home.

- **The river's latest reading** is in the "River level" row of "In the water". The chart's section below it no longer
  prints it again. (reversing: the chart's section had its own line since it was made)
- **"Since the highest reading"** is shown only where the river or lake went above its usual range in the week. Where it
  never did, the figures under the chart say the same. The line that a level is not a measure of water quality stays in
  both cases. (reversing)
- **The "Predicted" box** keeps the day, what the forecast is worked out from and "Not a safety check". Its list of the
  day's rain, river, water and air is one tap away, because the five-day table above has the same figures. (reversing)
- **"All of Friday"** in the hourly part no longer repeats the day's risk and water temperature. A day with no risk
  forecast yet still says so. (reversing)
- **"Since yesterday"** gives the change in river level, not both readings, and leaves out rain where "Rain day by day"
  is on the page. (reversing)
- Warnings, official advice, the cold-water advice and the last water test are unchanged. (already decided)

## Irish pages stay when the EPA does not answer, and say since when (25 December 2026)

The Environmental Protection Agency has refused the build (HTTP 403) since 14 December. The pages of all 243 waters would have
been removed on 13 January, 30 days after the list was last read.

- **The pages stay to 31 May 2027** (**new**), the day before the next bathing season, on the list of 14 December. The places
  do not move, and the ratings carry their year. A copy of the list is committed, so a build that lost its cache keeps them too.
- **"SwimSignal has not been able to read the EPA's list of restrictions since 14 Dec 2026, so one may be in force that is not
  shown here. Check beaches.ie before you swim."** (**new**) once a day has passed without them. One missed build keeps the
  older sentence, "could not be read for this build".
- **Restrictions are never shown from a kept copy** (**already decided**, unchanged).

## Plan leaves out waters closed to paddlers, and lists say when a beach is rated Poor (25 December 2026)

Walked through as a first-time paddleboarder and a parent. Plan with Paddleboard chosen, from Grasmere, put Rydal Water first, where
boards are not allowed. Scarborough's South Bay was listed in search with its waves and no word that it is rated Poor.

- **With Kayak or canoe, or Paddleboard, chosen, Plan never suggests a place where they are not allowed, where permits are suspended,
  or where the owner does not encourage them** (**already decided**, `dayplan.js`; the redesign had not carried it over. It read the words of one
  fact). It is a mark on the guide's own fact now, `no_paddling = true`: Rydal Water, Brothers Water, Farleigh Hungerford and Colwick
  (not allowed), Buttermere and Crummock Water (suspended), Loweswater (not encouraged).
- **Those within reach are listed apart, "Boats and boards not allowed or not encouraged", with the guide's words and whose they
  are** (**new**, in the form of "Swimming advised against or not permitted"). One picked by the reader stays, with the rule on it. None is
  given as a finish downstream. "Every place within reach" says it on the row. A swimmer's plan does not change.
- **The first suggestion and plan B give the rule for boats and boards, or say SwimSignal has not found it** (**already decided** for
  the older list, `outingActLine`: "no guide is not a no"). With Rydal Water gone, Grasmere's first suggestion can be Elter Water,
  where no rule is known, and saying nothing would read as a yes.
- **"Rated Poor in 2026" is on every row that names such a water** (**new**): search, Plan, Saved, near a place, and the Beaches page.
  Plain ink, before the waves, no colour and no order (**already decided**, "A beach rated Poor says what that means"). The advice
  against bathing that goes with the rating stays on the water's own page, with its dates.

## Plan does not suggest a place that is closed for winter (25 December 2026)

On Christmas Day, Plan's first suggestion from Hyde Park was The Serpentine, where the last public swim of 2026 was on 24 September.
From Hampstead it was the Mixed Pond, open April to October.

- **A place is never suggested on a day its guide says it is closed to swimmers** (**new**). Six guides give a season: the Mixed Pond,
  The Serpentine, Cotswold Country Park, Farleigh Hungerford and both Rutland Water places. The days sit on the guide's own fact.
  Cotswold Country Park and Rutland's Sykes Lane give no opening day for 2027, so they stay out until the guide is changed.
- **It is listed apart, "Closed to swimmers on this day", with the guide's words and whose they are** (**new**, in the form of the
  lists for advice and for boats). One the reader picked stays, with the words on it. The full list says it on the row.
- **In season, the suggestion carries the same words** (**new**). The guide is the only source.
- **A place open only to some, or only for sessions, is suggested with that said** (**new**): Henleaze Lake, Colwick, Farleigh Hungerford
  and the Ladies' and Men's Ponds.
- Search, the map and a place's own page do not change. The guide's words are on the page already.

## Warleigh Weir carries the warning of those who manage it (25 December 2026)

Plan suggested Warleigh Weir first from Bath, while the Warleigh Weir Project's words were in a closed section near the foot of the page.

- **The project's warning stands above the forecast, as local advice** (**new** for this place; the notice itself is **already decided**,
  "Where someone says not to swim (22 December 2026)"). It is a warning, not a ban, and the notice says so.
- Plan, today's suggestions and automatic posts leave the place out, as for every place with such a notice.
- **About opens on Grantchester Meadows** (**reversing** "About on the wide frame", 5 December 2026, which chose Warleigh Weir). An
  example with no warning on it would hide the one its own page now carries. A test keeps such a place out of that slot.

## Dangers in the water stand above the forecast (26 December 2026)

Warnings at some places sat under "The place", where a phone reader had to open it to see them.

- **One short line, "Danger in the water", stands above the level, with its source linked** (**new**). It takes the slot and the look of
  a notice from a council or owner. Where a place has both, they share it: the advice first, then the danger.
- **It changes nothing else** (**new**). A named danger is not advice or a rule, so the level, Plan, search and the map are as they were.
  The notice does not say "follow this".
- **No page mentions a death** (**new**, Ethan, 26 December 2026). Three guides did (PR 1259), as did two older ones. Each now says
  what its source says is dangerous. A test holds this.
- The line is written on the guide's own fact (`danger`, guides/README.md). Where a source speaks of lakes or lochs in general and
  not of the place, the fact says so. Eight places had one, and seven more got one on 1 January 2027. A place without one has not been shown to be safe.

## A link to a live webcam (26 December 2026)

Behind `DIPCAST_WEBCAMS`, off: [WEBCAMS-2026-12.md](WEBCAMS-2026-12.md).

- **A "Live webcam" row, first under "In the water", at 24 places** (**new**). It names who has the camera, what it shows and
  the day it last worked. On a lake or river it is on today's page only.
- **A link only** (**already decided**, rule 8): no picture or player of anyone else's on our pages.
- **"No picture" after one failed check, and no row after two or after 21 days without a check** (**new**).
- **"It cannot show pollution"** stands beside every link (**new**), so a clear picture is not read as clean water.

## A lake's year from space (26 December 2026, off until switched on)

The satellite picture on a lake's page becomes a main feature. **New:** a "From space" section above "In the
water": one wide picture with the place ringed, the clear pictures of the last twelve months, full screen. **Reverses**,
on those pages only, the 96 px thumbnail in today's conditions, which was too small to read. The pictures stay what
LAKE-SATVIEW made them: a picture of a day, never a measurement or a word about the water. Record:
[LAKE-SPACE-2026-12](LAKE-SPACE-2026-12.md).

## A seaside town's own beaches come first, and Plan finds Scottish towns (25 December 2026)

Walked through as first-time visitors. Forty seaside towns were typed on Home. At Margate, Poole, Tynemouth, Southend and Morecambe the
town's own beaches were one to three phone screens down, under river places miles away. Plan found no Edinburgh, Glasgow or Inverness.

- **A beach found by the town's name counts as near when Home puts the nearer kind first** (**already decided**: "The waters go above
  the forecast places near a town when one of them is the nearer"). It had no distance, so where every near beach carried the name
  the rule could not hold.
- **Plan's start reads Scotland's towns too** (**new**), from the file the wider search already uses, once something is typed there.
  They sit among England's and Wales's by size. A name used in both says ", Scotland".

## A drawn map under Around here (27 December 2026)

"Around here" on a place's page was plain distance rings, which say nothing about where the water or the streets are.
It now sits on a small map of the real ground: water, woods, parks, buildings, roads, paths, the railway, and the names
of the water and main streets, kept quiet so the signs for the pub, toilets and so on stay the clearest thing.

The maps are drawn once, by `scripts/make_around_maps.py`, into `data/raw/around_maps.json`. The build copies a place's
map into its own file and `preview/app.js` draws it as SVG. No map service is called when a page is read, and there is
no key or cost. A place's file grows by about 4 kB compressed, 8 kB at most. Without a map, or if the marked point has
moved more than 25 m since the map was drawn, the page keeps the rings. Where the marked point is more than 40 m from
its water, the dot is labelled "Marked point" and the text under the list says so.

Not done: the maps are not updated when the ground changes, so rerun the script about once a year and when places are
added. Not checked on a real phone or with a screen reader; the drawing is hidden from screen readers, and the list
beside it carries the same places.

## Alerts: once more from high to very high (25 December 2026)

Someone told that a saved spot was at high risk heard nothing more that day if it went to very high. Ethan chose a second
alert. The Alerts tile, the email sign-up and the email privacy text now say "at most once a day for each, and once more
if it goes from high to very high risk". The second alert has the same words as the first: the spot's name, its headline
and what to do. At several spots its title is "2 of your saved spots are now at very high risk". A level that goes back
and forth sends two alerts at most in 20 hours (`push/README.md`, "A second alert, from high to very high").

## No level for today without today's rain (25 December 2026)

A place with no rain data for today could read "Low risk", because only the spills reported now and tomorrow's rain were
left to judge it by. It now reads "No forecast for today", with a worse later day still named after it. A raised level
stands, because the missing rain could only have raised it further.

## A spill whose monitor went offline still counts, and the page says so (25 December 2026)

A monitor that went offline during a spill gave no end, so the spill left right now's level at the next build. At Devil's
Bridge on 25 December that left the page on moderate where the site's own rule gives high (docs/OFFLINE-SPILLS-2026-12.md).

- **It counts as ending when it was last known to be running, then for 48 hours after its water has passed** (**new** for these;
  **already decided** for every other spill). It cannot hold a level up for as long as the monitor stays offline.
- **"Monitor offline. It went offline during a spill that began 00:26 GMT on 25 Dec."** (**new**) on the overflow. If the
  monitor is back: "Not discharging. No end was given for the spill that began ...".
- **"1 spill upstream has no reported end, so it may have run on unseen. It still counts here."** (**new**) with the count of
  overflows. It is not counted among the spills that ended or the monitors that report.
- **River pages list a spill in the last 48 hours at a monitor that is offline now** (**new**); they left it out before.
- **A beach's page counts it too, among the overflows that reported a spill, and says "reported a spill that began 12:05 on 25
  Dec. When it stopped is not known"** (**new**). Meols said "None reported" on 25 December.

## Choose where to swim (25 December 2026, off until Ethan switches it on)

A full-screen map at `choose/` that starts from the question, not from the forecast: where from, which day, and what wind, waves,
rain and pollution you would accept. Cards come nearest first. The switch is `DIPCAST_CHOOSE_MAP`; off, nothing of it is written or linked.

- **It is a page of its own, and the Map button still opens Map** (**new**; the four tabs are **already decided**, "Four tabs on a
  phone"). Only Map has the overflows, the live reports and a forecast for any point. One line on Home, Plan and Map leads to the new page.
- **It makes no figure of its own** (**new**). `scripts/choose_map.cjs` reads the files the build has just written and takes the levels
  from levels.js, so it asks no provider for anything. For all 144 listed places on every day shown, the levels, positions and places
  left out were compared with Map's and Plan's, at eight times of day, and none differed. The first comparison did find a fault:
  after midnight and before the next build, 13 places read too low, because overflows running now count only towards the reader's
  own today. Each such day now carries its own answer (`turned`), and a test holds it.
- **It never offers a place where swimming is advised against, or that is closed that day** (**already decided** for Plan). It calls
  Plan's own `planAdvised` and `planClosed`. Without them no map is written, and the address opens Map.
- **It also leaves out a bathing water with official advice on its page, and a Poor one from 15 May to 30 September** (**new**, and
  stricter than Plan, which still lists a Poor water with its rating).
- **Places left out are counted and listed with the reason, and stay on the map in grey** (**new** form of Plan's lists). Their page
  here has no Directions button.
- **A card carries the worst notice in words** (**new**): closed, advice, a danger in the water a guide names, a flood alert, a Poor rating,
  or terms. The line is the guide's `danger` (PR 1263). No card mentions a death (Ethan, 26 December 2026). A place without a
  line has not been shown to be safe.
- **No score and no "best"** (**already decided**). The order is distance. A place with no figure for a limit is counted apart, not
  passed. "A place that fits is not a promise that it is safe" stands above the limits.
- **Up to three side by side, no order of merit** (**already decided**, "Up to three places side by side, from Plan").
- **Rain, wind and gusts are read from 9am to 4pm; waves are the site's 7am to 7pm highest, today and tomorrow only** (**new** hours;
  the wave limit is **already decided**).
- A position from "Near me" is used on the device for the distances, and is neither kept nor sent.
- Checked in Chrome and in WebKitGTK, Safari's engine, at 390, 320 and 844 px wide. That is not an iPhone.

## A guide to one region's waters (25 December 2026)

For someone choosing where to swim, with the Lake District first. On since 27 December 2026 (`DIPCAST_REGION_GUIDES`), with Scotland beside it.

- **It is built round lakes and what matters to the reader** (**new**): no motorboats, a bus, toilets, an accessible path,
  a good or excellent rating, no overflow found upstream. A choice dims the lakes without it on the map and takes them out of the list. The
  address keeps the choices. Ratings and overflows are read from the build's own data, never typed into the guide.
- **Nothing ranks the lakes** (**already decided**). They run from the largest with the most ways in to the least known.
  Orange marks what the reader chose and nothing else.
- **A real photograph of the named lake, a white serif heading and dark glass** (**new**, for guides alone). This is the
  launch pictures' look (Ethan, 25 December). The serif is Newsreader, cut to 12 kB, and only these pages load it. It
  **reverses** "one family" (page.css, `--font-display`) for the guides' headings and nowhere else.
- **On a phone each lake's ways in start folded**, with today's level on the fold (**new**). Open, the page ran to 19 screens on a phone, and folded it runs to 14.
- **A shore is in only where an official page shows a way to the water** (**new**). At Brown Howe and Wastwater the page
  gives the car park alone, and the guide says so. A notice that
  restricts swimming, advice against it or a poor rating takes a shore out. The page names the poor site instead.
- **A reported death in the water is said on the page** (**new**): the place and the year, no name, the source, above the fold.
  Where it happened at the shore itself, a person should ask first whether the guide shows that shore at all.
- **A region with its own rules gets a rules section** (`[[rule]]`), linked beside the first button (**new**). A right of access is
  never worded as a statement about the water.
- **Spill days by month carry "This is not a test of the water"** (**already decided**), and a level never stands without its
  day. No reading from 2026 is used for the usual water temperature or rain.

## The Water Field Guide (field-guide/, 27 December 2026)

Three drawings a reader can change, for someone who wants to know how the water works. On since 27 December 2026 (`DIPCAST_FIELD_GUIDE`). The pages use the site's header, foot and `page.css`; `guides/field-guide/guide.css` adds only what the drawings need. The river, town and lake are invented and each page says so.

## Discover (27 December 2026)

On since 27 December 2026 (`DIPCAST_DISCOVER`). The guides could be reached only from the foot of
spots.html, which Home does not link. discover/ gathers the region guides, the Water Field Guide, the ways to
find a place and the data pages, and links a page only when the build has it. It has no level and makes no
request. With the switch on: Discover is in the header and the phone's bar, and Home has a Guides block under its
first photographs. In the prose pages' phone bar Discover takes About's place, which changes "About in place of
More" (8 December 2026); About stays on Home's header, in the header from 960 px and in every foot.

## Tide times from more gauges (28 December 2026)

On since 28 December 2026 (`DIPCAST_OWN_TIDE_GAUGES`). 12 gauges run by England's regional coastal programmes and the
Irish Marine Institute, each with a tide fitted to its own readings from June 2023 to May 2025. On the 12 months to May
2026, which the fit had not used, each gave high water typically within 8 minutes and 9 times in 10 within 20, inside the
bar of 15 and 30. Four gauges failed (Swanage Pier, Lymington, Kinvara, Castletownbere) and withhold times near them.
The section is the one in "Tide times at the nearest gauge": the gauge's name and distance, never the beach's time. Its
note says the times come from the gauge's own readings and leaves out the sentence about carrying a correction 10 km,
which was not tested for these. Readings: GESLA 4.1 (CC BY 4.0), from data under the Open Government Licence v3.0
(regional programmes) and CC BY 4.0 (Marine Institute).

## Windermere's reading (28 December 2026)

Code: `src/dipcast/lake_outflow.py`, `waterTemp` in `preview/model.js`. Tests: `tests/test_lake_outflow.py`,
`tests/site_lake_outflow.test.cjs`.

- **Six Windermere places show a reading in place of the estimate** (**reversing**, on this one lake, "lakes have no sensor
  in the water"). It is the Environment Agency sensor at Newby Bridge, where the lake flows out. The build already reads it.
- **The page says how close it came** (**new**). Against UK Centre for Ecology & Hydrology samples on the same days, April 2017
  to November 2023, the sensor's daily average was within 1.19 °C in the south basin (123 days) and 1.45 °C in the north (118
  days), 9 days in 10. The page rounds these to 1.2 and 1.5.
- **When the reading is over 24 hours old, the estimate returns.** The estimate and its log are unchanged. The reading is not
  kept with a logged swim, because it was not taken at the swimming place.
- **The five days keep the estimate and point to the reading** (**new**): "go by that first". The two can differ by a degree or two.

## Sea temperature measured at a buoy (28 December 2026)

On since 28 December 2026 (`DIPCAST_BUOY_TEMPERATURE`, `src/dipcast/buoy_temp.py`). A beach with a regional wave buoy within
25 km by water gets a tile with the sea temperature that buoy measured, the buoy's name and distance, the time and how long
ago it was. Up to six hours old, because the sea's temperature moves slowly (0.45 °C or less over six hours 9 times in 10 at
37 buoys, 14 to 27 December 2026; winter only). It sits beside the modelled figure and does not replace it. No tile where the
Cefas buoy tile already gives a temperature. Wave heights from these buoys are not shown: the readings arrive too late for
waves. The build waits at most 30 seconds and stops asking after three failures.

## Check, plan, detail: a place's page in three depths (29 December 2026, for Ethan's review)

Ethan's brief: a ten-second check, a sixty-second plan, then the scientific deep dive, keeping the Waterline look.

- **Figures under the level** (**new**): water, wind with gusts, and the river or lake level, each with its kind or the time it
  was read. They are the page's own figures (`answer`, the day's weather, fivedays.js on a later day). A water with no gauge
  has two. "cold" under the water figure goes to the RNLI's words.
- **On a phone the photo is shorter and the five days' rows tighter** (**reversing** the heights of 5 and 11 December), so each
  day's level word stays on the first screen at 390 x 844. At 375 x 667 the level words were below the screen
  before and still are; less of the five days shows there than before.
- **Plan your swim** (**new** heading and order): the hours, what changed, your day and alerts, today's notes, reviews, around here.
- **The detail** (**new** heading and order), below the water: predicted and measured, in the water, how today compares, why this
  level, history. Nothing is removed or folded that was open before.
- Two buttons under the advice, "Hour by hour" and "The detail", go to those parts.

## Saved beaches side by side (29 December 2026)

On since 29 December 2026 (`DIPCAST_BEACH_COMPARE`). Planning a sea swim at Hove for a Saturday showed little: Saved listed each
beach's waves for today and tomorrow only, and Plan's beaches for Saturday were bare names. With the switch on, Saved has a
table with one column a saved beach and a day to pick: waves, wind, sea temperature, high water, official rating and, for
today, the sewage overflows near it, with any official advice above. Plan's beaches gain the chosen day's wind. Every figure
is from `water/quick.json` and `water/index.json`, which the site already publishes. Waves stay at today and tomorrow. No
beach is ranked. Test: `tests/site_preview_beach_compare.test.cjs`.

## Compared with your last swim (29 December 2026)

On today's page of a place, first under "Plan your swim": water, wind, rain and, at the same place, river level,
beside what the swim journal kept with the reader's last swim (`DIPCAST_SWIM_COMPARE`; `preview/model.js`,
`swimCompare`). On only where a swim before today kept a figure. The journal now keeps the day's strongest forecast
wind as well. A water gap no bigger than the estimate's usual error reads "Too close to tell"; wind under 3 mph, rain
under 2 mm and river level under 5 cm read "About the same" (the last three set by judgement, not tested). No level,
spill or notice is compared: those are today's, shown above. Nothing is sent. Ethan: "Publish it".

## One bar, one Save, one blue for rain (25 December 2026)

The app pages (Home, Plan, the map, Saved, river and lake spots) and the built pages (beaches, whole rivers, the lists,
About) drew the same control in different ways. Each now follows the app pages.

- **The bar at the foot has Home, Discover, Plan, Map and Saved on every page** (Discover joined on 27 December; **already decided**, "Navigation", 19 December,
  which the built pages had not followed). About stands in the header on every width. On a page reached from About, it is
  marked there.
- **Save on a beach is the river page's button** (**reversing** the outlined pill): the bookmark, on white, with 12 px
  corners. Saved fills the bookmark.
- **The beach search has Home's orange magnifier and 12 px corners** (**new**). The map's stays grey: it sits among
  other map buttons.
- **The beach's day buttons have 12 px corners** (**new**), as Plan's do. The hourly weather says "Today" for today, as
  Plan and the map do.
- **Rain is one blue on light and one on dark** (**new**): `#4f88b0` and `#7db4d8`, the two Waterline already had. The
  two shades that part past rain from forecast rain in "Rain day by day" stay, since the difference is the point there.

## Each thing said once, in its place (29 December 2026)

A read of about 35 live pages at 390 and 1,366 px, asking of each part what it is for. It joins the three drafts of
25 December with the changes below.

**Home**

- **Near me, Beaches and By conditions stand under the search** (**reversing** Plan and Map there, 22 December): the
  header and the bar at the foot already have Plan and Map on the same screen.
- **With nothing saved, today's count by area comes before the offer to save a place** (**new**). The count answers a
  question. The offer asks for something. With places saved, the order is unchanged.
- **Guides stand on the dark water** (**new**): on the light ground they cut the water in two.

**A river or lake place**

- **No line under the five days when there is no review or note** (**reversing** "No visitor reviews yet. Be the first"
  and "Been here today? Tell other swimmers", 22 December). The sections below say the same and have the form. A Reviews
  button beside Hour by hour and The detail now leads there. With a review or a note, the line shows as before.
- **Today at the water and Reviews stand side by side from 960 px**, and History has two columns (**new**).
- **"Weather" replaces "Above the water"** (**new**), a plainer name. "Most at low risk" is "Best day along the river".
- **Samples by a river group are given once**, in The last water test, with a link to the full table (**new**). History
  repeated them.
- **Missing figures are still said**, with "That is a gap, not a good sign" (**already decided**).

**A beach**

- **The weather by the hour follows Water quality** (**new**): it was below the wildlife, about six phone screens down.
- **Nearby and More waters are one part** (**new**).
- **The credits stay in view** (**already decided**, their licences ask for it) in smaller type (**new**).
- **"Now" gives its hour** on the waves picture and in the tide's stream tile (**new**). The picture is for the start of
  the hour and the tile for the last ten minutes, so the two gave different speeds, both called "now".

**The map, Your swims and Choose where to swim**

- **On a phone the map opens with every listed place clear of the controls** (**new**): the south coast was under the
  card. The card says what a number on the map means.
- **Your swims and Choose have the site's mark and header** (**already decided**, "Two sites", 1 October). Your swims links
  back to Saved.

**Every app page**: the folds at the foot have the site's chevron, not the browser's triangle (**new**).

Seen and left: Choose where to swim opens on a phone with Devon and Cornwall under its card. A lake whose water is
measured can show a different estimate in the five days (Windermere).

Not checked: Safari, a real phone, a screen reader.

## Date alerts: fewer messages (31 December 2026)

This reverses "again each time its level changes" from the alerts for a date (The day it is forecast low, and
the sections on the organisers' page and a plan's outing). A level often moves back within hours, so a message for
every change was often out of date by the swim. The Worker now sends the first forecast for the day, then:

- a move to or from high or very high (or between the two), once a day, at the first build from 18:00 UK time;
- a rise to high or very high for today or tomorrow, without waiting, so a warning is not held past the swim;
- a change of official notice, without waiting, as before.

A move between low and moderate sends nothing. The rule is `push/src/dates.js`; `push/README.md`, "Alerts for a
date", has the detail and the deploy step. The words follow it:

- Organisers' page and a plan's outing: "... moves to or from high or very high ... Risk changes are sent once a
  day, from about 6pm. A rise for today or tomorrow, or a notice change, does not wait."
- A raised spot's button: "Alert me if Saturday turns high risk". It was "if Saturday's forecast changes", which
  would now promise a message for low to moderate.
- The preview's watched day: "Notify me about high risk on Saturday".

**Not checked:** the words on a real phone with alerts on.

## Search finds river pages (31 December 2026)

A swimmer asked about the Ouse and the Foss in York. Both had river pages, and no words typed into the search led to
either: the search read places, towns and bathing waters, never river pages. On the live list of 498 river pages, a
search for a river's name linked to its page for none of them; 49 could be reached through a listed place on them.

- The build writes `river/find.json` (`river_pages.find_index`): each page's name, length, overflow count and a point
  about every 2 km down the river. Home, the map and Plan read it with their first search.
- A river's name finds its page. Two rivers of one name are all listed, and the town in the title, or a town on the
  river, picks one ("Ouse York", "Ouse Selby").
- A town or a postcode lists the rivers within 4 km of it, "Rivers at York".
- Listed places that match go first and rivers second, whatever is typed (**reversing** "a river's name goes above the
  places": the two lists swapped sides between "river ous" and "river ouse", which Ethan saw on 31 December).
- Among the places, those on the river typed, or whose name starts with it, lead; then others with the words; then
  those found by area alone. Among equals a place where swimming is advised against or not permitted comes after the
  rest, with its notice (**new**). A level never moves a result.
- With three places or more and a river of that name, the river's page is linked above the places (**new**), so it is
  in reach on a phone. Where more than eight places match, the heading says how many of how many.
- The river page for the Sussex Ouse is titled "River Ouse (Sussex)", as its listed place is. Its address is unchanged.
- A row gives no risk level: the river's page does.
- Where nothing matches, the page links to every river, the map and the request form.

## Alerts that can be found (31 December 2026, new)

- **The weekly note's tick shows before alerts are on** (**new**). It is sent when "Turn on alerts" is pressed. Ticking it
  alone asks the browser for nothing.
- **What is sent is closed, below the controls** (**reversing**, for this one fold, "no fold inside a sheet"). One line
  above the button says what pressing it sends. The full words are unchanged.
- **Saving a place offers alerts** (**new**), where they are off and can be had.
- **On an iPhone in Safari the Home Screen steps come first** (**new**).

## A page not saved for offline says so (31 December 2026, new)

Offline, a page the device had not kept was answered with Home: the address said beaches and the screen said Home. It now
says "This page is not saved on this device", with links to Home and Saved places and a button to try again. Home, Plan,
Saved and listed places still draw from the saved copy, as before.

## Text follows the browser's text size (31 December 2026, new)

Font sizes and line heights are in rem (16px is 1rem), so a larger text size set in the browser makes the words larger.
At the default size nothing changes. Map and drawing labels stay in px. An iPhone's system text size does not reach web
pages this way; pinch and the page zoom work as before.

## A low E. coli figure at a water rated poor (31 December 2026, new; partly reverses 17 November)

At a river water rated poor, the level is high every day from the rating, but the estimate's own row could still show
a green "low on its own" and "That is lower than usual here." Where the figure there is in the low or moderate band
(under 25%) in season:

- The figure stays. No band word, colour or scale beside it (the row, the older tile, the organisers' page, the record).
- "Lower than usual" and "about usual" are not said. "Higher than usual" stays. This narrows "Higher or lower than
  usual, at river spots" (17 November 2026) at these waters only.
- It says instead: "Do not take a low figure here as good news. Samples at waters rated poor have been over 900 on
  days with estimates like this."
- The level, the figure, the cut-offs and the frozen cut-points do not change. The winter word is not touched.

### "I was here", for people who only walked by (31 December 2026, a draft until approved)

- **One button** (**reversing** the two above): "I was here today". Someone who walks the bank every day may be a more
  regular reporter than someone who swims once a month.
- **First question** (**new**): what did you do: visited, paddled or swam. Nothing is chosen for them.
- **"Not sure"** for how it looked (**new**), so nobody has to guess. It is not sent.
- **The top button** reads "I was here" and asks: tell others what you saw, or just log my swim.
- Paddled, like swam, is never in the line under the five days and is not shown where swimming is advised against.


## Weeks with no low day (31 December 2026, new)

"Lowest pollution risk" could read as good news when every saved spot is high risk.

- **The weekly note** (**new**). Where the lowest level at every spot in the note is high or worse, the title is
  "High pollution risk, Friday to Monday" ("Very high" where every one is very high) and the first line is "No
  day in the forecast is below high risk at any of these places." Any other week keeps "Lowest pollution risk
  this week". The note is still sent in bad weeks, as before.
- **Saved's best-day line** (**new**). Where none of your spots is low on any day, it says "None of your 2 spots
  is at low risk on any day in the forecast." and names no day. Before, it named the first day as lowest even
  when a later day was moderate and the first was very high.

## Polish pass: no drawing for a missing photo, and smaller faults (31 December 2026)

Ethan asked for a full pass over prose, layout and UI, with screenshots of a York spot showing the drawn fells.

- **A place with no photo has no picture.** This reverses the 21 December premium pass ("the site's drawn fells,
  said to be a drawing, so the page keeps its shape"). Drawn as large as a photo, the fells read as a view of the
  place, and Clifton Ings in York is flat. The page now says "No photo of this place yet." under the five days, and
  the answer takes the whole width. 12 of 146 places had no photo (Clifton Ings has since got one). Home's cards and the list's thumbnails are unchanged.
- Two warnings in "Danger in the water" have a gap between them, and each source sits under its own.
- "Choose a lower day or spot" is now "choose a lower-risk day or spot". The meaning is the same.
- Past 30 overflows upstream, the small river line draws only those discharging: 156 quiet rings ran into one bar.
- On a phone's satellite map the credit is small light text on a dark ground, not a pale band under the day buttons.
- water/ (900 names) has a find box, and its nation links run in a row without numbers. Five official names held a
  backtick for an apostrophe ("Norman`s Bay").

## Polish pass, second round (31 December 2026)

Refinements from a page-by-page look. None adds a feature, and no level, advice or warning changes.

- **Place with no photo, laptop** (**new**): the level and advice on the left, the five days on the right, in place of one
  column stretched across the page.
- **Warning sources** (**new**): each source link is smaller and grey, so the warning reads first.
- **The reason under the level** (**reversing** the wording of 4 October on this line only): "Sewage has spilled upstream
  recently." in place of "Recent sewage spills.". The fold under it is named for what it holds ("About the spill water",
  "Other reasons for this level") in place of "More about this level".
- **River pages** (**new**): the opening is one sentence. The note on where overflows are placed sits under the river map.
- **Venue pages** (**new**): a tile about an age under which something applies is headed "Children", not "Age". Bray Lake's
  swim tile says the 250 m is unaided.
- **Search and Plan** (**new**): a river found is a two-line row, as a place is; Plan's area counts stay on the right.

## What a newcomer could not answer (31 December 2026)

Walked through in WebKit at phone size. Two answers were missing from the first screen.

- A place's level set by the rating, the E. coli estimate, a sample or algae now says so beside it ("High risk rated
  poor"), as a spill level says "from sewage spills". The reason's sentence stays below the five days.
- Plan's first suggestion can be a high-risk place, when nothing low is within reach. It now says so above the card,
  with the first day that has a low-risk place within reach, the nearest low-risk place on the day picked, and a button
  to look that far (`nxNoLow`). Places under advice, closed or barred to the craft are never counted.
- A place's page links "What the levels mean" (About). An iPhone's Saved page says alerts need the Home Screen app.

## A beach's daylight hours, and a spill in view (31 December 2026)

Ethan, 31 December 2026: the coast and beach pages are lacking next to the river pages. At 20:45 a beach's page led
with the waves at that hour, in the dark, and a spill 600 m away sat in a tile below the first screen. Code:
`coast_hours.py` (the script), `water_tiles.spill_now`.

- **The day's light in columns, above the picture** (**new**): waves and wind at up to six hours between sunrise and sunset,
  with high water in the line over them. Figures only, in ink. A column picks that hour, as the slider does. Hours gone by
  are left out. It answers "when", and leaves "whether" to the swimmer (**already decided**: no colour, score or word on
  whether to swim).
- **With no daylight left today the page opens on tomorrow** (**reversing** "opens on the hour now"). "Today" still reads it.
- **A line under the opening where an overflow near a beach reported a spill** (**new**), in England and Scotland, with the
  time of the last update and a link to the tile. No line where none did or the monitors could not be read, so no line
  never says the water is clean. Records of spills did not help tell when beach samples come back bad (**already decided**:
  "An English beach's page names the overflows that spilled"), so this is a fact about the overflow, not a level.

## A monitor that has read as spilling for weeks (31 December 2026)

Brighton Central's page led with an overflow that had read as spilling since 28 September. That is more likely a stuck
monitor than news, though we cannot tell which from the feed.

- **The cut-off is 30 days without a break** (**new**). In the Environment Agency's event records for 2024 and 2025
  (785,284 spills, gaps of an hour or less joined), 3,670 lasted over 7 days, 1,162 over 14 and 260 over 30 (0.03%).
- **Past it, the overflow is left out of the line under the opening** (**reversing** "said since that day", earlier the
  same day). The overflows tile and its sheet still count and name it, and say the monitor may be faulty. So a real
  spill of that length is still shown.


## A bolder top for beach pages (31 December 2026, draft)

A phone showed a band of empty space, the name and a paragraph about what SwimSignal does not do before anything useful,
and a laptop left its right half empty. Code: `water_tiles.bold_top`.

- **The name, the official advice, the picture, then the day** (**reversing** "one section above the tiles", 22 December,
  which put the whole opening above the section). On a wide screen the picture stands beside the words.
- **"No pollution forecast here"** (**reversing** "SwimSignal makes no pollution forecast here" on beach pages). Shorter,
  still the first line under the name, with the official page's link.
- **The picture says which hour its marks are for** (**new**), since it now comes before the day's buttons.
## A real photo at the top of busy beach pages (31 December 2026)

- **New.** Twelve much-visited beach pages show one photo (`water_photos.py`,
  `data/raw/water_photos.json`), with its year, "not today", the photographer and the licence. The satellite picture
  further down is unchanged. The twelve are a judgement of which beaches are well known, not visit counts.
- No photo where the page says advice against bathing or a raised risk (`water_tiles.advised_against`), so
  Scarborough South Bay (rated Poor) has none. A spill monitor's reading does not hide it.
- A band of 21:9 (16:9 on a phone), cropped by the browser. It sits below the warnings, so they stay on a phone's first screen. Where the page opens
  on the satellite picture and the day's figures (`bold_top`), the photo follows that section, so two pictures do not stack.

## A place's page: today first, the rest one tap down (1 January 2027, draft)

A river or lake page ran to about 10 phone screens. Nothing is removed.

- **Stays open**: official advice and dangers, the level, the figures under it, the five days, the reason and what to do,
  what changed since yesterday, alerts, save and share, the cold water words.
- **A line under the level** (**new**): "A forecast, not a water test." and, at low, "Low does not mean no risk."
- **One tap** (**new**): the weather by the hour, notes and reviews (**reversing** "reviews stand open", 22 December: the
  Reviews button under the answer still goes to them), getting there, your swims, water and level, the lab test and the day
  in words.
- **Explore** (**new**), at the foot: how today compares, from space, the river from the top down, parks, wildlife, research.
- **A low level beside an expected spill** (**reversing** 19 December's score in the sentence): "The model expects very
  little of it to reach here." (score under 5) or "Some of it may reach here, but not enough in the model to raise the
  level." (5 to 14). The score stays in Behind the level, which says it is not a probability. "1 of 100" read as a 1%
  chance.
- Beach pages are not changed.

## A level names its source, and a warning stays beside the days (1 January 2027, draft)

An outside review of the simpler pages said a large green "Low risk" and five green days can read as "the water is fine".
Ethan then found the result drawn three ways on three pages. On a river or lake page:

- Every level has one layout and one size: a line naming what it comes from, then the level. "Sewage pollution forecast"
  for the spill forecast; "Environment Agency rating: poor", "From a recent water sample" and so on where something else
  set it, and then the page does not call it a forecast. Places with no level use the same two lines.
- A warning or notice leads by coming first, in its box, with a larger heading. **Reversing** the smaller level on those
  pages, which drew a high risk smaller than another page's low one.
- A low day in the five days is a thin line and the word. Moderate, high and very high keep their filled blocks. This
  reverses the filled low days of the Waterline design.
- A place with official advice or a danger in the water has one line above the five days, the same on every page.
- Where the rating sets every day, one line above the days says so.
- The water and river rows are left out where no later day has a figure.

Not changed: Home, Plan, the map and beach pages. Their low marks are still green, and beach pages give no level.

## Swim hours on Choose where to swim (31 December 2026, off until Ethan switches it on)

## Swim hours on Choose where to swim (31 December 2026, on since 1 January 2027)

`DIPCAST_SWIM_WINDOW`. It joins "find my perfect swim" and "the swim window" into one phone experience: it is the
live Choose page with hours added, not a second planner.

- **A place fits if two daylight hours in a row are within the wind, wave and rain limits** (**reversing** "rain, wind and
  gusts are read from 9am to 4pm" while the switch is on). The rule is `preview/swimwindow.js`, taken unchanged from the
  held weekend pull request (#1191). Rain is added up over those hours only.
- **Pollution risk stays a figure for the whole day**, on its own, apart from the hours. Notices, advice and places left out
  are as before.
- **A card shows the hours and one bar an hour** (**new**): the bar's height is the wind, a blue foot marks rain, dark bars mark
  the hours that fit, never green, which on this page means Low pollution. With no weather limit set no bar is dark.
- **Water temperature and distance limits** (**new**). A place with no temperature figure is counted apart.
- **No "sheltered" limit** (**already decided**, 21 December): the evidence does not support it.
- **Two counts** (`finder`, `finderback`): first use on a device and use on a later day. No place, no figure.
- **Up to three places lead the row, each with the one way it differs** (**reversing** "No score and no \"best\"" in part:
  there is still no score and no place is called best). The reasons are nearest, lower pollution risk, warmer water by the
  estimate and more hours that fit. A place never leads if its risk is high or very high or not forecast (beaches have no
  forecast and can lead), or if a notice, a warning, a flood alert or a Poor rating is held for it. Fewer than three lead
  when fewer differ. The rest follow by distance, and the heading says a match is not a safety check.

## Photo share cards (1 January 2027)

Ethan asked that a shared link's picture be "beautiful, polished and impressive". This replaces the paper cards of
"A share picture for each water's page" and of the spot cards (**reversing a decision**: those carried the page's
figures in boxes on paper; in a feed they read as forms, and a figure in a kept preview goes stale).

- A spot's card is its opening photo (the guides' CC photos), its name large, and "Five-day sewage spill forecast for
  swimmers". A beach's is its photo, else its satellite picture, with its rating. A place with neither takes drawn water.
- Still no day's level (22 December 2026), and now no date: a plain level's words stand alone, in place of the
  forecast line (**reversing** "with when it was checked": apps keep the picture).
- A notice restricting swimming greys the picture under a red band; a danger in the water, a notice, or a raised risk takes
  an amber one. Neither card invites anyone in.
- The photo's title, photographer, original, licence and changes are on the card ("The photo's licence").
- Figtree and the brand teal. JPEG, about 80 to 190 KB.
- Code: `src/dipcast/share_art.py`, with `cards.draw_spot` and `water_cards.py`. Home's card:
  `scripts/make_share_image.py`.

## "Near" a town stops at 40 miles, and the search list is drawn once (1 January 2027)

- **Near a town.** Typing "Tenby" listed a river 58 miles away under "Near Tenby" (**new**). The list now holds places
  within 40 miles (`FAR_MILES`, as the days near a town use). Where none is, one line names the nearest and its
  distance. The wider search (`placesearch.js`) still goes as far as it must, and its heading then says so.
- **One list.** On a slow phone "York" first listed 16 places, the Yorkshire ones among them, then two once the towns
  file arrived. Before the file is read the words are now matched whole where word starts would add only an area's
  places, and the files are asked for when the search box is tapped.

## Discover: find water near you (January 2027)

Discover was a page of links. It now opens with a finder: "Use my location" or a town's name, then the
nearest places by kind of water (`discover/places.json`, made at build time). The location stays in the
browser. The page writes no level, so a copy kept for days stays true. A card says "Daily sewage forecast"
only where there is one, "Access not confirmed" or "Ask before you swim" where a place's own record does not
say yes, and "Water rated poor" or "Read the local advice first" where those apply. Before the reader asks,
it shows only rated-good official waters and venues, which is not a ranking. Three guides are made from
records the site already publishes (`discover_collections.py`): tested rivers and lakes, tidal pools, and
swims you can book. Headings on Discover and these guides use the region guides' serif (Newsreader).
