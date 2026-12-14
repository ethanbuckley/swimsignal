# Spill event records for past years: what is open, 14 December 2026

A data record for OWN-RECORD ([OWN-RECORD-2026-12.md](OWN-RECORD-2026-12.md)). It updates
[EARLIER-SPILL-HISTORY-2026-10.md](EARLIER-SPILL-HISTORY-2026-10.md),
[EVENT-RECORDS-2026-11.md](EVENT-RECORDS-2026-11.md) and the source inventory (`data/research/source_inventory.v1.json`,
rows 11, 15, 22, 23, 26 and 40). It lists event-level records (a start and a stop per spill, per overflow) and
where each stands. Nothing was downloaded for this record except the catalogue entry for the EA's dataset.

Marks: **[checked]** read on 14 Dec 2026 (the page, the item's JSON or the catalogue API). **[held]** already on
this Mac, with the record that says so. **[not checked]** from a search result or an earlier record, not reopened.

## The answer

- **Only the EA's start/stop files cover every English company, and only from 2024.** The EA's dataset now lists
  2024, 2025 and **"2026 Year to Sept"** (added 20 Nov 2026), OGL. No zip for 2021 to 2023 exists there. [checked:
  `ckan.publishing.service.gov.uk/api/action/package_show?id=39ba1e24-69ca-4031-badf-e02649b74a7b`]
- **Before 2024 the open event records are company layers at three companies:** Northumbrian 2020 onward, Wessex
  2020 onward, United Utilities 2023. All CC BY 4.0. [held, and the UU 2023 item checked]
- **Southern (2017-2025) and Yorkshire (2021-2025 on its site) hold longer histories with no reuse licence.** Both
  need permission. Drafts are in `swimsignal-private/outreach/spill-event-history-requests-2026-12-14-DRAFT.md`.
- **Water UK's National Storm Overflows Hub has no history.** Its FAQ says it has no data from before its date of
  publication. It names no licence. [checked]
- **The Rivers Trust layers are annual counts and hours per overflow,** not events. OGL. [checked]

## Table

| Source | Years | Event-level? | Format | Licence | Status |
|---|---|---|---|---|---|
| EA "Event Duration Monitoring - Storm Overflow - Start/Stop Detailed Data" (data.gov.uk) | 2024, 2025, 2026 to Sept | yes, nine English companies (plus Welsh files) | one zip a year | Open Government Licence | 2024-25 [held]; "to August" [held]; **"to Sept" listed 20 Nov, not downloaded** [checked] |
| Northumbrian "EDM Spill Data" (Stream, item `2fae6e66…`) | 2020 to date | yes | feature service | CC BY 4.0; modified 12 Dec 2025 | [held] for 2020-24 (`EARLIER-SPILL-HISTORY`); the layer's newer months not read |
| Wessex EDM layers (company ArcGIS) | 2020-23, 2024, 2025, monthly 2026 to Sept | yes | feature service | CC BY 4.0 | [held] (`EVENT-RECORDS`) |
| United Utilities EDM 2023 (Stream, item `1147ca1b…`) | 2023 | yes | feature service | CC BY 4.0; modified 30 Jan 2026 | [checked]; 2023-25 [held] |
| South West "EDM Monthly" (Stream) | Jan 2025 to May 2026 | yes | feature service | CC BY 4.0 | [held] |
| Severn Trent EDM 2025 (Stream) | 2025 | yes; same as the EA file | feature service | CC BY 4.0 | [held] |
| Anglian monthly layers (Stream) | Apr 2025 to Jul 2026 | yes, but not the same record as the EA file | feature service | CC BY 4.0 (a note to the publisher) | [held]; not usable as labels until the difference is explained |
| Yorkshire "Event Duration Monitoring History" (item `aefd77a8…`) | Jan to Sep 2026 as read on 13 Nov | yes; joins events the EA lists apart | feature service | CC BY 4.0; modified 30 Apr 2026 | [held]; whether it now runs past September [not checked] |
| Yorkshire Water website stop/start events | 2021-2026 | yes | web table | none stated | needs permission (draft) |
| Southern Water individual spill data and Beachbuoy release history | 2017-2025 (site); Beachbuoy depth not stated | yes (Beachbuoy is coastal) | web table, download, API | "All Rights Reserved" footer | needs permission (draft) [checked] |
| Thames Water discharge alert API | Apr 2022 to now | yes; differs from the EA file by about a tenth | API | Thames Water API Portal terms (attribution) | [held] to 19 Oct 2026 |
| Water UK National Storm Overflows Hub | from its launch only | live status | API | none stated; data "unaudited" | no history [checked] |
| Stream "Storm Overflow Activity" layers (eight companies) | now | live status | feature service | CC BY 4.0 | already polled by the site |
| The Rivers Trust EDM layers | 2018/19 to 2025 | no, annual per overflow | feature service | OGL with attribution | [checked] |
| Dŵr Cymru start/stop files | 2020-2025 | yes | download | personal use only | Wales; needs permission (earlier drafts) |

Not found: any open event layer for Thames or Southern history on Stream, or for Anglian, Severn Trent or South West
before 2024. A catalogue search is keyword based and was cut short, so "not found" is [not checked], not proof of
absence.

## What would settle OWN-RECORD's open questions

| Question | Data that answers it | How to get it | Who |
|---|---|---|---|
| Does C1's gain hold on the EA's own labels? | EA 2026 to September (Sept rows), then the full-year 2026 file | open; Sept rain for about 1,440 cells (one archive call each) | a session, after the call count is approved |
| Does it hold in other seasons and years? | event records 2020-23 at more companies, scored the same way with an offset fitted on the year before | Northumbrian and Wessex open now; UU 2023 open; others by EIR | a session (open ones); Ethan sends the EIR drafts |
| Is Southern's long record usable for a held-out test? | Southern 2017-2025 events | permission | Ethan sends the draft |

## Contacts (routes only)

- **Southern Water:** its website's contact or legal route for permission to reuse published data.
- **Yorkshire Water:** the contact listed on its open data item, or its environmental information request route.
- **Anglian, Severn Trent, South West, Thames, United Utilities:** each company's Environmental Information
  Regulations request route (each publishes one). Thames only for events before April 2022.
- **Water UK:** the Hub's published feedback address, if Hub data are ever wanted beyond the company feeds.

Every addressee and address is to be confirmed by Ethan from the company's own page before sending. None was
contacted.
