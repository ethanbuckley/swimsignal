# Data we hold and don't show, and data worth adding: December 2026

Written 11 December 2026 against main `a1df29be`. Two questions: what do we already fetch or store that no visitor
sees, and what open UK and Ireland data would a swimmer or paddler use that we don't have. The one quick, licensed,
swimmer-facing addition is built in the same PR: RNLI lifeguards on beach pages (below).

Marks: **[checked]** I opened the page, made the request or read the code today. **[not checked]** I only saw a search
snippet or could not open the page. Earlier records are cited where they already answer the question:
[SOURCE-INVENTORY-2026-11](SOURCE-INVENTORY-2026-11.md) (samples, sondes, flows, spill feeds),
[RESEARCH-EXPANSION-2026-12](RESEARCH-EXPANSION-2026-12.md) (sea temperature, tides, waves, thunder, UV, cloudiness)
and [OPPORTUNITIES-2026-12](OPPORTUNITIES-2026-12.md).

## How the inventory was done

I listed every file under `data/` (raw, processed, research, eval2027, advisories) and every fetcher (`scripts/fetch_*`,
`make_*`, `refresh_*`, `import_*`, `export_*` and `src/dipcast/ingest/`). For each I grepped `scripts/build_site.py`,
`src/dipcast/site/` (and `preview/`), `src/dipcast/pages/`, `prototypes/research-lab/` and the modules the build imports,
then followed a module where the build reaches it indirectly (water_pages, model/forecast, quality). [checked]

Most of what we hold is shown somewhere: forecasts, river levels, water temperature, sondes (ammonium, dissolved oxygen,
turbidity), the tide's stream, tide times, sea temperature, ratings history, sample histories in all five nations,
spill durations, dry-weather spills, WINEP deadlines, overflow upgrades, RNAGS pressures, lake ranges, satellite algae,
Wessex river samples, Waterhead samples and official advice. Models, frozen evaluations, shadow logs and their
inputs (`data/processed/*.pkl`, `live_status/`, `radar_shadow/`, `regional/`, `combined/`, `data/eval2027/`,
`data/research/coastal/`, the satellite candidate files) are held on purpose and must stay off the pages until they
pass (AGENTS.md). They are not listed below.

## Held and not shown

| Rank | What we hold | Where | What a swimmer would get | Licence | Effort |
|---|---|---|---|---|---|
| 1 | Each company's own 2025-26 discharge events, per overflow, with start and stop times (Anglian, Severn Trent, Wessex, Yorkshire, plus EA start/stop) | `scripts/import_company_events.py` writes `data/processed/company_events_*.parquet`, local only. Used for tests ([EVENT-RECORDS-2026-11](EVENT-RECORDS-2026-11.md)) | On an overflow's record sheet: the dates it spilled last season beside the yearly count, such as "Spilled on 14 of 92 summer days in 2025, last on 28 Sep" (made-up figures) | CC BY 4.0 for the company layers, OGL for EA (EVENT-RECORDS section 2) [checked] | M: a build-time join and a sheet row; the files are not in the repo, so the build needs a cached copy or a fetch |
| 2 | Thames Water's discharge alerts since April 2022 | `scripts/import_thames_alerts.py` writes `data/processed/thames_alerts.parquet`, local only; "nothing is published" | The same for Thames overflows, with four seasons: how often each one upstream spilled in summer | Thames Water API terms, CC BY 4.0 wording (`ingest/thames_alerts.py`) [checked] | M, as rank 1 |
| 3 | 115 swim places mapped in OpenStreetMap (`leisure=bathing_place` or `swimming_area`) with their tags: lifeguard, supervised, access, fee | `data/raw/osm_swim_candidates.csv`, used only to choose new spots | On the map, "Other places people swim near here", and on a spot's page "OpenStreetMap marks this as unsupervised" where tagged | ODbL; shown as a produced work with the OSM credit the site already carries | S to M: a layer on the map; tags are sparse (most rows have no lifeguard or fee tag) |
| 4 | Lake residence times (HydroLAKES) | `data/raw/lake_residence.csv`, used by the lake model and map clicks | how long a lake's water takes to flush through, which says why a lake can stay affected after rain | HydroLAKES CC BY 4.0, already credited in Terms [checked] | S, but low value to a swimmer's day |
| 5 | The seasonal overflow ledger | `data/research/overflow_ledger_season.v1.json`, research only | Summer-only spill counts per overflow. Overlaps the record's own seasonal chart, so low value | EA OGL | S, low value |

Not counted as gaps: sunrise and sunset (already the "Daylight" line in a day's conditions, `preview/model.js`); the
EA's own pollution risk forecasts (already shown via `coastal.py`'s `riskLevel`); river flow (the level line).

## New sources

| Rank | Source | What a swimmer or paddler gets | Licence, as read | Access | Effort |
|---|---|---|---|---|---|
| **Built** | **RNLI Lifeguard Units** ([dataset page](https://data-rnli.opendata.arcgis.com/datasets/5575e661eb8d40e9aff0f93f4e8d4c79)) | On a beach's page: whether the RNLI lists a lifeguard unit at this beach, or the nearest within 5 miles, with the RNLI's own page for its dates and hours | RNLI GIS Open Data Licence: copy, publish, distribute, commercial and non-commercial, with "Contains Open Data licensed under the GIS Open Data Licence" and a link. Revocable, not sub-licensable, content not to be changed, not to be used in a way that harms the RNLI [checked, from the item's `licenseInfo`] | ArcGIS FeatureServer, no key; 254 units in one request, 78 KB [checked] | Done here |
| **Built next** | Cefas WaveNet buoys (built 11 Dec 2026, see DESIGN.md "Wave buoy readings on a beach's page") ([data policy](https://www.cefas.co.uk/data-and-publications/wavenet/data-policy/), [holding](https://data-api.cefas.co.uk/api/holdings/21682)) | Measured now at the nearest buoy: wave height, period, direction and sea temperature. "Waves 0.6 m every 7 s at the Liverpool Bay buoy, sea 10.8 °C, 09:30" | OGL v3 for the Cefas holding; "© Crown copyright, [year]" and the source named. Some third-party buoys on the WaveNet site are restricted. Rechecked 11 Dec from the holding's own metadata (recordset 12651, licence 1 = Open Government Licence; statement "Contains public sector information licensed under the Open Government Licence v3.0") [checked] | `https://data-api.cefas.co.uk/api/export/12651?format=csv`, no key, last 48 h, 18 deployments, not quality-checked [checked by the research agent] | S to M: one request a build; the page names the buoy and its distance, as tide times do. Most buoys are offshore, so say it is the buoy's sea, not the beach's |
| 2 | Canal & River Trust slipways and locks ([open data hub](https://data-canalrivertrust.opendata.arcgis.com)) | For paddlers: the nearest slipway to a river or canal spot, by name and distance, and locks to portage around | Slipways and locks: OGL. The canal network lines are a non-commercial Trust licence, so not those [checked by the research agent] | ArcGIS REST, no key | M. Stoppages and closures are only web pages and emails, no API |
| 3 | NaPTAN bus and rail stops ([download](https://beta-naptan.dft.gov.uk/download)) | In "How to get there": the nearest bus stop and station on foot, with names, where no guide says it yet | OGL v3, © Crown copyright [checked by the research agent] | One national CSV, about 102 MB; API allows 200 requests an hour. A yearly cut to stops within 2 km of a place | M |
| 4 | Galway County Council beach lifeguard hours ([data.gov.ie](https://data.gov.ie/api/3/action/package_show?id=beach-lifeguard-service-locations)) | Lifeguard hours on 16 Galway beaches and lakes, the Irish half of the RNLI addition | CC BY 4.0 [checked by the research agent] | ArcGIS, no key. Hours are free text ("Weekends in June. 7 Days a Week in July and August") | S, small reach. The other councils that once published copies now return 404 |
| **Built** | OpenStreetMap toilets and car parks (built 11 Dec 2026, see DESIGN.md "Toilets and car parks from OpenStreetMap") ([attribution](https://osmfoundation.org/wiki/Licence/Attribution_Guidelines)) | "Toilets 200 m, car park 350 m" within 1 km of a place or a beach, where the practical guide has no verified note; where it has one, "Also mapped nearby" after it | ODbL. A page is a produced work with the OSM credit. The committed extract, `data/raw/amenities.json`, is a derivative database and is offered under the ODbL (LICENSE-DATA.md) | First cut through the Overpass API, 27 queries at least 12 s apart; since 12 Dec 2026 made from Geofabrik's Great Britain and Ireland extracts (`make_amenities.py --pbf`; this machine is banned from overpass-api.de). The build asks nothing. Slipways and cafes not done | Done: cut 11 Dec 2026, remade from the extracts 12 Dec with the accessible toilet and disabled parking keys at every place and water (DESIGN.md "Getting in for every place and water, from OpenStreetMap's extracts"), lay-bys left out. 122 of 141 places and 872 of 906 waters with one within 1 km. Rerun once a year |
| 6 | Marine Institute Irish wave buoys ([ERDDAP](https://erddap.marine.ie/erddap/info/IWaveBNetwork/index.json)) | Waves and sea temperature off the Irish coast | CC BY 4.0 [checked by the research agent] | ERDDAP, no key | S after rank 1, but five buoys, all far offshore |
| 7 | Copernicus Marine waves and sea temperature at 1.5 km | Waves at every beach, forecast | Free with Ethan's account | A daily fetch needs the login where the build runs | Already proposed: RESEARCH-EXPANSION ranks 1 and 3 |
| 8 | Channel Coastal Observatory buoys ([API terms](https://coastalmonitoring.org/ccoresources/api/)) | Inshore wave buoys, often nearer a beach than Cefas's | OGL with a set line | An API key per domain by a form, Referer must match | Ethan's step: the form. Already in RESEARCH-EXPANSION |
| 9 | EA blue-green algae notices, Cumbria and Lancashire ([table](https://engageenvironmentagency.uk.engagementhq.com/blue-green-algae-in-cumbria-and-lancashire/faqs)) | Dated bloom reports at Lakeland lakes | No licence stated on the page [checked by the research agent] | A web table, updated 9 Dec 2026 | Ethan's step: ask the EA about reuse. No open dataset in England, Wales (NRW gives only a hotline) or Scotland [SEPA not confirmed] |
| 10 | Scottish Water overflows (Scottish Government copy, [FeatureServer](https://services3.arcgis.com/SClJFeTjrkPbtMzT/arcgis/rest/services/Scottish_Water_Overflow_Map_Data/FeatureServer)) | Live overflow status in Scotland | Listed as OGL on data.gov.uk; Scottish Water's own page refused the fetch [not checked] | Hourly | Already used: `ingest/scottish_water.py` feeds the Scottish trial |
| 11 | Dŵr Cymru storm overflow map | Live overflow status in Wales | No licence found; the map page refused the fetch [not checked]. Memory note: Dŵr Cymru has no data licence | Not usable | Ethan's step: ask Dŵr Cymru. NRW said in November that EDM comes from the companies |

Looked at and not worth adding:

- **OS Open Greenspace access points** are gates into parks, not ways into water.
- **Natural England open access land (CRoW)**. It does not give a right to swim: Schedule 2 of the CRoW Act 2000 lists
  bathing in non-tidal water among the things not allowed on access land
  ([legislation.gov.uk](https://www.legislation.gov.uk/ukpga/2000/37/schedule/2)). A map of it would mislead. Scotland
  is the opposite: the Land Reform (Scotland) Act 2003, section 32, counts inland water as land for access rights
  ([legislation.gov.uk](https://www.legislation.gov.uk/asp/2003/2/section/32)). That is a sentence for Scottish pages,
  not a dataset.
- **Met Office DataHub**: an account, a small free allowance and no marine product found. The inshore waters forecast
  is OGL text, but the terms forbid scraping it and there is no open API.
- **UKCEH NRFA river flow**: display is allowed, republishing downloads is not, and EA levels already cover the spots.
- **Surfers Against Sewage Data HQ**: terms of use with no named licence or API. Ask them first if wanted.
- **The EA consents register**: internal use only, not publishable (memory note, October 2026).

## Built in this PR: RNLI lifeguards on beach pages

A beach's water page (England, Wales, Scotland, Northern Ireland) gets a "Lifeguards" section after its record:

- An RNLI unit within 0.5 km of the sampling point: "**RNLI lifeguards in season.** The RNLI lists a lifeguard unit
  at this beach: Sennen."
- Otherwise the nearest within 5 miles: "**No RNLI lifeguards listed here.** The nearest RNLI lifeguarded beach is
  Gyllyngvase, under a mile north-east."
- Then: lifeguards are not on duty all year, the RNLI's page gives the dates and hours, swim between the red and
  yellow flags. A small line: the list's date, that council and club lifeguards are not on it, that a lifeguard is not
  a water test, and the licence statement.

Why 0.5 km: of 578 English and Welsh sampling points, 191 have a unit within 0.5 km. The pairs I read by name from
0.25 to 0.5 km are the same beach (Swanage, Sennen, Exmouth, Formby, Fistral South). Just past it they are neighbouring
coves (Porthgwidden and Porthmeor at 0.52 km, Swanpool and Gyllyngvase at 0.68 km). [checked]

Reach on the live build of 10 December: 208 waters get "at this beach" (England 156, Wales 35, Northern Ireland 10,
Scotland 7) and 155 get the nearest unit (England 114, Wales 28, Scotland 10, Northern Ireland 3). Irish waters get
nothing: the RNLI runs no lifeguards in the Republic. [checked]

The list has no season dates, so the page never gives one. The licence is revocable and asks that the data be shown
unchanged and not used in a way that harms the RNLI: the page shows the RNLI's names and links as given, and says
nothing the RNLI did not. If the RNLI withdraws it, delete `data/raw/rnli_lifeguard_units.json` and the section goes.
Refresh with `python scripts/make_rnli_lifeguards.py` once a year in May, when the RNLI updates the list.

## Ethan's steps

- Optional: email analytics@rnli.org.uk to say we show the units on beach pages. The licence does not ask for it.
- The CCO buoy key form, if rank 8 is wanted.
- Ask the EA (Cumbria and Lancashire) about reusing the algae table, and Dŵr Cymru about its overflow data.
