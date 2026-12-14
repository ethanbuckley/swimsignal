# A dated satellite reading on lake places: the rules (15 December 2026)

Ethan approved this on 14 December ("Yes, do both", relayed by the starting session). It is an observation, not a
forecast. AGENTS.md allows "an honest observation feature" without a forecast passing a superiority test. The
verdicts stay exactly as recorded: #964 is "too few to judge" (92 lake-days, gate 100) and #971's L4-sat does not
pass. This line claims no accuracy beyond the gap #964 measured, and nothing here changes those results.

Written before any build or page code. The rules below are fixed for the first version; a change after this is a
new version with its reason.

## What the line says

On a lake place's page, under the Conditions for today, when the lake's newest clear Landsat reading is at most 14
days old:

> **Satellite reading.** 7 °C at the lake surface on Sunday 23 November (Landsat). In October to April it has been
> checked against EA water samples on only 13 days, when it read about 0.6 °C colder. Not part of the estimate.
> Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey.

For an image taken May to September the middle sentence is: "In May to September it reads about 0.9 °C warmer than
EA water samples taken the same day, and within about 3 °C of them 9 times in 10."

- **The figures are #964's exactly** (`docs/LAKE-SATELLITE-TEMP-2026-12.md`, results table): summer +0.85 °C over 79
  lake-days, 9 in 10 within 3.1 °C shown; winter −0.59 °C over 13 lake-days, October to April 2020-23. The pooled
  +0.65 mixes the two seasons, so it is not used: a winter reading would be called warmer when the 13 winter days
  read colder. "About 0.9" is +0.85 to one place. "About 3" is 3.1 in whole degrees.
- **Whole degrees, the day named**, as #964's statement set out (section 4, "Satellite reading, Tuesday 9 December:
  7 °C at the surface"). The reading is the median of the clear water pixels at least 100 m from the outline,
  #964's rule unchanged: at least 10 such pixels and at least half the shrunk outline.
- **No depth claim.** The EA cache has no sampling depth, so the line does not say the samples were taken below the
  surface. It says the satellite reads the surface.
- **Credit.** USGS asks for "Landsat Collection 2 Level-2 image courtesy of the U.S. Geological Survey" (its
  Level-2 and data citation pages, checked for #964). The line carries it in those words.

## When there is no line

- **No reading from the last 14 days**, counted from the image date to the day the page is read. The page checks
  this again with its own date, so a page read days after a build shows nothing stale.
- **Missing imagery is not a reading.** A cloudy pass, no pass, a scene not yet in the catalogue: no line, and the
  page says nothing about why. It never says the lake is cold, warm or unknown because of a missing image.
- **Not a later day.** Today's Conditions only.
- **Never mixed in.** The Water row, the cold-water line, the picture to share, the text to copy, the swim journal,
  the estimate and the forecast all stay exactly as they are. The satellite figure is its own line.
- **The switch is off.** `DIPCAST_LAKE_SAT=1` turns it on. Unset, the build reads nothing and writes nothing new.

## Why 14 days

14 is the rule #964's statement already set (section 4) for a line. Kept, with two measurements made for this
statement on data already read (scratch only):

- **How fast a lake moves.** EA lake readings May to September 2013-26, pairs at the same lake: the median change is
  1.25 °C over 5 to 9 days, 1.73 °C over 12 to 16, 2.20 °C over 19 to 23 and 2.50 °C over 28 to 32 (9 in 10 within
  3.65, 4.50, 5.19 and 5.71 °C). At two weeks the lake has moved about as much as the reading's own spread against
  the samples (SD 1.74 °C, #964). Past three weeks it has moved further than that, and further than the estimate's
  own typical error (#971: RMSE about 1.6 °C).
- **How often a line would show.** Landsat Level-2 scenes reach the catalogue 2 to 67 days after the image (429
  scenes over England, 15 August to 14 December 2026, checked in #964): 26% within 5 days, 62% within 14, 87% within
  21. Replaying June to September 2022-26 at the 12 lake outlines with readings in the history, each reading delayed
  by a draw from those 429, a line would show on about **12% of days** with 14, 24% with 21, 40% with 30 and 60% with
  45. This is approximate: the history was read only in lake-seasons with EA samples.

So a swimmer sees it about one summer day in eight at a lake with a reading, and when they do, the reading is no
more than two weeks old. A longer limit shows it more often but more often far from today's water. If Ethan prefers
more often, the limit is one constant (`LAKE_SAT_MAX_AGE_DAYS`) and this paragraph is the trade.

## Which places

#964's mapping: a listed lake place (spots.csv and spots-osm.csv, kind lake) takes the WFD outline its pin is in,
else the nearest within 300 m. 25 of the 37 lake places map to 17 outlines. The other 12 can never show a line (the
Hampstead Heath ponds, the Serpentine, Henleaze Lake, Colwick, Cotswold Country Park, Carding Mill Valley, Blea Tarn,
Loughrigg Tarn, and the Buttermere and Ullswater, Pooley Bridge pins). On 14 December no place would show one: the
newest readings were from 16 to 23 November.

## Keeping it fresh: a build step

**The site build, not a Mac job.** The read needs no account, key or charge (Planetary Computer's anonymous token),
and #964 measured it: 94 requests and 1.6 MB from an empty cache for every listed lake over 30 days, in under a
minute. The build already runs every 30 minutes and keeps a state folder between runs. A Mac job would not run while
the Mac is off, and would add an upload step (the sea-temperature job's upload left the site without its file on 14
December).

- **Once a UK day.** The first build of the day with the switch on searches the catalogue for scenes taken in the
  last 45 days over the 17 outlines and reads each new scene and lake pair once. Later builds that day reuse the
  file. Every pair read is kept in `state/lake_sat/cache.json` for 60 days, so a scene is never read twice.
- **Size.** A cold start (no cache) reads up to 45 days: from #964's 30-day run, about 150 requests and 3 MB. A warm
  day reads only scenes new since the day before: inferred, 10 to 40 requests and under 1 MB.
- **Caps.** 600 requests and 60 MB a day, on a ledger per day in the state folder (query strings cut, so no token is
  kept). A cap, a 429 or any server error stops the read for that day; nothing is retried, and what was read is kept.
- **It cannot stop a build.** Any failure leaves the places without a line and puts one warning in the build's
  health.

## What Ethan does to switch it on

Add `DIPCAST_LAKE_SAT: ${{ vars.DIPCAST_LAKE_SAT }}` to the build step's env in `.github/workflows/site.yml` (Claude
cannot push workflow files), then set the repository variable `DIPCAST_LAKE_SAT` to `1`. Rollback: delete the
variable.

## Run log

1. 15 December 2026: this statement, before any code.
2. Built: `build_site.attach_lake_sat` and `lake_sat_read` (#964's reading code, unchanged), `model.js` `lakeSatSaid`,
   the line in `app.js` `condsHtml`. One real read into a scratch state folder, dated 15 December: 154 requests,
   2.0 MB, 8 seconds, 57 scenes, 89 scene and lake pairs; clear readings at 6 of the 17 outlines, the newest of 23
   November, so no place had a line. A second call the same day read nothing.
3. Placement changed after the rendered check: first a Conditions tile after Water, as section one said. At 375 px
   that half-width tile ran to 15 lines and left the Lake level tile beside it mostly empty, so the reading is a
   full-width line under the grid, as the Lake shore line is, and the wording became one sentence that starts with
   the figure. The credit is USGS's own words, in full. The rules and figures are unchanged.
