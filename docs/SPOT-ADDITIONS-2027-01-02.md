# Five more places become forecast spots, 2 January 2027

Adds `anchor-church`, `river-onny-at-onny-meadows`, `river-great-ouse-at-olney`, `redmire-force` and `lugg-meadow`.
Each had a page and no forecast.

Monitored overflows upstream (`scripts/spot_cost.py`): 149, 3, 63, 7, 7. Rain requests a day: 242, 7, 188, 19, 26,
482 in all, on a planned day of 7,870 of 9,000 before them.

None of Lugg Meadow's 7 upstream overflows reports live, so its level is a forecast only. No Welsh overflow within 60 km
is left out there. River Lugg at Bodenham stays a page without a level: 2 Welsh overflows are left out within 60 km.

Added for the five only: their entries in `getting_there.json`, `designations.json` (where one exists) and
`rnags.json`. Not made: rain gauges, `amenities.json`, `around_maps.json`, `wildlife.json`. `data/eval2027/spots.csv` is
untouched.
