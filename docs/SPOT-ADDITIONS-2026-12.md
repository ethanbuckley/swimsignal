# Spots added in December 2026: lower-risk places near the stranded clusters

Written 1 December 2026. The next step named in `ALTERNATIVES-NEARBY-2026-12.md` (PR #799): in November 2026, 325 of
1,348 raised place-days had no lower-risk listed place on the page. The South West had 169 of them, the East of England
39 and Yorkshire 57. This record looks for places that would give those places a lower-risk alternative on wet days,
and adds the one that meets every rule. Earlier additions and their rules are in `SPOT-ADDITIONS-2026-10.md`,
`SPOT-ADDITIONS-2026-11.md` and `SPOT-ADDITIONS-ENGLAND-2026-11-10.md`.

**Result.** One place added: the River Lark by Jubilee Fields, Mildenhall (`lark-mildenhall`), for the Cam and the
Great Ouse. Nothing qualified near Bath, on Dartmoor, in Cornwall or near Wetherby. One budget question is Ethan's
before this merges (section 1).

## 1. The Open-Meteo budget, recounted from the build ledger

**The rule** (`SPOT-ADDITIONS-2026-11.md`, 1 Nov 2026): the busiest recent day plus the new places' planned cost stays
under 8,500 calls. The 9,000 ration is enforced before every request in any case (`rainfall.may_spend`).

**How it was counted.** Each build logs the UTC day's ledger so far, in its "site built" summary (`open_meteo`). For each
day the figure is the last successful build that started and finished that day. The logs were read through the GitHub
API from the build job of each run. Builds are the successful runs of "Build and publish site" started that day.

| Day | Calls | Held by the ration | Builds | Run read |
|---|---:|---:|---:|---|
| 10 Nov | 4,400 | 0 | 10 | 42883550749 |
| 11 Nov | 4,908 | 0 | 5 | 43104937534 |
| 12 Nov | 5,314 | 0 | 7 | 43331700660 |
| 13 Nov | 4,293 | 0 | 11 | 43496713005 |
| 14 Nov | 4,678 | 0 | 6 | 43651955394 |
| 15 Nov | 4,442 | 0 | 4 | 43766386442 |
| 16 Nov | 2,878 | 0 | 3 | 43931971379 |
| 17 Nov | 3,496 | 0 | 7 | 44159038035 |
| 18 Nov | 4,266 | 0 | 7 | 44368260235 |
| 19 Nov | 5,313 | 0 | 8 | 44639888738 |
| 20 Nov | 3,307 | 0 | 4 | 44821987813 |
| 21 Nov | 4,468 | 0 | 4 | 44957656839 |
| 22 Nov | 4,284 | 0 | 5 | 45084602717 |
| 23 Nov | 2,414 | 0 | 2 | 45206264547 |
| 24 Nov | 5,992 | 0 | 16 | 45507442556 |
| 25 Nov | 5,262 | 0 | 10 | 45654415079 |
| 26 Nov | 5,465 | 0 | 7 | 45906415822 |
| 27 Nov | 3,578 | 0 | 5 | 46061221416 |
| 28 Nov | 6,042 | 0 | 14 | 46188297206 |
| **29 Nov** | **8,995** | **758** | **47** | 46322245724 |
| 30 Nov | 2,517 | 0 | 2 | 46455674334 |
| 1 Dec, to 11:24 UTC | 2,812 | 0 | 3 | 46636127394 |

**The busiest recent day is 29 November: 8,995 calls, and the ration held back 758 more** (684 for the spots, 74 for
the weather). Source: the build of 23:14 UTC, run 46322245724. Its ledger: spots 4,257, click-anywhere 2,458,
Scotland 1,220, weather 931, soil 79, ensemble 50. That day `SELF_PACE` (PR #781) dispatched a build every 30 minutes.
It was deleted that evening; the last dispatched run started at 21:49 UTC. On 29 Nov the late spot requests read cached rain, as the ration
is built to do.

**So, read literally, the rule is already broken before anything is added:** 8,995 is over 8,500. The rule's own text
says new spots are "budgeted on measured use, not on a build every 30 minutes". 29 Nov was a build every 30 minutes,
from a switch now off. Set that day aside and the busiest recent day is **28 November, 6,042 calls (14 builds)**. With
this record's place (41 calls a day at most) that is about 6,083, leaving about 2,400 under 8,500.

**Ethan's decision: does 29 November count?** If it does, nothing can be added under the rule, and this PR should not
merge. If it does not, the addition fits. If self-pacing comes back, the ration holds back late requests first, as on
29 Nov; the 9,000 cap is never passed either way. PR #800's proposed dispatch at about 150 minutes (8 to 10 builds a
day, off until its token is set) sits between 28 Nov's 14 builds and 30 Nov's 2.

**The planned day** (a build every 30 minutes, `scripts/spot_cost.py` on today's state) is 9,405 calls: spots 4,428,
click-anywhere 2,466, weather 1,089, Scotland's shadow 1,280, soil 142. On the same basis it was 9,125 on 10 Nov
(`SPOT-ADDITIONS-ENGLAND-2026-11-10.md`); neither figure counts the Scottish trial spots' own cells. With this place it
is about 9,446. That is a day the ration already trims, as 29 Nov showed.

## 2. The rules used

As in November: access evidence from a public body's or a charity's own page saying people swim there, quoted word for
word from the page as opened; a position from open data, never OpenStreetMap; no private fishery, paid venue,
byelaw-restricted reservoir or tidal water; not under 1 km from a listed spot on the same water; placed by the river
network; and the Open-Meteo rule above. Each page's owner or authority was also looked for a "no", as on 10 Nov.

Preferred: water whose risk does not rise with the stranded places', within about 20 miles. That means a lake, or a
river in another catchment with few monitored overflows upstream.

**What "lower" means on the page.** A place offered as lower must have a daily level below this place's and below high
(`preview/model.js`, `elsewhere`). A place with no monitored overflow upstream has no daily level. The page lists it
apart, as "No daily level", and never counts it as lower. So a place with a few overflows that stay quiet helps the
count. A place with none helps only the variant that counts no-overflow places, which already brings Dartmoor's
stranded days to 0 through Shilley Pool.

## 3. Added: River Lark, Jubilee Fields, Mildenhall (`lark-mildenhall`)

**Who says people swim there.** Pages read on 1 Dec 2026 in a browser, quoted from the page text.
- The Brecks Fen Edge & Rivers Landscape Partnership's event page, ["Guided River History Walk (with a twist!)"](https://brecks.org/events/guided-river-history-walk-with-a-twist/),
  for Sunday 24 August (2025): "After the walk, some might like to take a swim or dip in the river by Jubilee Fields."
  And: "Participants taking part in the outdoor swimming following the walk will do so at their own risk. There will
  be no bathing water quality testing, lifeguarding or supervision, and people will be responsible for their own
  safety, and that of any vulnerable or dependent people in their care."
- The same partnership's [June 2021 update](https://brecks.org/news/project-4-4-update-june-2021/): "On Sunday 6th June
  2021 we held our first Introduction to Outdoor Swimming event at Jubilee Fields in Mildenhall."
- Its [January 2022 walk report](https://brecks.org/news/bfer-day-out-exploring-the-river-lark-at-mildenhall/):
  "last year we hosted an outdoor swimming event that took place at Jubilee Fields in the heart of the town."
- [Mildenhall High Town Council](https://www.mildenhall-tc.gov.uk/news/2025/08/guided-river-history-walk-with-a-twist),
  posted 13 Aug 2025: "Then, take an optional dip in the river for your own swimming story!"

**Who publishes it.** The partnership's site footer says "Scheme hosted by Suffolk County Council", and its contact
address is at suffolk.gov.uk. The town council is a public body. Both pages describe organised swims, the latest in
August 2025. Neither says people swim there on other days.

**No "no" found.** None of these pages warns against swimming at Jubilee Fields. West Suffolk Council's and the
Environment Agency's pages for this stretch were not searched: the day's web search allowance (200 searches, shared by
the research passes) ran out first. That is a gap, said plainly. The page carries the unconfirmed-access note
(`access.py`, `DEC_SPOTS`).

**Not paid, not tidal, not a fishery.** The 2025 swim was free ("Fully funded with thanks to the support of the National
Lottery Heritage Fund"), and the car park is free, by the same page. The pin is on an OS Open Rivers link of form
`inlandRiver`. No listed spot is on the Lark (rule 2).

**Position.** OS Open Names record `osgb4000000028058949`, Recreation Way, Mildenhall (571297, 274617, OGL): the road to
Jubilee Fields and the town council's pavilion ("The Pavilion Recreation Way Mildenhall Suffolk IP28 7HG", the
council's own contact line). The pin is the nearest point of the River Lark's OS Open Rivers link
`C4E666D7-B041-4969-9A71-AEE4A23EEB81` to it, 256 m away: **52.34058, 0.51309** (571301, 274362). Placed again from
those figures, it lands on the same link 0.4 m away. OpenStreetMap was used only to check, as on 10 Nov: the pin is 14 m
from the Jubilee Fields recreation ground (way 85063334) and 73 m from its car park. No `swimming` or `access=no` tag is
on the river there.

**Water body.** `scripts/make_rnags.py`, rerun on 1 Dec on a fresh download of the Environment Agency's file (same
SHA-256 as on 10 Nov, `553bb49f…`), places it 2 m from the line of "Lark (Abbey Gardens to Mildenhall)",
`GB105033043051`. Nothing else in `data/raw/rnags.json` changed except its date.

**Overflows upstream: 10, all Anglian Water**, from `scripts/spot_cost.py` and the build's own placement, on today's
network and the state release's `live_latest.parquet` of 1 Dec 06:37 UTC. All 10 report to the live feed. The largest
town upstream is Bury St Edmunds; its works, Fornham Water Recycling Centre, is one of the 10. For comparison, on the same run: Grantchester and
Sheep's Green 22, Overcote 58, Houghton Mill 65, Santon Downham 17.

**Cost: 41 calls a day at most** (3 new rain cells and a soil cell, by `spot_cost.py`).

**Distance from the stranded places** (pin to listed position): Sheep's Green 19.6 miles, Grantchester 20.4,
Overcote 21.9, Houghton Mill 26.6.

**What it changes, and what it does not.**
- It is inside the 20-mile reach only for Sheep's Green (5 of the East's 39 stranded days). For Grantchester, Overcote
  and Houghton it is just outside. On their pages it can be the place PR #799's line names ("The nearest at lower risk
  is ..."), at 20 to 27 miles instead of about 30.
- Whether it reads lower on wet days is not measured. A pointer, not a test: Santon Downham, on the Little Ouse about 17 km
  away with 17 Anglian Water overflows upstream, was raised on 0 of 31 November days, while Grantchester was raised on
  12 and Overcote on 22 (`ALTERNATIVES-NEARBY-2026-12.json`).
- The count should be repeated after a month with the place listed (`scripts/alternatives_count.py`).

**Guide.** `guides/lark-mildenhall.toml`: parking, toilets and the 2025 swim's terms, each dated to the August 2025 event
page (`source_date = "2025-08"`).

**Tests.** `tests/test_spot_additions_2026_12.py`: the pin against its OS Open Names point, the distances to Sheep's Green
and Grantchester, the access note, and the two places left out for overflow or level reasons.

**Research files that read `spots.csv`.**
- `prototypes/research-lab/lakes/reads.json` (exhibit 8) records `spots.csv`'s SHA-256 among its sources. Remade with
  `scripts/lab_lake_reads.py`: only that hash changed.
- The overflow ledger (`data/research/overflow_ledger.v1.json`, 17 Nov) must list every listed spot, by its test. Its
  season figure (stage 2, run once) must match it overflow for overflow, by its own check. So adding a spot breaks one of
  the two unless both are remade, and stage 2 is a run-once statement. A remake of the ledger on the same four inputs
  (the hashes in its `inputs`, checked) was tried in scratch: it changed no existing overflow, group or spot, and added
  the Lark's 10 overflows, one group and one spot. It was not kept, since it breaks stage 2's match. The ledger file
  stays as it was, and `tests/test_overflow_ledger.py` names `lark-mildenhall` as listed after the ledger. A remake of
  both, with the Lark, is a separate decision.

**For a human:** the way into the water at Jubilee Fields, the bank, and any sign there.

## 4. Left out

| Place | Water | Why |
|---|---|---|
| Langport, Cocklemoor pontoons | River Parrett | Passes the evidence rule: [Somerset Council](https://www.somerset.gov.uk/roads-travel-and-parking/the-river-parrett-trail/) (last updated 9 May 2024): "There are modern pontoons for mooring to and swimming from". Not tidal (OS `inlandRiver` at Great Bow Bridge, NHLE 1277510). But 118 monitored overflows upstream (Wessex Water, from Yeovil, Ilchester and Martock), against 38 at French Weir, 12.2 miles away. It would not read lower when French Weir is raised. 13 new rain cells, 141 calls a day |
| Sandy Hole Pass | East Dart River | [Westcountry Rivers Trust](https://wrt.org.uk/project/dip-into-the-dart-1/) (a charity), a guest river story by Chris Popham, 2017: "A swim here requires a small commitment as it is over 2 miles over moorland from the road." No monitored overflow upstream, so no daily level. Shilley Pool already fills that role on Dartmoor. OS Open Names does not name the pools, so no open-data position. Available if Ethan wants a second no-level Dartmoor place (about 23 calls a day) |
| Hembury Woods | River Dart | [Devon County Council's Explore Devon](https://www.exploredevon.info/activities/wildlife/hembury-and-holne-woods/): "The River Dart flows through the landscape, providing a habitat for aquatic species and offering opportunities for wild swimming." The same river as Spitchwick, downstream, so it rises with it |
| Mill Marsh Park, Bovey Tracey | River Bovey | [Bovey Tracey Town Council](https://www.boveytracey.gov.uk/water-safety-improvements-planned-for-bovey-tracey-s-mill-marsh-park/Latest-News/Town-Council/): "the River Bovey where children and dogs can often be seen in the water." That is paddling, not swimming. 11 South West Water overflows upstream (position approximate) |
| The Hythe, Worlington | River Lark | [Worlington Parish Council](https://worlington-pc.gov.uk/local-information/the-hythe-community-wildlife-project): "many of the older members of the community learnt to swim there". Past tense only. About 1.5 miles downstream of Jubilee Fields on the same river (position approximate) |
| Shaugh Bridge, Cadover Bridge (Plym and Meavy) | | The National Trust's pages ([Shaugh Bridge](https://www.nationaltrust.org.uk/visit/devon/shaugh-bridge/things-to-do-at-shaugh-bridge), [Cadover Bridge](https://www.nationaltrust.org.uk/visit/devon/cadover-bridge/things-to-see-and-do-at-cadover-bridge)) mention walks and rivers, not swimming |
| Bellever | East Dart River | [Forestry England](https://www.forestryengland.uk/bellever-forest) mentions picnics on the bank, not swimming |

**Reported by the research passes and not reopened for this record** (none was a candidate to add):
- *Near Bath and Taunton:* official pages found name only places already listed (Barton Farm, Farleigh Hungerford, Tellisford, Henleaze). Chard Reservoir, Wych Lodge lake and the Grand Western Canal have owner or byelaw bans. The Wylye, the Brue at Bruton, the Culm, the Otter and the Exe had crowd-map or guidebook mentions only. Chew Valley Lake is barred by Bristol Water. Wessex Water's own wild swimming page is a water company's, not a public body's or a charity's.
- *Dartmoor and Cornwall:* paddling only at Plymbridge Woods (National Trust) and Cadsonbury on the Lynher (National Trust, Woodland Trust). Owner or operator bans reported at Meeth Quarry (Devon Wildlife Trust) and in South West Lakes Trust water. Goldiggins Quarry has press reports of no-swimming signs. Double Waters, Tavy Cleave, Delphi Bridge and the upper Tamar had crowd-map or guidebook mentions only.
- *East of England:* Unity Lake, Northstowe (built for surface water); Sibson Lake (paid sessions); the Nene at Oundle, Wansford and Elton (no official page). The Brecks partnership also ran swims on the River Thet at Thorpe Woodlands, 31 to 37 miles from the stranded places.
- *Yorkshire:* nothing within 20 miles of Wetherby. Roundhay Park's Waterloo Lake is under the Leeds byelaw below. RSPB St Aidan's said in 2021 that entering the water is not allowed. Nidd Gorge and Nidderdale pages name no swimming.

## 5. A side finding at a listed place: Wetherby Wilderness

Leeds City Council's [parks byelaws](https://www.leeds.gov.uk/parks-and-countryside/parks-byelaws), read 1 Dec 2026:
"No person shall without reasonable excuse bathe or swim in any waterway." Its definition: "“waterway” means any river,
lake, pool, or other body of water, and includes any fountain." The schedule of sites lists "Wetherby Wilderness 1000253
Local Green Space". The listed place `bw-uke4200-08904`, Wharfe at Wilderness Carpark, is an Environment Agency
designated bathing water. Not established: whether the river beside the Wilderness is inside the ground the byelaws
cover. A boundary map, or Leeds Parks, would settle it. Nothing on the site is changed here.

## 6. Windows, and when to merge

New overflows upstream add rows to the live logs from the day a place is listed. To keep active windows' populations as
they were, merge **on or after 7 December 2026**: after D4's extended window (target day 3 Dec,
`ENSEMBLE-RAIN-TEST-2026-11.md`) and A8's (target day 6 Dec, `COMPANY-CALIBRATION-TEST-2026-11.md`). For the 2027 primary
evaluation, `spots.csv` is a watched path (`evaluate_2027.py`, `WATCHED_PATHS`): a change is listed as a deviation. Its
eligible spots are the frozen list in `data/eval2027/spots.csv`, which this PR does not touch.

## 7. What would add more

- **The evidence bar finds few places outside the designated list.** Public bodies rarely name a river swim place unless
  it is a bathing water or they are warning people off. Event pages (a council-hosted partnership's swims) found the one
  place added here. A different kind of evidence, such as an owner's written permission, would need Ethan's rule change.
- **Within 40 miles,** PR #799's line already names a place. The Thet at Thorpe Woodlands is the next East candidate on
  the same kind of evidence, if a wider reach is wanted.
- **Searches not run** (allowance spent): Bodmin Moor parish councils, Exe tributaries, West Suffolk Council, East
  Riding of Yorkshire. "None found" there means not found before the allowance ran out.

## 8. For Ethan

1. Whether 29 November, the self-paced day, counts as the busiest recent day (section 1). If it does, do not merge.
2. If it does not, merge on or after 7 December.
3. Whether the byelaw at Wetherby Wilderness needs a look (section 5).
4. Whether the overflow ledger and its season figure are remade with the Lark, or stay as the 17 Nov account (section 3).
   Each later spot addition meets the same choice.
