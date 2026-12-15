# Wales: more bacterial data and legitimate routes to spill data, 15 December 2026

Workstream 2 of Ethan's December 2026 expansion brief ("Wales"). It follows the NRW archive audit
(`WALES-RIVER-DATA-AUDIT-2026-12.md`) and asks two questions:

1. Where else does Welsh faecal indicator data (E. coli, intestinal enterococci) exist, beyond NRW's published
   Water Quality Archive?
2. What legitimate routes are there to historical and live Welsh storm overflow data?

Route: data access. **No bacterial result was read** for this record, from any source. Counts below are of sites,
samples or files as their publishers describe them. No email was sent and no form was submitted. The drafts are
outside this public repo (section 6).

Marks: **[V]** I read the source on 15 December 2026. **[R]** taken from an earlier record in this repo, named
beside it. **[I]** inferred, not stated by a source.

## 1. The answer

- **No open source found today adds many independent Welsh rivers with routine E. coli sampling.** Every open
  source found is small, shared with England, or not faecal bacteria. The one route that could add many is a
  request to NRW for results that are not in the archive. Whether NRW holds such results is unknown until it
  answers.
- **Welsh spill history has one open part and one closed part.** Hafren Dyfrdwy's files are open (CC BY 4.0 for
  2025, checked in November). Its library now also lists 2024 and 2026 files and an archive [V]; whether the
  CC BY wording covers those is not stated. Dŵr Cymru's start and stop files remain for personal use only [R].
  No open copy of Dŵr Cymru's Welsh events was found: the EA's OGL files cover its English overflows only [V].
- **The Environmental Information Regulations give a route to Dŵr Cymru's history, not to reuse of it.** Dŵr
  Cymru's EIR page gives an address and a 20-working-day target and says nothing about reuse [V]. *[I]* Receiving
  data under the Regulations does not by itself license republishing it, so the reuse question must be asked as
  well.
- **A legal duty to publish near-real-time emergency overflow data is coming, but is not in force.** Section 4 of
  the Water (Special Measures) Act 2025 adds section 141F to the Water Industry Act 1991. It requires an undertaker
  to publish an emergency overflow's discharge within an hour of its start and of its end. It extends to England
  and Wales, with the Welsh Ministers responsible for undertakers mainly in Wales. legislation.gov.uk shows it as
  not yet commenced (copy of 3 December 2026) [V]. It covers emergency overflows, not storm overflows.

## 2. Correction to the December brief's table

The brief lists "Statistical power: detectable improvement of ~0.05" as a Welsh problem. The audit's figure is
different. With Wales's 15 rivers alone, a test has 80% power only for a C3 gain of about +0.10. **+0.05 is what
Wales's 15 rivers add to v3's 44 English systems (59 in all)** (`WALES-RIVER-DATA-AUDIT-2026-12.md`, power
section). So Wales helps reach Ethan's +0.05 target only when combined with England.

## 3. Bacterial data beyond NRW's archive

| Source | What it holds | Rivers it could add | Licence | Status |
|---|---|---|---|---|
| NRW, unpublished results | Unknown. Possible: investigative and project monitoring, results before 2000, current programmes | Unknown | NRW supplies requested data under OGL, or a conditional licence for sensitive data [V] | Request drafted (form) |
| NRW bathing-water service | 114 designated waters, 2012-26, in `sample_history_wales` 1.1.0 [R: `WALES-SAMPLE-HISTORY-2026-11.md`] | Two river bathing waters: The Warren (Wye, Hay, designated 2024) and Swing Bridge (Tywi, Llandeilo, first season 2026) [V, Nation.Cymru] | OGL [R] | Already held. Both rivers seen by W10 or the soil-moisture test [R: `ML-COMBINED-V2-LIVE-UNSEEN-2026-12.md`] |
| Friends of the River Wye, The Warren | Weekly kit results, 2025-26, 26 results [R: `GROUP-SAMPLES-INVENTORY-2026-12.md`] | None new: the Wye is shared with England | None stated | Draft already in `swimsignal-private/outreach/` |
| Surfers Against Sewage, Data HQ | 139 sites in Britain, 2023-26 [R] | Welsh share not counted | Conditional "Approved Use" [R] | Draft already exists. Counting the Welsh sites is a small next step |
| Save the River Usk | Figures in article text, outfall samples [V] | None usable | "No commercial use" [R] | Not pursued |
| Bangor University, Swim Wales, Triathlon Cymru (Safer Blue Spaces Wales) | Swimmer exposure project, 10 Welsh sites (lakes, docks, reservoirs, coast), 2026 and 2027 seasons. Names viruses, bacterial and chemical hazards; does not say E. coli [V] | Unclear. Few rivers in the site list | "All data will be made available" to sports bodies [V]. No licence named | Email drafted |
| UKCEH and Bangor, Turf2Surf (Conwy) | Stream, river and estuary chemistry and "coliforms", 2013-16, CSV [V] | Possibly the Conwy, if the coliforms are E. coli | OGL [V] | Lead. Columns not checked: this session cannot reach catalogue.ceh.ac.uk |
| UKCEH and Bangor, Conwy enteric viruses | Viruses in wastewater, water, sediment and mussels, 2016-17 [V] | None: no faecal indicator bacteria | OGL [V] | Not useful for E. coli |
| Cardiff University, Wye and Usk Observatory | Citizen-science nutrients, sensors, ecology [V] | None: the page lists no bacteria | Not stated | Not pursued |
| Dŵr Cymru's own sampling | Unknown. Its EDM page says it gives real-time spill information for key bathing waters to bodies such as SAS and Rivers Trusts [V] | Unknown | Unknown | Asked in the Dŵr Cymru draft |

Two points from this table:

- **The archive already carries a sampling-purpose field.** The audit used NRW's reason field to find the 58%
  follow-up samples. Asking NRW for purpose codes matters only for results that are not in the archive.
- **Connected-river leakage.** The Wye (The Warren, Friends of the River Wye), the Dee (the Alun, above Chester's
  bathing water) and the Severn's Welsh headwaters drain to places SwimSignal uses in England. Results from them
  must not enter a test that claims to be new to England, and they should stay out of Galileo pretraining that a
  later English test depends on [R: audit, "Overlap with England"].

## 4. Spill data: routes and their status

| Data | Years | Licence or terms | Route |
|---|---|---|---|
| Dŵr Cymru live map layer | Live | No licence on the layer items [R: `WALES-PLAN-2026-10.md`] | Permission: follow-up email drafted |
| Dŵr Cymru start/stop files | 2020-25 | Legal notice: personal use only [R: `SOURCE-INVENTORY-2026-11.md`] | EIR request for the data plus a reuse question, in the same email |
| Dŵr Cymru annual EDM workbooks | 2021-23 listed on its EDM page [V] | No licence text on the page [V] | Same email |
| EA start/stop files | 2024 to 2026 | OGL | Covers Dŵr Cymru's English overflows only [V: the annual-return page says England; R: `OVERFLOW-LEDGER-SEASON-2026-11.md`] |
| Rivers Trust annual compilation | 2019-25 | Its 2025 layer gives copyright text, including "All rights reserved" for the EA part, and no named licence [V]. An earlier record read "OGL" [R] | Annual counts only, not events. Not a substitute |
| Hafren Dyfrdwy EDM files | 2024, 2025, 2026, archive [V] | CC BY 4.0 confirmed for 2025 [R]; the page's CC BY wording does not list files [V] | Licence question drafted. HD charges for every EIR request [V], so the draft is not an EIR request |
| Hafren Dyfrdwy live layer | Live | Needs a token [R] | Same draft |
| NRW copy of company returns | Annual | NRW publishes yearly summaries [V: NRW spill reports] | Asked in the NRW request |

## 5. Wales against the brief's reporting list

| Item | Wales today |
|---|---|
| Monitoring locations | River E. coli: 431 river-water points with confirmed E. coli since 2012, 277 on the network, 101 rivers by the 20 km rule [R: audit]. Bathing waters: 114, two of them rivers [R] |
| Independent river systems | 15 usable and unseen, 3 with 15 or more samples from 2023 [R: audit] |
| Measurements by year and season | Audit section "rows by year": almost none in 2020 [R] |
| Sampling frequency and purpose | 58% follow-ups after a failure in the 15-river set [R] |
| Live and historical endpoints | NRW bathing-water service (OGL); NRW river levels API (free key) [R]; Dŵr Cymru live layer (no licence); Hafren Dyfrdwy files (CC BY for 2025) |
| Licence and commercial reuse | OGL and CC BY 4.0 allow commercial use. Dŵr Cymru: none granted. The drafts ask about commercial use explicitly |
| Swimming locations | Bathing waters listed already; river places limited by spill data |
| Coverage gaps | Dŵr Cymru spill data (live and history); river E. coli after 2023 |
| Effort and running costs | Unchanged from `WALES-PLAN-2026-10.md` section 7 until a licence arrives |
| Independent ML validation | Rain-only or catchment-memory test on 2012-19 rivers; Ogmore 2024-26 held back [R] |
| Organisations to approach | NRW, Dŵr Cymru, Hafren Dyfrdwy, the Bangor project (drafted); Friends of the River Wye and SAS (drafted earlier) |

## 6. Drafts

Four drafts are in the project's shared files (`wales-outreach/wales-data-access-drafts-2026-12-15.md`), not in this
public repo: NRW (data request form), Dŵr Cymru (email, following up 1 October), Hafren Dyfrdwy (email or form),
and the Bangor swimmer exposure project, Safer Blue Spaces Wales (email to Dr Jessica Kevill; address confirmed on her Bangor staff page). All four use Ethan's affiliation wording and ask explicitly about research, model training, derived forecasts and commercial use. They replace the unsent NRW and Hafren Dyfrdwy
drafts in `WALES-PLAN-2026-10.md` section 8. Ethan sends them; nothing has been sent.

## 7. Next steps that need no permission

1. Count SAS Data HQ's Welsh sites by grid reference (no results read).
2. Read the column list of the Turf2Surf Conwy CSV to see whether "coliforms" means E. coli (needs network access
   to catalogue.ceh.ac.uk).
3. Read Hafren Dyfrdwy's 2024 and 2026 EDM files' own licence text when the files can be opened.

## 8. Sources (read 15 December 2026)

- NRW data requests: https://naturalresourceswales.gov.uk/evidence-and-data/accessing-our-data/request-environmental-data?lang=en
- Dŵr Cymru EIR: https://corporate.dwrcymru.com/en/community/environment/environmental-information-regulations
- Dŵr Cymru EDM: https://corporate.dwrcymru.com/en/community/environment/event-duration-monitoring
- Hafren Dyfrdwy library: https://www.hdcymru.co.uk/regulatory-library/regulatory-library/
- Hafren Dyfrdwy EIR: https://www.hdcymru.co.uk/about-us/environment/environmental-information-regulations/
- EA annual returns: https://www.data.gov.uk/dataset/19f6064d-7356-466f-844e-d20ea10ae9fd/event-duration-monitoring-storm-overflows-annual-returns
- Rivers Trust 2025 layer: https://services3.arcgis.com/Bb8lfThdhugyc4G3/ArcGIS/rest/services/Event_Duration_Monitoring_Storm_Overflows_2025/FeatureServer/0
- Water (Special Measures) Act 2025, s.4: https://www.legislation.gov.uk/ukpga/2025/5/section/4
- Bangor project: https://www.bangor.ac.uk/news/2026-03-26-new-project-to-test-water-quality-during-welsh-swimming-events-this-summer
- Llandeilo designation: https://nation.cymru/news/popular-river-swimming-spot-rated-poor-in-first-official-water-tests/
- Turf2Surf Conwy: https://catalogue.ceh.ac.uk/documents/32392c33-8cbe-434a-a582-ab8425a5062c
- Conwy viruses: https://catalogue.ceh.ac.uk/documents/5d19f6e2-1383-41ed-92d2-138d95bf4c72
- Wye and Usk Observatory: https://www.cardiff.ac.uk/wye-usk-observatory/data-and-facilities
