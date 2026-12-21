# Location search: benchmark, a new search module and a prototype (21 December 2026)

The new module is `src/dipcast/site/placesearch.js`. How the site uses it is under "On the site" below.

## Result

On 258 queries written for this test, the live home page's search finds an accepted place first for 60%,
and the new module for 99%.

| | Live search | New module |
|---|---|---|
| Accepted place first | 60% | 99% |
| In the first three | 62% | 100% |
| Nothing shown when something should be | 37% | 0% |
| First, leaving out the 29 sentence-style queries | 68% | 99% |
| First, 997 names with one typing slip | 0% | 96% |
| Median time per query (Node, cloud machine) | 13 ms | 1.4 ms |

By kind of query (accepted place first):

| Kind | Queries | Live | New |
|---|---|---|---|
| Full name | 24 | 100% | 100% |
| Part of a name | 22 | 86% | 91% |
| Misspelt | 47 | 6% | 98% |
| Other name | 30 | 67% | 100% |
| Town | 45 | 82% | 100% |
| Postcode | 22 | 100% | 100% |
| River | 21 | 62% | 100% |
| Sentence ("lakes near Kendal") | 29 | 3% | 100% |
| Ambiguous | 12 | 92% | 100% |
| Should find nothing | 6 | 100% | 100% |

Run it with `node tests/search/evaluate.cjs` (add `--typos`, `--misses` or `--held`).

## How far to trust the figures

- **One author.** The same person (Claude) wrote the queries and the module, and no real visitor's search is
  in the set. SwimSignal does not record what people type, so there is no log to test against.
- **The held-out third is weak evidence.** A third of the queries, chosen by a hash of the words, was not read
  for misses while the module was first tuned. It scored 95% on the first run and 97% after fixes drawn from the
  other two thirds. Two later changes came from held-out misses ("Newquay" showed New Quay in Wales, and
  "Aviemore" found nothing until Scottish towns were added), so the 99% is not a clean held-out figure. The author knew every query when writing the alias list.
- **Town queries are lenient.** Any listed place within a set distance of the town counts.
- **The typing-slip test guided one change.** It scored 88% at first. 115 of the 117 misses had the slip in the
  first letter, so the module now looks further when nothing else matches. It then scored 96%.
- **One query was wrong and was changed.** "Hethersett" was listed as nonsense. It is a village near Norwich.
- **Time is not phone time.** A phone is likely to be several times slower than the test machine. Building the
  index took about 120 ms here.

## What the module does

- Ignores case, accents, apostrophes and joined or split words ("Derwentwater", "Wast water").
- Allows one slip in a word of four to seven letters and two in a longer one.
- Reads "lakes near Kendal", "swimming near NW1", "River Thames near Oxford", "Coniston boating" and
  "is Windermere clean today". These are fixed patterns, not a language model. Other sentences are matched as words.
- Offers towns, postcode districts and sectors, rivers and lakes with no listed place, and the official bathing
  waters that have no forecast. Each result says which it is.
- Returns "ask for a position" for "lakes near me" when the caller has not supplied one.
- Gives nearby places for a result, and keeps the last five picks in the browser.

**No level affects the order.** The module copies only names, kinds and positions from each place. A test gives the
same places different levels and notices and checks that the results do not change. The page that draws a result
must still show any official notice. The prototype does.

## Cost to the page

The module is 21 KB (8 KB compressed). It reads files the build already publishes. Compressed: places 232 KB,
rivers and lakes 222 KB, Scottish places 40 KB, postcodes 72 KB. The redesign already fetches places and postcodes when someone types.
It does not fetch the rivers and lakes file, so that would be new weight. It can be fetched after the first results,
or left out: the module works without any of these files.

## Limits

- **Northern Irish and Irish towns.** Ordnance Survey covers Great Britain only. Eight cities are added by hand,
  so other towns there find only places and waters named for them. Scottish towns come from a new file,
  `data/raw/places_scotland.json` (4,503 places, `scripts/make_places.py --scotland`). `places.json`, which the
  live site reads, is unchanged.
- **Northern Ireland postcodes** (BT) are not in the data.
- **Distances are straight lines**, not travel distance.
- **Aliases are few** (ten). Local names need someone who knows them.
- **A short word can be read as another.** "help" shows places whose names are one letter off. A result matched
  this way carries `match: 'spelling'`, and the prototype says "close spelling".

## Prototype

`node prototypes/location-search/build.cjs out.html` writes one self-contained page with keyboard control,
photos, recent picks, nearby places and today's level and notices read from the live site.

## On the site

The redesign's Home and Map searches call the new module **only when their own search finds nothing**
(`preview/app.js`, `widerHtml`). Searches that already worked give the same results as before. The module and the
extra files (rivers and lakes, Scottish places) are fetched at that moment, not on page load.

Measured this way on the 258 queries, an accepted place is first for 97% and something is shown for every query
that should have an answer. The module on its own scores 99%: the difference is where the old search returns a
weaker answer, so the new one is not asked. Run `node tests/search/evaluate.cjs`.

Not done: Plan a swim's search is unchanged. Recent picks are not kept, so the privacy notice needs no change.
