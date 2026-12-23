# South West Water's 1,000-row live read (29 November 2026)

Written 29 November 2026. Branch `claude/feed-paging`.

## What was seen

The live site build of 29 Nov 2026 21:50 UTC warned that South West Water's live overflow feed returned 1,000 rows
where it usually has 1,342, after reading again. The missing overflows were shown with their last snapshot, marked
feed down. The same build read 1,004 rows from Southern Water.

Exactly 1,000 looked like a record cap: an ArcGIS layer returns at most `maxRecordCount` rows per query, and the
client has to page with `resultOffset` to get the rest.

## The code

`src/dipcast/arcgis.py` reads every live layer through one function, `_pages`. It asks for 2,000 rows a page
(`resultRecordCount`) and moves `resultOffset` on by the rows each page returned. It stops on an empty page, or on a
page shorter than 2,000 that does not say `exceededTransferLimit`. A page capped below 2,000 by the layer says
`exceededTransferLimit: true`, so the read goes on. All nine company feeds use this path (`ingest/live.py`,
`fetch_live`, `_read_feed`, `fetch_all`).

## Requests made

Eight requests from this Mac, in two runs, 2 s apart, with `config.USER_AGENT`. Times are UTC.

| Time | Request | Status | Bytes | What it said |
|---|---|---|---|---|
| 22:44:11 | South West Water layer, `?f=json` | 200 | 12,013 | `maxRecordCount` 2,000; pagination supported |
| 22:44:13 | South West Water, `returnCountOnly=true` | 200 | 14 | 1,342 rows |
| 22:44:15 | South West Water, the build's own query (offset 0, 2,000 a page) | 200 | 470,467 | 1,342 rows, no `exceededTransferLimit` |
| 22:44:17 | Southern Water layer, `?f=json` | 200 | 11,986 | `maxRecordCount` 1,000; pagination supported |
| 22:44:19 | Southern Water, `returnCountOnly=true` | 200 | 14 | 1,004 rows |
| 22:44:21 | Southern Water, the build's own query (offset 0, 2,000 a page) | 200 | 335,629 | 1,000 rows, `exceededTransferLimit: true` |

| 23:02:16 | South West Water layer, `?f=json` | 200 | 12,013 | `maxRecordCount` 2,000; schema edited 22:50:09, data 22:50:16 |
| 23:02:18 | South West Water, `returnCountOnly=true` | 200 | 14 | 1,342 rows |

Layer URLs are in `config.LIVE_FEEDS`. The query requests used `where=1=1&outFields=*&returnGeometry=true&outSR=4326`.

## Cause

**Established.** The 1,000 rows were not a page cap in our reader.

- South West Water's layer caps at 2,000 rows a query, not 1,000. One query, the one the build makes, returned all
  1,342 rows at 22:44.
- Southern Water's layer does cap at 1,000. Its first page returned 1,000 rows and `exceededTransferLimit: true`.
  `_pages` treats that as "more to come" and asks for offset 1,000, which holds the other 4. Its count is 1,004, so
  the build's 1,004 was the whole feed.

**Inferred, not verified.** South West Water's layer held about 1,000 rows when the build read it. Its metadata at 22:44
shows the layer rebuilt whole: `ObjectId` runs 1 to 1,342 with no gap, and `schemaLastEditDate` (22:40:09) sits 4 s
before `dataLastEditDate` (22:40:13). At 23:02 both had moved on together: schema 22:50:09, data 22:50:16. So on both
reads the layer's schema was rewritten a few seconds before its data, about every 10 minutes. A layer rebuilt like that holds part of its rows while it is written. Yorkshire
Water's layer did the same on 16 Sep 2026 (1,000 of 2,179) and 6 Oct (1,179). The build read it three times over about
30 s and kept 1,000 each time, so if this is the cause, the partial copy stayed up for at least that long.

**Checked afterwards against the build's log** (run 46314286411, read on 29 Nov 2026 by the lead session): three reads
at 21:50:07, 21:50:17 and 21:50:27 UTC each returned exactly 1,000 rows, and no line names `NEH_outlets_PROD` or "on two
pages". So there was no torn multi-page read: the layer itself held 1,000 rows for at least 30 s. That it was exactly
1,000 each time suggests the rebuild writes rows in batches of 1,000 (inferred). The new count request settles it on the
next short read: a count equal to the rows read means the layer was part-written; a larger count means the read missed rows.

## What changed

No paging fix. Paging works for both layers, and for any layer that sets `exceededTransferLimit` as ArcGIS does.

One diagnostic: when a feed is still short after every read, `_read_feed` now asks the layer for its own count (one
small `returnCountOnly` request) and adds it to the warning. The same number means the feed itself held that few
rows. A larger one means the read missed rows, or the layer filled up between the two requests. Nothing else changes:
the missing overflows are still carried as feed down, and the short-feed rule (`is_short`, 90% of the median of the
last 10 polls) is the same. The count goes to the run log, not to the build's health warning.

## Tests

`tests/test_feed_paging.py`, with fake layers and no network:

- a layer capped at 1,000 with 1,004 rows, read at 2,000 a page: two requests, all 1,004 rows (Southern Water's case);
- `exceededTransferLimit` true, true, then absent over three pages: all 2,500 rows;
- a layer under its cap in one page: one request (South West Water's case);
- a layer of exactly one full page, with and without the flag on the last page: one more request, which is empty;
- a layer of exactly its `maxRecordCount` (1,000) when 2,000 are asked for: one request, all rows;
- a still-short feed: read three times, still short, missing rows carried, and the warning names the layer's count
  (more, the same, or unreadable);
- a full read asks for no count.

`tests/test_short_read.py` keeps its tests of the short-feed rule. Its fake feed now also answers the count.

## Not checked

- South West Water's refresh interval beyond two rebuilds 10 minutes apart, and whether its rebuild writes rows in
  batches of 1,000.
- The other seven companies' layers. They share the same code path, so the tests cover their paging, but their
  `maxRecordCount` was not read today.
- No build was run.

## 23 December 2026: read again in smaller pages

The 01:00 UTC build got 1,000 rows from South West Water in three reads over 30 seconds. The layer's count, asked within
the same second as the third read, was 1,342. A layer still being filled does not fit that. Either the answer to the
same query was a stored copy, or the page was cut at 1,000 without `exceededTransferLimit`. Which is not known.

So when a feed stays short and its layer counts more rows than came, `_read_feed` makes one more read in pages of 1,000,
and keeps it if it has more overflows. It costs up to three requests, only then. In 1,084 polls since 16 September,
South West Water came back with 1,000 rows four times. **Not checked:** the live layer, which this change has
been tested against only as a fake.
