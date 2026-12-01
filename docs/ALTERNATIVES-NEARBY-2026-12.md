# Nowhere lower-risk nearby: how often, where, and a first fix (1 December 2026)

`docs/OPPORTUNITIES-2026-12.md`, item 10, first step. A count on issued forecasts, then one change to the place page.
No forecast, level or warning changes. Development analysis of data already published; nothing here is a test.

## What was counted

For each listed place, on each day's decision issue (the last issue at or before 08:00 UK time), when the place was at
moderate risk or higher: did the place's page have a lower-risk place to offer? "Lower" is the site's rule for "Lower
risk nearby": a level below this place's and below high, at a place not rated poor and with no official notice. Two
reaches:
- **Strict:** within 20 miles.
- **The page's own** (`preview/model.js`, `elsewhere`): within 20 miles, or the nearest 8 at any distance where fewer
  than 3 listed places lie within 20.

Data: the state release's `issued-2026-10/11/12.parquet` (sha256 `f0db12ee…`, `787fc957…`, `4e867ced…`, downloaded
1 Dec 2026 11:15 UTC) and the live `data/spots.json` of 1 Dec 11:03 for positions and areas. 31 decision issues, 1 Nov
to 1 Dec 2026; 141 places. Script `scripts/alternatives_count.py`, tests `tests/test_alternatives_count.py`, output
`docs/ALTERNATIVES-NEARBY-2026-12.json`.

## Result

| | Place-days |
|---|---:|
| Raised (moderate or higher) | 1,348 |
| No lower-risk place within 20 miles | 571 (42%) |
| No lower-risk place on the page (its own reach) | **325 (24%)** |
| Of those, one within 40 miles | 231 (71%) |

By area, on the page's own reach (raised place-days, then those with nothing lower to offer):

| Area | Places | Raised | Nothing lower | Share |
|---|---:|---:|---:|---:|
| South West | 17 | 297 | 169 | 57% |
| East of England | 9 | 124 | 39 | 31% |
| Yorkshire | 14 | 208 | 57 | 27% |
| North East | 4 | 35 | 8 | 23% |
| Severn and the Welsh borders | 8 | 131 | 18 | 14% |
| Lancashire | 3 | 65 | 8 | 12% |
| Thames Valley | 12 | 133 | 9 | 7% |
| Peak District and Sheffield | 8 | 17 | 8 | 47% |
| London | 5 | 9 | 9 | 100% |
| Cumbria and the Lake District, Midlands, Scotland, South and South East | 61 | 289 | 0 | 0% |

The places most often left with nothing: River Frome at Tellisford Weir (20 of 20 raised days), Warleigh Weir (19 of
27), Golitha Falls (19 of 20), Spitchwick (17 of 21), Farleigh Hungerford (16 of 31), Barton Farm (15 of 22), Wharfe at
Wilderness Carpark (15 of 31), Drogo Weir (14 of 24). The South West's clusters (the Bristol Avon and Frome around
Bath; the Dartmoor rivers) rise together in rain, so a neighbour is rarely lower when the place is raised.

A variant that also counts places with no monitored overflow upstream as alternatives (the page lists them apart, as
"No daily level ... not the same as low risk") brings the strict 42% to 26%. The page's rule is not changed.

Inferred, not measured: November 2026 was wet, so these shares are a winter's. Summer shares will be lower.

## What is built (this PR)

Where the place page's own reach holds nothing lower, it now names the nearest place that is, out to 40 miles (the
widest reach "Elsewhere" offers): "No listed place within 20 miles is at lower risk today. The nearest at lower risk is
River Wharfe, Bolton Abbey (Cavendish Pavilion), 21 miles west, at moderate risk." The place is a link to its page on
the same day. On the forecast of 1 Dec 2026, 53 of the 75 place-days with that line across the five days gain a name.

## What follows

- **Next deliverable: places to add in the South West and East of England**, by the rules in
  `docs/SPOT-ADDITIONS-2026-11.md` (a public body's or charity's page saying people swim there; positions from open
  data; the Open-Meteo rule that the busiest recent day plus the new places' cost stays under 8,500). The search
  should favour water whose rain falls apart from the clusters above, or with few overflows upstream: a lake, or a
  river in another catchment. First, recount the busiest recent day from the build ledger: builds have run 2 to 5
  times a day since 29 November, so the headroom has grown.
- Repeat this count after any additions, and at the end of February 2027 on the winter's issues.
- Owner: the product session. No outside contact, account or spending is needed for either step.
