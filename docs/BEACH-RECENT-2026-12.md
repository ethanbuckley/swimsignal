# The latest clear picture of a beach (27 December 2026)

Each English, Welsh, Scottish and Irish beach page with waves already draws its arrows on a satellite picture from a
lighter month (docs/COAST-HOURS-2026-12.md). Behind `DIPCAST_BEACH_RECENT`, on since 27 December, the newest clear picture
takes its place, on the same frame. The beach list and the map previews use the same file, so they change with it.

## Rules (`scripts/beach_recent.py`)

- 847 waters have a picture and a frame (`data/research/beach_frames.v1.json`, worked out again from each stored scene
  by `scripts/make_beach_frames.py`; six checked against the live pictures line up to the pixel).
- A pass is used when 90% of the frame and 95% of the ground within 800 m of the ring are clear, and the ground is not
  hazy (the lake rule, the sea left out).
- The caption keeps "Picture from <date>, not today's sea" and adds "It cannot show whether the water is clean."
  Winter passes show brown sediment and dark river water off some beaches, which could be taken for sewage.
- A picture over 60 days old is dropped and the summer one returns.
- Once a UK day, inside the build: 3,000 requests, 450 MB and 240 s at most. A 429, a 5xx or any other failure stops
  the day's read with nothing retried. Waters with none are read first, then the oldest, English ones first among equals; one under 10 days old is left.

## Measured, 27 December 2026

A random 30 of the 847: 26 got a picture from the last 45 days (27 in an earlier form of the trial), about 6.6 MB read
and 53 KB kept a beach. So, as an estimate from that sample: about 5.6 GB and two weeks of daily builds to fill, and
about 45 MB of the site.

## Not checked

The steady daily cost once filled, how long the build takes with a full day's read, a real iPhone, and how a reader
takes a brown or cloudy winter sea.
