"""The Office of Public Works' water levels in the Republic of Ireland (waterlevel.ie), read only from the files OPW
asks automated users to use. Prepared 15 Dec 2026 (docs/IRELAND-AUDIT-2026-12.md, section 13); not called by the
build. Nothing here sends a request unless the switch below is on, and the switch is not to be set until Ethan has
sent OPW the courtesy notice in docs/IRELAND-OPW-NOTICE-2026-12.md.

OPW's API page (https://waterlevel.ie/page/api/, read 15 Dec 2026) says:
- the data may be reused under CC BY 4.0, with its attribution sentence and a reference to waterlevel.ie and its
  disclaimer;
- automated users "should use the following pre-generated data only": `geojson/` (stations), `geojson/latest/`
  (latest readings), and per-station CSVs `data/{day,week,month}/<station>_<sensor>.csv`;
- as a courtesy, tell waterlevel@opw.ie of the intended access, with the server's IP addresses and URLs;
- no bulk download more often than once every 15 minutes;
- only stations numbered 00001 to 41000 are suitable for republication;
- sensor 0002 (temperature) "may be subject to significant heating in warm weather", so it is not read here.

What the file holds (checked 15 Dec 2026, 744,634 bytes): 2,047 features, one per station and sensor, at 469
stations. Each has `station_ref` ("0000025341"), `station_name`, `sensor_ref` ("0001" level, "0002" temperature,
"0003" voltage, "OD" level above datum, others), `region_id`, `datetime` (UTC, ISO), `value` (a string, metres for
0001), `err_code` (99 on every level reading that day; its meaning is not documented on the API page) and a point.
There is no river or lake name: `station_name` is a place ("Portumna Bridge"). So this module can match a gauge to a
lake only by the lake's name in the station's name, and cannot tell which river a gauge is on.

What it found at the Republic's 20 inland bathing points (`scout`, against the 15 Dec copy): 44 republishable level
gauges lie within 15 km, but none is named for any of the 10 lakes with a bathing water. The 7 lake-named gauges in
the whole file are on other lakes or turloughs. So under the lake rule SwimSignal uses in England and Scotland (a lake
takes only a gauge on the lake itself), no current Irish card would get a level. River spots, which the Republic does
not have on the site yet, would need a station-to-river table first.

There is also no usual range: the pre-generated files hold 5 weeks at most, and OPW points to Hydro-Data for longer
records. Whether Hydro-Data counts as a pre-generated file is one of the notice's questions. Without a usual range the
site's "River level" row has no word (DESIGN, "Conditions gives the river level"), so a reading alone would show a
bare figure in metres above an unstated datum.

    PYTHONPATH=src:scripts python scripts/opw_levels.py --latest FILE --places FILE   (offline; reads files only)
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from dipcast.network.names import river_words

BASE = "https://waterlevel.ie/"
LATEST_URL = BASE + "geojson/latest/"
STATIONS_URL = BASE + "geojson/"
API_PAGE = BASE + "page/api/"
LICENCE = "https://creativecommons.org/licenses/by/4.0/"
CREDIT = ("Contains Irish Public Sector Information licensed under a Creative Commons Attribution 4.0 International "
          "(CC BY 4.0) licence. Water levels from waterlevel.ie, Office of Public Works; see its disclaimer.")
SWITCH = "DIPCAST_OPW_LEVELS"      # set only after the courtesy notice is sent
LEVEL = "0001"
REPUBLISH = (1, 41000)             # OPW: only stations 00001 to 41000 may be republished
MIN_INTERVAL_S = 15 * 60           # OPW: no bulk download more often than every 15 minutes
STALE_H = 3.0                      # a reading older than this is not current (as the audit counted)
REACH_KM = 15.0                    # as the EA and SEPA lookups
LAKE_WORDS = frozenset({"lough", "loch", "lake", "turlough"})


class SwitchedOff(RuntimeError):
    pass


def switched_on(env=os.environ) -> bool:
    return env.get(SWITCH) == "1"


def republishable(station_ref: str) -> bool:
    try:
        n = int(station_ref)
    except (TypeError, ValueError):
        return False
    return REPUBLISH[0] <= n <= REPUBLISH[1]


def _num(x) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def parse_latest(doc: dict, now: datetime) -> list[dict]:
    """The latest water level at each republishable station: [{ref, name, lat, lon, level_m, observed_at, age_h,
    stale}]. Other sensors, unparseable values and stations outside 00001 to 41000 are left out."""
    out = []
    for f in doc.get("features") or []:
        p, g = f.get("properties") or {}, f.get("geometry") or {}
        if p.get("sensor_ref") != LEVEL or not republishable(p.get("station_ref")):
            continue
        level = _num(p.get("value"))
        coords = g.get("coordinates") or []
        if level is None or len(coords) < 2:
            continue
        try:
            t = datetime.fromisoformat(str(p.get("datetime")).replace("Z", "+00:00"))
        except ValueError:
            continue
        age = (now - t).total_seconds() / 3600
        out.append({"ref": p["station_ref"], "name": " ".join(str(p.get("station_name") or "").split()),
                    "lat": float(coords[1]), "lon": float(coords[0]), "level_m": level,
                    "observed_at": t.strftime("%Y-%m-%dT%H:%MZ"), "age_h": round(age, 2), "stale": age > STALE_H})
    return out


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p = math.radians
    a = math.sin(p(lat2 - lat1) / 2) ** 2 + math.cos(p(lat1)) * math.cos(p(lat2)) * math.sin(p(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(a))


def lake_words(name: str | None) -> frozenset[str]:
    """A lake's distinctive words: "Mountshannon, Lough Derg" -> {mountshannon, derg}. "Lough" and "Lake" are
    dropped, so two loughs never match on the word alone."""
    return river_words(re.sub(r"[,_()-]", " ", name or "")) - LAKE_WORDS


def pick_lake_gauge(place: dict, stations: list[dict], reach_km: float = REACH_KM) -> dict | None:
    """A lake place takes only a gauge on the lake itself: a station within reach whose name has a lake word and
    shares a distinctive word with the place's lake name (`lake` if given, else `name`). None otherwise."""
    want = lake_words(place.get("lake") or place.get("name"))
    if not want:
        return None
    best = None
    for s in stations:
        words = set(re.findall(r"[a-z]+", s["name"].lower()))
        if not (words & LAKE_WORDS) or not (want & lake_words(s["name"])):
            continue
        d = km(place["lat"], place["lon"], s["lat"], s["lon"])
        if d <= reach_km and (best is None or d < best[0]):
            best = (d, s)
    return None if best is None else {"station": best[1], "distance_km": round(best[0], 1), "same_water": True}


def nearest(place: dict, stations: list[dict], reach_km: float = REACH_KM) -> dict | None:
    """The nearest republishable gauge within reach, whatever water it is on. For the scout only: OPW names no river,
    so a nearby gauge cannot be said to be on the place's water."""
    near = [(km(place["lat"], place["lon"], s["lat"], s["lon"]), s) for s in stations]
    near = [t for t in near if t[0] <= reach_km]
    if not near:
        return None
    d, s = min(near, key=lambda t: t[0])
    return {"station": s, "distance_km": round(d, 1)}


def scout(places: list[dict], doc: dict, now: datetime) -> dict:
    """For each place: its lake gauge (if any), the nearest gauge and the count within reach. Reads no network."""
    stations = parse_latest(doc, now)
    rows = []
    for pl in places:
        lake = pick_lake_gauge(pl, stations) if pl.get("kind") == "lake" else None
        near = nearest(pl, stations)
        rows.append({"id": pl["id"], "name": pl["name"], "kind": pl.get("kind"),
                     "lake_gauge": lake and {"ref": lake["station"]["ref"], "name": lake["station"]["name"],
                                             "distance_km": lake["distance_km"]},
                     "nearest": near and {"ref": near["station"]["ref"], "name": near["station"]["name"],
                                          "distance_km": near["distance_km"]},
                     "within_reach": sum(km(pl["lat"], pl["lon"], s["lat"], s["lon"]) <= REACH_KM for s in stations)})
    return {"stations": len(stations), "current": sum(not s["stale"] for s in stations),
            "places": len(rows), "with_lake_gauge": sum(bool(r["lake_gauge"]) for r in rows), "rows": rows}


def fetch_latest(cache: Path, now: float | None = None, env=os.environ, opener=urllib.request.urlopen) -> dict:
    """The latest-readings file, at most once every 15 minutes (kept in `cache`). Raises SwitchedOff unless the
    switch is on: no request leaves this module before the courtesy notice is sent."""
    if not switched_on(env):
        raise SwitchedOff(f"{SWITCH} is not 1: OPW has not been told of automated access yet")
    now = time.time() if now is None else now
    if cache.exists() and now - cache.stat().st_mtime < MIN_INTERVAL_S:
        return json.loads(cache.read_text())
    req = urllib.request.Request(LATEST_URL, headers={"User-Agent": "swimsignal-build (+https://swimsignal.co.uk)"})
    with opener(req, timeout=60) as r:
        doc = json.load(r)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(doc))
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--latest", type=Path, required=True, help="a saved copy of geojson/latest/")
    ap.add_argument("--places", type=Path, required=True, help="JSON list of {id, name, kind, lat, lon[, lake]}")
    ap.add_argument("--now", help="ISO time the copy was read (default: now)")
    a = ap.parse_args(argv)
    now = datetime.fromisoformat(a.now.replace("Z", "+00:00")) if a.now else datetime.now(UTC)
    places = json.loads(a.places.read_text())
    places = places["places"] if isinstance(places, dict) else places
    print(json.dumps(scout(places, json.loads(a.latest.read_text()), now), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
