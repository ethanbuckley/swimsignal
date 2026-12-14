# Each overflow's own spill record: the test, stated before any window row is read

Written 14 December 2026 (project OWN-RECORD, idea 10 of Ethan's 14 December list; extends SPILL-UNSEEN, rank 6 of
the [ambition portfolio](AMBITION-PORTFOLIO-2026-11.md)). Committed and pushed before the scored live rows
(`data/verification_live.csv`) or the forecast log (`state` release, `dipcast.duckdb`) were downloaded or opened.
Results go below the line at the end. Nothing above it changes after a result is seen.

## The question

Does each overflow's own spill record, fitted on months the model never saw, make the issued spill forecast better on
spills that neither the model nor the record has seen?

## What has been tried, and how this differs

- **Production's layer 2** (`spill_model.fit_site_offsets`) already gives each United Utilities overflow a log-odds
  offset ln((n + 15) / (e + 15)): n its spill-days, e the spill-days layer 1 expected, 15 pseudo spill-days of prior.
  The other eight companies get 0.
- **A8** ([COMPANY-CALIBRATION-TEST-2026-11.md](COMPANY-CALIBRATION-TEST-2026-11.md)) fits the same offsets for the
  eight companies on about four weeks of live labels (29 Sep to 25 Oct). Its first read (1 Dec) was short of data;
  the extended read (to 6 Dec, due on or after 9 Dec) has not been run. Open, not closed.
- **Option B** ([UPGRADED-OVERFLOWS-TEST-B-2026-10.md](UPGRADED-OVERFLOWS-TEST-B-2026-10.md)) extends the same rule
  to every company on EA files from 2024 plus the polls, with start dates. Stated, never run ("Not yet run").
- **Company intercepts** ([LIVE-RECALIBRATION-TEST-2026-10.md](LIVE-RECALIBRATION-TEST-2026-10.md)) helped Southern
  and Thames and hurt Severn Trent and United Utilities; pooled they missed their bar.
- **PR #251** found offsets fitted on one wet year hurt Anglian and Thames the next.
- **Dry-weather spill rate as an input** ([DRY-WEATHER-SPILLS-TEST-2026-10.md](DRY-WEATHER-SPILLS-TEST-2026-10.md))
  failed all four conditions. That was a rate on dry days, added as a model input. This is an offset on all days.

**New here.** Every earlier offset is shrunk towards 1, the pooled model. On this test's fitting rows that carries
the company's level for the season into the offset (below). The two candidates here take the company's level out, so
an overflow moves only for spilling more or less than its own company's other overflows on the same rain. C2 also
borrows from the overflow's neighbours. Layer 2's own rule (prior mean 1) is scored as a reference, so the result
says which part does the work. This does not run option B or A8, and reads none of their conditions.

## The fitting rows (seen, development)

- **Overflows.** The eight English companies other than United Utilities. Each overflow with a position and an EDM
  operation of at least 50% in its 2025 annual return: 11,723 overflows. United Utilities keeps production's
  offsets in every arm.
- **Days.** UTC days, 1 January to 31 August 2026, with ERA5-Land rain:
  2,848,689 overflow-days. Rows and rain are PR #639's (`scripts/live_status_backtest_2026.py`, `load_rain_2026` and
  `frame`, used unchanged): 1,439 cells, 1,253 of them from the nine-company fetch's `archive_<cell>_2026a` files.
- **Labels.** The EA's "2026 year to August" start/stop file (SHA-256 `d0dbf32f…6c555a1a8f`), imported in scratch by
  `scripts/import_ea_events.py --years 2026`: 983,409 events at nine companies, as `EVENT-RECORDS-2026-11.md` found.
- **e.** Production's layer 1 (`predict_pooled`) from `spill_model.pkl`, SHA-256 `faa7917e…` (MD5 prefix `808da63d`,
  the `spill=` stamp in the forecast log). Production was last fitted on 13 Sep 2026, on 2024 and 2025. It has not seen
  2026.

**What the fitting rows showed, before the candidates were fixed.** Spill-days over expected (n / e), all eight
companies together, by month: January 1.86, February 2.55, March 2.89, April 2.02, May 1.26, June 1.01, July 0.37,
August 1.81. By company over the eight months, 1.28 (South West) to 2.60 (Thames). So layer 1 expected about half the
spill-days of a very wet winter and spring, and about the right number in early summer. An offset shrunk towards 1
would push almost every overflow's chance up by its company's January to August level. Autumn need not share that
level. This is why both candidates take the company level out. The choice was made after seeing these figures, which
are fitting data, not the window.

## The candidates (frozen)

For overflow i at company c, with n_i and e_i from the fitting rows and 15 pseudo spill-days (production's prior):

- company ratio r_c = Σn / Σe over the company's fitting overflows;
- neighbourhood ratio r_nb,i = (Σn + 15 r_c) / (Σe + 15) over the company's other fitting overflows within 10 km
  (about one ERA5-Land cell; fixed before any fit, not tuned);

| Arm | Offset | Role |
|---|---|---|
| **C1, own record** | ln((n_i + 15 r_c) / (e_i + 15)) − ln r_c | Primary candidate |
| **C2, own record and neighbours** | ln((n_i + 15 r_nb,i) / (e_i + 15)) − ln r_c | Second candidate |
| R_company | ln r_c | Reference, reported: the company's January to August level alone |
| R_pooled | ln((n_i + 15) / (e_i + 15)) | Reference, reported: layer 2's own rule, prior mean 1 |

An overflow in the window with no fitting row keeps offset 0 in every arm.

**Frozen file.** [`OWN-RECORD-2026-12-offsets.csv`](OWN-RECORD-2026-12-offsets.csv), SHA-256
`adee2ce25e464a0213c53e5c52e4c47cf83a9a38103be1d633f6502a91ffd956`, with its inputs' hashes in
[`OWN-RECORD-2026-12-offsets.json`](OWN-RECORD-2026-12-offsets.json). Written by `scripts/own_record/fit.py`.
C1's offsets: median −0.03, middle half −0.10 to +0.06, 5th to 95th percentile −0.28 to +0.30. C2's: −0.47 to +0.41.
R_company: +0.24 to +0.91. R_pooled: −0.20 to +0.77.

## The forecast scored

From each scored row's logged `forecast_raw` p (layer 1 alone outside United Utilities), lead k, overflow i:

    arm = map_k( expit( logit(clip(p, 0.0001, 0.9999)) + offset_i ) )

`map_k` is the lead map that made the row's `forecast_calibrated`, found per issue day as A8 finds it
(`company_calibration.match_maps`, maps: `lead_calibration.json` SHA-256 `734202bc…` and lead calibration B's map).
**Current** is the published `forecast_calibrated`: what the site showed. This is the comparator the forecast log
gives for the same overflow-days. All arms share each row's forecast rain, lead and map.

## The window (unseen by every arm)

- **Rows.** `data/verification_live.csv` as published on the day of the read, with each row's `spill=` stamp from the
  `state` release's `dipcast.duckdb` (A8's `attach_stamps`). The eight companies, leads 0 to 4, **target days 29
  September to 12 December 2026**. These are `forecast_log.verify_live`'s rows: the latest forecast issued by 08:00
  local, a 0 only on a covered day (known polls, no long gap, the feed current, seen again the next day).
- **Only `spill=808da63d`.** Rows with another stamp are dropped and counted. Rows missing from the log are kept, as
  A8 keeps them.
- **Unseen.** No arm used any day after 31 August 2026. The fitting file ends there; the polls are not used to fit.
  Other tests have scored these days for other models (lead calibration B, D4, A8's first read, live status window 1).
  Nothing about these arms was chosen from them. What I had read of them is listed below.

## The score and the conditions

**Brier score** per overflow-day, leads pooled. **Interval:** the two-way cluster bootstrap A8 and option B use
(`company_calibration.two_way_draws` and `two_way_interval`): overflows and ISO weeks of the target day resampled
independently, 2,000 draws, `numpy.random.default_rng(20261214)`, one set of draws for every company, lead and arm.

For each of C1 and C2, against current:

- **A. Shown better, eight companies pooled:** the arm's Brier is lower and the 95% interval of arm − current lies
  wholly below zero (A8's `shown_better`).
- **B. No company clearly worse:** at every company with at least 50 window spill rows, the interval of arm − current
  does not lie wholly above zero and the arm's Brier is at most 1% above current's (A8's `not_clearly_worse`).
- **Minimum data:** at least 1,000 spill rows pooled. Otherwise inconclusive.

**C1 decides.** C2 gets the same verdict line, labelled second. A pass is "passes"; A failing is "not shown better";
B failing is "fails: a company clearly worse".

**Reported, not deciding:** every arm's Brier, mean forecast and observed rate by company and lead; arm − current
for R_company, R_pooled and a hindsight flat rate (each company's window rate) with intervals; C1 and C2 against
R_company; spill rows by ISO week and days with rows; stamps, map matches and the face check below.

**Face checks (the run stops on failure):** the offsets file's SHA-256 is the frozen one; the stated lead map's hash;
with every offset 0 the transform rebuilds `forecast_calibrated` to a mean absolute difference under 0.0001; at most
10% of rows on issue days no map matches.

## Seen before writing

- The register, the workflow, the ambition portfolio, A8's statement and its 1 Dec read (company Brier, observed
  rates and mean forecasts for 26 Oct to 22 Nov), option B's statement, the dry-weather test's verdict,
  `EVENT-RECORDS-2026-11.md` and `MODEL-PROVENANCE-2026-10.md`.
- The fitting rows' n / e by company and month (above).
- **Not opened:** `verification_live.csv`, the forecast log, `live_history.parquet`, or any poll after 31 August.
  The forecast log's spill stamp was matched to the model file by hashing the file, not by reading the log.

## Known differences between fitting and window

- **Labels.** Fitting labels are the EA file on UTC days; window labels are SwimSignal's polls on local days. The
  two records differ by company (`LIVE-VS-EDM-LABELS-2026-10.md`, `EVENT-RECORDS-2026-11.md`): Yorkshire's history
  joins events, Anglian's layers are not the EA record, Wessex's feed reads an hour early. An overflow's offset can
  carry how its company records as well as how it spills.
- **Rain.** e is on ERA5-Land, a known-rain hindcast. The window's forecasts use forecast rain.
- **Season.** Fitting covers January to August; the window is autumn into winter.
- **Monitors.** A monitor dead for part of January to August reads as an overflow that spilled less. No dead-monitor
  check is applied (option B's needs a poll period inside the window). The prior limits how far that moves an offset.

## What follows

- **C1 passes, and its pooled gain is at least 1% of current's Brier.** The next deliverable is a separate PR that
  puts C1's offsets behind a switch, off by default, limited to the companies the read supports, with rollback.
  Switching it on is Ethan's call. Read 2 (below) runs as monitoring when the EA file arrives. The result goes to
  option B's decision as evidence on how the extension should treat the company level.
- **C1 passes with a gain under 1%.** No switch PR. The record and the offsets go to option B's decision.
- **C1 not shown better, or a company clearly worse.** No change. Next: a diagnosis by company and by offset band
  (are large offsets the wrong way round, or is it the label route?), and Read 2, which separates the label route
  from the idea.
- **Inconclusive.** Read 2 decides.

**Read 2, stated now.** When the EA publishes its full-year 2026 start/stop file (the 2025 file came out in
spring 2026; 13 Nov 2026 still listed only "2026 year to August"), score the same frozen offsets on its
**1 September to 31 December 2026** rows: the same overflows' UTC days, lead 0 on ERA5-Land rain (fetched then; about
1,440 cells, one Open-Meteo archive call each, sized before), labels from the EA file, current = production's
`predict` with no new offset, then the lead-0 map. Same conditions A and B, same bootstrap and seed. This is the next
unseen label set on the same route as the fitting labels, so it tells the label route apart from the idea.

## Order

1. Push this file, the offsets, `scripts/own_record/fit.py`, `scripts/own_record/score.py` and their tests.
2. Download `verification_live.csv` (published file) and the `state` release's `dipcast.duckdb` read-only into
   scratch. Record both SHA-256s.
3. Run `score.py` once. Copy its output to `docs/OWN-RECORD-2026-12-read.json`. Results go below the line.

---

## Results

## The read, 14 December 2026: C1 passes, C2 fails

Everything above the line is as pushed in `99acaaea` (14 Dec 2026, 12:12 UTC). The scored file and the forecast log
were downloaded at 12:13 UTC, after the push, and `score.py` ran once. Its output is
[`OWN-RECORD-2026-12-read.json`](OWN-RECORD-2026-12-read.json), byte for byte.

**C1 (own record, company level taken out) passes both conditions.** Eight companies pooled, Brier 0.03585 against
the issued forecast's 0.03625: **−0.00040 (−1.1%), interval −0.00086 to −0.00009**. No company is clearly worse. The
point gain is just over the 1% line in "What follows", but the interval runs from about 0.25% to 2.4%, so a gain under
1% is not ruled out.

**C2 (own record and neighbours) fails condition B.** Pooled it is also shown better (−0.00032, −0.9%, interval
−0.00075 to −0.00005), but its Brier is more than 1% above current's at Northumbrian (+1.1%) and Thames (+2.0%). Both
intervals include zero, so this is the 1% allowance, not a clear loss.

**The references say which part does the work.** The company's January to August level alone (R_company) is 11.3%
worse than current (interval +0.00176 to +0.00701). Layer 2's own rule with prior mean 1 (R_pooled, the rule A8 and
option B use) is 3.1% worse (+0.00015 to +0.00212). Both lie wholly above zero. So an offset fitted on these months
helps only once the company's level is taken out.

### How it ran

- `scripts/own_record/score.py` from this branch at `99acaaea`, main checkout's `.venv`, `DIPCAST_ROOT`,
  `DIPCAST_STATE` and `DIPCAST_CACHE` in scratch. 5 seconds.
- **Scored file:** `https://swimsignal.co.uk/data/verification_live.csv`, last modified 14 Dec 2026 11:51 UTC,
  20,939,995 bytes, SHA-256 `c4cd74f8cc76ef605828ece0cf992a4efd372647b3f94b47fb3f0f1acfdda39c`. Target days
  29 Sep to 13 Dec 2026.
- **Forecast log:** the `state` release's `dipcast.duckdb`, asset updated 14 Dec 2026 11:19 UTC, 677,392,384 bytes,
  SHA-256 `81139bb2b792d33db9c1301416cd0e5a802447c15e1dd7d80d4059d5db1ce80c`. Opened read-only, for the stamps.
- **Unchanged after the run:** both downloads, the offsets file (`adee2ce2…`), the 2026 zip, and in the main
  checkout `spill_model.pkl`, `annual_returns.parquet` and the nine `ea_events_<company>.parquet` (SHA-256 before and
  after, identical). The rain cache was only read; its file list hashed the same before and after.

### Face checks

- 245,382 window rows at nine companies; 29,753 United Utilities rows left out; none without a company.
- Stamps at the eight companies: 207,121 rows `spill=808da63d`, 8,508 rows whose log entry has no `spill=` part
  ("unstamped"). The unstamped rows were dropped, as the rule says (only `808da63d`). No row carried another model.
- Lead maps: today's map matched 193,329 rows; B's map matched none; 13,792 rows (6.7%) were on issue days no map
  matched, under the 10% stop, and were dropped from every arm.
- With every offset 0 the transform rebuilt the published forecast to a mean absolute difference of 0.000034.
- Scored: **193,329 rows, 8,664 spill rows, 1,208 overflows**, 1,157 of them with an offset (185,603 rows). 47 of the
  75 target days have scored rows.

### By company, all leads (Brier difference against the issued forecast; two-way 95% interval)

| Company | Rows | Spill rows | Observed | Mean issued | Issued Brier | C1 | C2 | R_company | R_pooled |
|---|---|---|---|---|---|---|---|---|---|
| Anglian | 30,635 | 1,025 | 0.034 | 0.023 | 0.03137 | +0.1% (−0.00031 to +0.00043) | +1.0% (−0.00020 to +0.00110) | +7.1% | +2.9% |
| Northumbrian | 3,011 | 187 | 0.062 | 0.036 | 0.04728 | +0.3% (−0.00141 to +0.00241) | +1.1% (−0.00117 to +0.00385) | −1.5% | −3.5% |
| Severn Trent | 29,761 | 798 | 0.027 | 0.035 | 0.02411 | **−2.7%** (−0.00166 to −0.00007) | −3.4% (−0.00194 to −0.00014) | +17.2% | +0.6% |
| South West | 5,335 | 906 | 0.170 | 0.132 | 0.10397 | −1.8% (−0.00555 to +0.00122) | −1.9% (−0.00594 to +0.00137) | −0.6% | −2.7% |
| Southern | 14,678 | 1,123 | 0.077 | 0.065 | 0.05485 | **−1.8%** (−0.00250 to −0.00007) | −1.8% (−0.00252 to −0.00008) | +5.3% | −1.6% |
| Thames | 37,280 | 1,108 | 0.030 | 0.051 | 0.02929 | +0.5% (−0.00026 to +0.00078) | +2.0% (−0.00009 to +0.00171) | +35.0% | +18.3% |
| Wessex | 49,165 | 2,085 | 0.042 | 0.053 | 0.03161 | −0.7% (−0.00086 to +0.00010) | −0.5% (−0.00080 to +0.00019) | +7.6% | +2.6% |
| Yorkshire | 23,464 | 1,432 | 0.061 | 0.053 | 0.05037 | **−2.5%** (−0.00269 to −0.00037) | −3.2% (−0.00338 to −0.00049) | +5.5% | −1.7% |
| **Eight pooled** | 193,329 | 8,664 | 0.045 | 0.048 | 0.03625 | **−1.1%** (−0.00086 to −0.00009) | −0.9% (−0.00075 to −0.00005) | +11.3% (+0.00176 to +0.00701) | +3.1% (+0.00015 to +0.00212) |

Every company has at least 50 spill rows, so condition B applied to all eight.

**By lead, C1 against issued:** −1.3%, −1.3%, −1.3%, −0.9%, −0.8% at leads 0 to 4. Every lead's interval lies below
zero (upper ends −0.00009 to −0.00005). C1 moves the mean forecast little: by company it changes by −0.004 to +0.001.
It reorders overflows within a company; it does not fix a company's level. Where the issued level is off (Thames
issues 0.051 against 0.030 observed, Northumbrian 0.036 against 0.062), C1 leaves it off.

### What the window holds, and what that means

- **One week carries half the spills.** Spill rows by ISO week of the target day: 170, 328, 619, **4,575**, 454, 88,
  150, 1,080, 532, 288, 380. The week of 19 Oct holds 53%. The two-way bootstrap resamples weeks, so the interval
  allows for this, but with 11 weeks it rests on few storms.
- **Labels from polls.** Builds were sparse on some days (A8's read found 3 to 8 builds a day in mid-November), so 28
  of 75 target days have no scored row. Missing days are not dry days; they are simply not scored.
- **Seen elsewhere.** These days were already scored for other models (lead calibration B, D4, A8's first read). That
  does not touch C1, which was fixed from January to August and frozen before this file was downloaded.

### Verdict in the workflow's terms

- **Established:** on 193,329 unseen overflow-days at eight companies, adding each overflow's January to August
  record, with its company's level taken out, lowered the issued spill forecast's error by about 1% (0.25% to 2.4%),
  at every lead, and made no company clearly worse. Severn Trent, Southern and Yorkshire gained on their own.
- **Established:** the same record fitted as layer 2 fits it today (towards 1, so carrying the company's level)
  made the forecast worse here, with the interval above zero. That is evidence for option B's condition 5 and for A8:
  an offset fitted over a wet winter should not carry the company's level into another season.
- **Not shown:** that neighbours add anything (C2 is no better than C1 and slightly worse at two companies).
- **Not shown:** that the gain holds in other seasons, on the EA's labels, or in a dry autumn. Read 2 covers labels.

### What follows (as stated, plus one change of date)

The point gain is at least 1%, so the stated next deliverable is **a separate PR that puts C1's offsets behind a
switch, off by default**, limited to the companies the read supports, with rollback; switching on is Ethan's call.
Given the interval reaches down to 0.25%, I'd keep that PR small and say plainly in it that the gain could be under
1%. It is not built here: this PR changes nothing in the build.

**Read 2 can start earlier than stated.** On 14 Dec the EA's catalogue (`ckan.publishing.service.gov.uk`
`package_show`, checked) lists "2026 Year to Sept Start-Stop Data.zip", added 20 Nov 2026. So September 2026 EA
labels exist now. Scoring C1 on them, as Read 2 states but for September alone, needs September ERA5-Land rain for
about 1,440 cells (one archive call each, sized and approved first) and a short dated amendment naming September as
Read 2's first part. October to December follow with the full-year file.

**For option B and A8.** Both are still open. Neither is changed. A8's extended read (due on or after 9 Dec) has not
been run; R_pooled's result here is not a substitute for it.

---

## Amendment 1, 14 December 2026: September 2026 is Read 2's first part

Ethan approved this on 14 Dec ("Yes, do both", relayed by the session that started this one). Written and pushed
**before** the EA's "2026 Year to Sept" zip was downloaded, before any September rain was fetched, and before any
September score. It changes nothing above the line and nothing in Read 1. Read 2 as stated stays the rule; this names
its first part and fixes the details Read 2 left open.

**Rows.** The 11,723 overflows in the frozen offsets file, each with its 2025 annual return covariates as in the fit.
UTC days **1 to 30 September 2026**. A row with no rain for the day is dropped and counted.

**Labels.** The EA's "2026 Year to Sept Start-Stop Data.zip" (listed 20 Nov 2026), imported by
`scripts/import_ea_events.py` in scratch; its SHA-256 is recorded with the result. Every event in it goes through
`features.spill_days`, and only the September days are kept. A day with no event is a 0, as in the fit.

**Rain.** The Open-Meteo archive with no model named, the same source and settings as the fitting rows
(`archive_<cell>_2026a` from `fetch_rain_nine.py`, and the shared cache's `archive_<cell>_2026` files). Read 2's
wording said "ERA5-Land", which is what the code comments call that rain; `ERA5-LAND-BULK-RAIN-2026-11.md` found the
archive default is most likely not ERA5-Land from 2017. The Copernicus ERA5-Land file for September 2026 on this Mac
(`~/dipcast-scratch/era5land/raw/2026/era5land_tp_2026-09.nc`) is **not** used: the offsets' e was computed on the
archive default, and that record's rule is never to fit on one source and test on the other.
- September is fetched for all 1,439 cells into a scratch folder, never into `data/cache`: 144 requests of up to 10
  cells, 1 to 30 September, `precipitation` only. Weight by `rainfall.call_weight` (at least 1 a location): 1,439
  calls, from this Mac, not from the build's runners. One request every 20 seconds (about 48 minutes, about 1,800
  calls an hour against Open-Meteo's free 5,000 an hour and 10,000 a day). The first HTTP 429 or other error stops the
  fetch, with no retry. Every request is logged.
- August (the 7-day and 30-day windows) comes from the same files the fit read.

**Forecasts.** Lead 0 only. **Current** is production's `predict` (layer 1 alone at these companies) through the
lead-0 map of `lead_calibration.json` (SHA-256 `734202bc…`). Each arm adds its frozen offset on the log-odds scale
before the same map. Arms: C1, C2, R_company, R_pooled, as in Read 1.

**Score, conditions, interval.** As stated: Brier; A, C1 shown better than current pooled over the eight companies
(interval wholly below 0); B, no company with at least 50 spill rows clearly worse (interval wholly above 0, or Brier
more than 1% above current's); at least 1,000 spill rows pooled; two-way bootstrap over overflows and ISO weeks,
2,000 draws, seed 20261214. **C1 decides**, C2 gets its own line.

**Expected, stated now (not a condition).** September spans five ISO weeks (36 to 40, two of them partial), so the
interval will be wide and a "not shown better" is likely even if the effect is real. September is drier than the
fitting winter, and the offsets were fitted on the EA's own record, so this read is the closest match of labels to
fit that is possible.

**What follows.** Passes: evidence for switching C1 on at the companies with no clear loss, which stays Ethan's call.
Not shown better or a company clearly worse: no switch now; October to December from the full-year file decide.
Either way the switch stays off until Ethan decides.

### Amendment 1a, 14 December 2026: the September rain fetch stopped twice; one further resume

Written before any score. The September event file has been imported, and only its whole-file event counts per
company (January to September together) were printed. No September spill-days, forecast or score has been computed.

- **Stop 1**, 13:37 UTC, request 39 of 144: "Connection reset by peer". Not a rate limit. The fetch stopped as
  stated.
- **Resume**, about 5 minutes later. It fetched only the cells not yet saved (106 requests).
- **Stop 2**, 14:15 UTC, request 91 of those 106: "nodename nor servname provided". That is a DNS outage on this Mac
  (the same outage cut this session's own connection), not a rate limit and not an Open-Meteo error.
- No HTTP 429 at any point. Every request is in the log.
- 1,280 of the 1,439 cells are saved. 159 are missing (16 requests).

**Deviation.** One further resume of the 16 missing requests only, decided now, before any score. If it fails for any
reason, the fetch stops for good and September is not scored. Read 2 then rests on the full-year file. The scorer
is not relaxed: it still refuses to run with any cell missing.

**Why it cannot move the result.** The rain the archive returns for a past hour does not depend on when it is
fetched. The 1,280 saved files are hashed before and after the resume and must be unchanged. No September
spill-days, forecast or score has been computed or seen, so nothing tied to the outcome could have shaped the
choice.

## Read 2, September part, 14 December 2026: C1 passes again

Scored once, as Amendment 1 states, after the resume in 1a. Output:
[OWN-RECORD-2026-12-read2-sept.json](OWN-RECORD-2026-12-read2-sept.json). Script: `scripts/own_record/score_read2.py`
(committed `880788e0` before the score).

**Rows.** 351,690 overflow-days, the 11,723 overflows with offsets, 1 to 30 September 2026. None was dropped for
missing rain: all 1,439 cells have every September hour. 5,100 spill-days from the EA's "2026 Year to Sept" file
(SHA-256 `a6207715...`); 3,004 overflows spilled at least once. Spill rows by ISO week: 1,849, 1,807, 416, 267 and
761 (weeks 36 to 40). Production's layer 1 expected 9,342 spill-days against 5,100 seen. The lead-0 map takes its
mean chance to 2.51% against 1.45% observed, so the current forecast ran high this month.

**Pooled.**

| Arm | Brier change against current | Interval | |
|---|---|---|---|
| current (layer 1, lead-0 map) | Brier 0.01300 | | |
| **C1, own record** | −0.00033 (−2.6%) | −0.00055 to −0.00016 | shown better |
| C2, with neighbours | −0.00028 (−2.1%) | −0.00048 to −0.00013 | shown better |
| R_company, company level alone | +0.00287 (+22.1%) | +0.00160 to +0.00431 | worse |
| R_pooled, layer 2's own rule | +0.00070 (+5.4%) | +0.00027 to +0.00122 | worse |

**By company, C1.** No company is clearly worse, and every point estimate is below zero.

| Company | Spill rows | C1 change | Shown better alone |
|---|---|---|---|
| Anglian | 348 | −0.1% | no |
| Northumbrian | 840 | −1.7% | yes |
| Severn Trent | 1,047 | −2.8% | yes |
| South West | 1,077 | −4.4% | yes |
| Southern | 363 | −1.3% | yes (upper end −0.000005) |
| Thames | 91 | −2.3% | no |
| Wessex | 142 | −1.7% | no |
| Yorkshire | 1,192 | −2.7% | yes |

Every company has at least 50 spill rows, Thames the fewest (91), so all eight count for condition B.

**Verdict: C1 passes** (A: interval wholly below zero; B: no company clearly worse; 5,100 spill rows). C2 also
passes, but C1 decides, as stated.

**Against Read 1.** Read 1 (live poll labels, 29 September to 12 December, forecast rain, leads 0 to 4) gave C1
−1.1%. This read (EA labels, September, archive rain, lead 0) gives −2.6%. The two use different labels, months
and rain, and both pass. Severn Trent, Southern and Yorkshire were shown better on their own in both, which is the
set the switch covers (#957). Northumbrian and South West were shown better here but not in Read 1, where
Northumbrian's point estimate was +0.27%. Both reads find layer 2's own rule and the company level alone worse than
current, so the gain comes from the overflow's spread around its company, not from moving the company's level.

**Limits.** Five ISO weeks, two of them partial, and 72% of spill rows in the first two weeks. Lead 0 with archive
rain, which is closer to the fit's rain than a forecast is, so this read says how well the offsets match the
overflows, not how much an issued forecast gains. Read 1 is the evidence for issued forecasts. One month of one year.

**Checks.** The offsets, `spill_model.pkl`, `lead_calibration.json`, the Sept zip and the annual returns matched their
stated SHA-256 before the run. Layer 2 changes nothing on these rows (largest change 1e-16: production has offsets for
United Utilities only). The shared caches' and model files' fingerprints were the same before the fetch and after the
score. The 1,280 cells saved before the last resume hashed the same after it.

**What follows.** This is the evidence the switch was waiting for. Switching C1 on for Severn Trent, Southern and
Yorkshire is Ethan's call ([switch note](OWN-RECORD-2026-12-switch.md)). Widening it to Northumbrian or South West
would need a code change, and I'd wait for October to December from the full-year file first, since they pass in
only one of the two reads.
