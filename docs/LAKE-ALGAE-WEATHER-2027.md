# Algae weather at lakes: the 2027 shadow log

Statement written 15 December 2026 against main `1feecee8`, before any 2027 row exists. Project ID: ALGAE-WEATHER.
Owner: the Claude session started from the overnight session of 14 December 2026. It is step 2 of "What follows" in
[LAKE-ALGAE-WEATHER-2026-12.md](LAKE-ALGAE-WEATHER-2026-12.md): W and R2 issued before each 2027 check from weather
available at issue time, read after the season.

It is a shadow. It writes rows to the state database and nothing else. No page word, no Lab change, nothing a
swimmer sees. It changes no frozen file, no other record and no evaluation window.

## Why this, and why 2027

The record's read (8 December 2026) passed on 2025 and 2026, seasons the model never saw. But it used ERA5-Land,
which arrives about two months late, as if a live source matched it. The open question is whether the same frozen
model, fed weather that exists at 06:00 on the day of a check, still adds to what the site already shows. Only a
season issued live answers that. 2025 and 2026 are spent; 2027 is the first one left.

## The models, frozen already

`docs/lake-algae-weather/frozen.json`, SHA-256 `ad14b6bee6d04c75d34a8ba8dc18aa27699f49f2352593af121069ece15408e1`,
committed as `6b9ace69` on 7 December 2026. Nothing in it is refitted or changed.

- **W, the candidate:** month, the lake's own rate, the last check, and the last seven days' mean daily maximum
  temperature, mean wind and mean daily sunshine.
- **R2, the comparator:** the same without weather. It is what the site already shows a swimmer (month and latest
  check), plus the lake's own rate. Logged beside W in every row.
- R1 and W1 (without the last check) are logged too and reported, not deciding.

The sites: `docs/lake-algae-weather/shadow-sites.v1.json`, SHA-256
`7cc38f43603e01ef613eea518b750be36f359fb984889e5be8220ba69716c61f`, the record's 18 lake bathing waters on 12 water
bodies, with their positions. The logger refuses to run if either file's hash differs.

## The live weather

**Open-Meteo's forecast API, one request a day of its own.** The build's existing Open-Meteo requests do not hold
what W needs:

- the rain request (`rainfall.FORECAST_VARIABLES`) has hourly temperature but no wind or sunshine, and only at the
  overflows' cells;
- the spot weather request (`build_site.WEATHER_DAILY`) has the day's strongest wind, not its mean, no sunshine, and
  no past days.

So the shadow asks for its own: the 12 grid cells (0.1°, `rainfall.grid_cell`) of the 18 bathing waters, hourly
`temperature_2m`, `wind_speed_10m` (m/s) and `shortwave_radiation`, 8 past days and today, UTC, `best_match` (the
build's default model). ERA5-Land is not used.

**The inputs, by the record's rules:** the seven UTC days before the issue day.

- `tmax`: the highest hourly temperature of each day (hours stamped 00 to 23; 20 needed), averaged over the 7 days.
- `wind`: the mean hourly wind of each day (20 hours needed), averaged.
- `sun`: each day's total sunshine in MJ/m², from the hourly values ending 01:00 to 24:00 (Open-Meteo stamps each
  hour's mean at its end; ERA5-Land's running total at 00 UTC is the day before's), all 24 hours needed, averaged.

A window with any day missing gives no W chance for that row; R2 is still logged.

**Budget.** Open-Meteo counts a request as `call_weight` (12 cells, 3 variables, 9 days): 12 calls. One request a day,
at most 3 tries on a day whose request failed: 12 to 36 calls a day, about 1,840 over May to September at one try a
day. The build's ration is 9,000 a day with 8,750 planned (`rainfall.PLANNED_DAY_CALLS`); this request goes only when
`rainfall.spare_for` says the calls are spare, as the ensemble and the directories' air do, so it never takes calls the
forecast plans on. Booked in the ledger as `algae_weather_shadow`. About 90 KB an answer. 18 rows a day into the
state database, about 2,750 a season.

### A check on seen seasons, before freezing anything

`scripts/lake_algae_weather/live_source.py`, 15 December 2026: Open-Meteo's archive of past forecasts
(historical-forecast-api, `best_match`) at the same 12 cells for 24 April to 30 September 2025 and 2026, two requests,
about 82 calls, 3.1 MB, from this Mac. The inputs were built by the shadow's own `daily` and `window` code, and the
frozen W and R2 applied to the record's 672 read-season checks. Output: `docs/lake-algae-weather/live_source.json`
(SHA-256 `590d038f09204141772ddadc93ab634fa5412a11b43759cf27a41a25f965b257`). The checks file and the ERA5-Land table
were read only; their hashes were the same before and after.

This is development evidence. 2025 and 2026 were the record's read seasons, so these rows are seen. It changes
nothing frozen, and nothing here was chosen from it: the model, the inputs, the windows and the Open-Meteo model
(`best_match`, the build's) were fixed before it ran.

| Input, per cell-day, May to September | Open-Meteo minus ERA5-Land | SD of the difference | Correlation | One SD in the fit |
|---|---|---|---|---|
| Daily maximum temperature, °C | +0.47 | 1.46 | 0.96 | 3.54 |
| Mean wind, m/s | −0.11 | 0.69 | 0.87 | 0.84 |
| Daily sunshine, MJ/m² | −1.57 | 3.16 | 0.90 | 4.14 |

| On the 672 checks of 2025-26 | Brier | AUC | Mean chance over observed |
|---|---|---|---|
| R2 | 0.1314 | 0.851 | 0.90 |
| W with ERA5-Land (the record's read) | 0.1257 | 0.866 | 0.90 |
| W with Open-Meteo | 0.1258 | 0.866 | 0.93 |

W with Open-Meteo against R2: +0.0055 (0.0014 to 0.0111, 2,000 draws by water body), +0.0059 in 2025 and +0.0051 in
2026. With ERA5-Land the same code gives +0.0057, the record's figure. The two sources' W chances differ by 0.013 on
average. So on these seasons a forecast source would have done what the reanalysis did.

What it does not show: the archive of past forecasts is Open-Meteo's own stitching of earlier runs, kept after the
fact. The live request's past days should be the same product, but the model mix behind `best_match` may change,
and a live request can fail or come late. The shadow tests those.

## The rows, issued before the check

`scripts/lake_algae_weather_shadow.py`, a step in the site build behind `DIPCAST_ALGAE_WEATHER_SHADOW=1` (off).

- **When:** once a UK day, 1 May to 30 September, at the first build at or after 06:00 UK time. EA checks at these
  lakes are taken in the working day (all 1,857 in the record's checks file between 08:00 and 18:59), so the row is
  issued before the sampler arrives.
- **What a row holds:** issue time (UTC) and issue day (UK date); the bathing water and its water body; month; own
  rate (frozen); the last check (below) and its time; the time the build last wrote its checks file; the three
  weather means; the R1, R2, W1 and W chances; the cell; when the weather was fetched; `best_match`; both frozen
  hashes; the rule name; the build version.
- **The last check:** the latest EA visual check of this season at that bathing water that the build holds
  (`algae.refresh_algae`, refreshed at most once a day) and that was taken before the issue time. A check the EA has
  not published yet is not known, so the live "last check" can be older than the record's. R2 and W use the same
  one, so the comparison stays fair; the read reports how often the two differ.
- **Tables:** `algae_weather_shadow_v1`, one row per bathing water per issue day, and `algae_weather_days_v1`, one row
  per attempt (status, calls, rows, error). Rows are only added.
- **Failures:** a failed weather request writes a day row and no lake rows, and is tried again at a later build, at
  most 3 times a day. A request held because calls were not spare writes nothing and is tried at the next build. A day
  with no rows is a day the read cannot judge; it is counted, not filled in.

## The read, fixed now

**First read: 31 January 2028**, by then the EA Water Quality Archive holds the 2027 season. Outcome: the EA visual
check (determinand 4824) at level 1 or more at the 18 points, 1 May to 30 September 2027, every purpose, as the record.
Fetched at the read with `dipcast.ingest.wqa.fetch_algae`.

- **A judged row:** a check joined to the shadow row of the same bathing water and UK day, the day's first, issued
  before the check was taken, with a W chance. Checks without one are counted by reason (no row that day, issued
  after the sample, no weather) and not judged.
- **The scorer:** `judge` in `scripts/lake_algae_weather_shadow.py`, fixed with the shadow code.
- **Gate:** at least 200 judged rows, 60 with algae seen, at 5 or more water bodies with one. A full season gives
  about 330 checks and 90 events (2025: 344 and 90; 2026: 328 and 90), so the gate holds if the log runs from early
  May with few missing days.
- **C1, weather adds:** Brier(R2) − Brier(W) at least B = 0.0037 (frozen.json), and the 2.5th percentile of 2,000
  draws resampling whole water bodies (seed 20261215) above 0.
- **C2, through the season:** the gain above 0 in May to July and in August to September, each. The record's
  "both seasons" cannot apply to one season; this split is fixed now in its place.
- **C3, the chance is about right:** mean W chance over the observed rate, 0.75 to 1.33.

Reported, not deciding: AUC; W1 against R1; gain by water body; how often the live last check differs from the
previous check in the EA's record; and, once ERA5-Land holds 2027 (about December 2027), the three inputs from both
sources on the same days, and W from ERA5-Land on the same rows, so a source effect can be told from a season effect.

**Too few:** below the gate there is no verdict. The log runs again in 2028 and the read is on 2027 and 2028 together,
31 January 2029, by the same rule.

## What follows each outcome

- **Pass:** the frozen weather chance has worked live, issued before the sampler, for one more season. That supports
  running exhibit 9's weather index from live weather in season on the Research Lab, labelled as a weather index.
  A page word stays Ethan's decision.
- **Fails as stated:** the live version is not shown to add to the last check. Archived as a live predictor with the
  conditions that failed; the exhibit stays a history of 2020-26.
- In either case W is never shown as an algae observation, a toxin measurement or a swimming clearance. Warm weather
  makes the sampler more likely to record algae; it says nothing about toxins, and its absence never means clear.

## What Ethan does, before 1 May 2027

1. In `.github/workflows/site.yml`, in the build step's `env`, add the three lines below directly under the
   `DIPCAST_LIVE_STATUS` line. Each starts with 10 spaces, as the lines around it do. Claude cannot push workflow
   files. Nothing else is needed: the tables live in the state database the publish step already copies.
2. Set the repository variable `DIPCAST_ALGAE_WEATHER_SHADOW` to `1`.

```yaml
          # ALGAE-WEATHER's 2027 shadow log (docs/LAKE-ALGAE-WEATHER-2027.md): 1 logs the frozen weather chances at the 18
          # lake bathing waters once a day, May to September, to the state database; unset = off. Nothing reaches the site.
          DIPCAST_ALGAE_WEATHER_SHADOW: ${{ vars.DIPCAST_ALGAE_WEATHER_SHADOW }}
```

You will know it worked when a build's health shows `algae_weather_shadow` with `"on": true`. Before 1 May it says
"out of season"; from 1 May it shows 18 rows a day. Rollback: delete the variable. Counts at any time:
`python scripts/lake_algae_weather_shadow.py counts --db state/dipcast.duckdb`.

The mistake most likely here: pasting the line at the wrong indent. YAML then reads it as part of the comment above or
as a new key outside `env`, and the variable never reaches the build. Every other `DIPCAST_` line in that block starts
at the same column; match it.

## Run log

- 15 Dec 2026: statement, frozen site list, the seen-season source check (`live_source.py`, `live_source.json`) and the
  shadow module whose `daily` and `window` code it ran, committed and pushed before the tests, the switch and the build step.
