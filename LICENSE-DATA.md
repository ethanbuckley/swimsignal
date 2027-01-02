# Data licences in this repository

The MIT licence in `LICENSE` covers the code. It does not cover the data files below.

## spots-osm.csv is under the Open Database Licence

`spots-osm.csv` holds swim spots taken from OpenStreetMap. It is a database derived from
OpenStreetMap, © OpenStreetMap contributors, and it is made available under the
[Open Database Licence 1.0](https://opendatacommons.org/licenses/odbl/1-0/) (ODbL). See
<https://www.openstreetmap.org/copyright>.

The same applies to `data/raw/osm_swim_candidates.csv`, the list of OpenStreetMap elements the
spots were chosen from, which `scripts/osm_spot_candidates.py` writes.

If you use, share or adapt either file, the ODbL asks you to credit OpenStreetMap's contributors,
keep the licence with it, and offer any database you make from it under the ODbL too.

## spots.csv is not under the ODbL

`spots.csv` is SwimSignal's own list: the 38 Environment Agency designated inland bathing waters
(their names and positions are Environment Agency data, Open Government Licence v3.0) and river
and lake spots picked by hand. It is not under the ODbL, and it must not take any OpenStreetMap
data.

The two files are kept apart on purpose. A file that mixed OpenStreetMap rows with ours would be a
derivative of OpenStreetMap, and the whole file would have to be offered under the ODbL. So:

- Never copy a row, a name or a position from OpenStreetMap into `spots.csv`. It goes in
  `spots-osm.csv`.
- Ids in `spots-osm.csv` start with `osm-`, so they cannot clash with ids in `spots.csv`.
- Neither file has a column that refers to the other.

The build reads both and credits OpenStreetMap on the terms page and in the `credits` field of
`data/spots.json`, where each spot from `spots-osm.csv` carries `"source": "openstreetmap"`.

## data/raw/outside_names: OS data and OpenStreetMap, kept apart

`scripts/make_outside_names.py` writes the river and lake names the click-anywhere map gives a point in Wales,
Scotland or Ireland, and the build publishes a copy at `data/anypoint/names/`. Its two folders have different
licences, so they never share a file:

- `data/raw/outside_names/os/` is from OS Open Rivers: Contains OS data © Crown copyright and database right 2026,
  under the Open Government Licence v3.0.
- `data/raw/outside_names/osm/` is a database derived from OpenStreetMap, © OpenStreetMap contributors, under the
  [Open Database Licence 1.0](https://opendatacommons.org/licenses/odbl/1-0/): Ireland's named rivers, canals and
  streams and the named lakes of Ireland, Wales and Scotland. If you use, share or adapt it, credit OpenStreetMap's
  contributors, keep the licence with it, and offer any database you make from it under the ODbL too.

`index.json` carries each folder's credit and licence.

## data/raw/amenities.json is under the Open Database Licence

`scripts/make_amenities.py` writes the public toilets and car parks within 1 km of each forecast place and each
bathing water. It is a database derived from OpenStreetMap, © OpenStreetMap contributors, under the
[Open Database Licence 1.0](https://opendatacommons.org/licenses/odbl/1-0/), and the file's own header says so. The
build copies a place's share into the `amenities` field of that place's file (`data/spot/<id>.json`), with the credit
and the licence beside it, and that field is under the ODbL too. If you use, share or adapt either, credit
OpenStreetMap's contributors, keep the licence with it, and offer any database you make from it under the ODbL too.
Since 17 December 2026 it also holds the named pubs, ice cream sellers and baths or saunas within 1 km, under the
same licence.

## data/raw/around_maps.json is under the Open Database Licence

`scripts/make_around_maps.py` writes one small drawn map for each forecast place with an "Around here" list: its water,
woods, parks, buildings, roads, paths and railway, and a few names. The shapes come from
[Overture Maps](https://overturemaps.org/)' open release, which for these layers is mostly OpenStreetMap's data, with
some buildings from other open sources. It is a database derived from OpenStreetMap, © OpenStreetMap contributors,
under the [Open Database Licence 1.0](https://opendatacommons.org/licenses/odbl/1-0/), and the file's own header says
so. The build copies a place's map into the `around_map` field of that place's file, and that field is under the ODbL
too. If you use, share or adapt either, credit OpenStreetMap's contributors and Overture Maps, keep the licence with
it, and offer any database you make from it under the ODbL too.

## data/research/lake_year_outlines.v1.json is under the Open Database Licence

Shapes of the ponds, tarns and lochs the "From space" pictures are framed on, from OpenStreetMap by way of Overture
Maps, cut and simplified (`scripts/make_lake_year_outlines.py`). © OpenStreetMap contributors, ODbL 1.0,
<https://www.openstreetmap.org/copyright>. They are used to choose and check the pictures and are not drawn on them.

## data/raw/designations.json is under the Open Government Licence

`scripts/make_designations.py` writes, for each forecast place and each English or Welsh bathing water, the national
park and National Landscape it is in, the nearest open access land within 500 m and the protected nature sites
(Sites of Special Scientific Interest, National Nature Reserves, Local Nature Reserves) within 1 km, from Natural
England's datasets for England: © Natural England copyright. Contains Ordnance Survey data © Crown copyright and
database right. [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
The build copies a place's share into the `outdoors` field of that place's file, with the credit beside it.

## data/raw/lake_residence.csv is under CC BY 4.0

`data/raw/lake_residence.csv` holds residence times, volumes, depths and flows of lakes from HydroLAKES v1.0
(Messager, M.L., Lehner, B., Grill, G., Nedeva, I., Schmitt, O. (2016): Estimating the volume and age of water
stored in global lakes using a geo-statistical approach. Nature Communications 7: 13603), licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), matched to the Environment Agency's WFD lake water
bodies (Open Government Licence v3.0) by `scripts/make_lake_residence.py`.

`data/raw/lake_residence_spill.csv` holds the same residence times divided by a spill-time flow ratio
(`scripts/make_lake_spill_ratio.py`), made from Environment Agency Hydrology API daily mean flows (© Environment
Agency copyright and/or database right, Open Government Licence v3.0) and United Utilities storm overflow event
data (CC BY 4.0). So it carries HydroLAKES' CC BY 4.0 terms and both credits.

Lake path `residence_spill`, the default (docs/LAKE-RESIDENCE-SPILL-2026-10.md), reads it. The terms page, the
README's Data section and the `credits` field of the published data carry the credits.

## data/raw/seasonal_spills.json is EA (OGL v3.0) and company (CC BY 4.0) data

`data/raw/seasonal_spills.json` holds, for each spot, monthly counts of days with a spill recorded at its
upstream storm overflows, 2021 to 2025 (`scripts/make_seasonal_spills.py`). It is made from the Environment
Agency's Event Duration Monitoring start/stop records and annual returns (© Environment Agency copyright and/or
database right, Open Government Licence v3.0) and, before 2024, from Northumbrian Water's, Wessex Water's and
United Utilities' own event layers (each CC BY 4.0). The file's `sources` field carries the credits, as does the
terms page.

## data/processed/water_temp_dates.v1.json is EA and UKCEH data (OGL v3.0)

`data/processed/water_temp_dates.v1.json` holds, for places with enough samples of their own, the range of water
temperature 8 samples in 10 fell in by week of the year. It is made from Environment Agency water quality samples (©
Environment Agency copyright and/or database right) and, at places on Windermere, Bassenthwaite Lake, Derwent Water and
Grasmere, UK Centre for Ecology & Hydrology lake data (© UK Centre for Ecology & Hydrology), all under the Open
Government Licence v3.0.

## Other data

The other data sources, their licences and the credits they ask for are listed on the site's terms
page ("Data sources and credits") and in the README's Data section.

## The location coverage files are under the Open Database Licence

`scripts/location_coverage.py` writes `docs/location-coverage/` and `prototypes/location-intelligence-2026-12/`
(`records.json`, `preview.html`). They hold OpenStreetMap items beside SwimSignal's own list, so treat them as a
database derived from OpenStreetMap, © OpenStreetMap contributors, under the
[Open Database Licence 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Each item also carries its own source and
licence. `data/raw/facilities.json` (`scripts/make_facilities.py`) is from OpenStreetMap and under the same licence.
None of them feeds `spots.csv`.

## The swim map's pictures and map (`src/dipcast/site/swims/`)

These files are not under this repository's MIT licence.

- `img/lakes.webp` and the outlines in `data.js`: contains OS data © Crown copyright and database right 2026, and
  © Environment Agency copyright and/or database right. Open Government Licence v3.0.
- `img/bg-dusk`, `bg-mist`, `bg-sea`, `bg-stream`, `bg-jetty` and their `th-` copies: Pixabay photos by SteveSmith1955,
  Martincmarais, JamesStevens, Emphyrio and one whose name the page did not show, cropped and recoloured, under the
  Pixabay Content License. That licence does not allow the photos to be passed on by themselves.
- `img/bg-ripples`: Ethan Buckley's photo. All rights reserved.
- `newsreader*.woff2`: SIL Open Font License, `newsreader-LICENSE.txt`.

## guides/place-photos/ is other people's photographs

Each picture there is from Wikimedia Commons under the Creative Commons licence named in the place's entry in
data/raw/venues.json or data/raw/swim_places.json, with the photographer's name and the source page. Each is a resized
copy. The page that shows it gives the same credit and licence link.
