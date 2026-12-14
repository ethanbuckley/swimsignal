# Winter E. coli samples at lakes and beaches: what the archive holds

Written 14 December 2026 for steps 6 and 9 of [the plan](AMBITION-APP-2026-12.md): lake places show no E. coli word
or figure from October to April, and beach pages have nothing forward-looking in any month. Before any winter test at
a lake or a beach, this counts what history holds. Nothing on the site changes.

**Rows were counted; no result was read.** `scripts/winter_samples/count.py` reads every column except `result`. The
values stay sealed, so a frozen model can later be scored on them once, as unseen.

## What was asked

`scripts/winter_samples/fetch.py`, 14 December 2026, 14:03 to 14:06 UTC: 48 requests, 0.8 MiB, no refusal, no retry,
against a cap of 150 requests and 200 MB set before the run. The ledger, with each page's SHA-256, is
`docs/winter-samples/ledger.jsonl`. The pages are kept privately (`swimsignal-private/winter-samples/raw/`).

- Determinand 2348 (E. coli, confirmed, membrane filtration), as the river reads asked.
- Point types FA (lakes, ponds and reservoirs), FL (freshwater bathing waters) and CA (coastal bathing waters).
- One query per winter: winter Y runs from 1 October of Y - 1 to 30 April of Y. Winters 2012 to 2027, where 2027 is
  the winter now running, to 14 December 2026.
- Kept, as RIVER-UNSEEN kept rivers: material matching the point type (lake water at FA and FL, sea water at CA);
  purposes MS, MP, MU, MN, PI and PN, so incident, reactive and follow-up samples are left out; October to April.

1,849 rows came back; 844 are kept. The counts are `docs/winter-samples/counts.json`.

## What it holds (established)

| Point type | Kept rows, winters 2012 to 2026 | This winter, 1 October to 3 December 2026 |
|---|---|---|
| Lakes (FA) | 126 rows at 35 points, all from winter 2022 on; no point has 10 | 10 rows at 4 Windermere points: Cunsey, Beech Hill Hotel, Brockhole, Low Wray Bay |
| Lake bathing waters (FL) | 8 rows, all at Frensham Great Pond in winter 2013 | 53 rows at 6 lake bathing waters, from 5 October to 2 December |
| Coastal bathing waters (CA) | 455 rows at 78 points; 11 points have 15 or more over all winters | 192 rows at 24 beaches, from 5 October to 3 December |

The six lake bathing waters sampled this winter are all listed places: the Serpentine, Windermere at Rayrigg Meadow,
Derwent Water at Crow Park, Frensham Great Pond, Colwick Country Park's West Lake and Keynes Country Park lake 32
(Cotswold Country Park and Beach). Five of them have 9 rows each and Frensham 8, about one a week since early October. Their purpose
is "planned investigation (local monitoring)", not the statutory bathing season's.

The 24 beaches this winter are mostly in the South West and Dorset (Exmouth, Lyme Regis, Plymouth Hoe east and west,
Fistral North, Summerleaze, Woolacombe, Salcombe North Sands, Swanage, Weymouth, Alum Chine, Branksome Chine, Shore
Road Sandbanks), with Scarborough, Flamborough, Newbiggin, Old Hunstanton, Humberston Fitties and Moreton. The point
with the most past winter rows is Tynemouth Cullercoats (76 rows, winters 2020 to 2022).

## What follows from the counts

- **History cannot test lake E. coli in winter** (established). No lake point holds 10 winter results in 2012 to 2026,
  and the listed lake places hold none. A lake winter test has to use this winter's samples.
- **This winter can** (inferred, depends on the EA continuing). If the six lakes keep about one sample a week to the
  end of April, they will hold about 180 results. The site logs lake-range-v1's figure at issue time on every build
  (`shadow_lake_range_v1`, `in_season` false in winter), and five of the six carry one (the live `spots.json` of
  14 December: all but Cotswold, which has no range). So the read can use what a build actually issued, the cleanest
  form of the test. Why the EA started is not known: the archive does not say.
  **Corrected 14 December 2026 (LAKE-WINTER statement):** the sentence above is wrong in one part. Five of the six
  lakes show a range, but `shadow_lake_range_v1` logs it only at lakes with a monitored overflow upstream
  (`forecast.py`), which is three: Windermere at Rayrigg Meadow, Derwent Water at Crow Park and Frensham. The
  Serpentine and Colwick show a range made from their own level, which no table logs. The original sentence is kept.
- **Beaches have a thin history and a new season of rows.** 455 past winter rows, 11 beaches with 15 or more. C1, the
  beach model that passed in summer, has month terms for May to September only, so it cannot be scored in winter as it
  stands. The question that fits is the one the rivers answered: does the rain in the last day or three put a beach's
  winter samples in order?
- **Rivers are not counted here.** The river fetch of 15 November 2026 holds 5,416 winter rows at the 59 river points
  in 2012 to 2023, which the winter word was tested on (`docs/RIVER-WINTER-READ-2026-11.md`).

## Next deliverables

| What | Owner | By |
|---|---|---|
| A statement for the lake winter read, pushed before any of this winter's lake result is read: lake-range-v1's issued range and its "higher or lower than usual" word, against the EA's samples at the five lakes with a logged range, from `shadow_lake_range_v1` | Research sessions | 21 Dec 2026 |
| A statement for a beach winter rain read: past winter rows at the beaches with 15 or more, one read, this winter's rows as the check after it | Research sessions | 31 Dec 2026 |
| A recount of this winter: `fetch.py <new dir> 2027 2027`, then `count.py`, to see whether the EA is still sampling | Research sessions | 15 Jan 2027 |
| The lake read, if the statement's minimum count is met | Research sessions | After 30 Apr 2027 |

Data: Environment Agency Water Quality Archive, Open Government Licence v3.0.
