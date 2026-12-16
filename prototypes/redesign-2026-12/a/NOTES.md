# Prototype A: premium environmental intelligence

**The idea.** A calm instrument rather than a dashboard. Warm-white page, deep-navy ink, one ocean-teal accent, fine
rules instead of cards, tabular figures, and figures drawn like an edited scientific plate. Answer first, then the five days,
then the evidence. The map is a tool (`#/map`), not the front door.

**Identity.** The mark redraws the current icon (river, overflow dot, swim-spot ring) as a line drawing: a ring like
a gauge's bezel with the river crossing it. The level glyph is a four-step meter filled to the level, readable in greyscale, always beside its word. No monitored
overflow upstream is an open teal ring; no forecast is a grey dashed ring. Each kind of information has its own small
glyph and phrase (Forecast, Modelled estimate, Live monitor, Direct measurement, Official advice).

**Type.** Newsreader (display, pinned at optical size 32, weights 360 to 560) for names, levels and section heads:
an editorial serif gives the scientific-journal calm and a recognisable voice that is not the AI-site sans. Schibsted
Grotesk for everything else: a sturdy grotesk with real tabular figures. Two Latin-subset woff2 files, 85 KB total,
OFL in `fonts/OFL.txt`.

**Colour.** Page `#f6f3ec`, ink `#0e1b2c`, teal `#0b6c72`, freshwater blue for rain and river level. Level colours
are muted green, ochre, rust and brick, with darker text shades; red is reserved for very high, discharging
overflows, official advice and the stale notice. Dark mode is navy (`#0a1420`); map and charts read CSS variables.

**Strongest.** The place page: the answer on the first phone screen; "What is changing" in sentences; the five-day
figure with the member range; upstream table with the traced path; the past-levels step chart (Oura's sleep-stage
idea); samples on a log scale; the hydrograph. Frensham's official advice visibly outranks the forecast.

**Weakest or unfinished.**
- The home list is repetitive (rows of five "Low"); it should group by area or pick a day.
- Map labels collide close in; low-risk plates are faint at country scale.
- You-page "discharging within 10 km" alerts may be noise.
- No accuracy figures in the data, so "How the model does here" only states limits.
- No screen-reader test; charts have keyboard crosshairs but no table fallback. Phone days page is long.

**Found in the shared data and code.**
- `SS.changeSince` builds "No change since on Monday" (it puts `dayWord`, which returns "on Monday", after "since").
- `SS.changeSince` at a place with no monitored overflow upstream says "still no forecast in this update", because
  `now.nowLevel` is null there; it should say the teal words. I hide it for non-forecast places.
- `SS.plainName` only reads codes after a "/", so "NEAR SAWREY WwTW" becomes "Near Sawrey Wwtw storm overflow". Local fallback: `ovName`.
- Burnsall Thursday: score 36 lies outside its members' range (44 to 71); today's members are all 41 against 78.
- `SS_LEVELS` Wharfe readings run to 23:00 on 15 Dec, after "now" (22:54).
- Windermere: `now.discharging` 1, but two contributors discharge (one at 0.1% weight).
