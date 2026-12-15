# Forecast verification archive, 15 December 2026

Ethan's plan of 15 December, section 7 and phase one items 1 and 2: a central archive with one record per issued
forecast, prospective logging of the horizons history cannot answer, and a log of how late the live spill feeds
report. Sealed evaluation outcomes stay out of development reports. Nothing here changes an issued forecast, a frozen
window, a preregistered read or anything a swimmer sees. Cost: £0. It uses the state folder the build already keeps
(Actions cache and the `state` release) and makes no new paid or account-based request.

## What was built

| Part | Where | What it does |
|---|---|---|
| Archive | `src/dipcast/verification_archive.py`, `state/verification_archive.duckdb` | One record per issued forecast, copied from the tables that already log them. Never edits a source table |
| Forecast register | `data/research/verification/forecasts.v1.json` | What each archived forecast is, its baseline, how it is verified, and whether its horizons can be backtested |
| Seals | `data/research/verification/seals.v1.json` | The preregistered reads whose outcomes the archive must not score early |
| Sealed store | `state/verification_sealed.duckdb` | Outcomes for seals in "archive" mode. Only `sealed_read()` opens it, once, on or after the read date. No seal uses it yet |
| Development report | `state/verification_report.json`, rewritten each build | Unsealed records only, with sealed counts beside them |
| Published lake ranges | `lake_range.log_published`, table `published_lake_range_v1` in the state database | Each lake spot's published range, exactly as the page shows it |
| Spill feed delays | `src/dipcast/spill_feed_delay.py`, table `log_spill_feed_delay_v2` in the state database (v1 superseded, see below) | One row per spill start or stop that is new in a poll: the feed's own event time, the record's stamp, and when SwimSignal first saw it |

The build calls `verification_archive.run()` once per build, beside the gauge feed delay log. The live poll
(`jobs.refresh_all`) calls `spill_feed_delay.log_poll()` before it replaces the last snapshot. Neither can stop a build
or a poll. `site.yml` now also uploads the two archive files to the `state` release.

## The record

| Field | Meaning |
|---|---|
| `forecast` | A key in the forecast register, such as `ecoli_gt900` or `sea_temp` |
| `location_id` | A bathing water id where the place is one, else the spot id, gauge or coordinates |
| `issued_at`, `issue_day` | The source's own issue time, never reconstructed. UK day |
| `valid_day`, `lead_days` | The day the forecast is for, and days ahead |
| `model_version` | The version stamp the source logged |
| `prediction`, `interval_low`, `interval_high`, `category` | The issued figure and its interval, where the source has one |
| `inputs`, `inputs_detail` | complete, partial, missing, fallback, or "not logged" where the source never recorded it |
| `baseline_name`, `baseline_prediction` | The simple reference the forecast should beat, where one was logged |
| `evidence_status` | production (shown), computed (not shown), shadow, prospective, or external (the EA's own forecast) |
| `seal_id` | The seal covering the record when it was archived. Seals are re-read on every run, so a seal added later also covers older records |
| `archive_lag_h` | Hours from issue to copying: over 6 means the record was backfilled from the log |

Observations are a separate table, keyed by record and observation time, with their source and pairing rule.

## Sources and verification

| Forecast | Records from | Observation joined |
|---|---|---|
| Sewage spill risk at a spot | `forecast_points.risk`; persistence baseline `now_risk`; ensemble band | None here. `forecast_log.verify_spots` scores it (Accuracy page) |
| Chance over 900 E. coli | `forecast_points.p_ecoli`; model base rate as baseline | EA samples, the latest issue before the sample on its day, per lead (as `verify_ecoli`) |
| v2-live shadow | `shadow_ml_v2_live` | Never: sealed |
| Lake E. coli range | `shadow_lake_range_v1` | EA samples, as above, outside the seals |
| Water temperature | `water_temp_days_v1`; same issue's today as baseline | None yet. The monitoring read in WATER-TEMP-DAYS owns the comparison |
| River level ahead | `shadow_river_level_ahead_v1`; persistence baseline | The gauge level logged at the first issue on the valid day |
| Sea temperature | The daily Copernicus file, every day it holds | The provider's own figure for that day in that day's file. A model value, not a measurement |
| Wave height | The daily wave file, every day it holds | As sea temperature. Sealed until WAVES Part 2 |
| EA pollution risk forecast | The EA records the build already reads, where the EA provides a forecast | None yet |

Not archived, with reasons, in the register's `not_archived`: overflow-level spill chances (scored by `verify_live`),
the coastal C1 and C1e shadows (no rows before May 2027), river rises (separate Worker), and the lake satellite and
algae weather shadows.

## Prospective logging: what history cannot answer

Copernicus keeps no past forecast runs for sea temperature or waves (SEA-TEMP-LEADS and WAVES-AHEAD records). Until now
the only issued copies were the Mac job's dated files. The archive now keeps every day of every daily file in the
state too, so the cloud build holds a second copy. The wave file is read from the `sea-temp` release once a UK day
while its page switch is off. On 15 December it was not on the release (HTTP 404), so wave records start when the Mac
job publishes it.

The EA's pollution risk forecasts are archived as issued. Whether the EA's API serves every past day was not tested,
so the archive keeps them either way as a comparator for any beach forecast.

Every other forecast above is already logged at all its leads by its own table. The archive copies them, so the
missing piece there was one place and one record shape, not a new log.

## Seals

| Seal | Covers | Read on or after | Record |
|---|---|---|---|
| `lake-winter-2026-27` | E. coli forecasts at Rayrigg Meadow, Crow Park and Frensham, 1 Nov 2026 to 30 Apr 2027 | 1 Jun 2027 | LAKE-WINTER-STATEMENT-2026-12 |
| `lake-range-2027` | Lake range at lake bathing waters, May to Sep 2027 | 15 Oct 2027 | PREREGISTRATION-2027-READS row 7 |
| `primary-2027` | E. coli chance and spot spill risk everywhere, May to Sep 2027 | 31 Oct 2027 | PREREGISTRATION-2027 |
| `ml-v2-live-2027` | v2-live and production chance at river bathing waters, May 2027 to Sep 2028 | 1 Nov 2027 | ML-COMBINED-V2-LIVE-2026-12 |
| `waves-ahead-part2` | Wave height, 16 Dec 2026 to 20 Mar 2027 | 1 Apr 2027 | WAVES-AHEAD-2026-12 |

**Seals fail closed (fixed 15 December after Ethan's review).** The first version read the bathing-water file
leniently: if `data/raw/bathing_waters_inland.json` was missing or unreadable, the river and lake groups came out
empty, and the lake range 2027 seal protected 0 of 18 lakes and the v2-live seal 0 of 20 rivers. Now
`load_seals()` raises `SealsUnresolved` when the file is missing, unreadable, not a non-empty list, has a record
without an id and a kind of river or lake, leaves any group empty, or when a seal names a location that is neither a
group nor a known bathing water. `join_observations()` and `report()` refuse an empty seal list. When the seals do
not resolve, `run()` still collects forecasts, which opens no outcome, but pairs nothing and writes no report, and the
build's health says `seals unresolved`. **Frozen membership (added the same evening, on Ethan's second review):** `seals.v1.json` keeps `frozen_groups`, the 20 river and 18 lake ids the groups held on 15 December. If the file no longer holds any one of them (a truncated file that still leaves both groups non-empty), the seals fail closed too. Ids the file adds later join the group. A record's seal is worked out again whenever it is paired or scored, so
records collected meanwhile are covered once the seals resolve. Regression tests: `tests/test_verification_archive.py`.

All five are "external": the read named in the record owns the outcome, so the archive does not pair those records
with any observation, and the report counts them only. The 2027 primary lets the Accuracy page keep updating in
season; this archive is stricter than that on purpose. Adding a seal is allowed at any time. Removing or narrowing
one before its read is not.

## Published lake ranges (added 15 December, on Ethan's ask)

The shadow table `shadow_lake_range_v1` logs lake-range-v1's own figures for the 2027 read. At Waterhead and Calfclose
Bay those are on the average-lake basis, which the page withholds: the page shows a range on the lake's own sampled
sites instead (`lake_range.shown`, docs/LAKE-AVERAGE-BASIS-CHECK-2026-11.md). Lakes with an own level and no overflow
show a range the shadow table never held. So the archive had no record of what readers of those pages saw.

`lake_range.log_published` now writes every published day to its own table, `published_lake_range_v1`, from the
page's own `ecoli_range` dict: the low, likely and high figures to two significant figures, the usual reading and
direction where the page gives them, the basis, the lake's sites, and `shown` false where the page says "Not
estimated". Waterhead's rows carry the spot id `osm-windermere-waterhead`, as no one bathing water is the place. The
shadow table and the figures shown are unchanged.

The archive copies the table as `lake_ecoli_range_published`, evidence "production". A new seal,
`lake-range-published-2026-27`, covers it everywhere from 1 November 2026 to 30 September 2027, read on or after 15
October 2027: the span and read date of the two seals on the shadow figures (the winter statement and the 2027 range
read), so the published copy cannot open what they keep closed. Waterhead itself has no EA sample, so nothing pairs
there; Ambleside Action for a Future's samples are not joined (a protocol with Tim would say how).

Not checked end to end here: a full forecast needs the river network file, which the cloud container lacks. The tests
build the page's rows as `forecast_point` does and compare them with the log.

## Spill feed delays

Any model that uses observed discharge history at issue time needs the delay a build really sees. Each poll writes
one row per new start or stop: `seen_lag_min` (first poll that held it minus the event's own time, an upper bound on
the feed's delay because it includes the wait for the next poll), `stamp_lag_min` (the record's LastUpdated minus the
event time) and `missed_by_prev_poll` with `prev_lag_min` (the event had happened before the previous poll but was not
in the feed then: a lower bound on the feed's delay). An overflow absent from the previous snapshot gives no row.

### Version 2: re-published times are not events (15 December 2026)

The first poll of version 1 (15 December 21:52 UTC) logged 539 rows, 516 of them United Utilities "events" with a
median delay of 12.5 days. Ethan asked for genuine reporting delay to be told apart from historical timestamps and
stale batches. Checked against `live_history.parquet` and `poll_log.parquet` from the `state` release:

- 480 of the 516 were not new events. 415 stops and 65 starts carried the same time as the previous snapshot with
  different sub-second digits: United Utilities' feed switches between whole seconds and milliseconds from poll to
  poll (UUP00116: 21:06:22.879 at 21:31, 21:06:22.000 at 21:52). In the history since 19 November, 11% of United
  Utilities' rows, 17% of South West Water's, 11% of Wessex Water's, 6% of Northumbrian Water's and 4% of Yorkshire
  Water's differ from the row before only below one second.
- One was an old event the feed exposed (UUP00085: an end on 1 January 2025, after a status start of 8 May 2025). One
  Wessex Water row was a rollback (WXW00906: latest end 21:04 on 15 December, then 28 November at the next poll).
- United Utilities' `LastUpdated` is one stamp for the whole feed (21:50:45 on 2,254 of 2,255 rows), not a per-record
  time, so its `stamp_lag_min` says nothing about one event. Severn Trent, Thames and Yorkshire Water had a single
  stamp across all their rows in that poll too.
- The 35 genuine United Utilities events in that poll had a median seen delay of 30 minutes.

Version 2 (`log_spill_feed_delay_v2`) logs an event only if its time, to the minute, is later than the latest event
time SwimSignal has seen for that overflow at any poll, the minute rule `replay.py` already uses. That latest time is
kept per overflow in the state table `spill_feed_known_v2`, not only in the previous snapshot: Ethan's review found
that a feed rolling back (21:04, then 28 November) and then restoring 21:04 would otherwise log 21:04 twice. A time
more than an hour past its own poll never raises the known time, so one bad future date cannot hide later events.
Each poll's health counts the rest under `not_new` ("precision" and "older") and the overflows with a known time.
Version 1 keeps its one poll and is not read. On the 15 December poll the log took under a second for 13,674
overflows.

A retrospective estimate from the history (20 November to 15 December, same rule, 32,123 events) found United
Utilities' median seen delay 84 minutes (90th percentile 277) with polls a median 73 minutes apart; 28% of its events
had already happened at the previous poll, by a median 18 minutes; 0.1% took over a day. No company had more than
4.2% of events take over a day (Thames Water). These include the wait for the next poll, and the history keeps only
state changes, so they are estimates; the v2 log measures it poll by poll.

## Checked on real data (development, read only)

On a copy of the `state` release taken 15 December 2026 17:34 UTC, in a scratch state folder; the release's
`dipcast.duckdb` SHA-256 was the same before and after.

- 1,180,269 records: 549,580 spot spill risk, 536,336 E. coli chance, 60,000 lake range, 32,145 water temperature,
  2,208 sea temperature. `shadow_river_level_ahead_v1` and `shadow_ml_v2_live` had no table in that copy yet.
- 13,857 records fall in `lake-winter-2026-27` and were not paired. 160 unsealed E. coli records were paired with
  samples. No result was looked at for this record.
- Archive file 74 MB for those records. A cold archive took three runs of up to 200,000 source rows each (31 s in all);
  a run with nothing new took about 3 s.

## Are backfilled records what was known at issue time? (checked 15 December, on Ethan's ask)

The first run copies the logs' history, back to 12 September 2026. Every value a source logged was written by the build
at issue time, so it is copied as it is. Three things in a record are not from the log, and each was checked:

- **Issue times.** `forecast.forecast_point` stamps rows with the wall clock when it runs, and only the site build
  logs (`log_to_store`). On the state copy, every forecast minute since build runs were logged (4 Oct, 1,645 minutes)
  lies within 3 hours of a logged build; every row's lead equals its target day minus its UK issue day
  (forecast_points 549,580 rows, water_temp_days_v1 32,145, shadow_lake_range_v1 60,000: no mismatch); no record has a
  valid day before its issue day.
- **The E. coli baseline.** The first version read the base rate from today's model file. That file changed: lake
  0.0199 on 15 Sep, 0.025 from 16 Sep, 0.0269 from 17 Oct. Fixed: the baseline now comes from the model the row was
  stamped with (`ecoli_gt900.baseline_by_stamp`, worked out by hashing every committed version of the two model files
  as `forecast.model_version` does). Rows stamped `55b5d280` get lake 0.025. The 34,314 E. coli rows from before stamps
  began (28 Sep) get no baseline.
- **Whether the page showed it.** For the E. coli chance and river level ahead, that depended on switches and display
  rules nobody logged, so the first version would have read today's rules into the past. Fixed: every record carries
  `archive_lag_h`, and a record of those two forecasts copied more than 6 hours after issue says "not logged: copied
  after issue, display state unknown". On the state copy that is all 536,336 backfilled E. coli records.

Not from issue time, on purpose: the location id (today's spot and bathing-water lists, used only to name the place)
and the seals (re-read every run so that a new seal also covers old records). Sea temperature, wave and EA records are
never backfilled: only a file the build holds now is archived.

## Not done, and next

- Performance in extreme weather: the records carry no weather field yet. The report says so.
- Water temperature and the EA forecast have no observation joined yet. Next: join EA water temperature readings
  outside the WATER-TEMP-DAYS monitoring read, and beach samples for the EA forecast outside the coastal seals.
- The spill risk index is verified by `verify_spots`, not here.
- First check: the first build after merge writes `verification_report.json` and a non-zero
  `log_spill_feed_delay_v1`; read the delay summary after 14 days (by 31 Dec 2026). Owner: research sessions.
