# Thames stream warnings at the listed Thames spots (November 2026)

The Environment Agency's River Thames stream warnings, by lock reach, are now a dated reading at the 11 listed Thames
spots. The line sits beside the river state on the classic page and the redesign. It is never part of the sewage level,
sets no colour and changes no forecast. Each build's reading of all 45 reaches goes into a log in the state database, so
that after 60 days we can see how often a warning is up on a day the sewage level is low.

From `docs/NEXT-RESEARCH-SHORTLIST-2026-11.md` (rank 4, option C) and `docs/OPPORTUNITIES-2026-12.md` section 7. Code:
`src/dipcast/thames_stream.py`, `build_site.attach_thames_stream`, `experience.js` (`thamesStream`,
`thamesStreamLine`). Tests: `tests/test_thames_stream.py`, `tests/site_thames_stream.test.cjs`.

## Source and licence

- **Feed:** `https://www.gov.uk/api/content/guidance/river-thames-current-river-conditions`, GOV.UK's content API for
  the page `https://www.gov.uk/guidance/river-thames-current-river-conditions`. JSON. The body is HTML with three tables
  (Lechlade to Oxford, Oxford to Henley, Henley to Teddington): 45 rows, each a reach named by its locks and the
  Agency's words for it. 44 reaches are on the Thames; "Upstream of Blakes Lock" is on the Kennet.
- **Its own time:** `public_updated_at` (29 November 2026: `2026-11-29T10:32:50+00:00`). The page says: "We update our
  information about the river conditions and strong stream warnings once a day by 11am." The heading also carries a
  date ("Current river conditions: updated 29 November 2026"); it is logged, not used.
- **Licence, confirmed 29 November 2026 on the page itself:** published by the Environment Agency ("From: Environment
  Agency"); the GOV.UK footer reads "All content is available under the Open Government Licence v3.0, except where
  otherwise stated". The body states no other licence or copyright. Open Government Licence v3.0, attribution to the
  Environment Agency. The page line names the Agency and links its page.
- **No archive.** The page holds only today's board. Its change history (1,472 entries from February 2020) has only
  notes such as "No stream warning changes" or "Changes to following reaches - Rushey and Shifford", not the states.

## Requests

- **In the build:** one GET a build, 20 s timeout, the project User-Agent (`config.USER_AGENT`), no retry. About 270 KB
  (the body is 13 KB; the rest is the change history). A failure leaves the reading unavailable and never stops a build.
  No Open-Meteo call.
- **During development, 29 November 2026, five requests at least 2 s apart, project User-Agent:**
  1. the feed (200, 270,125 bytes);
  2. the rendered page, to read the licence footer and publisher (200);
  3. Wikidata's query service for the Thames locks' positions (200, no rows: the query matched nothing);
  4. OpenStreetMap's Overpass API for every lock in the Thames's box (200, 235 elements; all 45 locks found);
  5. the feed again, through `build_site.attach_thames_stream`, into a scratch state database
     (`/private/tmp/claude-501/thames-scratch/state`): 45 reaches, 11 spots placed, 45 rows logged.

## How a spot is placed in a reach

By position along the river, not by name.

- **The line:** `data/raw/thames_line.json`, the Thames's main line from Cricklade to Richmond, 231.3 km, from OS Open
  Rivers (OGL v3.0), simplified to 10 m (1,639 points, 27 KB). Made by `scripts/make_thames_reaches.py`: OS Open
  Rivers' links in the box, ends under 300 m apart joined (the network has gaps), then the shortest path with links
  named "River Thames" at a twentieth of their length.
- **The locks:** `data/raw/thames_locks.csv`, the 45 locks the page names, in its order, each the mean of its
  OpenStreetMap elements' centres (positions © OpenStreetMap contributors, ODbL 1.0). Blake's Lock is marked as the
  Kennet's and left out. Each Thames lock is put on the line; they come out in the page's order (the build refuses the
  table if not), 23 to 170 m off the line.
- **A spot** (river "River Thames", not a lake) is put on the line too. It is in the reach that ends at the first lock
  below it. Three exceptions:
  - **Beside a lock** it gets both reaches, the one ending there and the one starting there, where the spot and the
    lock are closer along the line than their two distances off it plus 100 m. A lock sits on a cut, and a spot by a
    weir can be in either reach; how far a point is off the line bounds how far out its place along it can be. The 100 m
    covers the 10 m simplification and the lock's own length.
  - **More than 400 m off the line**, or more than 3 km above St John's Lock (the head of navigation), or below
    Teddington Lock (the tideway, which this page does not cover): no reach, and nothing on the page.
- **Logged every build** (`thames_stream: <id> is in <reach>` in the build log, and `health.thames_stream.mapped` and
  `unmapped`).

### The 11 spots, 29 November 2026

Distances along the line from Cricklade.

| Spot | Along the line | Off the line | Reach |
|---|---|---|---|
| `thames-lechlade` River Thames, Lechlade | 17.9 km | 12 m | Upstream of St John's Lock |
| `thames-buscot-weir` River Thames, Buscot Weir | 21.1 km | 262 m | Buscot Lock to Grafton Lock (569 m below the lock, more than the 399 m that would make it "beside" it) |
| `bw-ukj1402-11946` Wolvercote Mill Stream | 63.3 km | 294 m | Kings Lock to Godstow Lock, and Godstow Lock to Osney Lock (265 m above Godstow Lock, within 428 m) |
| `thames-port-meadow` River Thames, Port Meadow, Oxford | 64.5 km | 83 m | Godstow Lock to Osney Lock |
| `osm-thames-long-bridges` River Thames, Long Bridges, Oxford | 70.0 km | 82 m | Osney Lock to Iffley Lock |
| `thames-clifton-hampden` River Thames, Clifton Hampden | 92.3 km | 41 m | Clifton Lock to Days Lock |
| `bw-ukj1403-11947` Wallingford Beach | 105.0 km | 18 m | Benson Lock to Cleeve Lock |
| `bw-ukj1102-11941` Pangbourne Meadow | 121.6 km | 23 m | Whitchurch Lock to Mapledurham Lock (308 m below the lock, more than 183 m) |
| `thames-henley` River Thames, Henley-on-Thames | 147.2 km | 14 m | Marsh Lock to Hambleden Lock |
| `thames-hurley` River Thames, Hurley | 156.5 km | 327 m | Hambleden Lock to Hurley Lock, and Hurley Lock to Temple Lock (318 m above Hurley Lock, within 597 m) |
| `bw-uki2203-11942` Ham and Kingston | 225.5 km | 39 m | Molesey Lock to Teddington Lock |

All 11 listed Thames spots are placed; none is left out. Wolvercote Mill Stream is a backwater, not the navigation;
it gets the two reaches either side of Godstow Lock because it runs beside them. Not checked on the ground: which side
of the weir the Buscot and Hurley spots' points are.

## What the line says

The Agency's words are given as it writes them. Only "No stream warnings" is read as none; any other words, including
ones never seen before, are a warning.

- **Warning:** "Thames stream warning (Environment Agency), Buscot Lock to Grafton Lock: “Yellow caution: stream
  increasing”. Updated Sun 29 Nov, 10:32. A separate hazard, not part of the pollution level. Every reach is on the
  Environment Agency's River Thames conditions." (the last words linked to the page)
- **None:** "Thames stream warnings (Environment Agency), Buscot Lock to Grafton Lock: “No stream warnings”. Updated
  Sun 29 Nov, 10:32. Not part of the pollution level. Every reach is on the Environment Agency's River Thames
  conditions."
- **Unavailable:** "Thames stream warnings (Environment Agency), Buscot Lock to Grafton Lock: reading unavailable." then
  one of "The last update, Fri 27 Nov, 10:58, is too old to use.", "The Agency's page could not be read for this
  forecast." or "The Agency's page did not list this reach in this update.", then "This does not mean there is no
  warning: check the Environment Agency's River Thames conditions or the boards at the lock."
- **Beside a lock:** "Thames stream warnings (Environment Agency), either side of Hurley Lock: Hambleden Lock to Hurley
  Lock, “No stream warnings”; Hurley Lock to Temple Lock, “No stream warnings”. Updated ..."

Where it appears:

- **Classic page:** under the River level cell in the conditions, in its small muted type, in all three states (also
  under "No gauge here"). A warning also joins the answer's hazard line (`flowLine`), in ink with its lead in bold,
  beside "River high" and flood alerts, which ends "A separate hazard, not part of the pollution level."
- **Redesign:** a row in "The place", after River level, labelled "Stream warnings" ("Stream warning" when one is up).
- No colour, no level, no change to the five days, alerts, Plan, Compare or any count.

## Stale rule

A reading is unavailable once the page's own time is over **30 hours** old, checked by the build and again by the page
when it is read. Derived as the forecast's 8 hours was (builds a median 4.6 h apart, none over 7.71 h): from the page's
change history, its 703 updates from 1 January 2025 to 29 November 2026 were a median 24.0 h apart; 690 gaps were 29.9
h or less, and the other 13 were 45.4 to 51.3 h, a day with no update. 86% of updates came between 08:00 and 11:00
UTC. So 30 h is the longest normal gap; a missed day reads as unavailable from mid-afternoon the next day. The margin
over 29.9 h is small: a late update after a 30 h gap shows unavailable for a few minutes.

## The log

Table `obs_thames_stream_v1` in the state database (`config.DUCKDB_PATH`, `DIPCAST_STATE`), written as the other
shadow and observation logs are (`forecast_log.append_rows`). The workflow caches `state/` between runs and uploads
`state/dipcast.duckdb` to the `state` release.

- One row a reach a build: `fetched_at`, `issue_day` (London), `feed_updated_at` (the page's own time),
  `heading_date`, `state` (`ok` or `stale`), `reach`, `section`, `status` (the Agency's words), `warning`, `spot_ids`
  (the listed spots in that reach, comma-separated), `error`, `version`.
- A failed read is one row with `state` `failed`, no reach, and the error.
- Only ever added to. About 45 rows a build.
- **The question it answers, after 60 days (from the first build with this change):** on how many days was a warning up
  at a listed spot's reach while that spot's sewage level was low? Join `spot_ids` to the spot's `forecast_points` rows
  for the same issue day. The opportunity's test: if no warning is up on a low-sewage day in 60 days of winter, the
  line is not worth its space. The shortlist's other test: whether the board ever differs from the gauge label the page
  already shows.

## Switch

`DIPCAST_THAMES_STREAM`, read in `config.THAMES_STREAM`. **On by default in code.** The site workflow does not pass it,
so the build reads it as unset and runs the step with no workflow change. Turning it off in the workflow needs a line
in `site.yml` passing the repository variable; `.github/workflows` was not changed here.

## Limits

- **On the redesign, a warning is in "The place", not the answer.** The redesign shows flood alerts the same way; the
  classic page puts both in the answer. A stronger place on the redesign is Ethan's call.
- **Spots near weirs.** Buscot and Hurley are weir spots; Wolvercote Mill Stream is a backwater. The rule gives two
  reaches where position cannot tell; it was not checked on the ground.
- **Lock positions are OpenStreetMap's** (ODbL); they place spots and are not shown.
- **One request, no retry.** A failed read says unavailable until the next build.
- **Pages rebuilt without a refresh** carry whatever the last full build attached.
- **Not on the tideway** below Teddington, and not on the Kennet; no listed spot is there today.
- **A reading is not a safety check.** A board with no warning says nothing about cold water, or about the flow near
  weirs and sluices, which the Agency says to keep away from at all times. The line says only what the board says.
