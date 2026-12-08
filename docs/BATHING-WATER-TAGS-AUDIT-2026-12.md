# Bathing-water tags audit, December 2026

On 7 December 2026 Surfers Against Sewage showed a sewage alert at Windermere, Millerground Landing, while SwimSignal
showed low risk. The overflow in question, NEAR SAWREY WwTW (UUP01370), is tagged to Millerground in the EA annual
returns for 2021 to 2024 and to Lakeside YMCA for 2025. Our model counts it at Lakeside YMCA and Fellfoot only. That looked right, and nothing was
changed. This audit asks the wider question: where else does a company's tag point to an overflow we do not count, and
is any of those a gap in our tracing?

**Stage:** exploratory diagnosis on seen data (8 December 2026). No test, no threshold, and no change to the model or
the site. Each proposed fix below is for its own later PR.

## Answer

- 38 listed spots are EA bathing waters. In the 2023 to 2025 returns the companies tag 76 overflows to 19 of them.
  We count 66 of those 76 with a weight above 0.
- The other 10 we do not count at all. None is counted at weight 0.
  - **1 is a real gap.** DOSELEY - HOLYWELL LANE (CSO) (SVT00785), tagged to River Severn at Ironbridge, is snapped
    513 m onto a short OS river fragment with no outlet, so it is counted at no spot. Its return puts it in the Lyde
    Brook water body, the same as Ironbridge Dale End SSO, which we do count at Ironbridge. It spilled 37 times in 2024
    and 11 times in 2025.
  - **5 tags look stale or wrong.** Two Windermere tags point at north-basin waters from becks that enter the south
    basin. One names the wrong River Avon. Two Wetherby tags point at overflows below the sampling point.
  - **4 are plausible either way.** Each is within 60 m of the sampling point, or 180 m by a channel that joins just
    below it. One of them was settled on 11 October 2026.
- 85 overflows that we weight at 0.2 or more carry no tag for the spot. Mostly they are further upstream than the
  companies tag. Along the water, the median tagged overflow that we count is 3.2 km from its spot (67% within 5 km);
  the median of these 85 is 14.3 km (15% within 5 km). Ten of the 13 within 5 km are at waters designated for the 2026
  season, which no return in this window tags.

## Sources and method

| Source | What was used |
|---|---|
| EA storm overflow annual returns | `data/processed/annual_returns.parquet` in the main checkout, read only (sha256 `9f8604f9…`, unchanged after the run). Field `bathing_water`, years 2023 to 2025; spill counts for 2024 and 2025; receiving water and WFD water body |
| EA bathing-water register | England: `data/raw/coastal_catalogue.json` (426 coast and estuary waters) and `data/raw/bathing_waters_inland.json` (38), both from `environment.data.gov.uk/doc/bathing-water.json`. Wales: NRW's register as `data/raw/wales_bathing_waters.json` holds it (114) |
| What we count | The live site's `data/spots.json` and `data/upstream/<spot id>.json`, fetched 8 December 2026 from the build at 00:15 UTC (commit `1fc2ef4`). These are the rows `dipcast.overflow_record.gather` reads for the record pages. The brief named `overflow_reach.gather`; that module does not exist |
| EA bathing-water profiles | `environment.data.gov.uk/data/bathing-water-profile/<id>/2026:1.json` for the eight waters in the (a) list, read for what they say about nearby overflows |
| River network | The model's own placement and tracing (`transport.locate_pin`, `upstream_lengths`, `upstream_overflows`) on the main checkout's `river_network.pkl` and the overflow table of 30 October 2026, read only, with a scratch `DIPCAST_ROOT` and `DIPCAST_STATE` |

**Name mapping.** Each tag text is matched to the register by its exact name after lower-casing and removing
punctuation. A text with several names is split on `;`, `,`, `/`, "and" and `&`, and neighbouring pieces are joined
again until every group is a register name, so "Windermere; Rayrigg Meadow; Windermere; Millerground Landing" gives two
waters. Three rewrites are allowed, and only these: a trailing `*` is dropped; "Indirectly via X to Y" is read as Y; a
trailing "Beach" is dropped when what is left is a register name. Nothing is matched by likeness.
`tests/test_bathing_water_tags.py` checks these rules.

Of 687 distinct tag texts (placeholders such as "Not Applicable" left out), 596 map in full. 91 hold at least one name
that does not map. Every one of the 91 is a coastal name or a placeholder: misspellings ("Morcambe North", "Askam in
Furmess"), names the register does not hold as written ("Burnham Jetty North", "New Brighton", "St Annes Pier"), or a
river name ("Colne"). None names one of the 38 inland waters. The full list is in
[unmapped_names.csv](bathing-water-tags-audit/unmapped_names.csv).

**Checks on the comparison.** For each of the eight spots in the (a) list, the model's own list of upstream overflows,
recomputed from the 30 October overflow table, matches the live file exactly (284 overflows in all). So the network
findings below describe what the live site counts.

## Counts by spot

"Counted" is the number of overflows in the spot's upstream file; "heavy" is those with weight 0.2 or more. A spot with
no file counts nothing (`build_site.write_upstream` writes none when nothing is traced upstream).

| Spot | Designated | Counted | Heavy | Tagged | Tagged and counted | (a) | (b) |
|---|---|---|---|---|---|---|---|
| Wharfe at Cromwheel, Ilkley | 2021 | 16 | 10 | 16 | 16 | 0 | 0 |
| Nidd at the Lido, Knaresborough | 2024 | 52 | 19 | 8 | 7 | 1 | 12 |
| Wharfe at Wilderness Carpark | 2024 | 53 | 13 | 7 | 5 | 2 | 9 |
| Swale above Richmond Falls | 2026 | 6 | 5 | 0 | 0 | 0 | 5 |
| Rutland Water Whitwell Creek | 2023 | 5 | 0 | 0 | 0 | 0 | 0 |
| Rutland Water Sykes Lane | 2023 | 5 | 0 | 0 | 0 | 0 | 0 |
| Colwick Country Park (West Lake) | 2013 | 0 (no file) | 0 | 0 | 0 | 0 | 0 |
| Sheep's Green, River Cam | 2024 | 22 | 3 | 0 | 0 | 0 | 3 |
| Falcon Meadow, River Waveney | 2026 | 26 | 4 | 0 | 0 | 0 | 4 |
| Friars Meadow, River Stour | 2024 | 16 | 5 | 5 | 4 | 1 | 1 |
| Cotswold Country Park and Beach | 1998 | 0 (no file) | 0 | 0 | 0 | 0 | 0 |
| Hampstead Heath (Ladies Pond) | 1998 | 0 (no file) | 0 | 0 | 0 | 0 | 0 |
| Hampstead Heath (Mens Pond) | 1998 | 0 (no file) | 0 | 0 | 0 | 0 | 0 |
| Hampstead Heath (Mixed Pond) | 1998 | 0 (no file) | 0 | 0 | 0 | 0 | 0 |
| The Serpentine - Hyde Park | 1998 | 0 (no file) | 0 | 0 | 0 | 0 | 0 |
| Pangbourne Meadow, River Thames | 2026 | 31 | 1 | 0 | 0 | 0 | 1 |
| Ham and Kingston, River Thames | 2026 | 46 | 4 | 0 | 0 | 0 | 4 |
| Frensham Great Pond | 1998 | 1 | 1 | 1 | 1 | 0 | 0 |
| Wolvercote Mill Stream | 2022 | 31 | 1 | 8 | 8 | 0 | 0 |
| Wallingford Beach, River Thames | 2024 | 44 | 2 | 1 | 1 | 0 | 2 |
| River Avon at Fordingbridge | 2024 | 26 | 2 | 2 | 1 | 1 | 1 |
| River Avon at Queen Elizabeth Gardens | 2026 | 18 | 3 | 0 | 0 | 0 | 3 |
| River Tone at French Weir Park | 2024 | 38 | 11 | 3 | 3 | 0 | 8 |
| Henleaze Lake | 2014 | 0 (no file) | 0 | 0 | 0 | 0 | 0 |
| River Frome at Farleigh Hungerford | 2024 | 38 | 19 | 1 | 1 | 0 | 18 |
| River Teme in Ludlow | 2024 | 11 | 5 | 2 | 2 | 0 | 3 |
| River Severn at Ironbridge | 2024 | 87 | 1 | 3 | 2 | 1 | 1 |
| River Severn in Shrewsbury | 2024 | 21 | 8 | 8 | 6 | 2 | 2 |
| Sandy Lane, Chester | 2026 | 13 | 4 | 0 | 0 | 0 | 4 |
| Windermere, Lakeside YMCA | 1998 | 6 | 0 | 1 | 1 | 0 | 0 |
| Windermere, Millerground Landing | 1998 | 4 | 1 | 2 | 1 | 1 | 1 |
| Windermere, Rayrigg Meadow | 2015 | 4 | 1 | 3 | 2 | 1 | 0 |
| Windermere, Fellfoot | 1998 | 6 | 0 | 0 | 0 | 0 | 0 |
| Coniston Water, Brown Howe | 2024 | 2 | 0 | 1 | 1 | 0 | 0 |
| Coniston Water, Boating Centre | 2024 | 2 | 1 | 1 | 1 | 0 | 0 |
| Coniston Water, Monk Coniston | 2024 | 2 | 0 | 0 | 0 | 0 | 0 |
| Derwent Water at Crow Park | 2024 | 3 | 0 | 0 | 0 | 0 | 0 |
| River Ribble at Edisford Bridge | 2024 | 26 | 4 | 3 | 3 | 0 | 3 |
| **All 38** | | **661** | **128** | **76** | **66** | **10** | **85** |

The seven spots with no file are lakes that the river network links to no overflow, and no company tags an overflow to
any of them. Every water designated in 2024 has no 2023 tag, which is expected. That is why 2023 is missing from most
rows below, and it is not a sign of a stale tag. The six waters designated for 2026 have no tag in any year. Sheep's
Green, designated in 2024, has none in 2024 or 2025 either.

## (a) Tagged by the company, not counted by us

"Distance" is the straight line from the overflow (annual-return position) to the EA sampling point, then where it
sits along the water. Spills are the returns' 12/24 counts.

| Spot | Overflow | Tagged | Receiving water | Distance | Spills 2024, 2025 | Group |
|---|---|---|---|---|---|---|
| River Severn at Ironbridge | SVT00785 DOSELEY - HOLYWELL LANE (CSO) | 2024, 2025 | Burroughs Bank Brook | 2.41 km; snapped 513 m onto a dead-end fragment | 37, 11 | Real gap |
| Windermere, Millerground Landing | UUP01370 NEAR SAWREY WwTW | 2023, 2024 (2025: Lakeside YMCA) | Cunsey Beck | 5.09 km; meets Millerground's water in the south basin, 3.4 km past the end of the beck link | 86, 75 | Stale or wrong |
| Windermere, Rayrigg Meadow | UUP00919 Hawkshead Pumping Station | 2023, 2024, 2025 | Black Beck | 4.67 km; through Esthwaite Water and Cunsey Beck to the south basin, 6.5 km past the end of its link | 158, 115 | Stale or wrong |
| River Avon at Fordingbridge | WXW01326 CHIPPENHAM - HIGH STREET OPP 25 | 2025 (first return) | River Avon (Bristol Avon) | 63.5 km; another catchment | none, 1 | Stale or wrong |
| Wharfe at Wilderness Carpark | YWS00195 WETHERBY/STW | 2024, 2025 | River Wharfe | 1.66 km; 1.88 km below the sampling point | 46, 50 | Stale or wrong |
| Wharfe at Wilderness Carpark | YWS01201 WETHERBY BYPASS/CSO | 2024, 2025 | River Wharfe | 0.36 km; 0.38 km below the sampling point | 3, 4 | Stale or wrong |
| Nidd at the Lido, Knaresborough | YWS00278 ABBEY MILL/CSO | 2024, 2025 | River Nidd | 0.05 km; 22 m below the sampling point | 0, 0 | Either way |
| River Severn in Shrewsbury | SVT01493 SHREWSBURY - SMITHFIELD RD/MARDOL (CSO) | 2024, 2025 | River Severn | 0.06 km; 37 m below the sampling point | 10, 2 | Either way |
| River Severn in Shrewsbury | SVT02031 SHREWSBURY - BRIDGE ST/HILLS LANE (CSO) | 2024, 2025 | River Severn | 0.07 km; 56 m below the sampling point | 23, 9 | Either way |
| Friars Meadow, River Stour | AWS01330 SUDBURY-CORNARD RD SP | 2024, 2025 | Tributary of River Stour | 0.33 km; 171 m from a channel that joins 180 m below the sampling point | 5, 0 | Either way |

Every row with its tag text, WFD water body and our nearby overflows is in [a_cases.csv](bathing-water-tags-audit/a_cases.csv);
the network evidence is in [network_check.json](bathing-water-tags-audit/network_check.json).

### A real gap in our tracing (1)

**DOSELEY - HOLYWELL LANE (CSO), SVT00785, at River Severn at Ironbridge.**

- The overflow is placed from the live feed at 52.64897, -2.47679. OS Open Rivers draws no "Burroughs Bank Brook". The
  nearest link, 513 m away, is a 1.32 km unnamed fragment that runs south-east and ends at 52.65268, -2.48129 with no
  link leading out of it. The overflow projects onto the fragment's last point. Under the build's own sea-end rule
  (`network.fixes.sea_ends`), that link cannot reach the sea. So the overflow is counted at no spot.
- Its annual return gives receiving water "BURROUGHS BANK BROOK" and WFD water body "Lyde Bk - source to conf R
  Severn". IRONBRIDGE - DALE END (SSO), SVT00719, is in the same water body, gives receiving water "LYDE BROOK", and is
  counted at Ironbridge. The EA's 2026 profile for Ironbridge names "one storm overflow at Dale End Pumping Station"
  within the 1 km upstream.
- The nearest link on Ironbridge's trace is 681 m from the overflow. The nearest named stream on the trace is Loamhole
  Brook, 1.38 km from the overflow, which joins the Severn at the top of the pin's link. Whether OS's Loamhole Brook is
  the WFD's Lyde Brook is not checked.
- Severn Trent tags it to Ironbridge in 2024 and 2025. It spilled 37 times (331 hours) in 2024 and 11 times (63 hours)
  in 2025.
- Inferred, not checked on a map: the brook runs in a culvert or an undrawn channel from the fragment's end to the
  stream system that reaches the Severn by Dale End. The water body says its water reaches Lyde Brook. Where it joins,
  and so its distance and weight at Ironbridge, needs the map check below.

### Tags that look stale or wrong (5)

**NEAR SAWREY WwTW, UUP01370, tagged to Millerground Landing in 2023 and 2024.** UU moved the tag to Lakeside YMCA in its
2025 return. The works discharge to Cunsey Beck, which enters Windermere's south basin. Millerground's pin is in the
north basin (WFD "Windermere (N Basin)"), which drains into the south basin. Traced downstream, the beck and the water
leaving Millerground first meet in the south basin, 3.4 km past the end of the beck link the works sit on. The EA's 2026 profile for Millerground names Glebe Road (Bowness)
as "the only storm overflow that discharges directly to the lake". It does not name Near Sawrey; it says only that
"All other treatment works discharge to rivers that flow into the lake". We count Near Sawrey
at Lakeside YMCA (weight 0.058) and Fellfoot (0.035). This is the 7 December case. The company's own 2025 change is the
best evidence that the old tag was stale.

**Hawkshead Pumping Station, UUP00919, tagged to Rayrigg Meadow in 2023, 2024 and 2025** (its 2021 and 2022 returns
say "n/a"). It discharges to Black Beck, which
flows 0.16 km into Esthwaite Water, then by Cunsey Beck into the south basin, 6.5 km past the end of its link. That is
the same WFD water body ("Cunsey Beck/Black Beck") as Near Sawrey, which UU retagged to Lakeside YMCA. Rayrigg Meadow's
pin is also in the north basin. The EA's profile puts it "just under 1.5 kilometres" north of Glebe Road, and
Millerground "just under three kilometres" north. Neither profile names Hawkshead or Near Sawrey. We
count it at Lakeside YMCA and Fellfoot with weight 0.001, low because it passes through Esthwaite Water. This one is not
a tag that changed between years. It is inconsistent with UU's own 2025 tag for the works downstream of it. It spilled
158 times (2,551 hours) in 2024 and 115 times in 2025. The model sends no water from the south basin back into the
north basin. Whether exchange through the narrows by Bowness carries any is not measured here. That is the same
judgement made for Near Sawrey on 7 December.

**CHIPPENHAM - HIGH STREET OPP 25, WXW01326, tagged to River Avon at Fordingbridge in 2025.** Its return puts it in the
WFD water body "Avon (Brist) conf R Marden to conf Semington Bk": the Bristol Avon. Fordingbridge is on the Hampshire
Avon, 63.5 km away in another catchment, and the two rivers never meet. We count this overflow at River Avon, Warleigh
Weir, Bath (37.1 km along the river, weight 0.1). It is one of 185 overflows counted there, 15 of them named for
Chippenham. 2025 is its first return.

**WETHERBY/STW, YWS00195, and WETHERBY BYPASS/CSO, YWS01201, tagged to Wharfe at Wilderness Carpark in 2024 and 2025.**
By the network, both are below the sampling point on the Wharfe: the works by 1.88 km, the bypass overflow by 0.38 km.
The EA's 2026 profile says: "Wetherby Sewage Treatment works discharges into the River Wharfe downstream of the bathing
water." The profile names two overflows "in the vicinity": Wetherby High Street CSO and Scott Lane CSO. We count both,
at 0.0 km and 0.2 km upstream, with weights 0.995 and 0.989. The profile describes the bathing stretch as running "from
below the weir to the Bandstand and picnic area just to the west of the car park". That the bypass overflow, 0.38 km
below the sampling point, lies outside that stretch is inferred from those words, not measured. The works spilled 46
and 50 times; the bypass overflow 3 and 4.

### Physically plausible either way (4)

**ABBEY MILL/CSO, YWS00278, at Nidd at the Lido, Knaresborough.** 22 m below the sampling point, on a position settled
on 11 October 2026 (`data/raw/overflow_joins.csv`: "The EA's bathing water profile for Nidd at the Lido places it just
below the bottom weir, below the bathing water"). The 2026 profile still says it "discharges just below the bottom weir
at the bathing water". It recorded no spill in 2024 or 2025. No change.

**SHREWSBURY - SMITHFIELD RD/MARDOL (CSO), SVT01493, and SHREWSBURY - BRIDGE ST/HILLS LANE (CSO), SVT02031, at River
Severn in Shrewsbury.** Snapped 37 m and 56 m below the sampling point, from live-feed positions 27 m from the river. Two
tagged overflows we do count sit 7 m and 134 m above it (FRANKWELL - WHITE HORSE PASSAGE, SVT02540, and SHREWSBURY
-SMITHFIELD RD/ROUSHILL, SVT02073, weights 0.998 and 0.993). All four are on the same short reach. The positions are not
accurate enough to say which side of the sampling point each outfall is on. The EA's 2026 profile lists the overflows
in the 1 km upstream and names neither of these two. It also leaves out the two we count beside them, so its silence
decides nothing. The profile says the bathing stretch ends at the boat ramp where the sample is taken. They spilled 10
and 23 times in 2024, 2 and 9 times in 2025.

**SUDBURY-CORNARD RD SP, AWS01330, at Friars Meadow, River Stour.** The return gives "Tributary of River Stour". The
overflow is 171 m from the nearest drawn channel: a 210 m "River Stour" link with 186 m of river above it, which joins
the pin's channel 180 m below the sampling point. The nearest link on Friars Meadow's trace is 748 m away. The EA's
profile says only that storm and emergency outfalls discharge "close to the bathing water, and upstream". Which
tributary it is, and where it joins, would take a map check. It spilled 5 times in 2024 and not at all in 2025.

## (b) Weighted heavily by us, not tagged

85 overflows at 19 spots have weight 0.2 or more and no tag to their spot in 2023 to 2025. All 85 are in
[b_cases.csv](bathing-water-tags-audit/b_cases.csv). Only one is tagged to another water we list: Glebe Road PS
(UUP00804), tagged to Rayrigg Meadow, which we also count at Millerground.

- **Distance.** The companies tag nearby overflows. The tagged overflows we count lie a median 3.2 km along the water
  from their spot, 67% within 5 km, the furthest 37.4 km. The 85 untagged ones lie a median 14.3 km away, 15% within
  5 km. Our trace runs 60 km upstream. Where a long upstream reach dominates, as at River Frome at Farleigh Hungerford
  (18 rows, from 5.3 km) and Nidd at the Lido (12 rows, from 9.9 km), the difference is one of reach, not of which
  river the overflow is on.
- **Spots with no tag at all.** 24 of the 85 are at 7 spots the companies tag nothing to. Six of those waters were
  designated for 2026: Swale above Richmond Falls, Falcon Meadow, Pangbourne Meadow, Ham and Kingston, River Avon at
  Queen Elizabeth Gardens and Sandy Lane, Chester. The seventh is Sheep's Green (2024).
- **Not in the returns.** Four are Wessex live-feed overflows with ids of the form `WSX1…` that have no annual return
  (WSX10115, WSX10122, WSX10070 and WSX10048 at River Tone at French Weir Park). They cannot carry a tag.
- **Where the EA's profile backs our count.** Three examples. Harrogate North STW (YWS01039 and YWS01040, 9.9 km, weight
  0.21) at the Nidd: the profile names it "approximately 10km upstream". Glebe Road PS at Millerground (2.6 km, weight
  0.227): the profile names it "just under three kilometres south". SHREWSBURY - COTON HILL 75 (CSO), SVT02727, at
  Shrewsbury (0.4 km, weight 0.98, first return in 2025): the profile lists "75 Coton Hill" among the overflows in the
  1 km upstream.

The 13 within 5 km of their spot:

| Spot | Overflow | km along the water | Weight | Note |
|---|---|---|---|---|
| Swale above Richmond Falls | YWS00356 RICHMOND BRIDGE/NO 2 CSO | 0.3 | 0.974 | designated 2026 |
| Swale above Richmond Falls | YWS00352 RIVERSIDE ROAD/NO 2 CSO | 0.4 | 0.974 | designated 2026 |
| Swale above Richmond Falls | YWS00357 REETH ROAD/NO 2 CSO | 1.5 | 0.926 | designated 2026 |
| Falcon Meadow, River Waveney | AWS00340 BUNGAY-DITCHINGHAM DAM SP | 0.2 | 0.984 | designated 2026 |
| Falcon Meadow, River Waveney | AWS00872 BUNGAY NETHERGATE ST CSO | 0.4 | 0.976 | designated 2026 |
| Ham and Kingston, River Thames | TWL00258 Kingston Main SPS | 1.7 | 0.923 | designated 2026 |
| Ham and Kingston, River Thames | TWL00140 Portsmouth road, uxbridge road | 3.3 | 0.846 | designated 2026 |
| Sandy Lane, Chester | DCW00021 Chester Belgrave Park | 1.4 | 0.936 | designated 2026 |
| Sandy Lane, Chester | DCW00057 Chester Greenbank | 1.6 | 0.926 | designated 2026 |
| Sandy Lane, Chester | DCW00044 Chester Eccleston | 3.6 | 0.843 | designated 2026 |
| River Severn in Shrewsbury | SVT02727 SHREWSBURY - COTON HILL 75 (CSO) | 0.4 | 0.980 | first return 2025; named in the EA profile |
| River Tone at French Weir Park | WSX10122 (no name) | 3.8 | 0.333 | live feed only, no return |
| Windermere, Millerground Landing | UUP00804 Glebe Road PS | 2.6 | 0.227 | tagged to Rayrigg Meadow; named in the EA profile |

## Proposed fixes

Each is to be built in its own PR against main. Nothing here changes the model.

1. **Doseley (SVT00785).** Check where Burroughs Bank Brook goes from the fragment's end at 52.65268, -2.48129, on OS
   OpenMap Local as `data/raw/overflow_joins.csv` asks ("say how the join was checked"). Then add a join row that places
   the overflow where the brook meets a river OS Open Rivers draws: expected, from the WFD water body, on the Lyde or
   Loamhole Brook system above its confluence with the Severn. Add a test that Ironbridge's upstream list includes
   SVT00785. If the map shows the brook reaching the Severn somewhere else, place it there instead. The point of the fix
   is that the overflow is counted wherever its water goes. Rollback: remove the row.
2. **The same fault elsewhere.** By the build's sea-end rule, 1,395 inland overflows in the 30 October table sit on
   links that cannot reach the sea. 33 of them lie within 10 km of a listed spot (16 spots, 14 snapped more than 300 m
   away), in [dead_end_overflows_near_spots.csv](bathing-water-tags-audit/dead_end_overflows_near_spots.csv). This is a
   first count, not checked case by case, and some will be correct (a sink, a lake with no outlet, a coastal end the
   rule misses). The fix: check each one the same way as Doseley. And add a build warning beside the existing
   `near_uncounted` check for any overflow within 10 km of a listed spot whose link cannot reach the sea, so a new one
   is seen in the build log.

No fix is proposed for the five stale or wrong tags. They are the companies' data, and the model's choice in each is
backed by the network and the EA's profiles. Nor for the four either-way cases: each sits at or just below the
sampling point, and the evidence does not favour moving it.

## Other things found, not fixed here

- WSX10156 and WXW00137 (BISHOPS LYDEARD STORM TANK, Back Stream) sit 1 m apart, both live, both counted at River Tone
  at French Weir Park with weight 0.199. They may be one outfall under two ids. That is the same open question
  `docs/HANDOFF-2026-10-12.md` records for WSX10000 and WSX10122. Wessex's map or the permit register would settle it.
- Tag texts with ";" rise from 53 rows in 2023 and 52 in 2024 to 298 in 2025, across seven companies. Glebe Road PS
  reads "Windermere, Rayrigg Meadow" in 2023 and 2024 and "Windermere; Rayrigg Meadow" in 2025. A reader that treats
  ";" as a separator would read "Windermere" as a water of its own. The mapping above rejoins the two pieces.

## What this does not show

- A tag is the company's own mapping, not a measurement. Agreeing with a tag is not evidence that an overflow affects
  a bathing water, and disagreeing is not evidence that it does not.
- Positions are the live feed's or the return's. Distances of a few tens of metres are within their error.
- The network walk used the 30 October overflow table. At the eight spots it reproduces the live lists exactly, but an
  overflow that moved since then elsewhere could behave differently.
- Seen data, no prediction scored. Nothing on the site changes.

## Continuation

| Field | Content |
|---|---|
| Identity | BW-TAGS. Code `scripts/bathing_water_tags/`, outputs `docs/bathing-water-tags-audit/`, test `tests/test_bathing_water_tags.py`. Owner: research sessions |
| Evidence | Diagnosis on seen data: 10 tagged overflows not counted, 1 real gap, 5 stale or wrong tags, 4 either way; 85 heavily weighted overflows untagged, mostly by reach |
| Stage | Development: diagnosis done, first fix stated |
| Next deliverable | The Doseley join PR (fix 1), with its map check and test; then the dead-end check (fix 2). Completion check: Ironbridge's upstream file lists SVT00785, and the build log lists any remaining dead-ended overflow near a spot |
| Milestone | Fix 1 opened by 22 December 2026 |
| Release route | A data correction in `data/raw/overflow_joins.csv`, like the settled positions; it reaches the site with the next build. Fallback: remove the row |

## Reproduce

```
DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch> python scripts/bathing_water_tags/fetch_live.py --out <live> --also avon-warleigh-weir
DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch> python scripts/bathing_water_tags/tags.py --live <live> --out <out> \
    --processed <main checkout>/data/processed --wales <main checkout>/data/raw/wales_bathing_waters.json
DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch> python scripts/bathing_water_tags/network_check.py --live <live> \
    --cases <out>/a_cases.csv --processed <main checkout>/data/processed --out <out>
```

The scratch root needs a copy of `data/raw` (with `wfd_lakes_cycle3.geojson`) and `data/processed/overflows.parquet`.
The three scripts only read the main checkout. `a_cases.csv` here adds the hand-assigned `group` column to the
script's output.
