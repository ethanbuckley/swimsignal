# Every Welsh bathing water's past samples, 29 November 2026

Register row: "Wales, Scotland, Ireland" in `docs/RESEARCH-RECOVERY-2026-10.md`, next deliverable (1) of
`docs/SAMPLE-HISTORY-CONTRACT-v1.md`. Route: public research observations. No model, no forecast, no new claim.

## What changed

`data/research/sample_history_wales.v1.json` went from 1.0.0 (2 waters, 61 samples) to 1.1.0: all 114 designated
Welsh bathing waters in NRW's list, 19,746 samples, 7 May 2012 to 18 September 2026. 792 KB.

| Kind | Waters | Samples | First sample | Over the line |
|---|---|---|---|---|
| Coast (line 500) | 107 | 18,867 | 7 May 2012 | 340 |
| Estuary (line 500) | 3 | 649 | 8 May 2012 | 43 |
| Lake (line 900) | 2 | 169 | 7 May 2014 | 1 |
| River (line 900) | 2 | 61 | 12 Aug 2023 | 6 |

Every water has samples. The fewest: Fontygary Bay, 16 (first sample 2026). The most: Swansea Bay, 242.

Every Welsh card on the coverage page now links its water's full list on `samples.html#wales=<id>`, as the Irish
cards do. The link was already per water: a water gets one when the file holds it. The samples page's "Where" picker
now says "Wales", and its list groups the waters by kind: coast, estuaries, lakes, rivers.

The 112 added waters store their samples compactly (`rows`, one short list a sample), as Ireland's do, to keep the
file under 1 MB. That is a new optional field; nothing 1.0.0 had was changed or removed, hence a minor version.

## How it was fetched

From this Mac, with the project's user agent, off CI. Ledger: `data/raw/nrw_sample_history_all/ledger.jsonl`.

- **Sizing, 1 request.** One page of the service's samples before 2023. It was full (200 rows) with a next page, so
  the service holds samples from 2001 or earlier, and one request a water would not do: a water can have more than
  200 samples. That page's rows from 2001 to 2011 count faecal coliforms, not E. coli. So the fetch started at 2012.
- **Pages, 30 requests.** One calendar year at a time, 2026 back to 2012, asking 1,000 rows a page. The service served
  1,000. Each year took 1 to 3 pages. A year started only if the requests left covered the year before's pages plus
  one, so the cap would have ended the file on a whole year. It was not reached.
- **In all:** 31 requests of a 130 cap, 2 s apart, every one HTTP 200, 41,610,355 bytes as received, 13:08 to 13:10
  UTC. Stored gzipped: 1.1 MB. The ledger's SHA-256s are of the pages as received; the export checks each.

## What is in it

- 19,983 rows read. 4 had no E. coli (2014) and are left out. 138 samples appeared in more than one row (all 2012 to
  2014) and are kept once; in 3 the rows' counts differ, and the latest record is kept. 100 samples at three English
  ids are left out: they are not in NRW's list of Welsh waters.
- 13,126 samples were given only as below a lab limit, 8 only as above one. NRW marks 76 discounted; the page says so
  beside each.
- The service gives no lab method and no reason for a sample, so the page calls each one "In-season sample". It does
  not call them statutory.

## The two river waters are unchanged [checked]

Hay-on-Wye and Llandeilo keep their 1.0.0 entries: the 13 November service answers joined to the Water Quality
Archive rows already on disk (`data/raw/nrw_sample_history/`). Each entry's SHA-256, as compact JSON, is the same as
in 1.0.0 (main 3cd3007a): `847206c0...` (Hay) and `a699e606...` (Llandeilo). `tests/test_sample_history.py` checks
both. The 29 November pages hold the same samples at both waters as the 13 November answers; the export stops if they
ever differ.

## Limits

- **2012 on only.** The older samples measure something else (faecal coliforms) and are not in the file. The page and
  the contract say so.
- **Late designations start late.** Seasons before a water was designated are not there.
- **A dated copy.** The service can revise past samples. This is the copy of 29 November 2026.
- **No reason, no method** at the 112 waters. Only Hay-on-Wye and Llandeilo have the archive's reason and method.
- **"Discounted" is NRW's mark.** Why NRW discounted each sample is not given, and the page does not guess.

## Rebuild

```
uv run python scripts/export_sample_histories.py export wales --raw data/raw/nrw_sample_history \
    --raw-all data/raw/nrw_sample_history_all
```

A new fetch: `size wales_all --raw <new dir>`, then `fetch wales_all --raw <that dir>`.
