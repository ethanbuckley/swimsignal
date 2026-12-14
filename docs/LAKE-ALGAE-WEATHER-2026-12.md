# Algae weather at lakes: does last week's weather tell you when algae will be seen?

Statement written 7 December 2026 against main `5fb7ff87`, and pushed **before any EA algae check was joined to any
weather value**. Project ID: ALGAE-WEATHER. Owner: the Claude session started from the research-ideas session of
7 Dec 2026. It is rank 7 of [RESEARCH-EXPANSION-2026-12.md](RESEARCH-EXPANSION-2026-12.md). New project; it changes
no other record, model, window or the 2027 primary evaluation.

This is a development study with a frozen model read once on seasons it was not fitted on. Nothing on the site
changes because of it. A page word is Ethan's decision and is not built here.

## Why this

- Blue-green algae is the main summer question at a lake. A lake spot shows the EA sampler's latest visual check and
  the season's tally (`src/dipcast/algae.py`). Checks come about weekly, so the latest can be days old.
- Warm, calm, sunny spells are the textbook bloom conditions. No record has tested weather as a predictor here. #377
  tested a satellite index (it added nothing to the month and the last check); #385 tested incidents (too few).
- If weather adds to what the site already shows, a swimmer could be told "the last week has been the kind of weather
  when algae is more often seen here". If it does not, that is worth knowing before anyone writes such a line.

## What was known when this was written

- #377's record and results ([LAKE-ALGAE-SATELLITE-TEST-2026-10.md](LAKE-ALGAE-SATELLITE-TEST-2026-10.md)), including
  its per-season event counts on paired rows and its finding that month plus last check beats the base rate.
- #377's checks file (`swimsignal-private/lake-algae-sat/out/checks.parquet`, SHA-256 `f036b6eb…`, 1,857 rows), read
  only to count outcomes per season and per site, below. No weather value was joined to any check.
- No ERA5-Land temperature, wind or radiation value had been read. The download was started while this was written;
  a weather value is outcome-blind until joined.

## The outcome, and why

**Algae seen: the EA sampler's visual check (determinand 4824) at level 1 or more**, exactly as #377's outcome A and
`algae.LEVELS`. 18 lake bathing waters on 12 water bodies (`data/raw/bathing_waters_inland.json`, `kind` = lake),
checks 1 May to 30 September, 2020 to 2026, every sampling purpose.

Counts in the checks file (1,846 checks, 0 with unknown wording):

| Season | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| Checks | 41 | 249 | 245 | 298 | 341 | 344 | 328 |
| Algae seen (level ≥ 1) | 6 | 59 | 90 | 74 | 60 | 90 | 90 |
| Objectionable (level 3) | 0 | 8 | 16 | 16 | 9 | 11 | 28 |

Why this outcome and not the others:

- **Algae seen** has 469 events, 289 in the fit seasons and 180 in the read seasons. Every check counts, because
  weather has no cloud gap. #377 could only use the 30% of checks with a clear image.
- **Objectionable** has 88 events, 39 in the read seasons, at 10 of the 18 bathing waters over all seasons. Too few for a pooled model with
  eleven inputs; reported only as description.
- **Satellite NDCI above a line** is a proxy of a proxy (#377: the index barely ranks the checks), and an image exists
  only on clear days, which are the sunny days. A weather model scored on clear-day images would be scored on a
  sample chosen by one of its own inputs.
- **Lab chlorophyll** (1,774 dated values at 55 sites) is a better target in principle, but it is a continuous
  value, irregular per lake, and LAKE-ECO's inventory (31 Jan 2027) should come first. Named as a later candidate.

## Rows

- A row is one check with a known level at one of the 18 sites, May to September 2020 to 2026.
- **Fit seasons: 2020 to 2024** (1,174 checks, 289 algae seen). **Read seasons: 2025 and 2026** (672 checks, 180
  algae seen), held back for one read. These read-season outcomes were scored by #377 for a different model, and
  their per-season counts are above; nothing about this model was chosen from them.
- **Last check:** the previous check at the same bathing water in the same season, level 0 to 3, or "none" for a
  season's first.
- **The lake's own rate:** algae-seen share at that bathing water in the fit seasons, (events + 1) / (checks + 2),
  as a logit. The read uses the fit seasons' rates.
- A row needs all seven weather days. Rows dropped for missing weather are counted.

## Weather

ERA5-Land hourly reanalysis from the Copernicus CDS (`scripts/lake_algae_weather/fetch_weather.py`, the #702 route):
`2m_temperature`, `10m_u_component_of_wind`, `10m_v_component_of_wind`, `surface_solar_radiation_downwards`, box
54.7 N, 3.3 W, 51.1 N, 0.1 W, 15 to 30 April and May to September of 2020 to 2026, one request a month (42).

- **Each site's point:** the 0.1° grid point at the site's rounded position; if it has no data, the nearest point
  with data one step away (`era5land_core.map_cells`).
- **Window:** the seven UTC days before the check's date (D−7 to D−1). Nothing from the check day itself, so the
  figures exist before the sampler arrives.
- **Three inputs**, means over the seven days:
  - `tmax`: daily maximum of hourly 2 m temperature, °C (a day needs 20 or more hours);
  - `wind`: mean hourly 10 m wind speed, m/s, from u and v;
  - `sun`: daily surface solar radiation, MJ/m² (the 00 UTC value of the running total is the previous day's total).
- Fixed now: one window, three inputs, no lags, no interactions.

## The models, fixed now

All logistic regressions on standardised inputs, scikit-learn `LogisticRegression(C=1, lbfgs, max_iter=2000)`,
as #377 fitted its models. Pooled over sites, fitted on every usable fit-season row.

| Model | Inputs | Role |
|---|---|---|
| R1 | month (May to September, one-hot), own rate | reference, the brief's comparator |
| R2 | R1 + last check (one-hot 0, 1, 2, 3, none) | **primary reference**: what the site already shows |
| W1 | R1 + tmax, wind, sun | reported |
| **W** | R2 + tmax, wind, sun | **the candidate** |

Why R2 is primary: a swimmer already sees the month and the latest check. Weather is worth a line only if it adds to
both. The brief's comparator (month and own rate, R1) is reported against W1 with the same figures, but does not
decide.

## Development, freeze and the read

1. `model.py weather` builds the daily weather table at each site's point (outcome-blind).
2. `model.py dev` joins **fit-season rows only** and reports leave-one-season-out Brier and AUC for all four models
   (`docs/lake-algae-weather/dev.json`). It may show that the code runs. It may not change the form, the window, the
   inputs, the seasons or the conditions. If the code cannot run as stated, the change goes in an amendment pushed
   before the freeze.
3. `model.py freeze` fits R1, R2, W1 and W on the fit rows and writes `docs/lake-algae-weather/frozen.json` with
   coefficients, scaling, own rates, B, and the SHA-256 of the checks, the weather table and the fit rows. Committed
   and pushed before step 4.
4. `model.py read` refuses if `read.json` exists or a hash differs, applies the frozen coefficients to the 2025 and
   2026 rows without refitting, scores once and writes `docs/lake-algae-weather/read.json`.

## The bar

Brier gain = Brier(R2) − Brier(W) on read rows. Intervals: 2,000 bootstrap draws resampling whole water bodies,
seed 20261207, 2.5th and 97.5th percentiles. B = 2% of the constant-forecast Brier at the fit-season rate,
0.02 × p(1 − p) (about 0.0037 at p = 0.246), as #377 set it.

- **C1, weather adds:** gain at least B, and the interval's lower end above 0.
- **C2, in both seasons:** gain above 0 in 2025 and in 2026 separately.
- **C3, the chance is about right:** mean W prediction over the observed rate, 0.75 to 1.33.

**Minimum events:** at least 120 algae-seen read rows and at least 5 water bodies with one. Below that: no verdict.

Reported, not deciding: AUC of each model; W1 against R1 with the same figures; gain by water body; the
coefficients; objectionable (level 3) Brier and AUC as description.

With 12 water bodies, of which about 7 have events, the interval is coarse. That is stated now so a wide interval is
not read as a near-pass later.

## What follows each outcome

- **Pass (C1, C2, C3):** a Research Lab exhibit at the 18 lakes: the frozen W chance for each check day beside what
  the sampler saw, labelled as a weather index. Then a 2027 shadow log: W and R2 issued before each 2027 check from
  weather available at issue time, read after the season. ERA5-Land arrives about two months late, so the shadow
  needs a live weather source; choosing it (and its call budget) is part of that step. No page word; that is
  Ethan's call.
- **C1 fails but W1 beats R1 by the same conditions:** weather says something about when, but nothing the last check
  does not already say. No exhibit claiming a prediction. A diagnosis in the same PR: which lakes and which input
  carry it, and whether it is the gap since the last check. Archived as a predictor with that reason.
- **Both fail:** a diagnosis (by lake and input, labelled exploratory) and an archive of weather-on-visual-checks,
  with what would reopen it: a cyanobacteria-specific or measured outcome (LAKE-ECO's inventory, lab chlorophyll), or
  daily observations at a lake.
- **Too few:** no verdict; this design is not rerun on the same seasons. 2027 checks would be the next read.

Expected, stated now: a small gain at best. Month, own rate and last check already carry most of what is
predictable (#377: R2 Brier 0.1745 against base rate 0.1993 on paired rows). My guess is "fails as stated", with
temperature the input that moves.

## Wording, if anything ships

- A weather index is not a toxin measurement and not a swimming clearance. "Algae-friendly weather" never means
  "algae present", and its absence never means "clear" or "safe".
- The EA check stays the observation. Official harmful-algae notices stay conspicuous.
- The visual check does not tell blue-green from harmless algae (`algae.py`); neither can anything fitted to it.

## Budget and isolation

- CDS: 42 requests, at most 0.55 GB uncompressed, about 3.1 hours one at a time at #702's median pace (4.4 min a
  request), three in the queue at once. Ceilings 50 requests, 3 GB, 2 GB free disk kept; the first failure stops the
  run. Ledger in `~/dipcast-scratch/algae-weather/era5/ledger.jsonl`. Key from `~/.cdsapirc`, never printed.
- No Open-Meteo call. No dipcast module is imported by the scripts. Scratch `DIPCAST_ROOT`, `DIPCAST_STATE` and
  outputs under `~/dipcast-scratch/algae-weather`. The checks file is read only and its hash checked on every step.

## The read, 8 December 2026: passes

What ran, in order, from this worktree with scratch `DIPCAST_ROOT`, `DIPCAST_STATE` and outputs under
`~/dipcast-scratch/algae-weather`:

1. CDS download: 42 of 42 months, no failure, about 6 MB a month. No Open-Meteo call.
2. `model.py weather`: 21,294 site-days at 18 bathing waters, each on the ERA5-Land cell centre it sits in (12
   distinct cells). Weather table SHA-256 `5ea49e79…`. Sunshine is missing on 30 September only (its total sits in
   October's file, not downloaded); no check window needs that day. No check row was dropped for missing weather.
3. `model.py dev` (fit seasons 2020 to 2024, leave one season out, 1,174 rows, 289 events). Brier R1 0.1706,
   R2 0.1472, W1 0.1661, W 0.1448. W against R2 +0.0024, below B; W1 against R1 +0.0044. It changed nothing.
4. `model.py freeze`: `docs/lake-algae-weather/frozen.json`, SHA-256 `ad14b6be…`, committed and pushed as `6b9ace69`
   before the read.
5. `model.py read`, once: `docs/lake-algae-weather/read.json`.

### The read

672 checks in 2025 and 2026, 180 with algae seen (26.8%), at 10 water bodies with an event out of 12. The minimum
(120 events, 5 water bodies) is met.

| Model | Brier | AUC | Mean chance |
|---|---|---|---|
| R1: month, own rate | 0.1439 | 0.840 | 0.220 |
| R2: R1 plus last check | 0.1314 | 0.851 | 0.240 |
| W1: R1 plus weather | 0.1335 | 0.866 | 0.223 |
| W: R2 plus weather | 0.1257 | 0.866 | 0.242 |

| Condition | Needed | Read | Met |
|---|---|---|---|
| C1, weather adds | gain at least 0.0037, lower end above 0 | +0.0057 (0.0014 to 0.0099) | yes |
| C2, in both seasons | above 0 in each | 2025 +0.0061, 2026 +0.0053 | yes |
| C3, the chance is about right | 0.75 to 1.33 | 0.90 | yes |

**Verdict: passes.** I expected "fails as stated" (above). It passed by 0.0020 over B, with a lower end of 0.0014.

Reported, not deciding:

- W1 against R1: +0.0104 (0.0042 to 0.0174), above 0 in both seasons, ratio 0.83. Without the last check, weather
  adds about twice as much; some of what weather says, the last check already says.
- Frozen W coefficients, in log-odds per standard deviation of the fit rows: mean daily maximum temperature +0.233
  (one SD is 3.5 °C), mean wind −0.223 (0.84 m/s), daily sunshine +0.045 (4.1 MJ/m²). Own rate +1.006.
- Gain by water body, W against R2: Frensham Great Pond +0.029, Hampstead Mixed +0.016, Hampstead Ladies +0.015,
  Serpentine +0.014, Rutland +0.008, Windermere +0.007; Coniston, Derwent near 0; Henleaze −0.001, Cotswold −0.002,
  Hampstead Men's −0.007, Colwick −0.010.
- Objectionable (level 3), 39 read rows, as description only: the algae-seen chance orders them with AUC 0.903 (R2)
  and 0.901 (W). Weather does not help pick out the objectionable checks.

### After the read (exploratory, changes no verdict)

`scripts/lake_algae_weather/after_read.py` applies the frozen coefficients only, refits nothing, and writes
`docs/lake-algae-weather/after_read.json`. These checks were chosen after seeing the read.

- **Shared weather.** Several water bodies share one ERA5-Land cell (the Hampstead ponds, the Lakeland lakes), so
  resampling water bodies may treat one weather record as several. Resampling the 12 cells instead: 0.0019 to 0.0088.
  The lower end stays above 0.
- **One lake carrying it.** Leaving out any one water body, the gain stays between 0.0049 (without Frensham) and
  0.0067 (without Coniston). Every one of these is above B.
- **Which input.** Setting one input to its fit-season mean, with the other coefficients frozen: without temperature
  the gain falls to 0.0008; without wind it is 0.0057, without sunshine 0.0054. Temperature carries it. Wind and
  sunshine add almost nothing on these rows, despite the wind coefficient's size.

### What this supports, and what it does not

Established: on two seasons the model never saw, a frozen logistic model that adds the last seven days' mean daily
maximum temperature, wind and sunshine to the month, the lake's own rate and the last check scored better than the
same model without weather, by the margin set in advance, in both seasons, with a chance close to the observed rate.

Inferred, not shown:

- The gain is small: about 4% of R2's Brier. On fit seasons, left out one at a time, it was smaller (+0.0024, below
  B). Two read seasons is a small sample; 2026 had the most objectionable checks of any season. A 2027 read is the
  check.
- The outcome is the sampler seeing any algae. It does not tell blue-green from harmless algae. A warm week makes a
  record of "algae present" more likely; it says nothing about toxins.
- ERA5-Land arrives about two months late. The read used reanalysis weather for the days before each check, as if a
  live source matched it. A live source has not been tested.

### What follows (from the statement)

1. A Research Lab exhibit at the 18 lakes: the frozen W chance for each check day beside what the sampler saw,
   labelled as a weather index, with the wording rules above. Next deliverable; a separate PR.
2. A 2027 shadow log: W and R2 issued before each 2027 check from weather available at issue time, read after the
   season. It needs a live weather source and a call budget; choosing them is part of that step. Not started here,
   because this task was set to make no Open-Meteo calls.
3. No page word. That is Ethan's call.

**Step 1 done, 8 December 2026:** Research Lab exhibit 9, "Warm weeks and algae" (`prototypes/research-lab/algae-weather/`,
`lab/algae-weather/` on the site). `scripts/lab_algae_weather.py make` applies the frozen coefficients to all 1,846
checks, refits nothing, checks both input hashes and refuses unless the 2025-26 Brier scores equal `read.json`'s. The
page labels 2020-24 as fitted summers and 2025-26 as never seen, links each of the 18 lakes' spot pages both ways
(`attach_lab_links` key `aw`), and keeps the wording rules above. Nothing on the forecast pages changes.
