# River groups' published samples: data contract, version 1

Written 14 December 2026. Schema `swimsignal.group-samples`, version 1.0. Code: `src/dipcast/group_samples.py`.
Tests: `tests/test_group_samples.py` (the loader) and `tests/site_preview_group_samples.test.cjs` (the page).
Template: [`docs/group-samples-template-v1.csv`](group-samples-template-v1.csv), the header only.

Community groups test rivers where people swim and publish their E. coli and intestinal enterococci counts. This format
lets any group's published results go on SwimSignal's place pages as "samples here", credited and linked, and keeps
them in one shape so the forecast can later be tested on each place's own level.

## How it differs from `samples/`

`samples/` (the [partner contract](PARTNER-SAMPLES-CONTRACT-v1.md)) holds results a group or organiser *sends*
SwimSignal, with a spot chosen and two written permissions kept privately. This format is for results a group has
*already published* under a licence. Each row carries its own position and river, and the build decides which listed
place, if any, it belongs to. Nothing in it is private.

A group that wants its results used to test the forecast as a held-out set still uses the partner contract: that is
where the date of agreement is kept, which a holdout needs.

## Where files go

`data/group-samples/<group slug>.csv` (or `.json`), one file per group. The slug is the group's name in lower case with
every run of other characters as one hyphen: "Ilkley Clean River Group" is `ilkley-clean-river-group.csv`. A file whose
rows name another group is left out.

A file goes in only when the licence allows publishing the numbers (below). [`data/group-samples/README.md`](../data/group-samples/README.md)
says how to add one.

## The columns

One row per result. A sampling occasion with E. coli and enterococci is two rows. A blank optional cell means "not
stated".

| Column | Needed | What |
|---|---|---|
| `group` | yes | The group's name, as it wants to be credited |
| `group_url` | yes | Where the group publishes these results, `https://...` |
| `licence` | yes | `CC0-1.0`, `public-domain`, `CC-BY-4.0`, `OGL-3.0`, `ODbL-1.0`, or `permission` (written permission to SwimSignal, the email kept by Ethan) |
| `attribution` | for all but CC0 and public domain | The credit shown beside the results, in the group's words |
| `site_name` | yes | The sampling point's name as the group uses it |
| `site_id` | no | The group's own id for the point |
| `river` | for matching | The river's name, `River Wharfe` or `Wharfe`. Blank: the point is kept but never matched to a place |
| `lat`, `lon` | yes | The sampling point, WGS84 decimal degrees. Must fall in Great Britain or Ireland |
| `sampled_at` | yes | `2026-07-14 08:30` in UK clock time, `2026-07-14 08:30+01:00` with an offset, or `2026-07-14` when no time is given |
| `determinand` | yes | `ecoli` or `enterococci` (`E. coli` and `intestinal enterococci` also read) |
| `value` | yes | The count per 100 ml as reported: `1200`, `<10`, `>2419.6` |
| `unit` | yes | `cfu/100ml` (a plate count) or `mpn/100ml` (most probable number: Colilert, Enterolert, Quanti-Tray) |
| `method_kind` | yes | `lab` (a laboratory's test) or `kit` (a field kit the group runs itself) |
| `method` | no | The named method, `Membrane filtration, BS EN ISO 9308-1`, `IDEXX Colilert-18 Quanti-Tray/2000` |
| `lab` | no | The laboratory's name, for `lab` rows |
| `link` | no | A page for this result or this point, `https://...` |

A JSON file is `{"schema": "swimsignal.group-samples", "version": "1.0", "group": ..., "group_url": ..., "licence": ...,
"attribution": ..., "rows": [{...}]}`: the group-level fields once at the top, each row with the rest.

## The checks

On every build and in the tests. A bad row is left out with its reason in the build log; the rest still show.

- Every needed column has a value, and each choice is one of those listed.
- The licence is one that allows republishing with credit. "All rights reserved", "None stated" or a public Google
  Sheet are not licences: such data needs the group's written permission first, which is a request, not an ingest.
- CC BY, OGL, ODbL and `permission` need an attribution.
- The position falls in Great Britain or Ireland (a swapped or unsigned value falls outside).
- The time has happened, is not before 2000, and is a real UK clock time (the hour the clocks go forward never
  happens; the hour they go back needs its offset), as `samples.py` checks.
- A count is a number per 100 ml up to 10,000,000, or a limit written `<` or `>`. Never halve a limit or write it as 0.
- The same point, time and determinand twice is one result entered twice.
- One file has one licence and one `group_url`.

## Matching to a listed place

Two steps. The first finds candidates; the second, on the river network, decides.

1. **Candidates.** A listed river or lake place on the same named river (names compared without "River" or "Afon"),
   within 1 km of the sampling point in a straight line. A point with no river, or a place with none, has no
   candidates: position alone can put a side stream's sample on the river it joins.
2. **The network check** (`scripts/group_samples/place_points.py`, run offline after a group's file is added or
   changed). The checks the Wessex points passed ([contract](WESSEX-RIVER-SAMPLES-CONTRACT-v1.md)): both pins land on
   the same watercourse, the distance along the river is known and at most 1.5 km, and the same monitored storm
   overflows are upstream of both, with none between. The result is committed as `data/group-samples/placements.json`
   (each candidate, its checks, the network key and the overflow table's SHA-256), and the build reads only that.

A point shows on a place only when the check linked it; of several linked places, the nearest along the river. The
straight kilometre alone was not enough: on the Wharfe it put four points below Ilkley's sewage works (Beanlands
Island read over 900 in 12 of 12) on the Cromwheel bathing water above it. The check found two or three overflows
between each and left them out.

What the check cannot see: a treated-effluent outfall with no storm overflow in the overflow table, and a tidal reach
where water moves both ways. A group that classes its point as coastal or estuary has its river left blank by the
converter, so it is never matched to a river place.

Unmatched points are kept in `data/research/group-samples.json`, under `unmatched_by_river`, each with why: no river
given, no place on its river within 1 km, not checked yet, or not linked by the check. The river pages can take them up.
`tests/test_group_samples.py` fails if a committed point has a candidate the check has not seen.

## What a place's page is given

`group_samples` in the place's own file (`data/spot/<id>.json`), a list with one entry per group's point, nearest first:
`group`, `url`, `licence`, `licence_name`, `credit`, `site`, `river`, `lat`, `lon`, `m` (metres from the pin in a straight
line, to 10), `along_m` and `direction` (along the river, from the check),
`method_kind`, `method`, `lab` (lists), `samples` (sampling occasions in all), `first`, `last`, `ecoli` (`n` counts,
`over` over 900, `unknown` given only as a limit that does not settle it), `recent` (the latest 10 occasions, newest
first: `t` the time or the day, `time` whether a time was given, `ecoli` and `enterococci` as `[value, qualifier, basis]`),
and `link` where every row gives the same one.

## What it may and may not say

- It may say: a group's count, when and where the sample was taken, how it was tested, and whether an E. coli count is
  over 900 per 100 ml, with what that line is.
- It may not say: that a result is verified, safe or a pass; that SwimSignal took or checked it; that it changes the
  forecast. A kit count is said as the group's own count, not a laboratory's.
- No level colour. The results do not change the level. A level that uses a place's own samples is a separate test with
  the full public evidence bar ([the register](RESEARCH-RECOVERY-2026-10.md), GROUP-SAMPLES row).
