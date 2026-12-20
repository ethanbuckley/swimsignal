# Wildlife and nature sources: what SwimSignal may use (20 December 2026)

An audit of the sources for the wildlife and nature work (docs/DESIGN.md, "Wildlife recorded nearby"). Each entry says
what the source holds, how it is reached, its licence and credit, how fresh and how precise it is, its sensitivity
rules, its limits and cost, and what SwimSignal does with it. **Budget: £0.** No paid API, account or new
infrastructure is used, and no credential is pasted, stored or asked for.

How each fact was checked is in brackets. "Read" means the page or the API answer was read on 20 December 2026. Where a
site refused the container's requests (a bot check or a 403), its terms were read through a web search of the same
pages, and this says so.

## In use

### NBN Atlas occurrence records

- **What:** biological records (a species, a place, a date, a recorder's dataset) shared by data partners across the
  UK. Searched at `https://records-ws.nbnatlas.org/occurrences/search` with `lat`, `lon`, `radius` (km), `fq` filters,
  `fl` (the fields returned), `pageSize` and `startIndex`. [Read: API answers.]
- **Licence, record by record.** Across the Atlas on 20 December 2026: CC BY-NC 287.7 million records, CC BY 56.2
  million, OGL 39.9 million, CC0 3.6 million. [Read: the `license` facet.] The NBN Atlas's guidance on CC BY-NC
  treats use on a third-party aggregation site as commercial use even when that site is free, and counts summaries as
  use. [Read through web search: docs.nbnatlas.org answers the container with a bot check.] DESIGN.md's 17 December
  entry left wildlife out for this reason. **SwimSignal therefore requests only CC0, CC BY and OGL records**
  (`fq=license:CC0 OR license:CC-BY OR license:OGL`) and checks each record's licence again before counting it. No
  CC BY-NC record is read into a summary, so none can be shown.
- **Credit.** The NBN Atlas asks users to credit the Atlas and each data partner and dataset, with the date the data
  were accessed. Every sheet names the NBN Atlas with the date read, and every dataset and data partner behind the
  species it names, with that dataset's licence. The Atlas's own search page for the area is linked, so a reader can
  see all records, including those SwimSignal does not reuse.
- **Cadence.** Records reach the Atlas months or years after they are made, as datasets are uploaded. SwimSignal reads
  them with `scripts/make_wildlife.py`, run by hand (not in the daily build). The sheet gives the date read and the
  latest record's month.
- **Precision.** Each record carries `coordinateUncertaintyInMeters`. SwimSignal keeps a record only when its
  uncertainty is 1,415 m or less, the distance from a 2 km square's centre to its corner, and only within 2 km of the
  place. Places are kept as squares about 2 km across with counts, never as points, and the page draws only those
  squares.
- **Sensitivity.** The Atlas generalises or withholds records of sensitive species (the `sensitive` field). SwimSignal
  leaves out every record marked sensitive (`-sensitive:[* TO *]`): it never shows a blurred place and never tries to
  undo the blurring. It also names none of the birds on Schedule 1 of the Wildlife and Countryside Act 1981 (protected
  from disturbance at the nest), freshwater pearl mussel (illegal pearl fishing) or white-clawed crayfish (crayfish
  plague travels on wet kit). They are counted, not named, and the sheet says why (`WITHHELD` in
  `scripts/make_wildlife.py`).
- **Absence.** Some datasets hold "absent" records; SwimSignal keeps only `occurrenceStatus:PRESENT`. No list says a
  species is not there.
- **Limits.** No published rate limit. The Atlas asks for `pageSize` of 1,000 or less. The search serves no record past
  the 5,000th of a query (checked: a London point with 22,295 matching records returned none at `startIndex` 5,000), so
  a busy place is read in year slices; a single year past 5,000 is said to be capped. SwimSignal sends one request at a
  time from each of two runs, 0.4 s apart, with a User-Agent naming the project. [Read: API answers.]
- **Generalised records, sea life only.** The Atlas generalises every seal, whale and dolphin record to a 10 km
  square (7,071 m uncertainty). `scripts/make_sea_life.py` counts these, and only as "within about 25 km" of a coastal
  bathing water, with no position kept or shown; the 2 km wildlife tile still drops them. [Read: the `sensitive` facet
  near St Ives: 371 generalised and 13 already generalised of 384 open records.]
- **Cost:** none; no key or account.
- **Photos:** none used. Photo rights on the Atlas can differ from record rights.

### Environment Agency Ecology and Fish Data

- **What:** the EA's freshwater fish surveys (and other ecology surveys) in England.
  `https://environment.data.gov.uk/ecology/api/v1/sites?lat&long&distance_km` and `/observations?site_id`. Fish
  counts are `FreshwaterFishSpeciesObservation` with the property "Total Count". [Read: API answers.]
- **Licence:** Open Government Licence v3.0; credit "© Environment Agency copyright and/or database right".
- **Cadence:** a site is surveyed every year or few years; the latest survey date is shown.
- **Precision:** a survey site is a named stretch; SwimSignal gives its distance from the place, up to 1 km.
- **Use:** the fish counted at up to 3 sites within 1 km, the latest survey's counts and the species of the 2 before.
  The sheet says a survey counts the fish caught on one day and that a fish not caught may still be there.
- **Cost:** none.

### NatureScot (curated notes)

- **What:** the powan note on Loch Lomond places (`data/raw/wildlife_notes.json`): powan occur naturally in two
  Scottish lochs, Lomond and Eck; ruffe, introduced to Loch Lomond, eat powan eggs; refuge populations include Loch
  Sloy and Carron Valley Reservoir. [Read through web search: nature.scot answers the container with a 403.] The note
  adds what the NBN Atlas holds: 38 CC BY records of *Coregonus lavaretus* round the loch, the latest from 2001.
- **Licence:** the note is SwimSignal's own wording of the facts, with a link to NatureScot's page, so no text is
  copied. (NatureScot's SiteLink data is under the Open Government Licence.)

## Considered and not used, with the reason

| Source | Why not | What SwimSignal does instead |
|---|---|---|
| Marine Conservation Society jellyfish sightings | The dataset on the NBN Atlas (17,604 records, 2003 to 2022) is CC BY-NC. mcsuk.org refuses the container's requests. No open licence found. | Links to the MCS's jellyfish sightings page (identification and reporting) and the NHS sting guidance on every coastal tile; open NBN records of jellyfish where they exist (1,953 Scyphozoa records across the UK from 2016 to 2026). |
| WDC Shorewatch, ORCA and similar cetacean datasets | CC BY-NC on the NBN Atlas. | The open cetacean and seal records (1,780 cetacean records since 2023, mostly the Mammal Society's National Mammal Atlas, CC BY), counted within about 25 km of each coastal water. |
| Sea Watch Foundation sightings | No public API or open licence found. | A link only, where relevant. |
| "Spotted" | spotted.app now redirects to a domain-for-sale page; no other public sightings service of that name was found. | Not used. |
| Copernicus Marine | Needs a login. Ethan's account is used only by the existing sea temperature job on his Mac (sea_temp.py); this work does not use, ask for or copy that credential. | EA water temperature sensors for idea 9, where they exist. |
| GBIF | Holds much of the same NBN data under the same licences, with less UK detail; adds nothing for a 2 km summary. | Not used. |
| iRecord | A recording platform, not a feed for reuse. | Linked as the place to send a sighting. Swimmers' wildlife notes on SwimSignal (from 20 December 2026) are moderated, unverified and not passed on to recorders. |

## What every wildlife sentence must keep

- A record says someone saw a species near here on a day. It is not a count of what lives here, a live position or a
  forecast, and no list says a species is absent.
- Dates are the latest record's month, and each list says how far back it goes and when it was read.
- Places are squares about 2 km across; never points, never a nest or a roost.
- Nothing here bears on water quality or on whether a place is safe to swim, and nothing changes a forecast.
