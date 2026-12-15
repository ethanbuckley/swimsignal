# Northern Ireland data audit, December 2026

Written 15 December 2026 for workstream 4 of the UK and Ireland expansion brief. It updates the Northern
Ireland parts of [IRELAND-PLAN-2026-10.md](IRELAND-PLAN-2026-10.md) and answers the brief's per-nation list.
Free data and existing compute only. No reserved outcome or sealed experiment was opened: the only sample
data read is the committed `data/research/sample_history_northern_ireland.v1.json`, and only to count rows
by date and site, never values.

Marks: **[checked]** means I read the source or queried it on 15 Dec 2026 (section 12 lists URLs). *[inferred]*
is a deduction no source settles. **[not checked]** is an open question.

Route note: this session's container cannot reach DAERA, NI Water or DfI (proxy 403). The checks went through
the web-fetch tool, which reached DAERA's ArcGIS services and public pages. Counts came from ArcGIS
`returnCountOnly` queries, which return a single number.

## 1. Summary

Northern Ireland is better placed than the October plan found, in two ways that were not known then.

1. **DAERA runs its own daily pollution prediction** at six bathing waters (Castlerock, Portrush East Strand,
   Waterfoot, Ballyholme, Ballywalter, Newcastle). Its layer is public in DAERA's open-data organisation and
   was updated at 17:31 UTC today, reading "No Prediction Currently Available" out of season. [checked]
2. **NIEA publishes every confirmed blue-green algae bloom location** under the Open Government Licence,
   updated weekly: 768 report points since 2024, 218 of them in the Lough Neagh catchment. [checked]

This PR shows the algae confirmations on Northern Irish water pages. DAERA's prediction is built behind a switch, `DIPCAST_NI_PREDICTIONS`, which stays off until DAERA confirms the layer's reuse terms (Ethan's decision, 15 Dec 2026; section 10). The sewage forecast is still blocked for
the same reason as in October: NI Water's spill data cannot be reused without its written approval, and
only about a fifth of overflows are monitored. Northern Ireland has no official river E. coli
monitoring at all, so it cannot validate a river bacterial model. Its value for machine learning is
coastal and lough data, not rivers.

## 2. Monitoring locations

| What | Count | Source and date |
|---|---:|---|
| Designated bathing waters | 33 (32 coast, 1 inland: Rea's Wood, Lough Neagh) | DAERA monitoring points layer, read 15 Dec [checked] |
| Bathing waters in DAERA's predictive model | 6 | `Bathing_Waters_Predictive_Modelling_view`, `pm_in_scope = 'Yes'` [checked] |
| Bathing waters with an EDM-monitored overflow nearby | 31 of 33 | NI Water EDM page [checked] |
| Storm overflows | 2,458 (Aug 2026) | NI Water [checked in Oct and today] |
| Event duration monitors (EDMs) | 500 (Aug 2026); about 1,000 planned by 2028, "roughly 40%" | NI Water [checked] |
| Overflow points in DAERA's copy of NI Water's May 2024 asset list | 2,482, of which 82 flagged `Monitored = Yes` | `NIW_Predicted_Overflow_Assets_Data_May24`, layer 32 [checked]; licence not stated, see section 6 |
| River chemistry samples, 1990 to 2024 | 178,680 rows in 61 named primary basins | NIEA `River_Water_Quality_Monitoring_1990_to_2024_All_Parameters` [checked]; station count [not checked] |
| Lough Neagh high-frequency probes | 3 in-lough buoys, 6 river stations | DAERA Lough Neagh dashboard FAQ [checked] |
| Lough Neagh nearshore chemistry and algae sites | 9, monthly | same [checked] |
| Confirmed blue-green algae report points | 768 (latest confirmation in 2026: 351; 2025: 195; 2024: 222) | `BGA_Confirmed_Locations_PublicView` [checked]. Each row is a report point; many repeat a place (about 110 around Rea's Wood alone) |
| DfI Rivers water level stations | about 130 (about 80 on rivers, the rest on loughs and the sea) | DfI pages [checked] |
| Shellfish flesh E. coli (FSA) | yearly CSVs for 2025 and 2026, monthly samples | data.gov.uk previews [checked]; site count [not checked] |

## 3. Independent river systems

- **Bathing waters:** 32 of 33 are coastal, so the bathing programme covers one freshwater system (Lough
  Neagh) at one site. [checked]
- **River chemistry:** 61 named primary basins, but many are tributaries of one outlet. The Upper Bann,
  Blackwater, Ballinderry, Moyola, Six Mile Water and others all drain into Lough Neagh and out by the
  Lower Bann. *[inferred]* the independent outlets number about 20 (Foyle, Erne, Bann, Lagan, Newry,
  Quoile and the small coastal streams); a count needs the river network, not done here.
- **Cross-border systems:** the Erne and the Foyle run between Northern Ireland and the Republic. Any
  model split by geography must keep each of these whole, on one side of a train/test line.

## 4. Measurements by year and season

Bathing-water samples in the committed sample history (DAERA's yearly results pages, 2017 to 2026), counted
by date only:

| Year | Samples | 1 Jun to 15 Sep | Outside that window (late May, mid Sep) | Waters |
|---|---:|---:|---:|---:|
| 2017 | 520 | 494 | 26 | 26 |
| 2018 | 520 | 494 | 26 | 26 |
| 2019 | 520 | 493 | 27 | 26 |
| 2020 | 130 | 130 | 0 | 26 |
| 2021 | 312 | 286 | 26 | 26 |
| 2022 | 431 | 405 | 26 | 26 |
| 2023 | 660 | 627 | 33 | 33 |
| 2024 | 660 | 627 | 33 | 33 |
| 2025 | 661 | 628 | 33 | 33 |
| 2026 | 658 | 624 | 34 | 33 |
| **All** | **5,072** | | | |

By month: May 262, June 1,399, July 1,321, August 1,400, September 690. None from October to April.

- 2020 and 2021 are short (Covid-19). *[inferred]* from the dates; DAERA's pages were not reread for a reason.
- Seven waters start in 2023 (Brompton Bay, Cushendall, Donaghadee, Drain's Bay, Portmuck, Rea's Wood,
  Warrenpoint), with 75 to 81 samples each. The other 26 have 173 or 174.
- **Gap:** DAERA's May 2026 consultation says all 33 waters have been monitored year-round, monthly, since
  2024, and that out-of-season results are shown online. Those winter samples are not in our file, and I did
  not find where DAERA publishes them. [not checked] This is the cheapest winter data to find in Northern Ireland.

## 5. Sampling frequency and purpose

- **Statutory bathing samples:** 20 per water per season, 1 June to 15 September; results go up weekly
  and within about 24 hours after a poor result or pollution incident. [checked, consultation p.6, 12, 17]
- **Purpose:** routine, on a schedule set before the season. The results pages do not mark extra or
  reactive samples. This is the opposite of the Welsh river problem: Northern Irish bathing samples are
  not biased towards pollution incidents, as far as the published tables show. *[inferred]*
- **Change coming:** DAERA consulted (29 May to 21 Aug 2026) on risk-based sampling: fewer samples (at
  least monthly) at stable Excellent waters, more at variable ones, and on longer or year-round seasons. If
  adopted, the number of samples per water will vary, and models must weight by water, not by sample.
- **River chemistry:** WFD surveillance, typically monthly; no bacteria. [checked: parameter list]
- **Lough Neagh buoys:** every 30 minutes, published with a 7-day lag. Rivers monthly. Nearshore
  chemistry monthly, published up to two months later. All "non-validated". [checked]
- **Algae confirmations:** reactive by nature (public reports through the Bloomin' Algae app or the
  pollution hotline, then NIEA confirms). They show where blooms were seen, not where they were absent.

## 6. Endpoints, licences and commercial reuse

| Source | Endpoint | Live or historical | Licence and commercial reuse |
|---|---|---|---|
| DAERA bathing monitoring points | `services-eu1.arcgis.com/kswen6BYexuc1SUk/.../Bathing_Water_Monitoring_Points_Public_View_PRD/FeatureServer/0` | Latest indicator and time | OGL v3.0 (dashboard statement, Oct) [checked]. Commercial reuse allowed with attribution |
| DAERA results pages | `daera-ni.gov.uk/articles/bathing-water-data-{year}`, 2017 to 2026 | Historical, HTML tables | OGL v3.0 (Crown copyright page) [checked in Oct] |
| **DAERA predictive model** | `.../Bathing_Waters_Predictive_Modelling_view/FeatureServer/0` | Daily, at 6 waters | Item public, owner `DAERA_OpenContent`, created 27 Aug 2026; licence field empty [checked]. *[inferred]* OGL, as DAERA's other content; **confirm with DAERA before the 2027 season** |
| **NIEA blue-green algae confirmed locations** | `.../BGA_Confirmed_Locations_PublicView/FeatureServer/0` | Weekly | OGL v3.0, with Ordnance Survey of Northern Ireland information [checked, item licence] |
| NIEA river chemistry 1990 to 2024 | `.../River_Water_Quality_Monitoring_1990_to_2024_All_Parameters/FeatureServer/0`; CSV on `opendata-daerani.hub.arcgis.com` | Historical, yearly update | OGL v3.0 [checked] |
| Lough Neagh dashboard | `daerani.maps.arcgis.com/apps/dashboards/19194a16844f499681d741c41441e68c` | 30 min (7-day lag) | No licence stated; "indicative trends only" [checked]. Ask before reuse |
| NI Water EDM data | Map on `niwater.maps.arcgis.com`; yearly spreadsheet | Yearly summaries, 2023 to 2025 | Legal notice: personal, non-commercial use only; copying, storing or showing needs written approval [checked in Oct]. **Not usable** |
| NI Water asset list on DAERA's site | `.../NIW_Predicted_Overflow_Assets_Data_May24/FeatureServer/32` | Snapshot, May 2024 | No licence stated; NI Water's data, so its legal notice should be assumed. Counted only; nothing stored |
| DfI Rivers levels | Viewer at hydrometcloud.de, downloads by hand | Near real time | DfI's page links OGL v3.0 but does not say it applies; no API [checked] |
| FSA shellfish E. coli | `fsaopendata.blob.core.windows.net/opendatacatalog/northernirelandmicrobiologicalresults*.csv` | Monthly, yearly files | OGL v3.0 "except where otherwise stated" [checked, data.gov.uk] |
| Rain, sea temperature, tides | Already used by the build (Open-Meteo, ERA5-Land, Copernicus Marine) | Live and historical | As recorded in DATA-SOURCES-2026-12 |

## 7. Swimming locations

- **Now:** 33 water pages with DAERA's indicator, every sample since 2017, past samples by rain, a
  provisional water temperature, tide streams at 25 waters and one line at 7, and RNLI lifeguards at 13.
  [checked in repo docs]
- **Inland:** only Rea's Wood is designated, and DAERA advises against bathing there in 2026. Popular
  inland swims (Lough Erne, Lough Neagh shores, Castlewellan Lake, the Lagan) have no official samples.
  For those, the only official water information is the algae confirmations and, on Lough Neagh, the
  dashboard.
- **Candidate sites:** DAERA's consultation proposes a "candidate site" stage and an annual list, which could
  add inland and river sites. Watch the consultation outcome. [not checked: no outcome published]

## 8. Coverage gaps

1. **No river bacteria.** NIEA's river chemistry has no E. coli or coliforms. No citizen-science river
   E. coli series was found. [checked for NIEA; search only for others]
2. **Spills.** About 20% of overflows monitored, no live feed, and no reuse permission.
3. **Winter bathing samples** exist (monthly since 2024) but are not in our file (section 4).
4. **River levels** have no API.
5. **Lough Neagh data** has no stated licence.
6. **DAERA's in-season prediction wording** has not been seen: the layer appeared after the 2026 season's
   last weeks began. The page shows it as given.

## 9. Implementation effort and running costs

| Step | Effort | Running cost |
|---|---|---|
| Built here: algae line, and the prediction line behind its switch | Done in this PR | 1 more request per build to DAERA's ArcGIS (2 with the switch on); response sizes not measured |
| Log DAERA's daily predictions for a 2027 comparison (`log_daera_prediction_v1`) | 1 day | One row per water per day; no new request (reuses this PR's answer) |
| Find and read DAERA's winter samples | 0.5 to 2 days, depending on where they are | Yearly |
| FSA shellfish E. coli as a research table | 1 day | Yearly download, about 2 files |
| NIEA river chemistry for Galileo pretraining | 1 to 2 days (178,680 rows, paged at 2,000 = about 90 requests, once) | Once a year |
| Sewage forecast in Northern Ireland | IRELAND-PLAN steps IE5 to IE7, about 8 to 14 days | Blocked on NI Water's written approval |
| River levels | 1 to 2 days after DfI agrees a route | Unknown |

All of these run on the existing build and the Mac. None needs paid data.

## 10. What this PR builds

- `northern_ireland.attach_extras`: one request for the algae layer, and a second for DAERA's predictions
  only when `DIPCAST_NI_PREDICTIONS` is "1". Each fails on its own and adds `algae` or `prediction` to
  Northern Irish waters. Called in `build_site.py` after the list; health in `health.json` under
  `northern_ireland.extras`.
- **Off by default:** with the switch on, a water's card and page show "DAERA's pollution prediction for
  today, ..." in DAERA's words, only when the prediction is dated today. The switch is in `switches.toml`,
  off, because the layer states no licence. Off, the layer is not requested at all.
- They show a dated line when NIEA confirmed blue-green algae within 1 km of the sampling point in the last
  365 days, with the Public Health Agency's advice and links. No line ever says "no algae". On today's
  data, Rea's Wood gets the line. *[inferred]* from about 110 report points near it; the other 32 waters
  are coastal and the build's health record will say how many get one.
- Tests in `tests/test_ireland.py`; `data.html` and `DESIGN.md` updated.

## 11. Opportunities for independent ML validation

1. **DAERA's predictions as an official comparator (best new opportunity).** Log DAERA's daily prediction
   at its six waters from June 2027, and score it and SwimSignal's frozen coastal model against the 2027
   samples. Northern Ireland would be the first nation where SwimSignal can compare itself with the
   regulator's own forecast on the same days. Protocol before the season, no reading of 2027 samples
   before the read date.
2. **2017 to 2022 coastal samples.** ANYWATER-UK scored England's frozen coastal model on Northern Irish
   samples from 2023 to 2026 only. The repo records no fit or score on the 2,433 samples of 2017 to 2022 at
   26 waters. *[inferred]* They could give an out-of-time read of the same frozen model, labelled
   development evidence (they have been on public pages). Needs ERA5-Land rain over Northern Ireland for
   2017 to 2022 [not checked whether the bulk download covers it].
3. **Shellfish E. coli** is monthly and year-round. It measures shellfish flesh, not water, so it cannot
   validate a swimming forecast. It could test whether a winter rain signal exists in Northern Irish
   loughs, as a research question of its own.
4. **Algae.** Confirmed reports plus the Lough Neagh buoys' phycocyanin could check the satellite algae
   index on Lough Neagh (LAKE-ALGAE-SATELLITE-TEST found the product reaches it). Reports are reactive, so
   use them as positives only, never as a sample of negatives.
5. **Galileo.** NIEA river chemistry (ammonia, BOD, suspended solids, 1990 to 2024) is usable for
   self-supervised pretraining. Leakage rule: keep the Erne and Foyle whole and on the same side of any
   split as their Republic parts, and keep every Lough Neagh tributary with Lough Neagh. Northern Ireland
   offers no river E. coli to test against.

## 12. Organisations to approach (nothing sent)

Drafts 9.1 (NI Water), 9.4 (DAERA bathing) and 9.6 (DfI Rivers) in IRELAND-PLAN-2026-10 still stand. Add
these questions; Ethan decides who sends what.

| Organisation | Ask | Why |
|---|---|---|
| DAERA, bathing waters (Marine.InfoRequests@daera-ni.gov.uk) | Licence for the predictive model layer; the in-season wording and what `pm_publish_override` means; where winter samples are published; a file of results | Section 6 and 8 |
| NI Water (waterline@niwater.com) | Written approval for EDM data (as 9.1); the "near real-time event data at bathing waters" proof of concept named in the Better Beaches Forum plan | The only spill route |
| NIEA, Lough Neagh (waterinfo@daera-ni.gov.uk) | Licence for the Lough Neagh dashboard data | Section 6 |
| DfI Rivers | A supported route to the level data (as 9.6) | No API |
| AFBI | Lough Neagh long-term monitoring and any bacterial work | Research partner; holdings not checked |
| Ulster University, Queen's University Belfast | River and estuary E. coli research datasets | No official river series exists |
| Councils running bathing waters (seven operators named in DAERA's layer) | Local swim spots and signage plans | Swimming locations beyond the 33 |

### 12.1 Draft to DAERA (not sent; for Ethan's review)

To: Marine.InfoRequests@daera-ni.gov.uk (the address on DAERA's bathing water page, per IRELAND-PLAN 9.4)
Subject: Reuse of the bathing water prediction layer and out-of-season results

> Dear DAERA bathing waters team,
>
> I'm a third-year Natural Sciences student at University College London, developing SwimSignal
> independently alongside my studies. SwimSignal gives open-water swimmers water-quality information, and
> already lists Northern Ireland's 33 bathing waters with your latest indicator and a link to each profile,
> credited to DAERA under the Open Government Licence. The platform is currently free to use. I'm exploring
> potential future commercial services for swimming venues and event organisers and would therefore
> appreciate clarification of any licensing restrictions on research, model training, derived forecasts
> and commercial use.
>
> 1. Your "Bathing Waters Predictive Modelling view" layer on ArcGIS Online gives a daily prediction at six
>    bathing waters. Its licence field is blank. May we show those predictions, in your words, dated and
>    credited to DAERA, under the Open Government Licence v3.0? May we keep a daily record of them, to
>    compare them with the season's sample results?
> 2. What does the layer's "Predictive Model Override" field mean, and what wording does the prediction
>    use during the season?
> 3. Your bathing waters consultation says all 33 waters have been sampled monthly out of season since
>    2024. Where are those results published, and is there a downloadable file of all results?
>
> Best,
> Ethan Buckley

## 13. Ranked next steps for Northern Ireland

1. Merge this PR (Ethan). The algae line appears where a bloom was confirmed near a water (Rea's Wood on
   today's data). DAERA's prediction stays off.
2. Ask DAERA the licence question in section 12 before June 2027. Its answer decides the switch.
3. Build the prediction logger and write the 2027 comparison protocol (section 11, item 1) before 1 June 2027.
4. Find DAERA's winter samples.
5. Keep the sewage forecast parked until NI Water answers.

## 14. Sources (read 15 Dec 2026 unless stated)

- DAERA ArcGIS services directory: https://services-eu1.arcgis.com/kswen6BYexuc1SUk/arcgis/rest/services
- Predictive model layer: `.../Bathing_Waters_Predictive_Modelling_view/FeatureServer/0` (lastEditDate 2026-12-15 17:31 UTC); item 8705a7e68b9f48e589539b3dac6ce745
- Algae layer: `.../BGA_Confirmed_Locations_PublicView/FeatureServer/0`; item 6e46a584f64d474cafc9fda33c03aea7
- NI Water asset copy: `.../NIW_Predicted_Overflow_Assets_Data_May24/FeatureServer/32`
- River chemistry: https://www.data.gov.uk/dataset/15ec8080-ee1c-469b-858e-546d2fb57c27/riverwaterqualitymonitoring-1990to2024-allparameters13
- Lough Neagh viewer news (5 Jan 2026): https://www.daera-ni.gov.uk/news/daera-launches-lough-neagh-blue-green-data-viewer
- Lough Neagh dashboard FAQ: https://www.daera-ni.gov.uk/articles/lough-neagh-water-quality-dashboard-faq
- Bathing waters policy consultation (May 2026): https://www.daera-ni.gov.uk/sites/default/files/2026-05/26.27.028%20Consultation%20of%20Bathing%20Waters%20Policy%20Review%20for%20NI_0.PDF
- Better Beaches Forum action plan (Oct 2025): https://www.daera-ni.gov.uk/sites/default/files/2026-04/Appendix%201.PDF
- NI Water EDMs: https://www.niwater.com/about-your-water/storm-overflows/storm-event-duration-monitors
- DfI water level network: https://www.infrastructure-ni.gov.uk/articles/dfi-rivers-water-level-network and https://www.infrastructure-ni.gov.uk/articles/introduction-rivers-and-lough-levels
- FSA shellfish results: https://www.data.gov.uk/dataset/a8cffab7-30fb-480b-8c40-ae6309253a76/northern-ireland-microbiological-results
- Public Health Agency, blue-green algae: https://publichealth.hscni.net/directorates/public-health/health-protection/severe-weather/health-risk-humans-blue-green-algae
