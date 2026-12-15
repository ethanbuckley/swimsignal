# A rain word at beaches in winter: the statement

Written 14 December 2026 against main `70c83524`, and pushed **before any result in the winter beach rows is read or
joined to rain**. The rows were fetched by #960 and sit sealed in `swimsignal-private/winter-samples/raw/`; every count
below was made from the other columns. Project ID: BEACH-WINTER. Owner: the research sessions. It is step 9 of the
year-round plan (#961).

Nothing above the results line changes after a result is seen. A change is a dated amendment with both versions kept.

**Nothing on the site changes from this test, whatever the result.** No frozen file, issued prediction, active window
or switch is touched; the 2027 coastal shadows (`COASTAL-C1-SHADOW-2027.md`, `COASTAL-C1E-SHADOW-2027.md`) are not
changed by it. A pass leads to a build behind a switch that is off and to Ethan's decision.

## Why now

- From October to April an English beach page has past samples by rain (#764) and, where the build holds its rain
  square, today's rain. Nothing says whether today's rain is a lot for that beach, and nothing looks forward.
- C1, the beach model that passed on unseen seasons, cannot be used in winter: its month terms cover May to September
  only.
- Rain carries the order at beaches in summer: on Welsh and Northern Irish samples (ANYWATER-UK) C1 ordered a
  beach's own samples at 0.303 (0.245 to 0.338), and its rain added +0.122 (+0.092 to +0.162) over the same model
  without rain. And rain alone ordered winter days at river points with no overflow upstream (RAIN-WORD, passed 25
  November, now a word on 15 river places). No winter beach sample has been scored.
- The EA sampled some beaches in past winters, mostly for planned investigations, and these rows are unread.

## The question

**At English coastal bathing waters, does a word saying whether the rain in the last 48 hours was more or less than
usual for that beach put its winter samples in order?**

## What kind of evidence this is

Confirmation, on rows no model here has used. The word is made from rain alone, with cut-points from rain alone. No
winter result at these points is in the repository: the rows sit sealed in the private repository (#960), and the
England coast summaries hold May to September only (`typical_england_coast.v1.json`, checked 14 December). The
design leans on what rain did at rivers in winter (RAIN-WORD) and at Welsh and Northern Irish beaches in summer
(ANYWATER-UK). The limits are the size (10 beaches, 9 of them in the South West)
and that most rows come from planned investigations, which the EA starts for a reason. A beach sampled after a
complaint may be sampled on worse days than a swimmer would choose.

## The figure: the word

For a beach and a time, the rain in the 48 hours before is compared with that beach's own usual:

- **Less rain than usual** when the rain, to 0.1 mm, is under the beach's lower cut-point.
- **More rain than usual** when it is over the upper cut-point.
- **About usual** otherwise.

The cut-points are one third and two thirds of the 48-hour rain to 12:00 Europe/London at the beach's ERA5-Land cell
on October to April days from 1 February 2012 to 30 April 2026. This differs from RAIN-WORD, whose cut-points came
from days outside the scored winters: here the rows span every winter, and the cut-points use rain only, so no
result enters them. A beach whose cut-points are closer than 1.0 mm gets no word and is counted. Coded −1, 0 and 1.
They are frozen in `docs/beach-winter/cutpoints.json` (`beach_read.py cutpoints`, no result read), SHA-256
`97650a3a27ca0fac8303e01f24b54e4c0933f2cbfa1e9e5f50c05e87a8121f64`; all ten beaches have a word, lower cut-points 0.4 to
1.5 mm and upper 4.3 to 9.0 mm. The read remakes them and refuses if they differ.

The sample's rain is ERA5-Land at the beach's cell, the 48 hours before the sample time, as ANYWATER-UK and the river
winter reads had it. Cells and years are on disk, whole years 2012 to 2026, checked 14 December: nine cells in
`~/dipcast-scratch/coastal-c1-era5land` and Firestone Bay's in `~/dipcast-scratch/era5land`, cloned into one scratch
folder for the read. No request.

## Rows

From the sealed pages, a row is in when all of these hold. Each is decided without a result.

- Point type CA (coastal bathing water), material "SEA WATER".
- Purpose MS, MP, MU, MN, PI or PN.
- Sampled in October to April, winters 2012 to 2026 (1 October 2011 to 30 April 2026).
- **One row per point per day:** the earliest sample that day. Planned investigations often take several samples at
  one point on one day (Blackpool North at the Tower: 33 on 21 November 2016).
- At a point with **15 or more such days**. Ten points, fixed now:

| Point | Bathing water | Days | Winters |
|---|---|---|---|
| NE-43500297 | Tynemouth Cullercoats | 75 | 3 |
| SW-70510107 | Exmouth | 32 | 3 |
| SW-81814942 | Porthluney | 24 | 3 |
| SW-70114448 | Lyme Regis Front Beach | 24 | 1 |
| SW-81210345 | Firestone Bay | 23 | 1 |
| SW-81414820 | East Looe | 22 | 3 |
| SW-73015038 | Woolacombe Village | 18 | 2 |
| SW-82710102 | Summerleaze | 16 | 3 |
| SW-H1314870 | Seaton (Cornwall) | 15 | 3 |
| SW-82514993 | Fistral North | 15 | 1 |

264 point-days in all. Across every point, past winters hold 455 rows and 418 point-days at 78 points. A row with
under 90% of its 48 hours of rain is dropped and counted; none is expected, since the first row is 11 April 2012 and
the rain files start on 1 January 2012.

Counted from every column except the result (`beach_read.py counts` and the dates):

- By winter: 2012 4, 2013 6, 2014 55, 2017 1, 2020 23, 2021 23, 2022 29, 2024 118, 2025 5. The winter of 2024
  (October 2023 to April 2024) holds 118 of the 264 rows, at Lyme Regis, Firestone Bay, Fistral North and others.
- By purpose: planned investigation (local monitoring) 189, planned investigation (national) 52, statutory 23.
- By region: South West 189, North East 75 (all Cullercoats).
- Condition 2 needs 15 rows at a beach in beach-months with 3 or more rows. Seven beaches have that (203 rows).
  Fistral North (6), Summerleaze (12) and Seaton (13) do not, so condition 2 is scored on seven beaches and
  condition 1 on ten.

## Conditions, both needed for a pass

Fixed before the read. Seed 20261214. RAIN-WORD's conditions and bar:

1. **Raw order.** The mean, over beaches with 15 or more rows, of the within-beach Spearman correlation between the
   word and the measured log10 count. Pass: the 95% interval lies wholly above **0.15**.
2. **Order beyond the calendar.** The same, after taking off, from both the word and the log10 count, the beach's own
   mean for that calendar month (beach-months with fewer than 3 rows left out). Pass: the 95% interval lies wholly
   above **0.15**.

A beach is scored when its word and count each take more than one value. **The interval:** 2,000 resamples of whole
beaches drawn with replacement; a beach drawn twice counts as two. Month means are recomputed inside each resample.
This differs from the river reads, which resampled river-system winters: beaches belong to no river system, and
resampling winters would split a beach's rows below 15. The limit, stated now: beaches in the South West share
weather, which a resample of whole beaches does not reflect, so the interval may be too narrow. The read reports
each beach's own correlation and the result with Cullercoats (a quarter of the rows) left out.

**Not run** if fewer than 7 beaches can be scored on condition 1, fewer than 6 on condition 2, or fewer than 180
rows remain.

## Reported, deciding nothing

- Rain in 48 hours as a number, raw and month-removed, with intervals; the word less the number, as a paired
  difference.
- Level by word: the share over 500 and over 1,000 (the coastal lines) and the median count on "less", "about" and
  "more" days. These show whether the word could be misread as a level.
- By purpose (PI against the rest), by region, by month group, each beach's own correlation, Cullercoats left out.
- Every scored beach's share of days in each word, to show the thirds are near thirds.

## What each outcome leads to

| Outcome | What follows |
|---|---|
| Both pass | A PR: the word on English beach pages whose rain square the build holds, October to April, behind a switch that is off, with what it rests on. Cut-points for those beaches made the same way from their own cells. Ethan decides. Then the check below. |
| Condition 1 passes, 2 fails | The order is mostly the calendar. No word. The record says so by month. |
| Condition 1 fails | No winter rain word at beaches. The record gives each beach's correlation and the purposes. Next candidate, only if rain as a number passes both conditions: a word with other cut-points (halves), under its own statement. |
| Not run | Recorded as not run; this winter's rows are added after April 2027 under an amendment pushed first. |

A pass supports a word about rain at a beach. It does not support a level, a chance, a colour or "safe".

**The check, whatever the read says:** the same frozen word, scored once on this winter's rows (1 October 2026 to
30 April 2027) at beaches with 10 or more sample days, after the archive publishes April 2027. A beach not among the
ten gets cut-points made the same way, from rain only. This winter the EA had
sampled 24 beaches by 3 December (192 rows). Read by 30 June 2027 (owner: research sessions). The cut-point days end
before these rows begin, and none of their results has been read.

## Fixed now and not changed later

The ten beaches, the one-row-a-day rule, the word, its cut-point days, the rain window, the conditions, bar, seed and
interval, the not-run rule, a single read, and the outcomes.

The script, `scripts/beach_winter/beach_read.py`, and the cut-points come with this statement. Before it was
committed it was run on made-up rows only, to check the scoring code. The read refuses unless this file, the script
and the cut-points are committed and the build folders are scratch, remakes the cut-points and refuses if they differ,
and logs once in `docs/beach-winter/reads.jsonl`.

**Next deliverable:** the read, in its own PR once this one is merged, by 31 December 2026 (owner: research
sessions).

---

*Results go below this line.*

## Result, read once on 15 December 2026

Read at 00:05:53 UTC by `beach_read.py read` at commit `c8cdff73` (main, with this statement, the script and the
cut-points as #968 merged them), logged in [`docs/beach-winter/reads.jsonl`](beach-winter/reads.jsonl); the full
output is [`result.json`](beach-winter/result.json). Rows SHA-256 `68581075…`.

Before the read, from every column except the result: 264 rows at the ten beaches, as above, and the cut-points remade
from rain equal to the frozen file (`97650a3a…`). So no amendment was needed. No request was sent: the 150 rain files
were clones of files already on disk, byte for byte. The sealed pages and the rain files have the same fingerprints
before and after ([`shared_inputs_fingerprint.txt`](beach-winter/shared_inputs_fingerprint.txt)). No lake row's result
was read: the loader reads every column except the result, and results were read for the chosen rows' ids only.

All 264 rows were scored: every result parsed, every sample time placed, every rain window full, every beach with a word.

**Outcome: both pass.**

| Condition | Beaches | Result (95% interval) | Bar | Verdict |
|---|---|---|---|---|
| 1. Raw order | 10 | 0.401 (0.282 to 0.514) | above 0.15 | pass |
| 2. Order with each beach's month means taken off | 7 | 0.504 (0.304 to 0.655) | above 0.15 | pass |

Reported, deciding nothing:

- **Rain as a number** orders the days more strongly than the word: raw 0.481 (0.343 to 0.601), month removed 0.580
  (0.444 to 0.705). The word less the number, month removed: −0.077 (−0.145 to −0.025). Three words keep less of the
  order than the rain itself.
- **Level by word:**

  | Word | Days | Over 500 | Over 1,000 | Median E. coli per 100 ml |
  |---|---|---|---|---|
  | More rain than usual | 115 | 25.2% | 14.8% | 160 |
  | About usual | 87 | 3.4% | 2.3% | 18 |
  | Less rain than usual | 62 | 3.2% | 0% | 18 |

  "About" and "less" read alike; "more" stands apart.
- **The sampled days were wetter than a third each:** "more" on 115 of 264 days (44%), from 32% of a beach's days
  (Cullercoats) to 73% (Seaton, Cornwall). Planned investigations may follow rain (inferred, not shown).
- **Each beach's own correlation**, all ten above zero: Lyme Regis 0.620, Exmouth 0.615, Porthluney 0.592, Fistral
  North 0.535, East Looe 0.436, Summerleaze 0.393, Cullercoats 0.336, Seaton (Cornwall) 0.315, Firestone Bay 0.137,
  Woolacombe Village 0.029.
- **Cullercoats left out:** raw 0.408, month removed 0.541.
- **Purpose and region cannot be told apart here.** All 75 Cullercoats rows are national investigations or
  statutory samples (0.336); all 189 South West rows are local investigations (0.408 over nine beaches).
- **By month group:** October and November 0.456 (3 beaches with 15 or more rows); December to February 0.445 (1
  beach); March and April −0.159 (1 beach). The two later groups rest on one beach each.

### What this supports

Established, on these rows:

- The word put each beach's winter sample days in order, raw and with the beach's month means taken off. Both
  intervals lie wholly above 0.15, and every beach's own correlation is above zero.
- This is confirmation of the kind stated above: no model here had used these rows, the word and its cut-points come
  from rain alone, and the rows were read once.

Not shown:

- That it holds at beaches unlike these. Nine of the ten are in the South West, and most rows are investigations,
  which the EA starts for a reason. The interval resamples whole beaches and does not reflect weather the South West
  beaches share, so it may be too narrow (stated before the read).
- That it holds in March and April: that group rests on one beach, which went the other way.
- Anything about a level. "About" and "less" days read alike here, so the word is an order, not a scale.

A pass supports a word about rain at a beach. It does not support a level, a chance, a colour or "safe".

### What follows, as fixed above

**Built in the same PR as this read, switched off** (`DIPCAST_BEACH_WINTER_WORD`, unset = off). Code:
`src/dipcast/beach_winter_word.py`, `water_tiles.winter_word_tile`; design record in DESIGN, "Today's rain against
usual on an English beach's page, October to April" (15 December 2026).

- **What a swimmer would see**, from October to April on an English beach's page: the tile "Rain against usual", in
  the summer word's place after Rain, leading with "More rain than usual", "About the usual rain" or "Less rain than
  usual", then "In the 2 days to midday today, against October to April here." Screenshots at 375 px, the live
  Cullercoats page of 15 December with the tile added (the site itself has it off): [the face](beach-winter/word-december.jpg),
  [the sheet](beach-winter/word-december-sheet.jpg).
- **Its figure** is the Rain tile's own: the forecast service's rain in the 2 days to midday today at the beach's 0.1
  degree square (`rain_now`). No word when that figure came from a neighbouring square, when it is not today's, or
  away from coast and estuary waters. It sets no level, colour or alert, and nothing is logged.
- **Cut-points for every English beach page**, made the same way from their own squares:
  `data/processed/beach_winter_rain_usual.v1.json` (`df570489…`, frozen in the module), by
  `scripts/beach_winter/cuts_all.py` with the read's own `cutpoints` function. 192 squares cover the 426 beaches of
  the English directory, each with 3,061 October to April days; all have a word (lower 0.4 to 2.2 mm, upper 4.1 to
  11.8 mm). The ten squares the read froze come out identical. 32 squares of inland waters have no rain file and no
  cut-points; the word never shows there.
- **A known difference, measured on rain alone** ([`source_check.json`](beach-winter/source_check.json),
  `scripts/beach_winter/source_check.py`): the cut-points are ERA5-Land's and today's figure is the forecast service's.
  At the 27 inland squares whose winter forecast archive was already on disk (RIVER-WINTER-DAYS, lead 0, 2024 and
  2025), on 9,673 square-days the two gave the same word on 78.4% and opposite words on 0.3%. "More" came out alike
  (29.5% forecast, 29.1% ERA5-Land). The forecast service said "less" more often (44.6% against 37.3%), mostly on days
  ERA5-Land called about usual: light rain. Inland squares, not coastal: the coastal forecast archive on disk covers
  May to September only.

**Ethan decides on the switch.** Switching it on needs `DIPCAST_BEACH_WINTER_WORD: ${{ vars.DIPCAST_BEACH_WINTER_WORD }}`
in `.github/workflows/site.yml`'s build step and the repository variable set to `1`.

**The check, unchanged:** the same frozen word, scored once on this winter's rows (1 October 2026 to 30 April 2027)
at beaches with 10 or more sample days, after the archive publishes April 2027; read by 30 June 2027 (owner: research
sessions). It runs whether or not the word is switched on, and is monitoring if it is.
