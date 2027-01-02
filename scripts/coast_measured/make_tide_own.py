"""data/raw/tide_gauges_own.json: gauges whose tide is fitted to their own past readings, beside tide_gauges.json's.

    uv run python scripts/coast_measured/make_tide_own.py --fits <the fits, one JSON list, one entry a gauge>

The fits used tide_times.py unchanged on each gauge's readings from June 2023 to May 2025 (GESLA 4.1), and were scored
on June 2025 to May 2026, which they had not used, against the bar the site already held a gauge to: typically within
15 minutes and 9 in 10 within 30. Only the regional programmes of England and the Irish Marine Institute. A new gauge
that failed withholds, as the site's other failing ones do. docs/DESIGN.md, "Tide times from more gauges".
"""

import argparse
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NETWORK = {"cco": "regional", "mi_c": "ie_own"}
NAMES = {"Union_Hall_Harbor_2": "Union Hall", "Dingle_Harbour": "Dingle", "Castletownbere_Port": "Castletownbere",
         "Kinvara_Unreferenced": "Kinvara"}
SKIP = {"Union_Hall_Harbor"}      # the same place's other sensor, marked "possible quality control issues"

a = argparse.ArgumentParser()
a.add_argument("--fits", type=Path, required=True)
gauges, failing = {}, {"high": [], "low": []}
for g in json.loads(a.parse_args().fits.read_text()):
    if not g.get("new") or g["src"] not in NETWORK or g["name"] in SKIP or "ok" not in g.get("high", {}):
        continue
    name = NAMES.get(g["name"], g["name"].replace("_", " "))
    for item in ("high", "low"):
        if g[item].get("ok") is False:
            failing[item].append([g["lat"], g["lon"], name, NETWORK[g["src"]]])
    # A gauge that dries at low water can only be scored on the higher lows, which says nothing of the rest (Penarth).
    if g["low"]["n"] < 0.7 * g["high"]["n"]:
        g["low"]["ok"] = None
    if g["high"]["ok"]:
        gauges[f"own:{g['name']}"] = {
            "label": g["name"], "name": name, "network": NETWORK[g["src"]], "own": True, "lat": g["lat"], "lon": g["lon"],
            "coef": g["coef"], "offset": {"high": 0.0, "low": 0.0},
            **{item: {"pass": g[item].get("ok") is True, "median_min": g[item].get("med"), "p90_min": g[item].get("p90"),
                      "n": g[item]["n"]} for item in ("high", "low")}}
doc = {"schema": "swimsignal.tide-gauges-own/v1", "fitted_on": "2023-06-01 to 2025-05-31", "scored_on": "2025-06-01 to 2026-05-31",
       "readings": "GESLA 4.1, https://doi.org/10.5281/zenodo.22712060",
       "tide_times_py_sha256": hashlib.sha256((REPO / "src/dipcast/tide_times.py").read_bytes()).hexdigest(),
       "gauges": dict(sorted(gauges.items())), "failing": failing}
(REPO / "data/raw/tide_gauges_own.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n")
for k, v in gauges.items():
    print(v["name"], v["high"], v["low"])
print("failing", failing)
