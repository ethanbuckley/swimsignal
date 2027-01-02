# The app feed

`swimsignal.app-feed`, version 0.1.0. One read-only description of what SwimSignal publishes, shaped for a phone. The web prototype and the SwiftUI project both read it. The live website does not.

`node feed/build-feed.cjs <published data folder> <output folder>` makes it. It fetches nothing. It reads files the site has already published and applies the site's own rules (`levels.js`, `eatoday.js`, `preview/model.js`), so the app cannot give a level or repeat a notice that the website does not.

## Files

| File | What it holds | Size in this snapshot |
| --- | --- | --- |
| `index.json` | Every place in brief: five daily levels, official advice if any, water temperature, river change, overflows discharging now | 91 kB, 10 kB compressed |
| `hours.json` | Hourly wind, gust, wind direction, rain and air for every place, for the map | 334 kB, 71 kB compressed |
| `place/<id>.json` | One place in full | 16 kB, 4 kB compressed on average |
| `find.json` | Towns and postcode districts for search. No personal location is needed | 828 kB, 254 kB compressed |

The first two are enough for My waters, Map and Plan with no signal. A place file is fetched on opening and kept for saved places.

## Rules a reader must follow

1. **Look at `schema` and `version` first.** The same first number means the reader can carry on and ignore fields it does not know. A new first number means it must stop and ask for an update. While the first number is 0, the second number counts as the first.
2. **Never mix kinds.** Every figure says what it is:
   - `official`: a notice or classification from a public body.
   - `measured`: an instrument read it.
   - `reported`: a company's own monitor said it.
   - `forecast`: about a time that has not come.
   - `estimate`: worked out for a time that has come.
   - `calculated`: follows from the date and position, such as sunset.
   - `unknown`: we could not read it.
3. **A level belongs to a whole day.** It is SwimSignal's shown level: the sewage spill forecast, which a water's rating, algae, a recent test or a spill reported today can raise. Call it the risk level, never a level "from sewage spills". Hours carry weather. No reader may spread a level over hours, or interpolate between days.
4. **Official advice goes first** wherever one phrase stands for a place.
5. **Missing is not low.** A day with no `level` has no forecast. An absent `discharging` means there is no current feed, which is not the same as 0. `official` absent from `head` means no notice was read for that place. It does not mean that a public body has said there is none.
6. **Old is called old.** `issued_at` is when the forecast was made, `read_at` when the feed was. After 24 hours a reader drops the readings taken at the time, keeps only the days still to come and says how old they are.
7. **Show `credits`** and each photo's credit. The licences ask for it.

## `index.json`

`schema`, `version`, `issued_at`, `read_at`, `dates` (five days, Europe/London), `credits`, `places`.

Each place (a "head", also repeated inside its own file):

| Field | Meaning |
| --- | --- |
| `id`, `title`, `sub`, `full`, `area` | "Burnsall", on "River Wharfe", in "Yorkshire" |
| `water_kind`, `lat`, `lon` | `river` or `lake`; position in degrees |
| `days[]` | `date` and `level` (`low`, `moderate`, `high`, `very high`, or absent) |
| `every_day` | A sentence, where the place has no daily level at all |
| `official` | Present while a notice is in force: `restricts`, `brief` |
| `water` | `c`, `kind`, `at`, `within` (typical error of an estimate, °C) |
| `river` | `m`, `change_24h_mm`, `band` |
| `discharging` | Overflows reported discharging upstream now |
| `was` | Yesterday's level for today, only if it changed |
| `rating`, `guide`, `photo` | Yearly classification, page on the site, photo id |

## `place/<id>.json`

`head`, then:

| Field | Kind | Meaning |
| --- | --- | --- |
| `days[]` | forecast | `head`, `why[]`, `clears`, `act`: the site's own sentences for the day |
| `official` | official | `title`, `first`, and `items[]` with `line`, `publisher`, `link`, `checked` |
| `gauge` | measured | Station, distance, level, time, `series` (seven days, hourly, millimetres, `null` for a gap). `ahead[]` is a forecast |
| `rain.days[]` | estimate or forecast | `fallen` for days gone, `ahead` for days to come. Never both added together |
| `hourly` | forecast | Aligned lists from `start`, one entry an hour. `coarse_from` is the hour after which the source model steps in longer intervals. `light[]` has sunrise and sunset |
| `upstream[]` | reported | Overflow, company, distance, `status`, `mark` (`spilling`, `quiet`, `unknown`), `feed_at` |
| `compare[]` | measured | Today against the same weeks of earlier years |
| `briefing[]` | mixed | Sentences made by rules. See below |
| `yesterday`, `reliability`, `seasonal`, `facts`, `about`, `photo`, `cold` | | Supporting text and figures, each with its source where it has one |

A **briefing sentence** has `id`, `text`, `relation` (one of the kinds above), `evidence` (`source`, `at`, `what`) and the `values` it used. A reader shows the text as it is and lets the person open the evidence. No sentence names a cause, gives an arrival time or judges whether a swim is safe.

## Times

Instants are ISO 8601 in UTC and may carry microseconds. Dates and clock times (`sunrise`) are Europe/London. Hourly lists step in real hours, so a day has 23 or 25 of them when the clocks change.

## Before this could serve a released app

- The published site build would write it, behind a stable address such as `/app/v1/`, with a shared test that both readers run.
- Change notices and signed push payloads are not in it.
- Whether the hourly weather may be used in a commercial app is not settled. See the licence notes in the roadmap.
