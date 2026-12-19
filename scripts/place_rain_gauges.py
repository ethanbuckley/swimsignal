"""Write data/processed/place_rain_gauges.v1.json: the Environment Agency rain gauge nearest each listed place (spots.csv
and spots-osm.csv), for the measured line in the place's Rain day by day sheet (src/dipcast/place_gauges.py).

The same two station lists, rule and code as the beach table (scripts/beach_rain_gauges.py): the flood-monitoring API's
rainfall stations for positions and the 15-minute measure, the Hydrology API's for names. Here one gauge a place,
within REACH_KM. Two requests, run off CI when the station lists or the places change. Open Government Licence v3.0.

The build asks for nothing more: its beach gauge fetch reads the whole network's readings page by page and keeps the
measures it is told to (beach_gauges.load), and this table's measures are added to that list.

    python scripts/place_rain_gauges.py                                   # fetch both lists, write the file
    python scripts/place_rain_gauges.py --fm a.json --hydrology b.json    # from saved lists
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import beach_rain_gauges as brg  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "place_rain_gauges.v1.json"
SPOT_FILES = (ROOT / "spots.csv", ROOT / "spots-osm.csv")
REACH_KM = 10.0


def places(files=SPOT_FILES) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for f in files:
        if not f.exists():
            continue
        for row in csv.DictReader(f.open()):
            try:
                out.setdefault(row["id"], [float(row["lat"]), float(row["lon"])])
            except (KeyError, ValueError):
                continue
    return out


def build(fm: list[dict], hydrology: list[dict], points: dict[str, list[float]], fetched_at: str) -> dict:
    found = brg.gauges(fm, hydrology)
    near = {}
    for sid, p in sorted(points.items()):
        d = min(((brg.km((p[0], p[1]), (g["lat"], g["lon"])), ref) for ref, g in found.items()), default=None)
        if d and d[0] <= REACH_KM:
            near[sid] = [d[1], round(d[0], 2)]
    used = sorted({ref for ref, _ in near.values()})
    return {"schema": "swimsignal.place-rain-gauges", "version": "1.0", "fetched_at": fetched_at,
            "sources": {"stations": brg.FM.split("?")[0], "names": brg.HYDROLOGY.split("?")[0]},
            "licence": "Open Government Licence v3.0", "rule": {"reach_km": REACH_KM, "per_place": 1},
            "gauges": {ref: found[ref] for ref in used}, "places": near}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fm", type=Path)
    ap.add_argument("--hydrology", type=Path)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)

    def read(p: Path) -> list[dict]:
        d = json.loads(p.read_text())
        return d.get("items", d) if isinstance(d, dict) else d
    fm = read(a.fm) if a.fm else brg._get(brg.FM)
    hydrology = read(a.hydrology) if a.hydrology else brg._get(brg.HYDROLOGY)
    pts = places()
    doc = build(fm, hydrology, pts, datetime.now(UTC).replace(microsecond=0).isoformat())
    a.out.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(f"{len(doc['places'])} of {len(pts)} places have a gauge within {REACH_KM:g} km; {len(doc['gauges'])} gauges",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
