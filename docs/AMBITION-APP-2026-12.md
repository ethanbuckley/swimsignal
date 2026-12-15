# SwimSignal all year: from the Research Lab to the forecast

Written 14 December 2026 against main `5aa67d2e`, for the ambition Ethan stated that day: move the Research Lab's
work into the forecasts, predict E. coli all year, use satellite data and machine learning, and give forecasts and
information around the clock, as a high-end swimming app. His reasons: buyer interviews and marketing.

This is a plan. It changes no verdict, frozen file, active window or the 2027 primary evaluation, and nothing a
swimmer is told. Public guidance keeps its full evidence bar ([workflow](RESEARCH-WORKFLOW.md)). Every step below
either rests on a test that has already passed or names the test that would let it ship.

**Sources.** The [register](RESEARCH-RECOVERY-2026-10.md); the catalogue (`data/research/research_catalogue.v1.json`,
109 entries); the Research Lab's ten exhibits; [DESIGN.md](DESIGN.md); the live site's `data/spots.json` as built at
13:30 UTC on 14 December (commit `ebec7c4`), read for what a place's page holds today; the repository variables
(`gh variable list`, 14 December). A figure called "live" was read from that file. A figure "from the code" was read
from the code and not seen on a page, because it is December.

**Two corrections to how the gaps were first described.**

- The winter switch is on. `DIPCAST_RIVER_WINTER_LINE` has been 1 since 13:27 UTC on 25 November 2026. Today 69 of
  the 93 river places carry the winter word on today's day (live).
- Lake places do show days ahead: 45 of the 48 have a five-day spill risk (live). What they lack from October to
  April is any E. coli word or figure, and every month they lack water temperature beyond today.

## 1. What the research has found, and where a swimmer meets it

### Passed on data it never saw

A frozen-model backtest on held-out years, or a read on days after the model was frozen.

| Result | What it passed on | On a place's page | Months |
|---|---|---|---|
| Lake E. coli range (lake-range-v1) | 962 lake samples, 2012-22: 78.9% inside its 80% range | Yes: likely reading and range, 18 lake places, five days | May-Sep |
| Lake "higher or lower than usual" | Order on 2012-22 at Windermere and Frensham; bench read 1 at 7 more lake bathing waters | Yes: a word, 16 lake places, today | May-Sep |
| River winter word (river-winter) | 2,754 October-April results 2012-22 at EA points: order 0.485 (0.393 to 0.525) | Yes: 69 river places, today only | Oct-Apr |
| Rain word where no overflow is upstream | 1,020 held-back winter results | Yes: 15 river places, today | All year |
| River order in summer (river-unseen) | 6,322 results at 59 EA points, 2012-22: order passes, range fails | "Higher or lower than usual" in season (#709, from the code) | May-Sep |
| Winter water temperature (W2) | Winters 2023-25 | Yes: every river and lake place | Oct-Apr |
| River water temperature, next four days | Air forecasts as issued, 1 Oct to 10 Dec 2026 | Yes: river places | Oct-Dec |
| Summer river temperature at 7 EA points (C1) | 2023-25 rivers | Switched on 12 Dec; shows from May | May-Sep |
| Ensemble rain for days 3 to 5 (D4) | Prospective read, 7 Dec 2026 | Adopted | All year |
| Scotland trial | Frozen-model backtest on 2021 | Yes: 20 Scottish places, labelled a trial | All year |
| Spill candidates at Northumbrian and Wessex (unseen-2022) | 2022: all three candidates pass at both companies | No: waits on Ethan naming one | |
| Live spill status | 2025 (lead 0 Brier 0.0265 against 0.0362) and January-August 2026 at every lead | No: in shadow, switch built off (#953) | |
| Each overflow's own record (own-record C1) | 193,329 unseen live overflow-days, 29 Sep-12 Dec 2026: Brier 1.1% lower | No: switch built off (#957); Read 2 first | |
| Rain at the beach (coastal C1) | 65,350 English samples 2012-21; Wales, Northern Ireland and Ireland transfers | As past samples by rain on beach pages, no word | May-Sep |
| Rain at the beach from a gauge, to 06:00 (C1F, C1G) | 2012-21, which had judged C1 before | No: the live gauge feed's delay is logged since 8 Dec | |
| Satellite "algae likely" week (sat-algae-weekly) | May-Sep 2018-19: 22 of 25 calls right, base rate 0.61; 19 of the 25 at the Norfolk Broads | Lab exhibit 9 only | |

### Passed as development evidence only

On outcomes already seen, or recorded as development by its own record.

| Result | Where it stands |
|---|---|
| Algae weather (W): last week's heat, wind and sun, frozen on 2020-24, read once on 672 checks in 2025-26 | Lab exhibit 9 only; its record calls it development evidence. A 2027 shadow needs a live weather source (statement by 1 Apr 2027) |
| Radar rain to the issue hour, with and without live status (#694, #697) | Shadow on since 15 Nov (`DIPCAST_RADAR_SHADOW` 1); interim read on or after 8 Apr 2027 |
| Combined candidate (live status on regional routing) | Jan-Aug 2026 backtest passes at eight companies, fails at United Utilities; shadow read on or after 21 Dec |
| Regional routing v2 (nine-company) | Shadow; extended read on or after 26 Dec 2026 |
| Satellite chlorophyll candidates A and C | Shadow log built; read on 2027 pairs after 1 Feb 2028 |
| How long a running spill goes on (C1-cal) | 15.5% better in replay; no "ends by" shown; refit from about 28 Dec |
| Brown water by order | Orders muddy days near 0.70, with no margin over 0.65; the reading ("cloudier than usual") is shown instead |
| Spill water arriving at sondes in dry spells | 0.230 against 0.124 by chance; 17 rises, under the 20 needed |

### Failed, with the next candidate

| Failed as stated | Next candidate | When |
|---|---|---|
| Lake temperature by depth class (#698) | A per-lake offset from its own history; lake drift, lag and satellite lake temperature (session `lake-temp-l2`, now) | 2027 read; now |
| Lake temperature on the next four days, in winter | A winter lake candidate for April and large lakes (`lake-temp-l2`) | Now |
| Lake over-900 lines and a lake's own rate | The frozen plain and B models | After 15 Oct 2027 |
| C1 on forecast rain, by lead | C1 on gauge rain to 06:00 (passed); the gauge delay read; the 2027 shadow | 11 Jan 2027; 1 May 2027 |
| Coastal spills (C2), currents (C3), tide plume (C4) | C4's gap on the EA's 2026 event files | When the EA publishes them |
| Sea temperature's raw figure (1.60 °C against 1.5) | sea-temp-offset-v1 on 2027 beach samples; the raw figure is shown meanwhile, by Ethan's decision | After 1 Nov 2027 |
| Tide times (tide-v1; tide-v2 inconclusive) | A gauge's own offset passes at 31 of 35; tide-v3 only if beach times are wanted | |
| River rises from upstream gauges (C1) | Gauge-month history shown; a winter shadow logger waits on Ethan | 8 Mar 2027 |
| Spill forecast recalibration (4.3% against 5%) | The winter test, 14 Dec 2026 to 7 Mar 2027 | 9 Mar 2027 |
| Satellite index against lab chlorophyll (missed by 0.0003) | The 2027 shallow-lake protocol | Before 1 May 2027 |
| River range at EA points (river-unseen) | A place's own usual level (75.7% inside, development) | |
| Company calibration (A8) | The extended read, due since 9 Dec | Overdue |

### Shown as dated readings, not forecasts

- **All year:** the satellite lake index (`/lakes.html`, 55 sites; a weekly pilot at five every Monday), sea
  temperature at 368 English coastal waters (a Mac job at 06:30 daily), tide times at the nearest gauge for five days,
  the tide's stream, wave buoys, river and loch levels, flood alerts, river cloudiness at sondes, ammonium sondes (2
  places), Thames stream warnings (11 places), overflows spilling now and each overflow's record, past spills by month,
  measured lake temperatures (past EA readings), samples from the EA, river groups, Wales, Northern Ireland and Ireland,
  daylight and weather.
- **May to September only:** the EA's algae checks and samples at bathing waters, past samples after rain at five lakes,
  past samples by rain at beaches, lifeguards.

## 2. What a swimmer sees, month by month

| | May to September | October to December | January to April |
|---|---|---|---|
| **River places (93)** | Spill risk, five days. E. coli chance and band on all five days, part of the level; higher or lower than usual. Water temperature today | Spill risk, five days. E. coli as one word for today only: the winter word at 69, the rain word at 15, nothing at the 9 Scottish river places. Water temperature today and the next four days | As October to December, but water temperature today only |
| **Lake places (48)** | Spill risk, five days, at 45. E. coli range at 18 (five days), higher or lower than usual at 16 (today), past samples after rain at 5. EA algae checks. Water temperature today | Spill risk, five days, at 45. E. coli: "Out of season", nothing else. Water temperature today | As October to December |
| **Beaches (bathing water pages)** | Samples and ratings, past samples by rain, sea temperature (England), tides for five days, waves, lifeguards, overflows that spilled. No forecast | Sea temperature, tides, waves, overflows. No samples, no forecast | As October to December |

The holes, largest first (inferred from the table; no usage figures were checked):

1. Lakes, October to April: no E. coli word or figure at all.
2. Rivers, October to April: E. coli for today only; the next four days say "Out of season".
3. Beaches: nothing forward-looking about the water in any month.
4. Lakes: water temperature for today only, all year.
5. Algae: both models that passed sit in the Lab, not on a lake's page.
6. Scottish river places: no E. coli word in winter.

## 3. The plan, ranked

First what can ship on evidence that has already passed, where only a switch, a merge or a yes from Ethan is
missing. Then the winter tests that history can answer now. Then satellite and machine learning, the Lab as features,
and around the clock. "Ethan" lists only what nobody else can do.

### 1. Live spill status in the forecast

- **A swimmer sees:** a day's spill risk that knows which overflows upstream are spilling now, on today and the next
  days. The method paragraph and the later-day line are written (#953, DESIGN "What a swimmer reads when the
  live-status switch is on").
- **Evidence:** passed on 2025 and as a frozen-model backtest on January to August 2026, at every lead, against the
  same model without status and against production with its fallback. The shadow window that would confirm it was
  inconclusive on count alone. Under "Backtest instead of waiting" the backtest can carry a release and the window runs
  as monitoring.
- **Data and cost:** nothing new; builds already poll status every three hours. Known status was 78.5% of decision
  forecasts on 12 to 14 Dec, under the 80% the window needs, after Southern Water's feed stalled on 8-9 Dec.
- **Ethan:** set `DIPCAST_LIVE_STATUS` to 1 (the workflow line exists), or wait for the readiness check on the state
  release of 17 Dec.

### 2. A better spill forecast at Northumbrian and Wessex

- **A swimmer sees:** the same page, with spill risk downstream of Northumbrian Water and Wessex Water overflows from
  the regional model.
- **Evidence:** the 2022 frozen-model backtest (unseen-2022): all three candidates pass at both companies, every
  interval below zero at leads 1 and 2. Only regional routing can run now: the other two need a polled status those
  companies did not have.
- **Data and cost:** none; the regional shadow already computes it on every build.
- **Ethan:** name the candidate. Then a PR puts it behind a switch limited to the two companies, off by default, with
  the shadow as monitoring. The regional shadow's own extended read (on or after 26 Dec) should be read first.

### 3. Each overflow's own spill record

- **A swimmer sees:** spill risk at Severn Trent, Southern and Yorkshire Water overflows corrected by each overflow's own
  2026 record.
- **Evidence:** C1 passed on 193,329 unseen live overflow-days. Read 2, on the EA's September labels, comes first
  (#948, #957).
- **Data and cost:** Read 2 needs September 2026 rain for about 1,440 cells; the call count needs approval.
- **Ethan:** approve Read 2's calls, then switch on or not (`docs/OWN-RECORD-2026-12-switch.md`).

### 4. Algae from space and algae weather on a lake's page

- **A swimmer sees,** May to September at the lake places with a satellite site: under the EA's last algae check, "From
  space this week: algae likely (image of 3 June)", or "No clear image this week". Never a toxin claim, never "safe",
  and a missing image is never read as no algae.
- **Evidence:** the satellite week passed on May-September 2018-19 (22 of 25 calls right against a base rate of 0.61).
  Its weakness is stated: 19 of the 25 calls were at the Norfolk Broads. Algae weather passed on 2025-26 but is recorded
  as development evidence and needs a live weather source first.
- **Data and cost:** a weekly Sentinel-2 read in season at the 28 places, as the Monday pilot runs now. Free.
- **Ethan:** yes or no to the line on a lake's page, and an in-season weekly runner. The tile can be built behind a
  switch before May, so a yes in April is enough.

### 5. The winter word on all five days at river places (built now)

- **A swimmer sees,** October to April at the 84 river places that carry a word today: the winter word ("higher than usual for winter
  here") on all five days of the strip. Today it is on today's day alone. The rain word at the 15 places with no overflow upstream
  follows the same test.
- **Evidence needed:** today's word passed on 2,754 unseen winter results; the next four days are untested. The test is
  a frozen-method backtest: the frozen winter estimate, with the rain forecast as it was issued one to four days before
  each sample, scored once on winter samples no model has scored. It is development evidence: those samples are from
  2024-25, years the river model's bathing-water samples came from.
- **Data and cost:** Open-Meteo's previous-runs archive holds issued rain forecasts from early February 2024 (checked
  in the cache). At RIVER-UNSEEN's 59 river points, which the winter word was tested on, the October-April rows from
  10 February 2024 number 364 at 12 points, 9 of them with 40 rows each, all between 14 February 2024 and 23 April
  2025 (counted on 14 Dec from the sealed river fetch; no result read; RIVER-UNSEEN set these rows aside and never
  scored them). Routine river monitoring in that fetch has no October-April row after April 2025, so no unseen
  archive set can confirm a pass. Widening to every EA river point would give about 1,360 rows, 43 points with 15 or
  more, but needs the point rules run on the new points first. The forecast rain is partly cached; the rest is at
  most 51 requests from the Mac, sized in the statement ([#962](https://github.com/ethanbuckley/swimsignal/pull/962)).
  This winter the EA is also sampling three river bathing waters (Friars Meadow, Sheep's Green, Salisbury; 23 rows to
  3 Dec). The builds log an E. coli figure there at every lead, but the soil-moisture one, not the one the word is
  made from; a pass adds the plain figure to that log. A later check, too few to decide alone.
- **Ethan:** switching it on after a pass. Nothing before.

### 6. Lake E. coli in winter (inventory built now)

- **A swimmer sees,** if a test passes: the lake's likely reading and range, or its "higher or lower than usual" word,
  from October to April.
- **Evidence needed:** lake-range-v1, frozen, scored once on winter lake samples it never saw.
- **Data:** history cannot do it. In winters 2012 to 2026 the EA archive holds 126 lake rows at 35 points, none with
  10, and none at a listed lake place ([inventory](WINTER-SAMPLES-INVENTORY-2026-12.md), #960; rows counted, no result
  read). This winter is different: since 5 October 2026 the EA has sampled six listed lake bathing waters about once a
  week (53 rows to 2 December): the Serpentine, Windermere at Rayrigg Meadow, Derwent Water at Crow Park, Frensham,
  Colwick and Cotswold. The site already logs lake-range-v1's issued figure at five of them on every build
  (`shadow_lake_range_v1`). So the test is a prospective read on what the builds actually issued: statement by 21
  December 2026, pushed before any of these results is read; read after 30 April 2027, about 180 samples if the
  sampling goes on. A pass lets lake places carry a winter figure from October 2027.
  *Corrected 14 December 2026:* the shadow table logs the issued range at three of the six lakes, not five: those
  with a monitored overflow upstream (Windermere, Derwent Water, Frensham). See
  [the lake winter statement](LAKE-WINTER-STATEMENT-2026-12.md).
- **Ethan:** optional, and only his to send: ask the EA whether this winter's lake and beach sampling continues to
  April. Nothing waits on the answer.

### 7. A size for winter river E. coli

- **A swimmer sees,** if it passes and Ethan wants it: a band on winter days, as in summer.
- **Evidence needed:** a winter refit, frozen on the read half of past winters, scored once on the sealed reserve's
  rows at points with overflows upstream (2,561 rows at 41 points, odd winters 2013-23; corrected 14 Dec 2026 from "about 1,540", which took the 1,028 rows at no-overflow points out of a set they were never in; [statement](RIVER-WINTER-SIZE-STATEMENT-2026-12.md)). The reserve was kept for exactly this
  kind of change. The limit is stated in advance: EA monitoring points read higher than bathing waters (in the winter
  read, production's mean chance was 35.5% where 48.3% of results were over 900), so a size calibrated there may not
  hold at a swim spot.
- **Data and cost:** on disk; no fetch.
- **Ethan:** whether a winter band should exist at all, since a band would set the level all winter.

### 8. A beach word for today, in season

- **A swimmer sees,** May to September on English beach pages: "More rain than usual here since yesterday morning", with
  what it rests on, beside the past samples by rain.
- **Evidence:** C1 on gauge rain passed on 2012-21. Next, in order: the live gauge feed's delay (logged since 8 Dec, read
  by 11 Jan 2027), a shadow protocol from 1 May 2027, then a wording record.
- **Data and cost:** the EA flood-monitoring API, already polled by the builds. About 15 of 123 gauges may have no live
  reading (one probe, 8 Dec).
- **Ethan:** the wording, after the shadow protocol.

**Built behind a switch that is off, 14 December 2026** ([record](BEACH-RAIN-WORD-2026-12.md)): a "Rain against usual"
tile, May to September, leading with "More rain than usual", "About the usual rain" or "Less rain than usual". It is
C1G's rain part with its frozen weights, cut into thirds at each beach's own C1G gauge (342 beaches). It keeps to what
C1G covered: today only, from 06:00, that gauge, those months. `DIPCAST_BEACH_RAIN_WORD=1` shows it. Ethan decides the
wording and the switch, after the delay read (11 Jan 2027).

### 9. Beaches in winter

- **A swimmer sees,** if it passes: a beach's rain word in winter ("more rain than usual here in the last two days"),
  with what it rests on, as the 15 river places without an overflow have now.
- **Data:** a thin history and a new season. Past winters hold 455 beach rows at 78 points, 11 beaches with 15 or
  more. This winter the EA has sampled 24 beaches since 5 October (192 rows to 3 December), mostly in the South West
  and Dorset (#960). C1 cannot be scored in winter as it stands: its month terms cover May to September only.
- **Evidence needed:** a statement by 31 December 2026 for a rain-order read on the past winter rows, one read, then
  this winter's rows as the check after April. Nothing is fetched beyond ERA5-Land rain at about 80 cells.
- **Ethan:** nothing until a pass.

**Read once and built behind a switch that is off, 15 December 2026** ([record](BEACH-WINTER-STATEMENT-2026-12.md)):
both conditions passed on 264 past winter sample days at 10 beaches (raw 0.401, month removed 0.504; bar 0.15). The
statement kept beaches with 15 or more sample days, so 10 of the 78 points and 10 rain squares were scored, all on
disk; nothing was fetched. The word is the summer word's "Rain against usual" tile from October to April
(`DIPCAST_BEACH_WINTER_WORD`), with cut-points for all 192 English beach squares from rain already on disk. Ethan: the
switch. The check on this winter's rows stays, by 30 June 2027.

### 10. Lake water temperature from space and for the next days

Session `lake-temp-l2` is working on lake drift and lag models and satellite lake surface temperature now. This plan
does not duplicate it. When it reports, its result slots in here: a lake's water temperature beyond today.

### 11. The satellite lake reading on every lake page, all year

- **A swimmer sees:** the lake's latest satellite reading against its own usual range ("higher than usual for this
  lake, image of 9 December"), dated, with the low-signal note where the image is dark. Today the reading reaches a
  place only through the Lab's cover.
- **Evidence:** an observation route, not a forecast: extraction checks, units, age and missing images shown
  (workflow, "Public research observations"). The off-season scope is stated before it shows: biological meaning
  outside May-September is untested.
- **Data and cost:** the Monday pilot extended from 5 to the lake places with a site. Free; a request count to be sized.
- **Ethan:** the design review (DESIGN.md).

### 12. Machine learning already queued

The spill model is a tree model on ensemble rain, and four candidates are in shadow: combined (read on or after 21
Dec), regional (26 Dec), radar to the issue hour (interim 8 Apr 2027) and spill duration (refit about 28 Dec). Each
pass becomes a switch like steps 1 to 3. Nothing new is proposed here.

### 13. Waves for the next days at beaches

Copernicus 1.5 km wave forecasts run six days ahead. A check needs measured waves: the CCO buoys need an API key by
form (Ethan), or WaveNet buoys where they are near. Then one statement and one read, as for sea temperature.

### 14. The Lab as features: one water-quality row, every day, every month

The page already leads each tile with a figure. The missing piece is a single row on each of the five days, at every
kind of water, in every month, whose words come from whichever tested result applies there: the summer chance, the
winter word, the lake range, the beach rain word, the algae line. Each row links one tap to the test it rests on
("How we know"), which is where the Lab's exhibits go. Steps 4 to 9 fill this row. It is a product design, not a
restyle, and needs Ethan's review before it is built.

### 15. Around the clock

Builds run every three hours (#953: every UK day from 5 to 13 Dec passed its cadence rule, longest gap 3.2 hours).
Push alerts are live. Live readings already cover levels, spills, sondes, buoys and tides. The next addition is gauge
rain now at beaches, from step 8's feed. Nothing here waits on Ethan until the readiness and delay reads.

**Built, 14 December 2026** ([record](BEACH-GAUGES-2026-12.md)): "Rain at the nearest gauge" on English beach pages,
the last 3 and 24 hours at the one or two EA gauges within 10 km (414 of 464 beaches, 206 gauges), with the time each
last read. On by default, as an observation; `DIPCAST_BEACH_GAUGES=off` turns it off. Next check: the first day's build
logs after merge.

### Design status of the page changes

Marked as AGENTS.md asks, against [DESIGN.md](DESIGN.md). None is built by this plan.

| Step | Change to a page | Status |
|---|---|---|
| 1 | The live-status method paragraph and later-day line | Already decided and built, off ("What a swimmer reads when the live-status switch is on", 14 Dec) |
| 4 | An algae line from space on a lake's page | New. Proposed, not decided ("Algae from space, week by week, on Research Lab exhibit 9", 14 Dec, said the Lab first and a place-page line only as a proposal) |
| 5 | The winter word on days 1 to 4 | Reversing "today's day only" ("The same word in winter", #736), and only after a pass. Why: that rule was set because the read was at lead 0; the new test is at leads 1 to 4 |
| 6 | A lake E. coli figure or word from October to April | Reversing "Out of season" at lakes (`LAKE_RANGE_OFF`, #585), and only after a pass. Why: that line exists because no winter lake sample had tested the range |
| 8 | A rain word on an English beach's page, May to September | New, built off 14 Dec ("Today's rain against usual on an English beach's page") |
| 9 | A rain word on a beach's page in winter | New |
| 15 | Rain at the nearest gauges, a tile on an English beach's page | New, built 14 Dec ("Rain at the nearest gauges on an English beach's page") |
| 11 | The satellite reading as a line on a lake's page | New. The Lab's cover on a place's page is already decided ("The Research Lab on a place's page", 11 Dec) |
| 14 | One water-quality row on each day | New, and a ground-up change to what a place's page does |

## 4. Shipping now

| PR | What | Needs Ethan? |
|---|---|---|
| This one | This plan | No |
| [#960](https://github.com/ethanbuckley/swimsignal/pull/960) | Winter samples at lakes and beaches: rows counted, results sealed for a later frozen read (steps 6 and 9) | No |
| [#962](https://github.com/ethanbuckley/swimsignal/pull/962) | The winter word on the next four days: the statement, pushed before any forecast rain or result is joined (step 5). The fetch and single read follow by 21 Dec | No; switching on after a pass is his |

## 5. What only Ethan can do

1. Live status: set `DIPCAST_LIVE_STATUS` to 1, or wait for the 17 Dec readiness check (step 1).
2. Northumbrian and Wessex: name the candidate (step 2).
3. Own record: approve Read 2's rain calls, then switch on or not (step 3).
4. Algae on a lake's page: yes or no, and an in-season weekly satellite runner (step 4).
5. A winter band for river E. coli: whether one should ever exist (step 7).
6. Outside contacts, all optional: ask the EA whether this winter's lake and beach sampling continues (step 6); the
   CCO buoy key form (step 13).
7. The water-quality row: a design review before it is built (step 14).
