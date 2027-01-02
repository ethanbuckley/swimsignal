# Five places become forecast spots (1 January 2027)

Adds `kailpot-crag`, `river-coquet-at-warkworth`, `ladyburn-lake`, `river-stour-at-fordwich` and `dundas-aqueduct`.
Each already had a page with no forecast (`data/raw/inland_places.json`). Approved by the owner on 1 January. The old
`water/swim-<id>/` address now opens `spot/<id>/`, and the place is listed once.

Two more were proposed and left out: Chesters Bridge on the North Tyne (pull in the rapids, guide sources only) and
Denham Bridge (jumping and hidden debris, a newspaper only). Both were held from the place pages for those reasons.

## What each level carries

Monitored overflows upstream (`scripts/spot_cost.py`): Kailpot Crag 1, River Coquet 20, Ladyburn Lake 1, River Stour
36, Dundas Aqueduct 186. The level is a sewage level. It does not measure flow, depth, cold, boats or farm runoff.
Where there is one overflow, a low level says little about the water. No sample has tested the model at any of the five.

## Access

No owner's permission was found for any of them, and each page says so. Northumberland County Council lists
watersports with permits on Ladyburn Lake and does not mention swimming; the page says to ask at the visitor centre
first. The evidence that people swim is each place's guide and operator pages, as read on 1 January.

## Open-Meteo budget

The planned day was 7,724 calls before these. They add at most 157 (5, 60, 16, 71, 5), for 7,881.

## Data files

- `getting_there.json`, `designations.json`, `rnags.json`, `place_rain_gauges.v1.json`: these five spots' entries, by
  each script's own functions. Ladyburn Lake has no water body in `rnags.json`.
- The Environment Agency's Hydrology API returned error 403, so the two new rain gauges have no name.
- `prototypes/research-lab/lakes/reads.json`: remade, because it records `spots.csv`'s hash.
- Guides: one desk-check file each, with the general official warning and the place page's photo. Stour has no photo.
- Not made: `amenities.json`, `around_maps.json`, `wildlife.json`.
- `spots.csv` is a watched path for the 2027 evaluation, so the change is listed here; its eligible spots are the frozen
  list in `data/eval2027/spots.csv`, untouched.

## For a human

Ask Druridge Bay Country Park whether swimming is allowed on Ladyburn Lake. Nobody has seen any of the five way-ins.
