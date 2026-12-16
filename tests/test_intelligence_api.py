"""The intelligence API prototype (prototypes/intelligence-api-2026-12/, docs/INTELLIGENCE-API-2026-12.md)."""

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "prototypes" / "intelligence-api-2026-12"
sys.path.insert(0, str(ROOT))

from make_examples import EXAMPLES, dump, render  # noqa: E402
from swimsignal_api import adapter, sources, spec, validate  # noqa: E402
from swimsignal_api.app import App  # noqa: E402
from swimsignal_api.server import DEFAULT_DATA, DEFAULT_HISTORY  # noqa: E402


from make_examples import DEMO_KEYS  # noqa: E402
from swimsignal_api import access  # noqa: E402

COMMERCIAL = {"X-API-Key": DEMO_KEYS["commercial"]}


class _Client:
    """Calls the app with the research demo key unless the test gives its own headers."""

    def __init__(self, app):
        self.app = app

    def handle(self, method, path, query="", headers=None):
        return self.app.handle(method, path, query, headers if headers is not None else
                               {"X-API-Key": DEMO_KEYS["research"]})


@pytest.fixture(scope="module")
def store():
    return adapter.Store(DEFAULT_DATA, DEFAULT_HISTORY)


@pytest.fixture(scope="module")
def app(store):
    return _Client(App(store))


@pytest.fixture(scope="module")
def openapi():
    return json.loads((ROOT / "openapi.json").read_text())


def test_committed_spec_and_examples_are_current(openapi):
    assert openapi == spec.build(), "run python3 make_examples.py"
    for name, (_, _, body) in render().items():
        assert (ROOT / "examples" / f"{name}.json").read_text() == dump(body), f"{name}: run make_examples.py"


def test_every_example_matches_its_schema(openapi):
    for name, (spec_path, ctype, body) in render().items():
        errs = validate.errors(body, validate.response_schema(openapi, spec_path, ctype), openapi)
        assert errs == [], (name, errs[:3])


def test_validator_catches_a_wrong_level_and_a_missing_field(openapi):
    body = copy.deepcopy(render()["forecast-thames-henley"][2])
    body["data"]["days"][0]["pollution"]["level"] = "safe"
    assert validate.errors(body, validate.response_schema(openapi, "/v1/places/{place_id}/forecast"), openapi)
    body = copy.deepcopy(render()["conditions-swale-richmond"][2])
    del body["data"]["pollution"]["score"]
    assert validate.errors(body, validate.response_schema(openapi, "/v1/places/{place_id}/conditions"), openapi)


def test_every_path_has_an_example_and_every_example_a_path(openapi):
    assert {e[1] for e in EXAMPLES} == set(openapi["paths"])


def test_scores_and_levels_match_the_public_page(app):
    """The API must say what the page says: the page's score (transport.shown_score) and its level cuts."""
    raw = json.loads((DEFAULT_DATA / "spots.json").read_text())
    for s in raw["spots"]:
        _, _, body = app.handle("GET", f"/v1/places/{s['id']}/forecast")
        for got, d in zip(body["data"]["days"], s["days"]):
            assert got["pollution"]["score"] == adapter.score_of(d["risk"])
            assert got["pollution"]["level"] == d["label"].replace(" ", "_")


def test_commercial_profile_withholds_every_part_with_a_blocked_source(app):
    _, _, body = app.handle("GET", "/v1/places/thames-henley/forecast", "", COMMERCIAL)
    text = json.dumps(body["data"])
    for sid in sources.SOURCES:
        if sid["api_status"] not in sources.COMMERCIAL_OK:
            assert f'"{sid["id"]}"' not in text.replace('"source": "' + sid["id"] + '"', "")
    assert body["meta"]["withheld"], "the forecast's rain comes from Open-Meteo's free route, so it must be withheld"
    assert all(d["pollution"].get("withheld") for d in body["data"]["days"])
    # The research profile serves the same days in full.
    _, _, full = app.handle("GET", "/v1/places/thames-henley/forecast")
    assert not full["meta"]["withheld"] and full["data"]["days"][0]["pollution"]["score"] is not None


def test_commercial_profile_keeps_open_parts(app):
    _, _, body = app.handle("GET", "/v1/places/thames-henley/river-level", "", COMMERCIAL)
    assert body["data"]["reading"]["level_m"] is not None and body["meta"]["withheld"] == []
    assert "ea-flood-monitoring" in body["meta"]["sources"]


def test_attribution_names_the_companies_not_a_placeholder(app):
    _, _, body = app.handle("GET", "/v1/places/bw-uke2204-08905/overflows")
    line = next(a for a in body["meta"]["attribution"] if a["source"] == "storm-overflow-hub")["attribution"]
    assert "{companies}" not in line and "Yorkshire Water" in line


def test_place_without_overflows_says_so_rather_than_low(app):
    _, _, body = app.handle("GET", "/v1/places/bw-ukk1302-11760/conditions")
    pol = body["data"]["pollution"]
    assert pol["level"] == "unknown" and pol["score"] is None and "No sewage spill forecast" in pol["note"]


def test_issued_history_is_as_issued_and_pages(app):
    _, _, body = app.handle("GET", "/v1/places/thames-henley/forecasts/issued", "limit=4")
    d = body["data"]
    assert d["total"] == 9 and len(d["issues"]) == 4 and body["meta"]["links"]["next"]
    times = [i["issued_at"] for i in d["issues"]]
    assert times == sorted(times) and all(i["published_at"] is None for i in d["issues"])
    cursor = body["meta"]["links"]["next"].split("cursor=")[1]
    _, _, page2 = app.handle("GET", "/v1/places/thames-henley/forecasts/issued", f"limit=4&cursor={cursor}")
    assert page2["data"]["issues"][0]["issued_at"] > times[-1]
    _, _, since = app.handle("GET", "/v1/places/thames-henley/forecasts/issued", "from=2026-12-03T00:00:00Z")
    assert all(i["issued_at"] >= "2026-12-03" for i in since["data"]["issues"])


def test_search_by_town_near_and_bbox(app):
    _, _, body = app.handle("GET", "/v1/places", "q=Marlow")
    assert body["data"]["matched_town"]["name"] == "Marlow"
    assert [p["id"] for p in body["data"]["places"]] == ["thames-henley"]
    _, _, body = app.handle("GET", "/v1/places", "near=54.40,-1.74&radius_km=5")
    assert [p["id"] for p in body["data"]["places"]] == ["bw-uke2204-08905"]
    _, _, body = app.handle("GET", "/v1/places", "bbox=-2.1,51.6,-1.9,51.7")
    assert [p["id"] for p in body["data"]["places"]] == ["bw-ukk1302-11760"]
    _, _, body = app.handle("GET", "/v1/places", "q=Atlantis")
    assert body["data"]["total"] == 0


@pytest.mark.parametrize("path,query,status", [
    ("/v1/places/nowhere/forecast", "", 404),
    ("/v1/places", "bbox=1,2,3", 400),
    ("/v1/places", "near=91,0", 400),
    ("/v1/places", "radius_km=5", 400),
    ("/v1/places", "cursor=garbage!", 400),
    ("/v1/places/thames-henley/forecast", "days=9", 400),
    ("/v1/point", "lat=54", 400),
    ("/v1/places/thames-henley/forecasts/issued", "from=yesterday", 400),
    ("/v2/places", "", 404),
])
def test_bad_requests_are_problem_details(app, path, query, status):
    got, ctype, body = app.handle("GET", path, query)
    assert got == status and ctype == "application/problem+json" and body["status"] == status and body["detail"]


def test_read_only_and_profiles_checked(app):
    assert app.handle("POST", "/v1/places")[0] == 405
    assert app.handle("GET", "/v1/places", "", {"X-API-Key": "free-for-all"})[0] == 401


def test_register_is_well_formed():
    ids = [s["id"] for s in sources.SOURCES]
    assert len(ids) == len(set(ids))
    for s in sources.SOURCES:
        assert s["api_status"] in sources.API_STATUSES and s["licence"] and s["evidence"]
    for part, ids_ in adapter.PARTS.items():
        assert all(i in sources.BY_ID for i in ids_), part


def test_research_profile_also_withholds_unlicensed_parts():
    from swimsignal_api.app import _gate
    part = {"now": {"discharging": 1, "sources": ["storm-overflow-hub", "scottish-water-live"]},
            "rain": {"mm": 3.1, "sources": ["open-meteo"]}}
    for profile in ("research", "commercial"):
        seen, withheld = set(), []
        out = _gate(part, profile, seen, withheld)
        assert out["now"]["withheld"] and "scottish-water-live" not in seen
        assert [b["source"] for b in out["now"]["blockers"]] == ["scottish-water-live"]
    # Open-Meteo's free plan allows non-commercial use, so only the paid profile withholds it.
    assert _gate(part, "research", set(), [])["rain"]["mm"] == 3.1
    assert _gate(part, "commercial", set(), [])["rain"]["withheld"]
    for profile, ok in sources.ALLOWED.items():
        assert "permission_needed" not in ok and "not_redistributable" not in ok, profile


def test_model_rights_name_known_sources_and_say_why_when_not_clear(app):
    for m in sources.MODELS:
        for stage in ("training", "live"):
            for item in m[stage]:
                assert all(i in sources.BY_ID for i in item["sources"]), (m["model"], item["what"])
                assert item["clear"] or item.get("why"), (m["model"], item["what"])
                if any(sources.status(i) != "open" and sources.status(i) != "open_share_alike" for i in item["sources"]):
                    assert not item["clear"], (m["model"], item["what"])
    _, _, body = app.handle("GET", "/v1/sources")
    assert len(body["data"]["models"]) == len(sources.MODELS) and not body["meta"]["withheld"]


def test_data_routes_need_a_key_and_service_routes_do_not(app):
    status, ctype, body = app.handle("GET", "/v1/places/thames-henley/forecast", "", {})
    assert status == 401 and ctype == "application/problem+json" and "X-API-Key" in body["detail"]
    for route in ("/v1/status", "/v1/coverage", "/v1/sources"):
        status, _, body = app.handle("GET", route, "", {})
        assert status == 200 and body["meta"]["profile"] == "research", route
    _, _, body = app.handle("GET", "/v1/sources", "", {})
    assert body["data"]["research_terms"]["not_permitted"]


def test_research_terms_follow_the_use_and_name_each_sources_conditions(app):
    _, _, body = app.handle("GET", "/v1/sources", "", {})
    terms = body["data"]["research_terms"]
    assert "non-commercial" in terms["eligibility"] and "does not by itself qualify" in terms["eligibility"]
    named = {c["source"] for c in terms["source_conditions"]}
    served = {s["id"] for s in sources.SOURCES if s["api_status"] in ("access_terms", "open_share_alike")}
    assert named == served


def test_keys_are_stored_hashed():
    raw = (access.DEFAULT_KEYS).read_text()
    assert all(k not in raw for k in DEMO_KEYS.values())


def test_rate_limits_per_minute_and_per_day(store):
    t = [float(1_800_000_000 - 1_800_000_000 % 86400)]  # midnight UTC on a made-up day: windows are predictable
    app = App(store, limiter=access.Limiter(now=lambda: t[0]))
    key = {"X-API-Key": DEMO_KEYS["research"]}
    plan = access.PLANS["research"]
    for i in range(plan.per_minute):
        status, _, _, hdrs = app.respond("GET", "/v1/places/thames-henley", "", key)
        assert status == 200, i
    assert hdrs["RateLimit-Policy"] == f'"minute";q={plan.per_minute};w=60, "day";q={plan.per_day};w=86400'
    assert hdrs["RateLimit"].startswith('"minute";a=0;')
    status, _, body, hdrs = app.respond("GET", "/v1/places/thames-henley", "", key)
    assert status == 429 and body["violated-policies"] == ["minute"] and int(hdrs["Retry-After"]) <= 60
    assert body["type"].endswith("#quota-exceeded")
    # Another key, or an anonymous client on a service route, has its own counters.
    assert app.respond("GET", "/v1/places/thames-henley", "", COMMERCIAL)[0] == 200
    assert app.respond("GET", "/v1/status", "", {}, client="10.0.0.9")[0] == 200
    # A refused request does not count. Walk through the day a minute at a time until the day quota is spent.
    served = plan.per_minute
    while True:
        t[0] += 60
        if app.respond("GET", "/v1/status", "", key)[0] == 429:
            break
        served += 1
    assert served == plan.per_day
    t[0] += 86400  # next UTC day
    assert app.respond("GET", "/v1/status", "", key)[0] == 200


def test_server_refuses_a_public_address():
    from swimsignal_api import server
    with pytest.raises(SystemExit):
        server.main(["--host", "0.0.0.0", "--port", "0"])

def test_performance_sums_the_places_overflows_and_scores_by_lead(app):
    """Past accuracy comes from fixtures/accuracy.json: each place's counts are its upstream overflows' rows."""
    _, _, body = app.handle("GET", "/v1/places/thames-henley/performance")
    d = body["data"]
    assert d["status"] == "scored" and d["spills"]["scored_overflows"] == 50
    sp = d["spills"]
    assert sp["hits"] + sp["misses"] <= 5 * sp["spill_days"]  # each spill day forecast at most five times
    leads = [r["lead"] for r in d["by_lead"]["rows"]]
    assert leads == [0, 1, 2, 3, 4]
    assert sum(r["n"] for r in d["by_lead"]["rows"]) == sp["forecasts"]
    assert all(0 <= r["brier"] <= 1 and 0 <= r["climatology_brier"] <= 1 for r in d["by_lead"]["rows"])
    # A place with no overflow upstream has nothing to score.
    _, _, none = app.handle("GET", "/v1/places/bw-ukk1302-11760/performance")
    assert none["data"]["status"] == "not_scored"
    # Scores of forecasts made from Open-Meteo rain are withheld under the commercial profile.
    _, _, com = app.handle("GET", "/v1/places/thames-henley/performance", "", COMMERCIAL)
    assert com["data"]["by_lead"].get("withheld") and com["data"]["spills"].get("withheld")


def test_playground_files_exist_and_use_only_local_requests():
    site = ROOT / "docs-site"
    html = (site / "playground.html").read_text()
    js = (site / "playground.js").read_text()
    assert 'src="playground.js"' in html and "playground.html" in (site / "index.html").read_text()
    assert "/performance" in js and "X-API-Key" in js
    assert "https://" not in js.replace("http://www.w3.org/2000/svg", "")
