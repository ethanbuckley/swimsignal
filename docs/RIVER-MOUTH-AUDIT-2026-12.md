# River pages: which overflows count, audit of the mouth correction (20 December 2026)

This audit checks the change in PR ethanbuckley/swimsignal#1068 to `src/dipcast/river_pages.py`. The change alters
which storm overflows a river page lists. The design record is in docs/DESIGN.md, "Every river", "Water that only
passes the mouth, corrected".

**What this is and is not.** The change fixes upstream attribution. It decides whether water from an overflow enters
a river, so whether the overflow belongs on that river's page. It does not test water quality. It does not show that
any stretch of river is safe to swim in, and a shorter list of overflows on a page is not a sign of cleaner water.
The forecast for listed places is not changed by this PR.

**Status.** The PR is a draft until a person has reviewed the flagged lists below. Green unit tests are not enough to
merge it.

## The question

Before the change, an overflow counted on a river's page if its water reached any node of the river's main line (the
"stem") within 60 km. That included the stem's last node, the confluence it shares with the river below. Water coming
down the river below reached that node and was counted. The York overflows on the Ouse were listed on the Wharfe's
page, although the Ouse meets the Wharfe below York.

After the change, an overflow counts when its water enters the stem: it is on a stem link, or its water reaches a stem
node that a stem link flows out of. There is one exception at the last node. An arm of the river's own (a link of the
same river, off the main line) that ends there still counts, and so do the streams that feed it.

## Method

Inputs: the live build of 12:10 UTC on 20 December 2026 (`overflows.geojson`, `spots-lite.json`, `sitemap.xml`), the
`state` release of 12:14 (poll history), and the `data-v1` river network. The overflow table was rebuilt in a scratch
`DIPCAST_ROOT` and `DIPCAST_STATE`. The SHA-256 fingerprints of the network and poll files were the same before and
after every run (`river-mouth-audit-2026-12/input_fingerprints.sha256`).

1. **Pages before and after.** `scripts/make_river_pages.py` was run on the code before the change (de446ce) and after
   it (35e93ae). Both sets of pages are kept in `river-mouth-audit-2026-12/pages-before-after.tar.xz`.
2. **Every overflow on every page, both rules** (`validate_mouth.py`). For each of the 41,389 page and overflow pairs
   the old rule counted, it records whether the new rule keeps it, with flags for geometry and naming. The file is
   `overflow_attribution.csv.gz`, one row per pair. The old rule as emulated reproduces the original pages' counts on
   all 498 pages, and the new rule reproduces the new pages' counts on all 498.
3. **An independent check.** The same script walks down from each overflow along every outgoing link, distributaries
   included, for up to 60 km. It does not use the page code's search. It records whether any path runs along a stem
   link, or along any link of the river's own.
4. **Distributaries** (`validate_splits.py`). For each kept overflow whose path splits, it checks whether some water
   can take a path from which the river cannot be reached at all.
5. **Representative pages**, chosen by how the river ends (`representative_pages.csv`).
6. **Company names.** Each overflow's receiving watercourse, as the company reports it, is compared with the river's
   name and the name of the river below. This is a free-text field, so a match or mismatch is a flag for a person to
   check, not proof.

## Results

### Overall

| | Before | After |
|---|---|---|
| Pages written | 498 | 498 |
| Page and overflow pairs | 41,389 | 20,602 |
| Pairs discharging or stopped within 48 hours | 5,141 | 2,689 |
| Different overflows on at least one page | 12,027 | 11,946 |

- **Retained:** 20,602 pairs. **Excluded:** 20,787 pairs. No pair was added.
- **Independent walk:** it agrees with the new rule on every pair.
  - Retained pairs: 20,534 enter through a stem link and 68 through an arm of the river's own. None enters neither way.
  - Excluded pairs: none has any downstream path into the stem or into any link of the river's own.
- **Excluded pairs by where the overflow is:** 12,762 on other named streams, 5,784 on the river below, 2,236 on
  unnamed links and 5 on a different stream that shares the river's name. All 20,787 had been placed at the river's
  last km under the old rule.
- **By how the river ends:**
  - Meets a bigger river: 295 pages, 28,168 pairs before and 8,888 after.
  - Runs on under another name: 112 pages, 6,582 before and 5,419 after.
  - Reaches the sea: 89 pages, 6,639 before and 6,295 after.

### Representative pages

From `representative_pages.csv`. "48 h" counts overflows discharging or stopped within 48 hours.

| Case | Page | Before | After | 48 h before | 48 h after |
|---|---|---|---|---|---|
| Meets a bigger river | River Wharfe | 214 | 75 | 25 | 9 |
| | River Aire | 817 | 674 | 58 | 46 |
| | River Erewash | 427 | 69 | 16 | 5 |
| | River Soar | 484 | 241 | 21 | 3 |
| | River Irk | 337 | 61 | 34 | 0 |
| | River Chew | 282 | 17 | 42 | 6 |
| | River Derwent (Derby) | 341 | 245 | 39 | 37 |
| Runs on under another name | River Ure | 125 | 121 | 15 | 14 |
| | Great Stour | 38 | 37 | 6 | 6 |
| | Woolwich Reach | 222 | 166 | 26 | 22 |
| Reaches the sea | River Thames | 472 | 472 | 89 | 89 |
| | River Tyne | 453 | 453 | 14 | 14 |
| A stream joins at the mouth node | River Bollin | 314 | 52 | 14 | 6 |
| | Hockley Brook | 104 | 5 | 0 | 0 |
| | River Bure | 68 | 22 | 3 | 1 |
| Two rivers meet to form a third | River Allen (Truro) | 19 | 5 | 5 | 3 |
| | River Kenwyn | 19 | 14 | 5 | 2 |
| An arm of the river's own ends at the mouth | River Medlock | 50 | 49 | 0 | 0 |
| | River Wheelock | 53 | 53 | 2 | 2 |
| A stream of the same name elsewhere | Chorlton Brook | 166 | 16 | 5 | 0 |
| | Mill Stream | 27 | 5 | 11 | 1 |
| The last node has two ways out | River Rea | 72 | 72 | 0 | 0 |
| | River Torne | 15 | 15 | 0 | 0 |

### Where geometry or naming is uncertain

These lists need a person to check them. The PR changes the first two. The last three were the same under the old
rule, so the PR does not change them.

1. **Excluded, though the company names this river** (`check_excluded_named_for_this_river.csv`, 29 overflows on 20
   pages, 5 of them spilled within 48 hours).
   - The network puts each one on another stream that drains to the river below without entering this river. For 14
     of the 29 the overflow is more than 250 m from the link it is snapped to, so the snap may be wrong.
   - Two are within 50 m of the confluence, so it is a matter of metres which river takes the water: Tursdale PS on
     Coxhoe Beck and Preston Old Road CSO on the River Blakewater.
   - Others share a name with a different stream: Chorlton Brook and Mill Stream.
   - Under the old rule all 29 were listed only because their water reached the confluence, and they were placed at the
     river's last km, so the old listing was not right either. The fix for a wrong snap is a checked row in
     `data/raw/overflow_joins.csv`, one overflow at a time.
2. **Excluded within 500 m of the mouth in a straight line** (`excluded_within_500m_of_mouth.csv`, 161 overflows on 93
   pages, 19 spilled within 48 hours).
   - For 122 the company names the river below, which supports excluding them.
   - Most of the 34 that name neither river are on a second river meeting at the same point: the Kenwyn and the Allen
     forming the Truro River, or the Tame and the Goyt forming the Mersey. Water from one does not enter the other.
   - The other 5 are in list 1.
3. **Kept, though the company names the river below, within 500 m of the mouth** (pre-existing, not changed by this
   PR; `check_kept_named_for_river_below_near_mouth.csv`, 36 overflows).
   - These are snapped onto this river's last few hundred metres, but the company says they discharge into the river
     below. Examples are the Ouse Burn at the Tyne, the Spen at the Calder, and Melton STW, 3 m from where the Eye
     becomes the Wreake.
   - These may be over-counted on the smaller river. Both rules count them.
4. **Some water may leave before entering** (pre-existing, not changed; `retained_with_split.csv.gz`, 1,377 of 20,602
   kept pairs on 43 pages, 84 spilled within 48 hours).
   - 1,186 split towards a dead end in the network (970 on river links and 215 on canal links, mostly culverts and gaps
     such as the River Meden on the Idle page). These are not real channels out.
   - 191 split towards another water, a real distributary or canal link (for example the Waveney at Lake Lothing).
   - Both rules count the whole overflow on the page.
5. **The last node has two ways out** (pre-existing; 3 pages: River Rea, Ford Brook, River Torne). The change has no
   effect on them.

### Review of lists 1 and 3 against company records (20 December 2026)

Each of the 65 overflows in lists 1 and 3 was checked against the company records the project may publish: the live
feed (position and receiving watercourse) and every annual return from 2021 to 2025 (position, receiving water, WFD
water body), with the OS Open Rivers network. The EA consents register was not used, because the project treats it as
internal use only. The evidence is in `conflict_evidence.csv` and the decision for each overflow, with its reason, in
`conflict_resolution.csv`.

| Resolution | List 1 (excluded) | List 3 (kept) | Meaning |
|---|---:|---:|---|
| Confirmed | 5 | 2 | The records support what the page now does. |
| Same water | 0 | 12 | The page and the records name the same water in two ways, so there is nothing to correct. |
| Uncertain | 24 | 22 | The evidence cannot settle which river receives the water. |
| Corrected | 0 | 0 | |

- **Confirmed.** Five list 1 overflows are on a different stream of the same name: two on a Chorlton Brook at
  Cheadle, whose returns since 2023 say Micker Brook, and three on the Mill Stream at Baltonsborough, about 6 km from
  the page's Mill Stream at Glastonbury. In list 3, Cargo Fleet SPS (returns since 2023 say Ormsby Beck) and Tatt
  Yalding (every return says River Beult) belong on the smaller river they are kept on.
- **Same water.** OS Open Rivers gives Lake Lothing, The Horse Shoe and Woolwich Reach the alternative names Inner
  Harbour, River Tees and River Thames, the names in the records.
- **Why nothing was corrected.** A correction needs a position the records support. Seven overflows have records
  that agree on one river, with a link of that river within 30 m. For all seven, the nearest point on that link is at
  the confluence node or within 12 m of it. That is inside the uncertainty of the position: four of the annual-return
  grid references are rounded to 10 m, and a record gives where an outfall or works is, not the route of its pipe.
  So the position cannot show which side of the confluence the water enters, and moving it would invent a join.
  `data/raw/overflow_joins.csv` is also for a different case: an outfall on a stream OS Open Rivers does not draw,
  placed where that stream meets one it does, from OS OpenMap Local.
- **Uncertain**, by kind of evidence:
  - 11 records name an unnamed tributary or ditch ("TRIB OF ...") that OS Open Rivers does not draw. These are the cases the
    joins file is for, but each needs the tributary's course from OS OpenMap Local, which was not checked here.
  - 9 have records that disagree with each other (for example River Brain in the feed and River Pant in every return),
    are far apart (1,800 m for Retford Road No 2), name both rivers (River Calder and River Spen) or have no return.
  - 7 have records that agree, but the position is at a confluence, as above.
  - 19 have records that agree, but the position is closer to another link, and the named river is 61 m to 1,341 m
    away (16) or has no link of that name nearby (3). For a kept one, such as the three Ouse Burn overflows that the records put in the Tyne estuary, the page may
    over-count. For an excluded one, such as the two Aller Brook overflows, the page may miss it.
- **Effect.** No page changes. A wrong exclusion is the riskier error for a swimmer, and the 24 uncertain list 1
  overflows stay flagged in `check_excluded_named_for_this_river.csv` for a person with OS OpenMap Local or the
  companies' outfall maps to place.

### Recheck on the latest main, and the risk of the 24 uncertain exclusions (20 December 2026, evening)

The branch was merged with `main` at c0ba98f (after #1067, #1071 and #1079). The pages and the pair-by-pair check were
then run again on the merged code, from the same frozen inputs. The input fingerprints were the same before and after.

- **Pages.** `make_river_pages.py` on `main` and on the merged branch: 498 pages each. 321 change, 315 lose overflows
  and none gains any. Pairs go from 41,389 to 20,602, and overflows that spilled in the last 48 hours from 5,141 to
  2,689. Every page's numbers on `main` match the earlier "before" run, and every page's numbers on the merged branch
  match the earlier "after" run, on all 498 pages.
- **What `main` brought.** Nine pages that ended at a dead end now say "Where it flows next is not in the map data"
  in place of "Reaches the sea" (#1071). The merged pages keep that wording. It changes no count.
- **Every pair.** `validate_mouth.py` on the merged code gives the same old and new decision for all 41,389 pairs as
  the committed `overflow_attribution.csv.gz`. The only other differences are the nine pages' end, the Yorkshire Don's
  page title, and the name checks that follow from that title (next item).
- **Two more names to note, not uncertain placements.** With the page now titled "River Don", two excluded overflows
  have a receiving water that names it: East Cowick CSO, "Lane Dike (to Don - Dutch River)", and West Cowick CSO,
  "Tributary of Carr Drain (to Don - Dutch River)". Both names also give the Dutch River, which is where the page says
  the river flows next. The page ends there, so leaving them off matches the page's own end. Both are on the York Ouse
  page, and neither had spilled in the last 48 hours. They were not in list 1 because the page was titled "Sheffield
  and South Yorkshire Navigation".
- **The 24 uncertain exclusions** (`uncertain_exclusions_recheck.csv`, status at the poll of 12:01 UTC):
  - All 24 are still left off the page they were flagged on. 23 are on at least one other river page: the river their
    stream joins, and that river's own receiving rivers. One, Gilberdyke CSO, is on no river page (last spill 30
    November 2025).
  - All 24 are on the map with a position, and their popup gives their last spill.
  - None was discharging. Three had stopped within the 48 hours before the poll: SBB00719 on Aller Brook (on the
    River Teign page), WXW00282 on Lam Brook (on the River Avon and River Biss pages) and YWS00872 on Shirtcliff
    Brook (on the River Don, River Rother and Shire Brook pages). One, Savick Brook's UUP02221, was offline.
  - Only two of the pages they were flagged on list a swimming place: the River Tame (Fazeley) and the River Tone. On
    those, the uncertain overflows (SVT00059, last spill January 2025, and WXW00801, last spill August 2026) are 625 m
    and 936 m from the main stem, near the mouth. Place pages' Upstream lists come from the forecast's own walk
    upstream and are not changed by this PR.

**Six are probable false negatives** (cross-PR review, 20 December, checked here against `conflict_evidence.csv`;
column `assessment` in `uncertain_exclusions_recheck.csv`). For these the feed and every annual return name the page's
own river, or a tributary of it, and only the snap to OS Open Rivers disagrees: SBB00719 and SBB00859 on Aller Brook,
NWL01008 on Coxhoe Beck, UUP02221 on Savick Brook, and YWS00835 and YWS00872 on Shirtcliff Brook. SBB00719 and YWS00872
had stopped within 48 hours of the poll. They are not moved: a join needs a position the records support, and these
positions are hundreds of metres from any link of the named river (28 m from the River Ribble for UUP02221). Whether
to list them on their page with a caveat or leave them off until a join is checked is Ethan's decision. Of the rest,
5 have returns that support the exclusion (AWS00233, YWS00092, YWS00750, YWS00751, and WXW00282, which is the Lambrok
Stream near Trowbridge, not Lam Brook at Bath) and 13 cannot be judged without OS OpenMap Local or an outfall map.

**Decision on the six, 20 December** (Ethan): they are listed on their stream's page "only in a distinctly labelled
'possibly connected; placement unverified' section with source and uncertainty, separate from confirmed counts and
forecasts", never as a join (`river_pages.POSSIBLY_CONNECTED`; `DESIGN.md`, "Possibly connected overflows on a
stream's page"). Their labels here, the CSVs and every join are unchanged, and the other 40 uncertain placements are
not listed.

**A feed time with a fraction of a second** (found while building that section). `river_pages.live_table` read the
feed's spill times with one format guessed from the first, so a time such as "2026-12-19T00:38:00.400000+00:00"
(United Utilities, South West Water) was read as none: 1,011 of 13,820 ends on the 12:10 poll of 20 December. Each
time is now read as ISO 8601. Measured on that poll's files, plain `main` against `main` with the fix:
- with the poll history, as the site build runs: no page changes (0 of 502 files), because the confirmed lists take
  each spill from the history (`Spills`);
- without it (the build's fallback, `latest_spill`, when the state has no history): 75 of 501 pages change, all by
  gaining spills that the feed itself gives as stopped in the last 48 hours (276 in all), with none lost.

**Every river page now says how an overflow is placed** (`river_pages.PLACED_NOTE`, in the opening paragraph): "Each
overflow is put on the river map at the position its company gives. Where streams meet, a few may be on the wrong
river, or missing from this page."

**Risk and how it is reduced.** If an uncertain exclusion is wrong, someone reading that tributary's page would not see
the overflow. The size of that risk:

- **Who reads these pages.** The 24 were flagged on 18 pages. 16 of them, among them Aller Brook, Lam Brook and
  Shirtcliff Brook, list no swimming place, so no swimming place's advice is given there.
- **Where the overflow still shows.** 23 of 24 are on the receiving river's page and all 24 are on the map with their
  last spill. With the recent-spills layer (ethanbuckley/swimsignal#1075, off by default), a spill that stopped in the
  last 48 hours shows as a ring.
- **What is not done.** No overflow was moved without evidence, and the 46 uncertain placements stay listed as
  uncertain. Placing them needs the tributary's course (OS OpenMap Local) or the companies' outfall maps. That is
  separate work.
- **The opposite error.** Before this PR, 20,787 page and overflow pairs were counted whose water, on the network,
  meets the river only at or below its mouth. That over-counting was the larger, measured error, and the 24 are 0.1%
  of the pairs removed.

### Overflows that leave every river page, and where else they can be found

81 overflows were on at least one page before and are on none after. One spilled within 48 hours: South Street
Queenborough (SWS00795, Southern Water), a two-minute spill ending at 15:20 on 18 December. None of them drains to a
river that has a page within reach. 50 end at the sea or with no named water below. 30 drain to a named water with
no page (Benfleet Creek, the Castle Eden Burn). 1 (on the Great Stour page before) drains to the Kent Stour below
it, which has no page; the four River Stour pages are other rivers of that name. Before the change each was on a page
it does not drain to: Queenborough was on the Faversham Creek page, although its water goes to the Swale.

Where else each of the 81 can be found was checked on the live site, build of 12:10 UTC on 20 December
(`on_no_page_after_coverage.csv`, one row each):

| Where | How it was checked | Of 81 | The Queenborough spill |
|---|---|---|---|
| Map, overflow layer on | live page in Chromium, layer turned on by its checkbox, a marker found at each position | 81 | drawn, "Not discharging." |
| Map, as it opens | the overflow layer is off by default (19 December, Ethan's "Make secondary monitoring layers optional") | 0 | not shown |
| Map popup says the last spill | the same run, popup text read | 0 | no |
| Overflow record page | live `sitemap.xml` | 0 | no |
| A place's Upstream list | all 107 live `data/upstream/<place>.json` files (35 places have none: no overflow upstream) | 0 | no |
| A beach page's group | the build's own `coastal_spills.link` on this build's table and network: computed, not read from a page | 17 | no |
| A beach page's 48-hour spills | live `data/coastal.json`, each beach's `spilled_ids` | 0 | no |

So before the fallback below, the Queenborough spill could be found only as a grey "Not discharging" dot on a map
layer that is off by default, with nothing to say it had spilled two days earlier. The 17 in a beach's group are near
Southend (from Canvey Island and Hadleigh), on the Wirral (Meols, Moreton, West Kirby) and at Sandwich Bay. The other 64 are on no page but the
map.

**The fallback, built here and clearly separate from attribution** (`src/dipcast/site/preview/model.js`,
`statusLine`). The map's popup for any overflow that is not discharging now adds its last spill in the words a place's
Upstream list already uses, with the end time and its zone added on review (20 December) when the source gives a
full time: "Not discharging. Last spill ended 15:20 GMT on 18 Dec." A source with a date only gives the date only. It says nothing about where the water goes,
puts no overflow on any river or place, and changes no level. Checked: the live map with only `model.js` and `app.js`
replaced shows it for 70 of the 81 (the other 11 have no spill on record), and
`map-queenborough-popup-after.png` is the Queenborough popup. It does not reverse the layer's default (off); whether
a recent spill should show while the layer is off is Ethan's decision (see "Not done").

Rejected: listing these overflows on the river page whose mouth they pass, under a heading such as "near the end of
the river". It would put back the misattribution this PR removes.

Where the river below has a page, 18,565 of 19,486 excluded pairs are on it after the change. 858 of the other 921
drain to the Yorkshire Don. An earlier draft of this audit said the Yorkshire Don had no page. It had one, under the
title "Sheffield and South Yorkshire Navigation", and all 327 overflows of those 858 pairs are on it. The title is
corrected in this PR (DESIGN.md, "The Yorkshire Don, corrected").

## Limitations

- **Snapping and naming.** Placement depends on snapping each overflow to OS Open Rivers and on OS names, both of
  which can be wrong near a confluence. The flags above find likely cases but not all of them, and the company's
  receiving watercourse is free text.
- **Splits.** Where the network splits, the pages count the whole overflow and do not divide its water.
- **Dead ends.** Inland rivers whose last node has no way out (the Medlock, the Wheelock, Sketchley Brook and six
  more) said "Reaches the sea". `main` fixed this in #1071: they now say "Where it flows next is not in the map data".
- **One build.** The counts are from one build. Live states change hour by hour, but which overflows count does not
  depend on them.
- **Not checked on the live site**, which waits on the merge.

## Not done

- A recent spill on the map while the overflow layer is off: decided 20 December. It is a separate layer, "Spills in
  the last 48 hours", off by default and first of the overflow layers (ethanbuckley/swimsignal#1075, a draft).
- The Yorkshire Don: found under another title and corrected in this PR (DESIGN.md, "The Yorkshire Don, corrected").
- 46 of the 65 overflows in lists 1 and 3 remain uncertain (see the review above); none is in
  `data/raw/overflow_joins.csv`.
- The "Reaches the sea" pages: fixed on `main` by #1071.

## Reproduce

From a scratch folder holding the live files and a scratch root, with the worktree at the PR's commit:

```bash
DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state PYTHONPATH=src python docs/river-mouth-audit-2026-12/validate_mouth.py <live files> <out dir> 2026-12-20T12:10:07Z
```

```bash
DIPCAST_ROOT=<scratch>/root DIPCAST_STATE=<scratch>/state PYTHONPATH=src python docs/river-mouth-audit-2026-12/validate_splits.py <live files> <out dir>
```
