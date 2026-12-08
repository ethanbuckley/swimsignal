"""TIDE-TIMES: the tide gauges the check is scored at (docs/TIDE-TIMES-2026-12.md). Metadata only: no reading.

    uv run python scripts/tide_times/stations.py --meta "$HOME/dipcast-scratch/tide-times/meta"

Reads the Environment Agency flood-monitoring lists (stations and measures with the qualifier "Tidal Level", and the
stations of type TideGauge), the Marine Institute's Irish National Tide Gauge Network station list (ERDDAP,
CC BY 4.0), fetching each once into --meta if it is not there, and the Copernicus model's static
depth grid (--meta/static_deptho.npz, unpacked from cmems_mod_nws_phy_anfc_1.5km_static). Writes
docs/tide-times/gauges.csv and docs/tide-times/stage.json (the lists' SHA-256 and the counts at each rule).

Rules, in order:
1. A measure counts if its unit is a level (mAOD, m, mACD, mASD, mm), it is every 15 minutes (period 900), and its id
   is not a difference between two gauges (DIFF_).
2. A station counts if it has a position. Its measure: instantaneous before a 15-minute mean, then mAOD, m, mACD, mASD,
   mm, then the id.
3. Stations within 250 m of each other are one site, and so are national network stations with the same name (the
   network lists each gauge twice, in metres above Ordnance Datum and in metres). Kept: a national network gauge
   (type TideGauge) first, then an instantaneous measure, then mAOD, then the station reference. Irish stations
   within 250 m of each other are one site too (Howth 1 and 2, Galway Port and Port 2, Union Hall and Union Hall 2);
   the first by name is kept.
4. A site is scored only if the model has a sea square within 3 km of it (the beach rule). Land in the static grid is
   filled with one depth, 21.202 m; every other value is sea.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import urllib.request
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "docs" / "tide-times"
API = "https://environment.data.gov.uk/flood-monitoring/id/"
LISTS = {"stations": API + "stations?qualifier=Tidal%20Level&_limit=1000",
         "measures": API + "measures?qualifier=Tidal%20Level&_limit=1000",
         "tide_gauges": API + "stations?type=TideGauge&_limit=500",
         "ie_stations": "https://erddap.marine.ie/erddap/tabledap/IrishNationalTideGaugeNetwork.csv"
                        "?station_id%2Clongitude%2Clatitude&distinct()"}
UNITS = ["mAOD", "m", "mACD", "mASD", "mm"]
SAME_M, SEA_KM, LAND_FILL = 250.0, 3.0, 21.202


def km(lat0: float, lon0: float, lat, lon):
    return np.hypot((np.asarray(lat) - lat0) * 111.2, (np.asarray(lon) - lon0) * 111.2 * math.cos(math.radians(lat0)))


def fetch(meta: Path, name: str):
    f = meta / (f"{name}.csv" if name.startswith("ie_") else f"{name}.json")
    if not f.exists():
        with urllib.request.urlopen(LISTS[name], timeout=120) as r:
            f.write_bytes(r.read())
    raw = f.read_bytes()
    if name.startswith("ie_"):      # station_id,longitude,latitude; the second line is units
        rows = list(csv.reader(raw.decode().splitlines()))[2:]
        return [(r[0], float(r[2]), float(r[1])) for r in rows if r], hashlib.sha256(raw).hexdigest()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def first(x):
    return x[0] if isinstance(x, list) else x


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", type=Path, required=True)
    a = ap.parse_args()
    lists, hashes = {}, {}
    for name in LISTS:
        lists[name], hashes[name] = fetch(a.meta, name)
    national = {x["@id"].rsplit("/", 1)[-1] for x in lists["tide_gauges"]["items"]}
    where = {}
    for x in lists["stations"]["items"] + lists["tide_gauges"]["items"]:
        ref, lat, lon = x["@id"].rsplit("/", 1)[-1], first(x.get("lat")), first(x.get("long"))
        if isinstance(lat, int | float) and isinstance(lon, int | float):
            where[ref] = (float(lat), float(lon), str(first(x.get("label")) or ""))
    counts = {"measures_listed": len(lists["measures"]["items"])}
    best: dict[str, dict] = {}
    for m in lists["measures"]["items"]:
        mid = m["@id"].rsplit("/", 1)[-1]
        if m.get("unitName") not in UNITS or m.get("period") != 900 or "DIFF" in mid:
            continue
        inst = m.get("valueType") == "instantaneous"
        key = (0 if inst else 1, UNITS.index(m["unitName"]), mid)
        ref = m["stationReference"]
        if ref not in best or key < best[ref]["key"]:
            best[ref] = {"key": key, "measure": mid, "unit": m["unitName"], "value": "instantaneous" if inst else "mean"}
    counts["stations_with_a_level_measure"] = len(best)
    stations = [{"station": r, **v, "lat": where[r][0], "lon": where[r][1], "label": where[r][2],
                 "network": "national" if r in national else "ea"} for r, v in best.items() if r in where]
    counts["with_a_position"] = len(stations)
    stations.sort(key=lambda s: (s["network"] != "national", s["key"][0], s["key"][1], s["station"]))
    for name, lat, lon in sorted(lists["ie_stations"]):
        stations.append({"station": name, "key": (0, 0, name), "measure": "Water_Level_OD_Malin", "unit": "m OD Malin",
                         "value": "instantaneous", "lat": lat, "lon": lon, "label": name, "network": "ie"})
    counts["irish_stations"] = len(lists["ie_stations"])
    sites: list[dict] = []
    for s in stations:
        for k in sites:
            same_name = s["network"] == k["network"] == "national" and s["label"] == k["label"]
            if same_name or km(k["lat"], k["lon"], s["lat"], s["lon"]) * 1000 <= SAME_M:
                k["same_place"].append(s["station"])
                break
        else:
            sites.append({**s, "same_place": []})
    counts["sites"] = len(sites)
    st = np.load(a.meta / "static_deptho.npz")
    sea = np.abs(st["deptho"] - LAND_FILL) > 1e-3
    glat, glon = np.meshgrid(st["latitude"], st["longitude"], indexing="ij")
    rows = []
    for s in sites:
        box = (np.abs(glat - s["lat"]) < 0.06) & (np.abs(glon - s["lon"]) < 0.1) & sea
        d = km(s["lat"], s["lon"], glat[box], glon[box])
        s["sea_km"] = round(float(d.min()), 2) if d.size else None
        s["scored"] = s["sea_km"] is not None and s["sea_km"] <= SEA_KM
        rows.append(s)
    rows.sort(key=lambda s: (-s["lat"], s["lon"]))
    counts["sites_with_a_sea_square_within_3_km"] = sum(s["scored"] for s in rows)
    for net in ("national", "ea", "ie"):
        counts[f"{net}_scored"] = sum(s["scored"] and s["network"] == net for s in rows)
    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["station", "label", "lat", "lon", "network", "measure", "unit", "value", "sea_km", "scored", "same_place"]
    with open(OUT / "gauges.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for s in rows:
            w.writerow([s["station"], s["label"], f"{s['lat']:.5f}", f"{s['lon']:.5f}", s["network"], s["measure"],
                        s["unit"], s["value"], s["sea_km"], int(s["scored"]), " ".join(s["same_place"])])
    stage = {"lists": {k: {"url": v, "sha256": hashes[k]} for k, v in LISTS.items()},
             "static_deptho_npz_sha256": hashlib.sha256((a.meta / "static_deptho.npz").read_bytes()).hexdigest(),
             "counts": counts}
    (OUT / "stage.json").write_text(json.dumps(stage, indent=1) + "\n")
    print(json.dumps(counts, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
