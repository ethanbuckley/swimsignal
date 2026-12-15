# Open data a swimmer would use that the site does not have yet: December 2026

Written 11 December 2026 against main `bc45529e`. A follow-up to [DATA-SOURCES-2026-12](DATA-SOURCES-2026-12.md)
(RNLI lifeguards, WaveNet, NaPTAN, OpenStreetMap toilets and car parks, Canal & River Trust, Galway lifeguards,
Irish wave buoys, Copernicus, CCO buoys, EA algae notices, Scottish Water, Dŵr Cymru, Met Office DataHub, NRFA,
SAS, CRoW, the EA consents register) and [RESEARCH-EXPANSION-2026-12](RESEARCH-EXPANSION-2026-12.md) (sea
temperature, tides, waves, sondes, thunder, UV). Nothing below repeats those. The best one, SEPA's river and loch
levels, has a fetch-and-parse script and a test in the PR that adds this file. Since the next PR (11 Dec 2026) the
build reads it: one request a build, the range check below answered by the EA's own definition (DESIGN, "River and
loch levels at the Scottish places, from SEPA").

Marks: **[checked]** I opened the licence page, made the request or read the code today. **[search]** only a search
result said it. **[not checked]** I could not open the page or did not try.

## Already on the site, so not counted

- **River level, "is the river up today", in England.** English river and lake places with an Environment Agency
  gauge within 15 km get a "River level" row from it, a "River high" or "River rising fast" line, and EA flood alerts and
  warnings for its own water (`build_site.attach_river_levels`, `attach_flow_state`; DESIGN, "River high and flood
  alerts" and "Conditions gives the river level"). Thames stream warnings too (`thames_stream.py`). [checked]
- **Irish tide gauges** (Marine Institute ERDDAP, `scripts/tide_times/fetch_gauges.py`) and **Irish bathing water
  restrictions** (EPA, `ireland.py`, `scripts/advisories.py`). [checked]

The gap is outside England: the gauge lookup asks only the EA's flood-monitoring API (`flows.station_pick`), which
covers England. [checked in code]

## The datasets

| # | Dataset | Publisher | Licence, as read | Update rate | Access | What a swimmer would see | On the site? |
|---|---|---|---|---|---|---|---|
| **1** | **River and loch levels** ([Time Series Data Service](https://timeseriesdoc.sepa.org.uk/)) | SEPA | "provided as open data under the Open Government Licence", "with no requirement for registration" [checked] | 15-minute readings, the last one 5 minutes old when fetched at 23:05 on 11 Dec [checked] | KiWIS JSON, no key. 777 stations. Anonymous use is 5,000 credits a day: 1 credit for a station or series list, 1 credit per 1,000 values [checked] | On 17 of the 20 Scottish trial places, the row English places already have: "River level: Usual level, steady. 0.43 m at Peebles" | No. Scottish places get no level row [checked in code] |
| 2 | Water levels, Republic of Ireland ([waterlevel.ie](https://waterlevel.ie/page/api/)) | Office of Public Works | CC BY 4.0, with "Contains Irish Public Sector Information licensed under a Creative Commons Attribution 4.0 International (CC BY 4.0) licence" and a reference to waterlevel.ie and its disclaimer [checked] | 15-minute | One GeoJSON of every latest reading: 745 KB, 2,047 sensors, 468 of them level, on 11 Dec [checked]. Automated users must use those files, no more than once every 15 minutes, and OPW asks to be told the server's IP and URL. Only stations 00001 to 41000 may be republished: 465 of the 468 [checked] | A level row on the Republic's lake and river bathing-water pages: "Lake level: 0.62 m at Dromineer, 23:00" (made-up figures). No usual range in the feed: it needs each station's monthly CSV | No [checked in code] |
| 3 | Water temperature at the same OPW stations | Office of Public Works | As row 2 | 15-minute | Sensor `0002` in the same file: 456 readings, median 9.8 on 11 Dec [checked]. That `0002` is water temperature is my reading of the values, not confirmed on OPW's pages [not checked] | "Water 7.4 °C at the Banagher gauge, 23:00" (made-up figures) on Irish inland pages, a measured figure where the site has no estimate | No |
| 4 | River levels, Wales ([API portal](https://api-portal.naturalresources.wales/)) | Natural Resources Wales | Open Government Licence [search] | 15-minute readings, sent at least daily, more often in floods [search] | REST API, free key by sign-up [search] | A level row on Welsh lake and river water pages, as England's | No [checked in code] |
| 5 | Live flood warnings and alerts, Wales (same portal) | Natural Resources Wales | Open Government Licence [search] | Every 15 minutes [search] | Same key | "Flood alert in force here (Natural Resources Wales)", as English places get the EA's | No |
| 6 | Severe weather warnings ([RSS by region](https://weather.metoffice.gov.uk/guides/rss)) | Met Office | National Severe Weather Warning Service Open Licence v1: copy, publish, adapt, commercial use allowed [checked, licence PDF] | As issued | 16 regional RSS feeds and one for the UK, no key [checked, feed list] | On a day row: "Yellow warning: wind, Saturday 06:00 to 21:00. Met Office Weather Warnings" | No. **Blocked by the licence's timing rule** (below) |
| 7 | Weather warnings, Ireland ([data.gov.ie](https://data.gov.ie/dataset/weather-warnings)) | Met Éireann | data.gov.ie lists "Met Eireann Custom Open Data Licence" [checked]; its terms page gave 404, so not read [not checked] | Continuous | `https://www.met.ie/Open_Data/json/warning_IRELAND.json` and an RSS feed [listed on data.gov.ie, not fetched] | On an Irish beach page: "Status Yellow wind warning for Galway until 18:00 (Met Éireann)" | No |
| 8 | Flood warnings, Scotland (Floodline) | SEPA | Not open: SEPA lists it as an API with access by request to ffw@sepa.org.uk [search; SEPA's data page gave 404] | Live | By request | "Flood warning in force here (SEPA)" at Scottish river places | No. Ethan's step: ask SEPA |

Notes on the rows:

- **Row 6, Met Office warnings.** The licence says warnings redistributed "operationally" must be up "in real-time",
  with the delay behind the Met Office's own site "on average less than five minutes and never longer than ten
  minutes". It also asks for the issue time, the words "Met Office Weather Warnings", "© Crown copyright [year],
  Met Office", a link to the warnings page and a fixed disclaimer. A copy made at build time stays on the page until the
  next build, long past ten minutes, so the build cannot carry it. Only a fetch in the reader's browser could, and whether the RSS answers
  a browser on another site (CORS) is [not checked]. Do not build this until that is known.
- **Row 3, corrected 15 December 2026.** OPW's API page says sensor `0002` "may be subject to significant heating
  in warm weather", so it does not represent the water body. Do not build row 3. See
  [IRELAND-AUDIT-2026-12](IRELAND-AUDIT-2026-12.md), section 1.
- **Rows 2 and 3, OPW.** OPW's request to be told the server's IP and URL is an outside contact, so it is Ethan's
  step before any build reads the feed. A runner's IP changes from run to run, which the email should say.
- **Northern Ireland levels.** DfI Rivers publishes 15-minute levels on its own viewer and refers to the Open
  Government Licence, but I found no documented API [search, not checked]. Left out of the table.

## Ethan's other ideas, looked at and left

- **Lifeguard season dates.** The RNLI's open list has no dates (DATA-SOURCES, "Built in this PR"); Galway's hours
  are DATA-SOURCES rank 4. No other open list found.
- **Beach dog bans.** Councils publish them as web tables, maps and PDF orders (Cornwall lists 46 beaches, Dorset
  goes beach by beach, Hastings has a map) [search]. No national open dataset found. OpenStreetMap's `dog=` tags
  would need an Overpass cut, which this Mac may not make.
- **Blue-green algae from councils.** Already DATA-SOURCES rank 9 (EA Cumbria table, no licence) and OPPORTUNITIES
  item 13 (Bloomin' Algae, decision E13).
- **Harbour and navigation notices.** The Port of London Authority sends notices to mariners by email subscription
  and lists them in its charges [search]. No open feed or licence found.
- **Bathing season sampling schedules.** No EA calendar of sampling dates found [search]. SEPA says its calendar is
  fixed before the season, but SEPA's terms forbid republishing its samples (FORECAST-MAP, row 4).

## Recommendation: SEPA levels at the Scottish trial places

Why this one first:

- It fills a gap on pages that already exist and already have the row. An English place's Conditions box says
  whether the river is up; a Scottish one says nothing. The words are decided (DESIGN, "Conditions gives the river
  level", 4 Dec 2026, and "River high and flood alerts", 3 Oct 2026), so the page needs no new wording.
- Open Government Licence, no key, no sign-up, JSON. The other rows need an outside contact (2, 3, 8), a sign-up
  (4, 5), a licence check (7) or a browser fetch the licence may not allow (6).
- It works today. Run at 23:05 UTC on 11 Dec 2026, 17 of the 20 Scottish places got a reading from a gauge on their
  own water, all under an hour old [checked]:

| Places | Gauge | Distance | Row |
|---|---|---|---|
| 7 Loch Lomond places (Luss, Milarrochy, Sallochy, Duck Bay, Balloch, Balmaha, Rowardennan) | Ross Priory, on the loch | 3.9 to 12.4 km | Lake level: Usual level, steady. 8.24 m at Ross Priory |
| Tollie Bay, Loch Maree | Loch Maree | 11.3 km | Lake level: High, steady. 1.20 m at Loch Maree |
| River Almond, Almondell | Almondell | 0.3 km | River level: Usual level, steady. 0.42 m at Almondell |
| Linn of Tummel | Pitlochry, Tummel | 4.6 km | River level: Usual level, steady. 0.62 m at Pitlochry |
| Neidpath, Peebles | Peebles, Tweed | 2.3 km | River level: Usual level, steady. 0.43 m at Peebles |
| The Cobby, Kelso | Sprouston, Tweed | 3.0 km | River level: Usual level, steady. 0.73 m at Sprouston |
| Soldier's Leap | Killiecrankie, Garry | 1.7 km | River level: Usual level, steady. 0.12 m at Killiecrankie |
| Cambus o' May | Polhollick, Dee | 7.7 km | River level: Usual level, steady. 0.53 m at Polhollick |
| River Dee, Aboyne and Banchory | Woodend, Dee | 11.3 and 6.2 km | River level: Usual level, steady. 0.66 m at Woodend |
| River Spey, Carron | Aberlour, Spey | 6.0 km | River level: Usual level, steady. 0.79 m at Aberlour |

No gauge on the water within 15 km: Dores (Loch Ness), Loch Morlich and Loch Lubnaig. Their nearest gauges are on
rivers (the Ness, the Leny), and a river's level is not the loch's, so they get no row, as an English lake does
(`build_site.lake_gauge`). Aboyne's own station (1.2 km) is on the Tarland Burn, so the Dee's gauge at Woodend is
taken instead.

### What the page would say

All of this is **already decided** wording, with SEPA's name where the EA's would be:

- Conditions box, today only, while the reading is under 24 hours old: **River level** "Usual level, steady", under
  it "0.43 m at Peebles". At a loch, **Lake level**.
- The place section's longer line, with the distance and "Not part of the level", as now.
- Above the usual range: "**River high**: the gauge at Peebles is above its usual range. A separate hazard, not part
  of the pollution level." Rising more than a fifth of the range in six hours: "**River rising fast**: the gauge at
  Peebles rose 0.40 m between 08:45 and 14:30." (made-up figures; `flows.flow_state`, unchanged).
- **New**, for Terms and the data page: "River and loch levels: SEPA, Time Series Data Service. Contains public
  sector information licensed under the Open Government Licence v3.0." SEPA asks to be acknowledged; its exact
  preferred wording was not on the pages I read [not checked].

### One thing that differs from England, to check before wiring

The EA gives each gauge a typical range. SEPA gives none, so the script uses the 5th to 95th percentile of five
years of daily mean levels (Peebles: 0.149 to 1.019 m). The words "Low", "Usual level", "High" and "Very high" cut
that range at the same points as in England (`RiverState.label`). Whether a 5th to 95th percentile range sits where
the EA's typical range sits is **not checked**. The check: at about ten English gauges, compare the EA's
`typicalRangeLow` and `typicalRangeHigh` with the same percentiles of five years of the gauge's daily means from the
EA Hydrology API (one request a gauge, no Open-Meteo). If they differ, pick the percentile pair that matches.

Two smaller notes. December is wet, so a year-round range reads "High" more often in winter (Loch Maree tonight);
England's does the same. The Tummel at Pitlochry and the Garry at Killiecrankie run through a hydro scheme, so their
level follows releases as well as rain [inferred, not checked].

### Wiring it later, in order

1. The range check above.
2. In `build_site.attach_river_levels`, for the Scottish trial places only, call `fetch_sepa_levels.run`'s parts:
   keep each place's station and usual range for a week, as `flows.level_lookup` keeps the EA's picks, so a build
   asks only for each gauge's last six hours. That is 10 gauges, 10 requests and about 10 credits a build.
3. The credit line on Terms and the data page, and a DESIGN.md entry.
4. Quota: the 5,000 credits a day are counted by IP, so a GitHub runner shares them with whoever else used that IP
   [inferred from SEPA's wording]. A refused or failed request must leave the row out, never say "Usual level".

## What the script does

`scripts/fetch_sepa_levels.py` reads `spots-scotland.csv`, asks SEPA for the station list once, picks each place's
gauge, and for each gauge asks for its series list, its last six hours of 15-minute levels and five years of daily
means. It prints each place's row and can write the results to a JSON file outside `data/` (it refuses a path
under `data/`). The `river_state` it makes has the fields the site reads (`flows.reading_fields`, `rise_6h_m`,
`same_river`, `water`), so wiring it needs no change to the page.

`tests/test_sepa_levels.py` parses SEPA's own answers of 11 Dec 2026 in `tests/fixtures/sepa_levels/` (the station
list cut to the 181 stations within 20 km of a Scottish place, Peebles's and Ross Priory's series lists, and Peebles's
values), with no network: the picks, the loch rule, the bracket rule, the usual range, a stale reading, the row's
words and the requests `run` makes.

Requests made for this file on 11 Dec 2026: SEPA, 2 station lists, 12 series lists and 22 value requests, under 60
credits; OPW, 1 GeoJSON. No Overpass, no Open-Meteo, no sign-ups.
