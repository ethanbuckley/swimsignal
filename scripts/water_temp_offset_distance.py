"""WATER-TEMP-SUMMER, distance check: does an EA point's frozen C1 offset help at another EA point on the same water
group 250 m to 2 km away? Development on seen rows (May-September 2023-25, already used for C1's held-out score).
Record: docs/WATER-TEMP-SUMMER-2026-12.md, section "Distance check". Offline: no request.

    python scripts/water_temp_offset_distance.py --work <scratch>

Set scratch DIPCAST_ROOT and DIPCAST_STATE before running.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import water_temp_summer_offsets as so  # noqa: E402

wd = so.wd
BANDS = ((0.0, 0.25), (0.25, 0.5), (0.5, 1.0), (1.0, 2.0))   # 0-0.25 km reported beside the asked bands
REPO = so.REPO


# ------------------------------------------------------------------ pure parts (tested on made-up rows)
def km_between(lat1, lon1, lat2, lon2):
    """Straight-line km on a local flat approximation (good to well under 1% at 2 km)."""
    lat1, lon1, lat2, lon2 = (np.asarray(x, float) for x in (lat1, lon1, lat2, lon2))
    dy = (lat1 - lat2) * 111.2
    dx = (lon1 - lon2) * 111.2 * np.cos(np.radians((lat1 + lat2) / 2))
    return np.hypot(dx, dy)


def donors(points: pd.DataFrame, offsets: dict[str, float], bands=BANDS) -> pd.DataFrame:
    """For each point and band: the nearest other point on the same group with an offset, at a distance inside the band
    (lower end exclusive, upper inclusive). `points` has point, group, lat, lon. Returns point, band, donor, km."""
    p = points.dropna(subset=["lat", "lon"]).drop_duplicates("point")
    have = p[p["point"].isin(list(offsets))]
    out = []
    for g, q in p.groupby("group"):
        h = have[have["group"] == g]
        if h.empty:
            continue
        for r in q.itertuples(index=False):
            o = h[h["point"] != r.point]
            if o.empty:
                continue
            km = km_between(r.lat, r.lon, o["lat"].to_numpy(), o["lon"].to_numpy())
            for lo, hi in bands:
                m = (km > lo) & (km <= hi)
                if m.any():
                    i = int(np.argmin(np.where(m, km, np.inf)))
                    out.append({"point": r.point, "band": f"{lo}-{hi} km", "donor": o["point"].iloc[i], "km": float(km[i])})
    return pd.DataFrame(out, columns=["point", "band", "donor", "km"])


def river_key(group: str) -> str | None:
    """The river name in a water group id ("river:river test:<id>" -> "river test"); None for an unnamed group."""
    parts = str(group).split(":")
    return parts[1].strip().lower() if len(parts) >= 3 and parts[0] == "river" else None


def spot_coverage(spots: pd.DataFrame, points: pd.DataFrame, offsets: dict[str, float], limits_km) -> dict:
    """River spots with an offset point on the same named river (spot `river` against the group's name) within each
    limit; and, for comparison, any offset point within the limit whatever the river."""
    p = points[points["point"].isin(list(offsets))].dropna(subset=["lat", "lon"]).copy()
    p["river"] = p["group"].map(river_key)
    out = {"river_spots": int(len(spots))}
    km = km_between(spots["lat"].to_numpy()[:, None], spots["lon"].to_numpy()[:, None],
                    p["lat"].to_numpy()[None, :], p["lon"].to_numpy()[None, :])
    same = spots["river"].fillna("").str.strip().str.lower().to_numpy()[:, None] == p["river"].fillna("~").to_numpy()[None, :]
    for lim in limits_km:
        out[f"same_river_within_{int(lim * 1000)}_m"] = int(((km <= lim) & same).any(axis=1).sum())
        out[f"any_within_{int(lim * 1000)}_m"] = int((km <= lim).any(axis=1).sum())
    return out


# ------------------------------------------------------------------ run
def run(work: Path) -> dict:
    before = so.input_hashes() | {"offsets": so.sha256(so.OFFSETS)}
    wt, m = so.model()
    offs = so.load_offsets()
    ho = pd.read_parquet(so.HELD_OUT)
    ho = ho[(ho["type"] == "river") & ho["year"].between(2023, 2025)].reset_index(drop=True)
    ho["live"] = m.predict_rows(ho)
    pts = pd.read_parquet(wd.POINT_TABLES[0])[["point", "group", "lat", "lon"]]
    dn = donors(pts[pts["point"].isin(ho["point"].unique()) | pts["point"].isin(list(offs))], offs)
    res = {"rows": int(len(ho)), "bands": {}, "offsets_sha256": so.sha256(so.OFFSETS)}
    for band, b in dn.groupby("band"):
        d = ho.merge(b[["point", "donor", "km"]], on="point")
        live = d["live"].to_numpy(float)
        cand = live - d["donor"].map(offs).to_numpy(float)
        r = so.score_block(d, cand, live)
        own = d["point"].isin(list(offs)).to_numpy()
        r["points"] = int(d["point"].nunique())
        r["median_km"] = float(d["km"].median())
        if own.sum() >= so.GATE_ROWS:
            # the point's own offset on the same rows, for scale
            do = d[own]
            r["own_offset_same_rows"] = so.score_block(do, so.apply_offsets(do["point"], do["live"].to_numpy(float), offs),
                                                       do["live"].to_numpy(float))
        res["bands"][band] = r
    spots = pd.concat([pd.read_csv(REPO / f) for f in ("spots.csv", "spots-osm.csv")], ignore_index=True)
    spots = spots[spots["kind"] == "river"].drop_duplicates("id")
    res["spots"] = spot_coverage(spots, pts, offs, (0.05, 0.1, 0.25, 0.5, 1.0, 2.0))
    assert so.input_hashes() | {"offsets": so.sha256(so.OFFSETS)} == before, "an input changed"
    res["inputs"] = before
    (work / "distance.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--work", type=Path, required=True)
    a = ap.parse_args(argv)
    assert os.environ.get("DIPCAST_ROOT") and os.environ.get("DIPCAST_STATE"), "set scratch DIPCAST_ROOT and DIPCAST_STATE"
    a.work.mkdir(parents=True, exist_ok=True)
    r = run(a.work)
    for band, b in r["bands"].items():
        s = b.get("stats")
        if not s:
            print(band, b)
            continue
        line = (f"{band}: rows {b['rows']} groups {b['groups']} points {b['points']} | live {s['live']['rmse']:.2f} "
                f"cand {s['cand']['rmse']:.2f} diff {s['cand-live']['rmse_diff']:+.2f} [{s['cand-live']['lo']:+.2f},{s['cand-live']['hi']:+.2f}]"
                f" g90 {s['cand']['g90']:.2f} [{s['cand']['g90_lo']:.2f},{s['cand']['g90_hi']:.2f}] vs live {s['live']['g90']:.2f}")
        own = b.get("own_offset_same_rows", {}).get("stats")
        if own:
            line += f" | own offset diff {own['cand-live']['rmse_diff']:+.2f} [{own['cand-live']['lo']:+.2f},{own['cand-live']['hi']:+.2f}] on {b['own_offset_same_rows']['rows']} rows"
        print(line)
    print(r["spots"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
