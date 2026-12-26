# Sample histories for Ireland and Wales: the observation contract, version 1

Written 13 November 2026. Route: public research observations (`docs/RESEARCH-WORKFLOW.md`). Source inventory ranks 7
(`epa-ireland-bathing`) and 8 (`nrw-water-quality-archive`). Register row: "Wales, Scotland, Ireland" in
`docs/RESEARCH-RECOVERY-2026-10.md`.

These are past lab samples, each with its date, from the official body that took it. **No forecast, no model and no
estimate** sits beside them. Nothing here changes an issued prediction, a frozen window or what a swimmer is told.

Labels: **[checked]** read or measured on 13 November 2026 (Wales's other 112 waters: 29 November 2026); **[inferred]**
my reading, not stated by the source.

**Wales 1.1.0, 29 November 2026.** The Welsh file now covers all 114 designated Welsh bathing waters, not two. Record:
[WALES-SAMPLE-HISTORY-2026-11.md](WALES-SAMPLE-HISTORY-2026-11.md). Ireland is unchanged at 1.0.0.

## What was delivered

| Nation | File | Waters | Samples | Dates | Size |
|---|---|---|---|---|---|
| Republic of Ireland | `data/research/sample_history_ireland.v1.json` | 243 (240 with samples) | 26,929 | 22 May 2014 to 4 Nov 2026 | 898 KB |
| Wales (1.1.0, 29 Nov 2026) | `data/research/sample_history_wales.v1.json` | 114, all with samples: 107 coast, 3 estuary, 2 lakes, 2 rivers | 19,746 | 7 May 2012 to 18 Sep 2026 | 792 KB |
| Wales (1.0.0, 13 Nov 2026, superseded) | the same file | 2: The Warren at Hay-on-Wye, Llandeilo Swing Bridge | 61 (37 and 24) | 12 Aug 2023 to 18 Sep 2026 | 21 KB |

Both are under 1 MB. Both are close (Ireland 898 KB, Wales 792 KB): a field more on every sample would pass 1 MB.
That is why the 112 Welsh waters added in 1.1.0 store their samples compactly, one short list a sample (`rows`), as
Ireland's do. The raw EPA pages (9.3 MB) are not in git; their SHA-256s are in the file's `requests`.

The site splits each file into an index and one file a water (`build_site.write_sample_histories`) and shows them on
the existing sample page, `samples.html`, beside England's E. coli evidence. A "Where" picker chooses England, Wales or
the Republic of Ireland. Each Irish card and, from 1.1.0, every Welsh card on the coverage page links to its water
(`samples.html#ireland=<id>`, `samples.html#wales=<id>`). The Welsh list groups its waters by kind: coast, estuaries,
lakes, rivers.

## Licences, rechecked on the day [checked]

- **EPA.** The API page says: "The data provided in the API is licensed under a Creative Commons Attribution 4.0
  International License." No rate limit is stated. Credit used: "Contains bathing water data from the Environmental
  Protection Agency (Ireland), Bathing Water Open Data API, licensed under CC BY 4.0", with a note that SwimSignal
  reorders the samples by water and date and that the values are unchanged (CC BY asks for changes to be indicated).
- **NRW.** The Water Quality Archive's record (NRW_DS124903) and the DataMapWales layer both give the Open Government
  Licence and this attribution statement, copied word for word with NRW's own capitals: "Contains Natural Resources
  Wales information © Natural Resources Wales and Database Right. All rights Reserved." The brief gave the same line in
  lower case ("database right", "All rights reserved"); NRW's own capitals are used. The record's next line, about
  Ordnance Survey data, is for the station map, which this work does not use or publish.

## How the data was fetched

Every request is in the file's `requests` with its time, address, status, bytes and SHA-256. The first answer that was
not HTTP 200 would have stopped the run; none came.

| Step | Sized first | Cap | Made | Result |
|---|---|---|---|---|
| EPA licence page, NRW record, DataMapWales page | 3 pages | n/a | 3 | 200 each |
| EPA counts (`per_page=2`) | 2 requests | n/a | 2 | 25,895 in season, 1,034 out of season |
| EPA list of waters and every measurement, 5,000 a page | 8 requests, about 11 MB, 2 s apart, under a minute | 16 | 8 | 200 each, 9.3 MB |
| NRW bathing-water service, one water a request | 2 requests | 6 | 2 (and 2 by hand while sizing) | 200 each, 30 and 16 samples |
| NRW ShareFile folder (the archive's download link) | 1 request | n/a | 2 | 404 both: my guess at its API address was wrong, not a refusal. I stopped and used the archive copy already downloaded |
| 29 Nov: NRW bathing-water service, every water, one calendar year at a time (1.1.0) | 1 sizing page, then up to 3 pages a year | 130 | 31 | 200 each, 41.6 MB as received, 1.1 MB gzipped on disk |

All requests went from this Mac, off CI, sent with the project's own user agent. NRW's service refuses GitHub's runners
(checked 3 October 2026, `wales.py`); it answered here.

The Water Quality Archive part was not fetched. It is read from the zips already downloaded on 4 October 2026 (Wye
2020s, Carmarthen Bay and the Gower 2020s), copied read-only from the main checkout's cache. Their SHA-256s were the same
before and after. `data/raw/nrw_sample_history/` holds the service's two answers, the archive's 847 rows at the two
stations, the zips' hashes and the ledger: 372 KB, so the Welsh file can be rebuilt without the zips.

The 29 November fetch is in `data/raw/nrw_sample_history_all/`: 31 pages, gzipped, and the ledger. The ledger's
SHA-256s are of the pages as received, before gzip; the export checks each one. See the record for the sizing.

Rebuild: `uv run python scripts/export_sample_histories.py export wales --raw data/raw/nrw_sample_history --raw-all
data/raw/nrw_sample_history_all`. Without `--raw-all` it writes 1.0.0's two waters. Ireland:
`fetch ireland --raw <new dir>`, then `export ireland --raw <that dir>`. A new Irish fetch will differ (see Limits).

## What each source says about its samples

### Republic of Ireland (EPA)

- **Two lists.** In season: 22 May to 15 September, since 2014. Out of season: voluntary samples some councils report,
  which do not count towards a rating. The EPA says the out-of-season list runs from 2021 [checked, API page]; it holds
  rows from January 2016 [checked, the data].
- **The EPA's word for each sample.** Excellent, Good, Sufficient or Poor, which the EPA assesses "using the standards
  set in the Bathing Water Quality Regulations" [checked]. The page counts the Poor ones and shows the word in the table.
- **No lab method is named** for any sample [checked].
- **Lower limits differ by lab.** E. coli values given as "<": 9,844 in all. Most are "<10"; others "<1" (377), "<5" (1),
  "<20" (4) and "<50" (2) [checked]. Plain counts of 1 to 9 appear in every year, 2,493 in all, so some labs count
  below 10 [checked]. *Inferred:* labs use different methods with different limits.
- **Upper limits.** 30 E. coli values are given as ">": ">24196" (9), ">2010" (7), ">2420" (4), ">2419" (3), ">2005" (3)
  and four others [checked]. *Inferred:* 2419.6 is the top count of a most-probable-number tray, and 24196 the same
  diluted ten times. The EPA does not say so.
- **Zeros.** 12 samples read "0" [checked]. Kept as given; the chart draws them at the foot of its scale and says so.
- **Every value parsed.** No row was dropped; no result id repeats; every water with samples is in the EPA's list of
  waters [checked].

### Wales (NRW)

- **E. coli**: "Escherichia coli : Confirmed : MF" (determinand 2348), per 100 ml. MF is membrane filtration: the
  water passes through a filter and the colonies that grow are counted, then confirmed by a further test.
- **Intestinal enterococci**: "Enterococci: Intestinal: Confirmed: MF" (3723), in CFU per 0.1 litre, which is 100 ml.
  The archive also has the presumptive count (3722); the file keeps the confirmed one, which is the one NRW's
  bathing-water service gives [checked: every shared sample matches it].
- **"<10"** is below the lab's lower limit of 10. One E. coli sample at Hay and several enterococci counts read so.
- **Why taken.** "ENVIRONMENTAL MONITORING STATUTORY (EU DIRECTIVES)" becomes "Statutory monitoring";
  "PLANNED INVESTIGATION (NATIONAL AGENCY POLICY)" becomes "Planned investigation". The 2023 samples at both waters, and
  Hay's 2024 samples, are planned investigations [checked]. NRW's service lists Hay's 2024 samples as in-season
  samples all the same [checked].
- **method_name** reads "Low" or "Low Additional". NRW's record does not explain it. The file keeps it; the page does
  not use it.
- **deviating_result**, NRW's flag for a sample that failed the lab's acceptance checks, is empty for every sample here
  [checked].
- **Times** have no offset. *Inferred:* local time in Wales, since both sources agree to the minute and the times fall
  in the working day; `coverage.html` already reads NRW's times as UK time.

### NRW's bathing-water service alone, at the other 112 Welsh waters (1.1.0) [checked, 29 Nov 2026]

- **From 2012 only.** The service holds in-season samples from 2001 or earlier. The rows before 2012 on the one page
  of them that was read (200 rows, 2001 to 2011) count faecal coliforms and faecal streptococci, not E. coli. Every
  row from 2012 on carries E. coli, but for 4 rows in 2014, which are left out. So the file starts in 2012. It does
  not hold the older samples, and the page says so.
- **May to September.** Every row is from those months.
- **No method and no reason.** The service gives E. coli and intestinal enterococci per 100 ml, each with a sign
  ("<", "=", ">"). It names no lab method and says nothing of why a sample was taken. The page shows "In-season
  sample" for each. It does not say "statutory".
- **Limits.** E. coli: 13,179 rows read "<10"; 15 others give another lower limit ("<1" to "<136"); 15 read
  ">10000". Enterococci: "<10" in 14,328 rows, other lower limits up to "<440", and 7 upper limits (">9000",
  ">10000"). Counts as rows, before the duplicates below are merged. Each value is kept as NRW gives it.
- **Discounted.** NRW marks 76 samples "discounted". The file keeps the mark (`"d"`) and the page says "marked
  discounted by NRW". *Inferred:* under the bathing-water rules a discounted sample is left out of the rating. The
  service does not say why each was discounted.
- **Listed twice.** 138 samples (the same water and minute) appear in two to four rows with different record dates,
  all in 2012 to 2014. The file keeps each once. In 3 the rows' counts differ; the row with the latest record date
  is kept.
- **Not Welsh.** 100 samples at three English ids (`ukd...`, 2012 and 2013) are in the service's rows but not in NRW's
  list of Welsh bathing waters. They are left out.
- **Datasets.** All but 9 rows from 2012 to 2014 are in the service's `eaew` dataset, and every row from 2015 in its
  `nrw` one. *Inferred:* `eaew` is the Environment Agency's records for England and Wales, from before NRW took over.
- **Kind and line.** Each water's kind is its kind in NRW's list (`data/raw/wales_bathing_waters.json`): coast and
  estuary waters get the 500 line, lakes and rivers 900.
- **The two river waters.** The 29 November pages hold the same samples at Hay-on-Wye and Llandeilo as the 13
  November answers, value for value; the export stops if they ever differ. Their entries in the file are byte for
  byte those of 1.0.0.

### The two Welsh sources agree [checked]

Every sample in both the archive and the service has the same E. coli and enterococci counts and qualifiers. The export
stops if they ever differ. The archive adds 15 planned-investigation samples from 2023 (7 at Hay, 8 at Llandeilo) that
the service lacks. The service adds Llandeilo's samples of 9 and 18 September 2026, which postdate the archive copy.

## Fields

| Field | Meaning |
|---|---|
| `schema`, `version`, `nation` | `"swimsignal.sample-history"`, `"1.0.0"` (Ireland) or `"1.1.0"` (Wales), `"ireland"` or `"wales"` |
| `generated_at`, `fetched_at`, `period` | Export time; the first request's time (Wales 1.1.0: of the latest fetch, 29 Nov); the first and last sample date |
| `source`, `credit`, `claim` | Publisher, licence, the licence wording read on the day; the credit line; `public_wording` and `not_claimed` |
| `qualifiers`, `methods` | What "<" and ">" mean; the source's methods and limits, in sentences the page shows |
| `lines` | 500 (coast, estuary) and 900 (lake, river): the "sufficient" standards' E. coli lines |
| `requests` | The ledger, one entry a request |
| `coverage` | Waters, waters with samples, samples |
| `sites[]` | `id` (the source's id), `name`, `kind`, `line`, `rating`, `page` (the official page), `summary` |
| `summary` | `samples`, `first`, `last`, `over_line`, `below_limit`, `above_limit`, `seasons`; Ireland adds `poor`, `out_of_season`; Wales adds `archive`, `service`, `investigation` |
| Ireland `sites[].in`, `.out` | `[date, E. coli, enterococci, the EPA's word as one letter]`, counts as the EPA gave them ("<10"); `status_letters` decodes the letter |
| Ireland extras | `county`, `designated`, `listed`, `kind_from`, `unrated_year`, `epa_counts`, `dropped` |
| Wales `sites[].samples` | `t`, `ecoli`, `q`, `ie`, `ie_q`, `reason`, `reason_text`, `mechanism`, `method_name`, `deviating`, `src` (`archive`, `service` or both), `over` |
| Wales extras | `river`, `station` (the archive's station number), `archive` (zips and their date), `times` |
| Wales `sites[].rows` (1.1.0) | Every water but the two river waters: `[time, E. coli, enterococci, flag]`, counts as NRW gave them ("<10"), flag `"d"` where NRW marks the sample discounted, else `""`; `rows_columns` and `flags` say so. The build expands them to `samples` with `reason: "in_season"`, `src: ["service"]`, `over` and `discounted` |
| Wales `summary` for those waters | adds `service` (samples) and `discounted` |
| Wales `service_fetch`, `service_note` (1.1.0) | The 29 Nov fetch: its years, first request, rows, rows without E. coli, samples listed twice, records that differ, the ids left out; and why the file starts in 2012 |

A value with `q: "<"` is a limit, not a count: the page says "below 10", never "10". `over` is never true for a "<"
value; a ">" value is over when its limit is at or above the line. Exactly the line is not over. An Irish water's kind is
`ireland.water_kind`'s; a kind with no line would get no line drawn and no over count (none in this export).

## England's coast and estuaries, 1.1.0 [checked, 4 December 2026]

Added 4 December 2026. The Environment Agency's statutory bathing-water samples at England's coastal and estuary
bathing waters, as a third file on the same contract.

| Nation key | File | Waters | Samples | Dates | Size |
|---|---|---|---|---|---|
| `england_coast` | `data/research/sample_history_england_coast.v1.json.gz` | 426 in the EA's list, 407 with samples: 361 coast, 46 estuary | 98,218 | 1 May 2012 to 26 Sep 2026 | 579 KB gzipped |

- **No request was made for the E. coli counts.** They were already fetched for the coastal work. 2022 to 2026 (32,868 in May to
  September) are read from `data/research/coastal/samples.parquet` (fetched 13 Nov 2026,
  `docs/COASTAL-BASELINES-2026-11.md`). 2012 to 2021 (65,350) are read from the Water Quality Archive answers fetched
  for the C1 backtest on 25 Nov 2026, kept outside the repo, and parsed by the backtest's own code
  (`scripts/coastal_c1/backtest.py`). The file's `inputs` gives each part's count and hash.
  `scripts/export_sample_history_england.py` writes it.
- **Licence:** Environment Agency, Open Government Licence v3.0, the licence the coastal directory and the "past
  samples" lines already use.
- **What each sample is:** purpose `MS` (statutory monitoring), E. coli determinand 2348 (confirmed, membrane
  filtration), per 100 ml, at the water's archive sampling point (`data/raw/coastal_wqa_points.json`).
- **Enterococci, 1.1.0 (4 December 2026).** 1.0.0 had enterococci from 2022 only, because the 2012 to 2021 fetch
  asked for E. coli alone. The 2012 to 2021 enterococci (determinand 3723) were fetched on 4 December 2026: 322
  requests at the same pace and cap as the E. coli fetch (cap 430, none refused), kept outside the repo, ledger hash
  in `inputs`. They are joined to the E. coli rows by the archive's own sample id: all 65,350 samples joined, and 25
  enterococci results belong to no kept sample (out of season). 57 samples of 2026 have no enterococci count and read
  "not given". Nothing else in the file changed.
- **May to September only.** The parquet's 7 samples outside those months are left out, so both parts follow one rule.
- **2020** has 1,320 samples, the first in July.
- **Gzipped in git.** 3.2 MB as JSON is over the 1 MB rule, so the committed file is gzipped (579 KB) and
  `sample_history.read` reads either. The build still writes one small file a water.
- **On the site:** a fourth choice in the "Where" picker, "England: coast and estuaries"; the address is
  `samples.html#coast=<id>`. The list is grouped by the council area the EA files each water under (`district`). Each coastal card on the coverage page, and so each water's own page (`water/<id>/`),
  gains one line, "Every lab sample, 2012 to 2026 (274)", linking to it. The EA's rating (from the catalogue of 3 Oct
  2026) and its profile come first for every water. No level, no estimate.
- **Limits:** a dated copy; the archive can correct past values. 19 listed waters have no sample in either part. The
  rating shown is the catalogue's of 3 Oct 2026, so a rating published since is not in it.
- **Next:** refresh after the 2027 season opens, as a new dated version.

## Wales 1.1.1 and England's coast 1.1.1: the 2026 ratings [checked, 4 December 2026]

Both files carry each water's official rating beside its samples. The ratings were the 2025 ones, read on 3 October.
NRW and the Environment Agency have since published 2026's. Both files were exported again from the refreshed lists
(`data/raw/wales_bathing_waters.json`, `data/raw/coastal_catalogue.json`, each fetched 4 December 2026).

- **What changed:** `rating` at each water, `rating_snapshot`, `version` and `generated_at`. The Welsh file also gains
  `lines.inland`, which the exporter has written since Northern Ireland was added.
- **What did not:** every sample. Compared entry by entry with the files before: no other field differs.
- The two Welsh river waters' entries are pinned in the tests by a hash taken without `rating`; that hash is the same
  for 1.0.0, 1.1.0 and 1.1.1.
- One English water is rated "Closed" for 2026. The file gives the Agency's word as it is.

## Northern Ireland, 1.0.0 [checked, 4 December 2026]

Added 4 December 2026. Every sample on DAERA's yearly results pages, as a fourth file on the same contract.

| Nation key | File | Waters | Samples | Dates | Size |
|---|---|---|---|---|---|
| `northern_ireland` | `data/research/sample_history_northern_ireland.v1.json` | 33, all with samples | 5,072 | 30 May 2017 to 16 Sep 2026 | 146 KB |

- **Fetched 4 December 2026:** DAERA's public layer of bathing waters (the list, 1 request) and
  `daera-ni.gov.uk/articles/bathing-water-data-<year>` for 2017 to 2026 (10 requests), 2 s apart, cap 14. Raw answers
  and the ledger are in `data/raw/daera_sample_history/` (168 KB). Sizing: the pages for 2017 to 2026 answered 200 and
  those for 2014 to 2016 answered 404, so 2017 is the first year.
- **Licence:** Open Government Licence v3.0, the licence the Northern Ireland directory and its "past samples" line
  already use (`northern_ireland.CREDIT`).
- **What each sample is:** a date, E. coli and intestinal enterococci in cfu per 100 ml, under a heading that is the
  water's name. No time of day. No sign for a count at a limit: 10 is the lowest value on the pages and is kept as 10.
  That 10 may mean "below 10" is my reading [inferred]; the page says so.
- **Every row was read:** 5,072 rows, none unread, none under a heading that matches no listed water. "Ballygalley"
  (the older pages' spelling) is read as Ballygally and "Brompton" as Brompton Bay.
- **Three date slips, kept with the page's year:** "25/05/202" (2021 page), "03/09/0219" (2019 page) and "26 June
  2016" (2017 page). The day and month are DAERA's; the year is the page's. The file lists them
  (`dates_read_in_the_pages_year`).
- **Counts by year:** 520 in each of 2017 to 2019, 130 in 2020, 312 in 2021, 431 in 2022, 658 to 661 in 2023 to 2026.
  The list of waters grew from 26 tables a year to 33.
- **On the site:** a choice in the "Where" picker, "Northern Ireland"; the address is `samples.html#ni=<id>`; the list
  is grouped Coast, Inland. Each Northern Irish card and water page gains "Every lab sample, 2017 to 2026 (174)" and
  the page's five-season chart. DAERA's profile comes first. No rating is shown: the layer gives an indicator for the
  latest sample, which the card already prints, not the yearly classification.
- **Limits:** a dated copy of pages DAERA can edit; no time of day; no limit signs.
- **Next:** refresh when the 2027 page appears (one request).

## What the page may and may not say

- **May say:** what the official body's lab measured, where and when; how many samples were over the water's line; how
  many were given as a limit; the EPA's own word for each sample; why NRW took each sample.
- **May not say:** that the water was safe or unsafe on any other day or at any other time; anything about today; a
  rating (a rating uses four seasons of scheduled samples by a set method); where any bacteria came from.
- The official rating and the official page come first for every water. The page has no level colours and no link to a
  SwimSignal spot page, since there is none in Wales or Ireland.

## Limits

- **The EPA rewrites past seasons.** Before its December report the EPA keeps only scheduled in-season samples and drops
  investigative ones [checked, API page]. The in-season count fell from 25,978 (31 October) to 25,895 (13 November).
  This file is a dated copy; a later copy can hold fewer samples for the same season.
- **Wales from 2012 only.** NRW's service holds older samples, but they count faecal coliforms, not E. coli, and are
  not in this file. Waters designated later start later (Fontygary Bay 2026, Llanishen Reservoir 2025, Porth Nefyn
  2024). Hay-on-Wye and Llandeilo still have few samples (37 and 24).
- **The service's past can change.** NRW's service holds a few samples twice and three with differing records. A
  later copy may differ; the file is a dated copy of 29 November 2026.
- **The archive copy is from 4 October 2026.** NRW updates the archive monthly; corrections can change past values.
- **No method per Irish sample**, so a reader cannot compare two labs' low counts directly. The page says so.

## Decision record

| Field | Content |
|---|---|
| Identity | Sample histories, Ireland and Wales. Session: irish-welsh-sample-histories (13 Nov 2026). Code: `src/dipcast/sample_history.py`, `scripts/export_sample_histories.py`, `src/dipcast/site/samples.js`. Data: the two files above, `data/raw/nrw_sample_history/` |
| Evidence | Observations only; no test, no score. Checks: every value parsed, counts match the EPA's totals, the two NRW sources agree sample for sample |
| Stage and claim | Public research observations, in [#691](https://github.com/ethanbuckley/swimsignal/pull/691), not merged. Claim: these are the official bodies' published samples, dated |
| Next deliverable | (1) Done 29 Nov 2026 (1.1.0, [record](WALES-SAMPLE-HISTORY-2026-11.md)): the other 112 Welsh bathing waters from NRW's service, 2012 to 2026, in 31 requests (one a water would not have done: the service holds more than one page a water); (2) refresh the Welsh archive part when NRW's December update is out, by downloading the two zips by hand; (3) refresh Ireland after the EPA's December report, as a new dated version |
| Milestone and budget | (1) and (2) by 31 Dec 2026, under 130 requests, from this Mac. (3) after the EPA's report, 8 requests |
| Release route | Ethan merges; the next build publishes it. Rollback: delete the two files; the page then says no samples are published for that nation |

## England's coast 1.1.2: 172 enterococci counts corrected [checked, 26 December 2026]

The 2012 to 2021 enterococci counts were joined to the E. coli counts by the archive's sample id. The archive reuses an
id at different sampling points, so 172 samples at 107 waters showed another water's count (Calshot, 15 July 2021, read
3000 for a sample the archive gives as below 10). The join is now by sampling point and id
(`scripts/coastal_baselines/build.py`, `with_enterococci`). Rebuilt from the same raw fetches, whose ledger hashes are
unchanged: 172 enterococci cells differ and nothing else in the rows. E. coli counts were never affected.
`coastal_rain_history.v1.json` is rebuilt with it: 11 beaches' enterococci figures and England's pooled counts change.
