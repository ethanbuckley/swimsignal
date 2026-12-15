"""The winter beach rain word's cut-points for every English beach page's rain square (docs/BEACH-WINTER-STATEMENT-2026-12.md,
"Both pass": cut-points for those beaches made the same way from their own cells). Rain only: no sample is read.

    PYTHONPATH=src python scripts/beach_winter/cuts_all.py <ERA5-Land cell dir>

The squares are those of data/raw/bathing_water_points.json's English points (0.1 degree, as rain_history gives each page
its rain) whose ERA5-Land files are in the folder given: the scratch clone holds every square of the English beach
directory's 426 waters, and inland waters' squares that are not there are listed, with no cut-points. Each square's
cut-points come from beach_read.cutpoints, the function the read froze for the ten tested beaches, unchanged. Writes
data/processed/beach_winter_rain_usual.v1.json; src/dipcast/beach_winter_word.py holds its SHA-256. Refuses if a square
the read froze comes out different."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import beach_read as br  # noqa: E402

OUT = REPO / "data" / "processed" / "beach_winter_rain_usual.v1.json"
POINTS = REPO / "data" / "raw" / "bathing_water_points.json"


def square(lat: float, lon: float) -> tuple[float, float]:
    """The 0.1 degree square, as rain_history._cell gives a page's rain."""
    return round(round(lat / 0.1) * 0.1, 1) + 0.0, round(round(lon / 0.1) * 0.1, 1) + 0.0


def main(era5: Path) -> None:
    pts = json.loads(POINTS.read_text())["england"]
    every = sorted({square(float(p[0]), float(p[1])) for p in pts.values()})
    squares = [q for q in every if any(era5.glob(f"archive_{q[0]:.3f}_{q[1]:.3f}_*.parquet"))]
    absent = [f"{q[0]:.3f}_{q[1]:.3f}" for q in every if q not in squares]
    cuts = br.cutpoints(era5, squares)
    frozen = json.loads(br.CUTS.read_text())
    clash = {k: (v, cuts[k]) for k, v in frozen.items() if k in cuts and cuts[k] != v}
    if clash:
        raise SystemExit(f"a square the read froze comes out different: {clash}")
    doc = {"schema": "swimsignal.beach-winter-rain-usual", "version": "1.0", "rule": "beach-winter-rain-word-v1",
           "what": ("Per 0.1 degree square of an English bathing water: one third and two thirds of the ERA5-Land rain in the "
                    "48 hours to 12:00 Europe/London on October to April days from 1 February 2012 to 30 April 2026, to "
                    "0.1 mm. Under the lower: less rain than usual; over the upper: more; else about. A square whose two "
                    "are closer than 1.0 mm has no word (word false)."),
           "made_by": "scripts/beach_winter/cuts_all.py, with scripts/beach_winter/beach_read.py cutpoints unchanged",
           "statement": "docs/BEACH-WINTER-STATEMENT-2026-12.md",
           "points_file": "data/raw/bathing_water_points.json (england)",
           "squares_read_froze": sorted(k for k in frozen if k in cuts),
           "squares_without_rain_files": absent,
           "credit": "Contains modified Copernicus Climate Change Service information (ERA5-Land).",
           "squares": cuts}
    OUT.write_text(json.dumps(doc, indent=1, sort_keys=False) + "\n")
    print(json.dumps({"squares": len(cuts), "without_rain_files": len(absent), "no_word": sum(1 for v in cuts.values() if not v["word"]),
                      "days": sorted({v["days"] for v in cuts.values()}),
                      "lower": [min(v["lower"] for v in cuts.values()), max(v["lower"] for v in cuts.values())],
                      "upper": [min(v["upper"] for v in cuts.values()), max(v["upper"] for v in cuts.values())],
                      "matched_frozen": len(doc["squares_read_froze"])}))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
