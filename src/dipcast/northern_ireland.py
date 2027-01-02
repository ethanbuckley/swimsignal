"""Bathing waters in Northern Ireland from DAERA, kept separate from our inland forecast: SwimSignal
makes no forecast in Northern Ireland, and nothing here is a statement about today's water.

DAERA's Bathing Water Quality Dashboard reads an ArcGIS layer, "Bathing Water Monitoring Points
Public View", which DAERA lets anyone reuse under the Open Government Licence v3.0. For each of its
33 waters it gives the name, coast or inland, confirmed or candidate, a link to the bathing water
profile, a water quality indicator and the sampling time that goes with it. It answered GitHub's
runners on 4 Oct 2026. The samples themselves are HTML tables on DAERA's website, not read here.

One request per build. A good answer is kept in the cache; if DAERA does not answer, the kept copy
is shown with its date for up to three days, then the list says it is unavailable. Rain figures
are left out on purpose (plan section 11, item 5): the list holds DAERA's information only.

`attach_extras` makes two more requests to the same DAERA open-data organisation (Dec 2026, see
docs/NORTHERN-IRELAND-AUDIT-2026-12.md):

- "Bathing Waters Predictive Modelling view": DAERA's daily pollution prediction at the six waters
  in its model (Castlerock, Portrush East Strand, Waterfoot, Ballyholme, Ballywalter, Newcastle).
  Out of season it reads "No Prediction Currently Available", which shows nothing. A dated
  prediction for today is shown in DAERA's own words, never turned into a SwimSignal level.
- "Blue Green Algae Confirmed Locations PublicView" (NIEA, Open Government Licence v3.0, updated
  weekly): places where NIEA confirmed a visible bloom as blue-green algae, each with the date of
  its latest confirmation. A water gets a line when a confirmation within ALGAE_KM fell in the
  last ALGAE_DAYS. No confirmation is not a clearance: blooms go unreported.

Each fails on its own: a water then simply lacks that line.
"""

from __future__ import annotations

import json
import os
import re
from datetime import UTC, date, datetime
from html import escape
from pathlib import Path

import httpx

from dipcast import config, rain_history, typical
from dipcast.coastal import TZ, instant, when

LAYER = ("https://services-eu1.arcgis.com/kswen6BYexuc1SUk/arcgis/rest/services/"
         "Bathing_Water_Monitoring_Points_Public_View_PRD/FeatureServer/0/query")
FIELDS = ("Unique_Site_ID_Code,Site_name,Type,Status,Activity,Profile__URL,water_quality_indicator,"
          "Sampling_datetime")
SOURCE = "https://www.daera-ni.gov.uk/articles/bathing-water-quality-dashboard"
ABOUT = "https://www.daera-ni.gov.uk/articles/about-bathing-water-quality"
LICENCE = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
CREDIT = ("Contains public sector information licensed under the Open Government Licence v3.0: "
          "DAERA bathing water monitoring points.")
PROFILE = re.compile(r"https://www\.daera-ni\.gov\.uk/[^\s\"'<>]+\Z")
# The layer's coded values and DAERA's names for them, from its field domain on 4 Oct 2026.
INDICATORS = {"Excellent": "Excellent water quality", "Good": "Good water quality",
              "Satisfactory": "Satisfactory water quality", "NoBathing": "Temporary advice against bathing"}
# Season-long advice DAERA states on its "About bathing water quality" page, read 4 Oct 2026. Keyed by the layer's
# Unique_Site_ID_Code: the year of the season, the words during that year, and the words once the year has turned. A
# warning is never dropped because it is old: until 25 Dec 2026 this one would have left the page at the New Year,
# although DAERA rated the water Poor again on 8 October 2026. Only a person who has read DAERA's page changes it.
SEASON_ADVICE = {30203: (2026, "DAERA advises against bathing here for the 2026 bathing season, after a Poor rating in 2025.",
                         "DAERA advised against bathing here for the whole 2026 bathing season and rated the water Poor in 2025 and "
                         "2026. Its advice for later seasons has not been read here: check with DAERA before you swim.")}
CACHE = config.CACHE / "northern_ireland.json"
ORG = "https://services-eu1.arcgis.com/kswen6BYexuc1SUk/arcgis/rest/services/"
PREDICTIONS = ORG + "Bathing_Waters_Predictive_Modelling_view/FeatureServer/0/query"
PREDICTION_FIELDS = "Unique_Site_ID_Code,pm_in_scope,pm_current_prediction,pm_current_prediction_for,pm_publish_override"
NO_PREDICTION = "no prediction currently available"
ALGAE = ORG + "BGA_Confirmed_Locations_PublicView/FeatureServer/0/query"
ALGAE_FIELDS = "SiteName,DateLatestConfirmedReport"
ALGAE_SOURCE = "https://www.daera-ni.gov.uk/articles/blue-green-algae-confirmed-locations"
ALGAE_ADVICE = "https://publichealth.hscni.net/directorates/public-health/health-protection/severe-weather/health-risk-humans-blue-green-algae"
ALGAE_CREDIT = ("Blue-green algae confirmations: Northern Ireland Environment Agency, under the Open Government "
                "Licence v3.0; contains Ordnance Survey of Northern Ireland information.")
ALGAE_KM = 1.0
ALGAE_DAYS = 365
PREDICTIONS_SWITCH = "DIPCAST_NI_PREDICTIONS"


def predictions_on() -> bool:
    """DAERA's predictions are read and shown only with the switch at "1" (switches.toml)."""
    return os.environ.get(PREDICTIONS_SWITCH, "") == "1"
KEEP_S = 3 * 86400
MAX_FEATURES = 2000      # the layer's own transfer limit; 33 waters on 4 Oct 2026
OLD_DAYS = 30


def parse(features: list) -> list[dict]:
    """Each water: DAERA's site code as `id`, `name`, `kind` (coast or inland), `candidate`,
    `inactive`, the profile link, the indicator in DAERA's words (with its code) and the sampling
    time in UK time. Raises on a missing name, a repeated code or a profile off DAERA's site, so that
    a changed layer cannot publish a partial list. An indicator not in DAERA's list is kept as given."""
    out, seen = [], set()
    for f in features:
        a, g = (f or {}).get("attributes") or {}, (f or {}).get("geometry") or {}
        code, name = a.get("Unique_Site_ID_Code"), re.sub(r"\s+", " ", str(a.get("Site_name") or "")).strip()
        profile = str(a.get("Profile__URL") or "").strip()
        if not isinstance(code, int) or isinstance(code, bool) or code in seen or not name or not PROFILE.fullmatch(profile):
            raise ValueError("invalid or repeated DAERA bathing water")
        seen.add(code)
        raw, taken = a.get("water_quality_indicator"), a.get("Sampling_datetime")
        try:   # ArcGIS dates are milliseconds since 1970 in UTC
            sampled = datetime.fromtimestamp(taken / 1000, UTC).astimezone(TZ).isoformat() \
                if isinstance(taken, (int, float)) and not isinstance(taken, bool) and taken > 0 else None
        except (OverflowError, OSError, ValueError):
            sampled = None
        out.append({"id": f"daera-{code}", "code": code, "name": name,
                    "kind": "inland" if a.get("Type") == "Inland" else "coast",
                    "candidate": a.get("Status") == "Candidate", "inactive": a.get("Activity") == "Inactive",
                    "profile": profile,
                    "indicator": {"code": raw, "words": INDICATORS.get(raw)} if isinstance(raw, str) and raw.strip() else None,
                    "sampled_at": sampled, **_point(g)})
    return sorted(out, key=lambda s: s["name"].casefold())


def _point(g: dict) -> dict:
    """The layer's point (asked for in WGS84) as `lat`, `lon`, for the water temperature (#492); none if absent."""
    try:
        return {"lat": round(float(g["y"]), 5), "lon": round(float(g["x"]), 5)}
    except (KeyError, TypeError, ValueError):
        return {}


def _read(client: httpx.Client) -> list[dict]:
    r = client.get(LAYER, params={"where": "1=1", "outFields": FIELDS, "returnGeometry": "true", "outSR": "4326",
                                  "f": "json"}, timeout=15)
    r.raise_for_status()
    body = r.json()
    features = body.get("features")
    if not isinstance(features, list) or body.get("exceededTransferLimit") or len(features) >= MAX_FEATURES:
        raise ValueError("unexpected DAERA layer answer")
    sites = parse(features)
    if not sites:
        raise ValueError("no DAERA bathing waters")
    return sites


def fetch(now: datetime | None = None, client: httpx.Client | None = None, cache: Path | None = None) -> dict:
    """One request. `state` "live", "kept" (DAERA did not answer; the copy kept from an earlier build,
    with its time) or "unavailable" (with the error). Never raises."""
    now = now or datetime.now(TZ)
    cache = Path(cache or CACHE)
    snap = {"fetched_at": now.isoformat(), "checked_at": now.isoformat(), "source": SOURCE, "layer": LAYER, "licence": LICENCE, "credit": CREDIT, "sites": []}
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": config.USER_AGENT}, follow_redirects=False)
    try:
        sites = _read(client)
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"fetched_at": now.isoformat(), "sites": sites}))
        except OSError:
            pass
        return {**snap, "sites": sites, "state": "live"}
    except Exception as e:  # noqa: BLE001 - the list sits beside the inland forecast
        error = f"HTTP {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else type(e).__name__
    finally:
        if own:
            client.close()
    try:
        kept = json.loads(cache.read_text())
        age = (now - instant(kept["fetched_at"])).total_seconds()
        if not (0 <= age < KEEP_S and isinstance(kept["sites"], list) and kept["sites"]):
            raise ValueError("kept copy too old")
        return {**snap, "fetched_at": kept["fetched_at"], "sites": kept["sites"], "state": "kept", "error": error}
    except (OSError, ValueError, KeyError, TypeError):
        return {**snap, "state": "unavailable", "error": error}


def _ms_day(v) -> date | None:
    """An ArcGIS date (milliseconds since 1970, UTC) as the calendar day it names. DAERA's date-only
    fields are stored as midnight UTC, so the UTC day is the day meant."""
    if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0:
        return None
    try:
        return datetime.fromtimestamp(v / 1000, UTC).date()
    except (OverflowError, OSError, ValueError):
        return None


def parse_predictions(features: list) -> dict[int, dict]:
    """DAERA's predictive model, by site code: {"text", "for" (ISO day or None), "override"}, for the
    waters the layer marks in scope. Text is kept exactly as DAERA gives it (spaces tidied)."""
    out = {}
    for f in features or []:
        a = (f or {}).get("attributes") or {}
        code = a.get("Unique_Site_ID_Code")
        if not isinstance(code, int) or isinstance(code, bool) or a.get("pm_in_scope") != "Yes":
            continue
        text = re.sub(r"\s+", " ", str(a.get("pm_current_prediction") or "")).strip()
        day = _ms_day(a.get("pm_current_prediction_for"))
        out[code] = {"text": text, "for": day.isoformat() if day else None, "override": a.get("pm_publish_override")}
    return out


def parse_algae(features: list) -> list[dict]:
    """NIEA's confirmed blue-green algae locations: name, latest confirmation day, lat, lon. Rows
    without a point or a date are dropped (they cannot be placed or dated)."""
    out = []
    for f in features or []:
        a, g = (f or {}).get("attributes") or {}, (f or {}).get("geometry") or {}
        day, pt = _ms_day(a.get("DateLatestConfirmedReport")), _point(g)
        if day and pt:
            out.append({"name": re.sub(r"\s+", " ", str(a.get("SiteName") or "")).strip(), "day": day.isoformat(), **pt})
    return out


def _km(a: dict, b: dict) -> float:
    from math import asin, cos, radians, sin, sqrt
    la1, lo1, la2, lo2 = map(radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * asin(sqrt(h))


def nearest_algae(site: dict, places: list[dict], today: date) -> dict | None:
    """The latest confirmation within ALGAE_KM of the water's point in the last ALGAE_DAYS, with its
    distance; the nearer one when two share a day. None without a point or a confirmation."""
    if "lat" not in site:
        return None
    best = None
    for p in places:
        try:
            age = (today - date.fromisoformat(p["day"])).days
        except (KeyError, ValueError):
            continue
        if not 0 <= age <= ALGAE_DAYS:
            continue
        km = _km(site, p)
        if km <= ALGAE_KM and (best is None or (p["day"], -km) > (best["day"], -best["km"])):
            best = {**p, "km": round(km, 2)}
    return best


def attach_extras(snapshot: dict, client: httpx.Client | None = None) -> dict:
    """NIEA's algae confirmations and, with DIPCAST_NI_PREDICTIONS at "1", DAERA's predictions (one
    request each), attached to the waters as `algae` and `prediction`. Returns a health record; never raises. Each request fails on its own."""
    health = {}
    sites = snapshot.get("sites") or []
    if not sites:
        return {"skipped": "no waters"}
    today = snapshot_day(snapshot)
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": config.USER_AGENT}, follow_redirects=False)
    try:
        asks = [("algae", ALGAE, {"where": "1=1", "outFields": ALGAE_FIELDS, "returnGeometry": "true", "outSR": "4326", "f": "json"})]
        if predictions_on():
            asks.insert(0, ("predictions", PREDICTIONS, {"where": "1=1", "outFields": PREDICTION_FIELDS, "returnGeometry": "false", "f": "json"}))
        else:
            health["predictions"] = {"state": "off", "switch": PREDICTIONS_SWITCH}
        for name, url, params in asks:
            try:
                r = client.get(url, params=params, timeout=15)
                r.raise_for_status()
                body = r.json()
                features = body.get("features")
                if not isinstance(features, list) or body.get("exceededTransferLimit") or len(features) >= MAX_FEATURES:
                    raise ValueError(f"unexpected {name} answer")
                if name == "predictions":
                    got = parse_predictions(features)
                    for s in sites:
                        if s.get("code") in got:
                            s["prediction"] = got[s["code"]]
                    health[name] = {"state": "live", "in_scope": len(got)}
                else:
                    places = parse_algae(features)
                    near = 0
                    for s in sites:
                        hit = nearest_algae(s, places, today)
                        if hit:
                            s["algae"], near = hit, near + 1
                    health[name] = {"state": "live", "places": len(places), "waters_near": near}
            except Exception as e:  # noqa: BLE001 - extra lines beside DAERA's list
                health[name] = {"state": "unavailable",
                                "error": f"HTTP {e.response.status_code}" if isinstance(e, httpx.HTTPStatusError) else type(e).__name__}
    finally:
        if own:
            client.close()
    return health


def prediction_line(s: dict, today: date) -> str | None:
    """DAERA's prediction for today in its own words, or None (out of season, not in the model, stale)."""
    p = s.get("prediction") or {}
    if not predictions_on() or not p.get("text") or p["text"].casefold() == NO_PREDICTION or p.get("for") != today.isoformat():
        return None
    return (f'DAERA\'s pollution prediction for today, {today.day} {today:%b %Y}: {escape(p["text"])}. '
            f'<a href="{SOURCE}">DAERA\'s dashboard</a>')


def algae_line(s: dict) -> str | None:
    a = s.get("algae")
    if not a:
        return None
    d = date.fromisoformat(a["day"])
    where = "at the sampling point" if a["km"] < 0.1 else f'{a["km"]:.1f} km from the sampling point'
    return (f'NIEA confirmed blue-green algae {where} ({escape(a["name"])}), most recently on {d.day} {d:%b %Y}. '
            'Blooms come and go, and many are never reported. Where you see one, the Public Health Agency advises '
            f'not swimming and avoiding contact. <a href="{ALGAE_SOURCE}">Confirmed locations</a> · '
            f'<a href="{ALGAE_ADVICE}">Advice</a>')


def _line(s: dict, today: date) -> str:
    ind = s.get("indicator")
    if not ind:
        text = "No indicator listed"
    elif ind["words"] is None:
        text = f'DAERA\'s indicator: {escape(ind["code"])} (not a value SwimSignal knows; see the dashboard)'
    elif ind["code"] == "NoBathing":
        text = f'<strong>DAERA: {escape(ind["words"])}</strong>'
    else:
        text = f'DAERA\'s indicator: {escape(ind["words"])}'
    if s.get("sampled_at"):
        text += f'. Sampled {when(s["sampled_at"])}.'
        if (today - instant(s["sampled_at"]).astimezone(TZ).date()).days > OLD_DAYS:
            text += f' More than {OLD_DAYS} days ago.'
    else:
        text += '. No sampling time listed.'
    return text


def snapshot_day(snapshot: dict):
    """The day the snapshot was checked, in UK time: what "more than 30 days old" and a season's advice count from."""
    return instant(snapshot.get("checked_at") or snapshot["fetched_at"]).astimezone(TZ).date()


def card_lines(s: dict, snapshot: dict, today=None) -> list[str]:
    """One water's lines, as HTML, in the card's order. The coverage page's row and the water's own page
    (water_pages.py) both print these."""
    from dipcast.coastal import water_line
    today = today or snapshot_day(snapshot)
    about = ["Inland" if s["kind"] == "inland" else "Coast"]
    if s.get("candidate"):
        about.append("candidate bathing water")
    if s.get("inactive"):
        about.append("DAERA lists it as inactive")
    lines = [escape(", ".join(about)), _line(s, today)]
    if s.get("typical"):
        lines.append(escape(typical.line(s["typical"])))
    lines += rain_history.card_lines(s, snapshot)
    if s.get("history"):   # every sample since 2017 on the shared sample viewer (sample_history.py)
        from dipcast import sample_history
        lines.append(f'<a href="samples.html#ni={escape(s["id"], quote=True)}">'
                     f'{escape(sample_history.history_line(s["history"]))}</a>')
    for extra in (prediction_line(s, today), algae_line(s)):
        if extra:
            lines.append(extra)
    advice = SEASON_ADVICE.get(s.get("code"))
    if advice:
        lines.append(f'{escape(advice[1] if today.year <= advice[0] else advice[2])} <a href="{ABOUT}">DAERA\'s note</a>')
    water = water_line(s)
    if water:
        lines.append(escape(water))
    return lines


CREDIT_HTML = (f'<p class="small">{escape(CREDIT)} <a href="{SOURCE}">Source</a> · <a href="{LICENCE}">Licence</a>. '
               f'DAERA does not endorse SwimSignal. {escape(ALGAE_CREDIT)}</p>')


def render(snapshot: dict) -> str:
    """The Northern Irish list, server-rendered and searchable on the page. Every indicator carries
    its sampling time."""
    from dipcast.coastal import own_page
    if not snapshot or not snapshot.get("sites"):
        return (f'<p>The list for Northern Ireland could not be loaded for this build. Use '
                f'<a href="{SOURCE}">DAERA\'s dashboard</a>.</p>')
    today = snapshot_day(snapshot)
    cards = []
    for s in snapshot["sites"]:
        cards.append(f'<li class="ni-site"><a href="{escape(s["profile"], quote=True)}">{escape(s["name"])}</a>'
                     f'<p class="small">{"<br>".join(card_lines(s, snapshot, today) + own_page(s))}</p></li>')
    inland = sum(s["kind"] == "inland" for s in snapshot["sites"])
    dated = (f'as DAERA listed them {when(snapshot["fetched_at"])}' if snapshot.get("state") != "kept"
             else f'as DAERA listed them {when(snapshot["fetched_at"])}, kept from an earlier build because DAERA did not answer')
    return (f'<p class="small">{len(cards)} bathing waters, {len(cards) - inland} on the coast and {inland} inland, {dated}. '
            'Each name links to DAERA\'s profile of the water. Each line gives DAERA\'s water quality indicator and the '
            'sampling time DAERA gives with it.</p>'
            + typical.note(snapshot, inland=True) + rain_history.note(snapshot) +
            '<label for="ni-search">Find a bathing water in Northern Ireland</label> '
            '<input type="search" id="ni-search" placeholder="Bathing-water name">'
            f'<p id="ni-count" class="small" aria-live="polite">{len(cards)} sites</p>'
            '<ul id="ni-sites">' + ''.join(cards) + '</ul>'
            + CREDIT_HTML)
