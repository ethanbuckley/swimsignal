"""Write data/processed/beach_rain_gauges.v1.json: the Environment Agency rain gauges nearest each English beach, for
the live gauge readings on its page (src/dipcast/beach_gauges.py, docs/BEACH-GAUGES-2026-12.md).

Two requests, run off CI when the station lists change (they rarely do):
- the flood-monitoring API's rainfall stations (positions and the 15-minute measure the build asks for);
- the Hydrology API's rainfall stations, for each gauge's name (the flood-monitoring list calls 1,039 of 1,045
  "Rainfall station"). Joined on the station reference.

For each English bathing water in data/raw/bathing_water_points.json: the nearest two gauges with a 15-minute measure
within REACH_KM, nearest first. Both lists are Open Government Licence v3.0.

    python scripts/beach_rain_gauges.py              # fetch both lists, write the file
    python scripts/beach_rain_gauges.py --fm a.json --hydrology b.json   # from saved lists
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POINTS = ROOT / "data" / "raw" / "bathing_water_points.json"
OUT = ROOT / "data" / "processed" / "beach_rain_gauges.v1.json"
FM = "https://environment.data.gov.uk/flood-monitoring/id/stations?parameter=rainfall&_limit=5000"
HYDROLOGY = "https://environment.data.gov.uk/hydrology/id/stations?observedProperty=rainfall&_limit=5000"
REACH_KM = 10.0
PER_BEACH = 2
NAME_KM = 1.0


def km(a: tuple[float, float], b: tuple[float, float]) -> float:
    r = math.pi / 180
    h = (math.sin((b[0] - a[0]) * r / 2) ** 2
         + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def name(label: str | None) -> str | None:
    """A station's label as a place name: spaces collapsed, an all-capitals label in title case. None for a label
    that names no place."""
    s = re.sub(r"\s+", " ", str(label or "")).strip()
    if not s or s.lower() in {"rainfall station", "rainfall", "raingauge", "rain gauge"}:
        return None
    if s.isupper():
        s = s.title()
    return s


def measure(station: dict) -> str | None:
    """The station's 15-minute rainfall total's measure id (the last part of its URL), or None."""
    for m in station.get("measures") or []:
        mid = str(m.get("@id") or "").rsplit("/", 1)[-1]
        if m.get("parameter") == "rainfall" and mid.endswith("-t-15_min-mm"):
            return mid
    return None


def gauges(fm: list[dict], hydrology: list[dict]) -> dict[str, dict]:
    """{reference: {"name", "lat", "lon", "measure"}} for every flood-monitoring rainfall station with a position and
    a 15-minute measure. name from the Hydrology API's label for the same reference when that station is within
    NAME_KM of it (a reference such as "0" is not unique), else None."""
    names: dict[str, list[tuple]] = {}
    for h in hydrology:
        ref = str(h.get("stationReference") or h.get("wiskiID") or "")
        lat, lon = h.get("lat"), h.get("long")
        if ref and name(h.get("label")) and isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            names.setdefault(ref, []).append((float(lat), float(lon), name(h.get("label"))))
    out = {}
    for s in fm:
        ref, m = str(s.get("stationReference") or s.get("notation") or ""), measure(s)
        lat, lon = s.get("lat"), s.get("long")
        if not ref or not m or not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue
        same = [n for la, lo, n in names.get(ref, []) if km((la, lo), (float(lat), float(lon))) <= NAME_KM]
        out[ref] = {"name": (same[0] if len(set(same)) == 1 else None) or name(s.get("label")), "lat": round(float(lat), 5),
                    "lon": round(float(lon), 5), "measure": m}
    return out


def nearest(points: dict[str, list], found: dict[str, dict]) -> dict[str, list[list]]:
    """{site id: [[reference, km], ...]}: up to PER_BEACH gauges within REACH_KM, nearest first. A beach with none is
    left out."""
    out = {}
    for sid, p in sorted(points.items()):
        d = sorted((km((p[0], p[1]), (g["lat"], g["lon"])), ref) for ref, g in found.items())
        near = [[ref, round(k, 2)] for k, ref in d[:PER_BEACH] if k <= REACH_KM]
        if near:
            out[sid] = near
    return out


def build(fm: list[dict], hydrology: list[dict], points: dict[str, list], fetched_at: str) -> dict:
    found = gauges(fm, hydrology)
    beaches = nearest(points, found)
    used = sorted({ref for near in beaches.values() for ref, _ in near})
    return {"schema": "swimsignal.beach-rain-gauges", "version": "1.0", "fetched_at": fetched_at,
            "sources": {"stations": FM.split("?")[0], "names": HYDROLOGY.split("?")[0]},
            "licence": "Open Government Licence v3.0",
            "rule": {"reach_km": REACH_KM, "per_beach": PER_BEACH},
            "gauges": {ref: found[ref] for ref in used}, "beaches": beaches}


def _get(url: str) -> list[dict]:
    import httpx
    r = httpx.get(url, timeout=60, headers={"User-Agent": "swimsignal-build"})
    r.raise_for_status()
    return r.json().get("items") or []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fm", type=Path, help="a saved flood-monitoring station list")
    ap.add_argument("--hydrology", type=Path, help="a saved Hydrology API station list")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)

    def read(p: Path) -> list[dict]:
        d = json.loads(p.read_text())
        return d.get("items", d) if isinstance(d, dict) else d
    fm = read(a.fm) if a.fm else _get(FM)
    hydrology = read(a.hydrology) if a.hydrology else _get(HYDROLOGY)
    points = json.loads(POINTS.read_text())["england"]
    doc = build(fm, hydrology, points, datetime.now(UTC).replace(microsecond=0).isoformat())
    a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    two = sum(len(v) == 2 for v in doc["beaches"].values())
    named = sum(bool(g["name"]) for g in doc["gauges"].values())
    print(f"{len(doc['beaches'])} of {len(points)} English beaches have a gauge within {REACH_KM:g} km, {two} have two; "
          f"{len(doc['gauges'])} gauges, {named} named", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
