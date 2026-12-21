# Behind this forecast: the evidence at one spot (21 December 2026)

A prototype and an exploratory reading of data already published. It changes no forecast, rule, preregistered
read or live page. May to September 2027, the window of the 2027 primary evaluation, is left out by the code.

## In short

- A swimmer can be shown, for one spot, what was measured, what is forecast, how old each item is and what is
  missing. All of that is in the data the site already publishes.
- A swimmer mostly **cannot** yet be told how good the forecast is at that spot. Of 90 spots with a record, 2
  have enough High risk days to compare the forecast with a simple average. At both, the difference is not
  clear either way.
- So the component shows counts, and says when they are too few. It gives no confidence score.

## What the site already has

| Already live | What it gives | What it does not give |
| --- | --- | --- |
| "What the level rests on" (`evidence.js`) | Overflows, rain, rating, algae, lab sample, each with age and source; gaps | No label for measured against forecast; no official advice row; no river level |
| "How the forecast has done here" (`spotscores.js`) | Hits, misses and false alarms summed over the spot's upstream overflows | No simple reference to beat; no uncertainty; each spill counts once per forecast made for it |
| Accuracy page, "How the level itself has done" | The spot level scored against a long-run average, all spots pooled | Nothing for one spot |
| The line under each Plan row (`evidenceCompanyLine`) | The share of spills warned of at the water company | It is company-wide, shown beside one spot |
| "Since the last update" (`since.js`, only with `?why=1`) | What changed in the inputs | Off by default |

The component reuses the first and last. It does not rewrite their rules.

## The component

`prototypes/forecast-evidence-2026-12/behind.js`. `demo.html` beside it shows five real places from the update
of 21 December, three made-up failures (feed down with missing rain and no sample; a 9-hour-old page with no
record file; a failed forecast) and one Welsh estuary with official information and no forecast.

Each row has a kind: **measured** (a gauge, a lab sample, an algae check), **reported** (monitors, official
notices), **forecast** (rain) or **estimate** (the bacteria figure). A missing item keeps its row. Official advice
that has not been read says "has not checked", never that there is none.

## The reliability section (second step, 21 December)

The component is now titled "How reliable is this forecast?". It opens with this spot's past forecasts: how many
were checked, and, only with at least 10 High risk days and 10 other days, how many were warned of, missed and
false alarms. Otherwise it says there are not enough past days. At lead 1 that gives counts at 4 of 90 spots.
The comparisons with simple averages below are development results and are not shown in it. Below them come the
evidence table and "What we don't know". To publish: add `record.py` to the build and place the section on the
spot page in place of the "How the forecast has done here" tile.

## Can the record at one spot be judged?

**Question.** For one spot, did past forecasts of High risk match what then happened, and did they do better than
something simple?

**Data.** The published `data/verification_spots_live.csv`, target days 13 October to 20 December 2026. "What
happened" is the same spill index worked out from the discharges the overflow monitors reported, moved
downstream by the model's travel times. It is not a water sample, so it says nothing about bacteria.

**Method** (`scripts/forecast_evidence/record.py`). Per spot and lead: days checked, days that reached High risk,
separate runs of such days ("spells"), hits, misses and false alarms. A comparison is made only with at least 10
High days, 10 other days and 5 spells. The first two follow the site's existing rule of 10. I added the spells
rule after seeing the counts. The comparison is the mean squared error of the index against two references: the
overflows' long-run rate for the month, and the value observed on the last whole day before the forecast was
issued. The 90% interval resamples whole weeks, because wet days come in runs.

**Result, forecasts made the day before (lead 1).**

| Spots | Count |
| --- | --- |
| No day could be checked | 14 |
| Checked, but no High day | 37 |
| Some High days, too few to compare | 37 |
| Enough to compare | 2 |

Leads 0 to 4 give the same 2 comparable spots. At Friars Meadow on the Stour, 11 High days in 6 spells: the
forecast said High on 2, and on no other day. Its error was smaller than both references, but the 90% intervals
include zero. The existing tile's overflow-by-overflow figures for the same spot also show few hits (4 of 153
forecasts of a spill).

**Limits, which are large.**

- **The checked days are not a fair sample.** Half of the day-before High forecasts (51%) fall between 2 November
  and 6 December, when under 3% of spot-days could be checked. Builds, which poll the feeds, ran too rarely
  ([BUILD-CADENCE-2026-12](BUILD-CADENCE-2026-12.md)). Overall a High forecast was checked 20% of the time,
  another forecast 34%.
- Autumn and early winter only. Nothing here speaks to the bathing season.
- With 5 or 6 weeks of data, the resampled intervals are rough and probably too narrow.
- The long-run reference comes from annual spill returns, not from this spot's days.
- The model version changed during the window. Days from different versions are pooled within a spot.

**What would change the answer.** More checked wet days. The number of spots that pass should be counted again
after the winter, on the same rule.

## Recommendations

1. **Use the component's table and "What we don't know" list** in the redesign's place page, in place of "What the
   level rests on". This needs no new data.
2. **At one spot, show counts, not percentages**, and missed days and false alarms only from 10 High days.
3. **Reword or drop the company-wide line under Plan rows.** It is accurate as worded, but a reader can take it as
   the record of that spot. This would reverse a decision recorded in DESIGN.md, so it needs the owner's approval.
4. **Keep build frequency up.** Without polls there is nothing to check a forecast against, at any spot.
5. Take official advice states from PR 1103 once it merges, in the official advice row.

## Wiring it in (for the redesign owner)

- Load `behind.js` after `levels.js`, `evidence.js` and `eatoday.js`.
- Publish the record: run `record.py` on the built `verification_spots_live.csv` in the build, writing
  `data/spot_record.json`. It is not in the build now; `record.json` here is a snapshot.
- Call `behindHTML(behindModel(spot, { generatedAt, now, record, changes }))`, where `changes` is `lastParts(...)`
  from `since.js` or null. The demo's stylesheet is a placeholder, not the site's tokens.

## Not done

- Not in the live page, the build or the service worker.
- No Safari, screen reader or real-person check. Chromium at 375 px only.
- Official-only places were tried with Wales data only, not the Scottish or Irish lists.
- There is no coastal forecast to test. Coastal places are official-information-only.
- River and lake temperature are left to their own tiles.

## Run it

```
python scripts/forecast_evidence/record.py verification_spots_live.csv record.json
node prototypes/forecast-evidence-2026-12/demo.cjs <folder with spots.json, wales.json, since-last.json> record.json demo.html
```
The inputs are public files under https://swimsignal.co.uk/data/.
