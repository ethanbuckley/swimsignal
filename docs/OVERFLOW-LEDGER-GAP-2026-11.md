# LEDGER: where recorded and modelled spill days differ (the gap diagnosis)

Written 29 November 2026 against main `1b571850`. Register row **LEDGER** (`docs/RESEARCH-RECOVERY-2026-10.md`), the
next deliverable named by the season record ([OVERFLOW-LEDGER-SEASON-2026-11.md](OVERFLOW-LEDGER-SEASON-2026-11.md)).
Route: bounded exploration. **Development evidence on seen data. It decides nothing, confirms nothing and changes
nothing:** no forecast, issued prediction, frozen window, page, threshold, the season file or its contract.

This record describes how well the forecast's spill model matched the EA's records, company by company. It does not
rank companies, say anything about permits, or go on a page. Ethan's 19 November 2026 decisions hold: no table by
company and no national list of overflows is shown. Overflows appear here by EA id only.

## Question

The season run found that recorded spill days and modelled spill days disagree, most of all at Thames Water in 2025
(136 recorded against 745 expected, a ratio of 0.18). Which companies and which overflows carry that difference, and
what causes it?

## Definitions, unchanged from the season statement

- **Recorded spill days:** UTC days the EA start/stop file holds an event at the overflow, inside 15 May to 30
  September, for overflows whose record is usable (the statement's three rules: the file covers the season, EDM 90%
  or more in that year's return, and an event in the file or 0 spills in the return).
- **Expected (modelled) spill days:** the sum over the season of the production spill model's lead-0 calibrated daily
  chances, on archive rain, with the covariates of the return of the year before (CATCH-SIM's `Hindcast`).
- **Gap:** recorded minus expected, per overflow with a usable record. Both columns are read from the committed season
  file. Overflows without a usable record have no recorded figure and are left out, never counted as 0.
- **Shortfall** is the sum of an overflow set's negative gaps, **excess** the sum of its positive gaps. The net gap is
  their sum. A company can have a small net gap and large shortfall and excess (United Utilities 2025).

## Inputs, all read only

The season file and every input the season run read are the same files: each SHA-256 below equals the one in
`overflow_ledger_season.v1.json`'s `inputs`, and the 1,002 rain files reproduce its rain digest (`926328fd…`). Two
more were read: Thames Water's own alert stream, an independent record of the same monitors.

| Input | SHA-256 (first 16) |
|---|---|
| `data/research/overflow_ledger_season.v1.json` (the gap columns) | `1e39a07b2d4b401f` |
| `data/research/overflow_ledger.v1.json` (weights, for the weighted gap) | `b705b5ee1cba2a72` |
| committed `annual_returns.parquet` / `spill_model.pkl` / `lead_calibration.json` | `9f8604f9bbea29b9` / `faa7917e2be725a9` / `734202bc7f22af38` |
| main checkout `ea_events_thames_water.parquet` | `4c8afc5a013c9430` |
| the other eight EA files (Anglian, Northumbrian, Severn Trent, South West, Southern, United Utilities, Wessex, Yorkshire) | `9d6b7f9d…`, `db275418…`, `750c3482…`, `b6452a80…`, `0dc7648a…`, `c245fb7c…`, `26ca5cd0…`, `dca57cf6…` |
| `dcww_ea_events.parquet` | `91cdc58c1d3f7abd` |
| `api_events_thames_water.parquet` / `thames_alerts.parquet` (Thames Water alert stream, [EARLIER-SPILL-HISTORY](EARLIER-SPILL-HISTORY-2026-10.md)) | `51910905ff23ce36` / `7a3649f8bc23915c` |
| archive rain, `data/cache/rain` and `rain_nine`, 1,002 files | season run's digest `926328fd…`, reproduced |

Fingerprints (SHA-256, size and mtime of each file above, plus names, sizes and mtimes of every rain archive file)
were taken before and after the run: unchanged. No fetch. Scratch `DIPCAST_ROOT`, `DIPCAST_STATE` and `DIPCAST_CACHE`
under `/private/tmp/claude-501/ledger-gap-scratch`; nothing appeared in the scratch root except the two model copies.

## Method

`scripts/ledger_gap.py` (tests: `tests/test_ledger_gap.py`), run from commit `e63f6089`, 18 seconds. It reads the gap
from the season file, then checks each candidate cause from the inputs:

1. **Missing data counted as zero.** How each usable record reached its count: no event in the file and 0 spills in
   the return; events in the year but none in the season; or season days. EDM uptime. The Thames alert stream's season
   spill days at the same overflows, and its "Offline start" and "Offline stop" alerts as monitor-offline hours.
2. **The covariates.** The modelled chances rerun through the season script's own `Season` class with the return of
   two years before, and with the season's own return (in-sample, a diagnostic). The rerun with the stated return
   gives the file's expected days exactly (largest difference 0.0 in both seasons).
3. **Rain cells.** Each overflow's season rain as the model read it, and timing: per company, overflows recorded
   spilling on each day against the day's summed chances.
4. **The 12/24 count.** Recorded days in the whole year against the return's spill count.
5. **Long continuous runs.** Season days touched by events of 24 hours or more.
6. **Joins.** Why the left-out overflows failed the usable rule. The weighted gap (gap times the overflow's summed
   link weight) shows where the gap matters to spot levels.
7. **Asset type** (found while checking 1 to 6): the return's `asset_type`, storm tank at a treatment works or not.

## Where the gap sits: by company

**2025** (the headline season), net gap most negative first:

| Company | Usable | Recorded | Expected | Net gap | Shortfall | Excess | Recorded ÷ expected | Share of all shortfall | Storm tanks at works: n, ratio | Other overflows: n, ratio | Weighted gap |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Thames Water | 189 | 136 | 744.6 | **−608.6** | −636.2 | +27.7 | **0.18** | 28% | 122, **0.10** | 67, 0.50 | −70.8 |
| Wessex Water | 243 | 618 | 865.7 | −247.7 | −520.8 | +273.1 | 0.71 | 23% | 46, 0.30 | 197, 0.88 | −40.3 |
| Anglian Water | 168 | 298 | 393.2 | −95.2 | −236.1 | +140.9 | 0.76 | 10% | 59, 0.41 | 109, 1.02 | +4.5 |
| United Utilities (in-sample) | 136 | 2,396 | 2,401.7 | −5.7 | −303.5 | +297.8 | 1.00 | 13% | 29, 0.90 | 107, 1.04 | +15.5 |
| Dŵr Cymru Welsh Water | 37 | 158 | 137.7 | +20.3 | −45.7 | +66.0 | 1.15 | 2% | 4, 0.99 | 33, 1.18 | +12.5 |
| South West Water | 30 | 329 | 304.2 | +24.8 | −61.1 | +85.8 | 1.08 | 3% | 4, 0.48 | 26, 1.19 | +0.9 |
| Northumbrian Water | 20 | 164 | 121.8 | +42.2 | −13.4 | +55.6 | 1.35 | 1% | 2, 1.13 | 18, 1.41 | +8.0 |
| Southern Water | 103 | 417 | 331.0 | +86.0 | −106.5 | +192.5 | 1.26 | 5% | 30, 0.77 | 73, 1.61 | +7.6 |
| Yorkshire Water | 108 | 893 | 782.6 | +110.4 | −147.3 | +257.8 | 1.14 | 6% | 13, 0.89 | 95, 1.20 | +33.1 |
| Severn Trent Water | 243 | 1,029 | 727.3 | +301.7 | −225.0 | +526.7 | 1.42 | 10% | 26, 0.61 | 217, 1.71 | +48.6 |
| **All** | 1,277 | 6,438 | 6,809.7 | −371.7 | −2,295.6 | +1,923.9 | 0.95 | | **335, 0.55** (gap −1,015.5) | **942, 1.14** (gap +643.8) | |

**2024**, for the spread:

| Company | Usable | Recorded | Expected | Net gap | Shortfall | Excess | Ratio | Storm tanks: n, ratio | Others: n, ratio |
|---|---|---|---|---|---|---|---|---|---|
| Severn Trent Water | 234 | 1,561 | 1,053.8 | +507.2 | −193.9 | +701.1 | 1.48 | 25, 1.28 | 209, 1.54 |
| Anglian Water | 165 | 1,136 | 674.4 | +461.6 | −147.2 | +608.8 | 1.68 | 55, 1.24 | 110, 2.00 |
| Southern Water | 99 | 875 | 541.8 | +333.2 | −38.7 | +371.9 | 1.61 | 29, 1.35 | 70, 1.82 |
| Yorkshire Water | 107 | 1,123 | 806.4 | +316.6 | −106.9 | +423.6 | 1.39 | 13, 1.33 | 94, 1.41 |
| Wessex Water | 232 | 1,905 | 1,660.6 | +244.4 | −375.6 | +620.0 | 1.15 | 48, 1.08 | 184, 1.17 |
| Thames Water | 187 | 1,573 | 1,351.2 | +221.8 | −255.4 | +477.2 | 1.16 | 120, 1.11 | 67, 1.35 |
| Dŵr Cymru Welsh Water | 37 | 303 | 216.2 | +86.8 | −34.6 | +121.4 | 1.40 | 4, 2.39 | 33, 1.26 |
| South West Water | 29 | 326 | 288.9 | +37.1 | −81.3 | +118.4 | 1.13 | 4, 0.88 | 25, 1.16 |
| Northumbrian Water | 15 | 159 | 131.7 | +27.3 | −12.2 | +39.5 | 1.21 | 2, 1.47 | 13, 1.11 |
| United Utilities (in-sample) | 140 | 1,943 | 2,140.8 | −197.8 | −410.5 | +212.7 | 0.91 | 28, 0.89 | 112, 0.91 |
| **All** | 1,245 | 10,904 | 8,865.8 | +2,038.2 | −1,656.4 | +3,694.6 | 1.23 | **328, 1.13** | **917, 1.28** |

The company ratios match the season file's `comparison` to two decimals.

## Where the gap sits: by overflow

**Top-overflow share.** The gap is spread out, not held by a few overflows.

| Set | Top 10 | Top 20 | Top 50 |
|---|---|---|---|
| 2025 all companies, share of shortfall (−2,295.6) | 6.3% | 10.8% | 21.7% |
| 2025 all companies, share of excess (+1,923.9) | 13.8% | 21.7% | 39.3% |
| **Thames 2025, share of its shortfall (−636.2)** | **14.9%** | **26.6%** | **54.8%** |
| Wessex 2025, share of its shortfall (−520.8) | 15.9% | 28.5% | 56.9% |
| Thames 2024, share of its shortfall (−255.4) | 40.4% | 60.0% | 91.6% |

**Thames 2025.** 125 of the 189 usable overflows recorded no spill day in the season. The 15 largest shortfalls are
all storm tanks at treatment works. Every one of them has events in the 2025 file outside the season, and EDM uptime of
95% or more:

| EA id | Recorded | Expected | Gap | Asset type | Events in 2025 | 2025 return spills | EDM % | Summed weight |
|---|---|---|---|---|---|---|---|---|
| TWL00174 | 0 | 10.70 | −10.70 | Storm tank at WwTW | 15 | 19 | 100.0 | 0.23 |
| TWL00110 | 0 | 10.69 | −10.69 | Storm tank at WwTW | 40 | 30 | 100.0 | 0.46 |
| TWL00034 | 0 | 10.41 | −10.41 | Storm tank at WwTW | 3 | 18 | 96.7 | 0.13 |
| TWL00098 | 0 | 10.07 | −10.07 | Storm tank at WwTW | 167 | 88 | 99.9 | 0.12 |
| TWL00303 | 3 | 12.78 | −9.78 | Storm tank at WwTW | 62 | 67 | 100.0 | 0.04 |
| TWL00064 | 0 | 9.62 | −9.62 | Storm tank at WwTW | 11 | 34 | 100.0 | 0.04 |
| TWL00389 | 1 | 9.87 | −8.87 | Storm tank at WwTW | 70 | 42 | 100.0 | 0.16 |
| TWL00088 | 0 | 8.66 | −8.66 | Storm tank at WwTW | 12 | 27 | 97.5 | 0.07 |
| TWL00370 | 0 | 8.15 | −8.15 | Storm tank at WwTW, with treatment | 22 | 42 | 100.0 | 0.03 |
| TWL00333 | 0 | 8.08 | −8.08 | Storm tank at WwTW, with treatment | 24 | 36 | 100.0 | 0.01 |
| TWL00103 | 0 | 8.05 | −8.05 | Storm tank at WwTW | 14 | 14 | 97.3 | 0.05 |
| TWL00186 | 0 | 7.86 | −7.86 | Storm tank at WwTW | 51 | 39 | 99.3 | 0.04 |
| TWL00443 | 0 | 7.84 | −7.84 | Storm tank at WwTW | 26 | 42 | 100.0 | 0.07 |
| TWL00043 | 1 | 8.81 | −7.81 | Storm tank at WwTW | 46 | 32 | 95.4 | 0.02 |
| TWL00377 | 0 | 7.39 | −7.39 | Storm tank at WwTW | 10 | 49 | 100.0 | 0.11 |

Thames 2025 by asset type (the return's `asset_type`):

| Asset type | n | Recorded | Expected | Gap | Ratio |
|---|---|---|---|---|---|
| Storm tank at WwTW | 108 | 55 | 529.3 | −474.3 | 0.10 |
| Storm tank at WwTW, with treatment | 14 | 3 | 57.9 | −54.9 | 0.05 |
| Storm discharge at pumping station | 33 | 17 | 52.5 | −35.5 | 0.32 |
| Inlet SO at WwTW | 9 | 8 | 35.2 | −27.2 | 0.23 |
| SO on sewer network | 18 | 29 | 38.2 | −9.2 | 0.76 |
| Inlet SO at WwTW, with treatment | 7 | 24 | 31.6 | −7.6 | 0.76 |

In 2024 every one of these six types at Thames recorded more than expected (ratios 1.03 to 1.46).

Thames 2025 by how the record reached its count: events in 2025 but none in the season, 102 overflows, gap −433.8;
season days, 64, gap −149.0; no event in the file and 0 spills in the return, 23, gap −25.8.

The other companies follow the same pattern in 2025 at smaller size. Storm tanks at works recorded less than expected
at 8 of the 10 companies (all but Dŵr Cymru, 0.99, and Northumbrian, 1.13, with 4 and 2 tanks). Other overflows
recorded as much as expected or more at 8 of 10 (all but Thames, 0.50, and Wessex, 0.88). Per-overflow tables for
every company are in the script's output (`gap_2025.csv`, `gap_2024.csv` in the scratch state folder); they are not
committed.

## Diagnosis

Each line is labelled. "Established" means checked with the command or file named. "Inferred" means not checked.

**Where it sits**

1. **Established:** in 2025 the net gap (−371.7) is the sum of a shortfall at storm tanks at treatment works (335
   tanks, 1,229 recorded against 2,244.6 expected, gap −1,015.5) and an excess at the other 942 overflows (+643.8).
   In 2024 the tanks recorded more than expected (1.13). Thames's 122 tanks carry −529.2, 87% of Thames's net gap
   and 52% of the tanks' gap across all companies.
2. **Established:** within each company the gap is spread across many overflows. The top 10 hold 6.3% of the 2025
   shortfall overall and 14.9% of Thames's. No small set of faulty records explains Thames 2025.
3. **Established:** the model also ordered Thames's overflows badly in 2025. Spearman correlation of recorded with
   expected days: 0.14 (0.70 in 2024). United Utilities, where the model was fitted: 0.92.

**Candidate causes checked**

4. **Missing data counted as zero: established as a small part only.** 23 Thames records count as zero because the
   file has no event and the return says 0 spills. They carry −25.8 (4% of Thames's net gap); over all companies
   these 169 records carry −153.6 (7% of the shortfall). The other 102 Thames overflows with no season day did report
   events elsewhere in 2025, so their monitors were working. EDM uptime at the 189 is 91.3% at least, median 100%.
   Recorded days in the whole year (4,490) equal the return's count (4,489), so the file holds the year the return
   describes.
5. **An independent record is also far below the model: established.** It does not match the EA file day for day. Thames Water's own alert stream, at the 180 of
   the 189 overflows it maps to, holds 220 season spill days against the EA file's 121 and the model's 727.9. 52 of its
   days sit at overflows the EA file has at zero. So even the larger record gives about 0.30 of expected. In
   2024 the two records agree (1,485 and 1,521 days, model 1,323.1).
6. **Monitors offline: established as a small part.** The alert stream's offline alerts give 12,355 monitor-hours
   offline at the 189 in the 2025 season. 12 overflows were offline for more than a tenth of it; they carry −39.2
   (6% of Thames's net gap).
7. **The covariates of the year before: established, not the cause.** 2024 was wet, and Thames's 2024 return spill
   hours were high (median 628 against 159 in 2025). Rerun with the 2023 return, Thames 2025 expected falls from
   744.6 to 719.8; with the 2025 return itself (in-sample) to 723.1. The covariates move it by 3%.
8. **Rain timing: established, not the cause.** Overflows recorded spilling per day and the day's summed chances
   correlate at 0.86 at Thames in 2025 (0.68 to 0.93 across companies). The model's wet days were the records' wet
   days. On the 10 days with the most expected spills Thames recorded 81 against 338.9 expected, and on the other 129
   days 55 against 405.7. The level is wrong, not the timing.
9. **Rain amount: not checked against an independent source.** The model's own season rain at Thames fell from a
   median of 368 mm (2024) to 237 mm (2025). No other rain record for these cells is held (`rain_multi` and the
   other rain caches hold the same Open-Meteo ERA5-Land archive). **Inferred:** rain amount does not explain the tank contrast,
   because Thames's tanks and other overflows sit on cells with similar 2025 rain (median 233 and 246 mm). What would
   settle it: EA rain gauges or HadUK-Grid for the Thames cells, summer 2025 (a fetch, not made here).
10. **The 12/24 count: established, not the cause.** Both columns count days (the model's training labels are the
    same `features.spill_days`). Recorded days in the year divided by the return's 12/24 count is 0.99 to 1.03 at
    every company in 2025 and 0.97 to 1.02 in 2024, so the counting method does not separate companies.
11. **Long continuous runs: established, not the cause in 2025.** Events of 24 hours or more touch none of Thames's
    2025 season days and at most 9.7% of any company's (United Utilities). In 2024 they touch 38.1% of Thames's
    recorded season days (Northumbrian 21.4%, Anglian 15.9%). **Inferred:** long runs, probably groundwater-fed, are
    part of the 2024 excess at those companies.
12. **Overflow id joins: established, not the cause.** Only 4 overflows (Wessex 2025) fail the usable rule because the
    return has spills and the file has no event, the sign of an id disagreement. The 9 Thames overflows left out failed
    on EDM under 90% (5) or are absent from the return (4). Joins to spots do not enter the per-overflow gap; they set
    where it matters: Thames's weighted gap (−70.8) and Wessex's (−40.3) are the largest.
13. **Groundwater-type overflows: established, no separation.** Thames overflows whose longest 2024 event ran a week
    or more (53) recorded 0.16 of expected in 2025; the other 136 recorded 0.20.

**Likely cause (inferred, not checked)**

14. Storm tanks at treatment works store the first part of a storm and spill only once full. After a dry spring and
    in a dry summer (the model's own Thames rain 36% below 2024), works had spare capacity and the tanks absorbed most
    summer storms. Thames's tanks spilled in 2025, but outside the season: only 3% of Thames's recorded 2025 spill days
    fall in the season, against 14% in 2024 and 24% to 37% at United Utilities. The spill model was fitted on United
    Utilities' 2023 to 2025 spills (wet north-west England, tanks 0.90 in 2025) and has no asset-type or storage
    feature. So it gives a tank the rain response of any overflow with the same history covariates, and its 30-day rain
    and antecedent index do not reach the dryness that keeps a tank from filling.
15. **Alternative, also inferred:** storm tank enlargements at Thames works between 2024 and 2025. No completion dates
    are held (`docs/OVERFLOW-DATA-SOURCES-2026-10.md`). Tanks that spilled in winter 2025 but not in summer fit dry
    conditions better than a removed overflow, but an enlarged tank fits too. Both may hold.

## Limits

- Seen data. Both seasons were read by the season run and by earlier tests here. Asset type was found while checking,
  not stated in advance, so the tank split is a development hypothesis, not a finding that could have failed.
- United Utilities' expected days are in-sample.
- A spill day is 1 however long the spill. Companies define events differently; ratios compare better within a
  company than across.
- Two seasons, one wet and one dry. The tank contrast in 2025 is one dry summer.
- The alert stream and the EA file come from the same monitors, so they share any fault in the monitor itself. The
  return's EDM uptime is the only check on that.
- Nothing here measures water quality. The levels and weights are the model's, and the chain's support at rivers is
  weak (0.376 against 0.355 for rain alone, `docs/RIVER-UNSEEN-PROTOCOL-2026-11.md`).

## Next useful step

A tested candidate, built on available data: a **tank-aware spill model variant** with one issue-time feature, the
return's asset type (storm tank at a treatment works or not), and its interaction with antecedent rain. Statement
written first; fitted leave-one-company-out on the nine non-UU companies' 2024 records and scored on 2025, against
production and rain alone, with the season gap above as one of its readouts. Seen data, so development evidence; a
pass would earn a frozen-model backtest on 2026 records once the EA's full 2026 file is held. Owner: research
sessions. Milestone: statement by 15 December 2026. Nothing changes on the site until that evidence exists.

Ethan's two open decisions from the season record (accept the check 4 diagnosis; what a page shows) are unchanged by
this diagnosis.
