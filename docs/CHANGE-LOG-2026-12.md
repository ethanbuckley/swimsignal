# A log of what the sources change (26 Dec 2026)

A draft. Ethan chose on 25 December to keep a log of data changes from each normal build, after the launch. Ethan approves the final
change before it merges. It should not go in before Wednesday 30 December 2026.

Code: `src/dipcast/change_log.py`, one step at the end of `scripts/build_site.py` `build()`, one line in
`src/dipcast/jobs.py`, and the state upload in `.github/workflows/site.yml`. Tests: `tests/test_change_log.py`.

## Why

A source shows its newest version of a figure, and our own stores do the same. The Environment Agency corrects its newest days
of rain and level, and the new figure replaces the old one. A lab result has a sample time, but nothing records the day it first
appeared. So we cannot show later what we knew on a given day.

## What it holds

One row each time a figure is new, changed or gone since the last build. A row has the time we saw it, the place or gauge, the
day or sample it is about, the old value, the new value and the source. A "check" row records each time a source was asked, so
"nothing new" and "not asked" stay apart.

| File, one a month | Holds | Terms |
| --- | --- | --- |
| `changes-samples-YYYY-MM.parquet` | E. coli samples at the inland bathing waters | Open Government Licence v3.0 |
| `changes-gauges-YYYY-MM.parquet` | Daily rain and water temperature at the "How today compares" gauges | Open Government Licence v3.0 |
| `changes-levels-YYYY-MM.parquet` | The same gauges' daily lowest and highest level | Open Government Licence v3.0 |
| `changes-spills-YYYY-MM.parquet` | A spill's start or stop time that a company gave, then gave again as another time | CC BY 4.0 |

**Both licences allow this copy, with credit.** The `state` release already carries these two sources' data, and its notes
already give both credits. No forecast rain is in the log, because the terms for keeping Open-Meteo's figures are not settled.
Nothing from Scotland, Wales or Ireland is in it.

## Where it is kept

In the build's state folder, so in the Actions cache and in this repository's `state` release. **That release is public. Anyone can
download the log.** It holds public measurements and nothing about visitors.

## How big it grows

Under 1 MB a year. This was measured with the 170 real gauge series over 30 made-up daily builds, in which every gauge's newest day was
corrected once. That gave 55 KB, or about 0.7 MB a year. The 720 samples of 2026 take 11 KB. The state release is about 970 MB.
If one set ever passes 25 MB it stops growing and the build log says so.

## What it costs a build

- **Requests:** none. It reads files the build has already written. A test refuses any connection.
- **Time:** 0.1 seconds at the start and about 0.6 seconds after 11 months, on a test machine.
- **Failure:** every step catches its own errors, says so in the build log and lets the build go on. A log file that cannot be
  read is left alone, because starting again would call old figures new. A crash of Python itself, or the build running out of time, would not be caught.
- **Visitors:** see no difference. Nothing is written to the site.

## Limits

- **The past is lost.** Figures already there on the first run are marked "held". Nobody knows when they first appeared.
- **Seen, not published.** `seen_at` is when our build found a figure. The gauges are asked about twice a day and the samples once
  a day, so the figure appeared at some time since the last check.
- **A change is not always a correction.** The newest day may be part of a day at first. A spill that "stops" later may be one that
  carried on.
- **Withdrawn gauge days do not show.** The gauge store keeps a day it was once given, even if the source later marks it suspect.
- **Only what the build keeps.** The 15-minute levels are not covered, because each reading is asked for once.
- **A lost cache** falls back to the release copy, up to about 12 hours old. Rows in between are found again with a later `seen_at`.
- Keeping a figure here does not open it for research. Any test period that is closed stays closed.

## To undo

Revert the commit. The files already written do no harm and can be deleted from the release.
