# The SwimSignal intelligence API: design, licence audit and prototype, December 2026

Written 16 December 2026 against main `9375e20`. Workstream 4 of Ethan's brief of 16 December: design a versioned
API that makes SwimSignal's (and later Galileo's) forecasts usable by other applications, audit every source for
commercial reuse, and build a local prototype. Nothing here is deployed, published or offered. No organisation was
contacted and nothing was bought.

The prototype is in [`prototypes/intelligence-api-2026-12/`](../prototypes/intelligence-api-2026-12/README.md):
an OpenAPI 3.1 specification, 14 example answers, a local server, a developer documentation page, the licence
register as code, keys with rate limits, and 31 tests (`tests/test_intelligence_api.py`).

**Revised 16 December, after review.** The review asked for direct NOAA GFS as the £0 candidate for a paid route, a
rate-limited free research tier for permitted uses only, and a rights check across training, live inputs and
redistribution with unlicensed fields kept blocked. Changes: section 4a (rights across each model's life),
both profiles now withhold unlicensed parts, section 7a (the research tier, built in the prototype), and the GFS
benchmark in [GFS-RAIN-BENCHMARK-2026-12](GFS-RAIN-BENCHMARK-2026-12.md): on the live autumn (development, seen
data), the frozen spill model run on GFS rain was no worse than production as logged, Brier 0.0378 against 0.0397
at leads 1 to 4 (difference −0.0018, interval −0.0037 to −0.0004). Production is unchanged.

**Revised again 16 December (Ethan's section 7).** The 2025 backtest
([GFS-RAIN-BACKTEST-2025](GFS-RAIN-BACKTEST-2025.md), development, frozen model) found GFS no worse than the
production feed over a whole year at leads 1 to 4 (Brier 0.0451 against 0.0444, difference +0.0008, interval
−0.0001 to +0.0018, margin 0.0022), and a spill model refitted on GFS rain alone also no worse (0.0447, difference
+0.0003). So the spill model has a licence-clean £0 route; it matches production rather than beating it. The
prototype gained a past-accuracy route (`/v1/places/{id}/performance`) and a local playground
(`docs-site/playground.html`).

Marks: **[checked]** I read the publisher's own page on 16 Dec 2026. **[search]** taken from search results,
page not opened. **[repo]** taken from the cited repo record and not re-read. **[inferred]** my reasoning.

## 1. In short

- **The API can say only what the public page says.** It reads the files the site build already writes and the
  issued-forecast history. It computes nothing new, so it cannot drift from the public forecast. That keeps the rule
  in [MARKETS-2026-10](MARKETS-2026-10.md) section 2: one forecast for everyone.
- **Today a paid API could not serve the forecast itself.** Every pollution forecast uses rain fetched from
  Open-Meteo's free API, which allows non-commercial use only. The production forecast uses the UK ensemble and
  previous-runs APIs, which need Open-Meteo's Professional plan for commercial use **[checked]**. The open
  alternative is NOAA GFS, which Galileo already fetches at issue time, but the production models were not fitted
  on it.
- **Two other gaps are licences, not money.** Scottish Water's live statuses have an unnamed licence, and the RNLI
  lifeguard list cannot be sub-licensed. River levels, overflow statuses in England, samples, classifications and
  map layers could be passed on today with attribution.
- **The prototype enforces this in code.** Each part of each answer lists its sources. A `commercial` profile
  withholds any part with a source not open for commercial use and says why. The `research` profile serves
  non-commercial data too, but, like the paid profile, withholds any part whose source has no usable licence
  (Scottish Water live, RNLI) even where the public page shows it. So the audit is not a document that drifts from the product: it is the register the API runs on.
- **Recommended path, at £0 until a customer commits in writing:** keep it local now; then a free research tier
  with keys, terms and rate limits on a Cloudflare Worker's free plan (section 7a); then a commercial tier on the
  same Worker once the gates in section 8 are met. The £0 candidate for the paid rain route is NOAA GFS taken
  directly from its open bucket, benchmarked and refitted beside production without switching it.
- **Price hypotheses** (section 7): free non-commercial; about £49 a month for one organisation's places; about
  £199 a month for a portfolio with history and webhooks; annual licences for councils and research. Fixed costs
  before the first sale are roughly £100 to £135 a month. Three small customers cover them. These are not evidence:
  nobody has been asked.

## 2. What exists today

I read the repository before designing anything.

| What | Where | What it means for an API |
|---|---|---|
| The site build, scheduled every 30 minutes | `.github/workflows/site.yml`, `scripts/build_site.py` | Forecasts exist only as files the build writes: `data/spots.json`, `data/spot/<id>.json`, `data/upstream/<id>.json`. GitHub starts the runs when it can: a median of 2.9 h apart in September (README). An API cannot be fresher than this. |
| GitHub Pages hosting | README "Before taking money" | GitHub's terms bar running an online business on Pages. A paid API cannot be served from there. |
| A FastAPI server on Fly.io | README, "Hosting" | Ran forecasts at any point until its trial ended on 29 Sep 2026; removed 20 Oct. Nothing else used it. The prototype here does not revive it: it serves precomputed files. |
| Five Cloudflare Workers | `push/`, `reviews/`, `actions/`, `river-shadow/` (deployed), `ask/` (built, off) | Ethan's Cloudflare account already runs Workers on KV and D1. `ask/` already answers questions from the published data. A paid API would be one more Worker of the same kind. |
| The issued-forecast history | `src/dipcast/issue_history.py`, state release `issued-YYYY-MM.parquet` | One row per place per issue, as the page said it, never rewritten. 194 issues and 142 places in December so far. This is what `/forecasts/issued` serves. |
| The verification archive | `state/verification_archive.duckdb` ([VERIFICATION-ARCHIVE](VERIFICATION-ARCHIVE-2026-12.md)) | Scores and seals. A future `/verification` endpoint would read it. Not in v1. |
| Embed and reuse terms | Terms page, footer "free, non-commercial" | Today the site's own terms allow non-commercial reuse only. They change before any API is sold. |
| The plan for paid pilots | [MARKETS-2026-10](MARKETS-2026-10.md) 6a, [ORGANISER-PIVOT-2026-10](ORGANISER-PIVOT-2026-10.md) | Interviews come first; nothing costing money is bought before a customer commits in writing. Price hypotheses: £49 to £99 a month for a centre. This design keeps to that. |

One gap matters for a historical API: `issued_at` is when the build computed a forecast, not when the page went live.
The deploy comes later. A customer replaying "what did SwimSignal say at 07:00" needs the publication time.
`published_at` is in the schema and returns null until the archive records it (an open follow-up in the
verification notes).

## 3. Comparable services and how they charge

| Service | What it sells | Free use | Paid use | Mark |
|---|---|---|---|---|
| Open-Meteo | Weather forecasts from 30+ models | Non-commercial only; 10,000 calls a day, 300,000 a month | Standard 1M calls a month; Professional 5M, adds ensemble, historical and previous-runs APIs; Enterprise by contract. Fixed monthly prices, no per-call overage | [checked]; prices €29 and €99 a month as recorded on 29 Sep 2026 [repo]; the price table did not load as text on 16 Dec |
| Met Office Weather DataHub, site-specific | Point forecasts | 360 calls a day | £9 a month (900 a day) to £437 (72,000 a day); the probabilistic product £9 to £16,911 a month | [checked] |
| Stormglass | Marine weather, including water temperature | 10 calls a day, non-commercial | €19 (500 a day), €49 (5,000), €129 (25,000) a month, commercial | [checked] |
| OpenWeather One Call 3.0 | Weather | 1,000 calls a day | £0.0012 a call beyond that | [search] |
| Tomorrow.io | Weather and risk | 500 calls a day | By call volume and through sales; third-party figures disagree | [search] |
| Environment Agency flood-monitoring API | River levels, flood warnings | Free, OGL, no registration | None | [checked] |
| Fathom | Flood hazard maps and API | None | Annual licences, priced by quote | [search] |
| River Truth | River water-quality dashboards | None found | £15 to £49 a month for clubs and councils | [repo, checked 3 Oct 2026] |
| Surfers Against Sewage, Safer Seas & Rivers | Spill alerts in an app | Free app | No public API found | [search] |
| Swim Guide (Swim Drink Fish) | Beach water-quality status | Free app | No public API found; works on an open data standard | [search] |
| Apify actors wrapping EA data | EA bathing-water and quality data | Trial | Pay per result | [search] |

What this suggests [inferred]:

1. Weather APIs share one model: a free tier for non-commercial use, then fixed monthly tiers by call volume. Buyers
   understand it, and it maps onto SwimSignal's upstream terms, which are also free for non-commercial use.
2. Environmental risk data for organisations (Fathom) is sold as annual licences by quote. Councils and research
   buyers expect that, not card payments.
3. The raw public data is free (the EA's API, Open-Meteo's free tier, wrappers on Apify). An API selling the same
   readings would compete with free. SwimSignal's value is what no one else publishes: a pollution forecast at swim
   places, the overflow statuses matched to the river network upstream, the issued history and the provenance.
4. I found no UK sewage-pollution forecast API for sale. That rests on a few searches, so it is weak evidence.

## 4. Licence audit

The full register is [`swimsignal_api/sources.py`](../prototypes/intelligence-api-2026-12/swimsignal_api/sources.py),
33 sources, served at `/v1/sources` and drawn as a table on the documentation page. Each has one of five statuses:

| Status | Meaning | Sources |
|---|---|---|
| `open` | Commercial reuse allowed with attribution | EA flood-monitoring, EA bathing water, EA Water Quality Archive, EA EDM, OS Open Rivers and Open Names, HadUK-Grid, Storm Overflow Hub (nine English companies, CC BY 4.0), company event layers, Scottish Water event files, ERA5 and ERA5-Land (Copernicus licence **[checked]**), HydroLAKES, Cefas WaveNet, NRW, SEPA bathing list, SEPA levels, DAERA and NIEA, EPA Ireland, OPW, NOAA GFS (NODD **[checked]**), ECMWF open data (CC BY 4.0 **[checked]**), Sentinel-2 |
| `open_share_alike` | As open, but adapted material or a derived database keeps the licence | OpenStreetMap (ODbL), Met Office rain via Open-Meteo (CC BY-SA 4.0), Met Office radar |
| `access_terms` | The data is open but the free route forbids commercial use | Open-Meteo |
| `permission_needed` | No usable licence yet | Scottish Water live API, Thames Water alert history, RNLI lifeguards (not sub-licensable) |
| `not_redistributable` | Terms forbid it | Dŵr Cymru, NI Water, SEPA results and predictions, UKCEH NRFA downloads, the EA consents register |

What each blocker stops, and what clears it:

| Blocker | What a paid API loses | What clears it | Who |
|---|---|---|---|
| Open-Meteo free terms | Every pollution forecast, the E. coli probability, rain, weather, water temperature | (a) Open-Meteo Professional, or (b) refit the spill and E. coli models on an open rain route (NOAA GFS; ECMWF open data, CC BY 4.0, is a second) and pass a frozen-model backtest | (a) Ethan pays; (b) Claude, as research |
| Scottish Water's unnamed licence | Scottish live statuses and the Scotland trial forecasts | A written licence. Already first on Ethan's list of outside requests | Ethan |
| Met Office CC BY-SA | Nothing on the README's reading: forecasts computed from the rain are not Adapted Material. Raw rain figures stay CC BY-SA and are labelled | A solicitor confirms the reading, or the rain comes from a CC BY model | Ethan |
| OpenStreetMap ODbL | Nothing, if OSM places stay in their own layer and a bulk export of them is offered under the ODbL | Keep the separation `LICENSE-DATA.md` already keeps | Claude |
| RNLI not sub-licensable | Lifeguard units | Link to the RNLI's own open dataset instead of serving it | Claude |
| Companies' "unvalidated telemetry" caveat | Nothing, but customers must be told | Say it in the terms and the docs | Claude |

Which statuses each profile may serve (`sources.ALLOWED`):

| Profile | Serves | Withholds |
|---|---|---|
| `research` (free key, permitted uses only) | `open`, `open_share_alike`, `access_terms` | `permission_needed`, `not_redistributable` |
| `commercial` (paid plans) | `open`, `open_share_alike` | also `access_terms` |

The research profile may carry `access_terms` data because Open-Meteo's free plan allows non-commercial use and the
research terms (section 7a) allow only that. It may not carry data with no usable licence: the public page shows
Scottish Water's live statuses under its own terms, but an API hands the data to someone else to reuse.

### 4a. Rights across each model's life

A paid API sells model output, so the question is not only "may we pass this field on?" but also "were the model's
training data and live inputs obtained on terms that allow selling what it makes?". The register now records this
per model (`sources.MODELS`, served in `/v1/sources` as `models`). The data's own licence and the route used to
get it are separate: ERA5 is open under the Copernicus licence, but SwimSignal fetched it through Open-Meteo's
free, non-commercial API.

| Model | Training | Live inputs | Clear for sale? |
|---|---|---|---|
| Spill model | Labels (EA EDM, company layers): clear. Hourly rain: ERA5/ERA5-Land, open, but fetched via Open-Meteo's free archive API **[repo: docs/ERA5-LAND-BULK-RAIN-2026-11.md]**: not clear | Rain forecast and past 31 days from Open-Meteo free (UK ensemble, previous runs): not clear. Overflow status (Hub): clear | No, on both stages |
| Transport | OS Open Rivers, HydroLAKES: clear | The spill chances | Follows the spill model |
| E. coli probability | Labels (EA): clear. Rain: Open-Meteo's archived forecasts at lead 0, and ECMWF IFS soil moisture from the previous-runs API (`scripts/train_ecoli.py`): not clear | Open-Meteo free: not clear | No |
| Water temperature | HadUK-Grid calibration: clear | Open-Meteo air temperature: not clear | No |
| Scotland trial | Scottish Water event files: clear | Scottish Water live API, unnamed licence: not clear | No |

Tested 16 Dec for the spill model: a refit on GFS short-range rain from NOAA's bucket, run on GFS forecasts, was
no worse than production on 2025 ([GFS-RAIN-BACKTEST-2025](GFS-RAIN-BACKTEST-2025.md)). That makes the spill model
and transport clearable at £0 once production moves to it, which is Ethan's decision. The E. coli and water
temperature models still need the same work.

What clears them, at £0: re-fetch the training rain from the open sources themselves (ERA5 from Copernicus, or
archived GFS from NOAA's bucket, which Galileo already holds for 914 dates), refit, and take live rain from GFS
directly. Until then no model output is clear for sale, whatever the field-level gate says, because the gate looks
at live inputs only. The commercial profile already withholds every forecast for that reason, so nothing leaks
today, but the gate alone would not catch a model trained on non-commercial data and run on open live inputs: the
`models` table is the check for that case [inferred].

Three readings to put to a solicitor before any sale (not legal advice):

1. Whether a model trained on data obtained under non-commercial access terms (Open-Meteo's free archive) can
   produce output that is sold, when the underlying data's own licence (CC BY 4.0, Copernicus) allows it. The
   cautious reading, used here, is no: refit on data obtained from the open source itself [inferred].
2. Whether serving one OpenStreetMap place's name and position in a response is a "produced work" (credit only) and
   a bulk layer a "derived database" (share-alike), as section 4 assumes.
3. Whether the Met Office share-alike reading in the README holds for a paid data product.

## 5. API design

The full description is [`openapi.json`](../prototypes/intelligence-api-2026-12/openapi.json). Thirteen routes:

| Route | What it answers | Capability |
|---|---|---|
| `GET /v1/places` | Search by name, river, town (OS Open Names), `near=lat,lon`, `radius_km`, `bbox`, `kind`, `nation`; cursor pages | current |
| `GET /v1/places/{id}` | Where a place is and what the API can say about it | current |
| `GET /v1/places/{id}/conditions` | Pollution exposure now, upstream overflows, river level, water temperature estimate, weather, samples, flood alerts, each with its freshness | current |
| `GET /v1/places/{id}/forecast` | Up to five days: level, score, exposure index, rain-ensemble spread, expected spilling overflows, the E. coli exceedance probability (experimental) | current |
| `GET /v1/places/{id}/forecasts/issued` | Forecasts as each issue said them, oldest first, `from`/`to` | current; `published_at` planned |
| `GET /v1/places/{id}/river-level` | Level, typical range, position in it, 6-hour trend, gauge, staleness | current |
| `GET /v1/places/{id}/overflows` | Each upstream overflow: status, feed age, distance, travel time, latest event, spill chance by day | current |
| `GET /v1/point` | The nearest places to a coordinate; a forecast at any point is planned | planned |
| `GET /v1/layers/places.geojson` | Places with their level for a day | current |
| `GET /v1/layers/overflows.geojson` | Overflows and their status | current |
| `GET /v1/coverage` | Counts by nation and kind; every capability as current, trial, experimental, planned or research | current |
| `GET /v1/sources` | The licence register | current |
| `GET /v1/status` | Build time and the state of each operator's feed | current |

Design choices, each with its reason:

- **Provenance on every part.** A customer must credit the sources; CC BY 4.0 and the OGL require it. `meta.attribution`
  gives each credit line, with the companies named, and `meta.modified` says SwimSignal changed the data, which
  CC BY 4.0 asks.
- **Profiles withhold, never remove silently.** A withheld part returns `{"withheld": true, "blockers": [...]}` in
  place, and `meta.withheld` lists the paths, so a client can tell "not allowed" from "no data".
- **Freshness per part.** Each live part carries `as_of`, `age_hours` and `stale` against a stated line (pollution
  8 h, as the site's stale banner; gauges 24 h, as the redesign; feeds 6 h). The prototype measures ages from the
  snapshot's own time unless run with `--clock wall`.
- **The pollution figure is named for what it is.** `exposure_index` (0 to 1) and `score` (0 to 100), with `meaning`
  saying it is not a probability. The level cuts are the page's (15, 40, 70), and a test checks every score and
  level against the page's own.
- **Uncertainty is labelled honestly.** The only spread the product has is the rain ensemble's three members. It is
  served as `rain_ensemble_range` with `kind: "ensemble_spread"`, and the docs say it is not a calibrated interval and
  need not contain the headline figure. In the fixture it does not on 7 Nov at the Swale (index 0.226, range 0.040
  to 0.078), because the headline uses a different rain input. Calibrated intervals are `planned`.
- **The overflow rule carries over.** Never an unqualified "no spills": each answer gives monitors upstream, how many
  discharge, how many feeds are down, stale or missing, and each overflow's feed age.
- **No forecast is not a low forecast.** A place with no monitored overflow upstream returns level `unknown`, score
  null and a note, never `low`.
- **Versioning.** The major version is in the path. Fields may be added within v1; none removed or changed in
  meaning. `model_version` names the models behind each forecast, so a model change is visible without an API change.
- **Errors** are RFC 9457 problem details. The API is read-only.
- **Keys** (`X-API-Key`) set the profile and the plan's rate limits (section 7a). Data routes need one; `/v1/status`,
  `/v1/coverage` and `/v1/sources` answer without, at a lower rate, so anyone can read the coverage and licences
  before asking for a key.

## 6. Current, trial, experimental, planned, research

From `adapter.CAPABILITIES`, served at `/v1/coverage`:

| Capability | Status | Note |
|---|---|---|
| Sewage spill exposure forecast, 5 days, England | current | Nine companies with live feeds |
| Sewage spill exposure forecast, Scotland | trial | 20 places until Gate B; licence needed for paid use |
| Live overflow status upstream | current | England and Scotland |
| River level and trend | current | England |
| Rain-ensemble spread | current | Not calibrated |
| E. coli over 900 cfu/100 ml | experimental | The snapshot's live check: AUC 0.51 on 39 samples, no skill |
| Issued-forecast history | current | From October 2026; publication time not yet recorded |
| Water temperature estimate | current | From air temperature |
| Calibrated E. coli intervals | research | Galileo PR 5: 83% coverage at 80% with system-held-out conformal |
| Issue-time multi-model rain | research | Galileo: GFS at issue time, C3 0.403 against 0.330, development rows |
| State at ungauged places | research | Galileo spatiotemporal workstream |
| Forecast at any coordinate | planned | Click-anywhere data exists in the static site |
| 15-minute or hourly updates | planned | Depends on the forecast-engine workstream |
| Wales, NI, Ireland pollution forecasts | planned | No overflow data with a usable licence |
| Webhooks and portfolio alerts | planned | |

Galileo's results enter the API only after they enter the public product under its evidence bar (AGENTS.md). The
API never serves a research model that swimmers are not told.

## 7. Pricing strategy (hypotheses)

| Tier | For | Includes | Price to test |
|---|---|---|---|
| Research | Researchers, campaigners, hobby apps | Free key, research profile, 60 calls a minute and 1,000 a day, permitted uses only (section 7a) | Free |
| Organisation | An activity centre, club or event | Commercial profile, up to 25 places, 50,000 calls a month, issued history 90 days | £49 a month |
| Portfolio | Operators of many sites, outdoor platforms | Commercial profile, all places, 1M calls a month, full history, layers, webhooks (planned) | £199 a month |
| Licence | Councils, agencies, universities | Annual data licence, bulk export, named support | By quote, as Fathom sells |

Why these numbers: the organisation tier sits at the bottom of the £49 to £99 pilot hypothesis
([MARKETS-2026-10](MARKETS-2026-10.md) 6a) and inside the range of Stormglass (€19 to €129) and the Met Office's lower
tiers (£9 to £146). River Truth sells dashboards at £15 to £49. None of this is evidence of willingness to pay.

Fixed costs before the first commercial call, from figures already in the repo:

| Item | Monthly | Source |
|---|---|---|
| Open-Meteo Professional (or zero, if the models move to an open rain route) | about £85 (€99) | [repo, 29 Sep 2026] |
| Insurance, public liability and professional indemnity | £8 to £42 (£100 to £500 a year) | [repo] |
| ICO data protection fee | £4 (£52 a year) | [repo] |
| Cloudflare Workers | £0 within 100,000 requests a day; then $5 a month plus $0.30 per million over 10 million | [checked] |
| Total | about £100 to £135 | arithmetic on the rows above |

So three organisation customers, or one portfolio customer, cover the running costs. A company, a solicitor's
review of the terms and the check of Ethan's employment contract are one-off steps with costs I cannot estimate.

### 7a. The free research tier (built in the prototype, not offered)

Why a key for a free tier: the key is where the user agrees to the permitted uses, and it is what the rate limit
counts. Without one, a free tier is a public bulk feed, and Open-Meteo's free terms allow non-commercial use only.

- **Eligibility follows the use, not the user** (Ethan, 16 Dec). A charity, newsroom or free service qualifies
  only for a use that is itself non-commercial: no subscription, advertising, paid product or promotion, and not a
  commercial entity's undisclosed research. These are Open-Meteo's own examples of commercial use, and it defines
  non-commercial by Creative Commons' interpretation **[checked: open-meteo.com/en/terms, 16 Dec]**. Voluntary
  donations are allowed there.
- **Permitted:** public research at public institutions; teaching; journalism with no paywall or advertising on
  the piece; free charity, club and community information; personal apps. **Not permitted:** anything with
  subscriptions or ads; commercial products, consultancy or promotion; resale or bulk redistribution;
  safety-critical decisions; implying endorsement; removing the attribution or disclaimer.
- **Source conditions** are drawn from the register, so they cannot drift: Open-Meteo (non-commercial only), Met
  Office rain and radar (CC BY-SA: adapted material keeps the licence), OpenStreetMap (ODbL: a derived database
  keeps the licence). Served in `/v1/sources` as `research_terms.source_conditions`. The whole draft needs the
  solicitor's reading (README "Before taking money") before anyone is offered it.
- **Limits:** 60 requests a minute and 1,000 a UTC day per key. Keyless service routes: 10 a minute, 200 a day per
  client address. Fixed windows, so a Worker can keep them in KV or D1 counters. A 1,000-a-day key costs at most
  1,000 Worker requests against the free plan's shared 100,000 a day **[checked: limits]**, so about 50 active
  research keys would fit beside the existing Workers [inferred: assumes the existing Workers use under half].
- **Answers:** `RateLimit-Policy` and `RateLimit` header fields as the IETF httpapi editor's draft defines them
  (read on GitHub 16 Dec; a draft, so the syntax may change); 429 with `Retry-After` and the registered
  `quota-exceeded` problem type naming the window; 401 for a missing or unknown key.
- **Keys are stored hashed** (SHA-256). The two demo keys are made up and printed in the prototype README.
- **Not built:** key issue and revocation, a sign-up form, abuse checks, logging. A sign-up form collects personal
  data, which brings in the ICO fee and a privacy notice first.

## 8. Architecture

The forecast changes only when the build runs, so the API is a read-only view of precomputed files. That makes it
cheap: no database or model runs per request.

**Stage 0, now (£0).** The prototype runs on a developer's machine over the committed fixture or a downloaded build.
Nothing is hosted.

**Stage 1, free research tier (£0) [Ethan's decision].** The build writes the v1 answers as static files
(`/api/v1/places/thames-henley/forecast.json`), using this adapter, under the research profile only. A Worker on the
free plan checks the key and the limits (section 7a) and serves the files. Static files alone could not hold keys or
limits, which the review asked for, so this replaces the keyless static tier in the first version of this doc.

**Stage 2, commercial tier (gated).** A Worker `swimsignal-api`, built like `ask/`, in front of the static files:
it checks a key held in KV, applies the profile and a rate limit, and serves the commercial profile. Requests to
static assets are free on Cloudflare; Worker invocations count against the account's free 100,000 a day, which
`push/` (every 2 minutes) and the other Workers already share **[checked: limits]**. Gates, all of which come before
it is built:

1. A customer commits in writing to a named price and scope (ORGANISER-PIVOT, revised 24 Oct).
2. The site moves off GitHub Pages ([HOSTING-MOVE-2026-10](HOSTING-MOVE-2026-10.md)).
3. The rain route allows commercial use (section 4).
4. The README's "Before taking money" list: company, insurance, solicitor-read terms, ICO fee.

**Stage 3, the Galileo engine.** When the live forecast engine (workstream 3) issues forecasts more often, it writes
the same files with the same schema and a new `model_version`. The API needs no change to serve them, which is why
the schema names its uncertainty kind and capability status rather than assuming one model.

## 9. Risks

- **Liability.** A business customer may treat the forecast as a safety decision. Every response carries the
  disclaimer; the terms must say it is a planning aid with its live skill figures, as MARKETS section 2 does.
- **Independence.** No money from a water company may buy anything that changes a forecast or coverage (MARKETS
  section 2). A water company buying API access would need the same rule in writing.
- **Revocable upstream terms.** CARTO, the RNLI and OSM tile servers can withdraw access. The API serves no map tiles,
  and the register records which licences are revocable.
- **Weak parts sold as strong.** The E. coli probability shows no live skill in the snapshot. It is served as
  `experimental`, and a customer contract should exclude it until it passes.
- **Stale data.** The build runs a median of 2.9 h apart, not every 30 minutes. The freshness block states each
  part's age; a customer must not be promised a cadence the build does not keep.

## 10. What only Ethan can do

None of these is needed for the prototype. Each is needed before stage 1 or 2.

1. Decide whether a free research tier (stage 1) should exist at all, and when; and whether the draft permitted
   uses (section 7a) are the right ones.
2. Ask Scottish Water for a written licence (already on his list).
3. Choose the rain route for a paid product: Open-Meteo Professional, or NOAA GFS direct. The GFS benchmark and
   refit were no worse than production on the live autumn and on 2025
   ([GFS-RAIN-BENCHMARK-2026-12](GFS-RAIN-BENCHMARK-2026-12.md), [GFS-RAIN-BACKTEST-2025](GFS-RAIN-BACKTEST-2025.md));
   a shadow log comes next, and switching production is a separate decision.
4. The steps in README "Before taking money", led by the employment contract check.

## 11. How to run and test

```
cd prototypes/intelligence-api-2026-12
python3 -m swimsignal_api.server          # http://127.0.0.1:8813/docs/ and /docs/playground.html
python3 make_examples.py                  # rewrite openapi.json and examples/ after a change
PYTHONPATH=scripts .venv/bin/python -m pytest tests/test_intelligence_api.py   # from the repo root
```

The server binds only to a loopback address and refuses any other. It reads files and writes none.
`--history` takes a folder of the state release's `issued-YYYY-MM.parquet` files to serve the full history.
