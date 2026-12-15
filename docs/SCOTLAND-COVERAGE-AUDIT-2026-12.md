# Scotland coverage audit, December 2026

Written 15 December 2026 for workstream 1 of Ethan's UK and Ireland expansion brief (Scotland). It answers the
brief's per-nation report list for Scotland and sets out a route from the trial's 20 spots to national coverage.
It changes nothing on the site. Wales, the Republic of Ireland, Northern Ireland and the shared schema are other
workstreams.

**Checked** means I read the source or ran the count on 15 December 2026; section 9 gives the source. *Inferred*
means a judgement that no source settles. Counts by river system come from `scripts/scotland_coverage_audit.py`
(offline, no request), with its output in `SCOTLAND-COVERAGE-AUDIT-2026-12.json` and
`SCOTLAND-COVERAGE-AUDIT-2026-12-systems.csv`. No sealed experiment, held-back row, shadow log or reserved outcome
was opened. The only outcomes counted are Scottish Water's 2021 to 2025 annual event files, which Gate A and the
2021 backtest have already used.

## 1. Summary

Scotland is further on than the brief assumes. SwimSignal already shows a labelled Scotland trial (20 spots, live on
swimsignal.co.uk's home page as an area on 15 Dec 2026), a passed hindcast on 2022 to 2025 spill records, a passed frozen-model backtest on 2021, and a live shadow log
whose read is due on or after 3 February 2027 (`SCOTLAND-TRIAL-2026-11.md`). So the question is not whether Scotland
can be done, but how far past 20 spots the free data reaches.

The short answers:

1. **Sewage overflows are the strongest Scottish source, but most of the history is one year.** Scottish Water's live
   API listed 2,091 overflows today. 1,485 of them sit on a river or loch and can be forecast by the site's rule. Only
   147 of those have three or more years of published records, in 35 river systems. Another 742 have 2025 alone.
2. **River coverage is wide.** The 1,485 forecastable overflows fall in 145 independent river systems, and 23 systems
   have ten or more. SEPA's river level network has 394 gauges with 15-minute data, 349 of them current, in 82
   systems.
3. **The coast is ready for an observation feature now.** 80 of Scotland's 87 coastal bathing waters have at least one
   monitored overflow within 5 km. England's beaches already show "overflows near this beach, and how many spilled in
   the last 48 hours" (#730). Scotland's could, from data the site already polls.
4. **There is no open, routine river E. coli data in Scotland.** SEPA's river monitoring publishes no faecal indicator
   series I could find, and SEPA's own bathing water samples are not cleared for republishing. This is the weakest
   part of the brief's table, which gives Scotland amber for "River E. coli validation". *Inferred:* it should be red
   until SEPA agrees terms or a research dataset is found.
5. **The independent test that matters most is free and four months away.** In March 2027 Scottish Water plans to
   publish 2026 events "for all locations shown on the map". That would score the frozen spill model on about 2,000
   overflows in a year it has never seen, about eight times the 254 overflows Gate A scored. The register already asks
   for a protocol by the end of February 2027.

The brief estimated 10 to 18 days of initial work. *Inferred:* much of that is already done. What remains is about
six PR-sized steps (section 8), decisions for Ethan on the live feed's unnamed licence and tap-anywhere after
Gate B, and two outside requests he may choose to send.

## 2. Monitoring locations

| Source | What it is | Count (15 Dec 2026 unless stated) | Checked how |
|---|---|---:|---|
| Scottish Water live overflow API | Overflows with an event duration monitor | 2,091 | API answer read 18:08 UTC |
| By status | Overflowing 76, recent overflow 305, no overflow 1,451, no data 259 | | same |
| Why no data | Under maintenance 208, not monitored in real time 25, no data in 48 h 19, no valid data 4, other 3 | | same |
| Freshness | 1,749 of 1,855 devices reported within 6 hours; median age 1.1 hours | | same |
| By type | CSO 1,747, SSSO 176, emergency 103, mixed 65 | | same |
| On a river or loch, forecastable | Snapped by the shadow's rule, emergency overflows left out | 1,485 | audit script, on the 4 Oct answer (2,074 assets) |
| At sea | Marine outfalls (not forecast, could be shown at beaches) | 419 | same |
| Published annual records | Overflows with at least one year in Scottish Water's files | 1,332 | `sw_events_yearly.parquet` |
| SEPA river level gauges | 15-minute level series | 394 (349 current) | SEPA KiWIS series list |
| SEPA flow series | 15-minute flow | 320 | same |
| SEPA rain gauges | 15-minute totals / daily totals | 303 (281 current) / 381 | same |
| SEPA groundwater | Level series | 58 | same |
| SEPA tidal level | 15-minute | 22 | same |
| SEPA water temperature | None in KiWIS (its parameters are flow, groundwater, level, rain, tidal level) | 0 | KiWIS parameter list |
| SEPA bathing waters | Designated waters, 2026 classification | 90 (87 coast, 3 inland lochs) | SEPA REST layer |
| Ratings | Excellent 44, Good 30, Sufficient 12, Poor 4 | | same |
| SEPA daily predictions | Waters with a daily rain-based prediction, mid-May to 15 Sep | 30 | SEPA predictions page |
| SwimSignal trial spots | `spots-scotland.csv` | 20 | file |

Scottish Water's API answered HTTP 500 three times between about 17:55 and 18:00 UTC, then answered normally at 18:08.
The site's hourly poll already tolerates a failed request. *Inferred:* a public page fed by it should say when its
data is old, as England's pages do.

## 3. Independent river systems

A river system here is one connected piece of OS Open Rivers, as the site's mended network holds it, with canals
left out. Two places in different systems share no river water. Places in the same system are not independent, even
far apart.

| What | Count | Systems |
|---|---:|---:|
| Forecastable overflows | 1,485 | 145 |
| Of these, with three or more years of records | 147 | 35 |
| Of these, with any record | 914 | 106 |
| SEPA level gauges, current | 349 | 82 |
| Systems with both a current gauge and a forecastable overflow | | 45 |
| Trial spots | 20 | 9 |

The trial's 20 spots are in 9 systems: the Clyde 7 (all on Loch Lomond, which drains by the River Leven into the
tidal Clyde), the Dee 3, the Spey 2, the Tay 2, the Tweed 2, and one each on the Ness, the Ewe (Loch Maree), the
Almond and the Forth.

**A limit worth stating.** OS Open Rivers joins rivers through their estuaries, so Loch Lomond and Glasgow fall in the
same system. For leakage that is the safe side: it can
only make two places look less independent than they are. For counting places that genuinely share water it
overstates. A system boundary at the tidal limit would split them; this audit does not.

### The rivers the brief names

Counts are for the whole system. "Live" is from the 4 October answer.

| Brief's river | System | Forecastable overflows | 3+ years history | Any history | Live (4 Oct) | Current level gauges | Trial spots |
|---|---|---:|---:|---:|---:|---:|---:|
| Clyde (and Loch Lomond) | Clyde | 479 | 56 | 261 | 417 | 37 | 7 |
| Tweed | Tweed | 90 | 16 | 65 | 76 | 32 | 2 |
| Tay (and Loch Tay) | Tay | 65 | 3 | 42 | 50 | 36 | 2 |
| Forth | Forth | 42 | 4 | 33 | 37 | 17 | 1 |
| Aberdeenshire Dee | Dee | 38 | 2 | 26 | 31 | 8 | 3 |
| Spey | Spey | 14 | 2 | 8 | 11 | 14 | 2 |
| Ness (Loch Ness) | Ness (named Moriston in OS data) | 11 | 4 | 6 | 10 | 7 | 1 |
| Edinburgh: Water of Leith | Water of Leith | 44 | 0 | 21 | 38 | 3 | 0 |
| Edinburgh: Almond | Almond | 53 | 3 | 47 | 48 | 5 | 1 |
| Don (not in the brief) | Don | 33 | 1 | 15 | 30 | 5 | 0 |
| Nith (not in the brief) | Nith | 25 | 4 | 18 | 22 | 8 | 0 |

Two things stand out. The Highland rivers the brief lists (Spey, Ness, Tay above Perth) have few overflows. That is
good for swimmers, but it means a sewage forecast says little there, and most of their risk will come from farms,
septic tanks and private discharges that no feed covers. And the systems with the most overflows (Clyde, Irvine,
Almond, Water of Leith) are urban, where the trial has found few sourced swim spots.

## 4. Measurements by year and season

Scottish Water's published annual files, as `ingest/sw_history.py` reads them. A spill-day is an overflow with an
event starting that day (UTC). Events running past midnight count once, so this undercounts long events. Season is
May to September, against October to April.

| Year | Overflows with a record | Overflows with a spill | Spill-days May-Sep | Spill-days Oct-Apr |
|---|---:|---:|---:|---:|
| 2021 | 126 | 102 | 1,837 | 4,015 |
| 2022 | 237 | 204 | 3,729 | 7,697 |
| 2023 | 267 | 233 | 4,797 | 8,602 |
| 2024 | 273 | 237 | 4,610 | 8,554 |
| 2025 | 1,287 | 1,044 | 14,113 | 22,481 |

**Sampling frequency and purpose.** Event monitors record continuously; the files keep each event's start and stop.
The 2021 to 2025 "reported" set (about 300 overflows) keeps only events over 15 minutes 30 seconds; the 2025
additions keep all events. Overflows are monitored because their permits require it or Scottish Water chose to, not
because they spilled, so the selection is not by outcome the way NRW's reactive sampling is (the Welsh audit's main
problem). *Inferred:* the reported set leans to larger and higher-priority overflows; its skill may not carry over
exactly to the 2025-only ones, which is one reason the 2026 file matters.

SEPA samples its 90 bathing waters through the season, 15 May to 15 September. I did not count them: their
publishing terms are not settled (section 5), and the register keeps Scotland's sample history out until they are.

## 5. Endpoints, licences and commercial reuse

| Source | Endpoint | Licence | Commercial reuse |
|---|---|---|---|
| Scottish Water live API | `api.scottishwater.co.uk/overflow-event-monitoring/v1/near-real-time` (one 3 MB JSON, hourly, no key) | "an open license for reuse", unnamed; cite Scottish Water | Not excluded by the stated terms. Unnamed licence is the open question (`SOURCE-SCOTTISH-WATER-2026-10.md`) |
| Scottish Water annual events | data.gov.uk spreadsheets, 2021-25 reported and 2022-25 other | OGL v3 | Yes |
| SEPA level, flow, rain | `timeseries.sepa.org.uk/KiWIS/KiWIS` | OGL, attribution | Yes. 5,000 anonymous credits a day per IP; SEPA asks web products to register |
| SEPA bathing water points | `map.sepa.org.uk/.../Environmental_Monitoring/MapServer/1` | OGL v2 | Yes (already used on the coverage page) |
| SEPA sample results | bathingwaters.sepa.org.uk results pages | "SEPA website conditions of use" | Not cleared even for the free site; SEPA's data terms forbid public republishing of some data. Awaiting SEPA (Ethan's contact) |
| SEPA daily predictions | bathingwaters.sepa.org.uk/predictions (HTML) | None stated | Link to, do not copy |
| SEPA overflow events reported to SEPA, 2020-25 | spreadsheet on SEPA's urban waters page (includes PFI overflows) | None stated | Ask SEPA |
| Rain forecasts | Open-Meteo (Met Office UKV and others) | CC BY 4.0 data; free API is non-commercial | **No on the free plan.** A commercial launch needs a paid plan (`COASTAL-SEA-TEMPERATURE-BRIEF-2026-10.md`) |
| River network | OS Open Rivers | OGL | Yes |
| Highland Council algae notices | data.gov.uk "Blue Green Algae Lochs within the Highland Council area" | OGL v3, updated yearly | Yes; not opened, coverage unknown |

## 6. Swimming locations and coverage gaps

**Where SwimSignal is now.** 20 trial spots (3 SEPA lochs, 9 sourced lochs and burns, 8 river spots), the 90 SEPA
bathing waters on the coverage page with rating, water temperature and today's rain, and tide-stream pictures at
57 Scottish waters.

**Gaps, largest first.**

1. **No sample data on any page.** Blocked on SEPA's terms, not on code.
2. **Coastal overflows not shown.** 419 marine outfalls are polled hourly and not shown at the 87 beaches. England has
   the feature. *Inferred:* this is the cheapest large gain.
3. **Sparse spots in the systems with most overflows.** Glasgow, Edinburgh, Ayrshire and Fife rivers have many
   overflows and few sourced swim spots. The trial's source bar (a guidebook, newspaper or public body saying people
   swim there) is the limit, and should stay.
4. **Highland lochs and rivers.** Few overflows, so a spill forecast adds little; a level, temperature and rain
   picture adds more. No loch outlines are loaded for Scotland, and SEPA publishes no typical level range.
5. **No algae source.** No national open cyanobacteria feed was found; councils post notices one by one. Satellite
   indices exist but are not toxin measurements (AGENTS.md).
6. **Emergency and unmonitored overflows.** About 160 emergency overflows are shown but never forecast. Environmental
   Standards Scotland counted 3,674 overflows in 2022/23 against about 2,100 monitored now. Missing monitoring must
   never read as lower risk; pages already say "no monitored overflow found upstream", not "none".

## 7. Opportunities for independent ML validation

| Test | Data | Independent of what was used? | When |
|---|---|---|---|
| Spill model on Scottish Water 2026, all map locations | 2026 annual file | Yes: year unseen, and about 1,700 overflows never scored before | File planned March 2027; protocol due end Feb 2027 (register) |
| Gate B, live shadow | Site's own poll since 11 Oct 2026 | Prospective | Read on or after 3 Feb 2027 (not opened here) |
| Train England, test Scotland (Galileo) | CAMELS-GB Scottish catchments; SEPA flow | Only if Scottish test catchments are chosen by river system before any pretraining, and kept out of it | Design step; this audit's system ids can define the groups |
| E. coli transfer to Scottish rivers | None open | None | Blocked: no routine open river E. coli |
| E. coli at the 3 inland bathing waters | SEPA samples | Would be unseen | Blocked on SEPA's terms |
| Research datasets | NERC EIDC: faecal indicators in 15 Glasgow lakes and ponds, 2016-17; E. coli and enterococci on 10 Firth of Forth beaches, 2021 | Unseen | Small and one-off; lake and beach, not river. Leads, not opened |

**Leakage for Galileo.** The brief asks to prevent connected-catchment leakage. The safe rule is by river system, not
by gauge: if any Scottish system is a test system, every CAMELS-GB gauge in it stays out of pretraining. Galileo's
exclusion list today covers 98 gauges in its own holdout systems (branch `claude/project-thread-xgtix8`); a Scottish
transfer test would need its own list drawn before training. I did not touch Galileo.

## 8. Ranked route from 20 spots to national coverage

Ranked by value for effort, using free data and existing compute.

| Rank | Step | Effort | Depends on |
|---|---|---|---|
| 1 | Coastal overflows at Scotland's 87 bathing waters: nearby marine and river outfalls and how many spilled in the last 48 hours, as England's #730. Observation, not a forecast. **Built 15 Dec 2026 in this PR** (`src/dipcast/scotland_spills.py`): all 90 SEPA waters, Scottish Water's "indicated an overflow" wording, its credit; 75 of 90 have a monitor within the 2 km/river rule | 1 PR | Nothing new; the API is already polled |
| 2 | Keep the live trial's 20 spots labelled (Ethan: keep on until Gate B, 15 Dec); settle the live feed's licence name with Scottish Water | None | Ethan's contact |
| 3 | Read Gate B and the Scotland-map arm on or after 3 Feb 2027 | 1 PR | Window ends 31 Jan |
| 4 | 2026 frozen-model backtest on all map locations: write the protocol in February, score in March or April | 2 PRs | Scottish Water's March 2027 file |
| 5 | River levels at Scottish spots from SEPA (349 current gauges; a typical range from each gauge's own history) | 1-2 PRs | Register a Referer with SEPA's allowance, a free step |
| 6 | More sourced spots, rivers first in systems with both overflows and gauges: Tweed, Tay, Forth, Nith, Don, Ayr | 1 PR per batch | Source bar unchanged |
| 7 | Tap-anywhere in Scotland (built, off) | None | Ethan, after Gate B |
| 8 | Samples on Scottish pages | 1 PR | SEPA's terms |

**Running costs.** £0 at today's scale: one 3 MB API request an hour, SEPA within its free allowance, rain within
Open-Meteo's free cap. *Inferred:* the cap is the binding limit on spots, not money; the trial notes about 41 spare
calls a day after the October lakes. Each new spot with its own rain cell costs calls. A commercial launch would need
Open-Meteo's paid plan in every nation, Scotland included.

## 9. Organisations to approach

No message was sent. These are leads, with what each could give.

| Organisation | Ask |
|---|---|
| Scottish Water | Name the live API's licence; confirm commercial reuse; ask whether full event history (not just the last two events) can be served before March |
| SEPA | Publishing terms for bathing water samples; registered KiWIS access; whether any river faecal indicator data exists; licence for its 2020-25 overflow event spreadsheet (PFI overflows) |
| Highland Council and other councils | Algae warning notices as data |
| Loch Lomond and the Trossachs and Cairngorms National Park Authorities | Swim spot access statements; any loch monitoring |
| University of Stirling (already Ethan's outside-review lead), James Hutton Institute, CREW | Faecal indicator research data; outside review of the spill forecast |
| UKCEH (Loch Leven), the Tweed Foundation, the River Dee Trust, the Spey Fishery Board | Monitoring data and local knowledge |

## 10. Sources and method

- Scottish Water API page and API, read 15 Dec 2026 in Claude's built-in browser on Ethan's Mac (the cloud container
  and the Mac's shell cannot reach these hosts).
- SEPA KiWIS `getParameterList` and `getTimeseriesList` (Level and 15minute; Rain with 15minute.Total and Day.Total;
  Flow, GroundwaterLevel, TidalLevel), and the bathing water REST layer, same day. Copied into
  `data/raw/scotland_audit/` (OGL; source SEPA).
- SEPA predictions page, same day: 30 waters, all "Closed for Season", last updated 17 Sep 2026.
- `sw_events.parquet`, `sw_events_yearly.parquet`, `sw_covariates.parquet`, `river_network.pkl` and the 4 Oct 2026
  API answer from Ethan's Mac checkout, read only; SHA-256 unchanged after the run.
- data.gov.uk records for the two NERC EIDC faecal indicator datasets and the Highland Council algae dataset, read
  through a web fetch; not downloaded.
- Run: `DIPCAST_ROOT` and `DIPCAST_STATE` in scratch; `scotland_coverage_audit.py --sw-api <4 Oct answer>
  --sw-api-fetched-at 2026-10-04T14:37:00Z`. Tests: `tests/test_scotland_coverage_audit.py`.

Contains Scottish Water data (annual event files under the Open Government Licence v3.0; live API cited as Scottish
Water) and SEPA data (Open Government Licence). Neither endorses SwimSignal.
