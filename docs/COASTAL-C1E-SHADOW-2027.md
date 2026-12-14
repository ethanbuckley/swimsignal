# C1e at issue time: the 2027 shadow on English beaches

Written 4 December 2026, before any 2027 sample exists. Owner: research sessions. It adds a second log beside C1's
(`docs/COASTAL-C1-SHADOW-2027.md`) and changes nothing in that protocol or its table.

## The question

C1e (`docs/COASTAL-C1E-STATEMENT-2026-12.md`, frozen `c1e_frozen.v1.json`, SHA-256 `2a350fab…`) beat the same model
without rain on the 2012-21 English seasons for enterococci over 185 per 100 ml, using ERA5-Land rain at each sample's
time. That read was development evidence: pooled after-rain shares for those seasons had been seen first. **Does C1e
keep its gain over C0e when its rain is what the build has at issue time, on a season nobody has seen?** This is the
blind read the December one could not be. Nothing on the site changes from this protocol or its log.

## What is logged (`shadow_coastal_c1e_v1`, `src/dipcast/coastal_c1_shadow.py`, spec `C1E`)

Everything is as C1's shadow except the model, the line and the count:

- **When, rain, site rate, one row a day.** As C1's protocol, word for word: May to September 2027, the first build at
  or after 06:00 Europe/London, forecast-cell rain over the 24 and 72 hours to 12:00 local, at most 30 hours old, each
  window at least 90% covered. The two logs read the same cached cells in the same build.
- **Last sample.** The enterococci count of the site's latest statutory sample the build holds, if taken in 2027
  before `issued_at`: `x1 = log10(enterococci) − 1`, else `x2 = 1`. If that sample has no enterococci count the row
  is logged as having no last sample (see the limits).
- **Figures.** C1e's chance of a count over 185 (null when either rain window is not covered), C0e's (always) and the
  month-and-site reference. Every input is logged with them, plus the frozen file's hash and the code version.
- **Fetching.** None of its own. It uses the cells C1's shadow fetches, so it costs no Open-Meteo call.

## How it will be judged (on or after 15 October 2027)

- **Rows.** The EA's 2027 statutory (MS) intestinal enterococci results at English coastal bathing waters, 1 May to
  30 September, each joined to the log row for its site and local day with `issued_at` before the sample time. A
  sample with no such row, or a row with no C1e figure, is counted as uncovered and reported; it is not scored.
- **Primary.** Brier score for over 185, C1e minus C0e, on the covered rows. Interval: 95% percentile, 2,000 bootstrap
  resamples of whole ISO weeks, seed 20270502.
- **Pass.** The interval lies wholly below 0.
- **Also reported, deciding nothing:** the within-beach rank correlation of C1e and of C0e with the measured count;
  coverage by month; C1e against the reference; whether C1 and C1e flag the same samples (the share of samples over
  either line that sit in each model's top tenth).

## What each outcome leads to

| Outcome | What follows |
|---|---|
| Pass | Issue-time C1e is supported on the coast. With a C1 pass, the 2028 wording record for English beach cards may rest on both counts; with a C1 fail, it says rain orders enterococci and not E. coli, and the record says so |
| Fail | Beach cards keep counts only for enterococci. The record says whether the loss is the rain or the model, from C1's forecast-against-ERA5-Land comparison |
| Too few covered rows (under 2,000) | The season could not judge it; the log continues into 2028 unchanged |

## Fixed now and not changed later

C1e, C0e and the reference as frozen; the 185 line; everything this protocol takes from C1's; the join; the metric,
interval, seed and pass rule. A change after 1 May 2027 starts a new versioned table and protocol.

## Known limits

- In the fit, a sample's last sample was the previous one with an enterococci count. The log can only see the latest
  sample: if it has no enterococci count the row says no last sample. 57 of 32,868 fit-year samples had none.
- The limits in C1's protocol apply here unchanged: windows end at 12:00, and a beach whose cell is never fetched
  gives uncovered rows.
- Two models read on one season are two reads. Each has its own pass rule; neither result is used to explain away the
  other.
