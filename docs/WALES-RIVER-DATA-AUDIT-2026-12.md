# Welsh river E. coli data: what NRW's archive could test, 15 December 2026

An eligibility audit for section 5 of Ethan's December 2026 plan ("Where to find genuinely new test data"), with brief
checks of Ireland, Wessex Water and Yorkshire Water. Route: data and coverage. **No E. coli result was read.** The
script keeps only station, date, reason, method, unit, sign and the limit printed beside a "<" or ">" result. It
computes no share over a line, no average and no correlation. Nothing on the site changes.

## The answer

NRW's archive does not supply the large multi-region river study the plan's power calculation calls for.

- **15 independent Welsh rivers** have a river point (20 km or more of channel upstream) with at least 15 E. coli
  samples since 2012 that no SwimSignal test has scored and that share no river with a place used in England. They
  hold 36 points and 1,604 samples.
- **Only 3 of those rivers have 15 or more such samples from 2023 on**, the years for which Welsh overflow returns
  exist (the Ogmore, the Cadoxton River and the Afon Wygyr: 12 points, 482 samples). 406 of the 482 are on the
  Ogmore.
- **58% of the 1,604 samples were taken because an earlier sample failed** (NRW's reason "statutory failures (follow
  ups ...)"). The sampling day then depends on the outcome, which biases any test of how well a model orders days.
- **The plan's power table needs about 172 independent rivers to detect +0.03** in C3 at 80% power. Adding Wales's
  15 to v3's 44 English systems gives 59, enough to detect about +0.05 under the same assumptions. With the 3 recent
  rivers alone, a test would need about +0.23.

So Wales is useful as a **second region for a rain-only or catchment-memory test on 2012-19 data**, with the
follow-up samples handled explicitly, and the **Ogmore 2024-26 programme** is a small, clean, recent set. It cannot
settle whether a v4 overflow-transport feature works.

## What was read and what was not

| Read | Not read |
|---|---|
| NRW Water Quality Archive, 33 zips (2010s and 2020s decades of all 17 catchment files, plus the MarineTest file), downloaded by Ethan on 15 Dec 2026 from NRW's ShareFile folder; CSVs dated 13 Dec 2026 for most. SHA-256s in [`nrw-wqa-audit/zips_sha256.txt`](nrw-wqa-audit/zips_sha256.txt) | Any E. coli count, any share over 900, any pairing with rain, spills or a model |
| NRW's station layer on DataMapWales (WFS, 9,843 stations): names, years sampled, catchment | The 2000-09 zips (before 2012 the bacteria rows count faecal coliforms, `WALES-SAMPLE-HISTORY-2026-11.md`) |
| Positions of the 305 English places in ML-COMBINED-V3's `places.csv`, placed on the river network | Wessex Water's live ArcGIS layer (auto mode blocked the read; the repo's own records are used instead) |

Earlier contact with Welsh results, stated in full: W10 (10 Oct 2026) and the soil-moisture Wales check (25 Oct 2026)
scored 185 river samples at 11 stations from the Wye and Carmarthen Bay zips, 2023 on (`SOIL-MOISTURE-WALES-CHECK-2026-11.md`).
The script marks those rows "seen" (16 placed points hold some). None of them is in the 15 rivers above.

## The archive

- **Licence.** Open Government Licence v3. Attribution: "Contains Natural Resources Wales information © Natural
  Resources Wales and Database Right. All rights Reserved." plus the Ordnance Survey line (DataMapWales record, read
  15 Dec 2026). Monthly corrections; samples after NRW's last quality review are left out. NRW's own laboratory is
  ISO/IEC 17025 accredited.
- **Access.** The zips sit in a ShareFile folder whose API demands a captcha token, so a person has to download them.
  The station layer answers WFS requests from a browser. Neither host answers this session's cloud container.
- **A format change.** The 13 Dec 2026 CSVs have no `station_type` column; the October files had one. 30,674 of
  31,723 E. coli rows since 2012 have no type. The script falls back on the sampling medium and the network placement
  (below). W10's rule used the type, so its counts and these are not strictly comparable.
- **Parameters.** "Escherichia coli : Confirmed : MF" (31,987 rows, 2011-26) and "... : Presumptive : MF" (946 rows,
  2011-21, paired with confirmed rows). Only the confirmed rows are counted. Unit: number per 100 ml.

## River points

Rules, in order (W10's, with 2012 in place of 2023):

| Step | Rows | Points |
|---|---:|---:|
| Confirmed E. coli rows, 2012 on | 31,723 | |
| Sampling medium "river / running surface water" or "any water", fresh-water type where a type exists, not a discharge by name, not lab-flagged | 9,329 | 431 |
| Placed on an inland river link within 250 m (rule 4) | 6,474 | 277 |
| Of those, 20 km or more of channel upstream ("river", not "stream") | | 101 |
| River point with 15 or more samples | 1,784 | 44 |

Per point: [`nrw-wqa-audit/stations_placed.csv`](nrw-wqa-audit/stations_placed.csv).

**Where there are none.** The Usk, South East Valleys (Taff, Rhymney, Ebbw), Severn Uplands and Teme files hold no
E. coli row since 2012 that passes the river-water rules. The Dee file holds 8 points, all on the Afon Alun (Alyn).

**When.** River rows by year: 1,958 in 2012, 1,121 in 2013, then 574 to 1,017 a year to 2019, **1 in 2020**, 71 in
2021, 200 in 2022, 327 in 2023, 189 in 2024, 604 in 2025, 342 in 2026. 92% fall in May to September at the points
with 15 or more samples.

**Why.** Across the 9,329 river rows: follow-ups after a failure at non-designated points 5,949; planned local
investigation 2,539; follow-ups at designated points 579; statutory directive monitoring 162; other 100.

**How often.** At the 36 points in the 15 rivers the median gap between sampling days is 9 days in season. A typical
point has 33 samples (median).

**Lab method and limits.** NRW's method names are "Low Additional" (6,955 rows), "Saline" (1,721) and "Low" (653). The
archive does not define them. All three report the same parameter (a confirmed membrane-filtration count), so this
audit treats them as one measurement. That is an assumption; NRW's FAQ file in the same folder was not opened. Lower limits: "<10" on 193 rows, single rows at 54 to 10,000 (dilution limits).
Upper limits: ">100000" on 62 rows, ">10000" on 12, two others. So both ends are censored; a rank-based score
handles that, a level score must state its rule.

## Independent rivers, and the overlap with England

RIVER-UNSEEN and v3 call two points one river system if they drain to the same end of the network (`outlet`). In
Wales that joins rivers that only meet in an estuary: the Taf, Tywi and Gwendraeth all reach one outlet in Carmarthen
Bay, and the Wye reaches the same outlet as the Severn. Their pollution cannot travel from one to the other above the
tide. So the script also groups points by **basin**: where the river reaches tidal water (a node with only tidal
links below it, preferred over a dead end). Both groupings are in `nrw-wqa-audit/groups_by_*.csv`.

| Points with 15+ unseen samples on a river (20 km+) | By outlet (v3's rule) | By basin |
|---|---:|---:|
| Any | 12 | 17 |
| Not shared with an English place already used | 10 | **15** |
| ...and 15+ samples from 2023 on | 3 | **3** |

The 15 rivers, by basin:

| River | Points | Samples | Since 2023 | Years | Follow-ups | Oct-Apr | Median gap (days) | Max km upstream | Overflows upstream (max) |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| Ogmore | 12 | 671 | 406 | 2012-2026 | 39% | 85 | 11 | 256 | 72 |
| Cadoxton River | 2 | 198 | 60 | 2012-2026 | 84% | 0 | 8 | 29 | 22 |
| River Clwyd | 6 | 135 | 0 | 2017-2019 | 6% | 1 | 10.5 | 316 | 27 |
| Afon Wygyr | 2 | 111 | 16 | 2012-2023 | 57% | 13 | 8.75 | 24 | 2 |
| Afon Clarach | 1 | 108 | 0 | 2012-2019 | 98% | 0 | 8 | 31 | 2 |
| Brandy Brook | 1 | 88 | 0 | 2012-2016 | 99% | 1 | 8 | 21 | 3 |
| Afon Wyre | 1 | 86 | 0 | 2012-2016 | 100% | 0 | 8 | 50 | 1 |
| Afon Tywi | 3 | 46 | 0 | 2012-2013 | 100% | 40 | 7 | 686 | 36 |
| Gwendraeth Fawr | 2 | 32 | 0 | 2012-2013 | 100% | 24 | 7 | 85 | 24 |
| Afon Gele | 1 | 29 | 0 | 2017-2019 | 0% | 0 | 9 | 23 | 5 |
| Afon Dysynni | 1 | 23 | 0 | 2019-2022 | 0% | 0 | 13.5 | 97 | 2 |
| Afon Cywyn | 1 | 23 | 0 | 2012-2013 | 100% | 13 | 7.5 | 70 | 2 |
| Afon Cynin | 1 | 19 | 0 | 2012 | 100% | 11 | 7 | 38 | 1 |
| Western Cleddau | 1 | 19 | 0 | 2012-2013 | 100% | 15 | 9.5 | 129 | 15 |
| Afon Gwili (Tywi tributary) | 1 | 16 | 0 | 2012-2013 | 100% | 13 | 14 | 112 | 11 |
| **Total** | **36** | **1,604** | **482** | | **58%** | **216** | | | |

"Overflows upstream" counts Welsh-return overflows (Dŵr Cymru and Hafren Dyfrdwy, emergency overflows left out)
within the site's 60 km trace, from W2's `wales_annual.parquet`; English overflows are not in this count.

**Shared with England.**

- **Afon Alun (Alyn) → Dee.** 8 points, 127 samples (2019-24), in the same basin and outlet as the Dee at Chester
  bathing water (`ukd6300-40752`), which v3 and the bench used. Not independent of England.
- **Wye.** 10 points, 163 samples, all 2023 on, all seen by W10. By v3's outlet rule the Wye is one system with 12
  English places on the Severn, Teme, Tern, Onny, Clun and others (Shrewsbury and Ludlow bathing waters among them).
  By basin it is separate. Either way it is not new data.
- **Severn and Teme.** No Welsh river E. coli point since 2012.

**Shared sampling days.** In the 15 rivers, 202 of 613 sampling days have samples in two or more rivers (703 of 1,604
rows). The 2012-13 Carmarthen Bay campaign sampled the Tywi, Taf, Gwendraeth and Cleddau
tributaries on the same days. Rivers sampled on the same days share weather, so they are less independent than their
count suggests.

**A network side-finding.** The outlet rule picks the smallest end id when a braid reaches several ends. From the
Severn at Newtown it reaches a dead-end inland link 18 km downstream (52.589 N, 3.195 W), so Newtown gets a
different "system" from Shrewsbury. RIVER-UNSEEN's systems may have the same fault where a braid ends in a dead link.
The basin rule here prefers ends with tidal water below them. Not checked on the English points.

## What this means for the power calculation

The plan's table scales v3's standard error (0.0212 with 44 systems) by one over the square root of the number of
systems. Under the same assumption, the smallest true C3 gain with 80% power at 5% two-sided:

| Rivers | Detectable gain |
|---|---:|
| Wales alone, 15 | +0.10 |
| Wales recent (2023 on), 3 | +0.23 |
| v3's 44 English + Wales's 15 | +0.05 |

Caveats: Welsh rivers average about 107 samples each against v3's 57 per system, which helps; the follow-up sampling
and shared days hurt. Both shift the figure; neither changes the conclusion that Wales adds about a third to the
English count, not a factor of four.

## Matching inputs for Wales

| Input | Source | Licence | Usable for a Welsh test? |
|---|---|---|---|
| Rain | Open-Meteo archive (ERA5-Land, as W10) | CC BY 4.0 data; free API non-commercial (`SOURCE-INVENTORY-2026-11.md`) | Yes, any year. Bulk ERA5-Land from the CDS awaits Ethan's account (ERA5-LAND-BULK row) |
| Rain, gauges | NRW API portal | OGL; needs a subscription key (an account) | Not without the key |
| Flow and level | NRW River Levels API | OGL; key needed; "unvalidated" | Not without the key |
| Daily flow, history | National River Flow Archive (UKCEH) | Bespoke NRFA licence: use and derived products allowed; no redistribution of the data; API caching limited to 30 days ([terms](https://eidc.ceh.ac.uk/licences/nrfa-data-terms-and-conditions-for-api-access-to-time-series-data-and-metadata)) | Yes for features, not for publishing the series |
| Overflow events, Wales | Dŵr Cymru start/stop files 2020-25 | Legal notice: personal download only, no reuse without written permission (WALES-PLAN 2.2) | Not without permission |
| Overflow annual returns | Dŵr Cymru `EDM_*` layers; Rivers Trust compilations | No licence on Dŵr Cymru's; the Rivers Trust claims OGL over Dŵr Cymru rows (doubtful) | Internal use as now (W2, from 2022) |
| Overflow events, Hafren Dyfrdwy | Stream, 2025 | CC BY 4.0 | Yes, 2025 only, 43 sites |
| Overflow events, Dŵr Cymru in England | EA detailed EDM files 2024-26 | OGL v3 | Yes, English overflows only |
| Live overflow status | Dŵr Cymru `Spill_Prod` layer | None stated | No (Ethan's email unanswered in the repo) |

The licence rows come from `WALES-PLAN-2026-10.md` (checked 4 Oct 2026) and `SOURCE-INVENTORY-2026-11.md` (31 Oct);
a search on 15 Dec found nothing newer from Dŵr Cymru. Consequence: an exposure or transport test in Wales can use
annual returns and modelled spills (as W10 did) but not observed discharge timing, which is what plan ideas 1 and 2
need. Wales cannot test those two ideas until Dŵr Cymru permits reuse of its event files.

## The other sources, briefly

- **Ireland (EPA).** The bathing-water API (CC BY 4.0) holds 243 waters; none designated is a river. One
  non-designated water is: Halton's River (Dromore Lake system, Co. Monaghan), 20 samples 2022-26
  (`sample_history_ireland.v1.json`). The EPA's published river datasets found by search are ecology and
  hydromorphology; no river E. coli dataset was found. Ireland is a lake and coast source, not a river one, as the
  plan expected.
- **Wessex Water.** "Environmental Water Quality 2019-2025", CC BY 4.0 (licence read 13 Nov 2026): 4,123 E. coli
  results at 99 river points (`SOURCE-INVENTORY-2026-11.md`). Seen: the soil-moisture rivers test scored every
  in-season (May-Sep) 2020-25 sample at the 60 points it placed, and that helped adopt the live river rule (#361).
  Not scored: October to April, and 2019. Its points sit near the company's own works, so they are not typical
  swimming water. One region, one company: dense in time, not many rivers. Next unseen rows: 2026, expected mid-2027.
- **Yorkshire Water.** Its Ofwat-funded project samples 20 inland sites four times a week (company page, 22 May 2026)
  and says it aims to publish; no data or licence yet (`AMBITION-PORTFOLIO-2026-11.md`; Ethan's email draft unsent).
  The UKCEH "Faecal bacteria concentration in the River Wharfe 2019-2021" set is OGL, citizen-science samples on one
  river ([catalogue](https://catalogue.ceh.ac.uk/documents/a8f553c0-8fff-4b23-9461-fd59d0fd2ed3)). Both are dense on
  one or a few rivers: good for noise and timing, not for counting independent rivers.

## Next useful deliverables

1. **A Welsh rain-only and catchment-memory read** on the 15 rivers, 2012-19, with a statement pushed before any join:
   follow-up rows analysed apart (or excluded), the shared-day structure in the resampling, and both groupings
   reported. The 36 points sit in 19 rain cells (0.1°); an exposure term would add its overflows' cells. Size the Open-Meteo
   budget first.
2. **Hold the Ogmore 2024-26 programme back** as a small, recent, planned (not follow-up) set: 10 points, about 400
   samples, 85 out of season. Do not read it in development.
3. **Dŵr Cymru permission** for its 2020-25 start/stop files is the step that would let Wales test transport and
   observed discharge history. Only Ethan can ask.
4. Check RIVER-UNSEEN's English systems for the dead-end braid fault above.

## Reproduce

```
# a scratch root holding data/processed/{river_network.pkl, overflows.parquet, wales_annual.parquet} (read only)
export DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch>/state DIPCAST_CACHE=<scratch>/cache
uv run python scripts/nrw_wqa_audit.py english docs/ml-combined/v3/places.csv <out>/english_outlets.csv
uv run python scripts/nrw_wqa_audit.py audit --wqa <dir of NRW zips> --english <out>/english_outlets.csv --out <out>
```

Inputs used: `river_network.pkl` SHA-256 prefix `fc66101dbf5fcdd1`, `overflows.parquet` `3e5727263c91f7fa` (only
loaded by the network helpers; English overflows were not used), `wales_annual.parquet` `904db5783385eba8`, from the
ml-v3 scratch root; fingerprints identical before and after the run. Run 15 Dec 2026 from `679466fe` plus this
branch's script. Outputs: [`nrw-wqa-audit/`](nrw-wqa-audit/).
