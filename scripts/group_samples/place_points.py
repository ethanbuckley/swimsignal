"""Check each group sampling point against the listed places near it on the river network, and write the result to
data/group-samples/placements.json, which the build reads (group_samples.attach_group_samples). Offline: run it after
adding or changing a group's file, with a scratch DIPCAST_ROOT holding the river network and the overflow table, and
DIPCAST_STATE pointing at a scratch folder (AGENTS.md). It reads them only.

    DIPCAST_ROOT=<scratch> DIPCAST_STATE=<scratch>/state PYTHONPATH=src \
        python scripts/group_samples/place_points.py data/group-samples spots.csv spots-osm.csv

A candidate is a listed river or lake place on the same named river within group_samples.MATCH_M in a straight line.
It is linked only if it passes the checks the Wessex river samples passed (scripts/export_wessex_river_samples.py,
`place`): both pins land on the same watercourse, the distance along the river is known and at most ALONG_MAX_M, and
the same monitored storm overflows are upstream of both, with none between. So a point below a sewage works' storm
overflow is never shown as the water at a place above it. A treated-effluent outfall with no storm overflow is not in
the overflow table, and this check cannot see it: the record says so.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ALONG_MAX_M = 1_500.0


def main(folder: str, *spot_files: str) -> None:
    import pandas as pd

    from dipcast import config
    from dipcast import group_samples as gs
    from dipcast.model.transport import locate_pin, river_velocity, upstream_overflows
    from dipcast.network.rivers import RiverNetwork
    from dipcast.overflows import load_overflows

    rows, warnings = gs.load(Path(folder))
    if warnings:
        sys.exit("fix these rows first:\n" + "\n".join(warnings))
    places = [r for f in spot_files for r in csv.DictReader(open(f)) if r["kind"] in ("river", "lake")]
    for p in places:
        p["lat"], p["lon"] = float(p["lat"]), float(p["lon"])
    net = RiverNetwork.load()
    ov = load_overflows(net)
    ov_path = config.state_read("overflows.parquet")
    up_cache: dict = {}

    def upstream(lat, lon, river, name=None):
        k = (round(lat, 6), round(lon, 6), river, name)
        if k not in up_cache:
            pin = locate_pin(net, float(lon), float(lat), river_hint=river, name=name)
            up_cache[k] = (pin, upstream_overflows(net, pin, ov, velocity_ms=river_velocity(None)).set_index("site_id"))
        return up_cache[k]

    out = []
    for s in gs.sites(rows):
        rk = gs.river_key(s["river"])
        for p in places:
            straight = gs.metres(s["lat"], s["lon"], p["lat"], p["lon"])
            if not rk or gs.river_key(p["river"]) != rk or straight > gs.MATCH_M:
                continue
            pin_s, up_s = upstream(p["lat"], p["lon"], p["river"], p["name"])
            pin_p, up_p = upstream(s["lat"], s["lon"], p["river"])
            common = up_s.index.intersection(up_p.index)
            gaps = (up_p.loc[common, "distance_m"] - up_s.loc[common, "distance_m"]) if len(common) else pd.Series(dtype=float)
            along = float(gaps.median()) if len(gaps) else None
            between = sorted(set(up_s.index) ^ set(up_p.index))
            checks = {"same_river": gs.river_key(pin_s.watercourse) == gs.river_key(pin_p.watercourse) == rk,
                      "along_known": along is not None and float(gaps.max() - gaps.min()) < 1.0,
                      "within_along": along is not None and abs(along) <= ALONG_MAX_M,
                      "no_overflow_between": not between}
            out.append({"group": s["group"], "site": s["site_name"], "lat": s["lat"], "lon": s["lon"], "spot_id": p["id"],
                        "straight_m": round(straight), "along_m": None if along is None else round(along),
                        "direction": None if along is None else ("downstream" if along > 0 else "upstream"),
                        "between": between, "checks": checks, "linked": all(checks.values())})
    doc = {"schema": "swimsignal.group-placements", "version": "1.0", "checked": date.today().isoformat(),
           "network_key": net.topology_key(),
           "overflow_table_sha256": hashlib.sha256(ov_path.read_bytes()).hexdigest(),
           "along_max_m": ALONG_MAX_M, "match_m": gs.MATCH_M,
           "points": sorted(out, key=lambda x: (x["group"], x["site"], x["spot_id"]))}
    dst = Path(folder) / "placements.json"
    dst.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    for x in doc["points"]:
        print(f"{'LINK' if x['linked'] else 'no  '} {x['spot_id']:<24} {x['site'][:34]:<34} {x['straight_m']:>5} m "
              f"along {x['along_m']} {x['direction']} between={len(x['between'])} "
              f"{','.join(k for k, v in x['checks'].items() if not v)}")
    print(f"{sum(x['linked'] for x in out)} of {len(out)} candidates linked; written to {dst}")


if __name__ == "__main__":
    main(*sys.argv[1:])
