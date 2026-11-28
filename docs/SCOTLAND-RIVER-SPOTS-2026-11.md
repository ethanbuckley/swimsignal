# Scottish river spots for the trial, 28 November 2026

## 1. The decisions

**First decision.** Ethan, 28 November 2026: add more Scottish river swim spots to the Scotland trial, labelled
as trial like the existing twelve. Tap-anywhere in Scotland is not part of this. It waits for the Gate B read in
February 2027.

**Second decision, the same day.** In his words: "yes lets add more scottish river spots accept guidebooka nd
press." For Scottish river spots the source bar now matches England's rule of 10 Nov 2026
(`SPOT-ADDITIONS-ENGLAND-2026-11-10.md`). It came after a first pass on the old bar found one spot (section 6).

## 2. The bar now

Each spot needs all of these:
- **a source saying people swim at that place:** a guidebook or its site, a newspaper or broadcaster's news page,
  or a public body's or registered charity's page. Tourism businesses, activity providers, user-built directories
  (wildopenwater) and personal blogs still do not count;
- **access:** the Scottish Outdoor Access Code (Land Reform (Scotland) Act 2003, Part 1). The page cites it
  through `access.py` and says it is not a check of the entry point;
- not a reservoir with byelaws, a private fishery, a paid venue or tidal water, and no public body asking people
  to stay out of the water there;
- a position that is not from OpenStreetMap: the source's own grid reference, or the Historic Environment
  Scotland (Canmore, now trove.scot) record of the feature the source names, or OS Open Rivers itself;
- at least one Scottish Water overflow upstream, counted offline by the build's own code, and a pass on the
  build's placement check.

## 3. Added: eight

The source type is the column that matters most. Six spots rest on a newspaper or radio news page, one on a
guidebook's site and one on Ordnance Survey. Every quote was read on the page itself on 28 Nov 2026.

| Spot (`id`) | Source type | Who says people swim there | Position | Overflows upstream |
|---|---|---|---|---:|
| Linn of Tummel, River Tummel (`scot-tummel-linn`) | Public body (Ordnance Survey) | [OS guide](https://osmaps.com/discover/guides/waterfalls-in-scotland-wild-swimming/), 4 May 2023: "this is a wonderful place to swim in the summer" | The page's grid reference, NN 90960 60042; snaps 75 m onto the Tummel | 1: Kinloch Rannoch (Dunalastair) septic tank CSO, 27.6 km |
| Neidpath, River Tweed, Peebles (`scot-tweed-neidpath`) | Newspaper | [Peeblesshire News](https://www.peeblesshirenews.com/news/25547628.peebles-inaugural-harvest-wild-swimming-festival-held-tweed/), Oct 2025, a swim festival report: "a dip under Neidpath Castle" | Canmore 51539, Neidpath Castle, NT 23618 40487; snaps 88 m | 6: Broughton (2), West Linton (2) and Biggar (2), 17.7 to 24.7 km |
| The Cobby, River Tweed, Kelso (`scot-tweed-kelso-cobby`) | Radio news | [Tay FM](https://www.hellorayo.co.uk/tay/local/news/kelso-lifebelt-plea), July 2021, a lifebelt campaign after a drowning in 2009: "swimming with friends at the Cobby", "where the River Tweed meets the River Teviot" | OS Open Rivers: about 20 m below the node where the Teviot's and the upper Tweed's water first share a link | 51: nearest Kelso 102 Roxburgh Street CSO, 0.5 km; Heiton WWTW, 5.5 km; St Boswells, 16 km |
| Soldier's Leap, River Garry, Killiecrankie (`scot-garry-soldiers-leap`) | Guidebook site | [Wild Swimming](https://www.wildswimming.co.uk/map/soldiers-leap/) (Daniel Start's guide): "A beautiful wide gorge opening out to very large, still river pool" | Canmore 167861, NN 9150 6257 (to 10 m); snaps 5 m | 1: Blair Atholl WWTW SSSO, 4.2 km |
| Cambus o' May, River Dee (`scot-dee-cambus-o-may`) | Newspaper and guidebook site | [Press and Journal](https://www.pressandjournal.co.uk/fp/news/aberdeen-aberdeenshire/6713017/aberdeenshire-wild-swim-spots/), Mar 2025: "Near the Victorian suspension bridge can be an ideal spot to go for a dip", "It's a popular spot". Also [Wild Swimming](https://www.wildswimming.co.uk/map/cambus-o-may/) | Canmore 33994, the suspension bridge, NO 42078 97610; snaps 9 m | 2: Ballater WWTW CSO, 4.8 km; Ballater Tullich CSO, 5.9 km |
| River Dee, Aboyne (`scot-dee-aboyne`) | Newspaper | [Press and Journal](https://www.pressandjournal.co.uk/fp/news/aberdeen-aberdeenshire/4560553/families-enjoy-cooling-off-in-river-dee-as-aboyne-temperatures-hit-31c/), July 2022, a heatwave report: "families could be seen swimming and playing in the water", at "the spot by the bridge" | Canmore 35298, Aboyne Bridge, NO 52370 97935; snaps 3 m | 2: the two Ballater overflows, 19.8 and 20.9 km |
| River Dee, Banchory (`scot-dee-banchory`) | Newspaper | [Press and Journal](https://www.pressandjournal.co.uk/fp/news/aberdeen-aberdeenshire/1485232/sewage-leak-at-spoils-summer-swim-in-banchory/), May 2018, a sewage story: people "head for the banks of the river at Banchory for a dip"; a councillor: "That's where everybody goes to bathe" | Canmore 266839, Banchory Bridge of Dee, NO 69732 95283; snaps 8 m | 8: Banchory Dee Street screen CSO, at the pin; Banchory Golf Course SPS, 1.2 km; Kincardine O'Neil, 13.7 km; Lumphanan, Aboyne and Birsemore, 21 to 22 km; Ballater (2), 44 km |
| River Spey, Carron (`scot-spey-carron`) | Newspaper | [Northern Scot](https://www.northern-scot.co.uk/news/river-spey-pollution-incident-may-be-killing-fish-and-maki-326663/), Sep 2023, a pollution story: "A child who went swimming in the River Spey at Carron and Laggan" | Canmore 16386, Bridge of Carron, NJ 22451 41171; snaps 7 m | 6: Tomintoul, Grantown, Dulnain Bridge, Nethy Bridge, Boat of Garten and Carrbridge, 35.6 to 53.3 km |

Every one passes the placement check: snapped to the named river, under 250 m away, placed as a river. Access is
the Code at all eight. No public body's request to stay out was found at any of them.

**Weak points, said plainly.**
- **Three of the eight rest on bad news.** Kelso on a drowning, Banchory on a sewage leak, Carron on a child who
  fell ill. Each still says people swim there, which is what the bar asks. Carron is the weakest: one child, one
  report, and only the place names "Carron and Laggan".
- **Kelso's position is read from the description,** not given by the source. The Cobby itself has no record.
  The count changes sharply with the pin: 17 at the Teviot's own end node (Teviot only), 51 once the upper Tweed
  joins 128 m lower. The pin is on that joint link.
- **Banchory's pin is the bridge.** The story names only "the banks of the river at Banchory" and the overflow
  outlet "near St Ternan Park". The Dee Street screen CSO sits at the pin, and the 2018 story was about a CSO
  there spilling on bathers.
- **Soldier's Leap's** guide entry describes the pool without the word "swim"; it is listed as a swim spot in a
  wild swimming guide. The site is the National Trust for Scotland's Killiecrankie. Its pages, read on 28 Nov,
  say nothing about swimming either way.
- **Linn of Tummel** counts the Tummel only. The OS page puts the pool "at the confluence of the River Tummel and
  River Gary"; the Garry's Blair Atholl overflow joins there and is not counted at this pin. Soldier's Leap, about 2.6 km
  up the Garry, counts it.
- **The Dee has three of the eight.** It is where the sources were.

## 4. Checked and rejected

**Source found, but the spot cannot be placed or counted honestly.**
- **River Tay, Dunkeld and Birnam (12 at the bridge).** [The Courier](https://www.thecourier.co.uk/fp/news/perth-kinross/4972376/dunkeld-and-birnam-ask-a-local/),
  May 2024: "There's a lovely beech up by the Birnam oak, and there are always one or two people in swimming."
  No open record gives the oak's position. At Dunkeld Bridge (Canmore 27189), the nearest, the pin sits on
  Dunkeld Riverside WWPS CSO (0.0 km), which is probably downstream of the oak. The count would be wrong.
- **River Tay, Aberfeldy (7).** The Courier, Oct 2021, quoting a guidebook: "a large tree with a rope swing". No
  place named.
- **River Ericht, Blairgowrie.** The Courier, June 2024: swimming "up the Keithie", above the town. Not placed,
  and the screening count there (1, a Kirriemuir overflow) looks wrong.
- **Comrie.** The Courier, Oct 2023: "the Linn", "a natural swimming hole". The page does not say which river.

**No source found under the new bar (overflows upstream in brackets).** River Tweed at Walkerburn (21), Melrose
(35) and Dryburgh (46); Hay Lodge Park and the Dookits in Peebles (only tourism and activity providers); Ettrick
Water at Selkirk (3); River Almond at Cramond Brig (47); River North Esk at Roslin (2); River Tyne at East Linton
(15) and Haddington (7); River Clyde at Crossford (27); River Nith at Thornhill (6); River Esk at Langholm (1);
River Teith at Doune (6); Allan Water at Bridge of Allan (5) and Dunblane (4); River Tay at Grandtully (9) and
Kenmore (3); River Tummel at Pitlochry (2); River Earn at Crieff (3); River Spey at Aviemore (3), Boat of Garten
(3), Grantown (7) and Kingussie (1); River Don at Kemnay (2, and it snaps 614 m off).

**Excluded on other grounds.**
- Ness Islands, Inverness (8): Highland Council and partners have asked people to stay out of the River Ness.
- River Cree, Newton Stewart (1): tidal at the town (NatureScot).
- River Don, Seaton Park (21): probably tidal; not shown otherwise.
- River Doon, Alloway (5): whether it is tidal there is not known, and it snaps 254 m off.

**Source found, but no overflow upstream.** Falls of Leny, Feshiebridge, Dog Falls, Glen Etive, Dulsie Bridge,
Randolph's Leap, Linn of Dee, Strathmashie, Rob Roy's Bathtub, the Hermitage (River Braan).

## 5. Not checked

- Entry points, paths and signs on the ground at any of the eight.
- Who owns the banks, and any local signs at Kelso, Banchory or Carron.
- Pages that would not open: BBC, Guardian, Times, Daily Record and Scotsman pages to the research tools (some
  Scotsman pages were read in a browser); Aberdeen City Council's 2023 water safety report; the River Dee Trust's
  PDFs; the Stirling Observer on PressReader.

## 6. The first pass, on the old bar

Before the second decision the bar was a public body's or charity's page (`SPOT-ADDITIONS-2026-11.md`). Of 51
river places screened, 37 had an overflow upstream, and only Linn of Tummel had such a page. National Trust for
Scotland pages (Killiecrankie, Linn of Tummel, the Hermitage) and Stirling Council's water-safety news, read in a
browser, name no swim place. That pass was committed alone (67f3efaa). A correction found on the way: the line
"swimming is not permitted at any time in any of our open water spaces" in The Courier of 29 July 2021 is Angus
Alive's, not Perth and Kinross Council's.

## 7. How the overflows and placement were checked

Offline, from a scratch `DIPCAST_ROOT` (a copy of the main checkout's data with this branch's committed data on
top) and a scratch `DIPCAST_STATE`. The Scottish Water snapshot was rebuilt in the scratch state from the saved
answer of 4 Oct 2026 (`data/raw/scottish_water/near_real_time.json`, 2,074 assets) with
`ingest.scottish_water.parse`. The overflow table was rebuilt there with the trial on (1,485 Scottish overflows).
Each place was placed with `build_site.locate_pin` and traced with `build_site.upstream_overflows`, as
`scripts/spot_cost.py` does, then judged by `placement_check`'s rules (same river name, within 250 m, placed as a
river). The run gives the counts recorded for the existing spots (Almondell 33, Loch Lomond 8, Loch Morlich 0).
The shared files' fingerprints were the same before and after. No local build was run.

## 8. Open-Meteo cost

Each new spot costs its weather point and any rain cells no listed spot has yet, plus a soil cell for a river
spot in a new cell. Click-anywhere does not ask for Scottish cells, so no credit is taken for it.

| Spot | New rain cells | Planned most a day | At 10 builds a day |
|---|---:|---:|---:|
| Linn of Tummel | 2 | 35 | 26 |
| Neidpath | 5 | 71 | 56 |
| The Cobby, Kelso | 14 | 179 | 146 |
| Soldier's Leap | 1 | 21 | 15 |
| Cambus o' May | 2 | 35 | 26 |
| Aboyne | 1 | 23 | 16 |
| Banchory | 3 | 47 | 36 |
| Carron | 5 | 71 | 56 |
| **Total** | **33** | **482** | **377** |

- **Planned most:** a rain cell at most every 2 hours (12 a day), the weather point 9 a day, a soil cell 2.
- **At 10 builds a day** (from 1 December, when the 30-minute chaining stops): builds about 2.4 hours apart, so
  each rain cell once a build (10), the weather point every second build (5), the soil cell once.
- Kelso costs most because its 51 overflows spread over the Tweed and Teviot, so its rain comes from 14 cells.
- Some of these cells are already asked for by the Scottish shadow. That overlap is not netted, so both columns
  are upper figures.
- On 28 Nov the live site used 5,703 of its 9,000 ration. Adding 482 keeps the rule in `SPOT-ADDITIONS-2026-11.md`
  (busiest recent day plus new spots under 8,500). The ration is still enforced before each request.

Contains Scottish Water data licensed under the Open Government Licence v3.0.

## Decided, 28 November 2026

Ethan kept Kelso and Carron ("Yes, keep both") and took the recommendation of a warning at Kelso, in the style of
Bolton Abbey's "Do not swim at the Strid". It is a confirmed guide fact under "Getting in"
(`guides/scot-tweed-kelso-cobby.toml`), because a Scottish spot's notes field holds only its swimming source: Tay FM
reported in July 2021 a campaign for lifebelts at the Cobby after someone drowned there in 2009. Banchory's pin at the
bridge and Soldier's Leap stay as listed.
