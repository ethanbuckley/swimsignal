# River level ahead: release check, 19 December 2026

The switch has been on since 15 December, but no swimmer has seen the forecast. The build makes the rows and puts
them in the page data. The live pages never draw them. This PR adds the missing line. No switch changes.

## What is live

Checked on 19 December 2026, about 13:30 UTC, against swimsignal.co.uk.

- **Switch.** `switches.toml` has `DIPCAST_RIVER_LEVEL_AHEAD = "a"` and the shadow log on (since 15 Dec, PR #1003).
- **Data.** `data/spots-lite.json` and `data/spots.json` carry `river_state.ahead` (days 1 to 3) and
  `ahead_wording: "a"` at 51 of the 113 places with a gauge reading, from 42 gauges. Build health:
  `{"state": "done today", "read_by_spots": 42, "logged_before": 42, "spots_shown": 51}`.
- **Pages.** The forecast is not drawn anywhere. The wording lives in `outing.js` (`levelAhead`). Two things call it:
  the old Plan cell (`outingCells`) and `dayplan.js`. Neither runs on the live site. The home page, `/plan/` and every
  `/spot/<id>/` page run the redesign (`preview/model.js`, `preview/app.js`), and that never calls `levelAhead`.
  `dayplan.js` is not loaded at all, and `/classic/` is a moved notice. On the live Ilkley page (Wharfe at Cromwheel),
  `levelAhead` returns "Forecast for tomorrow: usual for this gauge" from the page's own data, but no element on the
  page contains "for this gauge".
- **Why.** PR #991 (15 Dec) put the line in the Plan cell named in `docs/DESIGN.md` ("River level on the next days").
  That cell belonged to the classic page. The redesign had already replaced it on 25 November.

## The fix in this PR

`preview/model.js`, `answer()`: on a later day, a river place whose gauge has a row for that day gets one extra row in
the Conditions box. It is keyed "River level forecast", with the exact wording the switch letter picks (from
`levelAhead`) and the note "Gauge at X. An estimate from a recent reading and the rain forecast, not a reading. Not part
of the level." The design rules hold:

- Today keeps the measured reading alone. The forecast row appears only on days 1 to 3.
- Nothing appears on day 4, at a lake, for a stale gauge, or with the switch off.
- It is not keyed "River level", so `app.js` never stamps it with a reading time and never swaps today's reading in
  for it.
- It never sets a colour or the pollution level.

Tests are in `tests/site_level_ahead.test.cjs`. All 1,477 site tests pass, and the browser smoke test loads 42 pages
with no script error.

## The shadow log is collecting

The state release's `verification_archive.duckdb`, read on 19 Dec, has source `shadow_river_level_ahead_v1`:

| Issue day (UTC) | Rows | Gauges | First issue |
|---|---|---|---|
| 15 Dec | 168 | 42 | 12:22 |
| 16 Dec | 164 | 41 | 07:41 |
| 17 Dec | 156 | 39 | 06:38 |
| 18 Dec | 168 | 42 | 07:38 |
| 19 Dec | 168 | 42 | 07:20 |

That is four leads per gauge, with persistence (the level at issue) logged as the comparator. 42 of the 44 scored
gauges are read, because only 42 have a listed place. On 15 Dec, 38 rows a lead are labelled "not logged: copied after
issue". Nothing has been scored yet. The monitoring read is due on or after 1 June 2027.

**A records problem.** The archive labels days 1 to 3 as `production` from 15 Dec onwards, because the switch was on
(`verification_archive.py`, line 426). No swimmer saw them until this PR goes live. Any later analysis of what was
shown should treat 15 Dec to the deploy date as shadow only. I have not edited the archive.

## The evidence

This is the frozen-model backtest from [the record](RIVER-LEVEL-AHEAD-2026-12.md). The models were frozen before the
read. They were scored once, on issue days from 1 Feb 2025 to 26 Nov 2026 that played no part in choosing them: 44
gauges in 18 river systems, about 27,400 rows a lead.

| Day | Forecast error | Persistence | Ratio (95% interval) | Band right vs persistence | Verdict |
|---|---|---|---|---|---|
| 1 | 0.060 m | 0.081 m | 0.74 (0.66 to 0.84) | 90.5% vs 87.8% | pass |
| 2 | 0.079 m | 0.104 m | 0.77 (0.68 to 0.86) | 86.5% vs 84.4% | pass |
| 3 | 0.094 m | 0.117 m | 0.80 (0.73 to 0.88) | 83.7% vs 82.3% | pass |
| 4 | 0.109 m | 0.126 m | 0.86 (0.80 to 0.94) | 80.5% vs 80.7% | fail, not shown |

Most of the gain is from October to April. From May to September the forecast is close to persistence.

## The gauges where it does worse than persistence

From `docs/river-level-ahead/result.json`, per gauge, held-out rows. A ratio over 1 means more error than "the river
stays where it is". The band difference is in percentage points, forecast minus persistence.

| Gauge | Error ratio, days 1 to 3 | Band difference, days 1 to 3 | Places showing it now |
|---|---|---|---|
| Avon at Salisbury (43165) | 1.46, 1.57, 1.50 | −3.0, −3.4, −4.8 | 1 |
| Avon at East Mills (43123) | 1.27, 1.73, 1.89 | −2.1, −9.6, −12.8 | 1 |
| Stour at Lamarsh (E21227) | 1.22, 1.15, 1.02 | −4.2, −3.5, −3.3 | 1 |
| Teme at Ludlow (2625) | 1.22, 1.20, 1.09 | −2.3, −5.0, −4.5 | 1 |
| Tone at Taunton (52111) | 1.17, 1.40, 1.36 | −0.9, −1.5, −2.3 | 1 |
| Derwent at Yorkshire Bridge (4001) | 1.06, 1.03, 1.04 | −8.1, −11.0, −11.4 | 1 |
| Avon at Bathford (53129) | 1.01, 1.04, 1.08 | −0.9, −5.0, −5.6 | 1 |
| Stour at Langham (E22678) | 1.05, 1.02, 0.95 | 0.0, −1.5, −1.7 | 1 |
| Thames at Farmoor (1100TH) | 1.00, 0.97, 0.90 | −0.8, +1.2, +3.5 | 2 |
| Thames at Sutton Courtenay (1800TH) | 1.00, 0.97, 0.92 | +1.8, +0.7, +0.8 | 3 |

Ten gauges are over 1 on day 1. The two Thames gauges only just are (1.002 each before rounding, on errors given to 0.1 mm).

## Recommendation: withhold seven gauges now (decided 19 Dec 2026)

**Decided by Ethan on 19 Dec 2026: withhold the seven, as a display choice pending investigation.** They are listed in
`data/research/river_level_ahead_withheld.json`, which `river_level_ahead.attach()` reads. The forecast is still made
and logged at these gauges, so the shadow log stays complete. Their readings and the river level chart stay on the
page. The recommendation as written before the decision:


I recommend withholding the forecast row at the first seven gauges in the table. At each of them, the error is above
persistence on day 1 and the band is right less often than persistence on all of days 1 to 3. That covers 7 of the
51 places now carrying the data.

- **For.** Withholding only removes a line, so it cannot overstate anything. At these gauges the backtest says
  "about where it is now" beats our forecast. At Yorkshire Bridge the band is wrong 8 to 11 points more often than
  persistence. A wrong "usual" there is the kind of error a swimmer would act on.
- **Against.** The gauges were picked after seeing held-out rows. That is why the record does not pick a fallback
  from these figures. Withholding is still conservative: it claims nothing new and changes no score. But it should not
  be counted as part of RIVER-LEVEL-AHEAD-2, which chooses its fallback on development rows only.
- **Not recommended.** Langham, Farmoor and Sutton Courtenay are level with persistence within rounding, and Thames
  bands are better on days 2 and 3. Keep them.

Built as a separate file rather than an edit to the frozen `river_level_ahead.v1.json`, so the scored gauge list stays
byte for byte what the read used. Each of the seven feeds one place, per the table above.

## Expired and superseded forecasts (19 Dec 2026)

Ethan: hide genuinely expired or superseded forecasts, but never hide one only because a reading differs from a daily
mean. The rule:

- **In the build** (`attach()`): only rows issued on the build's own UTC day go on the page. A day whose issue has not
  been made yet (before 06:00 UTC) or failed shows none, not yesterday's. Days 1 to 3 are always after that day.
- **On the page** (`outing.js`, `aheadCurrent`): a page can hold an older build's data (a failed deploy, the offline
  copy). A row is dropped when its day has started in the UK, or when it was issued more than 30 hours before now.
  The longest gap between first issues from 15 to 19 Dec was 25 hours (06:38 on 17 Dec to 07:38 on 18 Dec), so 30
  hours allows for a late build and nothing older. A row with no issue time
  keeps the day rule alone. The Conditions row on a later day's tab and the chart's bars and lines both use it.

## The 0.12 m warning: a threshold for each gauge? (exploratory, 19 Dec 2026)

The page warns "Readings since then are well above/below this forecast" when the reading shown is more than 0.12 m
from the day-1 forecast mean (twice the pooled day-1 error of 0.060 m), or in another band word. Ethan asked whether a
threshold for each gauge would be better, for example twice that gauge's own day-1 error in the frozen backtest.

How it was checked: `scripts/river_level_ahead/warning_threshold.py`, output in
`docs/river-level-ahead/warning-threshold-2026-12-19.json`. Inputs: the shadow log's day-1 rows for issue days 15 to 19
Dec (a copy of the state release's `verification_archive.duckdb`) and each gauge's 15-minute EA readings to 18:15 UTC
on 19 Dec (the river level chart's store). For each issue, every reading after the issue time and before the end of
that UTC day (when the page would show it) is compared with the day-1 forecast. 36 gauges had both, 176 issues and
11,094 readings. This is seen data from one wet week: exploratory, not a test.

| Rule | Readings it fires on | Issues it fires on | Day-1 forecast error when it fired / did not | Persistence error, same split |
|---|---|---|---|---|
| 0.12 m (live) | 34.6% | 94 of 176 | 0.231 m / 0.062 m (54 / 54 days) | 0.302 m / 0.069 m |
| 2 × the gauge's day-1 error | 35.8% | 104 of 176 | 0.199 m / 0.088 m (57 / 51) | 0.264 m / 0.098 m |
| the larger of the two | 26.3% | 80 of 176 | 0.234 m / 0.082 m (46 / 62) | 0.311 m / 0.092 m |

The error split uses the 108 issues whose target day was complete in the readings (target days 16 to 18 Dec). For
comparison, the band-word part of the rule fired on 17.7% of readings on its own.

What it shows:

- Twice each gauge's error ranges from 0.031 m (Dove at Izaak Walton) to 0.314 m (Wye at Lydbrook). On steady gauges
  it fires far more than 0.12 m: Tone at Taunton 75% against 16%, East Mills 60% against 3%. On fast rivers it fires
  far less: Severn at Buildwas 17.5% against 96.5%, where 0.12 m is inside the forecast's ordinary error.
- The live 0.12 m rule separated bad forecasts from good ones better than twice-each-gauge's-error did on this week.
  The larger of the two quietened it on fast rivers and kept the separation.
- On days the warning fired, persistence was wrong by more than the forecast was. So the warning marks a hard day to
  forecast, not a forecast worse than "it stays where it is". That supports Ethan's rule: keep the warning, and don't
  hide a forecast because it fired.

Proposal, not switched: keep 0.12 m for now. The candidate to read next is the larger of 0.12 m and twice the gauge's
day-1 error, on a longer and drier stretch of the shadow log (at least four more weeks) before any change. Per gauge
figures are in the JSON file and the PR.

## Other things to know before relying on it

- **One issue a day.** The row is made at the first build at or after 06:00 UTC and is not refreshed. On 19 Dec at
  Ilkley, the day-1 forecast was 0.63 m while the 13:45 reading was 1.11 m. Both fall in the usual band, but in a fast
  rise the forecast can lag what the gauge shows. The note says "from a recent reading" for that reason.
- **Raw live readings.** The backtest used quality-checked levels. The parity check (90 issue-leads at 6 gauges,
  within 1.5 cm) covered the code, not the live feed.
- **Rollback stays as recorded.** If the monitoring read shows a day worse than persistence (ratio over 1.0), that
  day is dropped. To turn it off, set the repository variable `DIPCAST_RIVER_LEVEL_AHEAD` to 0.
