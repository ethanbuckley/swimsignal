"""The hourly weather for the prototype's places and lakes, read from open data files rather than a weather API.

    forecast.py <site-lite.json> <out.json>

Open-Meteo publishes its database as files in a public bucket (AWS Open Data, CC BY 4.0). The file format lets one point
be read without the rest, so a place costs a few kilobytes and no API call. The free API's daily ration and its
non-commercial rule are about the API; whether the bucket suits a commercial release is in docs/SWIM-WEATHER-2026-12.md.

<site-lite.json> is the live site's own data/spots-lite.json: water temperature and river level are the site's figures,
copied and never worked out again. Tide times are src/dipcast/tide_gauge.py's. Sea temperature is src/dipcast/sea_temp.py's.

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
HOURS = 48      # the Met Office's six-hourly run reaches 54 hours; the days after are the site's daily figures
UKV, MOGREPS, WAVES = "ukmo_uk_deterministic_2km", "ukmo_uk_ensemble_2km", "meteofrance_wave"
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
}
BEACH = {"id": "ukk4304-34700", "name": "Combe Martin", "kind": "beach"}


def grid_cell(lat: float, lon: float) -> tuple[int, int]:
    """Row and column of the nearest point of the Met Office 2 km grid."""
    x, y = _LAEA.transform(lon, lat)
    c, r = round((x - _X0) / _STEP), round((y - _Y0) / _STEP)
    if not (0 <= r < _NY and 0 <= c < _NX):
        raise ValueError(f"{lat}, {lon} is outside the 2 km grid")
    return r, c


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
    cells = [grid_cell(p["lat"], p["lon"]) for p in places] + [grid_cell(*v) for v in lakes.values()]
    mu, me, mw = meta(UKV), meta(MOGREPS), meta(WAVES)
    sea, sea_km = nearest_wet(site["lat"], site["lon"], start, mw)
    ukv = lambda var, t: (UKV, var, cells, t, HOURS, 3600, mu["chunk_time_length"])
    w0 = start // 10800 * 10800
    got = read_all({**{k: ukv(v, start) for k, v in NOW_VARS.items()}, **{k: ukv(v, start + 3600) for k, v in AFTER_VARS.items()},
                    "chance": (MOGREPS, "precipitation_probability", cells, start + 3600, HOURS, 3600, me["chunk_time_length"]),
                    **{f"w_{k}": (WAVES, v, [sea], w0, HOURS // 3 + 1, 10800, mw["chunk_time_length"]) for k, v in WAVE_VARS.items()}})
    iso = lambda t: datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%MZ")
    out = {"made_at": now.strftime("%Y-%m-%dT%H:%MZ"), "start": iso(start), "hours": HOURS, "site_made_at": lite["generated_at"],
           "runs": {"weather": iso(mu["last_run_initialisation_time"]), "chance": iso(me["last_run_initialisation_time"]),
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
        g = s.get("river_state") or {}
        if g.get("history"):
            q["level"] = level(g)
        if p["kind"] == "beach":
            q.update(marine(site, got, w0, sea_km, first, now))
        out["places"].append(q)
    for j, k in enumerate(lakes):
        i = len(places) + j
        out["lakes"][k] = {v: _list(got[v][i] * (3.6 if v != "from" else 1)) for v in ("wind", "gust", "from")}
    return out


def level(g: dict) -> dict:
    """The gauge's last 48 hours as the site already keeps them, one reading an hour, with the site's usual range."""
    with urllib.request.urlopen(LEVELS + g["history"], timeout=30) as r:
        h = json.load(r)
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
