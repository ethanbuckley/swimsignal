# Rain at the nearest gauges on English beach pages

Written 14 December 2026. Step 15 of [the year-round plan](AMBITION-APP-2026-12.md): a beach's page that changes
during the day. Design: [DESIGN.md](DESIGN.md), "Rain at the nearest gauges on an English beach's page".

This is an observation, not a forecast and not a test. It changes no verdict, window or issued prediction.

## What a page shows

A tile, "Rain at the nearest gauge", on English beach pages: the rain in the last 24 hours and the last 3 hours at the
Environment Agency rain gauge nearest the sampling point, and the time it last read. The sheet lists the one or two
gauges within 10 km. A gauge with gaps gets no total; one that has stopped gets "no reading since"; with no gauge
holding a full day the face says "No reading", never 0 mm.

## Which gauges

`scripts/beach_rain_gauges.py` joins two Open Government Licence station lists, fetched 14 December 2026: the
flood-monitoring API's 1,045 rainfall stations (position and the 15-minute measure) and the Hydrology API's (names;
the flood-monitoring list calls 1,039 of its stations "Rainfall station"). A name is used only where the Hydrology
station with the same reference is within 1 km, since a reference such as "0" is not unique.

| | Count |
|---|---|
| English bathing waters with a position | 464 |
| With a gauge within 10 km | 414 |
| With two | 253 |
| Gauges used | 206, of which 185 named |

10 km is C1G's own limit (docs/COASTAL-C1F-STATEMENT-2026-12.md). C1G's table found 363 beaches within 10 km from the
Hydrology list alone; the flood-monitoring list has more live gauges.

## Requests, sized before the build asks anything

Measured from this Mac on the evening of 14 December 2026:

| Request shape | Size | Time |
|---|---|---|
| One gauge, its readings `since` a time, 27 hours | 35-39 kB | 4 to 60 s; 10 of 30 timed out at 20 s |
| Whole network, one UTC day, newest first (`_sorted`), 10,000 rows | 3.5 MB, about 2.75 hours of 909 gauges | 13 s, 80 s, then over 120 s |
| The same, unsorted (by gauge, then time) | 3.5 MB | 2.8 s, 15 s, 60 s+ |
| Whole network, latest reading each | 0.33 MB | 15 s |

The whole-network endpoint stops at 10,000 rows and has no `since`. Per gauge, 206 requests a build at those times
cannot fit. Unsorted pages cannot be aimed at the last hours: the last 24 hours would mean every page of today and
yesterday, about 20 pages and 70 MB a build.

So the build reads whole-network pages, in one of two ways:

- **Top-up, most builds**: today's readings newest first, back to 3 hours before the newest reading its cache holds, at
  most 5 pages. A build three hours after the last reads about 6 hours of rows: 2 to 3 pages, 7 to 10 MB. Before
  00:00 UTC is reached, the day before is paged the same way.
- **Fill, when the cache does not reach 27 hours back without a gap** (the first build, a lost cache, or a top-up that
  ran out of pages): every unsorted page of today and yesterday, about 20 pages and 70 MB, at most 24. Unsorted pages
  are the fast ones.
- Eight builds a day in steady state: about 20 requests and 60 to 80 MB a day.

The cache keeps the table's gauges only, 80 hours, in one file under `DIPCAST_CACHE`, which persists with the state,
with the time from which it holds every page without a gap.

Because the same page took between 3 and over 120 seconds, the fetch runs in a thread from the start of the build
(the build takes about 14 minutes), within 10 minutes. The water pages wait at most 30 seconds more for it, then use
what the cache held. `DIPCAST_BEACH_GAUGES=off` turns it off. The build log carries the thread's health: mode, pages,
rows kept, gauges with a fresh reading, seconds.

## The live run

Four runs of `load` from this Mac into a scratch cache, the evening of 14 December 2026, against the live API:

| Run | What happened |
|---|---|
| One request a gauge (the first design), 12 at once, 90 s | 103 of 206 answered, 30 failed, 73 not reached |
| Newest-first pages, cold | 1 page in 151 s, then a timeout: 185 gauges fresh, a 3-hour total at 384 of 414 beaches |
| A fill that was sent sorted by mistake (fixed) | 4 pages in 231 s, then the server dropped the connection: 3-hour totals at 405 of 414 beaches |
| The fill, unsorted | the first page timed out at 150 s; nothing |

So on that evening the API could not give a full day from a cold start, and the design was changed twice: a failed
page is asked again once, and the tile leads with the last 3 hours when no gauge holds a full day ("No full day of
readings yet."). Earlier the same evening the same unsorted page came back in 2.8 s. Whether CI sees the slow or the
fast API is not known until the first builds; that is the check below.

The screenshots in the PR are drawn from real pages fetched from the API that evening (00:00 to 21:00 UTC on
14 December, and 21:15 to 23:45 on 13 December), written into a scratch cache, not from a full run of `load`.

## Limits

- A gauge is a point. A shower can miss it or the beach, and wind lowers what a gauge catches.
- The readings are the EA's live telemetry, not checked. The gauge feed delay log (#877) measures how late they are
  at 06:00; median 29 minutes on its first probe.
- The EA calls the real-time API a beta service. Its response time varied tenfold in one evening.
- England only.

## What follows

- The first site builds with this merged: read `beach rain gauges` in the build log for pages, seconds and gauges
  fresh. If the thread runs past the water pages most builds, lower MAX_PAGES or start it earlier. Owner: the next
  session on beach pages. Check: the first day after merge.
- Step 8 uses the same readings for a word in season, behind its own switch ([BEACH-RAIN-WORD-2026-12](BEACH-RAIN-WORD-2026-12.md)).
