"""The tide gauges a beach page may name, with their tide: data/raw/tide_gauges.json.

TIDE-TIMES (docs/TIDE-TIMES-2026-12.md) froze a tide fitted to the Copernicus Marine model's sea level at each gauge's
nearest sea square (tide-v1, data/research/tide_times/frozen.v1.json). Its second read (tide-v2, docs/tide-times/
read_v2.json) found that tide-v1 moved by a gauge's own offset, the median of its errors over twelve 15-day blocks,
gave high and low water within tide-v1's bars at that gauge on 185 days it had never seen: 31 of 35 national gauges and
16 of 17 Irish ones. That claim is about the gauge, not a beach. Ethan chose on 8 Dec 2026 to show it on beach pages
as the nearest gauge's times, by name and distance (src/dipcast/tide_gauge.py; DESIGN.md, "Tide times at the
nearest gauge").

Since 23 December 2026 (tide-v3, docs/tide-times/read_v3.json) six smaller tides the sea model leaves out are added to each
gauge's frozen tide (scripts/tide_times/missing.py), and its offsets and result are tide-v3's own. Which gauges are named,
and which failures withhold a beach's times, stay tide-v2's.

This copies, for the two networks whose own-offset share met the 80% bar (national and Irish), each gauge's frozen
tide, its own offsets and its own unseen-day result; and, for every scored gauge of any network, where it failed, so a
beach within 15 km of a failure gets nothing (tide-v1's rule). Nothing is fitted or fetched here.

    python scripts/make_tide_gauges.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "tide_times"))
from missing import with_missing  # noqa: E402

FROZEN = REPO / "data" / "research" / "tide_times" / "frozen.v1.json"
READ = REPO / "docs" / "tide-times" / "read_v2.json"
READ3 = REPO / "docs" / "tide-times" / "read_v3.json"
CODE = REPO / "src" / "dipcast" / "tide_times.py"
OUT = REPO / "data" / "raw" / "tide_gauges.json"
# The name a page uses, where the network's own label is a station code or would be read as another place.
NAMES = {"Howth Water Level 1": "Howth", "Aranmore Island - Leabgarrow": "Aranmore Island", "Malin Head - Portmore Pier":
         "Malin Head", "Avonmouth Portbury": "Avonmouth", "Buncranna": "Buncrana", "St Marys": "St Mary's, Isles of Scilly",
         "Newport": "Newport, South Wales", "Bangor": "Bangor, County Down", "Port Erin": "Port Erin, Isle of Man",
         "Kilrush Lough": "Kilrush", "Inishmore": "Inishmore, Aran Islands"}
NETWORKS = ("national", "ie")   # own offset met the bar: national 31 of 35 at high water, Irish 16 of 17; EA local 24 of 37 did not


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def make() -> dict:
    frozen, read, third = (json.loads(f.read_text()) for f in (FROZEN, READ, READ3))
    if frozen["tide_times_py_sha256"] != sha(CODE):
        raise SystemExit("src/dipcast/tide_times.py is not the code TIDE-TIMES froze: the pages would not show what was checked")
    gauges, failing = {}, {"high": [], "low": []}
    for gid, s in sorted(read["sites"].items()):
        own = s.get("own_offset")
        if not own:   # too few tides at the gauge: it names nothing and withholds nothing
            continue
        for item in ("high", "low"):
            if own[item].get("pass") is False:
                failing[item].append([s["lat"], s["lon"], s["label"], s["network"]])
        if s["network"] not in NETWORKS or not own["high"].get("pass"):
            continue
        now = third["sites"][gid]
        gauges[gid] = {"label": s["label"], "name": NAMES.get(s["label"], s["label"]), "network": s["network"], "lat": s["lat"], "lon": s["lon"],
                       "coef": with_missing(frozen["sites"][gid]["coef"]), "offset": {item: now[f"v3_{item}"]["offset"] for item in ("high", "low")},
                       **{item: {"pass": own[item].get("pass") is True and now[f"v3_{item}"]["pass"], "median_min": now[f"v3_{item}"]["median_min"],
                                 "p90_min": now[f"v3_{item}"]["p90_min"], "n": now[f"v3_{item}"]["n"]} for item in ("high", "low")}}
    return {"made_from": {"frozen": str(FROZEN.relative_to(REPO)), "frozen_sha256": sha(FROZEN),
                          "read": str(READ.relative_to(REPO)), "read_sha256": sha(READ),
                          "read_v3": str(READ3.relative_to(REPO)), "read_v3_sha256": sha(READ3),
                          "tide_times_py_sha256": sha(CODE), "networks": list(NETWORKS)},
            "offset_rule": "corrected time = the time from tide-v1's waves with the six missing ones added, minus the gauge's own offset, minutes, per high and low water",
            "unseen_days": "the 20th to the 4th of each month, 23 Dec 2025 to 4 Dec 2026, and 5 to 21 Dec 2026",
            "gauges": gauges, "failing": failing}


if __name__ == "__main__":
    doc = make()
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(doc['gauges'])} gauges; failing: {len(doc['failing']['high'])} high, {len(doc['failing']['low'])} low")
