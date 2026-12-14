# A beach rain word for today, in season: built, switched off

Written 14 December 2026. Step 8 of [the year-round plan](AMBITION-APP-2026-12.md). The wording record that
[the C1F statement](COASTAL-C1F-STATEMENT-2026-12.md) said a stage B pass leads to: "A wording record for a today-only
order word on English beach pages, for Ethan's decision, switch off until he decides."

Nothing a swimmer sees changes until Ethan switches it on. It changes no verdict, frozen file, window or issued
prediction.

## What it would show

From May to September, on an English beach's page, a tile "Rain against usual" leading with one of three words:

- **More rain than usual**
- **About the usual rain**
- **Less rain than usual**

with a line naming the gauge, how far away it is, and "in the 3 days to 6am today, against May to September here."
Its sheet gives the two totals (24 and 72 hours to 06:00 today) and how the word is made, then this note:

> Rain at one gauge, not a test of the water. In the samples taken here and at 341 other English beaches from May to
> September since 2012, 3.4 in 100 on days this word would have said more rain than usual were over 500 E. coli per
> 100 ml, against 1.2 on usual days and 0.6 on drier ones. No word on a day means the gauge's readings were not full,
> not that it was dry.

It goes at midnight in the reader's browser. A screenshot at 375 px, rendered with the switch on and a June clock
(the site itself has it off), with made-up readings at the gauges: [word-june.png](beach-gauges/word-june.png). The other tiles carry the December data the page was built from.

No level, no colour, no chance. "Safe" and "clean" are not used. No word is shown where the gauge's readings do not
cover both windows to 06:00, and nothing is said in its place: the gauge tile beside it already says when a gauge has no
reading.

## What it rests on

**C1G, stage B, scored once on 8 December 2026: supported** ([statement and result](COASTAL-C1F-STATEMENT-2026-12.md)).
C1's form (the beach's own record, month, last sample) with rain at the nearest EA gauge within 10 km in the 24 and 72
hours to 06:00 on the sample's day, fitted on 2022 to 2026, frozen (`c1f_gauge_frozen.v1.json`, `644f4b02`), scored on
45,636 samples of 2012 to 2021 at 337 beaches it never saw: Brier C1G minus C0 −0.00043 (−0.00091 to −0.00012), 9 of
10 seasons below zero. That is a frozen-model backtest on held-out years.

The word is C1G's rain part and nothing else: s = 0.3339 × log1p(rain 24 h) + 0.3433 × log1p(rain 72 h), the frozen
over-500 weights. It is compared with s on every covered May to September day 2012 to 2026 at the same gauge (the
qualified archive the test fetched): over the upper third "more", under the lower third "less", else "about". The
same three-way rule as the river rain word (`src/dipcast/rain_usual.py`). No E. coli result was read to set a
cut-point. File: `data/processed/beach_rain_word.v1.json` (`scripts/coastal_c1/rain_word.py cuts`), 342 beaches, 109
gauges, frozen by its SHA-256 in `src/dipcast/beach_rain_word.py`.

## Development check: does cutting it into three words keep the order?

Every row here was read before: C1G's fit rows (2022 to 2026) and its scored rows (2012 to 2021). So this is
development evidence. It decides nothing and is not a second read of C1G. `rain_word.py check`,
`docs/coastal-c1f/rain_word_check.json`.

| Word | Samples | Over 500 | Share |
|---|---|---|---|
| More rain than usual | 22,436 | 755 | 3.37% |
| About the usual rain | 26,178 | 304 | 1.16% |
| Less rain than usual | 19,474 | 122 | 0.63% |

68,088 samples at 342 beaches. The order holds in both halves: 2012 to 2021, 3.59%, 1.18%, 0.55%; 2022 to 2026,
2.95%, 1.14%, 0.75%. Within beach, "more" against the other two, a Mantel-Haenszel difference: +2.4 percentage points
(+2.1 to +2.8, 500 beach bootstraps).

What this supports: on past days, samples after "more rain than usual" at a beach's gauge were over 500 about three
times as often as after "about the usual". What it does not support: a chance for today, a level, or any claim about
a day C1G did not cover.

## Not stretched past the test

| The test covered | The word keeps to |
|---|---|
| May to September (C1G's months) | May to September; no word in winter. Winter beaches are step 9, with its own statement by 31 Dec |
| Rain to 06:00 on the sample's day | Today only, from 06:00; no word for tomorrow or later |
| The nearest gauge within 10 km in C1G's table | That gauge, even where the page's nearest gauge is another |
| Qualified archive readings | Live telemetry: the gap is what the delay log measures (below) |
| 90% of hours covered | 90% of 15-minute slots covered in both windows, and a reading at or after 06:00 |

## Limits

- The live readings are not the qualified ones the test used. The gauge feed delay log (#877, table
  `log_gauge_feed_delay_v1`) measures how late they are at 06:00; its read is due by 11 January 2027.
- A gauge is a point; 30% of C1G's rows had no covered window, so some beaches will often have no word.
- The word's three-way cut was not part of the frozen test. The check above is on seen rows.
- C1's skill over the base rate was 2.9% on unseen seasons, so no chance is shown, as the statement said.
- The word needs 72 hours of live readings at 90% cover. The gauge cache fills back 27 hours when it is cold (#978),
  then adds each build's readings, so after a lost cache the word comes back on the third day of builds. Until then
  there is no word, which the note says is not dry weather.
- To hold 72 hours to 06:00 as late as 23:59, the gauge cache now keeps 96 hours, not 80. The gauge tile's "no reading
  in the last N days" becomes 4 days. Every C1G gauge is already one of the page's nearest two, so the word adds no
  request.

## What waits on Ethan

1. **The wording.** The three words above, or one of:
   - "More rain than usual here since yesterday morning" (the plan's draft; but the 72-hour window reaches three days
     back, so "since yesterday morning" undersays it);
   - "Wetter than usual for the sea here" (shorter, but reads as a claim about the water);
   - the river rain word's own form, "More rain than usual here in the last 3 days" (`levels.js`).
2. **Where it goes**: its own tile after Rain (built), or as the gauge tile's first line.
3. **Switching on**, after the delay read (by 11 Jan 2027) and before 1 May 2027: a repository variable
   `DIPCAST_BEACH_RAIN_WORD` = 1, and this line in `site.yml`'s build step `env`, which a session cannot push
   (the token lacks the workflow scope):

   ```
   DIPCAST_BEACH_RAIN_WORD: ${{ vars.DIPCAST_BEACH_RAIN_WORD }}
   ```

With the switch off, `beach_rain_word.today()` returns nothing and no page, file or request changes.

## Next

- 11 Jan 2027: read the delay log (research sessions, already owned).
- By 1 Mar 2027: the C1G shadow protocol for 1 May 2027, which the statement names. Owner: research sessions.
- Ethan's wording decision; then the switch.
