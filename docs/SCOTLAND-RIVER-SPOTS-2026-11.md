# Scottish river spots for the trial, 28 November 2026

## 1. The decision

Ethan, 28 November 2026: add more Scottish river swim spots to the Scotland trial, labelled as trial like the
existing twelve. Tap-anywhere in Scotland is not part of this. It waits for the Gate B read in February 2027.

## 2. The bar, unchanged

The same rule as the nine spots of 1 Nov 2026 (`SPOT-ADDITIONS-2026-11.md`, section 1):
- access: the Scottish Outdoor Access Code (Land Reform (Scotland) Act 2003, Part 1). The page cites it through
  `access.py` and says it is not a check of the entry point;
- a public body's or a registered charity's own page saying people swim at that place;
- not a reservoir with byelaws, a private fishery, a paid venue or tidal water;
- a position that is not from OpenStreetMap;
- for this round, at least one Scottish Water overflow upstream, counted offline by the build's own code.

## 3. Result: one spot added

Of 51 river places screened, 37 have a Scottish Water overflow upstream. Only one of those has a page from a
public body or charity saying people swim there. I added that one and no others. The bar was not lowered to
reach the 8 to 15 asked for.

| Spot (`id`) | Who says people swim there | Position | Overflows upstream | Access |
|---|---|---|---:|---|
| Linn of Tummel, River Tummel (`scot-tummel-linn`) | [Ordnance Survey](https://osmaps.com/discover/guides/waterfalls-in-scotland-wild-swimming/), published 4 May 2023, modified 2 Sep 2026: "this is a wonderful place to swim in the summer". Read on the page, 28 Nov 2026 | The page's grid reference, NN 90960 60042 (56.71928, -3.78324). The build snaps it 75 m onto the River Tummel | 1: CSO006913 Kinloch Rannoch (Dunalastair) septic tank CSO, 27.6 km up, through Dunalastair Water and Loch Tummel | Access Code. No restriction found. The National Trust for Scotland owns the site; its pages, read 28 Nov, say nothing about swimming either way |

**Weak points, said plainly.**
- Ordnance Survey is a company wholly owned by the government, not a council or agency. I counted it as a public
  body. The guide's author also wrote Wild Guide Scotland.
- The same page says the pool is "at the confluence of the River Tummel and River Gary". The pin traces up the
  Tummel only. The Garry, with Blair Atholl WWTW's storm overflow (CSO007029, 6.0 km up), joins at the pool and
  is not counted. Placed with no river name, the pin falls on the Loch Faskally link and counts both (2), but then
  it is placed as a lake and fails the river placement check. I kept the Tummel placement. Whether to add the
  Garry's overflow is for Ethan.
- One overflow, nearly 28 km up and behind two lochs, carries little weight. Most days the page will read low.
- Loch Faskally, just below, is a hydro reservoir. I found no swimming byelaw for it.

## 4. Checked and rejected

Each was searched for a public body's or charity's page, by three searches and page reads on 28 Nov 2026.
Overflow counts are from the offline run (section 6).

**No qualifying page found (overflows upstream in brackets).**
- River Tweed: Peebles, Hay Lodge Park (6); Neidpath (6); Walkerburn (21); Melrose (35); Dryburgh (46); Kelso (52).
  Only tourism businesses and news describe the Dookits, Neidpath and the Cobby. Scottish Borders Council's
  park record and river route leaflets say nothing about swimming.
- Ettrick Water, Selkirk (3); River North Esk, Roslin Glen (2); River Tyne, East Linton (15) and Haddington (7);
  River Clyde, Crossford (27); River Nith, Thornhill (6); River Esk, Langholm (1); River Doon, Alloway (5).
- River Almond, Cramond Brig (47). The City of Edinburgh Council's River Almond Walkway management plan
  (2011-2020) lists swimming among activities on the whole walkway, which includes the tidal Cramond foreshore.
  It names no place. Not enough.
- River Tay: Dunkeld (12), Grandtully (9), Aberfeldy (7), Kenmore (3). VisitScotland names "River Tay,
  Perthshire" but only Perth's beaches, which are tidal.
- River Tummel, Pitlochry (2); River Garry, Killiecrankie (1); River Earn, Comrie (1) and Crieff (3); River Teith,
  Doune (6); Allan Water, Bridge of Allan (5) and Dunblane (4); River Ericht, Blairgowrie (1). Stirling Council's
  water-safety news names no river place. The University of Stirling's blog names a pool on Sheriffmuir, not the
  Allan Water itself.
- River Dee: Aboyne (2), Cambus o' May (2), Banchory (8). River Spey: Aviemore (3), Boat of Garten (3),
  Grantown (7), Kingussie (1), Aberlour (6). The Cairngorms National Park Authority's watersports pages name only
  Loch Morlich. Visit Cairngorms is a business partnership; VisitAberdeenshire is a company, not a charity found.
- River Don, Seaton Park, Aberdeen (21): no page, and likely tidal there (not confirmed by a public body).

**Excluded on other grounds.**
- Ness Islands, Inverness (8): no page says people swim there, and Highland Council and partners have asked
  people to stay out of the River Ness.
- River Cree, Newton Stewart (1): NatureScot puts the tidal limit at the edge of the town.

**Qualifying page, but no overflow upstream (0).** Falls of Leny (Ordnance Survey guide to Trossachs waterfalls;
also snaps to Garbh Uisge, not the Leny), Feshiebridge and Dog Falls (the same Ordnance Survey guide as Linn of
Tummel), Glen Etive (same guide). Left out under this round's rule.

**No overflow upstream, so not searched further.** River Braan at the Hermitage, River Teith at Callander, River
Devon at Rumbling Bridge, River Dee at Ballater, River Findhorn at Randolph's Leap, Water of Ken at Dalry, River
Annan at Moffat, Falls of Falloch.

## 5. Not checked

- Entry points, paths and signs on the ground at Linn of Tummel.
- The National Trust for Scotland's printed leaflets and on-site signs.
- Pages that would not open: Aberdeen City Council's 2023 water safety committee report (SSL failure); the River
  Dee Trust's PDFs; Midlothian's Roslin Glen management plan (server error); NTS Preston Mill; South Ayrshire's
  Drowning Prevention Week page.
- Whether the Doon at Alloway is tidal.

## 6. How the overflows and placement were checked

Offline, from a scratch `DIPCAST_ROOT` (a copy of the main checkout's data with this branch's committed data on
top) and a scratch `DIPCAST_STATE`. The Scottish Water snapshot was rebuilt in the scratch state from the saved
answer of 4 Oct 2026 (`data/raw/scottish_water/near_real_time.json`, 2,074 assets), with
`ingest.scottish_water.parse`. The overflow table was rebuilt there with the trial on (1,485 Scottish overflows).
Each place was placed with `build_site.locate_pin` and traced with `build_site.upstream_overflows`, as
`scripts/spot_cost.py` does, then judged by `placement_check`'s rules (same river name, within 250 m, placed as a
river). The run gives the counts recorded for the existing spots (Almondell 33, Loch Lomond 8, Loch Morlich 0).
The shared files' fingerprints were the same before and after. No local build was run.

## 7. Open-Meteo cost

Linn of Tummel adds two rain cells and one soil cell: at most 33 calls a day on the planned day of a build every
30 minutes. Builds run about every 2.9 hours, so a real day uses less. On 28 Nov the live site used 5,703 of its
9,000 ration, so the rule in `SPOT-ADDITIONS-2026-11.md` (busiest recent day plus new spots under 8,500) holds.
The ration is still enforced before each request.

Contains Scottish Water data licensed under the Open Government Licence v3.0.
