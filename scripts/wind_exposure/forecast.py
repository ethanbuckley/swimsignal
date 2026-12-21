"""The hourly weather for the prototype's places and lakes, read from open data files rather than a weather API.

    forecast.py <site-lite.json> <out.json>

Open-Meteo publishes its database as files in a public bucket (AWS Open Data, CC BY 4.0). The file format lets one point
be read without the rest, so a place costs a few kilobytes and no API call. The free API's daily ration and its
non-commercial rule are about the API; whether the bucket suits a commercial release is in docs/SWIM-WEATHER-2026-12.md.

<site-lite.json> is the live site's own data/spots-lite.json. Water temperature, river level, the spill forecast, reported
spills, flood alerts and official notices are the site's, copied and never worked out again. Tide times are
src/dipcast/tide_gauge.py's. Sea temperature is src/dipcast/sea_temp.py's.

The first two days or so are the Met Office's 2 km model. The hours after it are its 10 km world model, whose rain at that
range comes in three-hour blocks: `coarse_from` is the first such hour. It has no UV index, so those hours have none.

Every hour H carries: wind, temperature, cloud and UV at H; rain, its chance and the strongest gust in the hour after H.
"""

from __future__ import annotations

import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from pyproj import CRS, Transformer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from dipcast import daylight, sea_temp, tide_gauge
from wind_exposure import build as B

BUCKET = "openmeteo/data"
META = "https://openmeteo.s3.amazonaws.com/data/{}/static/meta.json"
LEVELS = "https://swimsignal.co.uk/data/"
UK = ZoneInfo("Europe/London")
HOURS = 144     # six days, so a weekend is always in reach
UKV, MOGREPS, WAVES = "ukmo_uk_deterministic_2km", "ukmo_uk_ensemble_2km", "meteofrance_wave"
GLOBAL = "ukmo_global_deterministic_10km"
# The Met Office's 2 km grid, as Open-Meteo's meta.json states it: 1,042 by 970 points from its south-west corner.
_LAEA = Transformer.from_crs(4326, CRS.from_proj4("+proj=laea +lat_0=54.9 +lon_0=-2.5 +R=6371229 +units=m"), always_xy=True)
_X0, _Y0, _STEP, _NX, _NY = -1158000.0, -1036000.0, 2000.0, 1042, 970
NOW_VARS = {"wind": "wind_speed_10m", "from": "wind_direction_10m", "air": "temperature_2m", "cloud": "cloud_cover",
            "uv": "uv_index"}
AFTER_VARS = {"gust": "wind_gusts_10m", "rain": "precipitation"}
WAVE_VARS = {"height": "wave_height", "period": "wave_period", "from": "wave_direction", "swell": "swell_wave_height"}

PLACES = {
    "bw-ukd1203-45650": {"kind": "lake", "lake": "windermere"},
    "bw-ukd1230-45750": {"kind": "lake", "lake": "coniston"},
    "ullswater-glenridding": {"kind": "lake", "lake": "ullswater"},
    "bw-ukd1101-45800": {"kind": "lake", "lake": "derwent-water"},
    "bw-uke4100-08901": {"kind": "river"},
    "bw-ukj2310-11945": {"kind": "lake", "lake": "frensham-great-pond"},      # the one listed place with an official notice
}
BEACH = {"id": "ukk4304-34700", "name": "Combe Martin", "kind": "beach"}


def grid_cell(lat: float, lon: float) -> tuple[int, int]:
    """Row and column of the nearest point of the Met Office 2 km grid."""
    x, y = _LAEA.transform(lon, lat)
    c, r = round((x - _X0) / _STEP), round((y - _Y0) / _STEP)
    if not (0 <= r < _NY and 0 <= c < _NX):
        raise ValueError(f"{lat}, {lon} is outside the 2 km grid")
    return r, c


def global_cell(lat: float, lon: float) -> tuple[int, int]:
    """Row and column of the nearest point of the Met Office's world grid, as its meta.json states it."""
    return round((lat + 90) / 0.09375), round((lon + 180) / 0.140625) % 2560


def meta(model: str) -> dict:
    with urllib.request.urlopen(META.format(model), timeout=30) as r:
        return json.load(r)


def series(model: str, var: str, cells, start: int, n: int, step: int, chunk_len: int) -> np.ndarray:
    """(cells, n): `var` at each cell for n steps of `step` seconds from unix time `start`, NaN where not in a file."""
    import fsspec
    from omfiles import OmFileReader
    fs = fsspec.filesystem("s3", anon=True)
    first = start // step
    out = np.full((len(cells), n), np.nan)
    for k in range(first // chunk_len, (first + n - 1) // chunk_len + 1):
        try:
            f = OmFileReader.from_fsspec(fs, f"{BUCKET}/{model}/{var}/chunk_{k}.om")
        except FileNotFoundError:
            continue
        a, b = max(first, k * chunk_len), min(first + n, (k + 1) * chunk_len)
        for i, (r, c) in enumerate(cells):
            out[i, a - first:b - first] = f[r, c, a - k * chunk_len:b - k * chunk_len]
    return out


def read_all(jobs) -> dict:
    with ThreadPoolExecutor(6) as pool:
        return dict(zip(jobs, pool.map(lambda j: series(*jobs[j]), jobs), strict=True))


def _list(a, digits=0):
    return [None if not np.isfinite(v) else (round(float(v), digits) if digits else int(round(float(v)))) for v in a]


def nearest_wet(lat: float, lon: float, start: int, m: dict) -> tuple[tuple[int, int], float]:
    """The nearest 1/12 degree sea point that has waves, and its distance in km, looking two points either way. The wave
    model's grid starts at 80 south, not at the pole."""
    r0, c0 = round((lat + 80) * 12), round((lon + 180) * 12)
    cells = [(r0 + i, c0 + j) for i in range(-2, 3) for j in range(-2, 3)]
    v = series(WAVES, "wave_height", cells, start, 1, m["temporal_resolution_seconds"], m["chunk_time_length"])[:, 0]
    wet = [(tide_gauge.km((lat, lon), (r / 12 - 80, c / 12 - 180)), (r, c)) for (r, c), x in zip(cells, v, strict=True)
           if np.isfinite(x)]
    km, cell = min(wet)
    return cell, km


def build(lite: dict, now: datetime) -> dict:
    start = int(now.replace(minute=0, second=0, microsecond=0).timestamp())
    spots = {s["id"]: s for s in lite["spots"]}
    lat, lon = json.loads((ROOT / "data/raw/bathing_water_points.json").read_text())["england"][BEACH["id"]]
    site = {"id": BEACH["id"], "lat": lat, "lon": lon}
    places = [{"id": i, "name": spots[i]["name"], "lat": spots[i]["lat"], "lon": spots[i]["lon"], **p} for i, p in PLACES.items()]
    places.append({**BEACH, "lat": site["lat"], "lon": site["lon"]})
    lakes = {k: B.middle_latlon(k) for k in B.LAKES}
    at = [(p["lat"], p["lon"]) for p in places] + list(lakes.values())
    cells, wide = [grid_cell(*v) for v in at], [global_cell(*v) for v in at]
    mu, me, mw, mg = meta(UKV), meta(MOGREPS), meta(WAVES), meta(GLOBAL)
    sea, sea_km = nearest_wet(site["lat"], site["lon"], start, mw)
    ukv = lambda var, t: (UKV, var, cells, t, HOURS, 3600, mu["chunk_time_length"])
    far = lambda var, t: (GLOBAL, var, wide, t, HOURS, 3600, mg["chunk_time_length"])
    w0 = start // 10800 * 10800
    got = read_all({**{k: ukv(v, start) for k, v in NOW_VARS.items()}, **{k: ukv(v, start + 3600) for k, v in AFTER_VARS.items()},
                    **{f"g_{k}": far(v, start) for k, v in NOW_VARS.items() if k != "uv"},
                    **{f"g_{k}": far(v, start + 3600) for k, v in AFTER_VARS.items()},
                    "chance": (MOGREPS, "precipitation_probability", cells, start + 3600, HOURS, 3600, me["chunk_time_length"]),
                    **{f"w_{k}": (WAVES, v, [sea], w0, HOURS // 3 + 1, 10800, mw["chunk_time_length"]) for k, v in WAVE_VARS.items()}})
    coarse = join(got)
    iso = lambda t: datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%MZ")
    out = {"made_at": now.strftime("%Y-%m-%dT%H:%MZ"), "start": iso(start), "hours": HOURS, "coarse_from": coarse, "site_made_at": lite["generated_at"],
           "runs": {"weather": iso(mu["last_run_initialisation_time"]), "later": iso(mg["last_run_initialisation_time"]), "chance": iso(me["last_run_initialisation_time"]),
                    "waves": iso(mw["last_run_initialisation_time"])}, "places": [], "lakes": {}}
    first = now.astimezone(UK).date()
    for i, p in enumerate(places):
        hourly = {k: _list(got[k][i] * (3.6 if k in ("wind", "gust") else 1), {"rain": 1, "uv": 1, "air": 1}.get(k, 0))
                  for k in (*NOW_VARS, *AFTER_VARS, "chance")}
        q = {**p, "hourly": hourly, "light": daylight.days(p["lat"], p["lon"], now, HOURS // 24 + 1)}
        s = spots.get(p["id"]) or {}
        if s.get("water_temp"):
            q["water"] = {"kind": "measured", **s["water_temp"]}
        elif s.get("water_temp_est"):
            q["water"] = {"kind": "estimate", **{k: s["water_temp_est"][k] for k in ("temp_c", "date", "within_c")}}
            if s.get("water_temp_days"):
                q["water"]["ahead"] = {"within_c": s["water_temp_days"]["give_or_take_c"],
                                       "days": [[d["date"], d["temp_c"]] for d in s["water_temp_days"]["days"]]}
        g = s.get("river_state") or {}
        if g.get("history"):
            q["level"] = level(g)
        if (s.get("weather") or {}).get("days"):
            q["uv_days"] = [[d["date"], d["uv"]] for d in s["weather"]["days"] if d.get("uv") is not None]
        q.update(water_quality(p, s, lite["generated_at"]) if s else beach_quality(p["id"]))
        if p["kind"] == "beach":
            q.update(marine(site, got, w0, sea_km, first, now))
        out["places"].append(q)
    for j, k in enumerate(lakes):
        i = len(places) + j
        out["lakes"][k] = {v: _list(got[v][i] * (3.6 if v != "from" else 1)) for v in ("wind", "gust", "from")}
    return out


def join(got: dict) -> int:
    """Fill the hours after the 2 km model from the 10 km one, in place. Returns the first hour filled. All the figures of
    an hour come from one model, so the join is at the last hour that has every 2 km figure."""
    keys = [k for k in (*NOW_VARS, *AFTER_VARS) if k != "uv"]
    known = np.all([np.isfinite(got[k]).all(axis=0) for k in keys], axis=0)
    first = int(np.argmin(known)) if not known.all() else len(known)
    for k in keys:
        got[k][:, first:] = got[f"g_{k}"][:, first:]
    got["uv"][:, first:] = np.nan
    return first


def site_json(path: str) -> dict:
    with urllib.request.urlopen(LEVELS + path, timeout=30) as r:
        return json.load(r)


COUNTED = 0.005   # an overflow whose model weight here rounds to 0% is left out, as on the site (levels.js, tooFar)
RECENT_H = 48     # the site's own window for a spill that has stopped


def water_quality(p: dict, s: dict, made_at: str) -> dict:
    """The site's daily spill forecast, its record of reported spills and the notices it holds for one listed place."""
    counted = lambda c: (c.get("weight") or 0) >= COUNTED
    any_up = (s.get("upstream_summary") or {}).get("overflows")
    up = [o for o in site_json(f"upstream/{p['id']}.json")["overflows"] if counted(o)] if any_up else []
    detail = {c["site_id"]: c for c in site_json(s["detail_file"])["contributors"] if counted(c)}
    built = datetime.fromisoformat(made_at).astimezone(UK).date()
    out = {"spill_days": []}
    for d in s.get("days") or []:
        i = (datetime.fromisoformat(d["date"]).date() - built).days
        odds = [(c["p_spill_days"][i], c["site_name"]) for c in detail.values() if i < len(c.get("p_spill_days") or [])]
        top = max(odds, default=None)
        out["spill_days"].append({"date": d["date"], "label": d["label"], "likeliest": {"p": top[0], "name": top[1]} if top else None})
    out["spills"] = reported(up, detail, made_at)
    out["warnings"] = {"flood": [{k: a[k] for k in ("severity", "area", "raised", "url")} for a in s.get("flood_alerts") or []],
                       "bathing": official(s)}
    return out


def reported(up: list[dict], detail: dict, made_at: str) -> dict:
    """What the companies' monitors said when the site last read them. An overflow with no live reading is counted apart:
    it is not known, and never quiet. The full list has no start times; the place's own file has them for its main ones."""
    end = datetime.fromisoformat(made_at)
    live = [o for o in up if o.get("data_state") == "live"]
    running = [o for o in live if o["status"] == 1]
    ended = [o for o in live if o["status"] != 1 and o.get("latest_event_end")
             and end - datetime.fromisoformat(o["latest_event_end"]) <= timedelta(hours=RECENT_H)]
    row = lambda o, e: {"name": o["site_name"], "start": (detail.get(o["site_id"]) or {}).get("latest_event_start"), "end": e, "km": o.get("distance_km")}
    return {"where": "upstream", "read": made_at, "window_h": RECENT_H, "overflows": len(up), "reading": len(live),
            "list": [row(o, None) for o in running] + [row(o, o["latest_event_end"]) for o in sorted(ended, key=lambda o: o["latest_event_end"], reverse=True)]}


def official(s: dict) -> dict | None:
    """A notice the site holds, or that the list could not be read. Never that there is none
    (docs/OFFICIAL-ADVICE-SOURCES-2026-12.md)."""
    if s.get("official"):
        n = s["official"][0]
        return {"state": "notice", "line": n["line"], "link": n["link"], "checked": n["checked"]}
    link = (s.get("classification") or {}).get("url")
    return {"state": "unread", "link": link} if link else None


def beach_quality(beach_id: str) -> dict:
    b = next(x for x in site_json("coastal.json")["sites"] if x["id"] == beach_id)
    near = b.get("spills_nearby")
    out = {"warnings": {"flood": None, "bathing": {"state": "unread", "link": b["profile"]}}}
    if near:
        out["spills"] = {"where": "nearby", "read": near["to"], "window_h": near["window_h"], "overflows": near["overflows"], "reading": near["reporting"],
                         "list": [{"name": x["name"], "start": x["start"], "end": None if x["running"] else x["end"], "km": x["km"]} for x in near["spilled_list"]]}
    return out


def level(g: dict) -> dict:
    """The gauge's last 48 hours as the site already keeps them, one reading an hour, with the site's usual range."""
    h = site_json(g["history"])
    per = 60 // h["step_min"]
    mm = h["mm"][::-1][::per][:49][::-1]
    end = datetime.fromisoformat(h["t0"]) + timedelta(minutes=h["step_min"] * (len(h["mm"]) - 1))
    return {"station": g["station"], "water": h.get("river"), "km": g.get("distance_km"), "end": end.strftime("%Y-%m-%dT%H:%MZ"), "mm": mm,
            "low_mm": round(g["typical_low_m"] * 1000) if g.get("typical_low_m") is not None else None,
            "high_mm": round(g["typical_high_m"] * 1000) if g.get("typical_high_m") is not None else None}


def marine(site, got, w0, sea_km, first, now) -> dict:
    # The file's wave direction is the way the waves GO. On 21 Dec 2026 it stood 173 to 180 degrees from ECMWF's
    # "from" direction at five points whose heights and periods agreed, so it is turned round here.
    got = {**got, "w_from": (got["w_from"] + 180) % 360}
    waves = {k: _list(got[f"w_{k}"][0], 0 if k == "from" else 1) for k in WAVE_VARS}
    out = {"waves": {"start": datetime.fromtimestamp(w0, UTC).strftime("%Y-%m-%dT%H:%MZ"), "step_h": 3, "km": round(sea_km, 1), **waves}}
    chosen = tide_gauge.pick((site["lat"], site["lon"]))
    if chosen:
        out["tide"] = {"gauge": chosen["gauge"]["name"], "km": round(chosen["km"], 1), "times": sorted(
            [t.astimezone(UTC).strftime("%Y-%m-%dT%H:%MZ"), kind]
            for _, found in tide_gauge.times(chosen["gauge"], chosen["items"], first) for kind, ts in found.items() for t in ts),
            "within_min": round(chosen["gauge"]["high"]["p90_min"])}
    water = [{"id": site["id"]}]
    sea_temp.attach(water, now)
    if water[0].get("sea_temp"):
        st = water[0]["sea_temp"]
        out["water"] = {"kind": "model", "days": st["days"], "km": st["km"]}
    return out


if __name__ == "__main__":
    doc = build(json.loads(Path(sys.argv[1]).read_text()), datetime.now(UTC))
    Path(sys.argv[2]).write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(json.dumps(doc)[:3000])
