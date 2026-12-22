# How today compares, on a place's page (December 2026)

A section on a place's page that sets three measurements against the same gauge's own past: the level now, the rain of
the last 30 days and the water temperature. Under it, a calendar of past months opens when asked for. It follows the
demonstration in `prototypes/upstream-history-2026-12/` and keeps its rules.

It is not a forecast, sets no level, colour or alert, and says nothing about whether the water is clean or safe.

## What is where

| Part | File |
| --- | --- |
| The rules and each place's figures | `src/dipcast/place_past.py` |
| One value a day for each gauge, 2006 to 2026 | `data/processed/place_past.v1.json.gz`, made by `scripts/make_place_past.py` |
| The section and the calendar | `src/dipcast/site/preview/howtoday.js`, `howtoday.css` |
| In a place's file | `how_today` in `data/spot/<id>.json` |
| The calendar's months | `data/past/<id>.json`, read only when the calendar is opened |
| Tests | `tests/test_place_past.py`, `tests/site_howtoday.test.cjs` |

`app.js` gains three small things: the slot after "In the water", the call that wires it, and a test in `seasonOne` that
leaves out the two older season tiles (water temperature, lake level) where this section already says the same.

## Rules

Already decided, and kept as they were:

- "The same weeks" are 15 days either side of the date. A year counts with 10 of those days, and there is no comparison
  with fewer than 5 years. The year being compared is never in its own baseline.
- Three words, from the 10th and 90th percentiles. The years are named. "Usual" and "normal" are not said.
- The water temperature keeps the frozen baseline and the word of `water_temp_usual.v1.json` (3 years or more), and a lake
  level keeps that of `lake_level_usual.v1.json`.
- A missing reading is a gap. Rain may miss 2 of its 30 days, in this year or a past one, and no more.
- Months are ranked only from 5 years of them. The month still running has no rain total.

New here:

- **A gauge that moves a lot within a day is left out.** The reading now is one moment, and the past is each day's middle
  level. Where a level moves within an ordinary day by more than a quarter of its whole spread (10th to 90th percentile),
  one moment cannot fairly be set against a day. Tidal gauges are left out for the same reason. On most rivers the daily
  movement is under a tenth of the spread.
- **The two records must agree.** The page's reading and the long record come from two Environment Agency services. A
  gauge is kept only where both gave the same level at the same moment, within 2 cm.
- **A rain total the Environment Agency marks incomplete is left out.** The newest day usually is, and part of a day
  would read as a dry one. So the 30 days end two or three days before today, and the page gives the date.
- **Rain is ranked, not given a word.** "Wetter than 11 of 14 years" needs no key.
- **What cannot be compared is named in the open**, with "That is a gap, not a good sign."

## Left out, and why

- **Lab samples after rain.** The river version was made with Open-Meteo's free archive, whose terms are for
  non-commercial use. It stays out until that is settled or it is remade from another source.
- **Reported spills by month.** "The record here" already shows them on the same page.
- **Sea temperature.** The two sources differ by more than 1 °C too often to compare.
- **A lake's temperature today.** The page's figure for most lakes is an estimate, and an estimate is not set against
  measurements. The calendar shows the readings from past sampling visits where a lake has 5 years of them.
- **Scotland.** The Environment Agency's records stop near the border. SEPA's were not looked at.

## Coverage

Counted on 21 December 2026 against the 142 places then on the site, 122 of them in England.

| | Places | Gauges or sensors |
|---|---|---|
| At least one comparison | 108 | |
| River or lake level | 67 | 52 |
| 30 days of rain | 93 | 62 |
| Water temperature | 6 | 4 |

- 107 of the 108 are in England. The other is Kelso, whose level gauge belongs to the Environment Agency.
- 18 of the 70 level gauges the page uses in England are not in the file. 12 are not in the Hydrology record under the same
  measure. 3 move too much within a day (Farmoor, Reading and Trowlock). For 3 no matching moments could be found.
- The nearest rain gauge must be within 10 km, hold a usable 30-day total for these weeks in 10 past years, and have a
  usable total now. Where no gauge has 10 years, 5 are enough. 29 places in England have none.
- The other 34 places show nothing new. The page keeps the older season tile where it had one.
- `how_today` adds about 630 bytes to a place's file. The calendars are separate files of 6.4 kB at most, about 370 kB in
  all, and a page asks for one only when the calendar is opened.

## The daily step

The build reads the committed file and works out every place in under a second. It asks the Hydrology API for the days
since, for all gauges together, 25 to a request, at most once every 12 hours. The answers are kept in the build's cache.
If a request fails, the last answers stay and the next build asks again. If the service is down for more than five days,
the rain comparison goes and the level stays, because its past is in the committed file.

The Environment Agency's service answered "too many requests" while the long records were being fetched one gauge at a
time. That is why the past is a committed file and not something each build asks for.

## Limits

- Twenty years is a short record. For a gauge that opened later it is shorter, and the page says which years it has.
- A river gauge can be some kilometres from the place, and the page says how far.
- Rivers change: a weir removed or a channel dredged moves the level for the same flow. This was not checked gauge by gauge.
- The newest readings have not been checked by the Environment Agency.
- The committed file ends on the day it was made. The days after it live in the build's cache, and a lost cache is asked
  for again from that day. Remake the file once a year.
