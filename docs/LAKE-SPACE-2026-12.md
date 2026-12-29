# A lake's year from space (26 December 2026)

The satellite picture on a lake's page, made into a section of its own. Behind `DIPCAST_LAKE_SPACE`, on since
26 December.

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

- Same collection as LAKE-SATVIEW: Earth Search `sentinel-2-c1-l2a`, the same lake outlines, and since 27 December
  the further waters below.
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

## Which waters (27 December)

The site lists 50 lake places. The first 17 outlines covered 26 of them. 24 were left out:

- Pooley Bridge and Buttermere have a WFD outline, but their pins are 587 m and 338 m from it, past the 300 m reach.
  They are joined to it by hand.
- 22 are on waters the WFD lake file (England) does not hold: ponds, small tarns and Scottish lochs. Their shapes
  come from OpenStreetMap by way of Overture Maps (`scripts/make_lake_year_outlines.py`,
  `data/research/lake_year_outlines.v1.json`). A long loch is cut to 2.5 km east and west and 1.7 km north and south of
  the places on it, so Loch Lomond is six pictures, not one.
- Five stay out, being under 3 hectares and a few pixels at this scale: the three Hampstead Heath ponds, Henleaze Lake
  and Carding Mill Valley Reservoir.

That makes 33 waters and 45 places. Rivers are not included: on a trial of eight river places the Thames and parts of
the Wharfe showed as a thin line and the Cam, Dart and Avon could not be picked out. Beaches looked good on a trial of
four, but the several hundred on the beach pages would take months to fill at these caps and most of the site's room,
so they need a different design.

## Haze (27 December)

The scene classification calls thin cloud and low winter haze clear. In Scotland it passed December pictures that were
mostly blue cloud, and they were the ones shown first. A picture with more than 43% of its pixels bright and blue is
now not used, for a month or as the newest, and one already held is dropped (one of the first 17 lakes' pictures,
a cloudy Ullswater). The number was set by looking at every picture of the 17 new trial waters and the bluest of the
first 17: 0.45 and over was haze, 0.41 and under could be read. It is judged by eye, not measured against weather
records. Where only hazy pictures are recent, the page shows an older one and says so.

Trial of the 17 added waters then considered (two ponds were dropped after): five runs, 1,886 requests, about 1.3 GB,
11 MB of files, no refusal. With the lakes still to fill, the whole set takes about a week of builds.

## Not checked

A real iPhone, a screen reader, and how a swimmer reads it. Summer pictures of Rutland Water and Frensham Great Pond
show water that looks green, which a reader could take for algae; the words under the pictures say they do not show it.

## Switching it on

`DIPCAST_LAKE_SPACE = "1"` in `switches.toml`, in its own PR (26 December, on the owner's yes). Off again: `""`.
