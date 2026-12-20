# Option B: readiness check, 20 December 2026

Internal research note. It checks whether option B's frozen test
([UPGRADED-OVERFLOWS-TEST-B-2026-10.md](UPGRADED-OVERFLOWS-TEST-B-2026-10.md)) can run, and what stands in the way.
It runs nothing. It reads none of option B's 2026 outcomes: no EA 2026 event file, no live label, no poll was opened
for this note. It changes nothing in the statement, its thresholds or its arms. The statement's "Results" line still
reads "Not yet run."

Sources read: the statement and its addendum, the recency note, PRs #325, #349 and #352 (GitHub REST), the register
(`docs/RESEARCH-RECOVERY-2026-10.md`), the nine-company v2 test, OWN-RECORD, A8, the ERA5-Land bulk rain note, the
state release's asset list, and this checkout's `data/processed/`.

## Is the test approved?

Yes. The statement says Ethan approves it by merging its PR. PR #325 was merged on 24 Oct 2026 at 18:50 UTC. The
note in PR #349 and the addendum adding arm P1 (PR #352, merged 25 Oct 2026 at 21:45 UTC) are also merged. No later
PR amends the conditions.

## Is the scheduled read still valid?

The statement's earliest run date is 2 Dec 2026, and its late-data rule says: if the run has not happened by
**31 January 2027**, the test still runs, but nothing is adopted for 2027, and a pass makes a candidate for after
the season. So a run is still allowed. Whether it can still lead to a 2027 adoption depends on running by 31 Jan.

Three things have changed since the statement was frozen. None of them breaks it, but each needs saying in the
results:

1. **Other tests have read option B's scoring months.** The nine-company v2 test scored the EA's January to August
   2026 file on 25 Oct 2026 (run 23:25 UTC, after PR #352 merged), on "the same rows as option B's window E".
   OWN-RECORD (14 Dec 2026) scored live labels from 29 Sep to 12 Dec, which covers window L (29 Sep to 30 Nov), and
   the EA's September 2026 file. Both runs came after option B's rule and thresholds were fixed, so option B's rule
   could not have been chosen on them. The read is still a test of a pre-stated rule. But the outcomes are no longer
   unseen by the project, so **any amendment written from now on would be on seen data** and could only be
   exploratory. The safe course is the one the statement already sets: run it as written, or not at all.
2. **Production changed after window L closed.** OWN-RECORD's C1 offsets were switched on for Severn Trent, Southern
   and Yorkshire on 14 Dec 2026 (`DIPCAST_OWN_RECORD=1`). Window L's issued forecasts (29 Sep to 30 Nov) were made
   before that, so arm P's rows are unaffected. The run must still pin production's layer 1 by hash (below) and must
   not read the switch. If B passed, the shadow step ("B's offsets fitted on 1 Jan 2027 … against production") would
   need a decision from Ethan on how B relates to C1 at those three companies. That is an adoption question, not a
   condition, and does not block the run.
3. **The rain is not ERA5-Land.** The statement calls its rain "ERA5-Land" and names PR #251's cache
   (`data/cache/rain_nine/`). The ERA5-Land bulk rain note (15 Nov 2026) found that the cached archive rain is
   Open-Meteo's default (`best_match`), not a request for ERA5-Land. OWN-RECORD's Amendment 1 handled the same wording
   by naming the source it used. For option B, the cache the statement names is the concrete input. Using it, and
   saying in the results that it is Open-Meteo archive rain, keeps the statement as written. Switching to Copernicus
   ERA5-Land would change an input above the line and is not proposed.

## Prerequisites, from the statement's order of work

| Step | State on 20 Dec 2026 | Evidence |
|---|---|---|
| 1. Ethan approves | Done | #325 merged 24 Oct; #352 25 Oct |
| 2. Importer reads the yearly zips; per-company 2026 coverage check | Importer fixed; zips held off this machine; coverage check not run | `scripts/import_ea_events.py` reads the yearly zips since `68afb90e` (24 Oct). The register says the 2026-to-August zip was imported on 13 Nov and its raw files are kept in a private repository. This container has no `data/raw/ea_events/` |
| 3. 2026 rain for every cell, 1 Jan to 31 Oct, with call count and Ethan's approval | Not done | The v2 test had 2026 for 200 of 1,622 cells. OWN-RECORD fetched January to August for 1,439 cells and September for 1,280 of them, on Ethan's Mac. I found no record of an October 2026 fetch for these cells. No approval for option B's fetch is recorded. Open-Meteo is not reachable from this container |
| 4. Harness `scripts/upgraded_overflows_b/` committed before any run | Not written | The folder does not exist on main |
| 5. State release on or after 2 Dec, hashed | Available | The `state` release's assets were last replaced 20 Dec 2026 12:14 UTC. `dipcast.duckdb` is 817 MB. Whether `live_history.parquet` still holds 29 Sep to 30 Nov was not checked, because that means opening the labels |
| Layer 1 by hash | Met | `data/processed/spill_model.pkl` SHA-256 begins `faa7917e`, as the statement requires |
| Annual returns as of 13 Sep 2026 | Met | `data/processed/annual_returns.parquet` was last changed in `8ac835f1` on 13 Sep 2026 |
| 6. Condition 7, face checks, scores | Not reached | |

## Blockers, and who can clear them

- **October 2026 rain (and the missing September cells), about 1,650 cells (the statement's estimate).** Needs Ethan's approval of a counted
  fetch, from a machine that can reach the archive. It cannot run from this container. Under the statement's own
  pacing (one request every 20 seconds in OWN-RECORD's September fetch) about 170 requests of 10 cells would take
  about an hour. The 9,000-call daily ration is shared with the live builds.
- **The yearly zips.** On the Mac or in the private repository. The harness needs them on the run machine with their
  SHA-256, all three years "downloaded on one day" as the statement says. If the held 2024 and 2025 zips were
  downloaded on a different day from the 2026 one, the results must say so; re-downloading all three on one day is
  the literal reading.
- **The harness.** A coding task with no external dependency. It can be written now and committed before any run,
  as step 4 requires. It is the largest piece of work left (seven conditions, four arms, two windows, the
  dead-monitor check, the two-way bootstrap). This sprint did not start it, because it competes with the other
  deliverables and the run itself still waits on the rain.
- **The 817 MB state database.** A large download. It is part of the stated inputs, so the run machine needs it.
  Not downloaded here (the sprint brief rules out large downloads).

## What a run by 31 January 2027 needs, in order

1. Ethan approves the counted rain fetch (October 2026 for every cell, plus the missing September cells).
2. The harness is written and committed, with tests on synthetic data only.
3. Zips, rain and state release are copied to a frozen folder and hashed.
4. One offline run, as the statement says. The results go below the line, with the three notes above.

If any of these slips past 31 Jan 2027, the run is still worth doing: a pass becomes a post-season candidate, and the
record answers the question the page's option C rests on.

## What this note did not do

- It opened no 2026 outcome: no EA 2026 file, no live label, no poll log.
- It changed no threshold, arm, window or date in the statement.
- It sent no request to Open-Meteo, the EA or Copernicus.
