"""Brown water after rain, step 1 (docs/BROWN-WATER-2026-12.md): the EA turbidity sondes this study uses, and the
held-out split, fixed before any turbidity reading is downloaded.

Two requests to the EA Hydrology API (station list and measure list, observedProperty=turbidity). No reading is
fetched here, nothing imports dipcast, and nothing is written outside --out.

    python scripts/brown_water/stage.py --out docs/brown-water

Writes:
  * stations.csv: one row per kept deployment (a sonde at one place for one stretch of time), with its measure,
    position, dates, 30 km block and split.
  * points.csv: lat and lon of every kept deployment, for scripts/era5land/to_cells.py --points.
  * stage.json: counts, the rules below, and the SHA-256 of both source lists.

Rules (stated in the record before running):
  * A deployment is kept if it overlaps 2013-01-01 to 2026-09-30 (the ERA5-Land rain on disk) by at least 365
    days, has a position, and its label does not name a tidal place (PIER, ESTUAR, BARRIER, or CLIFF REACH).
  * Block: British National Grid easting and northing, each divided by 30 km. Neighbouring sondes on one river
    usually share a block, so the split rarely puts an upstream sonde in one half and its downstream neighbour
    in the other.
  * Split: a block is "test" when the first byte of SHA-256("brown-water-v1:" + block) is divisible by 3, else
    "dev". Development uses dev blocks up to 2022-12-31; the one read uses test blocks from 2023-01-01 to
    2026-09-30. Dev blocks after 2022 and test blocks before 2023 are used by neither.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path

API = "https://environment.data.gov.uk/hydrology/id"
RAIN_FIRST, RAIN_LAST = date(2013, 1, 1), date(2026, 9, 30)
DEV_LAST, TEST_FIRST = date(2022, 12, 31), date(2023, 1, 1)
MIN_DAYS = 365
BLOCK_M = 30_000
TIDAL = re.compile(r"PIER|ESTUAR|BARRIER|CLIFF REACH", re.I)
SALT = "brown-water-v1:"


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "swimsignal-research"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def split_of(block: str) -> str:
    return "test" if hashlib.sha256((SALT + block).encode()).digest()[0] % 3 == 0 else "dev"


def overlap_days(opened: date, closed: date) -> int:
    a, b = max(opened, RAIN_FIRST), min(closed, RAIN_LAST)
    return max(0, (b - a).days + 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--today", default=None, help="the date an open deployment runs to (default: today, UTC)")
    a = ap.parse_args()
    today = date.fromisoformat(a.today) if a.today else datetime.now(UTC).date()
    a.out.mkdir(parents=True, exist_ok=True)

    raw_st = get(f"{API}/stations.json?observedProperty=turbidity&_limit=5000")
    raw_me = get(f"{API}/measures.json?observedProperty=turbidity&_limit=5000")
    stations = json.loads(raw_st)["items"]
    measures = {m["station"]["@id"].rsplit("/", 1)[1]: m for m in json.loads(raw_me)["items"]}

    kept, why = [], {"no_position": 0, "no_date": 0, "tidal_label": 0, "short_overlap": 0, "no_measure": 0}
    for s in stations:
        n = s["notation"]
        if s.get("lat") is None or s.get("easting") is None:
            why["no_position"] += 1
            continue
        if not s.get("dateOpened"):
            why["no_date"] += 1
            continue
        if TIDAL.search(s["label"]):
            why["tidal_label"] += 1
            continue
        opened = date.fromisoformat(s["dateOpened"][:10])
        closed = date.fromisoformat(s["dateClosed"][:10]) if s.get("dateClosed") else today
        days = overlap_days(opened, closed)
        if days < MIN_DAYS:
            why["short_overlap"] += 1
            continue
        m = measures.get(n)
        if m is None or not m.get("notation", "").endswith("turb-i-subdaily-ntu"):
            why["no_measure"] += 1
            continue
        block = f"{int(s['easting']) // BLOCK_M}_{int(s['northing']) // BLOCK_M}"
        kept.append({
            "notation": n, "measure": m["notation"], "label": s["label"], "lat": s["lat"], "lon": s["long"],
            "easting": s["easting"], "northing": s["northing"], "opened": opened.isoformat(),
            "closed": closed.isoformat(), "open_now": not s.get("dateClosed"), "overlap_days": days,
            "block": block, "split": split_of(block)})
    kept.sort(key=lambda r: r["notation"])

    with open(a.out / "stations.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(kept[0]))
        w.writeheader()
        w.writerows(kept)
    with open(a.out / "points.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["lat", "lon"])
        for r in kept:
            w.writerow([r["lat"], r["lon"]])

    def usable(r: dict, split: str) -> int:
        o, c = date.fromisoformat(r["opened"]), date.fromisoformat(r["closed"])
        lo, hi = (RAIN_FIRST, DEV_LAST) if split == "dev" else (TEST_FIRST, RAIN_LAST)
        return max(0, (min(c, hi) - max(o, lo)).days + 1) if r["split"] == split else 0

    summary = {
        "written_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source_sha256": {"stations": hashlib.sha256(raw_st).hexdigest(), "measures": hashlib.sha256(raw_me).hexdigest()},
        "stations_listed": len(stations), "dropped": why, "kept": len(kept),
        "blocks": {s: len({r["block"] for r in kept if r["split"] == s}) for s in ("dev", "test")},
        "deployments": {s: sum(1 for r in kept if r["split"] == s) for s in ("dev", "test")},
        "station_days_in_window": {s: sum(usable(r, s) for r in kept) for s in ("dev", "test")},
        "rules": {"rain_window": [RAIN_FIRST.isoformat(), RAIN_LAST.isoformat()], "min_overlap_days": MIN_DAYS,
                  "tidal_label": TIDAL.pattern, "block_m": BLOCK_M, "salt": SALT,
                  "dev": f"dev blocks, to {DEV_LAST}", "test": f"test blocks, {TEST_FIRST} to {RAIN_LAST}"},
    }
    (a.out / "stage.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
