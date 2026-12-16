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

Then open <http://127.0.0.1:8813/docs/> for the developer documentation, or ask it directly:

```
curl -s "http://127.0.0.1:8813/v1/places?q=Marlow"
curl -s http://127.0.0.1:8813/v1/places/bw-uke2204-08905/conditions
curl -s http://127.0.0.1:8813/v1/places/thames-henley/forecast
curl -s -H "X-Demo-Profile: commercial" http://127.0.0.1:8813/v1/places/thames-henley/forecast
curl -s "http://127.0.0.1:8813/v1/places/thames-henley/forecasts/issued?limit=3"
curl -s http://127.0.0.1:8813/v1/sources
```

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
| `swimsignal_api/sources.py` | The licence register: 32 sources, each with whether a paid API may pass it on |
| `swimsignal_api/adapter.py` | Turns the site's published files into API resources, and lists what is current, trial, experimental, planned or research |
| `swimsignal_api/app.py` | The routes, the response envelope, the two profiles and the error format |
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
and that bad requests get problem details.
