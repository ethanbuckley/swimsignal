# Wave height on the next five days at beaches: the check, stated before any score

Written 15 December 2026, against main `c8cdff73`. Owner: the Claude session "sea temperature days ahead", asked by the
ambition session (step 13 of [AMBITION-APP-2026-12](AMBITION-APP-2026-12.md), Ethan: "All five now"). Project ID
**WAVES**.

This statement is committed and pushed before any model value is compared with any buoy. Nothing above the line
"Result" changes after a read. If something must change, both versions are kept and the change is stated.

## What is being decided

Whether an English beach's page can give the wave height for today and each of the next five days, from the
Copernicus wave model, and for which days.

**What is there now** (grep, 15 Dec): the "Waves at the nearest buoy" tile shows the latest half hour measured at a
Cefas WaveNet buoy within 25 km (66 sampling points), for three hours (`src/dipcast/wavenet.py`). Nothing on the site
forecasts waves, and nothing scores a wave model.

## The source

- **Model:** Copernicus Marine `NWSHELF_ANALYSISFORECAST_WAV_004_014`, dataset `cmems_mod_nws_wav_anfc_1.5km_PT1H-i`,
  variable `VHM0` (significant wave height, m), hourly, on squares of about 0.0135° latitude (1.5 km). Archive from
  6 Aug 2024 00:00 UTC to the end of the current forecast (20 Dec 2026 when read on 15 Dec). DOI
  https://doi.org/10.48670/moi-00055. Copernicus Marine licence, free; credit "Generated using E.U. Copernicus Marine
  Service Information" with the DOI (the same licence and wording as the sea temperature).
- **Run times** (PUM CMEMS-NWS-PUM-004-014): base time 00 UTC, 0 to 168 hours, delivered by 12 UTC every day. The Mac
  job runs at 06:30 UK time, so page today comes from the previous day's run: page day k is run hours about 24k + 24
  to 24k + 47, and page day 5 ends inside hour 168.
- **No data assimilation** (QUID CMEMS-NWS-QUID-004-014, issue 4.0, 22 May 2025, II.3.5): "the wave model does not
  incorporate an observation data assimilation step". Buoys are therefore an independent check. The QUID also says
  errors are "dominated by errors in the wind field after approximately 24-36 hours". Its own coastal figure for wave
  height, against in-situ platforms over 2022 to 2023: bias 0.03 m, RMSD 0.23 m, hourly.
- **Past forecast runs are not kept.** The original-files list for December 2026 holds one file per past day,
  `metoffice_wave_amm15_NWS_WAV_b<bulletin>_hi<day>.nc` with the bulletin two days after the day, and only the latest
  bulletin for future days (checked 15 Dec). The same as the physics product (SEA-LEADS, 14 Dec).

## The measured waves

- **Source:** Copernicus Marine In Situ TAC, `INSITU_NWS_PHYBGCWAV_DISCRETE_MYNRT_013_036`, dataset
  `cmems_obs-ins_nws_phybgcwav_mynrt_na_irr`, part `history` (whole-record files, to 30 Nov 2026 when read), variable
  `VHM0` with its quality flag. Same Copernicus licence. These are the National Network of Regional Coastal Monitoring
  Programmes' inshore wave buoys (Channel Coastal Observatory, South West, North West, North East, East Riding,
  Environment Agency) and Cefas WaveNet buoys, as the files' `institution` says. The CCO's own API needs a key by form;
  this route needs none beyond the existing Copernicus login.
- **Cefas's own WaveNet archive** (holding 187, "Strategic National Wave Monitoring Network") has no downloadable
  record set; its lineage says the archive is free "for non-commercial use" through the WaveNet portal and sold to
  companies. Not used. The OGL near real-time feed (holding 21682) holds 48 hours only.
- **Which buoys (frozen rule):** every `history/MO/NO_TS_MO_*` file in the product's `index_history.txt` (dated
  14 Dec 2026) that lists `VHM0`, lies between 49.5° and 56.1° N and 6.6° W and 2.0° E, ends on or after March 2025,
  and whose institution names the National Network or Cefas: 49 files, 36 of them used. Of those, a buoy is used only if its mean
  position is within **10 km** of an English coastal or estuary bathing water's sampling point (the 426 of
  `data/raw/coastal_catalogue.json`), and a wave-model square with a value at every hour fetched is within **3 km** of
  it.
- **Cleaning:** readings with `VHM0_QC` = 1 (good) only; values from 0 to 20 m.

## The route, frozen here

1. **The model's square** for a buoy (or a beach): the nearest square with a value at every hour fetched, within 3 km.
2. **The day's figure:** the highest hourly value from 07:00 to 19:00 UK time (13 hours), rounded to 0.1 m, as the page
   would show it ("about 1.3 m"). The swimmer's day, and its roughest hour.
3. **The measured day:** the highest good reading timed from 07:00 to 19:00 UK time. The day counts only with at
   least 20 good readings in that window (most buoys report every 30 minutes: 25 possible) or, for a buoy that
   reports hourly, at least 10 of 13.
4. **Close enough:** model within **0.3 m or 25% of the measured value, whichever is larger**. Below 1.2 m that is
   0.3 m; at 2 m it is 0.5 m. A swimmer reads the figure as calm, small, moderate or rough; that tolerance keeps the
   figure in its band most of the time (inferred, not tested).

## Part 1: today's figure, on the past (read now)

Rows: buoy-days from **6 Aug 2024** (the model's first day) to **30 Nov 2026**, model best estimate for the day (the
archive) against the measured day.

**Gate:** at least 15 buoys and 3,000 buoy-days. Short of either: "too few to judge", nothing shows.

**Today's figure passes only if all three hold:**
1. **Close enough** on at least **70%** of buoy-days, and the lower end of its 95% interval (2,000 resamples of
   whole buoys, seed 20261215) at least **65%**.
2. **No large lean:** the median of model divided by measured between **0.80 and 1.25**.
3. **Winter too:** October to March buoy-days alone (at least 1,000 rows) close enough on at least **70%**.

**Reported, deciding nothing:** typical error and mean error in metres; the share close enough by buoy, by month, by
height band (under 0.5, 0.5 to 1, 1 to 2, over 2 m); the share at each buoy's own distance to its beach.

**The comparator, also reported now:** the k-day-old figure (the best estimate's figure for day t − k, shown for day
t), k = 1 to 5, on the same rows, with its share close enough. Waves follow the wind, so this is expected to fall fast;
it is the bar a forecast must beat in Part 2, not a forecast.

Stated limit: the page shows a forecast of today from yesterday's run (run hours 24 to 47), not the best estimate.
The QUID puts that within the first day, when the forecast is closest to the hindcast; Part 2 scores it on the saved
runs (lead 0).

## Part 2: days 1 to 5, on saved forecasts (read on or after 16 February 2027)

The test for the days ahead. Nothing else can answer it, because no past run is kept.

- **Data:** the Mac job's dated wave files (below), one a day from the first run after the job is updated (expected
  16 Dec 2026) to **31 Jan 2027**, about six weeks of winter swell. Each holds, for each buoy square and each beach
  square, the day's figure for page days 0 to 5. Measured days from the in-situ product (parts `latest` and `monthly`
  by then), cleaned as above.
- **Rows:** for each file dated d and each k = 0 to 5, the figure for day d + k against the measured day d + k.
- **Read once, on or after 16 February 2027.**
- **Gate:** at least 30 dated files and 15 buoys. Short: "too few to judge", the next read is 1 April 2027 on files to
  15 March.

**Day k (1 to 5) passes only if all four hold:**
1. Close enough on at least **70%** of rows.
2. Median ratio between **0.80 and 1.25**.
3. **Not much worse than today's figure from the same files:** the share close enough at day k is at most **10
   points** below day 0's, judged by the upper end of the drop's 95% interval (2,000 resamples of whole files, seed
   20270216).
4. **Better than no change:** its share close enough is above that of the file's day-0 figure carried to day d + k.

**Days shown:** today only if Part 1 passes and day 0 here holds conditions 1 and 2; then days 1 to K, where K is the
largest day with every day from 1 to K passing. A gap is never shown.

## What ships, and keeping it fresh

- **The Mac job** (`scripts/sea_temp_upload.sh`) also runs `scripts/make_waves.py`: one Copernicus request a day for
  `VHM0` over the same box as the sea temperature, six UK days, then each beach's and each buoy's daytime figure. It
  uploads `waves.json` to the same `sea-temp` release and keeps a dated copy on the Mac
  (`~/swimsignal-jobs/sea-temp-issues/waves_YYYY-MM-DD.json`). Part 2 reads those copies.
- **The page:** a switch, `DIPCAST_WAVES_AHEAD`, **off** by default. On, a beach page gets a "Waves forecast" tile with
  today's figure and only the days that have passed, from `data/research/waves/passed.json`. Before any day passes,
  the switch shows nothing. No workflow file is edited.
- **Beaches covered:** the 368 English coastal waters that have the sea temperature, each at its nearest wave square
  within 3 km. Wales, Scotland, Northern Ireland and Ireland are not covered: the buoys used are English.
- **On a fail of Part 1:** nothing shows, and the next deliverable is a diagnosis by buoy, month and height band. On a
  fail of a day in Part 2: that day and later days are not shown; the files keep accumulating and the statement for a
  second read is written with the diagnosis.

## Downloads, sized before any run

- **Buoys:** the rule keeps 49 history files (192 MB); 36 are within 10 km of a beach and are downloaded, about 157 MB, one request each, one at a time (sized with `--dry-run` on 15 Dec). The buoy list is frozen in `data/research/waves/buoys.v1.json` (made by `scripts/waves_check/waves.py pick` from the index dated 14 Dec 2026, before any value was read).
- **Model, Part 1:** for each of the 36 buoys, `VHM0` in a box of ±0.05° latitude and ±0.08° longitude around it (about 7 by
  11 squares), 6 Aug 2024 to 30 Nov 2026 (20,400 hours): about 6 MB raw each, one request each, one at a time.
- **Mac job, each day:** one request, `VHM0` over 49.8 to 55.9° N, 6.5° W to 1.9° E, 144 hours. Sized at the first run
  (expected similar to the 36 MB sea temperature file); the job prints the size.
- No Open-Meteo call anywhere.

Each read is run once. The script refuses a second read.

---

## Result

### Part 1, read 15 December 2026: today's figure passes

Run once on 15 December 2026 (`scripts/waves_check/waves.py score1`), after this statement was pushed in `a0ecab24`
(size line corrected in `9ced7f04`, before any read). Numbers from [`docs/waves/part1.json`](waves/part1.json).
Downloads: 36 buoy files (157 MB) and 36 model boxes (63 MB), 72 requests one at a time; no Open-Meteo call.

**Rows.** All 36 buoys had a model square within 1.1 km. 29,539 buoy-days from 6 Aug 2024 to 30 Nov 2026, 14,806 of
them October to March.

| Condition | Bar | Result | Holds |
|---|---|---|---|
| 1. Close enough (0.3 m or 25%) | at least 70%, lower end at least 65% | **92.9%** (90.9 to 94.5) | yes |
| 2. Median model ÷ measured | 0.80 to 1.25 | 0.93 | yes |
| 3. October to March alone | at least 70% on at least 1,000 rows | 91.3% on 14,806 | yes |

Typical error 0.28 m, mean error −0.06 m (the model a little low). Verdict: **pass**. `passed.json` now says today
may show; no day ahead may until Part 2.

**Reported, deciding nothing.**
- By measured height: under 0.5 m 99.2% close; 0.5 to 1 m 94.1%; 1 to 2 m 88.2%; over 2 m 86.6% (3,030 days), with
  a median ratio of 0.87 and typical error 0.69 m. In big seas the model is often lower than the buoy.
- By month: lowest in January (88.5%) and December (90.1%), highest in July (96.0%).
- By buoy: lowest 75.8% (6201024, Bideford Bay area, model low, ratio 0.82) and 79.2% (6201018, model high, 1.15);
  29 of 36 at 88% or more.
- **The k-day-old figure** (the comparator for Part 2), on the same rows: 54.1%, 45.7%, 42.5%, 41.5%, 38.9% close for
  1 to 5 days old, against 92.9% for the day's own figure. Waves change with the wind, so "no change" is a weak
  forecast; Part 2's condition 4 asks the saved forecasts to beat it.

**What this says.** The model's figure for the swimmer's day, in its best-estimate form, matches the inshore buoys
closely in every month and every height band, a little low in big seas. That is established for the best estimate.
That the page's figure, a one-day forecast, does as well is inferred (the QUID says forecast error grows after 24 to
36 hours) and is scored as day 0 in Part 2.

### What ships

- `DIPCAST_WAVES_AHEAD` (off). On: a "Waves forecast" tile with **today's figure only** at the 368 English coastal
  waters, with the check's result in its note. Days 1 to 5 wait for Part 2 (on or after 16 February 2027).
- The Mac job makes the daily wave file and keeps the dated copies Part 2 needs, once Ethan adds two paths to its
  clone ([SEA-TEMP-DAILY-FETCH](SEA-TEMP-DAILY-FETCH.md), "The wave file"). Every day before he does is a day Part 2
  does not have; the gate is 30 files by 31 January.

### Note, 22 December 2026: the hourly section does not read Part 2

`DIPCAST_COAST_HOURS` ([COAST-HOURS](COAST-HOURS-2026-12.md)) can show tomorrow's waves before Part 2 is read. It rests on a
different check, of past runs from March 2025 to November 2026. The forecasts saved from 16 December 2026 to 31 January 2027
have not been compared with any buoy. Part 2 stays shut until 16 February 2027, and if it fails, tomorrow comes off.

### Amendment, 25 December 2026: where Part 2's saved forecasts come from

Written before any forecast of these days was compared with any buoy. Part 2's days, rows, gate, conditions, seed and read date
do not change. Only the source of the dated files does.

- **As stated on 15 December:** the Mac job's dated copies. **What happened:** there are none. The folder they were to go in does
  not exist, and `waves.json` never reached the release.
- **Now:** `scripts/waves_check/from_archive.py` makes the same files from the Met Office's open archive of its shelf-sea runs
  ([registry page](https://registry.opendata.aws/met-office-nws-ocean/)), a two-year rolling store that needs no login and has no charge.
- **Correction.** The statement says "Past forecast runs are not kept" and that nothing but saved copies can answer Part 2. That
  is true of Copernicus's own store. The Met Office, which runs the model for Copernicus, does keep each run as it was issued.
- **Is it the same forecast?** Yes, for the run of 25 December 2026, checked that evening while Copernicus's store still held
  it. All 2,424 day figures (404 points, six days) are the same in both. Other runs could not be compared, because Copernicus
  no longer has them.
- **Is it as issued?** Each run's files are dated by the archive at about 08:00 UTC on the run's own day.
- **Which run.** The file for day d holds the run that started at 00:00 UTC on day d - 1. That is the newest a job at 06:30 UK time
  could have had, and it is what Part 2 stated.
- **Days in hand:** the files for 16 to 25 December were made on 25 December, each with all 368 beaches and 36 buoys. The rest
  can be made at any time before the read, so nothing has to run each day. All 47 files take about 3.3 GB of reads.
- **The risk** is that the archive closes or drops days early. A day with no run gets no file, and the script says so.
- **Licence:** the archive is CC BY-SA 4.0, not Copernicus's licence. The files carry its credit. They are for the check only: the
  site's own figures still come from Copernicus.

What is already known: `docs/COAST-HOURS-2026-12.md` reports a check of past runs from March 2025 to November 2026 at the same
buoys, where tomorrow passed and the day after narrowly missed. Part 2 asks the question again on days nobody has scored.

    uv run --with h5py --with fsspec --with aiohttp python scripts/waves_check/from_archive.py --first 2026-12-16 --last 2027-01-31 --out DIR
