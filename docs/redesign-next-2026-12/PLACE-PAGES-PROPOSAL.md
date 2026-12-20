# Place pages in the next look: a proposal (19 December 2026)

A proposal only. Nothing here is built. It follows Ethan's review of #1051: "Begin a separate design proposal for place
pages using the same visual language", keeping alerts, the journal, sharing and postcode search. Each item is marked
**new**, **already decided** (with where) or **reversing** (with why), as AGENTS.md asks.

## What the page is for

One question first: can I swim here on the day I picked, and why. Everything else (getting there, the record, the
research) is reference you open when you want it.

## Order on a phone (375 px)

1. **Photo, edge to edge, with Back and Save on it** (**already decided**, DESIGN.md "A spot's page: the place first",
   11 Nov, and its 140 px height from 1 Dec). Same photo the map card and Plan now use.
2. **Official advice, in full, above everything else** when there is any (**already decided**: a material warning is
   never in a secondary menu). Same `nxNotice` block as Plan and the map card, so it reads the same on every screen.
3. **Name, kind of water, the level on the day shown** (**already decided**, 11 Nov order). The level as the same
   badge the other three tabs use (**new** styling only).
4. **The five days as the map card's cells**: five equal 44 px buttons with the level under each date (**new**: today
   it is `dayTabsHtml`'s tab row). The day picked comes from the link and goes back out to Map and Plan, as the second
   pass does (**already decided** in #1051).
5. **One reason, worded as nxWhy does** (**new** here; the spill explanation is in the next look only so far).
6. **Actions in one row**: Alerts, Share, Log a swim (**new** grouping). Alerts opens the existing alert sheet. Share
   opens a sheet with "as a picture" and "as text" (today two buttons in the answer). Log a swim opens the journal entry.
   Nothing removed.
7. **Conditions tiles** (water temperature, river level, tide, waves where they exist) as a two-column grid of the
   Saved cards' style (**new** look, same `condsHtml` content).
8. **Folded sections**, one row each, opening sheets as now (**already decided**, 8 Dec clutter cut): Why this level
   (behind, upstream), The record here, Bathing water samples, Getting there, Toilets and access, After a swim,
   Outdoors nearby, Your swims here, What swimmers say. The rows get the Saved "For these places" list style
   (**new** look only).
9. Footer and the four-tab bar.

## Wider screens

From 1,100 px: photo and answer on the left (photo 440 px, as decided 1 Nov / 11 Nov), and on the right the five days,
conditions, actions and folded rows (**already decided** split; the right column's contents are **new**).

## Kept exactly

- Every `?day=`, `#tested`, `#record` and other deep link, and the build's prerendered copy (`prerender_spots.js`).
  The next look would only restyle the live-drawn page.
- Postcode and point pages ("This point", no record) keep their own wording.
- The "This link was for ..." notice when a linked day has gone.

## Open questions for Ethan

1. Should Log a swim sit in the action row, or stay inside "Your swims here" (it was moved out of the way on 17 Nov,
   DESIGN.md "Saved and the journal, less in the way")? Putting it in the row would partly **reverse** that.
2. Is a single Share sheet acceptable, or do you want both share buttons visible as now?
3. Conditions above or below the folded "Why this level"?

## Next step if approved

Build it behind `?ui=next` on its own branch, with the same screenshot set (four widths, warning and missing-day
states) and smoke cases for the advice block, the day carried in and out, and every folded section still reachable
by keyboard.

## Working preview (20 December 2026)

Built on `claude/place-next-preview`, off for everyone. Turn it on in one browser with `?place=next` on any place's
address, and off again with `?place=current`. The build's prerendered place pages never draw it.

What differs from the proposal:

- **Readings apart from forecasts** (**new**): each condition tile says what it is. "Reading" (a gauge, a turbidity
  sensor, a water thermometer) has a solid left edge as well as the word. "Forecast", "Estimate" and "Fallen and
  forecast" have the word only. Daylight has none.
- **The dated forecast** (**new** wording): the answer opens "Forecast for Today, Sunday 20 December · Issued 01:26",
  before the level.
- **Less text** (**new**, narrowed after a review on 20 December 2026): only the other reasons and when it clears
  are under "More about this level". Everything else the current answer says stays in view: the lead ("Live sewage
  spill status not known"), "modelled, not from live readings", the whole action at every level (including the plain
  one at low risk and on a day with no data), that official advice is separate, the notes (other risks, Wales,
  trials), the river-high hazard and "Today's official advice was not checked". The first version folded all of
  these, which hid material words.
- **Kept after the same review**: "The place" (rating, the EA algae check, flood alerts, the Thames stream line
  including "unavailable") is the first row under Around here, as a folded row like the current page's. The lake
  satellite lines (DIPCAST_LAKE_SAT, DIPCAST_LAKE_SATVIEW) are under the conditions. River cloudiness is marked a
  reading only when the sensor has a current word.
- **Preview label**: while it is off by default the page opens with "Preview. A new layout for this page, not the
  default yet." and a link back that keeps the day and section. `PN_DEFAULT` in `app.js` is the switch.
- **Actions** (**new**): Share (a sheet: picture, text, link, calendar), Log a swim (jumps to Your swims), Plan. The
  row is the same at every level. Alerts stay where the current page has them, under the answer, and appear only when
  the level is moderate or higher (Ethan, 20 December 2026). This differs from the proposal, which put Alerts in the
  row.
- **Groups** (**new**, headings decided by Ethan 20 December 2026): the folded rows are in four groups with short
  visible headings and no other text: Why this level, History, Around here, Swimmers. Each row's own title under a
  heading is one step smaller (18 px), so the group reads as the heading. "History" rather than "The record here",
  because a row of that name sits under it.
- **Wide screens** (**already decided** split): from 1,100 px the photo, advice, name, answer and actions on the
  left (440 px); conditions, chart, rain and the folded rows on the right.

Screenshots in `place-preview/`, each at 375 px and 1,440 px, current and next: Ilkley (high risk, official advice
not checked today) and Waterhead from the live data of 20 December 01:26; River Avon, Barton Farm Country Park,
Bradford on Avon (the longest name, very high risk) from the same data; and two states from an edited copy of
19 December's data (official notice at Waterhead, two days removed at Rydal), named `-edited`. `ilkley-*-next-groups`
shows the group headings.
