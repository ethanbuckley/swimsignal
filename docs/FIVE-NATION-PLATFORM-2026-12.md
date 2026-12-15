# Five-nation data platform: the architecture

15 December 2026. Workstream 5 of Ethan's UK and Ireland expansion brief. Code: `src/dipcast/fivenation/`. Tests:
`tests/test_fivenation_*.py` (240 tests, all pass). Nothing in the build, the site or any evaluation calls this code
yet. It changes no issued forecast, no frozen window and nothing a swimmer is told.

## 1. Summary

1. **One row shape for every nation** (`schema.py`). Each reading is an `Observation`: one variable, at one site, at
   one UTC time, from one source, in one canonical unit. Samples must state their purpose (routine, reactive,
   investigative or unknown), and lab-limit counts keep their "<" or ">".
2. **One adapter per source** (`adapters.py`). An adapter fetches, converts to rows and reports its health. It never
   decides risk and never fills a gap. `REGISTRY` lists 24 planned adapters across the five nations, each tied to its
   row in `data/research/source_inventory.v1.json`.
3. **Every forecast carries a metadata record** (`metadata.py`): geography, bathing season, how far ahead it has been
   tested in that nation, licensing, input freshness and what is missing. The record decides whether a forecast is
   public, shadow-only or withheld.
4. **Missing sewage data never lowers a risk rating** (`safety.py`). An unread overflow is never counted as quiet,
   and the issued level can never be lower than if that overflow had been reported quiet. A property test checks
   this on 200 random cases.
5. **Held-out river systems stay out of Galileo pretraining** (`leakage.py`). Sites get a connected river system id,
   joined across network gaps, estuaries and borders. A pretraining run is checked against a hashed holdout
   manifest, and it fails on any overlap.
6. **Cost: nothing.** Every source in the plan is free. The code runs in the existing build and the cloud CPU or
   Mac already used for research.

The ranked national rollout plan (section 7) uses all four nation audits.

## 2. The shared schema

| Object | Holds | Checks that refuse a bad row |
|---|---|---|
| `Site` | `site_id` (prefixed by its source), nation, kind, position, catchment, connected river system | Position inside the UK and Ireland; id carries its source |
| `Observation` | variable, value or text, canonical unit, UTC time, period, forecast issue time, qualifier, sample purpose, method, detection limit | Canonical unit; UTC only; no row without a value; samples need a purpose; overflow status is 1 or 0; rain forecasts need an issue time |
| `Licence` | five permissions: display, publish a derived forecast, keep history, train models, commercial use; plus conditions such as share-alike | "Unknown" counts as "no" for every decision |
| `SourceDescriptor` | publisher, variables, licence, maximum age before stale, inventory id | Source id cannot contain ":" |

Three choices in the schema answer problems already met in this repository.

- **Sample purpose is a required field.** The Welsh audit (PR #1010) found 58% of usable river samples were reactive,
  taken after a failure. Mixing them with routine samples overstates ordinary risk. The schema keeps reactive
  samples, because they are useful for studying how pollution events develop and clear, but marks them. The default
  for typical values and model training is routine samples only. Any use of reactive samples must say so.
- **A missing value is a missing row.** There is no way to write "overflow status: unknown" as a 0.
- **E. coli, intestinal enterococci and faecal coliforms are separate variables.** They are different tests and are
  not converted into each other.

## 3. Provider adapters

Each adapter implements `fetch(since)`, `normalise(raw)` and `health()` (`ProviderAdapter`). The nation-specific code
that exists today (`ingest/live.py`, `ingest/scottish_water.py`, `wales.py`, `ireland.py`, `northern_ireland.py` and
others) becomes the body of these adapters. Wrapping it is a later PR per source.

Each registry row has a role: **public** (feeds what a swimmer sees), **shadow** (logged, not shown), **research**
(model development only) or **blocked** (waiting on terms or access, with the blocker named).

| Nation | Public | Shadow or research | Blocked, and what unblocks it |
|---|---|---|---|
| England | live overflow feeds, inland bathing samples, flow gauges, radar rain | EDM event history, company event layers | none |
| Wales | NRW bathing waters | NRW river archive (research), Hafren Dyfrdwy 2025 events | Dŵr Cymru live layer and history: written permission. NRW river levels: a free API key |
| Scotland | SEPA river levels | Scottish Water live API (shadow), Scottish Water event history 2021-25 | Scottish Water live API licence name; SEPA bathing results and predictions: SEPA's permission |
| Northern Ireland | DAERA bathing waters | NIEA confirmed algae blooms (shadow until in the inventory) | NI Water overflow data: written approval, and only about 20% of overflows are monitored. DAERA's daily beach predictions: no licence stated |
| Ireland | EPA bathing waters | GloFAS modelled flow (research) | OPW levels beyond stations 00001 to 41000; Uisce Éireann overflows are not published |

The tests check that every inventory id exists, that no public row uses a source the inventory holds back, and that
every blocked row names its blocker. Today only England has a live overflow feed cleared for public use
(`public_sewage_feed`). So in every other nation, every river forecast falls under the sewage floor in section 5.

## 4. Per-forecast metadata

`ForecastMetadata.to_dict()` is plain JSON, meant to sit beside each forecast in the log and on the page's data.

| Part | What it says | Source of truth |
|---|---|---|
| Geography | nation, site, catchment, connected river system, share of the upstream river in each nation | `Site`, `network/nations.py` |
| Season | in or out of the official bathing season, with its dates | `SEASONS`, below |
| Horizon | for this product, nation and lead: held out, live monitored, transferred or not validated | `EVIDENCE` |
| Licensing | whether every input allows a public derived forecast; conditions; credits | each input's `Licence` |
| Freshness | each input fresh, stale or missing, with its age in hours | each input's `max_age` |
| Missing data | each missing input and what the platform does about it | `MISSING_POLICY` |

**Seasons** (checked 15 December 2026):

| Nation | Season | Source |
|---|---|---|
| England, Wales | 15 May to 30 September | Bathing Water Regulations 2013 |
| Scotland | 1 June to 15 September (set per water; sampling from 15 May) | [SEPA bathing waters FAQ](https://bathingwaters.sepa.org.uk/faqs/) |
| Northern Ireland | 1 June to 15 September (sampling from mid-May) | [DAERA bathing water FAQs](https://www.daera-ni.gov.uk/articles/bathing-water-faqs) |
| Ireland | 1 June to 15 September by default; councils may extend a water's season, even to the whole year | [S.I. 322/2024 advice note](https://www.beaches.ie/wp-content/uploads/2025/07/Advice-note-For-Local-Authorities-on-defining-Bathing-Season-length_July_-2025.pdf) |

Ireland's per-water extensions are why `season_for` accepts an override.

**Horizon evidence does not cross a border.** The English spill model passed a held-out test at lead 0 (United
Utilities, 2025) and is scored live at leads 1 to 4. Scotland's Stage A hindcast passed at leads 0 to 3. Everywhere
else the status is "transferred" (tested in another nation only) or "not validated". This follows the Scotland
plan's rule that a hindcast pass alone does not release a forecast.

**The decision** (`metadata.RULES`):

1. **Withheld** when a required input (the rain forecast) is missing or stale.
2. **Shadow** when any input's terms do not allow a public derived forecast. Unknown terms count as no.
3. **Shadow** when the lead is transferred or not validated in that nation.
4. **Shadow** for a river product at a site with no river system assigned.
5. **Public** otherwise. Missing sewage data never withholds a forecast and never lowers its level.

## 5. Missing sewage data never lowers a risk rating

**The failure it prevents.** A forecast adds up risk from the overflows upstream. If an overflow has no reading, the
easy code path counts it as "not discharging". The place then reads safer because we know less. Outside England,
this is the usual case rather than a rare one.

**What England's code already does.** The rain-driven spill model runs for every listed overflow, whether or not its
company has a live feed. The page says "Live sewage spill status not known" where it applies (`site/preview/model.js`).
`live_counts` treats an old "not discharging" reading as unknown rather than quiet. But `live_now_risk` adds nothing
for an overflow it cannot see. And where overflows are not listed at all (Wales today), the trace finds none and the
page relies on a note (`network/nations.py`). The platform turns these per-case handlings into one rule with a test.

**The rule** (`safety.floored_level`):

1. **Unknown is not quiet.** An overflow with no current reading gets its rain-driven spill chance, not a zero.
   Its state is named: stale, offline, no feed, not licensed or out of coverage.
2. **The floor.** The issued level is the highest of four levels:
   - the level computed with estimates for unread overflows;
   - the level if every unread overflow were reported quiet, so an estimate can only add risk;
   - a sewage-blind reference level (rain, flow, season, samples), where one exists;
   - the last level issued from complete sewage data for that place and day, while the data stays missing.
3. **Unlisted overflows.** Where part of the upstream river lies in an area with no usable overflow list, that share
   (`uncovered_share`) makes coverage incomplete. The floor and page flag then apply even though no single overflow
   is listed as missing.
4. **The page flag.** "Low" with poor coverage (under 80% of upstream overflow weight read live, or 20% or more of
   the river uncovered) is issued as "low, sewage data incomplete", never as plain "low".

**What it does not do.** It does not invent risk. With nothing upstream and nothing missing, the level is the model's.

**The test.** For 200 random sets of overflows, marking readings missing never gives a lower level than reporting
them quiet (`test_property_missing_never_lower_than_reported_quiet`). A separate test feeds a deliberately broken
model that lowers risk when given an estimate, and checks the floor catches it.

## 6. Keeping connected catchments out of Galileo pretraining

**The leak.** Galileo pre-trains an encoder without labels. SwimSignal then fine-tunes it on E. coli and claims skill
at unseen river systems. If pretraining saw flow, level or spill data from a held-out system, or from a river
connected to it, the claim "unseen" is false. Nested gauges are the obvious case. Rivers also connect through
network gaps, shared estuaries, canals and borders.

**Where this starts from.** Galileo holdout v2 (ProjectGalileo, `docs/GALILEO-HOLDOUT-V2.md`, 15 December 2026) does
this for England's samples. It joins outlets by break, mouth, snap and unplaced rules, and drops 98 CAMELS-GB gauges
in holdout systems from pretraining, by Ethan's decision. This plan extends the same rules to five nations.

**The rules** (`leakage.py`):

1. **Every site in every nation gets a connected river system id before any split.** Base system is the outlet on
   the river network. Outlets are joined where water may cross (`RiverSystems.join`), and every join keeps its
   reason so it can be checked by hand.
2. **Splits deal whole connected systems**, never single sites or gauges.
3. **For any unseen-place claim, pretraining uses no row of any kind from a held-out system, at any date.** That
   covers flow, level, spills and samples. Gridded inputs that exist for any place at forecast time (rain,
   temperature, soil moisture) are allowed, because a new place would have them too.
4. **A site with no system id is excluded** from both pretraining and evaluation. It is not known to be outside the
   holdout.
5. **The holdout is a manifest with a SHA-256** over its sorted system ids. `check_pretraining` fails on any overlap
   or unassigned site, and returns a record to save beside the encoder.

**What five nations add to holdout v2:**

| Issue | Where | Plan |
|---|---|---|
| Rivers that cross England and Wales | Wye, Dee, Severn | One network (OS Open Rivers covers Great Britain), so outlets already join. Add the Severn estuary mouth joins explicitly and check them by hand |
| Rivers that cross England and Scotland | Tweed, Border Esk, Solway rivers | Same network; Solway outlets join by the mouth rule |
| Rivers that cross Northern Ireland and Ireland | Foyle, Erne, Blackwater (Lough Neagh), Newry, Fane | Use one all-island network (the EPA and DAERA river networks, `ireland-river-networks` in the inventory, CC BY 4.0 and OGL). Add `border` joins where the two networks meet |
| Lakes that link systems | Lough Neagh, Lough Erne | Treat a lake with several inflowing systems as one system with all of them |
| Gauges outside CAMELS-GB | NRFA stations in Northern Ireland, OPW and EPA gauges in Ireland | Same check: snap each gauge to the network, give it a system id, and exclude it if its system is held out |

**A check this cannot make.** Neighbouring systems share weather. A held-out system's storms are also seen in its
neighbours' data. That is not a leak of the held-out river's own behaviour, but it may flatter the scores. Report a
sensitivity result that also drops systems within one hydrometric area of a held-out system. Do not make it a rule
until that result shows it matters.

**Steps, in order:**

1. Build the all-island network join table (`border` joins), and check every join by hand. Research compute only.
2. Assign system ids to every Scottish, Welsh, Northern Irish and Irish sample point and gauge.
3. Write `galileo-five-nation-v1`, the manifest, by the holdout v2 method with a new salt, before any score is read.
4. Call `check_pretraining` at the start of every Galileo pretraining run meant for an E. coli claim. Save the
   returned record with the encoder.

## 7. Ranked national rollout plan

Written 15 December 2026 from the four nation audits: Wales (PR #1010), Ireland (PR #1014), Northern Ireland
(PR #1016) and Scotland (PR #1017). England is the existing base and had no separate audit. Figures below are the
audits' own; this document did not recount them.

**How products are ranked.** Each product is ranked by four questions, in this order:

1. Can a public forecast be made from data whose terms allow it?
2. Has it passed, or can it soon face, a held-out test in that nation?
3. Are there open routine samples to check it against?
4. Can it run free on the existing build?

A product that fails question 1 can still run in shadow, under the sewage floor, while its terms are sorted out.

| Rank | Nation and product | Evidence | Next step | Who |
|---|---|---|---|---|
| 1 | Scotland, river spill forecast | 1,485 forecastable Scottish Water overflows in 145 river systems; event history 2021-25 under OGL v3; Stage A hindcast passed at leads 0 to 3; 349 SEPA level gauges in 82 systems. Only 147 overflows have 3 or more years of records, so the per-overflow history feature is thin for most | Switch the built 20-spot trial on in shadow (Stage B). Freeze the model before Scottish Water publishes 2026 records for all overflows (planned March 2027), and score it on them as a frozen-model backtest | Claude (shadow, freeze); Ethan (written confirmation of the live API's licence before anything goes public) |
| 2 | Scotland, "nearby overflows" line at coastal bathing waters | 80 of 87 coastal bathing waters have a monitored overflow within 5 km. Can be built from the OGL event history, without the live feed | Build the line from the event history: count, distance and past spill record, labelled as history, not today | Claude |
| 3 | Ireland, coastal pages | All 243 EPA bathing waters already have cards; the coastal rain line passed an unseen test in November; samples CC BY 4.0 | Season metadata with per-water extensions; extend the daily sea temperature job west of 6.5°W (it now misses most of Ireland). Sea temperature is validated in England only, so it shows as transferred | Claude |
| 4 | Northern Ireland, beach comparison and algae | 5,072 beach samples 2017-26 (May to September only); NIEA confirmed algae blooms under OGL, 768 points since 2024, 218 at Lough Neagh; DAERA issues its own daily predictions at 6 beaches | Add the algae layer to the inventory, then show it. Log DAERA's 2027 daily predictions against ours, once DAERA confirms terms (none stated) | Claude (algae); Ethan (DAERA terms) |
| 5 | Wales, coastal pages | 114 Welsh bathing waters already listed; NRW bathing data under OGL | Season metadata and the same coastal lines as England | Claude |
| 6 | Wales, river forecast | Dŵr Cymru, which covers most of Wales, allows personal use only; Hafren Dyfrdwy is CC BY 4.0 for 2025 only. 15 usable independent test rivers, only 3 with 15 or more samples since 2023, 58% reactive. Wales alone could detect a gain of about 0.10, or 0.05 pooled with England | Shadow only, under the sewage floor. Request unpublished river samples from NRW and permission from Dŵr Cymru | Ethan (both requests) |
| 7 | Northern Ireland and Ireland, river forecast | No open overflow data: Uisce Éireann publishes none, and NI Water needs written approval and monitors about 20% of overflows. No official river E. coli testing in Northern Ireland; no open river E. coli source in Ireland, where 10 lake points fall in about 4 river systems | Research only, with GloFAS flow. Email OPW for automated river-level use | Ethan (OPW, NI Water) |

**What the ranking shows.** Rivers are the hard part everywhere outside England and Scotland. The limit is
licensed sewage data and routine river samples, not models or compute. Coastal and bathing-water products can grow in
all four nations now, because the bathing samples are open. Every river product outside Scotland waits on a request
only Ethan can make.

**Requests for Ethan, in order of what they unlock:**

1. Scottish Water: name the live API's licence in writing (unlocks rank 1 going public).
2. Dŵr Cymru: permission for the historical and live overflow data (unlocks rank 6).
3. NRW: unpublished river E. coli samples, with sampling purposes (adds Welsh test rivers).
4. DAERA: terms for logging its daily predictions (rank 4).
5. OPW: email before automated river-level use; NI Water: written approval (rank 7).

## 8. What this PR does not do

- It does not wire any adapter into the build, change any forecast or add a page.
- It does not contact any provider. Every "blocked" row needs Ethan's action, named in the registry.
- It does not build the all-island network or assign system ids. Those are steps 1 and 2 of section 6.
- It does not change Galileo. Galileo's pretraining scripts would call `check_pretraining` in a later PR there.
