# LAKE-SAT-FRESH: the 2027 test of a fresh satellite reading in the lake estimate (statement, 15 December 2026)

Ethan approved this on 14 December ("Yes, do both", relayed by the starting session). The candidate, the rows, the
pass rule and the shadow log are fixed here, before 1 May 2027 and before any 2027 row exists. #971's verdict stands
exactly as recorded: L4-sat (readings up to 60 days old, available from 12 days after the image) does not pass.

## Why this, and why 2027 is its first real test

#971's exploratory checks, chosen after its score was seen, found the satellite gap most linked to the estimate's
error when the image is 0 to 5 days old (correlation 0.30, against about 0.2 after). That finding came from looking
at every EA lake row of 2013-26, so no seen season can test it. May to September 2027 can.

The same version on seen data, also chosen after looking and labelled development: forward-chained over 2015-26
(seasons before 2018 had too few rows to fit and stay as the live estimate), **349 rows at 66 lakes, RMSE 1.71 to 1.55,
a difference of −0.16 °C with interval −0.38 to +0.06**. The interval includes zero; 9 in 10 within 2.45 °C (upper end
3.3). No catalogue delay was applied there.

## The candidate, frozen

`docs/lake-sat-fresh/candidate.v1.json`, sha256 `420a0cb3a1fa34f091de60c1cd1566567179852159b2605ba686cf880c28b0af`.

- On day d at a lake: its newest clear Landsat reading s (#964's rule: the median of the clear water pixels at least
  100 m inside the WFD outline, at least 10 of them and half the shrunk outline) whose **image date a is 0 to 5 days
  before d and which was in the catalogue at that day's issue**.
- x = s − live(a). The candidate is **live(d) + exp(−(d − a) / 10) × (0.3 × x + 0.3738)**, where live is the live lake
  estimate before rounding (`water_temp.estimate_any`'s lake routes, model file sha256 `637674ae…87d`, pinned in the
  candidate file). With no such reading, the candidate is live(d).
- τ 10 days, w 0.3 and c +0.3738 °C were fitted once on all 458 rows at 76 lakes of 2013-26 with a reading 0 to 5
  days old, on #971's grid (τ 10, 20, 30, 45, 60, 90 days or none; w 0 to 1 by 0.1; c by least squares).
- Shown in whole degrees, half up, as the page shows every water figure.

## The rows, the comparator and the pass rule, fixed now

**Lakes.** `docs/lake-sat-fresh/lakes.v1.json`, sha256
`f8cc010f4ae0a65cb79ab6013d18da647fcaf088df8d3825cb9daf4714e03be9`: the 150 WFD outlines with an EA lake temperature
row May to September 2013-26 and something left after the 100 m shrink (4,132 rows; 14 of them are linked lakes, WFD
bodies with a listed place).

**Rows.** EA lake temperature readings taken 1 May to 30 September 2027 at those lakes, built as #959's rows are (one
row a sampling point and day), on a day for which the shadow log holds a row for that lake: a fresh reading was in
the catalogue at the day's issue. Rows without one are not judged (the candidate equals the comparator there).

**Comparator.** The live estimate logged at the same issue, before rounding, by the shadow log, then shown in whole
degrees. The shadow works it out for one point inside each lake (`lakes.v1.json`), where #959's rows used each
sampling point's own air; that difference is the same for both arms.

**Pass rule** (#959's and #971's conditions):

- **Gate:** 300 rows at 30 lakes. Under it, the result is "too few to judge" and no verdict is drawn.
- **Condition 1:** RMSE of the candidate minus RMSE of the comparator, both shown in whole degrees: the upper end of
  its 95% interval at **−0.05 °C or below**. Two-way cluster bootstrap by lake and ISO week, 2,000 draws, seed
  20261214 (`water_temp_days.two_way`).
- **Condition 2:** 9 in 10 within, upper end at **3.0 °C or below**, on all rows and, with 30 or more such lakes, on
  lakes of 1 km² and over.
- **Passes** only if the gate and both conditions hold. The linked lakes get the same figures reported apart, with no
  gate, as #971 did (`linked_verdict`).

## How many rows 2027 will give: said before it starts

Few. Landsat Level-2 scenes reach the catalogue 2 to 67 days after the image (429 scenes over England, 15 August to
14 December 2026, checked in #964): **15% within 3 days, 26% within 5**. EA samples a lake on few days, and a clear
image within 5 days before a sample is rare. Replaying 2024-26 with those delays:

| Per May to September season, 2024-26 rate | All 150 lakes | Linked lakes |
|---|---|---|
| EA rows | 1,261 | 258 |
| Rows with a clear image 0 to 5 days before (no delay) | 58 | 25 |
| **Expected with the reading in the catalogue at issue** | **about 6** | **about 3** |

So **the expected result of the 2027 read is "too few to judge"**, and the gate would take decades at this rate. The
log is still worth running, for three reasons: summer catalogue delays have never been measured (the 429 were August
to December), and the log records when each scene first appears; the candidate and rule are frozen, so any later
season or a faster source is judged without choosing again; and it costs no money.

What would make it answerable is not more waiting:

- **A thermal reading that arrives within a day or two.** Landsat's Real-Time Level-1 scenes (USGS M2M) or Sentinel-3
  SLSTR (Copernicus Data Space) are near real time, and each needs a free account, which is Ethan's step. With no
  delay EA rows give about 58 a season: still about 5 seasons to the gate.
- **Daily truth at the lakes.** UKCEH's buoys measure water temperature every day at a few Cumbrian lakes; their
  reuse terms wait on Ethan (#959).

**Cumulative rule, fixed now.** The log runs each May to September while its switch is on. Each 31 January a report
gives the counts only: rows, lakes, linked rows, and the summer catalogue delays. The verdict is read once, at the
first 31 January when the judged rows reach the gate. Counting rows does not look at the outcome.

**Secondary readout at the first read (exploratory, not the judgement).** The same frozen candidate on every 2027 EA
row with a clear image 0 to 5 days before it, read once in 2028, with live from archived air: whether the correction
helps when the reading arrives in time. It is labelled not issue-time.

## The shadow log

A step in the site build, behind `DIPCAST_LAKE_SAT_SHADOW=1` (off), on UK dates 1 May to 30 September, once a UK day:

1. **Catalogue.** Search the Landsat 8 and 9 Level-2 scenes of the last 30 days over the 150 lakes (Planetary
   Computer, anonymous, 1 or 2 requests). Every scene not seen before is added to `lake_sat_scenes_v1.parquet` with its
   image time and the time it was first seen: the issue-time availability, and the summer delays.
2. **Read.** Each scene first seen today whose image is at most 5 days old is read for every shadow lake its footprint
   holds, with #964's code unchanged. Each scene and lake pair is read once.
3. **Issue.** For each lake with a clear reading 0 to 5 days old: one Open-Meteo request for all such lakes (the
   build's forecast endpoint and variables, 40 past days so the 30-day air to the image day is there, booked in the
   build's daily allowance; 40 days cost Open-Meteo's count the same as 31). live(d), live(a), x, the candidate, both
   shown, the reading, its scene and first-seen time, and the candidate file's sha256 are added to
   `lake_sat_shadow_v1.parquet` with the issue time. Never rewritten, only added to.
4. **Fallback and failures.** No fresh reading: no row, and the page and estimate are untouched either way (the
   shadow publishes nothing). A cap, a 429, a server error or a missing air series stops that day's step with one
   warning in the build's health; it never stops a build.

**Size.** In summer about 4 new scenes a day, each about 30 requests for the lakes it holds: about 130 requests and
2 MB a day, 20,000 requests and 350 MB a season (inferred from #964's 17 KB a request and #971's reads). Open-Meteo: 0
to 10 location calls a day. Caps: 2,000 requests and 100 MB a day on a ledger a day.

## What Ethan does, before 1 May 2027

1. In `.github/workflows/site.yml`, add `DIPCAST_LAKE_SAT_SHADOW: ${{ vars.DIPCAST_LAKE_SAT_SHADOW }}` to the build
   step's env, and add `state/lake_sat_shadow_v1.parquet` and `state/lake_sat_scenes_v1.parquet` to the state files
   the publish step copies to the release (the loop over optional files). Claude cannot push workflow files.
2. Set the repository variable `DIPCAST_LAKE_SAT_SHADOW` to `1`.

You will know it worked when a build's health shows `lake_sat_shadow` with `"on": true` and, from 1 May, a scene
count. Rollback: delete the variable.

## Read

**Owner:** LAKE-TEMP. **First read: 31 January 2028**, counts, the summer delays and the secondary readout; the verdict
only if the gate is reached. The scorer is `scripts/lake_sat_shadow.py` (`judge`), fixed with this statement.

## Run log

1. 15 December 2026: this statement and the two frozen files, before any shadow code or 2027 row.
