"""The tide's stream off each beach in Britain and Ireland, as a few numbers a beach: data/raw/tide_streams.json.

The Copernicus Marine model of the seas round Britain gives the surface current every hour on 1.5 km squares
(NWSHELF_ANALYSISFORECAST_PHY_004_013, dataset cmems_mod_nws_phy-cur_anfc_1.5km-2D_PT1H-i). Most of that current near
a British shore is the tide, and the tide repeats: it is a sum of waves of known periods (M2, S2 and so on). This fits
those waves to the hours on disk at the sea square nearest each beach's sampling point, so the stream can be worked
out for any later hour with no request (src/dipcast/tide_stream.py).

    python scripts/make_tide_streams.py --currents ~/dipcast-scratch/coastal-c3-currents \
        --directories scotland.json ireland.json northern_ireland.json

--directories: copies of the live site's data/<nation>.json, for the positions of waters outside England and Wales.
Without them only England and Wales are fitted; --keep then leaves the others' fits in the file as they were.

--currents: the folder scripts/coastal_c1/currents.py fetch and currents_unpack.py left (cur_<lat>_<lon>_<year>.npz,
uo and vo in m/s). Nothing is fetched here.

Each beach also gets a check on hours kept back: the main eight waves fitted to the 2025 hours before 1 August,
scored on August and September 2025. `r2` is the share of the model current's variance the tide explains there. The
shipped numbers are fitted to every hour on disk. Two things are left out and said on the page: wind, waves and
rivers, and the slow 18.6-year change in the moon's waves (a few per cent of the main one).
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "data" / "raw" / "tide_streams.json"
POINTS = REPO / "data" / "raw" / "bathing_water_points.json"
CATALOGUE = REPO / "data" / "raw" / "coastal_catalogue.json"
# Degrees an hour. The first eight are the check's; the last three need half a year to tell from their neighbours.
SPEEDS = {"M2": 28.9841042, "S2": 30.0, "N2": 28.4397295, "K1": 15.0410686, "O1": 13.9430356, "M4": 57.9682084,
          "MS4": 58.9841042, "M6": 86.9523127, "K2": 30.0821373, "P1": 14.9589314, "Q1": 13.3986609}
CHECK = list(SPEEDS)[:8]
T0 = "2024-01-01T00:00:00"          # the hour the waves' phases are counted from, UTC
MAX_KM = 3.0                        # a beach further than this from a sea square gets nothing
CUT = np.datetime64("2025-08-01")   # the check: fitted before, scored from


def design(t: np.ndarray, names: list[str]) -> np.ndarray:
    h = (t - np.datetime64(T0)).astype("timedelta64[s]").astype(float) / 3600
    cols = [np.ones_like(h)]
    for n in names:
        w = np.deg2rad(SPEEDS[n]) * h
        cols += [np.cos(w), np.sin(w)]
    return np.stack(cols, 1)


def fit(t, u, v, names):
    x = design(t, names)
    return np.linalg.lstsq(x, u, rcond=None)[0], np.linalg.lstsq(x, v, rcond=None)[0]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--currents", type=Path, required=True)
    ap.add_argument("--directories", type=Path, nargs="*", default=[],
                    help="the site's own data/scotland.json, ireland.json and northern_ireland.json: their waters' "
                         "positions (each site's lat and lon). Only the fits are written, not the positions.")
    ap.add_argument("--keep", action="store_true", help="keep the fits already in --out for waters not refitted here")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    # England: the coastal catalogue's waters. Wales: every designated water (an inland one has no sea square near).
    coastal = {x["eubwidNotation"] for x in json.loads(CATALOGUE.read_text())["items"]}
    both = json.loads(POINTS.read_text())
    points = {k: v for k, v in both["england"].items() if k in coastal} | both["wales"]
    for f in a.directories:   # Scotland, the Republic of Ireland, Northern Ireland: an inland water has no sea square near
        points |= {x["id"]: [x["lat"], x["lon"]] for x in json.loads(f.read_text())["sites"]
                   if isinstance(x.get("lat"), int | float) and isinstance(x.get("lon"), int | float)}
    boxes: dict = {}

    def box(lat0: float, lon0: float, year: int):
        k = (lat0, lon0, year)
        if k not in boxes:
            f = a.currents / f"cur_{lat0:.1f}_{lon0:.1f}_{year}.npz"
            boxes[k] = np.load(f) if f.exists() else None
        return boxes[k]

    sites, skipped = {}, {"no_box": 0, "far": 0}
    for sid in sorted(points):
        lat, lon = points[sid]
        lat0, lon0 = np.floor(lat * 2) / 2, np.floor(lon * 2) / 2
        d25, d24 = box(lat0, lon0, 2025), box(lat0, lon0, 2024)
        if d25 is None:
            skipped["no_box"] += 1
            continue
        yy, xx = np.meshgrid(d25["latitude"], d25["longitude"], indexing="ij")
        km = np.hypot((yy - lat) * 111.2, (xx - lon) * 111.2 * np.cos(np.deg2rad(lat)))
        km[np.isnan(d25["uo"]).any(axis=0)] = 1e9      # a square dry at any hour is not sea
        i, j = np.unravel_index(km.argmin(), km.shape)
        if km[i, j] > MAX_KM:
            skipped["far"] += 1
            continue
        t, u, v = d25["time"], d25["uo"][:, i, j].astype(float), d25["vo"][:, i, j].astype(float)
        before = t < CUT
        cu, cv = fit(t[before], u[before], v[before], CHECK)
        x = design(t[~before], CHECK)
        err = np.mean((u[~before] - x @ cu) ** 2 + (v[~before] - x @ cv) ** 2)
        r2 = 1 - err / (np.var(u[~before]) + np.var(v[~before]))
        if d24 is not None and not np.isnan(d24["uo"][:, i, j]).any():
            t = np.concatenate([d24["time"], t])
            u = np.concatenate([d24["uo"][:, i, j].astype(float), u])
            v = np.concatenate([d24["vo"][:, i, j].astype(float), v])
        cu, cv = fit(t, u, v, list(SPEEDS))
        x = design(t, list(SPEEDS))
        sites[sid] = {"km": round(float(km[i, j]), 1), "r2": round(float(r2), 2), "rmse": round(float(np.sqrt(err)), 3),
                      "p95": round(float(np.percentile(np.hypot(x @ cu, x @ cv), 95)), 3), "hours": int(len(t)),
                      "u": [round(float(c), 4) for c in cu], "v": [round(float(c), 4) for c in cv]}
    if a.keep and a.out.exists():
        sites = json.loads(a.out.read_text())["sites"] | sites
    doc = {"made_at": datetime.now(UTC).isoformat(timespec="seconds"),
           "what": ("The tide's stream at the sea square nearest each coastal bathing water in England, Wales, Scotland and Ireland: a "
                    "mean and a cosine and sine part for each wave in `waves`, eastward (u) and northward (v), m/s. "
                    "u(t) = u[0] + sum of u[2k+1] cos(w_k h) + u[2k+2] sin(w_k h), h the hours since `t0` (UTC), w_k "
                    "the wave's degrees an hour. km: the water's sampling point (England, Wales) or listed position to the square's centre. r2 and rmse (m/s): the "
                    "tide's fit to the model's current in August and September 2025, hours kept out of that fit. "
                    "p95: the fitted stream's 95th centile speed, m/s."),
           "source": "Copernicus Marine NWSHELF_ANALYSISFORECAST_PHY_004_013, cmems_mod_nws_phy-cur_anfc_1.5km-2D_PT1H-i",
           "credit": "Generated using E.U. Copernicus Marine Service Information; https://doi.org/10.48670/moi-00054",
           "t0": T0, "waves": SPEEDS, "skipped": skipped, "sites": sites}
    a.out.write_text(json.dumps(doc, separators=(",", ":")) + "\n")
    r = np.array([s["r2"] for s in sites.values()])
    quiet = sum(s["p95"] < 0.1 for s in sites.values())
    print(f"{len(sites)} beaches, {skipped}; r2 median {np.median(r):.2f}, at least 0.7: {(r >= 0.7).sum()}, "
          f"quiet (p95 under 0.1 m/s): {quiet}; {a.out.stat().st_size / 1e3:.0f} kB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
