"""Write openapi.json and the example responses in examples/ from the committed fixture.

    python3 make_examples.py          # from prototypes/intelligence-api-2026-12/

The examples are real outputs of the prototype over tests/fixtures/smoke/data (the site's forecast of 5 Nov 2026,
three places) and fixtures/issued-sample.jsonl (the issued history of those places, 1-3 Dec 2026). Nothing is
fetched."""

from __future__ import annotations

import json
from pathlib import Path

from swimsignal_api import adapter, spec
from swimsignal_api.app import App
from swimsignal_api.server import DEFAULT_DATA, DEFAULT_HISTORY

HERE = Path(__file__).resolve().parent

# (file name, spec path, request path, query, profile)
EXAMPLES = [
    ("places-search-marlow", "/v1/places", "/v1/places", "q=Marlow", "research"),
    ("place-thames-henley", "/v1/places/{place_id}", "/v1/places/thames-henley", "", "research"),
    ("conditions-swale-richmond", "/v1/places/{place_id}/conditions", "/v1/places/bw-uke2204-08905/conditions", "", "research"),
    ("forecast-thames-henley", "/v1/places/{place_id}/forecast", "/v1/places/thames-henley/forecast", "", "research"),
    ("forecast-thames-henley-commercial", "/v1/places/{place_id}/forecast", "/v1/places/thames-henley/forecast", "days=2", "commercial"),
    ("issued-thames-henley", "/v1/places/{place_id}/forecasts/issued", "/v1/places/thames-henley/forecasts/issued", "limit=3", "research"),
    ("performance-thames-henley", "/v1/places/{place_id}/performance", "/v1/places/thames-henley/performance", "", "research"),
    ("river-level-thames-henley", "/v1/places/{place_id}/river-level", "/v1/places/thames-henley/river-level", "", "research"),
    ("overflows-swale-richmond", "/v1/places/{place_id}/overflows", "/v1/places/bw-uke2204-08905/overflows", "", "research"),
    ("point-richmond", "/v1/point", "/v1/point", "lat=54.40&lon=-1.74&radius_km=10", "research"),
    ("layer-places", "/v1/layers/places.geojson", "/v1/layers/places.geojson", "date=2026-11-07", "research"),
    ("layer-overflows", "/v1/layers/overflows.geojson", "/v1/layers/overflows.geojson", "bbox=-1.9,54.3,-1.6,54.5", "research"),
    ("coverage", "/v1/coverage", "/v1/coverage", "", "research"),
    ("sources", "/v1/sources", "/v1/sources", "", "research"),
    ("status", "/v1/status", "/v1/status", "", "research"),
]


# The made-up local keys (fixtures/demo-keys.json); they open nothing outside this prototype.
DEMO_KEYS = {"research": "ss_demo_research_0001", "commercial": "ss_demo_organisation_0001"}


def render():
    app = App(adapter.Store(DEFAULT_DATA, DEFAULT_HISTORY))
    out = {}
    for name, spec_path, path, query, profile in EXAMPLES:
        status, ctype, body = app.handle("GET", path, query, {"X-API-Key": DEMO_KEYS[profile]})
        assert status == 200, (name, body)
        out[name] = (spec_path, ctype, body)
    return out


def dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def main():
    (HERE / "openapi.json").write_text(dump(spec.build()))
    (HERE / "examples").mkdir(exist_ok=True)
    for name, (_, _, body) in render().items():
        (HERE / "examples" / f"{name}.json").write_text(dump(body))
    index = {name: {"spec_path": sp, "path": path, "query": query, "profile": profile}
             for name, sp, path, query, profile in EXAMPLES}
    (HERE / "examples" / "index.json").write_text(dump(index))
    print(f"wrote openapi.json and {len(EXAMPLES)} examples")


if __name__ == "__main__":
    main()
