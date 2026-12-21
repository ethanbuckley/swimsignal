# Location search: benchmark, a new search module and a prototype (21 December 2026)

Nothing here changes the live site. `src/dipcast/site/placesearch.js` is not loaded by any page.

## Result

On 258 queries written for this test, the live home page's search finds an accepted place first for 60%,
and the new module for 98%.

| | Live search | New module |
|---|---|---|
| Accepted place first | 60% | 98% |
| In the first three | 62% | 100% |
| Nothing shown when something should be | 37% | 0% (one query) |
| First, leaving out the 29 sentence-style queries | 68% | 98% |
| First, 997 names with one typing slip | 0% | 96% |
| Median time per query (Node, cloud machine) | 13 ms | 1.2 ms |

By kind of query (accepted place first):

| Kind | Queries | Live | New |
|---|---|---|---|
| Full name | 24 | 100% | 100% |
| Part of a name | 22 | 86% | 91% |
| Misspelt | 47 | 6% | 98% |
| Other name | 30 | 67% | 100% |
| Town | 45 | 82% | 98% |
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
  other two thirds. One later fix came from a held-out miss ("Newquay" showed New Quay in Wales), so the 98%
  is not a clean held-out figure. The author knew every query when writing the alias list.
- **Town queries are lenient.** Any listed place within a set distance of the town counts.
- **The typing-slip test guided one change.** It scored 88% at first. 115 of the 117 misses had the slip in the
  first letter, so the module now looks further when nothing else matches. It then scored 96%.
- **One query was wrong and was changed.** "Hethersett" was listed as nonsense. It is a village near Norwich.
- **Time is not phone time.** A phone is likely to be several times slower than the test machine. Building the
  index took about 110 ms here.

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
rivers and lakes 222 KB, postcodes 72 KB. The redesign already fetches places and postcodes when someone types.
It does not fetch the rivers and lakes file, so that would be new weight. It can be fetched after the first results,
or left out: the module works without any of the three.

## Limits

- **Scottish, Northern Irish and Irish towns.** `places.json` holds England and Wales only. Fifteen cities are
  added by hand, so "Aviemore" still finds nothing. The fix is to add Scotland to `scripts/make_places.py`
  (OS Open Names covers Great Britain) and rebuild the file.
- **Northern Ireland postcodes** (BT) are not in the data.
- **Distances are straight lines**, not travel distance.
- **Aliases are few** (ten). Local names need someone who knows them.
- **A short word can be read as another.** "help" shows places whose names are one letter off. A result matched
  this way carries `match: 'spelling'`, and the prototype says "close spelling".

## Prototype

`node prototypes/location-search/build.cjs out.html` writes one self-contained page with keyboard control,
photos, recent picks, nearby places and today's level and notices read from the live site.

## Putting it on the site (for whoever owns `preview/app.js`)

The redesign has three searches. Each can call one engine:

1. **Home** (`resultsHtml`): replace `findSpots`, `findTowns`, `findWaters` and the order logic with
   `engine.search(q, {here})`, and draw by `type`.
2. **Map** (`nxMapOffers`): the same call. A `map` result moves the map to `lat`, `lon`.
3. **Plan** (`offersHtml`): filter to `forecast`, rivers and `place`. `planRivers` stays for "from a river".

Build the engine once, then again when a lazily fetched file arrives (about 110 ms each time here). Add
`placesearch.js` to the preview's script list and to the build's copied files. Keeping recent picks stores
something new in the browser, so the privacy notice needs a line before that part ships. The list of suggestions
is a new pattern against `docs/DESIGN.md`, which has results drawn under the field. The design owner decides.
