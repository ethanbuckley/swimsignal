# v4-observed-spills: do observed spills order a place's days better than predicted spills? 15 December 2026

Ethan asked on 15 December 2026 to "rapidly develop the plan" for the next generation of ML work. This is idea 2 of
that plan: replace the predicted spill history with the observed one, and test a "spill surprise" (observed minus
expected). Development only, on rows every earlier study has already read. Nothing on the site changes. No
forecast, issued prediction, frozen window, held-back row or the 2027 primary evaluation is touched.

**Status: plan stated, before any outcome was joined to the new features.** The plan, the kill condition and the
code are pushed in the commit that adds this file. The result section is added afterwards.

## The question

Production's E. coli model sees spills only as a *prediction*: the spill model's chance that each upstream overflow
spilled, from rain, carried downstream by the transport step (`risk_model`, as `logit_risk` in the model). For past
days the water companies' start/stop records say what actually happened.

**On the same rows, does the observed discharge history order a place's days better than the predicted history?
Does the gap between them (spill surprise) add anything once the prediction is in?**

Order within a place is the open problem: three reads put every model at about 0.35 to 0.41 there
([ML-COMBINED-V3](ML-COMBINED-V3-2026-12.md)).

## The observed-discharge timeline

`scripts/v4_observed/features.py`. For each place it takes the upstream overflows the production transport step
finds (`upstream_overflows`: a weight and a travel time each; the counts match the rows' stored `upstream` at all 99
places), and their start/stop records. A discharge at time s is taken to reach the place at s + travel time. Every
window ends at the sample time t; nothing after t enters a row.

| Feature | What it captures |
|---|---|
| `obs_active_w`, `obs_n_active` | Discharge arriving now: summed weight, and how many overflows |
| `obs_h6`, `obs_h6_24`, `obs_h24_48` | Weight times discharge hours arriving 0 to 6, 6 to 24 and 24 to 48 hours ago |
| `obs_lsince` | Hours since discharge last arrived (log, capped at 30 days) |
| `obs_nsrc48` | Distinct overflows with discharge arriving in the last 48 hours |
| `obs_cover` | Share of upstream weight whose company's record covers the window |
| `obs_exposure` | Production's exposure formula with each overflow-day's predicted chance replaced by 1 if it discharged that day, else 0 |
| `surprise` | `obs_exposure` minus `risk_model`: observed minus expected exposure on the sample day |

`obs_exposure` uses the same weights, travel times and daily combination (`combine_daily`) as `risk_model`, so the
two are on one scale and the surprise compares like with like.

**Source.** The EA's "Event Duration Monitoring - Storm Overflow - Start/Stop Detailed Data" for 2024, 2025 and 2026
to August (Thames to July): nine English companies, read with `read_ea_events` unchanged. The 2026 zip (SHA-256
`d0dbf32f…`, the copy [EVENT-RECORDS](EVENT-RECORDS-2026-11.md) recorded) imports to 983,409 events, as that record
found. 1,270 of the 1,426 upstream place-overflow links (89%) have at least one event in the span. The
"proportion of monitors reporting" in the plan is measured here only at company level (`obs_cover`): the start/stop
files list discharges, not monitor downtime, so an overflow with no events cannot be told from one whose monitor
was off.

Built in a scratch root ([`features.json`](v4-observed/features.json)): 3,866 rows at 99 places from 2024 on; 3,647
with `obs_cover` of 0.95 or more. The 219 others are September 2026 samples after the EA file ends.

## Live-ability: this is development evidence, not issue-time evidence

- **The annual files are corrected returns**, published months later and "not subject to any formal verification by
  the Environment Agency" (data.gov.uk, checked 15 December 2026; licence: Open Government Licence v3.0). They say
  what happened, not what a build could have known at issue time. Every figure below is development evidence about
  what an observed history carries.
- **A live build sees the companies' near-real-time feeds** (the National Storm Overflow Hub): each overflow's
  current status and latest start and stop, not a history. A history at issue time exists only where SwimSignal
  logs the feed itself. Where the feed and the annual record both hold a spill, durations agree to the minute at
  Thames (89 of 90) and Wessex (99 of 105, after Wessex's one-hour clock difference); Yorkshire's record runs a median
  9 minutes longer and lacks most very short spills ([EVENT-RECORDS](EVENT-RECORDS-2026-11.md), section on duration).
  The Hub itself says its data "is not the same as the regulatory EDM reporting" and that companies *aim* to send
  a discharge within an hour.
- **Live-feed reuse terms.** The site's terms page records each of the nine company feeds as CC BY 4.0 via the Hub,
  with named credits (`src/dipcast/pages/terms.html`, "Storm overflow status"). Rechecking each feed's licence on 15
  December 2026 was not possible from this session: this container's network refuses arcgis.com, and the Hub's
  public page does not state a licence in the part that loads. **Not rechecked today.** The terms already
  relied on for the live status are the same terms an observed-history feature would use; no new source is added.

## The comparison, stated before any outcome was joined

`scripts/v4_observed/compare.py`. It refuses to run until this file, it and `features.py` are committed unchanged.

**Rows.** The feature rows with `obs_cover` ≥ 0.95. Every row was read before (development rows of
[ML-COMBINED-V3](ML-COMBINED-V3-2026-12.md): RIVER-UNSEEN's points 2023-26, the v2-live half of the unseen set
2023-26, the bench's 20 river bathing waters). **No held-back row is used** (`unseen_set_heldback_*` was not copied
into the scratch store).

**Target and model.** The day's log10 count minus the place's usual level (ml-combined-v2's own record: results at
least 7 local days earlier, shrunk with m = 10 to the training folds' pooled mean), as v3's R5. Gradient-boosted
regression trees with v3's settings (depth 3, 100 trees, 30 rows a leaf, rate 0.05, L2 1.0, 64 bins, seed
20261214), monotone up in rain and predicted exposure. Five folds of whole river systems, as v3's development.
Score = usual level + out-of-fold prediction.

**Arms, on identical rows and folds:**

| Arm | Inputs |
|---|---|
| B | Rain 48 h and 24 h, the date terms, the upstream count |
| P, predicted history | B + `logit_risk` |
| O, observed history | B + the seven observed features (`obs_active_w` to `obs_nsrc48`) |
| S, spill surprise | P + `surprise` |
| PO | P + the observed features |

**Metric.** The mean over places with 15 or more rows of the within-place Spearman correlation between the score
and log10 E. coli (v3's C3 figure). 95% intervals from 2,000 resamples of river-system seasons, seed 20261115.
Reported beside it, deciding nothing: mean squared error of log10 count; P − B, O − B, PO − P; monitoring points
and bathing waters apart; rows with and without discharge arriving in 48 hours; by season; each input's own
within-place correlation with the count and with what B leaves.

**Kill condition and what each outcome leads to (fixed now).** D_O = O − P and D_S = S − P, each judged alone.

| Outcome | Meaning | Next deliverable |
|---|---|---|
| Interval wholly above 0 | Observed history (or surprise) orders days better than predicted history, on seen rows | A live logger of the Hub feed's starts and stops (issue-time history), then a candidate frozen with it and read on years it did not choose from |
| Point above +0.005, interval includes 0 | Not shown either way | Extend the rows with the company histories held for 2020-23 (Northumbrian, Wessex, United Utilities) and Thames's alert stream, stated before they are joined; and feed the timeline to idea 1 (transport timing) |
| Point at or below +0.005 | **Killed as stated**: observed history adds nothing usable over the predicted history at these places | Archive the variant as a model input. Keep `features.py` as the timeline idea 1 needs; reopen with timing (idea 1) or volume, not occurrence |

An interval that includes zero does not show the two equal.

## Limits, stated now

- Rows are seen. This can rank the arms; it cannot confirm one.
- 2024 to August 2026 only, summer samples: about a third of the place-seasons the earlier reads used.
- Occurrence and duration only. The records hold no volume or concentration.
- Travel time is production's fixed-speed estimate; a wrong travel time blurs the windows (that is idea 1's question).
- `obs_cover` is company-level; monitor downtime at a single overflow is invisible here.
