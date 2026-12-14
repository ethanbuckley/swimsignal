# River groups' published E. coli results: inventory, 14 December 2026

Which community and campaign groups in England and Wales publish river E. coli or intestinal enterococci results,
where, in what format and under what licence, and what SwimSignal did with each. The format they are loaded into is
[GROUP-SAMPLES-CONTRACT-v1](GROUP-SAMPLES-CONTRACT-v1.md).

The licence decides. A result goes into `data/group-samples/` only when its licence clearly lets SwimSignal publish
the number with credit. Anything less is a request for Ethan to send, not an ingest.

Marks: **[V]** I opened the source and read or counted it myself. **[A]** read by a search agent and not re-opened by
me. **[I]** inferred, not stated by the source.

## 1. Ingested in this change

| Group | Source | Licence | What went in | Where it shows |
|---|---|---|---|---|
| iWharfe citizen science (UKCEH, Ilkley Clean River Group volunteers) | EIDC, doi 10.5285/a8f553c0-8fff-4b23-9461-fd59d0fd2ed3 [V] | Open Government Licence v3, in the package readme and RO-Crate [V] | 390 results (308 E. coli, 82 enterococci) at 116 points, 13 Jun 2019 to 20 Sep 2021. Pipe, overflow and blank bottles left out. Lab: ALS, Coventry [V] | 11 points on 6 listed places on the Wharfe: Linton Falls (4 points, Grassington Bridge among them), Appletreewick (2), Bolton Abbey (2, Cavendish Pavilion among them), Burnsall, Ilkley (the Suspension Bridge only) and Greenholme near Burley. The rest are kept for river pages |
| Friends of the Dart, through Clear Rivers | clearrivers.now/r/dart, one page per site [V] | "Results are offered under CC BY 4.0", credit the group and Clear Rivers [V]. The page says they are not accredited laboratory results [V] | 1,372 culture results at 37 sites, 11 Aug 2022 to 23 Mar 2026. Left out: Petrifilm counts (steps of 100), about 60 site pages with no position, 87 second results on the same day | Dartington Pontoon (23 m). The rest kept for river pages |

Converters: `scripts/group_samples/wharfe_eidc.py`, `scripts/group_samples/clear_rivers.py`. Placement:
`scripts/group_samples/place_points.py` writes `data/group-samples/placements.json` (12 of 23 candidates linked). Each of
the other 11 has at least one monitored overflow between it and the place: four Ilkley points below the works, all
four Wetherby points, one Burnsall point and the Grassington point upstream of the works.

## 2. Licence clear, but not ingested

| Group | Results | Licence | Why not in | Ask |
|---|---|---|---|---|
| River Thames Water Quality Testing Group | JSON API on watertestingriverthames.co.uk/open_data. 1,839 results from 1,052 samples (1,048 E. coli, 791 enterococci), 27 Feb 2024 to 9 Dec 2026, 23 sites Oxford to Teddington [V counted]. Method: Laboratory 762, R-Card 200, blank 875, Other 2 [V] | "Free to reuse with attribution", credit "The River Thames Water Quality Testing Group" [V] | No positions, only site names, so no point can be placed on the network. Six names look like listed places (Wolvercote, Pangbourne, Wallingford, Kingston, Longbridges, Hurley) [I] | Positions per site, the credit, and whether to drop rows with no method. Draft written |
| Surfers Against Sewage, Data HQ | CSV from the Cartographer map. 3,577 rows (3,555 E. coli, 3,554 enterococci) at 139 sites, 10 Mar 2023 to 3 Dec 2026, OS grid reference per row [V counted] | Terms of Use: permission for "Approved Use" aligned with SAS's mission, credit "Surfers Against Sewage - Data HQ", errors reported to SAS [V] | A conditional permission, not an open licence, so whether the numbers may go into SwimSignal's open data files is unclear. The method (lab or kit) is not stated. Some rows may repeat other groups' feeds [I] | Confirm the use and the open files, method per team. Draft written |
| River Wey, via Water Rangers | data.waterrangers.com [A] | ODC-By by default [V] | The download sits behind a form, which I did not submit | Ethan to download, or ask the group |

## 3. Results published, no licence: request drafted or needed

| Group | Results | Samples, dates | Licence | Listed place nearby | Status |
|---|---|---|---|---|---|
| Cam Valley Forum | XLSX on camvalleyforum.uk, lat/lon per site, two UKAS labs, volunteers sampled [V] | About 164 E. coli and 164 enterococci at 47 sites, 14 Jun 2021 to 1 Aug 2022 [V counted] | None stated [V] | Sheep's Green, Grantchester | Draft written |
| Friends of the River Wye | Web table, The Warren, Hay, Fluidion ALERT kit [V] | 26 results, 2025 and 2026 [V] | None stated [V] | None (Hereford and Symonds Yat are further down) | Draft written |
| Friends of the Dart (positions) | Spitchwick Bridge (SWW) and about 60 other site pages have no position [V] | | CC BY 4.0 [V] | Spitchwick | Courtesy note with the position ask. Draft written |
| HoTWater, Henley | Web page and app, Fluidion ALERT, what3words [V] | Twice weekly, no download [V] | None stated [V] | Henley | Existing partner thread. Its draft `place-level-ask-hotwater-2026-11-17-DRAFT.txt` already covers this; no second draft |
| Freshwater Biological Association, Big Windermere Survey | Map popups [A] | About 1,020 samples, 2022 to 2024 (FBA's figure) [A] | None on FBA pages [A] | Lakes | Not drafted: format v1 matches rivers only |
| Ambleside Action for a Future, WET | Graphs and PDF [A] | Weekly, not counted [A] | None stated [A] | Waterhead | Already on the site through the Waterhead loader |
| Stop Ure Pollution | XLSX of 9 rows (Apr to Jul 2025), later as images [A] | | "© 2026" footer [A] | Aysgarth is upstream on the Ure [I] | Not drafted |
| Yorkshire Dales Rivers Trust, Ure survey | PDF charts [A] | About 90, 2024 [A] | "All Rights Reserved" [A] | Aysgarth [I] | Not drafted |
| River Wenning Group, Bentham | Scanned lab sheets [A] | May 2024 to Apr 2025 [A] | None stated [A] | None | Not drafted |
| Clean River Kent Campaign, Kendal | 2021/22 summary PDF [A]; 2025-26 results inside SAS Data HQ [A] | | None stated [A] | None | Covered by the SAS ask |
| Teign groups, through Clear Rivers | Site pages [V] | | CC BY 4.0 [V] | | No positions, and counts in Bactiquick ERU, not cfu. Nothing to ingest |

Also published with no licence and of little use here: Save the River Usk (text figures, "no commercial use"),
Warwick Know Your River (presence/absence), Surrey Wildlife Trust (unnamed sites), River Action Henley (summary
only) [A].

## 4. Checked, no open per-sample results

Ilkley Clean River Group (2026 page shows plate photos, no counts; its earlier data is the EIDC set), the other
Wharfe groups, Nidd Action Group, Windrush Against Sewage Pollution, Thames21, Bristol Avon Rivers Trust, Warleigh
Weir, Mersey Rivers Trust, Severn Rivers Trust, Big River Watch, Action for the River Kennet (no bacteria field or no
licence) [A]. Thames21 and the Oxford Rivers Portal [V]: the portal re-hosts the Thames group's feed with no licence
of its own, so the group's API is the source. Westcountry Rivers Trust CSI, Ribble Rivers Trust and FreshWater
Watch have open licences but no usable bacteria counts [A].

## What only Ethan can do

Send the drafts in `swimsignal-private/outreach/` from hello@swimsignal.co.uk, in this order of what each would add
to listed places: the Thames group, Cam Valley Forum, SAS Data HQ, Friends of the Dart, Friends of the River Wye.
When a group answers with positions or permission, its file goes in with the converter pattern above and a fresh
`place_points.py` run.
