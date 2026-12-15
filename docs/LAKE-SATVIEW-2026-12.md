# A lake from space on its place's page: the rules (15 December 2026)

Project ID **LAKE-SATVIEW**. Steps 4 and 11 of [the ambition plan](AMBITION-APP-2026-12.md), built as one feature,
behind `DIPCAST_LAKE_SATVIEW` (off). It is an observation feature. AGENTS.md allows "an honest observation feature"
without a forecast passing a superiority test. The one claim with a test behind it, "algae likely", is the frozen
candidate that passed on May to September 2018-19 ([LAKE-ALGAE-WEEKLY-2026-12](LAKE-ALGAE-WEEKLY-2026-12.md)),
applied unchanged. Nothing here changes that verdict, its threshold or its code.

Sections 1 to 5 were written on 15 December before any image or band was read for this feature. Only a
metadata search (2 requests, 3.5 MB, counts only) had run, to size the reads. A change after that is in the run log
with its reason.

## 1. What a swimmer sees

On a lake place's page, in today's Conditions, straight after the Landsat "Satellite reading." line of #980 (which
is unchanged):

- **All year: a picture.** The lake's newest clear Sentinel-2 true-colour image, cropped to the lake, with the caption
  "Satellite image, 9 December. Contains modified Copernicus Sentinel data 2026." Copernicus asks for that credit
  ("Contains modified Copernicus Sentinel data [Year]") on any product made from Sentinel data.
- **May to September, at the 23 places with a frozen core** (section 3): one line under the picture.
  - "From space this week: algae likely (image of 3 June)."
  - "From space this week: no call (image of 3 June). The water was not green enough to say algae is likely. That
    does not mean there is none."
  - "From space this week: no clear image."
- **"How we know"**, folded under it: what the picture is and is not; in season, the test in words, with its known
  weakness (19 of the 25 calls were at the Norfolk Broads; deep lakes, such as the Lake District's, were barely tested).
- **Outside May to September: no algae line**, because the call's biological meaning there is untested. The
  picture stays.
- **Never:** a toxin claim, "safe", "clean", "no algae", or a missing image read as anything. With no clear image in
  the window there is no picture and nothing is said about why.

## 2. The picture

- **Source: Earth Search, `sentinel-2-c1-l2a`** (Element 84's public catalogue of ESA's Level-2A, Collection 1; public
  bucket, no account). Not Planetary Computer's `sentinel-2-l2a`, which the brief named, for three reasons. The algae
  test ran on this collection, so in season the picture and the call can be the same image. Collection 1 carries the
  harmonised offsets the call's reflectance needs (`protocol.reflectance` refuses a band without them). And it reached
  the catalogue 3 to 8 hours after the pass on every scene checked over the Lake District, 16 November to 14 December
  2026. The reading code (`cog.py`, `net.Capped`, `stac.py`) is #377's and #550's, already used for this collection.
- **Which lakes:** #964's mapping, as #980 uses it. 25 of the 37 listed lake places map to 17 WFD outlines (Windermere
  is two, north and south basins). The other 12 never show a picture.
- **A scene is read** only if its footprint holds the whole outline and its tile is under 98% cloud.
- **Clear:** at least 9 in 10 of the 20 m scene-classification pixels inside the outline are in #377's clear classes
  (dark, vegetation, bare, water, unclassified), and at least 25 pixels (1 ha) are inside. Cloud, cloud shadow,
  cirrus, snow, saturated and no-data pixels are not clear.
- **The crop:** the outline's box plus 150 m, at least 2 km on each side about the lake's centre, in the scene's own
  UTM grid (north up within a degree or two). Read from the first overview of ESA's true-colour image (TCI) whose
  pixels put the long side at or under 640 px: Windermere's south basin at 20 m, a tarn at 10 m. Encoded as WebP,
  quality 70. A crop with more than 1% no-data is not used.
- **Newest wins.** Two clear images on one day: the one with more clear pixels.
- **At most 45 days old**, image date to the page's own day; the page checks again, so an old page shows none. 45 is
  #980's search window. Lake District winters are cloudy: a 14-day limit, like #980's, would leave most lakes with no
  picture from November to February (section 6 measures it). The date is in the caption, so an older picture is never
  read as today's.

## 3. The algae call

- **The candidate:** `lake_algae_weekly_candidate.py` and its parameter file, unchanged (SHA-256 `4cc55da4…` and
  `71eb8a01…`, held in the cores file and checked by a test). For day d: the latest usable scene of d - 6 to d whose
  reading is not marked low-signal; "algae likely" at NDCI 0.1203 or more.
- **The places:** the Research Lab's (exhibit 9, section 3). Of its 28 places, 23 had a passing core in the 2026
  season; the 5 without one (Ullswater at Glenridding and at Pooley Bridge, Buttermere, Semerwater, Elter Water) get no
  line. The masks are frozen in `data/research/lake_satview_cores.v1.json` from the Lab's own 2026 run
  (`lake_algae_weekly.season_geometry`), so the build needs no private cache. #377's masks at the lake bathing waters
  were made on 2020-26; the other 17 on the 2026 season alone.
- **The read**, the Lab's: every scene of the week on a tile with the place's core is checked for usable (SCL), then
  B4 and B5 are read newest usable first until the week has a reading.
- **"No call"** is said in the Lab's words. The Lab proposal (DESIGN.md, 14 December) suggested a positive-only line.
  Once "no clear image" is said on the page, saying nothing after a clear image would itself read as a negative, so the
  page says all three states, and the no-call sentence says it does not mean there is none.
- **Today only**, like everything else in Conditions: the week ends on the build's UK day, and the page shows it only
  on that day.

## 4. Where the read runs: the site build, once a UK day

The build, as #980's Landsat read does, not a Mac job. Reasons:

- Earth Search needs no account, key or token, and the reads are small (section 5).
- The build keeps its state folder between runs (the Actions cache), so a scene read once is never read again.
- A Mac job stops when the Mac is off, and adds an upload step that can fail on its own: the sea-temperature job's
  upload left the site without its file on 14 December.
- The pictures are new files in the site. The build writes the site, so no release asset or second copy is needed.

How: the first build of each UK day with the switch on searches the last 45 days over the outlines' boxes (and in
season the 23 points) in one search. For each lake it reads only scenes newer than its newest clear picture, newest
first, and stops at the first clear one, so a lake costs one or two scenes a day. Every scene read is kept in
`state/lake_satview/cache.json` for 60 days. Later builds that day reuse the day's file. Weekly would be cheaper
still, but a picture from a pass on Monday would wait until the next Sunday; once a day with a per-scene cache costs
a search a day plus the new scenes.

**It cannot stop a build.** Any failure leaves the places without the block and puts one warning in the build's health.

## 5. Size and caps

Measured by the metadata search (15 December, counts only): 45 days of scenes over the 17 outlines is 118 items on 6
tiles, 483 scene and lake pairs, 264 of them under 98% cloud (31 October to 15 December); 121 items and 381 pairs under
98% for 1 August to 14 September. One search is about 1.7 MB.

Estimates, to be replaced by measured figures in the run log:

| Read | Requests | Bytes |
|---|---|---|
| A warm winter day: one search, 5 to 10 new scene and lake pairs, one picture | 15 to 40 | 3 to 10 MB |
| A cold start in winter: every lake read newest first to its first clear scene | up to 400 | up to 80 MB |
| A warm summer day, adding the algae call's new scenes at 23 places | 50 to 150 | 10 to 40 MB |
| A cold start in summer (7 days at 23 places, then the pictures) | up to 1,200 | up to 200 MB |

**Caps: 2,000 requests and 250 MB a day**, on a ledger per day in the state folder. A cap, a 429 or any server
error stops the read for that day, keeps what was read, and retries nothing. The STAC API is paced at one request a
second; range reads from the public bucket are not (#377's amendment A1).

## 6. What Ethan does to switch it on

Add one line to the build step's env in `.github/workflows/site.yml`, under `DIPCAST_LIVE_STATUS`, indented 10 spaces:

```
          DIPCAST_LAKE_SATVIEW: ${{ vars.DIPCAST_LAKE_SATVIEW }}
```

Then set the repository variable `DIPCAST_LAKE_SATVIEW` to `1` (Settings, Secrets and variables, Actions, Variables).
Rollback: delete the variable. Section 7 says what to check after the first build.

## 7. After the first build with the switch on

1. Open the run's build health (`site/data/health.json`, key `lake_satview`). Expect `"on": true`, `"places"` about 25
   in winter, no `"error"` and no `"stopped"`. A cold start reads up to about 300 requests and 60 MB in winter
   (measured, run log 3).
2. Open a Lake District place, such as Windermere, Waterhead, and scroll to Conditions. You should see the picture,
   its date and the Copernicus line. If no lake has had a clear image in 45 days, nothing shows, and that is correct.
3. The mistake most likely: adding the line to the wrong step's `env`. It belongs to the step that runs
   `build_site.py`, beside `DIPCAST_LIVE_STATUS`. In another step the build never sees it and the health entry reads
   `"on": false`.

## Results (15 December 2026)

**What a swimmer sees, today.** With the switch on, 25 lake places on 17 outlines show a picture. The newest clear
images were from 13 November to 11 December (Rutland Water on 11 December, most Lake District lakes on 16 November).
No algae line in December. Screenshots, from real imagery: [winter, Windermere, Waterhead, 375 px](lake-satview/winter-windermere-375.png)
and [1,440 px](lake-satview/winter-windermere-1440.png); [summer, Rydal Water, 375 px](lake-satview/summer-rydal-375.png)
and [1,440 px](lake-satview/summer-rydal-1440.png). The summer shots use the real read of 19 July 2026 (picture and
"algae likely", both from the image of 19 July). The rest of those two pages is 15 December's forecast with every date
moved back 149 days, so their levels, rain and water figures are December's, not July's.

**The algae call reproduces the Lab.** The live code, run for 19 July and 20 September 2026 at the 23 places, gave
the same week's image and the same call as the Lab's `space.json` at all 46 place-weeks. On 19 July two places were
"algae likely" (Frensham Great Pond and Rydal Water); on 20 September none.

**How often a clear image exists** (every scene over the 17 outlines, the cloud mask only, `lake_satview.py coverage`):

| | December 2025 to January 2026 | June to July 2026 |
|---|---|---|
| Scene and lake pairs | 614 (275 at 98% cloud or more, not read) | 676 (71 not read) |
| Clear | 62 (10%) | 148 (22%) |
| Clear dates per lake in the two months | median 2 (0 to 7) | median 6 (2 to 10) |
| Days with a clear image in the last 14 days | median 52% of days (0% to 85%) | median 79% (38% to 91%) |
| In the last 30 days | median 100% (0% to 100%) | median 100% (74% to 100%) |

One lake, Loweswater, had no clear image in December and January. The brightness check (amendment 1) is not in these
counts: in the 15 December read it turned down 3 of the 21 scene and lake pairs the cloud mask passed (and 1 more failed the no-data rule). So the true figures are a
little lower. On 15 December every one of the 17 lakes had a picture within 45 days and only Rutland Water within 14.

**Requests** (measured, ledgers in the scratch folder):

| Read | Requests | Bytes | Time |
|---|---|---|---|
| Metadata search, sizing | 2 | 3.5 MB | |
| Cold start, 15 December (first try, before amendment 1) | 255 | 50.6 MB | 90 s |
| Cold start, 15 December (as built) | 287 | 57.5 MB | not timed |
| Cold start, 20 September 2026, pictures and algae | 897 | 76.6 MB | 6 min for both, one after the other |
| Cold start, 19 July 2026, pictures and algae | 620 | 165 MB | |
| Coverage, December and January | 562 | 14.3 MB | |
| Coverage, June and July | 1,020 | 17.8 MB | |
| Debugging Brothers Water | 8 | 0.5 MB | |

Every run stayed inside its caps, with no 429 and no server error. A warm day was not measured, because each day's
first read here was a cold start. Inferred from the counts: a winter day reads one search and the scenes newer than
each lake's newest picture, about 10 to 40 requests.

**Page weight.** Each picture is a WebP of 7 to 45 KB (17 pictures, 292 KB in all, after amendment 1's brightening). `spots-lite.json` grows by about
2.8 KB uncompressed with the switch on. The picture's file is asked for only when it comes within 300 px of the screen
(run log 4). Phone Lighthouse on Windermere, Waterhead, served behind a proxy that adds 40 ms a response and gzips text
as the live CDN does, five runs each, median simulated LCP: main 5,016 ms, this branch with the switch off 5,023 ms,
with it on 5,016 ms. CLS 0 on all three. The picture was not fetched with the page in any phone run. It sits 1,898 px
down a 375 by 812 screen.

**What is not tested.**
- How a swimmer reads the picture. Nobody outside this session has seen it.
- The algae call's accuracy in 2026 or at the Lake District's deep lakes. The 2018-19 test barely covered them (5 high
  weeks), and 19 of its 25 calls were at the Norfolk Broads, which have no listed place.
- A build on the runner with the switch on: the cache in the Actions state, the run time inside the build, and the
  pictures reaching the published site.
- Safari, an iPhone by eye, and a screen reader on the picture and its fold.
- Ice: a frozen lake would look bright and get no picture. No icy scene was seen.
- Thin cloud over a lake that passes both checks. Coniston's 19 November picture has a few wisps over the water.

## Run log

1. 15 December 2026: sections 1 to 5, before any image read. The cores file was made from the Lab's private cache
   (read only; its fingerprint was the same before and after).
2. **Amendment 1, after the first pictures.** The first cold read (255 requests, 50.6 MB) gave all 17 lakes a picture,
   but Brothers Water's of 29 November was fog: the cloud mask called the fog over the lake water (439 pixels) and
   dark ground, and the true-colour picture was white (the median of each pixel's brightest colour over the lake was
   254 of 255). A small lake under passing cloud read 90. Clear lakes read 1 to 41. Two changes, both in
   `lake_satview.py`, before anything was built on the read:
   - **A picture is used only if the lake itself looks dark**: the median, over the pixels inside the outline, of each
     pixel's brightest colour must be 60 or less. Fog, cloud and ice over the water fail it. That only removes
     pictures; it never adds one.
   - **Brightened by one factor for all three colours**, so that the crop's 98th percentile reaches 220, at most 3
     times and never darker. Winter images under a low sun were near black. One factor keeps ESA's hue. The
     picture is a picture, not a measurement, and the page says so.
   The second cold read (287 requests, 57.5 MB) gave Brothers Water its 16 November picture.
3. Reads for 19 July and 20 September 2026 (the algae check above), and the two coverage periods.
4. **The picture's request, after the Lighthouse runs.** With `loading="lazy"` alone, Chrome fetched the picture with
   the page (it allows images up to about 1,250 px away), and an uncompressed local server showed 150 ms more
   simulated LCP. The page now sets the picture's address only when it comes within 300 px of the screen
   (`app.js`, `mountSatview`). The measured +150 ms itself came from 2.8 KB more of uncompressed `spots-lite.json`
   (with the switch off the branch measured the same as main). Behind a gzip proxy, as the live site serves, there is
   no difference (results above).
5. **Amendment 2, 15 December 2026, Ethan's wording.** The weekly line ("From space this week: algae likely / no call /
   no clear image") is no longer shown. It says something about this week at this lake, and ProjectGalileo's Exp 6
   (PR #9, development data) found image models that tell lakes apart (lake-level skill +0.48 to +0.61) but none that
   beats a lake's own usual level from one season to another. So the page now says only a lake-level fact, in
   Ethan's words: "This lake often appears green in satellite imagery. This can be associated with algae, but
   satellite images cannot confirm harmful blooms or toxin levels." followed by "Latest clear satellite image:
   9 December." Three kinds of algae evidence are kept apart:

   | Evidence | Display | State |
   |---|---|---|
   | Past satellite images | "This lake often appears green in satellite imagery." | On, at the places below |
   | A recent change at one lake | "Greener than usual for this lake" | Off, no code, until a within-lake signal is validated |
   | Official confirmed report | Confirmed blue-green algae, with date and source | Northern Ireland's NIEA line, unchanged |

   - **Which lakes.** `data/research/lake_often_green.v1.json` (`lake_satview.py freeze-often`), counted from the
     Research Lab's 2026 season (`prototypes/research-lab/algae-weather/space.json`, the frozen candidate, unchanged).
     A place qualifies when at least 6 of its May to September weeks had a clear image and at least a third of those
     images were "algae likely". One place does: **Frensham Great Pond, 7 of 11 clear weeks**. The next highest are
     1 in 8 to 1 in 12 (Crummock Water and Hatchmere 1 of 8, Rydal Water 1 of 10, Derwent Water at Calfclose Bay 1 of
     11, Bassenthwaite Lake 1 of 12); the other 17 places with a core had none. The rule was set after seeing these
     counts, but any share above 12.5% and up to 63%, with any minimum up to 11 clear weeks, gives the same single
     lake, so the result does not hang on the choice.
   - **The line is shown all year**, since it describes the lake over a season and not the day. "How we know" says
     the season, the counts, the rule, that it is not about this week, and what it cannot detect.
   - **The latest clear date** is the newer of the picture's date (at most 45 days old) and, for these places, the
     newest scene of the last 45 days whose core passed #377's usable rule. Frensham has no WFD outline, so no
     picture; the build now checks its core's scenes all year (scene classification only, newest first, stopping at
     the first usable one, cached, inside the existing caps). With no date, or one over 45 days old, the date
     sentence is left out. A read that stopped early is not evidence that no clear image exists, so the page never says
     "no clear image".
   - **Missing imagery never changes anything else.** The line is not part of any level, verdict or rating. No date,
     no picture or a failed read only leave text out.
   - **Not changed:** the picture and its caption, the frozen candidate and its threshold, the weekly read (still
     made and cached in season, for research), the Research Lab's exhibit 9, and Northern Ireland's confirmed algae
     line (`northern_ireland.py`).
   - **Weak point.** The fact rests on one season of NDCI calls, and the 2018-19 test's calls were mostly at the
     Norfolk Broads. Galileo's Exp 6 found NDCI alone separates lakes only weakly (lake-level skill +0.07, against
     +0.48 or more for the multi-index image models, which are not on the site). A second season (2027) or the
     multi-index model would put the list on firmer ground.
