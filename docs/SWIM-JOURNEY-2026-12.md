# One swim from start to finish (22 December 2026)

How a swimmer picks a day, an hour and a place, compares, watches the swim, shares it, and sees what has changed before
leaving. The code is `src/dipcast/site/preview/journey.js` and `journey.css`, with changes in `app.js`, `hours.js`,
`model.js`, `returning.js` and `share.js`. The rules are tested in `tests/site_swim_journey.test.cjs` and in the browser in
`tests/qa/journeys.mjs` (`whole-swim`, `nothing-near`). It is written on top of `claude/my-waters`, which is on top of
`claude/waterline-polish`.

## The journey as it was

Read in the code and pressed in headless Chromium at 390 and 1280 pixels.

| Step | What was wrong |
|---|---|
| Choosing a time | Plan had no time of day in view. The one inside the folded "Your outing" was dropped when the day changed |
| The hour on a place's page | It lived in the hourly panel alone. It was not in the address, a shared link, a watch or the plan |
| Plan from a place | It replaced the start and the distance the swimmer had chosen with the place itself |
| Back from a place | "All places" went to Home, not to the plan the swimmer came from |
| Comparing | Only on Saved, and with no hour. Places had to be saved first |
| What suits you | Asked on a place's page and Home, and not used on Plan |
| Keeping a choice | Keep plan, Watch this swim, Save and Your outing stood side by side and overlapped |
| Nothing in reach | Near Bude or Great Yarmouth the answer was blank |
| The day bars | They counted places outside the chosen distance. "2 of 2 within reach" could show when none was |

## What was built

1. **One hour.** Plan has a time beside the day. It goes into the plan's address (`when=09`), the place's (`?day=...&hour=09`),
   the map's, a shared link, a calendar entry and a watch. Changing it on the place's page changes the address and the hourly
   panel, and moving the panel changes the page. An hour that is not `00` to `23` is ignored. The day changes and the hour stays.
2. **Weather at that hour on Plan**, one line for each place offered, with whether it matches what the swimmer said suits them.
3. **Up to three side by side**, from Plan. Nothing has to be saved. A fourth takes the place of the last one, and that is said.
4. **"Watch this swim" in place of "Keep plan".** It keeps the place as the plan's choice and watches the day and hour.
5. **What has changed** adds the weather at the hour, on the place's page and on Home.
6. **"Your plan"** goes back to the plan from a place, with the start, the distance and the hour as they were.
7. **Where no forecast place is in reach**, Plan says so, offers the distance that would reach one, and lists official
   bathing waters nearby apart from the forecast places.

## What is kept apart

| | Covers | Source |
|---|---|---|
| Official notice | Until its publisher withdraws it. It comes first | the publisher |
| Sewage pollution risk | The whole of one day. Never an hour | the daily forecast |
| Weather | One hour | `data/hourly/<id>.json` (`docs/HOURLY-CONDITIONS-2026-12.md`) |
| Water level, water temperature | When it was read or worked out, not the day of the swim | gauges and the water temperature estimate |

Picking an hour never changes a pollution level. The comparison names what each row covers, says it is not in order of merit, and has no
score. Places on Plan are not reordered by weather. Where SwimSignal could not read the official advice it says "Not read",
never "none". A watched swim and an outing said "none shown" there before, and now say it was not read.

## When the weather counts as changed

Against the hour's figures when the watch began: wind by 10 km/h, gusts by 15 km/h, air by 3 °C, rain by 1 mm, or rain
starting or stopping where the larger figure is at least 0.3 mm. **These cuts are a choice, not a finding.** They were not
fitted to how far hourly forecasts usually move, so they may prove too quiet or too noisy.

## Where a figure is missing

The line gives the reason: the hour has passed, there is no forecast that far ahead, the file is over a day old, or it could not be
read. Plan's older "morning", "afternoon" and "evening" still open, and show the weather at 09:00, 14:00 and 18:00.

## Checked

In headless Chromium at 390 and 1280 pixels, on the forecast of 22 December 2026 unless it says otherwise.

| Case | Place | Result |
|---|---|---|
| Lake | Windermere, Saturday 09:00, within 20 miles | Plan, compare three, watch, place, new hour, back to the plan |
| River | Oxford, within 10 miles | An hour, its weather, a place offered |
| Coast, official-only | Bude, Great Yarmouth | No forecast place in reach is said. Official waters are listed apart |
| No pollution forecast | Cotswold Country Park | The missing level is said. The day can still be watched |
| Active advice against swimming | Frensham | Listed apart, never offered. Its watch gives the advice first |
| Weather missing, hour passed | The test fixture, and today at a past hour | The reason is given |
| Old link | A day no longer in the forecast | Said, and today is shown |

## Not done, or not known

- Official bathing waters without a SwimSignal page cannot be compared or watched. They link to their official page.
- A notification covers the forecast level and the official notice. A change in the weather is shown on the page, not sent.
- A watch lives in one browser. A shared link carries the place, day and hour, not the watch.
- Not checked in Safari, on a real phone or with a screen reader.
