# The upstream explorer (December 2026)

A map of the rivers above a place, with a clock. Rain, river levels and reported storm overflow spills change on the map
as the clock moves. It has two periods: the latest 48 hours, and the 48 hours around the highest water of the last 14 days.

It is an experiment and it is off. `DIPCAST_UPSTREAM_EXPLORER=1` makes a build publish it at `/upstream-explorer/`. Nothing links
to it, it asks search engines not to list it, and it opens with "A trial, not a live page". It holds four saved places, read on
21 December 2026: the Wharfe at Cromwheel, the Avon at Warleigh Weir, the Dart at Spitchwick and Windermere at Waterhead.

Code: `src/dipcast/site/upstream-explorer/`. It uses the reading rules in `prototypes/upstream-history-2026-12/upstream.js`
and the saved data beside them (docs/UPSTREAM-HISTORY-2026-12.md). Tests: `tests/site_upstream_explorer.test.cjs`,
`tests/test_upstream_explorer.py`.

## What it says, and what it does not

| On the page | What it means |
|---|---|
| A blue glow at a rain gauge | Rain measured there in the last hour. The glow is not an area of rain. |
| A river drawn wide and pale | The level at the gauge on that stretch, against the typical range the Environment Agency gives for that gauge. |
| A dashed river | No gauge speaks for that stretch. |
| A filled orange mark | The company's feed said this overflow was spilling. |
| A dashed orange ring | It spilled, and the end is not known. |
| A dashed grey ring | No usable record at that time. It does not mean no spill. |

- **Nothing travels along a river.** A moving line would read as pollution on its way, and the held-out test of an
  upstream-gauge notice failed (UPSTREAM-1-TEST-2026-12.md). A test looks for arrival words in what the page writes.
- **No verdict on the water.** The page says that a spill upstream may never reach the place, and that a river with no
  reported spill can still carry pollution.
- **Each river stretch is on its own scale.** A small stream at the top of its typical range looks as wide as a
  large river at the top of its own. The level in metres is given when a gauge is tapped.

## Speed

Headless Chrome with the processor slowed four times, on the four places.

| | |
|---|---|
| Script and style, compressed | 11 kB and 3.4 kB, plus the shared reading rules |
| Opening, data already there | 58 to 328 ms |
| One step of the clock | 5 to 15 ms, 95th percentile 20 ms or less |
| Playback | 34 to 47 frames a second |

With reduced motion set, playback moves six hours at a time.

## Data coverage

Counted on 21 December 2026 for the 122 places in England then on the site. This counts what is installed above each place. It
does not count how many of the gauges and monitors were working in a given 48 hours.

| | Rivers, 85 places | Lakes, 37 places |
|---|---|---|
| At least one level gauge | 73 | 16 |
| At least one rain gauge | 70 | 20 |
| At least one overflow on a feed being read | 68 | 20 |
| All three | 64 | 14 |
| None of them | 11 | 14 |

- So 78 places could have a full map, and 25 would have nothing to draw. The rest would have part of one.
- A middle river place has 5 level gauges, 3 rain gauges and 14 overflows above it. Warleigh Weir has the most overflows, 185.
- Three of the lakes are on no mapped river, so nothing can be traced to them. They are counted in "None of them".
- 20 river places have more level gauges than the map shows, which is 12 at most.
- Scotland was not counted. The level and rain gauges here are the Environment Agency's.

## What has to be built before it can be live

The four saved places took the build one request for each gauge. Doing that for every place at each build would pass the
Environment Agency's request limit, which answered "too many requests" during this work. The build already asks for every
gauge's latest reading in one request. Keeping those answers for 48 hours would give the map its levels with no new
requests. The same needs checking for rain. This is not built, and its gaps would depend on how often the build runs.

## Checked

- Chrome at 320, 375, 768 and 1,280 px on the four places: no sideways scroll, no script error, no button under 44 px.
- axe-core found no failure. It could not judge the contrast of text over the map, so that was looked at by eye.
- By keyboard, by tap, and with reduced motion.

**Not checked.** Safari, Firefox, a real phone and a screen reader. No swimmer has been asked what they think it says.

## To review before it is turned on

1. **Interpretation.** Show it to a few swimmers and ask what it tells them. If they answer "the pollution will get here
   at", or "it is clean", the drawing has failed.
2. **Performance** on a mid-range phone.
3. **Coverage.** Decide the least a place needs before it gets a map. A map with no working gauges and an unread feed looks calm,
   and that would mislead. A sensible least is one level gauge, one rain gauge and a feed that is being read.
