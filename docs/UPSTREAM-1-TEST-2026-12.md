# UPSTREAM-1: the held-out test, read once

Read 20 December 2026, 02:00 UTC, on Ethan's instruction that day: score the untouched years once, with the frozen
3-hour rise window. Research only. Nothing on the site changes and no switch is proposed.

## Short answer

**No pair passes.** Wharfe at Addingham and Coquet at Rothbury, the two pairs that met every bar in development, both
give 3.5 to 4 hours more notice than the spot gauge's own trend on unseen years, and both catch most rises. Both fail
on false alarms alone: 37% and 41% of upstream flags had no rise at the spot gauge within N + 3 h, against a bar of
1 in 3 (33%). By the protocol a failed pair stays failed. No upstream line goes on a place page from this test.

## What ran

- `scripts/upstream_one_test.py`, committed (9c3eca21) before any test-year reading was fetched. It checks the frozen
  file's SHA-256 (`6c8f1b01…`) against its `.sha256` file and the frozen `code_sha256` of `scripts/upstream_one.py`
  (`8ba69f59…`), and stops if either changed. It reuses the frozen code's onset, comparator, scoring, bootstrap and
  bar functions unchanged.
- Pairs: the 12 the frozen file marks eligible (none dropped for mostly negative lags). N, the EA usual ranges and
  eligibility are the frozen values; nothing was refitted.
- Data: EA Hydrology 15-minute levels, October 2020 to September 2024 only. 23 measures x 4 water years = 92 requests,
  sized before the fetch. The script refuses any request outside those dates. Suspect, Rejected and Missing readings
  dropped, as in development.
- Rules: rise of more than 0.2 of the EA usual range within 3 h, at most one a 48 h; delay d = 1.5 h (primary) and
  3 h (sensitivity). Bootstrap 2,000 draws over storm blocks, seed 20261219.
- Output: `UPSTREAM-1-TEST-2026-12.json` (every pair, both delays, pooled figures).

## The two river pairs that passed development

| River, spot from upstream | Period | Rises | Extra notice, h (95%) | Hits | False alarms | Lag honesty | Meets bar |
|---|---|---|---|---|---|---|---|
| Wharfe at Addingham from Netherside Hall | development 2015-20 | 151 | 3.5 (3.5, 3.75) | 0.91 | 0.29 | 0.96 | yes |
| | **test 2020-24** | 97 | **3.5 (3.25, 3.5)** | **0.91** | **0.37** | **0.94** | **no** (false alarms) |
| Coquet at Rothbury from Alwinton Bridge | development 2015-20 | 59 | 3.75 (3.25, 4.5) | 0.86 | 0.25 | 0.90 | yes |
| | **test 2020-24** | 34 | **4.12 (3.5, 5.75)** | **0.85** | **0.41** | **0.76** | **no** (false alarms) |

At d = 3 h the Wharfe's hits fall to 0.49 and the Coquet's to 0.59; both still fail on false alarms.

Readings coverage on the test years: Wharfe spot 99.9%, upstream 99.7%; Coquet spot 100%, upstream 91.1%. Gaps do not
explain the result. Flags whose follow-up window lacked spot readings were left out of the false-alarm count, as frozen.

## All 12 eligible pairs, d = 1.5 h

| Spot gauge from upstream | Rises | Flags | Extra notice, h (95%) | Hits | False alarms | Lag honesty | Meets bar |
|---|---|---|---|---|---|---|---|
| Wharfe, Addingham (F1903) from Netherside Hall (F1906) | 97 | 139 | 3.5 (3.25, 3.5) | 0.91 | 0.37 | 0.94 | no |
| Coquet, Rothbury (022009) from Alwinton Bridge (022014) | 34 | 44 | 4.12 (3.5, 5.75) | 0.85 | 0.41 | 0.76 | no |
| Wye (Derbyshire), Ashford (4023) from Buxton (4197) | 40 | 91 | 4.5 (4.38, 5.5) | 0.93 | 0.65 | 0.87 | no |
| Eden, Great Corby (762505) from Temple Sowerby (760502) | 28 | 58 | 4.75 (4.38, 5.0) | 0.86 | 0.62 | 0.92 | no |
| Tame, Tamworth (4069) from Lea Marston (4080) | 88 | 223 | 5.75 (5.25, 6.25) | 0.89 | 0.70 | 0.85 | no |
| Eden, Temple Sowerby (760502) from upstream (760115) | 58 | 90 | 2.0 (0.5, 2.5) | 0.41 | 0.57 | 0.71 | no |
| Ribble, Low Moor (710301) from Penny Bridge (710102) | 75 | 105 | 0.0 (0.0, 1.75) | 0.39 | 0.68 | 0.79 | no |
| Avon, Barton Farm (53155) from 53143 | 13 | 39 | 0.5 (0.0, 3.0) | 0.31 | 0.87 | 0.50 | no |
| Teme, Ludlow (2625) from Criftin Ford Bridge (2537) | 4 | 54 | 0.0 (0.0, 0.0) | 0.0 | 1.0 | n/a | no |
| Stour, Langham (E22678) from Westmill (E22539) | 10 | 0 | 0.0 (0.0, 0.0) | 0.0 | n/a | n/a | no |
| Thames, Trowlock Island (3404TH), lock reach | 227 | 111 | 0.0 (0.0, 0.0) | 0.22 | 0.59 | 0.67 | no (managed) |
| Derwent, Mytham Bridge (4037), below reservoirs | 9 | 112 | 0.0 (0.0, 4.25) | 0.33 | 0.97 | 0.0 | no (managed) |

Pooled, the 10 unmanaged pairs: 447 rises, median extra notice 3.75 h (3.5, 4.0), hits 0.70, false alarms 0.63.
Pooled, all 12: 683 rises, 2.75 h (2.25, 3.25), hits 0.53, false alarms 0.66.

## What this shows

- **The notice is real and held up on unseen years.** On the two long pairs the upstream gauge flags 3.5 to 4 hours
  before the spot gauge's own trend would, and catches about 85 to 90% of rises. The development figures for extra
  notice, hits and lag honesty reproduced closely.
- **The false-alarm rate did not.** It rose from 0.29 to 0.37 (Wharfe) and from 0.25 to 0.41 (Coquet). An upstream
  rise of 0.2 of its range in 3 h is followed by a matching rise downstream less often in 2020-24 than in 2015-20.
  Why is not shown here. Candidates are rain falling only on the upper catchment, and smaller upstream rises that
  attenuate before the spot gauge.
- **Across all pairs, false alarms are the binding limit.** Every pair with useful notice fails that bar.

## What would be a new, separately stated rule (not run)

A failed pair stays failed under UPSTREAM-1. Any of these is a new rule that needs its own statement before data, and
prospective scoring (the shadow route), not another read of these years:

- A larger upstream threshold (for example 0.3 of the range), or requiring the upstream rise to continue for a second
  hour, to trade hits for fewer false alarms.
- Wording that states the miss rate ("about 6 in 10 upstream rises reach here") instead of a yes/no flag. That is a
  product and wording choice for Ethan, and it still needs a prospective log.

The Worker gauge cache (fresher readings) is still worth having for the river chart. It no longer has an upstream
line waiting on it.
