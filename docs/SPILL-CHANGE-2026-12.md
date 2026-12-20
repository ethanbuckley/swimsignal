# Spill change after allowing for the weather: statement, written before any held-out score

Written 20 December 2026 against main `de446ce`. Project ID **SPILL-CHANGE**. Owner: the Claude session "galileo
sprint 20 Dec". A new candidate. It supplies the expected-count method that RESTORE (register, "did the restoration
work?") needs, from data this container can read. It does not run RESTORE and does not change RESTORE's row.

This statement, the scoring code and its tests are committed and pushed before any 2025 figure for a single overflow
is computed. The chosen settings and the code's hash are committed in a second push, also before the 2025 read.
Nothing above the line "Result" changes after the read. If something must change, both versions are kept and the
change is stated.

Nothing on the site changes. No forecast, frozen file, active window, seal or the 2027 primary evaluation is touched.
**This is not a water test and not a safety statement.** A spill count is what a water company reported to the
Environment Agency; fewer spills upstream does not mean the water is clean or safe to swim in.

## The product question

Each place's Overflow history page (`spot/<id>/profile/`, DESIGN "Overflow history and the page for groups") shows the
spills reported upstream in each year 2021 to 2025, with nothing that allows for the weather. Spill counts move mostly
with rain. A swimmer, an organiser writing an annual risk assessment, or a council reading "spills fell by a third in
2025" cannot tell a dry year from a real change. The question a page could answer:

> Upstream of this place, did the overflows report more or fewer spills this year than the weather alone explains?

## The research question

Can an expected count built only from **nearby overflows in the same year** (which saw much the same weather) predict
an overflow's spill count in a year it played no part in fitting, better than (a) ignoring the weather and (b) a
company-wide adjustment, with honest intervals?

This is a **hindcast of a past year, not a forecast**. The expected count for year T uses other overflows' reported
counts for year T. That is legitimate for explaining a past year; it can say nothing about a future one.

## Data

- **EA Event Duration Monitoring annual returns**, `data/processed/annual_returns.parquet` (sha256 `9f8604f9…`, the
  copy the tank-variant record used), from the EA's `edm_annual_returns_all_years_public` service, Open Government
  Licence v3.0. Per overflow and year: the 12/24-hour counted spills, spill hours, and the share of the year the
  monitor worked (`edm_operational_pct`). Years 2021 to 2025.
- **The overflow ledger**, `data/research/overflow_ledger.v1.json` (sha256 `b705b5ee…`): which overflows are upstream
  of each listed place (1,414 overflows, 121 places, 2,099 links). Used only to group overflows by place; its model
  weights are not used in the counts.
- Nothing is downloaded. No Open-Meteo, EA API or Copernicus request is made.

### Cleaning rules, fixed now

1. Drop rows with no `site_id`.
2. Keep rows with `has_data` = 1 and a non-missing spill count.
3. Where an overflow still has more than one row in a year, drop that overflow-year (ambiguous). Count them.
4. An overflow-year is **usable** when its monitor worked 90% or more of the year.
5. Position: the row's OSGB easting and northing (metres); an overflow with none in the target year is not scored.

## The unit and the target

An overflow in target year T, scored when it is usable in T and in both base years T-2 and T-1. Target: its counted
spills in T (the 12/24 count). `b` is the sum of its counts in the two base years.

## The three ways of setting the expected count E

A pseudo-count of 0.5 is added to `b` in every model alike, so an overflow with no spills in its base years still gets
an expectation above zero.

- **R0, no weather:** E = (b + 0.5) / 2. Last two years' average.
- **R1, company-wide:** E = (b + 0.5) x S_T / S_B, where S_T and S_B are the summed counts in year T and in the two
  base years over every other scored overflow of the same company. (S_B covers two years, so the ratio carries the
  factor of a half.)
- **C, nearby overflows (the candidate):** the same ratio over the scored overflows within `r` km of this one,
  excluding itself; if fewer than `m` are within `r`, the `m` nearest instead. If S_B is 0 (in R1 or C), no change
  is assumed: E = (b + 0.5) / 2, as R0.

**Settings chosen on development years only:** r in {10, 20, 40} km and m in {10, 30}, six settings; the one with the
lowest mean Poisson deviance over the two development years pooled is frozen. No other setting, form or input is tried
without a new statement.

**Interval:** a negative binomial with mean E and variance E + E²/k. One k per model, fitted by maximum likelihood on
the development years pooled, frozen with the settings. The 80% interval is the 10th to 90th percentile.

## Splits and leakage safeguards

| Role | Target year | Base years |
|---|---|---|
| Development | 2023 | 2021, 2022 |
| Development | 2024 | 2022, 2023 |
| **Held out, read once** | **2025** | 2023, 2024 |

- The script refuses target year 2025 except through its `heldout` step, which checks that the frozen file's sha256
  matches the committed `.sha256` and that the scoring module's own hash matches the one in the frozen file.
- **What I have already seen of 2025:** while choosing this project I printed England's total counted spills by
  year (2024: 450,398; 2025: 292,119) and the count of overflows whose monitor worked 90% or more each year. Nothing
  about a single overflow or a region in 2025. No setting below depends on a 2025 figure; the grid and the bars were
  fixed before any model was fitted.
- 2025 returns have been used by other projects (the overflow ledger season, the GFS backtest) for other models.
  Nothing about this model was chosen after seeing them; it is fitted on 2021 to 2024 only.
- The ratio for an overflow never uses that overflow's own year-T count (it is excluded from its own peers and from
  its company's sum).
- **River systems:** intervals resample 50 km OSGB grid squares (the weather is shared within them), 2,000 times,
  seed 20261220. Results are also reported by company, as a guardrail.

## Metrics and bars (held-out 2025)

1. **Better than the company-wide adjustment:** C's mean Poisson deviance is at least 5% lower than R1's (point
   estimate of (D_C − D_R1) / D_R1 at or below −0.05), and the upper end of its 95% interval is below 0.
2. **Better than ignoring the weather:** the upper end of the 95% interval of (D_C − D_R0) / D_R0 is below 0.
3. **Honest intervals:** C's 80% intervals hold between 75% and 85% of overflows' 2025 counts, and at least 70% in
   every company with 100 or more scored overflows.
4. **Place level (decides whether a place line may carry a range):** for each listed place with at least 3 scored
   overflows upstream, the expected sum uses peers that exclude every overflow upstream of that place, and its 80%
   range comes from 20,000 independent negative-binomial draws (seed 20261220). The 80% ranges hold between 65% and 90%
   of places' 2025 sums. Wider than condition 3 because places are few and share overflows.

Reported beside the bars, not deciding: mean absolute error of log(1 + count); spill hours with the same three models
(secondary target, no bar); the share of overflows outside their 95% interval (a "changed beyond the weather" flag),
expected near 5% if nothing changed, more if things did.

## What each outcome leads to

- **1, 2 and 3 pass:** C is the weather adjustment for RESTORE's descriptive file and for an internal prototype that
  shows each place's observed and expected counts. If 4 passes too, the place line can carry its range. Any line on a
  public page goes behind a switch that is off, with wording Ethan approves; whether a company is named in a
  before/after figure stays his decision (RESTORE).
- **1 fails, 2 passes:** the company-wide ratio R1 is used instead if it too beats R0 (same interval check on R1).
  The nearby-overflow form is archived as stated, reopened only with rain data per overflow (RESTORE's original route).
- **3 fails:** figures can be shown as observed against expected only, with no range and no word such as "more than
  the weather explains". Next candidate: k by size of expectation, under a new statement read on the 2026 returns.
- **4 fails, 1 to 3 pass:** places get the observed and expected sums without a range, and the per-overflow table.
- **2 fails:** neither adjustment beats "last two years". Archive with reopen-when: rain per overflow is available.

Every outcome gets the prototype and the record; none changes a public page.

## Amendment A1, after the development run and before the held-out read (20 December 2026)

The development run (2023 and 2024 only) chose r = 20 km, m = 30. The single-k intervals held **91%** of overflows'
counts in their 80% range in both development years, and the place ranges held 95%: too wide. The cause, checked on
the development years: one k is pulled down by a few overflows whose counts jumped, so large expectations get ranges
far too wide (97.6% held where E is over 40).

A1 adds a second interval, not a second model: one k per band of the expectation (E under 2, 2 to 10, 10 to 40, 40
and over), fitted by maximum likelihood on the same development years. On them it held 84% and 85% overall, 72% or more
in every company, and 75% and 70% of places.

The original condition 3 and 4 stay as stated and are reported as stated. A1 is scored on 2025 against the **same
bands**, as conditions 3a and 4a. If 3 and 4 fail and 3a and 4a pass, a place's range in the prototype uses A1 and says
that the banding was chosen after the development run. Conditions 1 and 2 and every setting are unchanged.

The point estimates on the development years, for the record before the read: C against R1, −0.9% in 2023 (95%
interval −2.8% to +0.7%) and −5.8% in 2024 (−7.8% to −3.9%); C against R0 −17.5% and −18.0%; R1 against R0 −16.7% and
−13.0%. So condition 1 is uncertain going in; conditions 2 should pass if 2025 behaves like the development years.

## How to run

```
S=<scratch>; DIPCAST_ROOT=$S/root DIPCAST_STATE=$S/state \
  python scripts/spill_change/spill_change.py develop --out $S/out      # 2023 and 2024 only
python scripts/spill_change/spill_change.py freeze --dev $S/out/dev.json # writes the frozen file and its hash
python scripts/spill_change/spill_change.py heldout --out $S/out         # 2025, once
python scripts/spill_change/spill_change.py places --out data/research/spill_change.v1.json
```

The script reads two committed files and writes only where it is told. It imports nothing from `dipcast`.

---

## Result

**Wording note, added 20 December 2026 after the result.** The statement above was written as "allowing for the
weather". The adjustment chosen (R1) is the same company's other overflows in the same year. That ratio carries
everything those overflows shared that year: the weather, and also company-wide changes such as improvement work,
operations or how monitors count. So this record's results describe spills against **shared annual changes at the
company, not weather alone**, and make no weather or causal attribution. The statement above is left as written.

Read once, 20 December 2026 at 13:17 UTC, from frozen file `ab882702…` (commit `a66db52`, pushed before the read).
Output as produced: `docs/SPILL-CHANGE-2026-12-heldout.json`. 10,847 overflows scored in 2025, in 81 clusters of
50 km squares. Cleaning dropped 4,872 rows with no id and 110 ambiguous overflow-years across all years.

| Condition | 2025 (held out) | Bar | Verdict |
|---|---|---|---|
| 1. C against R1 | deviance −3.0% (95%: −4.9% to −1.5%) | −5% or better, upper end below 0 | **Fails as stated**: better, under the margin |
| 2. C against R0 | −47.5% (−52.9% to −42.3%) | upper end below 0 | Passes |
| 3. 80% intervals, one k | hold 91.3% | 75% to 85% | Fails (too wide) |
| 3a. A1, k by band | hold 85.6%; each company 78.2% to 92.9% | 75% to 85%, each 70%+ | Fails, by 0.6 points |
| 4. Place ranges, one k | 90.1% of 71 places | 65% to 90% | Fails, by 0.1 points |
| 4a. Place ranges, A1 | 73.2% of 71 places | 65% to 90% | Passes |

Beside the bars: R1 against R0 −45.9% (−51.4% to −40.5%). Mean deviance R0 13.36, R1 7.23, C 7.01. Mean absolute error
of log(1 + count) 0.673, 0.486, 0.474. Spill hours, same order: 0.942, 0.704, 0.691. Share outside the 95% interval
(C): 3.65%, under the 5% expected if nothing changed, because the intervals are too wide. By company, C's deviance is
lower than R1's at 6 of 10 companies and higher at 4 (Dŵr Cymru's English overflows 5.65 against 5.39, Southern 4.55
against 4.48, Thames 6.85 against 6.68, Yorkshire 8.18 against 8.15).

**What this establishes.** Allowing for the year matters a great deal: either adjustment roughly halves the error of
"same as the last two years" on a year nothing was fitted to. The nearby-overflow form is consistently a little better
than the company-wide one (development 2024 and held-out 2025 intervals exclude zero; 2023 does not), but by about 3%,
under the 5% set in advance as worth its extra complexity. Neither interval form is calibrated as stated: one k is too
wide; A1 is close (85.6% against a top of 85%) and its place ranges hold 73%.

**What follows, as stated.** Condition 1 fails and 2 passes, so the company-wide ratio R1 is the adjustment (it also
beats R0). Condition 3 fails, so the prototype shows observed against expected with **no range and no word** such as
"more than the weather explains". The nearby-overflow form is archived as stated. Reopen when: rain per overflow is
available (RESTORE's original route), or when a single scheme's before and after needs local weather that a
company-wide ratio cannot give. A1's near miss is not a pass; a banded interval returns only as a new candidate read
on the 2026 returns (published about spring 2027) under its own statement.

**Descriptive, not a test (2025, the prototype's R1 figures).** 71 of the 89 places with overflows upstream have a 2025
figure (3 or more overflows with a working monitor in 2023 to 2025). At 60 of the 71, reported spills fell by 20% or
more against the 2023 to 2024 average (median −41%). Against the expected count the median change is −3%, and 43 of
those 60 are within 15% of it. So most of 2025's large falls are in line with the company-wide change that year.

**Worked example: Wharfe at Cromwheel, Ilkley** (Yorkshire Water; 16 monitored overflows upstream in the ledger).
| Year | Counted | Reported | Previous 2 years' average | Expected (R1) | Left out |
|---|---|---|---|---|---|
| 2023 (development) | 9 of 16 | 489 | 425 | 524 | 7: monitor under 90% in 2021 or 2022 |
| 2024 (development) | 12 of 16 | 483 | 599 | 613 | 4: monitor under 90% in 2022 to 2024 |
| 2025 (held out) | 14 of 16 | 461 | 658 | 455 | Draughton Priors Lane CSO (84% in 2023), Low Mill Lane 179 CSO (68% in 2024) |

2025's 30% fall is about the same as the company-wide change that year. Totals for different years cover different overflows and
are not compared with each other. Ilkley's 2026 upgrades (UPGRADED-OVERFLOWS, #298) fall after these years; the 2026
returns are the first that could show them, and Ilkley stays labelled seen for RESTORE.

**Sources and their times.** EA EDM annual returns 2021 to 2025 (calendar years; each year's returns published the
following spring), committed copy sha256 `9f8604f9…`, unchanged before and after the run. Overflow ledger v1, generated
17 Nov 2026, sha256 `b705b5ee…`, unchanged. No request was made to any service.

## The prototype

`prototypes/spill-change/index.html`, reading `data/research/spill_change.v1.json` (`places` step). Not built into
the site and not linked from it. Serve the repository root and open `/prototypes/spill-change/#place=<spot id>`.
Each place shows, for 2023, 2024 and 2025: reported spills as a bar, the expected count and the previous two years'
average as marked lines, one sentence, which overflows were left out and why, and a table per overflow. States:
a place with fewer than 3 counted overflows gets no place figure and says why, with the overflow table still shown;
a place with no overflows upstream is not listed. Screenshots in `prototypes/spill-change/shots/` (phone 375 px and
desktop 1280 px, Ilkley; phone, Frensham Great Pond, one overflow upstream).

What would put a line on a public page: Ethan's wording, a switch that is off by default, and his decision on whether a
company is named in a before/after figure (RESTORE). The likely home is the Overflow history page, beside its yearly
table, as "Expected allowing for the year". Nothing here does that.

## The history-page preview (20 December 2026, off)

**New**, not reversing anything in `docs/DESIGN.md`. A section on the Overflow history page (`spot/<id>/profile/`),
after the yearly table and its weight note, shown only when `DIPCAST_SPILL_CHANGE_LINE=1`. It is not in
`switches.toml` or `site.yml`, so every build leaves it out until Ethan sets it after review.
Code: `src/dipcast/spill_change_line.py`, one call in `src/dipcast/profile.py`; tests:
`tests/test_spill_change_line.py`. Screenshots: `prototypes/spill-change/shots/history-preview-*.jpg`.

Why there and not elsewhere: the page already shows each year's reported spills for every overflow upstream, so the
one figure it lacks is what the year would have looked like at the company's pace. It does not touch the redesign's
files (PRs #1054 and #1064 change no file under `profile`), the place's main page, or the overflow record pages.
DESIGN.md keeps Overflow history "until the record carries" its tables (decision of the redesign, line 5498); if the
page goes, the section goes with it.

Wording, for Ilkley: "In 2025, the 14 overflows upstream with a monitor working at least 90% of the time in 2023, 2024
and 2025 reported **461** spills. In 2023 and 2024 they averaged 658 a year. If each had changed as much as its
company's other monitored overflows did from 2023 and 2024 to 2025, about **455** would have been reported. 2 of the
16 monitored overflows this research traces upstream are not counted: they did not meet that rule or had no usable
return." Then: what the comparison carries (the weather, and company-wide changes such as improvement work, how
overflows are run or how spills are counted), that it does not say why a count changed, and that spill counts are
not a water test.

Rules, from this record's result: numbers only, no range and no word such as "more than expected" (conditions 3 and
4 failed); the company-wide ratio only, and the code shows nothing if the file's model is not R1 or carries ranges;
the place file is pinned by SHA-256, so a regenerated file shows nothing until the hash is reviewed; a place with no
figure shows nothing. It sets no level, colour or alert, and nothing a swimmer is told changes.

Ethan's decision before any rollout: whether the page carries it, and whether "Research preview" stays.
