# Republic of Ireland: data audit and rollout plan, December 2026

Written 15 December 2026 against main `679466f`, for workstream 3 of Ethan's UK and Ireland expansion brief
(15 December 2026). Scotland, Wales, Northern Ireland and the shared architecture are other workstreams and are not
covered here, except where a Republic source crosses the border.

This audit updates [IRELAND-PLAN-2026-10](IRELAND-PLAN-2026-10.md) (4 October). It does not repeat that plan's
source descriptions; it says what has changed, what is now on the site, and what the brief's per-nation questions
come to for the Republic. Nothing here changes the site, an issued prediction, a frozen window or a sealed
experiment. No E. coli, enterococci or status value was read for it: the counting script reads sample dates only,
and a test proves that (below). No email was sent.

Marks: **[checked]** I made the request, read the page or ran the code on 15 December 2026. **[repo]** taken from a
committed file or record, cited. **[search]** only a search result or a page summary said it. **[inferred]** my
reading, not stated by any source. **[not checked]** left open.

## 1. Summary

The Republic is further along than the brief's table suggests. Since October, the site has gained, for the 243 EPA
bathing waters: a directory with ratings and restrictions, every EPA sample since 2014, past samples by rain on 220
coast and estuary cards (England's frozen coastal model passed a transfer test on 24,413 Irish samples it had never
seen), past samples by rain on the inland cards (labelled not tested), and tide times and tidal streams [repo:
FORECAST-MAP-2026-11, DESIGN "Tide times at the nearest gauge"].

What is still missing, and why:

| Missing | Why | What unblocks it |
|---|---|---|
| Any sewage spill forecast | Uisce Éireann still publishes no spill record, live or historical [checked, open data page] | Uisce Éireann. Nothing SwimSignal can do alone |
| River levels at inland places | OPW asks automated users to tell it first [checked] | Ethan sends the OPW email (section 9). Then a small PR |
| A measured sea temperature line | The Copernicus sea line was checked on English beaches only | A frozen-model check against the Marine Institute's coastal temperature loggers (section 6). Runnable now, no contact |
| Wave forecast line | Checked on English beaches only | A check against Irish data; the Irish buoys are offshore (section 6) |
| River E. coli anywhere | No open river E. coli data exists in the Republic: one non-designated river bathing water, 20 samples [checked, counts below] | Councils or research groups (section 10). No route from open data |

**Corrections to the brief's table.** The brief marks "River levels" green for the Republic: true for the data, but it
needs Ethan's email first. "Sea temperature" green: the model covers Ireland, but no Irish check has been run.
"Live sewage monitoring" and "Historical spill records" white: confirmed, nothing is published.

**Correction to our own records.** [DATA-SCOUT-2026-12](DATA-SCOUT-2026-12.md), row 3, proposed OPW sensor `0002` as
river water temperature, "not confirmed on OPW's pages". OPW's API page says that sensor "may be subject to
significant heating in warm weather", so its readings are not representative of the water body [checked]. Row 3
should not be built. The DATA-SCOUT file carries a note pointing here.

## 2. Monitoring locations

| Network | Publisher | Locations | Basis |
|---|---|---|---|
| Bathing waters | EPA | 243: 154 designated, 89 monitored but not designated; 240 with samples | [repo] `sample_history_ireland.v1.json`, fetched 13 Nov 2026 |
| Water level series | OPW | 469 stations, 468 level sensors; 465 in the republishable range 00001 to 41000; 451 of those read within 3 hours | [checked] `waterlevel.ie/geojson/latest/` at 18:00 UTC, 744,634 bytes, 2,047 sensors |
| Hydrometric stations | EPA HydroNet | "over 1,000 active" | [search: EPA page summary]. No API named; "subject to conditions of use" |
| Coastal temperature loggers | Marine Institute | 43 sites in 12 west and north-west bays; 15 with data since May 2022; latest value 8 Oct 2026 | [checked] ERDDAP `ICTempNetwork`, CC BY 4.0 |
| Weather buoys (waves, sea temperature) | Marine Institute | 5 live (M2 to M6), all offshore | [checked] ERDDAP `IWBNetwork`, CC BY 4.0 |
| Tide gauges | Marine Institute | 17 Irish gauges scored; 16 passed the tide check | [repo] DESIGN "Tide times at the nearest gauge" |
| Storm water overflows | Uisce Éireann | about 2,469 overflows (EPA, end of 2024); monitors on 888 by end of 2022; no spill data published | [repo] IRELAND-PLAN 2.4; re-checked open data page today: eight datasets, none on overflows [checked] |
| Council sampling, Dublin | Dublin City Council; Dún Laoghaire-Rathdown | Dublin City: 3 designated and 3 other sites, fortnightly out of season, XLSX dated 10 Dec 2026. DLR: 9 sites, weekly in season, twice a month out of season, one PDF per site | [checked] council pages. Neither states a licence |

## 3. Independent river systems

For bathing waters on the coast "river system" does not apply. For the 20 inland bathing points [checked, counts file]:

- **10 designated lake points sit in 5 EPA hydrometric areas** (7, 25, 26, 27, 29, read from the EPA's codes
  [inferred meaning of the code]). Areas 25 and 26 are both Shannon above Limerick, so Lough Derg (4 points), Lough
  Ennell, Lough Owel and Keeldra Lough are one connected system [inferred]. That leaves **about 4 independent
  systems**: the Shannon, the Fergus (Ballyallia Lake), Loughrea Lake, and the Boyne (Lough Lene) [inferred].
- **10 non-designated Monaghan points** at 7 lakes (Lough Muckno has 3 points) and 1 river (Halton's River). Which
  basins they drain to was not checked [not checked]. Monaghan lies on the Erne and Neagh-Bann catchments, which cross
  into Northern Ireland: any model test must treat them with the Northern Ireland workstream as one cross-border unit.
- **River bathing waters: 1**, Halton's River, 20 samples, 2022 to 2026.

So for any inland E. coli model the Republic adds about 4 independent systems with long records (1,372 samples at
the 20 points). That is too few for an independent inland validation on its own, the same limit the Welsh audit hit.

## 4. Measurements by year and season

From `docs/IRELAND-AUDIT-2026-12-counts.json`, made by `scripts/ireland_audit/count_samples.py` from the committed
EPA history (dates only) [checked]:

| Year | In season (EPA in-season endpoint) | Out of season |
|---|---:|---:|
| 2014 | 1,677 | 0 |
| 2015 | 1,691 | 0 |
| 2016 | 1,867 | 18 |
| 2017 | 1,973 | 14 |
| 2018 | 1,960 | 13 |
| 2019 | 2,008 | 17 |
| 2020 | 2,024 | 9 |
| 2021 | 2,040 | 75 |
| 2022 | 2,098 | 177 |
| 2023 | 2,086 | 165 |
| 2024 | 2,083 | 186 |
| 2025 | 2,159 | 196 |
| 2026 (to 4 Nov) | 2,229 | 164 |
| **Total** | **25,895** | **1,034** |

- 175 waters were first sampled in 2014; 8 were first sampled in 2026.
- The EPA's API page says out-of-season data starts in 2021 [checked]; the committed copy holds 71 rows from 2016
  to 2020 in that endpoint. Not explained [not checked].
- Winter is thin: about 165 to 196 samples a year since 2022, across the whole country. Dublin's councils sample
  more often in winter than the EPA's feed shows [checked, council pages], but under no stated licence.

## 5. Sampling frequency and purpose

- Per water and season: median 9 in-season samples, 10th percentile 5, 90th percentile 15 [checked].
- Median gap between consecutive in-season samples at one water: 12 days. 12.2% of gaps (2,835 of 23,158) are under
  7 days [checked]. A gap that short is extra to the routine schedule: a resample, an investigation or a council's own
  programme [inferred].
- **Purpose is not in the data.** The EPA gives no field for routine, resample or investigation [repo:
  SAMPLE-HISTORY-CONTRACT-v1]. The register records that the EPA's December report drops investigative samples
  [repo: RESEARCH-RECOVERY, "Sample histories next"], so a December copy compared with the November one may show
  which samples were investigative. That comparison reads dates only, and is the cheapest way to answer the
  reactive-sampling question that sank the Welsh river test.

## 6. Forecasts: what can go on the site now, and what needs evidence

| Offer | Status | Evidence | Next step |
|---|---|---|---|
| Directory, ratings, restrictions | Live | Official data shown as published | None |
| Past samples by rain (coast, estuary) | Live | Passed transfer test, 27 Nov 2026 [repo] | None |
| Past samples by rain (lakes, river) | Live, labelled not tested | No unseen rows left for a test [repo] | None possible from open data |
| Tide times, tidal stream | Live | 16 of 17 Irish gauges passed [repo] | None |
| **Sea temperature from the Copernicus model** | Not on Irish pages (they keep the air-based estimate) | Checked on English beaches only: typically within 1.6 °C, which missed the 1.5 °C bar; shipped by Ethan's decision [repo: DESIGN] | **Immediate.** Run the same frozen route against the Marine Institute's loggers: no fitting, no contact, CC BY 4.0. The model's archive starts 4 Aug 2024, so the overlap is about two years at the sites still reporting [inferred from both date ranges]. Caveat: the loggers sit in aquaculture bays, 1 to 24 m deep, not at beaches |
| Waves forecast | Not on Irish pages | Behind a switch for English beaches; checked against English buoys | Needs evidence. The 5 Irish buoys are offshore, so an Irish check would test open sea, not beaches |
| River level at inland places | Not on the site | Not a forecast: a reading, as England's | **Blocked on Ethan's OPW email**, then one PR |
| Weather warnings (Met Éireann) | Not on the site | Not a forecast: official notices | Licence says CC BY 4.0 terms plus warnings must not be altered and must be kept up to date [checked, data.gov.ie]. A build-time copy goes stale between builds, the same problem as the Met Office's warnings (DATA-SCOUT row 6). Needs a browser-side fetch or a written answer from Met Éireann |
| Rain-based bacterial outlook as a chance or level | No | The transfer test supports within-beach order, not a calibrated chance [repo] | A calibration study and a 2027 shadow, as for England's coast |
| Sewage spill forecast | No | No spill data | Uisce Éireann |
| Algae | Official EPA restrictions only | The satellite reading's rules (LAKE-SAT-READING) cover lakes generally | Satellite reading at Irish lakes is a later step; missing imagery is never a negative |

## 7. Live and historical endpoints

| Data | Endpoint | Live / historical |
|---|---|---|
| Bathing waters, samples, alerts | `https://data.epa.ie/bw/api/v1/` (`locations`, `measurements/in-season`, `measurements/out-season`, `alerts`) | Both; samples since 2014. Alerts: 0 in force at 18:00 UTC today [checked] |
| Water levels | `https://waterlevel.ie/geojson/latest/`; `/data/{day,week,month}/<station>_<sensor>.csv` (5 weeks); Hydro-Data for full records | Both |
| Coastal temperature | `https://erddap.marine.ie/erddap/tabledap/ICTempNetwork` | Historical, delayed (latest 8 Oct 2026) |
| Buoys | `https://erddap.marine.ie/erddap/tabledap/IWBNetwork` | Live, hourly since 2001 |
| Warnings | `https://www.met.ie/Open_Data/json/warning_IRELAND.json`, RSS | Live; archive dataset on data.gov.ie |
| Overflow points (no spill data) | EPA LEMA emission points layer | Static; 1,180 of 1,739 overflow points at placeholder positions [repo: IRELAND-PLAN 2.4] |

Network: the cloud container and the Mac's shell are both refused by every Irish host above. The Mac's built-in
browser reached the EPA, OPW and the Marine Institute today [checked]. GitHub's runners reach the EPA (the build
already reads it) [repo].

## 8. Licences and commercial reuse

| Source | Licence | Commercial reuse |
|---|---|---|
| EPA bathing water API | CC BY 4.0 [checked] | Allowed with attribution |
| OPW waterlevel.ie | CC BY 4.0; courtesy email first; only stations 00001 to 41000 [checked] | Allowed with attribution |
| Marine Institute ERDDAP | CC BY 4.0 [checked] | Allowed with attribution |
| Met Éireann warnings | Custom licence: CC BY 4.0 terms plus no alteration and kept up to date [checked] | Allowed, under those conditions |
| Uisce Éireann open data | "Most datasets" CC BY 4.0, no per-dataset licence [checked] | Not relevant: no overflow data |
| EPA HydroNet | "Conditions of use", not read [not checked] | Unknown |
| Dublin City Council, DLR results | None stated [checked] | Unknown until asked |
| Irish Hydrometric Reference Network v2 (51 stations, Zenodo) | Not stated in the paper [search] | Unknown |

## 9. Swimming locations and coverage gaps

- **Covered:** all 243 EPA bathing waters have a card; 220 coast and estuary cards and the inland cards with samples
  show past samples by rain [repo].
- **Gaps:** river swimming spots (the Republic has no designated river bathing water); popular unlisted lakes and
  rivers; Dublin's winter swimmers between EPA samples; anything about sewage.
- **Map clicks in Ireland** get the outside-England answer, ending "no forecast in the Republic of Ireland." (IE1, 4 Oct) [repo: DESIGN, near line 1067].

## 10. Organisations to approach (drafts only, none sent)

Each needs Ethan; drafts for the first three are already in IRELAND-PLAN section 9.

1. **OPW** (waterlevel@opw.ie): the courtesy notice. Use the draft in IRELAND-PLAN 9.5, with question 3 removed:
   OPW's page now answers it (sensor `0002` is not representative). This is the only step between SwimSignal and
   Irish river levels.
2. **Uisce Éireann** (IRELAND-PLAN 9.2): unchanged. Add one question: whether it will publish overflow data under
   the recast Urban Wastewater Treatment Directive, which Ireland must transpose by 31 July 2027 [search: Matheson
   note]. I could not read the directive's articles on overflow information [not checked].
3. **EPA** (IRELAND-PLAN 9.3): add a question on a field for sample purpose (routine, resample, investigation).
4. **Dublin City Council and Dún Laoghaire-Rathdown** (new): permission to reuse their year-round results, and the
   status of the Dublin Bay Bathing Water Prediction System, which DLR says is in development for Seapoint, Sandycove
   and the Forty Foot [checked, DLR page]. If it launches, SwimSignal should show it as an official notice rather than
   compete with it.
5. **Marine Institute**: no permission needed (CC BY 4.0). Optional: ask whether the coastal loggers' 2025 to 2026
   data will be extended past 8 October.

## 11. Independent ML validation

- **Britain to Ireland is a clean geographic split.** No river crosses the Irish Sea, so a model trained on British
  catchments and tested on Irish ones has no connected-catchment leakage by construction [inferred]. Galileo's
  current experiments use British catchments only [checked: ProjectGalileo main, `f462fbb`, no Irish data]. The
  Republic's open flow records (OPW Hydro-Data; the 51-station reference network if its licence allows) could serve
  as a transfer test set. Inside Ireland the Shannon, Erne and Foyle connect many gauges, and the Erne and Foyle
  cross the border, so an Irish test set must split by whole basin, with the Northern Ireland workstream.
- **E. coli: the open Irish rows are seen.** ANYWATER-IE read the in-season coastal rows and reported the inland rows
  as a side figure [repo]. A new Irish E. coli test needs new rows: the 2027 season, Dublin's council winter results
  (if licensed), or a December EPA copy's new rows. I recommend recording now that the Republic's 2027 season is
  unread by any development work, so it can serve as a prospective test. I have not added a seal: the seal file from
  #1011 is not on main yet.
- **Sea temperature:** the Marine Institute loggers were never used to fit the Copernicus model or any SwimSignal
  route, so the section 6 check is an independent test [inferred; the model is assimilating satellite and in-situ
  data, and whether these loggers feed it is not checked].

## 12. Effort and running costs

| Step | Effort | Running cost |
|---|---|---|
| Sea temperature check on Irish loggers, then (on a pass or Ethan's call) Irish sea lines | 1 to 2 PRs | The daily job on Ethan's Mac cuts the model to longitude 6.5° W to 1.9° E (`scripts/make_sea_temp.py`, `BBOX`) [checked], which leaves out almost all of the Republic. Irish lines need that box widened to about 10.7° W, roughly doubling the daily download [inferred]. The Copernicus north-west shelf model itself covers Ireland [inferred from the product's name and extent; not checked] |
| OPW river levels at inland places | 1 PR after the email | One 745 KB request a build |
| December EPA copy and the purpose comparison | 1 PR | 8 requests, about 11 MB, once |
| Met Éireann warnings | Blocked on the licence's up-to-date rule | One small request a view, if done in the browser |
| Sewage forecast | Not estimable | Waits on Uisce Éireann |

All on free data and existing compute.

## 13. Ranked next steps for the Republic

1. **Sea temperature check against the Marine Institute loggers.** The only new forecast-like line that open data and
   existing compute can test now. A statement first, then one read, as SEA-TEMPERATURE-CHECK did.
2. **Ethan sends the OPW notice** ([IRELAND-OPW-NOTICE-2026-12](IRELAND-OPW-NOTICE-2026-12.md), added later on 15 Dec
   with the reader `scripts/opw_levels.py`, switched off). The reader found that none of the 20 inland bathing points
   has a gauge on its own lake, and the permitted files hold no usual range, so a page row waits on OPW's answers.
3. **A December EPA copy**, and the dates-only comparison that may reveal sample purpose.
4. **Record the 2027 Irish season as unread** once the seal file is on main.
5. **Council and Uisce Éireann emails** (Ethan's), for winter data and any spill data.

## 14. How the counts were made

`PYTHONPATH=scripts python -m ireland_audit.count_samples --out docs/IRELAND-AUDIT-2026-12-counts.json`. The script
reads `data/research/sample_history_ireland.v1.json` and takes only each row's first column, the date.
`tests/test_ireland_audit.py::test_reads_only_dates` replaces every other column with junk and checks that the
output does not change. Live counts (OPW, ERDDAP, EPA alerts) were read from the Mac's built-in browser at about
18:00 UTC on 15 December 2026; one ERDDAP CSV request opened a download in that browser instead of a page, which was
not saved.
