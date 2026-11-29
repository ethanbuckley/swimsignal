# Click-anywhere in Scotland, behind a switch, 29 November 2026

Built off by default. Switching it on is Ethan's decision, after Scotland's Gate B is read (February 2027). Nothing in
this record changes an issued forecast, a frozen file, the Scottish shadow, Gate B or an evaluation window. It is the
fourth next deliverable of the [Scotland trial](SCOTLAND-TRIAL-2026-11.md) (section 5).

Contains Scottish Water data licensed under the Open Government Licence v3.0.

## 1. The switch

`DIPCAST_SCOTLAND_ANYPOINT=1` (`config.SCOTLAND_ANYPOINT`), read as `DIPCAST_SCOTLAND_TRIAL` is. It works only while
the trial is on (`scotland_trial.anypoint_enabled`), and only when the overflow table holds Scottish rows
(`scotland_trial.anypoint_spec`). A missing Scottish Water snapshot leaves none, and tracing Scotland then would read
as no overflow upstream of every Scottish tap. `site.yml` does not pass the variable yet, so the switch cannot be on in production. Switching it on takes two
steps: add `DIPCAST_SCOTLAND_ANYPOINT: ${{ vars.DIPCAST_SCOTLAND_ANYPOINT }}` beside `DIPCAST_SCOTLAND_TRIAL` in
`site.yml`, then set the repository variable to 1.

**Off** (the default), `build_site.write_any_point` makes the call it made before: the table less the trial's rows.
Every click-anywhere file is byte for byte as before for the same inputs. `tests/test_scotland_anypoint.py` checks
this on a small network, for the switch off with the trial off or on, for the switch on with the trial off, and for
both on with no Scottish row. A one-off run on the same inputs also compared origin/main's `write_any_point` and
`build_any_point.py` (3cd3007a) with this branch's: 952 files, the same bytes.

**On**, with the trial on:

1. The trial's Scottish Water rows stay in the click-anywhere table. They are traced, indexed and published as
   England's are, on the same OS Open Rivers network (GB-wide, Open Government Licence v3.0). No new data source.
2. Their rain is read from the shared cache only (`build_any_point.cached_rain`), never fetched by click-anywhere.
3. `overflow_days.json` gains `scotland_trial`: the trial's company and Scotland's map (a, b and the spill model's
   stamp). The page puts the map on those rows' raw chances at every lead, in place of England's lead calibration,
   as `forecast.py` does at the trial's spots.
4. `anypoint.js` traces a tap in Scotland (north of 54 N in the outside-England shape) only while that key is
   present. Wales keeps "England only".

## 2. What a tapped point says

The card is the trial spot's card, marked "Unlisted point: not hand-checked". Each sentence is marked **decided**
(already on the site or in a recorded decision, cited) or **new** (for Ethan's review).

| Case | Words | Status |
|---|---|---|
| River point with a trial overflow upstream | The five days and right now, as at a trial spot. "Scotland: trial forecast" beside the level, as at trial spots. In Not known here, the trial's sentence: "Scotland trial: Scottish Water's overflows, checked against their 2022 to 2025 records and calibrated for Scotland. Emergency overflows are not counted, nor outfalls that are both storm and emergency overflows. Not yet confirmed on live data." | Decided (`levels.js`, `trialWords`, PR #591) |
| The same, added for a tapped point | "At a tapped point: today's spill chances were also confirmed on Scottish Water's 2021 records, a year the model and map had not seen, for the overflows that reported then. The next three days rest on the 2025 check, and the fifth day was not checked. How spills travel down to this point was not checked in Scotland." | New |
| A loch | As a river point, placed on OS's centre line, plus: "No loch outline is loaded for Scotland, so the loch is followed along its centre line." The name is the named loch the tap is on (OpenStreetMap, `names/`), else "Unnamed lake", never the burn OS names the line after | New sentence; the limit is the trial record's (section 3) |
| No trial overflow upstream (on the link, or no square with files near) | No level, no days: "No overflow in the Scotland trial was found within 60 km upstream of this point. Many Scottish overflows have no monitor, so no level is given here." (or "No river or loch near this point has an overflow in the Scotland trial within 60 km upstream. ...") | Second sentence decided ([Scotland plan](SCOTLAND-PLAN-2026-10.md), section 10, decision 2); first new |
| Tidal water (OS form tidalRiver) | "This point is on tidal water. The Scotland trial does not forecast tidal rivers, firths or sea lochs, so it has no forecast here." | New; the abstention is the plan's (section 5.2) |
| Under every Scottish point | SEPA in place of the Environment Agency: the trial's existing "In Scotland, the Scottish Environment Protection Agency publishes bathing water results: ..." | Decided (`anypoint.js`, `OUTSIDE.scotland_trial.see`) |
| An English point whose water comes from a trial overflow (the Tweed at Berwick) | The trial's label and both sentences above, since part of its forecast is the trial's | New |

Missing data is never a clear: a trial row whose cell has no cached forecast under 24 hours old has no rain data, so
its days read "rain unavailable" where it carries over 10% of the weight, as in England. A point with nothing
upstream gets no level, not "No monitored overflow found upstream".

Two things differ from the trial's three loch spots, on purpose. Loch Morlich, with nothing upstream, says England's
"No monitored overflow found upstream"; a tapped point uses the line Ethan decided for Scotland on 4 October. And
the plan's section 5.2 said no level on lochs until task S6; the trial's spots show one, and a tapped loch follows
the spots.

## 3. Open-Meteo calls

Measured offline on 29 November from Scottish Water's cached answer of 4 October (the trial's rows, snapped as the
trial snaps them; no request made): 1,485 Scottish overflows in 320 rain cells (0.1 degrees). 1,308 sit on inland
rivers, 150 on tidal rivers, 15 on canals and 12 on lochs.

- **Switch off: 0 extra calls.** The call is the old one; the test checks no request is made.
- **Switch on: 0 extra calls, by design.** The 320 cells are the Scottish shadow's own. It refreshes each every 6 hours
  on calls already booked as "scotland" (`scottish_shadow.shadow_rain`; `rainfall.planned_day` counts 320 cells),
  about 1,280 a day at most. Click-anywhere reads those files and asks for none. England's requests are unchanged:
  the test checks the same English cells are asked for, in the same order, with the switch on and off.
- **Had click-anywhere fetched them** on its own 12-hour floor, it would add up to 640 calls a day, and they would
  compete for its 300 cells a build. That is why it does not.

The cost of reading from the cache: when the day's ration holds the shadow back (it comes last in a build), a
Scottish cell can pass 24 hours old, and then its overflows have no rain data.

## 4. Size

From the same offline run, the click-anywhere tables and files for the 1,485 Scottish rows alone, on this Mac:

| Measure | Scotland alone |
|---|---|
| Links traced (an overflow within 60 km upstream) | 4,531 |
| Rows in the tables | 54,064 |
| Squares with files north of 54 N | 152, holding 6.9 MB of link index and link files |
| Lochs an overflow reaches | 57 |
| Time | trace 5 s; files 48 s, of which side arms 43 s with no cache |

Squares near the border that England's build already writes grow only by their new records, so 152 squares and
6.9 MB is the most the switch adds to the squares. `overflow_ids.json` and `overflow_days.json` grow by 1,485
overflows. The first build after the switch is set or deleted works out the side arms again, once
(`cached_arm_heads`' key changes).

## 5. What stays off, and why

- The switch, until Ethan decides. Gate B, the live check, has not passed: 3 to 7 days a piece so far, read on or
  after 3 February 2027 ([rule](SCOTLAND-GATE-B-READ-RULE-2026-11.md)). The trial itself is also off.
- Tidal water in Scotland: the plan abstains from it (section 5.2).
- No E. coli estimate at any tapped point, as in England; in Scotland it is not validated either.
- The home page's opening keeps "in Scotland as a trial" (`docs/DESIGN.md`, 8 November). With the switch on, a tap
  in Scotland is forecast, so that note there ("a tap in Scotland is not forecast") would need updating with the
  switch.

## 6. What Ethan decides

1. Whether and when to set the repository variable `DIPCAST_SCOTLAND_ANYPOINT` to `1` (the trial's variable must be
   `1` too). Rollback: delete it; the next build writes the files as before.
2. The new sentences in section 2.
3. Whether a tapped Scottish loch should show a level while the plan's task S6 is open (the trial's loch spots do).

## 7. Not checked

- A real build with the switch on, and the card in a browser: tested on the small network and in the page's own
  functions only.
- The redesign preview (`site/preview/app.js`) shows a point through `AnyPoint.point`; its trial label for a tapped
  point was not checked.
