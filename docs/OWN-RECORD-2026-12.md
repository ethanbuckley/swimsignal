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

Not yet run.
