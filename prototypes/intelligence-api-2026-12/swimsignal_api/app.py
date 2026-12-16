"""The API's routes as one pure function, `handle`, so tests call it without a socket.

Every JSON answer has the same envelope:

    {"data": ..., "meta": {api_version, profile, generated_at, clock, sources, attribution, modified,
                           disclaimer, withheld, links}}

Profiles. `research` (the default) serves, for non-commercial use, every part whose sources are open
or open only for non-commercial use (sources.ALLOWED); it withholds parts made from a source with no usable
licence or whose terms forbid reuse, even where the public page shows them. `commercial` serves only parts whose every source may be passed on through a paid API
(sources.COMMERCIAL_OK); any other part is replaced by {"withheld": true, ...} naming what blocks it. In the
prototype the key in X-API-Key sets the profile and the plan's rate limits (access.py).

Errors are RFC 9457 problem details (application/problem+json).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from urllib.parse import parse_qs

from . import access, adapter, sources as src

DISCLAIMER = ("A forecast, not a water test. SwimSignal estimates sewage pollution risk from overflow, rain and river "
              "data; it is a planning aid, not a safety certificate, and never says water is safe or clean.")
MODIFIED = ("Combined, filtered and modelled by SwimSignal. The forecasts, levels and scores are SwimSignal's own "
            "estimates, not the data providers'. None of the providers endorses SwimSignal.")
PROFILES = ("research", "commercial")
REASONS = {"research": "A source of this part has no licence that lets SwimSignal pass it on yet.",
           "commercial": "A source of this part may not be passed on through a paid API yet."}
MAX_LIMIT = 200


class Problem(Exception):
    def __init__(self, status: int, title: str, detail: str, **extra):
        super().__init__(detail)
        self.status, self.title, self.detail, self.extra = status, title, detail, extra


class _Throttled(Exception):
    def __init__(self, headers: dict, violated: list):
        super().__init__("quota exceeded")
        self.headers, self.violated = headers, violated


def _one(q: dict, key: str, default=None):
    v = q.get(key)
    return v[0] if v else default


def _float(q, key, lo=None, hi=None, default=None):
    v = _one(q, key)
    if v is None:
        return default
    try:
        f = float(v)
    except ValueError:
        raise Problem(400, "Invalid parameter", f"{key} must be a number") from None
    if (lo is not None and f < lo) or (hi is not None and f > hi):
        raise Problem(400, "Invalid parameter", f"{key} must be between {lo} and {hi}")
    return f


def _int(q, key, lo, hi, default):
    v = _one(q, key)
    if v is None:
        return default
    try:
        i = int(v)
    except ValueError:
        raise Problem(400, "Invalid parameter", f"{key} must be a whole number") from None
    if not lo <= i <= hi:
        raise Problem(400, "Invalid parameter", f"{key} must be between {lo} and {hi}")
    return i


def _bbox(q):
    v = _one(q, "bbox")
    if v is None:
        return None
    try:
        w, s, e, n = (float(x) for x in v.split(","))
    except ValueError:
        raise Problem(400, "Invalid parameter", "bbox is min_lon,min_lat,max_lon,max_lat") from None
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        raise Problem(400, "Invalid parameter", "bbox must have min_lon < max_lon and min_lat < max_lat")
    return (w, s, e, n)


def _near(q):
    v = _one(q, "near")
    if v is None:
        return None
    try:
        lat, lon = (float(x) for x in v.split(","))
    except ValueError:
        raise Problem(400, "Invalid parameter", "near is lat,lon") from None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise Problem(400, "Invalid parameter", "near is out of range")
    return (lat, lon)


def _gate(obj, profile: str, seen: set, withheld: list, path: str = ""):
    """Collect every part's sources, and replace a part whose sources this profile may not pass on. Returns the (possibly changed) object."""
    if isinstance(obj, list):
        return [_gate(x, profile, seen, withheld, f"{path}[{i}]") for i, x in enumerate(obj)]
    if not isinstance(obj, dict):
        return obj
    ids = obj.get("sources")
    if isinstance(ids, list) and ids and all(isinstance(x, str) for x in ids):
        if not src.allowed(ids, profile):
            blk = src.blockers(ids, profile)
            withheld.append({"path": path or "/", "blocked_by": sorted({b["source"] for b in blk})})
            return {"withheld": True, "reason": REASONS[profile], "blockers": blk}
        seen.update(ids)
    return {k: (v if k == "sources" else _gate(v, profile, seen, withheld, f"{path}/{k}")) for k, v in obj.items()}


class App:
    def __init__(self, store: adapter.Store, clock: str = "snapshot", keys: access.KeyStore | None = None,
                 limiter: access.Limiter | None = None, accuracy: dict | None = None):
        """keys defaults to the demo key file. limiter None means no rate limit (tests and example files).
        accuracy defaults to fixtures/accuracy.json (make_accuracy.py)."""
        self.store = store
        if accuracy is None:
            f = access.HERE / "fixtures" / "accuracy.json"
            accuracy = json.loads(f.read_text()) if f.exists() else {}
        self.accuracy = accuracy
        self.clock_mode = clock
        self.keys = keys or access.KeyStore()
        self.limiter = limiter

    def clock(self) -> datetime:
        if self.clock_mode == "wall":
            return datetime.now(timezone.utc)
        return self.store.generated_at

    def envelope(self, data, profile: str, links: dict | None = None, extra_sources=()) -> dict:
        seen: set = set(extra_sources)
        withheld: list = []
        data = _gate(data, profile, seen, withheld)
        companies = ", ".join(sorted((self.store.build.get("live_feeds") or {}).get("rows", {}) or {})) or "the companies listed"
        credits = adapter.credit_line(sorted(seen))
        for c in credits:
            c["attribution"] = c["attribution"].replace("{companies}", companies)
        return {"data": data, "meta": {
            "api_version": adapter.API_VERSION,
            "profile": profile,
            "generated_at": self.store.generated_at.isoformat() if self.store.generated_at else None,
            "clock": {"mode": self.clock_mode, "now": self.clock().isoformat()},
            "sources": sorted(seen),
            "attribution": credits,
            "modified": MODIFIED,
            "disclaimer": DISCLAIMER,
            "withheld": withheld,
            "links": links or {},
            "prototype": "Local demonstration only. Not a public service; no uptime, no support, no licence granted.",
        }}

    def performance(self, pid: str) -> dict:
        """How the published spill forecast has done at this place's upstream overflows (fixtures/accuracy.json)."""
        acc = self.accuracy
        spot = (acc.get("spots") or {}).get(pid)
        if not spot:
            return {"place_id": pid, "status": "not_scored",
                    "note": "No scored forecasts for this place's overflows in the window yet."}
        scored = adapter.PARTS["history"]
        svc = acc.get("service") or {}
        return {
            "place_id": pid,
            "status": "scored",
            "label": "Live record of forecasts as published. Scored after the event; not a test on held-back data.",
            "scoring": {"from_day": spot.get("first_day"), "to_day": spot.get("last_day"), "unit": acc.get("unit"),
                        "warn_at": acc.get("warn_at"),
                        "rules": "The Accuracy page's: the forecast standing at 09:00 on each issue day, scored only "
                                 "on days the live spill feeds were complete enough to know the outcome."},
            "spills": {**{k: spot.get(k) for k in ("overflows", "scored_overflows", "overflow_days", "spill_days",
                                                   "forecasts", "hits", "misses", "false_alarms")},
                       "explanation": "Counts of forecasts at the place's upstream overflows, at a spill chance of "
                                      "warn_at or more (where a place right beside the overflow reads High risk). "
                                      "A hit is a spill day forecast at or above it; a miss is a spill day below "
                                      "it; a false alarm is a dry day at or above it. Each day was forecast up to "
                                      "five times, from four days ahead to that morning.",
                       "sources": scored},
            "by_lead": {"rows": (acc.get("by_lead") or {}).get(pid, []),
                        "explanation": "Brier score: the mean squared gap between the chance given and what happened "
                                       "(1 spill, 0 none); lower is better. climatology_brier scores each overflow's "
                                       "long-run spill-day rate instead, so a forecast with skill scores below it.",
                        "sources": scored},
            "service": {"first_scored_day": svc.get("first_scored_day"), "last_scored_day": svc.get("last_scored_day"),
                        "n_scored": svc.get("n_scored"), "by_lead": svc.get("by_lead", []), "sources": scored},
        }

    # --- routing ---
    def handle(self, method: str, path: str, query: str = "", headers: dict | None = None, client: str = "local"):
        """Returns (status, content_type, body_dict)."""
        return self.respond(method, path, query, headers, client)[:3]

    def respond(self, method: str, path: str, query: str = "", headers: dict | None = None, client: str = "local"):
        """Returns (status, content_type, body_dict, extra_headers)."""
        headers = {k.lower(): v for k, v in (headers or {}).items()}
        extra: dict = {}
        try:
            if method not in ("GET", "HEAD"):
                raise Problem(405, "Method not allowed", "The API is read-only: GET only.")
            parts = [p for p in path.split("/") if p]
            if not parts or parts[0] != "v1":
                raise Problem(404, "Not found", "Routes start with /v1/. See /openapi.json.")
            try:
                profile, extra = self._admit(parts[1:], headers.get("x-api-key"), client)
            except _Throttled as t:
                extra = t.headers
                raise Problem(429, "Quota exceeded", f"Over this plan's {' and '.join(t.violated)} limit. "
                              "Wait for the time in Retry-After.",
                              type="https://iana.org/assignments/http-problem-types#quota-exceeded",
                              **{"violated-policies": t.violated}) from None
            q = parse_qs(query, keep_blank_values=False)
            return (*self._route(parts[1:], q, profile), extra)
        except Problem as p:
            body = {"type": p.extra.pop("type", None) or
                    f"https://swimsignal.example/problems/{p.title.lower().replace(' ', '-')}",
                    "title": p.title, "status": p.status, "detail": p.detail, "instance": path, **p.extra}
            if p.status == 401:
                extra["WWW-Authenticate"] = 'ApiKey header="X-API-Key"'
            return p.status, "application/problem+json", body, extra

    def _admit(self, parts, key, client):
        """Check the key and the plan's limits. Returns (profile, headers to add)."""
        found = self.keys.lookup(key)
        if key and found is None:
            raise Problem(401, "Unknown key", "The X-API-Key is not recognised.")
        if found is None and tuple(parts) not in access.OPEN_ROUTES:
            raise Problem(401, "Key required",
                          "Data routes need an X-API-Key. The free research key is for the permitted uses in "
                          "/v1/sources (terms); /v1/status, /v1/coverage and /v1/sources answer without one.")
        plan = found.plan if found else access.PLANS["anonymous"]
        if self.limiter is None:
            return plan.profile, {}
        ok, hdrs, violated = self.limiter.check(f"key:{found.id}" if found else f"ip:{client}", plan)
        if not ok:
            raise _Throttled(hdrs, violated)
        return plan.profile, hdrs

    def _place(self, pid):
        if pid not in self.store.spots:
            raise Problem(404, "Place not found", f"No place with id {pid!r}. Search with /v1/places.")
        return pid

    def _route(self, parts, q, profile):
        st, clock = self.store, self.clock()
        if parts == ["places"]:
            limit = _int(q, "limit", 1, MAX_LIMIT, 20)
            try:
                offset = adapter.decode_cursor(_one(q, "cursor"))
            except ValueError as e:
                raise Problem(400, "Invalid parameter", str(e)) from None
            kind = _one(q, "kind")
            if kind and kind not in ("river", "lake", "coast"):
                raise Problem(400, "Invalid parameter", "kind is river, lake or coast")
            nation = _one(q, "nation")
            if nation and nation not in ("england", "wales", "scotland", "northern_ireland", "ireland"):
                raise Problem(400, "Invalid parameter", "nation is england, wales, scotland, northern_ireland or ireland")
            radius = _float(q, "radius_km", 0.1, 500)
            near = _near(q)
            if radius is not None and near is None and not _one(q, "q"):
                raise Problem(400, "Invalid parameter", "radius_km needs near or q")
            items, town = st.search(q=_one(q, "q"), near=near, radius_km=radius, bbox=_bbox(q), kind=kind, nation=nation)
            page = items[offset:offset + limit]
            links = {"next": f"/v1/places?cursor={adapter.encode_cursor(offset + limit)}"} if offset + limit < len(items) else {}
            data = {"total": len(items), "matched_town": town, "places": page}
            return 200, "application/json", self.envelope(data, profile, links, ["os-open-data"] if town else ())
        if parts == ["point"]:
            lat = _float(q, "lat", -90, 90)
            lon = _float(q, "lon", -180, 180)
            if lat is None or lon is None:
                raise Problem(400, "Missing parameter", "lat and lon are required")
            radius = _float(q, "radius_km", 0.1, 100, 25.0)
            items, _ = st.search(near=(lat, lon), radius_km=radius)
            data = {"query": {"lat": lat, "lon": lon, "radius_km": radius},
                    "point_forecast": {"status": "planned",
                                       "note": "A forecast at any coordinate is planned. Today the API answers with the "
                                               "nearest places that have one."},
                    "nearest_places": items[:10]}
            return 200, "application/json", self.envelope(data, profile)
        if len(parts) >= 2 and parts[0] == "places":
            pid = self._place(parts[1])
            sub = parts[2:]
            if not sub:
                s = st.spots[pid]
                data = {**st.place_summary(s), "links": {k: f"/v1/places/{pid}/{k}" for k in
                        ("conditions", "forecast", "forecasts/issued", "performance", "river-level", "overflows")}}
                return 200, "application/json", self.envelope(data, profile)
            if sub == ["conditions"]:
                return 200, "application/json", self.envelope(st.conditions(pid, clock), profile)
            if sub == ["forecast"]:
                days = _int(q, "days", 1, 5, 5)
                return 200, "application/json", self.envelope(st.forecast(pid, days), profile)
            if sub == ["forecasts", "issued"]:
                limit = _int(q, "limit", 1, MAX_LIMIT, 50)
                try:
                    offset = adapter.decode_cursor(_one(q, "cursor"))
                except ValueError as e:
                    raise Problem(400, "Invalid parameter", str(e)) from None
                since, until = _one(q, "from"), _one(q, "to")
                for name, v in (("from", since), ("to", until)):
                    if v and adapter.parse_time(v) is None:
                        raise Problem(400, "Invalid parameter", f"{name} must be an ISO 8601 time")
                res = st.issued(pid, since=since and adapter.parse_time(since).isoformat(),
                                until=until and adapter.parse_time(until).isoformat(), limit=limit, offset=offset)
                nxt = res.pop("next_offset")
                for issue in res["issues"]:
                    issue["sources"] = adapter.PARTS["history"]
                links = {"next": f"/v1/places/{pid}/forecasts/issued?cursor={adapter.encode_cursor(nxt)}"} if nxt else {}
                return 200, "application/json", self.envelope(res, profile, links)
            if sub == ["performance"]:
                return 200, "application/json", self.envelope(self.performance(pid), profile)
            if sub == ["river-level"]:
                return 200, "application/json", self.envelope(st.river_level(pid, clock), profile)
            if sub == ["overflows"]:
                return 200, "application/json", self.envelope(st.overflows(pid, clock), profile)
            raise Problem(404, "Not found", f"No route /v1/places/{pid}/{'/'.join(sub)}")
        if parts == ["layers", "places.geojson"]:
            date = _one(q, "date")
            if date and adapter.parse_time(date + "T00:00:00") is None:
                raise Problem(400, "Invalid parameter", "date is YYYY-MM-DD")
            fc = st.places_layer(date=date, bbox=_bbox(q))
            fc["sources"] = adapter.PARTS["pollution_forecast"] + (
                ["openstreetmap"] if any(f["properties"]["place_source"] == "openstreetmap" for f in fc["features"]) else [])
            return 200, "application/geo+json", self.envelope(fc, profile)
        if parts == ["layers", "overflows.geojson"]:
            fc = st.overflows_layer(bbox=_bbox(q))
            fc["sources"] = adapter.PARTS["overflows"]
            return 200, "application/geo+json", self.envelope(fc, profile)
        if parts == ["coverage"]:
            return 200, "application/json", self.envelope(st.coverage(), profile)
        if parts == ["sources"]:
            data = {"statuses": {
                "open": "May be passed on commercially with attribution.",
                "open_share_alike": "As open; adapted material or a derived database keeps the same licence.",
                "access_terms": "The data is open but the free route we use forbids commercial use.",
                "permission_needed": "No usable licence yet; ask the publisher in writing first.",
                "not_redistributable": "Terms forbid reuse, display or republishing without permission."},
                "sources": src.SOURCES,
                "research_terms": {**access.RESEARCH_TERMS, "source_conditions": access.source_conditions()},
                "profiles": {k: list(v) for k, v in src.ALLOWED.items()},
                # source_ids, not sources: this is a record about the data, not a part made from it, so the gate
                # must not withhold it or add its sources to the attribution.
                "models": [{**m, **{stage: [{("source_ids" if k == "sources" else k): v for k, v in i.items()}
                                            for i in m[stage]] for stage in ("training", "live")}}
                           for m in src.MODELS]}
            return 200, "application/json", self.envelope(data, profile)
        if parts == ["status"]:
            return 200, "application/json", self.envelope(st.status(clock), profile)
        raise Problem(404, "Not found", f"No route /v1/{'/'.join(parts)}")


def dumps(body) -> bytes:
    return json.dumps(body, ensure_ascii=False, indent=2).encode()
