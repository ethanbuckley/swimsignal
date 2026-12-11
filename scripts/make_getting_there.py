"""The nearest bus stops and railway stations to each forecast place: data/raw/getting_there.json.

From NaPTAN, the Department for Transport's list of every public transport stop in Great Britain, under the Open
Government Licence v3.0 (https://beta-naptan.dft.gov.uk/download: "All content is available under the Open Government
Licence v3.0", "© Crown copyright"; data.gov.uk lists the dataset as OGL, publisher the Department for Transport).

One request for the national CSV (about 102 MB on 11 Dec 2026, 436,000 stops; the API allows 200 requests an hour),
kept in DIPCAST_CACHE, or --csv for a copy already downloaded. Run it when places are added, and once a year.

Which stops:
- Bus: active on-street stops and bus station bays (StopType BCT, BCS), not flexible zones or hail-and-ride
  sections (BusStopType FLX, HAR), which are not a stop at a place. Within BUS_KM, the nearest BUS_N by distinct name
  (the two sides of a road share one). 3 km is about 40 minutes' walk. On 11 Dec 2026, 136 of the 141 places had a
  stop that close (81 within 500 m, 111 within 1 km); the other five are 3.3 to 6.1 km from one (Sallochy, Semerwater,
  Loch Lubnaig, Tongue Pot, Birks Bridge), past a walk anyone would plan around a bus.
- Rail: active station entrances (StopType RLY), within RAIL_KM, the nearest RAIL_N. 137 of 141 places had a station
  within 25 km (57 within 5 km, 90 within 10 km). The other four are 25.4 to 36.5 km away (Tarr Steps, the Dee at
  Aboyne and Cambus o' May, Loch Maree), where a station is the start of a long onward trip, not a way to the water.

Stops with no latitude and longitude in the file (many in Cumbria) are placed from their British National
Grid easting and northing. Nothing here says a bus calls: an active stop is in the list, not in a timetable.

    python scripts/make_getting_there.py [--csv path/to/stops.csv]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))

URL = "https://naptan.api.dft.gov.uk/v1/access-nodes?dataFormat=csv"
PAGE = "https://beta-naptan.dft.gov.uk/download"
OUT = REPO / "data" / "raw" / "getting_there.json"
BUS_KM, BUS_N = 3.0, 3
RAIL_KM, RAIL_N = 25.0, 2
BUS_TYPES = {"BCT", "BCS"}
NOT_A_STOP = {"FLX", "HAR"}


def fetch(dest: Path) -> Path:
    import httpx
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", URL, timeout=600, follow_redirects=True, headers={"User-Agent": "swimsignal-build"}) as r:
        r.raise_for_status()
        with dest.open("wb") as f:
            for chunk in r.iter_bytes():
                f.write(chunk)
    return dest


def read_stops(path: Path) -> tuple[list[dict], list[dict]]:
    """(bus stops, stations): active ones with a position, as {atco, name, indicator, locality, lat, lon}."""
    from pyproj import Transformer
    bng = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
    bus, rail = [], []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("Status") != "active":
                continue
            kind = "bus" if r.get("StopType") in BUS_TYPES and r.get("BusStopType") not in NOT_A_STOP else \
                "rail" if r.get("StopType") == "RLY" else None
            if not kind:
                continue
            try:
                lat, lon = float(r["Latitude"]), float(r["Longitude"])
            except (TypeError, ValueError):
                try:
                    lon, lat = bng.transform(float(r["Easting"]), float(r["Northing"]))
                except (TypeError, ValueError):
                    continue
            name = " ".join((r.get("CommonName") or "").split())
            if kind == "rail":
                name = name.removesuffix(" Rail Station").removesuffix(" Railway Station")
            if not name:
                continue
            (bus if kind == "bus" else rail).append({
                "atco": r["ATCOCode"], "name": name, "indicator": " ".join((r.get("Indicator") or "").split()),
                "locality": " ".join((r.get("LocalityName") or "").split()), "lat": round(lat, 5), "lon": round(lon, 5)})
    return bus, rail


def nearest(at: tuple[float, float], stops: list[dict], arr: tuple[np.ndarray, np.ndarray], reach_km: float,
            n: int) -> list[dict]:
    """The nearest n within reach_km, one per name, each with its straight-line distance in metres ("m")."""
    la, lo = arr
    a0, o0 = math.radians(at[0]), math.radians(at[1])
    h = np.sin((la - a0) / 2) ** 2 + np.cos(a0) * np.cos(la) * np.sin((lo - o0) / 2) ** 2
    d = 12742 * np.arcsin(np.sqrt(h))
    out, names = [], set()
    for i in np.argsort(d):
        if d[i] > reach_km or len(out) == n:
            break
        s = stops[int(i)]
        if s["name"].lower() in names:
            continue
        names.add(s["name"].lower())
        out.append({**s, "m": int(round(d[i] * 1000))})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, help="a NaPTAN CSV already downloaded")
    args = ap.parse_args()
    import build_site as bs
    from dipcast import config, scotland_trial
    path = args.csv or fetch(config.CACHE / "naptan" / "stops.csv")
    bus, rail = read_stops(path)
    arrs = {k: (np.radians([s["lat"] for s in v]), np.radians([s["lon"] for s in v])) for k, v in (("bus", bus), ("rail", rail))}
    spots = bs.load_spots(bs.SPOT_FILES + [bs.ROOT / scotland_trial.SPOTS_FILE])
    out = {}
    for _, s in spots.iterrows():
        at = (float(s["lat"]), float(s["lon"]))
        out[s["id"]] = {"bus": nearest(at, bus, arrs["bus"], BUS_KM, BUS_N),
                        "rail": nearest(at, rail, arrs["rail"], RAIL_KM, RAIL_N)}
    OUT.write_text(json.dumps({
        "made_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": URL, "page": PAGE,
        "licence": "Open Government Licence v3.0",
        "credit": "Contains public sector information licensed under the Open Government Licence v3.0. NaPTAN, "
                  "Department for Transport, © Crown copyright.",
        "bus_km": BUS_KM, "rail_km": RAIL_KM,
        "spots": dict(sorted(out.items())),
    }, ensure_ascii=False, separators=(",", ":")) + "\n")
    had = sum(1 for v in out.values() if v["bus"]), sum(1 for v in out.values() if v["rail"])
    print(f"{len(out)} places: {had[0]} with a bus stop within {BUS_KM:g} km, {had[1]} with a station within "
          f"{RAIL_KM:g} km -> {OUT.relative_to(REPO)} ({OUT.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
