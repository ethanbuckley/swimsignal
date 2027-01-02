# One York spot: the Ouse at Blue Bridge (31 December 2026)

Adds `ouse-york-blue-bridge`, on the River Ouse just below where the Foss joins it. No spot on the Foss. Rules as on
23 December (`SPOT-ADDITIONS-2026-12-23.md`): not a paid or managed venue, not under 1 km from a listed spot, placed by
the river network, no owner page saying no. The nearest listed spot before this one was about 20 km away.

## 1. What the page can carry

`scripts/spot_cost.py` and the build's own `locate_pin` and `upstream_overflows`, on the `data-v1` network and the state
release's `live_latest.parquet`, 31 December 2026:

- 166 monitored overflows within 60 km upstream, all Yorkshire Water. Several city-centre ones are within 1 km.
- Right-now spill level: 100 of 100 that morning, with 3 overflows upstream discharging and 6 offline. The Nidd at
  Knaresborough read 99 and the Wharfe at Ilkley 72 the same way.

**What the level does not tell a swimmer.** It is a sewage level. It does not measure the river's flow, depth or cold,
or farm runoff, and the transport weights give a spill beside the spot nearly full weight however high the river is.
Expect this spot to read high often. No sample has tested the model here.

## 2. Evidence

- **Swimming happens here.** A York open water group told
  [YorkMix](https://www.yorkmix.com/ouse-it-or-lose-it-making-a-splash-with-new-york-initiative-visitors-yorkmix) it
  holds group swims beside Blue Bridge.
- **Rules.** The [City of York navigation byelaws](https://canalrivertrust.org.uk/media/document/xpWSvbjHYerOKpumu85Yig/aEmD9JnJ5ak7Bxpgk3XmgvIdb-cFML5W8Xm_-QOF1dk/aHR0cHM6Ly9jcnRwcm9kY21zdWtzMDEuYmxvYi5jb3JlLndpbmRvd3MubmV0L2RvY3VtZW50Lw/01899274-bc16-71bf-8e00-6005274f0210.pdf)
  (made 1979), 45(j), forbid swimming "so as to cause any nuisance or interference to the safe movement of vessels".
  They cover the Ouse through York and the lower Foss. Not checked: whether a later byelaw replaced them.
- **Advice against.** The [University of York](https://www.york.ac.uk/students/news/2026/river-safety/) tells students
  York's rivers can be deadly and never to enter the water, especially after drinking. It does not run the river, so it
  is quoted in the guide and is not a `local_advice` notice. No council page found says either way about swimming.
- **Permission** to get in from the bank: no owner's statement found. The page says it is not confirmed.

## 3. Why no Foss spot

No page found says anyone swims in the Foss. It is small, with sluices and a flood barrier at its lower end.

## 4. Position

53.95095, -1.07887: on the OS Open Rivers Ouse link about 30 m below the node where the Foss joins (53.951218,
-1.078764). It is not a surveyed entry point. Nobody has checked the way in on the ground.

## 5. Open-Meteo budget

The spot adds 16 rain cells, at most 178 calls a day. The busiest of the ledgers read for 28 to 31 December was 7,145;
7,145 + 178 = 7,323, under 8,500.

## 6. Data files

- `place_rain_gauges.v1.json` and `getting_there.json`: this spot's entry, by each script's own functions.
- `designations.json`: nothing to add (no designated area within reach).
- `rnags.json`: `null`. The Environment Agency's catchment service returned error 500, so the water body is not placed.
  Re-run `make_rnags.py` when it answers.
- Not made: `amenities.json`, `around_maps.json`, `wildlife.json`. No photo.
- `prototypes/research-lab/lakes/reads.json`: remade, because it records `spots.csv`'s hash.
- The overflow ledger stays the 17 November account.
- `spots.csv` is a watched path for the 2027 evaluation, so the change is listed here; its eligible spots are the frozen
  list in `data/eval2027/spots.csv`, untouched.

## 7. For a human

At Blue Bridge: where people get in and out, any sign, boat traffic, and the flow at the mouth of the Foss.

## 8. York page and level cards

`york/` (`src/dipcast/york_page.py`) puts both rivers on one page, and the Ouse and Foss river pages carry the same
level cards. The visitor's browser reads the levels from the Environment Agency flood-monitoring API (Open Government
Licence v3.0, credited on the page). Castle Mills Sluices (L2471) is left out: it stayed between 7.56 and 7.59 mAOD
over 1 to 31 December. The page quotes the group's sampling average as BBC News reported it on 26 October 2026 (21 weekly rounds from
May, at Blue Bridge); we have not seen the results or the method.

## The plain answer at the top (31 December, second pass)

- york/ and the Ouse's page open with the Viking Recorder in words: the band (the site's own, from the Environment Agency's usual range), rising or falling over six hours, the change since yesterday, the 2.20 m "low-lying land flooding possible" line from the gauge's check-for-flooding page, and any flood alert within 3 km of Blue Bridge.
- Upstream, only the Ure at Boroughbridge is named. Over 1 to 31 December its hourly changes led York's by about six hours (correlation 0.75). The Swale at Crakehill and the Nidd at Skip Bridge led by none. One month is thin evidence, and the page says December.
- We forecast no level here: these gauges were not in the river-level-ahead test. The page links the Agency's 36-hour forecast.
- Blue Bridge's level comes from the Viking Recorder (GAUGE_FROM in build_site.py), not the closer Foss Barrier gauge, which would have called the same water usual.
- Third pass: the words became a picture (level scale with yesterday's mark and the 2.20 m line, direction arrow, Boroughbridge strip, five day tiles), with method behind "How we know this". The Ouse's page opens with it and a photo: Blue Bridge by David Dixon, 3 April 2010, CC BY-SA 2.0, https://www.geograph.org.uk/photo/1790742, re-encoded with metadata removed. Also the place's opening photo.
- Fourth pass: photo replaced by DS Pugh, 30 January 2022 (https://www.geograph.org.uk/photo/7084957, CC BY-SA 2.0); the level is a filled curve of five days over usual, above-usual and flood bands; long text on the Ouse page sits behind taps.
- Before merging: the separate `york/` page was dropped (it mostly repeated the Ouse's page). Where the notes above say york/, only the Ouse's and Foss's pages now carry that work.
- After launch: the Agency took up to 60 s to answer and the build's 4 s gauge lookup timed out. The build now saves the York gauges' readings into the two river pages (york_page.read_saved), drawn at once with their time, and gives Blue Bridge the Viking Recorder's reading where the lookup gave none (fill_level).

## Second York spot: Clifton Ings (approved on 31 December)

`ouse-york-clifton-ings`, 53.9687, -1.1054, on the Ouse about 180 m above Clifton Bridge. The first pin (53.9697, -1.1050) was
about 100 m from the bank. The pin is now on the water beside a path mapped by OpenStreetMap. Nobody has visited it.

- **Swimming happens here.** [YorkMix, June 2024](https://yorkmix.com/man-exposes-himself-to-woman-swimming-in-york-river/)
  reports a person swimming at Clifton Sands, off Water End. A [2018 oral history](https://mycastlegateway.org/2018/03/23/swimming-in-yorks-rivers-an-oral-history-call-for-memories/)
  remembers swimming across the river at Clifton Ings.
- **Way in.** The [Environment Agency's flood works notes](https://consult.environment-agency.gov.uk/yorkshire/yorkfas/user_uploads/clifton-faqs-2022-final-august-22-1.pdf)
  name an entrance to the Ings at Water End and a path along the Ouse.
- **Rules.** The same byelaws as Blue Bridge. No owner's statement found, so permission is not confirmed.
- 156 monitored overflows upstream. No new rain cells, about 5 Open-Meteo calls a day.
- Data: `place_rain_gauges.v1.json` (gauge 05973, as Blue Bridge) and `getting_there.json` entries; `rnags.json` null.
- Needs a local check, not listed: Poppleton (one interview, no named way in), Maddy's Landing and the "Mansion House"
  bend (no public page found; position, access and a second source needed).

