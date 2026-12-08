# EA sonde readings on a spot's page: the observation contract, version 1

Written 13 November 2026, register row **Sonde signal #403** (`docs/RESEARCH-RECOVERY-2026-10.md`), route "public
research observations" (`docs/RESEARCH-WORKFLOW.md`). It is the deliverable that row names: "show correctly located,
dated sensor readings where useful". It is an observation beside the forecast. It is not test #403, does not run or
relabel it, and scores nothing. A separate session is checking the same sondes offline (arrival times); nothing here
uses or reads its work.

Made by the build: `build_site.attach_sondes`, with `src/dipcast/ingest/sondes.py`. File `data/sonde-readings.json`
(4.5 kB on 13 November). The spot page reads the same block from `spots-lite.json` (`sonde`), and draws it as the
"Ammonium sensor" tile (`index.html`, `sondeTile`; `docs/DESIGN.md`, "Ammonium sensor").

## Identity and source

- **What.** The latest readings of an Environment Agency water-quality sonde (a sensor left in a river that measures
  it every 15 minutes and publishes the readings before anyone has checked them): ammonium (mg/L), dissolved oxygen
  (% saturation) and turbidity (NTU). Plus the ammonium readings of the last day, for a line on the page.
- **Source.** The EA Hydrology API. Readings: `/hydrology/data/readings.json`. Stations: `/hydrology/id/stations.json`.
  Times carry no zone; they are UTC (`water_temperature.py`, checked 3 October 2026).
- **Licence.** Open Government Licence v3.0, named in every answer's `meta` (`"licenseName": "OGL 3"`, read again on
  13 November 2026). Credit on the page and in the file: "Contains Environment Agency data licensed under the Open
  Government Licence v3.0."
- **Measures.** `<station>-amm-i-subdaily-mgL`, `<station>-do-i-subdaily-pct`, `<station>-turb-i-subdaily-ntu`, each
  with period 900 s. The same sondes also give dissolved oxygen in mg/L (`-do-i-subdaily-mgL`), which is not read.

## Requests: two a build, never one per spot

| Request | Parameters | 13 Nov 2026 |
|---|---|---|
| readings | `observedProperty` three times (ammonium, dissolved-oxygen, turbidity), `mineq-date` the start of yesterday (UTC), `_limit` 100,000 | 18,669 readings, 3.5 MB, 5.6 s |
| stations | the same three `observedProperty`, `status=statusActive`, `_limit` 10,000 | 154 stations, 0.4 MB, 0.5 s |

- **Measured on a real run**, 13 November 2026 at 15:22 UTC, the build's own function over the live site's 133 spots
  (scratch `DIPCAST_ROOT`, the main checkout's river network read only): `fetch.requests` = **2**. The count does not
  change with the number of spots: a test runs 40 river spots on one fetch (`tests/test_sondes.py`).
- The API answers a key given more than once as "any of these" (checked 13 November 2026: one request returned all
  three properties). Every measure in the readings answer had its station in the stations answer (335 of 335).
- **Retries.** A 403, 429 or 5xx is tried once more after 5 s, as the water-temperature line does, and counts twice.
  So at most four requests.
- **Fail soft.** Any error leaves `status` "unavailable" with `fetch.error`, no spot gets the tile, the build carries on,
  and its health lists a warning. Nothing is kept from an earlier build.
- **Before this was written,** working out the request shape took 3 requests to the API (one `latest` list, which
  ignored `_limit` and took 39 s for 1,704 rows, so it was not used; then the two above). With the real run, 5 in all.

## Which sonde a spot gets

All of these, in this order (`sondes.nearest_on_river`):

1. **A river spot.** Lakes get none: a beck's sonde reads the beck, not the lake (Mill Beck by Windermere,
   `docs/LAKE-TEMPERATURE-SENSORS-2026-10.md`).
2. **The spot's own river by name**: the sonde's river, from its label or `riverName` (`water_temperature.parse_label`),
   shares a distinctive word with the spot's (`names.same_river`). A spot or sonde with no river name gets nothing.
3. **Joined along the river network**, on the same side of the tidal limit (`water_temperature.river_relation`).
4. **Upstream at most 20 km along the river, or within 0.25 km of the spot either way** ("at the spot"). Never
   further downstream: water there has passed the spot. 20 km is #403's own cap, chosen there before the network was
   loaded. Straight-line distance only narrows the list first (20 km): a sonde 20 km along the river is never further
   than 20 km in a straight line.
5. **The nearest along the river**, then the station id.
6. **Only stations with an ammonium measure.** Their dissolved oxygen and turbidity ride along. A station with
   turbidity alone is not shown.

A station listed as active whose ammonium sent nothing in the last day still counts, with no readings, so the page
can say it has gone quiet.

## Which readings count

- The latest reading of each property no more than 24 h before the build (`flows.MAX_READING_AGE_H`, the site's rule
  for a gauge or a temperature sensor) and no more than 1 h after it.
- Plausible values only: ammonium 0 to 100 mg/L, dissolved oxygen 0 to 300% saturation, turbidity 0 to 4,000 NTU (#403
  used the same bounds for the first and last). On 13 November 314 readings fell outside (157 ammonium over 100 mg/L,
  157 negative turbidity).
- Readings the EA labels "Suspect" or "Missing" are not used. Every other label is shown as the EA writes it. On 13
  November all 18,669 readings were "Unchecked": raw data the EA has not inspected.
- On the page the age is counted again when the page is read. A reading over 24 h old by then shows no figure and says
  how old it is ("Last reading … 26 h ago: too old to use.").

## What it may and may not say

- **May say:** the sonde's name and place, its river, how far upstream along the river (or at the spot), the reading,
  its unit, how long ago it was taken, the EA's label for it; the range of the last day's ammonium readings.
- **Says every time it shows a figure:** "Ammonium is a marker that can come from sewage. It is not a count of bacteria
  and not a sign that the water is fit to swim in." Where there is no current reading: "No reading does not mean clean
  water." The fold says both, that the sensor is not at the spot, and that the reading is not part of the pollution
  level.
- **May not say or do:** a bacteria count or an E. coli figure; a swimming clearance or "safe"; a level, a colour, a
  band or advice worked out from any reading; that a low or missing reading means clean water; that the reading is the
  water at the spot. No reading enters the forecast, the level, the alerts or any other file. The tile is in ink, with
  no level colour, and its drawing starts from zero.
- Who decides the public wording: Ethan. The PR is a draft for that reason.

## Fields

| Field | Meaning |
|---|---|
| `schema`, `version`, `generated_at` | `"swimsignal.sonde-readings"`, `"1.0.0"`, the build's time (UTC) |
| `status` | `ok`, or `unavailable` when the EA did not answer |
| `source` | the two addresses, the licence and the attribution sentence |
| `rules` | `properties` (key, unit, measure pattern, plausible range), `max_age_h` (24), `up_km` (20), `at_km` (0.25), `drop_quality`, `kinds` (`["river"]`) and the rule in words |
| `claim` | `public_wording`, the sentence above, and `not_claimed` |
| `fetch` | `requests` (retries included), `readings`, `since` (the day the readings start), `dropped` (readings not used, by reason), `error` |
| `coverage` | `river_spots`, `with_sonde`, `with_ammonium_reading`, `sondes_listed` (active stations with an ammonium measure), `sondes_with_ammonium_reading` |
| `spots[]` | `spot_id`, `name`, `sonde` |
| `sonde` | `station_id`, `station`, `where`, `river`, `url` (the EA's page), `direction` (`upstream` or `at`), `river_km`, `readings` by property (`value`, `unit`, `observed_at` in UTC, `age_hours` at the build, `quality` as the EA writes it), `series` (`[[time, mg/L], …]`, the last day's ammonium, oldest first) |

## Coverage, 13 November 2026 (the recount)

- **73 of 134** active ammonium stations sent a reading in the last day.
- **12** of those are within 5 km in a straight line of a listed spot, the same count as the source inventory's (25
  October). Seven are on becks or the Leven around Windermere, all beside lake spots (the inventory said eight); two on
  the tidal Thames, beside the Serpentine; two on the Stour by Dedham; one on the Fowey.
- **Under the rule above, 2 of 85 river spots get the tile:**
  - River Stour, Dedham: Boxted Mill (`E06651A`), 7.4 km upstream. Ammonium 1.89 mg/L at 15:06 UTC, Unchecked.
  - River Tame, Dosthill, Tamworth: Lea Marston (`E06141A`), 7.5 km upstream. Ammonium 1.22 mg/L at 15:01 UTC,
    Unchecked.
- Why the others do not: Respryn Bridge's Restormel sonde is 1.3 km downstream; Golitha Falls's is 19.1 km downstream;
  Friars Meadow's Stour sondes are 10.9 and 24.6 km downstream; Dedham's Cattawade sonde is 6.0 km downstream (Boxted
  Mill is shown); Bures Mill is 21.1 km above Dedham, past the cap; Ham and Kingston's six Thames sondes are on tidal
  water; the network does not join Compton Lock to its Itchen sonde (Portswood STW) on the same side of the tidal limit. The
  lakes are out by rule 1.
- The live sondes report hourly here, not every 15 minutes: 24 ammonium readings in the day at both.

## Not done, and what would change it

- **Lake spots.** The seven Cumbrian sondes are the largest group near listed spots. A beck flowing into Windermere is
  not the lake's water, so this version shows none. A version for lakes needs its own rule (an inflow whose mouth is
  near the spot, say) and its own words, which are Ethan's to decide.
- **Turbidity-only stations** (11 active on 13 November) are not shown. They would need their own sentence: turbidity
  rises with any rain. *Done in version 1.1, below.*
- **No history is kept.** Each build writes the latest; nothing is logged for later scoring. A research use would need
  its own protocol (#403's gate stays as written).
- **Not checked:** Safari, a screen reader, 320 px, and a build run on GitHub's runners (the EA gateway refused some
  runner requests before, `water_temperature._get`). Fail-soft covers a refusal; it was not seen here.

## Version 1.1, 7 December 2026: the river's cloudiness

The observation [BROWN-WATER](BROWN-WATER-2026-12.md) names after its forecast reads failed: today's turbidity at the
sondes near river spots, dated, in the conditions, with no forecast. Register rows BROWN-WATER and research expansion
rank 9 (`docs/RESEARCH-RECOVERY-2026-10.md`). Everything in version 1.0 stands unless this section changes it.

**Which sonde a spot gets.** Version 1.0's rule, word for word, with one change to rule 6: for the cloudiness, any
active station with a turbidity measure counts, turbidity-only stations included (`nearest_on_river(..., need=
"turbidity")`). So: a river spot; the same river by name; joined along the network on the same side of the tidal limit;
upstream at most 20 km along the river, or within 0.25 km either way; the nearest. The ammonium tile keeps rule 6 as it
was. "A short distance downstream" stays 0.25 km: water further down has passed the spot.

**A label fix that changes who gets the tile.** Two sondes' labels end with the instrument maker's name
(`TEME_LUDLOW_FLUIDION_K_202502`, `SEVERN_SHREWSBURY_FLUIDION_K_202505`), which `parse_label` read as the river "Ludlow"
at the place "Fluidion". They matched no spot. The word is now dropped before parsing (`sondes.MAKERS`). Both sit at a
spot (River Teme in Ludlow, 0.1 km; River Severn in Shrewsbury, 0.0 km), so both pages now get the ammonium tile under
version 1.0's rule, which on 7 December says the sensor sent nothing in the last day (neither has sent turbidity since
at least 1 October). Neither gets a cloudiness line until it reads again (no usual, below).

**Usual, and the word.**

- *Now* is the median of the sonde's turbidity readings in the 3 hours to its latest, timed as the latest. One fouled
  reading does not decide it.
- *Usual* is the median of the sonde's daily medians over the 30 days before the readings request's first day (so the
  two windows never overlap), from at least 10 days with a usable reading. The same plausible range and the same EA
  quality labels are dropped as for the latest readings. It is this sonde's own recent water, not a season's: in
  December it is a December usual.
- *Cloudier than usual*: now at least 2 times usual and at least 10 NTU above it. This is the relative line
  BROWN-WATER's diagnosis tried on development rows (twice the 30 days' median and 10 NTU above it). There it was
  scored as a forecast target and found weak; here it only names a reading.
- *Clearer than usual*: now at most half of usual and at least 2 NTU below it.
- *About as cloudy as usual*: anything between.
- The build gives the word (`clarity_word`). The page counts the reading's age again when it is read and shows the word
  only while the reading is under 24 hours old (`flows.MAX_READING_AGE_H`, the river level's rule).

**Requests: one more a build.**

| Request | Parameters | 7 Dec 2026 |
|---|---|---|
| usual | `measure` once for each sonde that serves a spot (`<station>-turb-i-subdaily-ntu`), `mineq-date` 30 days before the readings' first day, `max-date` that day (exclusive), `_limit` 100,000 | 4 sondes, 1 request |

- One request for up to 30 sondes (30 × 30 days × 96 readings = 86,400, inside the limit), so one a build in practice;
  none when no sonde serves a spot. A refusal is tried once more, as before. The build's sonde requests go from 2
  (at most 4) to 3 (at most 6). The EA Hydrology API takes `measure` more than once as "any of these" (checked
  7 December 2026: two sondes' 30 days in one answer, 995 readings).
- **Measured on a real run**, 7 December 2026 at about 23:20 UTC, the build's own function over the live site's 141
  spots (93 river), scratch `DIPCAST_ROOT` and `DIPCAST_STATE`, the main checkout's river network read only (its hash
  checked before and after): `fetch.requests` = **3**, `fetch.usual_requests` = 1. Building this sent 16 requests in
  all: 3 by hand (the turbidity station list, two `measure` checks), four runs of the step (2, 3, 3 and 3: the first
  without the river network on the path, the last two after the label fix and after the usual was asked for every
  serving sonde) and one coverage check (2).
- No Open-Meteo call.
- **Fail soft.** If the usual request fails, `fetch.usual_error` says why, the health warns, every spot keeps its
  sonde and reading but no word, and the page says nothing about cloudiness. Never a wrong word.

**What it may and may not say.**

- **May say:** one of the three words "for this river today", the sensor's place on the river ("EA sensor 7.5 km
  upstream" or "at the spot") and the reading's time; or "no current reading" with when it last read.
- **Says every time it gives a word:** "Not a bacteria test."
- **May not say or do:** that the river will run muddy, or any word about a later day; a level, colour or advice from
  the reading; that clear water is clean, low risk or fit to swim in; that cloudy water is sewage. No reading enters the
  forecast, the level, the alerts or any other file.

**Fields added.**

| Field | Meaning |
|---|---|
| `version` | `"1.1.0"` |
| `rules.clarity` | `usual_days` (30), `min_usual_days` (10), `now_window_h` (3), `cloudier` ([2, 10]: times and NTU), `clearer` ([0.5, 2]), and the rule in words |
| `claim.clarity_wording` | the sentence for the page's fold and the data page |
| `fetch.usual_requests`, `fetch.usual_error` | the usual request's count (retries included) and any error; `fetch.requests` includes them |
| `coverage` | adds `with_turbidity_sonde`, `with_clarity_word`, `turbidity_sondes_listed`, `turbidity_only_sondes`. `sondes_listed` still counts stations with an ammonium measure |
| `clarity[]` | `spot_id`, `name`, `clarity` |
| `clarity` (also on the spot, in `spots-lite.json`) | `station_id`, `station`, `river`, `url`, `direction`, `river_km`, `ntu` (now, as above), `observed_at` (UTC), `age_hours` at the build, `quality`, `usual_ntu`, `usual_days`, `word` (`cloudier`, `usual`, `clearer`, or null with no reading or no usual) |

**Coverage, 7 December 2026, the real run.**

- 145 active stations measure turbidity; 11 of them measure no ammonium. 33 are within 10 km in a straight line of a
  river spot on today's 93 (`docs/RESEARCH-EXPANSION-2026-12.md` counted 22; its method is not recorded there).
- **4 of 93 river spots get a turbidity sonde**; the 11 turbidity-only stations add none.
  - River Tame, Dosthill: Lea Marston (`E06141A`), 7.5 km upstream. 3.5 NTU at 22:01 UTC, usual 3.99 over 30 days:
    "About as cloudy as usual".
  - River Stour, Dedham: Boxted Mill (`E06651A`), 7.4 km upstream. No turbidity in the last day; usual 1.69 over 12
    days: "No current reading".
  - River Teme in Ludlow and River Severn in Shrewsbury: the Fluidion sondes at the spot, quiet; no usual, no line.
- Why the other 29 near sondes do not: on another river by name (the Cherwell at Oxford's Thames spots, the Rhee by
  the Cam, the Sheaf and Don by the Rivelin, the Gowy by Chester's Dee, and others); downstream (Respryn Bridge's
  Restormel sonde 1.3 km, which reads turbidity; Friars Meadow's Bures Mill 10.9 km; Dedham's Cattawade 6.0 km;
  Chilbolton's Houghton 11.4 km); tidal (Ham and Kingston's five Thames sondes).

**Not done, and what would change it.**

- **Respryn Bridge.** Its sonde is 1.3 km downstream and reads turbidity. Clarity changes less over a kilometre than
  ammonium below an outfall, but a downstream allowance reverses version 1.0's rule and is Ethan's decision. A rule
  for it would need the tributaries between the two checked on the network.
- **No history is kept**, as before: the usual is asked for again each build.
- **Not checked:** Safari, a screen reader, a build on GitHub's runners (fail-soft covers a refusal).
