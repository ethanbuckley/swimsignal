# SwimSignal Intelligence API: local prototype

A design prototype of a versioned API over SwimSignal's published forecasts. The design, the comparison with other
services, the licence audit, the architecture and the pricing hypotheses are in
[docs/INTELLIGENCE-API-2026-12.md](../../docs/INTELLIGENCE-API-2026-12.md).

**Not a service.** It binds to 127.0.0.1 only and refuses any other address. It reads files and writes none, opens
no network connection, and imports nothing from the site build. Nothing here is deployed or offered.

## Run it

```
cd prototypes/intelligence-api-2026-12
python3 -m swimsignal_api.server
```

Then open <http://127.0.0.1:8813/docs/> for the developer documentation, <http://127.0.0.1:8813/docs/playground.html> for the playground, or ask it directly:

```
R="X-API-Key: ss_demo_research_0001"        # free research plan: 60 a minute, 1,000 a day
C="X-API-Key: ss_demo_organisation_0001"    # paid organisation plan, commercial profile
curl -s -H "$R" "http://127.0.0.1:8813/v1/places?q=Marlow"
curl -s -H "$R" http://127.0.0.1:8813/v1/places/bw-uke2204-08905/conditions
curl -s -H "$R" http://127.0.0.1:8813/v1/places/thames-henley/forecast
curl -s -H "$C" http://127.0.0.1:8813/v1/places/thames-henley/forecast
curl -s -H "$R" "http://127.0.0.1:8813/v1/places/thames-henley/forecasts/issued?limit=3"
curl -s http://127.0.0.1:8813/v1/sources       # service routes need no key (10 a minute, 200 a day)
```

These two keys are made up for this prototype and are printed here on purpose. The key file holds only their
SHA-256 hashes, as a real key store would. They open nothing anywhere else.

Every answer carries `RateLimit-Policy` and `RateLimit` header fields (IETF httpapi editor's draft). Over a quota,
the API answers 429 with `Retry-After` and a `quota-exceeded` problem naming the window. A data route without a key
answers 401.

It needs only Python 3.12's standard library. The optional `--history` folder of `issued-YYYY-MM.parquet` files
needs pandas and pyarrow (the repo's `.venv` has both).

| Option | Default | What it does |
|---|---|---|
| `--data` | `tests/fixtures/smoke/data` | A site build's `data/` folder |
| `--history` | `fixtures/issued-sample.jsonl` | Issued-forecast history: a `.jsonl` file, or a folder of the state release's `issued-YYYY-MM.parquet` |
| `--clock` | `snapshot` | Measure ages from the data's own `generated_at` (`snapshot`) or from now (`wall`) |
| `--port` | 8813 | |

## What is here

| Path | What it is |
|---|---|
| `openapi.json` | The OpenAPI 3.1 description, written by `make_examples.py` from `swimsignal_api/spec.py` |
| `examples/` | Real answers of the prototype over the committed fixture, one per route, plus one under the commercial profile |
| `docs-site/` | The developer documentation page; it draws the reference from `openapi.json` and the examples, with no outside library |
| `docs-site/playground.html` | The playground: pick a place and a key, see the forecast with its rain-ensemble spread, conditions now, past accuracy and issued history, and copy each request as curl, JavaScript or Python |
| `fixtures/accuracy.json` | Past accuracy per fixture place and for the whole service, 29 Sep to 14 Dec 2026, built by `make_accuracy.py` from the public state release under the Accuracy page's rules |
| `swimsignal_api/sources.py` | The licence register (33 sources, each with what each profile may pass on) and the rights of each model across training, live inputs and output |
| `swimsignal_api/access.py` | Keys, plans, the research terms (draft) and the fixed-window rate limiter |
| `fixtures/demo-keys.json` | The two demo keys, hashed |
| `swimsignal_api/adapter.py` | Turns the site's published files into API resources, and lists what is current, trial, experimental, planned or research |
| `swimsignal_api/app.py` | The routes, the response envelope, the key check, the two profiles and the error format |
| `swimsignal_api/server.py` | The loopback-only HTTP server |
| `swimsignal_api/validate.py` | A small schema checker for the tests, so they need no extra package |
| `fixtures/issued-sample.jsonl` | The issued forecasts of the three fixture places, 1 to 3 December 2026 (27 rows), cut from the public state release |

## The data it serves

The committed fixture is the site's own forecast of 5 November 2026 for three places (Swale above Richmond Falls,
Cotswold Country Park and Beach, River Thames at Henley), which the site's browser tests already use. The issued
history sample is the same places' records from the state release's `issued-2026-12.parquet`. Both are SwimSignal's
published output; they carry the same credits as the site.

## After a change

```
python3 make_examples.py                       # rewrite openapi.json and examples/
cd ../.. && PYTHONPATH=scripts .venv/bin/python -m pytest tests/test_intelligence_api.py
```

The tests check that the committed spec and examples are current, that every example validates against its schema,
that scores and levels equal the page's own, that the commercial profile withholds every part with a blocked source,
that both profiles withhold unlicensed parts, that data routes need a key, that the minute and day limits hold, and
that bad requests get problem details.
