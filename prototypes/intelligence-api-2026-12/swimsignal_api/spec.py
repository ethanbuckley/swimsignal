"""The OpenAPI 3.1 description of the intelligence API, built here so the schemas sit beside the code that fills
them. `python3 make_examples.py` writes it to openapi.json; a test checks the file is current and that every
example response validates against its schema."""

from __future__ import annotations

from . import adapter


def N(t):
    """A nullable type."""
    return {"type": [t, "null"]}


NUM, INT, STR, BOOL = N("number"), N("integer"), N("string"), N("boolean")
TIME = {"type": ["string", "null"], "format": "date-time"}
DATE = {"type": "string", "format": "date"}
LEVEL = {"type": "string", "enum": list(adapter.LEVELS),
         "description": "low under 15, moderate 15-39, high 40-69, very_high 70 and over, unknown with no figure."}
SOURCES = {"type": "array", "items": {"type": "string"}, "minItems": 1,
           "description": "Ids in /v1/sources that this part was made from."}


def obj(props: dict, required=(), nullable=False, extra=False, desc=None):
    o = {"type": ["object", "null"] if nullable else "object", "properties": props,
         "required": list(required or props), "additionalProperties": extra}
    if desc:
        o["description"] = desc
    return o


def ref(name, nullable=False):
    r = {"$ref": f"#/components/schemas/{name}"}
    return {"anyOf": [r, {"type": "null"}]} if nullable else r


def part(name, nullable=True):
    """A part that the commercial profile may replace by Withheld."""
    alts = [ref(name), ref("Withheld")] + ([{"type": "null"}] if nullable else [])
    return {"anyOf": alts}


SCHEMAS = {
    "Withheld": obj({
        "withheld": {"const": True},
        "reason": {"type": "string"},
        "blockers": {"type": "array", "items": obj({
            "source": {"type": "string"}, "api_status": {"type": "string"},
            "needs": {"type": "string"}, "details": {"type": "string"}})},
    }, desc="Under the commercial profile, a part whose sources may not be passed on through a paid API."),
    "Meta": obj({
        "api_version": {"type": "string"},
        "profile": {"type": "string", "enum": ["research", "commercial"]},
        "generated_at": TIME,
        "clock": obj({"mode": {"type": "string", "enum": ["snapshot", "wall"]}, "now": TIME}),
        "sources": {"type": "array", "items": {"type": "string"}},
        "attribution": {"type": "array", "items": obj({"source": {"type": "string"}, "licence": {"type": "string"},
                                                        "attribution": {"type": "string"}})},
        "modified": {"type": "string"},
        "disclaimer": {"type": "string"},
        "withheld": {"type": "array", "items": obj({"path": {"type": "string"},
                                                    "blocked_by": {"type": "array", "items": {"type": "string"}}})},
        "links": {"type": "object", "additionalProperties": {"type": "string"}},
        "prototype": {"type": "string"},
    }, desc="Every response's provenance: which sources, under which licences, with the credit lines to show."),
    "Problem": obj({"type": {"type": "string"}, "title": {"type": "string"}, "status": {"type": "integer"},
                    "detail": {"type": "string"}, "instance": {"type": "string"},
                    "violated-policies": {"type": "array", "items": {"type": "string"}}},
                   required=("type", "title", "status", "detail", "instance"),
                   desc="RFC 9457 problem details. A 429 uses the quota-exceeded type and names the violated "
                        "policies (draft-ietf-httpapi-ratelimit-headers)."),
    "Location": obj({"lat": {"type": "number"}, "lon": {"type": "number"}}),
    "Place": obj({
        "id": {"type": "string"}, "name": {"type": "string"},
        "kind": {"type": "string", "enum": ["river", "lake", "coast"]},
        "waterbody": STR, "nation": {"type": "string", "enum": ["england", "wales", "scotland", "northern_ireland", "ireland"]},
        "area": STR, "location": ref("Location"),
        "designated_bathing_water": {"type": "boolean"},
        "place_source": STR,
        "capabilities": obj({
            "pollution_forecast": {"type": "string", "enum": ["current", "none"]},
            "pollution_forecast_note": STR,
            "ecoli_probability": {"type": "string", "enum": ["experimental", "none"]},
            "river_level": {"type": "string", "enum": ["current", "none"]},
            "overflows": {"type": "string", "enum": ["current", "none"]},
            "scotland_trial": {"type": "boolean"}}),
        "sources": SOURCES,
        "distance_km": {"type": "number"},
        "links": {"type": "object", "additionalProperties": {"type": "string"}},
    }, required=["id", "name", "kind", "nation", "location", "capabilities", "sources"]),
    "PlaceList": obj({
        "total": {"type": "integer"},
        "matched_town": obj({"name": {"type": "string"}, "lat": {"type": "number"}, "lon": {"type": "number"},
                             "source": {"type": "string"}}, nullable=True),
        "places": {"type": "array", "items": part("Place", nullable=False)}}),
    "Freshness": obj({"component": {"type": "string"}, "as_of": TIME, "age_hours": NUM, "stale": BOOL,
                      "stale_after_hours": NUM}),
    "PollutionNow": obj({
        "level": LEVEL, "score": INT,
        "exposure_index": {**NUM, "minimum": 0, "maximum": 1},
        "meaning": {"type": "string"},
        "overflows": obj({k: INT for k in ("monitored_upstream", "discharging_now", "spilled_last_48h", "feed_down",
                                           "feed_stale", "no_live_feed")}),
        "main_source": obj({"overflow_id": STR, "name": STR, "distance_km": NUM, "travel_hours": NUM, "share": NUM},
                           nullable=True),
        "expected_to_clear_at": TIME,
        "note": {"type": "string"},
        "sources": SOURCES,
    }, required=["level", "score", "exposure_index", "overflows", "sources"]),
    "RiverLevel": obj({
        "station": obj({"name": STR, "id": STR, "measure": STR, "river": STR, "lat": NUM, "lon": NUM,
                        "distance_km": NUM, "same_river": BOOL}),
        "level_m": NUM,
        "typical_range_m": obj({"low": NUM, "high": NUM}),
        "position_in_typical_range": NUM,
        "state": STR,
        "trend_6h": obj({"change_m": {"type": "number"}, "from": TIME, "to": TIME,
                         "direction": {"type": "string", "enum": ["rising", "falling", "steady"]},
                         "steady_band_m": {"type": "number"}}, nullable=True),
        "observed_at": TIME, "age_hours": NUM, "stale": BOOL,
        "sources": SOURCES}),
    "WaterTemperature": obj({"value_c": NUM, "date": STR, "kind": {"const": "estimate"}, "method": STR,
                             "tested": {"type": "boolean"}, "note": {"type": "string"}, "sources": SOURCES}),
    "Weather": obj({"date": STR, "tmax": NUM, "wind_kmh": NUM, "gust_kmh": NUM, "sunrise": STR, "sunset": STR,
                    "units": {"type": "object"}, "sources": SOURCES}),
    "Samples": obj({"latest_ecoli": obj({"taken_at": {"type": "string"}, "cfu_per_100ml": {"type": ["number", "string", "null"]}},
                                        nullable=True),
                    "typical_ecoli": {"type": ["object", "null"]},
                    "classification": obj({"class": {"type": "string"}, "year": INT}, nullable=True),
                    "algae_latest_check": {"type": ["object", "null"]},
                    "official_profile_url": STR, "sources": SOURCES}),
    "FloodAlerts": obj({"count": {"type": "integer"}, "sources": SOURCES}),
    "Conditions": obj({
        "place_id": {"type": "string"}, "issued_at": TIME,
        "pollution": part("PollutionNow", nullable=False),
        "river_level": part("RiverLevel"), "water_temperature": part("WaterTemperature"),
        "weather_today": part("Weather"), "samples": part("Samples"), "flood_alerts": part("FloodAlerts"),
        "freshness": {"type": "array", "items": ref("Freshness")}}),
    "PollutionDay": obj({
        "level": LEVEL, "score": INT, "exposure_index": NUM,
        "rain_ensemble_range": obj({"low_index": {"type": "number"}, "high_index": {"type": "number"},
                                    "members": INT, "kind": {"const": "ensemble_spread"}}, nullable=True),
        "expected_spilling_overflows": NUM, "from_new_spills_index": NUM,
        "main_source": obj({"overflow_id": STR, "name": STR, "travel_hours": NUM}, nullable=True),
        "data_status": {"type": "string", "enum": ["ok", "partial", "rain unavailable"]},
        "rain_missing_share": NUM, "sources": SOURCES}),
    "Rain48h": obj({"mm": {"type": "number"}, "coverage": NUM, "window": {"type": "string"}, "sources": SOURCES}),
    "EcoliExceedance": obj({"threshold_cfu_per_100ml": {"type": "integer"},
                            "probability": {"type": "number", "minimum": 0, "maximum": 1},
                            "status": {"const": "experimental"}, "in_validated_season": BOOL, "sources": SOURCES}),
    "ForecastDay": obj({"date": DATE, "pollution": part("PollutionDay", nullable=False),
                        "rain_48h": part("Rain48h"), "ecoli_exceedance": part("EcoliExceedance")}),
    "Forecast": obj({
        "place_id": {"type": "string"}, "issued_at": TIME, "model_version": STR,
        "rain_forecast": obj({"model": STR, "members": INT, "issued_at": TIME}),
        "uncertainty": obj({"kind": {"const": "ensemble_spread"}, "explanation": {"type": "string"},
                            "calibrated_intervals": {"type": "string", "enum": ["planned", "current"]}}),
        "ecoli_scope": obj({"validated_on": STR, "validated_months": {"type": ["array", "null"], "items": {"type": "integer"}},
                            "live_check": {"type": ["object", "null"]}}),
        "lead_skill": {"type": ["object", "null"]},
        "days": {"type": "array", "items": ref("ForecastDay")},
        "available": {"type": "boolean"}}),
    "IssuedDay": obj({"date": DATE, "level": LEVEL, "score": INT, "expected_spilling_overflows": NUM,
                      "rain_mm": NUM, "main_cause": STR, "rain_missing_share": NUM}),
    "Issue": obj({
        "issue_id": {"type": "string", "description": "The build's commit and the UTC minute, as printed records give it."},
        "issued_at": {"type": "string", "format": "date-time", "description": "When the build computed the forecast."},
        "published_at": {**TIME, "description": "When the page went live. Not recorded yet, so null: planned."},
        "model_version": STR,
        "now": obj({"level": LEVEL, "score": INT, "discharging_upstream": INT, "spilled_last_48h": INT,
                    "monitors_reporting": INT, "monitored_upstream": INT}),
        "days": {"type": "array", "items": ref("IssuedDay")},
        "sources": SOURCES}),
    "IssuedHistory": obj({"place_id": {"type": "string"}, "total": {"type": "integer"}, "kept_since": TIME,
                          "issues": {"type": "array", "items": part("Issue", nullable=False)}}),
    "SpillCounts": obj({k: INT for k in ("overflows", "scored_overflows", "overflow_days", "spill_days",
                                         "forecasts", "hits", "misses", "false_alarms")}
                       | {"explanation": {"type": "string"}, "sources": SOURCES}),
    "LeadScores": obj({"rows": {"type": "array", "items": obj({
                           "lead": {"type": "integer"}, "n": {"type": "integer"}, "spill_share": {"type": "number"},
                           "brier": {"type": "number"}, "climatology_brier": {"type": "number"}})},
                       "explanation": {"type": "string"}, "sources": SOURCES}),
    "ServiceScores": obj({"first_scored_day": STR, "last_scored_day": STR, "n_scored": INT,
                          "by_lead": {"type": "array", "items": obj({
                              "lead": {"type": "integer"}, "n": {"type": "integer"}, "base_rate": {"type": "number"},
                              "brier_cal": {"type": "number"}, "climatology_brier": {"type": "number"}})},
                          "sources": SOURCES}),
    "Performance": obj({
        "place_id": {"type": "string"}, "status": {"type": "string", "enum": ["scored", "not_scored"]},
        "note": {"type": "string"}, "label": {"type": "string"},
        "scoring": obj({"from_day": STR, "to_day": STR, "unit": STR, "warn_at": NUM, "rules": {"type": "string"}}),
        "spills": part("SpillCounts", nullable=False), "by_lead": part("LeadScores", nullable=False),
        "service": part("ServiceScores", nullable=False)},
        required=("place_id", "status"),
        desc="How the published spill forecast has done at the place's upstream overflows, scored after the event."),
    "RiverLevelResult": obj({"place_id": {"type": "string"}, "available": {"type": "boolean"},
                             "reading": part("RiverLevel"), "reason": STR}),
    "Overflow": obj({
        "overflow_id": {"type": "string"}, "name": STR, "operator": STR, "receiving_watercourse": STR,
        "location": obj({"lat": NUM, "lon": NUM}), "distance_km": NUM, "travel_hours": NUM, "reach_weight": NUM,
        "status": {"type": "string", "enum": ["discharging", "not_discharging", "offline", "stale", "no_feed", "unknown"]},
        "feed_updated_at": TIME, "feed_age_hours": NUM,
        "latest_event": obj({"start": TIME, "end": TIME}),
        "long_term_average_spills_per_year": {**NUM, "description": "The EDM annual returns' long-term average "
                                              "spill count a year (EA counting method), not a SwimSignal estimate."},
        "spill_chance_by_day": {"type": ["array", "null"], "items": obj({"date": DATE, "probability": {"type": "number"}})}}),
    "OverflowList": obj({"place_id": {"type": "string"}, "generated_at": TIME, "count": {"type": "integer"},
                         "overflows": {"type": "array", "items": ref("Overflow")},
                         "status_meaning": {"type": "object", "additionalProperties": {"type": "string"}},
                         "never_says": {"type": "string"}, "sources": SOURCES}),
    "OverflowListPart": part("OverflowList", nullable=False),
    "FeatureCollection": obj({"type": {"const": "FeatureCollection"},
                              "features": {"type": "array", "items": obj({
                                  "type": {"const": "Feature"}, "id": {"type": "string"},
                                  "geometry": obj({"type": {"const": "Point"},
                                                   "coordinates": {"type": "array", "items": {"type": "number"},
                                                                   "minItems": 2, "maxItems": 2}}),
                                  "properties": {"type": "object"}})},
                              "sources": SOURCES},
                             desc="GeoJSON (RFC 7946), longitude first."),
    "Coverage": obj({"places_in_this_build": {"type": "object"}, "places_in_full_build": INT,
                     "capabilities": {"type": "array", "items": obj({
                         "capability": {"type": "string"},
                         "status": {"type": "string", "enum": ["current", "trial", "experimental", "planned", "research"]},
                         "nations": {"type": "array", "items": {"type": "string"}}, "note": {"type": "string"}})}}),
    "Source": obj({
        "id": {"type": "string"}, "name": {"type": "string"}, "publisher": {"type": "string"},
        "nations": {"type": "array", "items": {"type": "string"}},
        "used_for": {"type": "array", "items": {"type": "string"}},
        "licence": {"type": "string"},
        "api_status": {"type": "string", "enum": ["open", "open_share_alike", "access_terms", "permission_needed",
                                                  "not_redistributable"]},
        "attribution": {"type": "string"}, "notes": {"type": "string"}, "evidence": {"type": "string"},
        "in_product": {"type": "boolean"}}),
    "ModelInput": obj({"what": {"type": "string"}, "source_ids": {"type": "array", "items": {"type": "string"}},
                       "route": {"type": "string"}, "clear": {"type": "boolean"}, "why": {"type": "string"}},
                      required=("what", "source_ids", "route", "clear"),
                      desc="One input of a model. clear is false if the data, or the route SwimSignal took to get it, "
                           "does not yet allow the model's output to be sold."),
    "ModelRights": obj({"model": {"type": "string"},
                        "training": {"type": "array", "items": ref("ModelInput")},
                        "live": {"type": "array", "items": ref("ModelInput")},
                        "output": {"type": "string"}}),
    "SourceList": obj({"statuses": {"type": "object", "additionalProperties": {"type": "string"}},
                       "sources": {"type": "array", "items": ref("Source")},
                       "research_terms": {"type": "object", "description": "The free research key's permitted "
                                          "uses (a draft, offered to no one yet)."},
                       "profiles": {"type": "object", "description": "The api_status values each profile may serve.",
                                    "additionalProperties": {"type": "array", "items": {"type": "string"}}},
                       "models": {"type": "array", "items": ref("ModelRights"),
                                  "description": "Rights across each model's training data, live inputs and output."}}),
    "Status": obj({"generated_at": TIME, "age_hours": NUM, "build": {"type": "object"},
                   "overflow_feeds": {"type": "object"}, "update_cadence": {"type": "string"}}),
    "PointResult": obj({"query": obj({"lat": {"type": "number"}, "lon": {"type": "number"}, "radius_km": {"type": "number"}}),
                        "point_forecast": obj({"status": {"const": "planned"}, "note": {"type": "string"}}),
                        "nearest_places": {"type": "array", "items": part("Place", nullable=False)}}),
}


def envelope(name):
    return {"type": "object", "required": ["data", "meta"], "additionalProperties": False,
            "properties": {"data": ref(name), "meta": ref("Meta")}}


P_PLACE = {"name": "place_id", "in": "path", "required": True, "schema": {"type": "string"},
           "example": "thames-henley"}
P_BBOX = {"name": "bbox", "in": "query", "schema": {"type": "string"}, "example": "-2.5,51.0,-0.5,52.0",
          "description": "min_lon,min_lat,max_lon,max_lat (WGS84)."}
P_CURSOR = {"name": "cursor", "in": "query", "schema": {"type": "string"},
            "description": "Opaque; take it from meta.links.next."}


RL_HEADERS = {
    "RateLimit-Policy": {"schema": {"type": "string"}, "example": '"minute";q=60;w=60, "day";q=1000;w=86400',
                         "description": "The plan's quotas (draft-ietf-httpapi-ratelimit-headers)."},
    "RateLimit": {"schema": {"type": "string"}, "example": '"minute";a=59;w=42, "day";a=998;w=50342',
                  "description": "Requests left in each window and seconds until it resets."},
}


def op(op_id, summary, schema, params=(), desc="", tag="Places", status="current", ctype="application/json",
       example=None, keyless=False):
    content = {"schema": envelope(schema)}
    if example:
        content["examples"] = {"fixture": {"externalValue": f"examples/{example}.json"}}
    o = {
        "operationId": op_id, "summary": summary, "description": desc, "tags": [tag],
        "x-capability-status": status,
        "parameters": list(params),
        "responses": {
            "200": {"description": "OK", "content": {ctype: content}, "headers": RL_HEADERS},
            "400": {"$ref": "#/components/responses/BadRequest"},
            "401": {"$ref": "#/components/responses/Unauthorized"},
            "404": {"$ref": "#/components/responses/NotFound"},
            "429": {"$ref": "#/components/responses/TooManyRequests"}}}
    if keyless:
        o["security"] = [{}, {"apiKey": []}]
    return {"get": o}


def build() -> dict:
    paths = {
        "/v1/places": op("searchPlaces", "Search places by name, town, coordinates or box", "PlaceList", [
            {"name": "q", "in": "query", "schema": {"type": "string"}, "example": "Marlow",
             "description": "A place's name, river or area; failing that, a town from OS Open Names, whose position "
                            "then sorts the places by distance (50 km unless radius_km is given)."},
            {"name": "near", "in": "query", "schema": {"type": "string"}, "example": "51.54,-0.90",
             "description": "lat,lon. Sorts by distance and adds distance_km."},
            {"name": "radius_km", "in": "query", "schema": {"type": "number", "minimum": 0.1, "maximum": 500}},
            P_BBOX,
            {"name": "kind", "in": "query", "schema": {"type": "string", "enum": ["river", "lake", "coast"]}},
            {"name": "nation", "in": "query",
             "schema": {"type": "string", "enum": ["england", "wales", "scotland", "northern_ireland", "ireland"]}},
            {"name": "limit", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 200, "default": 20}},
            P_CURSOR], example="places-search-marlow"),
        "/v1/places/{place_id}": op("getPlace", "One place: where it is, what the API can say about it", "Place",
                                    [P_PLACE], example="place-thames-henley"),
        "/v1/places/{place_id}/conditions": op(
            "getConditions", "Conditions now: pollution exposure, overflows, river level, temperature, samples",
            "Conditions", [P_PLACE], example="conditions-swale-richmond",
            desc="Each part carries its own freshness. A stale part says so; nothing is silently dropped."),
        "/v1/places/{place_id}/forecast": op(
            "getForecast", "Daily pollution exposure forecast, up to 5 days, with its rain-ensemble spread",
            "Forecast", [P_PLACE, {"name": "days", "in": "query",
                                   "schema": {"type": "integer", "minimum": 1, "maximum": 5, "default": 5}}],
            example="forecast-thames-henley",
            desc="The same forecast the public page shows. The E. coli exceedance probability is experimental."),
        "/v1/places/{place_id}/forecasts/issued": op(
            "listIssuedForecasts", "Forecasts as each issue said them, oldest first", "IssuedHistory",
            [P_PLACE, {"name": "from", "in": "query", "schema": {"type": "string", "format": "date-time"}},
             {"name": "to", "in": "query", "schema": {"type": "string", "format": "date-time"}},
             {"name": "limit", "in": "query", "schema": {"type": "integer", "minimum": 1, "maximum": 200, "default": 50}},
             P_CURSOR], example="issued-thames-henley",
            desc="Kept as issued and never rewritten (src/dipcast/issue_history.py). published_at is planned."),
        "/v1/places/{place_id}/performance": op(
            "getPerformance", "Past accuracy: how the published spill forecast did here, by lead", "Performance",
            [P_PLACE], example="performance-thames-henley",
            desc="The live record under the Accuracy page's rules, per place and for the whole service. Scored "
                 "after the event on forecasts as published; not a test on held-back data."),
        "/v1/places/{place_id}/river-level": op("getRiverLevel", "River level, typical range and 6-hour trend",
                                                "RiverLevelResult", [P_PLACE], example="river-level-thames-henley"),
        "/v1/places/{place_id}/overflows": op(
            "listOverflows", "Storm overflows upstream: live status, distance, travel time, spill chances",
            "OverflowListPart", [P_PLACE], example="overflows-swale-richmond", tag="Overflows"),
        "/v1/point": op("pointQuery", "Nearest places to a coordinate (a forecast at any point is planned)",
                        "PointResult", [
                            {"name": "lat", "in": "query", "required": True, "schema": {"type": "number"}},
                            {"name": "lon", "in": "query", "required": True, "schema": {"type": "number"}},
                            {"name": "radius_km", "in": "query", "schema": {"type": "number", "default": 25}}],
                        example="point-richmond", status="planned"),
        "/v1/layers/places.geojson": op(
            "placesLayer", "Map layer: places with their level for a day", "FeatureCollection",
            [P_BBOX, {"name": "date", "in": "query", "schema": {"type": "string", "format": "date"},
                      "description": "A forecast day; omitted, the level now."}],
            tag="Map layers", ctype="application/geo+json", example="layer-places"),
        "/v1/layers/overflows.geojson": op("overflowsLayer", "Map layer: overflows and their live status",
                                           "FeatureCollection", [P_BBOX], tag="Map layers",
                                           ctype="application/geo+json", example="layer-overflows"),
        "/v1/coverage": op("getCoverage", "What the API covers, by nation, and what is current, trial or planned",
                           "Coverage", tag="Service", example="coverage", keyless=True),
        "/v1/sources": op("listSources", "Every upstream source, its licence and whether a paid API may pass it on",
                          "SourceList", tag="Service", example="sources", keyless=True),
        "/v1/status": op("getStatus", "Data freshness and the state of each upstream feed", "Status", tag="Service",
                         example="status", keyless=True),
    }
    problem = {"application/problem+json": {"schema": ref("Problem")}}
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "SwimSignal Intelligence API (prototype)",
            "version": adapter.API_VERSION,
            "summary": "Sewage pollution risk forecasts, overflow status and river conditions for UK swim places.",
            "description": (
                "A design prototype. It runs only on a developer's own machine (127.0.0.1) over SwimSignal's "
                "published files; nothing is hosted and no licence is granted. Every response carries its sources, "
                "licences and credit lines in `meta`. Forecasts are planning aids, never safety certificates. "
                "See docs/INTELLIGENCE-API-2026-12.md."),
            "license": {"name": "Code MIT; data under each source's own licence (see /v1/sources)",
                        "identifier": "MIT"},
        },
        "servers": [{"url": "http://127.0.0.1:8813", "description": "Local prototype only"}],
        "tags": [{"name": "Places"}, {"name": "Overflows"}, {"name": "Map layers"}, {"name": "Service"}],
        "security": [{"apiKey": []}],
        "paths": paths,
        "components": {
            "securitySchemes": {"apiKey": {"type": "apiKey", "in": "header", "name": "X-API-Key",
                                           "description": "Sets the profile and the plan's rate limits. The research "
                                                          "key is free for the permitted uses in /v1/sources "
                                                          "(research_terms); the demo keys are in the README."}},
            "responses": {
                "BadRequest": {"description": "A parameter is missing or invalid", "content": problem},
                "NotFound": {"description": "No such place or route", "content": problem},
                "Unauthorized": {"description": "No key on a data route, or an unknown key", "content": problem,
                                 "headers": {"WWW-Authenticate": {"schema": {"type": "string"}}}},
                "TooManyRequests": {"description": "Over the plan's minute or day quota", "content": problem,
                                    "headers": {"Retry-After": {"schema": {"type": "integer"}}, **RL_HEADERS}},
            },
            "schemas": SCHEMAS,
        },
    }
