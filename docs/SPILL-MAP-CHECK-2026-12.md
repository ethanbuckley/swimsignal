# Is the spill map's travel speed about right? A check against turbidity sondes

Written 14 December 2026. Project ID: SPILL-MAP-CHECK. Owner: the Claude session "spill-map-test" (idea 6 of the
nine Ethan picked on 14 December). **Exploratory, development evidence.** It changes no transport setting, no issued
forecast, no frozen window and nothing on a public page.

Sections 1 to 13 were committed and pushed before any turbidity reading was fetched. Nothing above the results line
changes after a reading is joined to a spill. Any later change is an amendment with its time and what had been seen.

## 1. The question

The spill map ([PLUME-MAP-2026-10.md](PLUME-MAP-2026-10.md), `src/dipcast/site/plume.js`) and the river pages
(`river_pages.spill_water`) draw where water from reported spills may be. Water released at each moment of a spill
reaches a point `d / v` later, with v the forecast's speed, and fades with age at a T90 of 72 hours. The speed is
`config.RIVER_VELOCITY_MS` (0.2 m/s) unless a fresh gauge reading sets another (`transport.river_velocity`). On
14 December 2026 all 68 river spots' live plume files gave 0.2 m/s (each `data/spot/<id>-plume.json` read from
swimsignal.co.uk at about 12:20 UTC). So 0.2 m/s is what a swimmer sees today.

0.2 m/s and 72 h were fitted on E. coli samples ([TRANSPORT-FIT-TEST-2026-10.md](TRANSPORT-FIT-TEST-2026-10.md)). Neither
has been checked against a measurement of the water itself.

Three questions:

1. **Does spill water show up at all?** Do turbidity sondes below an overflow rise after its spill starts more often
   than they rise by chance in the same weather? (The "no arrival" comparator.)
2. **Is 0.2 m/s roughly right?** When a sonde does rise, is the time from the spill's start to the rise within a
   factor of two of `d / 0.2 m/s`?
3. **Does a speed from river flow do better?** The same arrival times against a speed set by the day's gauged flow.

**T90 is not tested here.** A turbidity pulse fades as particles settle and the plume spreads. Bacteria die at their
own rate. A sonde cannot say whether 72 h is right (section 10).

## 2. What was known when this was written

- **The ammonium arrival check** ([ARRIVAL-TIME-SONDE-CHECK-2026-11.md](ARRIVAL-TIME-SONDE-CHECK-2026-11.md), #690,
  13 November): EA ammonium sondes against EA start/stop files 2024-25 and January to August 2026. Verdict
  "consistent with 0.2 m/s, not measured": 4 sondes with a signal, pooled implied speed 0.44 m/s (0.13 to 1.42), lag
  not ordered by distance. Most sondes report every 30 or 60 minutes. Clean single-source starts are few and half
  last under 16 minutes. This check reuses its event and rise machinery (`scripts/arrival_sonde_check/core.py`) and
  its amended, interval-aware rise rule. What is new here: turbidity instead of ammonium, the poll history from
  September 2026 as a second source of spill times, a dry-weather rule from gauged flow, and a flow-based speed.
- **Brown water** ([BROWN-WATER-2026-12.md](BROWN-WATER-2026-12.md)): rain orders turbidity within a river (mean AUC
  within a sonde about 0.7). So rain is the main confounder: the rain that starts a spill also muddies the river.
  The turbidity on disk from that study is daily medians to 30 September 2026. It cannot time an arrival and is not
  used. Its files were not opened for this check beyond the first rows of one 2013 file.
- **The 2026 January to August EA start/stop tables** that #690 used were in a scratch folder that has since been
  cleared. They are not used.

**Seen before this statement:** the EA station listings for turbidity and flow (2 requests); the inventory in
section 11, which uses metadata, the river network and spill records only; one flow request (Restormel gauge,
10 to 13 December 2026) to check that recent 15-minute flow is published, of which only the row count was looked at
(384 readings). No turbidity reading. No flow joined to any spill.

## 3. Data

- **Spill starts and ends, two sources, reported apart and pooled:**
  - **EA**: the EA start/stop files 2024 and 2025, nine companies (`data/processed/ea_events_*.parquet`, read-only).
  - **Poll**: SwimSignal's own poll history from 11 September 2026 20:18 UTC to 14 December 2026 11:08 UTC (the
    `state` release's `live_history.parquet`, `live_latest.parquet`, `poll_log.parquet`, downloaded 14 December,
    hashes in section 13). Each overflow's spills come from `replay.spill_intervals` with its company's poll gaps,
    the rule the spill map uses. A spill with no reported end takes the feed's stop (`end_by`), else the last poll that
    saw it (`end_after`); one still running ends at the last poll; one with neither is taken to last 24 h. Counts of
    each kind are in section 11.
- **Turbidity sondes:** EA Hydrology API stations with a 15-minute turbidity measure (`<id>-turb-i-subdaily-ntu`),
  placed on the river network exactly as the arrival check placed ammonium sondes
  (`scripts/arrival_sonde_check/relate.upstream_tables`): out if not on a river, on a tidal link, or over 250 m from
  the link. Overflows upstream come from `transport.upstream_overflows` with the production settings.
- **Timing overflow** (as #690): monitored, river-only path, high-confidence snap, 0.5 to 30 km along the network.
  At a sonde that reports every 30 minutes the shortest distance is 1 km; every 60 minutes, 2 km.
- **Flow gauge:** the nearest EA Hydrology station with a 15-minute flow measure (`-flow-i-900-m3s-qualified`) within
  15 km in a straight line whose river name shares a word with the sonde's river. A sonde with no such gauge is out
  of every deciding figure, because the dry rule (section 5) needs flow.

OGL v3, Environment Agency. No Open-Meteo call. No rain archive is read.

## 4. A rise

As the arrival check's amendment 2 (`core.detect_c`), with turbidity values:

- **Valid reading:** finite, 0 to 4,000 NTU (the sonde contract's range), quality not Suspect or Missing. A
  duplicate stamp keeps the last.
- **Reading interval c:** the median gap between valid readings in the baseline window, taken as 15, 30 or 60 min
  when within 20% of one; anything else is "no baseline".
- **Baseline:** valid readings in [t0 − 30 h, t0 − 6 h), at least half the readings expected in 24 h. b their median,
  s = 1.4826 × their median absolute deviation.
- **Threshold:** θ = b + max(2 NTU, 0.5 × b, 3 × s). Reported beside it and deciding nothing: looser
  b + max(1, 0.25 b, 2 s); stricter b + max(5, 1.0 b, 5 s).
- **Onset:** the first reading τ in [t0 − 6 h, t0 + H] above θ that stays up: at 15 min, 3 of the 4 readings from τ
  to τ + 45 min above θ; at 30 or 60 min, the reading at τ and the next both above θ.
- **Gap:** two valid readings 60 min + c apart or more between t0 − 6 h and the onset (or the window's end). Counted,
  left out.
- **Raised before:** onset before t0. Counted, left out.
- **Lag:** τ − t0, at least c/2 (so a log is defined).
- **Rise share:** rises ÷ (rises + no rise).

## 5. Events and the rain rule

- **Quiet rule and tiers** (as #690, per source): a start at t0 is an event when no monitored overflow upstream (in
  that source) spilled in [t0 − 48 h, t0). The anchor is the overflow that starts. **Tier A:** the anchor is a timing
  overflow and no other monitored overflow upstream spills in [t0, t0 + H]. Only Tier A decides. H = d / 0.05 m/s,
  at least 6 h, at most 72 h. The whole of [t0 − 48 h, t0 + H] must lie in the source's window.
- **Dry rule (the rain separation).** At the sonde's gauge: q_b, the median of valid flows in [t0 − 30 h, t0 − 6 h);
  q_max, the highest valid flow in [t0 − 6 h, t0 + H]. Each window needs at least half its expected readings at the
  gauge's own interval. **The event is dry when q_max ≤ 1.2 × q_b.** Rain heavy enough to muddy the river through
  runoff raises its flow. A spill in a flat-flow spell is the closest these data come to spill water without
  rain. Reported beside it, deciding nothing: 1.1 × and 1.5 ×.
- **All events, wet or dry,** are reported as well, deciding nothing.
- **Seen and unseen.** Neither source's spills have been joined to turbidity before. The EA 2024-25 starts were used
  with ammonium in #690, whose event rules were amended after a first look; 0.2 m/s was fitted on E. coli from the
  same years. So every figure here is labelled development.

## 6. Chance (the "no arrival" comparator)

**Pseudo-starts:** at each sonde, the times 00:00, 06:00, 12:00 and 18:00 UTC inside a source window at which no
monitored overflow upstream (in that source) spilled in [t − 48 h, t + 72 h], and which are dry by section 5's rule
with H_s, the median H of that sonde's dry Tier A events. The rise rule runs on them twice: with H_s (for question 1)
and with 72 h (for the band figures in section 9).

## 7. Speeds compared

For an event with anchor distance d (m) along the network:

- **R0.2, the map today:** T = d / 0.2 m/s (the pair's `travel_h`).
- **RQ, speed from the day's flow** (deciding): Jobson (1996) eq. 14 as `transport.reach_velocity` codes it
  (`JOBSON`, `QMEAN_PER_KM2`, `Q50_PER_KM2`, `catchment_km2`), but at the day's flow instead of the median:
  - reach area A = the mean of the catchment at the overflow's link end and at the sonde's trace node, from
    `RiverNetwork.upstream_m` (the sonde's taken as at least the overflow's);
  - ratio = the gauge's last valid flow at or before t0 (within 2 h; else no RQ for that event) ÷ the gauge's
    median valid 15-minute flow over 2024-25 (at least 200 days with readings; else no RQ at that gauge);
  - Q = `Q50_PER_KM2` × A × ratio; v from eq. 14 with Da = A, Qa = `QMEAN_PER_KM2` × A; clipped to 0.05 to
    1.5 m/s (`VEL_MIN`, `VEL_MAX`); T = d / v.
  No constant is fitted here. Every number comes from the code as it stands or from the gauge.
- **RJ50, the same at median flow** (ratio = 1): a speed per place that ignores the day. Reported, deciding nothing.
- **No arrival:** section 6.

The production level rule (`0.3 + 0.7 × index` from a fresh gauge level) is not compared: it was in effect at none of
the 68 river spots on 14 December, and rebuilding the forecast's level index for past days would need each gauge's
typical range.

## 8. Decisions, fixed now

Intervals: 2,000 bootstrap draws over sondes (whole sondes resampled; two probes at one place count as one sonde),
seed 20261214, 2.5th and 97.5th percentiles. Pooled over both sources. Each source reported apart as description.

- **D1, spill water shows up.** Rise share of dry Tier A events minus rise share of dry pseudo-starts at the same
  sondes (each pooled as rises over verdicts within the resampled sondes). **Seen if the lower end is above 0.**
- **Enough to read D2 and D3:** D1 seen, and at least 20 dry Tier A rises at 5 or more sondes on 3 or more rivers.
  Otherwise "too few", and section 12 says what data would answer.
- **D2, 0.2 m/s within a factor of two.** Over dry Tier A rises, x = ln(lag / T_0.2). The median of x with its
  interval. **Within a factor of two** if the whole interval lies in [−ln 2, ln 2]. **Wrong by more than two** if
  the whole interval lies above ln 2 or below −ln 2. Otherwise **not settled**.
- **D3, speed from flow better than 0.2 m/s.** Over dry Tier A rises with an RQ time, the mean of
  |ln(lag / T_Q)| − |ln(lag / T_0.2)|. **Better** if the upper end is below 0. **Worse** if the lower end is above 0.
  Otherwise **no difference shown**, which is not evidence that the two are equal.

## 9. Reported, deciding nothing

- Every count by outcome, by source and per sonde; reading intervals; sondes and rivers.
- **Band hits above chance, for each speed rule.** A dry Tier A event is a hit for rule R when its onset lies in the
  drawn band [T_R − c, T_R + D + c], with D the spill's duration. Chance for that event: the share of its sonde's
  dry pseudo-starts (72 h run) whose onset falls in the same band. Reported: hit share, chance share, the difference
  with its interval. This is "the share of arrivals inside the drawn band" with chance taken off.
- The D2 statistic on pseudo-start rises (lag against the sonde's median T_0.2): what chance alone would give.
- Lag against distance (Theil-Sen, hours per km) beside the model's 1.39 h per km.
- D1 to D3 at 1.1 × and 1.5 × dry rules, under the looser and stricter thresholds, and on all events wet or dry.
- Rise share by spill duration (under 1 h, 1 to 6 h, 6 h or more), since #690 saw longer spills rise more often.
- Peak lag.

## 10. T90

The map's fading uses T90 = 72 h: after 72 h a tenth of the bacteria are left. Turbidity does not decay like
bacteria, and nothing here bears on 72 h. What would test it: E. coli (or intestinal enterococci) samples taken at
known travel times below a timed spill. The transport fit used EA samples that happened to follow spills. A planned
test needs samples at two or more distances below one overflow during and after one spill, which is fieldwork or a
water company's or a group's data. This check records T90 as untested and names that as the data that would answer.

## 11. Inventory (metadata and spill records only; before any reading)

`scripts/spill_map_check/inventory.py`, run 14 December 2026 on the listings fetched at 12:06 UTC. Tables in
[docs/spill-map-check/](spill-map-check/): `stations.csv`, `pairs.csv` (every sonde and timing overflow with distance,
travel time at 0.2 m/s and catchment lengths), `events.csv` (every quiet-rule start, its tier, distance and horizon),
`recount.json`.

| | Count |
|---|---:|
| Turbidity sondes in the listing (15-minute measure) | 1,737 |
| of them status Active | 145 |
| Closed with a closing date before the opening date (left out, as #690 amendment 1) | 15 |
| Deployed 30+ days in 2024-25 or 14+ days in the poll window | 321 |
| on a tidal link / over 250 m from a link / not on a river | 20 / 29 / 6 |
| no timing overflow upstream | 104 |
| **Usable** | **162** |
| usable with a flow gauge on the same river within 15 km | 97 |

Spills: the EA files hold 2,952,154 spills at 12,908 overflows. The poll history gives 94,600 spills at 13,580
overflows (13,572 in the overflow table): 92,396 with a reported end, 2,114 with bounds only, 47 running, 43 with
neither (taken as 24 h).

| Tier A starts | EA 2024-25 | Poll, 13 Sep to 14 Dec 2026 |
|---|---:|---:|
| All usable sondes | 637 at 94 sondes | 157 at 43 sondes |
| At sondes with a gauge | 342 at 54 sondes, 34 rivers | 84 at 26 sondes, 18 rivers |
| Distance, 10th / 50th / 90th percentile | 3.2 / 7.6 / 18.8 km | 2.5 / 6.3 / 25.2 km |
| Spill duration, 25th / 50th / 75th percentile | 0.2 / 0.5 / 2.4 h | 0.05 / 0.13 / 0.72 h |

Tier B starts (other overflows spill too): 687 EA, 125 poll; not used.

**How many events can decide.** 426 Tier A starts at gauged sondes. How many are dry, have a baseline and no gap is
not known until the readings come. If a third are dry and #690's rise share (about a quarter) holds, about 35 dry
rises, near the minimum of 20 [inferred]. The poll window alone, 84 starts, cannot reach the minimum by itself on
those rates. Most poll-window spills are short (half under 8 minutes), which #690 found rarely shows downstream.

## 12. What I expect, and what follows each outcome

**Expected:** D1 seen, narrowly. Lags shorter than d / 0.2 m/s at the median, because an onset is the leading edge
and the sondes are on small rivers in spells with some flow [inferred]. D3 no difference shown.

- **D1 not seen, or too few:** the record says which rule removed the events. Next deliverable: rerun these rules
  unchanged on the poll history to **31 May 2027** (it then spans 8.5 months; about 3 times the gauged Tier A starts
  if the rate holds [inferred]), at most 150 EA requests under the same ledger. Beside it, the description of rise
  share by spill duration names whether long spills alone could answer. The map's figures stay.
- **D1 seen, D2 within a factor of two:** recorded as "0.2 m/s within a factor of two of measured turbidity arrivals
  at these sondes (small rivers, dry spells)". The figures stay. The record names what it does not cover (large
  rivers, wet weather, bacteria).
- **D2 wrong by more than two:** a candidate speed under its own protocol, taken from this record, judged on the
  arrival times the map draws and on the E. coli fit as a guardrail. Changing 0.2 m/s reverses a decision in
  PLUME-MAP-2026-10.md and TRANSPORT-FIT-TEST-2026-10.md and needs Ethan's word after that test passes.
- **D3 better:** RQ becomes candidate `spill-speed-flow-v1`, frozen with its code hash, and is scored on poll-history
  starts after 14 December 2026 (unseen; read by 31 May 2027) against R0.2 under these rules. A public change needs
  Ethan's word after that passes.
- **D3 worse or no difference shown:** the flow speed is not taken forward for the map on this evidence. Reopen if a
  larger sample (the 31 May 2027 rerun) shows D3 better.

## 13. Budget and isolation

- **EA requests:** at most 300 in all for this study, retries included, one in flight, 1.5 s apart, one retry after
  10 s on 403, 429 or 5xx (the arrival check's `Ledger`), every request in
  [docs/spill-map-check/ledger.jsonl](spill-map-check/ledger.jsonl). Used before this statement: 3. Planned now:
  142 (`plan.csv`: 80 turbidity, one per sonde and source window; 62 flow, one per gauge for 2024-25 and one for the
  poll window where it serves a poll start). At 10 to 60 s each, up to about 2 hours. Readings are cut to dateTime,
  value and quality as they arrive and kept outside git; the fetch stops if they pass 2 GB.
- **No Open-Meteo call.** No dipcast writer is called. The run uses a scratch `DIPCAST_ROOT`, `DIPCAST_STATE` and
  `DIPCAST_CACHE` (`~/dipcast-scratch/spill-map-test`) with read-only links to the network, overflow table, EA
  event files, network fixes and lake files. Their SHA-256 hashes are taken before and after
  (`inputs-sha256-before.txt`, and `-after` once the read has run). The state files' hashes on download: `live_history.parquet` `e52bde9e…`,
  `live_latest.parquet` `c2b30f48…`, `poll_log.parquet` `28389d40…`.
- **Once.** `read.py` refuses to run if its output exists.

---

# Results

Run once, 14 December 2026 at 12:20:50 UTC (`read.py`, code at `73e55538`). Order of events: statement and plan pushed
at 12:13 UTC (`4773cab4`); readings fetched 12:13 to 12:20 UTC; the read code and its tests committed at 12:18 UTC
(`73e55538`, tested only on synthetic series); the read run after that. No reading was opened before the read.
**Development evidence**, as section 5 says.

- **Requests:** 145 of 300, all answered 200 ([ledger](spill-map-check/ledger.jsonl)). 20 came back empty (no readings
  in the range). No Open-Meteo call. The 15 shared input files hash the same after the run as before
  (`inputs-sha256-before.txt`, `inputs-sha256-after.txt`); the three state files hash as on download.
- **A later code change, checked.** After the read, CI showed that setting turbidity's thresholds on `core` at import
  leaked into the ammonium check's tests, and that `read` clashed with another script's module name. The thresholds are
  now set inside `main()` only. Run again into a scratch folder with the same readings, the new code gives a
  `read.json` and `events-read.csv` identical to the logged ones (apart from the run time).
- **Files:** [read.json](spill-map-check/read.json) (every figure below and the sensitivities),
  [events-read.csv](spill-map-check/events-read.csv) (each Tier A event: outcome, lag, the three speeds, dry or not;
  baseline and threshold in NTU, no raw series).

## What the events came to

426 Tier A starts at 64 gauged sondes were fetched. The flow rule called 127 dry, 218 wet and 81 unknown (gauge
readings missing). Of the 127 dry: **17 rises**, 57 no rise, 37 outside the readings, 9 no baseline, 3 too near for
the sonde's interval, 2 gaps, 2 raised before. 74 dry events have a verdict, at 26 sondes. Reading intervals across all
fetched events: 177 hourly, 70 every 30 minutes, 36 every 15 minutes.

## The decisions (section 8)

| | Figure (95% interval) | Outcome |
|---|---|---|
| **D1**, rise share of dry Tier A events minus chance | 0.230 − 0.124 = **0.106 (0.007 to 0.217)** | **Seen**, narrowly |
| Enough to read D2 and D3 (20 rises, 5 sondes, 3 rivers) | 17 rises at 11 sondes on 9 rivers | **Too few** |
| D2, median lag ÷ d / 0.2 m/s | 0.76 (0.30 to 1.10) | Not read (too few); as a figure, not settled |
| D3, flow speed's mean abs log error minus 0.2 m/s's | +0.05 (−0.14 to +0.19) | Not read (too few); as a figure, no difference shown |

**Verdict under section 8: spill water shows up above chance in dry spells, narrowly. Too few dry rises to say
whether 0.2 m/s is within a factor of two, or whether a speed from flow does better.** By section 12 this is the
"too few" outcome. The map's figures stay as they are.

## Reported, deciding nothing

- **Lags.** Dry rises came 7.2, 14.3 and 40.5 h after the start (quartiles), where d / 0.2 m/s gives 18.1, 24.7 and
  30.7 h. Mean absolute log error: 0.88 for 0.2 m/s, 0.94 for the flow speed, 0.88 for Jobson at median flow. 0.88
  means a typical miss of a factor of about 2.4 either way.
- **The flow speed barely moves in dry spells.** Its median at the dry rises is 0.19 m/s. In a flat-flow spell the
  day's flow is near the median, so Jobson's speed sits near 0.2 m/s and the two rules can hardly differ. A flow
  speed can only matter in wet weather, which is where rain confounds the sondes [inferred from the 0.19 median and
  the rule's form].
- **One sonde carries a third of the rises.** The Tame (E06141A, hourly) gave 6 of the 17. Each other sonde gave 1
  or 2.
- **Chance alone** (the D2 figure on pseudo-start rises): median ratio 1.44. Chance rises sit later than the spill
  rises.
- **Lag against distance** (Theil-Sen): 1.03 h per km (−0.17 to 3.12). The model's line is 1.39 h per km. The interval
  holds both the model and zero.
- **The drawn band.** 1 of 72 dry events had its onset inside the band the map draws at 0.2 m/s; chance at the same
  sondes gives 0.9%. Difference 0.004 (−0.010 to +0.030). The flow speed: 0 of 72 (−0.008, −0.014 to −0.003); Jobson
  at median flow: 2 of 72 (+0.018, −0.006 to +0.047). The band is a spill's duration plus a reading either side, and
  half the dry spills with a verdict lasted 15 minutes or less, so the drawn band is a pulse of an hour or two. Measured onsets
  spread over days. Even a right median speed would put few onsets inside so narrow a band.
- **By source.** EA 2024-25: 13 rises in 53, chance 0.12, D1 0.124 (−0.008 to 0.252). Poll, Sep to Dec 2026: 4 rises
  in 21, chance 0.18, D1 0.013 (−0.117 to 0.153). The poll window on its own shows nothing yet.
- **Dry rule at 1.5 ×** (looser): 30 rises at 19 sondes on 13 rivers; D1 0.136 (0.047 to 0.240); median lag ratio
  0.83 (0.62 to 1.17), inside a factor of two; flow speed minus 0.2 m/s +0.14 (−0.04 to +0.34); lag on distance
  0.73 h per km (0.11 to 1.85). **At 1.1 ×:** 11 rises; D1 0.094 (−0.022 to 0.233). These do not decide anything.
  The 1.5 × figures are the closest this read comes to an answer, and they lean towards 0.2 m/s being within a
  factor of two, with the flow speed no better.
- **Thresholds.** Looser: 24 rises, D1 0.071 (−0.062 to 0.183). Stricter: 9 rises, D1 0.063 (−0.018 to 0.149).
  The D1 result depends on the threshold.
- **All events, wet or dry:** 95 rises in 217, chance 0.16; D1 0.273 (0.165 to 0.389); median lag ratio 0.53 (0.31
  to 0.75); lag on distance 0.92 h per km (0.57 to 1.36). In wet weather sondes rise sooner than 0.2 m/s says. That
  fits rain and spill water arriving together, or faster water in a storm; these data cannot tell which.
- **By spill length (dry):** under 1 h, 12 rises in 55; 1 to 6 h, 4 in 11; 6 h or more, 1 in 8.
- Peak lag median 18.6 h. Per-sonde counts are in `read.json`.

## What this establishes, and what it does not

- **Established (development):** in dry spells, turbidity sondes below an overflow rise after a spill starts more often
  than they do by chance, by about 10 percentage points. The lower end of the interval is just above zero, and the
  result does not hold at the stricter threshold or the 1.1 × dry rule.
- **Not established:** whether 0.2 m/s is right within a factor of two (17 rises, the minimum was 20), and whether a
  speed from flow does better. In dry spells the flow speed sits near 0.2 m/s, so this design can hardly tell them
  apart.
- **T90 is untested** (section 10).
- **Found about the map, as description:** the drawn band for a short spill is much narrower than the spread of
  measured onsets. That is a statement about how precise the drawn timing looks, not about the speed.
- Small rivers only: the gauged sondes sit on rivers like the Tame, Fowey, Rhee, Avon, Stour and Till.

## Found on the way

- The Esk below Lealholm works (E04471A) has a baseline of about 2,100 NTU, out of any river's normal range. Its one
  dry "rise" is probably a fouled or failing probe [inferred]. It stays in, as no rule excluded it.
- The Esk has sondes above and below Lealholm works (E03731A, E04471A), 2023 to 2024. Paired sondes like these are the
  design that removes rain best (downstream minus upstream). This check did not use pairs.

## Next step

- **Stage: development, waiting on events, with a dated rerun.** Rerun these rules unchanged on the poll history to
  **31 May 2027** (section 12), at most 150 EA requests under this ledger. The poll window gave 84 gauged Tier A starts
  in three months, so May adds about 230 [inferred from the rate].
- **A data step that can be done now:** re-import the EA's 2026 January-to-August start/stop file (published 20 October
  2026; the earlier import was in a cleared scratch folder) and run these rules unchanged on it as an extension,
  stated before any 2026 turbidity reading. On the 2024-25 rate (342 gauged Tier A starts in two years) it adds about
  110 [inferred]. That could take dry rises past 20 before May.
- **Paired sondes** above and below a works (the Esk at Lealholm and any others in the listing): a separate design,
  stated before any reading.
- **T90** needs E. coli taken at timed distances below one spill (section 10). Not reachable from open data now.
- **Nothing changes on the site.** 0.2 m/s and 72 h stay as PLUME-MAP-2026-10.md decided. A change needs a pass on D2
  or D3 and Ethan's word.
