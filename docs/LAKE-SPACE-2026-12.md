# A lake's year from space (26 December 2026)

The satellite picture on a lake's page, made into a section of its own. Built behind `DIPCAST_LAKE_SPACE`, which is
off.

## What a swimmer sees

A section, **From space**, above "In the water" on a lake place's page:

- One wide picture of the lake and the land round it, with the place ringed and the date over it.
- The newest picture with the lake clear is shown first. The line under it counts the days the satellite has passed
  since with no clear view. An older picture says that it is older and names the newest date.
- The clear pictures of the last twelve months, one a month, to pick from or play.
- Full screen, with a zoom.
- The words: "Each picture shows one day. None shows whether the water is clean or safe to swim in."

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
- Caps: 1,500 requests and 300 MB a day, on its own ledger. A first fill goes on over several days.

## Measured, 26 December 2026

Three lakes (both Windermere basins and Derwent Water), twelve months, cold: 322 requests, 243 MB. Pictures 80 to
370 KB each, thumbnails 5 to 8 KB. 10 or 11 pictures a lake. No February picture passed for either Windermere basin.
The other 14 lakes have not been read. At about 80 MB a lake a first fill of 17 lakes is about 1.4 GB, so about five
days at the cap (an estimate from three large lakes; small lakes should need less).

## Not checked

Safari or a real phone, a screen reader, a build on the Actions runner with the switch on, and how a swimmer reads it.
Summer pictures of other lakes may show green or turbid water that a reader takes for algae.

## Switching it on

Set `DIPCAST_LAKE_SPACE = "1"` in `switches.toml` in its own PR. Off again: `""`.
