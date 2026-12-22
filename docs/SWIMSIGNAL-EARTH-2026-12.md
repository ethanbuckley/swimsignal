# SwimSignal Earth: one environmental map, prototype of 22 December 2026

A separate prototype in `prototypes/swimsignal-earth-2026-12/`. No live file changed and no build publishes it. It joins nine
layers on one map with one time slider, for three regions: the Lake District, the River Wharfe, and the River Avon around
Warleigh Weir. Its data is one reading, made on 22 December 2026 at 11:00. It does not update by itself: one
command makes it again, by hand.

To open it: `python -m http.server` in the repository's root, then `/prototypes/swimsignal-earth-2026-12/`.

## What a person can do

- Turn on any of nine layers. Each says whether it is measured, reported, estimated, predicted or a dated picture, and
  whether it has anything at the hour shown.
- Move through 48 hours of readings and 120 hours of forecast, or press play.
- Replay a storm: 48 stored hours with no forecast in them.
- Pick a place, a gauge, an overflow or a sensor, and read its figures at that hour with their source and time.
- Follow a story of three or four stops: a storm, the water above one place, the next five days. Each stop sets the time, the
  layers and the view. Its words are made from the region's figures by fixed rules, so a stop with no figures is left out. A story
  says what was recorded and when, and never that one thing caused another.
- Start from "Worth a look": facts chosen from the data by fixed rules, such as the sharpest rise in 48 hours.

## Changes after the first review, 22 December

- The land is drawn at 64% strength, so the marks stand out.
- Places closer than 34 pixels share one mark with their number, in the colour of the highest level among them. Choosing it zooms
  in. Fewer town names are drawn at each zoom. This also ended the overlapping targets that axe-core had found.
- The nine layers are in three groups: water quality, rivers and weather, wider view.
- The slider names its stretches. Recorded is solid, a forecast is hatched behind a dashed line, and a replay is sand-coloured.
- A storm replay turns on rain, rivers and spills. The layers that were on before come back when it is left.
- On a phone the panel folds to its two tabs, and folds by itself when the map is dragged.
- A strip above the map always gives the snapshot's date and says that it is not live.

## Second round, 22 December: fit to be judged

- The strip says how old the reading is by the reader's own clock. From six hours it turns dark red and says that part of the
  forecast has passed.
- `scripts/earth/refresh.py` makes the data again in one command. See "Making the data again".
- The mark for a place's pollution level is larger. It was the map's main figure and the hardest to see.
- On a wide screen both panels can be hidden, to see the whole map. Picking a place brings them back.
- In a forecast hour or a replay, the list of facts beside the map now says that it is about the latest reading.
- On a phone the card on the map no longer repeats the time, which the slider shows. Temperature labels no longer overlap.
- While the map plays, a screen reader is no longer told of every hour.

## Is it ready to announce?

No. It is good enough to judge. Before it could be shown to the public it needs:

1. **Data that updates by itself.** No build makes it. The spill record is the hard part here: the public copy of the poll
   record is up to 12 hours old, so a refresh by hand can show spills hours behind the rest. The site's build has the record
   itself, so this work belongs there.
2. **More than three regions**, or a plain statement that these three are all there is.
3. **An answer to the two licence questions** under "Licence".
4. **People who swim trying it.** Nobody outside the project has used it. No measure exists of whether the slider or the
   stories help.
5. **A real iPhone and a real Android phone**, and a person who uses a screen reader.
6. **Official daily advice**, which the Agency does not yet let the build read. Until then the map says it could not be read.

## How the kinds of figure are kept apart

| Kind | On the map | In words |
|---|---|---|
| Observation | a solid mark with a white edge | Measured, or Reported for a company's own monitor |
| Forecast or estimate | a dashed edge, on the mark, the label and the map's frame | Predicted, or Estimated |
| Storm replay | a hatched frame, and the land in sepia | Storm replay |
| Experimental | a hatched label; not listed unless the address has `?trials=1` | Trial |
| Missing | an empty dashed mark, and a gap on the slider's line | Nothing here |

Three rules are held by `model.js` and tested:

1. A figure always carries its kind.
2. An hour with no figure says so. Nothing is carried forward. One exception: at the opening hour, a gauge that has not sent
   that hour yet shows its latest reading, at most six hours old, with the time it was taken.
3. Nothing is said about when, or whether, water from upstream reaches a place. The arrival-time test failed
   (`docs/UPSTREAM-1-TEST-2026-12.md`), so nothing on the map moves down a river.

## Layers: what is ready

"Ready" means that the live build already makes the figure and publishes it. "Needs a build step" means that the source is
open and already used, but the regional version is not made by any build. The prototype made those by hand.

| Layer | Status | What exists | What is missing |
|---|---|---|---|
| Pollution forecast | Ready | five days at every listed place | nothing |
| Sewage spills | Ready at the latest reading; history needs a build step | overflow tiles; 48 hours for each place's own overflows | 48 hours for every overflow in a region, from the poll record the build already keeps |
| River levels, listed places' gauges | Ready | 7 days at 86 gauges; one to three days ahead at 44 places | nothing |
| River levels, every gauge | Needs a build step | `recent.py`: the newest readings of every gauge in England, a page at a time | keeping 48 hours of it in a build |
| Rain, measured | Needs a build step | as above | as above |
| Rain and wind ahead, as a picture | Needs a build step, and a licence answer | the same public model files as the live hourly weather | a grid file for each region; see "Licence" |
| Rain and wind ahead, at a place | Ready (live) | `data/hourly/<id>.json` | the same licence answer |
| Water temperature, worked out | Ready | today everywhere; ahead at river places | lakes have no figure ahead |
| Water temperature, measured | Needs a build step | 17 Agency sensors in streams and rivers in the Lakes box | none in the Wharfe or Avon boxes; the readings are unchecked |
| Official ratings | Ready | listed places and other official waters | nothing |
| Official daily advice | Blocked | the Agency refused the live build (HTTP 429); last read 4 December | access. The map says it could not be read, never "no notice" |
| Lakes from space | Ready | dated pictures of 13 lakes in the Lakes box | none for the other two regions |
| Water upstream | Ready as a still map | the same traced rivers the place page draws | nothing moves on it, by rule 3 |
| Storm replay | Needs a build step | stored spill polls and Agency readings | a rule for which storms to keep |

Experimental, and off:

| Work | Why it is off |
|---|---|
| River level model (Lab exhibit 11, already public) | one storm; shown only with `?trials=1`, only in the Wharfe replay |
| Upstream explorer's playback | off until its interpretation, speed and coverage are reviewed (`docs/UPSTREAM-EXPLORER-2026-12.md`) |
| Waves | the 8 km model is unchecked at any beach |
| Any shelter score for a lake | not part of the product (`docs/LAKE-WIND-MAP-2026-12.md`) |
| Arrival times | failed their test |

## What was reused

Leaflet as the site already serves it, Figtree, Waterline's colours and marks and its scale of 22 December, the live map's
spill marks, the site's river level rule (`levels.js`), the replay and rain rules from `scripts/upstream_history`, and the
satellite pictures. The land is the site's own drawing from Ordnance Survey open data, so the map needs no tile provider,
no key and no payment. No new paid dependency was added.

The live map uses CARTO tiles. Moving it to an own-drawn base is a separate choice and is not proposed here.

## Design notes

- **Already decided:** official advice first; a white marker for the time shown; dashed for predicted; no wave on a map; the
  live map's spill marks; the map opens on swimming places with other layers optional.
- **New:** a time slider under the map; one line per layer on it that shows where the layer has figures; a frame round the
  map that changes for forecast and replay; a gauge mark that fills to where the level is in its usual range.
- **Reversing:** nothing.

## Plan to bring it into the product

Each phase is useful alone, and each needs Ethan's yes before it goes live.

1. **Time on the live map, places only.** The hour slider with the pollution forecast, the hourly weather and the listed
   places' gauges. Every file exists. Cost to the build: none.
2. **A regional history file.** The build keeps 48 hours of readings with `scripts/earth/recent.py`, which asks for every
   gauge's newest readings in England a page at a time, about 7 requests a run. An earlier version of this plan said that the
   one "all latest readings" answer would do. It would not: it holds one 15-minute reading a gauge, a build that runs every
   30 minutes would miss half of them, and an hour's rain needs all four. A page took 6 to 28 seconds on 22 December, and the
   build has a 25-minute limit, so this step needs its own time limit.
3. **Spills through time.** The same 48 hours for every overflow, from the poll record. It joins the map only with its gaps.
4. **The weather picture.** The grid for each region, after the licence answer.
5. **Storm replay**, for storms picked by a written rule.
6. **More regions.** A region is a box in `scripts/earth/regions.py`; it costs about 1.5 MB of files (0.6 MB as sent).

Stop at any phase where people do not use the last one. Phase 1 is the test of whether they do.

### Licence

The weather is from the Met Office's models under CC BY-SA 4.0, through Open-Meteo's public files. Two questions are open and
are the same as for the live hourly weather (`docs/HOURLY-CONDITIONS-2026-12.md`): how far share-alike reaches, and whether
the public files carry the free API's non-commercial rule. Settle both before commercial use.

## Checks

- Fifteen gauges drawn at random, five a region, asked of the Agency again: all 15 readings matched.
- Overflows shown as spilling at the latest reading, against the live tiles: 9, 2 and 13, the same ones.
- Pollution levels are the live site's; a place's wind and rain are read from its live hourly file, not from the grid. The grid
  samples the 2 km model every 3.5 km. Against the places' own files its wind differs by 5 km/h at the middle and by 18 km/h
  or less in 95 of 100 hours in the Lakes, so the colours are a picture and the place's own figure is the one in words.
- `tests/site_earth_model.test.cjs`: 22 tests of the rules and the stories, on made-up data and on the three files.
- Five states at 320, 390, 768, 1280 and 1440 px in Chrome: no script error, nothing wider than the screen.
- `tests/test_earth_refresh.py`: 14 tests of the refresh, on made-up answers.
- A refresh for 14:00 on 22 December against the 11:00 file: about 12,500 readings in the hours both hold, and none differed.
  28 readings that had come late were filled in, and none was lost.
- Firefox 153 and WebKitGTK 2.52, which shares Safari's engine, at 1280 and 500 px: every region, layer view and story works, with
  no script error. This is not Safari itself, and touch was not tried there.
- A phone-sized Chrome slowed to a quarter of its speed on a 1.6 Mbit/s line: first paint in 0.6 s, places shown in 3.0 to 3.3 s,
  540 to 665 kB in all, and one step of the slider in 40 to 60 ms.
- axe-core: no finding in any of those states. Every place on the map is also a full-size button in the list.
- One step of the slider with eight layers on took 34 to 60 ms at the middle and up to 104 ms, over two runs on a cloud machine.
- Keyboard: the slider, the layers, picking a place, Escape. With reduced motion, play moves six hours at a time and the wind
  is drawn as still arrows.

Not checked: Safari itself, a real phone, a screen reader in use, or any swimmer's view of it.

## Known limits

- Usual ranges are the Agency's own. A gauge moved by a tide or a pump is drawn like any other but is never picked as the
  sharpest rise.
- Rain gauges have no names, so each is named after the nearest listed settlement.
- Two overflows in the Lakes box, 3 in the Wharfe box and 32 in the Avon box have no live record. They are drawn as such.
- The spill record is from polls. In these 48 hours the longest gap between two polls was 3.1 hours.
- Gusts over the fells (up to 105 km/h here) are the model's grid values and have not been checked against an anemometer.

## Making the data again

`python scripts/earth/refresh.py <work folder>` does all of it for the last whole hour and took under six minutes. On an empty
folder it asks the Agency for each gauge once (about 291 requests). After that it needs far fewer: 28 on 22 December, of which 17
were the temperature sensors, on another service.

It checks each region before it replaces anything (`check.py`). It stops if fewer than eight in ten working gauges have sent a
reading in six hours, if the pollution forecast or the spill record is more than six hours old, if the weather is a day old or
short, or if a tenth of the places, gauges or overflows are gone. One failure leaves all three regions as they were, with their own
date. The storm replays are stored records and are taken over unchanged.

The land and water drawings are made once, by `basemap.py`.
