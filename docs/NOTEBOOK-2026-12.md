# Community water-health notebook (December 2026)

**Stage: prototype built, in PR [ethanbuckley/swimsignal#1067](https://github.com/ethanbuckley/swimsignal/pull/1067).**
Pages: `notebook/` (the groups) and `notebook/<group>/` (one group's timeline). Code: `src/dipcast/notebook.py`,
`src/dipcast/notebook_windows.py`, `src/dipcast/site/notebook.js`, `scripts/notebook/context.py`. Tests:
`tests/test_notebook.py`, `tests/test_notebook_windows.py`, `tests/site_notebook.test.cjs`.

## What it is

One page per river group whose results SwimSignal already republishes under the group's open licence
(`data/group-samples/`: iWharfe citizen science, OGL; Friends of the Dart, CC BY 4.0). Each page shows every published
result by sampling day, newest first, folded by year: the points, the counts as published (with "<" and ">"), how
they were tested and by whom, a link to the group's record where it gives one, and the river level and rain from one
Environment Agency gauge of each around that day. A section lists what the data does not say. River pages link to
the page for a river the group samples (`notebook/index.json`).

It costs nothing to run: static pages written by the existing build from files already in the repository or the
build. The river level and rain were fetched once (four requests) and committed.

## The rain and river level windows

The EA's daily values are "water days" of 09:00 to 09:00 GMT, and its timestamps are GMT all year. Checked on
20 December 2026 against the 15-minute series:

| Check | Evidence |
|---|---|
| A rain total timestamped 09:00 on D covers 09:00 GMT D to 09:00 GMT D+1 | Grimwith, 19 and 20 Jan 2021: 39.4 and 26.4 mm against 39.8 and 26.0 mm summed from 09:00 |
| The same in summer, so not 09:00 BST | Grimwith, July 2021: 28 and 30 Jul match from 09:00 (13.2, 6.0 mm), not from 08:00 (12.2, 7.0) |
| Timestamps are not UK local time | 96 readings on both clock-change days of 2021, including 01:00 to 02:00 on 28 March, an hour UK clocks skip |
| A daily maximum level is timestamped at the moment of the maximum, on the same 09:00 GMT days | Ilkley, 19 to 22 Jan 2021: all four maxima match a 09:00 start; two share the date 20 Jan |

So each value is filed under the water day its timestamp falls in, never under the API's date field.

Two windows are kept apart (`notebook_windows.py`, boundary tests in `tests/test_notebook_windows.py`):

- **Before the sampling day**: the latest water days that end by a cutoff. The cutoff is the sample time when a group
  gives one, else 00:00 UK time on the sampling day (00:00 GMT in winter, 23:00 GMT the day before in summer). No
  result in either group gives a time, so every "before" window ends at 09:00 GMT the day before sampling. This
  leaves out up to about a day and a half of rain just before a sample, rather than risk counting rain after it.
- **Around the sampling day**: the water days labelled D-1 and D, 09:00 GMT the day before to 09:00 GMT the day
  after, which hold the whole UK sampling day in both seasons. Labelled on the page "may include rain and river after
  the sample". Descriptive only; never used as a value before the sample.

A first version (not published) took the 48 hours "before the sampling day" as the totals dated D-2 and D-1, which end
at 09:00 GMT on the sampling day and so may include rain after a sample taken earlier that day. Ethan caught it on
20 December; the rule above replaced it before any page was written.

Missing is said, never zero: "no value from the EA" for a day with none, "not published by the EA yet" after the last
quality-checked day (checked data comes months after measurement). The level's place in its record is descriptive:
"higher than N% of the daily highs from <first> to <last>", the period fetched.

Limits: one gauge of each for every point, so a tributary or tidal point (Bow Creek on the Dart) gets the main
river's gauge; this is said under the page. The gauges were chosen by hand (`scripts/notebook/context.py`, with the
reason for each). Nothing here is a model, a threshold or a judgement of the water.

## Notes, and what "local" means

A reader can add dated notes. They are kept in the browser's local storage on that device only
(`swimsignal.notebook.v1.<group>`). They are not sent to SwimSignal, not shared with the group, and not backed up. The
page says this above the form. Export writes a JSON file; import adds a file's notes, skipping ones already there and
refusing a file for another group. A browser that keeps no data gets a plain message instead of the form.

## What group sharing would need (not built)

The brief allows a shared service only with the right authorisation and support. None of it exists, so the page says
sharing is not built. To make it real:

1. A group that asks for it, and agrees who may write and read, and who owns the notes (Ethan to approach; no contact
   has been made).
2. Sign-in and roles (group admin, member, reader), and a way to remove a member.
3. A store someone runs: the free tiers available (a Cloudflare D1 or KV store beside the existing Workers) would need
   checking for limits, backups and cost before use; nothing new is set up.
4. A privacy notice and consent for any personal data in notes (names, photos, places), retention and deletion rules.
5. Moderation: reporting, hiding and an owner who acts on reports, with a response time.
6. Export of a group's notes for the group, so the data stays theirs.

## Checked

Both group pages and the index rendered from the live build's files of 20 December at 375 and 1,440 px: no sideways
scroll, no script error. Adding a note, export, import into an emptied browser and a repeat import (skipped) worked in
Chromium. Screenshots in `docs/notebook-2026-12/`. **Not checked:** Safari, a screen reader, a real phone, a group with
times of day.
