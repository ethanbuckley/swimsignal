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

## Run log

1. 15 December 2026: sections 1 to 5, before any image read. The cores file was made from the Lab's private cache
   (read only; its fingerprint was the same before and after).
