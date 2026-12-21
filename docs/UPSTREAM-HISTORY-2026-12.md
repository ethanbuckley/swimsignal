# What is happening upstream, and how today compares (December 2026)

Two components for a place's page, shown working on five real places. Nothing is on the live site. Screenshots are in
`prototypes/upstream-history-2026-12/screenshots/`.

- **What is happening upstream** draws the rivers above a place with 48 hours of rain, river levels and reported
  storm overflow spills, a clock to move through them, and a replay of the highest water of the last 14 days.
- **How today compares** sets today's level, 30-day rain and, where a sensor is running, water temperature against past
  years. A calendar switches between water temperature, level, rain, reported spills and lab samples.

Code: `prototypes/upstream-history-2026-12/` (the components and a demonstration page) and `scripts/upstream_history/`
(the data). Tests: `tests/site_upstream_history.test.cjs`, `tests/test_upstream_history.py`.

## The five places

| Place | Kind | Upstream view | Level gauges | Rain gauges | Overflows |
|---|---|---|---|---|---|
| Wharfe at Cromwheel, Ilkley | river | yes | 7 | 3 | 16 |
| River Avon, Warleigh Weir | river | yes | 12 of 24 | 8 | 185 |
| River Dart, Spitchwick | river | yes | 1 | 4 | 3 |
| Windermere, Waterhead | lake | yes | 6 | 2 | 4 |
| Combe Martin | coast | no | none | none | none |

Warleigh Weir is the crowded case. Spitchwick is the sparse one: its only gauge misses about a third of its readings.
Combe Martin was chosen because its yearly rating has changed often, so it is not typical of beaches.

A beach has no upstream view because SwimSignal does not trace which rivers and overflows reach a stretch of sea. The
page says that instead of leaving a blank.

## What was there already

| Existing part | What this uses or leaves |
|---|---|
| `src/dipcast/replay.py` and `site/replay.js` (`?replay=1`) | Its reading of the overflow records is reused. Its modelled arrivals are not. |
| `preview/river.js`, one gauge's level | Left as it is. This adds the gauges above it. |
| `rain.js`, `yesterday.js`, `seasonal.py`, `water_season.py`, `spot_scores.py` | Counting rules and committed results reused where they exist. |
| Research Lab, Exhibit 11 (Wharfe storm) | Left as it is. |
| "The river in sequence" (docs/DESIGN.md, 20 December) | It said a single combined view was waiting for other work. This is a proposal for that view. |

## The evidence check

| Claim the page could make | Decision | Why |
|---|---|---|
| Measured level and rain, with times | shown | Read from the gauge. A missing reading stays missing. |
| "Reported a spill" | shown | It is what the company's feed said. It is not a measurement of the water. |
| "No spill reported" | shown only when the feed was running | An offline or unread monitor is "no usable record". |
| When a rise or spill reaches the place | **not shown** | The held-out test of an upstream-gauge notice failed (UPSTREAM-1-TEST-2026-12.md). |
| Any bacterial prediction, or that a place is safe | **not shown** | No evidence supports it. A test searches the words the data produces for such claims. |
| Today's level against the same weeks | shown | At least five years with ten or more days each, and the years are named. |
| Which month is warmest, wettest or highest | shown from five years | With fewer, the page says how few and ranks nothing. |
| Which months have most reported spills | **not ranked yet** | Only two years are complete enough at all four places. |
| Today's sea temperature against past years | **not shown** | The long record and today's figure come from different models and disagreed too often. |
| How the spill forecasts did | shown | Hits, misses and false alarms, all three, from the published scored file. |

No model was trained or tested for this. No sealed or prospective evaluation was opened. The lake temperatures come from
the water temperature determinand only; no E. coli result was requested from the archive.

## Rules worth knowing

- **A moved gauge.** 224 Environment Agency gauges list two level measures, "m" and "mASD", and often only one still
  reports. Taking the first left ten of the twelve gauges above Warleigh Weir empty. The build now takes the first that has readings.
- **A blocked rain gauge.** A gauge that caught under a tenth of the middle of its neighbours, when that was 10 mm or
  more, is marked and left out of totals. Bellever, above the Dart, read 0.8 mm while the other three read 45 to 57 mm.
- **A spill with no known end.** The feeds were read 27 to 40 times in each 48 hours, up to 3.1 hours apart. The
  time between the last report of a spill and the first report of its end is drawn pale and called "not known".
- **On a lake** a distance is "by water", never "upstream", because some rivers enter lower down than the place.
- **One scale for all level rows**, so a small stream's rise looks small beside the river's.
- **One colour, pale to dark, in the calendar.** It means less to more. Risk colours are kept for risk and ratings.

## Sources and licences

| Data | From | Licence |
|---|---|---|
| River and lake level, rain (15-minute and daily) | Environment Agency flood-monitoring and Hydrology services | OGL v3 |
| Water temperature on sampling visits | Environment Agency Water Quality Archive | OGL v3 |
| Lab samples and ratings | Environment Agency | OGL v3 |
| Storm overflow reports | Water companies, National Storm Overflow Hub | CC BY 4.0 |
| Rivers | OS Open Rivers | OGL v3 |
| Rain before each coastal sample | ERA5-Land, Copernicus | CC BY 4.0 |
| Rain before each river sample | Open-Meteo archive | data CC BY 4.0; **see below** |
| Position of places from OpenStreetMap | OpenStreetMap contributors | ODbL 1.0 |

**One open question.** The split of river samples into "after rain" and "after less rain" was made in November with the
Open-Meteo archive (`after_rain_samples.v1.json`). The data is CC BY 4.0, but the free service is for non-commercial use. No
Open-Meteo value is in these files and none was fetched here. Before a commercial release, either settle that use or make
the split again from ERA5-Land, as the coast's already is.

## Checked

- 24 Python tests and 13 Node tests, on the rules and on every saved file.
- Headless Chrome on all five places at 320, 375, 768 and 1,280 px: no sideways scroll, no script error, every button at least
  44 px high. axe-core found no WCAG 2.2 A or AA failure at 375 and 1,280 px.
- Slider and calendar by keyboard, map by tap, play and pause, and reduced motion (six-hour steps, nothing slides).
- The overflow counts equal the committed ones (16, 185, 3 and 4). Scoring the published record again gave the published total,
  297,627 forecasts.

| Speed | Cromwheel | Warleigh Weir |
|---|---|---|
| Scripts and styles, compressed | 23 kB, shared | same |
| 48 hours, compressed | 5.7 kB | 13.7 kB |
| Replay, compressed (load on demand) | 6.4 kB | 14.5 kB |
| History, compressed | 2.3 kB | 1.8 kB |
| First draw, upstream, processor slowed four times | 51 ms | 67 ms |
| First draw, history, the same | 14 ms | 14 ms |
| One step of the clock, middle and 95th percentile | 5 and 8 ms | 6 and 11 ms |

**Not checked.** Safari and Firefox, a real phone, a screen reader, and whether swimmers understand it. The time to build this
for every place is not known: these five took about a minute with the requests already cached, and Warleigh Weir alone took a minute without.

## Known limits

- Today's level is one reading. The past days are the middle of each day's highest and lowest, so a short peak can look higher
  against them than it should.
- The Hydrology archive had no level for November or December 2026 yet, so those squares are hatched.
- "After a wet day" includes rain that fell later in the week. It describes the record and does not isolate the rain.
- A rain gauge counts when the nearest mapped river is one above the place. That stands in for a true catchment outline.
- Overflow positions are the outlets on the feed. Some sit on streams too small for the map to draw.
- Lab samples exist for the bathing season only, so nothing here says what winter water holds.

## Recommended release

1. **First: "How today compares", for places with a level or rain record of five years or more.** Level, 30-day rain, the
   calendar and the list of what is missing. It changes slowly, so one build a day is enough, and it makes no claim
   about today's water.
2. **Then: "What is happening upstream", last 48 hours only, for rivers** with at least one reporting gauge and overflow
   feeds in reach. Start with the four places here and watch the build time and the share of missing records. Test it with a
   few swimmers first. The one thing to learn is whether anyone reads "no spill reported" as "clean".
3. **Later: the replay and the lake version.** The replay needs older readings kept, since the Environment Agency's live
   service holds about four weeks.
4. **Not yet:** the coast's upstream view, any ranking of spill months, "Lab samples after rain" for rivers until the
   licence question is settled, and any arrival time.

## Fitting it to the site

- Load one stylesheet and one script for each part, and give each an empty element. Nothing in `next.css`, `preview.css` or
  `app.js` was changed. Each part needs one line where the place page builds its sections, and nothing else there.
- `--uh-top` is the height of whatever is fixed at the top of the page, so the clock sticks below it.
- Colours come from the site's own variables. The `--uh-` names on `.uh` restyle both parts for a new look.
- The data step belongs in the site build, after the overflow table, and should share its gauge requests with
  `level_history.py`.

Design marks (docs/DESIGN.md's rule). **New:** the river map without tiles, the level rows, the month calendar, "by water"
on a lake. **Already decided:** missing drawn and said, years named, one replay label, no percentage risk, no arrival
time. **Reversing:** none. DESIGN.md itself is unchanged, because another branch is editing it.

## Making the data again

```
DIPCAST_ROOT=<checkout> DIPCAST_STATE=<copy of the state release> DIPCAST_CACHE=<scratch> \
  uv run python scripts/upstream_history/build.py --network river_network.pkl --cache CACHE --out OUT --scored verification_live.csv
```

It needs the river network and the state release that the site build uses, and `verification_live.csv` for the forecast record.
