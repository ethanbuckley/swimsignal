# A lake's year from space (26 December 2026)

The satellite picture on a lake's page, made into a section of its own. Built behind `DIPCAST_LAKE_SPACE`, which is
off.

## What a swimmer sees

A section, **From space**, above "In the water" on a lake place's page:

- One wide picture of the lake and the land round it, with the place ringed and the date over it.
- The picture shown first is the clearest from the last 60 days (most of the frame clear of cloud), dated. If it is
  not the newest, the line under it names the newest date. The newest picture's line counts the days the satellite has
  passed since with no clear view. A newest picture through broken cloud is often hard to make out.
- A lake shows nothing until all twelve months have had their turn; until then its page is as before.
- The clear pictures of the last twelve months, one a month, to pick from or play.
- Full screen, with a zoom.
- The words: "Each picture shows one day. None shows whether the water is clean, free of algae or safe to swim in."

The small thumbnail in today's conditions goes on the pages that have this section. The "often appears green" line
(LAKE-SATVIEW, amendment 2) is unchanged.

Nothing is measured from the pictures and no algae, chlorophyll or safety word is added.

## The read (`scripts/lake_year.py`)

- Same collection as LAKE-SATVIEW: Earth Search `sentinel-2-c1-l2a`, the same 17 lake outlines and 25 places.
- One frame a lake, on one Sentinel-2 tile, so pictures line up: about 3:2 round the outline, at least 4.2 km high,
  cut at the tile's edge. 10 m pixels up to 1,600 on the long side.
- A month's picture: at least 90% of the lake and 75% of the frame clear, least cloud first, up to 6 tries. A month
  with none is left out.
- The newest picture: at least 90% of the lake clear, whatever the land does. Every pass of the last 60 days newer
  than the one held is looked at.
- A picture is refused if the lake looks bright (haze, fog, cloud or ice), as in LAKE-SATVIEW amendment 1.
- Colour: lightened so that the clear ground's 95th percentile reaches 205 (at most 3.2 times), with a gentle curve.
  One factor a pixel for red, green and blue, so no hue changes.
- Caps: 1,500 requests, 300 MB and 240 s a day, on its own ledger. A 429, a 5xx or any other failure stops the read
  for that day with nothing retried. A first fill goes on over several days.

## Measured, 26 December 2026

All 17 lakes, twelve months, from nothing: four runs at the daily cap (about 2 minutes each from the development
container, three at 300 MB and one of 100 MB), 1,642 requests, about 1.06 GB, no refusal from the provider. So a first
fill takes four days of builds, a few lakes a day (4, 9, 14 then 17 lakes shown). 336 files, 19 MB. 7 to 12 pictures
a lake.

## Not checked

A real iPhone, a screen reader, and how a swimmer reads it. Summer pictures of Rutland Water and Frensham Great Pond
show water that looks green, which a reader could take for algae; the words under the pictures say they do not show it.

## Switching it on

`DIPCAST_LAKE_SPACE = "1"` in `switches.toml`, in its own PR (26 December, on the owner's yes). Off again: `""`.
