"""Turn SwimSignal's published site files into the intelligence API's resources.

The API computes nothing new. Every value comes from a file the site build already writes (data/spots.json,
data/spot/<id>.json, data/upstream/<id>.json, data/places.json) or from the issued-forecast history
(issued-YYYY-MM.parquet in the state release, src/dipcast/issue_history.py). So the API can never say something
the public page did not, which docs/MARKETS-2026-10.md section 2 asks for ("one forecast for everyone").

Each resource carries `sources`: the ids in sources.py that its values were made from. The server uses them to
build the credit line and, under the commercial profile, to withhold a part whose sources may not be passed on.

Nothing here writes a file, opens a network connection or imports the build code.
"""

from __future__ import annotations

import base64
import csv
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from . import sources as src

REPO = Path(__file__).resolve().parents[3]
API_VERSION = "1.0.0-prototype"
LEVELS = ("low", "moderate", "high", "very_high", "unknown")
SCORE_CUTS = (15, 40, 70)            # src/dipcast/model/transport.py, SCORE_CUTS
ECOLI_LINE = 900                     # cfu/100 ml, the E. coli model's target (assumptions.ecoli_model.target)
STALE_LEVEL_H = 24                   # a gauge reading older than this is stale (the redesign's rule)

# Which upstream sources each part of a response is made from.
PARTS = {
    "place": ["ea-bathing-water", "os-open-data"],
    "pollution_now": ["storm-overflow-hub", "ea-edm", "os-open-data"],
    "pollution_forecast": ["storm-overflow-hub", "ea-edm", "company-event-layers", "os-open-data", "open-meteo",
                           "met-office-via-open-meteo", "era5-land"],
    "ecoli_probability": ["ea-bathing-water", "ea-water-quality-archive", "open-meteo", "met-office-via-open-meteo"],
    "river_level": ["ea-flood-monitoring"],
    "water_temperature": ["open-meteo", "haduk-grid"],
    "weather": ["open-meteo"],
    "samples": ["ea-bathing-water"],
    "overflows": ["storm-overflow-hub", "ea-edm", "os-open-data"],
    "overflow_spill_chances": ["storm-overflow-hub", "ea-edm", "open-meteo", "met-office-via-open-meteo"],
    "history": ["storm-overflow-hub", "ea-edm", "os-open-data", "open-meteo", "met-office-via-open-meteo"],
}


def level_of(score: int | None) -> str:
    if score is None:
        return "unknown"
    if score < SCORE_CUTS[0]:
        return "low"
    if score < SCORE_CUTS[1]:
        return "moderate"
    if score < SCORE_CUTS[2]:
        return "high"
    return "very_high"


def score_of(risk) -> int | None:
    """The 0-100 score the page shows (transport.shown_score): the 3 dp risk times 100, rounded half up."""
    if risk is None or (isinstance(risk, float) and math.isnan(risk)):
        return None
    return math.floor(round(float(risk), 3) * 100 + 0.5)


def parse_time(s) -> datetime | None:
    if not s:
        return None
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00").replace(" ", "T", 1))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def hours_between(a: datetime | None, b: datetime | None) -> float | None:
    if a is None or b is None:
        return None
    return round((b - a).total_seconds() / 3600, 1)


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def encode_cursor(offset: int) -> str:
    return base64.urlsafe_b64encode(f"o:{offset}".encode()).decode().rstrip("=")


def decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)).decode()
        return max(0, int(raw.split(":", 1)[1]))
    except (ValueError, IndexError):
        raise ValueError("cursor is not one this API issued") from None


class Store:
    """A read-only view of one site build's data folder, and optionally the issued-forecast history."""

    def __init__(self, data_dir: Path, history: Path | None = None, catalogue_dir: Path = REPO):
        self.data_dir = Path(data_dir)
        main = json.loads((self.data_dir / "spots.json").read_text())
        self.generated_at = parse_time(main["generated_at"])
        self.build = main.get("build", {})
        self.ecoli_check = main.get("ecoli_check", {})
        self.lead_skill = main.get("lead_skill", {})
        self.credits = main.get("credits", {})
        self.spots = {s["id"]: s for s in main["spots"]}
        self.nation = self._nations(catalogue_dir)
        names = self.data_dir / "places.json"
        self.place_names = json.loads(names.read_text()).get("places", []) if names.exists() else []
        self.history = self._load_history(history) if history else {}

    # --- loading ---
    @staticmethod
    def _nations(root: Path) -> dict:
        out = {}
        for name in ("spots.csv", "spots-osm.csv", "spots-scotland.csv"):
            p = root / name
            if not p.exists():
                continue
            with p.open(newline="") as f:
                for row in csv.DictReader(f):
                    out[row["id"]] = "scotland" if row.get("area") == "Scotland" else "england"
        return out

    @staticmethod
    def _load_history(path: Path) -> dict:
        """{place_id: [row, ...]} from a JSON-lines file or a folder of issued-YYYY-MM.parquet files."""
        rows = []
        path = Path(path)
        if path.is_file() and path.suffix == ".jsonl":
            rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        elif path.is_dir():
            files = sorted(path.glob("issued-*.parquet"))
            if files:
                import pandas as pd   # only for the opt-in parquet route; the committed sample is JSON lines
                df = pd.concat([pd.read_parquet(f) for f in files])
                df["issued_at"] = df["issued_at"].map(lambda t: t.isoformat())
                rows = df[["issue_id", "issued_at", "spot", "record"]].to_dict("records")
            rows += [json.loads(line) for f in sorted(path.glob("*.jsonl")) for line in f.read_text().splitlines()
                     if line.strip()]
        out: dict[str, list] = {}
        for r in rows:
            rec = r["record"] if isinstance(r["record"], dict) else json.loads(r["record"])
            out.setdefault(r["spot"], []).append({"issue_id": r["issue_id"], "issued_at": r["issued_at"], "record": rec})
        for v in out.values():
            v.sort(key=lambda r: r["issued_at"])
        return out

    def detail(self, place_id: str, kind: str) -> dict | None:
        p = self.data_dir / kind / f"{place_id}.json"
        return json.loads(p.read_text()) if p.exists() else None

    # --- places ---
    def place_summary(self, s: dict) -> dict:
        nation = self.nation.get(s["id"], "england")
        osm = s.get("source") == "openstreetmap"
        has_forecast = bool(s.get("days"))
        place_sources = list(PARTS["place"])
        if osm:
            place_sources = ["openstreetmap", "os-open-data"]
        elif nation == "scotland":
            place_sources = ["sepa-bathing-list", "os-open-data"]
        return {
            "id": s["id"],
            "name": s["name"],
            "kind": s.get("kind"),
            "waterbody": s.get("river") or (s.get("location") or {}).get("watercourse"),
            "nation": nation,
            "area": s.get("area"),
            "location": {"lat": s["lat"], "lon": s["lon"]},
            "designated_bathing_water": s.get("source") == "designated",
            "place_source": s.get("source"),
            "capabilities": {
                "pollution_forecast": "current" if has_forecast else "none",
                "pollution_forecast_note": None if has_forecast else
                    "No monitored overflow upstream within the model's reach, so no sewage spill forecast is made.",
                "ecoli_probability": "experimental" if any(d.get("p_ecoli_gt900") is not None for d in s.get("days") or [])
                                     else "none",
                "river_level": "current" if s.get("river_state") else "none",
                "overflows": "current" if (s.get("upstream_summary") or {}).get("overflows") else "none",
                "scotland_trial": nation == "scotland",
            },
            "sources": place_sources,
        }

    def search(self, q=None, near=None, radius_km=None, bbox=None, kind=None, nation=None):
        """Places matching every filter given. near=(lat, lon) sorts by distance; q matches a place's own name,
        water or area, or a town in places.json, whose position then acts as `near`."""
        matched_town = None
        items = list(self.spots.values())
        if q:
            ql = q.strip().lower()
            direct = [s for s in items if ql in " ".join(str(s.get(k) or "") for k in ("name", "river", "area")).lower()]
            if direct:
                items = direct
            else:
                towns = [t for t in self.place_names if t[0].lower() == ql] or \
                        [t for t in self.place_names if t[0].lower().startswith(ql)]
                if not towns:
                    return [], None
                matched_town = {"name": towns[0][0], "lat": towns[0][1], "lon": towns[0][2], "source": "os-open-data"}
                near = near or (towns[0][1], towns[0][2])
                radius_km = radius_km or 50.0
        if kind:
            items = [s for s in items if s.get("kind") == kind]
        if nation:
            items = [s for s in items if self.nation.get(s["id"], "england") == nation]
        if bbox:
            w, so, e, n = bbox
            items = [s for s in items if w <= s["lon"] <= e and so <= s["lat"] <= n]
        out = []
        for s in items:
            p = self.place_summary(s)
            if near:
                p["distance_km"] = round(haversine_km(near[0], near[1], s["lat"], s["lon"]), 2)
                if radius_km is not None and p["distance_km"] > radius_km:
                    continue
            out.append(p)
        out.sort(key=lambda p: (p.get("distance_km", 0), p["name"]))
        return out, matched_town

    # --- conditions now ---
    def freshness(self, label: str, at: datetime | None, clock: datetime, stale_after_h: float | None) -> dict:
        age = hours_between(at, clock)
        return {"component": label, "as_of": at.isoformat() if at else None, "age_hours": age,
                "stale": None if age is None or stale_after_h is None else age > stale_after_h,
                "stale_after_hours": stale_after_h}

    def conditions(self, place_id: str, clock: datetime) -> dict | None:
        s = self.spots.get(place_id)
        if s is None:
            return None
        now = s.get("now") or {}
        q = s.get("query") or {}
        issued = parse_time(q.get("issued_at")) or self.generated_at
        score = score_of(now.get("risk")) if now.get("label") != "unknown" else None
        src_now = now.get("source") or {}
        pollution = {
            "level": level_of(score),
            "score": score,
            "exposure_index": now.get("risk") if score is not None else None,
            "meaning": "A 0-100 index of sewage reaching this place from upstream overflows, weighted by distance, "
                       "travel time, dilution and die-off. Not a probability and not a water test.",
            "overflows": {
                "monitored_upstream": now.get("monitored_upstream"),
                "discharging_now": now.get("discharging_upstream"),
                "spilled_last_48h": now.get("recent_upstream"),
                "feed_down": now.get("feed_down_upstream"),
                "feed_stale": now.get("stale_upstream"),
                "no_live_feed": now.get("no_feed_upstream"),
            },
            "main_source": {"overflow_id": src_now.get("site_id"), "name": src_now.get("site_name"),
                            "distance_km": src_now.get("distance_km"), "travel_hours": src_now.get("travel_h"),
                            "share": src_now.get("share")} if src_now else None,
            "expected_to_clear_at": now.get("clears_at"),
            "sources": PARTS["pollution_now"] + (["scottish-water-live"] if self.nation.get(place_id) == "scotland" else []),
        }
        if not s.get("days"):
            pollution["note"] = "No sewage spill forecast here: no monitored overflow upstream within reach."
        rs = s.get("river_state")
        river = self._river(rs, clock) if rs else None
        wt = s.get("water_temp_est")
        water_temp = {"value_c": wt.get("temp_c"), "date": wt.get("date"), "kind": "estimate",
                      "method": wt.get("route"), "tested": bool(wt.get("tested")),
                      "note": "Estimated from air temperature, not measured.",
                      "sources": PARTS["water_temperature"]} if wt else None
        today = ((s.get("weather") or {}).get("days") or [None])[0]
        weather = {**{k: today.get(k) for k in ("date", "tmax", "wind_kmh", "gust_kmh", "sunrise", "sunset")},
                   "units": {"tmax": "°C", "wind_kmh": "km/h", "gust_kmh": "km/h", "sunrise": "local time",
                             "sunset": "local time"},
                   "sources": PARTS["weather"]} if today else None
        lab = s.get("lab_sample")
        cls = s.get("classification") or {}
        algae = s.get("algae")
        samples = {
            "latest_ecoli": {"taken_at": lab["taken_at"], "cfu_per_100ml": lab.get("ecoli")} if lab else None,
            "typical_ecoli": s.get("ecoli_typical"),
            "classification": {"class": cls.get("class"), "year": cls.get("year")} if cls.get("class") else None,
            "algae_latest_check": {k: algae.get(k) for k in ("date", "phrase", "n_checks", "n_seen", "season")} if algae else None,
            "official_profile_url": cls.get("url"),
            "sources": PARTS["samples"],
        } if (lab or cls or algae) else None
        flood = s.get("flood_alerts")
        fresh = [self.freshness("pollution_now", issued, clock, 8.0)]
        if river:
            fresh.append(self.freshness("river_level", parse_time(rs.get("observed_at")), clock, STALE_LEVEL_H))
        feeds = [parse_time(f.get("updated_at")) for f in now.get("quiet_by_feed") or [] if f.get("updated_at")]
        if feeds:
            fresh.append(self.freshness("overflow_feeds_oldest", min(feeds), clock, 6.0))
        rain_at = parse_time((s.get("assumptions") or {}).get("rain_issued_at"))
        if rain_at:
            fresh.append(self.freshness("rain_forecast", rain_at, clock, 12.0))
        return {
            "place_id": place_id,
            "issued_at": issued.isoformat() if issued else None,
            "pollution": pollution,
            "river_level": river,
            "water_temperature": water_temp,
            "weather_today": weather,
            "samples": samples,
            "flood_alerts": {"count": len(flood), "sources": ["ea-flood-monitoring"]} if flood is not None else None,
            "freshness": fresh,
        }

    def _river(self, rs: dict, clock: datetime) -> dict:
        obs = parse_time(rs.get("observed_at"))
        rise = rs.get("rise_6h_m")
        trend = None
        if rise is not None:
            trend = {"change_m": rise, "from": rs.get("rise_from"), "to": rs.get("rise_to"),
                     "direction": "rising" if rise > 0.01 else "falling" if rise < -0.01 else "steady",
                     "steady_band_m": 0.01}
        age = hours_between(obs, clock)
        return {
            "station": {"name": rs.get("station"), "id": rs.get("rloi"), "measure": rs.get("measure"),
                        "river": rs.get("river"), "lat": rs.get("station_lat"), "lon": rs.get("station_lon"),
                        "distance_km": rs.get("distance_km"), "same_river": rs.get("same_river")},
            "level_m": rs.get("level_m"),
            "typical_range_m": {"low": rs.get("typical_low_m"), "high": rs.get("typical_high_m")},
            "position_in_typical_range": rs.get("index"),
            "state": rs.get("label"),
            "trend_6h": trend,
            "observed_at": rs.get("observed_at"),
            "age_hours": age,
            "stale": None if age is None else age > STALE_LEVEL_H,
            "sources": PARTS["river_level"],
        }

    def river_level(self, place_id: str, clock: datetime) -> dict | None:
        s = self.spots.get(place_id)
        if s is None:
            return None
        rs = s.get("river_state")
        return {"place_id": place_id, "available": bool(rs),
                "reading": self._river(rs, clock) if rs else None,
                "reason": None if rs else "No Environment Agency gauge is matched to this place."}

    # --- forecasts ---
    def forecast(self, place_id: str, days: int = 5) -> dict | None:
        s = self.spots.get(place_id)
        if s is None:
            return None
        a = s.get("assumptions") or {}
        ens = a.get("rain_ensemble") or {}
        scope = s.get("ecoli_scope") or {}
        out_days = []
        for d in (s.get("days") or [])[:days]:
            score = score_of(d.get("risk")) if d.get("risk") is not None else None
            band = d.get("band")
            src_d = d.get("source") or {}
            day = {
                "date": d["date"],
                "pollution": {
                    "level": level_of(score), "score": score, "exposure_index": d.get("risk"),
                    "rain_ensemble_range": {"low_index": band["low"], "high_index": band["high"],
                                            "members": ens.get("members"),
                                            "kind": "ensemble_spread"} if band else None,
                    "expected_spilling_overflows": d.get("expected_spilling_overflows"),
                    "from_new_spills_index": d.get("risk_from_later_spills"),
                    "main_source": {"overflow_id": src_d.get("site_id"), "name": src_d.get("site_name"),
                                    "travel_hours": src_d.get("travel_h")} if src_d else None,
                    "data_status": d.get("data_status"),
                    "rain_missing_share": d.get("rain_missing_share"),
                    "sources": PARTS["pollution_forecast"],
                },
                "rain_48h": {"mm": d.get("rain_48h_mm"), "coverage": d.get("rain_48h_coverage"),
                             "window": "the 48 hours before the day's sampling hour, at the place",
                             "sources": ["open-meteo", "met-office-via-open-meteo"]}
                            if d.get("rain_48h_mm") is not None else None,
                "ecoli_exceedance": {
                    "threshold_cfu_per_100ml": ECOLI_LINE,
                    "probability": d["p_ecoli_gt900"],
                    "status": "experimental",
                    "in_validated_season": d.get("in_validated_season"),
                    "sources": PARTS["ecoli_probability"],
                } if d.get("p_ecoli_gt900") is not None else None,
            }
            out_days.append(day)
        live = (self.ecoli_check or {}).get("live") or {}
        return {
            "place_id": place_id,
            "issued_at": (s.get("query") or {}).get("issued_at"),
            "model_version": a.get("version"),
            "rain_forecast": {"model": ens.get("model"), "members": ens.get("members"),
                              "issued_at": a.get("rain_issued_at") or ens.get("issued_at")},
            "uncertainty": {
                "kind": "ensemble_spread",
                "explanation": "rain_ensemble_range is the lowest and highest exposure index across the rain "
                               "ensemble's members. It shows how much the rain forecast alone moves the figure. It is "
                               "not a calibrated interval, it leaves out model and place uncertainty, and it need not "
                               "contain the headline index, which is made from a different rain input.",
                "calibrated_intervals": "planned",
            },
            "ecoli_scope": {"validated_on": scope.get("note"), "validated_months": scope.get("season_validated_months"),
                            "live_check": {"samples": live.get("n_samples"), "sites": live.get("n_sites"),
                                           "auc": live.get("auc"), "skill": live.get("skill")} if live else None},
            "lead_skill": self.lead_skill or None,
            "days": out_days,
            "available": bool(out_days),
        }

    def issued(self, place_id: str, since=None, until=None, limit: int = 50, offset: int = 0) -> dict | None:
        if place_id not in self.spots:
            return None
        rows = self.history.get(place_id, [])
        if since:
            rows = [r for r in rows if r["issued_at"] >= since]
        if until:
            rows = [r for r in rows if r["issued_at"] <= until]
        page = rows[offset:offset + limit]
        issues = []
        for r in page:
            rec = r["record"]
            issues.append({
                "issue_id": r["issue_id"],
                "issued_at": r["issued_at"],
                "published_at": None,
                "model_version": rec.get("model"),
                "now": {"level": (rec.get("nowLevel") or "unknown").replace(" ", "_"), "score": rec.get("nowScore"),
                        "discharging_upstream": rec.get("discharging"), "spilled_last_48h": rec.get("recent"),
                        "monitors_reporting": rec.get("reporting"), "monitored_upstream": rec.get("upstream")},
                "days": [{"date": d["date"], "level": (d.get("level") or "unknown").replace(" ", "_"),
                          "score": d.get("score"), "expected_spilling_overflows": d.get("expect"),
                          "rain_mm": d.get("rain"), "main_cause": d.get("by"), "rain_missing_share": d.get("missing")}
                         for d in rec.get("days") or []],
            })
        nxt = offset + limit if offset + limit < len(rows) else None
        return {"place_id": place_id, "total": len(rows), "issues": issues, "next_offset": nxt,
                "kept_since": self.history[place_id][0]["issued_at"] if self.history.get(place_id) else None}

    # --- overflows ---
    def overflows(self, place_id: str, clock: datetime) -> dict | None:
        if place_id not in self.spots:
            return None
        up = self.detail(place_id, "upstream") or {}
        det = self.detail(place_id, "spot") or {}
        chances = {c["site_id"]: c for c in det.get("contributors") or []}
        days = [d["date"] for d in (self.spots[place_id].get("days") or [])]
        out = []
        for o in up.get("overflows") or []:
            c = chances.get(o["site_id"], {})
            status = {1: "discharging", 0: "not_discharging", -1: "offline"}.get(o.get("status"), "unknown")
            if o.get("data_state") in ("stale", "no_feed"):
                status = o["data_state"]
            out.append({
                "overflow_id": o["site_id"],
                "name": o.get("site_name"),
                "operator": o.get("company"),
                "receiving_watercourse": o.get("receiving_watercourse"),
                "location": {"lat": o.get("lat"), "lon": o.get("lon")},
                "distance_km": o.get("distance_km"),
                "travel_hours": o.get("travel_h"),
                "reach_weight": o.get("weight"),
                "status": status,
                "feed_updated_at": o.get("feed_updated_at"),
                "feed_age_hours": hours_between(parse_time(o.get("feed_updated_at")), clock),
                "latest_event": {"start": c.get("latest_event_start") or o.get("latest_event_start"),
                                 "end": c.get("latest_event_end") or o.get("latest_event_end")},
                "long_term_average_spills_per_year": round(o["lta_spills"], 1) if o.get("lta_spills") is not None else None,
                "spill_chance_by_day": [{"date": dt, "probability": p} for dt, p in zip(days, c.get("p_spill_days") or [])]
                                       or None,
            })
        return {"place_id": place_id, "generated_at": up.get("generated_at"), "count": len(out), "overflows": out,
                "status_meaning": {"discharging": "the operator's monitor reports a discharge now",
                                   "not_discharging": "a current feed reports no discharge",
                                   "offline": "no status: the monitor is offline or missing from a feed that answered",
                                   "stale": "a status from a feed that has not updated recently; it may be frozen",
                                   "no_feed": "the operator has no live feed SwimSignal reads"},
                "never_says": "A quiet list is never an unqualified 'no spills': read status and feed_age_hours.",
                "sources": PARTS["overflows"]}

    # --- map layers ---
    def places_layer(self, date: str | None = None, bbox=None) -> dict:
        feats = []
        for s in self.spots.values():
            if bbox and not (bbox[0] <= s["lon"] <= bbox[2] and bbox[1] <= s["lat"] <= bbox[3]):
                continue
            days = {d["date"]: d for d in s.get("days") or []}
            d = days.get(date) if date else None
            if date and d is None:
                score = None
            elif d is not None:
                score = score_of(d.get("risk"))
            else:
                score = score_of((s.get("now") or {}).get("risk")) if (s.get("now") or {}).get("label") != "unknown" else None
            feats.append({"type": "Feature", "id": s["id"],
                          "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]},
                          "properties": {"id": s["id"], "name": s["name"], "kind": s.get("kind"),
                                         "nation": self.nation.get(s["id"], "england"),
                                         "level": level_of(score), "score": score, "date": date or "now",
                                         "place_source": s.get("source"),
                                         "licence": "ODbL 1.0" if s.get("source") == "openstreetmap" else None}})
        return {"type": "FeatureCollection", "features": feats}

    def overflows_layer(self, bbox=None) -> dict:
        seen = {}
        for pid in self.spots:
            for o in (self.detail(pid, "upstream") or {}).get("overflows") or []:
                if o["site_id"] in seen or o.get("lat") is None:
                    continue
                if bbox and not (bbox[0] <= o["lon"] <= bbox[2] and bbox[1] <= o["lat"] <= bbox[3]):
                    continue
                status = {1: "discharging", 0: "not_discharging", -1: "offline"}.get(o.get("status"), "unknown")
                if o.get("data_state") in ("stale", "no_feed"):
                    status = o["data_state"]
                seen[o["site_id"]] = {"type": "Feature", "id": o["site_id"],
                                      "geometry": {"type": "Point", "coordinates": [o["lon"], o["lat"]]},
                                      "properties": {"overflow_id": o["site_id"], "name": o.get("site_name"),
                                                     "operator": o.get("company"), "status": status,
                                                     "feed_updated_at": o.get("feed_updated_at")}}
        return {"type": "FeatureCollection", "features": list(seen.values())}

    # --- coverage and status ---
    def coverage(self) -> dict:
        counts: dict = {}
        for s in self.spots.values():
            n = self.nation.get(s["id"], "england")
            c = counts.setdefault(n, {"places": 0, "with_pollution_forecast": 0, "with_river_level": 0, "by_kind": {}})
            c["places"] += 1
            c["with_pollution_forecast"] += bool(s.get("days"))
            c["with_river_level"] += bool(s.get("river_state"))
            c["by_kind"][s.get("kind")] = c["by_kind"].get(s.get("kind"), 0) + 1
        return {"places_in_this_build": counts, "places_in_full_build": self.build.get("spots"),
                "capabilities": CAPABILITIES}

    def status(self, clock: datetime) -> dict:
        feeds = (self.build.get("live_feeds") or {})
        return {
            "generated_at": self.generated_at.isoformat() if self.generated_at else None,
            "age_hours": hours_between(self.generated_at, clock),
            "build": {k: self.build.get(k) for k in ("spots", "forecast_ok", "forecast_failed", "no_forecast_possible",
                                                     "today_rain_unavailable", "river_levels_stale")},
            "overflow_feeds": {"polled_at": feeds.get("polled_at"), "records_by_operator": feeds.get("rows"),
                               "down": feeds.get("down"), "short": feeds.get("short")},
            "update_cadence": "The site build is scheduled every 30 minutes; GitHub starts runs when it can "
                              "(median 2.9 h apart, 13-28 Sep 2026).",
        }


# What the API can say today, and what waits for Galileo or for a licence. Kept here so /v1/coverage and the docs
# site cannot drift apart. "current": in the public product now. "trial": live but labelled a trial.
# "experimental": served, with a stated weak or untested skill. "planned": designed, not built.
# "research": a Galileo experiment, not a forecast anyone is told.
CAPABILITIES = [
    {"capability": "Sewage spill exposure forecast, 5 days, river and lake places", "status": "current",
     "nations": ["england"], "note": "Overflows of nine English companies with live feeds."},
    {"capability": "Sewage spill exposure forecast, Scotland", "status": "trial", "nations": ["scotland"],
     "note": "20 places, labelled a trial until Gate B. Live statuses need Scottish Water's written licence before any paid use."},
    {"capability": "Live overflow status upstream of a place", "status": "current", "nations": ["england", "scotland"],
     "note": "Never an unqualified 'none': counts of monitors reporting are always given."},
    {"capability": "River level and 6-hour trend at the matched EA gauge", "status": "current", "nations": ["england"],
     "note": ""},
    {"capability": "Rain-ensemble spread of the exposure index", "status": "current", "nations": ["england"],
     "note": "Three members; not a calibrated interval."},
    {"capability": "Probability that E. coli exceeds 900 cfu/100 ml", "status": "experimental", "nations": ["england"],
     "note": "Validated on EA river bathing waters May-September; the live check in this build shows no skill (AUC 0.51, 39 samples)."},
    {"capability": "Issued-forecast history, as each issue said it", "status": "current", "nations": ["england", "scotland"],
     "note": "Kept from October 2026. published_at (when the page went live) is not recorded yet."},
    {"capability": "Water temperature estimate", "status": "current", "nations": ["england"],
     "note": "Estimated from air temperature; untested outside the stated routes."},
    {"capability": "Calibrated forecast intervals for E. coli", "status": "research", "nations": ["england"],
     "note": "Galileo PR 5: system-held-out conformal gives 83% coverage at 80%. Not in the product."},
    {"capability": "Issue-time rain from several weather models", "status": "research", "nations": ["england"],
     "note": "Galileo: archived GFS at issue time, C3 0.403 against 0.330 (development rows; holdout sealed)."},
    {"capability": "Environmental state at places with no gauge (river network world model)", "status": "research",
     "nations": ["england"], "note": "Galileo spatiotemporal workstream, started Dec 2026."},
    {"capability": "Forecasts at any coordinate", "status": "planned", "nations": ["england"],
     "note": "The static site's click-anywhere data exists; no API route yet."},
    {"capability": "Forecasts every 15 minutes or hourly", "status": "planned", "nations": ["england"],
     "note": "Depends on the live forecast engine workstream; today about every 30 minutes at best."},
    {"capability": "Wales, Northern Ireland and Republic of Ireland pollution forecasts", "status": "planned",
     "nations": ["wales", "northern_ireland", "ireland"],
     "note": "No overflow data with a usable licence yet (Dŵr Cymru, NI Water); Ireland publishes none."},
    {"capability": "Webhooks and portfolio alerts", "status": "planned", "nations": ["england"], "note": ""},
]


def credit_line(source_ids) -> list[dict]:
    seen, out = set(), []
    for sid in source_ids:
        if sid in seen:
            continue
        seen.add(sid)
        s = src.BY_ID[sid]
        out.append({"source": sid, "licence": s["licence"], "attribution": s["attribution"]})
    return out
