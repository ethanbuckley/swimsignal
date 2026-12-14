"""TIDE-TIMES, exploratory and after the read: would a constant time offset per gauge have passed?

    uv run python scripts/tide_times/offsets.py --events "$HOME/dipcast-scratch/tide-times/gauges/events.csv"

Reads score.py's matched events and docs/tide-times/sites.csv. Decides nothing: the read is docs/tide-times/read.json.
Two numbers for high and for low water, at the scored national sites:

- oracle: each site's own median signed error removed from all its events (an upper bound, fitted on what it scores);
- odd to even: the median signed error of the odd blocks removed from the even blocks, then the even blocks scored.

Both are seen data and both use the gauge being scored, so neither is evidence for a beach away from a gauge.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
SITES = REPO / "docs" / "tide-times" / "sites.csv"
MED, P90, MIN_N = 15.0, 30.0, 100


def passes(err: np.ndarray, min_n: int) -> bool:
    a = np.abs(err)
    return err.size >= min_n and np.median(a) <= MED and np.percentile(a, 90) <= P90


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", type=Path, required=True)
    a = ap.parse_args()
    sites = {r["site"]: r for r in csv.DictReader(open(SITES))}
    nat = {k for k, r in sites.items() if r["network"] == "national" and r["hw_n"] and int(r["hw_n"]) >= MIN_N}
    ev: dict[tuple[str, str], list[tuple[int, float]]] = defaultdict(list)
    for r in csv.DictReader(open(a.events)):
        if r["site"] in nat and not r["skip"] and r["err_min"]:
            ev[(r["site"], r["kind"])].append((int(r["block"]), float(r["err_min"])))
    for kind in ("high", "low"):
        use = sorted(s for s in nat if kind == "high" or sites[s]["lw_drying"] == "0")
        asis = oracle = cross = 0
        for s in use:
            b = np.array([x[0] for x in ev[(s, kind)]])
            e = np.array([x[1] for x in ev[(s, kind)]])
            asis += passes(e, MIN_N)
            oracle += passes(e - np.median(e), MIN_N)
            odd, even = e[b % 2 == 1], e[b % 2 == 0]
            cross += passes(even - np.median(odd), MIN_N // 2)
        print(f"{kind} water, {len(use)} national sites: as read {asis}, oracle offset {oracle}, "
              f"odd-block offset on even blocks {cross} (at least {MIN_N // 2} even-block tides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
